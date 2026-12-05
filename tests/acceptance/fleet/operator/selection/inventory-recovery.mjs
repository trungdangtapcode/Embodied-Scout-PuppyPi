import { join } from "node:path";
import { artifacts, button, chromium, credential, expect, holdResponse, operatorUrl } from "../../support/browser.mjs";
import { writeFleetReport } from "../../support/report.mjs";

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const context = await browser.newContext({ viewport: { width: 900, height: 520 } });
const first = await context.newPage();
const peer = await context.newPage();
const inventoryUrl = operatorUrl + "/api/robots";
const chooser = page => page.getByRole("combobox", { name: "Select robot" });
const notice = first.getByText("Robot list timed out.", { exact: true });
const retry = button(first, "Retry robot list");
const anotherTab = first.getByText("Another tab selected a different robot.", { exact: true });
const report = {};
const outcomes = [];
let held;
let step = "pair while the first real inventory response is held";

async function get(url) {
  const response = await context.request.get(url, { timeout: 3500 });
  try {
    expect(response.status()).toBe(200);
    return await response.json();
  } finally {
    await response.dispose();
  }
}

async function choose(page, id) {
  await chooser(page).selectOption(id);
  await page.waitForURL(operatorUrl + "/robots/" + id);
}

async function observeTimeout(name) {
  let sawTimeout = false;
  try {
    await expect(notice).toBeVisible({ timeout: 6500 });
    sawTimeout = true;
  } catch {
    // Keep the archived first failure while allowing the later phases to run.
  }
  const observation = {
    name, sawTimeout,
    picker_disabled: await chooser(first).isDisabled(),
    retry: await retry.isVisible(),
    options: await chooser(first).locator("option:not([disabled])").count(),
  };
  outcomes.push(observation);
  await first.screenshot({ path: join(artifacts, name + ".png") });
  return observation;
}

try {
  await first.goto(operatorUrl);
  held = await holdResponse(first, inventoryUrl);
  await first.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(first, "Open Field Console").click();
  const initial = await held.received();
  expect(initial.status).toBe(200);
  expect(initial.body.robots).toHaveLength(3);
  expect((await get(operatorUrl + "/api/session")).paired).toBe(true);
  await expect(chooser(first)).toBeDisabled();

  const loading = await observeTimeout("landing-inventory-timeout");
  await first.evaluate(() => { document.documentElement.dataset.sameInventoryDocument = "yes"; });
  if (loading.retry) await retry.click();
  else held.release();
  await expect(chooser(first)).toBeEnabled();
  await expect(chooser(first).locator("option:not([disabled])")).toHaveCount(3);
  loading.same_document = await first.locator("html").getAttribute("data-same-inventory-document") === "yes";
  held.release();
  loading.old_delivery = await held.finished;
  await choose(first, "alpha");
  await button(first, "Drive").click();
  await expect(button(first, "Arm controls")).toBeEnabled();

  step = "let an Alpha inventory expire while the other tab selects Bravo";
  await peer.goto(operatorUrl);
  await expect(chooser(peer)).toBeEnabled();
  held = await holdResponse(first, inventoryUrl);
  const old = await held.received();
  expect(old.body.selected).toBe("alpha");
  await choose(peer, "bravo");
  const updated = await get(inventoryUrl);
  expect(updated.selected).toBe("bravo");
  expect(updated.generation).toBeGreaterThan(old.body.generation);
  await first.bringToFront();
  const stalled = await observeTimeout("selected-inventory-timeout");
  if (!stalled.sawTimeout) held.release();
  await expect(anotherTab).toBeVisible({ timeout: 9000 });
  await expect(chooser(first)).toBeEnabled();
  stalled.recovered_before_release = stalled.sawTimeout;
  await expect(notice).toHaveCount(0);
  held.release();
  stalled.old_delivery = await held.finished;
  await expect(anotherTab).toBeVisible();
  await expect(button(first, "Arm controls")).toBeDisabled();

  step = "select Charlie with the recovered inventory and verify its drive boundary";
  const submitted = first.waitForRequest(request =>
    request.url() === operatorUrl + "/api/selection" && request.method() === "POST");
  await choose(first, "charlie");
  const request = (await submitted).postDataJSON();
  expect(request).toEqual({ robot_id: "charlie", generation: updated.generation });
  await button(first, "Drive").click();
  await expect(button(first, "Arm controls")).toBeEnabled();
  const state = await get(operatorUrl + "/api/robots/charlie/state");
  expect(state.camera.fresh).toBe(true);
  expect(state.control.armed).toBe(false);
  report.selection = { old_generation: old.body.generation, recovered_generation: updated.generation,
    submitted: request, camera: state.camera.frame_id, armed: state.control.armed };

  step = "sign out and observe the unauthenticated inventory in the other tab";
  await peer.goto(operatorUrl);
  await expect(chooser(peer)).toBeEnabled();
  await button(first, "Console settings").click();
  const rejected = peer.waitForResponse(response => response.url() === inventoryUrl && response.status() === 401);
  await button(first.getByRole("dialog", { name: "Console settings" }), "Sign out this device").click();
  report.after_sign_out = { inventory_status: (await rejected).status() };
  await expect(peer.getByLabel("Pairing code")).toBeVisible();

  step = "verify both loading states were bounded and current selection survived late delivery";
  expect(loading).toMatchObject({
    sawTimeout: true, picker_disabled: true, retry: true, same_document: true, options: 0,
  });
  expect(stalled).toMatchObject({
    sawTimeout: true, picker_disabled: true, retry: true, options: 3, recovered_before_release: true,
  });
  report.status = "PASS";
} catch (error) {
  report.failure = { step, message: String(error) };
  await first.screenshot({ path: join(artifacts, "inventory-recovery-failure.png") }).catch(() => {});
  throw error;
} finally {
  held?.release();
  report.observations = outcomes;
  await writeFleetReport(join(artifacts, "inventory-recovery.json"), report);
  await browser.close();
}
