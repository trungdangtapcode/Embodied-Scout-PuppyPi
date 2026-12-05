import { createHash } from "node:crypto";
import { writeFile } from "node:fs/promises";
import { chromium, expect, adminUrl, artifacts, button, credential, env, operatorUrl } from "../support/browser.mjs";

const browser = await chromium.launch({ args: ["--disable-gpu"] });
const admin = await browser.newPage({ viewport: { width: 1190, height: 740 } });
const operator = await browser.newPage({ viewport: { width: 1050, height: 650 } });
const robots = ["alpha", "bravo", "charlie"];
const peers = ["alpha", "charlie"];
const moduleRow = admin.locator(".module-row").filter({ hasText: "psutil and MCAP" });
const out = { quotaBytes: Number(env.PUPPYPI_TELEMETRY_ARCHIVE_BYTES), stages: [], pageErrors: [] };
for (const page of [admin, operator]) page.on("pageerror", error => out.pageErrors.push(error.message));
const telemetryUrl = (id, suffix = "") => `${operatorUrl}/api/robots/${id}/telemetry${suffix}`;
async function operatorRead(url) {
  const response = await operator.request.get(url, { timeout: 5000 });
  try {
    expect(response.ok(), await response.text()).toBe(true);
    return await response.json();
  } finally {
    await response.dispose();
  }
}
const archive = id => operatorRead(telemetryUrl(id));
const live = id => operatorRead(telemetryUrl(id, "/live?limit=3"));
const frame = result => result.current.camera.frame_id;
const cameraSession = frameId => frameId.split(":")[0];
const nameOf = id => "PuppyPi " + id[0].toUpperCase() + id.slice(1);
const labels = { stop: "Stop recording", start: "Start recording", retain: "Keep archive & start recording" };
const save = () => writeFile(artifacts + "/archive-isolation.json", JSON.stringify(out, null, 2) + "\n");
const stage = async (step, details) => { out.stages.push({ step, ...details }); await save(); };

async function showModule(id) {
  const article = admin.getByRole("article", { name: nameOf(id), exact: true });
  const toggle = button(article, "Modules");
  if (await toggle.getAttribute("aria-expanded") !== "true") await toggle.click();
  const details = moduleRow.locator("details");
  if (await details.getAttribute("open") === null) await details.locator("summary").click();
}

async function archiveAction(id, action) {
  await showModule(id);
  const posted = admin.waitForResponse(r => r.request().method() === "POST" &&
    r.url() === `${adminUrl}/api/fleet/robots/${id}/modules/telemetry/${action}`);
  await button(moduleRow, labels[action]).click();
  const response = await posted;
  expect(response.status(), await response.text()).toBe(200);
  return await response.json();
}

async function firstImage(id, sessionId) {
  let first;
  await expect.poll(async () => {
    const snapshot = await operatorRead(telemetryUrl(id, `/sessions/${sessionId}/records`));
    first = snapshot.records.find(record => record.frame_id && record.sha256);
    return first?.frame_id;
  }, { timeout: 10000 }).toBeTruthy();
  return first;
}

async function imageDigest(id, sessionId, image) {
  const response = await operator.request.get(
    telemetryUrl(id, `/sessions/${sessionId}/image?frame_id=${encodeURIComponent(image.frame_id)}`),
  );
  try {
    expect(response.status()).toBe(200);
    return createHash("sha256").update(await response.body()).digest("hex");
  } finally {
    await response.dispose();
  }
}

let step = "pair the real Fleet and pause peer recording";
try {
  await operator.addInitScript(() => {
    window.addEventListener("puppypi-camera-painted", event => {
      window.lastPaintedRobotFrame = event.detail;
    });
  });
  await operator.goto(operatorUrl);
  await operator.getByLabel("Pairing code").fill(credential("scout", "pairing-code.txt"));
  await button(operator, "Open Field Console").click();
  await operator.getByRole("combobox", { name: "Select robot" }).selectOption("bravo");
  await operator.waitForURL(operatorUrl + "/robots/bravo");
  await button(operator, "Observe").click();
  await expect(operator.getByAltText("Robot camera view")).toBeVisible();
  await admin.goto(adminUrl);
  await admin.getByLabel("Admin access code").fill(credential("scout-admin", "admin-access-code.txt"));
  await button(admin, "Open administration").click();

  const previous = {};
  for (const id of peers) {
    previous[id] = (await archive(id)).active_id;
    expect(previous[id]).toBeTruthy();
    await archiveAction(id, "stop");
    const paused = await archive(id);
    expect(paused.active_id).toBeNull();
    expect(paused.sessions.some(item => item.id === previous[id] && !item.retained)).toBe(true);
  }
  const initialLive = Object.fromEntries(await Promise.all(robots.map(async id => [id, await live(id)])));
  expect(new Set(robots.map(id => cameraSession(frame(initialLive[id])))).size).toBe(robots.length);
  await stage(step, { previous, cameraFrames: robots.map(id => frame(initialLive[id])) });

  step = "observe isolated quota exhaustion on Bravo";
  let failedArchive;
  await expect.poll(async () => {
    failedArchive = await archive("bravo");
    return failedArchive.archive_error;
  }, { timeout: 120000, intervals: [450, 750, 1200] }).toMatch(/Telemetry storage is full; recording is incomplete/);
  expect(failedArchive.active_id).toBeNull();
  expect(failedArchive.max_bytes).toBe(out.quotaBytes);
  const lost = failedArchive.sessions.find(item => item.status === "failed" && !item.retained);
  expect(lost?.id).toBeTruthy();
  const sample = await firstImage("bravo", lost.id);
  expect(await imageDigest("bravo", lost.id, sample)).toBe(sample.sha256);
  await showModule("bravo");
  await expect(button(moduleRow, labels.retain)).toBeVisible();
  const faultText = await moduleRow.innerText();
  await moduleRow.screenshot({ path: artifacts + "/bravo-archive-full.png" });
  await expect.poll(async () => frame(await live("bravo"))).not.toBe(frame(initialLive.bravo));
  await operator.bringToFront();
  let painted;
  await expect.poll(async () => {
    painted = await operator.evaluate(() => window.lastPaintedRobotFrame ?? null);
    return painted?.painted_client_unix_ms ?? 0;
  }, { timeout: 10000 }).toBeGreaterThan(lost.ended_ns / 1e6);
  expect(cameraSession(painted.frame_id)).toBe(cameraSession(frame(initialLive.bravo)));
  await stage(step, { lost, sample, faultText, currentFrame: frame(await live("bravo")), painted });

  step = "restart both peers while Bravo remains full";
  const resumedPeers = {};
  for (const id of peers) {
    await archiveAction(id, "start");
    const active = (await archive(id)).active_id;
    expect(active).toBeTruthy();
    expect(active).not.toBe(previous[id]);
    const image = await firstImage(id, active);
    expect(image.received_ns).toBeGreaterThan(lost.ended_ns);
    expect(cameraSession(image.frame_id)).toBe(cameraSession(frame(initialLive[id])));
    expect(await imageDigest(id, active, image)).toBe(image.sha256);
    resumedPeers[id] = { active, image };
  }
  expect((await archive("bravo")).active_id).toBeNull();
  expect(new Set([lost.id, ...Object.values(resumedPeers).map(peer => peer.active)]).size).toBe(3);
  const crossRobot = await operator.request.get(telemetryUrl("alpha", "/sessions/" + lost.id));
  expect(crossRobot.status()).toBe(404);
  await crossRobot.dispose();
  await stage(step, { resumedPeers });

  step = "retain Bravo's evidence and resume recording through Admin";
  await archiveAction("bravo", "retain");
  const replacement = await archive("bravo");
  expect(replacement.active_id).toBeTruthy();
  expect(replacement.active_id).not.toBe(lost.id);
  expect(replacement.sessions.find(item => item.id === lost.id)?.retained).toBe(true);
  expect(await imageDigest("bravo", lost.id, sample)).toBe(sample.sha256);
  const recoveredImage = await firstImage("bravo", replacement.active_id);
  expect(await imageDigest("bravo", replacement.active_id, recoveredImage)).toBe(recoveredImage.sha256);
  expect(cameraSession(recoveredImage.frame_id)).toBe(cameraSession(frame(initialLive.bravo)));
  for (const id of robots) {
    const current = await live(id);
    expect(current.stream_id).toBe(initialLive[id].stream_id);
    expect(cameraSession(frame(current))).toBe(cameraSession(frame(initialLive[id])));
    expect(current.live_error).toBeNull();
  }
  for (const id of peers) expect((await archive(id)).active_id).toBe(resumedPeers[id].active);
  await expect(button(moduleRow, labels.stop)).toBeVisible();
  await moduleRow.screenshot({ path: artifacts + "/bravo-archive-resumed.png" });
  const recoveredText = await moduleRow.innerText();
  await stage(step, { activeId: replacement.active_id, recoveredImage, recoveredText });

  step = "qualify independent Live and Archive diagnostics";
  expect(faultText).toContain("TELEMETRY_STORAGE_QUOTA");
  expect(faultText).toMatch(/Live collection\s+Running/);
  expect(faultText).toMatch(/Archive recording\s+Fault/);
  expect(recoveredText).toMatch(/Archive recording\s+Recording/);
  expect(out.pageErrors).toHaveLength(0);
} catch (error) {
  out.failure = { step, message: String(error) };
  await admin.screenshot({ path: artifacts + "/archive-isolation-failure.png" }).catch(() => {});
  throw error;
} finally {
  try {
    await save();
  } finally {
    await browser.close();
  }
}
