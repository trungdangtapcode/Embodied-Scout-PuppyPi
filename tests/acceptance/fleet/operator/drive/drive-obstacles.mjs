import { execFileSync } from "node:child_process";
import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { setTimeout as wait } from "node:timers/promises";
import { adminUrl, artifacts, button, chromium, copyDriveError, credential, env, expect, operatorUrl } from "../../support/browser.mjs";
import { runSimulatorAction } from "../../support/admin.mjs";
import { planarDistanceCm, stopWindowMs } from "../../support/measured-motion.mjs";
import { writeFleetReport } from "../../support/report.mjs";
import { runGazeboCommand, startCameraClockProbe, startContactProbe, startGazeboPoseProbe, startWorldClockProbe } from "./probes/gazebo-observer.mjs";
import { bindAlphaCpuCounters } from "./probes/simulator-cpu.mjs";

const alpha = operatorUrl + "/robots/alpha";
const profile = JSON.parse(await readFile(join(env.SCOUT_FLEET_PROFILES, "alpha/profile.json"), "utf8"));
const speed = 16;
const trials = JSON.parse(await readFile(new URL("./fixtures/drive-obstacles.json", import.meta.url), "utf8"));
const scopedContacts = env.SCOUT_FLEET_OBSTACLE_CONTACT_FILTER === "1";
const compareContacts = env.SCOUT_FLEET_COMPARE_CONTACT_FILTER === "1";
if (compareContacts && !scopedContacts) throw Error("Contact comparison requires the native obstacle filter.");
const browser = await chromium.launch({ args: ["--disable-gpu"] });
const page = await browser.newPage({ viewport: { width: 1200, height: 720 } });
await page.context().grantPermissions(["clipboard-read", "clipboard-write"], { origin: operatorUrl });
const report = { scene: profile.scene, requested_speed_cm_s: speed, trials: [] };
const save = () => writeFleetReport(join(artifacts, "drive-obstacles.json"), report);
const sdk = state => state.simulation?.backend_status?.latest_sdk_target;
const camera = page.getByRole("img", { name: "Robot camera view" });
const cameraSource = state => state.camera.frame_id.split(":")[0];
const bridgeReadiness = ({ simulation }) => simulation && ({
  ready: simulation.ready,
  issue: simulation.readiness,
  authorityPresent: Boolean(simulation.authority_epoch),
  authorityReason: simulation.authority_reason,
  jointAgeS: simulation.joint_age_s,
  unpairedReplacements: simulation.unpaired_replacements,
});
const readiness = state => ({
  fault: state.simulation?.fault,
  fault_context: state.simulation?.control_failure_context,
  sdk_timeout: state.simulation?.backend_status?.last_rpc_timeout,
  sdk_clock_fault: state.simulation?.backend_status?.last_clock_fault,
  recovery: state.simulation?.recovery,
  reason: state.control.reason,
  ready: state.control.ready,
  armed: state.control.armed,
  stop_acknowledged: state.control.stop_acknowledged,
  camera: state.camera.frame_id,
  camera_fresh: state.camera.fresh,
  bridge: bridgeReadiness(state),
});
let contacts, native, cameraClock, worldClock;
const comparisonProbes = [];
let controlEvents;

page.on("websocket", socket => {
  if (!new URL(socket.url()).pathname.endsWith("/live")) return;
  const record = (direction, { payload }) => {
    if (!controlEvents || controlEvents.length >= 128 || typeof payload !== "string") return;
    const message = JSON.parse(payload);
    if (!["arm", "armed", "drive", "release", "disarm", "error"].includes(message.type)) return;
    controlEvents.push({ receivedAtMs: Date.now(), direction, type: message.type,
      sequence: message.sequence, forward: message.forward, code: message.code, cause: message.control_reason,
      message: typeof message.message === "string" ? message.message.slice(0, 200) : undefined });
  };
  socket.on("framesent", frame => record("sent", frame));
  socket.on("framereceived", frame => record("received", frame));
});

async function state(robot = "alpha") {
  const response = await page.request.get(operatorUrl + "/api/robots/" + robot + "/state", { timeout: 2500 });
  try {
    expect(response.status()).toBe(200);
    return await response.json();
  } finally {
    await response.dispose();
  }
}

async function stop() {
  const previous = (await state()).control.last_ack_at;
  await button(page, "STOP").click();
  let stopped;
  await expect.poll(async () => {
    stopped = await state();
    const { control } = stopped;
    return !control.armed && control.stop_acknowledged && control.last_ack_at !== previous &&
      !control.command.vx_cm_s && !control.command.vy_cm_s && !control.command.yaw_rate_rad_s;
  }, { timeout: 2000 }).toBe(true);
  return stopped;
}

function alphaServices() {
  if (!/^acceptance-fleet-[a-z0-9]+$/.test(env.SCOUT_FLEET_PROJECT ?? "")) {
    throw Error("Expected an owned disposable Fleet project.");
  }
  return Object.fromEntries(["bridge", "gazebo", "sdk"].map(service => {
    const name = `${env.SCOUT_FLEET_PROJECT}-alpha-${service}-1`;
    const [running, startedAt] = execFileSync("docker", ["inspect", "--format",
      "{{.State.Running}} {{.State.StartedAt}}", name], { encoding: "utf8", timeout: 3000 }).trim().split(" ");
    return [service, { running: running === "true", startedAt }];
  }));
}

async function restartSeparateBridge() {
  const session = await browser.newContext();
  try {
    const admin = await session.newPage();
    await admin.goto(adminUrl);
    await admin.getByLabel("Admin access code").fill(credential("scout-admin", "admin-access-code.txt"));
    await button(admin, "Open administration").click();
    const row = admin.getByRole("article", { name: "PuppyPi Alpha", exact: true });
    const initial = await state();
    const observation = report.lifecycle = { before: alphaServices(), cameraBefore: initial.camera.frame_id };
    observation.stop = await runSimulatorAction(admin, row, "alpha", "stop");
    expect(observation.stop.stop.sdk.request_id).toBe(observation.stop.stop.request_id);
    observation.stopped = alphaServices();
    expect(Object.values(observation.stopped).every(service => !service.running)).toBe(true);
    observation.start = await runSimulatorAction(admin, row, "alpha", "start");
    expect(observation.start.startup_stop.sdk.request_id).toBe(observation.start.startup_stop.request_id);
    observation.restarted = alphaServices();
    for (const [name, service] of Object.entries(observation.restarted)) {
      expect(service.running).toBe(true);
      expect(service.startedAt).not.toBe(observation.before[name].startedAt);
    }
    const current = await state();
    expect(current.camera.fresh).toBe(true);
    expect(cameraSource(current)).not.toBe(cameraSource(initial));
    expect(current.control.armed).toBe(false);
    expect(sdk(current).session).toBe(observation.start.startup_stop.sdk.session);
    observation.cameraAfter = current.camera.frame_id;
    await admin.screenshot({ path: join(artifacts, "isolated-bridge-restarted.png") });
    await save();
  } finally {
    await session.close();
  }
}

async function collisionBoxes() {
  const models = trials.flatMap(trial => trial.models);
  return JSON.parse(await runGazeboCommand("python3", "-c", `
from hashlib import sha256
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

raw = Path("/tmp/puppypi-scene/room.world").read_bytes()
root = ET.fromstring(raw)
world = root.find("world")
boxes = {}
for name in sys.argv[2:]:
    model = next(item for item in world.findall("model") if item.get("name") == name)
    link = model.find("link")
    collision = link.find("collision")
    assert model.findtext("static") == "true"
    assert link.find("pose") is None and collision.find("pose") is None
    pose = list(map(float, model.findtext("pose").split()))
    size = list(map(float, collision.findtext("geometry/box/size").split()))
    assert not any(pose[3:5])
    boxes[name] = dict(pose=pose, size=size)
observer = Path("/tmp/puppypi-scene/contact-observer.json")
receipt = None
if observer.is_file():
    receipt = json.loads(observer.read_text())
    observer_node = world.find("plugin[@name='scout_acceptance_contacts']")
    world.remove(observer_node)
    authored = Path("/opt/puppypi/scenes", sys.argv[1] + ".world").read_bytes()
    receipt["only_observer_added"] = (ET.tostring(root) == ET.tostring(ET.fromstring(authored)) and
                                      sha256(authored).hexdigest() == receipt["authored_world_sha256"])
print(json.dumps(dict(sha256=sha256(raw).hexdigest(), boxes=boxes, observer=receipt)))
`, profile.scene, ...models));
}

function approachBoundary(trial, boxes) {
  return Math.min(...trial.models.map(name => {
    const { pose, size } = boxes[name];
    const yaw = pose[5];
    const halfWidth = (Math.abs(Math.cos(yaw)) * size[0] + Math.abs(Math.sin(yaw)) * size[1]) / 2;
    return trial.direction * pose[0] - halfWidth;
  }));
}

async function setFixturePose(trial) {
  const request = JSON.stringify({ model_state: {
    model_name: profile.diagnostic_model_name, reference_frame: "world",
    pose: { position: { x: trial.x, y: trial.y, z: 0.02 }, orientation: {
      z: trial.direction < 0 ? 1 : 0, w: trial.direction < 0 ? 0 : 1,
    } },
  } });
  const reply = await runGazeboCommand("/bin/bash", "-c",
    'source /opt/ros/noetic/setup.bash && exec rosservice call /gazebo/set_model_state "$1"', "place", request);
  expect(reply).toMatch(/success: True/);
}

async function place(trial) {
  await stop();
  const baseline = Date.now();
  await setFixturePose(trial);
  await expect.poll(() => {
    const sample = native.samples.at(-1);
    return sample?.receivedAtMs >= baseline ? planarDistanceCm(sample.pose, { x_m: trial.x, y_m: trial.y }) : 100;
  }).toBeLessThan(3);
  await wait(450);
  return native.samples.at(-1);
}

async function approach(trial, boxes) {
  const evidence = { fixture: trial, signed_boundary_m: approachBoundary(trial, boxes),
    control_events: [], applied_samples: [] };
  report.trials.push(evidence);
  const before = await place(trial);
  const initial = await state();
  evidence.placement = before;
  evidence.before_arm = readiness(initial);
  controlEvents = evidence.control_events;
  await expect(button(page, "Arm controls")).toBeEnabled({ timeout: 4000 });
  await button(page, "Arm controls").click();
  const forward = button(page, "Forward");
  await expect(forward).toBeEnabled();
  await forward.hover();
  const started = Date.now();
  evidence.started_unix_ms = started;
  await page.mouse.down();

  const expectedContact = sample => sample.receivedAtMs >= started &&
    sample.pairs.some(pair => trial.models.includes(pair.other_collision.split("::")[0]));
  let observed;
  try {
    await expect.poll(async () => {
      observed = await state();
      const pose = native.samples.at(-1)?.pose;
      evidence.applied_samples.push({ observedAtMs: Date.now(), armed: observed.control.armed,
        ready: observed.control.ready, forward: observed.control.command.vx_cm_s,
        reason: observed.control.reason, sdkCommandCount: sdk(observed)?.command_count,
        connected: observed.connected, bridge: bridgeReadiness(observed),
        camera: observed.camera.frame_id, cameraFresh: observed.camera.fresh,
        cameraAgeS: observed.camera.age_s, cameraSimStampNs: observed.camera.provenance?.sim_stamp_ns,
        captureSequence: observed.camera.provenance?.capture_sequence,
        poseX: pose?.x_m });
      return Boolean(pose && observed.control.command.vx_cm_s === speed &&
        sdk(observed)?.command_count > sdk(initial).command_count &&
        trial.direction * (pose.x_m - before.pose.x_m) > 0.01 &&
        contacts.samples.filter(expectedContact).length >= 2);
    }, { timeout: 4500, intervals: [45, 70, 100] }).toBe(true);
    await wait(420);
    await page.screenshot({ path: join(artifacts, `${trial.name}-held.png`) });
    observed = await state();
    evidence.held = { camera: observed.camera.frame_id, forward: observed.control.command.vx_cm_s,
      sdk: sdk(observed), fault: observed.simulation?.fault };
    await expect(camera).toBeVisible();
  } finally {
    await page.mouse.up();
    controlEvents = undefined;
    evidence.active_end_unix_ms = Date.now();
    try {
      const receipt = await stop();
      evidence.stop_ack = receipt.control.last_ack_at;
      await expect.poll(async () => {
        const current = await state();
        evidence.stopped = { sdk: sdk(current), camera: current.camera.frame_id };
        return sdk(current)?.session === sdk(initial).session && sdk(current).stop_count > sdk(initial).stop_count &&
          current.camera.fresh;
      }).toBe(true);
      await expect.poll(() => native.samples.at(-1)?.receivedAtMs ?? 0)
        .toBeGreaterThanOrEqual(Date.parse(evidence.stop_ack) + stopWindowMs);
    } finally {
      evidence.contacts = contacts.samples.filter(sample => expectedContact(sample) &&
        sample.receivedAtMs <= evidence.active_end_unix_ms);
      const window = native.samples.filter(sample => sample.receivedAtMs >= started);
      evidence.pose_sample_count = window.length;
      evidence.farthest_signed_x_m = window.length
        ? Math.max(...window.map(sample => trial.direction * sample.pose.x_m)) : null;
      await save();
    }
  }
  expect(evidence.held.forward).toBe(speed);
  expect(evidence.held.fault).toBeNull();
  expect(evidence.held.camera).not.toBe(initial.camera.frame_id);
  expect(evidence.contacts.length).toBeGreaterThanOrEqual(2);
  expect(evidence.pose_sample_count).toBeGreaterThan(2);
  expect(evidence.farthest_signed_x_m).toBeLessThan(evidence.signed_boundary_m);
  expect(evidence.stopped.sdk.session).toBe(evidence.held.sdk.session);
  expect(evidence.stopped.sdk.stop_count).toBeGreaterThan(evidence.held.sdk.stop_count);
  evidence.status = "PASS";
  await save();
}

async function openDrive() {
  await page.goto(operatorUrl);
  await page.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(page, "Open Field Console").click();
  await page.getByRole("combobox", { name: "Select robot" }).selectOption("alpha");
  await page.waitForURL(alpha);
  await button(page, "Drive").click();
  await page.getByRole("slider", { name: "Joystick speed" }).fill(String(speed));
  await expect(camera).toBeVisible();
  await page.screenshot({ path: join(artifacts, "free-space.png") });
  report.sdf = await collisionBoxes();
  if (scopedContacts) {
    expect(report.sdf.observer?.adapted_world_sha256).toBe(report.sdf.sha256);
    expect(report.sdf.observer?.models).toEqual(trials.flatMap(trial => trial.models).sort());
    expect(report.sdf.observer?.only_observer_added).toBe(true);
  }
}

async function compareContactSources() {
  report.diagnostic = "paired-native-contact-observers";
  report.diagnostic_only = true;
  report.contact_comparison = [];
  const obstacles = trials.flatMap(trial => trial.models);
  await stop();
  const global = await startContactProbe({ obstacles });
  comparisonProbes.push(global);
  const scoped = await startContactProbe({ scoped: true, obstacles });
  comparisonProbes.push(scoped);
  native = await startGazeboPoseProbe({ withControllers: false, withFootKinematics: false });
  await expect.poll(() => native.samples.length).toBeGreaterThan(2);
  for (const trial of trials) {
    const startedAtMs = Date.now();
    const x = trial.direction * (approachBoundary(trial, report.sdf.boxes) - 0.075);
    const select = source => new Map(source.samples.filter(sample => sample.receivedAtMs >= startedAtMs &&
      sample.pairs.some(pair => trial.models.includes(pair.other_collision.split("::")[0])))
      .map(sample => [sample.sim_stamp_ns, sample.pairs.map(pair => JSON.stringify(pair)).sort()]));
    const evidence = { fixture: trial.name, requested_x_m: x, placements: [] };
    report.contact_comparison.push(evidence);
    // The simulator can rebound immediately on contact. Repeat the disarmed
    // pose fixture to exercise independent contact steps from both sources.
    for (let attempt = 0; attempt < 3; attempt++) {
      expect((await state()).control.armed).toBe(false);
      const requestedAtMs = Date.now();
      await setFixturePose({ ...trial, x });
      evidence.placements.push({ requestedAtMs, acceptedAtMs: Date.now() });
      await wait(160);
    }
    await expect.poll(() => {
      const all = select(global);
      const filtered = select(scoped);
      const common = [...all.keys()].filter(stamp => filtered.has(stamp));
      evidence.global_steps = all.size;
      evidence.scoped_steps = filtered.size;
      evidence.paired_steps = common.length;
      evidence.differences = common.filter(stamp => JSON.stringify(all.get(stamp)) !== JSON.stringify(filtered.get(stamp)));
      return common.length;
    }).toBeGreaterThanOrEqual(2);
    expect(evidence.differences).toEqual([]);
    await save();
  }
}

async function driveApproaches() {
  const peers = new Map();
  for (const robot of ["bravo", "charlie"]) peers.set(robot, await state(robot));
  if (env.SCOUT_FLEET_TEST_BRIDGE_RESTART === "1") await restartSeparateBridge();
  let capturePhase;
  if (env.SCOUT_FLEET_WORLD_TIMING_PROBE === "1") {
    const services = ["gazebo", "sdk"];
    if (env.SCOUT_FLEET_ALPHA_SEPARATE_BRIDGE === "1") services.push("bridge");
    const counters = await bindAlphaCpuCounters(services);
    report.timing = [];
    capturePhase = async phase => {
      const startedAtMs = Date.now();
      const cpu = await counters();
      report.timing.push({ phase, startedAtMs, endedAtMs: Date.now(), cpu });
    };
    worldClock = await startWorldClockProbe();
    await expect.poll(() => worldClock.samples.length).toBeGreaterThan(2);
    await capturePhase("clock-observer-ready");
    await wait(2000);
    await capturePhase("before-pose-observer");
  }
  native = await startGazeboPoseProbe({ withControllers: false, withFootKinematics: false });
  if (capturePhase) {
    await expect.poll(() => native.samples.length).toBeGreaterThan(2);
    await capturePhase("pose-observer-ready");
    await wait(2000);
    await capturePhase("before-contact-observer");
  }
  contacts = await startContactProbe({ scoped: scopedContacts });
  await expect.poll(() => native.samples.length).toBeGreaterThan(2);
  await expect.poll(() => contacts.samples.length).toBeGreaterThan(2);
  if (capturePhase) {
    await capturePhase("contact-observer-ready");
    await wait(2000);
    await capturePhase("before-obstacle-approaches");
  }
  if (env.SCOUT_FLEET_CAMERA_CLOCK_PROBE === "1") {
    cameraClock = await startCameraClockProbe();
    await expect.poll(() => cameraClock.samples.length).toBeGreaterThan(2);
  }
  for (const trial of trials) await approach(trial, report.sdf.boxes);
  report.peers = [];
  for (const [robot, before] of peers) {
    const after = await state(robot);
    report.peers.push({ robot, before: before.camera.frame_id, after: after.camera.frame_id,
      sdk_before: sdk(before), sdk_after: sdk(after) });
    expect(cameraSource(after)).toBe(cameraSource(before));
    expect(after.camera.frame_id).not.toBe(before.camera.frame_id);
    expect(sdk(after).session).toBe(sdk(before).session);
    expect(sdk(after).command_count).toBe(sdk(before).command_count);
  }
}

try {
  await openDrive();
  if (compareContacts) await compareContactSources();
  else await driveApproaches();
} catch (error) {
  report.failure = String(error);
  try {
    report.final_alpha = readiness(await state());
  } catch (readError) {
    report.state_read_error = String(readError);
  }
  if (report.final_alpha?.fault) {
    try {
      report.copied_fault = await copyDriveError(page, { timeout: 2000 });
      expect(report.copied_fault).toContain(report.final_alpha.fault);
      if (report.final_alpha.sdk_timeout) expect(report.copied_fault).toContain(report.final_alpha.sdk_timeout.stage);
    } catch (clipboardError) {
      report.clipboard_diagnostic_error = String(clipboardError);
    }
  }
  await page.screenshot({ path: join(artifacts, "drive-obstacle-failure.png") }).catch(() => {});
  throw error;
} finally {
  report.observers = await Promise.all([contacts, native, cameraClock, worldClock, ...comparisonProbes]
    .filter(Boolean).map(probe => probe.close()));
  if (report.observers.some(probe => probe.code !== 0 || probe.errors.length || probe.stream_errors.length)) {
    process.exitCode = 1;
  }
  await save();
  await browser.close();
}
