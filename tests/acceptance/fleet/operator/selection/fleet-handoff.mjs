import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { writeFile } from "node:fs/promises";
import { chromium, expect, env, artifacts, operatorUrl as base, credential, button } from "../../support/browser.mjs";

const code = credential("scout", "pairing-code.txt");
const browser = await chromium.launch({ args: ["--disable-gpu"] });
const context = await browser.newContext({ viewport: { width: 1040, height: 550 } });
const page = await context.newPage();
const results = { stages: [], requestsOutsideOrigin: [] };
const save = () => writeFile(artifacts + "/results.json", JSON.stringify(results, null, 2) + "\n");
const stage = async (name, details = {}) => { results.stages.push({ name, ...details }); await save(); };
let nextSelection;
await context.route("**/api/selection", async route => {
  const upstream = await route.fetch();
  const result = { status: upstream.status(), body: await upstream.json() };
  // Preserve the host's original response for the evidence log before the
  // browser navigates away from the document that made the request.
  const capture = nextSelection;
  await route.fulfill({ response: upstream });
  capture?.(result);
});
const selectionResponse = () => new Promise(resolve => { nextSelection = resolve; });
const chooser = ui => ui.getByRole("combobox", { name: "Select robot" });
const endpoint = (id, path) => base + "/api/robots/" + id + path;
const state = async id => {
  const response = await context.request.get(endpoint(id, "/state"));
  assert.equal(response.status(), 200);
  return response.json();
};
const measured = s => ({
  camera: s.camera.frame_id, armed: s.control.armed, vx: s.control.command.vx_cm_s,
  position: s.telemetry.measured_pose?.pose, pose_fresh: s.telemetry.measured_pose?.fresh,
  sdk_commands: s.simulation?.backend_status?.latest_sdk_target?.command_count,
  control_reason: s.control.reason, simulator_fault: s.simulation?.fault,
  simulator_fault_timing: s.simulation?.control_failure_context,
});
const observations = async () => Object.fromEntries(
  await Promise.all(["alpha", "bravo", "charlie"].map(async id => [id, measured(await state(id))])),
);
const displacement = (before, after) =>
  100 * ((after.x_m - before.x_m) * Math.cos(before.yaw_rad)
    + (after.y_m - before.y_m) * Math.sin(before.yaw_rad));
const shot = (ui, name) => ui.screenshot({ path: artifacts + "/" + name + ".png" });
const digest = async response => createHash("sha256").update(await response.body()).digest("hex");
const choose = async (ui, id) => {
  const selection = selectionResponse();
  await chooser(ui).selectOption(id);
  const response = await selection;
  assert.equal(response.status, 200, JSON.stringify(response.body));
  await ui.waitForURL(base + "/robots/" + id);
  return response.body;
};
const camera = ui => ui.getByAltText("Robot camera view");
const sim = (id, ...args) => execFileSync("docker", [
  "compose", "-p", env.SCOUT_FLEET_PROJECT + "-" + id, "-f", "deployment/simulation/compose.yaml",
  "-f", env.SCOUT_FLEET_PROFILES + "/" + id + "/services.json", ...args,
], { env: { ...env, SCOUT_SIMULATOR_NAME: id }, stdio: "pipe" });
const openWire = (ui, id) => ui.evaluate(id => new Promise((resolve, reject) => {
  const socket = new WebSocket("ws://" + location.host + "/api/robots/" + id + "/live");
  window.fleetProbe = socket;
  const timer = setTimeout(() => { socket.close(); reject(new Error("No live status")); }, 2500);
  socket.onmessage = event => {
    const body = JSON.parse(event.data);
    if (body.type !== "status" || !body.camera.fresh) return;
    clearTimeout(timer);
    resolve({ challenge: body.control.challenge, frame: body.camera.frame_id });
  };
}), id);
const reissueArm = (ui, prior) => ui.evaluate(({ challenge, frame }) => new Promise((resolve, reject) => {
  const socket = window.fleetProbe;
  const timer = setTimeout(() => reject(new Error("No arm outcome")), 2500);
  socket.onmessage = event => {
    const body = JSON.parse(event.data);
    if (body.type === "error" || body.type === "armed") {
      clearTimeout(timer);
      socket.close();
      resolve(body.type === "armed" ? "UNEXPECTED_ARM" : body.code);
    }
  };
  socket.send(JSON.stringify({ type: "arm", challenge, frame_id: frame }));
}), prior);
context.on("request", request => {
  const url = new URL(request.url());
  if (/https?:/.test(url.protocol) && url.origin !== base) results.requestsOutsideOrigin.push(url.origin);
});

let step = "pair and inspect the fleet";
try {
  await page.goto(base);
  await page.getByLabel("Pairing code").fill(code);
  await button(page, "Open Field Console").click();
  await expect.poll(() => chooser(page).locator("option:not([disabled])").count()).toBe(3);
  await expect(chooser(page)).toContainText("PuppyPi Charlie · Live");
  await shot(page, "01-registry");
  await choose(page, "alpha");
  await button(page, "Drive").click();
  await expect(camera(page)).toBeVisible();
  await expect(button(page, "Arm controls")).toBeEnabled();
  const initial = await observations();
  expect(new Set(Object.values(initial).map(record => record.camera.split(":")[0])).size).toBe(3);
  expect(Object.values(initial).every(record => record.pose_fresh)).toBe(true);
  await stage("single origin and three ROS cameras", { initial });

  step = "save an Alpha capture";
  await button(page, "Camera tools").click();
  const tools = page.getByRole("dialog", { name: "Camera tools" });
  const captureResponse = page.waitForResponse(r => r.url() === endpoint("alpha", "/captures") && r.request().method() === "POST");
  await tools.getByRole("button", { name: "Capture", exact: true }).click();
  const response = await captureResponse;
  assert.equal(response.status(), 201);
  const capture = await response.json();
  const capturePath = "/recordings/" + capture.id + "/frames/0";
  const captureFile = await context.request.get(endpoint("alpha", capturePath));
  assert.ok(captureFile.ok());
  const sha256 = await digest(captureFile);
  await expect(tools).toBeHidden();
  await stage("captured Alpha", { capture, sha256 });

  step = "switch to Bravo while Alpha Forward is held";
  const spectator = await context.newPage();
  await spectator.goto(base + "/robots/alpha");
  await expect(button(spectator, "Arm controls")).toBeEnabled();
  const priorWire = await openWire(spectator, "alpha");
  await page.bringToFront();
  const before = await observations();
  await page.getByRole("slider", { name: "Joystick speed" }).fill("16");
  await button(page, "Arm controls").click();
  const forward = button(page, "Forward");
  await expect(forward).toBeEnabled();
  await forward.hover();
  await page.mouse.down();
  await expect.poll(async () => (await state("alpha")).control.command.vx_cm_s).toBeGreaterThan(0);
  await expect.poll(async () => (await state("alpha")).simulation.backend_status.latest_sdk_target.command_count)
    .toBeGreaterThan(before.alpha.sdk_commands);
  await expect.poll(async () => {
    const pose = (await state("alpha")).telemetry.measured_pose;
    return pose?.fresh ? displacement(before.alpha.position, pose.pose) : 0;
  }, { timeout: 1800, intervals: [80, 120, 160] }).toBeGreaterThan(2);
  const during = await observations();
  await stage("Alpha moving while both other robots remain observable", { before, during });
  const switchResult = await choose(page, "bravo");
  await page.mouse.up();
  await expect(camera(page)).toBeVisible();
  await expect(button(page, "Arm controls")).toBeEnabled();
  await expect(button(spectator, "Arm controls")).toBeDisabled();

  const after = await observations();
  expect(during.alpha.vx).toBeGreaterThan(0);
  expect(after.alpha.armed).toBe(false);
  expect(after.alpha.vx).toBe(0);
  expect(after.bravo.armed).toBe(false);
  expect(after.bravo.sdk_commands).toBe(before.bravo.sdk_commands);
  expect(after.charlie.sdk_commands).toBe(before.charlie.sdk_commands);
  expect(switchResult.stop.robot_id).toBe("alpha");
  expect(switchResult.stop.request_id).toBeTruthy();
  expect(switchResult.stop.acknowledged_at).toBeTruthy();
  const forwardCm = displacement(before.alpha.position, after.alpha.position);
  expect(forwardCm).toBeGreaterThan(0.5);
  await shot(page, "02-bravo-after-handoff");
  await stage("held Alpha handoff, correlated bridge zero", { before, during, after, switchResult, forwardCm });

  step = "replay the old Alpha authority on both robot routes";
  const staleSocket = await reissueArm(spectator, priorWire);
  await openWire(page, "bravo");
  const foreignFrame = await reissueArm(page, priorWire);
  expect(staleSocket).toBe("ROBOT_SELECTION_REVOKED");
  expect(foreignFrame).toBe("FRAME_UNAVAILABLE");
  expect((await state("bravo")).control.armed).toBe(false);
  await stage("old socket and cross-robot frame rejected", { staleSocket, foreignFrame });

  step = "try the wrong capture store and verify a selected camera frame";
  const foreign = await context.request.get(endpoint("bravo", capturePath));
  expect(foreign.status()).toBe(404);
  const currentImage = await context.request.get(endpoint("bravo", "/frame.jpg"));
  expect(currentImage.headers()["x-frame-id"].split(":")[0]).toBe(after.bravo.camera.split(":")[0]);
  expect((await context.request.get(base + "/api/state")).status()).toBe(404);
  await stage("isolated evidence resolution", { foreignCaptureStatus: foreign.status() });

  step = "select Charlie, return to Alpha and replay the original image";
  await choose(page, "charlie");
  await expect(camera(page)).toBeVisible();
  await choose(page, "alpha");
  await button(page, "Replay").click();
  await page.locator(".replay-list").getByRole("button", { name: /^Capture/ }).click();
  const image = page.getByAltText("Recorded source frame");
  await expect(image).toHaveAttribute("data-source-url", "/api/robots/alpha" + capturePath);
  await expect.poll(() => image.evaluate(el => el.naturalWidth)).toBeGreaterThan(0);
  expect(await digest(await context.request.get(endpoint("alpha", capturePath)))).toBe(sha256);
  expect((await state("alpha")).control.armed).toBe(false);
  expect(results.requestsOutsideOrigin).toEqual([]);
  await shot(page, "03-alpha-capture-after-return");
  await stage("Charlie and return to Alpha with identical capture");

  step = "lose Alpha while driving and check that Bravo Drive remains locked";
  await button(page, "Drive").click();
  await expect(button(page, "Arm controls")).toBeEnabled();
  await button(page, "Arm controls").click();
  await expect(forward).toBeEnabled();
  await forward.hover();
  await page.mouse.down();
  await expect.poll(async () => (await state("alpha")).control.command.vx_cm_s).toBeGreaterThan(0);
  sim("alpha", "stop", "--timeout", "2", "gazebo");
  await page.mouse.up();
  const blocked = await choose(page, "bravo");
  expect(blocked.stop.robot_id).toBe("alpha");
  expect(blocked.stop.acknowledged_at).toBe(null);
  await expect(camera(page)).toBeVisible();
  await expect(page.getByRole("alert").filter({ hasText: "Previous robot stop is unconfirmed" })).toBeVisible();
  await expect(button(page, "Arm controls")).toBeDisabled();
  await shot(page, "04-bravo-while-alpha-is-offline");
  await stage("lost Alpha locks Bravo Drive but allows video", { blocked, observed: await observations() });

  step = "restore the actual Alpha relay and retry its stop";
  sim("alpha", "up", "-d", "--wait", "--wait-timeout", "60");
  const retryResponse = selectionResponse();
  await button(page, "Retry stop check").click();
  const retry = await retryResponse;
  expect(retry.status).toBe(200);
  const retried = retry.body;
  expect(retried.stop.acknowledged_at).toBeTruthy();
  expect(retried.stop.request_id).not.toBe(blocked.stop.request_id);
  await expect(button(page, "Arm controls")).toBeEnabled();
  expect((await state("bravo")).control.armed).toBe(false);
  await shot(page, "05-bravo-after-stop-retry");
  await stage("zero acknowledged after relay recovery, explicit Arm still needed", { retried });
} catch (error) {
  results.failure = { step, message: String(error), observed: await observations().catch(() => null) };
  await shot(page, "failure").catch(() => {});
  await save();
  throw error;
} finally {
  await page.mouse.up().catch(() => {});
  for (const id of ["alpha", "bravo", "charlie"]) {
    await context.request.post(endpoint(id, "/stop"), { timeout: 1500 }).catch(() => {});
  }
  await browser.close();
}
