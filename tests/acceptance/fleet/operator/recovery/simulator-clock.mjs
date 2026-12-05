import { execFile } from "node:child_process";
import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { promisify } from "node:util";
import { adminUrl, artifacts, button, chromium, copyDriveError, credential, env, expect, operatorUrl } from "../../support/browser.mjs";
import { writeFleetReport } from "../../support/report.mjs";

const run = promisify(execFile);
const project = env.SCOUT_FLEET_PROJECT;
if (!/^acceptance-fleet-[a-z0-9]+$/.test(project)) throw new Error("Expected a disposable Fleet project");
const docker = async (...args) => (await run("docker", args, { timeout: 10000 })).stdout.trim();
const report = { stages: [] };
const save = () => writeFleetReport(join(artifacts, "simulator-clock.json"), report);
const browser = await chromium.launch({ args: ["--disable-gpu"] });
const operator = await browser.newPage({ viewport: { width: 1200, height: 720 }, permissions: ["clipboard-read", "clipboard-write"] });
const admin = await browser.newPage({ viewport: { width: 1200, height: 720 } });
const charlie = admin.getByRole("article", { name: "PuppyPi Charlie", exact: true });
const arm = button(operator, "Arm controls");
const inventory = `${adminUrl}/api/fleet/robots`;
const faultCode = "ORIGINAL_SDK_WALL_SIM_CLOCK_ENVELOPE_EXCEEDED";
const physicsProbe = await readFile(new URL("./simulator-clock-probe.py", import.meta.url), "utf8");

async function read(page, url) {
  const response = await page.request.get(url, { timeout: 5000 });
  try {
    if (!response.ok()) throw new Error(`GET ${url} returned ${response.status()}`);
    return await response.json();
  } finally {
    await response.dispose();
  }
}

const state = id => read(operator, `${operatorUrl}/api/robots/${id}/state`);

async function gazeboContainer() {
  const id = await docker("ps", "-q", "--filter", `label=com.docker.compose.project=${project}-charlie`,
    "--filter", "label=com.docker.compose.service=gazebo");
  if (!/^[0-9a-f]{12}$/.test(id)) throw new Error("Expected exactly one running Charlie Gazebo container");
  return id;
}

async function physics(rate = "") {
  return JSON.parse(await docker("exec", await gazeboContainer(), "bash", "-c",
    'source /opt/ros/noetic/setup.bash && exec python3 -c "$1" "$2"', "bash", physicsProbe, String(rate)));
}

let step = "pair and check the original Charlie and Bravo sources";
try {
  await operator.goto(operatorUrl);
  await operator.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(operator, "Open Field Console").click();
  await operator.getByRole("combobox", { name: "Select robot" }).selectOption("charlie");
  await operator.waitForURL(`${operatorUrl}/robots/charlie`);
  await button(operator, "Drive").click();
  await expect(arm).toBeEnabled();
  const original = await state("charlie");
  const bravo = await state("bravo");
  expect(original.control.armed).toBe(false);
  await admin.goto(adminUrl);
  await admin.getByLabel("Admin access code").fill(credential("scout-admin", "admin-access-code.txt"));
  await button(admin, "Open administration").click();
  await expect(charlie.getByRole("status")).toHaveText("Ready");
  const before = await physics();
  expect(before).toEqual({ step_s: 0.001, rate_hz: 1000, paused: false });

  step = "slow real Gazebo ticks and collect the latched bridge fault";
  const slow = await physics(400);
  const changedAt = new Date().toISOString();
  expect(slow).toEqual({ ...before, rate_hz: 400 });
  report.stages.push({ step, before, slow, changedAt });
  await save();
  await operator.bringToFront();
  let stopped;
  await expect.poll(async () => {
    stopped = await state("charlie");
    return stopped.simulation?.fault;
  }, { timeout: 45000 }).toBeTruthy();
  report.stages.push({ observedSimulator: stopped.simulation, frameId: stopped.camera.frame_id });
  await save();
  expect(stopped.simulation.fault).toContain(faultCode);
  await expect(arm).toBeDisabled();
  expect(stopped.control.armed).toBe(false);
  await operator.getByText("Fault timing", { exact: true }).click();
  await expect(operator.getByText(stopped.simulation.fault, { exact: true }).first()).toBeVisible();
  const copied = await copyDriveError(operator);
  let probe;
  const container = await gazeboContainer();
  await expect.poll(async () => {
    const health = JSON.parse(await docker("inspect", "--format", "{{json .State.Health}}", container));
    probe = health.Log.findLast(entry => entry.ExitCode !== 0 && entry.Output.includes(faultCode));
    return probe?.ExitCode;
  }, { timeout: 15000 }).toBe(1);
  const clock = stopped.simulation.backend_status.last_clock_fault;
  const clockLogLine = (await docker("logs", container)).split("\n").find(line =>
    line.startsWith('{"event": "sdk_clock_envelope_failed"'));
  const clockLog = clockLogLine ? JSON.parse(clockLogLine) : null;
  report.stages.push({ copied, probe, clockLog });
  await operator.screenshot({ path: join(artifacts, "simulator-clock-fault.png") });
  await save();

  step = "compare browser and Docker health timing against the original bridge";
  expect(clock).toBeTruthy();
  expect(clock.wall_elapsed_s).toBeGreaterThanOrEqual(1);
  expect(clock.sim_elapsed_s / clock.wall_elapsed_s).toBeCloseTo(clock.ratio, 9);
  expect(clock.ratio).toBeLessThan(clock.minimum_ratio);
  expect([clock.minimum_ratio, clock.maximum_ratio]).toEqual([0.75, 1.25]);
  expect(clockLog).toEqual({ event: "sdk_clock_envelope_failed", ...clock });
  expect(copied).toContain("Simulator clock too slow");
  expect(probe.Output).toContain("below minimum");
  const ratio = clock.ratio.toFixed(6);
  const simDuration = clock.sim_elapsed_s.toFixed(3);
  const wallDuration = clock.wall_elapsed_s.toFixed(3);
  for (const detail of [ratio, simDuration, wallDuration, "0.75", "1.25"]) {
    expect(copied).toContain(detail);
    expect(probe.Output).toContain(detail);
  }
  const [charlieSource, earlierFrame] = stopped.camera.frame_id.split(":");
  expect(charlieSource).toBe(original.camera.frame_id.split(":")[0]);
  const current = await state("charlie");
  expect(current.camera.frame_id.split(":")[0]).toBe(charlieSource);
  expect(Number(current.camera.frame_id.split(":")[1])).toBeGreaterThan(Number(earlierFrame));
  const currentBravo = (await state("bravo")).camera.frame_id.split(":");
  const priorBravo = bravo.camera.frame_id.split(":");
  expect(currentBravo[0]).toBe(priorBravo[0]);
  expect(Number(currentBravo[1])).toBeGreaterThan(Number(priorBravo[1]));

  step = "restart from Admin and regain Drive availability after the original SDK zero";
  await admin.bringToFront();
  await expect(charlie.getByRole("status")).toHaveText("Controller fault");
  const reply = admin.waitForResponse(response => response.url() === `${inventory}/charlie/start` && response.request().method() === "POST");
  await button(charlie, "Start simulator").click();
  const accepted = await reply;
  expect(accepted.status()).toBe(202);
  const { id } = await accepted.json();
  let operation;
  await expect.poll(async () => {
    operation = (await read(admin, inventory)).robots.find(robot => robot.id === "charlie").operation;
    return operation?.id === id ? operation.state : null;
  }, { timeout: 90000 }).toMatch(/^(succeeded|failed)$/);
  report.stages.push({ step, operation });
  expect(operation.state, operation.error).toBe("succeeded");
  expect(operation.startup_stop.sdk.request_id).toBe(operation.startup_stop.request_id);
  expect(await physics()).toEqual(before);
  await operator.bringToFront();
  await expect(arm).toBeEnabled();
  const recovered = await state("charlie");
  expect(recovered.control.armed).toBe(false);
  expect(recovered.simulation.fault).toBeNull();
  expect(recovered.camera.frame_id.split(":")[0]).not.toBe(charlieSource);
  report.stages.push({ recoveredFrame: recovered.camera.frame_id, recoveredPhysics: before });
  report.status = "PASS";
} catch (error) {
  report.status = "FAIL";
  report.failure = { step, message: String(error) };
  await operator.screenshot({ path: join(artifacts, "simulator-clock-failure.png") }).catch(() => {});
  throw error;
} finally {
  await save();
  await browser.close();
}
