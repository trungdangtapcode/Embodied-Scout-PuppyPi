# Pi-local browser control and measured loopback ACKs

Date 2026-11-19. The user approved moving the existing operator console onto
the physical PuppyPi. The Pi received the deployment and the local command
benchmark passed. Browser and movement acceptance are pending.

## Execution path

Chrome on the operator laptop uses its loopback URL. A direct SSH forward from
that laptop to the PuppyPi hotspot carries the browser traffic. The app on the
Pi sends velocity and camera requests through separate loopback sockets to the
existing ROS 1 relay on port 18765. The relay runs in the installed Hiwonder
Noetic container, which uses host networking. It calls the actual installed
vendor ROS interfaces. The laptop forward carries no app-to-relay round trip.

The selected app is the existing physical console through
`teach_and_find.mobile --robot relay --prepare-relay`. It binds to Pi loopback
port 18082. Camera and command endpoints both select `127.0.0.1:18765`, with
separate connections. The existing pairing, 250 ms nonzero ACK deadline,
450 ms host lease, 300 ms relay watchdog, one-second commissioning burst, and
2.5 s displayed-frame gate remain in effect. AI workers are disabled.

## Operator access

Join the PuppyPi Wi-Fi on the operator laptop. Run this in the laptop's local
PowerShell or terminal while connected to the hotspot:

```powershell
ssh -o ExitOnForwardFailure=yes -L 127.0.0.1:18082:127.0.0.1:18082 pi@192.168.149.1 "tail -n 20 -f /home/pi/scout-local-20261119/console.log"
```

When the remote log reports `Uvicorn running` after zero preflight, open
`http://127.0.0.1:18082` in Chrome, use the new pairing code in that terminal,
and keep the forwarding session open. Check that Drive has a fresh camera
and enabled Arm. A browser cookie from the earlier public tunnel belongs to
that origin and is separate from this login. Leave the old public console
stopped when running this trial so it cannot issue competing motion.

## Deployment receipt and acceptance

Observed target: ARM64, Python 3.11.2, PuppyPi `wlan0` at `192.168.149.1`.
The app source, built frontend and Python wheels were staged from the workspace
and verified on the Pi against `source.sha256`. The installed runtime uses a
dedicated venv with the Pi's existing native OpenCV 4.9.0, NumPy 1.24.2, Pillow
10.2.0, psutil 5.9.4 and Matplotlib 3.8.2. App HTTP/runtime wheels came from the
workspace's app lock export, including FastAPI 0.162.0 and Uvicorn 0.54.0. The
MCAP wheel is from the project's pinned source. This is a bounded camera/Drive
profile using the installed native packages, not a full project environment
qualification. The device's wall clock differs from the development host.
Loopback timing uses the Pi's monotonic clock.

The actual deployed controller chain accepted 30 zero-only relay requests
within 250 ms, under concurrent real camera reads. Median was 1.54 ms, P95 was
8.40 ms, maximum was 8.81 ms, and the probe saw 19 distinct camera frames with
no reported camera-read errors. This measures Pi-local zero ACK latency rather
than browser latency, nonzero command latency, or physical stopping. No
nonzero motion was sent during the cutover or probe.

Pi launch returned PID 8097 at the time of deployment under
`/home/pi/scout-local-20261119/`. Check current identity before process signals.
The pre-existing offboard console and its public Cloudflare process were stopped.
The reverse administrative SSH path disconnected before the Pi-hosted HTTP and
WebSocket checks could complete. Pi app startup log, browser camera and
operator Arm cannot yet be claimed as passed. Use the direct operator connection
to read the actual startup result, followed by a bounded operator trial and
signed physical displacement observation. Do not launch a second console to
work around a failed preflight.

The workspace retained the bundle, dependency export, source manifest and raw
measurements in ignored `runs/2026-11-19-pi-lan/`. This profile has its own Pi
local data directory. Existing host Library data remains in `data/physical-pi/`.

On the user's subsequent retry, a brief SSH session retrieved the original Pi
log. The zero preflight and Uvicorn startup on PID 8097 had both succeeded.
However, the Pi reported no listeners on either 18082 or 18765 during the retry,
and the Pi-local health request returned connection refused. This verifies
historical startup only. The cause of process loss has not been established.
Restart only the project-owned relay and console after SSH is usable, checking
that the vendor ROS container is online first.

On the next retry, the Raspberry Pi reported an uptime of about five minutes.
The original ROS container was running. The project relay was restarted and the
Pi-local console relaunched. The initial seven-second health probe expired, then
the subsequent probe found both listeners and an HTTP 200 health reply. An
authenticated client running on the Pi fetched a genuine JPEG and received
WebSocket status with a fresh camera (~89 ms at that read), control ready, zero
acknowledged and authority disarmed. The receipt is on the Pi at
`/home/pi/scout-local-20261119/local-readiness.json`. Windows hotspot access and
body displacement have yet to be verified. Use the latest pairing code after
the restart.

## Windows Drive limit reported as a transport fault

The Windows operator reproduced the fault in Chrome through the Pi's private
SSH forward. The screenshot showed a live camera, 4.9 FPS and 216 ms displayed
age, while the command fault reported `ConnectionError`. The Pi relay stayed
online. Its log shows the final series of 1.2 cm/s forward publications starting
at Pi monotonic 471.673 s, the last at 472.643 s, then zero at 472.727 s. The
preceding four matching adapter receipts took 4.00, 3.75, 4.22 and 6.65 ms.
The subsequent nonzero request had no receipt. This sequence fits the one-second
commissioning cutoff. The old relay closed its command socket on this rejection
without recording the cause, so the historical branch cannot be confirmed from
the old log alone. The Pi wall-clock date in the screenshot was out of sync.

The ROS 1 adapter now signals the existing commissioning cutoff to the relay.
The relay publishes zero on both vendor velocity topics before returning a
distinct receipt and retiring the command peer. The app revokes the motion lease,
clears held input and displays **Drive limit reached. Release the input, then arm
again.** A genuine transport error continues to require explicit recovery. The
one-second cap, 300 ms relay watchdog, 450 ms host lease and 250 ms nonzero ACK
deadline retain their original settings. The active gait remains the installed
Hiwonder ROS 1 controller.

The revised relay and app were installed together on the Pi. Pi-local HTTP
returned the new JavaScript bundle index and a real JPEG. Authenticated state
reported physical mode, fresh camera, ready, disarmed and zero preflight
acknowledged. Runtime and socket regression tests reproduced the cutoff with
test publishers and verified that stale held input could not drive afterward.
The browser regression verified the dedicated message and absence of the
Recover action when the limit receipt arrives. After deployment the operator
reconnected and the actual Pi relay logged 40 nonzero publications. The most
recent ten command traces with first adapter receipts took 2.91–11.76 ms
between host send and acknowledgement. The final state was operator Stop,
disarmed, ready, zero acknowledged and no transport fault. That first trial
did not hit the cutoff. In a subsequent Windows Chrome trial, the Pi logged
16 forward publications at 1.2 cm/s and then published zero 1,059.35 ms after
the first publication. The typed cutoff receipt immediately followed the
zero. The operator screenshot showed **Stopped · zero acknowledged** and
**Drive limit reached**, with Arm available and no Recover action. Measured
physical body displacement remains unverified.
Deployment source hashes and runtime identities are in the Pi's
`/home/pi/scout-local-20261119/burst-readiness.json`.

## WonderPi comparison after continued stepping in place

The operator still observed no Scout body translation, while reporting that
the manufacturer's phone app can drive the same kit. This leaves physical
locomotion FAIL. The November 19 transport repair does not resolve it.

The Pi itself reported `wlan0=192.168.149.1/24`. Live socket ownership and the
backed-up installed source distinguish the following ports:

| Port | Actual service on the kit |
| --- | --- |
| TCP 9090 | Vendor ROS 1 `rosbridge_websocket` |
| TCP 8080 | Vendor `web_video_server` |
| UDP 9027 | Vendor device discovery in `hiwonder-toolbox/find_device.py` |
| TCP 9026 | Wi-Fi setup in `hiwonder-toolbox/remote.py`; endpoint accepts Wi-Fi credentials |
| TCP 18082 and 18765, loopback | Scout browser host and Scout ROS 1 relay |

[Hiwonder's WonderPi connection guide](https://docs.hiwonder.com/projects/PuppyPi/en/latest/docs/2.Quick_User_Experience.html)
documents direct hotspot use. The active ROS bridge is a candidate for the
WonderPi control connection; its presence does not identify the phone's actual
messages. The installed vendor controller has separate callbacks for plain
velocity, adaptive gait, PC gait and Twist inputs. Its bundled USB joystick
publishes to `/puppy_control/velocity/autogait`, which does not identify the
phone's topic. Scout currently submits `/puppy_control/velocity` at 1.2 cm/s in
the observed 60% Forward trial, publishes pose with each nonzero command, and
does not select a gait. All of these are concrete comparison points.

The live ROS bridge log later showed a WebSocket client connected at Pi
wall time 09:47:38.853, followed by a publisher connection from the bridge
to `/puppy_control` on `/puppy_control/velocity/autogait` at 09:48:04.935
and that client's disconnect at 09:48:05.290. This establishes a prior
adaptive-gait route through the bridge. The log does not identify the client
application or preserve velocity payloads.

Read-only ROS subscribers started on the Pi to record topic, publisher,
command value and monotonic time. A concurrent socket observer watched the
vendor ports. The reverse administrative link dropped before the observers
recorded any official-app traffic. The logs and exact diagnostic script are
retained in `runs/2026-11-19-vendor-app-trace/`. Confirm the phone's port and
release sequence in a WonderPi-only trial, then compare with a Scout-only trial.
Do not change the physical controller profile or limits from the presence of
a port alone.

The next capture confirmed Scout's actual ROS messages from
`/scout_ros1_edge_relay`: repeated Stand pose, forward at 1.2 cm/s on
`/puppy_control/velocity`, then zero on the physical relay's stop topics.
The operator identified the reported error as Scout in Chrome. A read-only
`/rosapi/get_time` call on port 9090 and a real JPEG still on port 8080 both
passed. The only socket seen on 9090 during that capture was the local
diagnostic probe. The intended reference is the WonderPi phone sequence,
including any setup call, topic, command range and release, followed by paired
physical displacement. The documented Hiwonder USB joystick profile is a
separate reference with its own speed range. The running kit's
`puppy.py` SHA-256 matched the acquired vendor source. A follow-up subscriber
also checked the bridge's `/connected_clients` topic, which reported no clients
at startup. No locomotion configuration was changed during these observations.

## WonderPi Normal drive profile

The WonderPi 6.0.4 Android package (`com.Wonder.Pi`, version code 37)
was acquired as an APKPure mirror copy of the signed release. The base APK
passed Android build-tools 36.0.0 signature verification v1/v2/v3 and SourceStamp
verification. Its SHA-256 is
`a412aaf5dbe8622119df189a7bb9f7aee14ffc4cafe669aac3846ba0c031f00e`.
The artifact and JADX 1.5.2 output are retained in the ignored
`runs/2026-11-19-vendor-app-trace/` directory. The package is the one listed by
[Hiwonder's download page](https://www.hiwonder.net/app-software). No Android app
or third-party code from the package was installed on the Pi.

The inspected control activities for PuppyPi and PuppyPi V1 agree on the
locomotion path. The app opens WebSocket 9090, calls `/puppy_control/go_home`
on entry, and publishes `puppy_control/Velocity` through
`/puppy_control/velocity/autogait`. Normal cardinal Forward is 16 cm/s and
cardinal turn is 0.52 rad/s, with zero lateral velocity. The hold timer runs
every 50 ms. The release sends a zero on the same topic. Normal movement does
not publish the pose per message. Pitch/height changes and optional arm reset
use separate handlers.

Scout adds an explicit `--wonderpi-normal` profile on the relay and the mobile
host. The relay calls the installed Hiwonder `go_home` service during
motion-enabled startup, waits for the autogait subscriber, then opens its
loopback command listener. The host selects the matching topic and sends the
bounded normal control envelope. Full cardinal inputs match the observed
release's speed values. Stop and the relay watchdog publish zero to that same
vendor topic. The host locks Drive on a profile mismatch and retains the camera.
Use the existing Scout proportional joystick, explicit Arm and Stop, 250 ms
nonzero-ACK deadline, 450 ms host lease, 300 ms relay watchdog and one-second
commissioning cutoff. This integrates the original locomotion callback; it
does not duplicate the phone client, optional arm reset or its exact timer.

The profile is opt-in because startup stands and the commanded speed is higher
than the previous desk trial. For the offboard launch, pass
`PI_ARGS=--wonderpi-normal` to `make pi-deploy` and
`PI_CONSOLE_ARGS=--wonderpi-normal` to `make pi-console` after preparing the
command forward. For the Pi-local launch, start the project relay with
`--allow-motion --wonderpi-normal` and the existing loopback console with
`--prepare-relay --wonderpi-normal`. Keep just one motion-enabled console. Verify
the zero preflight, real camera, correct profile, and disarmed control before
the operator test. On a clear floor, observe a short Forward pulse followed
by release and Stop, with fixed marks outside the robot to measure translation.

The software test drives the actual host lease and TCP relay with test ROS
publishers, verifying 16 cm/s reaches only the new topic and the cutoff sends
zero there. The operator confirmed the robot was on a table during deployment.
The Pi-local installation therefore runs `--wonderpi-normal` on both processes
with motion disabled. It returned the new frontend, actual camera JPEG, and a
matching profile with Drive disabled and disarmed. The relay does not call
`go_home` in this mode. Motion-enabled startup and measured body translation
remain pending.

### November 21 simulator rerun

The robot was unavailable. A fresh local Gazebo session used the existing
Hiwonder SDK QEMU backend, the original board pulse policy, vendor CAD
inertials and the `joystick-autogait` profile. Chromium selected 16 cm/s and
issued three approximately 0.81 s Forward holds. All three invoked
`VelocityAutogaitFun` and advanced the simulated body. Signed net forward
travel after release and Stop was 9.98, 11.15 and 9.83 cm. The final 650 ms
drift was under 0.06 cm in all three trials, each ended disarmed with a Stop
ACK, and no SDK fault was recorded during the trials.

This rerun checks the shared SDK callback and motion request in simulation.
The simulated controller transport, authority and virtual joints are those
of the existing Gazebo backend. It does not exercise the Pi ROS 1 relay,
the physical `go_home` service or physical stopping. Evidence and the
Chromium video are in ignored `runs/2026-11-21-wonderpi-sim/`.

The later interactive Windows Edge trial in the same session failed after
idle. Drive armed at 19:23:44.287 UTC and the 15 cm/s Forward intent reached
the Gazebo adapter. At 19:23:45.979 UTC, the Gazebo bridge waited 51.08 ms
against its 50 ms deadline while reading the SDK response header. The
simulator step was 30 ms against an 80 ms maximum and joint feedback age was
3.87 ms. The bridge latched the fault and revoked control. The SDK worker
logged `BrokenPipeError` after the fault timestamp, and the next browser
heartbeat received `NOT_CONTROLLER`. The camera was still fresh when read
back. At that readback, the session was disarmed without a Stop ACK and
explicit recovery was available.

The short scripted holds passed, but sustained interactive Drive remains
unqualified. The trace isolates the SDK response timeout and does not identify
the underlying delay source. See `operator-timeout.json` and
`operator-timeout-sdk.log` in the same ignored run directory.

### November 26 motion-enabled physical restart

The operator restored SSH and confirmed a clear floor. The Pi container and
vendor ROS nodes were already running, while both old Scout processes were
stopped. The staged motion package was activated using its saved source hashes.
The installed Hiwonder controller was subscribed to autogait and its
`go_home` service was available. The relay completed the standing service,
opened its local socket, and acknowledged the console's zero preflight.
Authenticated readback verified the fresh physical camera and the matching
`ros1_wonderpi_normal_v1` Drive profile, enabled, ready, and disarmed.
The local SSH forward on port 18082 returned healthy. Actual body displacement
and stopping require observation during the operator's first movement trial.
The activation receipt and relay trace are retained under
`runs/2026-11-26-physical-drive/`.

### November 26 operator trial: physical movement and two lockouts

The operator reported that the physical robot moved using Scout in Windows
Edge. The ROS 1 relay published forward and reverse commands at 16 cm/s to
the installed Hiwonder autogait subscriber. Across both Arm sessions the
23 recorded host-to-adapter acknowledgements took 2.5–14.8 ms. The final
readback was ready, disarmed and zero-acknowledged with no relay fault.
Zero acknowledgement confirms that the relay published zero. The run did
not measure body displacement or physical stopping time.

- **`command_expired`** appeared in the operator screenshot. The Pi accepted
  and acknowledged five neutral updates after the first Arm. The runtime
  recorded the stop 502 ms after the last accepted update, beyond its 450 ms
  lease. The next update reached the Pi 741 ms after the last accepted
  update and was rejected with `NOT_CONTROLLER`. The browser only sends
  updates in response to a control status message, with a 120 ms rate gate
  and a check for queued WebSocket bytes. The evidence proves a gap in
  accepted control updates. The sampled diagnostics do not isolate the
  source of the gap among status delivery, client scheduling and the uplink.
- **`commissioning_burst_ended`** followed the next Arm. The relay published
  reverse commands for approximately one second, then published zero and
  revoked Drive under the physical deployment's configured burst limit.
  This cutoff applies even when updates and acknowledgements arrive on time.

The inspected WonderPi 6.0.4 control path sends joystick updates to the Pi's
ROS bridge at a nominal 50 ms interval while held and publishes zero on
release. This path omits Scout's Arm/lease protocol and commissioning limit.
The Pi also ships a desktop `PuppyPi.py` application whose pose and servo
tools use the local Hiwonder SDK and servo calls. Those calls do not use
Scout. WayVNC was running during inspection, but the desktop program visible
in the operator's earlier VNC session was not identified live.

The retained run evidence includes `operator-control-diagnostics.json`,
`operator-relay-console.log`, `operator-drive-readback.json` and the operator's
local `image18.png`. The trial confirms operator-observed motion and exposes
a sustained-control acceptance failure. No control limits were changed.
