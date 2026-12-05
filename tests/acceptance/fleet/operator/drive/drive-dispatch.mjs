import { mkdir, readFile, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { artifacts, button, chromium, credential, env, expect, operatorUrl } from "../../support/browser.mjs";
import { forwardTravelCm } from "../../support/measured-motion.mjs";
import { writeFleetReport } from "../../support/report.mjs";

const alphaUrl = operatorUrl + "/robots/alpha";
const api = operatorUrl + "/api/robots/alpha";
const probe = join(env.SCOUT_FLEET_MANAGEMENT, "dispatch-probe");
const report = {};
const save = () => writeFleetReport(join(artifacts, "drive-dispatch.json"), report);
const mark = name => writeFile(join(probe, name), "");
const sdk = state => state.simulation?.backend_status?.latest_sdk_target;
const pose = state => state.telemetry.measured_pose?.fresh ? state.telemetry.measured_pose.pose : null;
const moving = packet => packet.operation === "drive" &&
  Object.values(packet.velocity).some(value => Number(value) !== 0);
const browser = await chromium.launch({ args: ["--disable-gpu"] });
const page = await browser.newPage({ viewport: { width: 1200, height: 720 } });
let step = "pair and open Alpha Drive";
await mkdir(probe, { mode: 0o700 });

async function readProbe(name, parse) {
  try {
    return parse(await readFile(join(probe, name), "utf8"));
  } catch (error) {
    if (error.code === "ENOENT") return null;
    throw error;
  }
}

const packets = async () => (await readProbe("packets.jsonl", text =>
  text.trim().split("\n").filter(Boolean).map(line => JSON.parse(line)))) ?? [];

async function state() {
  const reply = await page.request.get(api + "/state", { timeout: 2000 });
  try {
    expect(reply.ok()).toBe(true);
    return await reply.json();
  } finally {
    await reply.dispose();
  }
}

async function armAndHoldForward() {
  await expect(button(page, "Arm controls")).toBeEnabled();
  await button(page, "Arm controls").click();
  const forward = button(page, "Forward");
  await expect(forward).toBeEnabled();
  await forward.hover();
  await page.mouse.down();
}

async function stopWithKeyboard() {
  const reply = page.waitForResponse(response =>
    response.url() === api + "/stop" && response.request().method() === "POST");
  await button(page, "STOP").press("Space");
  const result = await reply;
  expect(result.status()).toBe(200);
  return await result.json();
}

async function waitForZero(previousAck) {
  let latest;
  await expect.poll(async () => {
    latest = await state();
    return !latest.control.armed && latest.control.stop_acknowledged &&
      Boolean(latest.control.last_ack_at && latest.control.last_ack_at !== previousAck);
  }, { timeout: 3500 }).toBe(true);
  return latest;
}

try {
  await page.goto(operatorUrl);
  await page.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(page, "Open Field Console").click();
  await page.getByRole("combobox", { name: "Select robot" }).selectOption("alpha");
  await page.waitForURL(alphaUrl);
  await button(page, "Drive").click();
  await page.getByRole("slider", { name: "Joystick speed" }).fill("16");
  let initial;
  await expect.poll(async () => {
    initial = await state();
    return Boolean(pose(initial) && sdk(initial));
  }).toBe(true);

  step = "prepare a real Forward without writing a command packet";
  await mark("pause-next-motion");
  await armAndHoldForward();
  let prepared;
  await expect.poll(async () => {
    prepared = await readProbe("command-prepared", JSON.parse);
    return prepared?.forward_cm_s;
  }, { timeout: 2500 }).toBe(16);
  expect(await packets()).toEqual([]);
  report.prepared = prepared;

  step = "revoke the staged command with the visible STOP";
  report.stop_response = await stopWithKeyboard();
  const revoked = await state();
  expect(revoked.control.armed).toBe(false);
  expect(revoked.control.stop_acknowledged).toBe(false);
  expect(await packets()).toEqual([]);
  await mark("resume-dispatch");
  const stopped = await waitForZero(initial.control.last_ack_at);
  await page.mouse.up();
  report.after_stop = { ack: stopped.control.last_ack_at, sdk: sdk(stopped) };
  report.stopped_packets = await packets();
  expect(await readProbe("barrier-timed-out", Boolean)).toBeNull();
  expect(report.stopped_packets.some(packet => packet.operation === "halt")).toBe(true);
  await page.screenshot({ path: join(artifacts, "dispatch-stopped.png") });

  step = "explicitly rearm and verify actual Gazebo travel through the original SDK";
  let rearmBaseline;
  await expect.poll(async () => {
    rearmBaseline = await state();
    return Boolean(pose(rearmBaseline) && sdk(rearmBaseline));
  }).toBe(true);
  await armAndHoldForward();
  let observed;
  await expect.poll(async () => {
    observed = await state();
    return Boolean(pose(observed) && sdk(observed)?.session === sdk(rearmBaseline)?.session &&
      sdk(observed).command_count > sdk(rearmBaseline).command_count &&
      forwardTravelCm(pose(rearmBaseline), pose(observed)) > 1);
  }, { timeout: 3000 }).toBe(true);
  report.rearmed_travel_cm = forwardTravelCm(pose(rearmBaseline), pose(observed));
  report.rearmed_packets = (await packets()).slice(report.stopped_packets.length);
  expect(report.rearmed_packets.some(moving)).toBe(true);
  await stopWithKeyboard();
  report.final_zero_ack = (await waitForZero(observed.control.last_ack_at)).control.last_ack_at;
  await page.mouse.up();

  step = "reject a stale forward write after the original Stop request";
  const stale = report.stopped_packets.filter(moving);
  expect(stale, "Only zero may reach the relay from the revoked epoch").toEqual([]);
  report.status = "PASS";
} catch (error) {
  report.failure = { step, message: String(error) };
  await page.screenshot({ path: join(artifacts, "dispatch-failure.png") }).catch(() => {});
  throw error;
} finally {
  await mark("resume-dispatch");
  await save();
  await browser.close();
}
