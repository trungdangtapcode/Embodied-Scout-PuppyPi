import { createHash } from "node:crypto";
import { writeFile } from "node:fs/promises";
import { chromium, expect } from "../../../../web/node_modules/@playwright/test/index.mjs";
import { artifacts, button, credential, operator } from "../browser.mjs";

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const context = await browser.newContext({ viewport: { width: 900, height: 420 } });
const first = await context.newPage();
const report = {};
const pairingCode = credential("pairing-code.txt");
let step = "pair and capture from Drive";
const state = async () => {
  const response = await context.request.get(operator + "/api/state");
  expect(response.ok()).toBe(true);
  return response.json();
};
const saved = async (id) => {
  const response = await context.request.get(operator + "/api/recordings/" + id + "/frames/0");
  expect(response.ok()).toBe(true);
  return createHash("sha256").update(await response.body()).digest("hex");
};
const pair = async (page) => {
  const input = page.getByLabel("Pairing code", { exact: true });
  await input.fill(pairingCode);
  await input.press("Enter");
};
try {
  await first.goto(operator);
  await pair(first);
  await expect(button(first, "Drive")).toBeVisible();
  step = "reload the single-robot console through a startup transport interruption";
  await first.route(operator + "/api/session", route => route.abort("internetdisconnected"), { times: 1 });
  await first.reload({ waitUntil: "domcontentloaded" });
  await expect(button(first, "Retry connection")).toBeVisible();
  await expect(first.getByLabel("Pairing code", { exact: true })).toHaveCount(0);
  const validSession = await context.request.get(operator + "/api/session");
  expect(validSession.status()).toBe(200);
  await validSession.dispose();
  await first.evaluate(() => { document.documentElement.dataset.recoveryDocument = "same"; });
  await button(first, "Retry connection").click();
  await expect(button(first, "Drive")).toBeVisible();
  expect(await first.locator("html").getAttribute("data-recovery-document")).toBe("same");
  report.startup_recovery = { valid_cookie: true, same_document: true, armed: (await state()).control.armed };
  expect(report.startup_recovery.armed).toBe(false);

  step = "capture from the recovered Drive console";
  await button(first, "Drive").click();
  await expect(button(first, "Arm controls")).toBeEnabled({ timeout: 15000 });
  await button(first, "Camera tools").click();
  const tools = first.getByRole("dialog", { name: "Camera tools" });
  const [captured] = await Promise.all([
    first.waitForResponse(response => response.url() === operator + "/api/captures" &&
      response.request().method() === "POST"),
    button(tools, "Capture").click(),
  ]);
  expect(captured.status()).toBe(201);
  const capture = await captured.json();
  report.capture = { id: capture.id, frame: capture.frame_id, sha256: await saved(capture.id) };
  await expect(tools).toHaveCount(0);
  await expect(first.getByRole("status").filter({ hasText: /^Saved capture$/ })).toHaveCount(1);
  await button(first, "Camera tools").click();
  await expect(tools.getByText(capture.frame_id, { exact: false })).toBeVisible();
  await button(tools, "Close").click();
  await button(first, "Console settings").click();
  const settings = first.getByRole("dialog", { name: "Console settings" });
  await expect(settings).toBeVisible();
  await first.screenshot({ path: artifacts + "/before-sign-out.png" });

  step = "sign out in the second tab";
  const second = await context.newPage();
  await second.goto(operator);
  await button(second, "Console settings").click();
  const secondSettings = second.getByRole("dialog", { name: "Console settings" });
  const [logout] = await Promise.all([
    second.waitForResponse(response => response.url() === operator + "/api/session" &&
      response.request().method() === "DELETE", { timeout: 8000 }),
    button(secondSettings, "Sign out this device").click(),
  ]);
  expect(logout.ok()).toBe(true);
  await first.bringToFront();
  await expect(first.getByLabel("Pairing code", { exact: true })).toBeVisible({ timeout: 10000 });
  report.revoked_status = (await context.request.get(operator + "/api/session")).status();
  expect(report.revoked_status).toBe(401);
  await first.evaluate(() => { document.documentElement.dataset.sameDocument = "on"; });

  step = "re-pair in the same tab and inspect visible state";
  await pair(first);
  await expect(first.locator('main.content[data-tab="control"]')).toBeVisible();
  await expect(first.getByAltText("Robot camera view")).toBeVisible();
  const after = await state();
  report.repair = {
    same_document: await first.locator("html").getAttribute("data-same-document") === "on",
    settings_open: await settings.isVisible(),
    transient_capture: await first.getByRole("status").filter({ hasText: /^Saved capture$/ }).count() > 0,
    frame: after.camera.frame_id,
    armed: after.control.armed,
    backend: after.simulation.backend,
  };
  await first.screenshot({ path: artifacts + "/after-repair.png" });
  expect(report.repair).toMatchObject({
    same_document: true, settings_open: false, transient_capture: false,
    armed: false, backend: "hiwonder_sdk_qemu_v1",
  });

  step = "reopen the persisted capture in Replay";
  await button(first, "Replay").click();
  await first.getByRole("button").filter({ hasText: /^Capture/ }).first().click();
  await expect(first.getByAltText("Recorded source frame")).toHaveAttribute(
    "data-source-url", "/api/recordings/" + capture.id + "/frames/0",
  );
  report.replay_sha256 = await saved(capture.id);
  expect(report.replay_sha256).toBe(report.capture.sha256);
} catch (error) {
  report.failure = { step, message: String(error) };
  await first.screenshot({ path: artifacts + "/session-boundary-failure.png" }).catch(() => {});
  throw error;
} finally {
  await writeFile(artifacts + "/session-boundary.json", JSON.stringify(report, null, 2) + "\n");
  await browser.close();
}
