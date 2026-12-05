import { readFile, rename, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { chromium, expect } from "../../../web/node_modules/@playwright/test/index.mjs";
import { hitTarget } from "../common/hit-target.mjs";

const [, , artifacts, port, pairingFile, journey] = process.argv;
const base = `http://127.0.0.1:${port}`;
const browser = await chromium.launch({ args: ["--disable-gpu"] });
const page = await browser.newPage({ viewport: { width: 900, height: 420 }, hasTouch: true });
const button = name => page.getByRole("button", { name, exact: true });
const report = {};
let step = "pair and open live Observe";
let conflictStatus;
await page.addInitScript(() => {
  window.cameraPaints = [];
  addEventListener("puppypi-camera-painted", (event) => {
    window.cameraPaints.push(event.detail.frame_id);
    if (window.cameraPaints.length > 64) window.cameraPaints.shift();
  });
});
page.on("websocket", (socket) => socket.on("framereceived", ({ payload }) => {
  const event = JSON.parse(String(payload));
  if (event.type === "status" && event.error === "CAMERA_SOURCE_CONFLICT") {
    conflictStatus = { frame_id: event.camera.frame_id, connected: event.connected, error: event.error };
  }
}));

async function status() {
  const response = await page.request.get(base + "/api/state", { timeout: 2000 });
  try {
    expect(response.ok()).toBe(true);
    const { connected, error, camera, control } = await response.json();
    return { connected, error, camera, armed: control.armed, motion_enabled: control.enabled };
  } finally {
    await response.dispose();
  }
}

async function phase(name) {
  const target = join(artifacts, "camera-source-phase.txt");
  const pending = target + ".next";
  await writeFile(pending, name + "\n");
  await rename(pending, target);
}

async function wire(name) {
  const text = await readFile(join(artifacts, "camera-source-relay.jsonl"), "utf8").catch(error => {
    if (error.code !== "ENOENT") throw error;
    return "";
  });
  return text.split("\n").slice(0, -1).map(line => JSON.parse(line)).filter(row => row.phase === name);
}

async function directCapture(frameId) {
  const response = await page.request.post(base + "/api/captures", { data: { frame_id: frameId } });
  try {
    return { status: response.status(), body: await response.json() };
  } finally {
    await response.dispose();
  }
}

async function api(path) {
  const response = await page.request.get(base + path, { timeout: 2000 });
  try {
    expect(response.ok()).toBe(true);
    return await response.json();
  } finally {
    await response.dispose();
  }
}

async function visionWindowJourney() {
  const panel = page.getByRole("region", { name: "Learned visual perception", exact: true });
  const analyze = panel.getByRole("button", { name: "Analyze camera window", exact: true });
  const painted = () => page.evaluate(() => window.cameraPaints.at(-1));
  const reference = "Gazebo room reference";
  const notice = page.getByRole("status").filter({ hasText: "Object saved to the library." });
  const dismiss = button("Dismiss notification");
  const stop = button("STOP");
  const actionLayout = async () => ({
    viewport: page.viewportSize(), notice: await notice.boundingBox(),
    analyze: await hitTarget(analyze), stop: await hitTarget(stop),
    document_scroll: await page.evaluate(() => ({ x: scrollX, y: scrollY })),
  });

  async function submit() {
    const received = page.waitForResponse((response) => response.request().method() === "POST" &&
      response.url() === base + "/api/vision/jobs");
    await analyze.tap();
    const response = await received;
    const { frame_id: frameId } = response.request().postDataJSON();
    expect(await page.evaluate((id) => window.cameraPaints.includes(id), frameId)).toBe(true);
    return { status: response.status(), frame_id: frameId, body: await response.json() };
  }

  async function executed(id) {
    let settled;
    await expect.poll(async () => {
      settled = await api(`/api/vision/jobs/${id}`);
      return !["queued", "running"].includes(settled.status);
    }, { timeout: 125000, intervals: [150, 300, 500] }).toBe(true);
    return { status: settled.status, error: settled.error_code,
      final_input: settled.request.frame_id, steps: settled.steps.map(({ stage }) => stage),
      frames: settled.result?.frames.map(({ frame_id, captured_at }) => ({ frame_id, captured_at })),
      provenance: settled.result?.provenance };
  }

  step = "enroll the displayed Gazebo image and open Compare objects";
  const picture = await page.getByAltText("Robot camera view").screenshot();
  await writeFile(join(artifacts, "gazebo-reference.png"), picture);
  await button("Memory").click();
  await button("Upload references").click();
  await page.getByLabel("Object name", { exact: true }).fill(reference);
  await page.locator("input[type=file]").setInputFiles({ name: "gazebo-reference.png", mimeType: "image/png", buffer: picture });
  await button("Save to library").click();
  await expect(page.getByRole("heading", { name: reference, exact: true })).toBeVisible();
  await button("Observe").click();
  await button("Compare objects").click();
  await panel.getByRole("checkbox", { name: reference }).check();
  await expect(panel.getByText("Vision worker online", { exact: true })).toBeVisible({ timeout: 15000 });
  await expect(analyze).toBeEnabled();
  expect((await api("/api/vision")).jobs).toEqual([]);

  step = "submit the first fresh camera window after a single conflicting packet";
  await phase("conflict-once");
  await expect.poll(() => conflictStatus, { intervals: [20, 40], timeout: 1500 }).toBeTruthy();
  const [contradiction] = await wire("conflict-once");
  expect(conflictStatus).toMatchObject({ frame_id: contradiction.frame_id, connected: false });
  const [session, sequence] = contradiction.frame_id.split(":");
  await expect.poll(async () => {
    const [paintSession, paintSequence] = ((await painted()) ?? "").split(":");
    return paintSession === session && Number(paintSequence) > Number(sequence);
  }, { intervals: [20, 40] }).toBe(true);
  const early = await submit();
  report.early_window = { conflictStatus, contradiction, submission: early };
  if (early.status === 202) {
    report.early_window.execution = await executed(early.body.id);
  }
  expect(early.status).toBe(409);
  expect(early.body.error.code).toBe("CAPTURE_CONFLICT");
  await expect(panel.getByRole("alert")).toContainText(/conflict|contradictory/i);
  expect((await api("/api/vision")).jobs).toEqual([]);
  await page.screenshot({ path: join(artifacts, "vision-window-rejected.png") });
  await expect(notice).toBeVisible();
  await expect(analyze).toBeInViewport({ ratio: 0.99 });
  report.notice_after_rejection = await actionLayout();
  expect(report.notice_after_rejection.analyze.reachable).toBe(true);
  expect(report.notice_after_rejection.stop.reachable).toBe(true);

  step = "retry once the conflicting frame leaves the bounded live buffer";
  await expect.poll(async () => {
    const response = await page.request.get(base + "/api/frame.jpg", { params: { id: contradiction.frame_id }, timeout: 2000 });
    try {
      return response.status() === 409 ? (await response.json()).error.code : response.status();
    } finally {
      await response.dispose();
    }
  }).toBe("FRAME_UNAVAILABLE");
  const retry = await submit();
  expect(retry.status).toBe(202);
  const actual = await executed(retry.body.id);
  report.retry_window = { submission: retry, execution: actual };
  expect(actual.status).toBe("succeeded");
  expect(actual.steps).toContain("model_loaded");
  expect(actual.steps.filter((stage) => stage === "frame_inferred").length).toBe(actual.frames.length);
  expect(actual.frames.at(-1).frame_id).toBe(retry.frame_id);
  expect(actual.frames.map(({ frame_id }) => frame_id)).not.toContain(contradiction.frame_id);
  expect(actual.provenance.device).toBe("cpu");
  await expect(panel.getByRole("img", { name: "Model detections on saved camera image" })).toBeVisible();
  await page.screenshot({ path: join(artifacts, "vision-window-recovered.png") });
  expect((await status()).armed).toBe(false);

  step = "keep Analyze and Stop reachable with a notice across compact viewports";
  report.compact_notice_layout = [];
  for (const [width, height] of [[667, 375], [390, 844]]) {
    await page.setViewportSize({ width, height });
    await expect(notice).toBeVisible();
    await analyze.scrollIntoViewIfNeeded();
    await expect(analyze).toBeInViewport({ ratio: 0.99 });
    const layout = await actionLayout();
    report.compact_notice_layout.push(layout);
    expect(layout.analyze.reachable).toBe(true);
    expect(layout.stop.reachable).toBe(true);
    expect(layout.document_scroll).toEqual({ x: 0, y: 0 });
    await page.screenshot({ path: join(artifacts, `vision-notice-${width}.png`) });
  }
  await dismiss.focus();
  await dismiss.press("Enter");
  await expect(notice).toHaveCount(0);
}

async function captureJourney() {
  step = "repeat a real frame while only its transport age changes";
  await phase("repeat");
  await expect.poll(async () => (await wire("repeat")).length, { timeout: 1200, intervals: [30, 50] })
    .toBeGreaterThan(1);
  const [first, repeat] = await wire("repeat");
  const cached = await status();
  const held = await status();
  expect(held.camera.frame_id).toBe(first.frame_id);
  expect(held.camera.captured_at).toBe(cached.camera.captured_at);
  expect(repeat.age_s).toBeGreaterThan(first.age_s);
  expect(repeat.jpeg_sha256).toBe(first.jpeg_sha256);
  expect(repeat.capture_unix_ns).toBe(first.capture_unix_ns);
  expect(repeat.sim_stamp_ns).toBe(first.sim_stamp_ns);
  report.healthy_repeat = { first, repeat, cached, held };

  step = "change the capture clock of that same image, then try to capture it";
  await phase("conflict");
  await expect.poll(async () => (await wire("conflict")).length, { timeout: 1200, intervals: [30, 50] })
    .toBeGreaterThan(1);
  const [conflicting] = await wire("conflict");
  expect(conflicting.frame_id).toBe(first.frame_id);
  expect(conflicting.jpeg_sha256).toBe(first.jpeg_sha256);
  expect(conflicting.capture_unix_ns).not.toBe(first.capture_unix_ns);
  report.conflict = { wire: conflicting, state: await status(), capture: await directCapture(first.frame_id) };
  expect(report.conflict.state.error).toBe("CAMERA_SOURCE_CONFLICT");
  expect(report.conflict.state.camera.available).toBe(false);
  expect(report.conflict.state.camera.fresh).toBe(false);
  expect(report.conflict.capture.body.error?.code).toBe("CAPTURE_CONFLICT");
  await expect(button("Capture")).toBeDisabled();
  const conflictLabel = page.getByText("Camera source conflict", { exact: true });
  await expect(conflictLabel).toBeInViewport();
  await page.screenshot({ path: join(artifacts, "source-clock-rejected.png") });

  step = "resume live Gazebo and capture a newly painted frame";
  await phase("live");
  await expect.poll(async () => {
    const current = await status();
    return current.camera.fresh && current.camera.frame_id !== first.frame_id;
  }).toBe(true);
  await expect(button("Capture")).toBeEnabled();
  await expect(conflictLabel).toHaveCount(0);
  const capture = page.waitForResponse(response => response.url().endsWith("/api/captures") &&
    response.request().method() === "POST");
  await button("Capture").click();
  const saved = await capture;
  expect(saved.status()).toBe(201);
  report.recovered = await saved.json();
  expect(report.recovered.frame_id).not.toBe(first.frame_id);
  expect(report.recovered.frame_id.split(":")[0]).toBe(first.frame_id.split(":")[0]);
  const reopened = await page.request.get(base + "/api/recordings/" + report.recovered.id);
  expect(reopened.ok()).toBe(true);
  const recording = await reopened.json();
  expect(recording.samples).toHaveLength(1);
  expect(recording.samples[0].frame_id).toBe(report.recovered.frame_id);
  report.reopened = { id: recording.id, frame_id: recording.samples[0].frame_id };
  // A previously conflicted ID stays invalid for as long as it remains cached.
  report.old_source_after_recovery = await directCapture(first.frame_id);
  expect(["CAPTURE_CONFLICT", "FRAME_UNAVAILABLE"]).toContain(report.old_source_after_recovery.body.error?.code);
  expect((await status()).armed).toBe(false);
  await page.screenshot({ path: join(artifacts, "source-clock-recovered.png") });
}

try {
  let pairing;
  await expect.poll(async () => {
    pairing = await readFile(pairingFile, "utf8").catch(() => "");
    try {
      const response = await page.request.get(base + "/api/health", { timeout: 500 });
      await response.dispose();
      return Boolean(pairing.trim());
    } catch {
      return false;
    }
  }, { timeout: 15000 }).toBe(true);
  await page.goto(base);
  await page.getByLabel("Pairing code").fill(pairing.trim());
  await button("Open Field Console").click();
  await button("Observe").click();
  await expect.poll(async () => {
    report.startup = await status();
    return report.startup.camera.available && report.startup.camera.fresh;
  }, { timeout: 20000 }).toBe(true);
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
  await expect(button("Capture")).toBeEnabled();
  expect((await status()).motion_enabled).toBe(false);
  if (journey === "vision-window") await visionWindowJourney();
  else await captureJourney();
} catch (error) {
  report.failure = { step, message: String(error) };
  await page.screenshot({ path: join(artifacts, "source-clock-failure.png") }).catch(() => {});
  throw error;
} finally {
  await writeFile(join(artifacts, "source-clock-result.json"), JSON.stringify(report, null, 2) + "\n");
  await browser.close();
}
