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

async function apiPost(page, path, payload = {}) {
  return page.evaluate(async ({ p, data }) => {
    const r = await fetch(p, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    return { status: r.status, body: await r.json().catch(() => null) };
  }, { p: path, data: payload });
}

async function holdButton(page, ariaLabel, holdMs) {
  const btn = page.getByRole("button", { name: ariaLabel, exact: true });
  await btn.waitFor({ state: "visible", timeout: 5000 });
  const box = await btn.boundingBox();
  if (!box) throw new Error(`Missing box for ${ariaLabel}`);
  const x = box.x + box.width / 2;
  const y = box.y + box.height / 2;
  await page.mouse.move(x, y);
  await page.mouse.down();
  await sleep(holdMs);
  await page.mouse.up();
}

async function main() {
  const browser = await chromium.launch({ args: ["--disable-gpu"] });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();

  const consoleErrors = [];
  const pageErrors = [];
  const failedRequests = [];
  page.on("console", (msg) => {
    if (msg.type() === "error") consoleErrors.push(msg.text());
  });
  page.on("pageerror", (err) => pageErrors.push(String(err)));
  page.on("requestfailed", (req) => {
    if (!req.failure()?.errorText?.includes("ERR_ABORTED")) {
      failedRequests.push(`${req.method()} ${req.url()}: ${req.failure()?.errorText}`);
    }
  });

  const report = { started_at: new Date().toISOString(), scenarios: {} };

  await page.goto(BASE_URL, { waitUntil: "domcontentloaded" });
  await page.getByLabel("Pairing code").fill(process.env.PUPPYPI_OPERATOR_TOKEN);
  await page.getByRole("button", { name: "Open Field Console", exact: true }).click();
  await page.getByRole("button", { name: "Memory", exact: true }).waitFor({ state: "visible", timeout: 10000 });

  // Open Memory -> 3D World first and initialize a fresh origin map on restarted Gazebo
  await page.getByRole("button", { name: "Memory", exact: true }).click();
  await page.getByRole("button", { name: "3D World", exact: true }).click();
  await sleep(600);
  await page.getByLabel("Checkpoint name").fill("room_v1_eval");
  await page.getByRole("button", { name: "New map", exact: true }).click();
  await sleep(1200);
  await page.getByLabel("Session Mode").selectOption("origin");
  await page.getByRole("button", { name: "Start stream", exact: true }).click();
  await sleep(2500);
  await page.screenshot({ path: `${OUT_DIR}/s_a0_initial_origin.png`, fullPage: false });

  // S-A1: Stationary Idle Dedup (15s)
  {
    const samples = [];
    for (let i = 0; i < 6; i++) {
      const ov = await apiGet(page, "/api/world-model");
      samples.push({
        t_s: i * 3,
        submitted: ov.body?.local?.submitted_frames,
        skips: ov.body?.local?.duplicate_skips,
        frames: ov.body?.worker?.frames,
        busy: ov.body?.worker?.busy,
        state: ov.body?.worker?.sessions?.puppypi_1?.state,
      });
      if (i < 5) await sleep(3000);
    }
    report.scenarios["S-A1"] = {
      samples,
      delta_submitted: samples[5].submitted - samples[0].submitted,
      delta_skips: samples[5].skips - samples[0].skips,
      delta_worker_frames: samples[5].frames - samples[0].frames,
    };
  }

  // S-A2: Slowest Speed Forward (5 cm/s, 1.5s)
  {
    await page.getByRole("button", { name: "Drive", exact: true }).click();
    await sleep(800);
    const before = (await apiGet(page, "/api/world-model")).body;
    const slider = page.getByLabel("Joystick speed");
    if (await slider.isVisible().catch(() => false)) {
      await slider.fill("5");
      await slider.dispatchEvent("input");
    }
    const armBtn = page.getByRole("button", { name: "Arm controls", exact: true });
    if (await armBtn.isVisible().catch(() => false)) {
      await armBtn.click();
      await page.getByRole("button", { name: "Disarm and stop", exact: true }).waitFor({ state: "visible", timeout: 5000 });
    }
    await holdButton(page, "Forward", 1500);
    await sleep(2200);
    await page.getByRole("button", { name: "STOP", exact: true }).click();
    await sleep(500);
    const after = (await apiGet(page, "/api/world-model")).body;
    report.scenarios["S-A2"] = {
      before_submitted: before.local.submitted_frames,
      after_submitted: after.local.submitted_frames,
      before_skips: before.local.duplicate_skips,
      after_skips: after.local.duplicate_skips,
      before_pose: before.worker.sessions?.puppypi_1?.pose,
      after_pose: after.worker.sessions?.puppypi_1?.pose,
      after_state: after.worker.sessions?.puppypi_1?.state,
      lost_count: after.worker.sessions?.puppypi_1?.lost_count,
      last_step_ms: after.local.last_step_ms,
    };
  }

  // S-A3: Normal Forward (18 cm/s, 1.5s) then Reverse (1.5s)
  {
    const slider = page.getByLabel("Joystick speed");
    if (await slider.isVisible().catch(() => false)) {
      await slider.fill("18");
      await slider.dispatchEvent("input");
    }
    const s0 = (await apiGet(page, "/api/world-model")).body;
    await page.getByRole("button", { name: "Arm controls", exact: true }).click();
    await page.getByRole("button", { name: "Disarm and stop", exact: true }).waitFor({ state: "visible", timeout: 5000 });
    await holdButton(page, "Forward", 1500);
    await sleep(2200);
    const sMid = (await apiGet(page, "/api/world-model")).body;
    await holdButton(page, "Reverse", 1500);
    await sleep(2200);
    await page.getByRole("button", { name: "STOP", exact: true }).click();
    const sEnd = (await apiGet(page, "/api/world-model")).body;
    report.scenarios["S-A3"] = {
      start_pose: s0.worker.sessions?.puppypi_1?.pose,
      mid_pose: sMid.worker.sessions?.puppypi_1?.pose,
      end_pose: sEnd.worker.sessions?.puppypi_1?.pose,
      frames_delta: sEnd.worker.frames - s0.worker.frames,
      kfs_delta: sEnd.worker.world_keyframes - s0.worker.world_keyframes,
      gaussians_before: s0.worker.gaussians,
      gaussians_after: sEnd.worker.gaussians,
      depth_mid: sMid.worker.sessions?.puppypi_1?.depth_range_m,
      depth_end: sEnd.worker.sessions?.puppypi_1?.depth_range_m,
      lost_delta: (sEnd.worker.sessions?.puppypi_1?.lost_count ?? 0) - (s0.worker.sessions?.puppypi_1?.lost_count ?? 0),
      last_step_ms: sEnd.local.last_step_ms,
    };
  }

  // S-A4: In-Place Yaw Rotation (500ms right, 500ms left, then 2200ms continuous right)
  {
    const r0 = (await apiGet(page, "/api/world-model")).body;
    await page.getByRole("button", { name: "Arm controls", exact: true }).click();
    await page.getByRole("button", { name: "Disarm and stop", exact: true }).waitFor({ state: "visible", timeout: 5000 });
    await holdButton(page, "Turn right", 500);
    await sleep(1600);
    const rRight = (await apiGet(page, "/api/world-model")).body;
    await holdButton(page, "Turn left", 500);
    await sleep(1600);
    const rLeft = (await apiGet(page, "/api/world-model")).body;
    await holdButton(page, "Turn right", 2200);
    await sleep(2600);
    await page.getByRole("button", { name: "STOP", exact: true }).click();
    const rSweep = (await apiGet(page, "/api/world-model")).body;
    report.scenarios["S-A4"] = {
      yaw_start: r0.worker.sessions?.puppypi_1?.pose?.yaw_deg,
      yaw_after_right_500: rRight.worker.sessions?.puppypi_1?.pose?.yaw_deg,
      state_after_right_500: rRight.worker.sessions?.puppypi_1?.state,
      yaw_after_left_500: rLeft.worker.sessions?.puppypi_1?.pose?.yaw_deg,
      state_after_left_500: rLeft.worker.sessions?.puppypi_1?.state,
      after_sweep_2200: {
        state: rSweep.worker.sessions?.puppypi_1?.state,
        lost_count: rSweep.worker.sessions?.puppypi_1?.lost_count,
        consecutive_lost: rSweep.worker.sessions?.puppypi_1?.consecutive_lost,
        yaw_deg: rSweep.worker.sessions?.puppypi_1?.pose?.yaw_deg,
        frames: rSweep.worker.frames,
        kfs: rSweep.worker.world_keyframes,
      },
    };
  }

  // S-B1 / S-B2 / S-B3: Try driving/turning until LOST or facing wall, inspect UI banner, recover back
  {
    // If not already LOST from S-A4 sweep, turn right further + drive toward wall/corner
    let cur = (await apiGet(page, "/api/world-model")).body;
    let attempts = 0;
    await page.getByRole("button", { name: "Arm controls", exact: true }).click();
    await page.getByRole("button", { name: "Disarm and stop", exact: true }).waitFor({ state: "visible", timeout: 5000 });
    while (cur.worker.sessions?.puppypi_1?.state !== "LOST" && attempts < 4) {
      await holdButton(page, "Turn right", 1800);
      await sleep(1800);
      cur = (await apiGet(page, "/api/world-model")).body;
      attempts++;
    }
    if (cur.worker.sessions?.puppypi_1?.state !== "LOST") {
      // Drive forward closer to wall
      await holdButton(page, "Forward", 2000);
      await sleep(2000);
      cur = (await apiGet(page, "/api/world-model")).body;
    }
    await page.getByRole("button", { name: "STOP", exact: true }).click();

    await page.getByRole("button", { name: "Memory", exact: true }).click();
    await page.getByRole("button", { name: "3D World", exact: true }).click();
    await sleep(1200);
    const lostBannerVisible = await page.getByText(/Visual tracking lost/i).isVisible().catch(() => false);
    await page.screenshot({ path: `${OUT_DIR}/s_b1_state.png`, fullPage: false });
    const gaussBeforeWait = cur.worker.gaussians;
    await sleep(3000);
    const curAfterWait = (await apiGet(page, "/api/world-model")).body;

    report.scenarios["S-B1"] = {
      attempts_to_induce_lost: attempts,
      state: curAfterWait.worker.sessions?.puppypi_1?.state,
      lost_count: curAfterWait.worker.sessions?.puppypi_1?.lost_count,
      consecutive_lost: curAfterWait.worker.sessions?.puppypi_1?.consecutive_lost,
      banner_visible: lostBannerVisible,
      gaussians_stayed_stable: curAfterWait.worker.gaussians === gaussBeforeWait,
      gaussians_before: gaussBeforeWait,
      gaussians_after_3s: curAfterWait.worker.gaussians,
      stream_state: curAfterWait.local.stream_state,
    };

    // S-B2: Turn back left toward mapped features to test auto-recovery
    await page.getByRole("button", { name: "Drive", exact: true }).click();
    await sleep(600);
    await page.getByRole("button", { name: "Arm controls", exact: true }).click();
    await page.getByRole("button", { name: "Disarm and stop", exact: true }).waitFor({ state: "visible", timeout: 5000 });
    for (let k = 0; k < Math.max(1, attempts + 1); k++) {
      await holdButton(page, "Turn left", 1600);
      await sleep(1500);
      const check = (await apiGet(page, "/api/world-model")).body;
      if (check.worker.sessions?.puppypi_1?.state === "ACTIVE") break;
    }
    await page.getByRole("button", { name: "STOP", exact: true }).click();
    await page.getByRole("button", { name: "Memory", exact: true }).click();
    await page.getByRole("button", { name: "3D World", exact: true }).click();
    await sleep(1500);
    const b2 = (await apiGet(page, "/api/world-model")).body;
    await page.screenshot({ path: `${OUT_DIR}/s_b2_after_return.png`, fullPage: false });
    report.scenarios["S-B2"] = {
      state: b2.worker.sessions?.puppypi_1?.state,
      lost_count: b2.worker.sessions?.puppypi_1?.lost_count,
      consecutive_lost: b2.worker.sessions?.puppypi_1?.consecutive_lost,
      frames: b2.worker.frames,
      gaussians: b2.worker.gaussians,
    };

    // S-B3: Explicit Auto-relocalize (ASMK) button click
    const relocBtn = page.getByRole("button", { name: "Auto-relocalize (ASMK)", exact: true });
    await relocBtn.click();
    await page.locator(".world-status-chip").waitFor({ state: "visible", timeout: 15000 }).catch(() => {});
    await sleep(800);
    const chipText = await page.locator(".world-status-chip").innerText().catch(() => null);
    const b3 = (await apiGet(page, "/api/world-model")).body;
    await page.screenshot({ path: `${OUT_DIR}/s_b3_reloc.png`, fullPage: false });
    report.scenarios["S-B3"] = {
      chip_text: chipText,
      state: b3.worker.sessions?.puppypi_1?.state,
      last_alignment: b3.local?.last_alignment ? {
        accepted: b3.local.last_alignment.accepted,
        inlier_count: b3.local.last_alignment.inlier_count,
        inlier_ratio: b3.local.last_alignment.inlier_ratio,
        scale: b3.local.last_alignment.scale,
        reason: b3.local.last_alignment.reason,
      } : null,
    };
  }

  // Ensure stream is active before Group C
  {
    const cur = (await apiGet(page, "/api/world-model")).body;
    if (cur.local.stream_state !== "streaming" && cur.worker.sessions?.puppypi_1?.state === "ACTIVE") {
      await page.getByRole("button", { name: "Start stream", exact: true }).click();
      await sleep(1500);
    }
  }

  // S-C1: Pause -> Interactive 3DGS View -> Resume
  {
    await page.getByRole("button", { name: "Pause", exact: true }).click();
    await sleep(1000);
    const pausedOv = (await apiGet(page, "/api/world-model")).body;
    await page.getByRole("button", { name: "3DGS View", exact: true }).click();
    await sleep(500);
    const snapBtn = page.getByRole("button", { name: "Snap to robot", exact: true });
    if (await snapBtn.isVisible().catch(() => false)) {
      await snapBtn.click();
      await sleep(1200);
    }
    // Fly 2 steps while paused
    await page.getByRole("button", { name: "↑ W", exact: true }).click().catch(() => {});
    await sleep(1000);
    await page.getByRole("button", { name: "↑ W", exact: true }).click().catch(() => {});
    await sleep(1200);
    const duringInspectOv = (await apiGet(page, "/api/world-model")).body;
    await page.screenshot({ path: `${OUT_DIR}/s_c1_paused_3dgs.png`, fullPage: false });

    await page.getByRole("button", { name: "Resume", exact: true }).click();
    await sleep(1200);
    const resumedOv = (await apiGet(page, "/api/world-model")).body;
    report.scenarios["S-C1"] = {
      paused_stream_state: pausedOv.local.stream_state,
      paused_session_state: pausedOv.worker.sessions?.puppypi_1?.state,
      frames_at_pause: pausedOv.worker.frames,
      frames_during_inspect: duringInspectOv.worker.frames,
      resumed_stream_state: resumedOv.local.stream_state,
      resumed_session_state: resumedOv.worker.sessions?.puppypi_1?.state,
    };
  }

  // S-C2: Save checkpoint -> New map -> Load checkpoint
  {
    const ckptInput = page.getByLabel("Checkpoint name");
    await ckptInput.fill("test_s_c2");
    await page.getByRole("button", { name: "Save map", exact: true }).click();
    await sleep(2000);
    const preReset = (await apiGet(page, "/api/world-model")).body;

    await page.getByRole("button", { name: "New map", exact: true }).click();
    await sleep(1500);
    const afterNew = (await apiGet(page, "/api/world-model")).body;

    await page.getByRole("button", { name: "Top-Down", exact: true }).click();
    await sleep(400);
    const row = page.locator(".world-row-item", { hasText: "test_s_c2" });
    await row.getByRole("button", { name: "Load", exact: true }).click();
    await sleep(2500);
    const afterLoad = (await apiGet(page, "/api/world-model")).body;
    await page.screenshot({ path: `${OUT_DIR}/s_c2_reloaded.png`, fullPage: false });
    report.scenarios["S-C2"] = {
      saved_frames: preReset.worker.frames,
      saved_kfs: preReset.worker.world_keyframes,
      saved_gaussians: preReset.worker.gaussians,
      after_new_frames: afterNew.worker.frames,
      after_new_gaussians: afterNew.worker.gaussians,
      after_load_frames: afterLoad.worker.frames,
      after_load_kfs: afterLoad.worker.world_keyframes,
      after_load_gaussians: afterLoad.worker.gaussians,
      sessions_after_load: Object.keys(afterLoad.worker.sessions || {}),
    };
  }

  // S-C3: Fail-closed Start stream when UNALIGNED (both UI click and direct API)
  {
    await page.getByLabel("Session Mode").selectOption("manual_align");
    await page.getByRole("button", { name: "Start session", exact: true }).click();
    await sleep(800);
    await page.getByRole("button", { name: "Start stream", exact: true }).click();
    await sleep(800);
    const bannerText = await page.locator(".banner").first().innerText().catch(() => null);
    const afterUiAttempt = (await apiGet(page, "/api/world-model")).body;
    const directApi = await apiPost(page, "/api/world-model/stream/start", { agent_id: "puppypi_1" });
    report.scenarios["S-C3"] = {
      ui_banner: bannerText,
      stream_state_after_ui: afterUiAttempt.local.stream_state,
      direct_api_status: directApi.status,
      direct_api_body: directApi.body,
    };
  }

  // S-C4: Wrong UI placement fail-closed reject
  {
    // Case 1: far outside map
    await page.getByLabel("X (m)").fill("25");
    await page.getByLabel("Z fwd (m)").fill("25");
    await page.getByLabel("Yaw (deg)").fill("180");
    await page.getByRole("button", { name: "Align at UI pose", exact: true }).click();
    await sleep(1500);
    const chip1 = await page.locator(".world-status-chip").innerText().catch(() => null);
    const ov1 = (await apiGet(page, "/api/world-model")).body;

    // Case 2: inside map coords (0, 0.2) but facing wrong way (yaw=180)
    await page.getByLabel("X (m)").fill("0");
    await page.getByLabel("Y down (m)").fill("0");
    await page.getByLabel("Z fwd (m)").fill("0.2");
    await page.getByLabel("Yaw (deg)").fill("180");
    await page.getByRole("button", { name: "Align at UI pose", exact: true }).click();
    await sleep(2500);
    const chip2 = await page.locator(".world-status-chip").innerText().catch(() => null);
    const ov2 = (await apiGet(page, "/api/world-model")).body;
    await page.screenshot({ path: `${OUT_DIR}/s_c4_rejected.png`, fullPage: false });

    report.scenarios["S-C4"] = {
      out_of_bounds_chip: chip1,
      out_of_bounds_state: ov1.worker.sessions?.puppypi_1?.state,
      wrong_yaw_chip: chip2,
      wrong_yaw_state: ov2.worker.sessions?.puppypi_1?.state,
    };
  }

  // S-C5: Coarse UI placement (~+0.12m X, -0.10m Z, +8deg yaw from active robot) -> Align at UI pose -> Start stream
  {
    // First probe true pose via auto-reloc on activate=false, OR use prior known pose offset cleanly
    const probe = await apiPost(page, "/api/world-model/sessions/align", {
      agent_id: "puppypi_1",
      auto_reloc: true,
      activate: false,
    });
    const truePose = probe.body?.refined_pose || { x: 0.12, y: 0, z: 0.21, yaw_deg: 4.5, pitch_deg: 0 };
    const cx = Math.round((truePose.x + 0.12) * 100) / 100;
    const cy = Math.round(truePose.y * 100) / 100;
    const cz = Math.round((truePose.z - 0.10) * 100) / 100;
    const cyaw = Math.round((truePose.yaw_deg + 8) * 10) / 10;

    await page.getByLabel("X (m)").fill(String(cx));
    await page.getByLabel("Y down (m)").fill(String(cy));
    await page.getByLabel("Z fwd (m)").fill(String(cz));
    await page.getByLabel("Yaw (deg)").fill(String(cyaw));
    await page.getByRole("button", { name: "Render 3DGS view", exact: true }).click();
    await sleep(1500);
    await page.getByRole("button", { name: "Align at UI pose", exact: true }).click();
    await sleep(2500);
    const chipOk = await page.locator(".world-status-chip").innerText().catch(() => null);
    const afterAlign = (await apiGet(page, "/api/world-model")).body;

    // Now Start stream and drive forward 500ms
    await page.getByRole("button", { name: "Start stream", exact: true }).click();
    await sleep(1000);
    await page.getByRole("button", { name: "Drive", exact: true }).click();
    await sleep(600);
    await page.getByRole("button", { name: "Arm controls", exact: true }).click();
    await page.getByRole("button", { name: "Disarm and stop", exact: true }).waitFor({ state: "visible", timeout: 5000 });
    await holdButton(page, "Forward", 500);
    await sleep(1800);
    await page.getByRole("button", { name: "STOP", exact: true }).click();
    await page.getByRole("button", { name: "Memory", exact: true }).click();
    await page.getByRole("button", { name: "3D World", exact: true }).click();
    await sleep(1000);
    const afterDrive = (await apiGet(page, "/api/world-model")).body;
    await page.screenshot({ path: `${OUT_DIR}/s_c5_aligned_stream.png`, fullPage: false });

    report.scenarios["S-C5"] = {
      probe_pose: truePose,
      coarse_input: { x: cx, y: cy, z: cz, yaw_deg: cyaw },
      chip_text: chipOk,
      aligned_state: afterAlign.worker.sessions?.puppypi_1?.state,
      refined_pose: afterAlign.local?.last_alignment?.refined_pose,
      inliers: afterAlign.local?.last_alignment?.inlier_count,
      stream_after_align: afterDrive.local.stream_state,
      frames_after_drive: afterDrive.worker.frames,
      lost_after_drive: afterDrive.worker.sessions?.puppypi_1?.lost_count,
    };
  }

  report.console_errors = consoleErrors;
  report.page_errors = pageErrors;
  report.failed_requests = failedRequests;
  await writeFile(`${OUT_DIR}/report_abc.json`, JSON.stringify(report, null, 2));
  await browser.close();
  console.log("BATCH_ABC_DONE");
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
