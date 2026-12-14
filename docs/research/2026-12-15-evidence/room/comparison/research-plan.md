# Research revision requested before product changes

The user requests research and a proposal for joystick conversion and room
exploration. Production policy, UI, selection, map publication and safety limits
remain unchanged. Test-only analysis runs under this ignored directory.

## Measurements defined before comparison

- Reproduce the saved straight text and input through the GPU model and preserve
  its reply. Compare the public author Habitat velocity conversion, LightNav
  MPC and the existing Scout heuristic in their own units. Compare existing
  Scout, Hiwonder digital-axis projection and yaw-only projection on exactly
  the archived predictions. Measure interface validity separate from semantic
  correctness. Use the actual joystick code for the axis oracle. Echo original
  frames and separate failure, stop, release and nonzero cases.
- Compare the same camera and text with a fresh reset per image versus a single
  session. Distinguish the recorded sparse series from any 10 Hz series.
  Replay is open-loop. Record frame times, hashes, session reset, step, stop,
  sign and scale, and service times. A different output does not establish
  which path is better. Verify handling of the puppy body limits using a
  separate reset, do not pretend a default embodiment is PuppyPi.
- In a fresh, isolated Gazebo launch, use the supported joystick profile and
  Playwright UI to check operator input, the counterexample and consequences
  of joystick primitives using accepted commands and settled robot poses. No
  live user session or hardware. Any projection replay will be diagnostic,
  not a change to supported motion or a real autonomous walk.
- On both actual ARTDECO grids, test the displayed targets against free cells,
  original cluster membership, obstacle inflation and a path from the tracked
  cell at full precision. Separate nominal map units and estimated metric
  scale. Check topology including disconnected / no seed cases and compare
  reachable adjacent free cells with group centroids. Investigate what makes
  a physically testable finish, how to record area and how to avoid counting
  tracking loss, timeout or limits as success.
- No parameter, controller or exploration approach is approved by this study.
  Keep results, timing mismatches, failures and any unrun gates with the
  proposal. Chamber truth is only for evaluation, never a navigation input.

Preserved dual1/both1 as a second baseline. Only the launcher imported the variant, not its supervisor and operator child. No research conversion ran there. Require the serving PID and conversion event before counting any research branch.

## Follow-up from the first 3-call trials

The 3-call run distance depends on inference time. Add a duration-matched
comparison in four fresh instances, counterbalanced yaw, digital, digital, yaw.
Click the independent global STOP after 1.45 seconds from the first positive
host velocity sample. Record actual accepted interval, Stop/settle, signed
travel, any later nonzero and active state. Do not claim this is a simulated
reference horizon, a held-to-limit run or proof of speed quality.

## Transport diagnosis before choosing a trajectory controller

After the last trial, use the same 10 distinct recorded RGB inputs and same
straight instruction, alternating first transport. Compare the current
open-login-reset-next-close path to one logged-in socket with reset-next on
each input. Require literal equality of all 10 poses, stop and raw action
tokens per pair before calling timing results comparable. Count wall times
at or above the released one-second horizon, including one-time login cost
separately. No actuator or history attached. Measure a third strategy on a
separate connection to estimate the ability to keep up with a 10 Hz source,
buffering real consecutive frames and querying at 2 Hz. The third strategy
changes inputs and its semantic outputs cannot be pooled with the first two.

## Timed stream alternative

Repeat the same 64-frame recorded sequence with source-clock relative pacing,
explicit reset per session, one sender, one receiver, in order, 3 trials. At
most six unacknowledged source frames and 1 s from scheduled source time per
reply. On saturation, >50 ms admission slip, source mismatch, disconnect,
or expired reply abort the episode, retaining the failure. No loss, retry,
model changes, control commands or implicit catch-up. Verify every response
including all 13 prompted predictions against the prior sequential run. Record
wall delays from scheduled input and actual send separately. Excludes live
camera age and motion, and measures throughput only for this precise clip.

All three trials through the forwarding tunnel aborted on saturation (source
15, 7, 10) and remain FAIL. Localize by running the same paced code in the
already pinned GPU container, using the identical preloaded clip and same
reference. Count processing from first scheduled frame only. Remote preload
does not demonstrate live camera ingress or full client-stream viability.

## Transfer check on all eight new maps

Retain the original two maps as the primary cases. Apply the same diagnostic
to all eight fresh paused ARTDECO grids in this one room, including the failed
launch variant and both control failures. Count by snapshot, no independence
assumption. Use the real x/z origin (and scaled origin in the sensitivity run)
and NavFn's ROS cost policy with unknown blocked. Check the first/last cell
and dense raster samples along the returned polylines, including the segment
from the supplied start. Count emitted paths, free-cell paths and usable
destinations separately. If initial seed is blocked, record that case.

## Lossless transport A/B

The preloaded GPU test succeeded three times while the forwarded version
saturated three times. Repeat interleaved with and without WebSocket deflate
using the same bytes, replay and failure gates, to avoid assigning causality
to compression or a particular network hop without evidence. Test one extra
diagnostic stream through an SSH pipe using raw JPEG payloads in order to a
relay inside the isolated GPU worker. The relay forwards exactly the original
input to LightNav locally over its official WebSocket. Count full transfers
and return elapsed time on the local side. Never send a control. Changing
compression or using a bridge is diagnostic and not a product selection.

## Routing counterexample and comparison

Keep the failing NavFn paths. In the primary map, 8/9 positive paths to the
proposed free goals crossed at least one excluded raster cell. Test genuine
NetworkX 3.5 A* on exactly the same endpoints and the identical free cells,
4-neighbor unit edges, Euclidean admissible heuristic and no smoothing.
Retain start/target identity, failures, path samples, cell length and turns.
No rearrangement, snapping or reassignment if the graph cannot reach a goal.
Check against a separate connected-component and unweighted shortest length
calculation. A second sensitivity check erodes known free space by the
nominal disc including unknown to see what a non-point footprint can support.
This does not promote any route to drivable, validate map scale or test
the execution controller. Never feed ground truth to the planner.

## Corner contact refinement

The failure at (105,58) on the first original path lies on a diagonal
(105,57) to (104,58). Keep the original dense half-up raster result and
separate true cell-interior crossings from corner-only contact. Use exact
segment vs closed-unit-square intersection on the exported NavFn polylines
and repeat with a 1e-7 cell inset. Record conservative contact as the strict
condition for both methods. Do not report a vertex tie as crossing a cell's
interior, a wall collision or evidence of a physical obstacle.

## Negative terminal coordinate and command validity

On the real 'Turn right in place.' snapshot the terminal forward coordinate
is negative, but the curve starts with a right rotation. Check every relative
segment against its start, midpoint and end heading for both negative
commands. Record signed body-axis increments as a geometric diagnostic only.
Compare the native first command of the authors' MPC initialized at rest
with configured maximum magnitudes 0.25 m/s and pi/9 rad/s; test passing
its normalized first output through the original joystick's discrete axes.
On every non-stop packet use a fresh controller reset and retain errors.
Keep STOP disjoint. This is another unapproved diagnostic, not MPC execution
in the app or a valid tracking study. Report lost turns and forward-to-turn
disagreement rather than inferring that legal commands are successful.

## Camera and observation position sensitivity

A 2-D camera cell is an imperfect body seed. Before proposing a viewpoint,
repeat the footprint test on the mapped camera and on a level-body estimate
of the ground projection of base_link, using the vendor URDF and the configured
Gazebo lens offset. Use the same simulator geometry as a sensitivity assumption
on the two older grids. Do not interpret a shifted seed as ground truth. Use
both nominal units and estimated scales. Keep every invalid seed. For all
previously recorded upstream adjacent candidates check whether a full-disc
4-connected route exists to a known center with a clear grid ray to the
candidate. Use 0.3, 0.6 and 1.0 m as nested diagnostic ranges, a 0.14 m
minimum, and report camera and candidate geometry separately. Test the exact
grid ray against closed unknown or inflated cells, keeping the eroded center
mask for routes. No claim of 3-D visibility, actual observation gain, controller
feasibility or estimated room coverage. This is offline sensitivity analysis,
no change to the selected method or runtime.
