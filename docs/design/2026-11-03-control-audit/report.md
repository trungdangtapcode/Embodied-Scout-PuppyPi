# Control and icon audit: consistent surfaces without replacing native behavior

Date: 2026-11-03. User requested an audit and correction of inconsistent items,
icons, Unicode symbols and browser-default control presentation. This implements
that bounded control-system repair. It does not resolve Observe's camera hierarchy
or qualify tracking, memory, model performance or physical operation.

## Intent and visual contract

The operator selects targets and evidence, adjusts a bounded speed cap and operates
forms on a landscape phone. Controls should be recognizable, readable and usable
by touch or keyboard. Camera/task content remains primary; control glyphs provide
orientation and state rather than decoration.

Keep the existing Field Instrument palette and typography: graphite optical
surfaces, off-white labels, amber selection/authority, red Stop, Manrope text and
Barlow Condensed instrument headings. Existing input/paper/focus/semantic tokens
provide light and dark states. Use flat surfaces, thin borders, 4px spacing,
44px interaction targets, 6px control radii and 18px action icons; 16px chevrons
and 14px checkbox marks fit their smaller indicators. No new icon font, emoji,
UI framework, model or theme is introduced.

## Findings and implemented changes

| Finding | Actual evidence | Repair |
| --- | --- | --- |
| Icons were not generally HTML defaults | Main navigation and actions already imported pinned `lucide-preact` 1.65.0 | Preserve actual Lucide SVG components; normalize action-icon size without touching camera/model SVG geometry |
| Unicode used as a comparison icon | `VisionConsole` rendered `↔` as a text span | Replace with original Lucide `ArrowLeftRight` SVG |
| Disclosure markers varied by browser and had weak affordance | 15 summary call sites across tracking, search, memory, replay and Source | Shared `DisclosureSummary`: native summary/keyboard behavior, Lucide chevron, open rotation, wrapping and minimum target height |
| Select decoration was browser-specific | 13 select call sites, including locale and evidence/task selection | Shared `Select`: real native select, styled closed surface, consistent SVG chevron and disabled/focus states; original options/events/names remain |
| Checkbox presentation and targets were inconsistent | Three checkbox call sites generate object/episode lists; earlier styles used 18–20px inputs | Shared `Checkbox`: actual native input with 44px hit area, 20px indicator and Lucide Check; checked/focus/disabled styles; native form serialization preserved |
| Sliders inherited text-input box styles | Broad `input:not([type=checkbox])` rule included range | Exclude ranges/files from that rule; style range track/thumb for Chromium/WebKit and Firefox; retain native keyboard/touch processing |
| Upload button retained browser chrome | Object enrollment file input | Style the real `::file-selector-button`; keep native file selection, filenames, accept/multiple/required and actual upload path |
| Tracking prompt selection had no distinct pressed style | Point/exclude/box buttons set `aria-pressed` without matching visual treatment | Add Lucide tool icons and selected surface/border, preserving the existing selection handlers |

Implementation: [UIControls.tsx](../../../web/src/shared/UIControls.tsx),
[controls.css](../../../web/src/shared/controls.css), and the existing feature components.
No custom select/checkbox keyboard state machine was written. Native date/time
pickers, number steppers, the expanded select menu and system file dialogs remain
platform-controlled intentionally; their contents were not rebuilt or declared
visually identical across operating systems. The closed control surfaces are styled.

Normal punctuation (`·`, ellipsis, dashes), degree units, prose flow arrows and
Vietnamese text are not pseudo-icons. They remain intact. The audit found one
standalone Unicode comparison icon, not an application-wide emoji icon system.

## Actual UI screenshots

Captured from the real app on the disposable **synthetic browser-test server**.
Any camera/reference imagery and recorded assertions shown are authored fixtures,
not Gazebo, learned inference or physical robot evidence. The final images below
are viewport captures, not full scrolling-page screenshots.

![Landscape Drive with styled slider and select; 900 by 420 viewport](drive-900.png)

![Desktop checklist with keyboard-focused custom checkbox surface](checkbox-1440.png)

![Phone enrollment with styled file selection; 390 by 844 viewport](upload-390.png)

![Source disclosure with original Lucide chevron](disclosure-900.png)

Before-patch full-page captures are retained under
`runs/control-audit-2026-11-03/before/`; selected final files and their hashes are
recorded in [the screenshot manifest](screenshots.json). No generated image or
paintover is substituted for the app screenshots.

## Validation and failures retained

The full Chromium suite passes **19 tests**, including the original 16 application
regressions and three new control/form scenarios at 1440×1000, 900×420 and 390×844.
Existing landscape tests also cover 667×375. The new tests exercise:

- Native select options and original event handlers.
- Enter to open a real details/summary disclosure; Escape to dismiss its dialog.
- Space to check a native checkbox and actual `FormData` membership.
- Arrow key changes to the speed slider without arming or moving the robot.
- Uploading an actual fixture PNG and saving a new object through the real API.
- Slider/checkbox target dimensions, landscape Arm visibility and horizontal overflow.

An intermediate change enlarged the slider target but pushed Arm below the
900×420 viewport; two existing tests failed. The speed label/value/slider were
then placed in one row with no extra label margin, retaining a 44px target.
The complete suite passed afterward. This failure was fixed, not removed from
acceptance. Earlier audit-harness failures were an incorrect FileList assertion
and checking fixture availability before pairing finished; both were corrected.
Their logs remain under the ignored run directory.

`make check`, `make test` (184 passed; one existing Starlette/httpx warning),
`make app-build`, `make app-test` and `make build` pass. A final three-test capture
run records viewport-sized screenshots. Source-check/build/behavior evidence is
separate from visual inspection: desktop, landscape and portrait screenshots were
opened and reviewed. Browser tests do not measure general usability or establish
that the overall Observe layout is now good.

Firefox/WebKit selectors and forced-color behavior are implemented but not executed
in those browsers or a physical accessibility setup in this run. Native popup menus
and system dialogs may still differ by platform. There is no new dependency,
paid API, model worker, Docker container, robot actuation or public tunnel. The
owned temporary test server shuts down after each Playwright run.

## Remaining UX work

Observe still places too much explanation before the camera. This control audit
does not fix that workspace composition. The next layout pass should preserve
visible experimental/failure disclosure while moving detailed diagnostics into
an accessible secondary panel, keeping the actual camera and current action in
view. No model failure should be hidden to improve the screenshot.
