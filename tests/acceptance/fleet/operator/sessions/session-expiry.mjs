import { spawnSync } from "node:child_process";
import { writeFile } from "node:fs/promises";
import { setTimeout as pause } from "node:timers/promises";
import { chromium, expect, request, adminUrl, artifacts, button, credential, env, operatorUrl } from "../../support/browser.mjs";

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const operator = await browser.newContext({ viewport: { width: 1200, height: 720 } });
const admin = await browser.newContext({ viewport: { width: 1200, height: 720 } });
const drive = await operator.newPage();
const landing = await operator.newPage();
const office = await admin.newPage();
const code = credential("scout", "pairing-code.txt");
const sessionUrl = operatorUrl + "/api/session";
const select = page => page.getByRole("combobox", { name: "Select robot" });
const motion = status => status.telemetry.measured_pose?.fresh && status.telemetry.measured_pose.pose;
const sdk = status => status.simulation.backend_status.latest_sdk_target;
const source = status => status.camera.frame_id.split(":")[0];
const travel = (a, b) => 100 * Math.hypot(a.x_m - b.x_m, a.y_m - b.y_m);
const arm = page => button(page, "Arm controls");
const input = page => page.getByLabel("Pairing code");
const message = "This device is no longer paired. Enter the host pairing code again.";
const timeline = { stages: [] };
const save = () => writeFile(artifacts + "/session-expiry-results.json", JSON.stringify(timeline, null, 2) + "\n");
async function record(name, details) {
  timeline.stages.push({ name, ...details });
  await save();
}
async function state(client, robot = "alpha") {
  const reply = await client.get(operatorUrl + "/api/robots/" + robot + "/state");
  expect(reply.status()).toBe(200);
  const result = await reply.json();
  await reply.dispose();
  return result;
}
async function alphaAdminStatus() {
  const reply = await admin.request.get(adminUrl + "/api/fleet/robots", { timeout: 2000 });
  try {
    if (!reply.ok()) return { status: reply.status() };
    const { robots } = await reply.json();
    const alpha = robots.find(robot => robot.id === "alpha");
    return alpha && { connected: alpha.connected, controller_ready: alpha.drive_ready,
      armed: alpha.armed, fault: alpha.fault, frame_id: alpha.frame_id };
  } finally {
    await reply.dispose();
  }
}
async function pair(page) {
  await input(page).fill(code);
  const reply = page.waitForResponse(r => r.url() === sessionUrl && r.request().method() === "POST");
  const submitted = performance.now();
  await input(page).press("Enter");
  const actual = await reply;
  expect(actual.status()).toBe(200);
  const cookie = await actual.headerValue("set-cookie");
  const ttl = Number(/max-age=(\d+)/i.exec(cookie)?.[1]);
  expect(ttl).toBe(24);
  return { submitted, ttl, expiry: performance.now() + ttl * 1000 };
}
async function selectAlpha(page) {
  await select(page).selectOption("alpha");
  await page.waitForURL(operatorUrl + "/robots/alpha");
  await button(page, "Drive").click();
  await expect(arm(page)).toBeEnabled();
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
}
const waitUntil = time => pause(Math.max(0, time - performance.now()));
function expiredSelectionsFromHost() {
  const project = env.SCOUT_FLEET_PROJECT;
  if (!/^acceptance-fleet-[a-z0-9]+$/.test(project ?? "")) throw Error("Expected a disposable Fleet project.");
  const result = spawnSync("docker", ["logs", "--tail", "100", `${project}-scout-1`], { encoding: "utf8", timeout: 5000 });
  if (result.status !== 0) throw Error("Could not read the disposable Scout container log.");
  return [...(result.stdout + result.stderr).matchAll(/Fleet selection expiry removed (\d+) inactive records/g)]
    .map(match => Number(match[1]));
}
let oldRequests;
let observer;
let step = "pair through the real operator and Admin builds";

try {
  await office.goto(adminUrl);
  await office.getByLabel("Admin access code").fill(credential("scout-admin", "admin-access-code.txt"));
  await button(office, "Open administration").click();
  await expect(office.getByRole("article", { name: "PuppyPi Alpha" }).getByRole("status")).toHaveText("Ready");
  await drive.goto(operatorUrl);
  const first = await pair(drive);
  let firstWire;
  let closedAt;
  drive.on("websocket", wire => {
    if (firstWire || !wire.url().endsWith("/api/robots/alpha/live")) return;
    firstWire = wire;
    wire.on("close", () => { closedAt = performance.now(); });
  });
  await selectAlpha(drive);
  await landing.goto(operatorUrl);
  await expect(select(landing)).toBeEnabled();
  const original = Object.fromEntries(await Promise.all(["alpha", "bravo", "charlie"].map(async id =>
    [id, await state(operator.request, id)],
  )));
  const oldCookie = (await operator.cookies(operatorUrl)).find(c => c.name === "puppypi_session");
  expect(oldCookie?.value).toBeTruthy();
  oldRequests = await request.newContext({ extraHTTPHeaders: { Cookie: oldCookie.name + "=" + oldCookie.value } });
  step = "observe real motion through the original session at expiry";
  await drive.bringToFront();
  await drive.getByRole("slider", { name: "Joystick speed" }).fill("16");
  await waitUntil(first.expiry - 1600);
  observer = await request.newContext();
  const observerPair = await observer.post(sessionUrl, { data: { token: code } });
  expect(observerPair.status()).toBe(200);
  await observerPair.dispose();
  const observerSelection = await observer.post(operatorUrl + "/api/selection", {
    data: { robot_id: "bravo", generation: 0 },
  });
  expect(observerSelection.status()).toBe(200);
  expect((await observerSelection.json()).selected).toBe("bravo");
  await observerSelection.dispose();
  await waitUntil(first.expiry - 1150);
  await arm(drive).click();
  const forward = button(drive, "Forward");
  await expect(forward).toBeEnabled();
  await forward.hover();
  await drive.mouse.down();
  let beforeExpiry;
  await expect.poll(async () => {
    beforeExpiry = await state(observer);
    return Boolean(beforeExpiry.control.armed && motion(beforeExpiry) &&
      beforeExpiry.control.command.vx_cm_s > 0 &&
      sdk(beforeExpiry).command_count > sdk(original.alpha).command_count &&
      travel(motion(original.alpha), motion(beforeExpiry)) > 1);
  }, { timeout: 1000, intervals: [35, 50, 75] }).toBe(true);
  await record("Held Forward before the original lease ended", {
    ttl_s: first.ttl, camera: beforeExpiry.camera.frame_id, pose: motion(beforeExpiry),
    signed_in_eta_ms: first.expiry - performance.now(), sdk_command_count: sdk(beforeExpiry).command_count,
  });
  let expiredAt;
  await expect.poll(async () => {
    const reply = await oldRequests.get(sessionUrl);
    const status = reply.status();
    await reply.dispose();
    if (status === 401) expiredAt = performance.now();
    return status;
  }, { timeout: 3800, intervals: [60, 75, 100] }).toBe(401);
  let stopped;
  await expect.poll(async () => {
    stopped = await state(observer);
    return Boolean(!stopped.control.armed && stopped.control.stop_acknowledged &&
      stopped.control.last_ack_at !== beforeExpiry.control.last_ack_at && stopped.control.command.vx_cm_s === 0);
  }, { intervals: [35, 50, 80], timeout: 1800 }).toBe(true);
  const originalCamera = await oldRequests.get(operatorUrl + "/api/robots/alpha/frame.jpg");
  expect(originalCamera.status()).toBe(401);
  const adminSession = await admin.request.get(adminUrl + "/api/session");
  expect(adminSession.status()).toBe(200);
  await expect.poll(() => Boolean(closedAt), { timeout: 1300 }).toBe(true);
  await record("Expired cookie denied while Admin and observer stayed paired", {
    expired_ms_after_submit: expiredAt - first.submitted, camera_status: originalCamera.status(),
    admin_status: adminSession.status(), reason: stopped.control.reason, zero_ack: stopped.control.last_ack_at,
    socket_closed_ms_after_submit: closedAt - first.submitted,
  });

  step = "inspect the expired UI on both Drive and the Fleet picker";
  await expect(input(drive)).toBeVisible();
  await expect(drive.getByRole("alert")).toContainText(message);
  await expect(drive.getByAltText("Robot camera view")).toHaveCount(0);
  await expect(arm(drive)).toHaveCount(0);
  // Allow the normal picker poll and preserve the observed divergent screen.
  await expect.poll(async () => await input(landing).isVisible() || await landing.getByRole("alert").count() > 0,
    { timeout: 3500, intervals: [120, 220, 360] }).toBe(true);
  const pickerForm = await input(landing).isVisible();
  const pickerAlert = await landing.getByRole("alert").allTextContents();
  const oldSelectorVisible = await select(landing).isVisible();
  await landing.screenshot({ path: artifacts + "/expired-picker.png" });
  await drive.screenshot({ path: artifacts + "/expired-drive.png" });
  await record("What both browser tabs showed after natural expiry", {
    drive_form: true, picker_form: pickerForm, picker_alert: pickerAlert,
    picker_selector_still_visible: oldSelectorVisible,
  });

  step = "pair again and explicitly select and arm";
  const recovery = pickerForm ? landing : drive;
  await recovery.bringToFront();
  await pair(recovery);
  const pruned = expiredSelectionsFromHost();
  const retained = await observer.get(operatorUrl + "/api/robots");
  expect(retained.status()).toBe(200);
  const survivingSelection = await retained.json();
  await record("Pairing reclaimed expired Fleet state", {
    removed_records: pruned, observer_robot: survivingSelection.selected,
    observer_selection_generation: survivingSelection.generation,
  });
  expect(pruned).toEqual([1]);
  expect(survivingSelection.selected).toBe("bravo");
  expect(survivingSelection.generation).toBe(1);
  await retained.dispose();
  await recovery.waitForURL(operatorUrl + "/robots");
  await expect(select(recovery)).toHaveValue("");
  await selectAlpha(recovery);
  const afterPair = await state(observer);
  expect(afterPair.control.armed).toBe(false);
  expect(source(afterPair)).toBe(source(original.alpha));
  await arm(recovery).click();
  const recoveredForward = button(recovery, "Forward");
  await expect(recoveredForward).toBeEnabled();
  await recoveredForward.hover();
  await recovery.mouse.down();
  await expect.poll(async () => {
    const current = await state(observer);
    return Boolean(current.control.armed && current.control.command.vx_cm_s > 0 && motion(current) &&
      travel(motion(afterPair), motion(current)) > 1);
  }, { timeout: 1800, intervals: [45, 75, 100] }).toBe(true);
  await recovery.mouse.up();
  await button(recovery, "STOP").click();
  await expect.poll(async () => {
    const current = await state(observer);
    return !current.control.armed && current.control.stop_acknowledged;
  }).toBe(true);
  for (const id of ["bravo", "charlie"]) {
    const peer = await state(observer, id);
    expect(source(peer)).toBe(source(original[id]));
    expect(peer.camera.frame_id).not.toBe(original[id].camera.frame_id);
    expect(sdk(peer).command_count).toBe(sdk(original[id]).command_count);
  }
  const stillExpired = await oldRequests.get(sessionUrl);
  expect(stillExpired.status()).toBe(401);
  await record("New pairing selected Alpha, moved explicitly and stopped", {
    frame: afterPair.camera.frame_id, screen: pickerForm ? "fleet-picker" : "drive",
    old_session_after_repair: stillExpired.status(), expired_selection_records_removed: pruned[0],
    observer_selected_after_cleanup: survivingSelection.selected,
  });
  step = "qualify the idle picker recovery";
  expect(pickerForm).toBe(true);
  expect(pickerAlert.join("\n")).toContain(message);
  expect(oldSelectorVisible).toBe(false);
} catch (error) {
  timeline.failure = { step, message: String(error) };
  timeline.failure.admin = await alphaAdminStatus().catch(fault => ({ read_error: String(fault) }));
  await save();
  throw error;
} finally {
  await Promise.all([drive, landing].map(page => page.mouse.up().catch(() => {})));
  await Promise.all([oldRequests?.dispose(), observer?.dispose(), browser.close()]);
}
