import assert from "node:assert/strict";
import { execFileSync, spawn } from "node:child_process";
import { openSync, closeSync } from "node:fs";
import { readFile } from "node:fs/promises";
import { chromium, expect, adminUrl, artifacts, button, credential, env, operatorUrl } from "../support/browser.mjs";
import { composeChild } from "../support/compose-child.mjs";
import { forwardTravelCm } from "../support/measured-motion.mjs";
import { writeFleetReport } from "../support/report.mjs";

const variant = process.argv[2] ?? "supervisor-loss";
assert(["supervisor-loss", "supervisor-stop-loss"].includes(variant));
const interruptedAction = variant === "supervisor-stop-loss" ? "stop" : "start";
const competingAction = interruptedAction === "stop" ? "start" : "stop";
assert(/^acceptance-fleet-[a-z0-9]+$/.test(env.SCOUT_FLEET_PROJECT));
const supervisorPid = Number(env.SCOUT_TEST_SUPERVISOR_PID);
assert(Number.isSafeInteger(supervisorPid) && supervisorPid > 1);
const args = (await readFile(`/proc/${supervisorPid}/cmdline`, "utf8")).split("\0").filter(Boolean);
assert(args.includes("deployment.simulation.supervisor") && args.includes(env.SCOUT_FLEET_PROJECT));
const project = env.SCOUT_FLEET_PROJECT + "-bravo";
const browser = await chromium.launch({ args: ["--disable-gpu"] });
const admin = await browser.newPage({ viewport: { width: 1200, height: 720 } });
const operator = await browser.newPage({ viewport: { width: 1200, height: 720 } });
const bravo = admin.getByRole("article", { name: "PuppyPi Bravo" });
const timeline = { interruptedAction, stages: [] };
const save = () => writeFleetReport(artifacts + "/supervisor-loss-results.json", timeline);
async function record(name, details) {
  timeline.stages.push({ name, ...details });
  await save();
}
async function action(name, label) {
  const response = admin.waitForResponse(r => r.url() === `${adminUrl}/api/fleet/robots/bravo/${name}`);
  await button(bravo, label).click();
  const reply = await response;
  expect(reply.status()).toBe(202);
  return reply.json();
}
const inventory = () => admin.request.get(adminUrl + "/api/fleet/robots");
const state = async id => {
  const response = await operator.request.get(`${operatorUrl}/api/robots/${id}/state`);
  try {
    expect(response.status()).toBe(200);
    return await response.json();
  } finally {
    await response.dispose();
  }
};
const sdk = state => state.simulation.backend_status.latest_sdk_target;
const stopReceipt = state => state.simulation.backend_status?.confirmed_halt;

async function holdForward() {
  await operator.bringToFront();
  const initial = await state("bravo");
  const origin = initial.telemetry.measured_pose;
  expect(origin?.fresh).toBe(true);
  await button(operator, "Arm controls").click();
  const forward = button(operator, "Forward");
  await expect(forward).toBeEnabled();
  await forward.hover();
  await operator.mouse.down();
  let travel;
  let sdkCommands;
  let sdkStops;
  await expect.poll(async () => {
    const current = await state("bravo");
    const pose = current.telemetry.measured_pose;
    if (!pose?.fresh || !(current.control.command.vx_cm_s > 0) || sdk(current).command_count <= sdk(initial).command_count)
      return 0;
    sdkCommands = sdk(current).command_count;
    sdkStops = sdk(current).stop_count;
    travel = forwardTravelCm(origin.pose, pose.pose);
    return travel;
  }).toBeGreaterThan(1);
  return { signedForwardCm: travel, sdkCommands, sdkStops, sdkSession: sdk(initial).session,
    previousReceipt: stopReceipt(initial)?.request_id ?? null };
}
const archive = async () => {
  const response = await operator.request.get(operatorUrl + "/api/robots/alpha/telemetry");
  expect(response.status()).toBe(200);
  return response.json();
};
function containers(id) {
  return execFileSync("docker", ["ps", "-a", "--filter", "label=com.docker.compose.project=" +
    env.SCOUT_FLEET_PROJECT + "-" + id, "--format", "{{.ID}} {{.State}}"], { encoding: "utf8" }).trim().split("\n");
}
let paused;
let replacement;
let step = "pair to the real Fleet consoles";
try {
  await operator.goto(operatorUrl);
  await operator.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(operator, "Open Field Console").click();
  await operator.getByRole("combobox", { name: "Select robot" }).selectOption("bravo");
  await operator.waitForURL(operatorUrl + "/robots/bravo");
  await button(operator, "Drive").click();
  await admin.goto(adminUrl);
  await admin.getByLabel("Admin access code").fill(credential("scout-admin", "admin-access-code.txt"));
  await button(admin, "Open administration").click();
  await expect(bravo.getByRole("status")).toHaveText("Ready");
  const peers = {};
  for (const id of ["alpha", "charlie"]) peers[id] = { frame: (await state(id)).camera.frame_id, containers: containers(id) };

  step = `pause Bravo's real Compose ${interruptedAction}`;
  let moving;
  if (interruptedAction === "stop") {
    moving = await holdForward();
  } else {
    await action("stop", "Stop simulator");
    await expect(bravo.getByRole("status")).toHaveText("Stopped", { timeout: 25000 });
  }
  const accepted = await action(interruptedAction, interruptedAction === "stop" ? "Stop simulator" : "Start simulator");
  await expect.poll(async () => {
    paused = await composeChild(supervisorPid, project, interruptedAction === "stop" ? "stop" : "up");
    if (paused) process.kill(paused, "SIGSTOP");
    return paused;
  }, { intervals: [15, 30, 50] }).toBeGreaterThan(0);
  await expect(bravo.getByRole("status")).toHaveText(interruptedAction === "stop" ? "Stopping" : "Starting");
  let observedStop;
  let recordedBeforeCrash;
  if (moving) {
    const quiesced = await state("bravo");
    expect(quiesced.control.armed).toBe(false);
    observedStop = stopReceipt(quiesced);
    expect(observedStop?.request_id).toBeTruthy();
    expect(observedStop.request_id).not.toBe(moving.previousReceipt);
    expect(observedStop.session).toBe(moving.sdkSession);
    const before = await (await inventory()).json();
    recordedBeforeCrash = before.robots.find(robot => robot.id === "bravo").operation;
    await operator.mouse.up();
  }
  await record("Accepted operation and paused Compose CLI before supervisor loss", {
    accepted, composePid: paused, moving, observedStop, recordedBeforeCrash, peers, bravo: containers("bravo"),
  });
  process.kill(supervisorPid, "SIGKILL");
  await expect.poll(async () => (await (await inventory()).json()).lifecycle_available).toBe(false);
  await expect(admin.getByRole("alert").filter({ hasText: "Simulator deployment service unavailable" })).toBeVisible();
  expect((await state("bravo")).control.armed).toBe(false);
  await expect(button(operator, "Arm controls")).toBeDisabled();
  await expect(button(bravo, "Start simulator")).toBeDisabled();
  await expect(button(bravo, "Stop simulator")).toBeDisabled();
  const denied = await admin.request.post(`${adminUrl}/api/fleet/robots/bravo/${competingAction}`);
  expect(denied.status()).toBe(503);
  await record("Supervisor died with an accepted action and a live paused Compose CLI", {
    accepted, compose_pid: paused, bravo: containers("bravo"), competing_action_status: denied.status(),
  });

  step = "inspect live peers and manage Alpha Telemetry while Compose actions are unavailable";
  const alpha = admin.getByRole("article", { name: "PuppyPi Alpha" });
  const charlie = admin.getByRole("article", { name: "PuppyPi Charlie" });
  await expect(alpha.getByRole("status")).toHaveText("Ready");
  await expect(charlie.getByRole("status")).toHaveText("Ready");
  const firstObservation = await (await inventory()).json();
  expect(firstObservation.busy).toBeNull();
  await admin.screenshot({ path: artifacts + "/supervisor-offline-inventory.png" });
  const peerFrames = new Map(firstObservation.robots.map(row => [row.id, row.frame_id]));
  await button(alpha, "Modules").click();
  const telemetry = admin.locator(".module-row").filter({ hasText: "psutil and MCAP" });
  await telemetry.locator("summary").click();
  const archivedBefore = (await archive()).active_id;
  expect(archivedBefore).toBeTruthy();
  await button(telemetry, "Stop recording").click();
  await expect(button(telemetry, "Start recording")).toBeVisible();
  const pausedArchive = await archive();
  expect(pausedArchive.active_id).toBeNull();
  expect(pausedArchive.sessions.find(session => session.id === archivedBefore)?.status).toBe("completed");
  await button(telemetry, "Start recording").click();
  await expect(button(telemetry, "Stop recording")).toBeVisible();
  let newArchive;
  await expect.poll(async () => {
    newArchive = (await archive()).active_id;
    return newArchive;
  }).toBeTruthy();
  expect(newArchive).not.toBe(archivedBefore);
  await expect.poll(async () => {
    const records = await operator.request.get(
      `${operatorUrl}/api/robots/alpha/telemetry/sessions/${newArchive}/records?limit=50`,
    );
    if (!records.ok()) return false;
    return (await records.json()).records.some(row => row.frame_id && row.sha256);
  }).toBe(true);
  const lastObservation = await (await inventory()).json();
  expect(lastObservation.lifecycle_available).toBe(false);
  for (const id of ["alpha", "charlie"]) {
    const peer = lastObservation.robots.find(row => row.id === id);
    expect(peer.frame_id).not.toBe(peerFrames.get(id));
    expect(peer.frame_id.split(":")[0]).toBe(peers[id].frame.split(":")[0]);
    expect(containers(id)).toEqual(peers[id].containers);
  }
  await admin.screenshot({ path: artifacts + "/supervisor-offline-live-admin.png" });
  await record("Live Admin inventory and independent Telemetry remained available", {
    firstObservation, lastObservation, closedAlphaArchive: archivedBefore, newAlphaArchive: newArchive,
  });

  step = "start replacement supervisor while Compose is still paused";
  const logfile = openSync(artifacts + "/replacement-supervisor.log", "w");
  try {
    replacement = spawn(args[0], args.slice(1), { stdio: ["ignore", logfile, logfile] });
  } finally {
    closeSync(logfile);
  }
  await expect.poll(async () => (await (await inventory()).json()).lifecycle_available).toBe(true);
  const stillRunning = await (await inventory()).json();
  const post = await admin.request.post(`${adminUrl}/api/fleet/robots/bravo/${competingAction}`);
  await record("Restart observation while original CLI was paused", {
    inventory: stillRunning, overlapping_action: post.status(), bravo: containers("bravo"),
  });
  expect(stillRunning.robots.find(robot => robot.id === "bravo").operation?.id).toBe(accepted.id);
  expect(stillRunning.busy).toBe(true);
  expect(post.status()).toBe(409);
  await expect(button(bravo, "Start simulator")).toBeDisabled();
  process.kill(paused, "SIGCONT");
  paused = undefined;

  step = "reconcile the interrupted operation, then explicitly recover";
  let interrupted;
  await expect.poll(async () => {
    const rows = await (await inventory()).json();
    interrupted = rows.robots.find(robot => robot.id === "bravo").operation;
    return interrupted?.state;
  }, { timeout: 75000 }).toBe("failed");
  expect(interrupted.id).toBe(accepted.id);
  await expect(bravo.getByRole("status")).toHaveText("Maintenance hold");
  await expect(bravo.getByRole("alert")).toContainText("interrupted");
  await expect(button(operator, "Arm controls")).toBeDisabled();
  await bravo.screenshot({ path: artifacts + "/supervisor-interrupted.png" });
  const visibleReceipt = observedStop ? await bravo.getByText(observedStop.request_id, { exact: true }).isVisible() : null;
  await record("Interrupted result before explicit recovery", { interrupted, observedStop, visibleReceipt });
  const retry = await action("start", "Start simulator");
  await expect(bravo.getByRole("status")).toHaveText("Ready", { timeout: 75000 });
  const after = await (await inventory()).json();
  const finished = after.robots.find(robot => robot.id === "bravo").operation;
  expect(finished.id).toBe(retry.id);
  expect(finished.startup_stop.sdk.request_id).toBe(finished.startup_stop.request_id);
  expect((await state("bravo")).control.armed).toBe(false);
  await expect(button(operator, "Arm controls")).toBeEnabled();
  for (const id of ["alpha", "charlie"]) {
    const current = (await state(id)).camera.frame_id;
    expect(current.split(":")[0]).toBe(peers[id].frame.split(":")[0]);
    expect(current).not.toBe(peers[id].frame);
    expect(containers(id)).toEqual(peers[id].containers);
  }
  await record("Explicit retry recovered the original SDK and left Bravo disarmed", { finished });
  if (observedStop) {
    step = "compare the retained original Stop receipt with the observed SDK zero";
    expect(recordedBeforeCrash).toMatchObject({ id: accepted.id, state: "running", stop: { sdk: observedStop } });
    expect(interrupted.stop?.sdk).toEqual(observedStop);
    expect(interrupted.stop?.request_id).toBe(observedStop.request_id);
    expect(visibleReceipt).toBe(true);

    step = "drive Bravo after explicit recovery and verify STOP";
    const recoveredMotion = await holdForward();
    expect(recoveredMotion.sdkSession).toBe(finished.startup_stop.sdk.session);
    const stopReply = operator.waitForResponse(reply => reply.url() === `${operatorUrl}/api/robots/bravo/stop`
      && reply.request().method() === "POST");
    await button(operator, "STOP").press("Enter");
    expect((await stopReply).status()).toBe(200);
    let stopped;
    await expect.poll(async () => {
      stopped = await state("bravo");
      return !stopped.control.armed && stopped.control.stop_acknowledged &&
        stopped.control.command.vx_cm_s === 0 && sdk(stopped).session === recoveredMotion.sdkSession &&
        sdk(stopped).stop_count > recoveredMotion.sdkStops;
    }).toBe(true);
    await operator.mouse.up();
    await record("Explicit Arm after recovery enabled measured Forward and another SDK stop", {
      recoveredMotion, finalZeroAck: stopped.control.last_ack_at, finalSdkStopCount: sdk(stopped).stop_count,
    });
  }
} catch (error) {
  timeline.failure = { step, message: String(error) };
  const bravoState = await state("bravo").catch(() => null);
  if (bravoState) {
    timeline.failure.bravo = { fault: bravoState.simulation?.fault,
      rpcTimeout: bravoState.simulation?.backend_status?.last_rpc_timeout, reason: bravoState.control.reason };
  }
  await admin.screenshot({ path: artifacts + "/supervisor-loss-failure.png" }).catch(() => {});
  await save();
  throw error;
} finally {
  if (paused) process.kill(paused, "SIGCONT");
  await operator.mouse.up().catch(() => {});
  if (replacement && replacement.exitCode === null && replacement.signalCode === null) {
    await new Promise(resolve => {
      replacement.once("exit", resolve);
      replacement.kill("SIGTERM");
    });
  }
  await browser.close();
}
