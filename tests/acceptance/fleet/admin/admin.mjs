import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { chromium, expect, env, artifacts, operatorUrl, adminUrl, credential, button } from "../support/browser.mjs";
import { robotRowStatus } from "../support/admin.mjs";
import { writeFleetReport } from "../support/report.mjs";

const sessions = await Promise.all([chromium.launch({ args: ["--disable-gpu"] }), chromium.launch({ args: ["--disable-gpu"] })]);
const [operator, admin] = await Promise.all(sessions.map(browser => browser.newContext({ viewport: { width: 1050, height: 620 } })));
const drive = await operator.newPage();
const dashboard = await admin.newPage();
const timeline = { stages: [] };
const budgetTest = process.argv[2] === "budget";
const sdkLossTest = process.argv[2] === "sdk-loss";
const filename = budgetTest ? "admin-budget-results" : sdkLossTest ? "admin-sdk-loss-results" : "admin-results";
const save = () => writeFleetReport(artifacts + "/" + filename + ".json", timeline);
const article = id => dashboard.getByRole("article", { name: "PuppyPi " + id, exact: true });
const frame = async id => (await robot(id)).camera.frame_id;
const robot = async id => (await operator.request.get(operatorUrl + "/api/robots/" + id + "/state")).json();
const inventory = async () => {
  const response = await admin.request.get(adminUrl + "/api/fleet/robots");
  assert.equal(response.status(), 200);
  return response.json();
};
const operation = async id => (await inventory()).robots.find(row => row.id === id).operation;
const screenshot = (page, name) => page.screenshot({ path: artifacts + "/" + name + ".png" });
const stage = async (name, detail) => { timeline.stages.push({ name, ...detail }); await save(); };
const target = (id, ...args) => execFileSync("docker", [
  "compose", "-p", env.SCOUT_FLEET_PROJECT + "-" + id, "-f", "deployment/simulation/compose.yaml",
  "-f", env.SCOUT_FLEET_PROFILES + "/" + id + "/services.json", ...args,
], { env: { ...env, SCOUT_SIMULATOR_NAME: id }, encoding: "utf8", stdio: "pipe" });
const requestAction = async (row, name, id, action) => {
  const response = dashboard.waitForResponse(r => r.url() === adminUrl + "/api/fleet/robots/" + id + "/" + action
    && r.request().method() === "POST");
  await button(row, name).click();
  const queued = await response;
  assert.equal(queued.status(), 202, await queued.text());
  return queued.json();
};
const awaitOutcome = async (id, job, state = "succeeded") => {
  await expect.poll(async () => {
    const result = await operation(id);
    return result?.id === job.id ? result.state : null;
  }, { timeout: 90000, intervals: [200, 350, 500] }).toMatch(/^(succeeded|failed)$/);
  const actual = await operation(id);
  if (actual.state !== state) await stage("Unexpected terminal Admin operation", { id, expected: state, actual });
  expect(actual.state, actual.error).toBe(state);
  return actual;
};
const choose = async id => {
  await drive.getByRole("combobox", { name: "Select robot" }).selectOption(id);
  await drive.waitForURL(operatorUrl + "/robots/" + id);
};
const sha256 = bytes => createHash("sha256").update(bytes).digest("hex");

async function exerciseBudget() {
  step = "stop Bravo and attempt an over-budget restart";
  const alphaBefore = await frame("alpha");
  const stopBravo = await requestAction(article("Bravo"), "Stop simulator", "bravo", "stop");
  await awaitOutcome("bravo", stopBravo);
  await expect(robotRowStatus(article("Bravo"))).toHaveText("Stopped");
  const tooLarge = await requestAction(article("Bravo"), "Start simulator", "bravo", "start");
  const denied = await awaitOutcome("bravo", tooLarge, "failed");
  expect(denied.error).toContain("exceeds 20 CPU");
  expect(denied.reservation).toEqual({ cpus: 30, memory_mib: 14592 });
  expect(target("bravo", "ps", "--status", "running", "-q").trim()).toBe("");
  await screenshot(dashboard, "09-admin-budget-denied");
  await stage("real supervisor rejected the over-budget Compose operation", { denied, alphaBefore });

  step = "release Charlie's reservation and retry";
  const stopCharlie = await requestAction(article("Charlie"), "Stop simulator", "charlie", "stop");
  await awaitOutcome("charlie", stopCharlie);
  const retry = await requestAction(article("Bravo"), "Start simulator", "bravo", "start");
  const admitted = await awaitOutcome("bravo", retry);
  expect(admitted.reservation).toEqual({ cpus: 20, memory_mib: 9728 });
  expect(await frame("alpha")).not.toBe(alphaBefore);
  await expect(robotRowStatus(article("Bravo"))).toHaveText("Ready");
  await screenshot(dashboard, "10-admin-budget-retry");
  await stage("released owned capacity and admitted the real replacement", { admitted, alphaAfter: await frame("alpha") });
}

async function exerciseSdkLoss() {
  const bravo = article("Bravo");
  const observations = async () => Object.fromEntries(await Promise.all(
    ["alpha", "bravo", "charlie"].map(async id => [id, {
      frame: await frame(id), services: target(id, "ps", "--status", "running", "-q").trim().split("\n").filter(Boolean),
    }]),
  ));
  const before = await observations();
  step = "lose only Bravo SDK while Drive is active";
  await drive.bringToFront();
  await drive.getByRole("slider", { name: "Joystick speed" }).fill("16");
  const forward = button(drive, "Forward");
  await button(drive, "Arm controls").click();
  await expect(forward).toBeEnabled();
  await forward.hover();
  await drive.mouse.down();
  await expect.poll(async () => (await robot("bravo")).control.command.vx_cm_s).toBeGreaterThan(0);
  target("bravo", "kill", "-s", "SIGKILL", "sdk");
  await expect.poll(async () => (await robot("bravo")).simulation?.fault).toBeTruthy();
  await drive.mouse.up();
  const failed = await robot("bravo");
  const during = await observations();
  await expect(button(drive, "Arm controls")).toBeDisabled();
  expect(failed.camera.fresh).toBe(true);
  expect(during.bravo.services).toHaveLength(1);
  await screenshot(drive, "sdk-loss-drive");
  await stage("Real SDK loss during Drive left Gazebo and its live camera up", {
    before, during, fault: failed.simulation.fault, control: failed.control,
  });

  step = "request Admin Stop while Bravo SDK is absent";
  const stop = await requestAction(bravo, "Stop simulator", "bravo", "stop");
  const refused = await awaitOutcome("bravo", stop, "failed");
  expect(refused.stop.acknowledged_at).toBe(null);
  expect(refused.stop.bridge_acknowledged_at).toBeTruthy();
  expect(refused.stop.sdk).toBe(null);
  await expect(robotRowStatus(bravo)).toHaveText("Maintenance hold");
  expect((await observations()).bravo.services).toEqual(during.bravo.services);
  await screenshot(dashboard, "sdk-loss-stop");
  await stage("Admin Stop preserved the unconfirmed zero and maintenance hold", { refused, observed: await observations() });

  step = "restore Bravo from the Admin Start button";
  const start = await requestAction(bravo, "Start simulator", "bravo", "start");
  await expect.poll(async () => (await operation("bravo"))?.state, { timeout: 90000 }).not.toBe("running");
  const recovered = await operation("bravo");
  const after = await observations();
  await stage("Admin Start terminal outcome after SDK-only loss", { recovered, after, operator: (await robot("bravo")).simulation });
  expect(recovered.id).toBe(start.id);
  expect(recovered.state, recovered.error).toBe("succeeded");
  expect(recovered.restarted_after_sdk_loss).toBe(true);
  expect(recovered.startup_stop.sdk.request_id).toBe(recovered.startup_stop.request_id);
  expect(after.bravo.frame.split(":")[0]).not.toBe(before.bravo.frame.split(":")[0]);
  for (const id of ["alpha", "charlie"]) {
    expect(after[id].services).toEqual(before[id].services);
    expect(after[id].frame.split(":")[0]).toBe(before[id].frame.split(":")[0]);
    expect(after[id].frame).not.toBe(before[id].frame);
  }
  await expect(robotRowStatus(bravo)).toHaveText("Ready");
  await expect(button(drive, "Arm controls")).toBeEnabled();
  const startPose = (await robot("bravo")).telemetry.measured_pose.pose;
  const movedCm = async () => {
    const pose = (await robot("bravo")).telemetry.measured_pose.pose;
    return 100 * ((pose.x_m - startPose.x_m) * Math.cos(startPose.yaw_rad) +
      (pose.y_m - startPose.y_m) * Math.sin(startPose.yaw_rad));
  };
  step = "explicitly Arm and drive Bravo after recovery";
  expect((await robot("bravo")).control.armed).toBe(false);
  await drive.bringToFront();
  await button(drive, "Arm controls").click();
  await expect(forward).toBeEnabled();
  await forward.hover();
  await drive.mouse.down();
  await expect.poll(movedCm).toBeGreaterThan(2);
  const displacementCm = await movedCm();
  await drive.mouse.up();
  await button(drive, "STOP").click();
  await expect.poll(async () => (await robot("bravo")).control.stop_acknowledged).toBe(true);
  await stage("Recovered Bravo moved under the original SDK and acknowledged a new stop", { displacementCm });
}
let step = "sign in separately";
try {
  await drive.goto(operatorUrl);
  await drive.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(drive, "Open Field Console").click();
  await expect(drive.getByRole("combobox").locator("option:not([disabled])")).toHaveCount(3);
  await choose("bravo");
  await button(drive, "Drive").click();
  await expect(button(drive, "Arm controls")).toBeEnabled();
  const unauthorized = await operator.request.post(adminUrl + "/api/fleet/robots/bravo/stop");
  expect(unauthorized.status()).toBe(401);
  const absent = await operator.request.post(operatorUrl + "/api/fleet/robots/bravo/stop");
  expect([404, 405]).toContain(absent.status());

  await dashboard.goto(adminUrl);
  await dashboard.getByLabel("Admin access code").fill(credential("scout-admin", "admin-access-code.txt"));
  await button(dashboard, "Open administration").click();
  await expect(robotRowStatus(article("Bravo"))).toHaveText("Ready");
  await stage("separate Admin authentication", { wrongCookieStatus: unauthorized.status(), operatorRouteStatus: absent.status() });

  if (budgetTest) {
    await exerciseBudget();
  } else if (sdkLossTest) {
    await exerciseSdkLoss();
  } else {
    step = "capture a Bravo reference before restart";
    await button(drive, "Camera tools").click();
    const tools = drive.getByRole("dialog", { name: "Camera tools" });
    const captured = drive.waitForResponse(r => r.url() === operatorUrl + "/api/robots/bravo/captures"
      && r.request().method() === "POST");
    await button(tools, "Capture").click();
    const captureResponse = await captured;
    expect(captureResponse.status()).toBe(201);
    const capturedRecord = await captureResponse.json();
    const captureUrl = operatorUrl + "/api/robots/bravo/recordings/" + capturedRecord.id + "/frames/0";
    const file = await operator.request.get(captureUrl);
    expect(file.status()).toBe(200);
    const originalDigest = sha256(await file.body());

    step = "stop Bravo while Forward remains held";
    const alphaBefore = await frame("alpha"), charlieBefore = await frame("charlie"), bravoBefore = await frame("bravo");
    await drive.getByRole("slider", { name: "Joystick speed" }).fill("16");
    await button(drive, "Arm controls").click();
    const forward = button(drive, "Forward");
    await expect(forward).toBeEnabled();
    await forward.hover();
    await drive.mouse.down();
    await expect.poll(async () => (await robot("bravo")).control.command.vx_cm_s).toBeGreaterThan(0);
    const actualDriveBefore = await robot("bravo");
    const stopped = await requestAction(article("Bravo"), "Stop simulator", "bravo", "stop");
    const stopOutcome = await awaitOutcome("bravo", stopped);
    await drive.mouse.up();
    expect(stopOutcome.stop.acknowledged_at).toBeTruthy();
    expect(stopOutcome.stop.sdk.request_id).toBe(stopOutcome.stop.request_id);
    expect(target("bravo", "ps", "--status", "running", "-q").trim()).toBe("");
    await expect(robotRowStatus(article("Bravo"))).toHaveText("Stopped");
    expect((await robot("bravo")).control.armed).toBe(false);
    expect(await frame("alpha")).not.toEqual(alphaBefore);
    expect(await frame("charlie")).not.toEqual(charlieBefore);
    await screenshot(dashboard, "06-admin-bravo-stopped");
    await stage("Admin stop quiesces real Bravo and keeps the other cameras live", {
      priorCommand: actualDriveBefore.control.command, stopOutcome, alphaBefore, charlieBefore,
      alphaAfter: await frame("alpha"), charlieAfter: await frame("charlie"),
    });
    await choose("alpha");
    await expect(button(drive, "Arm controls")).toBeEnabled();

    step = "restore Bravo during an overlapping Admin request";
    const start = await requestAction(article("Bravo"), "Start simulator", "bravo", "start");
    const overlap = await admin.request.post(adminUrl + "/api/fleet/robots/charlie/stop");
    expect(overlap.status()).toBe(409);
    const startOutcome = await awaitOutcome("bravo", start);
    await expect(robotRowStatus(article("Bravo"))).toHaveText("Ready");
    const bravoAfter = await frame("bravo");
    expect(bravoAfter.split(":")[0]).not.toEqual(bravoBefore.split(":")[0]);
    expect((await robot("bravo")).control.armed).toBe(false);
    expect(startOutcome.reservation.cpus).toBeGreaterThan(0);
    const retained = await operator.request.get(captureUrl);
    expect(retained.status()).toBe(200);
    expect(sha256(await retained.body())).toBe(originalDigest);
    await screenshot(dashboard, "07-admin-bravo-restored");
    await stage("Compose startup, camera rekey, exact capture retained, overlap rejected", {
      startOutcome, bravoBefore, bravoAfter, overlap: overlap.status(),
      capture: capturedRecord.id, unchangedDigest: originalDigest,
    });

    step = "toggle the running Bravo Telemetry archive from Admin";
    await button(article("Bravo"), "Modules").click();
    const telemetry = dashboard.locator(".module-row").filter({ hasText: "psutil and MCAP" });
    await telemetry.locator("summary").click();
    await button(telemetry, "Stop recording").click();
    await expect(button(telemetry, "Start recording")).toBeVisible();
    await button(telemetry, "Start recording").click();
    await expect(button(telemetry, "Stop recording")).toBeVisible();
    await stage("Runtime Telemetry stopped and started through Bravo module controls");

    step = "cut the Bravo relay before asking Admin for zero";
    target("bravo", "kill", "-s", "SIGKILL", "gazebo");
    await expect.poll(async () => (await robot("bravo")).connected).toBe(false);
    const faultStop = await requestAction(article("Bravo"), "Stop simulator", "bravo", "stop");
    const failure = await awaitOutcome("bravo", faultStop, "failed");
    expect(failure.stop.acknowledged_at).toBe(null);
    await expect(article("Bravo").getByRole("alert")).toContainText("did not acknowledge zero");
    await expect(robotRowStatus(article("Bravo"))).toHaveText("Maintenance hold");
    expect(target("bravo", "ps", "--status", "running", "-q").trim()).not.toBe("");
    await screenshot(dashboard, "08-admin-unconfirmed-zero");
    const recovery = await requestAction(article("Bravo"), "Start simulator", "bravo", "start");
    const recovered = await awaitOutcome("bravo", recovery);
    await expect(robotRowStatus(article("Bravo"))).toHaveText("Ready");
    await stage("Failed zero retained the hold; Start restored the real newly started bridge", { failure, recovered });
  }
} catch (error) {
  timeline.failure = { step, message: String(error) };
  await screenshot(dashboard, "admin-failure").catch(() => {});
  await screenshot(drive, "admin-operator-failure").catch(() => {});
  await save();
  throw error;
} finally {
  await drive.mouse.up().catch(() => {});
  await operator.request.post(operatorUrl + "/api/robots/bravo/stop", { timeout: 1200 }).catch(() => {});
  await Promise.all(sessions.map(browser => browser.close()));
}
