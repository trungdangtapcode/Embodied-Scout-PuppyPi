import { join } from "node:path";
import { artifacts, button, chromium, credential, expect, operatorUrl } from "../../support/browser.mjs";
import {
  forwardTravelCm, measureNativeStopWindow, stopEndpointLimitCm, stopWindowMs, yawChangeRad,
} from "../../support/measured-motion.mjs";
import { writeFleetReport } from "../../support/report.mjs";
import { startGazeboPoseProbe } from "./probes/gazebo-observer.mjs";

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const desktop = await browser.newContext({ viewport: { width: 1200, height: 720 } });
const alphaUrl = operatorUrl + "/robots/alpha";
const requestedSpeed = 16;
const report = { cases: [] };
const save = () => writeFleetReport(join(artifacts, "drive-directions.json"), report);
const sdk = state => state.simulation?.backend_status?.latest_sdk_target;
const pose = state => state.telemetry.measured_pose?.fresh ? state.telemetry.measured_pose.pose : null;
const zeroCommand = ({ control: { command } }) =>
  !command.vx_cm_s && !command.vy_cm_s && !command.yaw_rate_rad_s;

async function state(page, robot = "alpha") {
  const response = await page.request.get(operatorUrl + "/api/robots/" + robot + "/state", { timeout: 2000 });
  try {
    expect(response.status()).toBe(200);
    return await response.json();
  } finally {
    await response.dispose();
  }
}

const snapshot = result => ({
  pose: pose(result), sdk: sdk(result), camera: result.camera.frame_id,
  command: { vx_cm_s: result.control.command.vx_cm_s, vy_cm_s: result.control.command.vy_cm_s,
    yaw_rate_rad_s: result.control.command.yaw_rate_rad_s },
  armed: result.control.armed, ack: result.control.last_ack_at,
  fault: result.simulation?.fault,
});

async function openDrive(page) {
  await page.goto(alphaUrl);
  await button(page, "Drive").click();
  await page.getByRole("slider", { name: "Joystick speed" }).fill(String(requestedSpeed));
}

async function diagonalTouch(page, context) {
  await button(page, "Joystick").click();
  const stick = page.getByRole("group", { name: "Proportional joystick" });
  await expect(stick).toHaveAttribute("aria-disabled", "false");
  const rect = await stick.boundingBox();
  const cdp = await context.newCDPSession(page);
  try {
    await cdp.send("Input.dispatchTouchEvent", {
      type: "touchStart",
      touchPoints: [{ x: rect.x + rect.width * 0.2, y: rect.y + rect.height * 0.2, id: 1 }],
    });
  } catch (error) {
    await cdp.detach();
    throw error;
  }
  return async () => {
    try {
      await cdp.send("Input.dispatchTouchEvent", { type: "touchCancel", touchPoints: [] });
    } finally {
      await cdp.detach();
    }
  };
}

async function holdDirection(page, name) {
  const direction = button(page, name);
  await expect(direction).toBeEnabled();
  await direction.hover();
  await page.mouse.down();
  return () => page.mouse.up();
}

let native;
async function exercise(page, scenario) {
  const { name, forward, turn, start, heldStop } = scenario;
  const evidence = { name, status: "FAIL" };
  report.cases.push(evidence);
  let release;
  let latest;
  try {
    await expect(button(page, "Arm controls")).toBeEnabled();
    await button(page, "Arm controls").click();
    const before = await state(page);
    expect(pose(before)).toBeTruthy();
    evidence.initial = snapshot(before);
    release = await start();
    await expect.poll(async () => {
      latest = await state(page);
      const current = pose(latest);
      const signedTravel = current && forwardTravelCm(pose(before), current);
      const yaw = current && yawChangeRad(pose(before), current);
      evidence.motion = { ...snapshot(latest), signed_travel_cm: signedTravel, yaw_rad: yaw };
      return Boolean(current && latest.control.armed && sdk(latest)?.session === sdk(before).session &&
        sdk(latest).command_count > sdk(before).command_count &&
        Math.abs(latest.control.command.vx_cm_s - forward * requestedSpeed) < 1e-6 &&
        Math.sign(latest.control.command.yaw_rate_rad_s) === turn &&
        (!forward || forward * signedTravel > 1) && (!turn || turn * yaw > 0.05));
    }, { timeout: 3000, intervals: [40, 65, 100] }).toBe(true);
    const moving = latest;
    evidence.stop_action_at_unix_ms = Date.now();
    if (heldStop) {
      await page.keyboard.press("Enter");
    } else {
      const finish = release;
      release = null;
      await finish();
    }
    await expect.poll(async () => {
      latest = await state(page);
      return Boolean(zeroCommand(latest) &&
        latest.control.last_ack_at !== moving.control.last_ack_at &&
        sdk(latest)?.session === sdk(moving).session && sdk(latest).stop_count > sdk(moving).stop_count &&
        (!heldStop || (!latest.control.armed && latest.control.stop_acknowledged)));
    }, { timeout: 2000, intervals: [35, 50, 80] }).toBe(true);
    evidence.zero = snapshot(latest);
    if (release) {
      const finish = release;
      release = null;
      await finish();
    }
    const ack = evidence.zero.ack;
    const end = Date.parse(ack) + stopWindowMs;
    await expect.poll(() => native.samples.at(-1)?.receivedAtMs ?? 0).toBeGreaterThanOrEqual(end);
    const motion = measureNativeStopWindow(native.samples, ack);
    evidence.stop_window = motion;
    expect(motion.coverage_complete).toBe(true);
    evidence.yaw_endpoint_rad = motion.observed_pre_ack_to_end_yaw_rad;
    latest = await state(page);
    evidence.after_stop_window = snapshot(latest);
    expect(zeroCommand(latest)).toBe(true);
    expect(sdk(latest).command_count).toBe(evidence.zero.sdk.command_count);
    expect(sdk(latest).stop_count).toBe(evidence.zero.sdk.stop_count);
    if (heldStop) expect(latest.control.armed).toBe(false);
    else {
      expect(latest.control.armed).toBe(true);
      expect(latest.control.last_ack_at).not.toBe(evidence.zero.ack);
    }
    expect(motion.observed_pre_ack_to_end_cm).toBeLessThan(stopEndpointLimitCm);
    evidence.status = "PASS";
  } catch (error) {
    evidence.failure = String(error);
    if (latest) evidence.last_state = snapshot(latest);
    await page.screenshot({ path: join(artifacts, name + "-failure.png") }).catch(() => {});
  } finally {
    await release?.();
    if ((await state(page)).control.armed) await button(page, "STOP").click();
    await save();
  }
}

try {
  const page = await desktop.newPage();
  await page.goto(operatorUrl);
  await page.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(page, "Open Field Console").click();
  await page.getByRole("combobox", { name: "Select robot" }).selectOption("alpha");
  await page.waitForURL(alphaUrl);
  await openDrive(page);
  const peers = new Map();
  for (const name of ["bravo", "charlie"]) peers.set(name, snapshot(await state(page, name)));
  native = await startGazeboPoseProbe({ withControllers: false, withFootKinematics: false });
  await expect.poll(() => native.samples.length).toBeGreaterThan(2);
  await exercise(page, { name: "reverse-pointer-release", forward: -1, turn: 0,
    start: () => holdDirection(page, "Reverse") });
  await exercise(page, { name: "left-keyboard-release", forward: 0, turn: 1, start: async () => {
    const left = button(page, "Turn left");
    await expect(left).toBeEnabled();
    await left.focus();
    await page.keyboard.down("Space");
    return () => page.keyboard.up("Space");
  } });
  await exercise(page, { name: "right-held-global-stop", forward: 0, turn: -1, heldStop: true, start: async () => {
    await button(page, "STOP").focus();
    return holdDirection(page, "Turn right");
  } });
  const touch = await browser.newContext({
    viewport: { width: 844, height: 390 }, hasTouch: true, isMobile: true,
    storageState: await desktop.storageState(),
  });
  await page.close();
  const touchPage = await touch.newPage();
  await openDrive(touchPage);
  await exercise(touchPage, { name: "touch-diagonal-cancel", forward: 1, turn: 1,
    start: () => diagonalTouch(touchPage, touch) });
  report.peers = [];
  for (const [name, before] of peers) {
    const after = snapshot(await state(touchPage, name));
    report.peers.push({ name, before, after });
    expect(after.camera.split(":")[0]).toBe(before.camera.split(":")[0]);
    expect(after.camera).not.toBe(before.camera);
    expect(after.sdk.session).toBe(before.sdk.session);
    expect(after.sdk.command_count).toBe(before.sdk.command_count);
  }
  expect(report.cases.filter(item => item.status !== "PASS").map(item => item.name)).toEqual([]);
} catch (error) {
  report.failure = String(error);
  throw error;
} finally {
  if (native) {
    report.native_observer = await native.close();
    if (report.native_observer.code !== 0 || report.native_observer.errors.length ||
        report.native_observer.stream_errors.length) process.exitCode = 1;
  }
  await save();
  await browser.close();
}
