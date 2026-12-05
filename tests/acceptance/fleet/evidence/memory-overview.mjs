import { createHash } from "node:crypto";
import { join } from "node:path";
import { artifacts, button, chromium, credential, expect, holdResponse, operatorUrl } from "../support/browser.mjs";
import { writeFleetReport } from "../support/report.mjs";

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const page = await browser.newPage({ viewport: { width: 1190, height: 680 } });
const memory = page.getByRole("region", { name: "Mind Palace memory" });
const result = memory.getByRole("region", { name: "Mind Palace result" });
const jobStatus = result.locator(".badge");
const tools = page.getByRole("dialog", { name: "Camera tools" });
const base = operatorUrl + "/api/robots/alpha";
const overviewUrl = base + "/memory";
const report = { observations: {}, findings: [] };
const save = () => writeFleetReport(join(artifacts, "memory-overview.json"), report);
const shot = name => page.screenshot({ path: join(artifacts, name + ".png") });
const state = async id => (await page.request.get(`${operatorUrl}/api/robots/${id}/state`)).json();
const overview = async () => (await page.request.get(overviewUrl)).json();
const isOverview = request => request.url() === overviewUrl && request.method() === "GET";
const afterPaint = () => page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
let held;
let step = "queue a saved Alpha capture while the worker is off";

try {
  await page.goto(operatorUrl);
  await page.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(page, "Open Field Console").click();
  await page.getByRole("combobox", { name: "Select robot" }).selectOption("alpha");
  await page.waitForURL(operatorUrl + "/robots/alpha");
  await button(page, "Drive").click();
  const peersBefore = Object.fromEntries(await Promise.all(["alpha", "bravo", "charlie"].map(async id =>
    [id, (await state(id)).camera.frame_id])));
  await button(page, "Camera tools").click();
  const captureReply = page.waitForResponse(response =>
    response.url() === base + "/captures" && response.request().method() === "POST");
  await button(tools, "Capture").click();
  const captured = await captureReply;
  expect(captured.status()).toBe(201);
  const snapshot = await captured.json();
  await expect(tools).toHaveCount(0);
  await button(page, "Camera tools").click();
  await button(tools, "Use capture in memory").click();
  await expect(memory.getByText("Worker unavailable", { exact: true })).toBeVisible();
  await expect(memory.getByAltText("Selected recorded capture")).toHaveAttribute(
    "data-source-url", `/api/robots/alpha/recordings/${snapshot.id}/frames/0`);

  await memory.getByText("Register a viewpoint", { exact: true }).click();
  await memory.getByLabel("Region name").fill("Fleet observation room");
  await memory.getByLabel("Viewpoint name").fill("Alpha front camera");
  await button(memory, "Save viewpoint").click();
  await expect(memory.getByText("Fleet observation room · Alpha front camera", { exact: true })).toBeAttached();
  await memory.getByText("Create an episode", { exact: true }).click();
  await memory.getByLabel("New episode name").fill("Recorded Alpha view");
  await button(memory, "Create episode").click();
  const jobReply = page.waitForResponse(response =>
    response.url() === overviewUrl + "/captures" && response.request().method() === "POST");
  await button(memory, "Add saved capture to episode").click();
  const accepted = await jobReply;
  expect(accepted.status()).toBe(202);
  const queued = await accepted.json();
  const initial = await overview();
  expect(initial.worker).toBeNull();
  expect(queued).toMatchObject({ status: "queued", result: null });
  const capture = initial.captures[0];
  expect(capture).toMatchObject({ frame_id: snapshot.frame_id,
    provenance: { snapshot_id: snapshot.id, memory_source: "recorded_operator_capture" } });
  const storedImage = await page.request.get(base + "/evidence/" + capture.image_sha);
  expect(storedImage.status()).toBe(200);
  expect(createHash("sha256").update(await storedImage.body()).digest("hex")).toBe(capture.image_sha);
  report.observations.queued = { snapshot, queued, capture };
  await expect(jobStatus).toHaveText("queued");
  await save();

  step = "release a queued overview after the real cancellation";
  held = await holdResponse(page, overviewUrl);
  const older = await held.received();
  expect(older.body.jobs[0]).toMatchObject({ id: queued.id, status: "queued" });
  const cancelledReply = page.waitForResponse(response =>
    response.url() === overviewUrl + "/jobs/" + queued.id + "/cancel" && response.request().method() === "POST");
  await button(result, "Cancel job").click();
  const cancelled = await (await cancelledReply).json();
  expect(cancelled).toMatchObject({ id: queued.id, status: "cancelled", result: null });
  await expect(jobStatus).toHaveText("cancelled");
  await page.evaluate(() => {
    const region = document.querySelector(".research-memory");
    window.memoryStatusTrace = [];
    const observe = () => {
      const text = region.querySelector(".memory-result .badge")?.textContent;
      if (text && window.memoryStatusTrace.at(-1) !== text) window.memoryStatusTrace.push(text);
    };
    new MutationObserver(observe).observe(region, { subtree: true, childList: true, characterData: true });
    observe();
  });
  const nextCurrent = page.waitForResponse(async response =>
    isOverview(response.request()) && response.ok() &&
    (await response.json()).jobs[0]?.status === "cancelled", { timeout: 10000 });
  held.release();
  const delivery = await held.finished;
  await nextCurrent;
  await afterPaint();
  const statuses = await page.evaluate(() => window.memoryStatusTrace);
  if (statuses.includes("queued")) report.findings.push("The older overview restored queued after confirmed cancellation.");
  report.observations.cancelled = { id: queued.id, delivery, statuses };
  await shot("memory-overview-after-cancel");
  await save();

  step = "time out one overview read and recover while its response is withheld";
  const activeRequests = new Set();
  let peak = 0;
  page.on("request", request => {
    if (!isOverview(request)) return;
    activeRequests.add(request);
    peak = Math.max(peak, activeRequests.size);
  });
  page.on("requestfinished", request => activeRequests.delete(request));
  page.on("requestfailed", request => activeRequests.delete(request));
  held = await holdResponse(page, overviewUrl);
  const withheld = await held.received();
  const startedAt = performance.now();
  expect(withheld.body.jobs[0].status).toBe("cancelled");
  try {
    await expect(memory.getByText("Memory overview timed out. Retrying…", { exact: true })).toBeVisible({ timeout: 6000 });
  } finally {
    report.observations.stall = { peak, elapsedMs: Math.round(performance.now() - startedAt) };
    await save();
  }
  await expect(jobStatus).toHaveText("cancelled");
  await shot("memory-overview-timeout");
  await expect(memory.getByText("Memory overview timed out. Retrying…", { exact: true })).toHaveCount(0);
  held.release();
  await held.finished;
  await expect(jobStatus).toHaveText("cancelled");
  expect(peak).toBe(1);
  expect((await overview()).jobs).toEqual([cancelled]);
  await shot("memory-overview-recovered");

  for (const [id, before] of Object.entries(peersBefore)) {
    const current = await state(id);
    expect(current.camera.frame_id.split(":")[0]).toBe(before.split(":")[0]);
    expect(Number(current.camera.frame_id.split(":").at(-1))).toBeGreaterThan(Number(before.split(":").at(-1)));
    expect(current.control.armed).toBe(false);
  }
  expect(report.findings).toEqual([]);
  report.status = "PASS";
} catch (error) {
  report.status = "FAIL";
  report.failure = { step, message: String(error) };
  await shot("memory-overview-failure").catch(() => {});
  throw error;
} finally {
  held?.release();
  await save();
  await browser.close();
}
