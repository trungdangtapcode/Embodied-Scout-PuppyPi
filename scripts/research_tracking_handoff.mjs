// Opt-in native Gazebo diagnostic. No motion or paid API. An operator supplies the box.
import { chromium } from "../web/node_modules/@playwright/test/index.mjs";
import { readFile, writeFile, mkdir } from "node:fs/promises";
const output = process.env.PUPPYPI_HANDOFF_RUN;
const pairingFile = process.env.PUPPYPI_HANDOFF_PAIRING_FILE;
const base = process.env.PUPPYPI_HANDOFF_URL || "http://127.0.0.1:18081";
const duration = Number(process.env.PUPPYPI_HANDOFF_DURATION_S || 300);
const box = JSON.parse(process.env.PUPPYPI_HANDOFF_BOX || "null");
if (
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
const page = await browser.newPage({ viewport: { width: 1100, height: 800 } });
page.setDefaultTimeout(20000);
const result = {
  scope:
    "Actual Gazebo RGB, original CPU SAM/Cutie; operator box; no ground-truth quality or physical phone claim",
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
  await page.goto(base);
  await page.getByLabel("Pairing code").fill((await readFile(pairingFile, "utf8")).trim());
  await page.getByRole("button", { name: "Open Field Console", exact: true }).click();
  await page.getByAltText("Robot camera view").waitFor();
  const state = await api("/state");
  if (state.mode !== "simulation")
    throw Error("Native simulation required; no physical control permitted");
  const overview = await api("/tracking");
  if (overview.profile_version !== 3 || !overview.worker?.alive)
    throw Error("Explicit profile 3 and ready original worker required");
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
  await writeFile(output + "/result.json", JSON.stringify(result, null, 2));
  await browser.close();
}
