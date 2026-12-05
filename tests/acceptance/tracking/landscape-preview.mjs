import { mkdir, readFile, writeFile } from "node:fs/promises";
import { setTimeout as wait } from "node:timers/promises";
import { chromium, expect } from "../../../web/node_modules/@playwright/test/index.mjs";
import { pinTarget, targetBoxFromEnvironment, toSourceBox } from "./target-preview.mjs";

const env = process.env;
const base = env.PUPPYPI_HANDOFF_URL;
const output = env.PUPPYPI_HANDOFF_RUN;
const targetBox = targetBoxFromEnvironment();
if (new URL(base).hostname !== "127.0.0.1" || !output) {
  throw new Error("A loopback Scout and isolated output are required.");
}

await mkdir(output, { recursive: true });
const browser = await chromium.launch({ args: ["--disable-gpu"] });
const context = await browser.newContext({ viewport: { width: 667, height: 375 }, hasTouch: true });
const page = await context.newPage();
const touch = await context.newCDPSession(page);
const report = { stages: [], findings: [], errors: [] };
page.on("pageerror", error => report.errors.push(error.message));
await page.addInitScript(() => {
  window.operatorInput = [];
  for (const type of ["pointerdown", "pointerup", "pointercancel", "click"]) {
    document.addEventListener(type, event => {
      const element = event.target instanceof Element ? event.target : null;
      const button = element?.closest("button");
      if (window.operatorInput.length < 80) {
        window.operatorInput.push({
          type,
          pointer: event.pointerType,
          button: button?.getAttribute("aria-label") || button?.textContent.trim(),
          target: element?.localName,
          x: event.clientX,
          y: event.clientY,
        });
      }
    }, true);
  }
});
const button = name => page.getByRole("button", { name, exact: true });
const approve = button("Track this object");
const preview = button("Preview model mask");
const frozen = page.getByRole("img", { name: "Frozen target selection image", exact: true });
const candidates = page.getByRole("button", { name: /^Mask candidate \d+$/ });
const shot = name => page.screenshot({ path: output + "/" + name + ".png" });

async function read(path) {
  const response = await context.request.get(base + "/api" + path, { timeout: 5000 });
  try {
    expect(response.status()).toBe(200);
    return await response.json();
  } finally {
    await response.dispose();
  }
}

function postResult(path) {
  return page.waitForResponse(
    r => r.request().method() === "POST" && r.url() === base + "/api" + path,
    { timeout: 8000 },
  );
}

async function touchBox(box) {
  const [start, end] = await frozen.evaluate((svg, [left, top, right, bottom]) => {
    const transform = svg.getScreenCTM();
    return [[left, top], [right, bottom]].map(([x, y]) => {
      const point = new DOMPoint(x, y).matrixTransform(transform);
      return { x: point.x, y: point.y };
    });
  }, box);
  await touch.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: [start] });
  // Model a deliberate drawing gesture. An instantaneous jump is classified
  // differently by Chromium and suppressed the first tap even on a plain page.
  const steps = 10;
  for (let step = 1; step <= steps; step++) {
    await wait(24);
    const fraction = step / steps;
    await touch.send("Input.dispatchTouchEvent", {
      type: "touchMove",
      touchPoints: [{
        x: start.x + fraction * (end.x - start.x),
        y: start.y + fraction * (end.y - start.y),
      }],
    });
  }
  await touch.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
}

async function inspectControl(name, locator) {
  const geometry = await locator.evaluate(element => {
    const { x, y, width, height } = element.getBoundingClientRect();
    const center = document.elementFromPoint(x + width / 2, y + height / 2);
    return { x, y, width, height, receives_input: element.contains(center) };
  });
  try {
    await expect(locator).toBeInViewport({ ratio: 0.99, timeout: 300 });
    expect(geometry.receives_input && geometry.height >= 44).toBe(true);
  } catch {
    report.findings.push({ stage: step, name, geometry, viewport: page.viewportSize() });
  }
  return geometry;
}

let step = "open Observe and verify the native CPU tracking worker";
async function previewAt(size, name) {
  await page.setViewportSize(size);
  step = name + ": pin the displayed Gazebo frame";
  if (report.stages.length) await button("New target").tap();
  const selection = await pinTarget(page, base);
  const sessionPath = "/tracking/sessions/" + selection.id;
  const trial = { name, anchor: selection.anchor, size };
  report.stages.push(trial);

  step = name + ": draw the target with touch and request the original SAM model";
  await expect(frozen).toBeVisible();
  await expect(approve).toBeDisabled();
  await button("Draw box").tap();
  const box = toSourceBox(targetBox, selection.anchor);
  await touchBox(box);
  await expect(preview).toBeEnabled();
  await inspectControl("Preview model mask", preview);
  await shot(name + "-prompt");
  const promptResponse = postResult(sessionPath + "/prompts");
  await preview.tap();
  const prompt = await promptResponse;
  expect(prompt.status()).toBe(202);
  trial.prompt = prompt.request().postDataJSON();
  trial.prompt.box.forEach((actual, index) => expect(Math.abs(actual - box[index])).toBeLessThan(3));
  await expect(approve).toBeEnabled({ timeout: 15000 });
  const review = await read(sessionPath);
  expect(review.anchor.frame_id).toBe(selection.anchor.frame_id);
  expect(review.preview.candidates.length).toBeGreaterThan(1);
  trial.preview = review.preview;

  step = name + ": review the whole fitted image and model controls";
  await expect(frozen).toBeInViewport({ ratio: 0.99 });
  trial.image = await frozen.boundingBox();
  expect(trial.image.height).toBeGreaterThan(150);
  expect(trial.image.width / trial.image.height).toBeCloseTo(selection.anchor.width / selection.anchor.height, 2);
  trial.controls = {
    preview: await inspectControl("Preview model mask", preview),
    approve: await inspectControl("Track this object", approve),
    candidates: [],
  };
  for (const option of await candidates.all()) {
    trial.controls.candidates.push(await inspectControl(await option.getAttribute("aria-label"), option));
  }
  await shot(name + "-review");
  return { trial, review, sessionPath };
}

async function approveAlternate({ trial, review, sessionPath }) {
  step = trial.name + ": approve the reviewed alternate candidate";
  const chosen = review.preview.candidates.findIndex((_, index) => index !== review.preview.selected);
  const candidate = button("Mask candidate " + (chosen + 1));
  await candidate.tap();
  await expect(candidate).toHaveAttribute("aria-pressed", "true");
  await expect(approve).toBeEnabled();
  await shot(trial.name + "-alternate-mask");
  const startResponse = postResult(sessionPath + "/start");
  await approve.tap();
  const started = await startResponse;
  expect(started.status()).toBe(202);
  trial.approval = started.request().postDataJSON();
  expect(trial.approval).toMatchObject({ candidate: chosen, revision: review.revision });
  return chosen;
}

async function verifyInitializationAndStop(run, chosen) {
  const { trial, review, sessionPath } = run;
  step = trial.name + ": verify Cutie initialization and stop from Scout";
  await expect.poll(async () => {
    const tracking = await read(sessionPath);
    trial.seed = tracking.observations.find(o => o.observation_state === "initialization_only");
    trial.approved = tracking.preview;
    return trial.seed?.frame_id;
  }, { timeout: 8000, intervals: [50, 100, 200] }).toBe(trial.anchor.frame_id);
  expect(trial.seed.source).toBe("actual_original_cutie_inference");
  expect(trial.seed.image_sha).toBe(trial.anchor.image_sha);
  expect(trial.approved.selected).toBe(chosen);
  expect(trial.approved.candidates[chosen].mask_sha).toBe(review.preview.candidates[chosen].mask_sha);
  const stopped = postResult(sessionPath + "/stop");
  await button("Stop tracking").tap();
  expect((await stopped).ok()).toBe(true);
  await expect.poll(async () => (await read(sessionPath)).status).toBe("stopped");
  trial.end = "stopped";
}

try {
  const paired = await context.request.post(base + "/api/session", {
    data: { token: (await readFile(env.PUPPYPI_HANDOFF_PAIRING_FILE, "utf8")).trim() },
  });
  expect(paired.ok()).toBe(true);
  await page.goto(base);
  expect((await read("/state")).mode).toBe("simulation");
  await expect.poll(async () => {
    const tracking = await read("/tracking");
    return tracking.worker?.alive && tracking.profile_version === 3 && tracking.device === "cpu";
  }, { timeout: 20000 }).toBe(true);
  await button("Observe").tap();
  await button("Track target").tap();

  for (const size of [{ width: 667, height: 375 }, { width: 900, height: 420 }]) {
    const run = await previewAt(size, `landscape-${size.width}`);
    const chosen = await approveAlternate(run);
    await verifyInitializationAndStop(run, chosen);
  }

  const delayed = await previewAt({ width: 667, height: 375 }, "delayed-review");
  const { trial, review, sessionPath } = delayed;
  step = "let the camera advance past the initial gap while reviewing the frozen image";
  const limit = review.temporal_contract.initial_gap_s;
  await expect.poll(async () => {
    const camera = (await read("/state")).camera;
    return camera.fresh && Date.parse(camera.captured_at) - trial.anchor.capture_unix_ms > limit * 1000 + 250;
  }, { timeout: 8000 }).toBe(true);
  await approveAlternate(delayed);
  step = "verify the measured initial gap and visible recovery";
  await expect.poll(async () => {
    trial.terminal = await read(sessionPath);
    return trial.terminal.error_code;
  }).toBe("TRACKING_INITIAL_GAP");
  const gap = trial.terminal.frame_gap;
  expect(gap).toMatchObject({ phase: "handoff", reason: "source_gap", limit_s: limit });
  expect(gap.observed_s).toBeGreaterThan(limit);
  const alert = page.getByRole("alert").filter({ hasText: "TRACKING_INITIAL_GAP" });
  await expect(alert).toContainText(`${Math.round(gap.observed_s * 1000)} ms`);
  await expect(alert).toContainText(`${Math.round(limit * 1000)} ms`);
  await inspectControl("New target", button("New target"));
  await shot("delayed-review-gap");

  const end = await read("/state");
  expect(end.control.armed).toBe(false);
  expect(end.control.stop_acknowledged).toBe(true);
  report.end = { tracking: "failed_with_measured_initial_gap", armed: false, zero_acknowledged: true };
  expect(report.errors).toHaveLength(0);
  step = "check all landscape controls and touch targets";
  expect(report.findings).toHaveLength(0);
} catch (error) {
  report.failure = { step, message: String(error) };
  await shot("failure").catch(() => {});
  throw error;
} finally {
  try {
    report.input = await page.evaluate(() => window.operatorInput).catch(() => []);
    await writeFile(output + "/landscape-preview.json", JSON.stringify(report, null, 2) + "\n");
  } finally {
    await browser.close();
  }
}
