import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdir, readFile, rename, rmdir } from "node:fs/promises";
import { join } from "node:path";
import { adminUrl, artifacts, button, chromium, credential, env, expect, operatorUrl } from "../support/browser.mjs";
import { composeChild } from "../support/compose-child.mjs";
import { writeFleetReport } from "../support/report.mjs";

const project = env.SCOUT_FLEET_PROJECT;
const supervisorPid = Number(env.SCOUT_TEST_SUPERVISOR_PID);
assert(/^acceptance-fleet-[a-z0-9]+$/.test(project));
assert(Number.isSafeInteger(supervisorPid) && supervisorPid > 1);
const supervisorArgs = (await readFile(`/proc/${supervisorPid}/cmdline`, "utf8")).split("\0");
assert(supervisorArgs.includes(project) && supervisorArgs.includes("deployment.simulation.supervisor"));
const journal = join(artifacts, "management", "simulator-operations.json");
const savedJournal = journal + ".original";
const browser = await chromium.launch({ args: ["--disable-gpu"] });
const admin = await browser.newPage();
const operator = await browser.newPage();
const bravo = admin.getByRole("article", { name: "PuppyPi Bravo" });
const status = bravo.getByRole("status");
const start = button(bravo, "Start simulator");
const stop = button(bravo, "Stop simulator");
const arm = button(operator, "Arm controls");
const inventoryUrl = adminUrl + "/api/fleet/robots";
const state = async id => (await operator.request.get(`${operatorUrl}/api/robots/${id}/state`)).json();
const inventory = async () => (await admin.request.get(inventoryUrl)).json();
const report = { stages: [] };
const save = () => writeFleetReport(join(artifacts, "admin-journal-failure.json"), report);

async function action(control, name) {
  const reply = admin.waitForResponse(response => response.url() === `${inventoryUrl}/bravo/${name}`);
  await control.click();
  const completed = await reply;
  expect(completed.status(), await completed.text()).toBe(202);
  return completed.json();
}

let paused;
let moved = false;
let blocked = false;
let step = "pair both consoles";
async function restoreJournal() {
  if (blocked) await rmdir(journal);
  blocked = false;
  if (moved) await rename(savedJournal, journal);
  moved = false;
}

try {
  await operator.goto(operatorUrl);
  await operator.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(operator, "Open Field Console").click();
  await operator.getByRole("combobox", { name: "Select robot" }).selectOption("bravo");
  await operator.waitForURL(operatorUrl + "/robots/bravo");
  await button(operator, "Drive").click();
  await expect(arm).toBeEnabled();
  const priorFrame = (await state("bravo")).camera.frame_id;
  const peerFrames = {};
  for (const id of ["alpha", "charlie"]) peerFrames[id] = (await state(id)).camera.frame_id;
  await admin.goto(adminUrl);
  await admin.getByLabel("Admin access code").fill(credential("scout-admin", "admin-access-code.txt"));
  await button(admin, "Open administration").click();
  await expect(status).toHaveText("Ready");

  step = "make the journal unwritable after Bravo confirmed zero";
  const accepted = await action(stop, "stop");
  await expect.poll(async () => {
    paused = await composeChild(supervisorPid, project + "-bravo", "stop");
    if (paused) process.kill(paused, "SIGSTOP");
    return paused;
  }, { intervals: [15, 30, 50] }).toBeGreaterThan(0);
  const persisted = JSON.parse(await readFile(journal, "utf8")).bravo;
  expect(persisted).toMatchObject({ id: accepted.id, state: "running" });
  expect(persisted.stop.acknowledged_at).toBeTruthy();
  expect(persisted.stop.sdk.request_id).toBe(persisted.stop.request_id);
  await rename(journal, savedJournal);
  moved = true;
  await mkdir(journal);
  blocked = true;
  process.kill(paused, "SIGCONT");
  paused = undefined;

  step = "inspect Admin and Scout while the journal is unwritable";
  const runningBravo = () => execFileSync("docker", ["ps", "-q", "--filter",
    `label=com.docker.compose.project=${project}-bravo`], { encoding: "utf8" }).trim();
  await expect.poll(runningBravo, { timeout: 20000 }).toBe("");
  await expect.poll(async () => (await inventory()).lifecycle_available).toBe(false);
  const unavailable = await inventory();
  expect(unavailable.robots.find(robot => robot.id === "bravo")).toMatchObject({ armed: false, maintenance: true });
  const refused = await admin.request.post(`${inventoryUrl}/bravo/start`);
  const refusedBody = await refused.text();
  const livePeers = {};
  for (const id of Object.keys(peerFrames)) {
    await expect.poll(async () => (await state(id)).camera.frame_id).not.toBe(peerFrames[id]);
    livePeers[id] = (await state(id)).camera.frame_id;
    const [session, frame] = livePeers[id].split(":");
    const [priorSession, priorFrameNumber] = peerFrames[id].split(":");
    expect(session).toBe(priorSession);
    expect(Number(frame)).toBeGreaterThan(Number(priorFrameNumber));
  }
  await expect(arm).toBeDisabled();
  await expect(start).toBeDisabled();
  await expect(stop).toBeDisabled();
  report.stages.push({ step, persisted, unavailable, refusedStatus: refused.status(), refusedBody, peerFrames, livePeers });
  await save();
  expect(refused.status()).toBe(503);
  expect(refusedBody).toContain("Simulator operation journal cannot be written");
  await expect(admin.getByRole("alert").filter({ hasText: "Simulator operation journal cannot be written" })).toBeVisible();
  await admin.screenshot({ path: join(artifacts, "admin-journal-unavailable.png") });

  step = "restore storage and start explicitly";
  await restoreJournal();
  await expect(status).toHaveText("Maintenance hold");
  const interrupted = (await inventory()).robots.find(robot => robot.id === "bravo").operation;
  expect(interrupted).toMatchObject({ id: accepted.id, state: "failed", stop: persisted.stop });
  await expect(arm).toBeDisabled();
  const retry = await action(start, "start");
  await expect(status).toHaveText("Ready", { timeout: 75000 });
  const recovered = (await inventory()).robots.find(robot => robot.id === "bravo").operation;
  expect(recovered).toMatchObject({ id: retry.id, state: "succeeded" });
  expect(recovered.startup_stop.sdk.request_id).toBe(recovered.startup_stop.request_id);
  expect(recovered.startup_stop.sdk.session).not.toBe(persisted.stop.sdk.session);
  const final = await state("bravo");
  expect(final.camera.frame_id.split(":")[0]).not.toBe(priorFrame.split(":")[0]);
  expect(final.control.armed).toBe(false);
  await expect(arm).toBeEnabled();
  await admin.screenshot({ path: join(artifacts, "admin-journal-recovered.png") });
  report.stages.push({ step, interrupted, recovered, priorFrame, frame: final.camera.frame_id });
  report.status = "PASS";
} catch (error) {
  report.status = "FAIL";
  report.failure = { step, message: String(error) };
  await admin.screenshot({ path: join(artifacts, "admin-journal-failure.png") }).catch(() => {});
  throw error;
} finally {
  if (paused) process.kill(paused, "SIGCONT");
  await restoreJournal();
  await save();
  await browser.close();
}
