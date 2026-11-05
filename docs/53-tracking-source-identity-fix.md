# Tracking source identity across queue consumption

Date: 2026-11-05. The user authorized the real application GPU trial. The first
trial exposed a project admission defect despite fast original model inference.
[Actual failure, repair and GPU app execution](research/2026-11-05-app-gpu/report.md).

The same camera image must remain the same logical input across repeated reads,
queue replacement, model claim, publication and persistence. A queue row's absence
does not establish that the source was never admitted. Receipt-time estimates
can jitter and must not mint new identities or justify timestamp rewriting.

The old writer deduplicated only against disposable inbox rows. Actual camera
frame `:33` was accepted twice, as sequences 10/11, with identical original pixels
and native capture time. Its host-estimated capture time differed by -0.000133 s.
The strict scheduler correctly failed. Model speed and GPU capacity did not fix
that logic error; the source-identity gate required repair.

The repaired stream stores a constant-size last accepted source ID/fingerprint.
Exact repeats are counted without new sequence, byte charge or model work;
conflicting same-ID evidence and non-advancing distinct camera sequence fail.
Source checks live in the admission boundary, not a disposable queue lookup.
All model, clock/freshness/gap/sampling contracts remain unchanged. Old results
remain interpretable and the original failed run is retained.

Commit `09b7966`, source `FrameInbox` / `TrackingFeed`, appended SQL migration and
regressions cover claim/completion/reopen and supported writer behavior. A final
native GPU app smoke rejected two real duplicate admissions and completed; the
separate 15-second trial completed at about 5.02 published FPS and 4.00 browser
paints/s. These are short stationary-scene results, not a held-out tracking-quality,
five-minute runtime or physical-phone certificate. See the report for scope and
exact source-time/processing/display measurements.
