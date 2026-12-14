# Unified World Coordinate System & Human-in-the-Loop 3DGS Mapping Design

Status: **Proposed Design (Pre-implementation)**\
Related selection: [`docs/81-3dgs-world-model-selection.md`](81-3dgs-world-model-selection.md)\
Upstream base: `InternRobotics/ARTDECO` (`.upstream/ARTDECO`, verified on Blackwell RTX PRO 6000 in `runs/2026-12-11-artdeco-trial/`)

---

## 1. Problem Statement & Requirements

The user needs a unified 3DGS world-mapping architecture on top of `ARTDECO` that supports four connected workflows under **one shared World Coordinate Frame `W`**:

1. **Incremental / Resumable Single-Agent Scanning**:
   - Stream frames → pause to inspect the partial 3DGS map in the UI → continue streaming without losing localization.
   - Recover cleanly from interrupts, process restarts, or robot relocation by reloading an existing map (`gs.ply`, `metadata.json`, keyframe database) and resuming on top of it.
2. **Human-in-the-Loop UI Placement & Alignment**:
   - Display the current 3DGS world (and 2D top-down projection / camera frustums) in the UI.
   - Allow the operator to place/orient a robot marker `(x, y, z, yaw)` on the partial 3D map to match the physical robot's pose in the real room, then refine and lock alignment before resuming 3DGS generation.
3. **Multi-Agent Exploration (`2+` PuppyPi robots)**:
   - Multiple PuppyPi robots explore the same room concurrently, each streaming into the GPU server with its own `agent_id` and local VSLAM session.
   - All agents map into the same unified World frame `W`, either via UI placement or via automatic visual overlap (`ASMK` + `MASt3R`).
4. **No Map Corruption on Existing Geometry**:
   - New frames from a resumed session or second agent must extend and refine the existing `SceneModel` (`h3dgsv3`) without overwriting or drifting already-converged regions.

---

## 2. What Upstream `ARTDECO` Already Has vs. Missing Gaps

| Capability | Upstream `ARTDECO` Status | Gap to Build |
| :--- | :--- | :--- |
| Live VSLAM (`MASt3R-SLAM` + `Pi3`) | Exists (`VSLAM/Frontend.py`, `VSLAM/Backend.py`) | Assumes single contiguous `frame_id` stream; `DatasetSelfCaptured` exits when folder ends (`Mode.TERMINATED`). |
| Relocalization / Loop Closure | Exists (`ASMK` retrieval + `FactorGraph` in `Backend.py`) | Only matches against in-memory `SharedKeyframes`; does not persist/reload retrieval index + keyframe embeddings to disk. |
| 3DGS Reconstruction (`h3dgsv3`) | Exists (`Reconstruct/scene/scene_models/h3dgsv3.py`) | `save()` exports `gs.ply`, `metadata.json`, `colmap/`, `slam/`; no `load()` method to resume `SceneModel` + optimizer state + keyframes from disk. |
| Web 3D Viewer | Exists (`Reconstruct/webviewer/webviewer.py`) | Single-client WebSocket render stream; no interactive robot placement gizmo, no multi-agent frustums, no alignment API. |
| Unified World Frame `W` | Missing | Frame `0` defines `T_WC = Identity`. No `session_id`, `agent_id`, or `T_{W <- S_k} ∈ Sim(3)` session registry. |

---

## 3. Core Architecture: Unified World Frame `W` + Session Transforms

### 3.1 Coordinate Hierarchy

Every robot run, resume, or second agent creates a **Session** $S_k$ (identified by `(agent_id, session_id)`):

- **Local Session Frame ($S_k$)**:
  - `Frontend` (`CameraTracker`) tracks frames in $S_k$ starting at $T_{S_k C_0} = I$.
  - Fast, isolated, no cross-agent race conditions during initial tracking.
- **Unified World Frame ($W$)**:
  - The persistent room coordinate system stored with the map (`map_id`).
  - Each session $S_k$ has an explicit transform $T_{W \leftarrow S_k} \in \text{Sim}(3)$ (rotation, translation, and scale $s$ — critical because monocular SLAM has scale ambiguity across sessions/agents).
  - Any camera pose in World frame is:
    $$T_{W C_t} = T_{W \leftarrow S_k} \cdot T_{S_k C_t}$$
- **World Map State (`WorldMapStore`)**:
  - `gs.ply` + `h3dgsv3` Gaussian parameters (in `W`)
  - `keyframes_db`: persisted keyframe poses $T_{W C_i}$, camera intrinsics, 3D pointmaps, and `MASt3R` / `ASMK` retrieval descriptors
  - `sessions.json`: active & historical sessions with `agent_id`, `status` (`UNALIGNED | ALIGNED | ACTIVE | PAUSED`), and $T_{W \leftarrow S_k}$

### 3.2 Two-Stage Coarse-to-Fine Alignment (`Coarse UI -> Fine Visual/3DGS`)

When an operator places a robot on the 3D UI (or when a robot resumes after an interrupt), **never trust the manual click alone** (manual placement typically has $\pm 10\text{--}30\text{ cm}$ translation error and $\pm 5\text{--}15^\circ$ yaw error, which would cause ghosting in 3DGS). Use a **2-stage pipeline**:

1. **Stage A — Coarse Prior from UI or Auto-Retrieval ($T_{\text{coarse}}$)**:
   - **Manual UI mode**: User drags/rotates the robot gizmo `(x, y, z, yaw)` on the 3DGS viewer (or top-down 2D slice) where the physical PuppyPi is standing, using known camera mount height $z_{\text{cam}}$. This produces $T_{W C_0}^{\text{coarse}} \in \text{SE}(3)$.
   - **Auto-relocalization mode** (optional shortcut when the robot is clearly in a previously scanned area): Run `ASMK` retrieval on the live frame against `keyframes_db` to propose top-$K$ candidate keyframes.

2. **Stage B — Fine Alignment + Scale Locking ($T_{\text{fine}} \in \text{Sim}(3)$)**:
   - **Step B1 (Synthetic Anchor / Keyframe Retrieval)**:
     - Find the nearest stored keyframes in `keyframes_db` within radius/angle of $T_{W C_0}^{\text{coarse}}$ **OR** render a synthetic RGB+Depth view directly from the existing `SceneModel` (`gsplat` / `h3dgsv3`) at $T_{W C_0}^{\text{coarse}}$!
     - *Why rendering from 3DGS is powerful*: Even if no original keyframe was taken at the exact angle the user placed the robot, rendering the existing 3DGS gives a clean reference image + metric depth at $T_{W C_0}^{\text{coarse}}$!
   - **Step B2 (`MASt3R` + PnP / Sim(3) Alignment)**:
     - Run `mast3r_match_asymmetric` between the live PuppyPi frame $I_{\text{live}}$ and the nearest keyframe / rendered 3DGS reference $I_{\text{ref}}$.
     - Solve `Sim(3)` (including scale $s$ relative to the existing map $W$) via RANSAC PnP / Umeyama + Huber nonlinear refinement (`CameraTracker` optimizer).
   - **Step B3 (Verification Gate — Fail Closed)**:
     - Require minimum inlier count / photometric consistency (e.g., rendered 3DGS vs live frame alignment residual below threshold) before transitioning session $S_k$ to `ALIGNED`.
     - If alignment fails (e.g., user placed the robot in the wrong room or facing a featureless wall), **reject the merge** and prompt the user on UI to adjust the pose or move the robot slightly — never pollute `W` with a misaligned session.

---

## 4. Incremental Mapping Without Corrupting Existing 3DGS

Once $S_k$ is `ALIGNED` ($T_{W \leftarrow S_k}$ locked):

1. **Keyframes & Point Fusion**:
   - New frames from $S_k$ are transformed into $W$ and appended to `SceneModel`.
   - New Gaussians are spawned only in under-reconstructed / newly observed regions (using `ARTDECO`'s existing `visible_threshold` / covariance filter / opacity masking).
2. **Protecting Converged Map Regions**:
   - Old keyframes from earlier sessions remain in the replay buffer with low sampling probability (e.g., 20% replay of overlapping old keyframes, 80% new keyframes) so optimization does not "forget" or distort old walls while stitching seams smoothly.
   - When `Backend` detects intra-session or cross-session loop closure, `FactorGraph` optimizes keyframe poses and applies `scene_model.rigid_transform_gs` per keyframe cluster.
3. **Resumable Persistence (`MapCheckpoint`)**:
   - On Pause / Save / Interrupt, save:
     - `point_clouds/gs.ply` (3DGS state)
     - `metadata.json` + `colmap/`
     - `vslam_state.pt` (keyframe poses in $W$, `ASMK` BoW vectors, `MASt3R` encoded features `feat, pos` for fast relocalization without re-encoding old images).

---

## 5. Multi-Agent Extension (`2+` PuppyPis in One Room)

Under the same `Session` + `Unified World Frame W` model, multi-agent requires **no separate algorithm**:

- **Agent A (`puppypi_1`)**: Starts `Session S_1` → defines $W$ ($T_{W \leftarrow S_1} = I$) or aligns to an existing loaded map.
- **Agent B (`puppypi_2`)**: Starts `Session S_2` in `UNALIGNED` state.
  - **Option 1 (UI placement)**: Operator places `puppypi_2` on the 3D UI near its real starting spot → Stage B aligns $T_{W \leftarrow S_2}$ against `SceneModel` → both robots immediately stream into the same `W`.
  - **Option 2 (Auto-merge on visual overlap)**: `puppypi_2` maps locally in $S_2$ until `ASMK` retrieval matches a keyframe from `puppypi_1` → Stage B solves $T_{W \leftarrow S_2} \in \text{Sim}(3)$ → `puppypi_2`'s buffered keyframes and Gaussians are transformed into $W$ and merged into `SceneModel`.
- **Single-Writer `SceneModel` Queue**:
  - Each agent runs its own `Frontend` tracker (`~2–3 GB VRAM` each if sharing `MASt3R` weights on GPU), pushing aligned keyframe packets `(agent_id, session_id, T_WC_world, image, pointmap)` into **one** thread-safe `GS Mapper` queue on GPU.

---

## 6. UI & Control Flow

```
[Existing Map (optional)] ──load──▶ [WorldMapStore (Frame W)] ──render──▶ [3D WebViewer UI]
                                                                                │
[PuppyPi_1 Stream] ──▶ [Frontend S_1] ──┐                                       │ (User places/drags
                                        ├──▶ [Alignment Gate: Coarse UI/ASMK    │  robot gizmo x,y,yaw
[PuppyPi_2 Stream] ──▶ [Frontend S_2] ──┘     + Fine MASt3R/3DGS Sim(3)] ◀──────┘  & clicks "Align")
                                                    │
                                            (Verified ALIGNED)
                                                    ▼
                                      [Unified GS Mapper (h3dgsv3 in W)]
                                                    │
                                       ┌────────────┴────────────┐
                                       ▼                         ▼
                             [Live 3DGS Stream]        [MapCheckpoint (Save/Resume)]
```

---

## 7. Implementation Phases & Acceptance Criteria

1. **Phase 1 — Live Stream Receiver + Pause/Resume in Memory**:
   - Replace static `DatasetSelfCaptured` EOF termination with a live frame queue (HTTP/WebSocket or ROS bridge) supporting `PAUSE` / `RESUME` without losing `Frontend`/`Backend`/`SceneModel` state.
   - *Acceptance*: Stream 60 frames → pause & orbit in `WebViewer` for 30s → resume 60 more frames with zero pose jump (`lost_percentage == 0.0`).
2. **Phase 2 — Map Persistence (`save/load vslam_state.pt` + `h3dgsv3.load()`)**:
   - Save and reload `SceneModel` + `ASMK` retrieval index + keyframe `feat/pos` across process restarts.
   - *Acceptance*: Stop container after 60 frames, restart container, load checkpoint, resume mapping seamlessly.
3. **Phase 3 — Human-in-the-Loop UI Placement + 3DGS-Guided `MASt3R` Alignment**:
   - Add interactive robot gizmo `(x, y, z, yaw)` to WebViewer + `/api/align_session` endpoint (render 3DGS at `T_coarse` → `MASt3R` match + `Sim(3)` solve → verification gate).
   - *Acceptance*: Perturb initial pose by `±20 cm` and `±15°` on UI, verify Stage B converges to `< 3 cm / < 2°` error and passes gate before resuming.
4. **Phase 4 — Multi-Agent (`2` PuppyPi Streams)**:
   - Support concurrent `agent_id` sessions sharing `MASt3R` backbone on GPU and writing to a single `SceneModel` queue in `W`.
   - *Acceptance*: Two simultaneous Gazebo/PuppyPi trajectories merge into one coherent `gs.ply` with PSNR/SSIM comparable to single-agent scan.
