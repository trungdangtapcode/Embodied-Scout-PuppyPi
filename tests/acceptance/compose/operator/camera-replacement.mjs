import { createHash } from "node:crypto";
import { writeFile } from "node:fs/promises";
import { chromium, expect } from "../../../../web/node_modules/@playwright/test/index.mjs";
import { artifacts, button, credential, operator } from "../browser.mjs";

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const page = await browser.newPage({ viewport: { width: 1040, height: 520 } });
const camera = page.getByRole("img", { name: "Robot camera view" });
const report = {};
const save = () => writeFile(artifacts + "/camera-replacement.json", JSON.stringify(report, null, 2) + "\n");
const state = async () => (await page.request.get(operator + "/api/state")).json();
const shot = name => page.screenshot({ path: artifacts + "/" + name + ".png" });
const cameraRequests = "**/api/frame.jpg?trigger=*";

await page.addInitScript(() => {
  window.cameraPaints = [];
  addEventListener("puppypi-camera-painted", event => window.cameraPaints.push(event.detail.frame_id));
});

async function viewport() {
  const value = await page.evaluate(() => {
    const image = [...document.querySelectorAll('.camera-image img[alt="Robot camera view"]')]
      .find(node => getComputedStyle(node).display !== "none");
    const frame = window.cameraPaints.at(-1);
    if (!image?.complete || !image.naturalWidth) {
      return { frame, url: image?.currentSrc, width: image?.naturalWidth ?? 0 };
    }
    const { naturalWidth: width, naturalHeight: height } = image;
    const canvas = document.createElement("canvas");
    Object.assign(canvas, { width, height });
    canvas.getContext("2d").drawImage(image, 0, 0);
    return { frame, url: image.currentSrc, width, height, pixels: canvas.toDataURL() };
  });
  const { pixels, ...identity } = value;
  return { ...identity, sha256: pixels ? createHash("sha256").update(pixels).digest("hex") : null };
}

let step = "pair and arm without commanding motion";
const fetchDamage = Promise.withResolvers();
const release = Promise.withResolvers();
const damaged = Promise.withResolvers();
let held = 0;
let enabled = false;
let selected = false;
await page.route(cameraRequests, async route => {
  try {
    if (!enabled) return await route.continue();
    held++;
    if (selected) {
      await release.promise;
      return await route.continue();
    }
    selected = true;
    await fetchDamage.promise;
    const response = await route.fetch();
    const original = await response.body();
    const headers = { ...response.headers() };
    delete headers["content-length"];
    await route.fulfill({ response, headers, body: Buffer.from("invalid test JPEG") });
    damaged.resolve({ status: response.status(), id: headers["x-frame-id"],
      capturedAt: headers["x-captured-at"], jpegSha256: createHash("sha256").update(original).digest("hex") });
  } catch (error) {
    if (enabled) damaged.resolve({ error: String(error) });
  }
});

try {
  await page.goto(operator);
  await page.getByLabel("Pairing code").fill(credential("pairing-code.txt"));
  await button(page, "Open Field Console").click();
  await button(page, "Drive").click();
  await expect(button(page, "Arm controls")).toBeEnabled({ timeout: 10000 });
  await expect.poll(async () => (await viewport()).sha256).toBeTruthy();
  await button(page, "Arm controls").click();
  await expect(button(page, "Disarm and stop")).toBeVisible();
  const armed = await state();
  expect(armed.control.armed).toBe(true);
  expect(armed.control.command.vx_cm_s).toBe(0);

  step = "hold camera deliveries and damage a newer Gazebo JPEG";
  enabled = true;
  await expect.poll(() => held).toBeGreaterThan(0);
  let old;
  await expect.poll(async () => {
    old = await viewport();
    const host = await state();
    return !!old.frame && !!old.sha256 && host.camera.frame_id !== old.frame && host.control.armed;
  }).toBe(true);
  report.before = old;
  fetchDamage.resolve();
  let fault;
  void damaged.promise.then(result => { fault = result; });
  await expect.poll(() => fault ?? null).not.toBeNull();
  expect(fault).toMatchObject({ status: 200, id: expect.any(String), jpegSha256: expect.any(String) });
  expect(fault.id).not.toBe(old.frame);
  const damageObservedAt = performance.now();
  report.damaged = fault;

  step = "inspect decoded camera and Drive after the error";
  let stopped;
  await expect.poll(async () => {
    stopped = await state();
    return !stopped.control.armed && stopped.control.stop_acknowledged &&
      stopped.control.last_ack_at !== armed.control.last_ack_at;
  }).toBe(true);
  const after = await viewport();
  report.after = { camera: after, zeroAcknowledgedAt: stopped.control.last_ack_at,
    armDisabled: await button(page, "Arm controls").isDisabled(), held };
  await save();
  await shot("damaged-replacement");
  expect(after).toMatchObject({ frame: old.frame, sha256: old.sha256, width: old.width });
  await expect(camera).toBeVisible();
  await expect(button(page, "Arm controls")).toBeDisabled();
  await expect(page.getByRole("alert").filter({ hasText: "CAMERA_DECODE_FAILED" })).toBeVisible();
  const minimumImageAge = () => (performance.now() - damageObservedAt) / 1000;
  await expect.poll(minimumImageAge).toBeGreaterThan(armed.camera.max_age_s);
  const stale = await viewport();
  report.stale = { camera: stale, minimumAgeSeconds: minimumImageAge(),
    hostLimitSeconds: armed.camera.max_age_s };
  expect(stale).toMatchObject({ frame: old.frame, sha256: old.sha256, width: old.width });
  await expect(camera).toBeVisible();
  await expect(button(page, "Arm controls")).toBeDisabled();
  expect(await page.evaluate(id => window.cameraPaints.includes(id), fault.id)).toBe(false);

  step = "resume real camera delivery";
  enabled = false;
  release.resolve();
  await expect(button(page, "Arm controls")).toBeEnabled({ timeout: 10000 });
  let recovered;
  await expect.poll(async () => {
    recovered = await viewport();
    return !!recovered.frame && !!recovered.sha256 && recovered.frame !== old.frame &&
      recovered.frame !== fault.id;
  }).toBe(true);
  expect(recovered.frame.split(":")[0]).toBe(old.frame.split(":")[0]);
  await expect(page.getByRole("alert").filter({ hasText: "CAMERA_DECODE_FAILED" })).toHaveCount(0);
  expect((await state()).control.armed).toBe(false);
  report.recovered = recovered;
  await shot("camera-recovered");
} catch (error) {
  report.failure = { step, message: String(error) };
  await shot("camera-replacement-failure").catch(() => {});
  throw error;
} finally {
  enabled = false;
  fetchDamage.resolve();
  release.resolve();
  await save();
  await browser.close();
}
