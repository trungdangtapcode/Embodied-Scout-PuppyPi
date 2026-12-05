# Controller and monitor UX audit

**Later user-approved implementation:** [document 48](48-console-release.md)
records the actual app release, independently repaired Live and APK 0.2.0.
This audit preserves the preceding failures/proposals; recording capacity and
actual Android acceptance remain incomplete.

Date: 2026-11-05. The user authorized restarting the new Telemetry Console and
requested an audit/research of controller and monitoring apps. **Deployment is
complete; the wider UX redesign below is proposed, not implemented.**

The subsequent [native-feeling implementation proposal and visual specimen](46-native-feel-console-plan.md)
make the proposed phone layout and rollout concrete. Architectural clarification:
Connection uses Capacitor, while the remote console uses its separate native
`ConsoleActivity` WebView without a Capacitor bridge. The shorthand below refers
to retaining this existing two-surface package, not a bridge already available
inside the remote control page.

## Result: product usability remains FAIL despite passing software tests

The current SCOUT visual direction is a graphite/amber field instrument. Its
Lucide SVG icons, shared controls and landscape Drive layout already exist.
The main defect is inconsistent workspace behavior and geometry, not proof that
the icon library or browser framework must be replaced. This is an audit finding,
not a claim that Android latency or native gesture quality is already qualified.

![Current Observe at 900×420: camera extends below the viewport](design/2026-11-05-controller-audit/900-observe.png)

![Current Room memory at 900×420: most task controls lie below the visible area](design/2026-11-05-controller-audit/900-memory-room-memory.png)

These are actual app screenshots on the disposable **synthetic** server. The
authored scene/reference fixtures are not model output or the phone's Gazebo
camera. No model job or paid API was run for this audit. Do not present these as
physical-device evidence. The new deployed phone backend separately uses actual
Gazebo RGB/physics and the existing disclosed classical gait.

## What was measured

The browser audit inspected 10 workspace/subview combinations at 900×420,
667×375 and 390×844: **30 observations**, plus Telemetry views and editor captures.
No JavaScript exception occurred in those observations. Usability still fails.
See [measurements](design/2026-11-05-controller-audit/measurements.json) and
[controlled camera geometry](design/2026-11-05-controller-audit/camera-geometry.json).

| View, 900×420 | Measured document height | Concrete consequence |
| --- | ---: | --- |
| Drive | 420 px | Controls fit, but the actual contained RGB image is only 71,148 px²: **18.8%** of the viewport |
| Observe / Camera | 1,004 px | Image box starts at y=193 and ends at y=664; primary follow-on controls require document scrolling |
| Track target | 513 px | Target selection is below the initial viewport |
| Missions / Checklists | 1,447 px | Evidence controls are far below the report section; camera starts around y=730 |
| Memory / Room memory | 1,530 px | Create/capture/query controls require substantial page scrolling |

At 667×375, contained Drive RGB is 46,128 px², **18.4%** of the viewport. A fresh
Observe entry also retains a document scroll offset of 453 px in the recorded
interaction: its camera begins at y=-260. This is a recorded focus/scroll symptom;
the exact browser focus cause is not isolated. Do not blame native Android for it.

The image's DOM rectangle is not its displayed RGB area when `object-fit: contain`
adds black bars. The measurements use original image dimensions and the actual
contain scale. Oversized Observe pixels below the viewport do not count as visible
camera coverage. These geometry results are not FPS, inference accuracy or latency.

Most inspected shared controls meet 44 CSS px. One Checklists `Create new` action
is about 91×27 CSS px. This is a specific remaining target defect, not evidence
that every icon/control still uses unstyled HTML. The portrait Library is a
working compact-list example: [actual screenshot](design/2026-11-05-controller-audit/390-memory-library.png).

## Prioritized findings and proposed repairs

### Newly observed deployed failure: archive quota couples back into Live

After the initial successful restart, the actual native session reached its
64 MiB archive quota after **1,701.4 seconds (28.4 minutes)** and stopped recording.
The store retained 1,694 source JPEGs occupying 56,887,940 bytes; its total logical
usage was 67,078,373 bytes. This is preserved as **FAIL**, not
reclassified as a successful long-running product. No evidence was deleted and
no quota/retention setting was silently raised. See
[the exact storage/cadence evidence](design/2026-11-05-controller-audit/archive-failure.json).

The quota cutoff itself is deliberate bounded-resource behavior. The product
design is incomplete: continuous idle JPEG retention consumes that budget, and
the UI decides Live availability from recorder `active_id` and reads plots from
SQLite. The collector still has current measurements, but the view switches to
historical records when the archive fails. This does not satisfy the original
proposal's separation of latest live state from durable recording. The previous
910-second synthetic recorder pass did not qualify this longer native session.
It is not an accuracy/GPU problem and a native renderer would not repair this
state dependency by itself.

Conformance repair: give Live its own latest-value transport and freshness/health
state; drive History from the archive separately. Expose recording failure and
missing intervals prominently, while current diagnostics remain current. This
restores the agreed separation; it must not masquerade as a successful recording.
Separately, propose explicit event/capture image retention and distinct numeric/
image budgets rather than recording every idle frame. That changes the agreed
image-archiving cadence and needs a concrete approved revision. Keep exact source
images when retained, declare missing images and never delete existing user
evidence automatically. Neither repair was implemented during this audit.

The proposed repair gate is explicit: saturate/fail the archive during a real
camera session, keep Live current with its own bounded latest-value path, show
archive failure and missing intervals, and verify that Stop/control do not depend
on either recorder or plot requests. Measure age, output cadence, byte rate and
memory over time, including a slow/disconnected viewer. Retention policy and
intended session duration must be agreed before choosing new storage budgets;
this audit does not invent a passing duration requirement after the failure.

| ID | Priority / evidence | Problem | Proposed repair and acceptance |
| --- | --- | --- | --- |
| U01 | P0, browser measured | Operational pages have different sizing/scroll owners; fitting Drive does not fit Observe/Room/Checklists | One bounded workspace contract with camera, primary task panel, explicit list scroller and fixed actions. Verify every supported route/tool, not only root scroll height. |
| U02 | P0, static Android code | Hardware Back always calls `finish()`; it does not first close Telemetry, dismiss a dialog or leave an editor | Coordinate a typed route/overlay stack with Android Back. Preserve immediate disarm; exit to Connection only after in-console destinations are exhausted. Requires an APK update when implemented. |
| U03 | P1, geometry + design judgment | Drive spends a full row on capture tools and another dense strip on diagnostics; visible scene is about 19% of the viewport | Camera-first operator view, compact contextual capture actions and a short status summary. Details remain accessible. Proposed targets: ≥30% actual RGB area at 900×420 and ≥25% at 667×375 while retaining the whole frame and existing acceptance minimums. Targets are proposed, not measured passes. |
| U04 | P1, static source | `onPause()` ordinarily blanks the page; on return the app starts with default workspace state | Preserve non-motion navigation/editor context separately, revalidate it on return, and never restore authority/held inputs. Durable registration drafts already resume; do not claim all saved work is lost. |
| U05 | P1, browser + source | Tasks require switching among global navigation, contextual tabs, camera tools, side panels and long forms | One visible task with clear progress and pinned next/cancel action: camera → freeze → select → review/name → save. Reuse genuine existing SAM registration; do not invent a substitute selection method. |
| U06 | P1, source + critique | Unavailable/experimental tools are discoverable mainly by entering their workflow and reading prerequisites/errors | Show actual backend/worker readiness and qualification at entry. Distinguish available, host setup required and experimental. Reuse existing capability/worker records; opening a tool never initializes a model or changes a backend. |
| U07 | P1, visual inspection | Health is an unlabeled pulse icon; event inspection leads quickly to technical JSON and command counters | Make Diagnostics/Telemetry discoverable. Lead with what failed and the next action; keep raw sequence IDs, clocks and JSON in technical details. Preserve method/source disclosures and causal errors. |
| U08 | P1, static code + source comparison | Ephemeral tunnel changes require URL entry and then a long pairing code; the Connection screen is dominated by explanatory copy | Saved named servers, concise connection state and a researched one-time QR/pairing flow. Preserve exact-origin authorization and explicit pairing; no permanent credentials in links. QR/deep-link authentication needs its own reviewed design. |
| U09 | P1, source/test gap | View changes live in scattered local state; no shared navigation/back-stack owner; tests heavily favor Drive and registration | Introduce route/overlay ownership and task-specific viewport tests with focus, errors, pending work, reconnect and keyboard states. A full-page screenshot is not an operation-fit gate. |
| U10 | P2, source/visual critique | Small debug typography, technical connection prose and mixed page/panel hierarchy increase cognitive effort | Keep SCOUT tokens and 44 px controls, use readable primary labels and progressive technical detail. Do not add decorative glass, gauges without data, a fake map or marketing headings to the operator workspace. |
| U11 | P0, actual deployed failure | The archive fills during ordinary runtime and its failed state removes the UI's Live path | Restore independent latest Live transport, measure byte rate/duration on actual native inputs, and separately approve a sensible image retention policy. Preserve the failed archive and independent Stop. |

Evidence entry points: [main navigation](../web/src/app/App.tsx),
[landscape sizing](../web/src/app/field-console.css),
[contextual tool rows](../web/src/app/mission-console.css),
[Android Back/background](../mobile/android/app/src/main/java/io/embodiedscout/puppypi/ConsoleActivity.java),
[existing registration resume](../web/src/features/registration/useRegistration.ts),
[Connection screen](../mobile/src/main.tsx).

Back-to-Connection and destroying the page on ordinary background are deliberate
parts of the current packaging contract. U02/U04 propose a better interaction
contract; they are not allegations that those paths were coded contrary to the
old contract. Saved registration data and same-owner draft resume already exist.
Any revised restoration must retain disarm/revalidation and needs explicit agreement.

The editor/keyboard-size probe hit an existing draft owned by a different
disposable browser context. Its conflict message is not proof that same-owner
resume is missing, or that Android's keyboard covers Save. Source inspection
confirms same-owner editing/paused draft resume. Preserve that contaminated probe
and keep actual IME/editor acceptance unverified rather than inventing a new bug.

## Primary app references: what to learn and what not to claim

| Reference | Verified material / useful pattern | PuppyPi fit and limits |
| --- | --- | --- |
| [Blue Robotics Cockpit](https://blueos.cloud/cockpit/docs/latest/usage/overview/) | Browser-based operational canvas, predefined views, configurable widgets, telemetry/video and separate configuration | Closest structural reference. Inspect `WidgetsView.vue` and route/menu ownership. Ship a useful PuppyPi preset rather than exposing a widget editor on first use. MAVLink/BlueOS/expected video services are not this project's protocol. |
| [QGroundControl Fly View 5.1](https://docs.qgroundcontrol.com/Stable_V5.1/en/qgc-user-guide/fly_view/fly_view.html) | Central operational surface, contextual actions, state indicators, camera tools and telemetry | Learn information priority and explicit action state. Inspected source also tracks overlay occlusion rectangles. Do not copy aircraft capabilities, default sensor values or bypass controls into PuppyPi. |
| [Spot instructions, actual downloaded version 5.1.5](https://d3cjkvgbik1jtv.cloudfront.net/translations/spot-5_1/spot-user-manual-en.pdf) | PDF pages 96–103 separate mode, camera/controller selection, health/comms and Stop in a compact menu system | Useful mode hierarchy and separation of observation from control. No Spot application, robot or proprietary controller source was executed. Do not imply equivalent navigation or obstacle avoidance. |
| [Foxglove Teleop](https://docs.foxglove.dev/docs/visualization/panels/teleop) and [State Transitions](https://docs.foxglove.dev/docs/visualization/panels/state-transitions) | Live publishing is separate from recorded inspection; controls expose rate/release semantics; discrete changes align with a shared time cursor | Useful diagnostic interaction reference. Current Telemetry already uses actual uPlot/MCAP, not Foxglove code. Keep imported history read-only and do not replace the motion lease with a generic Twist publisher. |
| [Hiwonder WonderPi control guide](https://docs.hiwonder.com/projects/PuppyPi/en/latest/docs/2.Quick_User_Experience.html) | Normal versus advanced control separates basic movement from speed/posture/height; capture is contextual | Appropriate functional baseline, not a target for copying every legacy visual choice. Posture/height/action parity is not delivered merely by drawing sliders. The attempted advanced-control image fetch returned 403; no new screenshot review or binary execution is claimed. |

Visual primary references: [official Cockpit example](https://blueos.cloud/cockpit/docs/latest/usage/overview/interface-highlight.png)
and [official QGC overview](https://docs.qgroundcontrol.com/Stable_V5.1/assets/fly_view_overview.DBU46-Va.svg).
They are publisher examples, not screenshots of our project or measured competitors.
The official Cockpit Lite page was rendered read-only with all WebSockets and
private-address HTTP blocked. It reached onboarding/initial interface, without
meaningful vehicle/video data. This is UI boot evidence, not a connected piloting
test or a cross-product performance comparison.

Actual pinned checkouts are `.upstream/ui-cockpit` at
`6612c5bf414d8f46cf03f35ca913ac7fb35019d3` and `.upstream/ui-qgroundcontrol` at
`36436db319c731b70ab25dd3178896c4c22c75f6`. They were fetched and inspected, not
copied into the app or represented as executed integrations. Stable documentation,
current source checkout and public-demo deployment are different identities.
Source/material URLs, inspected-file hashes and licensing files are in
[the manifest](design/2026-11-05-controller-audit/manifest.json). Cockpit's README/
SPDX identify AGPL/custom licensing, while its license prose also mentions GPL;
do not silently assume licensing equivalence for future source reuse. QGC's
checkout includes Apache/GPL license files. No application source was transplanted.

## Framework decision and proposed implementation order

**Recommendation: retain the current Preact/Capacitor shell for the first repair,
make it an actual camera-first controller, and repair the Android integration.**
This is an inference from the measured desktop layout failures and source audit,
not a benchmark showing that WebView is faster than native. Cockpit demonstrates
that a browser surface can be organized as a control station; it does not qualify
our transport or phone latency. A Flutter/Compose rewrite remains an option if
measured device input/render/lifecycle requirements still cannot be met.

1. Centralize viewport, insets and scroll ownership in a shared workspace shell.
   Keep the existing five destinations, persistent Stop, actual source badge and
   whole-frame camera. Fix Observe/Room/Checklists first; do not hide overflowing
   required content with CSS clamps or lower prior thresholds.
   In parallel, repair U11's live/archive dependency before calling Telemetry
   ready for an ongoing session. Keep the original quota failure visible.
2. Separate operational summaries from technical diagnostics. Camera/capture/
   selected object stay primary; history and unsupported prerequisites occupy
   intentional panels. Telemetry remains genuine bounded data, never fake zeroes.
3. Add explicit route and overlay ownership. Bridge Android Back to the topmost
   destination with correct cancel/draft semantics. Keep disarm on navigation,
   background and disconnect. Restore only validated non-motion UI context.
   [Android's official Back guidance](https://developer.android.com/guide/navigation/navigation-custom-back)
   supports integrating WebView destinations with the native dispatcher; it does
   not prescribe restoring old robot authority. This stage needs a new APK.
4. Validate the full matrix: normal/error/offline/busy, multiple operators,
   camera freshness, registration generations, hardware Back, keyboard/picker,
   rotation, background and return. Check original image ownership and current
   task revision when returning to an editor. No automatic rearm or target change.
5. Only then decide whether native rendering/input requires replacing the shell.
   A framework migration is not a substitute for measuring touch → host admission
   → adapter ACK → measured simulator/robot action → actual displayed evidence.

The proposed scene-area targets and navigation/lifecycle revision require user
agreement before implementation. This audit does not change camera transport,
AI methods, leases, frame age, worker setup or feature acceptance definitions.

## Deployment and scope of this turn

The explicitly authorized restart deploys code `9140f78`: schema-v2 control
diagnostics and the integrated Telemetry Console, JPEG 50, native Gazebo,
existing durable store. Public HTTPS serves the new JS bundle; authenticated
diagnostics confirm camera availability, a recording telemetry session, zero
archive error at verification and initially disarmed control. See
[credential-free deployment evidence](design/2026-11-05-controller-audit/deployment.json).
This is service/asset readiness, not a fresh phone movement or ergonomic pass.
The later archive-full failure above supersedes its initial recording readiness:
ongoing recording is currently failed; camera/control remain up. Do not report
initial startup success as the current archive state.

**No APK update is needed for this deployment.** Its UI is host-served. Future
changes to Android Back, lifecycle or native integration do need rebuilding and
installing the APK. Private current URL/pairing/run metadata is kept under
`runs/2026-11-05-controller-ux-audit/phone-ready.json`, not in public documentation.
No agent motion was sent to that phone backend after inviting the user to test.

The old managed phone container was gracefully removed and replaced. The older
user simulator on 18767 and unrelated services are preserved. Audit browser
servers/contexts are disposable and cleaned up; the new user phone session stays
running. No additional Docker probe simulation was started beyond the authorized
replacement user session. No paid model calls, GPU inference, UI redesign or
native-framework migration was performed by this research.
