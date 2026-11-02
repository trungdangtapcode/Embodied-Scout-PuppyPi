# WonderPi comparison and Mission Console proposal

Date: 2026-11-03. Research and design proposal only. No runtime behavior changes.
The current camera-first console is a useful remote-control surface, but it does
not match all WonderPi motion tools and does not establish product superiority.
Build functional depth through connected operator workflows and verified controls.

## What Hiwonder actually provides

[WonderPi](https://www.hiwonder.net/app-software) is the official Raspberry Pi
robot app, including PuppyPi, for Android and iOS. The official
[phone-control guide](https://docs.hiwonder.com/projects/PuppyPi/en/latest/docs/2.Quick_User_Experience.html)
shows basic/advanced motion, pitch/height adjustments, camera capture, action
selection, self-balancing, color tracking, tags, face detection, line following
and color calibration. LiDAR modes and the separately linked navigation app
require the corresponding hardware; they do not establish Standard-kit SLAM.
The setup section reuses TurboPi examples and some headings/cross-references are
inconsistent. Treat it as documented behavior, not a fresh binary/hardware test.

[Official advanced-control screenshot](https://docs.hiwonder.com/projects/PuppyPi/en/latest/_static/media/chapter_2/section_2/image6.png)
shows the speed control, pitch slider and height slider.
[Official performance screenshot](https://docs.hiwonder.com/projects/PuppyPi/en/latest/_static/media/chapter_2/section_2/image13.png)
shows action selection and balance control. These images were fetched from the
official documentation source and inspected locally, not reconstructed.

### Source availability

| Layer | Verified evidence | Conclusion |
| --- | --- | --- |
| Mobile binary | [Android](https://play.google.com/store/apps/details?id=com.Wonder.Pi), [iOS](https://apps.apple.com/cn/app/wonderpi/id1477946178), official resource links | Downloadable app, not evidence of open source |
| Android/iOS client source | Searched Hiwonder public repository inventory and WonderPi repository names; inspected both PuppyPi branches | No official client source found in this search; do not assert it can never exist |
| Robot-side ROS implementation | [PuppyPi-ROS](https://github.com/Hiwonder/PuppyPi-ROS), ROS1/ROS2 checkouts | Public source includes app-facing services and robot behavior; this is not the phone UI source |
| License | No root license identified in inspected runtime trees; ROS1 object_tracking and performance package manifests say TODO | Source availability does not establish an open-source license or permission to redistribute these components |
| Full image/SDK | [Resource appendix](https://docs.hiwonder.com/projects/PuppyPi/en/latest/docs/resources_download.html) requests an order number via support | Public checkout alone does not supply every dependency; no email was sent |

Inspected ROS1 revision: `210708b5f89c1efa176a707599830d6c1970d52e`.
ROS2 revision: `dfff97c42331f97497050a5558e650bde41bf54d`.
Official documentation clone revision: `3c883537cc105a1c11d5c8e63531bb0b215ecac0`.
Local checkouts are under `.upstream/hiwonder-puppypi-{ros1,ros2,docs}/`.
Fetched material/source paths and SHA256 hashes are retained in
`runs/wonderpi-research-2026-11-03/materials/manifest.json`.
Direct HTML fetching returned HTTP 403; the actual official Git source was
successfully acquired instead. Existing runtime pins match the remote branches.

The ROS1 `object_tracking/scripts/tracking.py` executes RGB-to-LAB conversion,
color thresholds, morphology, contours and previous-circle association; its
controller uses PID. This is a real classical color tracker, not arbitrary
semantic instance recognition. `performance/scripts/performance_node.py` calls
action and balancing services. `puppy_control/scripts/puppy.py` imports external
`HiwonderPuppy` and action-group implementations. These were inspected, not run
or newly integrated in this research turn. Existing server-side watchdog logic
also exists: do not claim communication-loss protection is unique to our app.

## Capability comparison and concrete gaps

| Operator task | WonderPi documented baseline | Our actual state | Proposed work and completion gate |
| --- | --- | --- | --- |
| Drive and adjust posture | Direction/speed, pitch, height | Local Gazebo forward/yaw only; adapter rejects non-neutral pose | Add variable-speed control within validated limits first. Pitch/height require a separately reviewed controller design and measured simulation tests |
| Play/customize actions, balance | Action list, PC-authored actions, balance control | No equivalent validated runtime | Integrate actual supported action/control services when dependencies/license are resolved; no simulated success button |
| Select a visible target | Color picker and classical tracking | Original SAM 2.1 preview/Cutie future frames ran in separate app workflow; 5 FPS and quality gate fail | Put selection, preview, correction and provenance into Observe; keep stationary/disarmed requirement; evaluate drift, occlusion and latency |
| Remember a specific item | No comparable historical-evidence workflow found in reviewed phone guide | Enrollment, timeline and actual recorded Mind Palace jobs exist in bounded synthetic evidence | Connect capture → episode → cited answer; show historical time and unknown coverage, never implied current state |
| Inspect a room | Color/line/tag and optional LiDAR modes; newer platform also has large-model examples | Search v4 qualifies only evaluated synthetic/gallery scope, not new Gazebo imagery or physical rooms | Explicit supported task profiles, preflight and incomplete outcomes; new imagery needs new quality evidence |
| Review why a task failed | No equivalent synchronized investigation workflow found in reviewed guide | Separate reports and evidence exist; unified replay incomplete | Bounded capture plus event/frame/command index, gaps, worker output and export; never treat replay as live |
| Watch from a second phone | Not established in reviewed guide | Planned | Independent camera session and capture clocks first; calibration/geometry and cross-camera identity remain separate gates |
| Diagnose slow operation | No comparable stage-level latency view established in reviewed guide | Several runtime clocks and queue measurements exist in experiments | Surface measured rates, source/output age, drops, worker health and time uncertainty; no invented RTT or sensor values |

Absence from this guide is not proof of absence from every WonderPi release.
New Hiwonder ROS2 courses also discuss large models, scene understanding and
tracking; adding a chat box alone is not a defensible differentiator. A comparison
must use the same kit, tasks, scene, operator budget and measured outcomes.

## Proposed interface

![Static Mission Console proposal, not implemented](proposal.png)

[Open the standalone layout](proposal.html). This is an authored, nonfunctional
wireframe using a previously recorded Gazebo frame. Its controls and model names
are a proposed composition, not execution results. No target mask, identity,
telemetry value or success state is fabricated.

Keep the graphite instrument direction but increase task depth. Use five stable
workspaces with one focused contextual panel at a time, rather than spreading
unrelated actions across generic cards:

1. **Drive**: full camera, proportional forward/turn control, explicit speed cap,
   Arm/Stop, capture, fullscreen and command/source diagnostics. Posture/actions
   appear only for an adapter profile that actually supports them.
2. **Observe**: pin frame, select foreground/background, inspect SAM preview,
   approve Cutie tracking, correct on a new frame, review gaps and save evidence.
   Track is visual tracking only, not physical following. Unqualified recovery
   stays unavailable rather than silently reacquiring another object.
3. **Missions**: supported search/inspection profiles, explicit prerequisites,
   progress and pause/cancel/takeover. A station graph is labeled as a supplied
   map, not a reconstructed room. Standard kit gets no invented LiDAR map.
4. **Memory**: object references, episodes, last-seen assertions with timestamps,
   and Mind Palace answers linked to actual captured images. Distinguish model
   evidence, operator assertions and current unknowns.
5. **Replay**: recorded event strip, frame/command/model-source inspection, paired
   reference/candidate images and export. A dense desktop workspace can display
   more panels; a phone swaps panels so touch targets and video remain usable.

Health and Source are shared utilities. The same object, frame and task identifiers
carry across workspaces. Selecting an item in Memory may prefill an Observe task;
it cannot create a verified detection or silently grant motion authority.

## Architecture and resource contract

Retain Preact/TypeScript, FastAPI, existing storage and separate model workers.
This proposal needs no Flutter rewrite or replacement tracking/memory algorithm.
New command input, posture and action implementations need explicit design review.

```mermaid
flowchart LR
  UI["Drive / Observe / Missions / Memory / Replay"] --> APP["Existing application services"]
  APP --> STORE["Frames, tasks, evidence, recordings"]
  APP --> JOBS["Bounded worker admission"]
  JOBS --> MODELS["Existing original model adapters"]
  APP --> AUTH["Single motion owner / lease / stop"]
  AUTH --> DEVICE["Gazebo or physical adapter capability profile"]
  DEVICE --> FRAME["Latest camera slot / frame ID and capture clock"]
  FRAME --> UI
  MODELS --> STORE
```

- At most one motion owner: manual drive or a separately validated mission.
  Stop revokes authority across workspaces; reconnect never rearms.
- Initial Observe remains disarmed. Putting Drive and tracking beside each other
  does not authorize simultaneous moving-camera inference or robot following.
- Keep live transport latest-only. Bind every overlay to its actual source frame;
  a delayed mask must not be painted onto a newer image as if aligned.
- Heavy workers have bounded admission and cancellation. More controls do not
  imply starting all workers simultaneously. Budget memory API calls explicitly.
- Recording has a separate bounded storage budget and explicit disk-full behavior;
  recording I/O cannot block control, and replay never queues commands.
- Device capability includes support, enabled state, prerequisites, unavailable
  reason and evidence scope. A software-supported feature is not automatically
  qualified on this session's camera/gallery/hardware.

## Delivery order and comparative acceptance

**A — Close remote-control usability gaps.** Add measured health, capture/fullscreen
and proportional speed controls with watchdog/lease tests. Inspect the complete
input-to-adapter path before modifying it. Research and review posture/actions
separately, because the present Gazebo adapter explicitly rejects them. Do not
claim WonderPi motion parity before these missing behaviors actually run.

**B — Connect the existing research workflows.** Bring original SAM/Cutie selection,
real reference enrollment, supported search profiles and actual Mind Palace jobs
into the five-workspace navigation. Run a complete evidence-backed workflow on
new Gazebo imagery; retain current fails if quality or timing does not pass.
This is the strongest near-term application direction, not a new model proposal.

**C — Add investigation and external observation.** Implement bounded session
recording/replay, then the phone observer. Automatic cross-camera identity,
physical following and autonomous patrol retain their own research/quality gates.

Freeze comparative tasks before evaluation: drive a fixed course and stop;
select/track among similar colors; identify a supported enrolled instance;
answer a historical question with image citations; explain a deliberate worker
failure; recover safely from camera/network loss. Measure completion, errors,
interventions, input-to-image latency, output age, held-out quality and recovery.
Compare documented baseline capability until WonderPi can be run on the same
actual kit. Do not announce a numerical superiority result from screenshots.

This research was checked with `make check`; no models, paid APIs, hardware,
WonderPi binary, Docker containers or public tunnel were started. Existing
capability-integrity, tracking-quality and public-tunnel failures remain open.
