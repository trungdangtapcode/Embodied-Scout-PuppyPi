import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import { chromium, expect, adminUrl, artifacts, button, credential, env, operatorUrl } from "../support/browser.mjs";
import { forwardPoseSample, forwardTravelCm, measuredForwardOverlap, minimumForwardTravelCm } from "../support/measured-motion.mjs";
import { writeFleetReport } from "../support/report.mjs";

const browsers = await Promise.all([chromium.launch({args: ["--disable-gpu"]}),
  chromium.launch({args: ["--disable-gpu"]})]);
const viewport = { width: 1180, height: 680 };
const driver = await browsers[0].newPage({ viewport });
const observer = await browsers[1].newPage({ viewport });
const admin = await browsers[1].newPage({ viewport });
const archive = await browsers[1].newPage({ viewport });
const report = { stages: [] };
const save = () => writeFleetReport(artifacts + "/workload-isolation.json", report);
let step;

await observer.addInitScript(() => {
  window.trackedPaints = [];
  addEventListener("puppypi-tracking-painted", event => {
    if (event.detail.observation_state === "tracked_unverified" && window.trackedPaints.length < 64) {
      window.trackedPaints.push(event.detail);
    }
  });
});

async function read(pending) {
  const response = await pending;
  try {
    if (!response.ok()) throw new Error("HTTP " + response.status() + ": " + await response.text());
    return await response.json();
  } finally {
    await response.dispose?.();
  }
}

const path = (id, suffix) => operatorUrl + "/api/robots/" + id + suffix;
const state = id => read(driver.request.get(path(id, "/state")));
const tracking = id => read(observer.request.get(path("bravo", "/tracking/sessions/" + id)));
const telemetry = () => read(archive.request.get(path("charlie", "/telemetry")));
const imageRows = async id => (await read(archive.request.get(
  path("charlie", "/telemetry/sessions/" + id + "/records?tail=true&limit=100"),
))).records.filter(row => row.frame_id && row.sha256);
async function archiveDuringInference(recording, observation) {
  const filters = new URLSearchParams({
    kind: "host",
    start_ns: String(Math.ceil(observation.inference_started_unix_ms * 1_000_000)),
    end_ns: String(Math.floor(observation.inference_finished_unix_ms * 1_000_000)),
  });
  const result = await read(archive.request.get(path(
    "charlie", `/telemetry/sessions/${recording}/records?${filters}`,
  )));
  return result.records;
}
const idOfCamera = frameId => frameId.split(":")[0];
const count = result => result.simulation.backend_status.latest_sdk_target.command_count;
const stopCount = result => result.simulation.backend_status.latest_sdk_target.stop_count;
const peers = () => Promise.all(["alpha", "bravo", "charlie"].map(state));
const speed = value => value.control.command.vx_cm_s;
const pose = value => value.telemetry.measured_pose?.fresh ? value.telemetry.measured_pose.pose : null;

const samePaint = (record, paint) =>
  record.frame_id === paint.frame_id && record.sequence === paint.sequence &&
  record.image_sha === paint.image_sha && record.mask_sha === paint.mask_sha;
const tracked = observation =>
  observation.source === "actual_original_cutie_inference" &&
  observation.observation_state === "tracked_unverified" && observation.foreground_pixels > 0;

async function pair(page, id) {
  await page.goto(operatorUrl);
  await page.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(page, "Open Field Console").click();
  await page.getByRole("combobox", { name: "Select robot" }).selectOption(id);
  await page.waitForURL(operatorUrl + "/robots/" + id);
}

async function duringDrive(action) {
  await driver.bringToFront();
  await button(driver, "Arm controls").click();
  const forward = button(driver, "Forward");
  await expect(forward).toBeEnabled();
  await forward.hover();
  let before;
  await expect.poll(async () => Boolean(pose(before = await state("alpha")))).toBe(true);
  const started = Date.now();
  await driver.mouse.down();
  let releasedAt;
  let releaseRequest;
  const release = () => releaseRequest ??= driver.mouse.up().then(() => { releasedAt = Date.now(); });
  const timer = setTimeout(() => release().catch(() => {}), 2200);
  let moving;
  let movingAt;
  let stopped;
  let result;
  const sample = { started, before };
  report.driveGestures ??= [];
  report.driveGestures.push(sample);
  try {
    await expect.poll(async () => {
      moving = await state("alpha");
      return speed(moving) > 0 && count(moving) > count(before) &&
        !!pose(moving) && forwardTravelCm(pose(before), pose(moving)) > minimumForwardTravelCm;
    }, { intervals: [50, 80, 120], timeout: 1900 }).toBe(true);
    movingAt = Date.now();
    result = await action();
  } finally {
    clearTimeout(timer);
    await release();
    await button(driver, "STOP").click();
    await expect.poll(async () => {
      stopped = await state("alpha");
      return !stopped.control.armed && stopped.control.stop_acknowledged && speed(stopped) === 0 &&
        stopped.control.last_ack_at !== before.control.last_ack_at && stopCount(stopped) > stopCount(before);
    }, { intervals: [50, 80, 120], timeout: 5000 }).toBe(true);
    Object.assign(sample, { movingAt, releasedAt, moving, stopped,
      movedCm: pose(moving) ? forwardTravelCm(pose(before), pose(moving)) : null });
  }
  return { ...result, movingAt, releasedAt, startedAt: started, firstMovingPose: forwardPoseSample(moving) };
}

try {
  step = "verify the SQLite mode configured for all three real evidence stores";
  const deployment = JSON.parse(await readFile(artifacts + "/deployment-fingerprints.json", "utf8"));
  const mode = (env.PUPPYPI_EVIDENCE_WAL || "1") === "1" ? "wal" : "delete";
  report.storage = { sqlite: deployment.sqlite, evidenceDatabases: deployment.evidence_databases };
  for (const robot of ["alpha", "bravo", "charlie"]) {
    expect(deployment.evidence_databases[robot + "/assistant.sqlite3"]).toEqual({
      journal_mode: mode,
      synchronous: 2,
    });
  }
  step = "pair separate operators and start the actual tracking worker on Bravo";
  await pair(driver, "alpha");
  await button(driver, "Drive").click();
  await expect(button(driver, "Arm controls")).toBeEnabled();
  await driver.getByRole("slider", { name: "Joystick speed" }).fill("16");
  await pair(observer, "bravo");
  await button(observer, "Observe").click();
  await button(observer, "Track target").click();
  await pair(archive, "charlie");
  await button(archive, "Telemetry").click();
  const recording = (await telemetry()).active_id;
  expect(recording).toBeTruthy();
  const initialImages = await imageRows(recording);
  expect(initialImages.length).toBeGreaterThan(0);
  const initialImage = initialImages.at(-1);
  const before = await peers();
  expect(new Set(before.map(row => idOfCamera(row.camera.frame_id))).size).toBe(3);

  await admin.goto(adminUrl);
  await admin.getByLabel("Admin access code").fill(credential("scout-admin", "admin-access-code.txt"));
  await button(admin, "Open administration").click();
  await button(admin.getByRole("article", { name: "PuppyPi Bravo", exact: true }), "Modules").click();
  const workerRow = admin.locator(".module-row").filter({ hasText: "Interactive tracking" });
  const workerDetails = workerRow.locator("details");
  await expect(workerDetails).not.toHaveAttribute("open", "");
  await button(workerRow, "Start worker").click();
  await expect(workerRow.locator(".module-runtime")).toHaveText("Ready", { timeout: 45000 });
  await expect(workerDetails).not.toHaveAttribute("open", "");
  const overview = await read(observer.request.get(path("bravo", "/tracking")));
  expect(overview.worker?.alive).toBe(true);
  report.worker = overview.worker;
  const worker = "/proc/" + overview.worker.pid;
  const workerStatus = await readFile(worker + "/status", "utf8");
  expect(workerStatus.match(/^PPid:\s+(\d+)$/m)?.[1]).toBe(process.env.SCOUT_TEST_REGISTRATION_PID);
  const workerCommand = (await readFile(worker + "/cmdline", "utf8")).split("\0");
  expect(workerCommand).toContain("teach_and_find.tracking.worker");
  await save();

  step = "submit a genuine Bravo SAM preview during Alpha movement";
  await observer.bringToFront();
  const pinnedResponse = observer.waitForResponse(reply => reply.url() === path("bravo", "/tracking/anchors"));
  await button(observer, "Select target").click();
  const pinned = await read(pinnedResponse);
  await observer.getByText("Keyboard box input", { exact: true }).click();
  for (const [label, fraction, dimension] of [
    ["left", .58, pinned.anchor.width], ["top", .245, pinned.anchor.height],
    ["right", .82, pinned.anchor.width], ["bottom", .595, pinned.anchor.height],
  ]) {
    await observer.getByLabel("Target box " + label, { exact: true }).fill(String(Math.round(fraction * dimension)));
  }
  const preview = await duringDrive(async () => {
    const response = observer.waitForResponse(reply => reply.url() ===
      path("bravo", "/tracking/sessions/" + pinned.id + "/prompts"));
    await button(observer, "Preview model mask").click();
    const receipt = await response;
    const submittedAt = receipt.request().timing().startTime;
    const accepted = await read(receipt);
    const alpha = await state("alpha");
    expect(accepted.status).toBe("preview_pending");
    expect(speed(alpha)).toBeGreaterThan(0);
    expect(count(alpha)).toBeGreaterThan(count(before[0]));
    return { accepted, submittedAt, alpha };
  });
  expect(preview.submittedAt).toBeLessThan(preview.releasedAt);
  report.stages.push({ step, preview });
  await save();
  await expect(button(observer, "Track this object")).toBeEnabled({ timeout: 20000 });
  const model = await tracking(pinned.id);
  expect(model.preview.provenance.method).toBe("original_sam21_tiny_and_original_cutie_base_mega");
  expect(model.preview.provenance.device).toBe("cpu");
  expect(model.preview.anchor_image_sha).toBe(pinned.anchor.image_sha);

  step = "approve the real preview and inspect original Cutie";
  const approval = await duringDrive(async () => {
    const response = observer.waitForResponse(reply => reply.url() ===
      path("bravo", "/tracking/sessions/" + pinned.id + "/start"));
    await button(observer, "Track this object").click();
    const receipt = await response;
    const submittedAt = receipt.request().timing().startTime;
    const accepted = await read(receipt);
    let outcome;
    const alphaPoses = [];
    await expect.poll(async () => {
      outcome = await tracking(pinned.id);
      const sample = forwardPoseSample(await state("alpha"));
      if (sample && sample.receivedAtMs !== alphaPoses.at(-1)?.receivedAtMs) alphaPoses.push(sample);
      return (sample && outcome.observations.some(row =>
        tracked(row) && sample.receivedAtMs >= row.inference_finished_unix_ms)) ||
        ["failed", "interrupted", "stopped"].includes(outcome.status);
    }, { intervals: [75, 125, 200], timeout: 18000 }).toBe(true);
    return { accepted, submittedAt, outcome, alphaPoses };
  });
  expect(approval.submittedAt).toBeLessThan(approval.releasedAt);
  const { outcome } = approval;
  const samples = [approval.firstMovingPose, ...approval.alphaPoses];
  const overlap = outcome.observations.filter(tracked).flatMap(observation => {
    const motion = measuredForwardOverlap(samples, observation, approval);
    return motion ? [{ observation, motion }] : [];
  });
  let painted = null;
  if (outcome.observations.some(tracked)) {
    const eligible = overlap.length ? overlap.map(item => item.observation) : outcome.observations.filter(tracked);
    await expect.poll(async () => {
      const paints = await observer.evaluate(() => window.trackedPaints);
      painted = paints.find(paint => eligible.some(record => samePaint(record, paint))) ?? null;
      return painted !== null;
    }).toBe(true);
  }
  report.stages.push({ step, approval, painted, measuredMotion: overlap.map(({ observation, motion }) => ({
    frame_id: observation.frame_id, ...motion,
  })) });
  await observer.screenshot({ path: artifacts + "/workload-tracking-result.png" });
  await save();

  step = "stop only Bravo's owner while Alpha moves and Charlie keeps recording";
  await admin.bringToFront();
  await expect(workerDetails).not.toHaveAttribute("open", "");
  const stop = await duringDrive(async () => {
    const response = admin.waitForResponse(reply => reply.url().endsWith("/bravo/modules/tracking/stop"));
    const alpha = await state("alpha");
    expect(speed(alpha)).toBeGreaterThan(0);
    await button(workerRow, "Stop worker").click();
    const receipt = await response;
    return { alpha, submittedAt: receipt.request().timing().startTime, receipt: await read(receipt) };
  });
  expect(stop.submittedAt).toBeLessThan(stop.releasedAt);
  await expect(workerRow.locator(".module-runtime")).toHaveText("Off");
  await expect(workerDetails).not.toHaveAttribute("open", "");
  const terminal = await tracking(pinned.id);
  expect(["failed", "interrupted", "stopped"]).toContain(terminal.status);
  expect(terminal.stream.phase).toBe("closed");
  expect(terminal.stream.pending).toBe(0);
  await expect.poll(async () => (await read(observer.request.get(path("bravo", "/tracking")))).worker?.alive ?? false)
    .toBe(false);
  await expect.poll(async () => {
    const command = await readFile(worker + "/cmdline", "utf8").catch(error => {
      if (error.code === "ENOENT") return "";
      throw error;
    });
    return command.includes("tracking");
  }).toBe(false);
  const after = await peers();
  for (const [index, row] of after.entries()) {
    expect(idOfCamera(row.camera.frame_id)).toBe(idOfCamera(before[index].camera.frame_id));
    expect(row.camera.frame_id).not.toBe(before[index].camera.frame_id);
    expect(row.control.armed).toBe(false);
  }
  expect(count(after[1])).toBe(count(before[1]));
  expect(count(after[2])).toBe(count(before[2]));

  step = "verify exact bytes of a later Charlie archive JPEG";
  expect((await telemetry()).active_id).toBe(recording);
  const lastImage = (await imageRows(recording)).at(-1);
  expect(lastImage.frame_id).not.toBe(initialImage.frame_id);
  expect(idOfCamera(lastImage.frame_id)).toBe(idOfCamera(before[2].camera.frame_id));
  const archived = await archive.request.get(path(
    "charlie", "/telemetry/sessions/" + recording + "/image?frame_id=" + encodeURIComponent(lastImage.frame_id),
  ));
  expect(archived.ok()).toBe(true);
  expect(createHash("sha256").update(await archived.body()).digest("hex")).toBe(lastImage.sha256);
  const motionOnPaintedFrame = painted && overlap.find(({ observation }) => samePaint(observation, painted));
  const concurrentArchive = motionOnPaintedFrame
    ? await archiveDuringInference(recording, motionOnPaintedFrame.observation)
    : [];
  report.stages.push({ step, stop, terminal, recording, firstImage: initialImage, lastImage, after, concurrentArchive });
  await admin.screenshot({ path: artifacts + "/workload-admin-final.png" });

  step = "qualify simultaneous post-initialization Cutie and Drive";
  expect(painted, "a genuine tracked Bravo image and mask must reach the browser").toBeTruthy();
  expect(motionOnPaintedFrame,
    "the painted Cutie step must be bracketed by fresh samples of Alpha moving forward").toBeTruthy();
  step = "qualify Charlie archive during the same measured Cutie step";
  const charlieCamera = idOfCamera(before[2].camera.frame_id);
  expect(concurrentArchive.some(record => record.frame_id && record.session_id === recording &&
    record.payload.camera?.frame_id === record.frame_id &&
    idOfCamera(record.frame_id) === charlieCamera),
    "Charlie must archive a sample of its own camera during the matched Cutie inference").toBe(true);
  step = "qualify Admin interruption of a still-running tracking session";
  expect(terminal.error_code, "an earlier tracking failure cannot qualify Admin interruption")
    .toBe("TRACKING_WORKER_STOPPED");
} catch (error) {
  report.failure = { step, error: String(error) };
  await driver.screenshot({ path: artifacts + "/workload-drive-failure.png" }).catch(() => {});
  await observer.screenshot({ path: artifacts + "/workload-observe-failure.png" }).catch(() => {});
  throw error;
} finally {
  await save();
  await Promise.all(browsers.map(browser => browser.close()));
}
