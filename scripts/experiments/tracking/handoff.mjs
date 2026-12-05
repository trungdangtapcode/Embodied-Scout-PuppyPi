// Opt-in native Gazebo diagnostic. No motion or paid API. An operator supplies the box.
import { execFile } from "node:child_process";
import { chromium } from "../../../web/node_modules/@playwright/test/index.mjs";
import { readFile, writeFile, mkdir } from "node:fs/promises";
import { dirname } from "node:path";
import { promisify } from "node:util";
import { liveDurationS, liveStartMs, measureLiveAcceptance } from "./live_acceptance.mjs";
const output = process.env.PUPPYPI_HANDOFF_RUN;
const pairingFile = process.env.PUPPYPI_HANDOFF_PAIRING_FILE;
const base = process.env.PUPPYPI_HANDOFF_URL;
const expectedDevice = process.env.PUPPYPI_HANDOFF_EXPECT_DEVICE;
const expectedOfferHz = Number(process.env.PUPPYPI_TRACKING_OFFER_HZ ?? 5);
const recordVideo = process.env.PUPPYPI_HANDOFF_RECORD_VIDEO === "1";
const acceptance = process.argv.includes("--live-acceptance");
const duration = acceptance
  ? liveDurationS
  : Number(process.env.PUPPYPI_HANDOFF_DURATION_S || 300);
const requestedBox = JSON.parse(process.env.PUPPYPI_HANDOFF_BOX || "null");
const normalized = process.env.PUPPYPI_HANDOFF_BOX_NORMALIZED === "1";
if (
  !base ||
  !output ||
  !pairingFile ||
  !Array.isArray(requestedBox) ||
  requestedBox.length !== 4 ||
  !requestedBox.every(point => Number.isFinite(point) && (!normalized || (point >= 0 && point <= 1)))
)
  throw Error("Explicit output, pairing file and operator-selected box required");
if (
  new URL(base).hostname !== "127.0.0.1" ||
  !Number.isFinite(duration) ||
  duration < 5 ||
  duration > 1800
)
  throw Error("Only bounded loopback diagnostics are supported");
await mkdir(output, { recursive: true });
const browser = await chromium.launch({ args: ["--disable-gpu"] });
const context = await browser.newContext({
  viewport: { width: 1280, height: 800 },
  ...(recordVideo
    ? { recordVideo: { dir: output + "/screen-recording", size: { width: 1280, height: 800 } } }
    : {}),
});
const page = await context.newPage();
page.setDefaultTimeout(20000);
const result = {
  scope:
    "Actual Gazebo RGB, original SAM/Cutie; operator box; no ground-truth quality or physical phone claim",
  requested_box: requestedBox,
  box_coordinates: normalized ? "normalized_source" : "source_pixels",
  duration_requested_s: duration,
  duration_completed: false,
  samples: [],
  observations: [],
  browser_status_responses: [],
  errors: [],
};
let id,
  after = -1;
page.on("pageerror", (e) => result.errors.push(e.message));
page.on("response", response => {
  if (response.request().method() !== "GET" || !response.ok()) return;
  const pathname = new URL(response.url()).pathname;
  const endpoint = pathname === "/api/tracking"
    ? "overview"
    : /^\/api\/tracking\/sessions\/[^/]+$/.test(pathname) ? "session" : null;
  if (endpoint && result.browser_status_responses.length < 10000)
    result.browser_status_responses.push({ endpoint, received_unix_ms: Date.now() });
});
await page.addInitScript(() => {
  window.trackingPaints = [];
  window.addEventListener("puppypi-tracking-painted", (e) => {
    if (window.trackingPaints.length < 10000) window.trackingPaints.push(e.detail);
  });
});
async function api(path, data) {
  const response =
    data === undefined
      ? await page.request.get(base + "/api" + path)
      : await page.request.post(base + "/api" + path, { data });
  if (!response.ok()) throw Error(await response.text());
  return response.json();
}
try {
  // Authenticate without displaying the private pairing code in the recording.
  const paired = await context.request.post(base + "/api/session", {
    data: { token: (await readFile(pairingFile, "utf8")).trim() },
  });
  if (!paired.ok()) throw Error("Diagnostic authentication failed");
  await page.goto(base);
  await page.getByAltText("Robot camera view").waitFor();
  const state = await api("/state");
  if (state.mode !== "simulation")
    throw Error("Native simulation required; no physical control permitted");
  let overview = await api("/tracking");
  const readinessStarted = performance.now();
  while (!overview.worker?.alive && performance.now() - readinessStarted < 10000) {
    if (overview.profile_version !== 3) throw Error("Explicit profile 3 required");
    if (overview.worker?.status === "failed") throw Error("Original tracking worker failed");
    await page.waitForTimeout(250);
    overview = await api("/tracking");
  }
  result.worker_ready_wait_ms = performance.now() - readinessStarted;
  if (overview.profile_version !== 3 || !overview.worker?.alive)
    throw Error("Original worker API readiness deadline");
  result.actual_device = overview.device;
  result.offer_hz = overview.offer_hz;
  result.admission_schedule = overview.admission_schedule;
  if (expectedDevice && overview.device !== expectedDevice)
    throw Error(`Requested device ${expectedDevice}; actual app profile is ${overview.device}`);
  if (process.env.PUPPYPI_HANDOFF_CPU_RUN) {
    const env = process.env;
    const args = ["tests/acceptance/tracking/cpu_allocation.py", env.PUPPYPI_HANDOFF_CPU_RUN,
      env.PUPPYPI_HANDOFF_HOST_PID, env.PUPPYPI_HANDOFF_WORKER_PID, "--apply"];
    if (env.PUPPYPI_TRACKING_SIMULATOR_CPUS) args.push("--simulator-cpus", env.PUPPYPI_TRACKING_SIMULATOR_CPUS);
    const path = dirname(output);
    try {
      const { stdout } = await promisify(execFile)(".venv-dev/bin/python", args, { timeout: 10000 });
      await writeFile(path + "/cpu-start.json", stdout);
    } catch (error) {
      await writeFile(path + "/cpu-start.json", error.stdout ?? "");
      await writeFile(path + "/cpu-start.log", error.stderr ?? String(error));
      throw error;
    }
  }
  await page.getByRole("button", { name: "Observe", exact: true }).click();
  await page.getByRole("button", { name: "Track target", exact: true }).click();
  const pinned = page.waitForResponse(
    (r) => r.url().endsWith("/api/tracking/anchors") && r.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Select target", exact: true }).click();
  const response = await pinned;
  if (!response.ok()) throw Error(await response.text());
  result.pinned = await response.json();
  id = result.pinned.id;
  const anchor = result.pinned.anchor;
  const original = await context.request.get(base + "/api/evidence/" + anchor.image_sha);
  if (!original.ok()) throw Error("Pinned source image could not be read.");
  await writeFile(output + "/anchor.png", await original.body());
  const box = normalized
    ? requestedBox.map((value, index) => Math.round(value * (index % 2 ? anchor.height : anchor.width)))
    : requestedBox;
  result.box = box;
  await page.getByText("Keyboard box input", { exact: true }).click();
  for (const [i, name] of ["left", "top", "right", "bottom"].entries())
    await page.getByLabel("Target box " + name, { exact: true }).fill(String(box[i]));
  await page.getByRole("button", { name: "Preview model mask", exact: true }).click();
  for (let i = 0; i < 100; i++) {
    if (await page.getByRole("button", { name: "Track this object", exact: true }).isEnabled())
      break;
    await page.waitForTimeout(100);
    if (i === 99) throw Error("SAM preview deadline");
  }
  await page.getByRole("button", { name: "Track this object", exact: true }).click();
  const start = performance.now();
  const deadline = start + (duration + (acceptance ? 10 : 0)) * 1000;
  result.started_client_ms = Date.now();
  let liveStartedAt = null;
  let shown = false;
  while (performance.now() < deadline) {
    const requestStarted = Date.now();
    const s = await api(`/tracking/sessions/${id}?after=${after}`);
    for (const o of s.observations) {
      result.observations.push(o);
      after = Math.max(after, o.sequence);
    }
    result.samples.push({
      at_ms: Date.now(),
      request_started_unix_ms: requestStarted,
      server_unix_ms: s.server_unix_ms,
      generation: s.generation,
      status: s.status,
      error_code: s.error_code,
      stream: s.stream,
      evidence_bytes: s.evidence_bytes,
      latest_sequence: s.latest?.sequence,
      display_age_s: s.latest?.display_age_s,
    });
    result.final = s;
    result.elapsed_s = (performance.now() - start) / 1000;
    if (!["running", "start_pending"].includes(s.status))
      throw Error(`Actual tracking failed: ${s.error_code}`);
    if (s.stream.pending > 1) throw Error("V3 pending capacity exceeded");
    liveStartedAt ??= liveStartMs(result.observations);
    if (acceptance && liveStartedAt === null && result.elapsed_s > 10)
      throw Error("The tracking session did not enter live within the harness startup deadline.");
    if (s.stream?.phase === "live" && !shown) {
      result.first_live_client_ms = Date.now();
      await page
        .getByRole("img", { name: "Actual tracking mask on its processed frame", exact: true })
        .scrollIntoViewIfNeeded();
      await page.screenshot({ path: output + "/first-live.png", fullPage: true });
      shown = true;
    }
    if (acceptance && liveStartedAt !== null && requestStarted >= liveStartedAt + duration * 1000)
      break;
    if (result.samples.length % 20 === 0)
      await writeFile(
        output + "/progress.json",
        JSON.stringify({
          elapsed_s: result.elapsed_s,
          status: s.status,
          phase: s.stream.phase,
          outputs: result.observations.length,
          latest_age: s.latest?.display_age_s,
          pending: s.stream.pending,
        }),
      );
    await page.waitForTimeout(250);
  }
  result.duration_completed = !acceptance || (
    liveStartedAt !== null && result.final?.server_unix_ms >= liveStartedAt + duration * 1000
  );
  await page.screenshot({ path: output + "/desktop.png", fullPage: true });
  await page.setViewportSize({ width: 900, height: 420 });
  await page.screenshot({ path: output + "/phone.png", fullPage: true });
} catch (e) {
  result.failure = String(e);
  await page.screenshot({ path: output + "/failure.png", fullPage: true }).catch(() => {});
  process.exitCode = 1;
} finally {
  if (id) {
    try {
      result.stop = await api(`/tracking/sessions/${id}/stop`, {});
      await page.waitForTimeout(1500);
      result.after_stop = await api(`/tracking/sessions/${id}?after=${after}`);
      // Results can commit during the last screenshots, before Stop closes the
      // generation. Keep their records for the terminal view's evidence check.
      result.observations.push(...result.after_stop.observations);
      if (["running", "start_pending"].includes(result.final?.status) &&
          (result.stop.status !== "stopped" || result.after_stop.status !== "stopped"))
        throw Error("The tracking session did not acknowledge Stop.");
    } catch (e) {
      result.errors.push(String(e));
      process.exitCode = 1;
    }
  }
  await page.setViewportSize({ width: 900, height: 420 });
  await page.screenshot({ path: output + "/phone-final.png", fullPage: true }).catch(() => {});
  result.paints = await page.evaluate(() => window.trackingPaints).catch(() => []);
  if (acceptance) {
    result.live_acceptance = measureLiveAcceptance(result, expectedOfferHz);
    if (result.live_acceptance.status !== "pass") process.exitCode = 1;
  }
  if (result.final?.error_code === "TRACKING_FRAME_GAP") {
    try {
      const gap = result.final.frame_gap;
      if (!gap) throw Error("The tracking response did not include the scheduler's measurement.");
      const alert = page.getByRole("alert").filter({ hasText: "TRACKING_FRAME_GAP" });
      await alert.scrollIntoViewIfNeeded();
      const text = await alert.innerText();
      if (gap.observed_s > 0 &&
          ![gap.observed_s, gap.limit_s].every(seconds => text.includes(`${Math.round(seconds * 1000)} ms`)))
        throw Error("The tracking alert did not display the measured and permitted intervals.");
      result.operator_gap = { measurement: gap, text };
      await page.screenshot({ path: output + "/phone-gap.png" });
    } catch (error) {
      result.gap_presentation_failure = String(error);
      process.exitCode = 1;
    }
  }
  if (result.observations.some(observation => observation.stream_phase_after === "live")) {
    try {
      await page.getByText("Historical evidence", { exact: true }).waitFor({ timeout: 3500 });
      const evidence = page.getByRole("region", { name: "Paired tracking evidence" });
      const pair = await evidence.evaluate(({ dataset }) => ({
        sequence: Number(dataset.sequence),
        frame_id: dataset.frameId,
        image_sha: dataset.imageSha,
        mask_sha: dataset.maskSha,
      }));
      if (!result.observations.some(observation =>
        observation.sequence === pair.sequence && observation.frame_id === pair.frame_id &&
        observation.image_sha === pair.image_sha && observation.mask_sha === pair.mask_sha
      )) throw Error("The terminal view did not retain a complete published tracking pair.");
      await page.getByRole("button", { name: "Camera", exact: true }).click();
      await page.getByAltText("Robot camera view").waitFor({ timeout: 5000 });
      result.historical_preview = { ...pair, returned_to_camera: true };
      await page.screenshot({ path: output + "/camera-after-tracking.png", fullPage: true });
    } catch (error) {
      result.presentation_failure = String(error);
      process.exitCode = 1;
    }
  }
  if (recordVideo) result.screen_recording = await page.video().path();
  await context.close();
  await writeFile(output + "/result.json", JSON.stringify(result, null, 2));
  await browser.close();
}
