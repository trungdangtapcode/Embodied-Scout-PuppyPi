# Click-to-follow: papers, source audit and PuppyPi proposal

Date: 2026-11-06. **Research only. The app cannot yet make PuppyPi follow a
selected object.** Original SAM/Cutie tracking is a stationary feature; no motion
authority, tracking algorithm or active phone session was changed in this work.

**Subsequent SOTA review:** [the November 6 snapshot](56-following-sota-snapshot.md)
adds LightNav-0, ReferTrack and newer visibility/world-model/spatial-prompt work.
FAn below is an interaction/source reference, not the current SOTA recommendation.
The new review does not authorize a change to any existing tracking/control method.

The later [detailed app integration proposal](57-selected-object-following-proposal.md)
records the SAM/Cutie + original ViSP composition and unresolved range/interaction
model, with explicit lifecycle, deadline and acceptance decisions. It is a
proposal, not an executed follow controller or approval to remove motion guards.

The user asks for this complete behavior: select an object in the camera image,
then have the robot move to follow that selected instance. This is embodied visual
tracking / visual target following, beyond drawing a moving mask in a video.

![Proposed integration; not implemented](research/2026-11-06-target-following/proposal.png)

## Closest paper: Follow Anything

[Follow Anything: Open-set detection, tracking, and following in real-time](https://arxiv.org/abs/2308.05737),
Alaa Maalouf et al., preprint 2023 / revised February 2024.
[Author repository](https://github.com/alaamaalouf/FollowAnything),
[author explainer/demo](https://www.youtube.com/watch?v=6Mgt3EPytrw).

FAn directly supports click/box selection and robot following, with released source.
Its experiments use a drone; it is not an already compatible PuppyPi controller.
The paper's Section III-A specifies a downward camera, fixed altitude/yaw and
proportional image-centering control. This geometry is materially different from
a forward-facing walking robot maintaining a stand-off distance.

The repo was cloned and its original code inspected at
`6022cacb5c014817292c75046c923a0ae2743558`, under `.upstream/follow-anything/`:

| Original file / component | Source finding | Consequence for PuppyPi |
| --- | --- | --- |
| `follow_anything.py::detect_by_box` / `detect_by_click` | Original SAM receives user box or point prompts | Genuine match for the requested initialization UX |
| `track_object_with_aot` | Original SegTracker reference mask and future-frame AOT tracking | FAn's tracker is not the current original Cutie integration |
| Detector configuration and README | Original SAM ViT-B, DeAOT/AOT; DINO/CLIP for optional query detection and re-detection | Current SAM 2.1/Cutie/DINOv2 must not be relabeled as an unchanged FAn implementation |
| `compute_drone_action_while_tracking` | Mask centroid → normalized image displacement → planar drone velocity, optional yaw/filter; missing centroid requests zero | Useful original control source to inspect, not a valid plug-in ground-robot controller |
| `DRONE/drone_controller.py` | MAVSDK `VelocityBodyYawspeed` and PX4 offboard commands | Preserve separate platform adapter; never route these commands directly to PuppyPi |
| `VIDEO/video.py::ThreadedCamera` | Latest frame slot, but no source sequence/capture timestamp contract | Retain the project's stronger identity/freshness checks; do not inherit duplicate reads as new evidence |

Main Python source declares MIT in its header. Nested model/framework licenses
require their own inventory; no blanket license claim or redistribution is made.
FAn source is acquired/inspected, **not executed or integrated here**. Its original
model dependencies/checkpoints were not installed or run. Downloaded query `.pt`
files in the upstream checkout were not deserialized.

## Related papers: useful but different availability

| Work | Why relevant | What was actually verified |
| --- | --- | --- |
| [TrackVLA: Embodied Visual Tracking in the Wild](https://arxiv.org/abs/2505.23189), CoRL 2025 | Learned recognition and motion planning for visual following; broader than image tracking | [Author project](https://pku-epic.github.io/TrackVLA-web/) and [repo](https://github.com/shaoanwang/TrackVLA) inspected; repo cloned at `c69f9d98a73c8c9d16c7cf49351354c32d8bc0cd` |
| [OP-Follower](https://op-follower.github.io/), author page reports JFR acceptance | Go2 person following, delay-aware prediction and IBVS–NMPC; relevant to walking-camera motion and perception/control rate mismatch | Project materials fetched; no implementation repository linked on that page was found. This is not proof none exists, and it is not a selected reusable implementation |

The inspected TrackVLA checkout exposes EVT-Bench, a `GTBBoxAgent` baseline and
an adapter importing **Uni-NaVid** from a different repository. README installation
and evaluation instructions do not establish an executable released TrackVLA
policy/checkpoint. Simulator oracle/bounding-box baseline output cannot substitute
for that learned policy. This is a scoped source finding, not a claim the paper
has no real experiments or that every possible distribution is unavailable.
No TrackVLA/Uni-NaVid weights, Habitat datasets or inference jobs were run.

## Reusable control frameworks inspected

### ViSP: a candidate for a transparent first controller

[ViSP](https://github.com/lagadic/visp), original release `v3.7.0`, pinned at
`7ba10de1217603b0593f6aa8346fdbad738c7c4c`, is cloned under `.upstream/follow-visp/`.
The [Pioneer simulation tutorial](https://visp-doc.inria.fr/doxygen/visp-daily/tutorial-simu-robot-pioneer.html)
uses original `vpServo`, `vpFeaturePoint`, `vpFeatureDepth` and a unicycle model
with forward velocity/yaw. The tutorial observes a synthetic point with known
simulated depth; it does not prove arbitrary-object perception or PuppyPi dynamics.

`example/servo-pioneer/servoPioneerPoint2DDepth.cpp` also estimates depth from
blob surface using a calibrated scale coefficient; `vpMomentAreaNormalized`
implements an area-based feature. This is an explicit geometric approximation,
not learned metric depth. Target rotation, deformation, occlusion and changing
visible surfaces can change projected area without a corresponding distance
change. Therefore area feedback may support a **relative apparent-size** contract
under stated assumptions, but cannot silently fulfill a metric-distance promise.
Pioneer camera extrinsics and dynamics must not be copied into PuppyPi unchanged.

Background: [Chaumette & Hutchinson, Visual Servo Control, Part I](https://web.mit.edu/amcp/OldFiles/drg/Chaumette_Part_I.pdf).
Actual source/example execution and limits are in
[the acquisition/inspection record](research/2026-11-06-target-following/report.md).
ViSP declares GPL-2.0-or-later; distribution choices remain outside this research.

### Nav2 Following Server: candidate when target pose is available

Original [Nav2 source](https://github.com/ros-navigation/navigation2), pinned jazzy
revision `94d1c2a345dda6ff637e6a72c9101d927ee99f19`, is inspected locally. The actual
package path is `nav2_following/opennav_following/`. `FollowObject.action` takes
`pose_topic` or `tracked_frame`, not a segmentation mask. A valid timestamped
pose/TF producer is required before it is a useful consumer of our tracking.

Its original following controller reuses the docking smooth-control law;
[Park & Kuipers' paper](https://web.eecs.umich.edu/~kuipers/papers/Park-icra-11.pdf)
is a relevant control reference. **The inspected Following Server explicitly
rejects enabled collision detection.** Adding this server alone does not deliver
obstacle avoidance. A separate sensor/obstacle/stop path must be designed and
validated. This ROS 2 package is also not immediately executable inside the
current ROS 1 Noetic/Gazebo application. No ROS migration or Nav2 execution occurred.

### Vendor source is a comparison, not an accepted replacement

The previously acquired Hiwonder ROS1 checkout includes
`object_tracking/scripts/tracking.py` at
`210708b5f89c1efa176a707599830d6c1970d52e`. It uses LAB thresholding/contours and PID,
not arbitrary selected-instance tracking. Inspection also finds a retained
`last_color_circle`, posture-dependent commands and a nonzero lateral velocity
field incompatible with the current simulator's no-lateral contract. Missing
new contours do not visibly clear that retained circle. These are source-review
concerns, not demonstrated vendor robot failures. Its package license is `TODO`.
Do not copy this node into the current motion path or claim it solves FAn follow.

## Proposed application contract — not approved or implemented

The practical direction is **selected-instance visual following**, preserving the
existing camera selection and original tracking evidence. The recommendation is
to evaluate original FAn as a reference before choosing a PuppyPi control method.
A proposed SAM 2.1/Cutie + ViSP composition is a new integration requiring review,
not permission to claim the full FAn method has been applied.

1. Reproduce the original FAn click/box video example in a separate pinned
   environment, without `--fly_drone`. Retain author inputs, original masks,
   checkpoint/source versions and failures. A video demo qualifies perception,
   not PuppyPi motion. Do not load untrusted serialized query features casually.
2. Validate current original SAM/Cutie on genuinely moving target/ego-motion
   Gazebo input before letting its outputs command locomotion. Existing short
   GPU evidence was a stationary scene; it does not qualify this distribution.
3. Select the distance contract explicitly. With standard RGB alone, image
   centering and appearance-scale control are different from measured meters.
   Metric stand-off requires a defensible calibrated geometry/depth source.
   RGB-D, known-size fiducial/object or calibrated floor geometry are separate
   options/assumptions, not automatic substitutes for arbitrary-object depth.
4. Use original framework control components directly. A host-side controller
   consumes the exact timestamped mask/target record, independent of phone paint,
   tunnel and UI polling. A fast command heartbeat cannot make old measurements
   fresh. No constant-velocity prediction may be called measured target motion.
5. Add a reviewed autonomous motion owner with exclusive manual/follow authority,
   independent Stop and bounded measurement age. Current `TRACKING_STATIONARY_ONLY`
   checks in `MobileRuntime.arm` and the tracking start/anchor API intentionally
   block tracking+motion. Removing them is not an implementation fix; the new
   lifecycle/authority design must replace them deliberately after approval.
6. Candidate UI: select → approve → explicit Follow → Following / Target lost /
   Stopped, with actual target error, data age and requested/ACKed motion separated.
   No automatic rearm, target switch or resume after loss. Proposed behavior must
   be agreed before introducing automatic re-detection/reacquisition.

Reference placement: phone = interaction only; host worker = original learned
tracking; separate host/native process = original selected visual-servo framework;
application/runtime = admission, ownership and evidence; existing ROS/Pi relay =
actuation/watchdog. This is a proposal, not a connected execution trace.

For this application, log capture → model publication → controller admission →
adapter ACK → measured Gazebo motion separately. The previous stationary GPU
record yields source-to-publication age P50/P95 approximately 351/427 ms, while
its UI paint-age P95 was 691 ms. These retrospective values do **not** measure a
follow controller and cannot set its safety threshold. Derive a new age/speed
budget from measured stopping behavior and the declared target-motion envelope.

Acceptance must include moving targets, turns, distractors, full/partial occlusion,
source freeze, delayed/repeated frames, worker/connection loss, cancellation and
manual takeover. Define metrics before implementation: screen-centering error,
relative-scale or true distance error according to the chosen contract, time
within view, target switches, loss-to-zero-ACK time, actual stopping displacement,
source-age tails and bounded pending work. Use simulator truth only for evaluation;
never feed authored target pose, identity or trajectory into perception/control.
An existing fixed-room static box and a robot pose animation cannot qualify follow.

No new feature completion is claimed. User agreement on the concrete method,
range contract and autonomy lifecycle is needed before implementing this revision.
