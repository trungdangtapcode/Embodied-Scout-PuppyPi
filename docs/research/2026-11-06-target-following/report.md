# Selected-object following: source acquisition and component research

Date: 2026-11-06. **Research/inspection completed; PuppyPi following remains
unimplemented and unqualified.** No app, model worker, motion gate, existing
tracking profile or phone deployment was changed. No GPU or paid API was used.

The user clarified the desired interaction: select an object in the camera,
then move the robot to follow that selected object. The principal match is
Follow Anything (FAn); the [full comparison/proposal](../../55-click-to-follow-research.md)
separates its drone assumptions from the ground-robot application.

## Acquired materials and inspected implementation

[Source/material inventory and actual component execution](source-inventory.json)
records exact repositories, revisions, licenses, inspected-file hashes and
material downloads. Source checkouts remain under ignored `.upstream/`:

- FAn: `follow-anything/`, `6022cacb5c014817292c75046c923a0ae2743558`.
  Read original initialization, model selection, SAM box/click prompting, AOT
  tracking, mask-centroid controller, live video retrieval and MAVSDK output.
  No imports/model execution or drone transport was attempted.
- ViSP: `follow-visp/`, release `v3.7.0`,
  `7ba10de1217603b0593f6aa8346fdbad738c7c4c`. Read original Pioneer tutorial,
  real-camera blob/area example, moment features, unicycle simulator and license.
- Nav2: `follow-nav2/`, jazzy revision
  `94d1c2a345dda6ff637e6a72c9101d927ee99f19`. Read original action, Following
  Server, parameters, package dependencies and license. Actual code explicitly
  rejects enabled collision detection. No ROS 2 build/execution or migration.
- TrackVLA: `follow-trackvla/`,
  `c69f9d98a73c8c9d16c7cf49351354c32d8bc0cd`. Sparse root source plus Git-tree
  inspection; README, oracle baseline and Uni-NaVid adapter are distinct from a
  demonstrated TrackVLA policy/checkpoint. Do not present the baseline as VLA.
- Existing Hiwonder ROS1 acquisition:
  `210708b5f89c1efa176a707599830d6c1970d52e`. Read color/contour/PID object
  tracking and package license declaration. No vendor execution claim.

FAn v2 PDF/HTML, the author OP-Follower/TrackVLA pages, ViSP tutorial and the
Chaumette/Hutchinson and Park/Kuipers papers were fetched into
`runs/2026-11-06-target-following/`. A guessed obsolete Nav2 documentation URL
returned 404 and remains a recorded failure; actual cloned source was inspected.
The web PDF parser rejected FAn's 37.8 MB file; direct download succeeded and its
HTML was read. Neither failure was treated as missing research content.

## Original ViSP component: actually built and executed

CMake was obtained through isolated `uv tool run --from cmake`; version 4.4.4.
No development/tracking environment was modified to install it. Original source
was built under `runs/2026-11-06-target-following/visp-build/`, with two compile
jobs, no display backend and no CUDA toolkit support. Configuration/build logs
remain there. The unused `USE_REALSENSE` option warning is recorded; this numeric
example consumes no camera or RealSense data.

```bash
uv tool run --from cmake cmake --build \
  runs/2026-11-06-target-following/visp-build \
  --target tutorial-simu-pioneer -j 2
runs/2026-11-06-target-following/visp-build/tutorial/robot/pioneer/tutorial-simu-pioneer
```

The **unmodified original** `tutorial-simu-pioneer.cpp` completed with return code
0 in approximately 72 ms of wall time. It reported its small-error stopping
condition, with final visual errors approximately `0.003473` and `0.009365`;
the squared norm is below the original `0.0001` criterion. Exact source/binary
hashes and stdout paths are in the inventory. The synthetic target is fixed,
its simulated depth is known, and original `vpSimulatorPioneer` supplies motion.
The 72 ms is whole numeric-example execution time, **not** image inference time,
robot latency or measured visual-follow performance.

This executes a real upstream visual-servo component. It does not execute FAn,
SAM/Cutie, live camera input, moving targets, PuppyPi gait, obstacle avoidance,
metric ranging or physical robot motion. No project controller adapter has been
implemented or compared on paired inputs. Required later integration gates remain
OPEN; successful upstream simulation cannot qualify those missing capabilities.

## Application inspection and next decision

The current runtime deliberately rejects Arm while interactive tracking is active;
tracking anchor/start similarly reject armed motion. This is an intentional
stationary contract. An autonomous Follow profile requires a reviewed authority,
range/geometry, timestamp, loss/stop and ego-motion design before replacing these
checks. It is not a bug to bypass with a Boolean or a second command socket.

Recommended next experiment: reproduce the acquired FAn original click/box video
example without drone motion, then decide whether to adapt original FAn or compose
current original SAM/Cutie with an original ground-robot servo implementation.
The latter must be named and evaluated as a new composition. Define relative
image-scale versus true metric stand-off explicitly. The current standard-RGB
profile supplies no measured object depth just because it has a segmentation mask.

Only research documentation/figures were added. `make check` is the required
repository check for these documentation changes. No Docker container or server
was started. The owned compile/example processes ended normally; source/build
artifacts and existing phone/Gazebo processes remain intact.
