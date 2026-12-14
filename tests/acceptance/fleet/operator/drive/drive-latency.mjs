import { join } from "node:path";
import { setTimeout as wait } from "node:timers/promises";
import { artifacts, button, credential, expect, launchBrowser, operatorUrl } from "../../support/browser.mjs";
import { forwardTravelCm } from "../../support/measured-motion.mjs";
import { writeFleetReport } from "../../support/report.mjs";

const browser = await launchBrowser("chromium");
const context = await browser.newContext({ viewport: { width: 900, height: 420 } });
await context.addInitScript(() => addEventListener("puppypi-camera-painted", event => {
  window.lastPaintedFrame = event.detail.frame_id;
}));
const page = await context.newPage();
const alphaPath = operatorUrl + "/robots/alpha";
const report = { stages: [], wire: [], faults: [] };
const save = () => writeFleetReport(join(artifacts, "drive-latency.json"), report);
const stage = async (name, details) => {
  report.stages.push({ name, ...details });
  await save();
};
const capture = (name) => page.screenshot({ path: join(artifacts, `${name}.png`) });
const arm = button(page, "Arm controls");
const forward = button(page, "Forward");
const banner = page.getByRole("alert");
const sdk = state => state.simulation?.backend_status?.latest_sdk_target;
const pose = state => state.telemetry.measured_pose?.fresh ? state.telemetry.measured_pose.pose : null;
const paintedFrame = () => page.evaluate(() => window.lastPaintedFrame);
const summary = state => ({
  frame: state.camera.frame_id,
  pose: pose(state),
  sdk: sdk(state),
  control: {
    reason: state.control.reason,
    armed: state.control.armed,
    command: state.control.command.vx_cm_s,
    ack: state.control.last_ack_at,
    ack_zero: state.control.stop_acknowledged,
    challenge_deadline_ms: state.control.drive_challenge_window_s * 1000,
    lease_ms: state.control.lease_s * 1000,
  },
  fault: state.simulation?.fault,
});

let step = "open Scout and select Alpha";
let held = false;
let uplinkMs = 200;
let downlinkMs = 200;
let cameraHoldMs = 0;
let holdRecoveryReply = false;
let heldRecoveryReply;
let releaseRecoveryReply;
const start = performance.now();
const timers = new Set();
await page.route("**/api/robots/alpha/frame.jpg?*", async route => {
  const delay = cameraHoldMs;
  if (delay) await wait(delay);
  await route.continue().catch(() => {}); // The browser can expire its own JPEG request.
});
await page.routeWebSocket("**/api/robots/alpha/live", client => {
  const host = client.connectToServer();
  const challenges = new Map();
  const connectionTimers = new Set();
  const scheduled = { uplink: 0, downlink: 0 };
  let closed = false;
  const enqueue = (lane, holdMs, raw, send) => {
    if (closed) return;
    const queuedAt = performance.now();
    const data = JSON.parse(String(raw));
    const challenge = data.control?.challenge ?? data.challenge;
    if (lane === "downlink" && data.type === "status" && challenge) {
      challenges.set(challenge, queuedAt);
      if (challenges.size > 96) challenges.delete(challenges.keys().next().value);
    }
    if (connectionTimers.size >= 32) {
      report.faults.push({ type: "proxy_capacity", lane, at_ms: queuedAt - start });
      void client.close();
      return;
    }
    const observedChallengeAt = challenges.get(challenge);
    // Leave messages unmodified and preserve order within each direction.
    scheduled[lane] = Math.max(scheduled[lane], queuedAt + holdMs);
    const timer = setTimeout(() => {
      connectionTimers.delete(timer);
      timers.delete(timer);
      const forwardedAt = performance.now();
      if (report.wire.length < 1000) {
        report.wire.push({
          lane, type: data.type, at_ms: forwardedAt - start, hold_ms: forwardedAt - queuedAt,
          challenge_age_at_proxy_ms: observedChallengeAt === undefined ? undefined : forwardedAt - observedChallengeAt,
          sequence: data.sequence, forward: data.forward, code: data.code, action: data.action,
        });
      }
      send(raw);
    }, Math.max(0, scheduled[lane] - performance.now()));
    connectionTimers.add(timer);
    timers.add(timer);
  };
  const bufferedReplies = [];
  const forwardReply = raw => enqueue("downlink", downlinkMs, raw, data => client.send(data));
  host.onMessage(raw => {
    if (!holdRecoveryReply) {
      forwardReply(raw);
      return;
    }
    const reply = JSON.parse(String(raw));
    if (!bufferedReplies.length && reply.code !== "NOT_CONTROLLER") {
      forwardReply(raw);
      return;
    }
    if (bufferedReplies.length === 32) {
      report.faults.push({ type: "recovery_buffer_capacity", at_ms: performance.now() - start });
      void client.close();
      return;
    }
    if (!bufferedReplies.length) {
      heldRecoveryReply = { code: reply.code, action: reply.action, captured_at_ms: performance.now() - start };
      releaseRecoveryReply = () => {
        holdRecoveryReply = false;
        heldRecoveryReply.released_at_ms = performance.now() - start;
        for (const message of bufferedReplies.splice(0)) forwardReply(message);
      };
    }
    bufferedReplies.push(raw);
  });
  client.onMessage(raw => enqueue("uplink", uplinkMs, raw, data => host.send(data)));
  const closePeer = (peer, code, reason) => {
    if (closed) return;
    closed = true;
    for (const timer of connectionTimers) {
      clearTimeout(timer);
      timers.delete(timer);
    }
    connectionTimers.clear();
    bufferedReplies.length = 0;
    void peer.close({ code, reason });
  };
  host.onClose((code, reason) => closePeer(client, code, reason));
  client.onClose((code, reason) => closePeer(host, code, reason));
});

async function read(robot = "alpha") {
  const response = await context.request.get(`${operatorUrl}/api/robots/${robot}/state`, { timeout: 2000 });
  try {
    expect(response.status()).toBe(200);
    return await response.json();
  } finally {
    await response.dispose();
  }
}

async function waitForZero(previous, { disarmed }) {
  let current;
  await expect.poll(async () => {
    current = await read();
    const { armed, stop_acknowledged, last_ack_at, command } = current.control;
    return Boolean(armed === !disarmed && (!disarmed || stop_acknowledged) &&
      last_ack_at && last_ack_at !== previous.control.last_ack_at &&
      !command.vx_cm_s && !command.vy_cm_s && !command.yaw_rate_rad_s &&
      sdk(current)?.session === sdk(previous)?.session && sdk(current)?.stop_count > sdk(previous)?.stop_count);
  }, { intervals: [40, 80, 120], timeout: 2000 }).toBe(true);
  return current;
}

async function pressForward(initial) {
  await expect(forward).toBeEnabled();
  await forward.hover();
  await page.mouse.down();
  held = true;
  let moving;
  await expect.poll(async () => {
    moving = await read();
    return moving.control.command.vx_cm_s > 0 && sdk(moving)?.command_count > sdk(initial)?.command_count &&
      !!pose(initial) && !!pose(moving) && forwardTravelCm(pose(initial), pose(moving)) > 0.5;
  }, { intervals: [40, 80, 120], timeout: 3500 }).toBe(true);
  return moving;
}

async function beginMotion(onArmClick) {
  const initial = await read();
  await expect(arm).toBeEnabled();
  await arm.click();
  await onArmClick?.();
  return { initial, moving: await pressForward(initial) };
}

async function releaseInput() {
  await page.mouse.up();
  held = false;
}

try {
  await page.goto(operatorUrl);
  await page.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(page, "Open Field Console").click();
  await page.getByRole("combobox", { name: "Select robot" }).selectOption("alpha");
  await page.waitForURL(alphaPath);
  await button(page, "Drive").click();
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
  await expect.poll(async () => {
    const state = await read();
    return !!(pose(state) && sdk(state) && state.camera.fresh);
  }).toBe(true);

  step = "hold and release Forward at 200 ms in each direction";
  const delayed = await beginMotion();
  const until = performance.now() + 2000;
  let stillMoving = delayed.moving;
  while (performance.now() < until) {
    await wait(80);
    stillMoving = await read();
    expect(stillMoving.control.armed).toBe(true);
    expect(stillMoving.control.command.vx_cm_s).toBeGreaterThan(0);
  }
  expect(sdk(stillMoving).session).toBe(sdk(delayed.moving).session);
  expect(pose(stillMoving)).toBeTruthy();
  expect(forwardTravelCm(pose(delayed.moving), pose(stillMoving))).toBeGreaterThan(0.5);
  await releaseInput();
  const returned = await waitForZero(stillMoving, { disarmed: false });
  await stage(step, { before: summary(delayed.initial), sustained: summary(stillMoving), released: summary(returned) });

  step = "pause status and JPEG delivery while armed at zero";
  const disarm = button(page, "Disarm and stop");
  await expect(disarm).toBeVisible();
  const neutralBounds = await disarm.boundingBox();
  const camera = page.getByAltText("Robot camera view");
  const beforeGap = await read();
  downlinkMs = 1400;
  cameraHoldMs = 850;
  await expect(page.getByText("Control updates delayed", { exact: true }).first()).toBeVisible();
  await expect(forward).toBeDisabled();
  await expect(disarm).toBeVisible();
  await expect(camera).toBeVisible();
  expect(await disarm.boundingBox()).toEqual(neutralBounds);
  await expect(page.getByText(/host disconnected/i)).toHaveCount(0);
  const duringGap = await read();
  expect(duringGap.control.armed).toBe(true);
  expect(duringGap.control.command.vx_cm_s).toBe(0);
  expect(sdk(duringGap).command_count).toBe(sdk(beforeGap).command_count);
  await capture("drive-latency-neutral-gap");
  downlinkMs = 0;
  cameraHoldMs = 0;
  await expect(forward).toBeEnabled();
  const afterGap = await read();
  expect(afterGap.control.armed).toBe(true);
  const resumed = await pressForward(afterGap);
  await releaseInput();
  const resumedZero = await waitForZero(resumed, { disarmed: false });
  await stage(step, {
    before: summary(beforeGap), during: summary(duringGap), after: summary(afterGap),
    fresh_press: summary(resumed), released: summary(resumedZero),
  });

  await button(page, "STOP").click();
  await expect(arm).toBeEnabled();

  step = "increase uplink delay during an established Forward hold";
  downlinkMs = 0;
  uplinkMs = 0;
  const near = await beginMotion();
  const peersBefore = await Promise.all([read("bravo"), read("charlie")]);
  const beforePaint = await paintedFrame();
  const disruptedAt = performance.now();
  holdRecoveryReply = true;
  uplinkMs = 650;
  const stopped = await waitForZero(near.moving, { disarmed: true });
  expect(stopped.control.armed).toBe(false);
  await expect(banner).toContainText(/lease expired|delayed|control update expired/i);
  await expect(forward).toBeDisabled();
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
  await capture("drive-latency-expired");
  await expect.poll(() => report.wire.some(record => record.lane === "uplink" && record.type === "drive" &&
    record.at_ms > disruptedAt - start && record.hold_ms >= 630)).toBe(true);
  await expect.poll(() => heldRecoveryReply?.code, { intervals: [25, 50, 100] }).toBe("NOT_CONTROLLER");
  const afterDelay = await read();
  expect(afterDelay.control.armed).toBe(false);
  expect(afterDelay.control.command.vx_cm_s).toBe(0);
  expect(sdk(afterDelay).command_count).toBe(sdk(stopped).command_count);
  let afterPaint;
  await expect.poll(async () => {
    afterPaint = await paintedFrame();
    return !!(beforePaint && afterPaint && afterPaint !== beforePaint &&
      afterPaint.split(":")[0] === beforePaint.split(":")[0]);
  }).toBe(true);
  const peersAfter = await Promise.all([read("bravo"), read("charlie")]);
  for (const [index, peer] of peersAfter.entries()) {
    expect(peer.camera.frame_id).not.toBe(peersBefore[index].camera.frame_id);
    expect(peer.control.armed).toBe(false);
  }
  await stage(step, { before: summary(near.moving), stopped: summary(stopped), after_delay: summary(afterDelay),
    painted_before: beforePaint, painted_after: afterPaint, peers: peersAfter.map(summary) });

  step = "restore link, release old gesture, then explicitly Arm again";
  await releaseInput();
  uplinkMs = 0;
  await expect(arm).toBeEnabled();
  expect((await read()).control.armed).toBe(false);
  const again = await beginMotion(async () => {
    await expect(button(page, "Arming…")).toBeVisible();
    report.recovery = { earlier_reply: heldRecoveryReply, arm_clicked_at_ms: performance.now() - start };
    releaseRecoveryReply();
  });
  const recoveryWire = report.wire.filter(record => record.at_ms >= report.recovery.arm_clicked_at_ms);
  const oldError = recoveryWire.find(record => record.code === "NOT_CONTROLLER" && record.action === "drive");
  const newArms = recoveryWire.filter(record => record.lane === "uplink" && record.type === "arm");
  const newAck = recoveryWire.find(record => record.lane === "downlink" && record.type === "armed");
  expect(newArms).toHaveLength(1);
  expect(oldError?.at_ms).toBeLessThan(newAck?.at_ms);
  Object.assign(report.recovery, { old_error: oldError, new_arm: newArms[0], new_ack: newAck });
  await releaseInput();
  const final = await waitForZero(again.moving, { disarmed: false });
  await button(page, "STOP").click();
  await expect(arm).toBeEnabled();
  await stage(step, { before: summary(again.initial), moving: summary(again.moving), stopped: summary(final) });
  expect(report.faults).toEqual([]);
  report.status = "PASS";
} catch (error) {
  report.status = "FAIL";
  report.failure = { step, detail: String(error), host: await read().then(summary).catch(() => null) };
  await capture("drive-latency-failure").catch(() => {});
  throw error;
} finally {
  if (held) await releaseInput().catch(() => {});
  for (const timer of timers) clearTimeout(timer);
  await browser.close();
  await save();
}
