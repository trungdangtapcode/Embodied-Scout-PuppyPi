import { join } from "node:path";
import { setTimeout as delay } from "node:timers/promises";
import { artifacts, button, copyDriveError, credential, expect, launchBrowser, operatorUrl } from "../../support/browser.mjs";
import { forwardTravelCm } from "../../support/measured-motion.mjs";
import { writeFleetReport } from "../../support/report.mjs";
import { bindAlphaCpuCounters } from "./probes/simulator-cpu.mjs";

const browser = await launchBrowser("chromium");
const context = await browser.newContext({ viewport: { width: 900, height: 420 } });
await context.grantPermissions(["clipboard-read", "clipboard-write"], { origin: operatorUrl });
await context.addInitScript(() => addEventListener("puppypi-camera-painted", event => {
  window.lastPaintedFrame = event.detail.frame_id;
}));
const page = await context.newPage();
const arm = button(page, "Arm controls");
const report = { monitored_ms: 60000, samples: [] };
const save = () => writeFleetReport(join(artifacts, "drive-after-monitoring.json"), report);
const screenshot = name => page.screenshot({ path: join(artifacts, name + ".png") });
const sdk = state => state.simulation.backend_status.latest_sdk_target;
const session = frame => frame?.split(":")[0];
let step = "pair and open Alpha Observe";

async function read(robot = "alpha") {
  const response = await context.request.get(`${operatorUrl}/api/robots/${robot}/state`, { timeout: 2000 });
  try {
    expect(response.status()).toBe(200);
    return await response.json();
  } finally {
    await response.dispose();
  }
}

try {
  await page.goto(operatorUrl);
  await page.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(page, "Open Field Console").click();
  await page.getByRole("combobox", { name: "Select robot" }).selectOption("alpha");
  await page.waitForURL(operatorUrl + "/robots/alpha");
  await button(page, "Observe").click();
  await expect(page.getByText("Ready to observe", { exact: true })).toBeVisible();
  const peers = await Promise.all([read("bravo"), read("charlie")]);
  const initial = await read();
  const alphaCpu = await bindAlphaCpuCounters(["gazebo", "sdk"]);
  report.cpu_before_monitoring = await alphaCpu();
  let firstFault;
  const start = performance.now();
  step = "leave the real camera open for 60 seconds without command input";
  for (let target = 0; target <= report.monitored_ms; target += 2000) {
    await delay(Math.max(0, start + target - performance.now()));
    const status = await read();
    const sample = {
      elapsed_ms: performance.now() - start,
      camera: status.camera.frame_id,
      painted: await page.evaluate(() => window.lastPaintedFrame),
      fresh: status.camera.fresh,
      ready: status.simulation.ready,
      fault: status.simulation.fault,
      rpc_timeout: status.simulation.backend_status.last_rpc_timeout,
      sdk: sdk(status),
      armed: status.control.armed,
    };
    report.samples.push(sample);
    if (sample.fault && !firstFault) {
      firstFault = sample;
      await screenshot("first-idle-control-fault");
    }
    await save();
  }
  report.cpu_after_monitoring = await alphaCpu();

  step = "open Drive and confirm the controller matches the live camera";
  await button(page, "Drive").click();
  const idle = await read();
  report.before_arm = { fault: idle.simulation.fault, rpc_timeout: idle.simulation.backend_status.last_rpc_timeout };
  if (firstFault || idle.simulation.fault) {
    await expect(arm).toBeDisabled();
    report.copied = await copyDriveError(page);
    expect(report.copied).toContain(idle.simulation.fault);
    if (report.before_arm.rpc_timeout) expect(report.copied).toContain(report.before_arm.rpc_timeout.stage);
    throw Error("Simulator Drive became unavailable during ordinary monitoring");
  }
  const last = report.samples.at(-1);
  expect(last.painted).not.toBe(report.samples[0].painted);
  expect(report.samples.every(s => s.fresh && session(s.painted) === session(initial.camera.frame_id))).toBe(true);
  expect(report.samples.every(s => s.ready && !s.armed && s.sdk.session === sdk(initial).session &&
    s.sdk.command_count === sdk(initial).command_count)).toBe(true);
  await expect(arm).toBeEnabled();

  step = "arm explicitly, measure forward travel and acknowledge STOP";
  await arm.click();
  const forward = button(page, "Forward");
  await expect(forward).toBeEnabled();
  await forward.hover();
  await page.mouse.down();
  try {
    await expect.poll(async () => {
      const moving = await read();
      const measured = moving.telemetry.measured_pose;
      if (!measured.fresh || moving.control.command.vx_cm_s <= 0 || sdk(moving).command_count <= sdk(idle).command_count)
        return 0;
      const distance = forwardTravelCm(idle.telemetry.measured_pose.pose, measured.pose);
      report.motion = { signed_forward_cm: distance, sdk: sdk(moving) };
      return distance;
    }).toBeGreaterThan(1);
  } finally {
    await page.mouse.up();
  }
  const stopReply = page.waitForResponse(r => r.url().endsWith("/alpha/stop") && r.request().method() === "POST");
  const stopRequested = performance.now();
  await button(page, "STOP").click();
  expect((await stopReply).status()).toBe(200);
  report.stop_request_http_ms = performance.now() - stopRequested;
  let stopped = await read();
  report.first_stop_status = {
    acknowledged_at: stopped.control.last_ack_at, acknowledged: stopped.control.stop_acknowledged, sdk: sdk(stopped),
  };
  // /stop admits the request. The SDK receipt is published with a subsequent camera sample.
  await expect.poll(async () => {
    stopped = await read();
    const control = stopped.control;
    return !control.armed && control.stop_acknowledged && control.last_ack_at !== idle.control.last_ack_at
      && sdk(stopped).session === sdk(idle).session && sdk(stopped).stop_count > report.motion.sdk.stop_count;
  }).toBe(true);
  report.stop = {
    observed_after_ms: performance.now() - stopRequested,
    acknowledged_at: stopped.control.last_ack_at,
    sdk: sdk(stopped),
  };

  step = "verify that the other robots kept their cameras and received no motion";
  for (const [index, id] of ["bravo", "charlie"].entries()) {
    const after = await read(id);
    expect(session(after.camera.frame_id)).toBe(session(peers[index].camera.frame_id));
    expect(after.camera.frame_id).not.toBe(peers[index].camera.frame_id);
    expect(sdk(after).command_count).toBe(sdk(peers[index]).command_count);
  }
  await screenshot("drive-after-monitoring");
} catch (error) {
  report.failure = { step, message: String(error) };
  await screenshot("drive-after-monitoring-failure").catch(() => {});
  throw error;
} finally {
  await save();
  await browser.close();
}
