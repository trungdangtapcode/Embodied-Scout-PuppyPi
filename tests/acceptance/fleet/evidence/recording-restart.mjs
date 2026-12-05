import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { runSimulatorAction } from "../support/admin.mjs";
import { adminUrl, artifacts, button, chromium, credential, expect, operatorUrl } from "../support/browser.mjs";
import { forwardTravelCm } from "../support/measured-motion.mjs";
import { writeFleetReport } from "../support/report.mjs";

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const operator = await browser.newPage({ viewport: { width: 1200, height: 720 }, acceptDownloads: true });
const admin = await browser.newPage({ viewport: { width: 1200, height: 720 } });
const tools = operator.getByRole("dialog", { name: "Camera tools" });
const arm = button(operator, "Arm controls");
const row = admin.getByRole("article", { name: "PuppyPi Bravo" });
const api = operatorUrl + "/api/robots/";
const report = {};
let step = "pair and record the original Bravo source";
let pointerHeld = false;

async function readJson(page, url) {
  const response = await page.request.get(url, { timeout: 4000 });
  try {
    expect(response.ok()).toBe(true);
    return await response.json();
  } finally {
    await response.dispose();
  }
}
const state = (id = "bravo") => readJson(operator, api + id + "/state");
const session = frameId => frameId.split(":")[0];
const sdk = robot => robot.simulation?.backend_status?.latest_sdk_target;

async function jpeg(recordingUrl, ordinal) {
  const response = await operator.request.get(recordingUrl + "/frames/" + ordinal, { timeout: 4000 });
  try {
    return {
      status: response.status(),
      sha256: response.ok() ? createHash("sha256").update(await response.body()).digest("hex") : null,
      error: response.ok() ? null : (await response.json()).error.code,
    };
  } finally {
    await response.dispose();
  }
}

async function openTools() {
  if (!await tools.isVisible()) await button(operator, "Camera tools").click();
  await expect(tools).toBeVisible();
}

try {
  await operator.goto(operatorUrl);
  await operator.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(operator, "Open Field Console").click();
  await operator.getByRole("combobox", { name: "Select robot" }).selectOption("bravo");
  await operator.waitForURL(operatorUrl + "/robots/bravo");
  await button(operator, "Drive").click();
  await expect(arm).toBeEnabled();
  await admin.goto(adminUrl);
  await admin.getByLabel("Admin access code").fill(credential("scout-admin", "admin-access-code.txt"));
  await button(admin, "Open administration").click();
  await expect(row.getByRole("status")).toHaveText("Ready");
  const before = await state();
  const peers = await Promise.all(["alpha", "charlie"].map(async id => [id, (await state(id)).camera.frame_id]));

  await openTools();
  const recordingList = api + "bravo/recordings";
  const created = operator.waitForResponse(reply =>
    reply.url() === recordingList && reply.request().method() === "POST");
  await button(tools, "Record session").click();
  const reply = await created;
  expect(reply.status()).toBe(201);
  const { id } = await reply.json();
  const recordingUrl = recordingList + "/" + id;
  const detail = () => readJson(operator, recordingUrl);
  let first;
  await expect.poll(async () => {
    first = (await detail()).samples.find(sample => sample.has_image);
    return first?.frame_id;
  }).toBeTruthy();
  expect(session(first.frame_id)).toBe(session(before.camera.frame_id));
  const original = await jpeg(recordingUrl, first.ordinal);
  expect(original.status).toBe(200);
  await operator.keyboard.press("Escape");

  step = "stop the actual simulator and observe recorder samples while disconnected";
  const stop = await runSimulatorAction(admin, row, "bravo", "stop");
  expect(stop.stop.sdk.request_id).toBe(stop.stop.request_id);
  await expect.poll(async () => (await state()).connected).toBe(false);
  await expect(arm).toBeDisabled();
  await openTools();
  await expect(button(tools, "Capture")).toBeDisabled();
  await expect(button(tools, "Finish recording")).toBeEnabled();
  await operator.keyboard.press("Escape");
  const offlineStart = (await detail()).samples.length;
  let offline;
  await expect.poll(async () => {
    offline = await detail();
    return offline.samples.length - offlineStart;
  }).toBeGreaterThanOrEqual(3);
  expect(offline.status).toBe("recording");
  expect((await state()).connected).toBe(false);
  const gap = offline.samples[offlineStart + 1];
  report.offline = { stop, samples: offline.samples.slice(offlineStart), image: await jpeg(recordingUrl, gap.ordinal) };

  step = "start Bravo, confirm fresh sources and explicitly resume Drive";
  const start = await runSimulatorAction(admin, row, "bravo", "start");
  await expect(arm).toBeEnabled();
  const current = await state();
  expect(current.control.armed).toBe(false);
  expect(session(current.camera.frame_id)).not.toBe(session(before.camera.frame_id));
  expect(sdk(current)?.session).not.toBe(sdk(before)?.session);
  for (const [peer, frame] of peers) {
    const after = (await state(peer)).camera.frame_id;
    expect(session(after)).toBe(session(frame));
    expect(after).not.toBe(frame);
  }
  let recoveredSample;
  await expect.poll(async () => {
    recoveredSample = (await detail()).samples.find(sample =>
      sample.has_image && session(sample.frame_id) === session(current.camera.frame_id));
    return recoveredSample?.frame_id;
  }).toBeTruthy();
  await operator.bringToFront();
  await operator.getByRole("slider", { name: "Joystick speed" }).fill("16");
  await arm.click();
  const forward = button(operator, "Forward");
  await expect(forward).toBeEnabled();
  const origin = (await state()).telemetry.measured_pose.pose;
  await forward.hover();
  await operator.mouse.down();
  pointerHeld = true;
  let distance;
  await expect.poll(async () => {
    const measured = (await state()).telemetry.measured_pose;
    distance = measured?.fresh ? forwardTravelCm(origin, measured.pose) : 0;
    return distance;
  }).toBeGreaterThan(1);
  await operator.mouse.up();
  pointerHeld = false;
  await button(operator, "STOP").click();
  await expect.poll(async () => {
    const control = (await state()).control;
    return !control.armed && control.stop_acknowledged;
  }).toBe(true);
  report.recovery = { start, forward_cm: distance, camera: current.camera.frame_id, sdk: sdk(current) };

  step = "finish the recording and scrub before, during and after the outage";
  await openTools();
  await button(tools, "Finish recording").click();
  await expect.poll(async () => (await detail()).status).toBe("completed");
  await operator.keyboard.press("Escape");
  await button(operator, "Replay").click();
  const timeline = operator.getByRole("slider", { name: "Replay sample" });
  const image = operator.getByAltText("Recorded source frame");
  const gapNotice = operator.getByText("Camera disconnected at this sample.");
  const select = ordinal => timeline.fill(String(ordinal));
  const expectImage = async ordinal => {
    await expect(image).toHaveAttribute("data-source-url", new URL(recordingUrl).pathname + "/frames/" + ordinal);
    await expect.poll(() => image.evaluate(node => node.naturalWidth)).toBeGreaterThan(0);
  };
  const scrubberY = () => timeline.evaluate(node => node.offsetTop);
  await select(first.ordinal);
  await expectImage(first.ordinal);
  const beforeGapY = await scrubberY();
  await select(gap.ordinal);
  // Let the actual Replay request settle, including on the unrepaired build.
  if (gap.frame_id) {
    await expectImage(gap.ordinal);
  } else {
    await expect(gapNotice).toBeVisible();
    await expect(image).toHaveCount(0);
  }
  report.replayed_outage = {
    image: await image.evaluateAll(nodes => nodes[0]?.getAttribute("data-source-url") ?? null),
    scrubber_y_before_px: beforeGapY,
    scrubber_y_at_gap_px: await scrubberY(),
  };
  await operator.screenshot({ path: join(artifacts, "recording-restart-gap.png") });
  await select(recoveredSample.ordinal);
  await expectImage(recoveredSample.ordinal);
  report.replayed_outage.scrubber_y_after_px = await scrubberY();
  expect(await jpeg(recordingUrl, first.ordinal)).toEqual(original);

  step = "verify exact evidence in the browser export and expose the outage in Replay";
  const download = operator.waitForEvent("download");
  await operator.getByRole("link", { name: "Export metadata" }).click();
  const downloaded = await download;
  const output = join(artifacts, "recording-restart-export.json");
  await downloaded.saveAs(output);
  const exported = JSON.parse(await readFile(output, "utf8"));
  expect(exported.samples.find(sample => sample.ordinal === first.ordinal).frame_id).toBe(first.frame_id);
  expect(exported.samples.find(sample => sample.ordinal === recoveredSample.ordinal).frame_id).toBe(recoveredSample.frame_id);
  expect(offline.samples.slice(offlineStart).every(sample =>
    !sample.frame_id && !sample.has_image && sample.camera_error === "CAMERA_DISCONNECTED")).toBe(true);
  expect(report.offline.image).toEqual({ status: 404, sha256: null, error: "RECORDING_IMAGE_NOT_FOUND" });
  expect(report.replayed_outage.image).toBeNull();
  expect(Math.abs(report.replayed_outage.scrubber_y_at_gap_px - beforeGapY)).toBeLessThan(1);
  expect(Math.abs(report.replayed_outage.scrubber_y_after_px - beforeGapY)).toBeLessThan(1);
  expect(exported.samples.find(sample => sample.ordinal === gap.ordinal)).toMatchObject({ camera_error: gap.camera_error });

  step = "scrub the same recording in phone landscape without moving the controls";
  await operator.setViewportSize({ width: 844, height: 390 });
  await select(first.ordinal);
  await expectImage(first.ordinal);
  const compactBefore = await scrubberY();
  await select(gap.ordinal);
  await expect(gapNotice).toBeVisible();
  await expect(image).toHaveCount(0);
  const compactGap = await scrubberY();
  await operator.screenshot({ path: join(artifacts, "recording-restart-gap-landscape.png") });
  await select(recoveredSample.ordinal);
  await expectImage(recoveredSample.ordinal);
  const compactAfter = await scrubberY();
  report.landscape = { viewport: "844x390", scrubber_y_px: [compactBefore, compactGap, compactAfter] };
  expect(compactGap).toBe(compactBefore);
  expect(compactAfter).toBe(compactBefore);
  report.status = "PASS";
} catch (error) {
  report.failure = { step, message: String(error) };
  await operator.screenshot({ path: join(artifacts, "recording-restart-failure.png") }).catch(() => {});
  throw error;
} finally {
  if (pointerHeld) await operator.mouse.up().catch(() => {});
  await writeFleetReport(join(artifacts, "recording-restart.json"), report);
  await browser.close();
}
