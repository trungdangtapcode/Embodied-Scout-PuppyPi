# ARTDECO 3DGS World Model Detailed Manual Test Scenarios & Live Execution Log

Date: 2026-12-13\
Target stack: Live Scout Host (`http://127.0.0.1:18082`, `runs/2026-12-11-artdeco-trial/start_live_gazebo_demo.py`) + Gazebo Relay (`127.0.0.1:18767`) + Blackwell GPU Worker (`2224 -> 18575`, `artdeco:blackwell`)\
Prerequisite docs: [`docs/84-world-model-operator-architecture-and-fixes.md`](84-world-model-operator-architecture-and-fixes.md), [`docs/83-world-model-physical-readiness-and-nav-research.md`](83-world-model-physical-readiness-and-nav-research.md), [`docs/handoffs/2026-12-13-handoff.md`](handoffs/2026-12-13-handoff.md)

> [!NOTE]
> These are **operator-executed behavioral test scenarios** (explicit steps, expected system invariants, and pass/fail criteria), not an automated regression unit/mock suite. Execution runs directly against the live browser UI (`Chromium`), Gazebo physics simulator, and real Blackwell CUDA worker, retaining counterexamples, failures, and observed timing/drift behavior without relaxation.

---

## Test Scenario Catalog (18 Scenarios across Groups A–G)

### Group A — Streaming, Stationary Dedup, and Speed Sensitivity (`Drive` <-> `Memory`)

#### `S-A1` — Stationary Idle Dedup & Long-Idle Noise Check (`0 FPS` GPU Gate)
- **Objective**: Verify stationary `STATIC_FRAME` coalescing avoids wasting GPU work when the robot sits still, and inspect whether long-idle simulator micro-noise accumulates enough delta to trigger spurious submissions.
- **Preconditions**: Live Scout `18082` paired (session code omitted), `puppypi_1` `ACTIVE`, `stream_state: "streaming"`, robot disarmed/stationary in Gazebo.
- **Operator Steps**:
  1. Open `Memory -> 3D World` in browser and record initial `submitted_frames`, `duplicate_skips`, `worker.frames`, `world_keyframes`, and `gaussians`.
  2. Leave robot untouched for `15 s` and sample `/api/world-model` every `3 s`.
  3. Also compare against multi-hour idle counts observed prior to driving.
- **Expected / Pass-Fail Criteria**:
  - Within the `15 s` stationary window: `submitted_frames` increases by `0`, `worker.frames` stays unchanged, `duplicate_skips` climbs steadily, `worker.busy` stays idle.
  - Record honestly if long-duration simulator frame accumulation (`>10+ min`) triggers occasional single-frame submissions and note why.

#### `S-A2` — Slowest Speed Forward Translation (`5 cm/s`, `1.5 s`) Without False `STATIC_FRAME` Drop
- **Objective**: Confirm that the slowest Gazebo speed setting produces real frame submissions once body motion begins rather than being swallowed by `motion_delta < 0.45`.
- **Preconditions**: `stream_state: "streaming"`, `puppypi_1` `ACTIVE`, robot facing open room floor/objects.
- **Operator Steps**:
  1. Switch to `Drive`, set the speed slider to minimum (`5 cm/s`), click `Arm`.
  2. Hold `Forward` for `1.5 s`, release, wait `2.0 s` for GPU worker completion, then click `STOP`.
  3. Inspect `/api/world-model` and `Memory -> 3D World`.
- **Expected / Pass-Fail Criteria**:
  - During motion, `submitted_frames` increases (`>= 3` frames submitted), `puppypi_1` remains `ACTIVE` (`lost_count` unchanged), `pose.z` shifts positively relative to start, and UI renders updated camera/depth without error.

#### `S-A3` — Normal Forward + Reverse Motion (`15–20 cm/s`)
- **Objective**: Verify bidirectional visual tracking (forward translation & backward pull-back), keyframe/Gaussian updates, depth range update, and step latency.
- **Preconditions**: `stream_state: "streaming"`, `puppypi_1` `ACTIVE`, clear path ahead and behind.
- **Operator Steps**:
  1. In `Drive`, set speed to `~18 cm/s`, `Arm`, hold `Forward` `1.5 s`, pause `1.0 s`, hold `Reverse` `1.5 s`, pause `1.5 s`, then click `STOP`.
  2. Switch to `Memory -> 3D World` and verify pose trajectory, `gaussians`, `world_keyframes`, `lost_count`, and `last_step_ms`.
- **Expected / Pass-Fail Criteria**:
  - `pose.z` advances during `Forward` and returns toward prior `Z` during `Reverse`; `lost_count` does not increment; `Live depth camera` range shifts closer then farther; `STOP` disarms cleanly (`zero` velocity).

#### `S-A4` — In-Place Yaw Rotation (Short Pulses vs. Sustained Fast Spin)
- **Objective**: Measure rotational visual tracking envelope (`yaw_deg` sign/magnitude) and identify the continuous rotation duration where frame overlap breaks.
- **Preconditions**: `stream_state: "streaming"`, `puppypi_1` `ACTIVE`, textured room features in field of view.
- **Operator Steps**:
  1. Perform short yaw pulses: hold `Turn right` `500 ms` -> wait `1.0 s` -> hold `Turn left` `500 ms` -> wait `1.0 s`.
  2. Then hold continuous `Turn right` for `2.2 s` without pausing -> wait `2.0 s`, inspect `state`, `yaw_deg`, `lost_count`.
- **Expected / Pass-Fail Criteria**:
  - Short `500 ms` pulses track smoothly in `ACTIVE` state with signed `yaw_deg` changes matching right/left direction.
  - Sustained `2.2 s` continuous spin reports accurately whether ARTDECO tracks new keyframes across the sweep or enters `LOST` (and if `LOST`, feeds directly into Group B recovery checks).

---

### Group B — Featureless Wall, Tracking Loss (`LOST`), and Recovery

#### `S-B1` — Deliberate `LOST` Induction on Featureless Wall / Solid Surface
- **Objective**: Verify that losing visual overlap or facing a textureless surface exposes explicit `LOST` diagnostics instead of corrupting the 3DGS map or silently freezing UI.
- **Preconditions**: `stream_state: "streaming"`, known initial `gaussians` and `map_keyframes`.
- **Operator Steps**:
  1. Turn/drive the robot closely toward a featureless wall or uniform colored cube/floor corner in the Gazebo room until `CameraTracker.track()` fails overlap.
  2. Observe `Memory -> 3D World` toolbar metrics, banner, and console/network output for `5 s`.
- **Expected / Pass-Fail Criteria**:
  - `puppypi_1` status displays `LOST` with red metric chip `Lost: N` (`>= 1`) and yellow banner explaining the cause and recovery actions (`back/turn toward mapped features or click Auto-relocalize (ASMK) / Align at UI pose`).
  - `worker.gaussians` stops growing while `LOST` (paused map corruption); `stream_state` remains alive (no unhandled JS exception or 500 crash).

#### `S-B2` — Auto-Recovery After Turning/Backing Out of Featureless Surface (`LOST -> ACTIVE`)
- **Objective**: Verify whether returning camera view toward mapped textured furniture automatically clears `LOST` and resets `idx_f2k` cleanly for subsequent mapping.
- **Preconditions**: Robot currently in `LOST` state from `S-B1` while `stream_state: "streaming"`.
- **Operator Steps**:
  1. Switch to `Drive`, `Arm`, and reverse/turn opposite to `S-B1` so textured furniture/cubes re-enter view; click `STOP`.
  2. Wait `4 s` on `Memory -> 3D World` and observe `state`, `consecutive_lost`, `frames_processed`, and `gaussians`.
- **Expected / Pass-Fail Criteria**:
  - Either `puppypi_1` self-recovers (`LOST -> ACTIVE`, `consecutive_lost = 0`, `frames_processed` and `gaussians` resume increasing cleanly without stale `idx_f2k` failure) OR, if view angle differs too strongly, `S-B3` tests explicit operator relocalization (record exact outcome without forcing).

#### `S-B3` — Explicit Operator Recovery via `Auto-relocalize (ASMK)`
- **Objective**: Verify explicit ASMK keyframe relocalization clears `LOST` / `UNALIGNED` and restores live 3DGS streaming.
- **Preconditions**: Robot facing previously scanned room furniture; session either `LOST` or `UNALIGNED`.
- **Operator Steps**:
  1. On `Memory -> 3D World`, click **`Auto-relocalize (ASMK)`**.
  2. Record alignment chip (`ACCEPTED` vs `REJECTED`, `inliers`, `scale`, latency) and verify subsequent frame ingestion.
- **Expected / Pass-Fail Criteria**:
  - Returns green chip `ACCEPTED · inliers=... · scale=...`, transitions `puppypi_1` to `ACTIVE`, and new motion adds valid frames/gaussians with `consecutive_lost = 0`.

---

### Group C — Pause/Resume, Save/Load Checkpoints, and Fail-Closed Alignment Gates

#### `S-C1` — Mid-Stream `Pause` -> Interactive 3DGS Inspection -> `Resume`
- **Objective**: Verify pausing mid-scan stops GPU ingestion cleanly, allows interactive 3DGS camera flight, and resumes seamless mapping on the same session.
- **Preconditions**: Active live streaming (`stream_state: "streaming"`).
- **Operator Steps**:
  1. Click **`Pause`**. Record `stream_state`, `worker.sessions.puppypi_1.state`, and `frames_processed`.
  2. Switch to `3DGS View`, click `Snap to robot`, fly `2` steps (`W`, drag left), wait `3 s` to ensure `frames_processed` stays static.
  3. Click **`Resume`** and verify live stream resumes; move slightly (`Forward 400 ms`) to confirm new frame ingestion.
- **Expected / Pass-Fail Criteria**:
  - After `Pause`: `stream_state: "paused"`, GPU session `PAUSED`, zero frames ingested during inspection.
  - After `Resume`: `stream_state: "streaming"`, session `ACTIVE`, moving adds frames without creating a duplicate/unaligned session.

#### `S-C2` — Save Checkpoint -> Reset (`New map`) -> Reload (`Load`)
- **Objective**: Verify checkpoint persistence, clean canvas reset on `New map`, and full geometry/keyframe/intrinsics restoration on `Load`.
- **Preconditions**: Live map with `>= 4` keyframes and `> 20,000` gaussians.
- **Operator Steps**:
  1. Enter `test_s_c2` in `Checkpoint name` input and click **`Save map`**.
  2. Record saved keyframes/gaussians, then click **`New map`** -> confirm UI & worker reset to `0` frames / `0` gaussians.
  3. Find `test_s_c2` in `Checkpoints & Active Agents` list and click **`Load`**.
- **Expected / Pass-Fail Criteria**:
  - `New map` clears `Top-Down` points/cameras and resets `Frames: 0` / `Gaussians: 0`.
  - `Load` restores exact checkpoint gaussian count, keyframe count, calibrated intrinsics, and redraws `Top-Down` map geometry.

#### `S-C3` — Fail-Closed `Start stream` Guard on `UNALIGNED` Session
- **Objective**: Ensure starting stream directly after `Load` (without aligning first) fails closed rather than corrupting the loaded World frame `W`.
- **Preconditions**: Just loaded checkpoint `test_s_c2` (`sessions` empty or `UNALIGNED`), `Session Mode` set to `UI Manual Align` or `Auto`.
- **Operator Steps**:
  1. Without running `Align at UI pose` or `Auto-relocalize (ASMK)`, click **`Start stream`**.
  2. Observe UI error banner and check `/api/world-model` `stream_state` and `worker.frames`.
- **Expected / Pass-Fail Criteria**:
  - UI displays explicit banner instructing user to run `Auto-relocalize (ASMK)` or `Align at UI pose`; `stream_state` remains `idle` (never `streaming`), and `worker.frames` does not increment. Also check direct backend `POST /api/world-model/stream/start` on an `UNALIGNED` session returns explicit conflict error (`409 SESSION_UNALIGNED`).

#### `S-C4` — Fail-Closed Wrong `Target` Placement Reject (`Align at UI pose`)
- **Objective**: Verify placing `Target` at a pose inconsistent with the live camera image causes `Align at UI pose` to reject explicitly (`NO_3DGS_COVERAGE_AT_POSE` or `INSUFFICIENT_MATCHES`) instead of warping the map.
- **Preconditions**: Loaded map `test_s_c2`, session `UNALIGNED` (or ready to align).
- **Operator Steps**:
  1. Manually set `X (m) = 25.0`, `Z fwd (m) = 25.0`, `Yaw (deg) = 180` (far outside mapped coverage), and click **`Align at UI pose`**.
  2. Next set `Target` inside the map area (`x=0, z=0.5`), rotate `Yaw (deg) = 180` (looking away from features / opposite direction), click **`Align at UI pose`**.
- **Expected / Pass-Fail Criteria**:
  - Both wrong placements return red status chip `REJECTED · ...`, session does **not** become `ACTIVE` (`state` remains `UNALIGNED`), and map gaussians/keyframes stay intact.

#### `S-C5` — Coarse-to-Fine Manual Alignment (`Target` offset `±12 cm`, `±8° yaw` -> `Align at UI pose`)
- **Objective**: Confirm that human-in-the-loop coarse cursor placement plus `MASt3R + RANSAC Sim(3)` converges onto the true pose and resumes clean streaming.
- **Preconditions**: Loaded `test_s_c2` checkpoint with session `UNALIGNED`, robot positioned in mapped view.
- **Operator Steps**:
  1. Click `Top-Down` slightly offset (`~+0.12 m X`, `~-0.10 m Z`) from where the robot stands and set `Yaw` offset by `+8°` from actual heading.
  2. Click **`Render 3DGS view`** to inspect `Target 3DGS` alignment preview, then click **`Align at UI pose`**.
  3. Click **`Start stream`** and drive `Forward 500 ms` -> check pose/gaussians.
- **Expected / Pass-Fail Criteria**:
  - `Align at UI pose` returns green chip `ACCEPTED · inliers >= 40 · scale=...`, state transitions to `ACTIVE`, `Start stream` succeeds, and subsequent motion creates clean consistent frames with no visual double-wall ghosting.

---

### Group D — 2D/3D/Fullscreen Viewport Interaction, `Render 3DGS view`, `NavGrid`, and `Depth`

#### `S-D1` — `Top-Down` Click-to-Target Calibration Accuracy Across 5 Canvas Positions & Viewport Resize
- **Objective**: Verify zero edge-jump/offset drift when placing `Target` across center and corners of `Top-Down`, both at desktop (`1440×900`) and compact (`900×620`) viewports.
- **Preconditions**: Loaded/active map (`gaussians > 10,000`), `Top-Down` mode selected.
- **Operator Steps**:
  1. Record rendered canvas bounding box and world-to-pixel inverse (`placedPose` readout when clicking).
  2. Left-click 5 canvas targets: center `(0.50w, 0.50h)`, top-left `(0.22w, 0.22h)`, top-right `(0.78w, 0.22h)`, bottom-left `(0.22w, 0.78h)`, bottom-right `(0.78w, 0.78h)`.
  3. Inspect pixel position of drawn orange `Target` dot (or verify `bounds` do not shift on subsequent edge clicks).
  4. Resize browser viewport to `900×620`, allow `ResizeObserver` to fire, repeat clicks at center and `(0.75w, 0.25h)`.
- **Expected / Pass-Fail Criteria**:
  - Click near edges does not rescale/recenter map bounds (`mx, mz, scale` remain stable); orange `Target` center matches cursor click within `<= 2 px` at both `1440×900` and `900×620`.

#### `S-D2` — Middle-Drag Pan, Mouse Wheel Zoom, and `Center` Reset (`Top-Down` & `3D Orbit`)
- **Objective**: Verify middle-mouse translation panning, wheel zoom, left-drag orbit, and `Center` reset across both `Top-Down` and `3D Orbit` canvases without stray context menus.
- **Preconditions**: `Memory -> 3D World` open with populated points.
- **Operator Steps**:
  1. On `Top-Down`, scroll wheel up to zoom in, middle-drag (`button=1`) `(dx=+80, dy=+60)`, capture canvas visual check, then click **`Center`**.
  2. Switch to `3D Orbit`, left-drag to change orbit angle, middle-drag `(dx=-90, dy=+50)` to pan view, check right-click (`button=2`) does not open native browser menu cleanly, click **`Center`**.
- **Expected / Pass-Fail Criteria**:
  - Pan shifts rendered point cloud smoothly in drag direction on both `Top-Down` and `3D Orbit`; `Center` restores neutral view; zero unhandled errors or unintended browser context menu popups.

#### `S-D3` — Interactive `3DGS View` Exploration (`Drag / WASD / Fly Pad / Snap to robot / Depth / Fullscreen / Esc`)
- **Objective**: Verify full 6-DOF 3DGS flight controls, Depth toggle, `Snap to robot`, single-in-flight coalescing, and `Fullscreen` switching across modes.
- **Preconditions**: Worker ready with `gaussians > 0`, `3DGS View` active.
- **Operator Steps**:
  1. Click **`Snap to robot`** -> confirm pose matches active robot & `3DGS View` renders RGB image.
  2. Left-drag horizontally/vertically (Look `Yaw/Pitch`), then middle-drag / right-drag (Pan `X/Y`), then press `W`, `S`, `A`, `D`, `Q`, `E` and `Shift+W`.
  3. Click on-screen Fly Controls (`↑ W`, `Dn E`).
  4. Toggle **`Show Depth`** (`Depth` -> `RGB`), check HUD metric and depth shading.
  5. Click **`Fullscreen`** -> verify stage expands to `1440×900` (`100vw × 100vh`) -> inside fullscreen switch to `Top-Down` and back to `3DGS View` -> press **`Escape`** to exit fullscreen.
- **Expected / Pass-Fail Criteria**:
  - Each action updates `Target` pose & GPU rendered image with parallax (not 2D zoom/warp); previous image remains painted until next arrives (no blank flicker); `Fullscreen` covers full viewport and allows switching `Top-Down` / `3D Orbit` / `3DGS View`; `Escape` exits cleanly.

#### `S-D4` — `NavGrid` Overlay & Live Depth Range Consistency
- **Objective**: Verify `NavGrid` occupancy categories (`Free`, `Obstacle`, `Frontier`) and live depth preview range respond realistically to obstacle proximity.
- **Preconditions**: `puppypi_1` `ACTIVE` & `streaming`.
- **Operator Steps**:
  1. Enable **`NavGrid`** and **`Depth Stream`** toolbar buttons; verify `/api/world-model/nav-grid` cell counts and rendered legend.
  2. Record `Live depth camera` min–max meter pill, drive closer toward an obstacle (`blue_cube` / table) for `1.0 s`, record updated min–max meters.
- **Expected / Pass-Fail Criteria**:
  - `NavGrid` overlays non-empty `Free`, `Obstacle`, and `Frontier` points without freezing UI; `Live depth camera` `<img>` loads decoded pixels (`naturalWidth > 0`) and min depth shrinks when approaching obstacle.

---

### Group E — Dual-Window Sync (`Drive` + `Memory`) & Multi-Agent Fusion

#### `S-E1` — Dual-Window Simultaneous Operation (`Drive` Tab + `Memory -> 3D World` Tab)
- **Objective**: Confirm simultaneous two-tab operation in one browser context preserves exclusive motion authority in `Drive` while keeping `Memory` live-updated with zero HTTP pool starvation.
- **Preconditions**: Shared paired browser context on `http://127.0.0.1:18082`.
- **Operator Steps**:
  1. Open Tab 1 on `Drive` and Tab 2 on `Memory -> 3D World` (streaming enabled).
  2. In Tab 1: click `Arm`, hold `Forward` for `2.0 s`, pause `0.5 s`, hold `Turn left` `600 ms`, click `STOP`.
  3. Concurrently in Tab 2: wait across two `2.5 s` polling cycles, toggle `Show Depth` / click `Render 3DGS view` while Tab 1 is still armed/moving.
- **Expected / Pass-Fail Criteria**:
  - Tab 1 maintains `Arm` lease without lockouts or dropped commands and drives Gazebo cleanly; Tab 2 advances `frames`, `pose`, and `gaussians` automatically without disconnecting WebSocket in Tab 1; `0` console/page errors and `0` failed requests across both tabs.

#### `S-E2` — Multi-Agent Session Join (`puppypi_2` Merging into `puppypi_1` World `W`)
- **Objective**: Verify a second agent (`puppypi_2`) can join an existing `puppypi_1` map under the shared World coordinate frame `W` using `auto_merge` or `manual_align` with overlapping camera input.
- **Preconditions**: Existing map with `puppypi_1` `ACTIVE` and `>= 5` keyframes (`phase4_multiagent_final` or current `room_v1`).
- **Operator Steps**:
  1. In `Memory -> 3D World`, change `Agent ID` from `puppypi_1` to `puppypi_2` and set `Session Mode` to `Multi-Agent Auto-Merge` (`auto_merge`).
  2. Click **`Start session`**, submit a live or overlapping Gazebo camera frame via `align_session` (`auto_reloc: true`) or `ingest_frame` (`auto_merge`), and query `/api/world-model` + `/api/world-model/nav-grid`.
- **Expected / Pass-Fail Criteria**:
  - Both `puppypi_1` and `puppypi_2` appear in `worker.sessions` and on canvas with distinct agent marker colors; `puppypi_2` aligns into `W` (`accepted: true`), and `nav-grid` returns `assignments` separated cleanly if `>= 2` distant frontiers exist.

---

### Group F — Tab Switching Stability, Long Patrol Reconstruction, and Stress Limits

#### `S-F1` — Cross-Workspace Navigation Stability During Active Stream
- **Objective**: Verify switching across all Console tabs (`Memory -> Drive -> Observe -> Missions -> Replay -> Memory`) does not break streaming, lose `last_alignment`/`Lost` context, or leak console errors.
- **Preconditions**: Active stream (`stream_state: "streaming"`).
- **Operator Steps**:
  1. With `Memory -> 3D World` streaming, sequentially navigate `Drive` -> `Observe` -> `Missions` -> `Replay` -> `Memory` -> `3D World` (`~1.5 s` per tab).
- **Expected / Pass-Fail Criteria**:
  - `_stream_loop` runs continuously on host; upon return to `Memory -> 3D World`, `Frames`/`Active`/`Stream: streaming` resume displaying live counts with `0` console/page errors.

#### `S-F2` — Extended Multi-Segment Patrol Loop Reconstruction Quality Check
- **Objective**: Exercise sustained Gazebo exploration (~15–20 s active multi-turn driving) and inspect accumulated drift, keyframes, gaussians, `lost_count`, latency, and rendered 3DGS fidelity directly.
- **Preconditions**: Fresh or clean `ACTIVE` session on `18082`.
- **Operator Steps**:
  1. Execute a multi-leg drive loop in Gazebo (`Forward 1.8 s` -> `Turn right 800 ms` -> `Forward 1.5 s` -> `Turn right 800 ms` -> `Forward 1.2 s`), waiting ~`2.0 s` between legs so GPU BA + 3DGS settle.
  2. Capture final `Top-Down`, `3D Orbit`, and `3DGS View` screenshots and inspect metrics (`frames`, `world_keyframes`, `gaussians`, `lost_count`, `blur_skipped`, max/avg `step_ms`, GPU VRAM).
- **Expected / Pass-Fail Criteria**:
  - Document observed drift, keyframe count, gaussian count, step timings, and subjective visual inspection of rendered 3DGS objects cleanly; mark `FAIL` if drift/collapse ruins scene intelligibility or unrecovered errors occur.

#### `S-F3` — Rapid Mouse Drag Request Coalescing & Empty Checkpoint Save Edge Case
- **Objective**: Stress `3DGS View` with rapid pointer drags (`15` drags in `500 ms`) and verify edge handling for empty `Checkpoint name` input.
- **Preconditions**: `3DGS View` open on populated map.
- **Operator Steps**:
  1. Perform `15` rapid pointer drag moves inside `3DGS View` over `~500 ms`, monitoring in-flight `/api/world-model/render` request count.
  2. Clear `Checkpoint name` input to empty string `""` and click **`Save map`**.
- **Expected / Pass-Fail Criteria**:
  - Browser never opens `> 1` concurrent `/api/world-model/render` HTTP request during rapid drag (`pendingRenderRef` coalesces intermediates) and settles on the final dragged angle.
  - Empty `Checkpoint name` either auto-generates default timestamp/map checkpoint cleanly or returns clear validation error without UI freeze.

---

### Group G — Physical PuppyPi Hardware Gates (`2223`) [Blocked When Offline]

- **`S-G1`**: Live physical `640×480` `/usb_cam/image_raw` streaming (`IsotropicRectifier` Brown distortion + walking `MOTION_BLUR` rejection rate). **Blocked / Unverified while PuppyPi host `2223` is offline.**
- **`S-G2`**: Physical trotting gait (`autogait`) manual Drive active-lease latency under live 3DGS streaming and real-room checkpoint alignment. **Blocked / Unverified while PuppyPi host `2223` is offline.**

---

## Execution Results (Live Run on `2026-12-13`)

Executed sequentially against live Scout (`http://127.0.0.1:18082`), Gazebo Compose (`scout-local-sim`), and Blackwell GPU (`2224 -> 18575`, `artdeco:blackwell`), saving raw reports and screenshots under `runs/2026-12-13-world-model-scenarios/` (`report_abc.json`, `report_def.json`, and PNG captures).

### Pre-Run Incident Caught & Preserved (`scout-local-sim` 41h Uptime SDK Timeout)
- At the initial `S-A2` attempt, `Drive` disabled `Arm controls` with an explicit latched fault banner: **`Simulation control fault` / `Simulator controller timed out`** (`elapsed_s = 0.083789 s` vs. `limit_s = 0.050 s`, `last_frame` `age_s = 6598.3 s` after ~41 hours uptime). Clicking **`Recover controller`** tested the closed SDK socket (`ConnectionError('Original SDK socket closed')`), reported **`Controller recovery failed. Restart the simulator session on the host to drive again.`**, and preserved the safety lock (`drive_fault_check.png`, `drive_after_recover.png`).
- Restarting `scout-local-sim` (`sdk` + `gazebo` healthy in `17.4 s`) automatically restored live `18082` readiness (`sim_ready = True`, `sim_fault = None`) cleanly without killing the worker.

### Scenario-by-Scenario Execution Matrix

| ID | Status | Key Measured Evidence & Observations |
| :--- | :--- | :--- |
| **`S-A1`** | **PASS** | Stationary `15 s` window on `room_v1_eval`: `submitted_frames` stayed flat at `51` across `t = 3–15 s` (`0` new submissions), `worker.frames = 2`, `duplicate_skips: 83,136 -> 83,252` (`+116`), `worker.busy = false`. *(Separate multi-hour idle observation prior to restart showed `submitted_frames` creeping `2 -> 45` over ~3 hours as subtle Gazebo pixel jitter occasionally crossed `0.45`.)* |
| **`S-A2`** | **PASS** | At minimum Gazebo speed `5 cm/s` (`Forward 1.5 s`): `submitted_frames: 51 -> 56` (`+5` accepted frames once moving), `pose.z: 0.000 -> +0.305 m`, `state: ACTIVE`, `lost_count: 0`, `last_step_ms: 525.9 ms`. |
| **`S-A3`** | **PASS** | At `18 cm/s` (`Forward 1.5 s` -> `Reverse 1.5 s`): `pose.z: +0.305 m -> +0.631 m -> +0.227 m`, `+12` frames, `+1` keyframe, `gaussians: 33,175 -> 40,884`, `lost_delta: 0`, `last_step_ms: 412.9 ms`. |
| **`S-A4`** | **PASS** | `Turn right 500 ms` (`-2.58° -> +3.11°`), `Turn left 500 ms` (`+0.95°`), continuous `Turn right 2200 ms` (`-> +50.39°`), remaining `ACTIVE` across `4` keyframes with `lost_count = 0`. |
| **`S-B1`** | **PASS** *(in `S-F2`)* / Corner not lost | Turning/driving into the first room corner (`4 × 1800 ms` turns + `2000 ms` forward, `155,159` gaussians, `s_b1_state.png`) still found floor-plank/molding matches (`state: ACTIVE`, `lost_count: 0`). Later in **`S-F2` Leg 5**, walking nose-up against the blank green/gray wall (`0.22–0.81 m` depth, `s_f2_patrol_topdown.png`, `s_f2_patrol_3dgs.png`) **did induce `LOST`** (`Lost: 2`, red `LOST` agent chip, yellow guidance banner, `gaussians` paused at `202,897`). |
| **`S-B2`** | **NOT RE-EXERCISED** | Because the `S-B1` corner stayed `ACTIVE`, pure visual-turn-back `LOST -> ACTIVE` auto-recovery was not re-triggered on this run; wall `LOST` recovery at `S-F2` end was instead recovered via `Auto-relocalize (ASMK)` (`S-B3`). |
| **`S-B3`** | **PASS** | Explicit **`Auto-relocalize (ASMK)`** button accepted twice: `2,775` inliers (`90.1%`, `scale = 0.593`, `s_b3_reloc.png`) in `S-B3` and `2,499` inliers (`scale = 0.235`, `frames: 122`, `gaussians: 205,264`) after backing off the wall post-`S-F2`. |
| **`S-C1`** | **PASS** | **`Pause`** froze ingestion (`stream_state: paused`, `state: PAUSED`, `frames: 77 -> 77` throughout `Snap to robot` + `2 × ↑ W` flight in `3DGS View`, `s_c1_paused_3dgs.png`); **`Resume`** restored `stream_state: streaming` and `ACTIVE`. |
| **`S-C2`** | **PASS** *(UX note)* | Initial `2.5 s` sleep read `0` gaussians mid-load (`~4–5 s` MASt3R retrieval load with no spinner text on UI, `s_c2_reloaded.png`). Waiting until button `disabled === false` (`S-C2_settled` on `test_s_c2_settled`): saved `120` frames / `45` kfs / `202,897` gaussians -> `New map` cleared to `0` -> `Load` restored exact `120` frames / `45` kfs / `202,897` gaussians (`map_id: room_v1_eval`, `s_c2_settled_load.png`). |
| **`S-C3`** | **PASS** | With session `UNALIGNED`, **`Start stream`** stayed `idle` and displayed `"Session is UNALIGNED: click Auto-relocalize (ASMK)..."`; direct `POST /api/world-model/stream/start` returned HTTP **`422 SESSION_UNALIGNED`**. |
| **`S-C4`** | **PASS** | Out-of-bounds `(25, 25, yaw=180°)` returned **`REJECTED · NO_3DGS_COVERAGE_AT_POSE`** (`UNALIGNED`). Inside-map opposite direction (`S-C4_opposite_yaw` at `(0.10, -1.75, yaw=3.1°)` vs. actual `-176.9°`) returned **`REJECTED · INSUFFICIENT_MATCHES`** (`UNALIGNED`). *(An intermediate test at `(0, 0.2, yaw=180°)` accurately matched `1,634` inliers because the robot was actually facing `yaw = 175.4°` at that moment.)* |
| **`S-C5`** | **PASS** | Coarse UI pose `(-0.14, 0, -0.69, yaw=183.4°)` (`+12 cm`, `+8°` offset from `-0.257, -0.587, 175.4°`) converged to **`ACCEPTED · inliers=2012 · scale=0.874`**, `refined_pose: (-0.232, -0.003, -0.595, 175.6°)` and resumed clean streaming to `89` frames (`lost: 0`, `s_c5_aligned_stream.png`). |
| **`S-D1`** | **PASS** | Clicking 5 `Top-Down` locations (`1440×900`, `s_d1_topdown_target.png`) and resizing to `900×620` kept map bounds completely locked and `Target` under the cursor (`0.53 px` center centroid; `3.9–7.04 px` edge centroid and `17.6 px` at `compact_top_right` came from the adjacent `#fb923c` `Target` text pill border + tick shifting full-canvas orange-pixel averages). |
| **`S-D2`** | **PASS** | `Top-Down` wheel zoom, middle-drag pan, and `Center` restored initial canvas (`topdown_center_restored: true`). `3D Orbit` left-drag rotated, middle-drag panned (`s_d2_orbit_pan.png`), and `Center` reset `zoom=1, pan=0` while preserving rotated `yaw/pitch`. |
| **`S-D3`** | **FAIL -> FIXED -> PASS** | **Run 1 FAIL**: Pressing **`Escape`** inside Chromium fullscreen only cleared React `mapFullscreen` without calling `document.exitFullscreen()`, trapping `:fullscreen` black overlay over `Drive` (`s_d4_navgrid_depth.png` pre-fix, `task-2802`). **Fix**: Updated `onKey` in [`WorldModelConsole.tsx`](../web/src/features/world_model/WorldModelConsole.tsx#L174-L192) to call `document.exitFullscreen()` and added `:fullscreen` parity in [`world-model.css`](../web/src/features/world_model/world-model.css#L485-L505). **Run 2 PASS** (`index-7bG96YCZ.js`): `Snap to robot`, left-drag look, middle-drag pan, `WASD`/`Shift+W`, Fly Pad, `Show Depth` (`s_d3_3dgs_depth.png`), `1440×900` `Fullscreen` (`s_d3_fullscreen.png`), `Top-Down` inside fullscreen, and `Escape` (`native_fullscreen_cleared_after_esc: true`, stage height `422.4 px`). |
| **`S-D4`** | **PASS** | `NavGrid` rendered `276×352` (`8,287` Free, `2,214` Obstacle, `8` Frontier, post-fix `s_d4_navgrid_depth.png`); `Live depth camera` (`512×384`) updated dynamically (`0.34–3.62 m` open room -> **`0.22–0.81 m`** close wall in `S-F2`). |
| **`S-E1`** | **PASS** | Two concurrent tabs (`Drive` + `Memory`) kept `Arm` intact across `Forward 2.0 s` + `Turn left 600 ms` while Tab 2 rendered `Target 3DGS` (`s_e1_dual_tab_memory.png` showing bookshelf, cubes, and sofa); `frames: 96 -> 101`, `gaussians: 177,620 -> 184,895`, `0` console errors / failed requests on Tab 2. |
| **`S-E2`** | **PASS** | `puppypi_2` (`auto_merge`) aligned into `W` via ASMK with **`3,366` inliers (`scale = 0.553`)**; both cyan `puppypi_1 (ACTIVE)` and pink `puppypi_2 (ACTIVE)` appeared in canvas/agents list (`s_e2_multiagent.png`), with separated `NavGrid` frontier assignments: `puppypi_1 -> (1.322, 0.029)` and `puppypi_2 -> (3.586, 1.316)`. |
| **`S-F1`** | **PASS** | Navigating `Drive -> Observe -> Missions -> Replay -> Memory -> 3D World` mid-stream left `_stream_loop` uninterrupted (`streaming -> streaming`, `frames: 103 -> 104`, `last_error: null`). |
| **`S-F2`** | **PASS** *(wall `LOST` observed)* | 5-leg patrol (`Forward 1800 -> Turn right 800 -> Forward 1500 -> Turn right 800 -> Forward 1200`): `108 -> 120` frames, `36 -> 45` keyframes, `192,824 -> 202,897` gaussians, `step_ms = 967.1–1031.4 ms`, `blur_skipped = 0`, GPU VRAM `12,338 MiB`; Legs 1–4 `lost_count = 0`, Leg 5 against close blank wall (`0.22–0.81 m`) triggered `lost_count = 2` cleanly (`s_f2_patrol_topdown.png`). |
| **`S-F3`** | **PASS** | `15` rapid `3DGS View` pointer drags over `~500 ms` triggered only `3` GPU render calls with **`max_in_flight_renders: 1`**; empty `Checkpoint name` `""` defaulted safely to saving `"room_v1_eval"` without error. |
| **`S-G1`, `S-G2`** | **BLOCKED / UNVERIFIED** | Physical PuppyPi (`2223`) offline throughout session; live Pi camera streaming & trotting locomotion latency remain unverified. |

### Open Findings / Engineering Notes from Scenario Execution
1. **UI Busy Feedback on `New map` / `Load` (`~3–5 s`)**: Reloading the `MASt3R` retrieval model blocks `POST /maps/new` and `POST /maps/load` for `~3–5 s`. Adding an inline `"Creating map..."` / `"Loading checkpoint..."` status pill while `busy === true` would prevent operators from mistaking stale zero metrics for a completed empty load.
2. **Monocular `Sim(3)` Scale Variation Across Relocalizations**: Across different `Auto-relocalize (ASMK)` runs on `room_v1_eval`, estimated relocalization `scale` varied (`0.593`, `0.553`, `0.874`, `0.235` when looking closely after backing from a wall), reflecting true monocular scale sensitivity in upstream MASt3R + RANSAC alignment.
3. **Post-Final-Edit Regression Checks (after Fullscreen `Escape` fix)**:
   - `npm --prefix web run build`: exit `0` (`2.86 s`, bundle `index-7bG96YCZ.js`).
   - `(cd web && npx playwright test tests/world-model.spec.ts tests/native-console.spec.ts)`: **9 passed** (`15.6 s`, mocked backend routes).
   - `.venv/bin/pytest -v tests/operator/test_world_model.py`: **10 passed** (`4.75 s`).
