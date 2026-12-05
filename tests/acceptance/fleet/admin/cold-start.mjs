import { createHash } from "node:crypto";
import { execFileSync } from "node:child_process";
import { readFileSync, unlinkSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { adminUrl, artifacts, button, credential, env, expect, launchBrowser, operatorUrl } from "../support/browser.mjs";
import { forwardTravelCm } from "../support/measured-motion.mjs";
import { writeFleetReport } from "../support/report.mjs";

const browser = await launchBrowser("chromium");
const observer = await browser.newContext({ viewport: { width: 1200, height: 720 } });
const operator = await observer.newPage();
const admin = await browser.newPage({ viewport: { width: 1200, height: 720 } });
const arm = button(operator, "Arm controls");
const dashboard = name => admin.getByRole("article", { name: `PuppyPi ${name}` });
const targetState = robot => `${operatorUrl}/api/robots/${robot}/state`;
const inventory = adminUrl + "/api/fleet/robots";
const sdk = state => state.simulation?.backend_status?.latest_sdk_target;
const source = state => state.camera.frame_id.split(":")[0];
const report = { stages: [] };
const save = () => writeFleetReport(join(artifacts, "fleet-cold-start.json"), report);
const captureView = (page, name) => page.screenshot({ path: join(artifacts, name + ".png") });
const robots = [["alpha", "Alpha"], ["bravo", "Bravo"], ["charlie", "Charlie"]];
let step = "pair with the cold Fleet and select offline Alpha";

function simulatorContainers(...args) {
  const containers = execFileSync("docker", ["ps", ...args, "--format", "{{.Names}}"], { encoding: "utf8" }).split("\n");
  return containers.filter(name => robots.some(([id]) => name.startsWith(`${env.SCOUT_FLEET_PROJECT}-${id}-`)));
}

function simulatorState(robot, service) {
  expect(env.SCOUT_FLEET_PROJECT).toMatch(/^acceptance-fleet-[a-z0-9]+$/);
  return JSON.parse(execFileSync("docker", ["inspect", "--format", "{{json .State}}",
    `${env.SCOUT_FLEET_PROJECT}-${robot}-${service}-1`], { encoding: "utf8", timeout: 5000 }));
}

async function json(client, url) {
  const reply = await client.get(url, { timeout: 3000 });
  try {
    expect(reply.status()).toBe(200);
    return await reply.json();
  } finally {
    await reply.dispose();
  }
}
const state = (robot = "alpha") => json(observer.request, targetState(robot));
const fleet = () => json(admin.request, inventory);
const operation = async robot => (await fleet()).robots.find(row => row.id === robot).operation;
async function record(details) {
  report.stages.push({ step, ...details });
  await save();
}

async function lifecycle(robot, name, action, expected = "succeeded") {
  const reply = admin.waitForResponse(r => r.url() === `${inventory}/${robot}/${action}` && r.request().method() === "POST");
  await button(dashboard(name), action === "start" ? "Start simulator" : "Stop simulator").click();
  const accepted = await reply;
  expect(accepted.status()).toBe(202);
  const job = await accepted.json();
  let terminal;
  const interim = [];
  await expect.poll(async () => {
    terminal = await operation(robot);
    if (terminal?.id !== job.id) return "pending";
    if (terminal.state === "running" && interim.length < 100) {
      const observed = await state(robot);
      interim.push({ camera: observed.camera.frame_id, ready: observed.control.ready, armed: observed.control.armed });
    }
    return terminal.state;
  }, { timeout: 90000, intervals: [200, 400, 600] }).toMatch(/^(succeeded|failed)$/);
  await record({ robot, action, terminal, interim });
  expect(terminal.state, terminal.error).toBe(expected);
  return terminal;
}

async function diagnoseStartupFailure() {
  const profilePath = join(artifacts, "simulators", "alpha", "profile.json");
  const original = readFileSync(profilePath, "utf8");
  const profile = JSON.parse(original);
  profile.camera_max_age_s = 0.000001;
  writeFileSync(profilePath, JSON.stringify(profile));
  try {
    step = "show the actual failed Gazebo readiness check in Admin and Drive";
    const failed = await lifecycle("alpha", "Alpha", "start", "failed");
    const health = JSON.parse(execFileSync("docker", ["inspect", "--format", "{{json .State.Health}}",
      `${env.SCOUT_FLEET_PROJECT}-alpha-gazebo-1`], { encoding: "utf8", timeout: 5000 }));
    const probe = health.Log.at(-1);
    const observed = await state();
    await record({ probe, error: failed.error, camera: observed.camera.frame_id, sdk: sdk(observed),
      armed: observed.control.armed, drive_ready: observed.control.ready, profile_camera_age_limit_s: profile.camera_max_age_s });
    expect(probe.ExitCode).toBe(1);
    const reason = "Camera frame exceeded the Drive age limit";
    expect(probe.Output).toContain(reason);
    expect(observed.camera.fresh).toBe(true);
    expect(observed.control.armed).toBe(false);
    expect(sdk(observed).command_count).toBe(0);
    await expect(arm).toBeDisabled();
    const alpha = dashboard("Alpha");
    await expect(alpha.getByRole("status")).toHaveText("Maintenance hold");
    expect(failed.startup_probe.exit_code).toBe(probe.ExitCode);
    expect(failed.startup_probe.output).toContain(reason);
    await expect(alpha.getByRole("alert")).toContainText(failed.startup_probe.output);
    const notice = operator.getByRole("status", { name: "Simulator maintenance" });
    const motionReason = "Camera frames exceed the simulator's Drive age limit.";
    await expect(notice).toContainText(motionReason);
    expect(observed.control.maintenance).toBe(true);
    expect(observed.simulation.readiness).toMatchObject({
      reason: "camera_frame_expired", limit_s: profile.camera_max_age_s,
    });
    expect(observed.simulation.readiness.age_s).toBeGreaterThan(profile.camera_max_age_s);
    const image = operator.getByAltText("Robot camera view");
    await expect(image).toBeVisible();
    await expect.poll(async () => (await state()).camera.frame_id).not.toBe(observed.camera.frame_id);
    await observer.grantPermissions(["clipboard-read", "clipboard-write"], { origin: operatorUrl });
    await operator.bringToFront();
    await button(notice, "Copy error").click();
    const copied = await operator.evaluate(() => navigator.clipboard.readText());
    expect(copied).toContain(motionReason);
    expect(copied).toContain("camera_frame_expired");
    await record({ operator_notice: await notice.innerText(), readiness: observed.simulation.readiness, copied });
    await Promise.all([captureView(admin, "startup-diagnostic-admin"), captureView(operator, "startup-diagnostic-drive")]);

    step = "stop the unready pair with its original zero receipt";
    const stopped = await lifecycle("alpha", "Alpha", "stop");
    expect(stopped.stop.sdk.request_id).toBe(stopped.stop.request_id);
    expect(stopped.stop.sdk.session).toBe(sdk(observed).session);
    await expect(arm).toBeDisabled();
    return { camera: source(observed), sdk: sdk(observed).session };
  } finally {
    writeFileSync(profilePath, original);
  }
}

async function diagnoseMissingSdkSocket() {
  step = "start only the original SDK and remove its listening socket pathname";
  const project = env.SCOUT_FLEET_PROJECT;
  expect(project).toMatch(/^acceptance-fleet-[a-z0-9]+$/);
  const alphaProfile = join(artifacts, "simulators", "alpha");
  const compose = (...args) => execFileSync("docker", ["compose", "-p", `${project}-alpha`,
    "-f", "deployment/simulation/compose.yaml", "-f", join(alphaProfile, "services.json"), ...args],
  { env: { ...env, SCOUT_SIMULATOR_NAME: "alpha" }, encoding: "utf8", timeout: 15000 });
  compose("up", "-d", "--no-deps", "sdk");
  await expect.poll(() => simulatorState("alpha", "sdk").Health.Status, { timeout: 30000 }).toBe("healthy");
  const initial = JSON.parse(readFileSync(join(alphaProfile, "vendor-sdk-initial.json"), "utf8"));
  const pid = simulatorState("alpha", "sdk").Pid;
  unlinkSync(join(alphaProfile, "vendor-sdk.sock"));
  let missing;
  await expect.poll(() => {
    missing = simulatorState("alpha", "sdk");
    return missing.Health.Status;
  }, { timeout: 75000, intervals: [1000, 1500] }).toBe("unhealthy");
  expect(missing.Pid).toBe(pid);
  const probe = missing.Health.Log.at(-1);
  expect(probe.ExitCode).toBe(1);
  expect(probe.Output).toContain("The SDK socket path is missing.");

  step = "show the missing SDK listener path in Admin and keep Drive locked";
  const failed = await lifecycle("alpha", "Alpha", "start", "failed");
  await expect(dashboard("Alpha").getByRole("alert")).toContainText(probe.Output.trim());
  expect(failed.startup_probe.service).toBe("sdk");
  const gazebo = simulatorState("alpha", "gazebo");
  expect(gazebo.Status).toBe("created");
  expect(gazebo.Pid).toBe(0);
  const observed = await state();
  expect(observed.camera.available).toBe(false);
  expect(observed.control.armed).toBe(false);
  await expect(arm).toBeDisabled();
  await captureView(admin, "sdk-startup-diagnostic-admin");
  await record({ probe, pid, gazebo_status: gazebo.Status, camera_available: observed.camera.available,
    armed: observed.control.armed, sdk_session: initial.initial.session });
  return { camera: null, sdk: initial.initial.session, pid, startedAt: missing.StartedAt };
}

async function digest(id) {
  const reply = await observer.request.get(`${operatorUrl}/api/robots/alpha/recordings/${id}/frames/0`);
  try {
    expect(reply.status()).toBe(200);
    return createHash("sha256").update(await reply.body()).digest("hex");
  } finally {
    await reply.dispose();
  }
}

try {
  const simulators = simulatorContainers("-a");
  expect(simulators).toHaveLength(0);
  await admin.goto(adminUrl);
  await admin.getByLabel("Admin access code").fill(credential("scout-admin", "admin-access-code.txt"));
  await button(admin, "Open administration").click();
  for (const [, name] of robots) {
    await expect(dashboard(name).getByRole("status")).toHaveText("Offline");
  }
  await captureView(admin, "cold-admin-offline");
  await operator.bringToFront();
  await operator.goto(operatorUrl);
  await operator.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(operator, "Open Field Console").click();
  const picker = operator.getByRole("combobox", { name: "Select robot" });
  await expect(picker).toContainText("PuppyPi Alpha · Offline");
  await picker.selectOption("alpha");
  await operator.waitForURL(operatorUrl + "/robots/alpha");
  await button(operator, "Drive").click();
  await expect(arm).toBeDisabled();
  await record({ simulators, operator_robot: "alpha", armed: (await state()).control.armed });

  const diagnostics = process.argv[2];
  const failedSource = diagnostics === "startup-diagnostics" ? await diagnoseStartupFailure()
    : diagnostics === "sdk-startup-diagnostics" ? await diagnoseMissingSdkSocket() : null;

  step = failedSource?.pid ? "retry the failed SDK boot entirely from Admin"
    : "start Alpha from Admin while the same Operator tab waits";
  const alphaJob = await lifecycle("alpha", "Alpha", "start");
  await expect(dashboard("Alpha").getByRole("status")).toHaveText("Ready");
  await expect(dashboard("Alpha").getByRole("alert")).toHaveCount(0);
  await expect(arm).toBeEnabled();
  const alpha = await state();
  expect(alpha.control.armed).toBe(false);
  expect(alphaJob.startup_stop.sdk.session).toBe(sdk(alpha).session);
  expect(alphaJob.startup_stop.sdk.request_id).toBe(alphaJob.startup_stop.request_id);
  if (failedSource) {
    if (failedSource.camera) expect(source(alpha)).not.toBe(failedSource.camera);
    expect(sdk(alpha).session).not.toBe(failedSource.sdk);
    expect(alpha.control.maintenance).toBe(false);
    expect(alpha.simulation.readiness).toBeNull();
    await expect(operator.getByRole("status", { name: "Simulator maintenance" })).toHaveCount(0);
  }
  if (failedSource?.pid) {
    const replacement = simulatorState("alpha", "sdk");
    expect(replacement.Pid).not.toBe(failedSource.pid);
    expect(replacement.StartedAt).not.toBe(failedSource.startedAt);
    expect(alphaJob.restarted_after_sdk_startup_failure).toBe(true);
    expect(sdk(alpha).command_count).toBe(0);
    await record({ before: failedSource, after: { pid: replacement.Pid, startedAt: replacement.StartedAt,
      sdk: sdk(alpha).session, sdk_zero: alphaJob.startup_stop.sdk, armed: alpha.control.armed } });
    await captureView(admin, "sdk-startup-recovered-admin");
  }
  const image = operator.getByAltText("Robot camera view");
  await expect.poll(() => image.evaluate(node => node.naturalWidth)).toBeGreaterThan(0);
  await captureView(operator, "cold-alpha-ready");

  step = "verify actual Alpha motion and save a capture";
  await operator.bringToFront();
  await arm.click();
  const forward = button(operator, "Forward");
  await expect(forward).toBeEnabled();
  await forward.hover();
  await operator.mouse.down();
  let signedForwardCm;
  try {
    await expect.poll(async () => {
      const moving = await state();
      if (!moving.telemetry.measured_pose?.fresh || moving.control.command.vx_cm_s <= 0 ||
          sdk(moving).command_count <= sdk(alpha).command_count) return 0;
      signedForwardCm = forwardTravelCm(alpha.telemetry.measured_pose.pose, moving.telemetry.measured_pose.pose);
      return signedForwardCm;
    }).toBeGreaterThan(1);
  } finally {
    await operator.mouse.up();
  }
  await button(operator, "STOP").click();
  await expect.poll(async () => {
    const stopped = await state();
    return !stopped.control.armed && stopped.control.stop_acknowledged;
  }).toBe(true);
  await button(operator, "Camera tools").click();
  const capture = operator.waitForResponse(r => r.url() === `${operatorUrl}/api/robots/alpha/captures` && r.request().method() === "POST");
  await button(operator.getByRole("dialog", { name: "Camera tools" }), "Capture").click();
  const reply = await capture;
  expect(reply.status()).toBe(201);
  const { id } = await reply.json();
  const originalDigest = await digest(id);
  await record({ signed_forward_cm: signedForwardCm, capture: id, sha256: originalDigest });

  step = "start Bravo while Alpha's original camera stays live";
  const bravoJob = await lifecycle("bravo", "Bravo", "start");
  expect(bravoJob.reservation.cpus).toBeGreaterThan(alphaJob.reservation.cpus);
  await expect(dashboard("Bravo").getByRole("status")).toHaveText("Ready");
  const bravo = await state("bravo");
  const stillAlpha = await state();
  expect(source(stillAlpha)).toBe(source(alpha));
  expect(stillAlpha.camera.frame_id).not.toBe(alpha.camera.frame_id);

  step = "stop and restart Alpha while Bravo stays available";
  const halt = await lifecycle("alpha", "Alpha", "stop");
  expect(halt.stop.sdk.request_id).toBe(halt.stop.request_id);
  await expect(dashboard("Alpha").getByRole("status")).toHaveText("Stopped");
  await expect(arm).toBeDisabled();
  await expect(dashboard("Bravo").getByRole("status")).toHaveText("Ready");
  await lifecycle("alpha", "Alpha", "start");
  await expect(arm).toBeEnabled();
  await expect(dashboard("Alpha").getByRole("status")).toHaveText("Ready");
  const [restarted, unchanged] = await Promise.all([state(), state("bravo")]);
  expect(restarted.control.armed).toBe(false);
  expect(source(restarted)).not.toBe(source(alpha));
  expect(sdk(restarted).session).not.toBe(sdk(alpha).session);
  expect(source(unchanged)).toBe(source(bravo));
  expect(unchanged.camera.frame_id).not.toBe(bravo.camera.frame_id);
  expect(await digest(id)).toBe(originalDigest);
  await captureView(admin, "cold-running-fleet");
  await record({ alpha_before: alpha.camera.frame_id, alpha_after: restarted.camera.frame_id,
    bravo_before: bravo.camera.frame_id, bravo_after: unchanged.camera.frame_id, unchanged_sha256: originalDigest });

  step = "admit the third simulator and shut down through Admin";
  const charlieJob = await lifecycle("charlie", "Charlie", "start");
  expect(charlieJob.reservation.cpus).toBe(3 * alphaJob.reservation.cpus);
  expect(charlieJob.startup_stop.sdk.request_id).toBe(charlieJob.startup_stop.request_id);
  await expect(dashboard("Charlie").getByRole("status")).toHaveText("Ready");
  for (const [robot, name] of robots) {
    const stopped = await lifecycle(robot, name, "stop");
    expect(stopped.stop.sdk.request_id).toBe(stopped.stop.request_id);
    await expect(dashboard(name).getByRole("status")).toHaveText("Stopped");
  }
  expect(simulatorContainers()).toHaveLength(0);
  await expect(arm).toBeDisabled();
  await captureView(admin, "cold-admin-stopped");
} catch (error) {
  report.failure = { step, message: String(error) };
  await Promise.all([captureView(admin, "cold-admin-failure").catch(() => {}),
    captureView(operator, "cold-operator-failure").catch(() => {})]);
  throw error;
} finally {
  await operator.mouse.up().catch(() => {});
  await save();
  await browser.close();
}
