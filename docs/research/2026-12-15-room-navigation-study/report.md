# Can Scout follow LightNav and explore the room?

**15 December 2026 · Gazebo · Research proposal · Decision pending**

**Both experimental joystick conversions moved the simulated body. Neither qualifies as a trajectory follower. Room exploration still fails.** The current app can ask for a local path and independently build a map. It never uses that map to decide which area to visit next. A larger loop budget would repeat the same operation.

I recommend two distinct modes. Keep a manual direction button for an exact operator command. For **Follow**, first test a time-aligned controller against the entire LightNav curve. Use the Hiwonder joystick conversion only at the last step. For **Explore room**, first qualify a map and observation points in a read-only preview. Allow movement only in a subsequent, explicitly selected Gazebo experiment. No product behavior, settings, operator sessions or physical controls changed in this study.

[Brief](brief.pdf) · [Measurement ledger](evidence.json) · [Footprint sensitivity](stand-off.json) · [Original failed mission](../2026-12-15-room-signal/report.md) · [Settings contract](../../87-exploration-settings.md)

## 1. Why Forward failed

The [original mission](../2026-12-15-room-signal/report.md) issued this instruction twice in the same 6 × 5 m furnished room.

> Explore the entire room. Look around, visit all accessible areas, and stop when you have seen the whole room.

Each run stopped at 30 model calls. Re-evaluating all 60 saved predictions through [Scout's conversion](../../../teach_and_find/waypoints.py#L187) and [control gate](../../../teach_and_find/control.py#L77) produced 33 left and 27 right commands, all with zero requested forward speed. The body drifted while turning. It settled 46.5 and 52.3 cm from the two starting points. The maximum sampled distances were 48.0 and 52.3 cm. The earlier manual Forward press moved it 19.17 cm along its initial heading.

For the separate request **“Move straight forward. Do not turn.”**, job `808ff1c015f2`, I replayed the identical JPEG through the GPU server and the Scout adapter. The action tokens and ten poses matched the archive. The [LightNav protocol](https://github.com/lightorigins/LightNav-0.5/blob/main/docs/PROTOCOL.md#waypoints) defines cumulative poses in the robot frame at exposure. Each row gives forward metres, left metres and counterclockwise heading in radians, at 0.1 s intervals. The last pose here is **72.07 cm forward, 40.21 cm left, yaw +30.09°**. The predicted path already curves.

| Stage on the same input | Result |
| --- | --- |
| Scout | Looks at row 7 and the endpoint. Normalized forward 0.803 and turn 0.394 |
| Current joystick gate | Only accepts −1, 0 or +1 for turn. Rejects 0.394 with `INVALID_MOTION` |
| Kit thresholds on both axes | 15 cm/s straight. The requested turn disappears |
| Kit threshold only on yaw | 20.075 cm/s straight. The requested turn disappears |
| Author's MPC at rest, default | 17.96 cm/s and +0.500 rad/s |
| Same MPC with 0.25 m/s and π/9 rad/s limits | 20.0 cm/s and +0.349 rad/s before projection, forward plus left after projection |

The [Hiwonder motion course](https://wiki.hiwonder.com/projects/PuppyPi/en/latest/docs/4.ROS1_Motion_Control_Course.html) describes the motion interface. The exact threshold evidence comes from the kit backup `remote_control_joystick.py`, SHA-256 starting `84d4ca50b7ec`. The probe executed its original button update and callbacks using synthetic stick inputs and a publication sink. For each axis, actuation requires a value strictly above +0.5 or below −0.5. Both exact boundaries are neutral. Default components are ±15 cm/s and ±20°/s. Scout's normalized path heuristic supplies different inputs from a human stick. No WonderPi traffic or physical response was tested.

I also ran the author's [Habitat waypoint selector](https://github.com/lightorigins/LightNav-0.5/blob/main/src/lightnav/habitat/policy.py) in isolation and [velocity conversion](https://github.com/lightorigins/LightNav-0.5/blob/main/src/lightnav/velocity.py). The selected first pose yields −0.976303 in Habitat's normalized linear channel. Decoding over [0, 2.5] m/s gives **+0.02962 m/s**. The angular component gives +1.529 rad/s. Scout's WebSocket receives the poses directly. This failure occurs downstream of decoding.

### A valid joystick command can still point the wrong way

In replay case 58, frame 202, **“Turn right in place.”** produced a right rotation followed by forward translation in the new heading. The endpoint lies 18.19 cm behind the starting plane. All ten step displacements project positively onto their local headings using start, midpoint and end angles. Scout's `end_dx < −0.08` branch requests reverse plus right. Both joystick conversions preserve that mistake. Case 8 has the corresponding left-turn problem.

![Local step projections and a negative terminal coordinate](turn-geometry.png)

The [author's MpcTracker](https://github.com/lightorigins/LightNav-0.5/blob/main/mujoco_demo/vln_mujoco/mpc.py), reset at the origin for each prediction, first requested +0.0135 m/s and −0.349 rad/s on case 58. Passing those values through the kit thresholds would turn right in place. This continuous controller constrains linear speed to be nonnegative. Its lack of reverse commands cannot establish reverse competence. It ran offline with CasADi 3.7.2. The six moving browser trials below used the simpler projections.

## 2. What actually ran in the browser

I built the web app and used Playwright Chromium on a private hosted console. Two manual and eight Follow launches used fresh Gazebo sessions with `furnished_room_v1`, `hiwonder_sdk_qemu_v1`, the ARM64 SDK through QEMU, `joystick-autogait` and `VelocityAutogaitFun`. Follow used a 960 × 720 RGB camera configured for 10 Hz without injected losses, six software render threads and remote GPU workers for LightNav-0.5 VLN-CE and ARTDECO. The browser saved a per-target limit of three, requested 2 Hz, opened **Memory → 3D World**, then **Missions → Waypoints → Run VLA**. Recorded Gazebo model states were used only for evaluation.

The stock service reproduced the rejection on a fresh frame with the same 0.803 and 0.394 axes. A first attempt to load the experimental module reached the launcher alone. That failed attempt, `both1`, also returned `INVALID_MOTION` with 0.840 and 0.319. I excluded it from both conversion groups. The following six trials verified the module hash in the serving process and matched accepted jobs to actual inputs. The private patches touched the conversion boundary and recorded submissions and returns through the real control path.

| Trial | Conversion | Host cm/s | Forward cm | Left cm | Yaw change | End condition |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| both2 | Both axes | 15 | 40.56 | 0.85 | +2.49° | 3 calls |
| turn1 | Yaw only | 21 | 64.71 | 1.98 | +0.54° | 3 calls |
| turn2 | Yaw only | 21 | 32.56 | 2.28 | +4.31° | STOP at 1.459 s |
| both3 | Both axes | 15 | 22.01 | 1.33 | +2.82° | STOP at 1.465 s |
| both4 | Both axes | 15 | 21.47 | 0.86 | +1.60° | STOP at 1.474 s |
| turn3 | Yaw only | 21 | 30.39 | 2.69 | +1.52° | STOP at 1.473 s |

The first pair exposed a confound. A call limit leaves travel time dependent on inference latency. I added four time-matched trials in reversed order across pairs, measuring from the first observed positive host speed. Two commands were accepted in each. I clicked global STOP while the third inference was in flight. The first observed unarmed zero acknowledgement appeared after **69–102 ms**. Follow retired after 833–1,168 ms. No late submissions or nonzero host samples appeared during 10.68–11.36 s of further observation. Four new manual holds of 1.48–1.51 s advanced 19.43–22.54 cm. These are small samples in one room.

![Measured progress over time and age of every accepted command source](motion-and-age.png)

[During Follow](during-follow.png) · [After STOP](after-stop.png) · [Stationary render](stationary-render.png)

The after-STOP screenshot still shows **Stop VLA** 1.1 s after the browser probe saw terminal status. [WaypointConsole](../../../web/src/features/missions/WaypointConsole.tsx#L404) joins health and state reads. That could delay presentation. Causality remains open. Separate control state from worker health, keep generation checks, and show control rejection separately from capture failure. A host acknowledgement alone cannot time physical braking.

## 3. The response can arrive after the whole plan

The [Follow loop](../../../teach_and_find/waypoints.py#L639) reads an image, infers, then requests a [new camera ID and control challenge](../../../teach_and_find/waypoints.py#L759). The later ID says nothing about the age of the inferred path. **All 14 accepted diagnostic commands** came back from `runtime.drive` 1,171–1,793 ms after their recorded source capture. Median age was 1,413 ms against a forecast ending at 1,000 ms. Median request duration was 1,323 ms, of which the server reported 193 ms. These measurements use host timestamps. They do not isolate network hops, or establish the instant of motor execution.

The [current adapter](../../../teach_and_find/inference/lightnav.py#L82) opens a connection, logs in, resets, sends one pinhole frame at sequence 1 and closes. A paired experiment alternated transport order on ten distinct JPEGs. Keeping the authenticated socket and still resetting each image reduced the median from **968 to 519 ms**, excluding one-time connection setup. All ten pose and token pairs matched. Three fresh connections and zero reused calls took at least one second. This comparison preserved the single-image behavior.

[The session protocol](https://github.com/lightorigins/LightNav-0.5/blob/main/docs/PROTOCOL.md#session-model) also supports frames with empty instructions between queries. That changes the model input. Two 64-frame clips from the six-thread session contained distinct JPEGs spanning 6.299 and 6.300 s. With two render threads the median observed gap was 175 ms. With six it was 100 ms and 270/279 gaps were within 95–105 ms. Only the two selected contiguous windows were used for the 10 Hz comparison.

- **Open-loop replay** sent 1,400 genuine `next` requests with 146 prompted predictions across seven instructions and 26 distinct queried frames. These correlated observations include single frames, full histories, a sparse comparison and paired histories queried every fifth frame. Six outputs were model stops. Of 140 others, the stock gate rejected 44. Two-axis projection yielded 131 motion commands and 9 releases. Yaw-only yielded 140 motion commands. The projected offline MPC first command differed from the two-axis heuristic on 56/140.
- **Explore** gave 26 left turns on the 26 reset inputs after two-axis conversion. At the same query frames, buffered input gave 10 left, 7 right, 5 forward and 4 releases. **Forward** changed from 26 straight to 19 straight, 5 releases, 1 left and 1 model stop. Both final “Stop now” snapshots requested right turns while the full clips predicted stop. Conversely both full “Turn right in place” histories ended about 1.52 m straight ahead. History changes behavior with mixed results.
- **Paced replay** sent 64 frames with 13 queries. Sequential forwarding took 13.29 s. With six outstanding frames maximum, 50 ms admission tolerance and a 1 s response deadline, all three first forwarded runs saturated. The exact preloaded clip completed three times on the GPU host, matching all 39 predictions. Interleaved forwarded retests completed 2/3 with compression and 2/3 without. A JPEG relay completed 1/3. Production streaming over the actual path remains unqualified.
- **Body mismatch** is separate. [LightNav's prior check](https://github.com/lightorigins/LightNav-0.5/blob/main/src/lightnav/embodiment.py) and real server resets accepted the bundled point-turn prior of 1.52 m/s and 3.142 rad/s. Replacing either speed with 0.25 m/s or π/9 rad/s, or both, returned code 400. The training ranges are 1.434–1.702 m/s and 2.985–3.299 rad/s. The output-side MPC limits never changed the model prior.

## 4. Is the map ready to choose a destination?

**No.** ARTDECO integrated all 62 submitted mapping frames across the eight new runs, including warmup and idle periods. In all eight, the sampled rendered view reported 100%. The [renderer](../../../teach_and_find/world_model/gpu_worker.py#L609) computes the fraction of pixels with inverse depth above 0.001 in one virtual view. [The stationary case](stationary-render.png) reached that number with only two integrated frames and essentially zero displacement. Rename [this value in the UI](../../../web/src/features/world_model/WorldModelConsole.tsx#L270) to **Rendered pixels with depth**. Keep room coverage unknown until it has its own measurement.

The [project grid builder](../../../teach_and_find/world_model/nav_grid.py#L22) bins opaque Gaussian centres near estimated floor height. It also paints free disks around camera positions, then marks cells with at least two obstacle samples occupied. Its [frontier markers](../../../teach_and_find/world_model/nav_grid.py#L129) are centroids of groups of free cells touching unknown space. A centroid can fall outside its group. The assignment has no path check. This grid is a Scout projection of [ARTDECO](https://arxiv.org/abs/2510.08551) output.

I reproduced the eight markers on each original grid exactly. The audit tests whether the marker itself is on a free frontier outside inflated obstacles, with a four-neighbour path from the last mapped camera. It measures the diagnostic validity of marker centres. A reachable observation point set back from a boundary can serve a different purpose.

| Original map | Raw free | After inflation | Connected to camera | Markers on boundary | Connected markers | Both |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| trial1 · 1.5 Hz, drop every fifth | 5,697 | 4,425 | 2,784 | 4/8 | 2/8 | 0/8 |
| trial3 · 10 Hz, no injected loss | 6,828 | 4,968 | 13 | 5/8 | 0/8 | 0/8 |

Two markers on each grid landed in unknown cells. The first assigned marker was reachable but off the boundary. The second was on a boundary outside the camera component. The 13-cell component matches the size of a radius-two camera disk. Its origin cannot be proven from size alone. Among eight fresh grids, 4/64 markers and 4/8 assignments passed the centre check. Two camera seeds were unknown. Camera rate and injected loss varied together in the two older trials.

![Connected cells, assigned goals and offline A* routes on the original grids](grid-audit.png)

The nominal resolution is 0.05 map units per cell. The original grids estimate 0.6691 and 0.6402 metres per map unit under a 0.12 m camera-height assumption. Scout uses three cells for obstacle inflation before applying any metric estimate. Repeating the audit at `ceil(0.14 / (0.05 × scale))` gave five cells, 2,532 and 13 connected centres and still 0/16 qualifying markers. Calibration is unresolved.

### Which method is worth testing?

I compiled the ROS 1 Noetic [explore_lite FrontierSearch](https://github.com/hrnr/m-explore/blob/noetic-devel/explore/src/frontier_search.cpp) with the real [Costmap2D and NavFn](https://github.com/ros-planning/navigation/tree/noetic-devel/navfn) on the frozen grids. [Yamauchi's frontier approach](https://robotfrontier.com/papers/cira97.pdf) motivates seeking the edge of observed space. The upstream implementation groups **unknown** cells next to free space. Its counts differ from Scout's markers. The authoritative pass used the map's actual X/Z origin. An earlier zero-origin pass is retained separately. The pinned centroid sum skips the initial point while its size counts it, making the centroid sensitive to the chosen origin.

1. Using `FrontierSearch` parameters 0.001, 1.0 and 0.5 returned 9 and 1 clusters. The upstream launch settings 3.0, 1.0 and 0.75 returned 6 and 1, changing to 3 and 0 under the metric sensitivity test. Only 6/10 centroids from the first pair had free-cell NavFn paths.
2. **Project diagnostic** enumerated free four-neighbours of the original cluster points and selected the one closest to its centroid among neighbours with a NavFn route. This selects for NavFn feasibility. Finding paths to all 10 original and 13 new destinations is not an independent success rate. Unknown cells were blocked. Of the 23 exported polylines, 17 touched an excluded cell only at an edge or vertex, one crossed an unknown cell interior and five were clear. Boundary contact is a geometric observation. No collision was measured.
3. [NetworkX 3.5 A*](https://github.com/networkx/networkx/blob/networkx-3.5/networkx/algorithms/shortest_paths/astar.py) on a four-neighbour graph with Euclidean distance reached those same 23 destinations without touching excluded cells. The leading original paths had 79 edges with 27 bends, and three edges on the tiny island. **Zero of 23** kept the whole test footprint over known free cells. A centre beside an unknown cell predictably fails a disk test.
4. [Stand-off sensitivity](stand-off.json) therefore asks where the robot could stand and look. The [vendor camera joint](../../../robot_runtime/vendor/puppy_description/urdf/puppy.urdf.xacro#L552) and [simulator lens offset](../../../robot_runtime/puppypi_sim/scene.py#L107) place the lens approximately 10.12 cm ahead of the base on a level body. I compared camera and estimated base seeds, eroded free space for a 14 cm disk, and tested 0.14–0.30, 0.14–0.60 and 0.14–1.00 m observation ranges with an unobstructed grid ray. The nominal base seed supported two grids out of ten. Only one candidate in each had a position within 1 m, at 0.25 and 0.316 nominal metres. With estimated scales only one base seed remained supported and **0/15** regenerated candidate proxies qualified. The sensitivity run also changed cluster geometry. No 3D visibility or information gain was established.

[Active Neural SLAM](https://arxiv.org/abs/2004.05155) combines learned mapping and policies with sensor pose data in its [released Habitat code](https://github.com/devendrachaplot/Neural-SLAM). [L3MVN](https://arxiv.org/abs/2304.05501) targets object goals and its [mapping code](https://github.com/ybgdgh/L3MVN/blob/main/model.py) consumes depth, semantics and pose. Both require additional validated inputs or model components. I inspected the checkouts only. Neither supplied a result in this comparison.

## 5. Proposed implementation order, pending approval

**A. Preserve single-frame behavior first.** Keep one logged-in socket per worker and task, one outstanding inference, explicit per-image reset, no retry of a held action. Associate the original map, frame, capture time, body pose, worker episode and run generation with each prediction. Measure remaining horizon at submission. A later drive challenge must never refresh a prediction. Cancel on STOP, map change or session fault. Test repeated reconnects and delayed responses without altering manual control timeouts.

**B. Evaluate a trajectory controller in shadow mode.** Use the upstream MPC with the capture pose and current pose in the same calibrated frame. Compare its requested and achieved turn, cross-track error and along-track progress against both-axis digital conversion. Treat the strict kit thresholds as an explicitly selected output conversion. Keep yaw-only as the faster comparator. Preserve explicit neutral release and model stop. Never infer reverse from the final X coordinate alone. Report unsupported reverse or body settings directly. A supported LightNav embodiment, trustworthy odometry and a fresh trajectory remain open requirements. A 10 Hz history stream with queries at up to 2 Hz needs a separate continuity test with real camera arrivals and bounded work.

**C. Give room exploration a separate map-driven mode.** First display a read-only preview with calibrated body pose, observed free-space evidence, obstacles, unknown area, reachable frontier groups, a stand-off observation point, route and rejection reason. Evaluate actual `FrontierSearch` clusters and NetworkX A* on footprint-qualified cells. Test new observations for parallax, visibility and map gain before accepting a target. Replan on map revision. Invalidate an old route on tracking loss. A disconnected seed or no qualifying target must return an explicit incomplete state. Keep the VLA's local proposals separately observable. The current language interface has no numeric map-goal channel.

**D. Measure the full mission separately.** Before any motion trial, agree on the reachable floor denominator and evidence needed to count an observed cell. In Gazebo, use scene geometry and body truth only for independent scoring. Report measured observed area and physical travel separately. On an unbounded real map report observed area and remaining reachable frontiers. No invented percentage. Retain `Max VLA loops`, `Loops per target` and the time cap in the settings UI. Count across targets in one mission. Limit, no progress, tracker loss, STOP and verified completion need distinct terminal states. The current 95% preference has no evaluator.

Proposed acceptance uses hosted Chromium on fresh maps, repeated from different starts with nominal and degraded camera streams, blocked passages, turns, late inference, worker loss, STOP during a call and restart. Require a visible reason for each rejected target, a capture-bound trace for every command, measured body progress, no command after revocation, and an independent room score before claiming completion. These future gates remain open.

## Evidence and reproducibility

The [ledger](evidence.json) contains source revisions, licenses or unresolved rights, SHA-256 identities, exact prompts, per-job frame IDs, trial outcomes, timings, maps and cleanup checks. The run used the existing dirty tree based on `9036b95`. The base commit alone cannot reproduce it. Vendor assets and weights remain local.

- Private run root `runs/room-improvement-SqJstbG1/`. Original evidence `runs/room-signal-UK0cyYhU/`. Plans `charter.md` and `research-plan.md` precede their respective experiments. `probes/variants.py` generated isolated patches `digital/diff.patch` and `turnonly/diff.patch`.
- `make app-build APP_BUILD_DIR="$RUN/static"` built Scout. `trial.mjs` records browser actions, screenshots, full request identity and pose traces. `lightnav-serve --model_path /model --task vlnce --backend hf` served the [pinned checkpoint](https://huggingface.co/LightOriginsHQ/LightNav-0.5/tree/1e850805d8a4512e06a01a2492b477ab88ff942c). The original `lightnav-ws-client` exercised three frames separately. The exact replay used the Scout adapter.
- `probes/paired.py`, `actions.py`, `heading.py` and `latency.py` retain protocol, gate, geometry and timing experiments. The first local test collection failed because the general fixture imported an unavailable Torch package. Rerunning the isolated velocity tests without that fixture passed 10 cases. The separate MuJoCo wrapper tests passed two cases. The real model ran on the remote GPU. NavFn passed two Willow tests and NetworkX passed six A* doctest examples. Neither a complete Habitat run nor a live ROS navigation stack was exercised.
- `world-origin/probes/frontier_probe.cpp`, `probes/paths.py`, `astar.py` and `corners.py` preserve both ROS and graph comparisons. `probes/ledger.py` rebuilds the ledger from the retained local inputs. `probes/stand_off.py` uses the pinned NetworkX checkout for the extra sensitivity record.
- The isolated simulator, QEMU and GPU sessions were stopped and their listeners checked. The mapping launcher exited 130 on deliberate termination. No physical PuppyPi test, hardware validation, training, deployment or room-completion result is implied.
