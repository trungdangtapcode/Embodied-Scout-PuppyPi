import { chromium } from "/home/nguyentnt/PDWAIA/ecus/hi/web/node_modules/playwright/index.mjs";
import { openWorkspaceTool } from "../../../tests/acceptance/common/workspace-tools.mjs";

const BASE_URL = "http://127.0.0.1:18082";
const SHOT_DRIVE = "runs/2026-12-11-artdeco-trial/verify_4phases/drive_while_streaming.png";
const SHOT_WORLD = "runs/2026-12-11-artdeco-trial/verify_4phases/stream_plus_drive_ok.png";

async function apiJson(page, path, init = {}) {
  return page.evaluate(
    async ({ url, opts }) => {
      const t0 = performance.now();
      const res = await fetch(url, opts);
      const text = await res.text();
      const elapsedMs = Math.round((performance.now() - t0) * 10) / 10;
      let json = null;
      try {
        json = JSON.parse(text);
      } catch {
        json = { raw: text.slice(0, 200) };
      }
      return { ok: res.ok, status: res.status, elapsedMs, bytes: text.length, json };
    },
    { url: `${BASE_URL}${path}`, opts: init },
  );
}

const browser = await chromium.launch({ headless: true });
const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
const page = await context.newPage();

const consoleErrorsPrePair = [];
const consoleErrorsPostPair = [];
const pageErrors = [];
const failedRequests = [];
const httpErrorsPrePair = [];
const httpErrorsPostPair = [];
let paired = false;

page.on("console", (msg) => {
  if (msg.type() === "error") {
    if (paired) consoleErrorsPostPair.push(msg.text());
    else consoleErrorsPrePair.push(msg.text());
  }
});
page.on("pageerror", (err) => {
  pageErrors.push(String(err));
});
page.on("requestfailed", (req) => {
  const errText = req.failure()?.errorText || "";
  if (!errText.includes("ERR_ABORTED")) {
    failedRequests.push({ url: req.url(), error: errText });
  }
});
page.on("response", (res) => {
  if (res.status() >= 400) {
    const entry = { status: res.status(), url: res.url() };
    if (paired) httpErrorsPostPair.push(entry);
    else httpErrorsPrePair.push(entry);
  }
});

try {
  // 1. Pair with Operator Console
  await page.goto(BASE_URL, { waitUntil: "domcontentloaded" });
  await page.getByLabel("Pairing code").fill(process.env.PUPPYPI_OPERATOR_TOKEN);
  await page.getByRole("button", { name: "Open Field Console" }).click();
  await page.getByAltText("Robot camera view").waitFor({ state: "visible", timeout: 15000 });
  paired = true;

  // 2. Open Memory -> 3D World
  await page.getByRole("button", { name: "Memory", exact: true }).click();
  await openWorkspaceTool(page, "3D World");
  await page.getByLabel("3D World Map Canvas").waitFor({ state: "visible", timeout: 10000 });

  // 3. Create New map gazebo_live_room, select Origin, click Start stream
  const ckptInput = page.getByLabel("Checkpoint name");
  await ckptInput.fill("gazebo_live_room");
  await page.getByRole("button", { name: "New map" }).click();
  await page.waitForTimeout(800);

  const modeSelect = page.locator("select").filter({ has: page.locator('option[value="origin"]') });
  await modeSelect.selectOption("origin");

  await page.getByRole("button", { name: "Start stream" }).click();

  // 4. Wait for 2 anchor frames (Gaussians > 0, depth map visible)
  const deadline = Date.now() + 25000;
  let anchorStatus = null;
  while (Date.now() < deadline) {
    const r = await apiJson(page, "/api/world-model");
    const sess = r.json?.worker?.sessions?.puppypi_1;
    if (
      r.json?.worker?.gaussians > 0 &&
      (sess?.frames_processed ?? 0) >= 2 &&
      (r.json?.local?.submitted_frames ?? 0) >= 2
    ) {
      anchorStatus = r.json;
      break;
    }
    await page.waitForTimeout(400);
  }
  if (!anchorStatus) {
    const cur = await apiJson(page, "/api/world-model");
    throw new Error(`Timed out waiting for 2 anchor frames: ${JSON.stringify(cur.json)}`);
  }
  await page.getByAltText("Live camera depth map").waitFor({ state: "visible", timeout: 10000 });

  // 5. Stay stationary 1.5s while streaming: check duplicate_skips grows, frames_processed bounded, fast endpoints
  await page.waitForTimeout(1500);
  const statStatus = await apiJson(page, "/api/world-model");
  const sceneTiming1 = await apiJson(page, "/api/world-model/scene?max_points=3000");
  const sceneTiming2 = await apiJson(page, "/api/world-model/scene?max_points=3000");
  const navTiming = await apiJson(page, "/api/world-model/nav-grid");

  const stationaryFrames = statStatus.json?.worker?.sessions?.puppypi_1?.frames_processed ?? 0;
  const stationaryDupSkips = statStatus.json?.local?.duplicate_skips ?? 0;
  const stationaryGaussians = statStatus.json?.worker?.gaussians ?? 0;
  if (stationaryDupSkips < 1) {
    throw new Error(`Expected stationary duplicate_skips >= 1, got ${stationaryDupSkips}`);
  }
  if (stationaryFrames > 6) {
    throw new Error(`Expected stationary frames_processed <= 6, got ${stationaryFrames}`);
  }

  // 6. Switch to Drive while stream stays active
  await page.getByRole("button", { name: "Drive", exact: true }).click();
  await page.getByAltText("Robot camera view").waitFor({ state: "visible", timeout: 10000 });
  const armBtn = page.getByRole("button", { name: "Arm controls" });
  await armBtn.waitFor({ state: "visible", timeout: 10000 });
  // Wait briefly until arm button is enabled
  const armDeadline = Date.now() + 8000;
  while (Date.now() < armDeadline && (await armBtn.isDisabled())) {
    await page.waitForTimeout(150);
  }
  if (await armBtn.isDisabled()) {
    const bodyText = await page.locator("body").innerText();
    throw new Error(`Arm controls stayed disabled during streaming! UI:\n${bodyText}`);
  }
  await armBtn.click();
  const disarmBtn = page.getByRole("button", { name: "Disarm and stop" });
  await disarmBtn.waitFor({ state: "visible", timeout: 8000 });

  // 7. Hold Forward for 1.2s and observe Gazebo motion + HOST ACCEPTED while background stream runs
  const fwdBtn = page.getByRole("button", { name: "Forward" });
  const box = await fwdBtn.boundingBox();
  if (!box) throw new Error("Forward button boundingBox is null");
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.down();

  let sawHostAccepted = false;
  let maxBodySpeedCmS = 0;
  const motionDeadline = Date.now() + 1400;
  while (Date.now() < motionDeadline) {
    const acceptedVisible = await page.getByText("HOST ACCEPTED", { exact: true }).isVisible().catch(() => false);
    if (acceptedVisible) sawHostAccepted = true;
    const motionText = await page.locator(".drive-body-motion").innerText().catch(() => "");
    const m = motionText.match(/Body\s+([\d.]+)\s+cm\/s/);
    if (m) {
      maxBodySpeedCmS = Math.max(maxBodySpeedCmS, Number(m[1]));
    }
    await page.waitForTimeout(150);
  }
  await page.screenshot({ path: SHOT_DRIVE });
  await page.mouse.up();
  await page.waitForTimeout(300);

  if (await disarmBtn.isVisible().catch(() => false)) {
    await disarmBtn.click();
    await page.getByRole("button", { name: "Arm controls" }).waitFor({ state: "visible", timeout: 8000 });
  }

  if (!sawHostAccepted || maxBodySpeedCmS <= 0.5) {
    throw new Error(
      `Expected live Gazebo Forward motion while streaming; sawHostAccepted=${sawHostAccepted}, maxBodySpeedCmS=${maxBodySpeedCmS}`,
    );
  }

  // 8. Switch back to Memory -> 3D World and verify frames_processed & gaussians grew from motion
  await page.getByRole("button", { name: "Memory", exact: true }).click();
  await openWorkspaceTool(page, "3D World");
  await page.getByLabel("3D World Map Canvas").waitFor({ state: "visible", timeout: 10000 });

  const growthDeadline = Date.now() + 12000;
  let postDriveStatus = null;
  while (Date.now() < growthDeadline) {
    const r = await apiJson(page, "/api/world-model");
    const sess = r.json?.worker?.sessions?.puppypi_1;
    if ((sess?.frames_processed ?? 0) > stationaryFrames && (r.json?.worker?.gaussians ?? 0) > stationaryGaussians) {
      postDriveStatus = r.json;
      break;
    }
    await page.waitForTimeout(400);
  }
  if (!postDriveStatus) {
    const cur = await apiJson(page, "/api/world-model");
    throw new Error(
      `Expected post-drive growth beyond stationary (${stationaryFrames} frames, ${stationaryGaussians} gaussians), got ${JSON.stringify(cur.json)}`,
    );
  }

  const renderWaitStart = Date.now();
  await page.getByText(/[1-9]\d*\s+pts\s+·\s+[1-9]\d*\s+kfs/).waitFor({ state: "visible", timeout: 8000 });
  const sceneBadgeMs = Date.now() - renderWaitStart;
  const sceneBadgeText = await page.getByText(/[1-9]\d*\s+pts\s+·\s+[1-9]\d*\s+kfs/).innerText();
  await page.screenshot({ path: SHOT_WORLD });

  // 9. Pause & Save map cleanly so idle demo waits without burning GPU cycles
  await page.getByRole("button", { name: "Pause", exact: true }).click();
  await page.waitForTimeout(500);
  await page.getByRole("button", { name: "Save map" }).click();
  await page.waitForTimeout(1000);
  const pausedStatus = await apiJson(page, "/api/world-model");

  const summary = {
    stationary: {
      frames_processed: stationaryFrames,
      gaussians: stationaryGaussians,
      duplicate_skips: stationaryDupSkips,
      submitted_frames: statStatus.json?.local?.submitted_frames,
      scene1_ms: sceneTiming1.elapsedMs,
      scene2_ms: sceneTiming2.elapsedMs,
      scene_bytes: sceneTiming1.bytes,
      nav_grid_ms: navTiming.elapsedMs,
      nav_grid_bytes: navTiming.bytes,
    },
    driveWhileStreaming: {
      sawHostAccepted,
      maxBodySpeedCmS,
    },
    postDrive: {
      frames_processed: postDriveStatus.worker?.sessions?.puppypi_1?.frames_processed,
      world_keyframes: postDriveStatus.worker?.world_keyframes,
      gaussians: postDriveStatus.worker?.gaussians,
      sceneBadgeText,
      sceneBadgeMs,
      pose: postDriveStatus.worker?.sessions?.puppypi_1?.pose,
      last_error: postDriveStatus.local?.last_error,
    },
    finalPausedState: {
      stream_state: pausedStatus.json?.local?.stream_state,
      session_state: pausedStatus.json?.worker?.sessions?.puppypi_1?.state,
      frames: pausedStatus.json?.worker?.frames,
      gaussians: pausedStatus.json?.worker?.gaussians,
    },
    errors: {
      consoleErrorsPrePair,
      consoleErrorsPostPair,
      httpErrorsPrePair,
      httpErrorsPostPair,
      pageErrors,
      failedRequests,
    },
  };
  console.log(JSON.stringify(summary, null, 2));
  if (consoleErrorsPostPair.length || httpErrorsPostPair.length || pageErrors.length || failedRequests.length) {
    process.exitCode = 1;
  }
} finally {
  await browser.close();
}
