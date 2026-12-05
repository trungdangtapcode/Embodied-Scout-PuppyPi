import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { writeFile } from "node:fs/promises";
import { chromium, expect, artifacts, button, credential, openWorkspaceTool, operatorUrl } from "../support/browser.mjs";
import { hitTarget } from "../../common/hit-target.mjs";
import { captureReferenceCrops } from "./reference-capture.mjs";

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const context = await browser.newContext({ viewport: { width: 1150, height: 760 } });
await context.addInitScript(() => {
  window.scoutPaints = [];
  window.addEventListener("puppypi-camera-painted", event => {
    window.scoutPaints = [...window.scoutPaints.slice(-31), event.detail];
  });
});
const page = await context.newPage();
page.setDefaultTimeout(7000);
const alpha = operatorUrl + "/api/robots/alpha";
const objectName = "Blue Gazebo block";
const checklistName = "Alpha block inspection";
const result = { steps: [], pageErrors: [] };
page.on("pageerror", error => result.pageErrors.push(error.message));
const save = () => writeFile(artifacts + "/checklists.json", JSON.stringify(result, null, 2) + "\n");
const open = name => openWorkspaceTool(page, name);
const capture = button(page, "Capture & record");
const findings = page.locator(".report-panel .findings");
const history = id => read(alpha + "/objects/" + id + "/history");
const sha256 = bytes => createHash("sha256").update(bytes).digest("hex");
const screenshot = name => page.screenshot({ path: artifacts + "/" + name + ".png" });
const lastPaint = () => page.evaluate(() => window.scoutPaints.at(-1) ?? null);
const inspection = async () => {
  await open("Missions");
  await expect(page.getByRole("group", { name: "Mission tools" })).toBeVisible();
  if (!(await page.locator('.workspace-tabs button[aria-pressed="true"]')
    .filter({ hasText: /^Checklists$/ }).count())) {
    await open("Checklists");
  }
  await expect(page.getByRole("heading", { name: "Checklist assessment" })).toBeVisible();
};
const observationCount = async id => (await history(id)).observations.length;
const stepDone = async (step, details) => { result.steps.push({ step, ...details }); await save(); };

async function read(url) {
  const response = await context.request.get(url);
  expect(response.ok(), await response.text()).toBe(true);
  return response.json();
}

async function selectRobot(id) {
  await page.getByRole("combobox", { name: "Select robot" }).selectOption(id);
  await page.waitForURL(operatorUrl + "/robots/" + id);
}

async function submit(action, url) {
  const pending = page.waitForResponse(response =>
    response.url() === url && response.request().method() === "POST");
  await action.click();
  const response = await pending;
  const text = await response.text();
  expect(response.ok(), text).toBe(true);
  const request = response.request();
  const sent = request.headers()["content-type"]?.includes("application/json") ? request.postDataJSON() : null;
  return { body: JSON.parse(text), sent };
}

async function assess(id, label) {
  const { body } = await submit(button(page, "Assess"), alpha + "/checklists/" + id + "/inspect");
  await expect(findings.getByText(label, { exact: true })).toBeVisible();
  return body;
}

async function fillObservation(id, visibility = "1") {
  const form = page.locator(".capture-panel form");
  await form.locator('select[name="object"]').selectOption(id);
  await form.getByLabel("Observed station").fill("Alpha workbench");
  await form.locator('select[name="visibility"]').selectOption(visibility);
}

async function assertPaintedRecord({ body, sent }) {
  const painted = await page.evaluate(id => window.scoutPaints.find(frame => frame.frame_id === id), sent.frame_id);
  expect(painted, "the submitted camera frame was painted").toBeTruthy();
  expect(body.captured_at).toBe(painted.captured_at);
  expect(body.source).toBe("operator");
  expect(body.mode).toBe("simulation");
  expect(body.provenance.session_id).toBe(sent.frame_id.split(":")[0]);
  expect(body.provenance.frame_id).toBe(sent.frame_id);
  return painted;
}

async function inspectFindingLayout(label, altText, reportId) {
  await page.getByLabel("Saved reports").selectOption(reportId);
  const image = findings.getByAltText(altText, { exact: true });
  await expect.poll(() => image.evaluate(node => node.complete && node.naturalWidth > 0)).toBe(true);
  await image.evaluate(node => node.closest(".finding").scrollIntoView({ block: "center", inline: "nearest" }));
  const layout = await image.evaluate(node => {
    const figure = node.closest("figure");
    const row = figure.parentElement;
    const name = row.querySelector("strong");
    const details = name.parentElement;
    const verdict = row.querySelector(".badge");
    const caption = figure.querySelector("figcaption");
    const box = element => element.getBoundingClientRect().toJSON();
    const regions = { row: box(row), figure: box(figure), image: box(node),
      caption: box(caption), details: box(details), verdict: box(verdict) };
    const inside = (inner, outer) => inner.left >= outer.left - 1 && inner.top >= outer.top - 1
      && inner.right <= outer.right + 1 && inner.bottom <= outer.bottom + 1;
    const separated = regions.image.bottom <= regions.caption.top + 1
      && regions.image.right <= regions.details.left + 1
      && regions.figure.right <= regions.details.left + 1
      && regions.details.right <= regions.verdict.left + 1;
    const contained = inside(regions.image, regions.figure) && inside(regions.caption, regions.figure)
      && [regions.figure, regions.details, regions.verdict].every(region => inside(region, regions.row))
      && details.scrollWidth <= details.clientWidth + 1;
    const fit = getComputedStyle(node).objectFit;
    const wholeImage = fit === "contain" || fit === "scale-down"
      || Math.abs(node.clientWidth / node.clientHeight - node.naturalWidth / node.naturalHeight) < 0.02;
    const occluded = Object.entries({ image: node, caption, name, verdict }).flatMap(([key, element]) => {
      const bounds = box(element);
      const hit = document.elementFromPoint(bounds.left + bounds.width / 2, bounds.top + bounds.height / 2);
      return element.contains(hit) ? [] : [{ key, coveringTag: hit?.tagName, coveringClass: hit?.className }];
    });
    return { regions, separated, contained, wholeImage,
      visibleWidth: regions.image.width, naturalSize: [node.naturalWidth, node.naturalHeight], occluded,
      imageSha: new URL(node.currentSrc).pathname.split("/").at(-1) };
  });
  await screenshot(label);
  return { label, reportId, ...layout };
}

let step = "upload an operator reference cut from Alpha's live image";
let releaseImage;
try {
  await page.goto(operatorUrl);
  await page.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await open("Open Field Console");
  await selectRobot("alpha");
  await open("Observe");
  await expect.poll(async () => (await lastPaint())?.frame_id).toBeTruthy();
  await screenshot("alpha-reference-source");
  // Operator-selected normalized crop of the blue block in the initial Gazebo view.
  const reference = await captureReferenceCrops(page, alpha, [[.035, .37, .15, .22]]);
  const [blue] = reference.crops;
  expect(blue.centreRgb[2]).toBeGreaterThan(blue.centreRgb[0]);
  await writeFile(artifacts + "/alpha-reference-crop.png", blue.bytes);
  const source = reference.capture.frame_id.split(":")[0];
  await open("Memory");
  await open("Library");
  await open("Upload references");
  const upload = page.getByRole("dialog", { name: "Upload reference images" });
  await upload.getByLabel("Object name").fill(objectName);
  await upload.locator('input[type="file"]').setInputFiles({
    name: "blue-block.png", mimeType: "image/png", buffer: blue.bytes,
  });
  const { body: object } = await submit(button(upload, "Save to library"), alpha + "/objects");
  await expect(page.getByRole("heading", { name: objectName })).toBeVisible();
  await stepDone(step, { objectId: object.id, source, frame: reference.capture.frame_id, referenceSha: sha256(blue.bytes) });

  step = "create and assess a checklist without a recorded observation";
  await inspection();
  await open("Create new");
  const dialog = page.getByRole("dialog", { name: "Create checklist" });
  await dialog.getByLabel("Checklist name").fill(checklistName);
  await dialog.getByLabel("Expected station").fill("Alpha workbench");
  await dialog.getByRole("checkbox", { name: objectName }).check();
  const { body: checklist } = await submit(button(dialog, "Create checklist"), alpha + "/checklists");
  const initial = await assess(checklist.id, "Unknown");
  await expect(findings.getByAltText("Enrollment reference only")).toBeVisible();
  expect(initial.findings[0].evidence).toEqual([]);
  await stepDone(step, { checklist: checklist.id, report: initial.id });

  step = "capture confirmed and later obstructed views, then review the historical Pass";
  await fillObservation(object.id);
  const clear = await submit(capture, alpha + "/observations");
  const painted = await assertPaintedRecord(clear);
  const passed = await assess(checklist.id, "Pass");
  expect(passed.findings[0].evidence[0].id).toBe(clear.body.id);
  await expect.poll(async () => (await lastPaint())?.frame_id).not.toBe(painted.frame_id);
  await fillObservation(object.id, "0.3");
  const obstructed = await submit(capture, alpha + "/observations");
  await assertPaintedRecord(obstructed);
  const later = await assess(checklist.id, "Unknown");
  expect(later.findings[0].evidence[0].id).toBe(obstructed.body.id);
  await page.getByLabel("Saved reports").selectOption(passed.id);
  await expect(findings.getByText("Pass", { exact: true })).toBeVisible();
  await screenshot("alpha-historical-pass");
  await stepDone(step, { captured: clear.sent.frame_id, clear: clear.body.id, obstructed: obstructed.body.id,
    reportIds: [passed.id, later.id] });

  step = "inspect reference and captured evidence on desktop and narrow landscape";
  const layouts = [];
  for (const [name, width, height] of [
    ["desktop", 1440, 900], ["wide-landscape", 900, 420], ["landscape", 667, 375], ["portrait", 390, 844],
  ]) {
    await page.setViewportSize({ width, height });
    layouts.push(await inspectFindingLayout(name + "-recorded-finding", "Recorded assertion image", passed.id));
    layouts.push(await inspectFindingLayout(name + "-reference-finding", "Enrollment reference only", initial.id));
  }
  await capture.evaluate(node => node.scrollIntoView({ block: "center", inline: "nearest" }));
  const portraitCapture = await hitTarget(capture);
  await screenshot("portrait-capture-action");
  await page.setViewportSize({ width: 1150, height: 760 });
  await page.getByLabel("Saved reports").selectOption(passed.id);
  await stepDone(step, { layouts, portraitCapture });

  step = "download the Pass and reopen it after switching robots";
  const downloading = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download report ZIP" }).click();
  const download = await downloading;
  const zip = artifacts + "/alpha-historical-pass.zip";
  await download.saveAs(zip);
  const entry = name => execFileSync("unzip", ["-p", zip, name]);
  const exported = JSON.parse(entry("report.json"));
  expect(exported.id).toBe(passed.id);
  expect(exported.method.learned_visual_inspection).toBe(false);
  const digest = clear.body.image_sha;
  expect(sha256(entry(exported.exported_images[digest]))).toBe(digest);
  await selectRobot("bravo");
  await inspection();
  await expect(page.getByText("No reports yet", { exact: true })).toBeVisible();
  await selectRobot("alpha");
  await inspection();
  await page.getByLabel("Saved reports").selectOption(passed.id);
  await expect(findings.getByText("Pass", { exact: true })).toBeVisible();
  await stepDone(step, { reportId: exported.id, digest, isolated: true });

  step = "try to capture before any camera image is painted after reloading";
  const allowed = new Promise(resolve => { releaseImage = resolve; });
  let fetched = false;
  await page.route("**/api/robots/alpha/frame.jpg?*", async route => {
    const response = await route.fetch();
    if (response.ok()) fetched = true;
    await allowed;
    await route.fulfill({ response }).catch(() => {});
  });
  await page.reload({ waitUntil: "domcontentloaded" });
  await inspection();
  await expect.poll(() => fetched).toBe(true);
  await expect.poll(async () => (await read(alpha + "/state")).camera.fresh).toBe(true);
  expect(await lastPaint()).toBeNull();
  await fillObservation(object.id);
  const before = await observationCount(object.id);
  const enabledBeforePaint = await capture.isEnabled();
  let responseBeforePaint;
  if (enabledBeforePaint) responseBeforePaint = await submit(capture, alpha + "/observations");
  const after = await observationCount(object.id);
  await screenshot("alpha-delayed-camera");
  const blank = await context.request.post(alpha + "/observations", {
    data: { object_id: object.id, frame_id: "", station: "Decode probe", assertion: "unknown", visibility: 1 },
  });
  const blankStatus = blank.status();
  const afterBlank = await observationCount(object.id);
  await stepDone(step, { before, enabledBeforePaint, responseBeforePaint, after, blankStatus, afterBlank });
  expect(enabledBeforePaint, "capture is disabled until the displayed frame is fresh").toBe(false);
  expect(after).toBe(before);
  expect(blankStatus).toBe(422);
  expect(afterBlank).toBe(before);

  step = "resume the actual camera response and save a newly painted frame";
  releaseImage();
  await expect.poll(async () => (await lastPaint())?.frame_id.split(":")[0]).toBe(source);
  await expect(capture).toBeEnabled();
  const recovered = await submit(capture, alpha + "/observations");
  await assertPaintedRecord(recovered);
  expect(await observationCount(object.id)).toBe(before + 1);
  expect((await read(alpha + "/state")).control.armed).toBe(false);
  await screenshot("alpha-camera-recovered");
  await stepDone(step, { frameId: recovered.sent.frame_id, observationId: recovered.body.id });
  expect(result.pageErrors).toEqual([]);
  step = "verify all observed report rows keep their image and labels separate";
  const wrongImages = layouts.filter(layout =>
    layout.imageSha !== (layout.reportId === passed.id ? digest : initial.findings[0].reference_image_sha));
  expect(wrongImages.map(layout => layout.label)).toEqual([]);
  const broken = layouts.filter(layout =>
    !layout.separated || !layout.contained || !layout.wholeImage || layout.visibleWidth < 64 || layout.occluded.length);
  expect(broken.map(({ label, separated, contained, wholeImage, visibleWidth, occluded }) =>
    ({ label, separated, contained, wholeImage, visibleWidth, occluded }))).toEqual([]);
  expect(portraitCapture.reachable).toBe(true);
} catch (error) {
  result.failure = { step, message: String(error) };
  await screenshot("checklists-failure").catch(() => {});
  throw error;
} finally {
  releaseImage?.();
  await save();
  await browser.close();
}
