# Field Instrument: camera and command

2026-11-03. Implemented mobile-console redesign, with generated ideation kept
separate from actual runtime screenshots. English remains the default; Vietnamese
is an explicit locale choice. This changes presentation, not perception quality.

## Why this direction

The operator watches a robot near floor level and needs video, clear movement
authority, hold/release controls and an immediately available Stop. The previous
layout spent scarce landscape height on headings, cards and promotional copy.
At 900×420 its camera content was approximately 266×200 pixels in the retained
[previous screenshot](../../research/2026-11-03-furnished-gazebo/phone-landscape.png).

“AI slop” is not a formal visual standard. Repeated rounded cards, interchangeable
copy and decorative status pills are recurring complaints in
[community discussion](https://www.reddit.com/r/UI_Design/comments/1tvb91q/ai_fatigue_from_seeing_same_designs/),
not proof that a particular font or color is inherently wrong. The actionable
problem here is weak task hierarchy. [NN/g's minimalist-design guidance](https://www.nngroup.com/articles/aesthetic-minimalist-design/)
explains that irrelevant information competes with relevant information.
[QGroundControl Fly View](https://docs.qgroundcontrol.com/master/en/qgc-user-guide/fly_view/fly_view.html)
provides a useful reference for a primary video view and distinct control and
instrument areas. It is a design reference only: no QGroundControl code is reused.

The [CHI 2024 study on design fixation](https://arxiv.org/abs/2403.11164)
studied 60 participants doing visual ideation and found increased fixation and
reduced idea variety/originality with AI assistance in that task. This motivates
critical comparison of concepts here; it does not establish that all AI-assisted
interfaces are poor. Retrieved primary pages and their SHA256 manifest are in
`runs/field-instrument-2026-11-03/materials/` (ignored workspace artifacts).

## Generated exploration, not runtime evidence

![Generated concepts; not a running application](generated-concepts.png)

The built-in imagegen tool produced two directions from the
[recorded prompt](imagegen-prompt.md). **Camera & Command** was selected: a large
camera surface with one compact command rail. Split Grip consumes more camera
space and suggests simultaneous two-thumb inputs the current controls do not
implement. Glossy buttons and an unrelated robot-arm icon from the generated
board were rejected. The generated room image is not included in the app.

## Implemented visual system

- Graphite shell `#191c1e`, optical-black video `#0b0d0e`, off-white type
  `#eef0eb`, amber Arm `#eeb660`, semantic red Stop `#da4c3d`.
- Thin separators and flat surfaces; no gradients, glass, decorative reticles,
  invented sensor readings or promotional slogans.
- Existing Manrope for body text; pinned Fontsource Barlow Condensed 5.3.0 for
  compact instrument headings. Its upstream OFL is preserved at
  [the shipped license](../../../web/public/licenses/barlow-condensed-OFL.txt).
- Landscape first: full uncropped 4:3 camera, narrow labeled navigation, command
  rail, minimum 44×44 tested action targets. Portrait remains usable by stacking.
- Live/control views are dark optical surfaces; Library and evidence-reading
  views retain a light neutral surface. Requested command numbers are explicitly
  commands, not measured robot velocity.
- Camera source remains visible beside the video. Source opens the complete
  implementation disclosure and requests Stop first. No modal close or route
  change automatically arms the robot. Unknown source stays unknown.

Existing Preact components, Lucide icons, native buttons and native dialog are
reused. The implementation is in `web/src/main.tsx` and
`web/src/field-console.css`; obsolete overlapping control CSS was removed.
The camera transport, painted-frame identity, decoded-image readiness, lease,
watchdog and motion handlers retain their existing contracts.

## Actual application screenshots

These images are captured from the app receiving **Gazebo's real RGB sensor** in
an authored furnished scene, using the original Hiwonder model and a disclosed
project classical gait. They are not imagegen outputs or physical-phone photos.

![Actual Gazebo app, 900×420 landscape](gazebo-landscape.png)

![Actual Gazebo app, 667×375 landscape](gazebo-small-landscape.png)

![Actual Gazebo app, portrait](gazebo-portrait.png)

[Desktop control](gazebo-desktop.png) · [Desktop monitor](gazebo-monitor-desktop.png) ·
[Full source disclosure](gazebo-source.png) · [Measured layout](layout-evidence.json)

## Verification and limits

The disposable synthetic browser suite passes 13 tests, including 900×420 and
667×375 target visibility/size, complete-image display, no landscape overflow,
actual command issuance, pointer cancellation, Source-triggered disarm and no
implicit rearm. Existing tests cover English default/locale changes, delayed JPEG
transport and explicit unavailable-model failures. Tests do not execute models.

Two intermediate problems were retained in ignored logs: an old assertion
expected padded count `03` after the intentional change to `3`; a visual review
then found 19px of overflow at 667×375. The count assertion now checks the actual
count, the short layout was corrected, and the test additionally verifies page
height and scroll position before and after opening Source. The final browser
run is recorded in `runs/field-instrument-2026-11-03/browser-final.log`.

The Python suite passes 163 tests. App typecheck/build and core checks/build pass.
The [actual local Gazebo interaction](control-evidence.json) completed forward,
reverse, left, right, release, Stop, physics pause/resume, disconnect/reload and a
20-second monitor phase. The probe checked nonzero commands during each hold and
no automatic rearm after faults. One expected revoked-authority message occurred
inside the deliberate pause phase. This is a UI/control regression, not a new
measurement of speed accuracy or physical stopping distance.

The initial probe failed before any motion because it started while the simulator
was not ready. Both that failure and the successful repeat remain recorded in
`runs/gazebo/20261103-034752-4c1cf9c7/`. No fallback backend was selected.

Measured image content at 900×420 is 394.7×296 pixels (approximately 2.20× the old
camera area); at 667×375 it is 334.7×251. Both landscape documents exactly fit the
viewport height. Portrait 390×844 and desktop 1440×1000 were visually inspected.
Natural camera dimensions are 960×720 throughout; `object-fit: contain` preserves
the complete frame. These are Chromium measurements, not physical-phone tests.

Reproduce with `make app-build app-test`, `make gazebo`, then
`node scripts/experiments/gazebo/browser.mjs <printed-session-directory>`.
The capture helper and logs are retained in
`runs/field-instrument-2026-11-03/`. The session supervisor was stopped after
capture and removed its owned container; the reusable simulator image was kept.
Unrelated services were not stopped.
There is no new AI, identity, autonomous-navigation, physical-phone, hardware or
public-tunnel qualification. The existing public-tunnel failure and broader
capability-integrity review remain open. Source inspection remains an operator
information view, not a guarantee that every configured optional model ran.
