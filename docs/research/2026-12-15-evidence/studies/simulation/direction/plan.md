# Original SDK / Gazebo direction diagnosis

Date: 2026-11-13. Research and isolated diagnostic execution only.

Requirement: positive Forward must yield positive camera/body-forward travel;
zero requested yaw must not be accepted solely because displacement is nonzero.
Original public failure and its incorrect magnitude-only gate remain preserved.

No production algorithm, source mapping, physics, gains, friction, timing,
command sign or live session is changed during diagnosis. No GPU, paid API,
physical robot or shared-session actuation is used. Diagnostic variants must be
explicitly labeled and cannot qualify deployment.

Hypotheses and discriminating observations:

1. Wrong command, sign, frame or joint order: trace admitted Forward, original
   callback, SDK coordinates, original conversion and configured ROS controllers.
   Compare source hashes and actual expanded URDF forward kinematics.
2. Simulator actuator lag / saturation: record original controller state
   (target, position, error, velocity, effort), joint feedback and body/foot states
   on a separate SDK/Gazebo instance. Measure errors by stance and swing phase.
3. Contact / slip: compare intended and measured foot height, ground-relative
   foot velocity and body progress. Absent contact forces must stay unknown.
4. Gait / publication / startup mismatch: compare original source settings,
   cadence and full-driver behavior. Only separately identified experimental
   changes may be used to test a hypothesis.
5. Emulation scheduling: record wall/sim progress and SDK request service time;
   do not infer a QEMU numerical defect from poor locomotion alone.

Bounded capture: no more than 60 seconds per dataset, 100 Hz/sample stream,
100000 records total, JSONL output; no replay to a motion channel. Owned diagnostic
containers have exact recorded names, CPU/memory caps, separate ports and finally
cleanup. Live current app and its containers remain untouched.

Report observed facts separately from proposed causes and counterfactuals.
Require direct measured direction, yaw and post-release motion in results.
