# Dedicated phone console: implementation contract

Date: 2026-11-05. The user explicitly instructed implementing and deploying
[the native-feeling plan](46-native-feel-console-plan.md). This authorizes that
layout/navigation/lifecycle revision and a new APK. The old UI and failure
artifacts remain historical. No model, camera transport, motion lease, frame-age
threshold, archive quota or continuous-image retention policy changes are included.

## Execution and traceability

| Requirement | Supported mechanism / entry | Evidence to produce |
| --- | --- | --- |
| Current Telemetry survives failed/stalled history | Collector-owned bounded in-memory records and authenticated `/api/telemetry/live`; History remains SQLite/MCAP | Fault-inject archive exhaustion/blocked reads, current timestamps advance, explicit archive error, bounded admission |
| Operational workspaces fit phone viewport | Shared Preact workspace shell, actual existing features and contained camera | Real app geometry/screenshots at 900×420, 667×375, 390×844 and desktop, including errors and tools |
| Back follows task hierarchy | Typed navigation owner plus exact-origin/main-frame Android message adapter | Browser and Java tests; genuine APK build; actual hardware trial remains separate |
| Return preserves safe UI context | Versioned validated destination/tool preferences, no authority or target restoration | Background/reload tests, unchanged backend task/registration ownership checks |
| Deploy a reviewable release | Tested host bundle, signed debug APK, managed native Gazebo/tunnel session | Build/source identities, exact APK hash and URL/readiness; no inferred physical-phone pass |

## Bounds and lifecycle

Live has a separate nonblocking metadata-only admission queue (32 records,
256 KiB reservation per item, no JPEG) and a ring of 1,000 records, with monotonic
sequence IDs. Collector drains at most 32 per period and never catches historical
work. Replacements/omissions and admission drops are explicit; missing source
images stay missing in Live. Archive admission/writer remains separate; original
retained images stay accessible through History. No archive I/O is allowed in the
Live endpoint. Snapshot copies are bounded and runtime lock deadlines remain.
Browser polling keeps one request in flight, 250 ms period and 2 s deadline;
separate archive overview reads cannot gate Live updates. Changing source cancels
old results. Pausing is explicitly frozen evidence, not current freshness.

Native Back dispatch first clears held inputs through existing blur handling.
Only one navigation request is outstanding, with a 750 ms acknowledgement
budget; repeated presses coalesce. Replies carry the native page generation and
request ID, with an 8 KiB message limit and exact origin/main-frame checks. A
late/wrong-generation reply cannot navigate or restore control. Timeout exposes
an explicit recovery/exit dialog; it never silently replays Back or movement.
The OS dismisses an active keyboard first. Web Back closes the topmost dialog
through its existing cancellation contract, then exits a tool, then a destination,
then explicitly requests Connection. Busy editors can refuse close visibly.

Keep ordinary background page destruction and disarm. Restore only enumerated
workspace/tool preferences after reload, never dialogs, selected target, captures,
leases, prompts or input state. Durable same-owner registration resume remains
its existing independently validated workflow. Native inset ownership remains
single: the Android root applies system/cutout padding; do not add the same inset
again in host CSS. Text/IME and accessibility reflow remain separate fit checks.

Stop has no dependency on charts, history, page navigation acknowledgements or
animation. Model and transport components remain the existing actual adapters.
Local press feedback is not adapter ACK or measured motion. No automatic rearm.

## Acceptance

Run repository checks/tests/build, frontend build/browser suite and Android tests/
APK assembly. Capture actual rendered app states rather than the design specimen.
Whole camera frame, ≥30% actual RGB at 900×420 and ≥25% at 667×375 for primary
Drive/Observe views; existing minimum targets remain. Fit all supported workspace
content using explicit scroll regions, reachable actions and readable errors.
Measure production behavior and disclose unrun actual-device UI/IME/Back/latency
gates. Preserve archive-full failure and do not claim ongoing recording repaired
by restoring current Live. No paid API or model GPU run is required for this UI
release. Use isolated synthetic tests; only deliberately managed native acceptance
probes may actuate their own simulator, never a user's ongoing session.
