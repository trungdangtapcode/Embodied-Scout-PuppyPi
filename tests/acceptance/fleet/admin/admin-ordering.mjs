import { execFileSync } from "node:child_process";
import { writeFile } from "node:fs/promises";
import { chromium, expect, adminUrl, artifacts, button, credential, env, holdResponse, operatorUrl } from "../support/browser.mjs";

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const admin = await browser.newPage({ viewport: { width: 1200, height: 720 } });
const operator = await browser.newPage({ viewport: { width: 1150, height: 720 } });
const inventoryUrl = adminUrl + "/api/fleet/robots";
const bravo = admin.getByRole("article", { name: "PuppyPi Bravo" });
const status = bravo.getByRole("status");
const start = button(bravo, "Start simulator");
const stop = button(bravo, "Stop simulator");
const result = { stages: [], findings: [], pageErrors: [] };
for (const page of [admin, operator]) page.on("pageerror", error => result.pageErrors.push(error.message));
const save = () => writeFile(artifacts + "/admin-ordering.json", JSON.stringify(result, null, 2) + "\n");
const stage = async (name, details) => { result.stages.push({ name, ...details }); await save(); };
const shot = name => admin.screenshot({ path: artifacts + "/" + name + ".png" });
const source = id => id.split(":")[0];
const hostState = async id => (await operator.request.get(operatorUrl + "/api/robots/" + id + "/state")).json();
const robot = (inventory, id) => inventory.robots.find(row => row.id === id);
const containers = id => execFileSync("docker", [
  "ps", "-q", "--filter", "label=com.docker.compose.project=" + env.SCOUT_FLEET_PROJECT + "-" + id,
], { encoding: "utf8" }).trim().split(/\s+/).filter(Boolean).sort();

async function inventory() {
  const response = await admin.request.get(inventoryUrl, { timeout: 5000 });
  expect(response.ok(), await response.text()).toBe(true);
  return response.json();
}

async function action(control, type) {
  const response = admin.waitForResponse(r => r.request().method() === "POST" &&
    r.url() === inventoryUrl + "/bravo/" + type);
  await control.click();
  const reply = await response;
  expect(reply.status(), await reply.text()).toBe(202);
  return reply.json();
}

async function startTrace() {
  await admin.evaluate(() => {
    window.stopFleetTrace?.();
    window.fleetTrace = [];
    const fleet = document.querySelector(".fleet-admin");
    const bravo = fleet.querySelector('[aria-label="PuppyPi Bravo"]');
    const alpha = fleet.querySelector('[aria-label="PuppyPi Alpha"]');
    const capture = () => {
      const [start, stop] = bravo.querySelectorAll(".fleet-admin-actions button");
      const [, alphaStop] = alpha.querySelectorAll(".fleet-admin-actions button");
      const state = {
        text: bravo.querySelector('[role="status"]').textContent,
        startDisabled: start.disabled,
        stopDisabled: stop.disabled,
        peerStopDisabled: alphaStop.disabled,
      };
      if (JSON.stringify(state) !== JSON.stringify(window.fleetTrace.at(-1))) window.fleetTrace.push(state);
    };
    const observer = new MutationObserver(capture);
    observer.observe(fleet, { childList: true, characterData: true, attributes: true,
      attributeFilter: ["disabled"], subtree: true });
    window.stopFleetTrace = () => observer.disconnect();
    capture();
  });
}

async function readTrace() {
  return admin.evaluate(() => new Promise(resolve => {
    requestAnimationFrame(() => requestAnimationFrame(() => resolve(window.fleetTrace)));
  }));
}

let held;
let step = "pair Admin and the operator with Bravo disarmed";
try {
  await operator.goto(operatorUrl);
  await operator.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(operator, "Open Field Console").click();
  await operator.getByRole("combobox", { name: "Select robot" }).selectOption("bravo");
  await operator.waitForURL(operatorUrl + "/robots/bravo");
  await button(operator, "Drive").click();
  await expect(button(operator, "Arm controls")).toBeEnabled();
  await admin.goto(adminUrl);
  await admin.getByLabel("Admin access code").fill(credential("scout-admin", "admin-access-code.txt"));
  await button(admin, "Open administration").click();
  await expect(status).toHaveText("Ready");
  const initial = await inventory();
  const peers = ["alpha", "charlie"].map(id => ({ id, frame: robot(initial, id).frame_id, containers: containers(id) }));
  const initialBravo = robot(initial, "bravo").frame_id;

  step = "release a pre-Start inventory after the actual supervisor accepted Start";
  const firstStop = await action(stop, "stop");
  await expect(status).toHaveText("Stopped", { timeout: 25000 });
  const stopped = robot(await inventory(), "bravo").operation;
  expect(stopped.id).toBe(firstStop.id);
  expect(stopped.stop.acknowledged_at).toBeTruthy();
  await expect(button(operator, "Arm controls")).toBeDisabled();
  held = await holdResponse(admin, inventoryUrl);
  const old = await held.received();
  expect(old.status).toBe(200);
  expect(robot(old.body, "bravo").operation.id).toBe(firstStop.id);
  expect(old.body.busy).toBe(false);
  const starting = await action(start, "start");
  await expect(status).toHaveText("Starting");
  const beforeRelease = robot(await inventory(), "bravo").operation;
  expect(beforeRelease.id).toBe(starting.id);
  expect(beforeRelease.state).toBe("running");
  await startTrace();
  held.release();
  const inventoryDelivery = await held.finished;
  const inventoryTrace = await readTrace();
  expect(robot(await inventory(), "bravo").operation.state).toBe("running");
  const rewind = inventoryTrace.find(row =>
    row.text !== "Starting" || !row.startDisabled || !row.stopDisabled || !row.peerStopDisabled);
  if (rewind) result.findings.push({ step, rewind });
  await shot("admin-after-old-inventory");
  await stage(step, { stopped, starting, inventoryDelivery, inventoryTrace });

  step = "observe Bravo's new camera and advancing peers";
  await expect(status).toHaveText("Ready", { timeout: 75000 });
  await expect(button(operator, "Arm controls")).toBeEnabled();
  const ready = await inventory();
  const bravoReady = robot(ready, "bravo");
  expect(bravoReady.operation.id).toBe(starting.id);
  expect(bravoReady.operation.state).toBe("succeeded");
  expect(source(bravoReady.frame_id)).not.toBe(source(initialBravo));
  expect((await hostState("bravo")).control.armed).toBe(false);
  for (const peer of peers) {
    const frame = robot(ready, peer.id).frame_id;
    expect(source(frame)).toBe(source(peer.frame));
    expect(frame).not.toBe(peer.frame);
    expect(peer.containers).toHaveLength(2);
    expect(containers(peer.id)).toEqual(peer.containers);
  }
  await stage(step, { bravoReady, peers });

  step = "release a genuine queued acknowledgement after the same Stop has completed";
  held = await holdResponse(admin, inventoryUrl + "/bravo/stop");
  await stop.click();
  const acknowledgement = await held.received();
  expect(acknowledgement.status).toBe(202);
  expect(acknowledgement.body.state).toBe("running");
  await expect(status).toHaveText("Stopped", { timeout: 25000 });
  const completed = robot(await inventory(), "bravo").operation;
  expect(completed.id).toBe(acknowledgement.body.id);
  expect(completed.state).toBe("succeeded");
  await startTrace();
  held.release();
  const acknowledgementDelivery = await held.finished;
  await expect(start).toBeEnabled();
  const acknowledgementTrace = await readTrace();
  const regressed = acknowledgementTrace.find(row => row.text !== "Stopped" || !row.stopDisabled);
  if (regressed) result.findings.push({ step, regressed });
  await shot("admin-after-delayed-acknowledgement");
  await stage(step, { completed, acknowledgementDelivery, acknowledgementTrace });

  step = "reload Admin while the real Start is awaiting delivery";
  const startUrl = inventoryUrl + "/bravo/start";
  let requests = 0;
  admin.on("request", request => {
    if (request.url() === startUrl && request.method() === "POST") requests++;
  });
  held = await holdResponse(admin, startUrl);
  await start.click();
  const accepted = await held.received();
  expect(accepted.status).toBe(202);
  const running = robot(await inventory(), "bravo").operation;
  expect(running.id).toBe(accepted.body.id);
  expect(running.state).toBe("running");
  await admin.reload({ waitUntil: "domcontentloaded" });
  held.release();
  await expect(status).toHaveText("Ready", { timeout: 75000 });
  const restarted = robot(await inventory(), "bravo");
  expect(restarted.operation.id).toBe(running.id);
  expect(restarted.operation.state).toBe("succeeded");
  expect(source(restarted.frame_id)).not.toBe(source(bravoReady.frame_id));
  expect(requests).toBe(1);
  expect((await hostState("bravo")).control.armed).toBe(false);
  await shot("admin-reloaded-during-start");
  await stage(step, { operationId: running.id, terminal: restarted.operation, requests, camera: restarted.frame_id });

  expect(result.findings).toEqual([]);
  expect(result.pageErrors).toEqual([]);
} catch (error) {
  result.failure = { step, message: String(error) };
  await shot("admin-ordering-failure").catch(() => {});
  throw error;
} finally {
  held?.release();
  await save();
  await browser.close();
}
