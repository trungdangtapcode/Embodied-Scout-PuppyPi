# Furnished room: actual Gazebo camera and operator console

Date: 2026-11-03 JST. User request: improve the sparse rendered room while
preserving the actual Gazebo rendering path. This is a scene/asset upgrade, not
an AI, mapping, world-model or physical-robot result.

## What changed

The default `make gazebo` world is now `furnished_room_v1`: wood flooring, a corner
sofa, coffee table and vase, bookshelf, window, muted wall panels and wall art.
The two color props remain authored test objects, moved outside the initial
forward lane. Directional daylight, fill light and native shadows are configured
in SDF. Camera resolution changes from 640×480 to **960×720**; its mount, lens,
FOV and timestamp path remain unchanged. The camera remains near floor level
because it is attached to the real vendor robot model, not an elevated showcase
camera. The external Gazebo GUI has a separate room overview.

Original mesh/texture assets are copied byte-for-byte, with licenses and SHA256
records in the [asset attribution](../../../robot_runtime/vendor/room_assets/README.md)
and [manifest](../../../robot_runtime/vendor/room_assets/provenance.json):

| Source | Actual reuse | Pin / license |
| --- | --- | --- |
| [AWS RoboMaker Small House World](https://github.com/aws-robotics/aws-robomaker-small-house-world/tree/dd44be6205b2e6577bf641300dacc1699cb2ca81) | SofaC, CoffeeTable, Vase and RoomWindow original SDF/DAE/textures; FloorB original wood texture | `dd44be6205b2e6577bf641300dacc1699cb2ca81`; original Amazon permissive notice retained |
| [OSRF Gazebo models](https://github.com/osrf/gazebo_models/tree/8163eb4b5e7e21985c6591d1c0bfb56468c0093f/bookshelf) | Original bookshelf SDF/configuration; installed Gazebo wood material | `8163eb4b5e7e21985c6591d1c0bfb56468c0093f`; CC BY 3.0, Nathan Koenig |

The project authors room placement, walls, books, color props and geometric wall
art. A separate OGRE material tiles the original wood texture. The floor overlay
is visual only; the unchanged original ground plane supplies contact physics.
Furniture is forced static, following the AWS README's warning about unqualified
inertias. No claim of furniture manipulation or scanned-room reconstruction.
The AWS repository is archived; only its assets are reused, not its application
stack. Vendor robot meshes, joint limits, inertias, controllers and gait are unchanged.

## Actual screenshots

These are unretouched runtime captures, not mockups or generated presentation art.
The app images and GUI depict the same furnished-world configuration. GUI and
body camera have different positions and capture times; they are not pixel pairs.

![Body-mounted Gazebo RGB delivered by the app](camera.jpg)

![Landscape browser control](phone-landscape.png)

![Actual Gazebo GUI and PuppyPi in the room](gazebo-world.png)

[Full desktop screenshot](desktop.png). Historical two-box images are preserved
in the [original report](../2026-11-03-gazebo-app/report.md); they are not relabeled
as this new scene. The earlier [independent source proof](../2026-11-03-gazebo-app/source-proof.md)
is unchanged-camera-path evidence, not a new byte-pair comparison of this room.

## Execution and measurements

Source acquisition/inspection, pre-implementation acceptance, authoring helper,
build/check logs and evaluation scripts are retained under ignored
`runs/gazebo-room-2026-11-03/`. Checkouts are `.upstream/aws-small-house/` and
`.upstream/gazebo-models/`. The manifest records each source path and hash.
Runtime assets total approximately 3 MB; no model weights or paid APIs are used.

The first full furnished-room session is
`runs/gazebo/20261103-030300-7a9d91b7/`, browser `browser-1793642589031/`.
It passes all **11 unchanged development gates** from the original Gazebo test.
See [first evaluation](evaluation-first.json). It records:

- Forward +0.157 m; reverse −0.214 m over approximately 8 seconds each.
- Left/right yaw +0.722/−0.879 rad, with translation drift; not exact velocity control.
- Stop disarms; pause/resume and reload do not rearm. One expected stale-authority
  rejection during pause is retained, rather than hidden as zero errors.
- 991 status samples over 66.592 s; source age P95 **at the host** 349 ms.
- Maximum control step 40 ms, under the unchanged 80 ms gate; no backend fault.
- A separate stationary 20.97 s capture delivers 105 distinct frames, **4.96 FPS**.
  Capture-to-browser paint-event P50/P95 is **153/265 ms**, maximum 378 ms.

The paint event follows image decode and requestAnimationFrame; it does not
instrument physical display scan-out. Both clocks are on the same host. These
are local Chromium measurements with CPU rendering, 8-CPU/4-GiB container limits,
AI off and no `gzclient` during measurement. They are not input-to-motion latency,
physical-phone measurements, Internet performance or a long-duration load gate.
The separate GUI consumes rendering resources; its displayed FPS is not stream FPS.

## Final packaging repeat

After moving the texture resource out of the model directory, a fresh session
`runs/gazebo/20261103-030803-8e5381a8/` repeats all **11 gates: PASS**.
The [final evaluation](evaluation.json) records 993 status samples over 66.553 s,
source-age P95 at host 367 ms and maximum control step 40 ms. No browser error
or backend fault occurred. A separate 21.28 s stationary capture delivers 107
distinct frames: **4.98 FPS**, capture-to-paint-event P50/P95 **179/291 ms**,
maximum 337 ms. This repeat uses the same unchanged acceptance thresholds.

Current image:
`sha256:841393c71b679ec51e6d7b690e6a5eef60bc53094fddf71f6db416afa9f822f6`.
The final GUI no longer reports a missing model configuration. Native OGRE logs
record the actual AWS texture loads; required asset checks are not just inventory.
The unavailable online model-database warning remains expected because remote
model download is explicitly disabled. Screenshots above are from this repeat.

## Failures retained and fixed

- Development scene first placed the sofa facing away and an overview outside
  the walls. The actual screenshots are retained in
  `runs/gazebo/20261103-025435-d49825f1/`. Only furniture was repositioned during
  layout development; the robot was never teleported. Final SDF starts with the
  chosen furniture placement. Overlapping skirting visuals were separated.
- The first capture helper used the wrong state key (`frame` instead of
  `camera`), stopped with TypeError and produced no camera/latency verdict.
  It was corrected against the actual `/api/state` payload and rerun.
- A fault-injection command initially omitted Docker stdin forwarding and failed
  parsing empty JSON. The corrected actual container probe removes the required
  sofa texture and stops scene preparation with `Required room asset is missing`.
  Offline tests also corrupt a texture and reject unknown scenes; no empty room
  or alternate renderer substitutes for failure.
- The first GUI complained that a texture-only directory under its model search
  path lacked `model.config`. Rendering loaded that texture, but packaging was
  wrong. It was moved to a separate texture-resource directory; the original
  texture bytes and world geometry are unchanged. First-run evidence is retained.

No optional AI worker ran, and old identity/gallery qualification does not apply.
Public-tunnel acceptance remains **FAIL** from the previous transport probe;
this visual upgrade does not resolve it. Physical deployment and the broader
capability-integrity review remain open.

## Reproduce

```bash
make gazebo-setup
make gazebo
```

The current prepared image can use `make gazebo` directly. Rebuild after source
changes; the launcher verifies source/image identity and will not silently rebuild
or choose another renderer. For the original simple authored diagnostic world:

```bash
.venv-dev/bin/python scripts/gazebo_session.py run --scene diagnostic_room_v1
```

This selection is explicit; it is never a failure fallback. The older `make phone`
command still selects its separate kinematic renderer. `make phone-gazebo` selects
this Gazebo room but remains experimental for Internet control.

## Verification and cleanup

- `UV_NO_SYNC=1 make check test build`: PASS; 163 Python tests, one existing
  Starlette/httpx dependency warning. Default tests use no ROS/GPU or model API.
- Both actual furnished-room browser/dynamics runs: 11/11 gates PASS; separate
  native asset-removal probe fails explicitly as intended. Desktop and landscape
  screenshots inspected. Frontend source was unchanged; no new app unit-test or
  frontend-build result is claimed.
- Selected source files are retained unchanged with their license notices; all
  runtime-owned sources/profile/image identity are recorded in session manifests.
- All three room-development containers, their apps, native GUI/Xvfb and ephemeral
  screenshot packages are stopped/removed. Three superseded owned image IDs and
  13 explicitly identified room-build cache records were targeted for removal.
  The temporary build context was deleted. No global Docker prune was used.
- Retained: current reusable image `puppypi-gazebo-runtime:v1` (`841393c71b67`),
  actual upstream source checkouts/assets/materials and execution artifacts.
  Unrelated containers and the older user phone session on port 18080 were left
  intact. [Cleanup inventory](cleanup.json) records zero remaining task containers.
