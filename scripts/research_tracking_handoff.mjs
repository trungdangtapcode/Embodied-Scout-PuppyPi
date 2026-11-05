// Opt-in native Gazebo diagnostic. No motion or paid API. An operator supplies the box.
import { chromium } from "../web/node_modules/@playwright/test/index.mjs";
import { readFile, writeFile, mkdir } from "node:fs/promises";
const output = process.env.PUPPYPI_HANDOFF_RUN;
const pairingFile = process.env.PUPPYPI_HANDOFF_PAIRING_FILE;
const base = process.env.PUPPYPI_HANDOFF_URL;
const expectedDevice = process.env.PUPPYPI_HANDOFF_EXPECT_DEVICE;
const recordVideo = process.env.PUPPYPI_HANDOFF_RECORD_VIDEO === "1";
const duration = Number(process.env.PUPPYPI_HANDOFF_DURATION_S || 300);
const box = JSON.parse(process.env.PUPPYPI_HANDOFF_BOX || "null");
if (
  !base ||
  !output ||
  !pairingFile ||
  !Array.isArray(box) ||
  box.length !== 4 ||
  !box.every(Number.isFinite)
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
const browser = await chromium.launch();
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
  box,
  duration_requested_s: duration,
  samples: [],
  observations: [],
  errors: [],
};
let id,
  after = -1;
page.on("pageerror", (e) => result.errors.push(e.message));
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
  if (expectedDevice && overview.device !== expectedDevice)
    throw Error(`Requested device ${expectedDevice}; actual app profile is ${overview.device}`);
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
  result.started_client_ms = Date.now();
  let shown = false;
  while (performance.now() - start < duration * 1000) {
    const s = await api(`/tracking/sessions/${id}?after=${after}`);
    for (const o of s.observations) {
      result.observations.push(o);
      after = Math.max(after, o.sequence);
    }
    result.samples.push({
      at_ms: Date.now(),
      status: s.status,
      error_code: s.error_code,
      stream: s.stream,
      evidence_bytes: s.evidence_bytes,
      latest_sequence: s.latest?.sequence,
      display_age_s: s.latest?.display_age_s,
    });
    if (s.stream?.phase === "live" && !shown) {
      result.first_live_client_ms = Date.now();
      await page
        .getByRole("img", { name: "Actual tracking mask on its processed frame", exact: true })
        .scrollIntoViewIfNeeded();
      await page.screenshot({ path: output + "/first-live.png", fullPage: true });
      shown = true;
    }
    result.final = s;
    result.elapsed_s = (performance.now() - start) / 1000;
    if (!["running", "start_pending"].includes(s.status))
      throw Error(`Actual tracking failed: ${s.error_code}`);
    if (s.stream.pending > 1) throw Error("V3 pending capacity exceeded");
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
  result.duration_completed = true;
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
    } catch (e) {
      result.errors.push(String(e));
    }
  }
  await page.setViewportSize({ width: 900, height: 420 });
  await page.screenshot({ path: output + "/phone-final.png", fullPage: true }).catch(() => {});
  result.paints = await page.evaluate(() => window.trackingPaints).catch(() => []);
  if (recordVideo) result.screen_recording = await page.video().path();
  await context.close();
  await writeFile(output + "/result.json", JSON.stringify(result, null, 2));
  await browser.close();
}
