# Vendor joystick drive profile: implementation and isolated app execution

Date: 2026-11-15. The user asked for movement that matches the manufacturer
("giống chính hãng") and to "make it truly correct". This change implements the
manufacturer's own manual-control path in the Gazebo app. **Not yet deployed to
the live session**: the live restart was not performed and awaits the user's
confirmation. No physical robot was used.

## What changed

The new SDK profile `joystick-autogait` is now the default. It runs:

- the robot-backup `puppy.py` `VelocityAutogaitFun`, the callback behind the
  official `remote_control_joystick.py` topic `/puppy_control/velocity/autogait`;
- the boot gait `GaitConfigFast`, matching `puppy.py`'s
  `GaitConfig = GaitConfigFast.copy()`;
- `go_home` / Stand at start.

The callback receives a private copy of `GaitConfig`, which it mutates exactly as
on the robot. The host passes `--callback` to the guest from
`VENDOR_SDK_CALLBACKS`. The bridge and the scene reject a worker whose callback
differs from the selected profile; there is no fallback.

App drive mode `vendor_joystick` (`ControlGate`, `DrivePad`):

- **Speed:** forward/back speed is selectable from 5 to 25 cm/s; the default is 15.
- **Turns:** fixed ±20 deg/s, as in the original joystick.
- **Stick input:** the stick is quantized per axis, so forward+turn combinations
  are possible.
- **Host validation:** the host rejects turns other than -1/0/1 and nonzero
  forward speeds below 5 cm/s with `INVALID_MOTION`, then disarms.

The bridge and guest envelopes for this profile follow the 25 cm/s vendor
maximum. The existing deadman, lease, Stop and authority behaviour is unchanged.
The `stand-slow` / `stand-fast` profiles remain explicitly selectable, and the
physical relay is untouched.

## Verification

- `make check`, and `make test`: 305 passed, including the new joystick-envelope
  and callback tests.
- `make build`.
- `make app-build` into an isolated directory.
- `make app-test`: 76 passed, 1 failed. The failure was the Waypoints 667 px
  layout test, which then passed 3 of 3 times when rerun alone. That test is
  unrelated to this change and is load-sensitive.
- The Gazebo image was rebuilt.

Isolated real-app run: `runs/2026-11-15-joystick-app/`. The path was Chromium UI
→ host → relay → original ARM SDK (QEMU) → vendor model/launch → Gazebo. Net
travel was measured 1.5 s after STOP from read-only `ModelStates`.

| UI input | Command | Net forward / left / yaw |
|---|---|---|
| Forward button, 15 cm/s, 2 s | 15 cm/s | +26.5 / -0.9 cm / +0.1° |
| Reverse button, 15 cm/s, 2 s | -15 | -37.2 / +0.2 / 0.0° |
| Forward, 5 cm/s, 3 s | 5 | +10.4 / -0.4 / -3.2° |
| Reverse, 5 cm/s, 3 s | -5 | -18.6 / -0.3 / +0.7° |
| Turn left, 3 s | +0.349 rad/s | -6.5 / -0.6 / **+88°** |
| Turn right, 3 s | -0.349 | -5.8 / -0.8 / **-89°** |
| Stick forward+left, 15 cm/s, 3 s | 15, +0.349 | +34.5 / +19.0 / +61° |
| Stick forward+right, 3 s | 15, -0.349 | +27.6 / -23.4 / -72° |
| Stick back+left, 2 s | -15, +0.349 | -26.0 / +12.9 / -48° (vendor reverse-yaw convention) |
| Stick forward, 25 cm/s, 1.5 s | 25 | +42.9 / -3.0 / -2.8° |
| Stick back, 25 cm/s, 1.5 s | -25 | -35.8 / -0.5 / +3.9° |

Every trial ended unarmed, with zero acknowledged and no backend fault. The first
driver attempt pressed the stick before the UI had armed, so later stick trials
sent zero. This was a defect in the test driver, not in the app: the stick
correctly ignores input while locked. It was fixed by waiting for
`aria-disabled=false`, and the retained first result shows the zero commands.

## Status

| Gate | Result |
|---|---|
| Method fidelity: vendor joystick path | Implemented |
| Software execution through the app | PASS on the recorded isolated subset |
| Direction for all inputs, including arcs | PASS |
| Distance accuracy (forward under-travels, reverse over-travels) | FAIL / unqualified |
| In-place turns (about 45% overshoot, 6 cm backward drift) | FAIL / unqualified |
| Simulator physics, given the vendor model mass of 287 g versus the published 720 g | Unvalidated |
| Physical robot and actual phone | Not run |

Phone-width screenshots were not separately inspected; the browser suite covers
the slider layout.
