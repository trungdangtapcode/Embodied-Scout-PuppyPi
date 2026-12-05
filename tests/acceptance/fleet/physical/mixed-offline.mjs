import { readFile, readdir, writeFile } from "node:fs/promises";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { chromium, expect, artifacts, operatorUrl, adminUrl, credential, button, fleetComposeArgs } from "../support/browser.mjs";

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const page = await browser.newPage({ viewport: { width: 1000, height: 600 } });
const admin = await browser.newPage({ viewport: { width: 1000, height: 650 } });
await page.addInitScript(() => window.addEventListener("puppypi-camera-painted", event => {
  window.lastScoutPaintedFrame = event.detail.frame_id;
}));
const snapshot = (view, name) => view.screenshot({ path: artifacts + "/" + name + ".png" });
const selector = page.getByRole("combobox", { name: "Select robot" });
const state = async id => {
  const response = await page.request.get(operatorUrl + "/api/robots/" + id + "/state");
  try {
    expect(response.ok()).toBe(true);
    return await response.json();
  } finally {
    await response.dispose();
  }
};
const select = async id => {
  await selector.selectOption(id);
  await page.waitForURL(operatorUrl + "/robots/" + id);
};
const compose = (...args) => promisify(execFile)("docker", fleetComposeArgs(...args), { timeout: 50000 });
const inventoryUrl = adminUrl + "/api/fleet/robots";
const inventory = () => admin.request.get(inventoryUrl);
const row = name => admin.getByRole("article", { name, exact: true });
const simulation = row("PuppyPi Simulator");
const camera = page.getByAltText("Robot camera view");
const arm = button(page, "Arm controls");
const sourceOf = frameId => frameId?.split(":")[0];
const sdk = state => state.simulation?.backend_status?.latest_sdk_target;
const driveEvidence = ({ enabled, ready, armed, reason }) => ({ enabled, ready, armed, reason });
const robotEvidence = ({ mode, connected, camera, control }) => ({
  mode, connected, frame_id: camera.frame_id, control: driveEvidence(control),
});
const report = { physicalHardware: "unavailable", walk: [] };
const save = () => writeFile(artifacts + "/mixed-offline.json", JSON.stringify(report, null, 2) + "\n");
let step = "pair Scout and select the original Gazebo target";

async function gazeboRelay() {
  const run = promisify(execFile);
  const { stdout } = await run("docker", ["ps", "-q",
    "--filter", "label=com.docker.compose.project=" + process.env.SCOUT_FLEET_PROJECT + "-sim",
    "--filter", "label=com.docker.compose.service=gazebo"]);
  const [container, ...extra] = stdout.trim().split(/\s+/);
  expect(container).toBeTruthy();
  expect(extra).toEqual([]);
  const result = await run("docker", ["inspect", "--format", "{{json .NetworkSettings.Networks}}", container]);
  return { container, aliases: JSON.parse(result.stdout)[process.env.SCOUT_SIMULATION_NETWORK].Aliases };
}

async function expectPhysicalRowsOffline() {
  for (const name of ["PuppyPi A", "PuppyPi B"]) {
    const physical = row(name);
    await expect(physical.getByRole("status")).toHaveText("Offline");
    await expect(button(physical, "Start simulator")).toHaveCount(0);
    await expect(button(physical, "Stop simulator")).toHaveCount(0);
  }
}

async function simulatorOperation(action, label) {
  const response = admin.waitForResponse(reply =>
    reply.url() === `${inventoryUrl}/sim/${action}` && reply.request().method() === "POST");
  await button(simulation, label).click();
  const accepted = await response;
  expect(accepted.status()).toBe(202);
  const { id } = await accepted.json();
  let operation;
  await expect.poll(async () => {
    const reply = await inventory();
    try {
      if (!reply.ok()) return `Inventory HTTP ${reply.status()}`;
      const { robots } = await reply.json();
      operation = robots.find(robot => robot.id === "sim").operation;
      return operation?.id === id ? operation.state : "pending";
    } finally {
      await reply.dispose();
    }
  }, { timeout: 90000, intervals: [200, 400, 600] }).toMatch(/^(succeeded|failed)$/);
  report.simulatorCycle[action] = operation;
  expect(operation.state, operation.error).toBe("succeeded");
  return operation;
}

async function expectPiBStillOffline() {
  await expect(page).toHaveURL(operatorUrl + "/robots/pi-b");
  await expect(arm).toBeDisabled();
  await expect(camera).toHaveCount(0);
  const physical = await state("pi-b");
  expect(physical.camera.frame_id).toBeNull();
  expect(physical.control.armed).toBe(false);
  return robotEvidence(physical);
}

try {
  const registry = JSON.parse(await readFile(process.env.SCOUT_FLEET_REGISTRY, "utf8"));
  const initialRelay = await gazeboRelay();
  report.relay = { configured: registry.find(entry => entry.id === "sim").relay_host,
    initial: initialRelay.aliases, initialContainer: initialRelay.container };
  report.preparedProfiles = await readdir(process.env.SCOUT_FLEET_PROFILES);
  expect(report.preparedProfiles).toEqual(["sim"]);
  await save();
  await page.goto(operatorUrl);
  await page.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(page, "Open Field Console").click();
  await expect(selector).toContainText("PuppyPi Simulator · Live");
  await select("sim");
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
  let lastFrame = (await state("sim")).camera.frame_id;
  expect(lastFrame).toBeTruthy();

  step = "switch between both disconnected Pi entries";
  for (const id of ["pi-a", "pi-b"]) {
    await select(id);
    await button(page, "Drive").click();
    await expect(page.getByText("Physical", { exact: true })).toBeVisible();
    await expect(button(page, "Arm controls")).toBeDisabled();
    const physical = await state(id);
    expect(physical.mode).toBe("physical");
    expect(physical.camera.frame_id).toBeNull();
    expect(physical.control.armed).toBe(false);
    expect(physical.control.ready).toBe(false);
    const response = await page.request.get(operatorUrl + "/api/robots/" + id + "/frame.jpg");
    expect(response.ok()).toBe(false);
    await expect.poll(async () => (await state("sim")).camera.frame_id).not.toBe(lastFrame);
    lastFrame = (await state("sim")).camera.frame_id;
    report.walk.push({
      id, physical: robotEvidence(physical), scopedFrameStatus: response.status(), continuingGazeboFrame: lastFrame,
    });
  }
  await snapshot(page, "mixed-offline-drive");

  step = "inspect the same registry from the separately paired Admin";
  await admin.goto(adminUrl);
  await admin.getByLabel("Admin access code").fill(credential("scout-admin", "admin-access-code.txt"));
  await button(admin, "Open administration").click();
  await expectPhysicalRowsOffline();
  await expect(simulation.getByRole("status")).toHaveText("Ready");
  await expect(button(simulation, "Stop simulator")).toBeEnabled();
  const unsupported = await admin.request.post(adminUrl + "/api/fleet/robots/pi-a/start");
  expect(unsupported.status()).toBe(404);
  report.physicalLifecycleStatus = unsupported.status();
  await snapshot(admin, "mixed-offline-admin");

  step = "return to the still-running Gazebo camera";
  await select("sim");
  await button(page, "Drive").click();
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
  await expect(button(page, "Arm controls")).toBeEnabled();
  const resumed = await state("sim");
  expect(resumed.control.armed).toBe(false);
  expect(resumed.camera.frame_id.split(":")[0]).toBe(lastFrame.split(":")[0]);
  report.resumed = robotEvidence(resumed);
  await snapshot(page, "mixed-offline-returned");

  step = "stop only Scout while Admin and the simulator supervisor remain running";
  await compose("stop", "scout");
  await expect.poll(async () => (await inventory()).status()).toBe(503);
  const outage = await inventory();
  const outageBody = await outage.json();
  expect(outage.status()).toBe(503);
  expect(outageBody.detail).toMatch(/^Scout live service unavailable \(/);
  await expect(admin.getByRole("alert").filter({ hasText: outageBody.detail })).toBeVisible();
  await expect(simulation.getByRole("status")).toHaveText("Live status unavailable");
  await expect(button(simulation, "Stop simulator")).toBeDisabled();
  await snapshot(admin, "mixed-scout-offline-admin");
  report.scoutOutage = { status: outage.status(), body: outageBody };

  step = "restart only Scout and recover the same Admin tab";
  await compose("up", "-d", "--wait", "--wait-timeout", "30", "scout");
  await expect(simulation.getByRole("status")).toHaveText("Ready");
  await expect(button(simulation, "Stop simulator")).toBeEnabled();
  await expectPhysicalRowsOffline();
  const restored = await (await inventory()).json();
  expect(restored.lifecycle_available).toBe(true);
  const restoredSim = restored.robots.find(row => row.id === "sim");
  expect(restoredSim.armed).toBe(false);
  expect(restoredSim.frame_id.split(":")[0]).toBe(resumed.camera.frame_id.split(":")[0]);
  expect(restoredSim.frame_id).not.toBe(resumed.camera.frame_id);
  report.restored = restored;
  await snapshot(admin, "mixed-scout-restored-admin");

  await page.goto(operatorUrl);
  await page.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(page, "Open Field Console").click();
  await select("sim");
  await button(page, "Drive").click();
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
  await expect(button(page, "Arm controls")).toBeEnabled();
  const original = await state("sim");
  report.repairedDrive = driveEvidence(original.control);
  expect(report.repairedDrive.armed).toBe(false);

  step = "stop the simulator from Admin while Operator stays on offline Pi B";
  report.simulatorCycle = { original: robotEvidence(original), originalSdk: sdk(original).session };
  await select("pi-b");
  await button(page, "Drive").click();
  await expectPiBStillOffline();
  const stop = await simulatorOperation("stop", "Stop simulator");
  expect(stop.stop.sdk.request_id).toBe(stop.stop.request_id);
  expect(stop.stop.sdk.session).toBe(report.simulatorCycle.originalSdk);
  await expect(simulation.getByRole("status")).toHaveText("Stopped");
  let stopped;
  await expect.poll(async () => {
    stopped = await state("sim");
    return stopped.camera.fresh;
  }).toBe(false);
  report.simulatorCycle.simulatorWhileStopped = { ...robotEvidence(stopped), fresh: stopped.camera.fresh };
  report.simulatorCycle.piWhileStopped = await expectPiBStillOffline();
  await expectPhysicalRowsOffline();
  await snapshot(admin, "mixed-simulator-stopped");
  await save();

  if (report.relay.configured !== "sim") {
    step = "remove the stopped test-owned Gazebo container before Admin Start";
    await promisify(execFile)("docker", ["rm", initialRelay.container]);
    report.relay.removedContainer = initialRelay.container;
  }
  step = "start the simulator and return to its new source without pairing again";
  const start = await simulatorOperation("start", "Start simulator");
  await expect(simulation.getByRole("status")).toHaveText("Ready");
  report.simulatorCycle.piAfterStart = await expectPiBStillOffline();
  await expectPhysicalRowsOffline();
  await select("sim");
  await button(page, "Drive").click();
  await expect(arm).toBeEnabled();
  await expect(camera).toBeVisible();
  const restarted = await state("sim");
  const newSource = sourceOf(restarted.camera.frame_id);
  expect(newSource).toBeTruthy();
  expect(newSource).not.toBe(sourceOf(original.camera.frame_id));
  expect(restarted.control.armed).toBe(false);
  expect(sdk(restarted).command_count).toBe(0);
  expect(start.startup_stop.sdk.request_id).toBe(start.startup_stop.request_id);
  expect(start.startup_stop.sdk.session).toBe(sdk(restarted).session);
  expect(sdk(restarted).session).not.toBe(report.simulatorCycle.originalSdk);
  let painted;
  await expect.poll(async () => {
    painted = await page.evaluate(() => window.lastScoutPaintedFrame);
    return sourceOf(painted);
  }).toBe(newSource);
  report.simulatorCycle.restarted = { ...robotEvidence(restarted), painted,
    sdkSession: sdk(restarted).session, sdkCommandCount: sdk(restarted).command_count };
  const restartedRelay = await gazeboRelay();
  report.relay.restarted = restartedRelay.aliases;
  report.relay.restartedContainer = restartedRelay.container;
  if (report.relay.removedContainer) expect(restartedRelay.container).not.toBe(report.relay.removedContainer);
  expect(report.relay.initial).toContain(report.relay.configured);
  expect(report.relay.restarted).toContain(report.relay.configured);
  await snapshot(page, "mixed-new-simulator-source");
} catch (error) {
  report.failure = { step, error: String(error) };
  await snapshot(page, "mixed-offline-failure").catch(() => {});
  await snapshot(admin, "mixed-offline-admin-failure").catch(() => {});
  throw error;
} finally {
  await save();
  await browser.close();
}
