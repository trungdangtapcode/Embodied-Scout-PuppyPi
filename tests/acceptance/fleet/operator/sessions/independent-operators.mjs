import { setTimeout as wait } from "node:timers/promises";
import { chromium, expect, artifacts, button, credential, operatorUrl } from "../../support/browser.mjs";
import { writeFleetReport } from "../../support/report.mjs";

const code = credential("scout", "pairing-code.txt");
const runs = [];
const report = { stages: [], pageErrors: [] };
const save = () => writeFleetReport(artifacts + "/independent-operators.json", report);
const picker = page => page.getByRole("combobox", { name: "Select robot" });
const arm = page => button(page, "Arm controls");
const camera = page => page.getByAltText("Robot camera view");
const streamOf = frame => frame?.split(":")[0];

async function openOperator(name) {
  const browser = await chromium.launch({ args: ["--disable-gpu"] });
  runs.push(browser);
  const context = await browser.newContext({ viewport: { width: 1200, height: 720 } });
  await context.addInitScript(() => addEventListener("puppypi-camera-painted", event => {
    window.lastScoutPaintedFrame = event.detail.frame_id;
  }));
  const page = await context.newPage();
  page.on("pageerror", error => report.pageErrors.push({ name, error: error.message }));
  await page.goto(operatorUrl);
  await page.getByLabel("Pairing code").fill(code);
  await button(page, "Open Field Console").click();
  await expect(picker(page)).toBeEnabled();
  return page;
}

async function inspect(page, path) {
  const response = await page.request.get(operatorUrl + "/api" + path, { timeout: 3500 });
  try {
    return { status: response.status(), data: await response.json() };
  } finally {
    await response.dispose();
  }
}

async function read(page, path) {
  const response = await inspect(page, path);
  expect(response.status).toBe(200);
  return response.data;
}

const state = (page, id) => read(page, "/robots/" + id + "/state");

async function observe(page, id) {
  const backend = await state(page, id);
  const painted = () => page.evaluate(() => window.lastScoutPaintedFrame);
  await expect(picker(page)).toHaveValue(id);
  await expect(camera(page)).toBeVisible();
  await expect.poll(async () => streamOf(await painted())).toBe(streamOf(backend.camera.frame_id));
  return { source: backend.camera.frame_id, painted: await painted(), ...await read(page, "/robots") };
}

async function choose(page, id) {
  const path = operatorUrl + "/api/selection";
  let response;
  await page.route(path, async route => {
    const upstream = await route.fetch();
    response = { status: upstream.status(), data: await upstream.json() };
    await route.fulfill({ response: upstream });
  }, { times: 1 });
  await picker(page).selectOption(id);
  await expect.poll(() => response?.status).toBe(200);
  await page.waitForURL(operatorUrl + "/robots/" + id);
  await button(page, "Drive").click();
  return { selection: response.data, ...await observe(page, id) };
}

function forwardDistance(before, after) {
  return 100 * ((after.x_m - before.x_m) * Math.cos(before.yaw_rad)
    + (after.y_m - before.y_m) * Math.sin(before.yaw_rad));
}

async function startForward(page, id) {
  const before = await state(page, id);
  const sdkBefore = before.simulation.backend_status.latest_sdk_target.command_count;
  await expect(arm(page)).toBeEnabled();
  await arm(page).click();
  const forward = button(page, "Forward");
  await expect(forward).toBeEnabled();
  await forward.hover();
  await page.mouse.down();
  let motion;
  await expect.poll(async () => {
    const now = await state(page, id);
    const measured = now.telemetry.measured_pose;
    if (!measured?.fresh || now.control.command.vx_cm_s <= 0) return 0;
    const sdkDuring = now.simulation.backend_status.latest_sdk_target.command_count;
    if (sdkDuring <= sdkBefore) return 0;
    motion = {
      distanceCm: forwardDistance(before.telemetry.measured_pose.pose, measured.pose),
      speedCmS: now.control.command.vx_cm_s, sdkBefore, sdkDuring,
    };
    return motion.distanceCm;
  }, { timeout: 4000 }).toBeGreaterThan(2);
  return motion;
}

async function zeroAcknowledged(page, id) {
  let control;
  await expect.poll(async () => {
    ({ control } = await state(page, id));
    return control.stop_acknowledged && !control.armed && control.last_ack_at;
  }).toBeTruthy();
  return { ack: control.last_ack_at, reason: control.reason, command: control.command };
}

async function stopRobot(page, id) {
  await page.mouse.up();
  const reply = page.waitForResponse(response => response.url() === operatorUrl + `/api/robots/${id}/stop`
    && response.request().method() === "POST");
  await button(page, "STOP").click();
  expect((await reply).status()).toBe(200);
  return zeroAcknowledged(page, id);
}

let first;
let second;
let step = "pair two independent browsers";
try {
  first = await openOperator("A");
  second = await openOperator("B");
  const secondInitial = await read(second, "/robots");
  expect(secondInitial.selected).toBeNull();
  step = "operator A drives Alpha and confirms its explicit Stop";
  const original = await choose(first, "alpha");
  const firstMotion = await startForward(first, "alpha");
  const firstZero = await stopRobot(first, "alpha");
  const otherSession = await read(second, "/robots");
  expect(otherSession.selected).toBeNull();
  report.stages.push({ step, original, firstMotion, firstZero, otherSession });
  await save();

  step = "operator B drives Alpha while A switches to Bravo";
  await choose(second, "alpha");
  const secondMotion = await startForward(second, "alpha");
  await button(first, "Source").click();
  await expect(first.getByRole("dialog")).toBeVisible();
  expect((await state(second, "alpha")).control.command.vx_cm_s).toBeGreaterThan(0);
  await first.keyboard.press("Escape");
  await expect(first.getByRole("dialog")).toBeHidden();
  const bravo = await choose(first, "bravo");
  const alpha = await state(second, "alpha");
  const bSelection = await read(second, "/robots");
  report.stages.push({ step, bravo, bSelection, secondMotion,
    alphaControl: { armed: alpha.control.armed, reason: alpha.control.reason, command: alpha.control.command },
  });
  await save();
  expect(bSelection.selected).toBe("alpha");
  expect(alpha.control.armed).toBe(true);
  expect(alpha.control.command.vx_cm_s).toBeGreaterThan(0);
  const secondZero = await stopRobot(second, "alpha");
  await first.screenshot({ path: artifacts + "/independent-handoff.png" });
  expect(bravo.selection.blocked).toBe(false);
  expect(bravo.selection.stop?.acknowledged_at).toBe(firstZero.ack);
  await expect(arm(first)).toBeEnabled();
  report.stages.push({ step: "operator B explicitly stops after the independent switch", secondZero });
  await save();

  step = "sustain independent robot changes and reload each browser";
  for (const [aTarget, bTarget] of [
    ["charlie", "bravo"], ["alpha", "charlie"], ["bravo", "alpha"], ["charlie", "bravo"],
    ["alpha", "charlie"], ["bravo", "alpha"], ["charlie", "bravo"], ["alpha", "charlie"],
  ]) {
    const a = await choose(first, aTarget);
    const b = await choose(second, bTarget);
    expect(a.pending || a.blocked || b.pending || b.blocked).toBe(false);
    expect((await read(first, "/robots")).selected).toBe(aTarget);
    expect((await read(second, "/robots")).selected).toBe(bTarget);
    expect((await state(first, aTarget)).control.armed).toBe(false);
    expect((await state(second, bTarget)).control.armed).toBe(false);
    report.stages.push({ step, first: a, second: b });
    await save();
    await wait(3000);
  }
  for (const [page, id] of [[first, "alpha"], [second, "charlie"]]) {
    await page.reload();
    await button(page, "Drive").click();
    const restored = await observe(page, id);
    expect(restored.selected).toBe(id);
    expect((await state(page, id)).control.armed).toBe(false);
    report.stages.push({ step: "confirm independently restored selection", restored });
  }

  step = "drive Bravo and Alpha together and stop each independently";
  await choose(first, "bravo");
  await choose(second, "alpha");
  const [bravoBefore, charlieBefore] = await Promise.all([state(first, "bravo"), state(first, "charlie")]);
  const [bravoMotion, alphaMotion] = await Promise.all([
    startForward(first, "bravo"), startForward(second, "alpha"),
  ]);
  const [bravoDuring, alphaDuring] = await Promise.all([state(first, "bravo"), state(second, "alpha")]);
  const concurrent = { step, bravoMotion, alphaMotion, bravoDuring: bravoDuring.control, alphaDuring: alphaDuring.control };
  report.stages.push(concurrent);
  await save();
  for (const robot of [bravoDuring, alphaDuring]) {
    expect(robot.control.armed).toBe(true);
    expect(robot.control.command.vx_cm_s).toBeGreaterThan(0);
  }
  concurrent.bravoZero = await stopRobot(first, "bravo");
  expect(concurrent.bravoZero.ack).not.toBe(bravoBefore.control.last_ack_at);
  const alphaAfterBravoStop = await state(second, "alpha");
  await expect.poll(async () => {
    const now = await state(second, "alpha");
    if (!now.control.armed || now.control.command.vx_cm_s <= 0 || !now.telemetry.measured_pose.fresh) return 0;
    expect(now.simulation.backend_status.latest_sdk_target.stop_count)
      .toBe(alphaDuring.simulation.backend_status.latest_sdk_target.stop_count);
    concurrent.alphaDisplacementAfterBravoStopCm = forwardDistance(alphaAfterBravoStop.telemetry.measured_pose.pose,
      now.telemetry.measured_pose.pose);
    return concurrent.alphaDisplacementAfterBravoStopCm;
  }, { timeout: 3000 }).toBeGreaterThan(1);
  concurrent.alphaZero = await stopRobot(second, "alpha");
  const charlieAfter = await state(first, "charlie");
  concurrent.charlie = { before: charlieBefore.camera.frame_id, after: charlieAfter.camera.frame_id };
  expect(streamOf(concurrent.charlie.after)).toBe(streamOf(concurrent.charlie.before));
  expect(concurrent.charlie.after).not.toBe(concurrent.charlie.before);
  expect(charlieAfter.simulation.backend_status.latest_sdk_target.command_count)
    .toBe(charlieBefore.simulation.backend_status.latest_sdk_target.command_count);
  await save();

  step = "use the explicit emergency Stop across operators";
  await choose(first, "alpha");
  const emergencyMotion = await startForward(second, "alpha");
  const stopResponse = first.waitForResponse(r => r.url() === operatorUrl + "/api/robots/alpha/stop");
  await button(first, "STOP").click();
  expect((await stopResponse).status()).toBe(200);
  const emergencyZero = await zeroAcknowledged(second, "alpha");
  expect(emergencyZero.reason).toBe("operator_stop");
  await second.mouse.up();
  await expect(arm(second)).toBeEnabled();
  report.stages.push({ step, emergencyMotion, emergencyZero });
  await choose(second, "charlie");

  step = "sign A out through Settings while B keeps reading Charlie";
  const previous = (await state(second, "charlie")).camera.frame_id;
  await button(first, "Console settings").click();
  await button(first.getByRole("dialog"), "Sign out this device").click();
  await expect(first.getByLabel("Pairing code")).toBeVisible();
  const signedOut = await inspect(first, "/robots/alpha/state");
  expect(signedOut.status).toBe(401);
  await expect.poll(async () => (await state(second, "charlie")).camera.frame_id).not.toBe(previous);
  const stillPaired = await observe(second, "charlie");
  expect(stillPaired.selected).toBe("charlie");
  expect(report.pageErrors).toHaveLength(0);
  report.stages.push({ step, signedOut: signedOut.status, stillPaired });
  await save();
} catch (error) {
  report.failure = { step, error: String(error) };
  await save();
  for (const [name, page] of [["first", first], ["second", second]]) {
    await page?.screenshot({ path: artifacts + "/" + name + "-failure.png" }).catch(() => {});
  }
  throw error;
} finally {
  await Promise.allSettled(runs.map(browser => browser.close()));
}
