import { execFile } from "node:child_process";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { dirname } from "node:path";
import { promisify } from "node:util";
import { chromium, expect } from "../../../web/node_modules/@playwright/test/index.mjs";
import { previewTarget, targetBoxFromEnvironment } from "./target-preview.mjs";

const env = process.env;
const base = env.PUPPYPI_HANDOFF_URL;
const output = env.PUPPYPI_HANDOFF_RUN;
const manifestPath = env.PUPPYPI_TRACKING_MANIFEST;
const targetBox = targetBoxFromEnvironment();
if (new URL(base).hostname !== "127.0.0.1" || !output || !manifestPath) {
  throw new Error("A loopback host and its isolated run manifest are required.");
}
const docker = promisify(execFile);
const manifest = JSON.parse(await readFile(manifestPath, "utf8"));
const { stdout: inspection } = await docker("docker", ["inspect", "--type", "container", manifest.container_name]);
const [gazebo] = JSON.parse(inspection);
if (gazebo.Image !== manifest.image_id ||
    !gazebo.Mounts.some(mount => mount.Destination === "/session" && mount.Source === dirname(manifestPath))) {
  throw new Error("The simulator container must belong to this acceptance run.");
}
const inGazebo = (...args) => docker("docker", ["exec", gazebo.Id, ...args], { timeout: 5000 });
let pid;
const signal = name => inGazebo("kill", "-" + name, pid);

await mkdir(output, { recursive: true });
const browser = await chromium.launch({ args: ["--disable-gpu"] });
const page = await browser.newPage({ viewport: { width: 900, height: 420 }, hasTouch: true });
const report = { scope: "Native Gazebo and original CPU worker", gazebo: gazebo.Name, page_errors: [] };
page.on("pageerror", error => report.page_errors.push(error.message));
const button = name => page.getByRole("button", { name, exact: true });
const cameraImage = page.getByAltText("Robot camera view");
const shot = name => page.screenshot({ path: output + "/" + name + ".png" });
async function read(path) {
  const response = await page.request.get(base + "/api" + path, { timeout: 5000 });
  try {
    expect(response.status()).toBe(200);
    return await response.json();
  } finally {
    await response.dispose();
  }
}
const state = () => read("/state");
const session = id => read("/tracking/sessions/" + id);

let step = "approve a real SAM preview";
let resumeRequired = false;
try {
  const paired = await page.request.post(base + "/api/session", {
    data: { token: (await readFile(env.PUPPYPI_HANDOFF_PAIRING_FILE, "utf8")).trim() },
  });
  expect(paired.ok()).toBe(true);
  await page.goto(base);
  await cameraImage.waitFor();
  await expect.poll(async () => (await state()).camera.fresh, { timeout: 20000 }).toBe(true);
  const { stdout: pidOutput } = await inGazebo("pidof", "gzserver");
  pid = pidOutput.trim();
  if (!/^\d+$/.test(pid)) throw new Error("Expected exactly one original Gazebo server.");
  report.gzserver_pid = Number(pid);
  const start = await state();
  expect(start.mode).toBe("simulation");
  expect(start.control.armed).toBe(false);
  await expect.poll(async () => {
    const tracking = await read("/tracking");
    return tracking.worker?.alive && tracking.profile_version === 3 && tracking.device === "cpu";
  }, { timeout: 20000 }).toBe(true);
  await button("Observe").click();
  step = "stall the browser status read and recover on the same page";
  const statusUrl = base + "/api/tracking";
  const release = Promise.withResolvers();
  const stalledRead = async route => {
    await release.promise;
    await route.continue().catch(() => {});
  };
  await page.route(statusUrl, stalledRead);
  try {
    const started = Date.now();
    await button("Track target").click();
    const notice = page.getByRole("status").filter({ hasText: "Tracking status request timed out." });
    await expect(notice).toBeVisible({ timeout: 5000 });
    report.status_timeout = { text: await notice.innerText(), elapsed_ms: Date.now() - started };
    expect((await read("/tracking")).worker.alive).toBe(true);
    await shot("status-timeout");
  } finally {
    await page.unroute(statusUrl, stalledRead);
    release.resolve();
  }
  await expect(button("Select target")).toBeEnabled();
  report.status_timeout.recovered_without_reload = true;

  step = "approve a real SAM preview";
  report.first = await previewTarget(page, base, targetBox, session);

  step = "wait for the first live Cutie observation";
  await button("Track this object").click();
  const id = report.first.id;
  await expect.poll(async () => {
    const current = await session(id);
    report.before_interruption = current;
    return current.status === "running" && current.observations.some(o => o.stream_phase_after === "live");
  }, { timeout: 5000, intervals: [30, 50, 100] }).toBe(true);

  step = "suspend Gazebo and inspect the resulting fault";
  resumeRequired = true;
  report.suspend_started_at = new Date().toISOString();
  await signal("STOP");
  report.suspend_acknowledged_at = new Date().toISOString();
  await expect.poll(async () => {
    report.terminal = await session(id);
    return report.terminal.status;
  }).toBe("failed");
  const fault = report.terminal;
  let measurement;
  if (fault.error_code === "TRACKING_FRAME_GAP") {
    measurement = fault.frame_gap;
    expect(measurement.reason).toBe("no_pending_source");
    expect(measurement.limit_s).toBe(fault.temporal_contract.steady_gap_s);
  } else {
    // A pending frame can already be in the original model at suspension.
    // The age guard can win the race before the worker checks for another frame.
    expect(fault.error_code).toBe("TRACKING_RESULT_STALE");
    expect(fault.latest.stale).toBe(true);
    measurement = fault.result_age;
    expect(measurement.limit_s).toBe(fault.temporal_contract.max_result_age_s);
  }
  expect(measurement.observed_s).toBeGreaterThan(measurement.limit_s);
  const alert = page.getByRole("alert").filter({ hasText: fault.error_code });
  for (const seconds of [measurement.observed_s, measurement.limit_s]) {
    await expect(alert).toContainText(`${Math.round(seconds * 1000)} ms`);
  }
  await expect(alert).toBeInViewport({ ratio: 1 });
  await expect(button("New target")).toBeInViewport({ ratio: 1 });
  report.operator_fault = await alert.innerText();
  report.fault_bounds = await alert.boundingBox();
  await expect(page.getByText("Historical evidence", { exact: true })).toBeVisible();
  const evidence = page.getByRole("region", { name: "Paired tracking evidence" });
  report.displayed_pair = {
    frame_id: await evidence.getAttribute("data-frame-id"),
    image_sha: await evidence.getAttribute("data-image-sha"),
    mask_sha: await evidence.getAttribute("data-mask-sha"),
  };
  expect(fault.observations.some(o =>
    o.frame_id === report.displayed_pair.frame_id &&
    o.image_sha === report.displayed_pair.image_sha &&
    o.mask_sha === report.displayed_pair.mask_sha,
  )).toBe(true);
  await shot("camera-gap");

  step = "choose a new target while the camera is stale";
  await expect.poll(async () => (await state()).camera.fresh).toBe(false);
  report.paused_camera = (await state()).camera;
  await button("New target").click();
  await expect(button("Select target")).toBeInViewport({ ratio: 1 });
  await expect(button("Select target")).toBeDisabled();
  const liveSource = page.locator(".tracking-live-source");
  await expect(liveSource).toContainText(/Waiting for camera…|Wait for a fresh displayed image\./);
  await expect(liveSource).not.toContainText("Live camera · select a target to begin");
  await shot("selection-while-stale");

  step = "resume Gazebo, select a fresh frame and stop its preview";
  await signal("CONT");
  resumeRequired = false;
  report.resumed_at = new Date().toISOString();
  await expect(cameraImage).toBeVisible({ timeout: 10000 });
  await expect(liveSource).toContainText("Live camera · select a target to begin");
  await expect(button("Select target")).toBeInViewport({ ratio: 1 });
  await expect(button("Select target")).toBeEnabled();
  report.second = await previewTarget(page, base, targetBox, session);
  expect(report.second.id).not.toBe(id);
  expect(report.second.anchor.frame_id).not.toBe(report.first.anchor.frame_id);
  expect(report.second.anchor.capture_unix_ms).toBeGreaterThan(Date.parse(report.paused_camera.captured_at));
  await shot("preview-after-camera-resume");
  await button("Stop tracking").click();
  await expect.poll(async () => (await session(report.second.id)).status).toBe("stopped");
  expect((await session(id)).status).toBe("failed");
  const end = await state();
  expect(end.control.armed).toBe(false);
  expect(end.control.stop_acknowledged).toBe(true);
  expect(report.page_errors).toHaveLength(0);
  report.end = { second_session_status: "stopped", control_armed: false, zero_acknowledged: true };
} catch (error) {
  report.failure = { step, message: String(error) };
  await shot("failure").catch(() => {});
  throw error;
} finally {
  try {
    if (resumeRequired) await signal("CONT");
  } finally {
    await writeFile(output + "/camera-gap.json", JSON.stringify(report, null, 2) + "\n");
    await browser.close();
  }
}
