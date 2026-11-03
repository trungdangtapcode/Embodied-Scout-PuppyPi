# Approved implementation experiment: direct anchor-to-latest

User requested the general lifecycle rule in AGENTS, then implementation of the
previously explained proposal. No change to SAM/Cutie source, weights, resolution,
precision or preprocessing. No paid API or GPU. Native Gazebo RGB for app tests.

Version 2 remains interpretable; default version 2 is not silently upgraded.
Version 3 requires explicit experimental initial-gap configuration. Freeze this
run at initial gap 4 s (an experiment from the prior research grid, NOT a quality
certificate), steady capture gap 0.6 s, result age 1 s, original 5 Hz offer ceiling.
No later threshold tuning to hide failures. The 5 FPS/held-out quality gate remains
open. Missing required configuration/source/checkpoints fails explicitly.

V3 model inbox from pin onward: immutable anchor + <=1 replaceable future input.
One model call in flight. Phases seed -> handoff -> live -> closed. Seed belongs to
its original image/mask; it is initialization evidence, never a live tracking result.
Handoff consumes newest actual input, once, within the explicit initial envelope;
no historical catch-up, automatic reselection or implicit fallback. Every live
input/output obeys existing temporal bounds. Local elapsed deadlines use monotonic
clocks. Publication checks generation, expiry and source freshness after slow work.

Acceptance: pin/preview/approve/seed/handoff through actual app; source/mask pairing;
bounded pending work under overload from startup onward; explicit initial-gap,
late-result, cancellation/restart, source/config failure tests; old v2 behavior
and interpretation retained. Attempt >=5 minute native run, with all failures
preserved, separate from stress runs. Run default check/test/build and app checks.
No claims of physical/held-out mask/identity quality from scheduling success.
