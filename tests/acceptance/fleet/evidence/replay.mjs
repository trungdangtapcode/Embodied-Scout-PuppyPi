import { spawn } from "node:child_process";
import { createHash } from "node:crypto";
import { readFile, writeFile } from "node:fs/promises";
import { chromium, expect, artifacts, button, credential, holdResponse, operatorUrl } from "../support/browser.mjs";

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const context = await browser.newContext({ viewport: { width: 1200, height: 720 }, acceptDownloads: true });
const page = await context.newPage();
const timeline = { stages: [] };
const save = () => writeFile(artifacts + "/replay-results.json", JSON.stringify(timeline, null, 2) + "\n");
async function record(name, details) {
  timeline.stages.push({ name, ...details });
  await save();
}
const endpoint = (robot, path) => operatorUrl + "/api/robots/" + robot + path;
async function get(robot, path) {
  const response = await context.request.get(endpoint(robot, path));
  expect(response.status()).toBe(200);
  return response.json();
}
const recordings = robot => get(robot, "/recordings");
const detail = id => get("alpha", "/recordings/" + id);
const chooser = page.getByRole("combobox", { name: "Select robot" });
async function choose(robot) {
  await chooser.selectOption(robot);
  await page.waitForURL(operatorUrl + "/robots/" + robot);
}
const tools = page.getByRole("dialog", { name: "Camera tools" });
async function openCameraTools() {
  if (!await tools.isVisible()) await button(page, "Camera tools").click();
  await expect(tools).toBeVisible();
}
async function startRecording() {
  await openCameraTools();
  const reply = page.waitForResponse(r => r.url() === endpoint("alpha", "/recordings") && r.request().method() === "POST");
  await button(tools, "Record session").click();
  const response = await reply;
  expect(response.status()).toBe(201);
  return (await response.json()).id;
}
async function finishRecording(id) {
  await openCameraTools();
  await button(tools, "Finish recording").click();
  await expect.poll(async () => (await detail(id)).status).toBe("completed");
}
async function finishWithOldInventory(id) {
  const inventory = await holdResponse(page, endpoint("alpha", "/recordings"));
  try {
    const old = await inventory.received();
    expect(old.status).toBe(200);
    expect(old.body.active_id).toBe(id);
    const reply = page.waitForResponse(response => response.url() === endpoint("alpha", `/recordings/${id}/stop`));
    await finishRecording(id);
    expect((await reply).status()).toBe(200);
    const stale = button(tools, "Finish recording");
    const actionable = await stale.isVisible() && await stale.isEnabled();
    await record("Alpha finished while its older inventory was held", { id, oldActive: old.body.active_id, actionable });
    await page.screenshot({ path: artifacts + "/finish-old-inventory.png" });
    expect(actionable).toBe(false);
  } finally {
    inventory.release();
    await inventory.finished;
  }
  await expect(button(tools, "Record session")).toBeEnabled();
  await expect(button(tools, "Finish recording")).toHaveCount(0);
}
async function finishAcrossTools(id) {
  const receipt = await holdResponse(page, endpoint("alpha", `/recordings/${id}/stop`));
  try {
    await finishRecording(id);
    const committed = await receipt.received();
    expect(committed.status).toBe(200);
    await button(tools, "Close").click();
    await openCameraTools();
    await expect(button(tools, "Finalizing recording")).toBeDisabled();
    await record("A complete Alpha recording kept its pending command when Camera tools reopened", { id });
  } finally {
    receipt.release();
    await receipt.finished;
  }
  await expect(button(tools, "Record session")).toBeEnabled();
}
async function exportReplay(id, filename) {
  const link = page.getByRole("link", { name: "Export metadata" });
  await expect(link).toHaveAttribute("href", "/api/robots/alpha/recordings/" + id + "/export");
  const download = page.waitForEvent("download");
  await link.click();
  const file = await download;
  await file.saveAs(artifacts + "/" + filename);
  return JSON.parse(await readFile(artifacts + "/" + filename, "utf8"));
}
async function firstFrame(id) {
  const file = await context.request.get(endpoint("alpha", "/recordings/" + id + "/frames/0"));
  expect(file.status()).toBe(200);
  return createHash("sha256").update(await file.body()).digest("hex");
}
function writerReservation() {
  return spawn("python3", ["-c", `
import select
import sqlite3
import sys

with sqlite3.connect("file:" + sys.argv[1] + "?mode=rw", uri=True, timeout=2) as db:
    db.execute("BEGIN IMMEDIATE")
    print("READY", flush=True)
    select.select([sys.stdin], [], [], 12)
    db.rollback()
`, artifacts + "/evidence/alpha/console-recordings.sqlite3"], { stdio: ["pipe", "pipe", "inherit"] });
}

let storage;
let step = "pair and create a completed Alpha recording";
try {
  await page.goto(operatorUrl);
  await page.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(page, "Open Field Console").click();
  await choose("alpha");
  await button(page, "Drive").click();
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
  const original = await startRecording();
  await expect.poll(async () => (await detail(original)).samples.length).toBeGreaterThan(2);
  step = "finish Alpha with the preceding active inventory response still in flight";
  await finishWithOldInventory(original);
  step = "reopen and export the finished Alpha recording";
  await page.keyboard.press("Escape");
  await button(page, "Replay").click();
  await expect.poll(() => page.getByAltText("Recorded source frame").evaluate(img => img.naturalWidth)).toBeGreaterThan(0);
  const metadata = await exportReplay(original, "alpha-original-export.json");
  const originalSha = await firstFrame(original);
  const sourceId = metadata.samples[0].frame_id;
  expect(sourceId).toBeTruthy();
  await record("Alpha original replay and actual browser download", { id: original, first_frame: sourceId, sha256: originalSha });

  step = "reserve the actual SQLite writer while Alpha is recording";
  await button(page, "Drive").click();
  const interrupted = await startRecording();
  await expect.poll(async () => (await detail(interrupted)).samples.length).toBeGreaterThan(2);
  const preceding = await get("alpha", "/state");
  storage = writerReservation();
  await new Promise((resolve, reject) => {
    storage.stdout.once("data", buffer => String(buffer).includes("READY") ? resolve() : reject(new Error(String(buffer))));
    storage.once("exit", code => reject(new Error("Writer reservation exited: " + code)));
    storage.once("error", reject);
  });
  await expect.poll(async () => (await recordings("alpha")).error).toContain("database is locked");
  const during = await recordings("alpha");
  const bravo = await recordings("bravo");
  await expect(tools.getByRole("alert")).toContainText("database is locked");
  await expect.poll(async () => (await get("alpha", "/state")).camera.frame_id).not.toBe(preceding.camera.frame_id);
  await record("SQLite writer blocked; Alpha live advanced", { alpha: during, bravo, frame: (await get("alpha", "/state")).camera.frame_id });
  await page.screenshot({ path: artifacts + "/replay-storage-error.png" });
  expect(during.active_id).toBe(interrupted);
  expect(during.finalizing).toBe(true);
  expect(bravo.error).toBeNull();
  await expect(button(tools, "Finalizing recording")).toBeDisabled();
  await new Promise(resolve => { storage.once("exit", resolve); storage.stdin.end("release\n"); });
  storage = undefined;

  step = "resolve the terminal recording after SQLite becomes writable";
  await record("SQLite writer released", { interrupted: await detail(interrupted), alpha: await recordings("alpha") });
  await expect.poll(async () => (await detail(interrupted)).status).toBe("failed");
  expect((await detail(interrupted)).samples.length).toBeGreaterThan(2);
  const recovered = await startRecording();
  await expect.poll(async () => (await detail(recovered)).samples.length).toBeGreaterThan(2);
  step = "refer to one Finish command after Camera tools is closed and reopened";
  await finishAcrossTools(recovered);
  step = "compare the original saved recording after normal recovery";
  await expect.poll(async () => {
    const live = await context.request.get(endpoint("alpha", "/frame.jpg"), { params: { id: sourceId }, timeout: 2000 });
    try {
      return live.status() === 409 ? (await live.json()).error.code : live.status();
    } finally {
      await live.dispose();
    }
  }).toBe("FRAME_UNAVAILABLE");
  expect(await firstFrame(original)).toBe(originalSha);
  const unchangedExport = await get("alpha", "/recordings/" + original + "/export");
  expect(unchangedExport).toEqual(metadata);
  await record("New Alpha recording completed and prior JPEG and export are unchanged", {
    recovered, sha256: originalSha, original_export_unchanged: true, live_eviction: "FRAME_UNAVAILABLE",
  });

  step = "delay an actual Alpha replay response, then switch to Bravo";
  await page.keyboard.press("Escape");
  const delayedUrl = endpoint("alpha", "/recordings/" + recovered);
  let release;
  const held = new Promise(resolve => { release = resolve; });
  let upstreamStatus;
  await context.route(delayedUrl, async route => {
    const upstream = await route.fetch();
    upstreamStatus = upstream.status();
    await held;
    await route.fulfill({ response: upstream }).catch(() => {});
  }, { times: 1 });
  try {
    await button(page, "Replay").click();
    await expect.poll(() => upstreamStatus).toBe(200);
    await choose("bravo");
  } finally {
    release();
  }
  await button(page, "Replay").click();
  await expect(page.getByText("Capture an image or record a session from Drive or Observe.")).toBeVisible();
  await expect(page.getByRole("link", { name: "Export metadata" })).toHaveCount(0);
  const crossTarget = await context.request.get(endpoint("bravo", "/recordings/" + original + "/export"));
  expect(crossTarget.status()).toBe(404);
  for (const robot of ["alpha", "bravo"]) expect((await get(robot, "/state")).control.armed).toBe(false);
  await record("With delayed real Alpha response, Bravo still had no recording or Arm", { cross_export: crossTarget.status() });

  step = "leave Alpha with a committed Capture reply still held";
  await choose("alpha");
  await button(page, "Drive").click();
  await openCameraTools();
  const capture = await holdResponse(page, endpoint("alpha", "/captures"));
  try {
    await button(tools, "Capture").click();
    const originalReply = await capture.received();
    expect(originalReply.status).toBe(201);
    const id = originalReply.body.id;
    const source = await firstFrame(id);
    await button(tools, "Close").click();
    await choose("bravo");
    capture.release();
    await capture.finished;
    await button(page, "Replay").click();
    await expect(page.getByText("Capture an image or record a session from Drive or Observe.")).toBeVisible();
    await expect(page.getByText("Saved capture", { exact: true })).toHaveCount(0);
    const other = await context.request.get(endpoint("bravo", `/recordings/${id}/frames/0`));
    expect(other.status()).toBe(404);
    expect((await detail(id)).samples[0].frame_id).toBe(originalReply.body.frame_id);
    expect(await firstFrame(id)).toBe(source);
    await record("The committed Capture remained in Alpha after switching to Bravo", {
      id, frame: originalReply.body.frame_id, sha256: source, other: other.status(),
    });
  } finally {
    capture.release();
  }

  step = "bound the lost Finish acknowledgement without retrying the command";
  await choose("alpha");
  await button(page, "Drive").click();
  const timeoutRecording = await startRecording();
  await expect.poll(async () => (await detail(timeoutRecording)).samples.length).toBeGreaterThan(0);
  const path = endpoint("alpha", `/recordings/${timeoutRecording}/stop`);
  const response = await holdResponse(page, path);
  let stopRequests = 0;
  const countStop = request => {
    if (request.url() === path && request.method() === "POST") stopRequests++;
  };
  page.on("request", countStop);
  try {
    const started = performance.now();
    await finishRecording(timeoutRecording);
    const committed = await response.received();
    expect(committed.status).toBe(200);
    await expect(button(tools, "Record session")).toBeEnabled({ timeout: 8500 });
    const elapsedMs = performance.now() - started;
    await button(tools, "Close").click();
    await expect(page.getByText("Recording confirmation timed out. Check the current recording status.")).toBeVisible();
    expect(stopRequests).toBe(1);
    expect((await recordings("alpha")).active_id).toBeNull();
    await record("Recovered from one committed Finish with an undelivered acknowledgement", {
      id: timeoutRecording, elapsedMs, stopRequests,
    });
  } finally {
    response.release();
    page.off("request", countStop);
  }
} catch (error) {
  timeline.failure = { step, message: String(error) };
  await page.screenshot({ path: artifacts + "/replay-failure.png" }).catch(() => {});
  await save();
  throw error;
} finally {
  if (storage && storage.exitCode === null) storage.stdin.end("release\n");
  await browser.close();
}
