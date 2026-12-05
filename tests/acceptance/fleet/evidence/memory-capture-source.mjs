import { createHash } from "node:crypto";
import { writeFile } from "node:fs/promises";
import { join } from "node:path";
import { setRecordedSampleImage } from "../../common/recorded-sample.mjs";
import { renderedJpegDigest } from "../../common/rendered-jpeg.mjs";
import { artifacts, button, chromium, credential, env, expect, operatorUrl } from "../support/browser.mjs";
import { writeFleetReport } from "../support/report.mjs";

if (env.SCOUT_DATA_DIR !== join(artifacts, "evidence")) {
  throw new Error("This charter requires a disposable Fleet archive.");
}

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const page = await browser.newPage({ viewport: { width: 1190, height: 680 } });
page.setDefaultTimeout(12000);
const memory = page.getByRole("region", { name: "Mind Palace memory" });
const tools = page.getByRole("dialog", { name: "Camera tools" });
const preview = memory.getByAltText("Selected recorded capture");
const retry = button(memory, "Retry image");
const submit = button(memory, "Add saved capture to episode");
const unavailable = memory.getByText("This sample’s source image is unavailable.", { exact: true });
const base = operatorUrl + "/api/robots/alpha";
const report = { observations: {} };
const digest = bytes => createHash("sha256").update(bytes).digest("hex");
const screenshot = name => page.screenshot({ path: join(artifacts, name + ".png") });
const responseFrom = (url, method = "GET") => page.waitForResponse(response =>
  response.url() === url && response.request().method() === method);
const openCapture = async () => {
  await button(page, "Camera tools").click();
  await button(tools, "Use capture in memory").click();
};
const overview = async () => (await page.request.get(base + "/memory", { timeout: 5000 })).json();
const assertEmpty = async () => {
  const state = await overview();
  expect(state.captures).toEqual([]);
  expect(state.jobs).toEqual([]);
};

let step = "save a real frame and create the destination in Memory";
let sample;
let removed = false;
const alterSample = action => {
  setRecordedSampleImage({ ...sample, action });
  removed = action === "remove";
};

try {
  await page.goto(operatorUrl);
  await page.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(page, "Open Field Console").click();
  await page.getByRole("combobox", { name: "Select robot" }).selectOption("alpha");
  await page.waitForURL(operatorUrl + "/robots/alpha");
  await button(page, "Drive").click();
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
  await button(page, "Camera tools").click();
  const captured = responseFrom(base + "/captures", "POST");
  await button(tools, "Capture").click();
  const captureReply = await captured;
  expect(captureReply.status()).toBe(201);
  const snapshot = await captureReply.json();
  const url = base + "/recordings/" + snapshot.id + "/frames/0";
  const original = await page.request.get(url, { timeout: 5000 });
  expect(original.status()).toBe(200);
  const bytes = await original.body();
  sample = {
    id: snapshot.id, ordinal: 0, frameId: snapshot.frame_id, sha: digest(bytes),
    store: join(env.SCOUT_DATA_DIR, "alpha"), source: join(artifacts, "memory-capture-source.jpg"),
  };
  await writeFile(sample.source, bytes);
  await expect(tools).toHaveCount(0);
  await openCapture();
  await expect(memory.getByText("Worker unavailable", { exact: true })).toBeVisible();
  await memory.getByText("Register a viewpoint", { exact: true }).click();
  await memory.getByLabel("Region name").fill("Fleet source recovery room");
  await memory.getByLabel("Viewpoint name").fill("Alpha camera");
  await button(memory, "Save viewpoint").click();
  await memory.getByText("Create an episode", { exact: true }).click();
  await memory.getByLabel("New episode name").fill("Source recovery");
  await button(memory, "Create episode").click();
  await expect(submit).toBeEnabled();
  await button(page, "Drive").click();

  step = "open the saved capture with its JPEG missing";
  alterSample("remove");
  const archive = await page.request.get(url, { timeout: 5000 });
  expect(archive.status()).toBe(404);
  const missing = responseFrom(url);
  await openCapture();
  const initialStatus = (await missing).status();
  expect(initialStatus).toBe(404);
  await expect(memory.getByText(snapshot.frame_id, { exact: false })).toBeVisible();
  report.observations.initial = { status: initialStatus, submitEnabled: await submit.isEnabled() };
  await screenshot("memory-source-missing");
  await expect(submit).toBeDisabled();
  await expect(unavailable).toBeVisible();
  await expect(retry).toBeVisible();
  await assertEmpty();

  const recoverImage = async () => {
    alterSample("restore");
    const reloaded = responseFrom(url);
    await retry.click();
    expect((await reloaded).status()).toBe(200);
    await expect(preview).toBeVisible();
    await expect(submit).toBeEnabled();
    const rendered = await renderedJpegDigest(preview);
    expect(rendered).toBe(sample.sha);
    return rendered;
  };
  step = "restore and render the exact saved JPEG";
  report.observations.firstRecovery = await recoverImage();

  step = "lose the source after decode and submit once";
  alterSample("remove");
  const rejected = responseFrom(base + "/memory/captures", "POST");
  const rechecked = responseFrom(url);
  await submit.click();
  const refusal = await rejected;
  expect(refusal.status()).toBe(404);
  const diagnosis = await refusal.json();
  expect(diagnosis.error.code).toBe("RECORDING_IMAGE_NOT_FOUND");
  expect((await rechecked).status()).toBe(404);
  await expect(unavailable).toBeVisible();
  await expect(retry).toBeVisible();
  await expect(submit).toBeDisabled();
  await assertEmpty();
  report.observations.submitRejection = { status: refusal.status(), code: diagnosis.error.code };
  await screenshot("memory-source-lost-after-decode");

  step = "restore again and verify the independently saved evidence";
  report.observations.secondRecovery = await recoverImage();
  const accepted = responseFrom(base + "/memory/captures", "POST");
  await submit.click();
  const reply = await accepted;
  expect(reply.status()).toBe(202);
  const queued = await reply.json();
  const state = await overview();
  expect(state.worker).toBeNull();
  expect(state.jobs).toHaveLength(1);
  expect(state.captures).toHaveLength(1);
  expect(state.jobs[0]).toMatchObject({ id: queued.id, status: "queued", result: null });
  const capture = state.captures[0];
  expect(capture).toMatchObject({ frame_id: snapshot.frame_id, episode_name: "Source recovery",
    provenance: { snapshot_id: snapshot.id, memory_source: "recorded_operator_capture" } });
  const stored = await page.request.get(base + "/evidence/" + capture.image_sha, { timeout: 5000 });
  expect(stored.status()).toBe(200);
  expect(digest(await stored.body())).toBe(capture.image_sha);
  const robot = await (await page.request.get(base + "/state", { timeout: 5000 })).json();
  expect(robot.control.armed).toBe(false);
  await expect(memory.getByRole("region", { name: "Mind Palace result" }).getByText("queued", { exact: true })).toBeVisible();
  await screenshot("memory-source-recovered");
  report.observations.accepted = { status: reply.status(), jobId: queued.id, capture, armed: robot.control.armed };
  report.status = "PASS";
} catch (error) {
  report.status = "FAIL";
  report.failure = { step, message: String(error) };
  await screenshot("memory-source-failure").catch(() => {});
  throw error;
} finally {
  try {
    if (removed) alterSample("restore");
  } finally {
    await writeFleetReport(join(artifacts, "memory-capture-source.json"), report);
    await browser.close();
  }
}
