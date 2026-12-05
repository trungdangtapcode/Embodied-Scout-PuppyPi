import assert from "node:assert/strict";
import { readFile, rename, writeFile } from "node:fs/promises";
import { chromium, expect } from "../../web/node_modules/@playwright/test/index.mjs";
import { renderedJpegDigest } from "../acceptance/common/rendered-jpeg.mjs";

const [run, url, journey, screenshot, snapshotId, snapshotDigest] = process.argv.slice(2);
const code = (await readFile(run + "/pairing-code.txt", "utf8")).trim();
const browser = await chromium.launch({ args: ["--disable-gpu"] });
const viewport = journey === "capture" ? { width: 1200, height: 720 } : { width: 900, height: 420 };
const context = await browser.newContext({ viewport });
const page = await context.newPage();
page.setDefaultTimeout(6000);
const button = name => page.getByRole("button", { name, exact: true });
const state = async () => (await context.request.get(url + "/api/state", { timeout: 3000 })).json();

async function capture() {
  await button("Camera tools").click();
  const shutter = page.getByRole("dialog", { name: "Camera tools", exact: true })
    .getByRole("button", { name: "Capture", exact: true });
  await expect(shutter).toBeEnabled();
  const [response] = await Promise.all([
    page.waitForResponse(r => r.url() === url + "/api/captures" && r.request().method() === "POST"),
    shutter.click(),
  ]);
  assert.equal(response.status(), 201);
  const result = await response.json();
  assert(result.id && result.frame_id);
  await expect(page.getByRole("status").filter({ hasText: /^Saved capture$/ })).toHaveCount(1);
  return result;
}

async function beginForward() {
  await page.getByRole("slider", { name: "Joystick speed" }).fill("16");
  const original = await state();
  assert.equal(original.simulation.backend_status.callback, "VelocityAutogaitFun");
  assert.equal(original.control.armed, false);
  const before = original.telemetry.measured_pose;
  assert(before.fresh);
  await button("Arm controls").click();
  const forward = button("Forward");
  await expect(forward).toBeEnabled();
  await forward.hover();
  await page.mouse.down();
  const pressedAt = performance.now();
  await expect.poll(async () => (await state()).control.command.vx_cm_s, {
    timeout: 850, intervals: [30, 50],
  }).toBe(16);
  return { before, pressedAt };
}

async function interruptedUse() {
  await button("Camera tools").click();
  const [response] = await Promise.all([
    page.waitForResponse(r => r.url() === url + "/api/recordings" && r.request().method() === "POST"),
    button("Record session").click(),
  ]);
  assert.equal(response.status(), 201);
  const { id } = await response.json();
  await expect(button("Finish recording")).toBeVisible();
  await button("Close").click();
  await beginForward();
  const active = await state();
  assert.equal(active.control.command.vx_cm_s, 16);
  assert.equal(active.control.armed, true);
  const overview = await (await context.request.get(url + "/api/recordings")).json();
  assert.equal(overview.active_id, id);
  await writeFile(snapshotId + ".tmp", JSON.stringify({ id, vx_cm_s: active.control.command.vx_cm_s }));
  await rename(snapshotId + ".tmp", snapshotId);
  await expect.poll(async () => {
    try {
      return (await context.request.get(url + "/api/health", { timeout: 500 })).ok();
    } catch {
      return false;
    }
  }, { timeout: 18000 }).toBe(false);
  await expect(button("Forward")).toBeDisabled();
  return { id, displayed_controls_locked_after_disconnect: true };
}

async function driveAndReplay() {
  const { before, pressedAt } = await beginForward();
  await page.waitForTimeout(Math.max(0, 800 - (performance.now() - pressedAt)));
  await page.mouse.up();
  await expect.poll(async () => (await state()).control.command.vx_cm_s, { timeout: 2000 }).toBe(0);
  await button("STOP").click();
  await expect.poll(async () => {
    const { control } = await state();
    return !control.armed && control.stop_acknowledged;
  }, { timeout: 5000 }).toBe(true);
  const final = await state();
  const after = final.telemetry.measured_pose;
  assert(after.fresh);
  const forwardCm = 100 * ((after.pose.x_m - before.pose.x_m) * Math.cos(before.pose.yaw_rad)
    + (after.pose.y_m - before.pose.y_m) * Math.sin(before.pose.yaw_rad));
  assert(forwardCm > 0.5);
  assert.equal(final.simulation.fault, null);
  await page.screenshot({ path: screenshot.replace(/\.png$/, "-stop.png") });

  const result = { forward_cm: forwardCm, stop_acknowledged: final.control.stop_acknowledged,
    armed: final.control.armed };
  if (!snapshotId) return result;
  await button("Replay").click();
  await page.locator(".replay-list").getByRole("button", { name: /^Capture/ }).click();
  const frame = page.getByAltText("Recorded source frame");
  await expect(frame).toHaveAttribute("data-source-url", `/api/recordings/${snapshotId}/frames/0`);
  const jpegDigest = await renderedJpegDigest(frame);
  assert.equal(jpegDigest, snapshotDigest, "Replay must render the original captured JPEG");
  await expect(page.getByRole("heading", { name: "Replay · no motion commands" })).toBeVisible();
  assert.equal((await state()).control.armed, false);
  return { ...result, replayed_snapshot_id: snapshotId, replayed_jpeg_sha256: jpegDigest };
}

try {
  await page.goto(url);
  await page.getByLabel("Pairing code").fill(code);
  await button("Open Field Console").click();
  await button("Drive").click();
  await expect(button("Arm controls")).toBeEnabled({ timeout: 18000 });
  const result = journey === "capture" ? await capture()
    : journey === "interrupt" ? await interruptedUse() : await driveAndReplay();
  await page.screenshot({ path: screenshot });
  console.log(JSON.stringify(result));
} catch (error) {
  await page.mouse.up().catch(() => {});
  await page.screenshot({ path: screenshot.replace(/\.png$/, "-failure.png") }).catch(() => {});
  const details = await state().catch(() => null);
  if (details) {
    const { challenge, diagnostic_connection_id, ...control } = details.control;
    console.error(JSON.stringify({ control, simulation_fault: details.simulation.fault }));
  }
  throw error;
} finally {
  await page.mouse.up().catch(() => {});
  await context.request.post(url + "/api/stop", { timeout: 2000 }).catch(() => {});
  await browser.close();
}
