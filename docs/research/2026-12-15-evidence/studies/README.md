# Earlier experiment records

The [manifest](manifest.json) maps these 181 files to 38 local run directories.
Start with the report for context, then inspect the corresponding measurements
and historical script. Paths in frozen scripts refer to the original lab layout.
Use the current [experiment guide](../../../../scripts/experiments/README.md)
for supported commands. No archived program is executed by the verifier.

## Simulation and the controller

| Question | Record |
| --- | --- |
| What changed when testing the SDK? | [Vendor comparison](simulation/vendor/paired-worker-result.json), [acceptance record](simulation/vendor/app-acceptance.json), [original diagnostics](simulation/vendor/) |
| Why did the body drift? | [Report](../../2026-11-13-sdk-direction/report.md), [plan](simulation/direction/plan.md), [study summary](simulation/direction/study-summary.json), [foot analysis](simulation/direction/analyze_feet.py) |
| How was joystick behavior measured? | [Envelope](../../2026-11-13-vendor-joystick-envelope/report.md), [results](simulation/joystick/summary.json), [motion matrix](simulation/motion/motion_matrix.py) |
| What was tested for geometry? | [Report](../../2026-11-17-sdk-geometry/report.md), [plan](simulation/geometry/protocol/plan.md), [probe](simulation/geometry/probe/sdk_probe.py), [residuals](simulation/geometry/analysis/residuals.json), [fresh validation](simulation/geometry/protocol/fresh-validation.json) |

The [earlier Gazebo probes](simulation/gazebo/) used a different control path.
Simulated displacement, actuator output and physical travel are distinct.

## Perception, memory and navigation

| Study | Starting points |
| --- | --- |
| Checkpoints and interfaces | [Resource study](../../2026-11-06-follow-resources/report.md), [asset receipts](navigation/checkpoint-receipts/), [interface inspection](navigation/interfaces/ast-interface-inspection.json), [target following](navigation/follow/) |
| Policy diagnostics | [Reproduction](navigation/reproduction/summary.json), [attention](navigation/reproduction/attention-result.json), [LightNav](navigation/lightnav/results.json), [absent targets](navigation/absence/), [region inputs](navigation/region/result.json) |
| Region selection and comparison | [SAM](vision/refinement/sam-probe.json), [GrabCut](vision/refinement/grabcut-probe.json), [matching probes](vision/matching/), [recognition](vision/recognition/) |
| Tracking | [Startup](tracking/bootstrap/probe.json), [source identity](tracking/identity/duplicate-frame-fix-contract.json), [presentation](tracking/presentation/), [thread comparison](tracking/threads/comparison.json), [partial cadence comparison](tracking/cadence/partial-comparison.json) |
| Recorded memory | [Paired evaluation](memory/session/paired-evaluation.json), [active cancellation](memory/session/active-cancellation.json) |

The export replaces request and control identifiers in four records with
consistent aliases and removes two temporary video URLs. The original file
hashes remain in the manifest. Source receipts identify material inspected
at the time. They do not prove a model ran. An interrupted run remains
incomplete, and the archive adds no new physical or GPU trial.
