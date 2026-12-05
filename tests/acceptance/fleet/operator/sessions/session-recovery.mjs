import { join } from "node:path";
import { artifacts, button, chromium, credential, expect, operatorUrl } from "../../support/browser.mjs";
import { writeFleetReport } from "../../support/report.mjs";

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const context = await browser.newContext({
  viewport: { width: 900, height: 420 }, hasTouch: true, serviceWorkers: "block",
});
const page = await context.newPage();
const picker = page.getByRole("combobox", { name: "Select robot" });
const pairing = page.getByLabel("Pairing code", { exact: true });
const retry = button(page, "Retry connection");
const alpha = operatorUrl + "/robots/alpha";
const api = operatorUrl + "/api";
const sessionPath = api + "/session";
const report = {};
let step = "pair once and select Alpha";
let posts = 0;
let releaseHeld;
const startup = url => ["/api/session", "/api/robots/alpha/state"].includes(url.pathname);
page.on("request", request => {
  if (request.method() === "POST" && request.url() === sessionPath) posts++;
});

async function get(url) {
  const response = await page.request.get(url, { timeout: 3000 });
  try {
    return { status: response.status(), body: await response.json() };
  } finally {
    await response.dispose();
  }
}

async function requireLiveDisarmed() {
  await button(page, "Drive").click();
  await expect(button(page, "Arm controls")).toBeEnabled({ timeout: 12000 });
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
  const state = await get(api + "/robots/alpha/state");
  expect(state.status).toBe(200);
  expect(state.body.control.armed).toBe(false);
  expect(state.body.camera.fresh).toBe(true);
}

async function inspectConnection(name, ready, timeout = 7000) {
  const session = await get(sessionPath);
  const fleet = await get(api + "/robots");
  expect(session.status).toBe(200);
  expect(fleet.body.selected).toBe("alpha");
  let timedOutWithoutFeedback = false;
  try {
    await expect.poll(async () => await retry.isVisible() ||
      (await pairing.isVisible() && await button(page, "Open Field Console").isEnabled()), { timeout }).toBe(true);
  } catch {
    timedOutWithoutFeedback = true;
  }
  const visibleRetry = await retry.isVisible();
  const result = {
    authenticated_at_host: session.body.paired, selected: fleet.body.selected, retry: visibleRetry,
    pairing_requested: await pairing.isVisible(), timed_out_without_feedback: timedOutWithoutFeedback,
    message: await page.getByRole("alert").allTextContents(),
  };
  report[name] = result;
  await page.screenshot({ path: join(artifacts, name + ".png") });
  await page.evaluate(() => { document.documentElement.dataset.recoveryDocument = "original"; });
  if (visibleRetry) await retry.click();
  else {
    releaseHeld?.();
    await page.reload({ waitUntil: "domcontentloaded" });
  }
  await ready();
  result.same_document = await page.locator("html").getAttribute("data-recovery-document") === "original";
}

async function holdStartupReply() {
  const { promise: gate, resolve: release } = Promise.withResolvers();
  let status;
  let delivery;
  releaseHeld = release;
  await page.route(startup, async route => {
    try {
      const response = await route.fetch({ timeout: 4000 });
      status = response.status();
      await gate;
      await route.fulfill({ response });
      delivery = "released";
    } catch (error) {
      delivery = String(error);
    }
  }, { times: 1 });
  return { release, status: () => status, delivery: () => delivery };
}

try {
  await page.goto(operatorUrl);
  await pairing.fill(credential("scout", "pairing-code.txt"));
  await button(page, "Open Field Console").click();
  await picker.selectOption("alpha");
  await page.waitForURL(alpha);
  await requireLiveDisarmed();

  step = "lose the first landing session request while the cookie remains valid";
  let landingAborted = false;
  await page.route(sessionPath, async route => {
    landingAborted = true;
    await route.abort("internetdisconnected");
  }, { times: 1 });
  await page.goto(operatorUrl + "/robots", { waitUntil: "domcontentloaded" });
  await expect.poll(() => landingAborted).toBe(true);
  await inspectConnection("landing", () => expect(picker).toBeEnabled());

  step = "withhold Alpha's successful startup reply and retry without navigation";
  const held = await holdStartupReply();
  await page.goto(alpha, { waitUntil: "domcontentloaded" });
  await expect.poll(held.status).toBe(200);
  await inspectConnection("alpha", requireLiveDisarmed);
  held.release();
  await expect.poll(held.delivery).toBeTruthy();
  report.held_reply = { delivery: held.delivery(), status: held.status() };
  await requireLiveDisarmed();
  expect(posts).toBe(1);

  step = "sign out in a peer tab before a retry receives the real 401";
  const peer = await context.newPage();
  await peer.goto(alpha);
  await button(peer, "Console settings").click();
  const stale = await holdStartupReply();
  await page.reload({ waitUntil: "domcontentloaded" });
  await expect.poll(stale.status).toBe(200);
  const signedOut = peer.waitForResponse(response =>
    response.url() === sessionPath && response.request().method() === "DELETE");
  await button(peer.getByRole("dialog", { name: "Console settings" }), "Sign out this device").click();
  expect((await signedOut).ok()).toBe(true);
  expect((await get(sessionPath)).status).toBe(401);
  await page.bringToFront();
  await expect(retry).toBeVisible({ timeout: 7000 });
  const retried = page.waitForResponse(response =>
    response.url() === sessionPath && response.request().method() === "GET");
  await retry.click();
  const retryStatus = (await retried).status();
  expect(retryStatus).toBe(401);
  await expect(pairing).toBeVisible();
  stale.release();
  await expect.poll(stale.delivery).toBeTruthy();
  await expect(pairing).toBeVisible();
  await expect(button(page, "Drive")).toHaveCount(0);
  report.revoked_during_check = { earlier_response: stale.status(), retry_response: retryStatus, late_delivery: stale.delivery() };
  await page.goto(operatorUrl + "/robots");
  await expect(pairing).toBeVisible();
  await expect(retry).toHaveCount(0);
  report.confirmed_401 = { pairing: true, posts };

  step = "verify both transient faults recovered without re-pairing";
  for (const name of ["landing", "alpha"]) {
    expect(report[name]).toMatchObject({
      authenticated_at_host: true, selected: "alpha", retry: true, pairing_requested: false,
      timed_out_without_feedback: false, same_document: true,
    });
  }
  report.status = "PASS";
} catch (error) {
  report.failure = { step, message: String(error) };
  await page.screenshot({ path: join(artifacts, "session-recovery-failure.png") }).catch(() => {});
  throw error;
} finally {
  releaseHeld?.();
  await writeFleetReport(join(artifacts, "session-recovery.json"), report);
  await browser.close();
}
