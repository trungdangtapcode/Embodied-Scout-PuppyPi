import { writeFile } from "node:fs/promises";
import { chromium, expect } from "../../../../web/node_modules/@playwright/test/index.mjs";
import { artifacts, button, credential, operator } from "../browser.mjs";
import { forwardTravelCm, minimumForwardTravelCm } from "../../fleet/support/measured-motion.mjs";

const driverServer = await chromium.launchServer({ args: ["--disable-gpu"] });
const driverBrowser = await chromium.connect(driverServer.wsEndpoint());
const viewerBrowser = await chromium.launch({ args: ["--disable-gpu"] });
const viewport = { width: 1200, height: 720 };
const driver = await driverBrowser.newPage({ viewport });
const viewerContext = await viewerBrowser.newContext({ viewport });
let viewer = await viewerContext.newPage();
const pairingCode = credential("pairing-code.txt");
const report = {};
const sdk = state => state.simulation.backend_status.latest_sdk_target;
const pose = state => state.telemetry?.measured_pose;
let interruptViewerUplink = false;
let retainNextArm = false;
let retainedArm;
let retainedArmReply;
let viewerStatusCount = 0;
let viewerConnection;
const undelivered = [];
let step = "pair both browsers and get a fresh camera";
let stateContext = driver.context();

async function state() {
  const response = await stateContext.request.get(operator + "/api/state", { timeout: 3500 });
  try {
    expect(response.status()).toBe(200);
    return await response.json();
  } finally {
    await response.dispose();
  }
}

async function enter(page, paired = false) {
  await page.goto(operator);
  if (!paired) {
    const input = page.getByLabel("Pairing code", { exact: true });
    await input.fill(pairingCode);
    await input.press("Enter");
  }
  await button(page, "Drive").click();
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
}

async function inspectViewerLink(page) {
  await page.routeWebSocket(operator.replace(/^http/, "ws") + "/api/live", route => {
    const upstream = route.connectToServer();
    const issuedAt = new Map();
    upstream.onMessage(payload => {
      const message = JSON.parse(String(payload));
      if (message.type === "status") {
        viewerStatusCount++;
        viewerConnection = message.control.diagnostic_connection_id;
        issuedAt.set(message.control.challenge, message.server_time);
        if (issuedAt.size > 16) issuedAt.delete(issuedAt.keys().next().value);
      }
      if (retainedArm?.sent && !retainedArmReply && ["armed", "error"].includes(message.type)) {
        retainedArmReply = { type: message.type, code: message.code ?? null };
      }
      route.send(payload);
    });
    route.onMessage(payload => {
      const { type, challenge } = JSON.parse(String(payload));
      if (interruptViewerUplink) {
        undelivered.push(type);
        return;
      }
      if (retainNextArm && type === "arm") {
        retainNextArm = false;
        retainedArm = { issuedAt: issuedAt.get(challenge), sent: false, deliver: () => upstream.send(payload) };
        return;
      }
      upstream.send(payload);
    });
  });
}

async function signOut(page) {
  await button(page, "Console settings").press("Enter");
  const settings = page.getByRole("dialog", { name: "Console settings" });
  const logout = page.waitForResponse(response =>
    response.url() === operator + "/api/session" && response.request().method() === "DELETE");
  await button(settings, "Sign out this device").press("Enter");
  const outcome = await logout;
  expect(outcome.status()).toBe(200);
  await expect(page.getByLabel("Pairing code", { exact: true })).toBeVisible();
  const current = await page.request.get(operator + "/api/session");
  try {
    expect(current.status()).toBe(401);
    return current.status();
  } finally {
    await current.dispose();
  }
}

async function holdForward(page) {
  await expect(button(page, "Arm controls")).toBeEnabled({ timeout: 10000 });
  const before = await state();
  await button(page, "Arm controls").click();
  await expect(button(page, "Forward")).toBeEnabled();
  await button(page, "Forward").hover();
  await page.mouse.down();
  let live;
  let distance;
  await expect.poll(async () => {
    live = await state();
    distance = pose(live)?.fresh && pose(before)?.fresh
      ? forwardTravelCm(pose(before).pose, pose(live).pose) : 0;
    return sdk(live)?.command_count > sdk(before)?.command_count && live.control.command.vx_cm_s > 0
      ? distance : 0;
  }, { timeout: 3500, intervals: [40, 80, 120] }).toBeGreaterThan(minimumForwardTravelCm);
  return { live, distance };
}

function motion(state) {
  return {
    armed: state.control.armed,
    command: state.control.command.vx_cm_s,
    reason: state.control.reason,
    zero: state.control.stop_acknowledged,
    ack: state.control.last_ack_at,
    sdk: sdk(state),
    pose: pose(state),
  };
}

async function continued(before, key) {
  let current;
  await expect.poll(async () => {
    current = await state();
    const travel = pose(current)?.fresh && pose(before)?.fresh
      ? forwardTravelCm(pose(before).pose, pose(current).pose) : null;
    report[key] = { ...motion(current), forward_cm: travel };
    return Boolean(current.control.armed && current.control.command.vx_cm_s > 0 &&
      travel > minimumForwardTravelCm &&
      sdk(current)?.session === sdk(before).session &&
      sdk(current).stop_count === sdk(before).stop_count);
  }, { timeout: 1800, intervals: [40, 70, 120] }).toBe(true);
  return current;
}

async function stopped(before, key) {
  await expect.poll(async () => {
    const current = await state();
    report[key] = motion(current);
    return Boolean(!current.control.armed && current.control.command.vx_cm_s === 0 &&
      current.control.stop_acknowledged && current.control.last_ack_at !== before.control.last_ack_at &&
      sdk(current)?.session === sdk(before).session && sdk(current).stop_count > sdk(before).stop_count);
  }, { timeout: 4000, intervals: [50, 90, 140] }).toBe(true);
}

try {
  await driver.addInitScript(() => {
    window.driveBlurEvents = [];
    window.addEventListener("blur", () => window.driveBlurEvents.push(Date.now()));
  });
  await Promise.all([enter(driver), enter(viewer)]);
  step = "sign out from the independently paired observer while the driver moves";
  const separate = await holdForward(driver);
  report.before_independent_sign_out = { ...motion(separate.live), forward_cm: separate.distance };
  report.independent_sign_out_http = await signOut(viewer);
  await continued(separate.live, "after_independent_sign_out");
  await driver.mouse.up();
  await button(driver, "STOP").click();
  await stopped(separate.live, "after_independent_sign_out_driver_stop");
  await enter(viewer);
  stateContext = viewerContext;

  step = "open Source and registration then disconnect the observer during motion";
  const first = await holdForward(driver);
  report.before_source = { ...motion(first.live), forward_cm: first.distance };
  const source = button(viewer, "Source");
  await expect(button(viewer, "Arm controls")).toBeDisabled();
  const controlFeedback = viewer.locator(".drive-camera-authority");
  await expect(controlFeedback).toHaveText("Another operator has control");
  report.viewer_control_feedback = await controlFeedback.innerText();
  const guardedStop = await viewer.request.post(operator + "/api/stop?stationary_only=true");
  report.stationary_request_conflict = { status: guardedStop.status(), code: (await guardedStop.json()).error?.code };
  await guardedStop.dispose();
  expect(report.stationary_request_conflict).toEqual({ status: 409, code: "CONTROL_BUSY" });
  await source.press("Enter");
  await expect(viewer.getByRole("dialog", { name: "Source and implementation" })).toBeVisible();
  const afterSource = await continued(first.live, "after_source");
  await button(viewer.getByRole("dialog", { name: "Source and implementation" }), "Close").click();
  await button(viewer, "Camera tools").press("Enter");
  await button(viewer.getByRole("dialog", { name: "Camera tools" }), "Register object").press("Enter");
  await expect(viewer.getByText("Camera registration is disabled. Start the registration-enabled host.")).toBeVisible();
  const afterRegistration = await continued(afterSource, "after_opening_registration");
  await viewer.close();
  await continued(afterRegistration, "after_viewer_close");
  report.driver_blur = await driver.evaluate(() => window.driveBlurEvents);
  expect(report.driver_blur).toHaveLength(0);
  await driver.mouse.up();
  await button(driver, "STOP").click();
  await stopped(first.live, "driver_stop");

  step = "the observer uses the global STOP while the driver holds Forward";
  viewer = await viewerContext.newPage();
  await inspectViewerLink(viewer);
  await enter(viewer, true);
  const second = await holdForward(driver);
  report.before_observer_stop = { ...motion(second.live), forward_cm: second.distance };
  await button(viewer, "STOP").press("Enter");
  await stopped(second.live, "observer_stop");
  await driver.mouse.up();
  await expect(button(driver, "Forward")).toBeDisabled();
  await expect(button(viewer, "Forward")).toBeDisabled();

  step = "the observer uses STOP while only its WebSocket uplink is interrupted";
  const outage = await holdForward(driver);
  report.before_viewer_uplink_stop = { ...motion(outage.live), forward_cm: outage.distance };
  await expect(viewer.locator(".drive-camera-authority")).toHaveText("Another operator has control");
  const viewerBeforeStop = { statuses: viewerStatusCount, connection: viewerConnection };
  viewer.on("response", response => {
    if (response.url() === operator + "/api/stop" && response.request().method() === "POST") {
      report.viewer_stop_http = response.status();
    }
  });
  interruptViewerUplink = true;
  report.undelivered_viewer_messages = undelivered;
  try {
    await button(viewer, "STOP").press("Enter");
    await stopped(outage.live, "after_viewer_uplink_stop");
    expect(report.viewer_stop_http).toBe(200);
    expect(report.after_viewer_uplink_stop.reason).toBe("operator_stop");
    await expect.poll(() => viewerStatusCount).toBeGreaterThan(viewerBeforeStop.statuses);
    expect(viewerConnection).toBe(viewerBeforeStop.connection);
    report.viewer_downstream = {
      statuses_before: viewerBeforeStop.statuses, statuses_after: viewerStatusCount, same_connection: true,
    };
    await expect(button(driver, "Forward")).toBeDisabled();
    await new Promise(resolve => setTimeout(resolve, outage.live.control.lease_s * 1000));
    const stillStopped = await state();
    expect(stillStopped.control.armed).toBe(false);
    expect(stillStopped.control.command.vx_cm_s).toBe(0);
    expect(sdk(stillStopped).command_count).toBe(report.after_viewer_uplink_stop.sdk.command_count);
    report.held_driver_after_zero = motion(stillStopped);
    await viewer.screenshot({ path: artifacts + "/observer-uplink-stop.png" });
  } finally {
    interruptViewerUplink = false;
    await driver.mouse.up();
  }

  step = "deliver a retained Arm only after the viewer has stopped and confirmed zero";
  await expect(button(viewer, "Arm controls")).toBeEnabled({ timeout: 10000 });
  const beforeRetained = await state();
  retainNextArm = true;
  await button(viewer, "Arm controls").click();
  await expect.poll(() => !!retainedArm, { intervals: [20, 40, 60] }).toBe(true);
  await button(viewer, "STOP").press("Enter");
  await stopped(beforeRetained, "zero_before_retained_arm");
  retainedArm.sent = true;
  retainedArm.deliver();
  await expect.poll(() => retainedArmReply, { intervals: [20, 40, 60] })
    .toEqual({ type: "error", code: "STALE_CONTROL" });
  const afterRetained = await state();
  const challengeUpperAgeMs = Date.parse(afterRetained.server_time) - Date.parse(retainedArm.issuedAt);
  const challengeWindowMs = beforeRetained.control.challenge_window_s * 1000;
  report.retained_arm = { challengeUpperAgeMs, challengeWindowMs,
    reply: retainedArmReply, after: motion(afterRetained) };
  expect(challengeUpperAgeMs).toBeGreaterThanOrEqual(0);
  expect(challengeUpperAgeMs).toBeLessThan(challengeWindowMs);
  expect(afterRetained.control.armed).toBe(false);
  expect(afterRetained.control.command.vx_cm_s).toBe(0);

  step = "the observer opens Telemetry while the driver moves and uses its STOP";
  const fromTelemetry = await holdForward(driver);
  await button(viewer, "Telemetry").press("Enter");
  const telemetry = viewer.getByRole("dialog", { name: "Telemetry Console" });
  await expect(telemetry).toBeVisible();
  const duringTelemetry = await continued(fromTelemetry.live, "after_opening_telemetry");
  await button(telemetry, "STOP").press("Enter");
  await stopped(duringTelemetry, "telemetry_stop");
  await driver.mouse.up();
  await button(telemetry, "Close telemetry").click();

  step = "kill the driving browser while it holds Forward and take over explicitly";
  const third = await holdForward(driver);
  report.before_driver_loss = { ...motion(third.live), forward_cm: third.distance };
  const child = driverServer.process();
  const browserExit = new Promise(resolve => child.once("exit", (_, signal) => resolve(signal)));
  expect(child.kill("SIGKILL")).toBe(true);
  report.driver_exit = await browserExit;
  expect(report.driver_exit).toBe("SIGKILL");
  await stopped(third.live, "driver_disconnect");
  expect(report.driver_disconnect.reason).toBe("operator_disconnected");
  const takeover = await holdForward(viewer);
  report.takeover = { ...motion(takeover.live), forward_cm: takeover.distance };
  await viewer.mouse.up();
  await button(viewer, "STOP").click();
  await stopped(takeover.live, "takeover_stop");
  await viewer.screenshot({ path: artifacts + "/owner-takeover-stopped.png" });

  step = "sign out a second tab of the driving session while Forward is held";
  const monitor = await viewerBrowser.newPage({ viewport });
  await enter(monitor);
  stateContext = monitor.context();
  const sibling = await viewerContext.newPage();
  await enter(sibling, true);
  const shared = await holdForward(viewer);
  report.before_shared_sign_out = { ...motion(shared.live), forward_cm: shared.distance };
  report.shared_sign_out_http = await signOut(sibling);
  await stopped(shared.live, "shared_sign_out_stop");
  await expect(viewer.getByLabel("Pairing code", { exact: true })).toBeVisible();
  await expect(viewer.getByAltText("Robot camera view")).toHaveCount(0);
  await expect(monitor.getByAltText("Robot camera view")).toBeVisible();
  report.shared_sign_out_peer_camera = (await state()).camera.frame_id;
  await monitor.screenshot({ path: artifacts + "/shared-sign-out-independent-monitor.png" });
} catch (error) {
  report.failure = { step, message: String(error) };
  if (!driver.isClosed())
    report.driver_blur = await driver.evaluate(() => window.driveBlurEvents).catch(() => null);
  for (const [name, page] of Object.entries({ driver, viewer })) {
    if (!page.isClosed())
      await page.screenshot({ path: artifacts + "/" + name + "-ownership-failure.png" }).catch(() => {});
  }
  throw error;
} finally {
  await writeFile(artifacts + "/control-ownership.json", JSON.stringify(report, null, 2) + "\n");
  await Promise.all([driverServer.close(), viewerBrowser.close()]);
}
