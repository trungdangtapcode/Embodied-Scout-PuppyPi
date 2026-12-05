import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { writeFile } from "node:fs/promises";
import { chromium, expect } from "../../../../web/node_modules/@playwright/test/index.mjs";
import { admin, artifacts as dir, button, credential, env, operator } from "../browser.mjs";

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const context = await browser.newContext({ viewport: { width: 1050, height: 650 } });
const page = await context.newPage();
const dashboard = await context.newPage();
const record = { quotaBytes: Number(env.PUPPYPI_TELEMETRY_ARCHIVE_BYTES), stages: [] };
const save = () => writeFile(dir + "/archive-results.json", JSON.stringify(record, null, 2) + "\n");
const stage = async (name, details) => { record.stages.push({ name, ...details }); await save(); };
const get = async (path) => {
  const response = await context.request.get(operator + path);
  assert.ok(response.ok(), await response.text());
  return response.json();
};
const overview = () => get("/api/telemetry");
const live = () => get("/api/telemetry/live?limit=3");
const sha256 = bytes => createHash("sha256").update(bytes).digest("hex");
const screenshot = (ui, label) => ui.screenshot({ path: dir + "/" + label + ".png" });
const waitForQuota = async () => {
  await expect.poll(async () => (await overview()).archive_error, { timeout: 180000, intervals: [400, 700, 1000] })
    .toMatch(/Telemetry storage is full; recording is incomplete/);
  const result = await overview();
  expect(result.active_id).toBe(null);
  expect(result.max_bytes).toBe(record.quotaBytes);
  return result;
};
let step = "pair and watch the real archive fill";
try {
  await page.goto(operator);
  await page.getByLabel("Pairing code").fill(credential("pairing-code.txt"));
  await button(page, "Open Field Console").click();
  await expect(page.getByAltText("Robot camera view")).toBeVisible();

  await dashboard.goto(admin);
  await dashboard.getByLabel("Admin access code").fill(credential("admin-access-code.txt"));
  await button(dashboard, "Open administration").click();
  const module = dashboard.locator(".module-row").filter({ hasText: "psutil and MCAP" });
  await module.locator("summary").click();
  const first = await waitForQuota();
  const failed = first.sessions.find(s => !s.retained && s.status === "failed");
  assert.ok(failed?.id);
  const recorded = (await get("/api/telemetry/sessions/" + failed.id + "/records")).records.find(r => r.sha256);
  assert.ok(recorded?.frame_id);
  const img = "/api/telemetry/sessions/" + failed.id + "/image?frame_id=" + encodeURIComponent(recorded.frame_id);
  const readImage = async () => {
    const image = await context.request.get(operator + img);
    assert.ok(image.ok());
    return sha256(await image.body());
  };
  expect(await readImage()).toBe(recorded.sha256);
  const firstLive = await live();
  await expect.poll(async () => (await live()).current.camera.frame_id).not.toBe(firstLive.current.camera.frame_id);
  await stage("writer hit actual archive quota while Live advances", { failed, frame: recorded.frame_id, digest: recorded.sha256 });

  step = "retain the first archive through the Admin button";
  const retain = button(module, "Keep archive & start recording");
  await expect(retain).toBeVisible({ timeout: 10000 });
  await screenshot(dashboard, "01-archive-full");
  const retainedResponse = dashboard.waitForResponse(r => r.url() === admin + "/api/modules/telemetry/retain");
  await retain.click();
  expect((await retainedResponse).status()).toBe(200);
  const restarted = await overview();
  expect(restarted.active_id).toBeTruthy();
  expect(restarted.active_id).not.toBe(failed.id);
  expect(restarted.sessions.find(s => s.id === failed.id).retained).toBe(true);
  expect(await readImage()).toBe(recorded.sha256);
  await stage("retained original bytes and started a separate recording", { newId: restarted.active_id });

  step = "fill the second archive and retry with the retention slot occupied";
  const second = await waitForQuota();
  const paused = second.sessions.find(s => s.id === restarted.active_id);
  expect(paused?.status).toBe("failed");
  expect(second.sessions.find(s => s.id === failed.id).retained).toBe(true);
  expect(await readImage()).toBe(recorded.sha256);
  await expect(module).toContainText("The retained archive slot is occupied", { timeout: 10000 });
  await expect(retain).toHaveCount(0);
  const before = await live();
  const rejected = [];
  for (let index = 0; index < 2; index++) {
    const response = dashboard.waitForResponse(r => r.url() === admin + "/api/modules/telemetry/start");
    await button(module, "Start recording").click();
    const actual = await response;
    rejected.push({ status: actual.status(), body: await actual.json() });
    expect(actual.status()).toBe(409);
  }
  const after = await live();
  expect(after.stream_id).toBe(firstLive.stream_id);
  expect(after.live_error).toBe(null);
  await expect.poll(async () => (await live()).current.camera.frame_id).not.toBe(before.current.camera.frame_id);
  const final = await overview();
  expect(final.sessions.map(item => item.id)).toEqual(second.sessions.map(item => item.id));
  expect(await readImage()).toBe(recorded.sha256);
  await screenshot(dashboard, "02-second-archive-full");
  await stage("second quota remains bounded and two retry clicks preserve both recordings", {
    paused, unchangedImageDigest: await readImage(), rejected, streamId: after.stream_id,
  });
} catch (error) {
  record.failure = { step, message: String(error) };
  await screenshot(dashboard, "archive-failure").catch(() => {});
  await save();
  throw error;
} finally {
  await browser.close();
}
