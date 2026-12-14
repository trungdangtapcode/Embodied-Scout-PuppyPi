# PuppyPi documentation

Read current status and plans before using historical prototype claims in a
demonstration or report.

**Read first: [FATAL / CRITICAL / LETHAL capability-integrity review — OPEN / FAIL](review/2026-10-31-fatal-critical-lethal-capability-integrity.md).**
This is a mandatory correction to prior capability reporting. It audits actual
code, simulator shortcuts, missing AI/research integration and the no-fallback
acceptance rule. Documentation completion does not close the incident.

For a visual app tour, start with the
[eight-screenshot walkthrough](14-mobile-console-gallery.md), then the
[placement, evidence and control figures](13-mobile-console.md). Screenshots are
versioned in this repository and show the synthetic application, not hardware
validation.

For a first read, open [12 Deployment map](12-deployment-map.md): an annotated
SVG/PNG overview, environment nesting, file-to-machine table, data-flow sequence,
and the current limits of the robot/phone adapters. It explains host versus Pi,
Python versus native code, and venv versus Docker/ROS before the research plans.

## Current project direction

| Document | Purpose |
| --- | --- |
| [00 Project status](00-project-status.md) | Implemented behavior, evidence boundaries, hardware assumptions |
| [06 Feature roadmap](06-feature-roadmap.md) | 40 feature entries with status, dependencies, priorities, and demo criteria |
| [07 Research program](07-research-program.md) | Five tracks, hypotheses, related work, baselines, evaluation |
| [08 Shared architecture](08-system-evolution.md) | Reuse register, boundaries, proposed records and integration order |
| [09 Demo acceptance](09-demo-acceptance.md) | Scenarios and proposed experiment/evidence manifests |
| [10 Operator workflows](10-operator-workflows.md) | Implemented persistent library, history, annotation-driven inspection and report export |
| [11 Phone Observer research](11-phone-observer-research.md) | Fixed-phone external view, verified sources/code, ego/exo baselines and adjustable 16-week schedule |
| [12 Deployment map](12-deployment-map.md) | Visual host/Pi/firmware placement, Python/native runtimes, Docker/ROS boundaries and actual protocol |
| [13 Mobile field console](13-mobile-console.md) | Preact PWA, FastAPI host, Pi relay, run commands, operator workflows and control/evidence limits |
| [14 Screenshot walkthrough](14-mobile-console-gallery.md) | Eight actual phone/desktop captures, annotated operator flows and capture provenance |
| [15 Next-feature research](15-next-feature-research.md) | Verified reuse candidates, six prioritized extensions, one main research hypothesis and a 16-week sequence |
| [16 Room Patrol proposal](16-room-patrol-world-model-proposal.md) | Five-layer room model, bounded patrol, verified scene-graph/mapping work, sensor choices and paired evaluation |
| [17 Deep room-inspection research](17-deep-research-active-room-inspection.md) | Twelve-work prior-art audit, source-release checks, joint change/source-diagnosis proposal, visual experiment and strong baselines |
| [18 Skill-based deep research](18-deep-research-room-intelligence.md) | 27-source evidence-tracked review, temporal observability, counterfactual-history benchmark and acquisition proposal; [HTML](research/2026-10-31-deep-room/report.html), [19-page PDF](research/2026-10-31-deep-room/report.pdf), [validation](research/2026-10-31-deep-room/validation.md) |
| [19 Application delivery](19-application-delivery-plan.md) | Implemented Room memory, evidence queries and visual review; application-first monitoring, perception, phone and patrol sequence |
| [20 Executed upstream validation](20-room-memory-upstream-validation.md) | Mind Palace + GPT-4o/GPT-6 Luna component replays, actual outputs/reproducer, failed reference benchmark and ReMEmbR profile; no app integration claim |
| [21 Mind Palace fix proposal](21-mind-palace-integration-fix-proposal.md) | Source-backed contract defects, reproduced offline probes, tested Huey worker mechanism and accepted historical design; implementation/evidence in document 22 |
| [22 Recorded-memory app](22-mind-palace-app.md) | Actual pinned Mind Palace worker/API/UI integration, scoped synthetic model evidence and remaining gates |
| [23 Mobile runtime proposal](23-mobile-runtime-decision.md) | Historical PWA/Capacitor/native proposal; updated with APK build evidence and open device gates |
| [24 Executed visual inspection](24-yoloe-vision.md) | Actual YOLOE/DINOv2/ByteTrack recorded-window profile, provenance and unresolved identity quality |
| [25 Visual identity proposal](25-visual-identity-fix-proposal.md) | Historical accepted dual-model revision and scoped execution evidence |
| [26 Interactive target tracking](26-interactive-target-tracking.md) | Proposed point/box → SAM 2.1 → Cutie live sessions; ten-repository audit, application contracts, failure/recovery gates and [design figures](research/2026-11-02-interactive-tracking/design-figures.pdf); not implemented |
| [Executed SAM/Cutie component probe](research/2026-11-02-tracking-execution/report.md) | Actual CPU initialization/propagation, measured 4.05 compute-step FPS, CUDA VRAM failure and real output figures; no app/live acceptance claim |
| [Current code-integrity audit](review/2026-11-01-code-integrity-audit.md) | Silent substitutes, scripted labels, custom-method disclosures, source-call probe and explicit unresolved gaps |
| [Contributor guide](../CONTRIBUTING.md) | Setup, checks, commit conventions, review and evidence workflow |
| [Agent instructions](../AGENTS.md) | Repository-specific instructions for coding agents |
| [2026-12-13 handoff](handoffs/2026-12-13-handoff.md) | Full context: ARTDECO 3DGS architecture, 18 test scenarios, fullscreen/SDK fixes, and live cluster state |
| [2026-12-11 handoff](handoffs/2026-12-11-handoff.md) | Drive latency verification, physical PuppyPi retest, and LightNav preview limits |
| [3DGS world-model selection](81-3dgs-world-model-selection.md) | Camera provenance measurement and candidate 3DGS selection for PuppyPi |
| [Unified 3DGS design](82-unified-world-3dgs-design.md) | Shared World frame, coarse-to-fine alignment, checkpoints, and multi-agent contract |
| [Physical readiness & nav grid](83-world-model-physical-readiness-and-nav-research.md) | `IsotropicRectifier`, blur gate, `NavGrid` frontiers, GPU `sm_120` kernels, and 4-phase run |
| [3DGS operator architecture & fixes](84-world-model-operator-architecture-and-fixes.md) | Cyan vs. Target markers, 2D/3DGS/Fullscreen UI, streaming `FPS`/single-frame input, and live fixes |
| [3DGS operator test scenarios](85-world-model-test-scenarios-and-execution.md) | 18 behavioral test scenarios (Groups A–G) and live Gazebo/Blackwell execution records |
| [Walking maps and network tests](86-physical-world-mapping.md) | Raw camera calibration, packaged ROS replay, Gazebo, impaired links and the outstanding physical walk |
| [Exploration settings](87-exploration-settings.md) | Editing per-robot VLA limits, mapping cadence, plan-only preferences and the Gazebo browser run |
| [2026-12-14 handoff](handoffs/2026-12-14-handoff.md) | Operator settings, test evidence and remaining exploration work |
| [Simulation calibration](72-simulation-calibration.md) | Original SDK pulse policy, source camera model and offline measurement/fit tools; geometry/physical gates remain open |
| [SDK transmission calibration proposal](73-sdk-transmission-calibration-proposal.md) | Actual conversion/saturation diagnostics, original SciPy candidate, figures/PDF; not integrated or physically qualified |
| [2026-11-16 handoff](handoffs/2026-11-16-handoff.md) | Claude continuation, measured SDK/Gazebo results, failures and next physical-data requirements |
| [2026-10-31 handoff](handoffs/2026-10-31-handoff.md) | Repository bootstrap, verification, and next implementation steps |

## Navigation policy research

- [15 December handoff](handoffs/2026-12-15-handoff.md)
- [LightNav and room exploration](research/2026-12-15-room-navigation-study/report.md)
  · [Four-page PDF](research/2026-12-15-room-navigation-study/brief.pdf)
  · [Measurements](research/2026-12-15-room-navigation-study/evidence.json)
- [Original Gazebo mission and rejected command](research/2026-12-15-room-signal/report.md)
- [Experiment inputs, results, protocols and source revisions](research/2026-12-15-evidence/README.md)

- [Released alternatives to VLX-Go for Scout](research/2026-12-08-vla-replacement/report.md)
- [VLX-Go input/output and Blackwell reproducibility audit](research/2026-12-07-vlx-go-io-audit/report.md)
- [OmniVLA-edge offline CPU execution](research/2026-12-07-omnivla-edge-trial/report.md)
- [Grounded navigation policy comparison and experiment plan](research/2026-12-07-navigation-policy-research/report.md)

## Historical baseline

Documents 01–05 and the original handoff are preserved source material. Their
claims must be read alongside [current evidence status](00-project-status.md).

| Document | Original subject |
| --- | --- |
| [01 Open-source stack](01-sota-and-open-source-stack.md) | Candidate papers and repositories |
| [02 Driver audit](02-deployment-and-hiwonder-driver-audit.md) | Vendor driver findings and deployment assumptions |
| [03 Algorithms and ablation](03-algorithms-and-ablation-plan.md) | Initial memory, planning, verifier and FSM formulations |
| [04 Experimental results](04-experimental-results.md) | Historical synthetic benchmark and visualizations |
| [05 Hardware guide](05-hardware-ros2-sim2real-guide.md) | Proposed robot/host boundary and ROS 2 integration |
| [2026-10-30 handoff](handoffs/2026-10-30-handoff.md) | Original session snapshot and continuation steps |

Use `docs/handoffs/YYYY-MM-DD-handoff.md` for new handoffs. Record actual tests,
remaining work, assumptions, and the next concrete implementation step.

- [37 Android APK](37-android-apk.md): local setup/build, signing, enter-server-later runtime, native boundaries and actual verification.

- [39 WebRTC research and decision](39-webrtc-research-and-decision.md): executed original CPU components, deployment figure, frame-identity/Capture contracts and open phone gates.
