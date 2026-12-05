import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { readFile, rm, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { setTimeout as wait } from "node:timers/promises";
import { adminUrl, artifacts, button, chromium, copyDriveError, credential, env, expect, operatorUrl } from "../../support/browser.mjs";
import { forwardTravelCm } from "../../support/measured-motion.mjs";
import { writeFleetReport } from "../../support/report.mjs";

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const page = await browser.newPage({ viewport: { width: 1200, height: 720 } });
await page.context().grantPermissions(["clipboard-read", "clipboard-write"], { origin: operatorUrl });
const arm = button(page, "Arm controls");
const forward = button(page, "Forward");
const recover = button(page, "Recover controller");
const report = { stages: [] };
const save = () => writeFleetReport(join(artifacts, "sdk-timeout-recovery.json"), report);
const pauseAfterVelocity = env.SCOUT_SDK_PAUSE_AFTER_VELOCITY === "1";
const snapshot = state => state.simulation?.backend_status?.latest_sdk_target;
const pose = state => state.telemetry.measured_pose?.fresh ? state.telemetry.measured_pose.pose : null;
const cameraSession = state => state.camera.frame_id.split(":")[0];
const isZero = ({ control }) => !control.armed && !control.command.vx_cm_s &&
  !control.command.vy_cm_s && !control.command.yaw_rate_rad_s;
let step = "pair Chromium and open Alpha Drive";

async function state(robot = "alpha") {
  const response = await page.request.get(`${operatorUrl}/api/robots/${robot}/state`, { timeout: 2000 });
  try {
    expect(response.status()).toBe(200);
    return await response.json();
  } finally {
    await response.dispose();
  }
}

function runtimeProcesses(id) {
  if (!/^acceptance-fleet-[a-z0-9]+$/.test(env.SCOUT_FLEET_PROJECT ?? "")) {
    throw Error("Expected a disposable Fleet project.");
  }
  return Object.fromEntries(["gazebo", "sdk"].map(service => {
    const container = `${env.SCOUT_FLEET_PROJECT}-${id}-${service}-1`;
    const [containerId, pid, running, startedAt] = execFileSync("docker", ["inspect", "--format",
      "{{.Id}} {{.State.Pid}} {{.State.Running}} {{.State.StartedAt}}", container],
    { encoding: "utf8", timeout: 5000 }).trim().split(" ");
    return [service, { id: containerId, pid: Number(pid), running: running === "true", startedAt }];
  }));
}

function alphaSdkProcess() {
  const { pid } = runtimeProcesses("alpha").sdk;
  if (!Number.isInteger(pid) || pid < 2) throw Error("The test SDK container is not running.");
  const command = readFileSync(`/proc/${pid}/cmdline`, "utf8").split("\0");
  const script = pauseAfterVelocity ? "/pause-after-velocity.py" : "/runner.py";
  expect(command.slice(0, 3)).toEqual(["/qemu", "/usr/local/bin/python3.8", script]);
  return pid;
}

function guestAtTimeout(timeout) {
  const logs = execFileSync("docker", ["logs", "--tail", "100", `${env.SCOUT_FLEET_PROJECT}-alpha-sdk-1`],
    { encoding: "utf8", timeout: 5000 });
  const events = logs.split("\n").filter(line => line.startsWith("{\"event\": \"sdk_rpc_"))
    .map(line => JSON.parse(line));
  return events.find(event => event.op === "sample" && event.deadline_monotonic === timeout.deadline_monotonic);
}

async function record(name, status, extra = {}) {
  report.stages.push({
    name, camera: status.camera.frame_id, pose: pose(status), sdk: snapshot(status),
    zero: isZero(status), stop_acknowledged: status.control.stop_acknowledged,
    last_ack_at: status.control.last_ack_at, fault: status.simulation.fault,
    recovery: status.simulation.recovery, timeout: status.simulation.backend_status.last_rpc_timeout, ...extra,
  });
  await save();
}

async function holdForward() {
  let before;
  await expect.poll(async () => Boolean(pose(before = await state()) && snapshot(before))).toBe(true);
  await arm.click();
  await expect(forward).toBeEnabled();
  await forward.hover();
  await page.mouse.down();
  let moving;
  let signedTravelCm;
  await expect.poll(async () => {
    moving = await state();
    signedTravelCm = pose(moving) ? forwardTravelCm(pose(before), pose(moving)) : null;
    return moving.control.armed && moving.control.command.vx_cm_s > 0 &&
      snapshot(moving)?.command_count > snapshot(before).command_count && signedTravelCm > 1;
  }, { timeout: 2000, intervals: [40, 65, 100] }).toBe(true);
  await record("Forward reached the original SDK and moved Alpha", moving, { signed_forward_cm: signedTravelCm });
  return moving;
}

async function pauseSdkFor(pid, durationMs) {
  const started = performance.now();
  process.kill(pid, "SIGSTOP");
  const pausedAt = performance.now();
  let resumeRequestedAt;
  try {
    await wait(durationMs);
  } finally {
    resumeRequestedAt = performance.now();
    process.kill(pid, "SIGCONT");
  }
  return {
    lower_bound_ms: resumeRequestedAt - pausedAt,
    upper_bound_ms: performance.now() - started,
  };
}

async function pauseSdkAtVelocityReturn(pid, durationMs) {
  const marker = join(artifacts, "simulators", "alpha", "acceptance-pause-after-velocity");
  const requestedAt = performance.now();
  await writeFile(marker, "", { flag: "wx" });
  let pausedAt;
  let receipt;
  let resumeRequestedAt;
  let stopSent = false;
  try {
    await expect.poll(async () => {
      try {
        receipt = JSON.parse(await readFile(`${marker}.json`, "utf8"));
        return true;
      } catch (error) {
        if (error.code !== "ENOENT") throw error;
        return false;
      }
    }, { timeout: 2500, intervals: [15, 25, 50] }).toBe(true);
    process.kill(pid, "SIGSTOP");
    stopSent = true;
    await expect.poll(async () => /\nState:\s+T\b/.test(await readFile(`/proc/${pid}/status`, "utf8")),
      { timeout: 2500, intervals: [15, 25, 50] }).toBe(true);
    pausedAt = performance.now();
    await wait(durationMs);
  } finally {
    try {
      await rm(marker, { force: true });
      await writeFile(`${marker}.resume`, "", { flag: "wx" });
    } finally {
      resumeRequestedAt = performance.now();
      if (stopSent) process.kill(pid, "SIGCONT");
    }
  }
  return { lower_bound_ms: resumeRequestedAt - pausedAt,
    upper_bound_ms: performance.now() - requestedAt, receipt };
}

async function faultDuringForward(pid, pauseMs, moving) {
  const pause = pauseAfterVelocity && pauseMs === 450
    ? await pauseSdkAtVelocityReturn(pid, pauseMs)
    : await pauseSdkFor(pid, pauseMs);
  let faulted;
  await expect.poll(async () => {
    faulted = await state();
    return Boolean(faulted.simulation?.fault && faulted.simulation.backend_status?.last_rpc_timeout && isZero(faulted));
  }, { timeout: 2500, intervals: [40, 70, 120] }).toBe(true);
  await page.mouse.up();
  await record("Original SDK RPC timed out and the relay disarmed", faulted, { pause });
  await expect(page.getByText("Simulator controller timed out", { exact: true })).toBeVisible();
  await expect(arm).toBeDisabled();
  expect(faulted.camera.fresh).toBe(true);
  expect(cameraSession(faulted)).toBe(cameraSession(moving));
  expect(faulted.simulation.backend_status.last_rpc_timeout.deadline_monotonic).toBeGreaterThan(0);
  return { faulted, pause };
}

async function requestRecovery() {
  const recovering = page.waitForResponse(response => response.url().endsWith("/alpha/control/recover") &&
    response.request().method() === "POST", { timeout: 5000 });
  await recover.click();
  const response = await recovering;
  (report.recovery_requests ??= []).push({ status: response.status(), body: await response.json() });
  await save();
  expect(response.status()).toBe(202);
}

async function confirmGlobalStop(moving) {
  await page.mouse.up();
  await button(page, "STOP").click();
  let stopped;
  await expect.poll(async () => {
    stopped = await state();
    return isZero(stopped) && stopped.control.stop_acknowledged &&
      stopped.control.last_ack_at !== moving.control.last_ack_at &&
      snapshot(stopped)?.session === snapshot(moving).session &&
      snapshot(stopped).stop_count > snapshot(moving).stop_count;
  }).toBe(true);
  return stopped;
}

try {
  await page.goto(operatorUrl);
  await page.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(page, "Open Field Console").click();
  await page.getByRole("combobox", { name: "Select robot" }).selectOption("alpha");
  await page.waitForURL(operatorUrl + "/robots/alpha");
  await button(page, "Drive").click();
  await page.getByRole("slider", { name: "Joystick speed" }).fill("16");
  const pid = alphaSdkProcess();
  const peers = { bravo: await state("bravo"), charlie: await state("charlie") };
  step = "measure Forward before pausing the SDK";
  const moving = await holdForward();
  step = "observe a transient SDK timeout without expiring the guest watchdog";
  const { faulted, pause } = await faultDuringForward(pid, 120, moving);
  expect(pause.upper_bound_ms).toBeLessThan(300);
  report.copied_timeout = await copyDriveError(page);
  expect(report.copied_timeout).toContain(faulted.simulation.fault);
  const timing = faulted.simulation.backend_status.last_rpc_timeout;
  expect(report.copied_timeout).toContain(
    `SDK request elapsed: ${(1000 * timing.elapsed_s).toFixed(1)} ms / Limit: ${(1000 * timing.limit_s).toFixed(0)} ms (${timing.stage})`,
  );
  await page.screenshot({ path: join(artifacts, "sdk-timeout.png") });

  step = "recover to verified zero using the existing SDK session";
  await requestRecovery();
  await expect(arm).toBeEnabled();
  const recovered = await state();
  await record("Recover controller returned Drive to explicit Arm", recovered);
  expect(recovered.simulation.ready).toBe(true);
  expect(recovered.simulation.recovery.state).toBe("succeeded");
  expect(isZero(recovered)).toBe(true);
  expect(cameraSession(recovered)).toBe(cameraSession(moving));
  expect(snapshot(recovered).session).toBe(snapshot(moving).session);
  expect(snapshot(recovered).stop_count).toBeGreaterThan(snapshot(faulted).stop_count);
  const lastObservedCount = snapshot(faulted).command_count;
  const recoveredCount = snapshot(recovered).command_count;
  if (recoveredCount !== lastObservedCount) {
    // The only unacknowledged command on the old socket must account for the entire difference.
    const event = guestAtTimeout(timing);
    const committed = event?.active === true && event.new_command &&
      event.times.request_done <= timing.deadline_monotonic && Number.isInteger(event.result_command_count)
      ? event : null;
    report.unacknowledged_command = { lastObservedCount, recoveredCount, committed: committed ?? null };
    await save();
    expect(committed?.result_command_count).toBe(lastObservedCount + 1);
    expect(recoveredCount).toBe(committed.result_command_count);
  }
  await page.screenshot({ path: join(artifacts, "sdk-recovered.png") });

  step = "drive after explicit Arm, then confirm global STOP";
  const restarted = await holdForward();
  const stopped = await confirmGlobalStop(restarted);
  await record("Explicit rearm moved Alpha and global STOP acknowledged zero", stopped);
  for (const [id, before] of Object.entries(peers)) {
    const current = await state(id);
    expect(cameraSession(current)).toBe(cameraSession(before));
    expect(current.camera.frame_id).not.toBe(before.camera.frame_id);
    expect(snapshot(current).command_count).toBe(snapshot(before).command_count);
    await record(`Peer ${id} kept its original camera and sent no motion command`, current);
  }

  step = "expire the SDK watchdog during a new Forward and keep motion locked";
  const secondMotion = await holdForward();
  const expired = await faultDuringForward(pid, 450, secondMotion);
  expect(expired.pause.lower_bound_ms).toBeGreaterThan(300);
  if (pauseAfterVelocity) {
    const guest = guestAtTimeout(expired.faulted.simulation.backend_status.last_rpc_timeout);
    const pauseAt = expired.pause.receipt.after_velocity_monotonic;
    expect(expired.pause.receipt.forward_cm_s).toBeGreaterThan(0);
    expect(guest).toMatchObject({ active: true, new_command: true,
      error: "RuntimeError('SDK_HEARTBEAT_EXPIRED')" });
    expect(guest.times.velocity_enter).toBeLessThanOrEqual(pauseAt);
    expect(guest.times.velocity_returned - pauseAt).toBeGreaterThanOrEqual(.3);
    expect(guest.times.snapshot_enter).toBeUndefined();
    report.inflight_expiry = { injected: expired.pause, guest };
    await save();
  }
  await requestRecovery();
  const reason = page.getByText("Recovery failed because the SDK heartbeat expired.", { exact: true });
  const restart = page.getByText("Restart the simulator session on the host to drive again.", { exact: true });
  await expect(reason).toBeVisible();
  await expect(restart).toBeVisible();
  await expect(arm).toBeDisabled();
  let locked;
  await expect.poll(async () => {
    locked = await state();
    return locked.camera.fresh && locked.camera.frame_id !== expired.faulted.camera.frame_id;
  }).toBe(true);
  await record("Expired watchdog stayed locked with the reason visible and current camera", locked);
  expect(locked.simulation.recovery.state).toBe("failed");
  expect(locked.simulation.recovery.error).toBe("ORIGINAL_SDK_WORKER_FAULT: SDK_HEARTBEAT_EXPIRED");
  expect(isZero(locked)).toBe(true);
  expect(cameraSession(locked)).toBe(cameraSession(expired.faulted));
  step = "match Docker readiness diagnostics to the fault on the operator screen";
  const gazebo = `${env.SCOUT_FLEET_PROJECT}-alpha-gazebo-1`;
  let failedHealthProbe;
  await expect.poll(() => {
    const health = JSON.parse(execFileSync("docker", ["inspect", "--format", "{{json .State.Health}}", gazebo],
      { encoding: "utf8", timeout: 3000 }));
    failedHealthProbe = health.Log.at(-1);
    return failedHealthProbe?.Output ?? "";
  }, { timeout: 8000, intervals: [400, 700] }).toContain(locked.simulation.recovery.error);
  expect(failedHealthProbe.ExitCode).toBe(1);
  expect(failedHealthProbe.Output).toContain(locked.simulation.fault);
  expect(failedHealthProbe.Output).toContain(`SDK RPC ${locked.simulation.backend_status.last_rpc_timeout.stage}`);
  report.faulted_readiness = failedHealthProbe;
  await save();
  await page.screenshot({ path: join(artifacts, "sdk-heartbeat-expired.png") });
  await page.setViewportSize({ width: 667, height: 375 });
  await expect(reason).toBeInViewport({ ratio: 0.95 });
  await expect(restart).toBeInViewport({ ratio: 0.95 });
  await page.screenshot({ path: join(artifacts, "sdk-heartbeat-expired-landscape.png") });

  step = "start the running but faulted simulator pair from Admin";
  const prior = Object.fromEntries(["alpha", "bravo", "charlie"].map(id => [id, runtimeProcesses(id)]));
  for (const service of Object.values(prior.alpha)) expect(service.running).toBe(true);
  expect(locked.simulation.authority_epoch).toBeNull();
  const admin = await browser.newPage({ viewport: { width: 1200, height: 720 } });
  await admin.goto(adminUrl);
  await admin.getByLabel("Admin access code").fill(credential("scout-admin", "admin-access-code.txt"));
  await button(admin, "Open administration").click();
  const alpha = admin.getByRole("article", { name: "PuppyPi Alpha" });
  await expect(alpha.getByRole("status")).toHaveText("Controller fault");
  const request = admin.waitForResponse(response => response.url() === `${adminUrl}/api/fleet/robots/alpha/start`
    && response.request().method() === "POST");
  await button(alpha, "Start simulator").click();
  const accepted = await request;
  expect(accepted.status()).toBe(202);
  const job = await accepted.json();
  let operation;
  let pending;
  await expect.poll(async () => {
    const inventory = await admin.request.get(`${adminUrl}/api/fleet/robots`, { timeout: 2200 });
    try {
      expect(inventory.status()).toBe(200);
      const { robots } = await inventory.json();
      const row = robots.find(robot => robot.id === "alpha");
      operation = row.operation;
      if (!pending && operation?.id === job.id && operation.state === "running") {
        pending = { armed: row.armed, drive_ready: row.drive_ready, frame_id: row.frame_id };
      }
      return operation?.id === job.id ? operation.state : "pending";
    } finally {
      await inventory.dispose();
    }
  }, { timeout: 95000, intervals: [200, 400, 700] }).toMatch(/^(succeeded|failed)$/);
  const after = await state();
  const processes = runtimeProcesses("alpha");
  await record("Admin Start reached a terminal outcome", after, { operation, pending, prior: prior.alpha, processes });
  if (operation.state === "succeeded") await expect(alpha.getByRole("status")).toHaveText("Ready");
  else await expect(alpha.getByRole("alert")).toContainText(operation.error);
  await alpha.screenshot({ path: join(artifacts, "sdk-admin-start-outcome.png") });
  expect(operation.state, operation.error).toBe("succeeded");
  expect(operation.restarted_after_controller_fault).toBe(true);
  expect(pending).toMatchObject({ armed: false, drive_ready: false });
  for (const [service, current] of Object.entries(processes)) {
    expect(current.running).toBe(true);
    expect(current.startedAt).not.toBe(prior.alpha[service].startedAt);
  }
  expect(cameraSession(after)).not.toBe(cameraSession(locked));
  expect(snapshot(after).session).not.toBe(snapshot(locked).session);
  expect(operation.startup_stop.sdk.request_id).toBe(operation.startup_stop.request_id);
  expect(operation.startup_stop.sdk.session).toBe(snapshot(after).session);
  expect(snapshot(after).command_count).toBe(0);
  expect(isZero(after)).toBe(true);
  await expect(arm).toBeEnabled();

  step = "explicitly arm after Admin Start, measure movement and confirm STOP";
  await page.setViewportSize({ width: 1200, height: 720 });
  await page.bringToFront();
  const movementAfterRestart = await holdForward();
  const finalStop = await confirmGlobalStop(movementAfterRestart);
  await record("Drive moved and stopped after the Admin restart", finalStop);
  for (const [id, before] of Object.entries(peers)) {
    const current = await state(id);
    expect(runtimeProcesses(id)).toEqual(prior[id]);
    expect(cameraSession(current)).toBe(cameraSession(before));
    expect(current.camera.frame_id).not.toBe(before.camera.frame_id);
    expect(snapshot(current).command_count).toBe(snapshot(before).command_count);
  }
} catch (error) {
  report.failure = { step, message: String(error) };
  try {
    const observed = await state();
    report.failure.simulation = { fault: observed.simulation?.fault, recovery: observed.simulation?.recovery };
  } catch (diagnosticError) {
    report.failure.status_error = String(diagnosticError);
  }
  await page.mouse.up().catch(() => {});
  await page.screenshot({ path: join(artifacts, "sdk-timeout-recovery-failure.png") }).catch(() => {});
  throw error;
} finally {
  await save();
  await browser.close();
}
