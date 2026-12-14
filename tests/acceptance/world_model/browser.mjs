import { expect } from "../../../web/node_modules/@playwright/test/index.mjs";
import { readFileSync, writeFileSync, renameSync } from "node:fs";
import { inspectRender, inspectTopDown, openBrowser, verifyPausedRate, verifyUploads } from "./console.mjs";
import { resolve } from "node:path";
import { openWorkspaceTool } from "../common/workspace-tools.mjs";

const [hostDir, replayDir, output] = process.argv.slice(2).map((dir) => resolve(dir));
if (!output) throw Error("Specify Scout run, ROS run and fresh evidence directories");
const base = "http://127.0.0.1:" + (process.env.WORLD_SCOUT_PORT ?? "18083");
const { browser, page, button, action, evidence, api, until, snapshot, ready, agent, errors } =
  await openBrowser(base, output);
const replay = async (source, params = {}) => {
  const path = replayDir + "/request.json";
  writeFileSync(path + ".tmp", JSON.stringify({ source, ...params }));
  renameSync(path + ".tmp", path);
  const wanted = params.fault ?? null;
  await until(async () => {
    const lines = readFileSync(replayDir + "/replay.jsonl", "utf8").trim().split("\n").slice(-3);
    return lines.map((l) => JSON.parse(l));
  }, (lines) => lines.every((l) => l.dataset === source && l.fault === wanted) ||
    (wanted === "offline" && lines.at(-1).replay?.fault === wanted), "ROS replay change");
};

async function rawCamera() {
  await replay("pi_raw");
  const camera = (await api("/state")).camera;
  evidence("raw-camera", camera);
  const info = camera.provenance.intrinsics;
  expect(info.stamp_ns).toEqual(camera.provenance.ros_stamp_ns);
  const created = await action("New map", "maps/new");
  expect(created.raw_intrinsics.calibration).toEqual([info.K[0], info.K[4], info.K[2], info.K[5], ...info.D]);
  await action("Start stream", "stream/start");
  const anchor = await until(api, ready, "raw frame and anchor on CUDA");
  await expect(page.getByAltText("Live camera depth map")).toBeVisible();
  await page.waitForTimeout(15000);
  const idle = await snapshot("raw-still");
  expect(idle.local.submitted_frames).toBe(anchor.local.submitted_frames);
  expect(idle.local.static_skips).toBeGreaterThan(anchor.local.static_skips);
  expect(idle.local.integrated_fps).toBeLessThan(anchor.local.integrated_fps);
  expect(idle.worker.frames).toBe(anchor.worker.frames);
  const session = agent(idle);
  const preview = page.getByAltText("Live camera depth map");
  await expect(preview).toHaveAttribute("data-depth-seq", String(session.depth_seq));
  const depth = base + "/api/world-model/sessions/" + encodeURIComponent(idle.local.default_agent_id) + "/depth";
  const depthChecks = [];
  for (const [session_id, after_seq, status] of [
    [session.session_id, 0, 200],
    [session.session_id, session.depth_seq, 204],
    ["previous-session", 0, 409],
  ]) {
    const r = await page.request.get(depth, { params: { session_id, after_seq } });
    try {
      depthChecks.push({ session_id, after_seq, status: r.status(), bytes: (await r.body()).length });
      expect(r.status()).toBe(status);
      if (status === 200) {
        expect(r.headers()["x-depth-session"]).toBe(session.session_id);
        expect(JSON.parse(r.headers()["x-depth-range"])).toEqual(session.depth_range_m);
        await expect(preview).toHaveAttribute("data-frame-id", r.headers()["x-depth-frame-id"]);
      }
      if (status === 204) expect(depthChecks.at(-1).bytes).toBe(0);
    } finally {
      await r.dispose();
      evidence("depth-checks", depthChecks);
    }
  }
  await action("Pause", "sessions/pause");
  await page.waitForTimeout(1500);
  const paused = await snapshot("raw-paused");
  await verifyPausedRate(page, api, paused);
  expect(paused.local.stream_state).toBe("paused");
  expect(agent(paused).state).toBe("PAUSED");
  await replay("pi_raw", { fault: "blur" });
  await action("Resume", "sessions/resume");
  await until(api, (ov) => ov.local.blur_skips > 0, "blur rejection");
  await replay("pi_raw", { fault: "dark" });
  await until(api, (ov) => ov.local.dark_skips > 0, "darkness rejection");
  const skipped = await snapshot("quality-skips");
  expect(skipped.local.active_seconds).toBeGreaterThan(paused.local.active_seconds);
  const afterIdle = (await api("/world-model/stream/receipts")).receipts;
  verifyUploads(afterIdle);
  expect(afterIdle.find((r) => r.outcome === "MOTION_BLUR")?.transport_timing.connection_reused).toBe(true);
  expect(skipped.local.integrated_frames).toBe(idle.local.integrated_frames);
  expect(agent(skipped).last_integrated_source).toEqual(agent(idle).last_integrated_source);
  await replay("pi_raw", { fault: "changed_calibration" });
  const changed = await until(api, (ov) => ov.local.stream_state === "error", "changed calibration");
  expect(changed.local.last_error).toContain("WORLD_CAMERA_CALIBRATION");
  await expect(page.getByRole("alert").filter({ hasText: "WORLD_CAMERA_CALIBRATION" })).toBeVisible();
  await snapshot("calibration-changed");
  await replay("pi_raw");
  await action("Start stream", "stream/start");
  await replay("pi_raw", { fault: "offline" });
  const stopped = await until(api, (ov) => ov.local.stream_state === "error", "camera timeout");
  expect(stopped.local.last_error).toContain("STALE_FRAME");
  await expect(page.getByRole("alert").filter({ hasText: "STALE_FRAME" })).toBeVisible();
  await page.waitForTimeout(3000);
  await expect(page.getByRole("alert").filter({ hasText: "STALE_FRAME" })).toBeVisible();
  await snapshot("offline");
  await replay("pi_raw");
  expect((await api()).local.stream_state).toBe("error");
  await action("Start stream", "stream/start");
  await action("Stop", "stream/stop");
  for (const fault of ["missing", "different_stamp", "different_frame", "uncalibrated", "wrong_size", "roi", "unsupported", "conflict"]) {
    await replay("pi_raw", { fault });
    const response = await action("New map", "maps/new", 422);
    expect(response.error.code).toBe("WORLD_CAMERA_CALIBRATION");
    const state = await api("/state");
    expect(state.camera.fresh).toBe(true);
    if (fault === "conflict") expect(state.camera.provenance.calibration_error).toBe("CONFLICTING_CAMERA_INFO");
    expect((await api()).worker.map_instance_id).toBe(created.map_instance_id);
    evidence(fault, { response, camera: state.camera });
  }
  await snapshot("missing-info");
}

async function sequence(source, hz, seconds) {
  await replay(source);
  await page.getByLabel("Checkpoint name").fill("replay_" + source);
  const created = await action("New map", "maps/new");
  expect(created.world_keyframes).toBe(0);
  await action("Start stream", "stream/start");
  await until(api, ready, source + " warmup");
  await snapshot(source + "-start");
  await replay(source, { advance: true, hz });
  await page.waitForTimeout(seconds * 1000);
  await action("Pause", "sessions/pause");
  const end = await snapshot(source + "-end");
  await verifyPausedRate(page, api, end);
  expect(end.local.last_error).toBeNull();
  expect(end.local.stream_state).toBe("paused");
  expect(end.local.integrated_frames).toBeGreaterThan(2);
  expect(end.worker.gaussians).toBeGreaterThan(0);
  const receipts = (await api("/world-model/stream/receipts")).receipts;
  const stream = readFileSync(replayDir + "/replay.jsonl", "utf8").trim().split("\n").map(JSON.parse);
  const frames = new Map(stream.filter((line) => line.dataset === source).map((line) => [line.time, line.file]));
  const joined = receipts.map((receipt) => ({ ...receipt, image: frames.get(receipt.ros_stamp_ns) }));
  evidence(source + "-sources", joined);
  verifyUploads(receipts);
  expect(joined.every((r) => r.image)).toBe(true);
  expect(new Set(joined.map((r) => r.image)).size).toBeGreaterThan(1);
  expect(new Set(joined.map((r) => r.ros_stamp_ns)).size).toBe(joined.length);
  const processed = receipts.filter((r) => r.outcome === "INTEGRATED");
  expect(processed.length).toBe(end.local.integrated_frames);
  expect(processed.every((r) => !!r.pose && Object.values(r.pose).every(Number.isFinite))).toBe(true);
  expect(agent(end).frames_processed).toBe(end.local.integrated_frames);
  if (source === "gazebo_scan") {
    expect(end.worker.world_keyframes).toBeGreaterThan(1);
    expect(agent(end).consecutive_lost).toBe(0);
    await button("3DGS View").click();
    const render = await action("Snap to robot", "render");
    expect(render.coverage).toBeGreaterThan(0);
    await inspectRender(page);
    await snapshot("render");
    await page.setViewportSize({ width: 896, height: 414 });
    await inspectRender(page);
    await page.screenshot({ path: output + "/phone-render.png" });
    await inspectTopDown(page, button, output + "/phone.png");
    await page.setViewportSize({ width: 1440, height: 990 });
    const saved = await action("Save map", "maps/save");
    evidence("checkpoint", saved);
    const load = page.locator(".world-row-item").filter({ hasText: "replay_gazebo_scan" }).getByRole("button", { name: "Load", exact: true });
    await load.click();
    const loaded = await until(api, (ov) => ov.worker.map_instance_id !== end.worker.map_instance_id &&
      !ov.worker.busy && ov.worker.world_keyframes > 0, "checkpoint restore", 60000);
    expect(loaded.worker.world_keyframes).toBe(end.worker.world_keyframes);
    expect(loaded.worker.gaussians).toBe(end.worker.gaussians);
    await snapshot("loaded");
    await replay("pi_raw");
    await action("Start session", "sessions/start");
    const mismatch = await action("Auto-relocalize (ASMK)", "sessions/align", 422);
    expect(mismatch.error.code).toBe("WORLD_CAMERA_CALIBRATION");
    await snapshot("checkpoint-wrong-camera");
  }
}

async function run() {
  await page.goto(base);
  await page.getByLabel("Pairing code").fill(readFileSync(hostDir + "/pairing-code", "utf8").trim());
  await page.getByRole("button", { name: "Open Field Console" }).click();
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
  const state = await api("/state");
  expect(state.camera.provenance.robot_id).toBe("mapping-replay");
  expect(state.camera.provenance.motion_enabled).toBe(false);
  const topic = process.env.WORLD_REPLAY_KIT === "1" ? "/usb_cam" : "/replay";
  expect(state.camera.provenance.image_topic).toBe(topic + "/image_raw");
  expect(state.camera.provenance.intrinsics.topic).toBe(topic + "/camera_info");
  expect((await api()).worker.device).toMatch(/^cuda/);
  await page.getByRole("button", { name: "Memory", exact: true }).click();
  await openWorkspaceTool(page, "3D World");
  await expect(button("New map")).toBeEnabled();
  await page.getByLabel("Checkpoint name").fill("replay_test");
  const selection = process.env.WORLD_CASE || "all";
  if (selection === "all" || selection === "raw") await rawCamera();
  if (selection === "all" || selection === "pi") await sequence("puppypi_sample", 5, 5);
  if (selection === "all" || selection === "moving") await sequence("gazebo_scan", 10, 7);
  expect(["all", "pi", "raw", "moving"]).toContain(selection);
  expect(errors).toEqual([]);
}

try {
  await run();
  evidence("result", { completed: true, browser: browser.version(), errors });
} catch (error) {
  evidence("result", { completed: false, browser: browser.version(), errors, failure: String(error) });
  await snapshot("failure").catch(() => {});
  throw error;
} finally {
  await browser.close();
}
