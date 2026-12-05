import { readFile } from "node:fs/promises";
import { setTimeout as wait } from "node:timers/promises";
import { chromium, expect, artifacts, button, credential, env, operatorUrl } from "../../support/browser.mjs";
import { writeFleetReport } from "../../support/report.mjs";
import { startContactProbe, startGazeboPoseProbe, startWorldPoseProbe } from "./probes/gazebo-observer.mjs";
import { measureGazeboStop, nativeEndpointPassed } from "./gazebo-stop-evidence.mjs";
import {
  forwardTravelCm, measureStopWindow, planarDistanceCm, sdkStopTiming,
  stopEndpointLimitCm, stopWindowMs, yawChangeRad,
} from "../../support/measured-motion.mjs";

const livePath = "/api/robots/alpha/live";
const alphaPath = operatorUrl + "/robots/alpha";
const chromiumOptions = { args: ["--disable-gpu"] };
const contextOptions = { viewport: { width: 1200, height: 720 } };
const openServer = () => chromium.launchServer(chromiumOptions);
const directSweep = env.SCOUT_DRIVE_LOSS_DIRECT_SWEEP === "1";
const halfOpenSweep = env.SCOUT_DRIVE_LOSS_HALF_OPEN_SWEEP === "1";
const lossHoldOffsetsMs = [45, 95, 170, 240];
const controllerProbe = env.SCOUT_DRIVE_LOSS_CONTROLLER_PROBE === "1";
const observeContacts = env.SCOUT_DRIVE_LOSS_CONTACT_PROBE === "1";
const contactSource = env.SCOUT_DRIVE_LOSS_CONTACT_SOURCE ?? "global";
const observeStampedWorldPose = env.SCOUT_DRIVE_LOSS_WORLD_POSE_PROBE === "1";
const observeFootKinematics = env.SCOUT_DRIVE_LOSS_FOOT_KINEMATICS === "1";
const requireExpeditedHalt = env.SCOUT_DRIVE_LOSS_REQUIRE_EXPEDITED_HALT === "1";
// The legacy pose flag retains its expanded joint and SDK evidence checks.
const requireExpandedEvidence = directSweep || controllerProbe || env.SCOUT_DRIVE_LOSS_POSE_PROBE === "1";
if (observeFootKinematics && (!observeContacts || !controllerProbe)) {
  throw Error("Foot kinematics requires the contact and controller observers.");
}
if (observeStampedWorldPose && !controllerProbe) {
  throw Error("Stamped pose comparison requires the controller observer.");
}
const requestedSpeedCmS = Number(env.SCOUT_DRIVE_LOSS_SPEED_CM_S ?? 16);
const direction = env.SCOUT_DRIVE_LOSS_DIRECTION ?? "forward";
const directions = new Map([
  ["forward", { label: "Forward", axis: "forward", sign: 1 }],
  ["reverse", { label: "Reverse", axis: "forward", sign: -1 }],
  ["left", { label: "Turn left", axis: "turn", sign: 1 }],
  ["right", { label: "Turn right", axis: "turn", sign: -1 }],
]);
const input = directions.get(direction);
if (!input) throw Error(`Unknown Drive loss direction: ${direction}`);
const turning = input.axis === "turn";
const timeline = { direction, requested_joystick_speed_cm_s: turning ? null : requestedSpeedCmS,
  stages: [], settling: [] };
if (env.SCOUT_DRIVE_LOSS_BRIDGE_PERIOD_MS) {
  timeline.diagnostic_only = true;
  const profile = JSON.parse(await readFile(`${env.SCOUT_FLEET_PROFILES}/alpha/profile.json`, "utf8"));
  timeline.control_period_ms = profile.control_period_s * 1000;
  expect(timeline.control_period_ms).toBe(Number(env.SCOUT_DRIVE_LOSS_BRIDGE_PERIOD_MS));
}
if (halfOpenSweep) timeline.diagnostic_only = true;
const save = () => writeFleetReport(artifacts + "/drive-loss-results.json", timeline);
async function record(name, details) {
  timeline.stages.push({ name, ...details });
  await save();
}

// Browser actions and host messages are unchanged. The only fault is retaining
// one genuine payload on an independent upstream socket after Chromium dies.
async function delayAlphaHeartbeat(page, context, isBrowserConnected) {
  const cookie = (await context.cookies(operatorUrl)).map(({ name, value }) => name + "=" + value).join("; ");
  const upstreamUrl = new URL(livePath, operatorUrl);
  upstreamUrl.protocol = "ws:";
  const transport = { holding: false, socket: null, withheld: null, rejection: null, socketError: false };
  await page.routeWebSocket(upstreamUrl.href, route => {
    const socket = new WebSocket(upstreamUrl.href, { headers: { Cookie: cookie, Origin: operatorUrl } });
    transport.socket = socket;
    socket.addEventListener("message", event => {
      const actual = JSON.parse(event.data);
      if (actual.type === "error") transport.rejection = { code: actual.code, message: actual.message };
      if (isBrowserConnected()) route.send(event.data);
    });
    socket.addEventListener("error", () => { transport.socketError = true; });
    socket.addEventListener("close", () => {
      if (isBrowserConnected()) void route.close().catch(() => {});
    });
    route.onMessage(data => {
      if (socket.readyState !== WebSocket.OPEN) return;
      if (transport.holding) {
        const message = JSON.parse(String(data));
        if (!transport.withheld && message.type === "drive" && Math.sign(message[input.axis]) === input.sign) {
          transport.withheld = {
            data, sequence: message.sequence, frame: message.frame_id, intentId: message.intent_id,
            capturedAt: performance.now(), forward: message.forward, turn: message.turn,
          };
        }
        return;
      }
      socket.send(data);
    });
    route.onClose(() => {
      if (!transport.holding) socket.close();
    });
  });
  return transport;
}

const observer = await chromium.launch(chromiumOptions);
let observerContext;
let browserServer;
let transport;
let visiblePage;
let poseWindow;
let nativeProbe;
let contactProbe;
let worldPoseProbe;
let step = "pair in Chromium and select Alpha";
async function read(robot, path = "/state") {
  const response = await observerContext.request.get(operatorUrl + "/api/robots/" + robot + path, { timeout: 2000 });
  expect(response.status()).toBe(200);
  const result = await response.json();
  await response.dispose();
  if (robot === "alpha" && path === "/state") observePose(result);
  return result;
}
const source = state => state.camera.frame_id.split(":")[0];
const pose = state => state.telemetry.measured_pose?.fresh ? state.telemetry.measured_pose.pose : null;
const sdk = state => state.simulation?.backend_status?.latest_sdk_target;
function observePose(state) {
  const motion = state.telemetry.measured_pose;
  if (!poseWindow || !motion?.fresh || motion.session_id !== poseWindow.cameraSession ||
      motion.source !== "gazebo_model_states_world_diagnostic_only")
    return;
  const receivedAtMs = motion.received_unix_ns / 1_000_000;
  if (!Number.isFinite(receivedAtMs) || receivedAtMs <= (poseWindow.samples.at(-1)?.receivedAtMs ?? 0))
    return;
  poseWindow.samples.push({
    receivedAtMs, pose: motion.pose, twist: motion.twist, timestampBasis: motion.timestamp_basis,
  });
}

function beginPoseWindow(state) {
  poseWindow = { startedAtMs: Date.now(), cameraSession: source(state), samples: [] };
  observePose(state);
}

function stopped(state, previousAck) {
  const { armed, last_ack_at, stop_acknowledged, command } = state.control;
  return !armed && stop_acknowledged && last_ack_at && last_ack_at !== previousAck &&
    !command.vx_cm_s && !command.vy_cm_s && !command.yaw_rate_rad_s;
}
function expectedMotion(state) {
  const { command, max_yaw_rad_s: yawRate } = state.control;
  if (turning)
    return command.vx_cm_s === 0 && command.vy_cm_s === 0 &&
      Math.abs(command.yaw_rate_rad_s - input.sign * yawRate) < 1e-6 &&
      Math.sign(command.yaw_rate_rad_s) === input.sign;
  return command.yaw_rate_rad_s === 0 && Math.abs(command.vx_cm_s - input.sign * requestedSpeedCmS) < 1e-6;
}
const summary = state => ({
  camera: state.camera.frame_id, pose: pose(state), sdk: sdk(state),
  pose_evidence: state.telemetry.measured_pose && {
    received_unix_ns: state.telemetry.measured_pose.received_unix_ns,
    age_s: state.telemetry.measured_pose.age_s,
  },
  armed: state.control.armed, reason: state.control.reason,
  forward_cm_s: state.control.command.vx_cm_s,
  yaw_rad_s: state.control.command.yaw_rate_rad_s,
  lease_s: state.control.lease_s, ack: state.control.last_ack_at,
  simulation_fault: state.simulation?.fault,
  control_failure_context: state.simulation?.control_failure_context,
  sdk_rpc_timeout: state.simulation?.backend_status?.last_rpc_timeout,
});
async function startMovement(page) {
  let initial;
  await expect.poll(async () => Boolean(pose(initial = await read("alpha")) && sdk(initial))).toBe(true);
  let sliderBoundsCmS = null;
  if (!turning) {
    const speed = page.getByRole("slider", { name: "Joystick speed" });
    const [min, max] = await Promise.all([speed.getAttribute("min"), speed.getAttribute("max")]);
    sliderBoundsCmS = [Number(min), Number(max)];
    expect(Number.isInteger(requestedSpeedCmS) && requestedSpeedCmS >= sliderBoundsCmS[0] &&
      requestedSpeedCmS <= sliderBoundsCmS[1], "The requested speed must be selectable in the live Drive UI").toBe(true);
    await speed.fill(String(requestedSpeedCmS));
    await expect(speed).toHaveValue(String(requestedSpeedCmS));
  }
  await expect(button(page, "Arm controls")).toBeEnabled();
  await button(page, "Arm controls").click();
  const control = button(page, input.label);
  await expect(control).toBeEnabled();
  await control.hover();
  await page.mouse.down();
  let moving;
  let signedTravelCm = null;
  let signedYawRad = null;
  try {
    await expect.poll(async () => {
      moving = await read("alpha");
      const measured = pose(moving);
      signedTravelCm = measured ? forwardTravelCm(pose(initial), measured) : null;
      signedYawRad = measured ? yawChangeRad(pose(initial), measured) : null;
      const moved = turning ? input.sign * signedYawRad > 0.05 : input.sign * signedTravelCm > 2;
      return expectedMotion(moving) &&
        sdk(moving)?.session === sdk(initial).session &&
        sdk(moving).command_count > sdk(initial).command_count && moved;
    }, { intervals: [50, 80, 120], timeout: 2000 }).toBe(true);
  } finally {
    timeline.stages.push({ name: `Signed ${direction} motion precondition`, workflow: step,
      signed_forward_cm: signedTravelCm, signed_yaw_rad: signedYawRad, slider_bounds_cm_s: sliderBoundsCmS,
      initial: summary(initial), latest: moving ? summary(moving) : null });
  }
  return { initial, moving };
}
async function awaitStop(previousAck, startTime, label) {
  let actual;
  await expect.poll(async () => Boolean(stopped(actual = await read("alpha"), previousAck)),
    { intervals: [35, 50, 80], timeout: 1250 }).toBe(true);
  const detectionMs = performance.now() - startTime;
  await record(label, { observed_at_ms: detectionMs, state: summary(actual) });
  expect(detectionMs).toBeLessThan(1000);
  return actual;
}
async function awaitSdkStop(previous, startTime) {
  let actual;
  await expect.poll(async () => {
    actual = await read("alpha");
    return sdk(actual)?.session === previous.session && sdk(actual).stop_count > previous.stop_count;
  }, { intervals: [35, 50, 80], timeout: 1000 }).toBe(true);
  await record("Newer original SDK stop count", {
    observed_at_ms: performance.now() - startTime, state: summary(actual),
  });
  return actual;
}
async function recordPoseWindow(label, zeroAck, previousSdk = null) {
  let first;
  await expect.poll(async () => Boolean(pose(first = await read("alpha")))).toBe(true);
  const deadline = performance.now() + stopWindowMs;
  let last = first;
  while (performance.now() < deadline) {
    await wait(Math.min(45, Math.max(0, deadline - performance.now())));
    last = await read("alpha");
  }
  expect(pose(last)).toBeTruthy();
  const displacement = planarDistanceCm(pose(first), pose(last));
  const windowEndMs = Date.parse(zeroAck) + stopWindowMs;
  const reachesWindowEnd = samples => (samples.at(-1)?.receivedAtMs ?? 0) >= windowEndMs;
  const sampleDeadline = performance.now() + 600;
  let finalSdkState = last;
  while (performance.now() < sampleDeadline &&
      (!reachesWindowEnd(poseWindow.samples) || !reachesWindowEnd(nativeProbe.samples))) {
    await wait(45);
    finalSdkState = await read("alpha");
  }
  const motion = measureStopWindow(poseWindow.samples, zeroAck);
  const sdkTiming = sdkStopTiming(finalSdkState, previousSdk, poseWindow.triggerAtMs);
  const { window: nativeMotion, sdkJointEvidence, controllerEvidence } = measureGazeboStop(nativeProbe, {
    startedAtMs: poseWindow.startedAtMs, triggerAtMs: poseWindow.triggerAtMs, zeroAck, sdkTiming,
    withControllers: controllerProbe,
  });
  const contactsInWindow = contactProbe?.samples.filter(sample => {
    const ackMs = Date.parse(zeroAck);
    return sample.receivedAtMs >= ackMs && sample.receivedAtMs <= windowEndMs;
  }).length ?? null;
  timeline.settling.push({
    label, displacement_cm: displacement, passed: displacement < stopEndpointLimitCm,
    coverage_complete: motion.coverage_complete,
    native_coverage_complete: nativeMotion.coverage_complete,
    native_coverage_issue: nativeMotion.native_coverage_issue,
    native_max_gap_ms: nativeMotion.native_max_gap_ms,
    native_ack_endpoint_cm: nativeMotion.observed_pre_ack_to_end_cm,
    native_ack_endpoint_yaw_rad: nativeMotion.observed_pre_ack_to_end_yaw_rad,
    native_post_ack_peak_yaw_rad: nativeMotion.observed_peak_post_ack_yaw_rad,
    contact_samples_in_window: contactsInWindow,
    native_ack_endpoint_passed: nativeEndpointPassed(nativeMotion),
    sdk_timing_complete: previousSdk ? sdkTiming !== null : null,
    pulse_joint_evidence_complete: previousSdk
      ? sdkJointEvidence?.joints_written_after_callback_at_first_publication != null &&
        sdkJointEvidence.feedback_relative_to_first_publication?.distinct_joint_observations >= 2 &&
        sdkJointEvidence.requested_window_at_first_publication != null &&
        sdkJointEvidence.requested_window_at_latest_changed_publication != null
      : null,
    controller_evidence_complete: controllerProbe && previousSdk
      ? controllerEvidence?.discarded_observations === 0 &&
        Number.isFinite(controllerEvidence.all_targets_seen_ms_after_publication)
      : null,
  });
  await record(label, {
    first: summary(first), last: summary(last), displacement_cm: displacement,
    measured_window: motion, sampled_camera_session: poseWindow.cameraSession,
    motion_samples: poseWindow.samples, native_pose_window: nativeMotion,
    sdk_stop_timing: sdkTiming,
    sdk_pulse_joint_evidence: sdkJointEvidence,
    controller_evidence: controllerEvidence,
  });
  poseWindow = null;
}

async function directBrowserLoss(page, label, holdMs = 0) {
  const direct = await startMovement(page);
  const movingSince = performance.now();
  if (holdMs) await wait(holdMs);
  const moving = holdMs ? await read("alpha") : direct.moving;
  expect(moving.control.armed).toBe(true);
  expect(expectedMotion(moving)).toBe(true);
  await record(`${label}: ${input.label} measured in Gazebo`, { state: summary(moving), requested_hold_ms: holdMs });
  beginPoseWindow(moving);
  const vanished = browserServer.process();
  const browserExit = new Promise(resolve => vanished.once("exit", (_, signal) => resolve(signal)));
  const signalTime = performance.now();
  poseWindow.triggerAtMs = Date.now();
  vanished.kill("SIGKILL");
  expect(await browserExit).toBe("SIGKILL");
  browserServer = null;
  await record(`${label}: actual hold before kill`, { additional_hold_ms: signalTime - movingSince });
  const stop = await awaitStop(moving.control.last_ack_at, signalTime, `${label}: process-loss zero`);
  expect(stop.control.reason).toBe("operator_disconnected");
  await recordPoseWindow(`${label}: motion around adapter ACK`, stop.control.last_ack_at, sdk(moving));
  await awaitSdkStop(sdk(moving), signalTime);
}

async function halfOpenBrowserLoss(authorizedState, label = "Half-open transport", holdMs = 0) {
  browserServer = await openServer();
  const delayedBrowser = await chromium.connect(browserServer.wsEndpoint());
  const delayedContext = await delayedBrowser.newContext({ ...contextOptions, storageState: authorizedState });
  visiblePage = await delayedContext.newPage();
  transport = await delayAlphaHeartbeat(visiblePage, delayedContext, () => delayedBrowser.isConnected());
  await visiblePage.goto(alphaPath);
  await button(visiblePage, "Drive").click();
  await expect(button(visiblePage, "Arm controls")).toBeEnabled();
  expect((await read("alpha")).control.armed).toBe(false);
  const delayed = await startMovement(visiblePage);
  const movingSince = performance.now();
  if (holdMs) await wait(holdMs);
  const moving = holdMs ? await read("alpha") : delayed.moving;
  if (holdMs) {
    expect(moving.control.armed).toBe(true);
    expect(expectedMotion(moving)).toBe(true);
  }
  beginPoseWindow(moving);
  const actualHoldMs = performance.now() - movingSince;
  poseWindow.triggerAtMs = Date.now();
  transport.holding = true;
  await expect.poll(() => transport.withheld?.sequence, { intervals: [20, 40, 80], timeout: 650 }).toBeGreaterThan(0);
  const browser = browserServer.process();
  const killed = new Promise(resolve => browser.once("exit", (_, signal) => resolve(signal)));
  browser.kill("SIGKILL");
  expect(await killed).toBe("SIGKILL");
  browserServer = null;
  expect(transport.socket.readyState).toBe(WebSocket.OPEN);
  const { data, sequence, frame, intentId, capturedAt, forward, turn } = transport.withheld;
  const expired = await awaitStop(moving.control.last_ack_at, capturedAt, "Lease expired with upstream open");
  expect(expired.control.reason).toBe("command_expired");
  const stoppedSdk = await awaitSdkStop(sdk(moving), capturedAt);

  step = "deliver the retained heartbeat on its original upstream connection";
  const deliveredMs = performance.now() - capturedAt;
  transport.socket.send(data);
  await expect.poll(() => transport.rejection?.code, { intervals: [30, 60, 120] }).toBeTruthy();
  const after = await read("alpha");
  const traces = await read("alpha", "/control-diagnostics");
  const rejected = traces.rejections.find(entry => entry.sequence === sequence && entry.code === transport.rejection.code);
  const expiredIntent = traces.traces.find(entry => entry.intent_id === intentId && entry.watchdog_expiry);
  const watchdog = expiredIntent?.watchdog_expiry;
  const schedulingDelayMs = watchdog
    ? (watchdog.watchdog_observed_monotonic - watchdog.lease_deadline_monotonic) * 1000
    : null;
  await record("Original unchanged heartbeat rejected", {
    sequence, frame, forward, turn, delivered_at_ms: deliveredMs, error: transport.rejection,
    diagnostic: rejected, state: summary(after), loss_case: label,
    requested_hold_ms: holdMs, actual_hold_ms: actualHoldMs,
    watchdog: watchdog ? {
      ...watchdog, intent_id: expiredIntent.intent_id, scheduling_delay_ms: schedulingDelayMs,
      stop_acknowledged_at: expired.control.last_ack_at,
    } : null,
  });
  expect(intentId).toBeTruthy();
  expect(watchdog?.sequence).toBe(expiredIntent?.last_sequence);
  expect(watchdog?.sequence).toBeLessThan(sequence);
  expect(schedulingDelayMs).toBeGreaterThanOrEqual(0);
  expect(rejected).toBeTruthy();
  expect(["NOT_CONTROLLER", "STALE_CONTROL", "STALE_FRAME"]).toContain(transport.rejection.code);
  expect(after.control.armed).toBe(false);
  expect(after.control.command.vx_cm_s).toBe(0);
  expect(after.control.command.vy_cm_s).toBe(0);
  expect(after.control.command.yaw_rate_rad_s).toBe(0);
  expect(sdk(after).command_count).toBe(sdk(stoppedSdk).command_count);
  await recordPoseWindow(`${label}: motion after observing a newer SDK stop count`,
    expired.control.last_ack_at, sdk(moving));
  transport.socket.close();
}

try {
  browserServer = await openServer();
  const directBrowser = await chromium.connect(browserServer.wsEndpoint());
  const directContext = await directBrowser.newContext(contextOptions);
  visiblePage = await directContext.newPage();
  await visiblePage.goto(operatorUrl);
  await visiblePage.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(visiblePage, "Open Field Console").click();
  await visiblePage.getByRole("combobox", { name: "Select robot" }).selectOption("alpha");
  await visiblePage.waitForURL(alphaPath);
  await button(visiblePage, "Drive").click();
  const authorizedState = await directContext.storageState();
  observerContext = await observer.newContext({
    ...contextOptions, storageState: authorizedState, permissions: ["clipboard-read", "clipboard-write"],
  });
  const peers = { bravo: await read("bravo"), charlie: await read("charlie") };
  if (observeContacts) {
    step = "connect the read-only physics contacts observer to Alpha Gazebo";
    timeline.contact_source = contactSource;
    contactProbe = await startContactProbe({ scoped: contactSource === "ground-plane" });
    await expect.poll(() => contactProbe.samples.some(sample => sample.pairs.length > 0),
      { timeout: 35000 }).toBe(true);
  }
  if (observeStampedWorldPose) {
    step = "connect the read-only stamped model pose observer to Alpha Gazebo";
    worldPoseProbe = await startWorldPoseProbe();
    await expect.poll(() => worldPoseProbe.samples.length, { timeout: 8000 }).toBeGreaterThan(2);
  }
  step = "connect the independent read-only observer to Alpha Gazebo before Arm";
  nativeProbe = await startGazeboPoseProbe({
    withControllers: controllerProbe, withFootKinematics: observeFootKinematics,
  });
  await expect.poll(() => nativeProbe.samples.length, { timeout: 8000 }).toBeGreaterThan(2);
  if (observeFootKinematics) {
    await expect.poll(() => nativeProbe.samples.some(sample => sample.footKinematics?.states.length),
      { timeout: 8000 }).toBe(true);
  }

  step = `kill the direct Chromium connection while ${input.label} is held`;
  await directBrowserLoss(visiblePage, "Direct loss");

  step = "reopen, hold a genuine heartbeat, then lose the Chromium process with the upstream still connected";
  await halfOpenBrowserLoss(authorizedState);
  for (const robot of ["bravo", "charlie"]) {
    const current = await read(robot);
    expect(source(current)).toBe(source(peers[robot]));
    expect(current.camera.frame_id).not.toBe(peers[robot].camera.frame_id);
    expect(sdk(current).command_count).toBe(sdk(peers[robot]).command_count);
  }

  step = "reopen Drive and explicitly Arm, move and release";
  visiblePage = await observerContext.newPage();
  await visiblePage.goto(alphaPath);
  await button(visiblePage, "Drive").click();
  await expect(button(visiblePage, "Arm controls")).toBeEnabled();
  expect((await read("alpha")).control.armed).toBe(false);
  await expect(visiblePage.getByText("Zero command acknowledged", { exact: true })).toBeVisible();
  await expect(visiblePage.getByText("Press Arm controls to continue.", { exact: true })).toBeVisible();
  await visiblePage.screenshot({ path: artifacts + "/drive-reopened-disarmed.png" });
  await button(visiblePage, "Copy error").click();
  let copied;
  await expect.poll(async () => copied = await visiblePage.evaluate(() => navigator.clipboard.readText()))
    .toContain("command_expired");
  expect(copied).toContain("Press Arm controls to continue.");
  await record("Reopened Drive offered explicit rearm and copied the same error", { copied });
  const recovered = await startMovement(visiblePage);
  await visiblePage.mouse.up();
  let released;
  await expect.poll(async () => {
    released = await read("alpha");
    return released.control.command.vx_cm_s === 0 && released.control.command.yaw_rate_rad_s === 0 &&
      released.control.last_ack_at !== recovered.moving.control.last_ack_at;
  }, { intervals: [40, 70, 100] }).toBe(true);
  await record("Explicit recovery move followed by release", { state: summary(released) });
  beginPoseWindow(released);
  const stopClicked = performance.now();
  poseWindow.triggerAtMs = Date.now();
  await button(visiblePage, "STOP").click();
  const explicit = await awaitStop(released.control.last_ack_at, stopClicked, "Explicit recovery STOP confirmed");
  await recordPoseWindow("Explicit Stop: motion around adapter ACK", explicit.control.last_ack_at);

  step = `activate STOP through the keyboard with ${input.label} still held down`;
  const heldButton = button(visiblePage, input.label);
  await heldButton.evaluate(node => {
    window.drivePointerEvents = [];
    for (const name of ["pointerdown", "pointerup", "pointercancel", "lostpointercapture", "blur"])
      node.addEventListener(name, () => window.drivePointerEvents.push(name));
  });
  const held = await startMovement(visiblePage);
  beginPoseWindow(held.moving);
  await expect(heldButton).toHaveAttribute("aria-pressed", "true");
  const stopRequest = visiblePage.waitForResponse(reply =>
    reply.request().method() === "POST" && new URL(reply.url()).pathname === "/api/robots/alpha/stop");
  const stopPressed = performance.now();
  poseWindow.triggerAtMs = Date.now();
  await button(visiblePage, "STOP").press("Space");
  const response = await stopRequest;
  expect(response.status()).toBe(200);
  const heldStop = await awaitStop(held.moving.control.last_ack_at, stopPressed, `STOP acknowledged while ${input.label} was held`);
  const heldEvents = await visiblePage.evaluate(() => window.drivePointerEvents);
  await record(`${input.label} pointer events at STOP acknowledgement`, { events: heldEvents, request: await response.json() });
  expect(heldEvents).toContain("pointerdown");
  expect(heldEvents).not.toContain("pointerup");
  expect(heldEvents).not.toContain("pointercancel");
  expect(heldEvents).not.toContain("blur");
  await visiblePage.mouse.up();
  const heldSdkStop = await awaitSdkStop(sdk(held.moving), stopPressed);
  await expect(button(visiblePage, "Arm controls")).toBeEnabled();
  await recordPoseWindow(`Keyboard STOP while ${input.label} was held`, heldStop.control.last_ack_at, sdk(held.moving));
  const afterHeldStop = await read("alpha");
  expect(afterHeldStop.control.armed).toBe(false);
  expect(sdk(afterHeldStop).command_count).toBe(sdk(heldSdkStop).command_count);
  await visiblePage.screenshot({ path: artifacts + "/drive-keyboard-stop.png" });

  if (directSweep) {
    const recoveryPage = visiblePage;
    for (const holdMs of lossHoldOffsetsMs) {
      step = `repeat the direct browser loss after a ${holdMs} ms additional hold`;
      browserServer = await openServer();
      const driver = await chromium.connect(browserServer.wsEndpoint());
      const context = await driver.newContext({ ...contextOptions, storageState: authorizedState });
      visiblePage = await context.newPage();
      await visiblePage.goto(alphaPath);
      await button(visiblePage, "Drive").click();
      expect((await read("alpha")).control.armed).toBe(false);
      await directBrowserLoss(visiblePage, `Direct loss (+${holdMs} ms)`, holdMs);
    }
    visiblePage = recoveryPage;
    step = "check peer camera and SDK isolation throughout the direct-loss sweep";
    for (const robot of ["bravo", "charlie"]) {
      const current = await read(robot);
      expect(source(current)).toBe(source(peers[robot]));
      expect(current.camera.frame_id).not.toBe(peers[robot].camera.frame_id);
      expect(sdk(current).command_count).toBe(sdk(peers[robot]).command_count);
    }
  }
  if (halfOpenSweep) {
    const recoveryPage = visiblePage;
    for (const holdMs of lossHoldOffsetsMs) {
      step = `repeat the half-open transport loss after a ${holdMs} ms additional hold`;
      await halfOpenBrowserLoss(authorizedState, `Half-open transport (+${holdMs} ms)`, holdMs);
    }
    visiblePage = recoveryPage;
    step = "check peer camera and SDK isolation throughout the half-open sweep";
    for (const robot of ["bravo", "charlie"]) {
      const current = await read(robot);
      expect(source(current)).toBe(source(peers[robot]));
      expect(current.camera.frame_id).not.toBe(peers[robot].camera.frame_id);
      expect(sdk(current).command_count).toBe(sdk(peers[robot]).command_count);
    }
  }
  timeline.expedited_stops = timeline.stages.flatMap(stage => {
    const advance = stage.sdk_stop_timing?.publication?.started_before_regular_tick_ms;
    return advance > 0 ? [{ case: stage.name, started_before_regular_tick_ms: advance }] : [];
  });
  if (requireExpeditedHalt) {
    step = "verify the original SDK received zero on an expedited bridge tick";
    expect(timeline.expedited_stops.length).toBeGreaterThan(0);
  }
  step = "evaluate the motion windows without concealing the earlier displacement";
  expect(timeline.settling.filter(result =>
    !result.passed || !result.coverage_complete ||
    result.native_ack_endpoint_passed !== true ||
    (turning && !Number.isFinite(result.native_ack_endpoint_yaw_rad)) ||
    (contactProbe && result.contact_samples_in_window < 2) ||
    (requireExpandedEvidence && (result.sdk_timing_complete === false ||
      result.pulse_joint_evidence_complete === false || result.controller_evidence_complete === false)),
  )).toEqual([]);
} catch (error) {
  timeline.failure = { step, message: String(error), upstream_error: transport?.socketError };
  if (observerContext) {
    try {
      timeline.failure.alpha = summary(await read("alpha"));
    } catch (diagnosticError) {
      timeline.failure.status_read_error = String(diagnosticError);
    }
  }
  if (visiblePage && !visiblePage.isClosed()) {
    await visiblePage.screenshot({ path: artifacts + "/drive-loss-failure.png" }).catch(() => {});
  }
  await save();
  throw error;
} finally {
  if (worldPoseProbe) {
    timeline.world_pose_probe = await worldPoseProbe.close();
    await save();
    if (timeline.world_pose_probe.code !== 0 || timeline.world_pose_probe.errors.length ||
        timeline.world_pose_probe.stream_errors.length) process.exitCode = 1;
  }
  if (contactProbe) {
    timeline.contact_probe = await contactProbe.close();
    await save();
    if (timeline.contact_probe.code !== 0 || timeline.contact_probe.errors.length ||
        timeline.contact_probe.stream_errors.length) process.exitCode = 1;
  }
  if (nativeProbe) {
    timeline.native_probe = await nativeProbe.close();
    await save();
    if (timeline.native_probe.code !== 0 || timeline.native_probe.errors.length ||
        timeline.native_probe.stream_errors.length) process.exitCode = 1;
  }
  if (transport?.socket?.readyState === WebSocket.OPEN) transport.socket.close();
  if (browserServer) await browserServer.close();
  await observer.close();
}
