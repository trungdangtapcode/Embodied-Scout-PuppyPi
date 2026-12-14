# 3D Gaussian Splatting and World-Model Selection for PuppyPi Room Scanning

Date: 2026-12-11.\
Status: Research & architecture analysis only (no 3DGS/world-model pipeline is installed or executed in this repository yet; prior proposals remain in [Room Patrol](16-room-patrol-world-model-proposal.md) and [Active Room Inspection](17-deep-research-active-room-inspection.md)).

---

## 1. Grounded Hardware & Data Reality (Measured on the Current PuppyPi Stack)

Before selecting a 3D Gaussian Splatting (3DGS) or world-model architecture, here is what **actually exists and was measured** on the live PuppyPi (`raspberrypi`, ROS 1 Noetic container `puppypi`) and offboard GPU (`cnpm-01-814snm4`, NVIDIA RTX PRO 6000 Blackwell, 97,887 MiB VRAM):

### 1.1 What Scout Currently Exports (Yes: Only RGB Video Stream + Logs)
- **Scout external relay (`scripts/puppypi_ros1_relay.py`)**: Currently streams **only monocular RGB JPEG frames** from `/usb_cam/image_raw` plus operational logs (`console.log`, `/tmp/puppypi-relay-live.log`, control traces, frame provenance).
- **Available inside the Pi ROS 1 container (not yet forwarded by the relay)**:
  - `/usb_cam/camera_info` (calibration exists! See below)
  - `/ros_robot_controller/imu_raw` (raw uncalibrated IMU)
  - `/joint_states`
  - `/ros_robot_controller/battery`
- **Absent sensors**: No RGB-D depth camera, no 3D/2D LiDAR in the active setup, no wheel odometry.

### 1.2 Measured Camera & Stream Characteristics
Measured directly on 2026-12-11 against the running PuppyPi relay (`127.0.0.1:18765`) and saved sample `runs/2026-12-11-lightnav-tracking-probe/pi_frame.jpg`:
- **Resolution & compression**: `640 × 480` RGB, ~`45,274` bytes/frame at relay `jpeg_quality = 70`.
- **Camera calibration (`/usb_cam/camera_info`)**:
  - `distortion_model = "plumb_bob"`, `do_rectify = False`
  - `K = [506.45, 0, 285.80; 0, 507.49, 222.56; 0, 0, 1]`
  - `D = [-0.4663, 0.1826, 0.0032, 0.0009, 0.0]` — **strong barrel lens distortion (`k1 = -0.466`)** on the raw unrectified stream.
- **Sharpness when stationary**: Laplacian variance on `pi_frame.jpg` is `196.15` (moderately soft due to fixed-focus VGA webcam + JPEG compression; motion blur increases substantially during *autogait* walking).
- **Throughput bottleneck**:
  - On the Pi loopback relay (`18765`), 15 sequential reads completed in `1.77 s` with `15/15` unique frames (**8.49 FPS** under a `0.1 s` test sleep; frame age `32–66 ms`).
  - Inside Scout (`teach_and_find/config.py`), `frame_poll_s = 0.20` caps polling at **5 FPS**, re-encodes JPEG (`jpeg_quality = 80`), and forwards through two SSH hops to the browser, resulting in **~2.7–5 FPS** and `280–550 ms` display lag in the UI.
- **Viewpoint constraint**: Camera sits ~15 cm above the floor, causing severe foreshortening on tiled floors, reflections, and frequent occlusion by chair legs.

**Implication for 3D reconstruction**: Never feed the browser-throttled stream into a 3DGS mapper. Any 3DGS / SLAM pipeline must pull **high-rate frames (`10–20 FPS`) directly from `/usb_cam/image_raw` (or a dedicated binary stream on Pi)** and apply `cv2.undistort()` using `K, D` (or feed an uncalibrated foundation SLAM model).

---

## 2. Candidate Landscape (2024–2026) Evaluated Against This Case

### Category A: Online / On-the-Fly Monocular RGB 3DGS SLAM (Best Fit for Live Scanning)

| Method / Repo | Input & Calibration | Output | Loop Closure | Why Choose or Reject for PuppyPi |
| :--- | :--- | :--- | :--- | :--- |
| **[InternRobotics/ARTDECO](https://github.com/InternRobotics/ARTDECO)** *(ICLR 2026)* | Monocular RGB, uncalibrated | Hierarchical 3DGS (LoD) | Yes ($\pi^3$ factor graph) | **Top choice for direct live 3DGS.** Combines MASt3R frontend + $\pi^3$ loop closure + multi-resolution Gaussian decoder on-the-fly. Needs a custom ROS/TCP frame feeder and keyframe blur filter. |
| **[rmurai0610/MASt3R-SLAM](https://github.com/rmurai0610/MASt3R-SLAM)** | Monocular RGB (uncalibrated or `K`; live/ROS2 ready) | Dense pointmap + poses (~9–15 FPS) | Yes (large-scale) | **Top choice for tracking stability under gait shake.** Best live monocular frontend (~15 FPS). Output is pointmap/mesh, not 3DGS natively; can supply poses/keyframes to `gsplat` or `LangSplatV2`. |
| **[MIT-SPARK/VGGT-SLAM](https://github.com/MIT-SPARK/VGGT-SLAM)** & **VGGT-GS SLAM** *(2026)* | Monocular RGB, uncalibrated | Submap pointmaps / 3DGS (`VGGT-GS`) | Yes ($\text{SL}(4)$ / Gaussian-native alignment) | Strong alternative to MASt3R pipelines without pre-calibration. Watch memory scaling across many submaps; VGGT-GS SLAM aligns submaps in 3DGS space directly. |
| **[google-research/Splat-SLAM](https://github.com/google-research/Splat-SLAM)** / `eriksandstroem/Splat-SLAM` | Monocular RGB + `K` (`fx, fy, cx, cy`) | Globally optimized deformable 3DGS | Yes (pose graph) | Viable **because PuppyPi actually has `K, D` in `/usb_cam/camera_info`**, provided frames are undistorted first. More sensitive to strong motion blur from legged walking than MASt3R-based trackers. |
| **[GradientSpaces/WildGS-SLAM](https://github.com/GradientSpaces/WildGS-SLAM)** *(CVPR 2025)* | Monocular RGB + `calib.txt` | 3DGS without dynamic distractors | Pose tracking + DINOv2 uncertainty | **Choose if people walk around during room scans.** Masks moving humans/objects via DINOv2 uncertainty, preventing ghosting in the 3DGS map. Heavier per-frame cost. |

### Category B: Feed-Forward Streaming & Long-Term Spatial Memory (No Iterative Per-Scene Optimization)

| Method / Repo | Mechanism | Why Choose or Reject for PuppyPi |
| :--- | :--- | :--- |
| **[DSL-Lab/StreamSplat](https://github.com/DSL-Lab/StreamSplat)** *(ICLR 2026)* | Feed-forward transformer turning uncalibrated video into dynamic 3DGS (~1200× faster than optimization) | Very fast and handles moving objects, **but lacks SLAM pose-graph loop closure**, so multi-loop room patrol accumulates geometric drift. |
| **[Inception3D/TTT3R](https://github.com/Inception3D/TTT3R)** *(ICLR)*, **[CUT3R](https://github.com/CUT3R/CUT3R)** *(CVPR)*, **[wzzheng/StreamVGGT](https://github.com/wzzheng/StreamVGGT)** *(ICLR)*, **[LiZizun/WinT3R](https://github.com/LiZizun/WinT3R)** | Stateful recurrent / causal-attention / Test-Time Training 3D transformers | **Best long-context anti-forgetting geometry memory** for streaming video. However, native output is pointmaps & camera poses rather than photorealistic 3DGS splats; best used as a geometry backbone if 3DGS rendering is not strictly required. |

### Category C: Long-Term / Large-Scale Offline & Chunked Memory

| Method / Repo | Mechanism | Why Choose or Reject for PuppyPi |
| :--- | :--- | :--- |
| **[NVlabs/LongSplat](https://github.com/NVlabs/LongSplat)** *(ICCV)* | Unposed monocular video → MASt3R priors + Octree Anchors + joint pose/3DGS optimization | High visual quality on casual long videos, **but offline (~1–2 hours for 300–400 frames)**. Only useful if PuppyPi records a tour first and reconstructs overnight. |
| **[leggedrobotics/DiskChunGS](https://github.com/leggedrobotics/DiskChunGS)** *(RA-L 2026)* | Out-of-core disk-swapped 3DGS chunks | Designed for large multi-room / corridor legged-robot maps; unnecessary for single-room scans on a 98 GB VRAM GPU, essential if scaling to whole buildings or Jetson. |
| **[GradientSpaces/LoopSplat](https://github.com/GradientSpaces/LoopSplat)** *(3DV 2025)* | Gaussian splat submap registration via PGO | Valuable pattern for merging multi-session room patrols (e.g., scanning on Monday and updating on Tuesday). |

### Category D: Semantic 3DGS World Model, Relocalization & Autonomous Scanning

| Method / Repo | Capability | Sensor & Fit for PuppyPi |
| :--- | :--- | :--- |
| **[rpng/online_lang_splatting](https://github.com/rpng/online_lang_splatting)** *(ICCV 2025)* | Online 3DGS + CLIP language embeddings | **Fits the goal of querying objects in a scanned room** ("Where is the red ball / toolbox?"). |
| **[LangSplatV2](https://langsplat-v2.github.io)** *(NeurIPS 2025)* & **OpenGaussian** *(NeurIPS 2024)* | Sparse-dictionary language splatting (384–450+ FPS query) / 3D instance-level open-vocab segmentation | Best for fast post-scan natural language grounding once the room 3DGS is built. |
| **[chengine/splatnav](https://github.com/chengine/splatnav)** (`Splat-Loc` + `Splat-Plan`) | **Monocular RGB relocalization (~25 Hz)** against a 3DGS map + safe B-spline corridor planning (2–5 Hz) + semantic goals | **Highest practical value for closing the loop after scanning.** PuppyPi can localize from a single low RGB image inside its scanned 3DGS world model and plan collision-free paths. |
| **[ActiveSplat](https://github.com/Li-Yuetao/ActiveSplat)** / **[ActiveGS](https://github.com/dmar-bonn/active-gs)** | Autonomous Next-Best-View exploration for complete 3DGS coverage | **Rejected as drop-in:** both require **RGB-D** depth sensors. Monocular alternatives (e.g., [NextBestSense](https://github.com/armlabstanford/NextBestSense) with FisherRF + monocular depth priors) remain experimental on legged robots. |
| **GWM (Gaussian World Model)** *(ICCV 2025)* | Action-conditioned DiT predicting future 3DGS states | **Rejected for now:** targeted at tabletop manipulation / neural RL simulation rather than room-scale mobile mapping. |

---

### 2.5 Realtime Incremental Streaming vs. Pause-Inspect-Resume Behavior

A key operational question for room scanning is whether the operator must wait for an entire video to finish or can **stream continuously, inspect the partial 3D map mid-run, and resume streaming onto the same map**:

- **Incremental Online SLAM (`InternRobotics/ARTDECO`, `rmurai0610/MASt3R-SLAM`, `VGGT-SLAM`, `Splat-SLAM`)**: **Supports live streaming and pause-inspect-resume natively.** Incoming frames immediately extend the active trajectory and Gaussian/pointmap scene. You can inspect the partial 3D reconstruction while the robot pauses, then resume walking and the mapper appends new room regions into the same coordinate frame (with loop closure reconciling drift when revisiting seen corners).
  - *Operational rule when paused*: Gate duplicate frames while the robot is stationary (only admit frames on displacement/keyframe triggers) so GPU optimization does not overfit a single static viewpoint or bloat memory.
- **Stateful Streaming Transformers (`DSL-Lab/StreamSplat`, `Inception3D/TTT3R`, `wzzheng/StreamVGGT`)**: **Also stream frame-by-frame and allow mid-run inspection**, preserving recurrent state / KV cache across pauses. However, without pose-graph loop closure, multi-turn room patrols accumulate drift.
- **Batch Offline Unposed 3DGS (`NVlabs/LongSplat`)**: **Not suitable for interactive scanning.** Requires recording the full video first and running ~1–2 hours of offline optimization before viewing the result.

---

## 3. Concrete Recommendation & Final Single Choice for the Current PuppyPi Case

Given **blurry/low-FPS Wi-Fi streaming + monocular RGB + `camera_info` (`K, D`) + `98 GB` GPU**:

### 3.1 Fix the Input Stream First (Prerequisite for Any 3DGS Method)
No 3DGS SLAM model can reconstruct sharp geometry from 2.7 FPS blurred frames:
1. **Bypass Scout's 5 FPS browser path for mapping**: Stream directly from `/usb_cam/image_raw` at `15–20 FPS` (or record bursts of keyframes on Pi and push to GPU `2224` over a dedicated binary socket/ROS topic, keeping Scout UI separate).
2. **Undistort using the measured `K, D`**: Rectify frames (`k1 = -0.4663`) before feeding `Splat-SLAM`, `WildGS-SLAM`, or `ARTDECO`, or explicitly configure the camera model.
3. **Keyframes & blur rejection**: Compute Laplacian variance per frame (drop frames below threshold, e.g., `< 120–150`, caused by *autogait* steps) and tilt the robot `pose.pitch` slightly upward (`+10° to +15°`) while scanning so the field of view covers furniture and walls instead of mostly floor glare.
4. **Metric scale calibration**: Place one known-size **AprilTag** (from the PuppyPi kit) or measure camera height (~0.15 m) so monocular relative scale converts to meters before navigation.

### 3.2 Recommended Stack Selection (Pick 2 Concrete Experiments)

1. **Primary Choice — Online 3DGS World-Model Scanning**:
   - **Stage 1 (Geometry + Photorealistic Map)**: Run **`InternRobotics/ARTDECO`** on GPU `2224` fed by undistorted, blur-filtered keyframes from PuppyPi (`/usb_cam/image_raw`). Why: single unified pipeline, handles uncalibrated/monocular video *on-the-fly*, and has $\pi^3$ loop closure when PuppyPi completes a room loop.
   - **Alternative Stage 1 (Maximum Tracking Robustness)**: If *autogait* shake breaks ARTDECO tracking, run **`rmurai0610/MASt3R-SLAM`** (proven live ~9–15 FPS and ROS-friendly) to get globally consistent poses + keyframes, and optimize the 3DGS map + **`Online-LangSplat`** (`rpng/online_lang_splatting`) incrementally on those keyframes.
   - **Dynamic-Room Variant**: If humans move in the room during scanning, swap Stage 1 for **`GradientSpaces/WildGS-SLAM`** using undistorted frames (`K` from `/usb_cam/camera_info`).

2. **Stage 2 — Using the Scanned 3DGS as an Active Robot World Model**:
   - Feed the resulting 3DGS map into **`chengine/splatnav`** (`Splat-Loc` for 25 Hz monocular RGB localization + `Splat-Plan` for collision-free trajectories) and **`LangSplatV2`** / **`Online-LangSplat`** for language object lookup.
   - Until monocular Next-Best-View exploration is stabilized, run room scanning via a **bounded patrol / slow turn-and-step loop** (or slow operator-guided pass) rather than autonomous RGB-only active exploration.

### 3.3 Final Single Selection for the Current PuppyPi Case

If committing to **one single 3DGS world-model backbone** to prototype on the current PuppyPi (`640 × 480` monocular RGB + `K, D` + RTX PRO 6000 Blackwell on port `2224`):

> **Final Selection: [`InternRobotics/ARTDECO`](https://github.com/InternRobotics/ARTDECO) *(ICLR 2026)***

**Why `ARTDECO` beats every alternative for this exact hardware and workflow:**
1. **Direct 3DGS output (unlike `MASt3R-SLAM` / `TTT3R` / `StreamVGGT`)**: Produces an actual Hierarchical 3D Gaussian Splatting map *on-the-fly*—compatible with downstream 3DGS world-model tooling (`splatnav`, `LangSplatV2`) without building a second 3DGS trainer on top of raw pointmaps.
2. **Realtime streaming + mid-run inspection + resume**: Frontend MASt3R keyframe gating (`keyframe` vs `common frame`) and LoD rendering let you view the partial 3D room while PuppyPi pauses, then walk onward to append more of the room without resetting the map.
3. **Global loop closure (unlike `StreamSplat`)**: The $\pi^3$ backend factor graph corrects accumulated pose drift when PuppyPi completes a loop around the room.
4. **Monocular RGB without depth hardware (unlike `ActiveSplat` / `ActiveGS`)** and **no 1–2 hour offline wait (unlike `LongSplat`)**: Fits the actual sensor on PuppyPi and the 98 GB VRAM offboard GPU already running at port `2224`.

**Target Execution Flow (when ready to implement):**
1. **Pi feeder (new dedicated binary stream, separate from Scout's 5 FPS UI)**: Pull `/usb_cam/image_raw` at `10–15 FPS`, rectify with `/usb_cam/camera_info` (`K, D`), drop motion-blurred *autogait* frames via Laplacian variance, and send frames only when moving / on keyframe trigger.
2. **GPU `2224` (`ARTDECO` service)**: Run incremental reconstruction (`MASt3R` + $\pi^3$ + hierarchical 3DGS) and expose a live 3D preview (`viser` / WebGL) so the operator can inspect mid-scan and resume.
3. **Contingency boundary**: Keep `rmurai0610/MASt3R-SLAM` solely as the pre-agreed fallback benchmark if recorded PuppyPi *autogait* sequences show tracking loss in `ARTDECO` that `MASt3R-SLAM` survives.

---

## 4. Open Engineering Gaps Before Claiming Any Capability
Per repository integrity rules:
- None of `ARTDECO`, `MASt3R-SLAM`, `WildGS-SLAM`, `Online-LangSplat`, or `splatnav` has been cloned into `.upstream/`, run on recorded PuppyPi sequences, or integrated into Scout.
- Do not reuse the throttled `frame_poll_s = 0.20` browser feed for SLAM evaluation; record raw undistorted high-FPS `/usb_cam/image_raw` + `/ros_robot_controller/imu_raw` bags first and benchmark tracking/loop closure offline before enabling closed-loop autonomous scanning.
