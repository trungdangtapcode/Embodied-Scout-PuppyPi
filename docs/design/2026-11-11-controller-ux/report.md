# DJI Fly and QGroundControl Fly View
## UX/UI study for the PuppyPi operator console

Research date · 11 November 2026

The [PDF edition](report.pdf) includes every section and figure in this report.

This study examines how two vehicle interfaces keep the operator oriented while viewing a camera, changing tools, capturing evidence and supervising an action. It connects published interface examples to the actual PuppyPi console and identifies the next design changes worth validating.

![DJI Fly camera interface from the Mavic 3 manual](figures/dji-camera-overview.png)

*DJI Fly, Mavic 3 User Manual v2.0, printed page 61. Published screenshot with the manual's callouts.*

![QGroundControl published video interface](figures/qgc-video-foreground.jpg)

*QGroundControl documentation snapshot at release v5.0.8. The example shows an underwater video source and a disconnected vehicle status.*

The proposed direction is a camera workspace with compact action controls, persistent task feedback and evidence review that the operator opens deliberately.

<!-- pagebreak -->

## Scope, sources and interpretation

The study covers DJI Fly as documented for the original Mavic 3 and QGroundControl Fly View in the v5.0 documentation family. The acquisition includes 20 vendor/project images and two retained PuppyPi screenshots. The full report includes those images, their sources and the practical interpretation of each interaction.

| Evidence | Exact boundary |
|---|---|
| DJI manual | Official Mavic 3 User Manual v2.0, downloaded from DJI. Images are cropped renders of the relevant published screen regions. |
| DJI diagnostic image | Official support article about live-view problems. Its embedded image does not identify an app version. |
| QGroundControl | Original documentation and assets from tag v5.0.8, commit `e0816c957602789200ae5ba0af45217f0f2f1db4`. |
| QGC implementation inspection | Original `FlyView.qml`, `FlyViewVideo.qml` and `GuidedActionConfirm.qml` from that same checkout. |
| PuppyPi | Existing Chromium captures from 11 November 2026, with native Gazebo RGB and the experimental INT8 worker. |
| UX assessment | Author analysis of information hierarchy, discoverability and task transitions. Physical usability and preference remain untested. |

Published QGC screenshots include older visual treatments and different vehicle types. A source tag identifies the documentation checkout. It does not establish the capture date or exact runtime build of every embedded screenshot.

The documentary walkthrough supports inspection of layout and documented actions. It does not measure finger reach, outdoor readability, gesture reliability or interaction latency on a physical DJI/QGC controller.

Raw PDFs, source checkout identities, screenshot crops and SHA-256 hashes are retained under `runs/2026-11-11-controller-ux/`. This report uses English in accordance with repository conventions.

**Reading the analysis.** “Observed” describes what is visible or explicitly documented. “Assessment” gives the design interpretation. PuppyPi proposals are future acceptance targets.

<!-- pagebreak -->

## DJI Fly — entering the camera workspace

![DJI Fly home screen](figures/dji-home.png)

*Figure 1. DJI Mavic 3 User Manual v2.0, PDF page 61 / printed page 60. Published home screen.*

![DJI Fly main camera screen](figures/dji-camera-overview.png)

*Figure 2. Same manual, PDF page 62 / printed page 61. Published camera overview with numbered callouts.*

**Observed.** The manual separates Home and Camera View. Camera View places system status above the image, capture controls at the right and telemetry below. [DJI manual](https://dl.djicdn.com/downloads/DJI_Mavic_3/DJI_Mavic_3_User_Manual_v2.0_EN.pdf#page=62)

**Assessment.** The camera view establishes one dominant visual field. Repeated controls sit near the perimeter, helping the operator maintain a spatial expectation of where to look next. Information density is high, but the image remains the organizing surface.

A new operator must learn small symbols and abbreviations. Compact chrome helps visibility once learned, while increasing the value of clear labels during setup and unusual states.

**PuppyPi implication.** Connect to the host, then enter a live camera workspace. Place task selection and occasional setup behind deliberate controls. Keep a clearly identified capture action close to the viewport.

<!-- pagebreak -->

## DJI Fly — selecting a subject and supervising a task

![DJI subject selection and task start controls](figures/dji-focustrack-selection.png)

*Figure 3. DJI manual, PDF page 25 / printed page 24. Published subject selection and task controls.*

![DJI direction controls over camera](figures/dji-focustrack-direction.png)

*Figure 4. Same page. Published direction control overlay. The source screenshot contains legacy UI labels.*

**Observed.** The documented flow uses a selection region, a task choice and an explicit start action. A directional overlay changes the following configuration. [DJI manual](https://dl.djicdn.com/downloads/DJI_Mavic_3/DJI_Mavic_3_User_Manual_v2.0_EN.pdf#page=25)

**Assessment.** Selection, configuration and execution are distinct states. The operator can inspect the intended subject before initiating movement. The temporary direction overlay keeps configuration near the selected subject, at the cost of covering part of the image.

The transferable idea is the visible relationship between intention and state. A selection should remain identifiable after configuration panels change. Cancellation should be reachable in the same workspace.

**PuppyPi implication.** A selected region, a natural-language query and a predicted path need their own visible identity. The current MiniCPM input is text plus RGB. Its released interface has no native selected-mask input, so a mask cannot be presented as a bound navigation target. [Project input audit](../../62-target-prompts-and-history-audit.md)

<!-- pagebreak -->

## DJI Fly — choosing a capture workflow

![DJI MasterShots mode selection](figures/dji-mastershots.png)

*Figure 5. DJI manual, PDF page 26 / printed page 25. Published MasterShots example.*

![DJI Hyperlapse settings](figures/dji-hyperlapse.png)

*Figure 6. DJI manual, PDF page 27 / printed page 26. Published Hyperlapse example.*

![DJI QuickShots menu](figures/dji-quickshots.png)

*Figure 7. DJI manual, PDF page 30 / printed page 29. Published QuickShots example.*

**Observed.** The examples place mode choices beside the live image. Mode-specific settings appear when relevant, and captured material is opened through Playback. [DJI manual](https://dl.djicdn.com/downloads/DJI_Mavic_3/DJI_Mavic_3_User_Manual_v2.0_EN.pdf#page=30)

**Assessment.** Contextual tools reduce the number of persistent controls. The operator sees the current task and its relevant action together. An expanding tool list can still obstruct a target, so its occupied area and exit affordance need careful treatment.

**PuppyPi implication.** Capture, inspect and infer should feel like tasks inside one camera workspace. Secondary settings can use a task sheet. Live video should continue while a captured frame is processed. A ready result should offer explicit review.

<!-- pagebreak -->

## DJI Fly — diagnosing a poor live view

![DJI transmission settings and channel display](figures/dji-transmission-diagnostics.png)

*Figure 8. Published DJI support image. The screen includes transmission settings and a visible sensor fault. The app build is unspecified.*

**Observed.** DJI's support workflow directs the operator to transmission settings from Camera View when investigating interference. Its guidance also distinguishes display-side symptoms from problems in stored footage. [DJI live-view support](https://support.dji.com/help/content?customId=en-us03400006476&documentType=artical&lang=en&paperDocType=paper&re=US&spaceId=34)

**Assessment.** Diagnostics become more useful when they explain which part of the operator's task is affected. A channel plot belongs in a diagnostic layer. A current fault and the action it blocks need to be visible sooner.

**PuppyPi implication.** Camera connectivity, command authority, inference health and recording health should be individually understandable. A live picture alone cannot establish readiness to drive. A stopped model worker should disable inference and retain the relevant reason.

**Reviewing evidence.** DJI documents a separate album/download path for captured material. For PuppyPi, the useful transfer is deliberate evidence review with a return path to ongoing monitoring. [DJI media export guide](https://support.dji.com/help/content?customId=en-us03400006743&lang=en&re=us&spaceId=34)

<!-- pagebreak -->

## QGroundControl — choosing the primary visual field

![QGroundControl map foreground overview](figures/qgc-map-overview.jpg)

*Figure 9. Original QGC documentation image from the pinned checkout. Published map foreground with annotated control groups.*

![QGroundControl video foreground](figures/qgc-video-foreground.jpg)

*Figure 10. Published video foreground example. Different vehicle/source context from Figure 9.*

**Observed.** The documented switcher brings video or map to the foreground. The secondary view can be resized, hidden or detached. [QGC Fly View](https://docs.qgroundcontrol.com/Stable_V5.0/en/qgc-user-guide/fly_view/fly_view.html)

**Assessment.** The interface lets the operator allocate attention between scene inspection and spatial planning. A persistent secondary view provides orientation while changing the main working surface. The pattern fits situations where both representations carry real information.

**PuppyPi implication.** Live RGB deserves the foreground for manual inspection and snapshot inference. A predicted robot-local path can occupy a compact secondary panel. Its frame and units must remain visible. A reconstructed room map would require its own implemented source and calibration.

<!-- pagebreak -->

## QGroundControl — video expansion and source controls

![QGroundControl picture-in-picture controls](figures/qgc-video-pip.jpg)

*Figure 11. Published controls for the secondary video window.*

![QGroundControl stream settings](figures/qgc-video-settings.jpg)

*Figure 12. Published video settings panel, including stream enablement, grid and fit controls.*

**Observed.** Video controls include display fitting and local stream recording. The recorded stream and a recording of the full application UI are different outputs. [QGC Video](https://docs.qgroundcontrol.com/Stable_V5.0/en/qgc-user-guide/fly_view/video.html)

**Implementation inspection.** At v5.0.8, `FlyViewVideo.qml` handles a double-click fullscreen toggle. Detaching/rejoining a window stops video and schedules restart after a 2,000 ms timer. The timer is a source-code value, with actual reconnection latency unmeasured here. [Pinned original QML](https://github.com/mavlink/qgroundcontrol/blob/e0816c957602789200ae5ba0af45217f0f2f1db4/src/FlightDisplay/FlyViewVideo.qml)

**Assessment.** Resize and fitting are useful explicit controls. A presentation transition that reconstructs transport deserves separate scrutiny in a teleoperation product.

**PuppyPi implication.** Expansion should change layout while retaining the live image element and transport. Default to the whole frame. Any future zoomed/cropped view should disclose the viewport transform and preserve source coordinates.

<!-- pagebreak -->

## QGroundControl — capture and contextual camera settings

![QGroundControl capture panel](figures/qgc-camera-panel.png)

*Figure 13. Published camera capture panel.*

![QGroundControl camera configuration](figures/qgc-camera-settings.png)

*Figure 14. Published camera configuration example. Available fields depend on the connected camera.*

**Observed.** The camera panel exposes capture and configuration. The documented camera capabilities determine which settings appear. [QGC Camera Tools](https://docs.qgroundcontrol.com/Stable_V5.0/en/qgc-user-guide/fly_view/camera_tools.html)

**Assessment.** An immediate capture action supports frequent use, while a settings layer accommodates a more complex device. A dense settings panel is reasonable for deliberate configuration, but expensive as the main capture workspace.

**PuppyPi implication.** Give the capture action a stable location. Explain whether it saves an observation, registers a reference or starts inference. A job may reuse the same JPEG internally, while those user intentions still need clear outcomes.

Place exposure, stream fitting and model settings only where their supported capabilities make them actionable. Preserve explicit unavailable states for unsupported hardware or workers.

<!-- pagebreak -->

## QGroundControl — readiness, faults and telemetry

![QGroundControl toolbar](figures/qgc-toolbar.jpg)

*Figure 15. Published toolbar overview and indicators.*

![QGroundControl pre-arm fault detail](figures/qgc-arming-diagnostics.png)

*Figure 16. Published arming report with an expandable cause and remedy. The visible warning and toolbar state belong to the original source example.*

**Observed.** The status toolbar opens component details. The readiness report supplies reasons and further information for blocked arming. [QGC Toolbar](https://docs.qgroundcontrol.com/Stable_V5.0/en/qgc-user-guide/fly_view/fly_view_toolbar.html)

**Assessment.** A compact indicator becomes useful when it leads to an explanation. Status should answer what is happening, which operation is blocked and what the operator can do next. The source's small text and nested controls merit validation on a phone.

**PuppyPi implication.** Distinguish host connection, fresh decoded video, robot command readiness and inference readiness. Retain the current fault near the affected action. Open telemetry for history and detailed diagnosis without making it the only place a failure is explained.

<!-- pagebreak -->

## QGroundControl — preparing and confirming movement

![QGroundControl preflight checklist](figures/qgc-checklist.jpg)

*Figure 17. Published checklist example.*

![QGroundControl mission action selection](figures/qgc-start-action.jpg)

*Figure 18. Published mission action selection.*

![QGroundControl mission confirmation](figures/qgc-start-confirmation.jpg)

*Figure 19. Published confirmation slider.*

**Observed.** Fly Tools exposes a checklist and confirmation controls for applicable actions. [QGC Fly Tools](https://docs.qgroundcontrol.com/Stable_V5.0/en/qgc-user-guide/fly_view/fly_tools.html)

**Assessment.** The sequence makes intention observable before movement begins. This introduces effort at a consequential transition. Repeating the same ceremony for routine evidence inspection would slow the workflow.

**PuppyPi implication.** Capturing a prediction can be one action. Executing a proposed path needs a separate reviewed motion contract and clear readiness. Any future confirmation should identify the target, source age and allowed movement. Cancellation and Stop need independent visible outcomes.

<!-- pagebreak -->

## QGroundControl — reviewing a recorded operation

![QGroundControl telemetry overlay on recorded video](figures/qgc-telemetry-recording.png)

*Figure 20. Published video/telemetry example. The timestamp is part of the source image.*

**Observed.** QGC documents a telemetry subtitle file alongside recorded stream video, with exported values updated at 1 Hz. [QGC Video Overlay](https://docs.qgroundcontrol.com/Stable_V5.0/en/qgc-user-guide/fly_view/video_overlay.html)

**Assessment.** Evidence review benefits from associating pixels and state. The context of a recording must stay visible when it is reopened. A readable historical overlay can help explain a prior event, while its update rate sets a limit on temporal detail.

**PuppyPi implication.** Keep the source frame ID, capture time, query, model profile and result together. A user should be able to reopen the exact inference input and compare it with the predicted path.

For live monitoring, show current image age. For stored evidence, show capture time and the interval it covers. For recorded control history, preserve command acknowledgements and measured motion as distinct signals.

<!-- pagebreak -->

## Comparing the operator experience

The following comparison is an analyst assessment of the collected screens and documented flows. It is intended to guide a PuppyPi design review.

| Decision | DJI Fly pattern | QGC Fly View pattern | PuppyPi direction |
|---|---|---|---|
| Main working surface | Camera-led operation | Video/map foreground switch | Live RGB foreground |
| Frequent capture | Perimeter shutter | Camera instrument | Stable capture action |
| Review after capture | Explicit media review | Recording/replay tools | Optional exact-input pane |
| Mode selection | Contextual camera menu | Tool strip and instrument panels | Compact task selector |
| Critical state | Status around camera perimeter | Toolbar with component details | Visible actionable state |
| Movement commitment | Task selection and explicit start | Action plus confirmation | Separate path execution gate |
| Spatial context | Map/attitude inset | Map with vehicle/mission | Source-bound robot-local plot |
| Detailed configuration | Settings categories | Capability-aware configuration | Secondary task sheet |
| Evidence history | Captured media/flight records | Video, logs and telemetry | Exact pixels plus lineage |

**Expected experience.** Camera-led composition reduces visual competition during observation. Secondary panels make complex tasks accessible when requested. Stable action placement helps repeated use. Each additional permanent toolbar consumes the space gained by camera expansion.

**Limits of the comparison.** A published image cannot establish interaction speed, discoverability or reliability. Those properties require an operator task and measured use on the target phone.

<!-- pagebreak -->

## PuppyPi — what the current implementation establishes

![PuppyPi expanded live camera](figures/puppypi-expanded-900.png)

*Figure 21. Historical actual Chromium / native Gazebo capture from 11 November 2026. The whole 4:3 image is fitted inside the camera surface.*

![PuppyPi exact input review beside live video](figures/puppypi-probe-input-900.png)

*Figure 22. Same historical run. The right panel displays captured evidence while the left view continues live.*

The camera-first revision implements local expansion, an explicit capture action, running/result feedback and optional exact-input review. Its measured expanded image was approximately 400×300 pixels in a 900×420 viewport. The side panel and source aspect ratio still constrain the usable image area. [Actual project record](../2026-11-11-waypoint-camera/report.md)

The hierarchy still carries a navigation rail, header, task tabs, camera heading, frame strip and capture rail. Reducing duplicate rows could free vertical pixels. The large peripheral black area is partly a consequence of preserving the whole 4:3 frame.

The current selected-text snapshot path also retains an unresolved behavior gate. On the tested room image, the model proposed movement for an absent person and produced similar paths for blue/orange cube queries. UI refinement does not qualify target-conditioned following. [Actual query comparison](../../research/2026-11-11-waypoint-query-check/report.md)

<!-- pagebreak -->

## Proposed PuppyPi interaction sequence

This is a design proposal for review. It does not add a motion feature or establish device acceptance.

| State | Main camera | Task area | Primary available action |
|---|---|---|---|
| Connected | Current RGB with age/source | Compact task choice | Open chosen task |
| Ready to capture | Current RGB | Query and readiness | Capture |
| Inference pending | Current RGB continues | Captured time and running state | Cancel publication |
| Prediction available | Current RGB continues | Compact path with units/source | Inspect result or capture again |
| Inspecting evidence | Current RGB continues | Exact frozen image and capture time | Return to result |
| Worker fault | Current RGB when available | Reason and recovery action | Recover the affected worker |
| Motion requested, future | Current RGB and freshness | Reviewed motion conditions | Explicit execution confirmation |
| Stopping, future | Current RGB when available | Stop acknowledgement state | Wait for acknowledgement |

**Layout proposal.** Keep the red Stop in the stable global control strip. Put repeated task actions near the right thumb in landscape. Collapse optional task tools to give the camera height. Offer whole-frame fit as the initial presentation and an explicit way to inspect details.

**Feedback proposal.** Display a persistent running indicator for an admitted inference. Show a short result notification that opens the matching result. Make errors persistent until acknowledged or resolved. Bind every result and notification to the same job identity.

**Information proposal.** Use plain task terms in primary controls. Place source revisions and raw measurements in a details view while retaining the evidence type and current failure reason where they affect a decision.

<!-- pagebreak -->

## Validation before accepting the next revision

| Task | Observable acceptance |
|---|---|
| Open the camera | Whole source frame is visible, with current age and source identity. |
| Expand/collapse | Camera element remains connected and source IDs advance through both transitions. |
| Capture during live view | Submitted frame ID and stored JPEG match the pixels the operator selected. |
| Wait for inference | Running feedback stays visible and live frame IDs continue advancing. |
| Open a result | The path and its source identity belong to one completed job. |
| Review exact input | The still image matches the stored JPEG while the live view continues. |
| Start a new query | Previous result notifications and late image callbacks cannot select the new job. |
| Disconnect a worker | The affected action explains its failure while independent monitoring retains its own state. |
| Use a phone in landscape | Core actions remain reachable at 900×420 and 667×375. Inspect image pixels and child rectangles. |
| Return from background | UI context follows the native navigation contract and fresh readiness is re-established. |
| Request movement, future | The approved control method, acknowledgements and target-loss conditions execute through the actual adapter. |

Measure operator task completion, wrong-action rate, taps, panel changes, image area, readability and perceived waiting separately. Record real capture-to-result latency together with the visible feedback. A browser layout test and a phone touch test each contribute their own evidence.

A small evaluation can use the same tasks on the current console and the proposed revision. Ask the operator to capture, inspect the input, find the result and return to Drive. Preserve failed attempts and time spent finding actions.

<!-- pagebreak -->

## Source and screenshot catalogue

| Figure | Published or recorded source | Locator |
|---|---|---|
| 1 | DJI manual v2.0 | PDF p61 / printed p60 |
| 2 | DJI manual v2.0 | PDF p62 / printed p61 |
| 3–4 | DJI manual v2.0 | PDF p25 / printed p24 |
| 5 | DJI manual v2.0 | PDF p26 / printed p25 |
| 6 | DJI manual v2.0 | PDF p27 / printed p26 |
| 7 | DJI manual v2.0 | PDF p30 / printed p29 |
| 8 | DJI support | Official transmission diagnostic image |
| 9 | QGC v5.0.8 docs | `fly/fly_view_overview.jpg` |
| 10 | QGC v5.0.8 docs | `fly/video_record.jpg` |
| 11 | QGC v5.0.8 docs | `fly/video_pop.jpg` |
| 12 | QGC v5.0.8 docs | `fly/instrument_page_video_stream.jpg` |
| 13–14 | QGC v5.0.8 docs | `fly/camera_panel/` |
| 15 | QGC v5.0.8 docs | `fly/toolbar/fly_view_toolbar.jpg` |
| 16 | QGC v5.0.8 docs | `fly/vehicle_states/arming_preflight_check_ui.png` |
| 17–19 | QGC v5.0.8 docs | `fly/pre_flight_checklist.jpg`, `start_mission_action.jpg`, `start_mission.jpg` |
| 20 | QGC v5.0.8 docs | `fly/overlay_capture.png` |
| 21–22 | PuppyPi historical run | Camera-first Chromium/Gazebo evidence |

DJI images retain DJI attribution. QGroundControl images retain attribution to the QGC contributors and their original documentation context. The QGC checkout includes its Apache and GPL license files. The screenshot catalogue records source provenance.

**Reproduction.** Acquisition code, crop rectangles and hashes are in `runs/2026-11-11-controller-ux/collect.py` and `sources.json`. The Markdown is the source for the PDF. The local renderer records image readiness, page count and page raster previews.

**Deliverable scope.** This is a documentary UX/UI study and a PuppyPi proposal. The app remains stopped following the user's instruction. Research collection and PDF rendering use CPU.
