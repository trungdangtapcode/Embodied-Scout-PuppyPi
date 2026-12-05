import { createHash } from "node:crypto";
import { readFile, writeFile } from "node:fs/promises";
import { chromium, expect, artifacts, button, credential, holdResponse, openWorkspaceTool, operatorUrl } from "../support/browser.mjs";
import { captureReferenceCrops } from "./reference-capture.mjs";

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const page = await browser.newPage({ viewport: { width: 1100, height: 730 } });
page.setDefaultTimeout(8000);
await page.addInitScript(() => {
  window.addEventListener("puppypi-camera-painted", event => {
    window.roomPaint = event.detail.frame_id;
  });
});
const alpha = operatorUrl + "/api/robots/alpha";
const queryUrl = alpha + "/room/queries";
const result = { stages: [], findings: [], pageErrors: [] };
page.on("pageerror", error => result.pageErrors.push(error.message));
const save = () => writeFile(artifacts + "/room-queries.json", JSON.stringify(result, null, 2) + "\n");
const stage = async (step, details) => { result.stages.push({ step, ...details }); await save(); };
const shot = name => page.screenshot({ path: artifacts + "/" + name + ".png" });
const open = name => openWorkspaceTool(page, name);
const room = page.locator(".room-console");
const ask = room.locator(".ask-room");
const answer = page.getByRole("region", { name: "Room answer" });
const question = ask.getByRole("combobox", { name: "Question" });
const object = ask.getByRole("combobox", { name: "Object" });
const saved = ask.locator(".recent-answers");
const blueName = "Blue block";
const orangeName = "Orange block";

async function responseBody(url, format = "json") {
  const reply = await page.request.get(url);
  try {
    expect(reply.ok(), await reply.text()).toBe(true);
    return await reply[format]();
  } finally {
    await reply.dispose();
  }
}

async function submit(control, url) {
  const pending = page.waitForResponse(r => r.url() === url && r.request().method() === "POST");
  await control.click();
  const reply = await pending;
  expect(reply.ok(), await reply.text()).toBe(true);
  return reply.json();
}

async function selectRobot(id) {
  await page.getByRole("combobox", { name: "Select robot" }).selectOption(id);
  await page.waitForURL(operatorUrl + "/robots/" + id);
}

async function upload(name, reference) {
  await open("Upload references");
  const dialog = page.getByRole("dialog", { name: "Upload reference images" });
  await dialog.getByLabel("Object name").fill(name);
  await dialog.locator('input[type="file"]').setInputFiles({
    name: "reference.png", mimeType: "image/png", buffer: reference,
  });
  return submit(button(dialog, "Save to library"), alpha + "/objects");
}

async function record(id, station) {
  const form = page.locator(".capture-panel form");
  await form.locator('select[name="object"]').selectOption(id);
  await form.getByLabel("Observed station").fill(station);
  const output = await submit(button(form, "Capture & record"), alpha + "/observations");
  expect(output.object_id).toBe(id);
  expect(output.source).toBe("operator");
  expect(output.mode).toBe("simulation");
  return output;
}

async function showRoom() {
  await open("Memory");
  await open("Room memory");
  const summary = room.getByText("Recorded sightings and queries", { exact: true });
  const group = summary.locator("xpath=ancestor::details[1]");
  if (await group.getAttribute("open") === null) await summary.click();
}

async function chooseSaved(name) {
  if (await saved.getAttribute("open") === null) await saved.locator("summary").click();
  await saved.getByRole("button", { name, exact: true }).click();
}

async function recordRoomLayout() {
  const geometry = await room.locator(".room-workspace").evaluate(workspace => {
    const regions = workspace.querySelector(".room-regions").getBoundingClientRect();
    const questions = workspace.querySelector(".ask-room").getBoundingClientRect();
    const range = workspace.querySelector(".time-range").getBoundingClientRect();
    const [from, until] = [...workspace.querySelectorAll(".time-range input")].map(input => input.getBoundingClientRect());
    return {
      workspaceWidth: workspace.getBoundingClientRect().width,
      questionWidth: questions.width,
      questionsBelowRegions: questions.top >= regions.bottom,
      rangeWidth: range.width,
      fromWidth: from.width,
      untilWidth: until.width,
      untilBelowFrom: until.top >= from.bottom,
    };
  });
  expect(geometry.questionsBelowRegions).toBe(true);
  expect(geometry.questionWidth).toBeCloseTo(geometry.workspaceWidth, 0);
  expect(geometry.untilBelowFrom).toBe(true);
  expect(geometry.fromWidth).toBeCloseTo(geometry.rangeWidth, 0);
  expect(geometry.untilWidth).toBeCloseTo(geometry.rangeWidth, 0);
  return geometry;
}

let held;
let step = "prepare two actual Alpha sighting records";
try {
  await page.goto(operatorUrl);
  await page.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await open("Open Field Console");
  await selectRobot("alpha");
  await open("Observe");
  const reference = await captureReferenceCrops(page, alpha, [[.035, .37, .15, .22], [.50, .36, .15, .22]]);
  const [blueCrop, orangeCrop] = reference.crops;
  expect(blueCrop.centreRgb[2]).toBeGreaterThan(blueCrop.centreRgb[0]);
  expect(orangeCrop.centreRgb[0]).toBeGreaterThan(orangeCrop.centreRgb[2]);
  await writeFile(artifacts + "/room-reference-frame.jpg", reference.jpeg);
  await open("Memory");
  await open("Library");
  const blue = await upload(blueName, blueCrop.bytes);
  const orange = await upload(orangeName, orangeCrop.bytes);
  await open("Missions");
  await open("Checklists");
  const blueSighting = await record(blue.id, "Shelf");
  const sequence = Number(blueSighting.provenance.frame_id.split(":").at(-1));
  await expect.poll(async () => {
    const displayed = await page.evaluate(() => window.roomPaint);
    return Number(displayed?.split(":").at(-1) ?? 0);
  }).toBeGreaterThan(sequence);
  const orangeSighting = await record(orange.id, "Table");
  expect(orangeSighting.provenance.frame_id).not.toBe(blueSighting.provenance.frame_id);
  await button(page, "Dismiss notification").click();
  await stage(step, { blue: blueSighting, orange: orangeSighting, referenceFrame: reference.capture.frame_id });

  step = "save Orange's historical point sighting";
  await showRoom();
  await object.selectOption(orange.id);
  const last = await submit(button(ask, "Ask from evidence"), queryUrl);
  expect(last.status).toBe("supported");
  expect(last.evidence[0].id).toBe(orangeSighting.id);
  await expect(answer.getByRole("heading", { name: orangeName, exact: true })).toBeVisible();
  const orangeImage = answer.getByAltText("Evidence at Table");
  await expect(orangeImage).toHaveAttribute("src", "/api/robots/alpha/evidence/" + orangeSighting.image_sha);
  await stage(step, { answer: last.id, source: last.evidence[0].id });

  step = "deliver Blue's old response after explicitly opening Orange's saved answer";
  await object.selectOption(blue.id);
  held = await holdResponse(page, queryUrl);
  await button(ask, "Ask from evidence").click();
  const queued = await held.received();
  expect(queued.status).toBe(200);
  expect(queued.body.object_id).toBe(blue.id);
  expect(queued.body.evidence[0].id).toBe(blueSighting.id);
  await object.selectOption(orange.id);
  await question.selectOption("seen_during");
  await chooseSaved("Orange block Last seen");
  await expect(answer.getByRole("heading", { name: orangeName, exact: true })).toBeVisible();
  const desktopLayout = await recordRoomLayout();
  held.release();
  const delivery = await held.finished;
  await expect(saved.getByRole("button", { name: "Blue block Last seen", exact: true })).toHaveCount(1);
  const shown = await answer.getByRole("heading").innerText();
  if (shown !== orangeName) testFind("older query replaced the selected saved answer", { shown });
  const overview = await responseBody(alpha + "/room");
  expect(overview.recent_queries.some(query => query.id === queued.body.id)).toBe(true);
  await answer.scrollIntoViewIfNeeded();
  await shot("room-after-delayed-answer");
  await stage(step, { shown, delayedQuery: queued.body.id, delivery, desktopLayout });

  step = "export the selected saved answer and verify its source image";
  await page.setViewportSize({ width: 900, height: 420 });
  await chooseSaved("Orange block Last seen");
  const downloading = page.waitForEvent("download");
  await button(answer, "Download answer").click();
  const download = await downloading;
  const path = artifacts + "/orange-room-answer.json";
  await download.saveAs(path);
  const exported = JSON.parse(await readFile(path, "utf8"));
  expect(exported.id).toBe(last.id);
  expect(exported.object_id).toBe(orange.id);
  expect(exported.evidence[0].id).toBe(orangeSighting.id);
  const evidence = await responseBody(alpha + "/evidence/" + exported.evidence[0].image_sha, "body");
  expect(createHash("sha256").update(evidence).digest("hex")).toBe(orangeSighting.image_sha);
  await stage(step, { answer: exported.id, digest: orangeSighting.image_sha, viewport: page.viewportSize() });

  step = "ask a time-range question using relay timestamps with no verified bounds";
  await question.selectOption("last_seen");
  await question.selectOption("seen_during");
  if (await answer.isVisible()) testFind("an edited question still displays a previous answer", {});
  await ask.getByLabel("Region", { exact: true }).fill("Table");
  await button(ask, "Use latest hour").click();
  const landscapeLayout = await recordRoomLayout();
  const seen = await submit(button(ask, "Ask from evidence"), queryUrl);
  expect(seen.kind).toBe("seen_during");
  expect(seen.continuous_coverage_verified).toBe(false);
  expect(seen.status).toBe("unknown");
  expect(seen.reason).toBe("capture_time_or_visibility_unknown");
  await expect(answer.getByText("Unknown", { exact: true })).toBeVisible();
  const questionShown = await answer.getByText("Seen during a time range", { exact: true }).isVisible();
  if (!questionShown) testFind("a result does not identify its question", { question: seen.kind });
  await question.selectOption("stayed_at");
  const stayed = await submit(button(ask, "Ask from evidence"), queryUrl);
  expect(stayed.kind).toBe("stayed_at");
  expect(stayed.status).toBe("unknown");
  expect(stayed.continuous_coverage_verified).toBe(false);
  await expect(answer.getByText("Unknown", { exact: true })).toBeVisible();
  await answer.scrollIntoViewIfNeeded();
  await shot("room-interval-unknown");
  await room.locator(".room-regions").getByRole("button").filter({
    has: page.getByText("Shelf", { exact: true }),
  }).click();
  if (await answer.isVisible()) testFind("changing the query region still displays the previous range", {});
  const storedQueries = (await responseBody(alpha + "/room")).recent_queries.map(query => query.id).sort();
  expect(storedQueries).toEqual([last.id, queued.body.id, seen.id, stayed.id].sort());
  await stage(step, { seen: seen.id, stayed: stayed.id, reason: seen.reason, questionShown, landscapeLayout });

  step = "switch robots and return to the originally saved answer";
  await selectRobot("bravo");
  await showRoom();
  await expect(ask.getByRole("heading", { name: "Ask Room" })).toBeVisible();
  await expect(saved).toHaveCount(0);
  await selectRobot("alpha");
  await showRoom();
  await chooseSaved("Orange block Last seen");
  await expect(answer.getByRole("heading", { name: orangeName, exact: true })).toBeVisible();
  expect((await responseBody(alpha + "/state")).control.armed).toBe(false);
  await stage(step, { initialAnswer: last.id, isolated: true });
  expect(result.findings).toEqual([]);
  expect(result.pageErrors).toEqual([]);
} catch (error) {
  result.failure = { step, message: String(error) };
  await shot("room-queries-failure").catch(() => {});
  throw error;
} finally {
  held?.release();
  await save();
  await browser.close();
}

function testFind(reason, details) {
  result.findings.push({ step, reason, ...details });
}
