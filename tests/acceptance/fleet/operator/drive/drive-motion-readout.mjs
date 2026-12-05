import { join } from "node:path";
import { setTimeout as delay } from "node:timers/promises";
import { artifacts, button, chromium, credential, expect, operatorUrl } from "../../support/browser.mjs";
import { writeFleetReport } from "../../support/report.mjs";

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const page = await browser.newPage({ viewport: { width: 667, height: 375 }, hasTouch: true, isMobile: true });
const report = { stages: [] };
const save = () => writeFleetReport(join(artifacts, "drive-motion-readout.json"), report);
const readout = page.getByTitle("Gazebo body motion");
const stop = button(page, "STOP");
const arm = button(page, "Arm controls");
const delivered = new Map();
let upstreamStatus;
let holdStatus = false;
let delayedStatus;
let pointerHeld = false;
let step = "pair and open Drive in landscape";
const sdk = status => status?.simulation?.backend_status?.latest_sdk_target;
const zero = status => {
  const command = status?.control.command;
  return command && command.vx_cm_s === 0 && command.vy_cm_s === 0 && command.yaw_rate_rad_s === 0;
};

await page.routeWebSocket(/\/api\/robots\/alpha\/live$/, route => {
  const server = route.connectToServer();
  server.onMessage(message => {
    const status = JSON.parse(String(message));
    if (status.type === "status") {
      upstreamStatus = status;
      const motion = status.telemetry?.measured_pose;
      if (holdStatus) {
        if (!delayedStatus && motion?.fresh) {
          delayedStatus = { motion, heldAt: performance.now(), deliver: () => route.send(message) };
        }
        return;
      }
      if (motion) {
        delivered.set(String(motion.received_unix_ns), { motion, ack: status.control.last_ack_at });
        if (delivered.size > 100) delivered.delete(delivered.keys().next().value);
      }
    }
    route.send(message);
  });
});

async function observeReadout(condition = () => true) {
  let sample;
  await expect.poll(async () => {
    const rendered = await readout.evaluate(node => ({
      id: node.dataset.motionSample, text: node.textContent,
    }));
    const observation = delivered.get(rendered.id);
    if (!observation || !condition(observation)) return false;
    const { motion } = observation;
    const shown = /^Body (\d+\.\d) cm\/s · (-?\d+\.\d)°\/s$/.exec(rendered.text);
    if (!shown || shown[2] === "-0.0") return false;
    const speed = 100 * Math.hypot(motion.twist.vx_m_s, motion.twist.vy_m_s);
    const yaw = 180 / Math.PI * motion.twist.yaw_rad_s;
    sample = { ...observation, text: rendered.text };
    return motion.fresh && Math.abs(Number(shown[1]) - speed) <= 0.050001
      && Math.abs(Number(shown[2]) - yaw) <= 0.050001;
  }, { intervals: [25, 45, 75], timeout: 4000 }).toBe(true);
  return sample;
}

try {
  await page.goto(operatorUrl);
  await page.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(page, "Open Field Console").click();
  await page.getByRole("combobox", { name: "Select robot" }).selectOption("alpha");
  await page.waitForURL(operatorUrl + "/robots/alpha");
  await button(page, "Drive").click();
  await expect(arm).toBeEnabled();
  const initial = await observeReadout();
  const before = sdk(upstreamStatus);
  report.stages.push({ step, ...initial });

  step = "compare actual yaw and linear speed while turning";
  await arm.click();
  await stop.focus();
  const right = button(page, "Turn right");
  await expect(right).toBeEnabled();
  await right.hover();
  await page.mouse.down();
  pointerHeld = true;
  await expect.poll(() => sdk(upstreamStatus)?.command_count ?? -1).toBeGreaterThan(before.command_count);
  expect(upstreamStatus.control.command.yaw_rate_rad_s).toBeLessThan(0);
  const turning = await observeReadout(({ motion }) => motion.twist.yaw_rad_s < -0.05);
  const readingRect = await readout.boundingBox();
  const footerRect = await page.locator(".drive-status-summary").boundingBox();
  expect(readingRect.x).toBeGreaterThanOrEqual(footerRect.x);
  expect(readingRect.x + readingRect.width).toBeLessThanOrEqual(footerRect.x + footerRect.width);
  await expect(stop).toBeInViewport({ ratio: 1 });
  const moving = sdk(upstreamStatus);
  const priorAck = upstreamStatus.control.last_ack_at;
  report.stages.push({ step, ...turning, readingRect, footerRect });

  step = "verify a post-ACK body sample while Drive is disarmed";
  await page.keyboard.press("Enter");
  await expect.poll(() => Boolean(zero(upstreamStatus) && !upstreamStatus.control.armed
    && upstreamStatus.control.stop_acknowledged && upstreamStatus.control.last_ack_at !== priorAck
    && sdk(upstreamStatus)?.stop_count > moving.stop_count), { intervals: [20, 40, 80] }).toBe(true);
  const ack = upstreamStatus.control.last_ack_at;
  const stopped = sdk(upstreamStatus);
  expect(stopped.session).toBe(moving.session);
  const afterAck = await observeReadout(({ motion }) => motion.received_unix_ns / 1e6 >= Date.parse(ack));
  await expect(page.getByText("Zero command acknowledged", { exact: true })).toBeVisible();
  await page.screenshot({ path: join(artifacts, "drive-post-ack-body-motion.png") });
  await page.mouse.up();
  pointerHeld = false;
  expect(sdk(upstreamStatus).command_count).toBe(stopped.command_count);
  report.stages.push({ step, ...afterAck, sdk: stopped });

  step = "expire browser evidence and deliver one genuine status after its motion deadline";
  holdStatus = true;
  await expect(readout).toHaveText("Body motion unavailable");
  expect(zero(upstreamStatus)).toBe(true);
  expect(upstreamStatus.control.armed).toBe(false);
  expect(upstreamStatus.telemetry.measured_pose.fresh).toBe(true);
  await page.screenshot({ path: join(artifacts, "drive-body-motion-unavailable.png") });
  await expect.poll(() => Boolean(delayedStatus)).toBe(true);
  const ageBudgetMs = delayedStatus.motion.max_age_s * 1000;
  expect(ageBudgetMs).toBeGreaterThan(0);
  await readout.evaluate(node => {
    window.lateMotionSamples = [];
    window.lateMotionObserver = new MutationObserver(() => {
      if (node.dataset.motionSample) window.lateMotionSamples.push(node.dataset.motionSample);
    });
    window.lateMotionObserver.observe(node, { attributes: true, attributeFilter: ["data-motion-sample"] });
  });
  await delay(Math.max(0, delayedStatus.heldAt + ageBudgetMs + 50 - performance.now()));
  const heldMs = performance.now() - delayedStatus.heldAt;
  delayedStatus.deliver();
  await delay(ageBudgetMs + 50);
  const expiredAppearances = await page.evaluate(() => {
    window.lateMotionObserver.disconnect();
    return window.lateMotionSamples;
  });
  report.stages.push({ step, status_sample: delayedStatus.motion.received_unix_ns,
    host_sample_age_s: delayedStatus.motion.age_s, ageBudgetMs, heldMs, expiredAppearances });
  expect(expiredAppearances).toEqual([]);
  await expect(readout).toHaveText("Body motion unavailable");

  step = "resume genuine status delivery while disarmed";
  holdStatus = false;
  const restored = await observeReadout(({ motion }) => motion.received_unix_ns > afterAck.motion.received_unix_ns);
  expect(upstreamStatus.control.armed).toBe(false);
  expect(sdk(upstreamStatus).command_count).toBe(stopped.command_count);
  report.stages.push({ step, ...restored });
} catch (error) {
  report.failure = { step, message: String(error) };
  await page.screenshot({ path: join(artifacts, "drive-motion-readout-failure.png") }).catch(() => {});
  throw error;
} finally {
  if (pointerHeld) await page.mouse.up().catch(() => {});
  await save();
  await browser.close();
}
