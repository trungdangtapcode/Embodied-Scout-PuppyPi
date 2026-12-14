import { appendFileSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { setTimeout as wait } from "node:timers/promises";
import { expect } from "../../../web/node_modules/@playwright/test/index.mjs";
import { openWorkspaceTool } from "../common/workspace-tools.mjs";
import { forwardTravelCm } from "../fleet/support/measured-motion.mjs";
import { observeBody, measurePage, observeLink, verifyNeutralGuidance } from "./observe.mjs";
import { inspectRender, inspectTopDown, openBrowser, verifyPausedRate, verifyUploads } from "./console.mjs";
import { holdDirection, pairMotion } from "./motion.mjs";
import { variableReception } from "./network/variable.mjs";
import { visualRecovery } from "./visual_recovery.mjs";
import { linkOutage } from "./network/outage.mjs";
import { interruptDisplay } from "./network/display.mjs";
import { interruptNeutral } from "./network/neutral.mjs";
import { silentLink } from "./network/silence.mjs";
import { measureTransfers } from "./network/transfer.mjs";

const [runDir, output] = process.argv.slice(2).map((name) => resolve(name));
if (!output) throw Error("Supply the private Gazebo run directory and a fresh output directory");
const profile = JSON.parse(readFileSync(runDir + "/profile.json", "utf8"));
const outage = linkOutage(process.env.WORLD_TEST_OUTAGE, "worker");
const disconnect = linkOutage(process.env.WORLD_TEST_DISCONNECT, "operator");
const mapping = process.env.WORLD_TEST_SCOPE !== "drive-only";
expect(profile).toMatchObject({ app_port: 18086, relay_port: 18769, backend: "hiwonder_sdk_qemu_v1",
  vendor_sdk_profile: "joystick-autogait", camera_model: "pi_backup_brown_v1" });
const base = "http://127.0.0.1:" + profile.app_port;
const { browser, page, button, action, evidence, api, until, snapshot, ready, agent, errors } =
  await openBrowser(base, output);
const nav = (name) => page.getByRole("button", { name, exact: true });
const url = "http://127.0.0.1:" + (process.env.WORLD_TEST_BROWSER_PORT ?? "18086");
expect([base, "http://127.0.0.1:18087"]).toContain(url);
const results = { browser: browser.version(), runDir, url, sensor_hz: profile.camera_hz,
  scope: mapping ? "mapping" : "drive-only", drop_every: profile.camera_drop_every ?? 0, walks: [], errors };
let observer, transfers;
const states = [];
let authorized = false;

async function world() {
  await nav("Memory").click();
  await openWorkspaceTool(page, "3D World");
  await expect(button("New map")).toBeVisible();
}

async function state() {
  const v = await api("/state");
  if (v.mode !== "simulation" || v.simulation?.backend !== profile.backend) throw Error("Expected isolated Gazebo");
  const t = v.telemetry.measured_pose;
  if (!t || t.source !== "gazebo_model_states_world_diagnostic_only") throw Error("No Gazebo body state");
  const { armed, command, last_ack_at, stop_acknowledged, reason, fault } = v.control;
  const sdk = v.simulation.backend_status?.latest_sdk_target;
  const s = { at: Date.now(), body_at: t.received_unix_ns / 1e6, pose: t.pose, pose_fresh: t.fresh, twist: t.twist, armed,
    vx: command.vx_cm_s, yaw: command.yaw_rate_rad_s, last_ack_at, stop_acknowledged, reason, fault: fault ?? v.simulation.fault,
    commands: sdk?.command_count, stops: sdk?.stop_count, sdk: sdk?.session,
    max_sdk_rpc_s: v.simulation.backend_status?.max_sdk_rpc_s,
    sensor_callbacks: v.simulation.camera_callbacks, omitted: v.simulation.camera_omissions,
    sequence: v.camera.provenance?.capture_sequence,
    frame: v.camera.frame_id, frame_at: v.camera.provenance?.capture_unix_ns / 1e6 };
  states.push(s);
  appendFileSync(output + "/observations.jsonl", JSON.stringify(s) + "\n");
  if (s.fault || !v.simulation.ready) {
    evidence("simulation-fault", v.simulation);
    throw Error("Gazebo controller unavailable: " + JSON.stringify(s.fault));
  }
  return s;
}

function verifyLayout(ui) {
  for (const field of ["armY", "camY", "camHeight"]) {
    const values = ui.map((s) => s[field]).filter(Number.isFinite);
    expect(values.length).toBeGreaterThan(1);
    expect(Math.max(...values) - Math.min(...values), field).toBeLessThan(1);
  }
}

async function walk(name, ms, sign) {
  await nav("Drive").click();
  const arm = nav("Arm controls");
  await expect(arm).toBeEnabled({ timeout: 12000 });
  observer = await observeBody(runDir, output + "/" + name + "-poses.jsonl");
  const origin = await state();
  await arm.click();
  const leg = await holdDirection({ page, nav, state, until, output, limits: results.limits }, origin, name, ms, sign,
    async (first, current) => {
      if (transfers && sign > 0) await transfers.stall();
      if (outage && current.at - first.at > 1100) outage.interrupt();
    }, async () => {
      if (transfers && sign > 0) await transfers.restore();
    });
  const { zero } = leg;
  const afterRelease = states.length;
  await nav("STOP").click();
  const stop = await until(state, (s) => !s.armed && !s.vx && s.stop_acknowledged &&
    s.last_ack_at !== zero.last_ack_at, "acknowledged STOP", 6000);
  while (Date.now() < stop.at + 2500) {
    await state();
    await wait(80);
  }
  const end = await state();
  expect(states.slice(afterRelease).every((item) => item.vx === 0)).toBe(true);
  const { samples } = observer;
  await observer.close();
  observer = null;
  const measured = forwardTravelCm(samples[0].pose, samples.at(-1).pose);
  const walk = { ...leg, stop, end, measured_cm: measured };
  results.walks.push(walk);
  if (mapping) await matchMap(walk, samples);
  else await page.screenshot({ path: output + "/" + name + ".png" });
  evidence("walks", results.walks);
  console.log(name, { measured, captures: walk.paired?.length });
  if (results.drop_every) {
    expect(end.omitted).toBeGreaterThan(origin.omitted);
    expect(end.omitted).toEqual(Math.floor(end.sensor_callbacks / results.drop_every));
  }
  expect(measured * sign).toBeGreaterThan(3);
  expect(zero.sdk).toBe(end.sdk);
  expect(end.armed || !!end.vx).toBe(false);
}

async function matchMap(walk, samples) {
  const { name } = walk;
  await world();
  const ov = await snapshot(name);
  const { receipts } = await api("/world-model/stream/receipts");
  verifyUploads(receipts);
  pairMotion(walk, samples, receipts, ov.worker);
  if (!outage) expect(ov.local.last_error).toBeNull();
  if (!outage) expect(agent(ov).consecutive_lost).toBe(0);
}

async function verifyOutage(warm) {
  const offline = await until(api, (ov) => ov.local.stream_state === "error" && !ov.worker.ready, "worker loss");
  expect(offline.local.last_error).toContain("WORLD_MODEL_UNAVAILABLE");
  const alert = page.getByRole("alert").filter({ hasText: "WORLD_MODEL_UNAVAILABLE" });
  await expect(alert.first()).toBeVisible();
  await expect(button("Start stream")).toBeDisabled();
  await snapshot("outage");
  outage.restore();
  await until(api, (ov) => ov.worker.ready, "GPU link restored");
  await expect(button("Start stream")).toBeEnabled({ timeout: 15000 });
  const restored = await snapshot("restored");
  expect(restored.local.stream_state).toBe("error");
  expect(restored.local.submitted_frames).toBe(offline.local.submitted_frames);
  expect(agent(restored).session_id).toBe(agent(warm).session_id);
  const previous = agent(restored).last_source?.frame_id;
  await action("Start stream", "stream/start");
  const active = await until(api, (ov) => ov.local.integrated_frames > offline.local.integrated_frames,
    "new integrated image after explicit restart");
  expect(active.local.last_error).toBeNull();
  expect(active.local.last_frame_id).not.toBe(previous);
  await action("Pause", "sessions/pause");
  const end = await snapshot("after-restart");
  const { receipts } = await api("/world-model/stream/receipts");
  expect(end.local.stream_state).toBe("paused");
  expect(new Set(receipts.map((r) => r.frame_id)).size).toBe(receipts.length);
  const { motionStart, motionEnd, measured_cm } = results.walks[0];
  expect(outage.timeline.offline).toBeGreaterThan(motionStart);
  expect(outage.timeline.offline).toBeLessThan(motionEnd);
  expect(measured_cm).toBeGreaterThan(3);
  expect(errors).toEqual([]);
}

async function verifyDisconnect(warm) {
  expect(url).toBe("http://127.0.0.1:18087");
  results.scenario = "operator disconnect mid-hold and explicit new gesture";
  await nav("Drive").click();
  await expect(nav("Arm controls")).toBeEnabled({ timeout: 12000 });
  const before = await state();
  observer = await observeBody(runDir, output + "/interrupted-poses.jsonl");
  await nav("Arm controls").click();
  await expect(nav("Forward")).toBeEnabled({ timeout: 10000 });
  await nav("Forward").hover();
  await page.mouse.down();
  let moving, zero;
  try {
    moving = await until(state, (s) => s.armed && s.vx > 0 && s.pose_fresh &&
      forwardTravelCm(before.pose, s.pose) > 3, "motion before link loss", 6000);
    disconnect.interrupt();
    zero = await until(state, (s) => !s.armed && !s.vx && s.stop_acknowledged &&
      s.last_ack_at !== moving.last_ack_at, "host stopped on link loss", 5500);
    expect(Date.parse(zero.last_ack_at)).toBeGreaterThanOrEqual(moving.at);
    await expect(nav("Forward")).toBeDisabled();
    await page.screenshot({ path: output + "/offline.png" });
  } finally {
    await page.mouse.up();
  }
  const releasedAt = Date.now();
  const checkFrom = states.length;
  while (Date.now() - disconnect.timeline.offline < 5500) {
    await state();
    await wait(100);
  }
  disconnect.restore();
  await expect(nav("Arm controls")).toBeEnabled({ timeout: 18000 });
  await expect(nav("Forward")).toBeDisabled();
  const online = Date.now();
  while (Date.now() - online < 2000) {
    await state();
    await wait(100);
  }
  expect(states.slice(checkFrom).every((s) => !s.armed && !s.vx && s.sdk === moving.sdk)).toBe(true);
  expect(observer.samples.length).toBeGreaterThan(20);
  await observer.close();
  observer = null;
  evidence("disconnect", { before, moving, zero, releasedAt, online, ...disconnect.timeline });
  await page.screenshot({ path: output + "/reconnected.png" });
  if (mapping) {
    const live = await api();
    expect(live.local.stream_state).toBe("streaming");
    expect(live.local.integrated_frames).toBeGreaterThan(warm.local.integrated_frames);
    expect(agent(live).session_id).toBe(agent(warm).session_id);
  }
  await walk("Reverse", 3200, -1);
  if (mapping) {
    await action("Pause", "sessions/pause");
    await snapshot("after-reconnect");
  }
  verifyLayout(await page.evaluate(() => window.controls));
  expect(errors).toEqual([]);
}

async function run() {
  if (process.env.FIELD_VIEWPORT) {
    const size = /^(\d{3,4})x(\d{3,4})$/.exec(process.env.FIELD_VIEWPORT);
    if (!size) throw Error("FIELD_VIEWPORT must be WIDTHxHEIGHT");
    await page.setViewportSize({ width: Number(size[1]), height: Number(size[2]) });
  }
  results.viewport = page.viewportSize();
  await page.addInitScript(measurePage);
  const pendingReads = observeLink(page, output);
  if (process.env.WORLD_TEST_TRANSFERS) {
    transfers = await measureTransfers(page, url, process.env.WORLD_TEST_TRANSFERS, evidence);
  }
  results.navigationAt = Date.now();
  await page.goto(url, { timeout: 90000 });
  await page.getByLabel("Pairing code").fill(readFileSync(runDir + "/pairing-code.txt", "utf8").trim());
  results.pairingAt = Date.now();
  await nav("Open Field Console").click();
  await expect(page.getByAltText("Robot camera view")).toBeVisible({ timeout: 30000 });
  results.firstImageMs = Date.now() - results.pairingAt;
  if (process.env.WORLD_TEST_RECOVER_ONLY === "1") {
    results.scenario = "explicit simulator recovery without motion";
    const initial = await api("/state");
    expect(initial.mode).toBe("simulation");
    expect(initial.simulation.backend).toBe(profile.backend);
    expect(initial.simulation.recovery.available).toBe(true);
    await nav("Drive").click();
    await expect(nav("Arm controls")).toBeDisabled();
    const button = nav("Recover controller");
    await expect(button).toBeVisible({ timeout: 15000 });
    await page.screenshot({ path: output + "/fault.png" });
    await button.click();
    await until(() => api("/state"), (s) => s.simulation.recovery.state === "succeeded", "SDK halt");
    await expect(nav("Arm controls")).toBeEnabled({ timeout: 15000 });
    const recovered = await state();
    expect(recovered.armed).toBe(false);
    expect(recovered.vx).toBe(0);
    await page.screenshot({ path: output + "/recovered.png" });
    return;
  }
  await state();
  const v = await api("/state");
  const { lease_s, challenge_window_s, drive_challenge_window_s } = v.control;
  results.limits = { lease_s, challenge_window_s, drive_challenge_window_s, max_age_s: v.camera.max_age_s };
  console.log("host timing", results.limits);
  expect(Object.values(results.limits).every((s) => s >= 4 && s <= 5)).toBe(true);
  evidence("camera", v.camera);
  if (!mapping) {
    authorized = true;
    if (disconnect) return verifyDisconnect();
    if (process.env.WORLD_TEST_DISPLAY_GAP === "1") {
      await interruptDisplay({ page, nav, output, state, until, evidence });
    } else if (process.env.WORLD_TEST_DISPLAY_GAP === "idle") {
      await interruptNeutral({ page, nav, output, state, until, evidence, pendingReads });
      verifyNeutralGuidance(await page.evaluate(() => window.controls));
    } else if (process.env.WORLD_TEST_DISPLAY_GAP === "silent") {
      const link = linkOutage(resolve(output, "../operator-link"), "operator");
      await silentLink({ page, nav, state, until, output, evidence }, link, v.camera.max_age_s);
    } else {
      await walk("Forward", 4000, 1);
      await walk("Reverse", 3200, -1);
      expect((await page.evaluate(() => window.controls)).filter((s) => s.fault)).toEqual([]);
    }
    verifyLayout(await page.evaluate(() => window.controls));
    expect(errors).toEqual([]);
    return;
  }
  const info = await api();
  if (!info.worker.ready) throw Error("GPU mapping worker unavailable. " +
    (info.worker.error ?? info.local.last_error ?? "Check the diagnostic SSH forward."));
  expect(info.worker.device).toMatch(/^cuda/);
  authorized = true;
  await world();
  await page.getByLabel("Checkpoint name").fill("gazebo_walk");
  await action("New map", "maps/new");
  await action("Start stream", "stream/start");
  await until(api, ready, "CUDA warmup");
  const warm = await snapshot("initial");
  if (process.env.WORLD_TEST_WALL === "1") {
    results.scenario = "visual tracking loss and recovery without explicit relocalization";
    await visualRecovery({ api, agent, nav, page, snapshot, action, until, world,
      state, evidence, output, runDir }, warm);
    verifyLayout(await page.evaluate(() => window.controls));
    expect(errors).toEqual([]);
    return;
  }
  if (disconnect) return verifyDisconnect(warm);
  if (process.env.WORLD_TEST_VARIABLE === "1") {
    results.scenario = "changing reception during one Arm";
    await variableReception({ page, state, nav, until, api, agent, evidence, output, runDir, world, snapshot,
      limits: results.limits }, warm, results);
  } else {
    await walk("Forward", 4000, 1);
    if (outage) return verifyOutage(warm);
    await walk("Reverse", 3200, -1);
  }
  await action("Pause", "sessions/pause");
  const stopped = await snapshot("complete");
  await button("3DGS View").click();
  const render = await action("Snap to robot", "render");
  await verifyPausedRate(page, api, stopped);
  await inspectRender(page);
  await snapshot("render");
  await inspectTopDown(page, button, output + "/top-down.png");
  const grid = await api("/world-model/nav-grid?resolution=0.05&known_cam_height_m=0.12");
  results.floor = { y: grid.y_floor, scale: grid.metric_scale_est, counts: grid.counts };
  for (const walk of results.walks) {
    walk.floor_scaled_cm = walk.paired_map_units_x100 * grid.metric_scale_est;
  }
  results.coverage = render.coverage;
  expect(render.coverage).toBeGreaterThan(0);
  expect(stopped.worker.world_keyframes).toBeGreaterThan(warm.worker.world_keyframes);
  expect(stopped.local.lost_frames).toBe(0);
  for (const w of results.walks) {
    expect(new Set(w.paired.map((r) => r.frame)).size).toBeGreaterThanOrEqual(3);
    expect(w.paired.every((r) => Math.abs(r.dt_ms) < 50)).toBe(true);
    expect(w.paired_body_cm * w.paired_map_units_x100).toBeGreaterThan(0);
  }
  const ui = await page.evaluate(() => window.controls);
  if (results.reception) verifyNeutralGuidance(ui);
  expect(ui.filter((s) => s.fault)).toEqual([]);
  verifyLayout(ui);
  expect(errors).toEqual([]);
}

try {
  await run();
  transfers?.verify();
  results.completed = true;
} catch (err) {
  results.completed = false;
  results.failure = String(err);
  if (authorized) {
    await page.mouse.up().catch(() => {});
    await nav("STOP").click({ timeout: 2000 }).catch(() => {});
    if (mapping) await snapshot("failed").catch(() => {});
    if (mapping) await world().then(async () => {
      if (await button("Pause").isEnabled({ timeout: 2000 })) await action("Pause", "sessions/pause");
    }).catch(() => {});
  }
  throw err;
} finally {
  if (disconnect) {
    disconnect.restore();
    results.outage = disconnect.timeline;
  }
  if (outage) {
    outage.restore();
    results.outage = outage.timeline;
  }
  if (observer) await observer.close().catch(() => {});
  if (transfers) await transfers.close().catch((e) => console.error(e));
  evidence("result", results);
  evidence("controls", await page.evaluate(() => window.controls).catch(() => []));
  evidence("painted", await page.evaluate(() => window.painted).catch(() => []));
  evidence("gestures", await page.evaluate(() => window.gestures).catch(() => []));
  await browser.close();
}
