import { createHash } from "node:crypto";
import { readFile, writeFile } from "node:fs/promises";
import { chromium, expect } from "../../../../web/node_modules/@playwright/test/index.mjs";
import { artifacts, button, credential, operator } from "../browser.mjs";

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const context = await browser.newContext({ viewport: { width: 1200, height: 720 } });
const viewer = await browser.newContext({ viewport: { width: 900, height: 420 }, acceptDownloads: true });
const deletingTab = await context.newPage();
const viewingTab = await viewer.newPage();
const endpoint = path => operator + "/api" + path;
const rows = page => page.locator(".replay-list button");
const image = page => page.getByAltText("Recorded source frame");
const exportLink = page => page.getByRole("link", { name: "Export metadata" });
const imagePath = id => `/recordings/${id}/frames/0`;
const exportPath = id => `/recordings/${id}/export`;
const digest = bytes => createHash("sha256").update(bytes).digest("hex");
const report = {};
const save = () => writeFile(artifacts + "/replay-deletion.json", JSON.stringify(report, null, 2) + "\n");

async function read(path, format = "json") {
  const reply = await context.request.get(endpoint(path));
  try {
    expect(reply.status()).toBe(200);
    return await reply[format]();
  } finally {
    await reply.dispose();
  }
}

async function capture(tools) {
  await button(deletingTab, "Camera tools").click();
  const [reply] = await Promise.all([
    deletingTab.waitForResponse(response =>
      response.url() === endpoint("/captures") && response.request().method() === "POST"),
    button(tools, "Capture").click(),
  ]);
  expect(reply.status()).toBe(201);
  await expect(tools).toBeHidden();
  return reply.json();
}

async function pair(page) {
  await page.goto(operator);
  await page.getByLabel("Pairing code").fill(credential("pairing-code.txt"));
  await button(page, "Open Field Console").click();
}

async function remove(page, id) {
  const pending = page.waitForResponse(response =>
    response.url() === endpoint(`/recordings/${id}`) && response.request().method() === "DELETE");
  page.once("dialog", dialog => dialog.accept());
  await button(page, "Delete recording").click();
  return { pending };
}

async function inspect(page) {
  return page.evaluate(() => {
    const image = document.querySelector(".replay-image");
    return {
      sessions: document.querySelectorAll(".replay-list button").length,
      pressed: document.querySelectorAll('.replay-list button[aria-pressed="true"]').length,
      source: image?.getAttribute("data-source-url") ?? null,
      decodedWidth: image?.naturalWidth ?? 0,
      export: document.querySelector(".replay-actions a")?.getAttribute("href") ?? null,
      alert: document.querySelector(".replay-detail [role=alert]")?.textContent ?? null,
    };
  });
}

const hold = Promise.withResolvers();
const committed = Promise.withResolvers();
const listHeld = Promise.withResolvers();
const releaseOldList = Promise.withResolvers();
const oldListFinished = Promise.withResolvers();
let listRequestStartedAt;
let step = "open the first Gazebo capture through default Replay selection";
try {
  await deletingTab.addInitScript(() => {
    addEventListener("puppypi-camera-painted", event => {
      window.lastReplayCaptureSource = event.detail.frame_id;
    });
  });
  await pair(deletingTab);
  await button(deletingTab, "Drive").click();
  const tools = deletingTab.getByRole("dialog", { name: "Camera tools" });
  const older = await capture(tools);
  await pair(viewingTab);
  await button(viewingTab, "Replay").click();
  await expect(rows(viewingTab)).toHaveCount(1);
  await expect(image(viewingTab)).toHaveAttribute("data-source-url", "/api" + imagePath(older.id));
  await expect.poll(() => image(viewingTab).evaluate(node => node.naturalWidth)).toBeGreaterThan(0);
  const originalExport = digest(await read(exportPath(older.id), "body"));
  report.arrival = { older, before: await inspect(viewingTab), originalExport };

  step = "withhold delivery of an actual recording-list response";
  await viewingTab.bringToFront();
  await viewingTab.route(endpoint("/recordings"), async route => {
    listRequestStartedAt = performance.now();
    let upstream;
    try {
      upstream = await route.fetch({ timeout: 5000 });
      const data = await upstream.json();
      listHeld.resolve({ status: upstream.status(), ids: data.sessions.map(session => session.id) });
      await releaseOldList.promise;
      await route.fulfill({ response: upstream });
      oldListFinished.resolve("released");
    } catch (error) {
      listHeld.reject(error);
      oldListFinished.resolve("request no longer awaiting delivery");
    } finally {
      await upstream?.dispose();
    }
  }, { times: 1 });
  const oldList = await Promise.race([
    listHeld.promise,
    viewingTab.waitForResponse(response => response.url() === endpoint("/recordings"), { timeout: 7000 })
      .then(() => { throw new Error("Recording list reached Replay before the response gate."); }),
  ]);
  expect(oldList).toEqual({ status: 200, ids: [older.id] });
  report.arrival.heldList = oldList;

  step = "another operator saves a new capture while Replay's old list is withheld";
  await deletingTab.bringToFront();
  await expect.poll(() => deletingTab.evaluate(id =>
    !!window.lastReplayCaptureSource && window.lastReplayCaptureSource !== id, older.frame_id)).toBe(true);
  const survivor = await capture(tools);
  expect(survivor.frame_id).not.toBe(older.frame_id);
  const sha256 = digest(await read(imagePath(survivor.id), "body"));
  report.captures = { older, survivor, survivorSha256: sha256 };
  await viewingTab.bringToFront();
  step = "observe the stalled list and recover while its old response is still withheld";
  const alert = viewingTab.locator(".replay-detail").getByRole("alert");
  try {
    await expect(alert).toContainText("Recording list timed out", { timeout: 7000 });
    report.arrival.timeoutObservedMs = Math.round(performance.now() - listRequestStartedAt);
  } finally {
    report.arrival.stalled = await inspect(viewingTab);
  }
  expect(report.arrival.stalled.source).toBe("/api" + imagePath(older.id));
  expect(report.arrival.stalled.decodedWidth).toBeGreaterThan(0);
  expect(report.arrival.stalled.export).toBe("/api" + exportPath(older.id));
  await expect(rows(viewingTab)).toHaveCount(2);
  await expect(alert).toHaveCount(0);
  report.arrival.recoveryObservedMs = Math.round(performance.now() - listRequestStartedAt);
  releaseOldList.resolve();
  report.arrival.oldResponse = await oldListFinished.promise;
  await expect(rows(viewingTab)).toHaveCount(2);
  report.arrival.after = await inspect(viewingTab);
  await expect(rows(viewingTab).last()).toHaveAttribute("aria-pressed", "true");
  await expect(image(viewingTab)).toHaveAttribute("data-source-url", "/api" + imagePath(older.id));
  await expect(exportLink(viewingTab)).toHaveAttribute("href", "/api" + exportPath(older.id));
  const [download] = await Promise.all([viewingTab.waitForEvent("download"), exportLink(viewingTab).click()]);
  report.arrival.download = digest(await readFile(await download.path()));
  expect(report.arrival.download).toBe(originalExport);
  await rows(viewingTab).first().click();
  await expect(image(viewingTab)).toHaveAttribute("data-source-url", "/api" + imagePath(survivor.id));
  await rows(viewingTab).last().click();
  await expect(image(viewingTab)).toHaveAttribute("data-source-url", "/api" + imagePath(older.id));

  step = "open the earlier capture in two tabs and commit its deletion";
  await button(deletingTab, "Replay").click();
  await expect(rows(deletingTab)).toHaveCount(2);
  await rows(deletingTab).last().click();
  await expect(image(deletingTab)).toHaveAttribute("data-source-url", "/api" + imagePath(older.id));
  await deletingTab.route(endpoint(`/recordings/${older.id}`), async route => {
    if (route.request().method() !== "DELETE") return route.continue();
    try {
      const upstream = await route.fetch();
      committed.resolve(upstream.status());
      await hold.promise;
      await route.fulfill({ response: upstream });
    } catch (error) {
      committed.reject(error);
    }
  });
  const { pending } = await remove(deletingTab, older.id);
  report.deleteStatus = await Promise.race([
    committed.promise,
    pending.then(() => { throw new Error("DELETE reached the browser before the response gate."); }),
  ]);
  expect(report.deleteStatus).toBe(200);
  const removedImage = await context.request.get(endpoint(imagePath(older.id)));
  report.removedImage = removedImage.status();
  await removedImage.dispose();
  expect(report.removedImage).toBe(404);

  step = "deliver deletion after the first tab selects the surviving capture";
  await rows(deletingTab).first().click();
  await expect(image(deletingTab)).toHaveAttribute("data-source-url", "/api" + imagePath(survivor.id));
  await expect.poll(() => image(deletingTab).evaluate(node => node.naturalWidth)).toBeGreaterThan(0);
  report.beforeAcknowledgement = await inspect(deletingTab);
  hold.resolve();
  const ack = await pending;
  expect(await ack.json()).toEqual({ deleted: true });
  for (const page of [deletingTab, viewingTab]) await expect(rows(page)).toHaveCount(1);
  // Let each tab settle on its final view, and preserve both views on failure.
  await expect.poll(async () => {
    report.afterAcknowledgement = await Promise.all([inspect(deletingTab), inspect(viewingTab)]);
    return report.afterAcknowledgement.every(tab =>
      tab.decodedWidth > 0 && tab.pressed === 1 && tab.source === "/api" + imagePath(survivor.id)
      && tab.export === `/api/recordings/${survivor.id}/export` && !tab.alert);
  }).toBe(true);
  expect(digest(await read(imagePath(survivor.id), "body"))).toBe(sha256);
  await viewingTab.screenshot({ path: artifacts + "/replay-survivor.png" });

  step = "delete the last capture and observe the live camera again";
  const last = await remove(viewingTab, survivor.id);
  expect((await last.pending).status()).toBe(200);
  for (const page of [deletingTab, viewingTab]) {
    await expect(rows(page)).toHaveCount(0);
    await expect(image(page)).toHaveCount(0);
    await expect(exportLink(page)).toHaveCount(0);
  }
  report.empty = await Promise.all([inspect(deletingTab), inspect(viewingTab)]);
  await button(deletingTab, "Drive").click();
  const before = await read("/state");
  await expect.poll(async () => (await read("/state")).camera.frame_id).not.toBe(before.camera.frame_id);
  await expect(deletingTab.getByAltText("Robot camera view")).toBeVisible();
  const after = await read("/state");
  expect(after.control.armed).toBe(false);
  report.drive = { before: before.camera.frame_id, after: after.camera.frame_id, armed: after.control.armed };
} catch (error) {
  report.failure = { step, message: String(error) };
  await Promise.all([deletingTab, viewingTab].map((page, tab) =>
    page.screenshot({ path: artifacts + `/replay-deletion-failure-${tab + 1}.png` }).catch(() => {})));
  throw error;
} finally {
  hold.resolve();
  releaseOldList.resolve();
  await save();
  await browser.close();
}
