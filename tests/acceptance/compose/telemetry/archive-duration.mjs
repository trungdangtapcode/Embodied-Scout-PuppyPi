import { createHash } from "node:crypto";
import { readdir, stat } from "node:fs/promises";
import { setTimeout as wait } from "node:timers/promises";
import { chromium, expect } from "../../../../web/node_modules/@playwright/test/index.mjs";
import { admin, artifacts, button, credential, env, operator } from "../browser.mjs";
import { writeBrowserReport } from "../../common/browser-report.mjs";

const run = { observations: [] };
const save = () => writeBrowserReport(artifacts + "/archive-duration-results.json", run);
const browser = await chromium.launch({ args: ["--disable-gpu"] });
const operatorContext = await browser.newContext({ viewport: { width: 1200, height: 720 } });
const adminContext = await browser.newContext({ viewport: { width: 1200, height: 720 } });
const page = await operatorContext.newPage();
const dashboard = await adminContext.newPage();
const telemetry = page.getByRole("dialog", { name: "Telemetry Console" });
const shownState = telemetry.locator(".telemetry-state");
const uiSample = async () => Number(await shownState.getAttribute("data-sample-ns"));
const sessionSelector = telemetry.getByRole("combobox", { name: "Telemetry session" });
const archiveModule = dashboard.locator(".module-row").filter({ hasText: "psutil and MCAP" });
const evidenceDir = env.SCOUT_DATA_DIR;
const expectedQuota = Number(env.SCOUT_ACCEPTANCE_ARCHIVE_QUOTA_BYTES);
const screenshotPrefix = expectedQuota === 64 * 1024 * 1024 ? "default-quota" : "archive-recovery";
const screenshot = state => page.screenshot({ path: `${artifacts}/${screenshotPrefix}-${state}.png` });
const releaseInventory = Promise.withResolvers();
let step = "pair to both hosted consoles";

async function get(path, decode = "json") {
  const response = await operatorContext.request.get(operator + path, { timeout: 3500 });
  try {
    expect(response.status()).toBe(200);
    return await response[decode]();
  } finally {
    await response.dispose();
  }
}
const overview = () => get("/api/telemetry");
const live = () => get("/api/telemetry/live?limit=3");
const history = id => "/api/telemetry/sessions/" + id;
async function digest(path) {
  return createHash("sha256").update(await get(path, "body")).digest("hex");
}
async function diskFiles() {
  const files = await readdir(evidenceDir, { recursive: true });
  const records = {};
  for (const file of files) {
    if (!/telemetry.*(sqlite|mcap)/.test(file)) continue;
    const s = await stat(evidenceDir + "/" + file).catch(error => {
      if (error.code !== "ENOENT") throw error;
      return null;
    });
    if (s?.isFile()) records[file] = { bytes: s.size, allocated: s.blocks * 512 };
  }
  return records;
}
async function assertLiveAdvance(streamId) {
  const before = await live();
  const painted = await uiSample();
  let after;
  await Promise.all([
    expect.poll(uiSample, { timeout: 7000 }).toBeGreaterThan(painted),
    expect.poll(async () => {
      after = await live();
      return after.stream_id === streamId && after.live_error === null &&
        after.current.received_ns > before.current.received_ns &&
        after.current.camera.frame_id !== before.current.camera.frame_id;
    }, { timeout: 7000 }).toBe(true),
  ]);
  expect(await sessionSelector.inputValue()).toBe(run.liveSelectionValue);
  return { before: before.current.camera.frame_id, after: after.current.camera.frame_id };
}

const archiveRow = (panel, id) => panel.locator(".telemetry-session").filter({ hasText: id });
const deleteAction = (panel, id) => button(archiveRow(panel, id), "Delete");
async function holdRetainedInventory(actor, id, evidence, key) {
  await actor.route(operator + "/api/telemetry", async route => {
    const response = await route.fetch({ timeout: 5000 });
    try {
      const body = await response.json();
      if (body.sessions?.some(session => session.id === id && session.retained)) {
        evidence[key] = (evidence[key] ?? 0) + 1;
        await releaseInventory.promise;
      }
      await route.fulfill({ response });
    } catch (error) {
      // The browser can cancel or replace a read while its real response is held.
      if (!/cancelled|Target closed|already handled|Invalid InterceptionId/i.test(String(error))) {
        evidence.routeFailure = String(error);
      }
    } finally {
      await response.dispose();
    }
  });
}

try {
  page.setDefaultTimeout(8000);
  dashboard.setDefaultTimeout(8000);
  await page.goto(operator);
  const input = page.getByLabel("Pairing code");
  await input.fill(credential("pairing-code.txt"));
  await input.press("Enter");
  await expect(page.getByAltText("Robot camera view")).toBeVisible();
  await dashboard.goto(admin);
  await dashboard.getByLabel("Admin access code").fill(credential("admin-access-code.txt"));
  await button(dashboard, "Open administration").click();
  await archiveModule.locator("summary").click();
  await page.bringToFront();
  await button(page, "Telemetry").click();
  await expect(telemetry).toBeVisible();
  await expect.poll(uiSample).toBeGreaterThan(0);
  run.liveSelectionValue = await sessionSelector.inputValue();
  const initial = await overview();
  expect(initial.max_bytes).toBe(expectedQuota);
  expect(initial.active_id).toBeTruthy();
  const recording = initial.active_id;
  const stream = await live();
  const first = (await get(history(recording) + "/records?limit=100")).records.find(r => r.sha256);
  expect(first?.frame_id).toBeTruthy();
  const firstImage = history(recording) + "/image?frame_id=" + encodeURIComponent(first.frame_id);
  expect(await digest(firstImage)).toBe(first.sha256);
  run.initial = { quota: initial.max_bytes, session: recording, stream: stream.stream_id, retainedFrame: first.frame_id, sha256: first.sha256 };
  await save();

  step = "observe the writer reaching its original default quota";
  let final;
  const deadline = performance.now() + 80 * 60 * 1000;
  while (performance.now() < deadline) {
    const status = await overview();
    const latest = await live();
    const session = status.sessions.find(item => item.id === recording);
    expect(session).toBeTruthy();
    run.observations.push({
      elapsed_s: (latest.server_ns - session.started_ns) / 1e9,
      bytes: session.bytes, dropped: status.dropped,
      queue_depth: status.queue_depth, queue_max_depth: status.max_queue_depth,
      queue_reserved_bytes: status.queue_reserved_bytes,
      archive_error: status.archive_error, live_error: latest.live_error,
      live_stream: latest.stream_id, camera: latest.current?.camera?.frame_id,
      server_sample_ns: latest.current?.received_ns, painted_sample_ns: await uiSample(),
      database_files: await diskFiles(),
    });
    await save();
    if (status.archive_error) { final = status; break; }
    await wait(15000);
  }
  expect(final?.archive_error).toMatch(/Telemetry storage is full; recording is incomplete/);
  expect(final.active_id).toBeNull();
  const closed = final.sessions.find(item => item.id === recording);
  expect(closed.status).toBe("failed");
  expect(closed.bytes).toBeLessThanOrEqual(initial.max_bytes);
  await expect(telemetry.getByRole("alert")).toContainText("Recording unavailable; Live is independent.");
  const afterQuota = await assertLiveAdvance(stream.stream_id);
  expect(await digest(firstImage)).toBe(first.sha256);
  run.quota = { session: closed, live: afterQuota };
  await screenshot("live");
  await save();

  let reviewer;
  let reviewerPanel;
  if (screenshotPrefix === "archive-recovery") {
    step = "open the failed archive in two operator windows before retention";
    const reviewerContext = await browser.newContext({ viewport: { width: 900, height: 420 } });
    reviewer = await reviewerContext.newPage();
    await reviewer.goto(operator);
    const pairing = reviewer.getByLabel("Pairing code");
    await pairing.fill(credential("pairing-code.txt"));
    await pairing.press("Enter");
    await button(reviewer, "Telemetry").click();
    reviewerPanel = reviewer.getByRole("dialog", { name: "Telemetry Console" });
    await button(reviewerPanel, "Sessions").click();
    await expect(deleteAction(reviewerPanel, recording)).toBeEnabled();
    await page.bringToFront();
    await sessionSelector.selectOption(recording);
    await button(telemetry, "Sessions").click();
    await expect(deleteAction(telemetry, recording)).toBeEnabled();
    await expect(button(telemetry, "Export this page · MCAP")).toBeEnabled();
    await button(telemetry, "Signals").click();
    run.inventoryRace = {};
    await holdRetainedInventory(page, recording, run.inventoryRace, "opening");
    await holdRetainedInventory(reviewer, recording, run.inventoryRace, "alreadyOpen");
  }

  step = "retain and reopen the archive with the ordinary browser controls";
  await dashboard.bringToFront();
  const retain = button(archiveModule, "Keep archive & start recording");
  await expect(retain).toBeVisible({ timeout: 13000 });
  const request = dashboard.waitForResponse(r => r.url() === admin + "/api/modules/telemetry/retain");
  await retain.click();
  expect((await request).status()).toBe(200);
  const reopened = await overview();
  expect(reopened.active_id).toBeTruthy();
  expect(reopened.active_id).not.toBe(recording);
  expect(reopened.sessions.find(item => item.id === recording).retained).toBe(true);
  const retainedDigest = await digest(firstImage);
  expect(retainedDigest).toBe(first.sha256);
  await page.bringToFront();
  await sessionSelector.selectOption(recording);
  await expect(shownState).toContainText("History");
  await button(telemetry, "Sessions").click();
  await expect(button(telemetry, "Export this page · MCAP")).toBeEnabled();

  if (reviewer) {
    step = "observe destructive actions while the post-retention list is withheld";
    const race = run.inventoryRace;
    await expect.poll(() => race.opening || 0).toBeGreaterThan(0);
    const openingDelete = deleteAction(telemetry, recording);
    race.openingDeleteEnabled = (await openingDelete.count()) > 0 && await openingDelete.isEnabled();
    race.openingExportEnabled = await button(telemetry, "Export this page · MCAP").isEnabled();
    await reviewer.bringToFront();
    await expect.poll(() => race.alreadyOpen || 0).toBeGreaterThan(0);
    race.confirmations = 0;
    race.deleteRequests = 0;
    reviewer.on("dialog", async dialog => {
      race.confirmations++;
      await dialog.accept();
    });
    reviewer.on("request", req => {
      if (req.method() === "DELETE" && req.url() === operator + history(recording)) race.deleteRequests++;
    });
    await deleteAction(reviewerPanel, recording).click();
    const readOnlyNotice = reviewerPanel.getByText("The retained archive is read-only.", { exact: true });
    await expect.poll(async () => race.deleteRequests > 0 || await readOnlyNotice.isVisible()).toBe(true);
    race.reportedReadOnly = await readOnlyNotice.isVisible();
    releaseInventory.resolve();
    await save();
    expect(race.openingDeleteEnabled).toBe(false);
    expect(race.openingExportEnabled).toBe(true);
    expect(race.confirmations).toBe(0);
    expect(race.deleteRequests).toBe(0);
    expect(race.reportedReadOnly).toBe(true);
    await page.bringToFront();
  }

  step = "inspect the retained archive's allowed actions";
  const retainedRow = archiveRow(telemetry, recording);
  await expect(retainedRow).toBeVisible();
  const refused = await operatorContext.request.delete(operator + history(recording), { headers: { Origin: operator } });
  try {
    run.retainedActions = { deleteButtonCount: await button(retainedRow, "Delete").count(),
      rejectionStatus: refused.status(), rejection: (await refused.json()).error.code };
    await save();
    expect(refused.ok()).toBe(false);
    expect(run.retainedActions.rejection).toBe("TELEMETRY_RETAINED");
  } finally {
    await refused.dispose();
  }
  expect(await digest(firstImage)).toBe(first.sha256);
  await expect(button(retainedRow, "Delete")).toHaveCount(0);
  await expect(retainedRow.getByText("Retained archive · read-only", { exact: true })).toBeVisible();
  await screenshot("retained");
  await sessionSelector.selectOption(run.liveSelectionValue);
  await expect(shownState).toContainText("Live");
  run.recovery = { retained: recording, newRecording: reopened.active_id, sha256: retainedDigest };
  await save();
  run.recovery.live = await assertLiveAdvance(stream.stream_id);
  await save();
} catch (error) {
  run.failure = { step, message: String(error) };
  await screenshot("failure").catch(() => {});
  await save();
  throw error;
} finally {
  releaseInventory.resolve();
  await browser.close();
}
