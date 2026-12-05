import { execFile } from "node:child_process";
import { writeFile } from "node:fs/promises";
import { promisify } from "node:util";
import { chromium, expect, adminUrl, artifacts, button, credential, fleetComposeArgs, holdResponse, operatorUrl } from "../support/browser.mjs";

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const viewport = { width: 1160, height: 780 };
const admin = await browser.newPage({ viewport });
const secondAdmin = await browser.newPage({ viewport });
const operator = await browser.newPage({ viewport });
const result = { stages: [], findings: [], pageErrors: [] };
for (const page of [admin, secondAdmin, operator]) page.on("pageerror", error => result.pageErrors.push(error.message));
const save = () => writeFile(artifacts + "/module-ordering.json", JSON.stringify(result, null, 2) + "\n");
const stage = async (name, details) => { result.stages.push({ name, ...details }); await save(); };
const shot = name => admin.screenshot({ path: artifacts + "/" + name + ".png" });
const names = { alpha: "PuppyPi Alpha", bravo: "PuppyPi Bravo", charlie: "PuppyPi Charlie" };
const panel = page => page.getByRole("region", { name: "Module inventory" });
const telemetry = page => panel(page).locator(".module-row").filter({ hasText: "psutil and MCAP" });
const detail = page => telemetry(page).locator("details");
const archiveState = page => telemetry(page).getByText("Archive recording", { exact: true })
  .locator("xpath=following-sibling::dd[1]");
const actionButton = (page, action) => button(telemetry(page), action === "start" ? "Start recording" : "Stop recording");
const modulesUrl = id => adminUrl + "/api/fleet/robots/" + id + "/modules";
const actionUrl = (id, action) => modulesUrl(id) + "/telemetry/" + action;
const compose = (...args) => promisify(execFile)("docker", fleetComposeArgs(...args), { timeout: 50000 });

async function pairOperator() {
  await operator.goto(operatorUrl);
  const code = operator.getByLabel("Pairing code");
  const selector = operator.getByRole("combobox", { name: "Select robot" });
  await expect(code.or(selector)).toBeVisible();
  if (await code.isVisible()) {
    await code.fill(credential("scout", "pairing-code.txt"));
    await button(operator, "Open Field Console").click();
  }
  await expect(selector).toBeVisible();
}

async function pairAdmin(page) {
  await page.goto(adminUrl);
  await page.getByLabel("Admin access code").fill(credential("scout-admin", "admin-access-code.txt"));
  await button(page, "Open administration").click();
}

async function showModule(page, id, expand = true) {
  const toggle = button(page.getByRole("article", { name: names[id] }), "Modules");
  if (await toggle.getAttribute("aria-expanded") !== "true") await toggle.click();
  await expect(telemetry(page)).toBeVisible();
  if (expand && await detail(page).getAttribute("open") === null) await detail(page).locator("summary").click();
}

async function operate(page, id, action) {
  const reply = page.waitForResponse(r => r.request().method() === "POST" && r.url() === actionUrl(id, action));
  await actionButton(page, action).click();
  const response = await reply;
  expect(response.status(), await response.text()).toBe(200);
}

async function archive(id) {
  const response = await operator.request.get(operatorUrl + "/api/robots/" + id + "/telemetry", { timeout: 5000 });
  try {
    expect(response.status(), await response.text()).toBe(200);
    return await response.json();
  } finally {
    await response.dispose();
  }
}

async function alphaFrame() {
  const response = await operator.request.get(operatorUrl + "/api/robots/alpha/state", { timeout: 5000 });
  try {
    expect(response.status()).toBe(200);
    return (await response.json()).camera.frame_id;
  } finally {
    await response.dispose();
  }
}

async function startTrace() {
  await telemetry(admin).evaluate(row => {
    window.traceArchive = [];
    const capture = () => {
      const status = [...row.querySelectorAll("dt")].find(label => label.textContent === "Archive recording");
      const action = row.querySelector(".module-management button");
      const next = { archive: status?.nextElementSibling?.textContent, action: action?.textContent.trim(),
        disabled: action?.disabled };
      if (JSON.stringify(next) !== JSON.stringify(window.traceArchive.at(-1))) window.traceArchive.push(next);
    };
    new MutationObserver(capture).observe(row, { childList: true, characterData: true, attributes: true,
      attributeFilter: ["disabled"], subtree: true });
    capture();
  });
}

let held;
let step = "pair two administrators and confirm independent recording sessions";
try {
  await pairOperator();
  await pairAdmin(admin);
  await pairAdmin(secondAdmin);
  await showModule(admin, "alpha", false);
  await showModule(secondAdmin, "alpha", false);
  const original = Object.fromEntries(await Promise.all(Object.keys(names).map(async id =>
    [id, (await archive(id)).active_id])));
  expect(Object.values(original).every(Boolean)).toBe(true);

  step = "reach a recording action with module details closed";
  const fits = [];
  await admin.bringToFront();
  for (const size of [viewport, { width: 667, height: 375 }, { width: 390, height: 844 }]) {
    await admin.setViewportSize(size);
    await expect(detail(admin)).not.toHaveAttribute("open", "");
    const stop = actionButton(admin, "stop");
    await stop.scrollIntoViewIfNeeded();
    await expect(stop).toBeEnabled();
    await expect(stop).toBeInViewport({ ratio: 1 });
    const rect = await stop.boundingBox();
    expect(rect.width).toBeGreaterThanOrEqual(44);
    expect(rect.height).toBeGreaterThanOrEqual(44);
    fits.push({ viewport: size, action: rect });
    await shot(`direct-module-action-${size.width}`);
  }
  await stage(step, { fits });
  await admin.setViewportSize(viewport);

  step = "operate a collapsed Telemetry row while live camera advances";
  let originalFrame;
  await expect.poll(async () => Boolean(originalFrame = await alphaFrame())).toBe(true);
  held = await holdResponse(admin, actionUrl("alpha", "stop"));
  await actionButton(admin, "stop").click();
  const old = await held.received();
  expect(old.status).toBe(200);
  expect(old.body.modules.find(module => module.id === "telemetry").telemetry.archive.status).toBe("stopped");
  await expect(detail(admin)).not.toHaveAttribute("open", "");
  await detail(admin).locator("summary").click();
  await expect(archiveState(admin)).toHaveText("Stopped");
  expect((await archive("alpha")).active_id).toBeNull();
  await expect(detail(secondAdmin)).not.toHaveAttribute("open", "");
  await operate(secondAdmin, "alpha", "start");
  await expect(detail(secondAdmin)).not.toHaveAttribute("open", "");
  const activeArchive = await archive("alpha");
  const alphaRestarted = activeArchive.active_id;
  expect(alphaRestarted).toBeTruthy();
  expect(alphaRestarted).not.toBe(original.alpha);
  expect(activeArchive.sessions.some(session => session.id === original.alpha)).toBe(true);
  const visibilityBeforeResume = await admin.evaluate(() => document.visibilityState);
  await admin.bringToFront();
  await expect.poll(() => admin.evaluate(() => document.visibilityState)).toBe("visible");
  // Allow the five-second Modules poll interval and its three-second read deadline.
  await expect(archiveState(admin)).toHaveText("Recording", { timeout: 9000 });
  let latestFrame;
  await expect.poll(async () => {
    latestFrame = await alphaFrame();
    return latestFrame && latestFrame !== originalFrame;
  }).toBeTruthy();
  expect(latestFrame.split(":")[0]).toBe(originalFrame.split(":")[0]);
  await stage(step, { originalArchive: original.alpha, alphaRestarted, originalFrame, latestFrame, visibilityBeforeResume });

  step = "deliver Alpha's old Stop response after another administrator starts recording";
  await startTrace();
  held.release();
  const delivery = await held.finished;
  await expect(actionButton(admin, "stop")).toBeEnabled();
  const trace = await admin.evaluate(() => window.traceArchive);
  const rewind = trace.find(row => row.archive !== "Recording" || row.action === "Start recording");
  if (rewind) result.findings.push({ step, rewind });
  expect((await archive("alpha")).active_id).toBe(alphaRestarted);
  await shot("alpha-after-old-stop-response");
  await stage(step, { original, alphaRestarted, trace, delivery });

  step = "switch to Bravo while an Alpha inventory response is held";
  held = await holdResponse(admin, modulesUrl("alpha"));
  await button(panel(admin), "Refresh").click();
  const alphaRead = await held.received();
  expect(alphaRead.status).toBe(200);
  await showModule(admin, "bravo");
  const panelOwner = await panel(admin).evaluate(node => node.closest("article")?.getAttribute("aria-label") ?? null);
  if (panelOwner !== names.bravo) result.findings.push({ step, panelOwner });
  await operate(admin, "bravo", "stop");
  await expect(archiveState(admin)).toHaveText("Stopped");
  held.release();
  const oldReadDelivery = await held.finished;
  await expect(archiveState(admin)).toHaveText("Stopped");
  expect((await archive("bravo")).active_id).toBeNull();
  await shot("bravo-modules-after-switch");
  await showModule(admin, "alpha");
  await expect(archiveState(admin)).toHaveText("Recording");
  await showModule(admin, "bravo");
  await operate(admin, "bravo", "start");
  await expect(archiveState(admin)).toHaveText("Recording");
  const bravoRestarted = (await archive("bravo")).active_id;
  expect(bravoRestarted).toBeTruthy();
  expect(bravoRestarted).not.toBe(original.bravo);
  expect((await archive("alpha")).active_id).toBe(alphaRestarted);
  expect((await archive("charlie")).active_id).toBe(original.charlie);
  await stage(step, { panelOwner, oldReadDelivery, alphaRestarted, bravoRestarted, charlie: original.charlie });

  step = "lose only Scout and inspect cached module actions";
  await compose("stop", "scout");
  const offline = await admin.request.get(modulesUrl("bravo"));
  expect(offline.status()).toBe(503);
  await expect(panel(admin).getByRole("alert")).toHaveText("Module status could not be refreshed.");
  expect(await archiveState(admin).textContent()).toBe("Recording");
  const offlineActionEnabled = await actionButton(admin, "stop").isEnabled();
  if (offlineActionEnabled) result.findings.push({ step, offlineActionEnabled });
  await shot("bravo-modules-scout-unavailable");
  await stage(step, { status: offline.status(), offlineActionEnabled });

  step = "restore Scout and record again in the same Admin tab";
  await compose("up", "-d", "--wait", "--wait-timeout", "30", "scout");
  await expect(panel(admin).getByRole("alert")).toHaveCount(0, { timeout: 20000 });
  await expect(detail(admin)).toHaveAttribute("open", "");
  await expect(actionButton(admin, "stop")).toBeEnabled();
  await pairOperator();
  const recovered = await archive("bravo");
  expect(recovered.sessions.some(session => session.id === original.bravo)).toBe(true);
  expect(recovered.sessions.some(session => session.id === bravoRestarted)).toBe(true);
  await operate(admin, "bravo", "stop");
  await expect(archiveState(admin)).toHaveText("Stopped");
  expect((await archive("bravo")).active_id).toBeNull();
  await operate(admin, "bravo", "start");
  await expect(archiveState(admin)).toHaveText("Recording");
  expect((await archive("bravo")).active_id).toBeTruthy();
  await shot("bravo-modules-recovered");
  await stage(step, { recovered: recovered.active_id, previous: bravoRestarted });

  step = "finish Alpha's real Stop while Bravo's Modules are open";
  const activeBravo = (await archive("bravo")).active_id;
  await showModule(admin, "alpha");
  await expect(archiveState(admin)).toHaveText("Recording");
  const activeAlpha = (await archive("alpha")).active_id;
  expect(activeAlpha).toBeTruthy();
  held = await holdResponse(admin, actionUrl("alpha", "stop"));
  await actionButton(admin, "stop").click();
  expect((await held.received()).status).toBe(200);
  await showModule(admin, "bravo");
  await expect(archiveState(admin)).toHaveText("Recording");
  await expect(actionButton(admin, "stop")).toBeEnabled();
  held.release();
  const completedOffPanel = await held.finished;
  expect(completedOffPanel).toBe("released");
  await expect(archiveState(admin)).toHaveText("Recording");
  expect((await archive("bravo")).active_id).toBe(activeBravo);
  await showModule(admin, "alpha");
  await expect(archiveState(admin)).toHaveText("Stopped");
  expect((await archive("alpha")).active_id).toBeNull();
  await operate(admin, "alpha", "start");
  const alphaResumed = await archive("alpha");
  expect(alphaResumed.active_id).toBeTruthy();
  expect(alphaResumed.active_id).not.toBe(activeAlpha);
  expect(alphaResumed.sessions.some(session => session.id === activeAlpha)).toBe(true);
  expect((await archive("bravo")).active_id).toBe(activeBravo);
  await stage(step, { completedOffPanel, activeAlpha, resumedAlpha: alphaResumed.active_id, activeBravo });
  expect(result.findings).toEqual([]);
  expect(result.pageErrors).toEqual([]);
} catch (error) {
  result.failure = { step, message: String(error) };
  await shot("module-ordering-failure").catch(() => {});
  throw error;
} finally {
  held?.release();
  await save();
  await browser.close();
}
