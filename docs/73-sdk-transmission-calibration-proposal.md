# SDK transmission calibration: proposed isolated profile

Date: 2026-11-17. **RESEARCHED / NOT APPROVED FOR INTEGRATION / NOT DEPLOYED.**

[Actual experiments, failures and figures](research/2026-11-17-sdk-geometry/report.md)
and [PDF](research/2026-11-17-sdk-geometry/report.pdf).

## Problem and contract

The previous four-parameter geometry fit fails its unchanged held-out maximum
gate: 4.774 mm > 2.5 mm. A controlled actual SDK/KDL study identifies a
deterministic motor-to-knee conversion discrepancy and separate SDK/board pulse
limits. Correct reference-space angles do not imply reachable requested poses.
The prior physical stepping-in-place problem remains unresolved.

The proposed change is a **new experimental conversion method**, requiring the
user's agreement under AGENTS.md before implementation. It does not change
the original SDK gait, robot-side board policy, official URDF geometry, control
authority, motion deadlines or physical acceptance requirements.

## Alternatives and recommendation

| Option | Actual available implementation | Result / missing evidence | Decision |
|---|---|---|---|
| Keep original cubic | Acquired manufacturer driver; already supported | Known folded-leg discrepancy; previous geometry gate FAIL | Preserve baseline and failure |
| Nonlinear motor-to-knee calibration | Original SciPy PCHIP; actual SDK samples; independent original IK reference | Component improvement; accepted-pulse saturation and physical quality still fail/unverified | Recommended isolated next experiment |
| Explicit closed-loop linkage | Original Gazebo SDF four-bar example parses | Actual PuppyPi pivot model, inertia/servo parameters and dynamics validation missing | Research option, not a drop-in official model |
| Use desired foot coordinates directly | Original geometric IK diagnostic can produce small errors | Bypasses actual SDK accepted actuator outputs | Reject as a supported replacement |

Keep vendor geometry unchanged for the recommended experiment. Do not scale
links or fit joint offsets to absorb errors in a nonlinear transmission map.
PCHIP is an established numerical algorithm; this calibration table is
project-owned, reference-derived and not a Hiwonder release or learned model.

## Execution boundary

![Current and proposed architecture](research/2026-11-17-sdk-geometry/05-proposed-boundary.png)

1. Actual unchanged ARM SDK executes the original selected callback under QEMU.
2. Original board policy receives actual SDK pulses, preserves rejection,
   clipping, previous target and per-servo source timestamps.
3. The existing SDK RPC response carries the accepted motor-angle vector as
   eight finite primitive floats, pulse-policy identity, sequence and existing
   source times. They are commanded targets, never measured physical joints.
4. The existing native x64 Gazebo bridge validates the profile/table identity
   and maps the four accepted knee motor angles with original SciPy. Hip mapping
   and explicit joint/frame order remain unchanged and checked.
5. Original vendor controllers/URDF and actual Gazebo physics/rendering execute.
   Measured simulator joint/body outcomes are recorded separately from targets.

No added network service, inference worker or GPU is required for interpolation.
Do not re-run IK from requested foot coordinates in this supported path. Do
not infer atomic eight-servo updates from independent original SDK writes.

## Source and calibration identity

Use actual native SciPy 1.3.3 for the current Python 3.8/Noetic candidate image,
subject to pinned package/image receipts and required rebuilding. A disposable
runtime test already matches host 1.15.3 outputs exactly on 323 inputs; its
_cubic.py hash matches the acquired 1.3.3 source. SciPy is currently absent from
the production image and no Dockerfile change has been made.

The new profile and table manifest must bind schema version, original SDK/driver/
board hashes, dof/servo parameters, vendor URDF hash, actual reference source
hash/license, sole/frame conventions, knot arrays, fit-input hashes, split and
diagnostic validation outputs. Reserve an explicit profile name at implementation;
do not reuse the identity of the original cubic or the failed geometry fit.
Separate configured method disclosure from per-run execution evidence.

The first table may only claim reference-derived planar calibration on the
acquired SDK configuration. Actual hardware measurements would require a new
table revision and disjoint validation. Changed servo offsets, assembly branch,
configuration or 3D operating envelope invalidate unqualified reuse.

## Capacity, timing and failure rules

- Load/validate the small immutable table before motion admission; no package
  install, file read, table fitting or source hashing inside a motion callback.
- Evaluate once per existing accepted-target delivery. Use the existing bounded
  RPC/lifecycle ownership; do not create a producer queue or catch-up replay.
- Preserve the 50 ms RPC deadline, 80 ms active actuator-source age bound and
  independent Stop/zero acknowledgement. Native microseconds do not qualify the
  complete deadline; measure p50/p95/max, misses and age through startup, hold,
  release, idle, restart and sustained load.
- A missing/mismatched dependency, table, profile or source identity fails
  startup. Non-finite/out-of-support input fails explicitly before publishing
  new joint commands. No extrapolation, implicit clamp, cubic fallback or old
  target relabeled as current success. Recovery must not restore held motion.
- Stop must remain available independently of a failed conversion or SDK RPC.
  Fault injection must demonstrate this before application trials.
- Keep requested pose, raw SDK angles/pulses, accepted pulses/angles, clipping
  counters and measured simulator response separate. An accepted target is not
  a physical servo feedback measurement.

## Acceptance stages; original failures remain visible

| Gate | Required evidence | Current state |
|---|---|---|
| Method/source fidelity | Same SDK/board output; original native SciPy called; table/profile bound; no desired-coordinate shortcut | Candidate component execution only |
| Conversion component | Frozen fit inputs; independent angle holdout, native/host comparison, domain/monotonic checks | Promising diagnostics; original 20-pose overlap disclosed |
| Complete SDK/pulse/geometry domain | All original requests; report clipping/rejection/unreachable cases; unchanged RMS <= 1 mm / max <= 2.5 mm | **FAIL**; accepted-pulse counterexample reaches 20.94 mm |
| Supported software integration | Existing entry point selects explicit new profile; actual RPC/bridge/controller path and dependency-removal failures | UNIMPLEMENTED |
| Timing and lifecycle | Sustained bounded source age/deadlines including initialization, release, Stop, disconnect/restart | UNRUN for candidate |
| Dynamics/locomotion | Signed held and post-release body travel, return posture, speed, yaw/translation; paired baseline and candidate | UNRUN for candidate |
| Physical validation | Original hardware baseline, measured signed travel and stopping, correct assembly/servo calibration | UNRUN; prior stepping-in-place FAIL |
| App/phone | Exact selected runtime identity; real phone control and visual evidence | UNRUN for candidate |

The measured 1.789 mm old-pose component maximum and 1.493 mm fresh-angle maximum
must never be presented as completion of the complete accepted-pulse gate.
At X=0, Z=-5 cm, the candidate actually worsens error to 5.788 mm; X=-4,
Z=-5 cm remains 20.938 mm. All requests stay in the report. A future operating
domain/gait revision needs a separate concrete proposal and user agreement;
do not silently remove 32 source-derived limited poses or lower gait clearance.

## Implementation sequence after approval

First add a source-bound immutable table/validator and explicit adapter profile,
preserving the original baseline. Carry accepted motor angles through the
existing protocol and call native original SciPy at the bridge boundary. Add
required-dependency/domain/source fault tests with independent Stop. Compare
genuine upstream interpolation and adapter output on paired actual SDK inputs.

Then exercise complete original-board output through actual Gazebo, including
limited poses, unchanged original gates and sustained lifecycle measurements.
Report a failed domain as FAIL even if the isolated component improves. Compare
signed body travel against the source-identical baseline before any live app
migration. Reuse the actual physical measurement preparation from document 72
when the robot becomes available; no simulated result guarantees physical travel.

Full nonlinear force/speed fidelity is a separate unresolved requirement.
The current SimpleTransmission/default RobotHWSim path does not establish it.
Acquire actual PuppyPi pivot/inertia/actuator data before proposing a closed-loop
model or torque transformation. No generic four-bar may be labeled the official
PuppyPi mechanism.

## Traceability record

User requirement: make simulation genuinely match the manufacturer and explain
the failed geometry fit. Current research entry points and artifacts are linked
in the report. Actual inputs are the backed-up SDK outputs and acquired vendor
URDF, not authored animation. Actual processing calls original SDK, board policy,
KDL, Stanford reference IK and SciPy. Outputs are component residuals, actual
pulse counterexamples and compatibility results. Supported new runtime entry
point, app behavior, candidate body-motion evidence and physical acceptance are
absent; the proposal does not fill those links with a claim of completion.
