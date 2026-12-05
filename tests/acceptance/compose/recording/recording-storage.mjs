import { createHash } from "node:crypto";
import { readFile, writeFile } from "node:fs/promises";
import { chromium, expect } from "../../../../web/node_modules/@playwright/test/index.mjs";
import { admin, artifacts, button, credential, operator, scout } from "../browser.mjs";

const probeSource = await readFile(new URL("./recording_storage_probe.py", import.meta.url), "utf8");
const probe = action => JSON.parse(scout("python", "-c", probeSource, action));
const browser = await chromium.launch({ args: ["--disable-gpu"] });
const context = await browser.newContext({ viewport: { width: 1200, height: 720 }, acceptDownloads: true });
const page = await context.newPage();
page.setDefaultTimeout(12000);
await page.addInitScript(() => addEventListener("puppypi-camera-painted", event => {
  window.lastScoutPaint = event.detail.frame_id;
}));
const tools = page.getByRole("dialog", { name: "Camera tools" });
const telemetry = page.getByRole("dialog", { name: "Telemetry Console" });
const run = {};
const save = () => writeFile(artifacts + "/recording-storage-results.json", JSON.stringify(run, null, 2) + "\n");
const picture = name => page.screenshot({ path: artifacts + "/" + name + ".png" });
const painted = () => page.evaluate(() => window.lastScoutPaint ?? null);
const state = () => get("/state");
const overview = () => get("/recordings");
const detail = id => get("/recordings/" + id);
const archiveOverview = () => get("/telemetry");
const live = () => get("/telemetry/live?limit=3");
function digest(bytes) {
  return createHash("sha256").update(bytes).digest("hex");
}

async function get(path, method = "json") {
  const response = await context.request.get(operator + "/api" + path);
  try {
    expect(response.status()).toBe(200);
    return await response[method]();
  } finally {
    await response.dispose();
  }
}

async function pressCapturingResponse(scope, label, path) {
  const [response] = await Promise.all([
    page.waitForResponse(r => r.url() === operator + "/api" + path && r.request().method() === "POST"),
    button(scope, label).click(),
  ]);
  return { status: response.status(), body: await response.json() };
}

async function startRecording() {
  if (!(await tools.isVisible())) await button(page, "Camera tools").click();
  const result = await pressCapturingResponse(tools, "Record session", "/recordings");
  expect(result.status, JSON.stringify(result.body)).toBe(201);
  const id = result.body.id;
  await expect.poll(async () => (await detail(id)).samples.length).toBeGreaterThan(2);
  return id;
}

async function finishRecording(id) {
  await button(tools, "Finish recording").click();
  await expect.poll(async () => (await detail(id)).status).toBe("completed");
  await page.keyboard.press("Escape");
}

async function exportCurrent(id, filename) {
  const exportLink = page.getByRole("link", { name: "Export metadata" });
  await expect(exportLink).toHaveAttribute("href", "/api/recordings/" + id + "/export");
  const [download] = await Promise.all([page.waitForEvent("download"), exportLink.click()]);
  await download.saveAs(artifacts + "/" + filename);
  return readFile(artifacts + "/" + filename);
}

let step = "pair, record and reopen the original recording";
let filling = false;
try {
  await page.goto(operator);
  await page.getByLabel("Pairing code").fill(credential("pairing-code.txt"));
  await button(page, "Open Field Console").click();
  await button(page, "Drive").click();
  await expect.poll(painted).not.toBeNull();
  const original = await startRecording();
  await finishRecording(original);
  await button(page, "Replay").click();
  await expect.poll(() => page.getByAltText("Recorded source frame").evaluate(img => img.naturalWidth)).toBeGreaterThan(0);
  const originalExport = digest(await exportCurrent(original, "recording-before-full.json"));
  const originalJpeg = digest(await get("/recordings/" + original + "/frames/0", "body"));
  run.original = { id: original, metadataSha: originalExport, jpegSha: originalJpeg };
  await save();

  step = "fill the actual filesystem during a new recording";
  await button(page, "Drive").click();
  const interrupted = await startRecording();
  const before = await detail(interrupted);
  const firstPaint = await painted();
  const archive = (await archiveOverview()).active_id;
  expect(archive).toBeTruthy();
  const archivePath = "/telemetry/sessions/" + archive;
  let archiveImage;
  await expect.poll(async () => {
    archiveImage = (await get(archivePath + "/records")).records.find(item => item.sha256);
    return !!archiveImage;
  }).toBe(true);
  const archiveJpeg = () => get(archivePath + "/image?frame_id=" + encodeURIComponent(archiveImage.frame_id), "body");
  expect(digest(await archiveJpeg())).toBe(archiveImage.sha256);
  filling = true;
  run.mountedStorage = probe("fill");
  expect(run.mountedStorage.error).toBe("ENOSPC");
  await expect.poll(async () => (await overview()).error).toMatch(/full|space/i);
  await expect(tools.getByRole("alert")).toContainText(/full|space/i);
  await expect.poll(painted).not.toBe(firstPaint);
  const during = await overview();
  run.during = { recording: during, cameraBefore: firstPaint, cameraAfter: await painted(),
    originalJpeg: digest(await get("/recordings/" + original + "/frames/0", "body")) };
  await picture("recording-filesystem-full");
  await save();
  expect(run.during.originalJpeg).toBe(originalJpeg);

  step = "attempt Capture from the camera tools while full";
  const failedCapture = await pressCapturingResponse(tools, "Capture", "/captures");
  const banner = page.getByRole("status").filter({ hasText: /storage|space/i });
  await expect(banner).toBeVisible();
  const afterCapture = await overview();
  run.capture = { ...failedCapture, message: await banner.textContent(), sessions: afterCapture.sessions.length };
  await picture("capture-filesystem-full");
  await save();
  expect(failedCapture.status).toBeGreaterThanOrEqual(400);
  expect(afterCapture.sessions.length).toBe(during.sessions.length);

  step = "verify Telemetry stayed live during the shared filesystem failure";
  await page.keyboard.press("Escape");
  await button(page, "Telemetry").click();
  await expect(telemetry.getByRole("alert")).toContainText("Recording unavailable; Live is independent.");
  const liveLabel = telemetry.locator(".telemetry-state");
  await expect(liveLabel).toContainText(/\d+ ms · Current/);
  const firstDisplayedSample = Number(await liveLabel.getAttribute("data-sample-ns"));
  expect(firstDisplayedSample).toBeGreaterThan(0);
  const liveBefore = await live();
  let duringLive;
  await expect.poll(async () => {
    duringLive = await live();
    return duringLive.current.camera.frame_id;
  }).not.toBe(liveBefore.current.camera.frame_id);
  expect(duringLive.stream_id).toBe(liveBefore.stream_id);
  expect(duringLive.live_error).toBeNull();
  const overviewReply = await context.request.get(operator + "/api/telemetry");
  const historyStatus = overviewReply.status();
  const currentArchive = await overviewReply.json();
  await overviewReply.dispose();
  expect([200, 503]).toContain(historyStatus);
  run.telemetryDuring = {
    archive, archiveError: duringLive.archive_error, stream: duringLive.stream_id,
    firstFrame: liveBefore.current.camera.frame_id, lastFrame: duringLive.current.camera.frame_id,
    historyStatus, observedSession: currentArchive.sessions?.find(item => item.id === archive)?.status,
    finalizing: duringLive.finalizing_id,
  };
  if (run.telemetryDuring.observedSession === "recording") {
    expect(currentArchive.finalizing_id).toBe(archive);
    await expect(telemetry.getByRole("option", { name: /Finalizing archive/ })).toBeAttached();
  }
  if (historyStatus === 503) expect(duringLive.finalizing_id).toBe(archive);
  await expect.poll(async () => Number(await liveLabel.getAttribute("data-sample-ns")))
    .toBeGreaterThan(firstDisplayedSample);
  await expect(liveLabel).toContainText(/\d+ ms · Current/);
  run.telemetryDuring.displayed = {
    firstSampleNs: firstDisplayedSample,
    lastSampleNs: Number(await liveLabel.getAttribute("data-sample-ns")),
    label: await liveLabel.textContent(),
  };
  await picture("telemetry-filesystem-full");
  await save();
  await page.keyboard.press("Escape");

  step = "release the filler and finish a new recording without a restart";
  run.released = probe("release");
  filling = false;
  await expect.poll(async () => (await detail(interrupted)).status).toBe("failed");
  const failed = await detail(interrupted);
  expect(failed.samples.map(sample => sample.frame_id))
    .toEqual(expect.arrayContaining(before.samples.map(sample => sample.frame_id)));
  const recovered = await startRecording();
  await finishRecording(recovered);
  await expect.poll(async () => (await overview()).error).toBeNull();
  run.recovery = { failed: { id: interrupted, reason: failed.reason, samples: failed.samples.length },
    recovered: { id: recovered, samples: (await detail(recovered)).samples.length } };
  await save();

  step = "reload Replay and verify the saved JPEG and export";
  await button(page, "Replay").click();
  await page.reload();
  const sessions = page.getByRole("button").filter({ hasText: "operator_finished" });
  await expect(sessions).toHaveCount(2);
  await sessions.last().click();
  expect(digest(await exportCurrent(original, "recording-after-full.json"))).toBe(originalExport);
  expect(digest(await get("/recordings/" + original + "/frames/0", "body"))).toBe(originalJpeg);
  expect((await state()).control.armed).toBe(false);
  await picture("recording-recovered");
  run.integrity = probe("snapshot");
  expect(run.integrity.integrity).toBe("ok");
  run.original.verifiedAfterRecovery = true;
  await save();

  step = "restart the archive through Admin and inspect the previous session";
  const dashboard = await context.newPage();
  await dashboard.goto(admin);
  await dashboard.getByLabel("Admin access code").fill(credential("admin-access-code.txt"));
  await button(dashboard, "Open administration").click();
  const module = dashboard.locator(".module-row").filter({ hasText: "psutil and MCAP" });
  await module.locator("summary").click();
  const [started] = await Promise.all([
    dashboard.waitForResponse(r => r.url() === admin + "/api/modules/telemetry/start" && r.request().method() === "POST"),
    button(module, "Start recording").click(),
  ]);
  expect(started.status()).toBe(200);
  const archived = await archiveOverview();
  const recoveredArchive = archived.active_id;
  const previousArchive = archived.sessions.find(item => item.id === archive);
  run.telemetryRecovered = { previousArchive, recoveredArchive, jpegSha: digest(await archiveJpeg()), live: (await live()).stream_id };
  await save();
  expect(recoveredArchive).toBeTruthy();
  expect(recoveredArchive).not.toBe(archive);
  expect(run.telemetryRecovered.jpegSha).toBe(archiveImage.sha256);
  expect(run.telemetryRecovered.live).toBe(duringLive.stream_id);
  expect(previousArchive.status).toBe("failed");
  expect(previousArchive.ended_ns).toBeLessThan(duringLive.server_ns);
  expect(archived.finalizing_id).toBeNull();

  step = "check that the Capture message identifies the storage failure";
  expect(run.capture.status).toBe(507);
  expect(run.capture.body.error.code).toBe("RECORDING_FILESYSTEM_FULL");
  expect(run.recovery.failed.reason).toBe(run.capture.body.error.code);
  expect(run.capture.message).toMatch(/full|space/i);
} catch (error) {
  run.failure = { step, message: String(error) };
  await picture("recording-storage-failure").catch(() => {});
  await save();
  throw error;
} finally {
  if (filling) probe("release");
  if (!run.integrity) {
    run.integrity = probe("snapshot");
    await save();
  }
  await browser.close();
}
