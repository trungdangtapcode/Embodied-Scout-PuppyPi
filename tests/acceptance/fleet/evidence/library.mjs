import { createHash } from "node:crypto";
import { writeFile } from "node:fs/promises";
import { hitTarget } from "../../common/hit-target.mjs";
import { chromium, expect, artifacts, button, credential, holdResponse, openWorkspaceTool, operatorUrl } from "../support/browser.mjs";
import { captureReferenceCrops } from "./reference-capture.mjs";

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const page = await browser.newPage({ viewport: { width: 1120, height: 750 } });
page.setDefaultTimeout(8000);
await page.addInitScript(() => {
  window.addEventListener("puppypi-camera-painted", event => {
    window.paintedLibraryFrame = event.detail.frame_id;
  });
});
const alpha = operatorUrl + "/api/robots/alpha";
const firstName = "Blue block";
const secondName = "Orange block";
const renamed = "Blue reference block";
const test = { steps: [], findings: [], pageErrors: [] };
page.on("pageerror", error => test.pageErrors.push(error.message));
const save = () => writeFile(artifacts + "/library.json", JSON.stringify(test, null, 2) + "\n");
const stage = async (name, details) => { test.steps.push({ name, ...details }); await save(); };
const shot = filename => page.screenshot({ path: artifacts + "/" + filename + ".png" });
const open = name => openWorkspaceTool(page, name);
const library = async () => { await open("Memory"); await open("Library"); };
const checklists = async () => { await open("Missions"); await open("Checklists"); };
const historyUrl = id => alpha + "/objects/" + id + "/history";
const dialog = page.getByRole("dialog");
const photo = dialog.locator(".observation-row img");
const card = name => page.getByRole("button").filter({ has: page.getByRole("heading", { name, exact: true }) });

async function read(url, format = "json") {
  const response = await page.request.get(url);
  try {
    expect(response.ok(), await response.text()).toBe(true);
    return await response[format]();
  } finally {
    await response.dispose();
  }
}

async function action(locator, url, method = "POST") {
  const result = page.waitForResponse(response =>
    response.url() === url && response.request().method() === method);
  await locator.click();
  const response = await result;
  expect(response.ok(), await response.text()).toBe(true);
  return response.json();
}

async function selectRobot(id) {
  const picker = page.getByRole("combobox", { name: "Select robot" });
  await picker.selectOption(id);
  await page.waitForURL(operatorUrl + "/robots/" + id);
  await expect(picker).toHaveValue(id);
  await expect(picker).toBeEnabled();
}

async function prepareUpload(name) {
  await open("Upload references");
  const upload = page.getByRole("dialog", { name: "Upload reference images" });
  await upload.getByLabel("Object name").fill(name);
  return upload;
}

async function record(objectId, station) {
  const form = page.locator(".capture-panel form");
  await form.locator('select[name="object"]').selectOption(objectId);
  await form.getByLabel("Observed station").fill(station);
  const result = await action(button(form, "Capture & record"), alpha + "/observations");
  expect(result.object_id).toBe(objectId);
  expect(result.source).toBe("operator");
  expect(result.mode).toBe("simulation");
  expect(result.provenance.frame_id).toBeTruthy();
  return result;
}

let held;
let step = "record two independently labelled camera observations and an assessment";
try {
  await page.goto(operatorUrl);
  await page.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await open("Open Field Console");
  await selectRobot("alpha");
  await open("Observe");
  await expect(button(page, "Capture")).toBeEnabled();
  // Operator-selected blue and orange blocks in the initial Gazebo scene.
  const reference = await captureReferenceCrops(page, alpha, [[.035, .37, .15, .22], [.50, .36, .15, .22]]);
  const [blue, orange] = reference.crops;
  expect(blue.centreRgb[2]).toBeGreaterThan(blue.centreRgb[0]);
  expect(orange.centreRgb[0]).toBeGreaterThan(orange.centreRgb[2]);
  await writeFile(artifacts + "/library-reference-frame.jpg", reference.jpeg);
  await writeFile(artifacts + "/blue-reference.png", blue.bytes);
  await writeFile(artifacts + "/orange-reference.png", orange.bytes);
  await library();

  step = "reject a partially unreadable reference batch and correct it in the open dialog";
  await page.setViewportSize({ width: 900, height: 420 });
  const uploadDialog = await prepareUpload(firstName);
  const files = uploadDialog.getByLabel("Choose reference images");
  const original = { name: "blue.png", mimeType: "image/png", buffer: blue.bytes };
  await files.setInputFiles([
    original,
    { ...original, name: "interrupted.png", buffer: blue.bytes.subarray(0, 24) },
  ]);
  const rejection = page.waitForResponse(response =>
    response.url() === alpha + "/objects" && response.request().method() === "POST");
  const saveReference = button(uploadDialog, "Save to library");
  await saveReference.click();
  const rejected = await rejection;
  const rejectionBody = await rejected.json();
  expect(rejected.status()).toBe(422);
  expect(await read(alpha + "/objects?archived=true")).toEqual([]);
  await expect(saveReference).toBeEnabled();
  const error = uploadDialog.getByRole("alert").filter({ hasText: rejectionBody.detail });
  const localError = await error.isVisible();
  if (!localError) test.findings.push({
    step, localError, message: rejectionBody.detail, dialogText: await uploadDialog.innerText(),
  });
  if (localError) await expect(error).toBeInViewport({ ratio: 0.99 });
  await expect(saveReference).toBeInViewport({ ratio: 0.99 });
  await shot("library-invalid-reference-batch");
  await expect(uploadDialog.getByLabel("Object name")).toHaveValue(firstName);
  await files.setInputFiles(original);
  const first = await action(saveReference, alpha + "/objects");
  await expect(uploadDialog).toHaveCount(0);
  expect(first.references).toHaveLength(1);
  expect(first.references[0].lineage.source).toBe("user_file_upload");
  const saved = await read(alpha + "/evidence/" + first.references[0].image_sha, "body");
  const decoded = await page.evaluate(async pair => {
    return Promise.all(pair.map(async data => {
      const image = new Image();
      image.src = "data:image/png;base64," + data;
      await image.decode();
      const canvas = document.createElement("canvas");
      canvas.width = image.naturalWidth;
      canvas.height = image.naturalHeight;
      const context = canvas.getContext("2d");
      context.drawImage(image, 0, 0);
      return {
        width: canvas.width,
        height: canvas.height,
        rgba: Array.from(context.getImageData(0, 0, canvas.width, canvas.height).data),
      };
    }));
  }, [blue.bytes.toString("base64"), saved.toString("base64")]);
  expect(decoded[0]).toEqual(decoded[1]);
  await stage(step, {
    status: rejected.status(), message: rejectionBody.detail, localError,
    correctedObject: first.id, reference: first.references[0].image_sha,
    viewport: page.viewportSize(),
    decoded: { width: decoded[1].width, height: decoded[1].height, exactPixels: true },
  });

  step = "keep Drive controls available while the Library confirmation is visible";
  await open("Drive");
  const notice = page.getByRole("status").filter({ hasText: "Object saved to the library." });
  const arm = button(page, "Arm controls");
  const stop = button(page, "STOP");
  const driveLayouts = [];
  for (const [width, height] of [[900, 420], [667, 375]]) {
    await page.setViewportSize({ width, height });
    await expect(notice).toBeVisible();
    await expect(arm).toBeEnabled();
    await expect(arm).toBeInViewport({ ratio: 0.99 });
    const layout = { viewport: page.viewportSize(), notice: await notice.boundingBox(),
      arm: await hitTarget(arm), stop: await hitTarget(stop) };
    driveLayouts.push(layout);
    expect(layout.arm.reachable).toBe(true);
    expect(layout.stop.reachable).toBe(true);
    await shot(`library-confirmation-drive-${width}`);
  }
  const beforeStop = (await read(alpha + "/state")).control.last_ack_at;
  await action(stop, alpha + "/stop");
  let stopped;
  await expect.poll(async () => {
    stopped = (await read(alpha + "/state")).control;
    return !stopped.armed && stopped.stop_acknowledged && stopped.last_ack_at !== beforeStop;
  }).toBe(true);
  await library();
  await expect(notice).toBeVisible();
  await stage(step, { driveLayouts, zeroAcknowledgedAt: stopped.last_ack_at });
  await page.setViewportSize({ width: 1120, height: 750 });

  step = "reopen an upload before the previous successful response arrives";
  const oldUpload = await prepareUpload(secondName);
  await oldUpload.getByLabel("Choose reference images").setInputFiles({
    name: "orange.png", mimeType: "image/png", buffer: orange.bytes,
  });
  held = await holdResponse(page, alpha + "/objects");
  await button(oldUpload, "Save to library").click();
  const uploaded = await held.received();
  expect(uploaded.status).toBe(200);
  const second = uploaded.body;
  expect(second.name).toBe(secondName);
  await page.keyboard.press("Escape");
  await expect(oldUpload).toHaveCount(0);
  const currentUpload = await prepareUpload("Unsaved reference");
  await currentUpload.getByLabel("Choose reference images").setInputFiles(original);
  await expect(button(currentUpload, "Save to library")).toBeDisabled();
  held.release();
  await held.finished;
  await expect(card(secondName)).toHaveCount(1);
  const stillOpen = await currentUpload.isVisible();
  if (stillOpen) {
    await expect(button(currentUpload, "Save to library")).toBeEnabled();
    await expect(currentUpload.getByLabel("Object name")).toHaveValue("Unsaved reference");
    expect(await currentUpload.getByLabel("Choose reference images").evaluate(input => input.files[0]?.name))
      .toBe(original.name);
  } else {
    test.findings.push({ step, stillOpen });
  }
  await shot("library-after-delayed-upload");
  await stage(step, { savedObject: second.id, newDialogRemainedOpen: stillOpen });
  if (stillOpen) await page.keyboard.press("Escape");
  await expect(currentUpload).toHaveCount(0);
  expect((await read(alpha + "/objects")).map(item => item.name).sort()).toEqual([firstName, secondName].sort());

  step = "record two independently labelled camera observations and an assessment";
  expect(first.references[0].image_sha).not.toBe(second.references[0].image_sha);
  await checklists();
  const firstObservation = await record(first.id, "Shelf");
  const firstSequence = Number(firstObservation.provenance.frame_id.split(":").at(-1));
  await expect.poll(async () => {
    const painted = await page.evaluate(() => window.paintedLibraryFrame);
    return Number(painted?.split(":").at(-1) ?? 0);
  }).toBeGreaterThan(firstSequence);
  const secondObservation = await record(second.id, "Table");
  expect(secondObservation.provenance.frame_id).not.toBe(firstObservation.provenance.frame_id);
  await open("Create new");
  await dialog.getByLabel("Checklist name").fill("Stored Alpha assessment");
  await dialog.getByLabel("Expected station").fill("Shelf");
  await dialog.getByRole("checkbox", { name: firstName }).check();
  const checklist = await action(button(dialog, "Create checklist"), alpha + "/checklists");
  const report = await action(button(page, "Assess"), alpha + "/checklists/" + checklist.id + "/inspect");
  expect(report.summary.pass).toBe(1);
  expect(report.findings[0].evidence[0].id).toBe(firstObservation.id);
  await stage(step, {
    reference: { frameId: reference.capture.frame_id, blue: first.references[0].image_sha,
      orange: second.references[0].image_sha },
    first: firstObservation, second: secondObservation, report: report.id,
  });

  step = "deliver a real rename response after switching to another object's history";
  await library();
  await card(firstName).click();
  await expect(dialog.getByText("Present · Shelf", { exact: true })).toBeVisible();
  held = await holdResponse(page, alpha + "/objects/" + first.id);
  await dialog.getByLabel("Object name").fill(renamed);
  await button(dialog, "Rename").click();
  const patch = await held.received();
  expect(patch.status).toBe(200);
  expect(patch.body.name).toBe(renamed);
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);
  await card(secondName).click();
  await expect(dialog.getByText("Present · Table", { exact: true })).toBeVisible();
  held.release();
  const delivery = await held.finished;
  await expect(card(renamed)).toHaveCount(1);
  const title = await dialog.getAttribute("aria-label");
  const image = await photo.getAttribute("src");
  const station = await dialog.locator(".observation-row strong").innerText();
  expect(image).toContain(secondObservation.image_sha);
  if (title !== secondName || station !== "Present · Table") test.findings.push({ step, title, image, station });
  await shot("library-after-delayed-rename");
  await stage(step, { title, image, station, delivery, renamedObject: patch.body.id });
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);

  step = "drop delivery of a genuine history response and retry without changing object";
  const failed = page.waitForEvent("requestfailed", request => request.url() === historyUrl(second.id));
  await page.route(historyUrl(second.id), async route => {
    const original = await route.fetch();
    expect(original.status()).toBe(200);
    await route.abort("failed");
  }, { times: 1 });
  await card(secondName).click();
  await failed;
  await expect.poll(() => page.evaluate(() =>
    !!document.querySelector("dialog[open] [role=alert], .console-notice"))).toBe(true);
  const retry = button(dialog, "Retry");
  const retryAvailable = await retry.isVisible();
  if (!retryAvailable) test.findings.push({ step, retryAvailable, text: await dialog.innerText() });
  await shot("library-history-delivery-failed");
  if (retryAvailable) {
    await retry.click();
  } else {
    await page.keyboard.press("Escape");
    await expect(dialog).toHaveCount(0);
    await card(secondName).click();
  }
  await expect(dialog.getByText("Present · Table", { exact: true })).toBeVisible();
  expect(await photo.getAttribute("src")).toContain(secondObservation.image_sha);
  await stage(step, { retryAvailable, observation: secondObservation.id });
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);

  step = "archive the renamed object and reopen its original report after switching robots";
  await card(renamed).click();
  await expect(dialog.getByText("Present · Shelf", { exact: true })).toBeVisible();
  page.once("dialog", confirmation => confirmation.accept());
  const archived = await action(button(dialog, "Archive object"), alpha + "/objects/" + first.id, "DELETE");
  expect(archived.archived_at).toBeTruthy();
  await expect(card(renamed)).toHaveCount(0);
  expect((await read(alpha + "/objects?archived=true")).some(object => object.id === first.id && object.archived_at)).toBe(true);
  const old = await read(historyUrl(first.id));
  expect(old.observations[0].id).toBe(firstObservation.id);
  const bytes = await read(alpha + "/evidence/" + firstObservation.image_sha, "body");
  expect(createHash("sha256").update(bytes).digest("hex")).toBe(firstObservation.image_sha);
  await selectRobot("bravo");
  await library();
  await expect(card(secondName)).toHaveCount(0);
  await selectRobot("alpha");
  await library();
  await expect(card(secondName)).toBeVisible();
  await expect(card(renamed)).toHaveCount(0);
  await checklists();
  const reports = await read(alpha + "/reports");
  expect(reports.find(saved => saved.id === report.id)).toEqual(report);
  await expect(page.locator(".findings").getByText("Pass", { exact: true })).toBeVisible();
  await shot("library-archived-report");
  await stage(step, { archived: archived.id, storedEvidence: firstObservation.image_sha, report: report.id });
  expect(test.findings).toEqual([]);
  expect(test.pageErrors).toEqual([]);
} catch (error) {
  test.failure = { step, message: String(error) };
  await shot("library-failure").catch(() => {});
  throw error;
} finally {
  held?.release();
  await save();
  await browser.close();
}
