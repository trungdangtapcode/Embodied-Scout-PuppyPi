import { writeFile } from "node:fs/promises";
import { chromium } from "../../web/node_modules/@playwright/test/index.mjs";

const BASE_URL = "http://127.0.0.1:18082";
const OUT_DIR = "runs/2026-12-13-world-model-scenarios";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function apiGet(page, path) {
  return page.evaluate(async (p) => {
    const r = await fetch(p);
    return { status: r.status, body: await r.json().catch(() => null) };
  }, path);
}

async function holdButton(page, ariaLabel, holdMs) {
  const btn = page.getByRole("button", { name: ariaLabel, exact: true });
  await btn.waitFor({ state: "visible", timeout: 5000 });
  const box = await btn.boundingBox();
  if (!box) throw new Error(`Missing box for ${ariaLabel}`);
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.down();
  await sleep(holdMs);
  await page.mouse.up();
}

async function findOrangeTargetCenter(page) {
  return page.evaluate(() => {
    const canvas = document.querySelector(".world-canvas-wrap canvas");
    if (!canvas) return null;
    const rect = canvas.getBoundingClientRect();
    const ctx = canvas.getContext("2d");
    const img = ctx.getImageData(0, 0, canvas.width, canvas.height);
    const d = img.data;
    const bufScaleX = canvas.width / rect.width;
    const bufScaleY = canvas.height / rect.height;
    let sumX = 0;
    let sumY = 0;
    let cnt = 0;
    // Orange target dot is #fb923c (251, 146, 60)
    for (let y = 0; y < canvas.height; y++) {
      for (let x = 0; x < canvas.width; x++) {
        const i = (y * canvas.width + x) * 4;
        const r = d[i], g = d[i + 1], b = d[i + 2];
        if (r > 235 && g > 125 && g < 165 && b > 40 && b < 80) {
          sumX += x / bufScaleX;
          sumY += y / bufScaleY;
          cnt++;
        }
      }
    }
    if (!cnt) return null;
    return { cssX: rect.left + sumX / cnt, cssY: rect.top + sumY / cnt, pixels: cnt };
  });
}

async function canvasDigest(page) {
  return page.evaluate(() => {
    const canvas = document.querySelector(".world-canvas-wrap canvas");
    return canvas ? canvas.toDataURL("image/png") : "";
  });
}

async function readPoseInputs(page) {
  return {
    x: Number(await page.getByLabel("X (m)").inputValue()),
    y: Number(await page.getByLabel("Y down (m)").inputValue()),
    z: Number(await page.getByLabel("Z fwd (m)").inputValue()),
    yaw_deg: Number(await page.getByLabel("Yaw (deg)").inputValue()),
    pitch_deg: Number(await page.getByLabel("Pitch (deg)").inputValue()),
  };
}

async function main() {
  const browser = await chromium.launch({ args: ["--disable-gpu"] });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();

  const consoleErrors = [];
  const pageErrors = [];
  const failedRequests = [];
  let inFlightRenders = 0;
  let maxInFlightRenders = 0;
  let totalRenders = 0;

  page.on("console", (msg) => {
    if (msg.type() === "error") consoleErrors.push(msg.text());
  });
  page.on("pageerror", (err) => pageErrors.push(String(err)));
  page.on("requestfailed", (req) => {
    if (!req.failure()?.errorText?.includes("ERR_ABORTED")) {
      failedRequests.push(`${req.method()} ${req.url()}: ${req.failure()?.errorText}`);
    }
  });
  page.on("request", (req) => {
    if (req.url().includes("/api/world-model/render")) {
      inFlightRenders++;
      totalRenders++;
      if (inFlightRenders > maxInFlightRenders) maxInFlightRenders = inFlightRenders;
    }
  });
  page.on("requestfinished", (req) => {
    if (req.url().includes("/api/world-model/render")) inFlightRenders = Math.max(0, inFlightRenders - 1);
  });

  const report = { started_at: new Date().toISOString(), scenarios: {} };

  await page.goto(BASE_URL, { waitUntil: "domcontentloaded" });
  await page.getByLabel("Pairing code").fill(process.env.PUPPYPI_OPERATOR_TOKEN);
  await page.getByRole("button", { name: "Open Field Console", exact: true }).click();
  await page.getByRole("button", { name: "Memory", exact: true }).click();
  await page.getByRole("button", { name: "3D World", exact: true }).click();
  await sleep(1200);

  // Ensure Top-Down and populated scene
  await page.getByRole("button", { name: "Top-Down", exact: true }).click();
  await sleep(800);

  // S-D1: Click accuracy across 5 positions at 1440x900 and 2 positions at 900x620
  {
    const measureClicks = async (ratios) => {
      const box = await page.locator(".world-canvas-wrap canvas").boundingBox();
      const hits = [];
      for (const [rx, ry, label] of ratios) {
        const cx = box.x + box.width * rx;
        const cy = box.y + box.height * ry;
        await page.mouse.click(cx, cy);
        await sleep(180);
        const dot = await findOrangeTargetCenter(page);
        const pose = await readPoseInputs(page);
        hits.push({
          label,
          click: { x: Math.round(cx * 10) / 10, y: Math.round(cy * 10) / 10 },
          detected_orange: dot,
          err_px: dot ? Math.round(Math.hypot(dot.cssX - cx, dot.cssY - cy) * 100) / 100 : null,
          pose: { x: pose.x, z: pose.z },
        });
      }
      return hits;
    };

    const hitsDesktop = await measureClicks([
      [0.5, 0.5, "center"],
      [0.22, 0.22, "top_left"],
      [0.78, 0.22, "top_right"],
      [0.22, 0.78, "bottom_left"],
      [0.78, 0.78, "bottom_right"],
    ]);
    await page.screenshot({ path: `${OUT_DIR}/s_d1_topdown_target.png` });

    await page.setViewportSize({ width: 900, height: 620 });
    await sleep(500);
    const hitsCompact = await measureClicks([
      [0.5, 0.5, "compact_center"],
      [0.75, 0.25, "compact_top_right"],
    ]);
    await page.setViewportSize({ width: 1440, height: 900 });
    await sleep(400);
    report.scenarios["S-D1"] = { desktop_1440x900: hitsDesktop, compact_900x620: hitsCompact };
  }

  // S-D2: Middle-drag pan, Wheel zoom, Center in Top-Down and 3D Orbit
  {
    const canvas = page.locator(".world-canvas-wrap canvas");
    const box = await canvas.boundingBox();
    const cx = box.x + box.width / 2;
    const cy = box.y + box.height / 2;

    const imgStart = await canvasDigest(page);
    await page.mouse.move(cx, cy);
    await page.mouse.wheel(0, -240);
    await sleep(200);
    const imgZoom = await canvasDigest(page);

    await page.mouse.move(cx, cy);
    await page.mouse.down({ button: "middle" });
    await page.mouse.move(cx + 80, cy + 60, { steps: 6 });
    await page.mouse.up({ button: "middle" });
    await sleep(250);
    const imgPan = await canvasDigest(page);
    await page.screenshot({ path: `${OUT_DIR}/s_d2_topdown_pan.png` });

    await page.getByRole("button", { name: "Center", exact: true }).click();
    await sleep(200);
    const imgCenter = await canvasDigest(page);

    // 3D Orbit
    await page.getByRole("button", { name: "3D Orbit", exact: true }).click();
    await sleep(400);
    const orbStart = await canvasDigest(page);
    await page.mouse.move(cx, cy);
    await page.mouse.down({ button: "left" });
    await page.mouse.move(cx + 90, cy - 30, { steps: 6 });
    await page.mouse.up({ button: "left" });
    await sleep(200);
    const orbRotated = await canvasDigest(page);

    await page.mouse.move(cx, cy);
    await page.mouse.down({ button: "middle" });
    await page.mouse.move(cx - 90, cy + 50, { steps: 6 });
    await page.mouse.up({ button: "middle" });
    await sleep(200);
    const orbPanned = await canvasDigest(page);
    await page.screenshot({ path: `${OUT_DIR}/s_d2_orbit_pan.png` });

    await page.getByRole("button", { name: "Center", exact: true }).click();
    await sleep(200);
    const orbCentered = await canvasDigest(page);

    report.scenarios["S-D2"] = {
      topdown_zoom_changed: imgZoom !== imgStart,
      topdown_pan_changed: imgPan !== imgZoom,
      topdown_center_restored: imgCenter === imgStart,
      orbit_rotate_changed: orbRotated !== orbStart,
      orbit_pan_changed: orbPanned !== orbRotated,
      orbit_center_restored: orbCentered === orbStart,
    };
  }

  // S-D3: Interactive 3DGS View, Fly Pad, Depth, Snap to robot, Fullscreen & Esc
  {
    await page.getByRole("button", { name: "3DGS View", exact: true }).click();
    await sleep(600);
    await page.getByRole("button", { name: "Snap to robot", exact: true }).click();
    await sleep(1200);
    const poseSnap = await readPoseInputs(page);
    const vp = page.getByRole("application", { name: "Interactive 3DGS Render Viewport" });
    const vpBox = await vp.boundingBox();
    const imgSrcSnap = await vp.locator("img").getAttribute("src");

    // Left drag Look
    await page.mouse.move(vpBox.x + vpBox.width / 2, vpBox.y + vpBox.height / 2);
    await page.mouse.down({ button: "left" });
    await page.mouse.move(vpBox.x + vpBox.width / 2 + 55, vpBox.y + vpBox.height / 2 + 20, { steps: 5 });
    await page.mouse.up({ button: "left" });
    await sleep(1000);
    const poseAfterLook = await readPoseInputs(page);

    // Middle drag Pan
    await page.mouse.move(vpBox.x + vpBox.width / 2, vpBox.y + vpBox.height / 2);
    await page.mouse.down({ button: "middle" });
    await page.mouse.move(vpBox.x + vpBox.width / 2 - 40, vpBox.y + vpBox.height / 2, { steps: 4 });
    await page.mouse.up({ button: "middle" });
    await sleep(1000);
    const poseAfterMidPan = await readPoseInputs(page);

    // Keyboard flight WASDQE + Shift+W
    await vp.focus();
    await page.keyboard.press("w");
    await sleep(800);
    await page.keyboard.press("d");
    await sleep(800);
    await page.keyboard.press("Shift+W");
    await sleep(900);
    const poseAfterKeys = await readPoseInputs(page);

    // Fly Pad buttons
    await page.getByRole("button", { name: "↑ W", exact: true }).click();
    await sleep(800);
    await page.getByRole("button", { name: "Dn E", exact: true }).click();
    await sleep(900);
    const poseAfterFlyPad = await readPoseInputs(page);

    // Show Depth toggle
    await page.getByRole("button", { name: "Show Depth", exact: true }).click();
    await sleep(400);
    const depthImgSrc = await vp.locator("img").getAttribute("src");
    await page.screenshot({ path: `${OUT_DIR}/s_d3_3dgs_depth.png` });
    await page.getByRole("button", { name: "Show RGB", exact: true }).click();
    await sleep(300);

    // Fullscreen -> Top-Down inside fullscreen -> 3DGS View -> Escape
    await page.getByRole("button", { name: "Fullscreen", exact: true }).click();
    await sleep(400);
    const fsBox = await page.locator(".world-map-stage").boundingBox();
    await page.screenshot({ path: `${OUT_DIR}/s_d3_fullscreen.png` });
    await page.getByRole("button", { name: "Top-Down", exact: true }).click();
    await sleep(300);
    const tdFsVisible = await page.locator(".world-canvas-wrap canvas").isVisible();
    await page.getByRole("button", { name: "3DGS View", exact: true }).click();
    await sleep(300);
    await page.keyboard.press("Escape");
    await sleep(500);
    const nativeFsCleared = await page.evaluate(() => !document.fullscreenElement);
    const afterEscBox = await page.locator(".world-map-stage").boundingBox();

    report.scenarios["S-D3"] = {
      pose_snap: poseSnap,
      snap_img_len: imgSrcSnap?.length || 0,
      pose_after_look: poseAfterLook,
      pose_after_mid_pan: poseAfterMidPan,
      pose_after_keys: poseAfterKeys,
      pose_after_flypad: poseAfterFlyPad,
      depth_toggled_different_src: !!depthImgSrc && depthImgSrc !== imgSrcSnap,
      fullscreen_box: fsBox,
      topdown_inside_fullscreen: tdFsVisible,
      native_fullscreen_cleared_after_esc: nativeFsCleared,
      exited_fullscreen_height: afterEscBox?.height,
    };
  }

  // S-D4: NavGrid + Live Depth Camera range shift when approaching obstacle
  {
    await page.getByRole("button", { name: "Top-Down", exact: true }).click();
    const navBtn = page.getByRole("button", { name: "NavGrid", exact: true });
    const navClass = (await navBtn.getAttribute("class")) || "";
    if (!navClass.includes("is-active")) {
      await navBtn.click();
    }
    await sleep(800);
    const ng = await apiGet(page, "/api/world-model/nav-grid?resolution=0.05&known_cam_height_m=0.12");
    let free = 0, occ = 0;
    for (const row of ng.body?.cells || []) {
      for (const v of row) {
        if (v === 0) free++;
        else if (v === 100) occ++;
      }
    }
    const ovBefore = (await apiGet(page, "/api/world-model")).body;
    const depthBefore = ovBefore.worker.sessions?.puppypi_1?.depth_range_m;
    const depthImgLoaded = await page.evaluate(() => {
      const img = document.querySelector('img[alt="Live camera depth map"]');
      return img ? { complete: img.complete, naturalWidth: img.naturalWidth, naturalHeight: img.naturalHeight } : null;
    });
    await page.screenshot({ path: `${OUT_DIR}/s_d4_navgrid_depth.png` });

    // Turn slightly toward open room and drive forward 1s toward room obstacle
    await page.getByRole("button", { name: "Drive", exact: true }).click();
    await sleep(600);
    await page.getByRole("button", { name: "Arm controls", exact: true }).click();
    await page.getByRole("button", { name: "Disarm and stop", exact: true }).waitFor({ state: "visible", timeout: 5000 });
    await holdButton(page, "Turn left", 900);
    await sleep(1200);
    const ovMidTurn = (await apiGet(page, "/api/world-model")).body;
    const depthMidTurn = ovMidTurn.worker.sessions?.puppypi_1?.depth_range_m;
    await holdButton(page, "Forward", 1000);
    await sleep(1600);
    await page.getByRole("button", { name: "STOP", exact: true }).click();
    await page.getByRole("button", { name: "Memory", exact: true }).click();
    await page.getByRole("button", { name: "3D World", exact: true }).click();
    await sleep(800);
    const ovAfter = (await apiGet(page, "/api/world-model")).body;
    const depthAfter = ovAfter.worker.sessions?.puppypi_1?.depth_range_m;
    report.scenarios["S-D4"] = {
      nav_grid: { width: ng.body?.width, height: ng.body?.height, free_cells: free, obstacle_cells: occ, frontiers: (ng.body?.frontiers || []).length },
      depth_img: depthImgLoaded,
      depth_before_m: depthBefore,
      depth_after_turn_m: depthMidTurn,
      depth_after_forward_m: depthAfter,
    };
  }

  // S-E1: Dual-Window Simultaneous Operation (Tab 1 Drive, Tab 2 Memory -> 3D World)
  {
    const memPage = await context.newPage();
    const memErrors = [];
    const memFailed = [];
    memPage.on("console", (m) => { if (m.type() === "error") memErrors.push(m.text()); });
    memPage.on("pageerror", (e) => memErrors.push(String(e)));
    memPage.on("requestfailed", (req) => {
      if (!req.failure()?.errorText?.includes("ERR_ABORTED")) memFailed.push(`${req.url()}: ${req.failure()?.errorText}`);
    });

    await memPage.goto(BASE_URL, { waitUntil: "domcontentloaded" });
    await memPage.getByRole("button", { name: "Memory", exact: true }).click();
    await memPage.getByRole("button", { name: "3D World", exact: true }).click();
    await sleep(1000);
    const startOv = (await apiGet(memPage, "/api/world-model")).body;

    // Tab 1 goes to Drive and drives while Tab 2 renders 3DGS
    await page.getByRole("button", { name: "Drive", exact: true }).click();
    await sleep(600);
    await page.getByRole("button", { name: "Arm controls", exact: true }).click();
    await page.getByRole("button", { name: "Disarm and stop", exact: true }).waitFor({ state: "visible", timeout: 5000 });

    const driveTask = (async () => {
      await holdButton(page, "Forward", 2000);
      await sleep(500);
      await holdButton(page, "Turn left", 600);
    })();
    const memTask = (async () => {
      await sleep(700);
      await memPage.getByRole("button", { name: "Render 3DGS view", exact: true }).click();
      await sleep(2500);
    })();
    await Promise.all([driveTask, memTask]);
    const stillArmedBeforeStop = await page.getByRole("button", { name: "Disarm and stop", exact: true }).isVisible();
    await page.getByRole("button", { name: "STOP", exact: true }).click();
    await sleep(1500);
    const endOv = (await apiGet(memPage, "/api/world-model")).body;
    await memPage.screenshot({ path: `${OUT_DIR}/s_e1_dual_tab_memory.png` });
    await memPage.close();

    report.scenarios["S-E1"] = {
      drive_kept_arm_during_render: stillArmedBeforeStop,
      frames_before: startOv.worker.frames,
      frames_after: endOv.worker.frames,
      gaussians_before: startOv.worker.gaussians,
      gaussians_after: endOv.worker.gaussians,
      pose_before: startOv.worker.sessions?.puppypi_1?.pose,
      pose_after: endOv.worker.sessions?.puppypi_1?.pose,
      mem_tab_errors: memErrors,
      mem_tab_failed_reqs: memFailed,
    };
  }

  // S-E2: Multi-Agent (puppypi_2 joining puppypi_1 in World W via UI + live camera overlap)
  {
    await page.getByRole("button", { name: "Memory", exact: true }).click();
    await page.getByRole("button", { name: "3D World", exact: true }).click();
    await sleep(600);
    await page.getByLabel("Agent ID").fill("puppypi_2");
    await page.getByLabel("Session Mode").selectOption("auto_merge");
    await page.getByRole("button", { name: "Start session", exact: true }).click();
    await sleep(800);
    // Feed overlapping current frame via Auto-relocalize (ASMK) or align on puppypi_2
    await page.getByRole("button", { name: "Auto-relocalize (ASMK)", exact: true }).click();
    await sleep(2500);
    const ovMulti = (await apiGet(page, "/api/world-model")).body;
    const ngMulti = (await apiGet(page, "/api/world-model/nav-grid?resolution=0.05&known_cam_height_m=0.12")).body;
    await page.screenshot({ path: `${OUT_DIR}/s_e2_multiagent.png` });
    // Reset Agent ID field back to puppypi_1
    await page.getByLabel("Agent ID").fill("puppypi_1");
    report.scenarios["S-E2"] = {
      sessions: Object.fromEntries(
        Object.entries(ovMulti.worker.sessions || {}).map(([k, v]) => [
          k,
          { state: v.state, mode: v.mode, pose: v.pose },
        ])
      ),
      nav_assignments: ngMulti?.assignments || null,
      last_alignment: ovMulti.local?.last_alignment ? {
        agent_id: ovMulti.local.last_alignment.agent_id,
        accepted: ovMulti.local.last_alignment.accepted,
        inlier_count: ovMulti.local.last_alignment.inlier_count,
        scale: ovMulti.local.last_alignment.scale,
      } : null,
    };
  }

  // S-F1: Tab Switching across Drive -> Observe -> Missions -> Replay -> Memory
  {
    const ovStart = (await apiGet(page, "/api/world-model")).body;
    for (const tab of ["Drive", "Observe", "Missions", "Replay", "Memory"]) {
      await page.getByRole("button", { name: tab, exact: true }).click();
      await sleep(1200);
    }
    await page.getByRole("button", { name: "3D World", exact: true }).click();
    await sleep(800);
    const ovEnd = (await apiGet(page, "/api/world-model")).body;
    report.scenarios["S-F1"] = {
      stream_before: ovStart.local.stream_state,
      stream_after: ovEnd.local.stream_state,
      frames_before: ovStart.worker.frames,
      frames_after: ovEnd.worker.frames,
      last_error: ovEnd.local.last_error,
    };
  }

  // S-F2: Extended Multi-Segment Patrol Loop (15-20s exploration)
  {
    await page.getByRole("button", { name: "Drive", exact: true }).click();
    await sleep(600);
    await page.getByRole("button", { name: "Arm controls", exact: true }).click();
    await page.getByRole("button", { name: "Disarm and stop", exact: true }).waitFor({ state: "visible", timeout: 5000 });

    const stepSamples = [];
    const patrolLegs = [
      ["Forward", 1800],
      ["Turn right", 800],
      ["Forward", 1500],
      ["Turn right", 800],
      ["Forward", 1200],
    ];
    for (const [btn, ms] of patrolLegs) {
      await holdButton(page, btn, ms);
      await sleep(2200);
      const ov = (await apiGet(page, "/api/world-model")).body;
      stepSamples.push({
        leg: `${btn}_${ms}ms`,
        frames: ov.worker.frames,
        kfs: ov.worker.world_keyframes,
        gaussians: ov.worker.gaussians,
        state: ov.worker.sessions?.puppypi_1?.state,
        lost_count: ov.worker.sessions?.puppypi_1?.lost_count,
        last_step_ms: ov.local.last_step_ms,
        pose: ov.worker.sessions?.puppypi_1?.pose,
      });
    }
    await page.getByRole("button", { name: "STOP", exact: true }).click();
    await page.getByRole("button", { name: "Memory", exact: true }).click();
    await page.getByRole("button", { name: "3D World", exact: true }).click();
    await sleep(1200);
    await page.getByRole("button", { name: "Top-Down", exact: true }).click();
    await sleep(500);
    await page.screenshot({ path: `${OUT_DIR}/s_f2_patrol_topdown.png` });
    await page.getByRole("button", { name: "3DGS View", exact: true }).click();
    await page.getByRole("button", { name: "Snap to robot", exact: true }).click();
    await sleep(1500);
    await page.screenshot({ path: `${OUT_DIR}/s_f2_patrol_3dgs.png` });

    const finalOv = (await apiGet(page, "/api/world-model")).body;
    report.scenarios["S-F2"] = {
      legs: stepSamples,
      final_frames: finalOv.worker.frames,
      final_kfs: finalOv.worker.world_keyframes,
      final_gaussians: finalOv.worker.gaussians,
      blur_skipped: finalOv.worker.sessions?.puppypi_1?.blur_skipped,
      lost_count: finalOv.worker.sessions?.puppypi_1?.lost_count,
    };
  }

  // S-F3: Rapid drag coalescing stress + Empty Checkpoint name Save
  {
    const rendersBefore = totalRenders;
    maxInFlightRenders = 0;
    const vp = page.getByRole("application", { name: "Interactive 3DGS Render Viewport" });
    const box = await vp.boundingBox();
    const sx = box.x + box.width / 2;
    const sy = box.y + box.height / 2;
    await page.mouse.move(sx, sy);
    await page.mouse.down({ button: "left" });
    for (let i = 1; i <= 15; i++) {
      await page.mouse.move(sx + i * 4, sy + (i % 2 === 0 ? 3 : -3));
      await sleep(30);
    }
    await page.mouse.up({ button: "left" });
    await sleep(1600);
    const rendersSent = totalRenders - rendersBefore;

    await page.getByLabel("Checkpoint name").fill("");
    await page.getByRole("button", { name: "Save map", exact: true }).click();
    await sleep(2000);
    const ckpts = await apiGet(page, "/api/world-model/checkpoints");
    const errBanner = await page.locator(".banner").first().innerText().catch(() => null);
    report.scenarios["S-F3"] = {
      rapid_drag_moves: 15,
      renders_dispatched: rendersSent,
      max_in_flight_renders: maxInFlightRenders,
      empty_save_banner: errBanner,
      checkpoints_after_empty_save: (ckpts.body?.checkpoints || []).map((c) => c.name),
    };
  }

  // S-C2_verify & S-C4_opposite_yaw: Settled New/Load check & 180-deg opposite yaw reject
  {
    await page.getByRole("button", { name: "Top-Down", exact: true }).click();
    await page.getByLabel("Checkpoint name").fill("test_s_c2_settled");
    await page.getByRole("button", { name: "Save map", exact: true }).click();
    await page.waitForFunction(() => {
      const btn = [...document.querySelectorAll("button")].find((b) => b.textContent?.includes("Save map"));
      return btn && !btn.disabled;
    }, { timeout: 25000 });
    const pre = (await apiGet(page, "/api/world-model")).body;

    await page.getByRole("button", { name: "New map", exact: true }).click();
    await page.waitForFunction(() => {
      const btn = [...document.querySelectorAll("button")].find((b) => b.textContent?.includes("New map"));
      return btn && !btn.disabled;
    }, { timeout: 25000 });
    const afterNew = (await apiGet(page, "/api/world-model")).body;

    const row = page.locator(".world-row-item", { hasText: "test_s_c2_settled" });
    await row.getByRole("button", { name: "Load", exact: true }).click();
    await page.waitForFunction(() => {
      const btn = [...document.querySelectorAll("button")].find((b) => b.textContent?.includes("New map"));
      return btn && !btn.disabled;
    }, { timeout: 25000 });
    await sleep(600);
    const afterLoad = (await apiGet(page, "/api/world-model")).body;
    await page.screenshot({ path: `${OUT_DIR}/s_c2_settled_load.png` });

    await page.getByLabel("Session Mode").selectOption("manual_align");
    await page.getByRole("button", { name: "Start session", exact: true }).click();
    await sleep(600);
    const tp = pre.worker.sessions?.puppypi_1?.pose || { x: 0, y: 0, z: 0.2, yaw_deg: 0 };
    const oppYaw = ((tp.yaw_deg + 180 + 180) % 360 + 360) % 360 - 180;
    await page.getByLabel("X (m)").fill(String(Math.round(tp.x * 100) / 100));
    await page.getByLabel("Y down (m)").fill("0");
    await page.getByLabel("Z fwd (m)").fill(String(Math.round(tp.z * 100) / 100));
    await page.getByLabel("Yaw (deg)").fill(String(Math.round(oppYaw * 10) / 10));
    await page.getByRole("button", { name: "Align at UI pose", exact: true }).click();
    await page.waitForFunction(() => {
      const btn = [...document.querySelectorAll("button")].find((b) => b.textContent?.includes("Align at UI pose"));
      return btn && !btn.disabled;
    }, { timeout: 25000 });
    await sleep(400);
    const chipOpp = await page.locator(".world-status-chip").innerText().catch(() => null);
    const afterOpp = (await apiGet(page, "/api/world-model")).body;

    await page.getByRole("button", { name: "Auto-relocalize (ASMK)", exact: true }).click();
    await page.waitForFunction(() => {
      const btn = [...document.querySelectorAll("button")].find((b) => b.textContent?.includes("Auto-relocalize"));
      return btn && !btn.disabled;
    }, { timeout: 25000 });
    await page.getByRole("button", { name: "Start stream", exact: true }).click();
    await sleep(1000);

    report.scenarios["S-C2_settled"] = {
      saved: { frames: pre.worker.frames, kfs: pre.worker.world_keyframes, gaussians: pre.worker.gaussians },
      after_new: { frames: afterNew.worker.frames, kfs: afterNew.worker.world_keyframes, gaussians: afterNew.worker.gaussians },
      after_load: { frames: afterLoad.worker.frames, kfs: afterLoad.worker.world_keyframes, gaussians: afterLoad.worker.gaussians, map_id: afterLoad.worker.map_id },
    };
    report.scenarios["S-C4_opposite_yaw"] = {
      true_pose: tp,
      opposite_yaw_tested: oppYaw,
      chip: chipOpp,
      state: afterOpp.worker.sessions?.puppypi_1?.state,
      alignment: afterOpp.local?.last_alignment ? {
        accepted: afterOpp.local.last_alignment.accepted,
        reason: afterOpp.local.last_alignment.reason,
        inlier_count: afterOpp.local.last_alignment.inlier_count,
      } : null,
    };
  }

  report.console_errors = consoleErrors;
  report.page_errors = pageErrors;
  report.failed_requests = failedRequests;
  await writeFile(`${OUT_DIR}/report_def.json`, JSON.stringify(report, null, 2));
  await browser.close();
  console.log("BATCH_DEF_DONE");
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
