# Native-feeling console: implementation proposal

**Later implementation:** the user subsequently authorized this design. Read
[the actual deployed release and remaining gates](48-console-release.md).
The specimen and proposal-only statements below preserve the earlier plan phase.

Date: 2026-11-05. User requirement: retain web technology if useful, but make the
phone product behave and read as a dedicated robot application, not long HTML
pages. This document answers how to implement that requirement. **Design proposal
and executable layout specimen only; production UI/native code is unchanged.**
The actual camera/control session remains running and its archive failure remains
visible in [the preceding audit](45-controller-monitor-ux-audit.md).

## Visual specimen and its evidence limits

![Proposed Drive, 900×420, historical Gazebo image and no robot transport](design/2026-11-05-native-console/drive-900.png)

![Proposed Observe, 667×375, no robot transport](design/2026-11-05-native-console/observe-667.png)

Open [the self-contained HTML specimen](design/2026-11-05-native-console/prototype.html)
to switch Drive/Observe and open/close the information dialogs. It makes no API,
WebSocket or external network requests. All motion/capture actions are disabled.
Missions/Memory/Replay are explicit navigation placeholders, not designed or
implemented feature replacements. The **Design preview** label and recorded-frame
label are intentional; this is not a screenshot of a shipped app.

The exact original JPEG comes from the existing native Gazebo archive. Its source
session/frame and SHA-256 are in [the manifest](design/2026-11-05-native-console/manifest.json).
It is a historical observation of the authored room, not a new live capture or
physical scene. Original installed Lucide icon data and Manrope are reused with
licenses. No generated icon shapes or copied competitor application source.

[Browser geometry](design/2026-11-05-native-console/geometry.json) records six
Drive/Observe observations at 900×420, 667×375 and 390×844. The prototype's actual
contained RGB occupies **34.3%, 38.0% and 34.7%** respectively. Primary actions fit
and root geometry does not overflow; no JS exception occurred. Dialog open and
Escape close were exercised at each size. These pass only specimen geometry and
basic local interaction. They do not qualify production workflows, Android IME,
hardware Back, real touch, motion, live FPS or latency. An initial specimen check
found a missing accessible name on the compact Telemetry button; it was repaired
before the final capture. Its failed run remains under ignored research artifacts.

## Direction and design decisions

The operator holds a phone horizontally, observes a low-mounted camera, drives,
selects an object and checks why an action succeeded or failed. The product should
feel like a compact camera/controller instrument with deliberate physical controls.

- Domain: line of sight, held command, motion lease, observed frame, reference
  object, evidence trail and task interruption.
- Color world: graphite enclosure, optical-black image well, pale instrument
  lettering, steel-gray inactive controls, amber authority/selection and red Stop.
- Signature: the exact displayed-frame evidence, an explicit motion-authority
  state and the task action stay adjacent, without placing a new mask or label
  onto an unrelated newer image.
- Rejected defaults: document headers/card grids become one operational workspace;
  nested whole-page forms become one task panel; technical counters become
  discoverable diagnostics rather than a second dashboard above the camera.

Reuse the accepted [SCOUT system](../.interface-design/system.md): Manrope,
graphite/amber palette, 4 px spacing, restrained 6 px control radii, original
Lucide SVGs and semantic shared controls. Do not replace native file/permission
pickers, disable accessible semantics, or hide warnings to look less like a web
app. Readability and behavior decide quality, not whether a button is HTML.

Specimen working brief: camera is the focal element; Stop remains red and global;
authority is amber only when actually granted. The prototype shows locked controls
because no authority exists. Flat enclosure surfaces and thin separators preserve
camera priority. Primary production controls retain at least 44×44 CSS px and
visible focus. Small diagnostic type is never the only copy of a critical error.

## Architecture: retain existing technology, repair actual ownership

The repository currently has **two different phone surfaces**:

1. `mobile/src/` runs the local Connection UI in Capacitor `MainActivity`.
2. The paired console is host-served `web/src/` in the separate native
   `ConsoleActivity`, an Android WebView **without a Capacitor bridge**.

Calling everything “the Capacitor app” conceals this boundary. Installing a
Capacitor plugin alone does not supply haptics, keyboard or Back handling inside
that separate console. Preserve the current origin isolation and export adapter.

| Responsibility | Proposed owner | Existing boundary to reuse |
| --- | --- | --- |
| Viewport, camera, action area and panel scrolling | Shared `WorkspaceShell` in Preact | Existing SCOUT CSS tokens and semantic controls |
| Destination, contextual tool, overlay and task navigation | One typed navigation owner | Existing main destinations, registration lifecycle and real task IDs |
| Held inputs and safety | Existing control hook and backend lease | `useRobot`, camera freshness, Stop/ACK and adapter admission |
| Insets, hardware Back, foreground/background and OS pickers | Native `ConsoleActivity` | Existing Android dispatcher, WebView inset handling and `DocumentExport` |
| Current telemetry | Independent latest-value stream/view | Existing collector and actual sample timestamps |
| Session history/export | Recorder/archive | Existing SQLite and original MCAP implementation |

Any new native messaging should follow the existing exact-origin/main-frame
`WebViewCompat.addWebMessageListener` pattern in `DocumentExport`, with a separate,
small versioned protocol. No arbitrary native method invocation, global
`addJavascriptInterface`, wildcard origin or transplant of the full Capacitor
bridge into remote content. Validate source origin, page generation and payload.

Proposed navigation state holds only destination/tool/overlay identifiers and
validated task references. It never owns a motion lease. Pending requests carry a
navigation/task revision so a delayed callback cannot open or authorize another
editor. Existing registration owner cookies, saved lineage and exact frame/job/
mask generation checks remain authoritative.

## Interaction contract by workspace

| Workspace | Phone behavior to implement |
| --- | --- |
| Drive | Whole-frame camera plus fixed command rail; release/cancel stops; explicit Arm; one short status line for authority/refusal; details in Telemetry. No document scrolling to reach Arm/Stop. |
| Observe | Camera plus one contextual tool panel. Register: acknowledged Stop → freeze exact frame → SAM-guided select/preview → name/review → save. Only the panel content scrolls; next/cancel remains reachable. No model replacement. |
| Missions | Choose one task, then show current step/evidence/action. Lists/reports scroll inside their panel; experimental and unavailable prerequisites are visible before starting. |
| Memory | Separate object-library list and recorded-room questions. Open a detail/editor in a bounded destination or sheet; show human assertions versus executed inference. No long sequence of unrelated forms. |
| Replay | A read-only evidence workspace with explicit timeline and source frame. Returning from history never restores movement. |
| Telemetry | Full workspace for engineering inspection; opening it requests Stop as today. Current signal freshness, archive health and missing data stay separate. Raw JSON remains accessible in details. |

Navigation proposal: first dismiss an OS keyboard through the platform; subsequent
Back closes the topmost overlay, then leaves the tool/editor with explicit draft
semantics, then returns to the workspace, then Connection. Back/navigation must
clear held input and request Stop independently of UI transitions or native/web
acknowledgements. Missing/late navigation acknowledgement must not restore motion
or replay a command; expose an explicit navigation failure and keep exit possible.
Finalize the exact message deadline in the implementation contract before coding.

On background/lock/disconnect, disarm and invalidate input immediately. Preserve
only validated non-motion context; the existing page-destruction policy may remain
while reloading and restoring safe UI context. A resumed page re-pairs/revalidates
its camera, task ownership, source and generation. Never restore Arm, key-down,
joystick position, model target or automatic capture. Do not claim that durable
registration drafts currently lack resume; same-owner resume already exists.

Touch feedback must distinguish **input received locally**, **host admitted**,
**adapter ACK**, and **observed motion**. An animated pressed button is not proof
that the robot moved. Pointer cancel/lost capture/blur/navigation must cancel held
input. Confine gesture suppression to direct-control surfaces; do not globally
break selection, text editing, magnification or system Back gestures.

## Implementation and deployment slices

1. **Repair current-data independence.** Restore Live's independence from archive
   failure, preserve the full archive and report recording failure. Fault-inject
   recorder exhaustion/stalls and prove current monitoring and Stop still work.
   Changing continuous-image retention is a separate reviewed revision; do not
   raise quota/delete evidence to make this pass.
2. **Build the shared shell and refactor Drive/Observe.** Reuse current transport,
   model adapters and controls. Move ownership to the shared shell; do not merely
   apply `overflow:hidden` to hide required content. Add the exact frame-preserving
   task layout and validate the registration editor's actual pending/error states.
3. **Apply the shell to Missions/Memory/Replay/Telemetry.** Migrate actual content,
   loading/error/busy states and action ownership; no placeholder destinations in
   the released app. Give list/form panels explicit scroll regions and pinned
   actions, including errors with long native/model text.
4. **Implement the reviewed Android Back/context contract.** Validate same-origin
   navigation messaging, focus/IME/insets, file picker/export, background and
   process/page recreation. Optional haptics may acknowledge a local press or
   actual state change; they must not imply host motion success.
5. **Build and install one APK for the shell changes**, deploy the matching host
   bundle in a coordinated trial, and run the real phone acceptance matrix. Later
   host-only visual updates ordinarily do not need another APK. No session restart
   or served-asset overwrite occurs while the user is testing the current app.

Each slice gets a focused commit, implementation evidence and an honest status.
The current user request establishes the native-feeling product requirement;
this proposal does not claim approval for a new retention policy or mark every
lifecycle detail as already agreed/implemented. The preview supports a concrete
review before production behavior changes.

## Proposed acceptance matrix

- Geometry: all actual workspace/tool states at 900×420, 667×375, 390×844 and desktop;
  whole source frame, no outer page scroll in normal operation, explicit panel
  scrolling, reachable actions, no overlap with OS insets or keyboard. Proposed
  RGB area targets are ≥30% at 900×420 and ≥25% at 667×375; retain existing minimums.
- Interaction: normal, empty, loading, failure, busy, offline/reconnect, another
  operator, stale frame, rejected command and cancelled model/editor request.
  Text and accessibility zoom may use an explicit reflow layout; never clip
  actions to force a normal-scale geometry pass.
- Lifecycle on Android: hardware/gesture Back, dialog, IME, picker/export, rotation,
  background/lock/return and process recreation. Recheck owner/generation; no rearm.
- Responsiveness: measure local press-to-paint separately from all network stages;
  proposed local feedback P95 ≤100 ms on the tested phone. Measure frame pacing/
  long tasks while streaming and inspecting Telemetry, not an idle screenshot.
  This is a proposed target, not an established 60 FPS or physical-device result.
- Control: actual touch → host admission → adapter ACK → measured Gazebo action →
  displayed source image, plus release/Stop and every refusal path. Preserve all
  existing frame-age and authority thresholds. Native feel cannot override safety.
- Archive failure/slow consumers: current data remains current, recording health
  shows failure/gaps, resources remain bounded and control stays independent.
  No implicit history-as-Live or silent retention change.

Primary sources: [Cockpit](https://blueos.cloud/cockpit/docs/latest/usage/overview/),
[QGC Fly View](https://docs.qgroundcontrol.com/Stable_V5.1/en/qgc-user-guide/fly_view/fly_view.html),
[Android Back](https://developer.android.com/guide/navigation/navigation-custom-back),
[Android gesture/inset guidance](https://developer.android.com/develop/ui/views/touch-and-input/gestures/gesturenav),
and [Capacitor native code](https://capacitorjs.com/docs/android/custom-code).
The source acquisition and distinctions between reference, execution and integration
remain in [the preceding audit](45-controller-monitor-ux-audit.md). Cockpit/QGC are
workflow references, not copied or executed PuppyPi controllers.
