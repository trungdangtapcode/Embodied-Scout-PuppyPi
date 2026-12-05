import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { join } from "node:path";
import { adminUrl, artifacts, button, chromium, credential, env, expect, operatorUrl } from "../support/browser.mjs";
import { writeFleetReport } from "../support/report.mjs";

const project = env.SCOUT_FLEET_PROJECT;
assert(/^acceptance-fleet-[a-z0-9]+$/.test(project));
const docker = (...args) => execFileSync("docker", args, { encoding: "utf8", timeout: 10000 }).trim();
const states = robot => {
  const ids = docker("ps", "-aq", "--filter", `label=com.docker.compose.project=${project}-${robot}`);
  assert(ids);
  return JSON.parse(docker("inspect", ...ids.split("\n"))).map(item => ({
    id: item.Id, service: item.Config.Labels["com.docker.compose.service"],
    status: item.State.Status, running: item.State.Running, paused: item.State.Paused,
    pid: item.State.Pid, cpus: item.HostConfig.NanoCpus
      ? item.HostConfig.NanoCpus / 1e9 : item.HostConfig.CpuQuota / item.HostConfig.CpuPeriod,
    memoryBytes: item.HostConfig.Memory,
  })).sort((left, right) => left.service.localeCompare(right.service));
};
const browser = await chromium.launch({ args: ["--disable-gpu"] });
const admin = await browser.newPage({ viewport: { width: 1200, height: 720 } });
const scout = await browser.newPage({ viewport: { width: 1200, height: 720 } });
const inventoryUrl = adminUrl + "/api/fleet/robots";
const row = name => admin.getByRole("article", { name: "PuppyPi " + name, exact: true });
const state = async id => (await scout.request.get(`${operatorUrl}/api/robots/${id}/state`)).json();
const frame = async id => (await state(id)).camera.frame_id;
const report = { stages: [], findings: [] };
const save = () => writeFleetReport(join(artifacts, "paused-simulator.json"), report);
const shot = name => admin.screenshot({ path: join(artifacts, name + ".png") });
const check = (condition, finding) => { if (!condition) report.findings.push(finding); };

async function action(id, name, verb) {
  const endpoint = `${inventoryUrl}/${id}/${verb}`;
  const reply = admin.waitForResponse(response => response.url() === endpoint && response.request().method() === "POST");
  await button(row(name), verb === "start" ? "Start simulator" : "Stop simulator").click();
  const response = await reply;
  expect(response.status(), await response.text()).toBe(202);
  const admitted = await response.json();
  let terminal;
  await expect.poll(async () => {
    const inventory = await (await admin.request.get(inventoryUrl)).json();
    terminal = inventory.robots.find(robot => robot.id === id).operation;
    return terminal?.id === admitted.id ? terminal.state : null;
  }, { timeout: 80000 }).toMatch(/^(failed|succeeded)$/);
  return terminal;
}

function verifyStop(receipt) {
  expect(receipt.state).toBe("succeeded");
  expect(receipt.stop.acknowledged_at).toBeTruthy();
  expect(receipt.stop.sdk.request_id).toBe(receipt.stop.request_id);
}

let ownedAlpha = [];
let step = "pair and stop Bravo normally";
try {
  await scout.goto(operatorUrl);
  await scout.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(scout, "Open Field Console").click();
  await scout.getByRole("combobox", { name: "Select robot" }).selectOption("alpha");
  await scout.waitForURL(operatorUrl + "/robots/alpha");
  await button(scout, "Drive").click();
  await expect(button(scout, "Arm controls")).toBeEnabled();
  expect((await state("alpha")).control.armed).toBe(false);
  await admin.goto(adminUrl);
  await admin.getByLabel("Admin access code").fill(credential("scout-admin", "admin-access-code.txt"));
  await button(admin, "Open administration").click();
  await expect(row("Bravo").getByRole("status")).toHaveText("Ready");
  const oldBravoFrame = await frame("bravo");
  const stopped = await action("bravo", "Bravo", "stop");
  verifyStop(stopped);
  expect(states("bravo").every(container => container.status === "exited")).toBe(true);
  report.stages.push({ step, stopped, bravo: states("bravo"), oldBravoFrame });
  await save();

  step = "hold Alpha paused and try to start Bravo";
  const before = states("alpha");
  expect(before.map(container => container.service)).toEqual(["gazebo", "sdk"]);
  ownedAlpha = before.map(container => container.id);
  docker("pause", ...ownedAlpha);
  const paused = states("alpha");
  expect(paused.every(container => container.running && container.paused && container.pid > 0)).toBe(true);
  const charlieBefore = await frame("charlie");
  await expect(button(scout, "Arm controls")).toBeDisabled();
  const overBudget = await action("bravo", "Bravo", "start");
  const bravoDuringPause = states("bravo");
  check(overBudget.state === "failed" && overBudget.reservation?.cpus === 30 &&
    overBudget.error?.includes("exceeds 20 CPU"), "Paused Alpha disappeared from the budget reservation.");
  check(bravoDuringPause.every(container => container.status === "exited"), "Bravo started above the configured budget.");
  report.stages.push({ step, before, paused, terminal: overBudget, bravo: bravoDuringPause });
  if (overBudget.error) await expect(row("Bravo").getByRole("alert")).toContainText(overBudget.error);
  await shot("paused-simulator-budget");
  await save();

  step = "Stop Alpha while both of its services remain paused";
  const unconfirmed = await action("alpha", "Alpha", "stop");
  const alphaAfterStop = states("alpha");
  check(unconfirmed.state === "failed" && /paused/i.test(unconfirmed.error ?? "") && !unconfirmed.stop?.acknowledged_at,
    "Admin did not report the paused Stop as unconfirmed.");
  expect(alphaAfterStop).toEqual(paused);
  await expect(button(scout, "Arm controls")).toBeDisabled();
  const charlieAfter = await frame("charlie");
  const [priorSource, priorSequence] = charlieBefore.split(":");
  const [currentSource, currentSequence] = charlieAfter.split(":");
  expect(currentSource).toBe(priorSource);
  expect(Number(currentSequence)).toBeGreaterThan(Number(priorSequence));
  report.stages.push({ step, terminal: unconfirmed, alpha: alphaAfterStop, charlieBefore, charlieAfter });
  if (unconfirmed.error) {
    await expect(row("Alpha").getByRole("status")).toHaveText("Maintenance hold");
    await expect(row("Alpha").getByRole("alert")).toContainText(unconfirmed.error);
  }
  await shot("paused-simulator-stop");
  await save();
  expect(report.findings).toEqual([]);
  const blockedStart = await action("alpha", "Alpha", "start");
  expect(blockedStart.state).toBe("failed");
  expect(blockedStart.error).toContain("paused");
  expect(blockedStart.reservation.cpus).toBe(20);
  expect(states("alpha")).toEqual(paused);
  await expect(button(scout, "Arm controls")).toBeDisabled();
  report.stages.push({ step: "Start leaves a paused target under maintenance", terminal: blockedStart });
  await save();

  step = "release Charlie's reservation and start Bravo";
  const stoppedCharlie = await action("charlie", "Charlie", "stop");
  verifyStop(stoppedCharlie);
  expect(states("charlie").every(container => container.status === "exited")).toBe(true);
  const startedBravo = await action("bravo", "Bravo", "start");
  expect(startedBravo.state).toBe("succeeded");
  expect(startedBravo.reservation).toEqual({ cpus: 20, memory_mib: 9728 });
  expect(startedBravo.startup_stop.sdk.request_id).toBe(startedBravo.startup_stop.request_id);
  expect(startedBravo.frame_id.split(":")[0]).not.toBe(oldBravoFrame.split(":")[0]);
  expect((await state("bravo")).control.armed).toBe(false);
  expect(states("alpha")).toEqual(paused);
  await expect(row("Bravo").getByRole("status")).toHaveText("Ready");
  report.stages.push({ step, stoppedCharlie, startedBravo, alpha: states("alpha"), bravo: states("bravo") });
  await shot("paused-simulator-capacity-released");
  report.status = "PASS";
} catch (error) {
  report.status = "FAIL";
  report.failure = { step, message: String(error) };
  await shot("paused-simulator-failure").catch(() => {});
  throw error;
} finally {
  const paused = ownedAlpha.length ? states("alpha").filter(container => ownedAlpha.includes(container.id) && container.paused) : [];
  if (paused.length) docker("unpause", ...paused.map(container => container.id));
  await save();
  await browser.close();
}
