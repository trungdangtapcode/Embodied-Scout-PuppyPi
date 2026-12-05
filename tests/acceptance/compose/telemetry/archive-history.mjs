import { execFileSync } from "node:child_process";
import { writeFile } from "node:fs/promises";
import { join } from "node:path";
import { chromium, expect } from "../../../../web/node_modules/@playwright/test/index.mjs";
import { admin, artifacts, button, credential, operator } from "../browser.mjs";

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const context = await browser.newContext({ viewport: { width: 900, height: 420 }, acceptDownloads: true });
const page = await context.newPage();
const dashboard = await (await browser.newContext()).newPage();
const panel = page.getByRole("dialog", { name: "Telemetry Console" });
const picker = panel.getByRole("combobox", { name: "Telemetry session" });
const exportPage = button(panel, "Export this page · MCAP");
const stateLabel = panel.locator(".telemetry-state");
const module = dashboard.locator(".module-row").filter({ hasText: "psutil and MCAP" });
const api = operator + "/api";
const history = id => `/telemetry/sessions/${id}`;
const archiveRow = (id, container = panel) => container.locator(".telemetry-session").filter({ hasText: id });
const hold = Promise.withResolvers();
const committed = Promise.withResolvers();
const report = { adminActions: [] };
const save = () => writeFile(join(artifacts, "archive-history.json"), JSON.stringify(report, null, 2) + "\n");
let step = "pair and create two completed archives through Admin";

async function get(path) {
  const reply = await context.request.get(api + path);
  try {
    expect(reply.status()).toBe(200);
    return await reply.json();
  } finally {
    await reply.dispose();
  }
}

async function manage(action, label) {
  step = `use Admin to ${action} recording`;
  await dashboard.bringToFront();
  const [response] = await Promise.all([
    dashboard.waitForResponse(r => r.url() === admin + "/api/modules/telemetry/" + action),
    button(module, label).click(),
  ]);
  report.adminActions.push({ action, status: response.status() });
  await save();
  expect(response.status()).toBe(200);
}

async function remove(id, actor = page, container = panel) {
  actor.once("dialog", dialog => dialog.accept());
  await button(archiveRow(id, container), "Delete").click();
}

async function abandonDeleteCheck(id) {
  const reply = Promise.withResolvers();
  const release = Promise.withResolvers();
  const finished = Promise.withResolvers();
  const observation = { archive: id, confirmations: 0, mutations: 0 };
  const path = api + history(id);
  const confirm = async dialog => {
    observation.confirmations++;
    await dialog.dismiss();
  };
  const request = accepted => {
    if (accepted.method() === "DELETE" && accepted.url() === path) observation.mutations++;
  };
  await page.route(path, async route => {
    let response;
    try {
      response = await route.fetch({ timeout: 5000 });
      reply.resolve(response.status());
      await release.promise;
      await route.fulfill({ response });
      finished.resolve("released");
    } catch (error) {
      reply.reject(error);
      finished.resolve("browser cancelled the request");
    } finally {
      await response?.dispose();
    }
  }, { times: 1 });
  page.on("dialog", confirm);
  page.on("request", request);
  try {
    const started = page.waitForRequest(r => r.url() === path && r.method() === "GET");
    await button(archiveRow(id), "Delete").click();
    await started;
    observation.checkStatus = await reply.promise;
    expect(observation.checkStatus).toBe(200);
    await button(panel, "Signals").click();
    release.resolve();
    observation.delivery = await finished.promise;
    await button(panel, "Sessions").click();
    await expect(button(archiveRow(id), "Delete")).toBeEnabled();
    expect((await get("/telemetry")).sessions.some(session => session.id === id)).toBe(true);
    expect(observation.confirmations).toBe(0);
    expect(observation.mutations).toBe(0);
    return observation;
  } finally {
    release.resolve();
    page.off("dialog", confirm);
    page.off("request", request);
  }
}

function inspectDownload(path) {
  return JSON.parse(execFileSync("uv", ["run", "--locked", "--extra", "dev", "python", "-c", `
from base64 import b64decode
from hashlib import sha256
import json
import sys
from mcap.reader import make_reader

with open(sys.argv[1], 'rb') as stream:
    messages = [json.loads(message.data) for _, _, message in make_reader(stream).iter_messages(log_time_order=False)]
manifest = messages[0]
assert manifest['type'] == 'manifest'
images = {row['frame']['id']: sha256(b64decode(row['frame']['jpeg_base64'])).hexdigest()
          for row in messages[1:] if row.get('frame')}
print(json.dumps(dict(id=manifest['session']['id'], images=images, records=len(messages)-1)))
`, path], { encoding: "utf8", timeout: 15000 }));
}

try {
  page.setDefaultTimeout(8000);
  dashboard.setDefaultTimeout(8000);
  await page.goto(operator);
  await page.getByLabel("Pairing code").fill(credential("pairing-code.txt"));
  await button(page, "Open Field Console").click();
  await dashboard.goto(admin);
  await dashboard.getByLabel("Admin access code").fill(credential("admin-access-code.txt"));
  await button(dashboard, "Open administration").click();
  const first = (await get("/telemetry")).active_id;
  expect(first).toBeTruthy();
  const stream = (await get("/telemetry/live")).stream_id;
  await manage("stop", "Stop recording");
  await expect(module.locator(".module-runtime")).toHaveText("Idle");
  await manage("start", "Start recording");
  const second = (await get("/telemetry")).active_id;
  expect(second).toBeTruthy();
  expect(second).not.toBe(first);
  let photo;
  await expect.poll(async () => {
    photo = (await get(history(second) + "/records")).records.find(row => row.sha256);
    return !!photo;
  }).toBe(true);
  await manage("stop", "Stop recording");
  report.archives = { first, second, stream, retained: { frame: photo.frame_id, sha256: photo.sha256 } };
  await save();

  step = "commit the actual deletion and hold its acknowledgement";
  await page.bringToFront();
  await button(page, "Telemetry").click();
  const live = await picker.inputValue();
  await button(panel, "Sessions").click();
  await picker.selectOption(first);
  await expect(exportPage).toBeEnabled();
  await page.route(api + history(first), async route => {
    if (route.request().method() !== "DELETE") return route.continue();
    try {
      const response = await route.fetch({ timeout: 5000 });
      committed.resolve(response.status());
      await hold.promise;
      await route.fulfill({ response });
    } catch (error) {
      committed.reject(error);
    }
  });
  const acknowledgement = page.waitForResponse(r => r.url() === api + history(first) && r.request().method() === "DELETE");
  await remove(first);
  report.deletedStatus = await Promise.race([
    committed.promise,
    acknowledgement.then(() => { throw new Error("DELETE response escaped its gate."); }),
  ]);
  expect(report.deletedStatus).toBe(200);
  expect((await get("/telemetry")).sessions.some(row => row.id === first)).toBe(false);
  await save();

  step = "select the second archive and release the first deletion acknowledgement";
  const secondPage = api + history(second) + "/records?";
  const loaded = page.waitForResponse(r => r.url().startsWith(secondPage));
  await picker.selectOption(second);
  expect((await loaded).status()).toBe(200);
  await expect(exportPage).toBeEnabled();
  report.beforeAck = await picker.inputValue();
  await save();
  const repeatReads = [];
  page.on("request", request => {
    if (request.url().startsWith(secondPage)) repeatReads.push(request.url());
  });
  const refreshed = page.waitForResponse(r => r.url() === api + "/telemetry" && r.request().method() === "GET");
  hold.resolve();
  expect((await acknowledgement).status()).toBe(200);
  await refreshed;
  await expect(archiveRow(first)).toHaveCount(0);
  report.afterAck = await picker.inputValue();
  await expect(picker).toHaveValue(second);
  await expect(exportPage).toBeEnabled();
  const [download] = await Promise.all([page.waitForEvent("download"), exportPage.click()]);
  const file = join(artifacts, "selected-archive.mcap");
  await download.saveAs(file);
  report.export = inspectDownload(file);
  expect(report.export.id).toBe(second);
  expect(report.export.images[photo.frame_id]).toBe(photo.sha256);
  report.historyReloads = repeatReads.length;
  expect(report.historyReloads).toBe(0);
  await page.screenshot({ path: join(artifacts, "archive-history-preserved.png") });

  step = "another operator deletes the archive that the first is reviewing";
  const other = await (await browser.newContext({ viewport: { width: 1200, height: 720 } })).newPage();
  other.setDefaultTimeout(8000);
  await other.goto(operator);
  await other.getByLabel("Pairing code").fill(credential("pairing-code.txt"));
  await button(other, "Open Field Console").click();
  await button(other, "Telemetry").click();
  const otherPanel = other.getByRole("dialog", { name: "Telemetry Console" });
  await button(otherPanel, "Sessions").click();
  const removed = other.waitForResponse(r => r.url() === api + history(second) && r.request().method() === "DELETE");
  await remove(second, other, otherPanel);
  const response = await removed;
  expect(response.status()).toBe(200);
  expect(await response.json()).toEqual({ deleted: true });
  await page.bringToFront();
  await expect(archiveRow(second)).toHaveCount(0);
  report.externalDeletion = { id: second, response: response.status(), selected: await picker.inputValue(),
    visibleState: await stateLabel.textContent(), exportEnabled: await exportPage.isEnabled() };
  await save();
  await expect(stateLabel).toContainText("Live");
  await expect(picker).toHaveValue(live);
  await expect(exportPage).toBeDisabled();
  await expect(panel.getByRole("status").filter({ hasText: "The selected archive is no longer available." })).toBeVisible();
  report.externalRecovery = { selected: await picker.inputValue(), visibleState: await stateLabel.textContent(),
    exportEnabled: await exportPage.isEnabled() };
  const firstLive = (await get("/telemetry/live")).current.camera.frame_id;
  let latest;
  await expect.poll(async () => {
    latest = await get("/telemetry/live");
    return latest.current.camera.frame_id;
  }).not.toBe(firstLive);
  expect(latest.stream_id).toBe(stream);
  expect((await get("/telemetry")).active_id).toBeNull();
  expect((await get("/state")).control.armed).toBe(false);
  report.live = { before: firstLive, after: latest.current.camera.frame_id, stream };

  await manage("start", "Start recording");
  const third = (await get("/telemetry")).active_id;
  expect(third).toBeTruthy();
  await expect.poll(async () => (await get(history(third) + "/records")).records.length).toBeGreaterThan(0);
  await manage("stop", "Stop recording");
  step = "delete a newly stopped archive from the same reviewing browser";
  await page.bringToFront();
  await picker.selectOption(third);
  await expect(exportPage).toBeEnabled();
  step = "leave Sessions while its deletion check is pending";
  report.abandonedDeletion = await abandonDeleteCheck(third);
  step = "confirm and delete the same archive after returning to Sessions";
  const ownRemoval = page.waitForResponse(r => r.url() === api + history(third) && r.request().method() === "DELETE");
  await remove(third);
  expect((await ownRemoval).status()).toBe(200);
  await expect(stateLabel).toContainText("Live");
  await expect(exportPage).toBeDisabled();
  report.ownDeletion = third;
} catch (error) {
  hold.resolve();
  report.failure = { step, message: String(error) };
  await save();
  await Promise.all([
    page.screenshot({ path: join(artifacts, "archive-history-failure.png"), timeout: 4000 }),
    dashboard.screenshot({ path: join(artifacts, "archive-history-admin.png"), timeout: 4000 }),
  ].map(photo => photo.catch(() => {})));
  throw error;
} finally {
  hold.resolve();
  await save();
  await browser.close();
}
