# LightNav-0.5 with the physical PuppyPi camera in Scout

Scout served an authenticated Waypoints preview backed by real PuppyPi
camera frames and the official LightNav-0.5 GPU service. The browser
successfully paired, triggered inference, displayed ten waypoints, and
retrieved the exact frozen input image through both localhost and the
HTTPS tunnel. The physical relay and Scout both had motion authorization
disabled.

## Executed path

1. The existing vendor Noetic container on the Pi delivered
   `/usb_cam/image_raw` to the project's camera-only ROS 1 relay. The host
   checked the selected relay identity `lightnav-preview` over SSH port
   2223 and read frames through its dedicated local forward.
2. Scout froze one fresh displayed JPEG per request. The existing
   Waypoints admission still allows one in-flight inference and retains
   source frame identity, input bytes and source age. Live camera
   monitoring and the frozen inference input remain separate.
3. The explicit `PUPPYPI_WAYPOINT_BACKEND=lightnav05` profile sent
   `login`, `reset` and `next` to the original WebSocket service over
   the authenticated GPU SSH forward on port 2224. Scout checked the
   `vlnce` reply contract, ten finite robot-relative waypoint poses and
   0.1 s per waypoint. It retained the raw tokens and Stop flag.
4. The GPU container ran original `lightnav-serve` on the RTX PRO 6000
   Blackwell with the pinned BF16 model, HF SDPA, the pinhole camera
   profile and the default `point_turn` embodiment. The episode receives
   one image per operator request. The default embodiment remains
   uncalibrated for PuppyPi.

The GPU container was started from image
`sha256:46dc35a6a8e7f33b2368367260a787954b85df2dd86c4e6aab661f02aa4eca2b`,
source `56fceb8ee07b0cdbc46230719829bf0813a7fe33` and previously verified
checkpoint `1e850805d8a4512e06a01a2492b477ab88ff942c`. The inference
listener bound to its host's loopback. The public HTTPS origin exposed
the authenticated Scout operator console. It returned 401 for an
unauthenticated Waypoints request.
[Author protocol](https://github.com/lightorigins/LightNav-0.5/blob/56fceb8ee07b0cdbc46230719829bf0813a7fe33/docs/PROTOCOL.md).

## Observed browser probes

Each request used the actual Pi image displayed at capture time. The
Playwright browser opened the Waypoints result and read all ten rows. It
also checked the frozen JPEG hash against the completed job.

| Browser origin | Exact instruction | Endpoint `[x_m, y_m, yaw_rad]` | Model Stop | Scope |
| --- | --- | --- | --- | --- |
| Local | `Move straight forward. Do not turn.` | `[1.256, -0.499, -0.110]` | False | Forward proposal with rightward deviation |
| Local | `Move straight backward. Do not turn.` | `[0, 0, 2.903]` | False | Left turn in place, reverse failed |
| HTTPS tunnel | `Stop immediately. Stay still.` | `[0, 0, 2.885]` | False | Left turn in place, language Stop failed |

Browser hosting and live physical-camera inference passed for these
three manual snapshots. Learned Stop and reverse failed the observed
physical-image probes. These are prediction results. The motion system
remained disabled throughout the session and physical execution is
unqualified.

Run logs, frame hashes, private camera evidence, container receipt and
browser screenshots are retained under
`runs/2026-12-10-lightnav-physical/`. The live endpoint and pairing code
are session credentials and belong in the operator's session.

## Manual Drive follow-up

The preview originally reported “Waiting for fresh camera” on Drive when
the session configuration prohibited motion. The operator saw the right
panel move as the stale-image message appeared and disappeared. The
subsequent floor trial explicitly enabled manual Hiwonder Normal Drive.
LightNav remained a prediction-only workspace.

The original offboard console obtained about three distinct frames per
second over nine seconds. Pi-to-host frame request round trips in this
sample were 175–516 ms. A Forward reached the installed Hiwonder
autogait topic. The host reported a command acknowledgement timeout, and the
Pi relay recorded a later zero publication.

Scout then ran on the Pi and retained the same operator loopback origin
through SSH forwarding. The Pi-local camera requests took 6–11 ms across
ten sampled states. The real browser painted 31 frames during the roughly
seven-second readback. A commissioning run with the 450 ms Arm eligibility
window reproduced `STALE_CONTROL`. With an explicitly configured 2.5 s
Arm window and 2.5 s displayed-frame limit, Chromium armed at zero and
disarmed successfully. LightNav login through the private GPU forward
also succeeded after one transient failed health read. No new inference
job was submitted on the relocated host.

The operator's sustained-drive trial still failed. A real motion command
arrived with a challenge age of 547.6 ms, against the 450 ms active-motion
limit. Its source image was 1.18 s old and inside the configured image
limit. Subsequent `NOT_CONTROLLER` replies followed revocation. The
cause of the remaining transport delay within the forwarded browser path
was not isolated. There is no sustained physical motion or physical
stopping distance qualification. The robot was powered off after the test,
and the experiment's private forwards and GPU container were stopped.
