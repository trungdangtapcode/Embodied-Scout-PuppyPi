# 3DGS World Model Operator Architecture, UI Markers, Multi-Window Sync, and Live Diagnostics

Status: **Verified on Blackwell GPU (`2224 -> 18575`) + Live Gazebo (`18767`) + Scout (`18082`) & Chromium E2E** *(Physical PuppyPi `2223` offline / not tested in this phase)*\
Related design & prior research: [`docs/81-3dgs-world-model-selection.md`](81-3dgs-world-model-selection.md), [`docs/82-unified-world-3dgs-design.md`](82-unified-world-3dgs-design.md), [`docs/83-world-model-physical-readiness-and-nav-research.md`](83-world-model-physical-readiness-and-nav-research.md)

---

## 1. Visual SLAM Pose (`puppypi_1`) vs. Operator `Target` Marker

### 1.1 Cyan Robot Marker (`puppypi_1 (<STATE>)`, `#22d3ee`)
- **Provenance**: Computed **strictly from monocular RGB images** (`jpeg_b64` + `timestamp`) inside [`UnifiedWorldEngine.ingest_frame`](../teach_and_find/world_model/gpu_worker.py#L1068-L1270) via ARTDECO / MASt3R-SLAM (`CameraTracker` + `FactorGraph`). [`WorldModelService._stream_loop`](../teach_and_find/world_model/service.py#L411-L481) never transmits Gazebo simulator pose or odometry to the GPU worker.
- **Origin & Tracking**: Frame 0 in `origin` mode establishes `T_WC = identity_Sim3` (`(0, 0, 0)`). Subsequent frames track relative camera motion visually across consecutive frames and keyframes.
- **Physical Reality**: Physical PuppyPi executes the exact same image-only pipeline, so pose accuracy and relocalization depend on calibrated camera intrinsics, sufficient lighting, and textured landmarks (blank walls or rapid rotation beyond visual overlap trigger `Insufficient match` / `LOST`).

### 1.2 Orange `Target` Marker (`placedPose`, `#fb923c` + `0.35 m` Heading Tick)
- **What it is**: A **browser-local manual pose cursor** in [`WorldModelConsole.tsx`](../web/src/features/world_model/WorldModelConsole.tsx) and [`WorldSceneCanvas.tsx`](../web/src/features/world_model/WorldSceneCanvas.tsx), defaulting to `(x=0, y=0, z=0, yaw=0, pitch=0)`. It is **not** a navigation waypoint for the robot to drive toward.
- **Why both dots appear**: While streaming from origin, `puppypi_1` moves away with visual SLAM while `Target` remains wherever the operator placed it (initially `(0, 0, 0)`).
- **When `Target` affects the backend**:
  - Moving `Target` on `Top-Down`, scrolling/flying in `3DGS View`, or clicking **`Render 3DGS view`** (`POST /api/world-model/render`) is read-only preview — it does **not** alter the 3DGS map or `puppypi_1`'s live pose.
  - Clicking **`Align at UI pose`** (`POST /api/world-model/sessions/align` with `coarse_pose: placedPose`) is used after power-off/interruption, checkpoint reload (`UNALIGNED`), or multi-agent join (`puppypi_2`). The GPU renders a 3DGS view at `placedPose` and verifies MASt3R + RANSAC Sim(3) geometric agreement (`correspondences >= 100`, `match_frac >= 0.03`, `inlier_count >= 40`, `inlier_ratio >= 0.30`). Only when accepted does `puppypi_1` update to `refined_pose` (`ACTIVE`) to continue mapping seamlessly.
- **Other Canvas Markers (`WorldSceneCanvas.tsx`)**: Small blue dots/line (`#93c5fd`) show camera keyframe trajectory; NavGrid green = `Free`, orange fill = `Obstacle`, purple dots = `Frontier`.

---

## 2. True 3DGS Reconstruction vs. 2D Panorama & Interactive Viewport Modes

### 2.1 Why Rendered Views Have Real Depth & Parallax (Not Panorama)
- A **Panorama** stitches 2D/spherical photos from a single optical center: rotating works, zooming only scales 2D pixels, and moving laterally/forward reveals no occluded geometry.
- ARTDECO **`SceneModel`** ([`h3dgsv3.py`](https://github.com/InternRobotics/ARTDECO/blob/bb654395826e50ac9e4671682d901377115a24ce/Reconstruct/scene/scene_models/h3dgsv3.py#L617-L700)) stores explicit 3D Gaussians `(xyz, scaling, rotation, opacity, f_dc, f_rest)` in GPU VRAM. Each render invokes CUDA `gsplat` rasterization (`SceneModel.render(width, height, view_matrix)`), scaling focal lengths (`fl_x = width / (2 * tanfovx)`) to preserve camera FOV while rendering true 3D parallax and metric depth (`invdepth`).

### 2.2 Three Canvas Modes + Interactive `Fullscreen` Exploration
Implemented across [`WorldModelConsole.tsx`](../web/src/features/world_model/WorldModelConsole.tsx), [`WorldSceneCanvas.tsx`](../web/src/features/world_model/WorldSceneCanvas.tsx), [`Interactive3DGSView.tsx`](../web/src/features/world_model/Interactive3DGSView.tsx), and [`world-model.css`](../web/src/features/world_model/world-model.css):

| Mode | Renderer & Data | Controls | Notes |
| :--- | :--- | :--- | :--- |
| **`Top-Down`** | Browser 2D Canvas (`max_points=3000` + `NavGrid`) | Left/Right click: place `Target` `(X, Z)` · Middle-drag: pan · Wheel: zoom · `Center`: reset view | Bounds exclude `placedPose` so clicking near edges never shifts map center |
| **`3D Orbit`** | Browser Canvas projection of `3000` sampled 3D points (60 FPS local) | Left-drag: orbit `yaw/pitch` · Middle-drag: pan · Wheel: zoom · `Center`: reset view | Instant client-side 3D inspection without GPU round trips |
| **`3DGS View`** (+ compact **`Target 3DGS`**) | GPU CUDA `gsplat` via `/api/world-model/render` | Left-drag: look (`Yaw/Pitch`) · Middle/Right-drag/`Shift+drag`: pan · Wheel / `W,S`: forward/back · `A,D`: strafe · `Q,E`: up/down · Arrows: turn · `Snap to robot` · `Show Depth` | Also includes on-screen Fly Pad (`← A`, `↑ W`, `↓ S`, `D →`, `Up Q`, `Dn E`); `Shift` + key = `2.5x` step |
| **`Fullscreen` / `Exit fullscreen` (`Esc`)** | Expands `.world-map-stage.is-fullscreen` to `100vw × 100vh` across all 3 modes | Works in `Top-Down`, `3D Orbit`, and `3DGS View` simultaneously; syncs `fullscreenchange` + CSS fallback | Lets operator switch freely between 2D map and 3DGS flight without leaving fullscreen |

### 2.3 Why Interactive 3DGS Exploration Feels Responsive
1. **CUDA Rasterization Cost (`gpu_worker.py` `render_view`)**: Benchmark over SSH `2224` (`gazebo_live_room`):
   - `480×360` drag preview: `378.2 ms` (`43,703 bytes` JSON)
   - `640×480` settled view: `377.6 ms` (`64,047 bytes` JSON) — nearly `3×` faster than `800×600` (`981.9 ms`) and `3.5×` faster than `960×720` (`1329.3 ms`).
2. **Single-In-Flight Coalescing (`WorldModelConsole.tsx` `scheduleRenderAtPose`)**: Keeps at most `1` active `/world-model/render` HTTP request + `1` latest pending pose slot (`pendingRenderRef`). Mouse drags never stack queued HTTP calls or exhaust Chrome's 6-connection pool, and the previous image stays painted cleanly until its replacement arrives.
3. **Role of the `Render 3DGS view` Button**: Renders on demand after clicking `Top-Down` / editing `X, Y, Z, Yaw, Pitch` inputs, refreshes the view after new streaming keyframes arrive without wasting GPU background polling, or forces a clean settled `640×480` frame.

---

## 3. Streaming Architecture, Cadence (`FPS`), Coalescing, and Multi-Window Sync

### 3.1 Ingestion Path & Synchronous vs. Asynchronous Boundaries
```text
Robot Camera (10 Hz profile / ~6.3–7.2 FPS observed in Gazebo UI)
   │  (latest-frame async read: no historical queue backlog)
   ▼
Scout Host (`WorldModelService._stream_loop`, 18082)
   │  (local dedup: duplicate frame_id or STATIC_FRAME skipped; 0 GPU cost when idle)
   │  sequential HTTP POST /sessions/{agent_id}/frame (blocking RPC over SSH 18575)
   ▼
GPU Worker (`UnifiedWorldEngine.ingest_frame`, 18575)
   └─► CameraTracker.track() ─► FactorGraph BA (on KF) ─► SceneModel 3DGS optimization
```
- **Origin of requests**: Frames are streamed strictly from the **Scout Server Host (`18082`) -> GPU (`18575`)**, never uploaded by the browser frontend.
- **Configured vs. Observed Rate**:
  - Target cap (`stream_hz`): `4.0 Hz` ([`start_live_gazebo_demo.py`](research/2026-12-15-evidence/acceptance/artdeco/start_live_gazebo_demo.py#L59), [`config.py`](../teach_and_find/config.py#L733)).
  - Idle stationary rate: **`0 FPS` sent to GPU** (`assess_frame_quality` in [`preprocessing.py`](../teach_and_find/world_model/preprocessing.py#L65-L87) drops `mean(|gray - prev_gray|) < 0.45` after 2 anchor frames, updating `prev_gray` only when a frame is actually sent so tiny motions accumulate without starving). Measured across 8 stationary Gazebo frames (`2.0 s`): `motion_delta = 0.0585–0.1138` (`~4×` margin below `0.45`).
  - Moving slow/turn dedup check (`task-2585` on live `18082` `room_v1`): Even at Gazebo's minimum speed slider **`5 cm/s`** (`1.5 s` `Forward`), once body displacement began (`t = 774–1711 ms`) `duplicate_skips` stayed constant (`0` false drops) and `5` frames reached GPU (`6` frames processed total with `stepMs = 315.2–500.2 ms`). During `Turn right` (`600 ms`), `duplicate_skips` also stayed flat (`0` drops while turning; `4` frames submitted).
  - Moving synchronous round-trip (`last_step_ms`): After fixing `640×480` Brown intrinsics, non-keyframe (`4`-iter 3DGS) steps ran in **`315.2–500.2 ms`** (`last_step_ms = 385.5 ms` on `room_v1`); heavy keyframe steps (`FactorGraph` BA + 12-iteration `3DGS` optimization over SSH `2224`) measured **`1.17–3.16 s`** (max observed gap between sequential model submissions: **`3164.0 ms`** during `task-2411` `Forward (1100ms)`). Live `room_v1` post-fix run recorded `submitted_frames = 333`, `duplicate_skips = 26,303`, and **`49/49` worker frames (`4` keyframes, `39,921` gaussians) with `lost_count = 0`**.

### 3.2 Input Granularity: Per-Frame Streaming (`1` Frame) vs. Temporal Horizon
- **Network / API Input Unit (`1` Frame)**: Each `POST /sessions/{agent_id}/frame` transmits **one single latest JPEG frame** (`jpeg_b64` + `timestamp`), **not** a batched video horizon/clip and **not** a stitched panorama. Waiting to accumulate an `N`-frame temporal batch before inference would add multi-second pose latency and extra VRAM pressure during live teleoperation.
- **How Multi-Frame Context Lives Inside the GPU Engine**:
  1. **Frame `0`**: Runs single-image `mast3r_inference_mono` to anchor World coordinate frame `(0, 0, 0)`.
  2. **Tracking (`CameraTracker.track`)**: Runs MASt3R pair matching between **2 images** (`1` current live frame + **`1` active keyframe**, reusing cached `last_embedding`).
  3. **Lost Recovery (`_try_reloc_frame`)**: Queries `retrieval_db` (ASMK) for the top `k = 3` candidate keyframes across all accumulated `world_kfs`.
  4. **Keyframe Promotion (`is_kf = True`)**: `FactorGraph` ([`global_opt.py`](https://github.com/InternRobotics/ARTDECO/blob/bb654395826e50ac9e4671682d901377115a24ce/VSLAM/mast3r_slam/global_opt.py#L40-L185)) links neighboring keyframes (`window_size = 1e6`) and solves `solve_GN_calib()` jointly across keyframe poses to prevent drift, while [`SceneModel.optimization_loop`](https://github.com/InternRobotics/ARTDECO/blob/bb654395826e50ac9e4671682d901377115a24ce/Reconstruct/scene/scene_models/h3dgsv3.py#L479-L489) refines the cumulative 3DGS map (`12` iterations per keyframe, `4` per common frame).

### 3.3 Dual-Window Workflow (`Drive` + `Memory -> 3D World`)
- Verified empirically with two simultaneous tabs in one Chromium context (`0` errors):
  - **Session & Control Authority**: Tabs share the `puppypi_session` cookie ([`sessions.py`](../teach_and_find/mobile/sessions.py)) while each `/api/live` WebSocket gets a distinct `owner` UUID ([`control.py`](../teach_and_find/mobile/routes/control.py#L141-L216)). `Memory` never arms or sends `drive`, leaving exclusive motion authority with the `Drive` tab.
  - **Live Sync**: `_stream_loop` runs on the host independently of active tabs; `WorldModelConsole` polls `/api/world-model`, `/scene`, and `/nav-grid` every `2.5 s` (skipping `/scene` & `/nav-grid` when `map_id:frames:gaussians` is unchanged) and updates depth continuously. Keep simultaneous tabs minimal (~2) to stay cleanly within Edge/Chrome's 6-connection HTTP/1.1 per-origin limit.

---

## 4. Root-Cause Defects Fixed & Post-Edit Verification

| Issue Observed | Root Cause Located | Fix Applied | Verification |
| :--- | :--- | :--- | :--- |
| Drive locked & browser froze after enabling stream | Stationary Gazebo noise (`motion_delta ~ 0.1`) triggered 100% keyframes locking `engine.lock`; `/scene` (`2.1 s`) & `/nav-grid` (`1.05 s`) stalled Chrome's HTTP pool; tight `0.45 s`/`0.50 s` windows over tunnel | Local `STATIC_FRAME` dedup in `service.py`; non-blocking `_cached_scene`/`_cached_nav_grid` in `gpu_worker.py`; `AbortController` + signature cache in `WorldModelConsole.tsx`; `control_window_s=2.0, frame_max_age_s=2.0` in `start_live_gazebo_demo.py` | Live Chromium E2E ([`e2e_stream_plus_drive.mjs`](research/2026-12-15-evidence/acceptance/artdeco/e2e_stream_plus_drive.mjs)) passes with simultaneous `Arm` + `Forward` (`maxBodySpeedCmS: 23.8`), `duplicate_skips` growing stationary, `0` post-pair errors |
| Clicking `Target` on 2D map jumped left/right (`±171–172 px`) | `WorldSceneCanvas.tsx` included `placedPose` inside `minX..maxZ` bounds calculation; `handlePointerUp` used `dpr` instead of `canvas.width / rect.width` | Excluded `placedPose` from scene `expandBounds()`; scaled clicks by canvas buffer ratio; added `ResizeObserver`; added middle-drag pan + `onContextMenu` guard across `Top-Down`, `3D Orbit`, and `3DGS View` | Playwright + live `18082` verified `0.0–0.1 px` click accuracy across edges/center and middle-drag pan across 2D/3D |
| Map stopped updating silently (`Lost: 142` hidden, `409 Conflict` `Stream: error`) | Unrecovered `lost` left poisoned `CameraTracker.idx_f2k` & stale `last_embedding` / `last_kf_idx` on reloc; UI hid `lost_count` & wiped `last_alignment` on tab switch; starting stream on `UNALIGNED` map entered `error` | Added `reset_idx_f2k()`, `last_kf_idx` & `last_embedding` sync, `consecutive_lost`/`last_lost`, `SESSION_UNALIGNED` pre-check in `service.py`, UI `Lost` badge/banner + persistent `last_alignment` | Playwright loss/rejection test passes; live `LOST -> ACTIVE` auto-recovery observed when turning PuppyPi out of a featureless blue surface toward textured furniture (`frames: 8 -> 19`, `gaussians: 39,719 -> 49,791`) |
| `55.56%` solid black L-border & unrectified barrel distortion on every frame | Gazebo `/api/frame.jpg` & `/api/state` provenance output `640×480` with `pi_backup_brown_v1` (`fx=506.45, fy=507.49, cx=285.80, cy=222.56, D=[-0.4663, 0.1826, 0.0032, 0.0009]`), while `new_map()` used stale `960×720` (`FrameSample` lacked `.width/.height`), clipping `cv2.remap` out-of-bounds pixels | Updated [`service.py` `new_map`](../teach_and_find/world_model/service.py#L177-L237) to read live `camera.provenance.intrinsics` + decoded JPEG shape; added `_apply_rectifier` size guard in `gpu_worker.py` | [`test_world_model.py`](../tests/operator/test_world_model.py#L421) provenance test passes (`10/10`); live `worker.intrinsics` = `640×480 @ 506.97` isotropic with full-frame depth `0.30–5.33 m` and zero L-border |

### Post-Final-Edit Checks
- `.venv/bin/pytest -v tests/operator/test_world_model.py`: **10 passed** (`4.85 s`)
- `npm --prefix web run build`: exit `0` (`584 ms`, bundle `index-DHRSzfmT.js`)
- `(cd web && npx playwright test tests/world-model.spec.ts tests/native-console.spec.ts)`: **9 passed** (`14.4 s`)
- Live Chromium check against `http://127.0.0.1:18082` + Blackwell GPU (`18575`): confirmed `Top-Down` / `3D Orbit` middle-mouse pan (`0–0.1 px` accuracy), interactive `3DGS View` drag/WASD/`Snap to robot`, and `Fullscreen` (`1440×900`, `Coverage 100%`, `↑ W` translation).
