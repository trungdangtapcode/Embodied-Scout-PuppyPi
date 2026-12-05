import { createHash } from "node:crypto";
import { readFile, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { chromium, expect } from "../../../../web/node_modules/@playwright/test/index.mjs";
import { admin, artifacts, button, consoleStack, credential, env, operator, simulator } from "../browser.mjs";

const engine = env.SCOUT_ACCEPTANCE_ENGINE_DIR;
if (!engine || !env.DOCKER_HOST?.startsWith("unix:///tmp/scout-engine-")) {
  throw new Error("Run the charter through engine_restart.py with a private Docker Engine.");
}
const browser = await chromium.launch({ args: ["--disable-gpu"] });
const context = await browser.newContext({ viewport: { width: 1200, height: 720 } });
const page = await context.newPage();
page.setDefaultTimeout(12000);
await page.addInitScript(() => addEventListener("puppypi-camera-painted", event => {
  window.lastScoutPaint = event.detail.frame_id;
}));
const tools = page.getByRole("dialog", { name: "Camera tools" });
const pairing = page.getByLabel("Pairing code");
const run = {};
const save = () => writeFile(join(artifacts, "engine-restart-results.json"), JSON.stringify(run, null, 2) + "\n");
const screenshot = name => page.screenshot({ path: join(artifacts, name + ".png") });
const painted = () => page.evaluate(() => window.lastScoutPaint ?? "");
const session = frame => frame.split(":")[0];
const digest = bytes => createHash("sha256").update(bytes).digest("hex");

async function get(path, method = "json") {
  const response = await context.request.get(operator + "/api" + path, { timeout: 3000 });
  try {
    expect(response.status()).toBe(200);
    return await response[method]();
  } finally {
    await response.dispose();
  }
}

async function pair(previousFrame = "") {
  await pairing.fill(credential("pairing-code.txt"));
  await pairing.press("Enter");
  await button(page, "Drive").click();
  await expect.poll(async () => {
    const frame = await painted();
    return Boolean(frame && session(frame) !== session(previousFrame));
  }, { timeout: 12000 }).toBe(true);
}

async function activate(scope, label, path) {
  const [response] = await Promise.all([
    page.waitForResponse(r => r.url() === operator + "/api" + path && r.request().method() === "POST"),
    button(scope, label).click(),
  ]);
  expect(response.status()).toBe(201);
  return response.json();
}

async function engineAction(action) {
  await writeFile(join(engine, `engine-${action}.request`), "", { flag: "wx" });
  let result;
  await expect.poll(async () => {
    try {
      result = JSON.parse(await readFile(join(engine, `engine-${action}.json`), "utf8"));
      return true;
    } catch (error) {
      if (error.code !== "ENOENT") throw error;
      return false;
    }
  }, { timeout: 45000, intervals: [200, 500] }).toBe(true);
  return result;
}

async function reachable(origin) {
  try {
    const response = await context.request.get(origin, { timeout: 1000 });
    await response.dispose();
    return true;
  } catch {
    return false;
  }
}

let step = "pair, preserve an original still and start a recording";
try {
  await page.goto(operator);
  await pair();
  await button(page, "Camera tools").click();
  const capture = await activate(tools, "Capture", "/captures");
  const capturePath = "/recordings/" + capture.id;
  const jpeg = digest(await get(capturePath + "/frames/0", "body"));
  const metadata = digest(await get(capturePath + "/export", "body"));
  run.before = { capture, jpeg, metadata };
  await save();
  if (!(await tools.isVisible())) await button(page, "Camera tools").click();
  const recording = await activate(tools, "Record session", "/recordings");
  await expect.poll(async () => (await get("/recordings/" + recording.id)).samples.length).toBeGreaterThan(2);
  await page.keyboard.press("Escape");
  const frame = await painted();
  const before = await get("/state");
  expect(before.control.armed).toBe(false);
  expect(await reachable(admin)).toBe(true);
  run.before = { capture, recording, jpeg, metadata, frame };
  await save();

  step = "observe the actual private daemon outage in the same browser";
  const outage = await engineAction("stop");
  await expect.poll(() => reachable(operator)).toBe(false);
  await expect.poll(() => reachable(admin)).toBe(false);
  await expect(page.getByText("Host disconnected. Controls are locked; reconnecting.")).toBeVisible();
  await expect(button(page, "Arm controls")).toBeDisabled();
  run.offline = { outage, last_painted: await painted(), live_image_element: await page.getByAltText("Robot camera view").count() };
  await screenshot("engine-offline");
  await save();

  step = "start existing Compose services after the same daemon returns";
  const restarted = await engineAction("start");
  run.afterEngineBeforeCompose = {
    restarted, simulator: simulator("ps", "-a", "--format", "json"),
    console: consoleStack("ps", "-a", "--format", "json"),
  };
  await save();
  simulator("up", "-d", "--wait", "--wait-timeout", "60");
  consoleStack("up", "-d", "--wait", "--wait-timeout", "45");
  run.afterCompose = { operator: await reachable(operator), admin: await reachable(admin) };
  const priorSession = await context.request.get(operator + "/api/session");
  run.afterCompose.oldSessionStatus = priorSession.status();
  await priorSession.dispose();
  expect(run.afterCompose.oldSessionStatus).toBe(401);
  let pairingRequiredInTab = true;
  try {
    await pairing.waitFor({ state: "visible", timeout: 8000 });
  } catch (error) {
    if (error.name !== "TimeoutError") throw error;
    pairingRequiredInTab = false;
  }
  run.afterCompose.pairingRequiredInTab = pairingRequiredInTab;
  await save();
  await screenshot("engine-return-before-reload");
  if (!pairingRequiredInTab) await page.reload();
  await expect(pairing).toBeVisible();
  await pair(frame);
  const newFrame = await painted();
  expect(session(newFrame)).not.toBe(session(frame));
  expect((await get("/state")).control.armed).toBe(false);

  step = "verify the original still and terminal recording through Replay";
  await button(page, "Replay").click();
  await page.locator(".replay-list").getByRole("button").filter({ hasText: "Capture" }).click();
  const image = page.getByAltText("Recorded source frame");
  await expect.poll(() => image.evaluate(element => element.naturalWidth)).toBeGreaterThan(0);
  await expect(page.getByRole("link", { name: "Export metadata" })).toHaveAttribute("href", "/api" + capturePath + "/export");
  const replayJpeg = digest(await get(capturePath + "/frames/0", "body"));
  const replayMetadata = digest(await get(capturePath + "/export", "body"));
  expect(replayJpeg).toBe(jpeg);
  expect(replayMetadata).toBe(metadata);
  const ended = await get("/recordings/" + recording.id);
  expect(["completed", "interrupted"]).toContain(ended.status);
  expect(ended.samples.length).toBeGreaterThan(2);
  run.recovery = { newFrame, replayJpeg, replayMetadata,
    recording: { id: ended.id, status: ended.status, reason: ended.reason, samples: ended.samples.length } };
  await screenshot("engine-replay-recovered");
  await save();
  step = "check that the existing tab offers pairing when the old session expires";
  expect(pairingRequiredInTab).toBe(true);
} catch (error) {
  run.failure = { step, error: String(error) };
  await screenshot("engine-restart-failure").catch(() => {});
  await save();
  throw error;
} finally {
  await browser.close();
}
