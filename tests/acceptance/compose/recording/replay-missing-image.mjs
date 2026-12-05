import { createHash } from "node:crypto";
import { writeFile } from "node:fs/promises";
import { join } from "node:path";
import { chromium, expect } from "../../../../web/node_modules/@playwright/test/index.mjs";
import { setRecordedSampleImage } from "../../common/recorded-sample.mjs";
import { renderedJpegDigest } from "../../common/rendered-jpeg.mjs";
import { artifacts, button, credential, env, operator, simulator } from "../browser.mjs";

if (env.SCOUT_DATA_DIR !== join(artifacts, "evidence")) {
  throw new Error("The missing-image charter requires its disposable recording database.");
}
const browser = await chromium.launch({ args: ["--disable-gpu"] });
const context = await browser.newContext({ viewport: { width: 1200, height: 720 } });
const page = await context.newPage();
page.setDefaultTimeout(9000);
const tools = page.getByRole("dialog", { name: "Camera tools" });
const slider = page.getByLabel("Replay sample");
const rendered = page.getByAltText("Recorded source frame");
const run = {};
const save = () => writeFile(join(artifacts, "replay-missing-image-results.json"), JSON.stringify(run, null, 2) + "\n");
const photo = name => page.screenshot({ path: join(artifacts, name + ".png") });
const digest = data => createHash("sha256").update(data).digest("hex");

async function get(path, kind = "json") {
  const response = await context.request.get(operator + "/api" + path);
  try {
    expect(response.status()).toBe(200);
    return await response[kind]();
  } finally {
    await response.dispose();
  }
}

async function countBluePixels(jpeg) {
  return page.evaluate(async base64 => {
    const image = new Image();
    image.src = "data:image/jpeg;base64," + base64;
    await image.decode();
    const canvas = document.createElement("canvas");
    canvas.width = image.naturalWidth;
    canvas.height = image.naturalHeight;
    const ctx = canvas.getContext("2d");
    ctx.drawImage(image, 0, 0);
    const { data } = ctx.getImageData(0, 0, canvas.width, canvas.height);
    let bluePixels = 0;
    for (let index = 0; index < data.length; index += 4) {
      const blue = data[index + 2];
      if (blue > 50 && blue > data[index] * 1.5 && blue > data[index + 1] * 1.5) bluePixels++;
    }
    return bluePixels;
  }, jpeg.toString("base64"));
}

function setSampleBlob(action, id, frame, sha, file) {
  setRecordedSampleImage({
    store: env.SCOUT_DATA_DIR, action, id, ordinal: frame.ordinal, frameId: frame.frame_id, sha, source: file,
  });
}

let step = "record actual source images and finish";
let removed = false;
let recording;
let target;
let targetSha;
let restoreCapture;
const releaseDetail = Promise.withResolvers();
const detailHeld = Promise.withResolvers();
const detailReleased = Promise.withResolvers();
const releaseImage = Promise.withResolvers();
const source = join(artifacts, "original-source.jpg");
try {
  await page.goto(operator);
  await page.getByLabel("Pairing code").fill(credential("pairing-code.txt"));
  await page.getByLabel("Pairing code").press("Enter");
  await button(page, "Drive").click();
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
  await button(page, "Camera tools").click();
  const posted = page.waitForResponse(r => r.url() === operator + "/api/recordings" && r.request().method() === "POST");
  await button(tools, "Record session").click();
  const response = await posted;
  expect(response.status()).toBe(201);
  recording = "/recordings/" + (await response.json()).id;
  await expect.poll(async () => (await get(recording)).samples.filter(row => row.has_image).length).toBeGreaterThan(4);

  step = "record a visible scene change while Scout remains disarmed";
  expect((await get("/state")).control.armed).toBe(false);
  const beforeChange = (await get(recording)).samples.filter(row => row.has_image).at(-1);
  const beforeJPEG = await get(recording + "/frames/" + beforeChange.ordinal, "body");
  const beforeChangeSha = digest(beforeJPEG);
  const beforeBlue = await countBluePixels(beforeJPEG);
  expect(beforeBlue).toBeGreaterThan(0);
  // Require the visible region to disappear while tolerating isolated JPEG pixels.
  const residualBlueLimit = Math.floor(beforeBlue / 100);
  const model = "blue_cube";
  const changedScene = simulator("exec", "-T", "gazebo", "/bin/bash", "-c",
    'source /opt/ros/noetic/setup.bash && exec timeout 8s rosservice call /gazebo/delete_model "$1"',
    "delete-model", JSON.stringify({ model_name: model }));
  expect(changedScene).toMatch(/success: True/);
  run.sceneChange = { model, response: changedScene.trim(), beforeFrame: beforeChange.frame_id,
    beforeChangeSha, beforeBlue, residualBlueLimit };
  await expect.poll(async () => {
    const latest = (await get(recording)).samples.filter(row => row.has_image).at(-1);
    if (latest.ordinal <= beforeChange.ordinal) return beforeBlue;
    return countBluePixels(await get(recording + "/frames/" + latest.ordinal, "body"));
  }, { timeout: 8000 }).toBeLessThanOrEqual(residualBlueLimit);
  await button(tools, "Finish recording").click();
  await expect.poll(async () => (await get(recording)).status).toBe("completed");
  await page.keyboard.press("Escape");

  step = "preserve neighboring distinct source frames and remove one JPEG";
  const detail = await get(recording);
  const laterRows = detail.samples.filter(row => row.has_image && row.ordinal > beforeChange.ordinal);
  let previous = beforeChange;
  let precedingSha = beforeChangeSha;
  let precedingBlue = beforeBlue;
  let targetBlue;
  for (const candidate of laterRows) {
    const bytes = await get(recording + "/frames/" + candidate.ordinal, "body");
    const blue = await countBluePixels(bytes);
    const sha = digest(bytes);
    if (blue <= residualBlueLimit) {
      expect(precedingBlue).toBeGreaterThan(residualBlueLimit);
      expect(candidate.frame_id).not.toBe(previous.frame_id);
      expect(sha).not.toBe(precedingSha);
      target = candidate;
      targetSha = sha;
      targetBlue = blue;
      await writeFile(source, bytes);
      break;
    }
    previous = candidate;
    precedingSha = sha;
    precedingBlue = blue;
  }
  expect(target, "The real recording needs two visually distinct adjacent source images.").toBeTruthy();
  const metadataSha = digest(await get(recording + "/export", "body"));
  setSampleBlob("remove", detail.id, target, targetSha, source);
  removed = true;
  run.before = { recording: detail.id, previousFrame: previous.frame_id, targetFrame: target.frame_id,
    precedingSha, targetSha, metadataSha, precedingBlue, targetBlue };
  await save();

  step = "select the missing frame through Replay without changing its identity";
  await button(page, "Replay").click();
  await expect(slider).toBeVisible();
  const requested = page.waitForResponse(r => r.url() === operator + "/api" + recording + "/frames/" + target.ordinal);
  await slider.fill(String(target.ordinal));
  const missing = await requested;
  await expect(page.getByText(target.frame_id, { exact: false })).toBeVisible();
  run.missing = { status: missing.status() };
  await save();
  const missingAtHost = await context.request.get(operator + "/api" + recording + "/frames/" + target.ordinal, { timeout: 5000 });
  try {
    expect(missingAtHost.status()).toBe(404);
    run.missing.response = await missingAtHost.json();
  } finally {
    await missingAtHost.dispose();
  }
  await photo("missing-source");
  await save();
  expect(run.missing.status).toBe(404);
  expect(run.missing.response.error.code).toBe("RECORDING_IMAGE_NOT_FOUND");
  await expect(page.getByText("This sample’s source image is unavailable.")).toBeVisible();
  await expect(rendered).toHaveCount(0);

  step = "return to a valid frame, restore the source and retry in place";
  await slider.fill(String(previous.ordinal));
  await expect.poll(() => rendered.evaluate(image => image.naturalWidth)).toBeGreaterThan(0);
  expect(digest(await get(recording + "/frames/" + previous.ordinal, "body"))).toBe(precedingSha);
  await slider.fill(String(target.ordinal));
  const unavailable = page.getByText("This sample’s source image is unavailable.", { exact: true });
  await expect(unavailable).toBeVisible();
  run.missing.retryVisible = await button(page, "Retry image").isVisible();
  await save();
  await page.evaluate(() => { document.documentElement.dataset.replayRetry = "same-document"; });
  setSampleBlob("restore", detail.id, target, targetSha, source);
  removed = false;
  await expect(button(page, "Retry image")).toBeVisible();
  const [sourceReply] = await Promise.all([
    page.waitForResponse(r => r.url() === operator + "/api" + recording + "/frames/" + target.ordinal),
    button(page, "Retry image").click(),
  ]);
  expect(sourceReply.status()).toBe(200);
  await expect(rendered).toHaveAttribute("data-source-url", "/api" + recording + "/frames/" + target.ordinal);
  const restoredSha = await renderedJpegDigest(rendered);
  expect(restoredSha).toBe(targetSha);
  await expect(slider).toHaveValue(String(target.ordinal));
  await expect(page.locator("html")).toHaveAttribute("data-replay-retry", "same-document");
  expect(digest(await get(recording + "/frames/" + target.ordinal, "body"))).toBe(targetSha);
  expect(digest(await get(recording + "/export", "body"))).toBe(metadataSha);
  expect((await get("/state")).control.armed).toBe(false);
  run.recovered = { restoredSha, metadataSha, status: sourceReply.status(), ordinal: target.ordinal };
  await photo("restored-source");
  await save();

  step = "hold one genuine Replay detail response and observe the loading state";
  await button(page, "Drive").click();
  const detailUrl = operator + "/api" + recording;
  let detailStartedAt;
  await page.route(detailUrl, async route => {
    detailStartedAt = performance.now();
    let upstream;
    try {
      upstream = await route.fetch({ timeout: 5000 });
      const body = await upstream.json();
      detailHeld.resolve({ status: upstream.status(), id: body.id, sampleCount: body.samples.length });
      await releaseDetail.promise;
      await route.fulfill({ response: upstream });
      detailReleased.resolve("released");
    } catch (error) {
      detailHeld.reject(error);
      detailReleased.resolve("request no longer awaiting delivery");
    } finally {
      await upstream?.dispose();
    }
  }, { times: 1 });
  const earlyResponse = page.waitForResponse(response => response.url() === detailUrl, { timeout: 7000 })
    .then(() => { throw new Error("Replay details arrived before the response gate."); });
  await button(page, "Replay").click();
  const withheld = await Promise.race([detailHeld.promise, earlyResponse]);
  expect(withheld).toEqual({ status: 200, id: detail.id, sampleCount: detail.samples.length });
  const panel = page.locator(".replay-detail");
  run.detailStall = {
    withheld,
    initialText: await panel.innerText(),
    selected: await page.locator('.replay-list button[aria-pressed="true"]').count(),
  };
  await save();
  step = "observe the request deadline and retry the same selected recording";
  await expect(panel.getByRole("status")).toContainText("Loading recording…", { timeout: 2000 });
  await expect(panel.getByRole("alert")).toContainText("Recording details timed out.", { timeout: 7000 });
  run.detailStall.timeoutMs = Math.round(performance.now() - detailStartedAt);
  await expect(rendered).toHaveCount(0);
  const [retried] = await Promise.all([
    page.waitForResponse(response => response.url() === detailUrl),
    button(panel, "Retry recording").click(),
  ]);
  expect(retried.status()).toBe(200);
  expect((await retried.json()).id).toBe(detail.id);
  await slider.fill(String(target.ordinal));
  await expect.poll(() => rendered.evaluate(image => image.naturalWidth)).toBeGreaterThan(0);
  await expect(panel.getByRole("alert")).toHaveCount(0);
  releaseDetail.resolve();
  run.detailStall.oldResponse = await detailReleased.promise;
  await expect(slider).toHaveValue(String(target.ordinal));
  await expect(rendered).toHaveAttribute("data-source-url", "/api" + recording + "/frames/" + target.ordinal);
  run.detailStall.recoveredJpegSha = digest(await get(recording + "/frames/" + target.ordinal, "body"));
  run.detailStall.recoveredMetadataSha = digest(await get(recording + "/export", "body"));
  expect(run.detailStall.recoveredJpegSha).toBe(targetSha);
  expect(run.detailStall.recoveredMetadataSha).toBe(metadataSha);
  await photo("retried-recording");
  await save();

  step = "hold a source image during playback and retry without skipping samples";
  const previousPath = recording + "/frames/" + previous.ordinal;
  const imageHeld = Promise.withResolvers();
  const imageReleased = Promise.withResolvers();
  await page.route(operator + "/api" + previousPath, async route => {
    let upstream;
    try {
      upstream = await route.fetch({ timeout: 5000 });
      imageHeld.resolve({ status: upstream.status(), jpegSha: digest(await upstream.body()) });
      await releaseImage.promise;
      await route.fulfill({ response: upstream });
      imageReleased.resolve("released");
    } catch (error) {
      imageHeld.reject(error);
      imageReleased.resolve("request no longer awaiting delivery");
    } finally {
      await upstream?.dispose();
    }
  }, { times: 1 });
  const playbackStarted = performance.now();
  await slider.fill(String(previous.ordinal));
  const withheldImage = await imageHeld.promise;
  expect(withheldImage).toEqual({ status: 200, jpegSha: precedingSha });
  await button(page, "Play replay").click();
  await expect(page.getByText("Loading recorded image…", { exact: true })).toBeVisible();
  await expect(page.getByText("Recorded image timed out.", { exact: true })).toBeVisible({ timeout: 7000 });
  await expect(slider).toHaveValue(String(previous.ordinal));
  await expect(button(page, "Play replay")).toBeDisabled();
  const imageTimeoutMs = Math.round(performance.now() - playbackStarted);
  const [retryImage] = await Promise.all([
    page.waitForResponse(r => r.url() === operator + "/api" + previousPath),
    button(page, "Retry image").click(),
  ]);
  expect(retryImage.status()).toBe(200);
  await expect(rendered).toHaveAttribute("data-source-url", "/api" + previousPath);
  expect(await renderedJpegDigest(rendered)).toBe(precedingSha);
  await slider.fill(String(target.ordinal));
  await expect(rendered).toHaveAttribute("data-source-url", "/api" + recording + "/frames/" + target.ordinal);
  releaseImage.resolve();
  const oldImage = await imageReleased.promise;
  await expect(slider).toHaveValue(String(target.ordinal));
  await expect(rendered).toHaveAttribute("data-source-url", "/api" + recording + "/frames/" + target.ordinal);
  run.imageStall = { withheldImage, imageTimeoutMs, oldImage, stayedAtSample: target.ordinal };
  await photo("retried-source-playback");
  await save();

  step = "block Capture handoffs until its original JPEG decodes";
  await button(page, "Drive").click();
  await button(page, "Camera tools").click();
  const [captureReply] = await Promise.all([
    page.waitForResponse(r => r.url() === operator + "/api/captures" && r.request().method() === "POST"),
    button(tools, "Capture").click(),
  ]);
  expect(captureReply.status()).toBe(201);
  const capture = await captureReply.json();
  await expect(tools).toHaveCount(0);
  const captureEndpoint = "/recordings/" + capture.id + "/frames/0";
  const captureBlob = await get(captureEndpoint, "body");
  const captureSha = digest(captureBlob);
  const captureFile = join(artifacts, "original-capture.jpg");
  await writeFile(captureFile, captureBlob);
  const captureFrame = { ordinal: 0, frame_id: capture.frame_id };
  setSampleBlob("remove", capture.id, captureFrame, captureSha, captureFile);
  restoreCapture = () => setSampleBlob("restore", capture.id, captureFrame, captureSha, captureFile);
  const [noCapture] = await Promise.all([
    page.waitForResponse(r => r.url() === operator + "/api" + captureEndpoint),
    button(page, "Replay").click(),
  ]);
  expect(noCapture.status()).toBe(404);
  await expect(unavailable).toBeVisible();
  await expect(button(page, "Use capture in memory")).toBeDisabled();
  await expect(button(page, "Register object from capture")).toBeDisabled();
  await expect(page.getByRole("link", { name: "Export metadata" })).toHaveAttribute(
    "href", "/api/recordings/" + capture.id + "/export");
  await photo("missing-capture-handoff");
  restoreCapture();
  restoreCapture = null;
  await button(page, "Retry image").click();
  await expect(button(page, "Use capture in memory")).toBeEnabled();
  await expect(button(page, "Register object from capture")).toBeEnabled();
  await button(page, "Use capture in memory").click();
  const memory = page.getByAltText("Selected recorded capture");
  await expect(memory).toHaveAttribute("data-source-url", "/api" + captureEndpoint);
  await expect.poll(() => memory.evaluate(img => img.naturalWidth)).toBeGreaterThan(0);
  const memorySha = await renderedJpegDigest(memory);
  expect(memorySha).toBe(captureSha);
  expect((await get("/state")).control.armed).toBe(false);
  run.captureHandoff = { capture, missingStatus: noCapture.status(), captureSha, memorySha };
  await save();
} catch (error) {
  run.failure = { step, message: String(error) };
  await photo("replay-missing-image-failure").catch(() => {});
  await save();
  throw error;
} finally {
  releaseDetail.resolve();
  releaseImage.resolve();
  if (removed) setSampleBlob("restore", recording.split("/").at(-1), target, targetSha, source);
  restoreCapture?.();
  await browser.close();
}
