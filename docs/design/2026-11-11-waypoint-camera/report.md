# Camera-first Waypoints workspace

## References

- QGroundControl Fly View puts the video or map in the foreground and keeps camera
  tools separately accessible. Waypoints uses a local expansion control while
  keeping the existing global Stop accessible. [QGroundControl Fly View](https://docs.qgroundcontrol.com/Stable_V5.0/en/qgc-user-guide/fly_view/fly_view.html#display-video)
- DJI Fly gives the shutter its own action on the camera screen and opens captured
  media through an explicit Playback action. Waypoints keeps capture and still
  review separate. [DJI Mavic 3 User Manual, Camera View](https://dl.djicdn.com/downloads/DJI_Mavic_3/DJI_Mavic_3_User_Manual_v1.4_en.pdf#page=54)
- Spot's tablet uses live body cameras as the main view, with separate task and
  status panels. Waypoints reserves its side panel for query, path and captured
  evidence. [Spot Instructions for Use, section 5.8.1](https://d3cjkvgbik1jtv.cloudfront.net/translations/spot-5_1/spot-user-manual-en.pdf#page=99)

These are interaction references. The implementation uses the existing SCOUT
camera, Manrope, graphite surfaces, amber capture action and Lucide controls.
Copies of the three source documents are retained in the ignored run directory.

## Interaction contract

The live camera stays mounted across capture, inference, path, expansion and
still review. **Capture & run** submits the already painted frame ID with the
operator query. The camera rail announces capture, running, result or error.
The path panel opens with the job and draws robot-local coordinates from its
result. The operator opens **Probe input** to load the exact immutable JPEG
in the task panel, alongside the still-running live view.

In expanded landscape mode, the shutter and status move to a right-hand rail.
The viewport preserves all source pixels. The global Stop remains visible.
Expand/collapse is local view state and preserves the existing motion and native
navigation policies. The plot fits the initial landscape panel and its coordinate
table remains available on demand. Backend, sampling and actuation contracts
are unchanged. This remains a snapshot prediction workflow without DAM.

## Actual app evidence

[900×420 screen recording](waypoint-camera.mp4) from Chromium, live Gazebo and
the previously qualified [experimental MiniCPM INT8 worker](../../research/2026-11-11-siglip-int8-app/report.md).
The exact camera pixel rectangle increased from approximately 269×202 to 400×300
on expansion (4:3 source, contain fit). The same camera element remained
connected and painted 27 distinct frames after capture before the hash check.
The browser's consumed camera JPEG, the separately opened frozen JPEG and the
original worker input shared one SHA-256. The real request returned eight
waypoints. The robot stayed in shadow mode.

- [Expanded camera](expanded-900.png)
- [Running inference](running-900.png)
- [Probe input beside the live feed](probe-input-900.png)

The recording preserves a layout defect under the plot. An overly broad SVG
selector also sized the coordinate disclosure icon. The selector was narrowed
after capture and the regression exercised in the disposable CPU browser test.
The final video is the actual recorded model run, with that defect visible.
Raw captures, browser geometry, frame hashes, worker logs and build/test logs
are retained in `runs/2026-11-11-waypoint-camera/`.

The temporary worker and Gazebo session were stopped at the user's request.
The temporary container and ports were removed and GPU free memory returned to
its initial readings. The phone deployment was not changed.

## Native view-obstruction reduction (CPU/UI follow-up)

A subsequent CPU-only UI pass (`runs/2026-11-11-waypoint-camera/ui-handoff/` and
`runs/ui-handoff/static`) locked the console to a fixed landscape controller
enclosure (`sensorLandscape` in `AndroidManifest.xml`, `"orientation":
"landscape"` in `manifest.webmanifest` and runtime `screen.orientation.lock`),
eliminated web-page scrolling/resize handles (`user-select: none`,
`textarea { resize: none }`, `.waypoint-pane-scroll { overflow: hidden }` with
in-place `.waypoint-overlay-sheet` disclosure cards) and reduced camera chrome:

- **Inline workspace tabs:** `Mission tools` (`Waypoints`, `Station search`,
  `Checklists`), `Memory tools` and non-camera `Observe tools` move into
  `.topbar`, removing the 44 px secondary tab row above the camera workspace.
- **Right-rail capture and Drive dock:** `.camera` occupies the full height of
  column 1 (`grid-row: 1 / -1`) while `.waypoint-capture-bar` docks at the
  bottom of column 2 (`x: 656..900` at `900×420`, `x: 600..844` at `844×390`,
  `x: 423..667` at `667×375`), placing **Capture & run** / **Cancel publication**
  and **Drive** under the right thumb in both regular and expanded modes.
- **Corner-anchored expansion and perimeter HUD pills:** `.waypoint-expand`
  (`44×44`) sits at the top-right corner of `.camera` (`top: 4px; right: 4px`)
  while `.camera-head` (`22 px`) and `.frame-strip` (`22 px`) render as
  corner-anchored transparent-container perimeter pills in both regular and
  expanded modes, raising the `900×420` regular 4:3 image to `480×360` and
  expanded to `496×372`.
- **Job-bound result notice and fixed Path / Probe input cards:** when a
  snapshot completes, `.waypoint-result-notice` (`Open result · #<frame_id>`,
  carrying `data-job-id`) offers a one-tap jump to the matching `Path` pane and
  clears on click, after 6 s, or immediately on a new capture, cancellation,
  error, backend fault or disconnect. `Source` and live `Input age upper bound`
  sit directly under the trajectory plot while `Waypoint coordinates` and
  `Run details` open as fixed in-place `.waypoint-overlay-sheet` cards without
  scrolling.

| Viewport | Regular `.camera-image` | Regular 4:3 image (`contain`) | Expanded `.camera-image` | Expanded 4:3 image (`contain`) | Regular `Capture & run` | Expanded `Capture & run` |
|---|---|---|---|---|---|---|
| `1440×900` | `1072×840` | `1072×804` | `1228×852` | `1136×852` | `1137,850` (`216×44`) | `1293,100` (`139×44`) |
| `900×420` | `600×360` | `480×360` (was `269×202`) | `688×372` | `496×372` (was `400×300`) | `665,370` (`148×44`) | `753,100` (`139×44`) |
| `844×390` | `544×330` | `440×330` | `632×342` | `456×342` | `609,340` (`148×44`) | `697,100` (`139×44`) |
| `667×375` | `367×315` | `367×275` | `455×327` | `436×327` | `432,325` (`148×44`) | `520,100` (`139×44`) |

### Rendered UI screenshots (`UI fixture · no model inference`)

- `900×420` regular (`480×360` contained 4:3 image): [ui-handoff-query-900.png](ui-handoff-query-900.png)
- `900×420` expanded (`496×372` contained 4:3 image): [ui-handoff-expanded-900.png](ui-handoff-expanded-900.png)
- `900×420` job-bound result notice (`Open result · #<frame_id>`): [ui-handoff-notice-900.png](ui-handoff-notice-900.png)
- `900×420` Path pane: [ui-handoff-path-900.png](ui-handoff-path-900.png)
- `900×420` Probe input pane: [ui-handoff-probe-input-900.png](ui-handoff-probe-input-900.png)
- `844×390` landscape regular (`440×330`) & expanded (`456×342`): [ui-handoff-query-844.png](ui-handoff-query-844.png) · [ui-handoff-expanded-844.png](ui-handoff-expanded-844.png)
- `667×375` landscape regular (`367×275`) & expanded (`436×327`): [ui-handoff-query-667.png](ui-handoff-query-667.png) · [ui-handoff-expanded-667.png](ui-handoff-expanded-667.png)
- `1440×900` landscape regular (`1072×804`) & expanded (`1136×852`): [ui-handoff-query-1440.png](ui-handoff-query-1440.png) · [ui-handoff-expanded-1440.png](ui-handoff-expanded-1440.png)

![900×420 regular Query view](ui-handoff-query-900.png)

![900×420 expanded camera view](ui-handoff-expanded-900.png)

![900×420 job-bound result notice](ui-handoff-notice-900.png)

![900×420 Path view](ui-handoff-path-900.png)

![900×420 Probe input view](ui-handoff-probe-input-900.png)

![844×390 regular Query view](ui-handoff-query-844.png)

![667×375 regular Query view](ui-handoff-query-667.png)

![667×375 expanded camera view](ui-handoff-expanded-667.png)

These follow-up measurements and screenshots in
`docs/design/2026-11-11-waypoint-camera/ui-handoff-*.png` and
`runs/2026-11-11-waypoint-camera/ui-handoff/` were captured against the
disposable synthetic browser server (`UI fixture · no model inference`). They
establish software/UI layout and lifecycle behavior only, not new model
inference, Gazebo execution or physical-phone qualification.
