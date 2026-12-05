import { chromium, expect } from "@playwright/test";
import { createHash } from "node:crypto";
import fs from "node:fs/promises";
import path from "node:path";
import { openWorkspaceTool } from "../../tests/acceptance/common/workspace-tools.mjs";

const [base, output, targetId, existingId, expectedRejection] = process.argv.slice(2);
const browser = await chromium.launch({ args: ["--disable-gpu"] });
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
const errors = [];
page.on("pageerror", error => errors.push(error.message));
const button = name => page.getByRole("button", { name, exact: true });
const write = (name, data) => fs.writeFile(path.join(output, name), JSON.stringify(data, null, 2) + "\n");
const shot = name => page.screenshot({ path: path.join(output, name) });
let step = "pair and open Station search from Missions";

async function read(pending) {
  const response = await pending;
  try {
    if (!response.ok()) throw new Error(`HTTP ${response.status()} from ${response.url()}: ${await response.text()}`);
    return await response.json();
  } finally {
    await response.dispose?.();
  }
}

const searchOverview = () => read(page.request.get(base + "/api/search"));
const exportRun = id => read(page.request.get(`${base}/api/search/${id}?export=true`));

try {
  await page.goto(base);
  await page.getByLabel("Pairing code").fill(process.env.PUPPYPI_OPERATOR_TOKEN);
  await button("Open Field Console").click();
  await button("Missions").click();
  await openWorkspaceTool(page, "Station search");
  const prior = await searchOverview();
  const runIds = prior.runs.map(run => run.id);
  let id = existingId;
  if (existingId) {
    expect(prior.worker?.alive ?? false).toBe(false);
    expect(prior.qualification.qualified).toBe(false);
    await page.getByRole("combobox", { name: "Search run" }).selectOption(existingId);
  } else {
    step = "start a new actual model search and capture its issued ID";
    await page.getByRole("combobox", { name: "Search target" }).selectOption(targetId);
    await expect(button("Start station search")).toBeEnabled({ timeout: 15000 });
    const started = page.waitForResponse(response => response.request().method() === "POST" &&
      response.url() === base + "/api/search");
    await button("Start station search").click();
    id = (await read(started)).id;
    expect(runIds).not.toContain(id);
  }

  step = "inspect the exact terminal search and its publication decision";
  let overview;
  await expect.poll(async () => {
    overview = await searchOverview();
    return overview.runs.find(run => run.id === id)?.status;
  }, { timeout: 900000, intervals: [600, 1000] }).toMatch(/^(completed|failed|cancelled)$/);
  const latest = await exportRun(id);
  overview.runs = overview.runs.map(run => run.id === id ? latest : run);
  await write("app-result.json", { overview, browserErrors: errors });
  if (expectedRejection) {
    expect(latest.status).toBe("failed");
    expect(latest.error.code).toBe("SEARCH_QUALITY_NOT_QUALIFIED");
    expect(overview.qualification.reason).toBe(expectedRejection);
    expect(overview.qualification.qualified).toBe(false);
    expect(overview.sightings).toEqual(prior.sightings);
    const readout = latest.events.filter(event => event.kind === "verification_evaluated").at(-1);
    expect(JSON.parse(readout.record_json).result.verdict).toBe("confirmed");
    await expect(page.locator(".search-verdict")).toContainText("failed");
    await shot("gallery-scope-rejected.png");
    expect(errors).toEqual([]);
    console.log(JSON.stringify({ id, expectedRejection, status: latest.status, newSightings: 0 }));
  } else {
    expect(latest.status).toBe("completed");
    expect(overview.qualification.qualified).toBe(!existingId);
    const matching = overview.sightings.filter(sighting => sighting.search_id === id);
    expect(matching).toHaveLength(1);
    expect(overview.sightings.length).toBe(prior.sightings.length + (existingId ? 0 : 1));
    const [sighting] = matching;
    expect(sighting.object_id).toBe(targetId);
    expect(sighting.current_state_established).toBe(false);
    await expect(page.locator(".search-verdict")).toContainText("completed");
    await shot("desktop-published.png");
    await page.setViewportSize({ width: 844, height: 390 });
    await page.locator(".search-verdict").scrollIntoViewIfNeeded();
    await shot("phone-published.png");

    step = "reload and open the target history in the Library";
    await page.reload();
    await button("Memory").click();
    await openWorkspaceTool(page, "Library");
    const objects = await read(page.request.get(base + "/api/objects"));
    const target = objects.find(object => object.id === targetId);
    if (!target) throw new Error("The evaluated gallery is missing from the Library.");
    await page.locator(".object-card").filter({ hasText: target.name }).click();
    const sightings = page.getByRole("region", { name: "Automatic model sightings", exact: true });
    await expect(sightings.getByRole("heading", { name: "Automatic model sightings" })).toBeVisible();
    await expect(sightings).toContainText(sighting.station);
    await sightings.scrollIntoViewIfNeeded();
    await shot("phone-library-history.png");
    const history = await read(page.request.get(`${base}/api/objects/${targetId}/history`));
    expect(history.automatic_sightings.find(row => row.search_id === id)).toEqual(sighting);
    await button("Close").click();

    step = "ask Room for the last recorded sighting through the UI";
    await openWorkspaceTool(page, "Room memory");
    const room = await read(page.request.get(base + "/api/room"));
    const row = room.timeline.find(item => item.source === "model_inference" && item.provenance?.search_id === id);
    expect(row?.object_id).toBe(targetId);
    expect(row?.station).toBe(sighting.station);
    expect(sighting.evidence_views.some(view => view.frame.image_sha === row.image_sha)).toBe(true);
    await page.getByText("Recorded sightings and queries", { exact: true }).click();
    await page.getByLabel("Question", { exact: true }).selectOption("last_seen");
    await page.getByLabel("Object", { exact: true }).selectOption(targetId);
    const query = page.waitForResponse(response => response.request().method() === "POST" &&
      response.url() === base + "/api/room/queries");
    await button("Ask from evidence").click();
    const answer = await read(query);
    expect(answer.status).toBe("supported");
    expect(answer.evidence.some(item => item.id === row.id && item.image_sha === row.image_sha)).toBe(true);
    const card = page.getByRole("region", { name: "Room answer", exact: true });
    await expect(card).toContainText(sighting.station);
    await expect(card).toContainText("Automatic model sighting");
    const image = card.getByRole("img", { name: `Evidence at ${sighting.station}` });
    await expect.poll(() => image.evaluate(node => node.naturalWidth)).toBeGreaterThan(0);
    const assetUrl = await image.evaluate(node => node.currentSrc);
    const asset = await page.request.get(assetUrl);
    try {
      expect(asset.status()).toBe(200);
      expect(createHash("sha256").update(await asset.body()).digest("hex")).toBe(row.image_sha);
    } finally {
      await asset.dispose();
    }
    await card.scrollIntoViewIfNeeded();
    await shot("phone-room-answer.png");
    expect(errors).toEqual([]);
    if (existingId) expect((await searchOverview()).runs.map(run => run.id)).toEqual(runIds);
    const evidenceMode = existingId ? "saved_model_sighting_review" : "fresh_actual_model_search";
    await write("history-result.json", { history, room, answer, browserErrors: errors, evidenceMode });
    console.log(JSON.stringify({ status: latest.status, search_id: id, qualifiedNow: overview.qualification.qualified, evidenceMode }));
  }
} catch (error) {
  await shot("browser-failure.png").catch(() => {});
  await write("browser-failure.json", { step, error: String(error), pageErrors: errors });
  throw error;
} finally {
  await browser.close();
}
