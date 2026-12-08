# LightNav-0.5 from WebSocket prediction to velocity

**The waypoint and simulator command use different ranges.** The signed
waypoint survived the official WebSocket client parser and body-to-world
projection. Two upstream controllers then suppressed reverse linear
motion for a negative-path diagnostic. The new language probes separately
failed to produce a backward step before either controller ran.

## GPU run through the author's server

`lightnav-serve` from source revision
`56fceb8ee07b0cdbc46230719829bf0813a7fe33` ran the original BF16
checkpoint revision `1e850805d8a4512e06a01a2492b477ab88ff942c` on the
remote RTX PRO 6000 Blackwell reached through SSH port 2222. The server
listener was confined to loopback inside one network-isolated Docker
container. The harness sent original `login`, `reset` and `next` messages
and used the actual server responses. For the 64-observation cases, the
first 63 images were buffered without inference. The last observation
carried the instruction. The one-observation case used the same final
frame. Inputs came from the earlier 10 Hz Gazebo capture and the EdgeTAM
person clip. [Author protocol](https://github.com/lightorigins/LightNav-0.5/blob/56fceb8ee07b0cdbc46230719829bf0813a7fe33/docs/PROTOCOL.md),
[capture provenance](../2026-12-08-lightnav05-video-context/report.md).

Twenty-four predictions completed across the navigation and tracking
profiles. There were 12 reverse-related predictions and 12 forward,
turn and stop controls. The original demo client parsed all waypoint
arrays without changing their values. Upstream `diff_from_abs` detected
zero backward body-frame steps in all 12 reverse-related predictions.

## Exact VLA inputs and outputs shown in the Gazebo figure

LightNav-0.5 is a vision-language-action model for navigation. RGB camera
frames supply vision, `data.instruction` supplies the language command,
and the model generates action tokens for the planned motion. The
checkpoint's residual vector quantization (RVQ) decoder turns those tokens
into future robot poses. The upstream demo passes the poses to its MPC
for velocity control. [Author model interface](https://github.com/lightorigins/LightNav-0.5/blob/56fceb8ee07b0cdbc46230719829bf0813a7fe33/docs/GETTING_STARTED.md).

| Figure series | Exact `data.instruction` | RGB observations in the server session | Predicted tenth waypoint |
| --- | --- | --- | --- |
| Blue | `Move straight forward. Do not turn.` | Final Gazebo frame only | 108.73 cm forward, 39.78 cm left, yaw +14.68° |
| Orange | `Move straight backward. Do not turn.` | Same final frame only | x/y both zero, yaw −149.15° |
| Green | `Move straight backward. Do not turn.` | 64 successive Gazebo frames, including the identical final frame | x/y/yaw all zero, `stop=true` |

All three calls used `--task vlnce` with `camera=pinhole`. They inherited the
checkpoint's `point_turn` body prior with radius 0.18 m, height 0.88 m,
maximum linear speed 1.52 m/s, and maximum yaw rate 3.142 rad/s. These are
the model's configured body values. The test supplied no PuppyPi-specific
calibration, depth, IMU, map, box, or mask.

The first two calls sent one `next` request after `reset`. The green call
sent 63 `next` requests with an empty instruction to buffer earlier frames,
then sent the query on the 64th request. The frames came from the 10 Hz
Gazebo recording. The PNG bytes of the final input were identical in all
three calls. `data.actions.step` in the response was 1, 1, and 64.

![Original Gazebo input, ten waypoint positions and headings for forward and reverse commands](gazebo-waypoints.png)

The plots use `data.actions.actions` from the WebSocket response. Its ten
rows are cumulative `[forward_m, lateral_m, yaw_rad]` poses in the robot
frame at the final image. Positive lateral means left and positive yaw
means counterclockwise. With `data.waypoint_dt_s = 0.1`, row 0 is the pose
at 0.1 s and row 9 is the pose at 1.0 s. For the orange query the first
row is `[0.0, 0.0, -0.3198118507862091]`. The position stays at the
origin across all ten rows while the heading changes. The figure converts
metres to centimetres and radians to degrees. [All three raw waypoint arrays](gazebo-waypoints.json).

## Additional reverse probes

| Native navigation query and input | Waypoint result |
| --- | --- |
| Move straight backward. Do not turn. (one Gazebo frame) | Pure right turn, end yaw −149.2°, zero translation |
| Same query (64 Gazebo frames) | `stop=true`, ten zero waypoints |
| The table ahead is too close. Back away slowly while keeping it directly in front of you. (64 Gazebo frames) | Moved 1.517 m forward in the proposal |
| The person in the green hoodie is too close. Back away from them without turning. (one real video frame) | End x = −4.65 cm in the starting frame, but all local forward steps positive |
| Same person query (64 video frames) | `apos_state=stop`, `stop=false`, x/y zero and first yaw −7.14° |

The one-frame person trajectory first turns left and then moves along its
new heading. The endpoint is behind the initial x origin by 4.65 cm.
All ten longitudinal components in the heading at each step remain
positive. A negative endpoint alone would incorrectly count this turn
and forward motion as reverse.

![The model has a negative endpoint x while remaining forward at every step](negative-endpoint.png)

The 64-observation person case illustrates a separate ambiguity. The
affordance prefix emits `<pstop>`, while the trajectory code decodes to
nonzero yaw. The author's WebSocket response publishes the prefix as
`pointing.apos_state` and the motion decision as `stop`. The MuJoCo demo
branches on the trajectory flag and passes the yaw path to the MPC.
[Demo Stop handling](https://github.com/lightorigins/LightNav-0.5/blob/56fceb8ee07b0cdbc46230719829bf0813a7fe33/mujoco_demo/vln_mujoco/server.py#L473-L505).

## Where reverse is suppressed

The author code was exercised on CPU using the published Habitat velocity
converter and the original MuJoCo demo CasADi/IPOPT controller. The
diagnostic input was the earlier decoder-only path from code tuple
`[105, 0, 0]`. Its first waypoint requests **−12.71 cm in 0.1 s**.
This is a sign control, with no model claim attached to its selection.

| Stage | Observed result |
| --- | --- |
| Official demo parser and body-to-world projection at 90° heading | Negative local x became −12.71 cm on world y |
| Habitat R2R velocity converter | Normalized linear command −1.0. With the R2R range `[0.0, 2.5] m/s`, this maps to **0 m/s** |
| Original MuJoCo demo auto-navigation MPC | First linear command **0 m/s**, with +0.0318 rad/s yaw. The solver explicitly bounds linear speed to `[0, v_max]` |

The wire waypoint values are cumulative positions in metres and yaw in
radians. The Habitat action is a normalized control in `[-1, 1]`. Its
configured physical range and the MuJoCo MPC constrain reverse at the
control layer. The decoder itself can retain signed translation.
[Habitat converter](https://github.com/lightorigins/LightNav-0.5/blob/56fceb8ee07b0cdbc46230719829bf0813a7fe33/src/lightnav/velocity.py),
[R2R velocity limits](https://github.com/lightorigins/LightNav-0.5/blob/56fceb8ee07b0cdbc46230719829bf0813a7fe33/habitat_server/configs/vlnce_r2r.yaml#L32-L40),
[MuJoCo MPC constraint](https://github.com/lightorigins/LightNav-0.5/blob/56fceb8ee07b0cdbc46230719829bf0813a7fe33/mujoco_demo/vln_mujoco/mpc.py#L207-L210).

The release's reported navigation benchmarks do not provide a separate
straight-reverse metric. The public benchmark configuration establishes an
execution limit for that benchmark, with no conclusion here about the
composition of the checkpoint's full training set.
[Light Origins release and task breakdown](https://www.lightorigins.com/en/blog/lightnav-0.5).

## Evidence and scope

[Evidence](evidence.json) records the original response, calculated body
steps and actual original controller outputs. The solver consumed waypoint
arrays without running a physics world. There was no physical or simulated
actuator command and no change to a Scout runtime. The one-off GPU
container and its internal WebSocket listener were removed at exit.
The raw log, execution scripts and saved release page are in
`runs/lightnav05-wire-audit/`.
