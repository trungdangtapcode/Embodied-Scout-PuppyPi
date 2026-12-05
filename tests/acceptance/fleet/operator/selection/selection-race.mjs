import { writeFile } from "node:fs/promises";
import { chromium, expect, artifacts, button, credential, operatorUrl } from "../../support/browser.mjs";
import { forwardTravelCm, minimumForwardTravelCm } from "../../support/measured-motion.mjs";

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const context = await browser.newContext({ viewport: { width: 1200, height: 720 } });
await context.addInitScript(() => window.addEventListener("puppypi-camera-painted", event => {
  window.lastScoutPaintedFrame = event.detail.frame_id;
}));
const first = await context.newPage();
const second = await context.newPage();
const pick = page => page.getByRole("combobox", { name: "Select robot" });
const camera = page => page.getByAltText("Robot camera view");
const targetUrl = robot => operatorUrl + "/robots/" + robot;
const timeline = { stages: [], selections: [] };
const save = () => writeFile(artifacts + "/selection-race-results.json", JSON.stringify(timeline, null, 2) + "\n");
async function record(name, details) {
  timeline.stages.push({ name, ...details });
  await save();
}
async function get(path) {
  const response = await context.request.get(operatorUrl + "/api" + path);
  expect(response.status()).toBe(200);
  const value = await response.json();
  await response.dispose();
  return value;
}
const fleet = () => get("/robots");
const state = robot => get("/robots/" + robot + "/state");
const sdkCommands = data => data.simulation.backend_status.latest_sdk_target.command_count;
const sessionOf = frame => frame.split(":")[0];
const ids = ["alpha", "bravo", "charlie"];
const fleetSection = page => page.getByRole("region", { name: "Fleet selection" });

let blockBravo = false;
let bravoCommitted;
let releaseBravo;
const deliverBravo = new Promise(resolve => { releaseBravo = resolve; });
let holdHandoff = false;
let committedHandoff;
let dropNextSelection = false;
let droppedSelection;
let releaseHandoff;
const deliverHandoff = new Promise(resolve => { releaseHandoff = resolve; });
await context.route(operatorUrl + "/api/selection", async route => {
  const payload = route.request().postDataJSON();
  if (dropNextSelection) {
    dropNextSelection = false;
    droppedSelection = payload;
    await route.abort("connectionreset");
    return;
  }
  const upstream = await route.fetch();
  const outcome = { ...payload, status: upstream.status(), body: await upstream.json() };
  timeline.selections.push(outcome);
  if (blockBravo && payload.robot_id === "bravo") {
    bravoCommitted = outcome;
    await deliverBravo;
  }
  if (holdHandoff && payload.robot_id === "bravo") {
    committedHandoff = outcome;
    await deliverHandoff;
  }
  await route.fulfill({ response: upstream }).catch(() => {});
});

async function choose(page, id) {
  await pick(page).selectOption(id);
  await page.waitForURL(targetUrl(id));
  await button(page, "Drive").click();
  await expect.poll(() => camera(page).evaluate(img => img.naturalWidth)).toBeGreaterThan(0);
}
async function paintedFrom(page, frame) {
  let painted;
  await expect.poll(async () => {
    painted = await page.evaluate(() => window.lastScoutPaintedFrame);
    return painted && sessionOf(painted);
  }).toBe(sessionOf(frame));
  return painted;
}
let step = "pair and open the two Alpha views";
let releaseSecondInventory;
try {
  await first.goto(operatorUrl);
  await first.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(first, "Open Field Console").click();
  await choose(first, "alpha");
  await second.goto(targetUrl("alpha"));
  await button(second, "Drive").click();
  await expect(pick(second)).toHaveValue("alpha");
  await expect(pick(second)).toBeEnabled();
  await expect(camera(second)).toBeVisible();
  const initial = await fleet();
  const original = Object.fromEntries(await Promise.all(ids.map(async id => [id, await state(id)])));
  const inventoryBarrier = new Promise(resolve => { releaseSecondInventory = resolve; });
  await second.route(operatorUrl + "/api/robots", async route => {
    const upstream = await route.fetch();
    await inventoryBarrier;
    await route.fulfill({ response: upstream }).catch(() => {});
  });

  step = "compete with the previous fleet generation while Bravo response is delayed";
  blockBravo = true;
  await pick(first).selectOption("bravo");
  await expect.poll(() => bravoCommitted?.status).toBe(200);
  await expect(fleetSection(first).getByRole("status").filter({ hasText: "Switching robot" })).toBeVisible();
  await pick(second).selectOption("charlie");
  const conflict = fleetSection(second).getByRole("alert");
  await expect(conflict).toContainText("The selected robot changed");
  const stale = timeline.selections.at(-1);
  const visibleSelection = await pick(second).inputValue();
  const rejectedTabFrame = await paintedFrom(second, original.alpha.camera.frame_id);
  await record("Competing UI choices and committed host generation", {
    initial: { selected: initial.selected, generation: initial.generation },
    host: await fleet(), first_route: first.url(), second_route: second.url(),
    second_picker: visibleSelection, second_painted_frame: rejectedTabFrame, rejection: stale, bravoCommitted,
  });
  expect(stale.status).toBe(409);
  expect(stale.body.error.code).toBe("FLEET_SELECTION_CHANGED");
  expect(stale.generation).toBe(bravoCommitted.generation);
  await expect(second).toHaveURL(targetUrl("alpha"));
  await second.screenshot({ path: artifacts + "/selection-conflict.png" });
  const pickerRestored = visibleSelection === "alpha";

  step = "deliver the actual response, then retry through the refreshed picker";
  blockBravo = false;
  releaseBravo();
  await first.waitForURL(targetUrl("bravo"));
  await button(first, "Drive").click();
  await paintedFrom(first, original.bravo.camera.frame_id);
  releaseSecondInventory();
  await expect(fleetSection(second).getByText("Another tab selected a different robot.")).toBeVisible();
  // If recovery requires reload, record the original mismatch separately.
  if (!pickerRestored) await second.reload();
  await choose(second, "charlie");
  await paintedFrom(second, original.charlie.camera.frame_id);
  await expect(button(first, "Arm controls")).toBeDisabled();
  await expect(button(second, "Arm controls")).toBeEnabled();

  step = "switch rapidly across the running fleet without arming";
  for (const target of ["alpha", "bravo", "charlie", "alpha", "charlie", "bravo"]) {
    await choose(second, target);
    const observed = await state(target);
    const actual = await fleet();
    expect(actual.selected).toBe(target);
    expect(observed.control.armed).toBe(false);
    expect(sessionOf(observed.camera.frame_id)).toBe(sessionOf(original[target].camera.frame_id));
    const painted = await paintedFrom(second, original[target].camera.frame_id);
    await record("Completed quick switch", {
      route: second.url(), target, frame: observed.camera.frame_id,
      painted_frame: painted, generation: actual.generation,
    });
  }
  const final = Object.fromEntries(await Promise.all(ids.map(async id => [id, await state(id)])));
  for (const id of ids) {
    expect(sdkCommands(final[id])).toBe(sdkCommands(original[id]));
    expect(final[id].camera.frame_id).not.toBe(original[id].camera.frame_id);
  }
  await record("All target camera sessions advanced with no SDK motion commands", {
    frames: Object.fromEntries(ids.map(id => [id, final[id].camera.frame_id])),
  });
  step = "verify the rejected selection never mislabels the displayed Alpha view";
  expect(pickerRestored).toBe(true);

  step = "establish real Alpha movement before an unacknowledged handoff";
  await choose(second, "alpha");
  const beforeHandoff = await fleet();
  const origin = await state("alpha");
  const bravoBefore = await state("bravo");
  expect(origin.telemetry.measured_pose.fresh).toBe(true);
  await second.getByRole("slider", { name: "Joystick speed" }).fill("16");
  await button(second, "Arm controls").click();
  const forward = button(second, "Forward");
  await expect(forward).toBeEnabled();
  await forward.hover();
  await second.mouse.down();
  let moving, travel;
  await expect.poll(async () => {
    moving = await state("alpha");
    const pose = moving.telemetry.measured_pose;
    travel = pose?.fresh ? forwardTravelCm(origin.telemetry.measured_pose.pose, pose.pose) : 0;
    return moving.control.command.vx_cm_s > 0 && sdkCommands(moving) > sdkCommands(origin) && travel > minimumForwardTravelCm;
  }, { timeout: 1800, intervals: [60, 100, 150] }).toBe(true);

  step = "withhold the real committed handoff response and recover from inventory";
  const postCount = timeline.selections.length;
  holdHandoff = true;
  await pick(second).selectOption("bravo");
  await expect.poll(() => committedHandoff?.status).toBe(200);
  await second.mouse.up();
  expect(committedHandoff.body.stop).toMatchObject({
    robot_id: "alpha", request_id: expect.any(String), acknowledged_at: expect.any(String),
  });
  expect(committedHandoff.body.blocked).toBe(false);
  const committedFleet = await fleet();
  expect(committedFleet).toMatchObject({ selected: "bravo", generation: beforeHandoff.generation + 1, pending: false });
  const stopped = await state("alpha");
  expect(stopped.control.armed).toBe(false);
  expect(stopped.control.command.vx_cm_s).toBe(0);
  await expect(second).toHaveURL(targetUrl("alpha"));
  await expect(button(second, "Arm controls")).toBeDisabled();
  await record("Real Alpha move and acknowledged zero before Bravo response delivery", {
    motion: { travel_cm: travel, origin_commands: sdkCommands(origin), moving_commands: sdkCommands(moving) },
    committed: committedHandoff, generation: committedFleet.generation,
  });

  await second.setViewportSize({ width: 900, height: 420 });
  const resume = button(fleetSection(second), "Open PuppyPi Bravo");
  try {
    await expect(resume).toBeVisible({ timeout: 8000 });
  } finally {
    await record("Observed recovery controls while the selection response was still withheld", {
      route: second.url(), pickerDisabled: await pick(second).isDisabled(),
      feedback: await fleetSection(second).locator(".fleet-feedback").textContent(),
      openSelected: await resume.isVisible(), selectionPosts: timeline.selections.length - postCount,
    });
    await second.screenshot({ path: artifacts + "/unconfirmed-handoff.png" });
  }
  await expect(pick(second)).toBeEnabled();
  await expect(resume).toBeInViewport({ ratio: 1 });
  await expect(fleetSection(second).getByRole("alert").filter({ hasText: "Robot switch response unavailable" })).toBeVisible();
  await resume.click();
  await second.waitForURL(targetUrl("bravo"));
  holdHandoff = false;
  releaseHandoff();
  await button(second, "Drive").click();
  const painted = await paintedFrom(second, original.bravo.camera.frame_id);
  const finalBravo = await state("bravo");
  expect(timeline.selections.length - postCount).toBe(1);
  expect((await fleet()).generation).toBe(committedFleet.generation);
  expect(finalBravo.control.armed).toBe(false);
  expect(sdkCommands(finalBravo)).toBe(sdkCommands(bravoBefore));
  await expect(second).toHaveURL(targetUrl("bravo"));
  await second.screenshot({ path: artifacts + "/bravo-after-lost-response.png" });
  await record("Opened committed Bravo without a second selection POST", {
    route: second.url(), painted, selectionPosts: timeline.selections.length - postCount,
  });

  step = "lose a selection before host admission and retry explicitly";
  const admittedBeforeDrop = timeline.selections.length;
  dropNextSelection = true;
  await pick(second).selectOption("charlie");
  await expect(fleetSection(second).getByRole("alert").filter({ hasText: "Robot switch response unavailable" })).toBeVisible();
  await expect(pick(second)).toBeEnabled();
  await expect(pick(second)).toHaveValue("bravo");
  await expect(fleetSection(second).getByRole("button", { name: /^Open PuppyPi / })).toHaveCount(0);
  await expect(second).toHaveURL(targetUrl("bravo"));
  const afterDrop = await fleet();
  expect(afterDrop).toMatchObject({ selected: "bravo", generation: committedFleet.generation, pending: false });
  expect(droppedSelection).toMatchObject({ robot_id: "charlie", generation: committedFleet.generation });
  expect(timeline.selections.length).toBe(admittedBeforeDrop);
  await choose(second, "charlie");
  const charlie = await paintedFrom(second, original.charlie.camera.frame_id);
  expect(timeline.selections.length).toBe(admittedBeforeDrop + 1);
  expect((await state("charlie")).control.armed).toBe(false);
  await record("No replay when the host never received the switch", {
    droppedSelection, currentGeneration: afterDrop.generation, retry: timeline.selections.at(-1), painted: charlie,
  });
} catch (error) {
  timeline.failure = { step, message: String(error) };
  await second.screenshot({ path: artifacts + "/selection-race-failure.png" }).catch(() => {});
  await save();
  throw error;
} finally {
  releaseBravo();
  releaseSecondInventory?.();
  releaseHandoff();
  await browser.close();
}
