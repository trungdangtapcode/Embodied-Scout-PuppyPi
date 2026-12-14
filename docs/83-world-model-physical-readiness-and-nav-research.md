# Physical Camera Readiness, 3DGS Occupancy Grid, and GPU Optimization Research

Status: **Verified on GPU `2224` (`RTX PRO 6000 Blackwell`) & Live Loopback Scout + Browser E2E (Physical Port `2223` Offline)**\
Related design: [`docs/82-unified-world-3dgs-design.md`](82-unified-world-3dgs-design.md)

---

## 1. Empirical Comparison: Physical PuppyPi Camera vs. Gazebo

Measured directly on saved samples in `runs/2026-12-11-artdeco-trial/`:

| Sequence | Frames | Intrinsics (`fx, fy, cx, cy`) | Laplacian Variance (Min / Med / Max) | Mean Luma | Pixel Diff (Med) | Observed Physical Challenges |
| :--- | :---: | :--- | :---: | :---: | :---: | :--- |
| `puppypi_sample` (stationary physical Pi) | 20 (`640×480`) | `388.29, 445.42, 267.96, 219.23` | `101.4 / 102.3 / 103.2` | `125.8` | `2.16` | **Anisotropic `fx != fy` (14.7% difference)**, glossy floor reflections, low-texture desk panels, near-lens floor cables (`z < 0.2 m`), soft JPEG compression |
| `gazebo_scan` (moving simulator scan) | 60 (`912×684`) | `506.45, 506.45, 456.50, 342.50` | `158.8 / 173.7 / 187.7` | `176.3` | `10.01` | Ideal pinhole (`fx == fy`), diffuse floor texture, zero gait blur |

### Critical Defect Found & Repaired: `h3dgsv3` Anisotropic Intrinsics Bug

Inspection of `.upstream/ARTDECO/Reconstruct/scene/scene_models/h3dgsv3.py` (lines 193–194, 648–654, 846–850) revealed that `SceneModel` stores a single scalar focal length `self.f = K[0, 0].item()` and computes both `FoVx` and `FoVy` from `self.f`, discarding `K[1, 1]`:
- On Gazebo (`fx == fy == 506.45`), projection is exact.
- On physical PuppyPi (`fx = 388.29, fy = 445.42`), VSLAM (`CameraTracker` + `K_slam`) backprojects using `fx != fy`, whereas `SceneModel` (`h3dgsv3`) rasterizes assuming `fx == fy == 388.29` — introducing a **14.7% vertical focal mismatch** between VSLAM geometry and 3DGS rendering!

**Solution implemented (without modifying `.upstream/ARTDECO`)**:\
`IsotropicRectifier` in `teach_and_find/world_model/preprocessing.py` precomputes an OpenCV `initUndistortRectifyMap` warping incoming images to an exact square-pixel centered pinhole (`f_iso = 0.5 * (fx + fy)`, `cx = W / 2`, `cy = H / 2`), and passes `calibration_out = [f_iso, f_iso, W/2, H/2]` to both VSLAM and `h3dgsv3`.

### Gait-Blur & Lighting Gate

Gait-blur & lighting gating in `assess_frame_quality()` (`teach_and_find/world_model/preprocessing.py`) rejects frames with `sharpness < 20.0` (`MOTION_BLUR`) or `luma < 12.0` (`TOO_DARK`) while preserving frame `0` initialization. Crucially, `gpu_worker.py` evaluates `assess_frame_quality()` **before** `IsotropicRectifier.apply()` because `cv2.remap` creates sharp black boundary steps that falsely inflated blurred-frame Laplacian variance (`68.80` post-remap vs. `1.545` pre-remap on a blurred physical sample, versus `102.13` crisp).

---

## 2. 3DGS → 2D Occupancy Grid & Multi-Agent Frontier Planning

Measured directly on `runs/2026-12-11-artdeco-trial/gazebo_scan_run/point_clouds/gs.ply` (`138,070` Gaussians, `82,329` with `opacity > 0.25`):
- **Floor estimation (`y_floor`)**: `0.126 m` below camera center (`42,540` floor Gaussians, matching physical/Gazebo camera mount height ~`0.12 m`).
- **Obstacle slice (`[y_floor - 0.55 m, y_floor - 0.03 m]`)**: `16,605` Gaussians isolating `blue_cube`, `orange_cube`, `coffee_table`, `corner_sofa`, and `bookshelf`. Output visual slice saved at `runs/2026-12-11-artdeco-trial/occupancy_slice.png`.
- **Monocular scale measurement**: `dist_3dgs(blue_cube, orange_cube) = 1.349` vs. `dist_gazebo_metric = 0.971 m` (`true metric scale = 0.719`). Using known standing camera height `known_cam_height_m`, `build_occupancy_grid()` reports `metric_scale_est` automatically!
- **Multi-Agent Frontier Allocation (`teach_and_find/world_model/nav_grid.py`)**: `allocate_agent_frontiers()` extracts unexplored free/unknown frontier clusters outside inflated obstacle C-space (`robot_radius = 0.14 m`) and greedily assigns separated frontier targets (`>= 0.70 m` apart) across active `agent_id`s. Exposed via `GET /maps/nav_grid` and overlaid on `WorldSceneCanvas.tsx`.

---

## 3. GPU Speed & Restart Latency Analysis

Observed while testing on GPU server (`2224`, RTX PRO 6000 Blackwell):
1. **End-to-end throughput and startup overhead**:
   - Gazebo `912×684` streaming/mapping measured **`9.002 FPS`** (Phase 1: 30 frames, `98,510` Gaussians); physical `640×480` smoke stream measured **`26.437 FPS`** (`8` accepted frames, `36,355` Gaussians).
   - Container cold restarts (`MASt3R` `2.6 GB` + `Pi3` `3.6 GB` + `ASMK codebook` `257 MB` cold load ≈ 15–20s per restart) remain the dominant latency cost across full-restart test cycles rather than frame stepping.
2. **CUDA Kernel Optimization (`curope` `sm_120`) Verified**:
   - Built `VSLAM/thirdparty/mast3r/dust3r/croco/models/curope` for `sm_120` in `runs/2026-12-11-artdeco-trial/Dockerfile` (`artdeco:blackwell`), and prepended `ARTDECO/VSLAM/thirdparty/mast3r/dust3r/croco` to `sys.path` in `gpu_worker.py` so `croco.models.pos_embed.RoPE2D` binds directly to `models.curope.curope2d.cuRoPE2D` (`verified True` inside `artdeco-world-worker`).
   - Disclosure: upstream `VSLAM/thirdparty/Pi3/pi3/models/layers/pos_embed.py:107` hardcodes `raise ImportError` and continues printing its one-time startup fallback warning when `Pi3` loads; left untouched inside `.upstream/ARTDECO`.
3. **Additional Integration Defects Repaired During Live Verification**:
   - Wrapped `SceneModel.optimization_loop` in `with torch.enable_grad():`, passed explicit CUDA `bg=torch.zeros(3, device=self.device)` to `SceneModel.render`, restored `SparseGaussianAdam` 2D `(N, 3)` per-Gaussian `lr`/moments across checkpoint loads, and added CPU `WorldKeyframes` + `_query_retrieval_candidates` for `RetrievalDatabase.accurate_loop_closure`.
   - Fixed a live-only frontend routing defect in `web/src/features/world_model/WorldModelConsole.tsx` where passing `"/api/world-model..."` into `api()`/`post()` produced double `/api/api/world-model...` `404` responses (masked previously by wildcard `**/api/` Playwright mocks); updated to `"/world-model..."` and tightened `web/tests/world-model.spec.ts` to match exact `url.pathname`.

---

## 4. Verification Status

- **Passed on Local Host (after final edit)**:
  - `.venv/bin/pytest -v tests/operator/test_world_model.py`: `7 passed` (geometry, Sim3 RANSAC, disabled state, route streaming/pause/align/save/load, `IsotropicRectifier` on `640×480` anisotropic intrinsics, blur gating, `NavGrid` + multi-agent frontier allocation).
  - `npm --prefix web run build` (`tsc --noEmit && vite build`): `0` errors.
  - `cd web && npx playwright test tests/world-model.spec.ts tests/native-console.spec.ts` (mocked API routes, strict `url.pathname` matchers): `7 passed` (1440px desktop & 844px/667px compact mobile).
- **Verified on Real GPU `2224` (`runs/2026-12-11-artdeco-trial/verify_4phases_gpu.py` → `verify_4phases/report.json`)**:
  - **Phase 1** (Live stream → Pause → Render 3DGS → Resume): PASSED (`30` frames, `3` world keyframes, `98,510` Gaussians, `9.002 FPS`, `paused_render_coverage: 1.0`).
  - **Phase 2** (Save checkpoint → Full container restart → Load): PASSED (`98,510` → `98,510` Gaussians, `3` world keyframes restored, `post_load_render_coverage: 1.0`).
  - **Phase 3** (Fail-closed UI placement reject + Coarse UI → Fine `3DGS + MASt3R Sim(3)` alignment + continue streaming): PASSED (`NO_3DGS_COVERAGE_AT_POSE` rejected; coarse UI pose `±12 cm / −10 cm / +8° yaw` converged with `1,626` inliers, scale `0.810`, resumed to `40` frames and `134,906` Gaussians).
  - **Phase 4** (Multi-agent `puppypi_2` `auto_merge` overlap detection & merge into `W`): PASSED (`puppypi_2` auto-merged at Gazebo frame index `55` into `W`, total `49` frames, `7` world keyframes, `178,031` Gaussians, `final_render_coverage: 1.0`, saved `phase4_multiagent_final` with clean render `verify_4phases/phase4_multiagent_render.jpg`).
  - **Phase 4B** (`GET /maps/nav_grid?resolution=0.05&known_cam_height_m=0.12`): PASSED (`161×149` grid, `y_floor=0.1237`, `metric_scale_est=0.788`, `45,422` floor Gaussians, `21,191` obstacle Gaussians, `2` frontiers assigned separately to `puppypi_2` and `puppypi_resume`).
  - **Phase 5** (Physical PuppyPi `640×480` anisotropic calibration + blur rejection): PASSED (rectified `[388.2946, 445.4236, 267.9645, 219.2269]` → `[416.8591, 416.8591, 320.0, 240.0]`, rejected blurred frame with `MOTION_BLUR` at pre-remap `sharpness=1.545`, reconstructed `8` crisp physical frames to `36,355` Gaussians at `26.437 FPS`).
- **Verified Live Loopback Scout + GPU `18575` + Headless Chromium E2E (`verify_live_ui_e2e.py` → `verify_4phases/live_ui_e2e_report.json`)**:
  - Real `create_app()` Scout on loopback with `PUPPYPI_WORLD_MODEL_ENABLED=1` and zero `/api/world-model/*` mocks, rendering `verify_world` (`178,031` Gaussians, `912×684` live GPU 3DGS preview), honest `REJECTED · INSUFFICIENT_MATCHES` on mismatched mock camera click, positive Gazebo-frame UI alignment (`accepted: true`, `inlier_count: 2000`, `scale: 1.003`), `0 px` mobile horizontal overflow, and zero post-login browser console/page errors (`verify_4phases/ui_live_desktop_1440x900.png`, `verify_4phases/ui_live_mobile_844x390.png`).
- **Remaining Unverified Gates (Physical Hardware Offline)**:
  - Live port `2223` physical PuppyPi trotting-gait streaming, live host camera → Scout stream, and physical room scale/frontier navigation remain unverified until physical hardware (`2223`) is online.
