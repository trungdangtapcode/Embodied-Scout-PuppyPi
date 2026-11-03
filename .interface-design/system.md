# SCOUT Mission Console visual system

Accepted direction: a graphite camera instrument for operating PuppyPi. Landscape
phone use is primary; desktop supports reading evidence, portrait remains usable.
Implemented reference: `docs/research/2026-11-03-mission-console/report.md`.
Generated ideation is historical design material, never application evidence.

## Tokens and hierarchy

- Shell: graphite `#191c1e`; camera: optical black `#0b0d0e`; text: `#eef0eb`.
- Amber `#eeb660`: explicit authority/selected interaction. Red `#da4c3d`: Stop.
- Reuse existing CSS tokens in `field-console.css` and `mission-console.css`;
  do not introduce a second independent palette or decorative gradients/glass.
- Body: Manrope. Instrument headings: Barlow Condensed. Numeric command and frame
  evidence use the existing compact readout treatment, not large marketing titles.
- Base spacing: 4px. Primary touch actions: at least 44×44px. Flat dark surfaces,
  thin separators and restrained radii, without decorative shadows or card grids.

## Repeated patterns

- Stable five-item navigation: Drive, Observe, Missions, Memory, Replay. Landscape
  uses a narrow left rail; portrait uses bottom navigation with content clearance.
- The header retains Stop, locale and globally available Source/Health utilities.
  Opening utilities requests Stop; closing them must never silently arm controls.
- Video uses contain, preserving the complete source image. Camera/source identity
  and displayed-frame age accompany it. Masks belong to their processed frame.
- Drive uses a compact command rail beside video: button/joystick input mode,
  explicit speed cap, requested-command readout and prominent Arm/Stop authority.
- Observe/Missions/Memory have contextual tabs; one task panel at a time on phones.
- Capture carries the actual frame ID across Memory and Replay. Evidence uses
  timestamps, provenance and clear unavailable/failed states rather than badges
  that imply verified AI, live location or measured physical motion.
- Source/Health, replay JSON and model failures must wrap on narrow screens.
  Do not truncate critical errors merely to improve a screenshot.

## Verification

Inspect actual desktop, 900×420/667×375 landscape and 390×844 portrait screenshots.
Use the disposable synthetic browser suite; keep native Gazebo screenshots and
physical-phone claims distinct. A polished interface cannot upgrade a failed
model, temporal, research-source or physical acceptance gate.

## Shared controls (2026-11-03 audit)

Use `UIControls.tsx` for Select, Checkbox and DisclosureSummary; their semantics
remain native. Use actual pinned Lucide SVGs for action/status icons, not Unicode
look-alikes or emoji. Normal punctuation, units and locale text remain unchanged.
Style controls through `controls.css` and existing semantic palette tokens:
44px target height, 6px control radius, 18px action icon, 16px chevron, 20px checkbox
indicator with 14px checkmark. Checkbox focus stays visible on its indicator.

Keep slider/file inputs out of generic text-input styling. Range thumbs/tracks and
file-selector buttons share the theme; retain native input behavior and form data.
Native select menus, OS file/date dialogs and number steppers are intentional
platform interfaces, not a claim of identical appearance across browsers. Avoid
hand-rolled popup/keyboard behavior just to replace their chrome.

A larger hit target must not push Arm/Stop outside the landscape viewport. The
900×420 speed cap uses a single label/value/slider row; verify 667×375 too. Current
control screenshots and limits: `docs/design/2026-11-03-control-audit/report.md`.
The Observe camera hierarchy remains unresolved by this component repair.
