import { artifacts, button, chromium, credential, expect, operatorUrl } from "../../support/browser.mjs";
import { forwardTravelCm } from "../../support/measured-motion.mjs";
import { writeFleetReport } from "../../support/report.mjs";

const browser = await chromium.launch({
  args: ["--disable-gpu"], ignoreDefaultArgs: ["--disable-back-forward-cache"],
});
const viewport = { width: 1200, height: 720 };
const operator = await browser.newContext({ viewport });
const observer = await browser.newContext({ viewport });
const drive = await operator.newPage();
const settings = await operator.newPage();
const monitor = await observer.newPage();
const code = credential("scout", "pairing-code.txt");
const sessionPath = "/api/session";
const robotPath = id => `/robots/${id}`;
const pairInput = page => page.getByLabel("Pairing code");
const picker = page => page.getByRole("combobox", { name: "Select robot" });
const arm = page => button(page, "Arm controls");
const camera = page => page.getByAltText("Robot camera view");
const sdk = state => state.simulation.backend_status.latest_sdk_target;
const stream = frameId => frameId.split(":")[0];
const report = { stages: [], beforeArm: [], browser: browser.version() };
const save = () => writeFleetReport(artifacts + "/sign-out.json", report);
let step;

await drive.addInitScript(() => {
  const events = [];
  window.scoutPageEvents = events;
  for (const type of ["blur", "focus", "pagehide", "pageshow", "visibilitychange"]) {
    addEventListener(type, event => {
      if (events.length === 30) events.shift();
      events.push({ type, at: Date.now(), persisted: event.persisted, visibility: document.visibilityState,
        paintedCamera: Boolean(document.querySelector('img[alt="Robot camera view"]')) });
    });
  }
});

async function read(page, path) {
  const response = await page.request.get(operatorUrl + path, { timeout: 3500 });
  try {
    return { status: response.status(), body: await response.json() };
  } finally {
    await response.dispose();
  }
}

async function state(id = "alpha") {
  const response = await read(monitor, "/api" + robotPath(id) + "/state");
  expect(response.status).toBe(200);
  return response.body;
}

function driveDiagnostics(snapshot) {
  const { camera, control, simulation } = snapshot;
  return {
    sampledAt: new Date().toISOString(),
    frameId: camera.frame_id,
    cameraFresh: camera.fresh,
    cameraAgeSeconds: camera.age_s,
    ready: control.ready,
    armed: control.armed,
    reason: control.reason,
    fault: simulation?.fault ?? null,
    recovery: simulation?.recovery ?? null,
    failureContext: simulation?.control_failure_context ?? null,
    sdkTimeout: simulation?.backend_status?.last_rpc_timeout ?? null,
  };
}

async function pair(page) {
  await pairInput(page).fill(code);
  const reply = page.waitForResponse(r => r.url() === operatorUrl + sessionPath && r.request().method() === "POST");
  await pairInput(page).press("Enter");
  expect((await reply).status()).toBe(200);
  await expect(picker(page)).toBeEnabled();
}

async function choose(page, id) {
  await picker(page).selectOption(id);
  await page.waitForURL(operatorUrl + robotPath(id));
  await expect(camera(page)).toBeVisible();
}

async function forward() {
  const before = await state();
  report.beforeArm.push({ step, ...driveDiagnostics(before) });
  await save();
  await expect(arm(drive)).toBeEnabled();
  await arm(drive).click();
  const target = button(drive, "Forward");
  await expect(target).toBeEnabled();
  await target.hover();
  await drive.mouse.down();
  let moving;
  let distance;
  await expect.poll(async () => {
    moving = await state();
    const current = moving.telemetry.measured_pose;
    if (!current?.fresh || moving.control.command.vx_cm_s <= 0 ||
        sdk(moving).command_count <= sdk(before).command_count) return 0;
    distance = forwardTravelCm(before.telemetry.measured_pose.pose, current.pose);
    return distance;
  }, { timeout: 2500, intervals: [30, 60, 90] }).toBeGreaterThan(1);
  return { moving, distance };
}

async function confirmedStop(previous) {
  let stopped;
  await expect.poll(async () => {
    stopped = await state();
    return Boolean(!stopped.control.armed && stopped.control.command.vx_cm_s === 0 &&
      stopped.control.stop_acknowledged && stopped.control.last_ack_at !== previous.control.last_ack_at &&
      sdk(stopped).stop_count > sdk(previous).stop_count);
  }, { timeout: 3000, intervals: [40, 80, 120] }).toBe(true);
  expect(sdk(stopped).session).toBe(sdk(previous).session);
  return { ack: stopped.control.last_ack_at, reason: stopped.control.reason, sdk: sdk(stopped).stop_count };
}

async function inspectPairing(page, screenshot) {
  await expect(pairInput(page)).toBeVisible();
  await expect(camera(page)).toHaveCount(0);
  await expect(arm(page)).toHaveCount(0);
  const session = await read(page, sessionPath);
  expect(session.status).toBe(401);
  await page.screenshot({ path: `${artifacts}/${screenshot}.png` });
  return { path: new URL(page.url()).pathname, session: session.status,
    alert: await page.getByRole("alert").allTextContents() };
}

try {
  step = "pair both browser contexts and open Settings in the second tab";
  await monitor.goto(operatorUrl);
  await pair(monitor);
  await choose(monitor, "bravo");
  const initialBravo = await state("bravo");
  await drive.goto(operatorUrl);
  await pair(drive);
  await choose(drive, "bravo");
  let socketClosedAt;
  const stopFrames = [];
  drive.on("websocket", wire => {
    if (!wire.url().endsWith("/api/robots/alpha/live")) return;
    wire.on("close", () => { socketClosedAt ??= Date.now(); });
    wire.on("framesent", ({ payload }) => {
      if (typeof payload === "string" && JSON.parse(payload).type === "stop" && stopFrames.length < 10)
        stopFrames.push(Date.now());
    });
  });
  await choose(drive, "alpha");
  await button(drive, "Drive").click();
  await settings.goto(operatorUrl + robotPath("alpha"));
  await button(settings, "Console settings").click();
  const signOut = button(settings.getByRole("dialog", { name: "Console settings" }), "Sign out this device");
  await expect(signOut).toBeVisible();

  step = "hold measured Forward and sign out from the second tab";
  await drive.bringToFront();
  await drive.getByRole("slider", { name: "Joystick speed" }).fill("16");
  const { moving, distance } = await forward();
  const startedAt = Date.now();
  const response = settings.waitForResponse(r => r.url() === operatorUrl + sessionPath && r.request().method() === "DELETE");
  await signOut.press("Enter");
  const signedOut = await response;
  const stop = await confirmedStop(moving);
  const windowEvents = await drive.evaluate(() => window.scoutPageEvents);
  report.stages.push({ step, forward_cm: distance, sdk_commands: sdk(moving).command_count,
    previous_sdk_stop: sdk(moving).stop_count, logout_status: signedOut.status(), startedAt,
    stop, stopFrames, windowEvents });
  await save();
  expect(signedOut.status()).toBe(200);
  expect(stop.reason).toBe("operator_disconnected");
  expect(stopFrames.filter(at => at >= startedAt)).toHaveLength(0);
  await expect.poll(() => socketClosedAt).toBeTruthy();
  report.stages.at(-1).socket_closed_at = socketClosedAt;
  await drive.mouse.up();

  step = "check the signed-out tabs and browser history";
  const settingsUi = await inspectPairing(settings, "sign-out-settings");
  const driveUi = await inspectPairing(drive, "sign-out-drive");
  report.stages.push({ step, settingsUi, driveUi });
  await save();
  expect(driveUi.alert).toContain("This device is no longer paired. Enter the host pairing code again.");
  const history = [];
  for (const [method, id] of [["goBack", "bravo"], ["goForward", "alpha"]]) {
    await drive[method]();
    await expect(drive).toHaveURL(operatorUrl + robotPath(id));
    const ui = await inspectPairing(drive, `sign-out-history-${id}`);
    const navigation = await drive.evaluate(() => {
      const entry = performance.getEntriesByType("navigation")[0];
      return { events: window.scoutPageEvents, type: entry?.type,
        notRestoredReasons: entry?.notRestoredReasons?.toJSON() };
    });
    history.push({ method, ...ui, ...navigation });
    expect(navigation.events.filter(event => event.type === "pageshow" && event.persisted)
      .some(event => event.paintedCamera)).toBe(false);
  }
  await expect(picker(monitor)).toHaveValue("bravo");
  const selection = (await read(monitor, "/api/robots")).body;
  expect(selection.selected).toBe("bravo");
  const currentBravo = await state("bravo");
  expect(stream(currentBravo.camera.frame_id)).toBe(stream(initialBravo.camera.frame_id));
  expect(currentBravo.camera.frame_id).not.toBe(initialBravo.camera.frame_id);
  expect(sdk(currentBravo).command_count).toBe(sdk(initialBravo).command_count);
  report.stages.push({ step: "visit previous robot routes while signed out", history,
    observer: { selected: selection.selected, frame_before: initialBravo.camera.frame_id, frame_after: currentBravo.camera.frame_id } });
  await save();

  step = "pair again from the old robot route and explicitly re-arm";
  await pair(drive);
  await expect(drive).toHaveURL(operatorUrl + "/robots");
  await expect(picker(drive)).toHaveValue("");
  await choose(drive, "alpha");
  await button(drive, "Drive").click();
  expect((await state()).control.armed).toBe(false);
  await drive.bringToFront();
  const recovered = await forward();
  const stopResponse = drive.waitForResponse(r => r.url() === operatorUrl + "/api/robots/alpha/stop"
    && r.request().method() === "POST");
  await button(drive, "STOP").press("Enter");
  expect((await stopResponse).status()).toBe(200);
  const finalStop = await confirmedStop(recovered.moving);
  await drive.mouse.up();
  expect(sdk(recovered.moving).session).toBe(sdk(moving).session);
  report.stages.push({ step, forward_cm: recovered.distance, finalStop });
} catch (error) {
  report.failure = { step, error: String(error) };
  const [latest] = await Promise.allSettled([
    state(),
    drive.screenshot({ path: artifacts + "/sign-out-failure.png", timeout: 3500 }),
  ]);
  if (latest.status === "fulfilled") report.failure.drive = driveDiagnostics(latest.value);
  else report.failure.diagnosticsError = String(latest.reason);
  throw error;
} finally {
  await drive.mouse.up().catch(() => {});
  await save();
  await browser.close();
}
