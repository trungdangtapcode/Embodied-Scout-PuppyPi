# Scout fleet console redesign

Date 2026-12-03. Research and proposed implementation contract.

The product should have one operator console with one sign-in and a robot
selector inside Drive. Host administration remains a separate authenticated
surface. The target deployment contains two physical PuppyPis and one Gazebo
PuppyPi. Initial execution acceptance uses three real Gazebo/Hiwonder SDK
instances. Physical acceptance requires access to both physical units.

## What the current demo established

The previous three-simulator test established independent runtimes, camera
sources, Drive command paths and stores on one host. The page on port 18085
linked to separate operator consoles, each with a separate pairing session. It
left fleet sign-in, robot selection, authority handoff and fleet administration
unimplemented. Its single-connection HTTP server also stalled on an idle
accepted socket while the three underlying consoles still returned HTTP 200.
[Host diagnostic and evidence](76-module-dashboard.md#multi-robot-host-diagnostic)

In a fresh Chromium context, pairing to the live console on port 18081 and
reading its state returned 200. Pairing to port 18281 and reading its state also
returned 200. Returning to 18081 returned **401**. Both consoles issue
`puppypi_session` for the same host and path. Cookies use host and path scope
rather than port scope. This is an observed session collision in the demo.
The test issued no motion commands. Evidence is stored at
`runs/2026-12-03-fleet-redesign/chromium-cookie-probe.json`.
[Scout session code](../teach_and_find/mobile/api.py)
[RFC 6265 §8.5](https://datatracker.ietf.org/doc/html/rfc6265#section-8.5)

## Evaluated references

| Reference | Evidence | Scout decision |
| --- | --- | --- |
| QGroundControl Fly View | The toolbar selects an active vehicle. Source disconnects old UI bindings before publishing the new active vehicle. | Use an in-console selector and reset old controls and camera bindings during the switch. Implement Scout's Stop acknowledgement separately. |
| Boston Dynamics Orbit and Spot Lease | Orbit provides robot IDs in its fleet API. The SDK lease protocol identifies a resource and epoch, and detects older sequences. | Keep identity and authority separate. Reuse Scout's own control protocol and hardware adapters. |
| Foxglove Fleet | Device credentials identify individual devices. Live views and recorded data are scoped to devices. | Assign a permanent Scout ID per device and scope evidence and sessions to it. |
| Open-RMF | The demo fleet manager serves multiple named robots through a common API. Its adapter addresses commands by robot name and command ID. Its full fleet coordination needs a site map and live pose. | Consider the actual framework only when a later task requires autonomous multi-robot routing and the map/pose inputs are available. |
| Caddy | The real reverse proxy supports HTTP and WebSocket routing on one origin. | Use at the deployment boundary when needed. Keep robot selection, sessions and motion authority in Scout's application. |

[QGroundControl Fly View](https://docs.qgroundcontrol.com/Stable_V4.4/en/qgc-user-guide/fly_view/fly_view.html)
[QGC switch source](https://github.com/mavlink/qgroundcontrol/blob/8c19f81b003a257bae446570e90a8a4767b37b73/src/Vehicle/MultiVehicleManager.cc#L222)
[Orbit fleet API](https://dev.bostondynamics.com/docs/concepts/orbit/orbit_api.html)
[Spot Lease Service](https://dev.bostondynamics.com/docs/concepts/lease_service.html)
[Spot lease schema](https://github.com/boston-dynamics/spot-sdk/blob/04537ddafe0641d1751af3eb9e76cb785fc18594/protos/bosdyn/api/lease.proto)
[Foxglove device records](https://docs.foxglove.dev/docs/data/devices)
[Foxglove device tokens](https://docs.foxglove.dev/docs/fleet/device-tokens)
[Open-RMF robot client source](https://github.com/open-rmf/rmf_demos/blob/e6d11800704b888b8c9b9abe385b3770741ea5aa/rmf_demos_fleet_adapter/rmf_demos_fleet_adapter/RobotClientAPI.py)
[Open-RMF fleet integration](https://osrf.github.io/ros2multirobotbook/integration_fleets.html)
[Caddy reverse proxy](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy)

The QGC, Spot SDK and RMF demo repositories were cloned and inspected under
`.upstream/fleet-redesign/`. The source manifest in
`runs/2026-12-03-fleet-redesign/upstream.json` records revisions, license files,
inspected paths and hashes. Their role is design evidence. The implementation
proposal uses the existing Scout code and frameworks. It makes no claim of
executing or integrating those three products.

## Proposed system

```text
One Scout origin
  Operator console in Preact
    Robot selector, camera, Drive, telemetry, library and Replay
      |
      v
  FastAPI fleet application
    One operator session and a server-owned robot registry
    Robot-scoped HTTP and WebSocket routes
    Lifecycle and motion-handoff coordination
      |                   |                   |
      v                   v                   v
  Robot A context     Robot B context     Robot S context
    Runtime             Runtime             Runtime
    Evidence store      Evidence store      Evidence store
    Scout Pi relay      Scout Pi relay      Gazebo / original SDK
    Vendor ROS/SDK      Vendor ROS/SDK

Separate host admin
  Authenticated fleet inventory, status and owned Start/Stop operations
```

Use the existing FastAPI/Uvicorn host and Preact client. Extract reusable
robot-scoped route handlers from the current single-robot app. The root
application owns session validation, service lifespan and registry operations.
Transport adapters remain behind `RobotDevice`. Create exactly one
`OperatorRuntime` per managed robot. The runtime alone owns the command
transport, watchdog and original controller path for that robot. Do not attach
an additional motion runtime to a relay already driven by a legacy console.

The framework probe on the installed FastAPI 0.162.0 / Starlette 1.10.0 verified
that a mounted child route responds while the child lifespan remains unstarted.
An included router passed path IDs independently to HTTP and WebSocket
handlers with the fleet lifespan active. The deliberately isolated probe
exercises framework behavior and has no Scout or motion acceptance scope.
Evidence is at `runs/2026-12-03-fleet-redesign/framework-probe.json`.
[FastAPI lifecycle](https://fastapi.tiangolo.com/advanced/events/#sub-applications)
[Current Scout app lifecycle](../teach_and_find/mobile/api.py)
[Runtime and adapter interface](../teach_and_find/mobile/devices.py)

| Surface | Proposed contract |
| --- | --- |
| Fleet sign-in and registry | `/api/session` authenticates the console once. `GET /api/robots` returns permitted robots and fresh/stale/offline summaries. A stable `robot_id` maps server-side to one configured target. Physical IDs remain stable across IP or tunnel changes. Duplicate IDs or control targets fail registration. |
| Scoped feature routes | `/api/robots/{robot_id}/state`, `/live`, `/frame.jpg`, `/recordings` and other robot routes. Bind a socket to one robot and one runtime incarnation at handshake. Unsupported or offline targets fail explicitly. Retire unscoped motion routes from the fleet origin. |
| Camera selection | Scope a displayed frame to robot, camera stream and frame ID. Clear old controls immediately during switch. Wait for a freshly decoded frame from the new robot. Drop late images, inference results and status messages from a previous selection. |
| Evidence | Use one store per robot initially. Exports record `robot_id`, runtime incarnation and source identity. Keep replay, capture, registration drafts and worker heartbeats bound to that store. Old data migration preserves its provenance, including unknown identities. |
| Admin | Keep separate admin credentials and API. Report actual runtime/profile, camera, Drive, worker and archive health. Restart owned simulator/worker deployments independently. Start actions check shared host resource budgets and wait for observed readiness. |

The robot name and a persistent **Physical** or **Simulation** label belong
next to the selector and STOP while driving. The operator can see all robot
statuses without opening per-robot browser tabs. The main view displays one
selected camera and one control surface. The browser connection address is a
property of the app; any internal relay port belongs to deployment.

Keep the existing latest-frame replacement behavior. Bound metadata polling
and socket sends, use a single active camera in Drive and keep slow Replay
reads independent. Retain the current shell-only service-worker caching
boundary by keeping robot data under `/api/`. Centralize URL construction
for fetch, WebSocket, media and exports. The audit found 15 frontend files
with direct API, fetch or WebSocket references that need classification.
[Current browser control transport](../web/src/features/drive/useRobot.ts)
[Service-worker cache exclusion](../web/vite.config.ts)

## Compose deployment and published ports

Implementation status on 2026-12-03: the [single-robot Compose profile](../deployment/README.md)
runs a private Gazebo/SDK pair and one Scout container with the operator and
admin listeners. The [fleet Compose profile](../deployment/README.md#start-a-simulator-fleet)
adds separate Operator and Admin containers, a shared operator session,
scoped robot routes and host-supervised simulator lifecycle calls. The
[fleet browser evidence](79-fleet-acceptance.md) covers three actual
simulators and their scoped switching, evidence and Admin operations.
The [mixed Fleet overlay](../deployment/README.md#start-a-mixed-puppypi-and-gazebo-fleet)
routes physical entries through the existing Scout relay adapter. The
operator uses private authenticated SSH forwards for each kit's camera
and commands. The Gazebo pair keeps its original private network and
lifecycle supervisor. The hosted mixed deployment has been exercised
with both Pi entries offline. The live two-kit and installed APK walk
remains open. See the [commissioning charter](../tests/acceptance/fleet/physical/physical.md).
The repository's `tests/lifecycle/compose.yaml` is a disposable HTTP lifecycle
fixture. The legacy launcher still runs the one-robot operator on the host.
[Current Gazebo launcher](../scripts/gazebo_session.py)
[Compose lifecycle fixture](../tests/lifecycle/README.md)

The fleet project has **two published host ports** in the local
configuration. Operators enter at one URL regardless of the robot count.

| Host address | Compose service and container port | Purpose |
| --- | --- | --- |
| `127.0.0.1:18081` | `scout:8080` | One Preact client and FastAPI fleet API, including WebSocket control and camera access. |
| `127.0.0.1:18084` | `scout-admin:8080` | Host administration with separate authentication and no operator motion endpoint. |

Both containers can listen on 8080 in their own network namespace. In the
three-simulator profile, services `gazebo-a`, `gazebo-b`, and `gazebo-sim`
can all serve their relays on container port 18767, addressed by Compose DNS
from `scout`. They have zero published host ports. The matching SDK sidecar
for each Gazebo instance uses its own Unix socket directory with only its
matching simulator. The runtime socket directory is scoped to the instance
and checked for current-generation ownership before restarting. Each robot's
evidence store is persistent and independent of those runtime sockets.
[Compose service discovery and port scopes](https://docs.docker.com/compose/how-tos/networking/)

| Service group | Default startup and ownership |
| --- | --- |
| `scout` and `scout-admin` | Core services. Scout owns robot sessions and their single motion runtime. Admin shows fleet inventory and tracks deployment operations independently of browser sessions. |
| `gazebo-a` and `sdk-a`, `gazebo-b` and `sdk-b`, `gazebo-sim` and `sdk-sim` | Three optional service pairs. Each pair has a distinct robot ID, profile, resource budget, runtime socket directory and lifecycle. SDK readiness gates the dependent Gazebo startup; robot Drive still requires camera and control readiness. |
| Prepared model workers | Optional profiles and explicit resource admission. Attach each worker only to the intended store and validated model configuration. |
| Physical PuppyPi A and B | Run their vendor ROS/relay on their own Pi. Scout reaches each through its configured private LAN endpoint or reachable private forward. A container's localhost address is private to that container. |

The three-Gazebo profile therefore has eight host containers before any
optional model workers. The two-Pi-plus-one-Gazebo profile has four host
containers and uses the two existing Pi-side deployments. The local operator
and admin port count stays two in both profiles. Only the operator surface
would be eligible for a separate authenticated browser tunnel.

Start or stop the selected simulator service pair in place. Keep the core
services running during a per-robot operation. A target stop first revokes
motion and checks zero acknowledgement where required, then stops its
Gazebo/SDK pair; a target start waits for the actual SDK and relay
healthchecks and fresh Scout state. A host supervisor controls only specific
allowed Compose service groups. The browser and admin app receive neither a
Docker socket nor a generic shell endpoint. Full-project teardown applies
when intentionally taking the entire fleet offline. Existing evidence volumes
survive ordinary teardown and retry.
[Compose profiles](https://docs.docker.com/compose/how-tos/profiles/)
[Compose startup order and healthchecks](https://docs.docker.com/compose/how-tos/startup-order/)

## Motion handoff

1. Scope motion authority to operator identity, robot identity, runtime
   incarnation, command generation and sequence. Allow one owner per robot
   and one armed robot per operator identity, including multiple Chrome tabs.
2. On a switch from A to B, clear held input and revoke A's generation first.
   Request zero from A's actual adapter. Delayed or duplicate commands from A
   cannot move A after revocation and cannot be forwarded to B.
3. Wait for a zero acknowledgement that belongs to this stop and generation.
   The current HTTP Stop responds with a request receipt and its result is
   explicitly unverified. A fleet handoff requires a correlated adapter
   acknowledgement. Physical displacement and stopping still require hardware
   measurement.
4. Keep B disarmed. Require a fresh B camera frame offered by B's current
   runtime and explicit **Arm**. If A's stop could not be verified, display
   that state and block new motion for this operator until recovery. Viewing
   B's camera may continue. An independent Stop path stays available.

[Current Stop API](../teach_and_find/mobile/routes/control.py)
[Current runtime authority](../teach_and_find/mobile/runtime.py)

## Migration and acceptance

| Gate | Required outcome |
| --- | --- |
| Single operator origin | Router and client use one console build, one login and one robot selector while three actual Gazebo/Hiwonder SDK runtimes are online. All operator requests stay on that origin. The old launchpad never counts as this test. |
| Command routing | Single-tab A → B → A, switching while holding Forward, and a second browser tab. Capture actual adapter command traces and Gazebo pose. A stale frame, command, socket or ACK cannot qualify for B. |
| Fail closed | Inject a delayed zero ACK, worker/robot loss, SDK or launcher stop and reconnect. No auto-rearm, unexplained old camera or renewed stale held command. Other robots remain observable and independently healthy. |
| Evidence isolation | Capture, register or replay under A. After switching, confirm B cannot resolve A's records as its own. Returning to A opens the original data. Exercise delayed image responses and current display generation. |
| Ownership and resources | Repeated stop/start of one scoped Gazebo deployment while others serve camera. Check exact container and process ownership, health, resource budget and released ports. Idle connection to operator entry does not block other clients. |
| Physical commissioning | Verify both Pi identities and independent camera sources. Check transport and zero receipts first. Qualify bounded motion on each physical robot in a separate controlled run with measured displacement and stop. |

First extract shared fleet authentication and the robot-scoped runtime/API,
then connect the existing Drive surface and selector. Acceptance requires
each subsequent feature to run through the same targeting contract.
Move remaining operator routes onto the fleet origin before retiring the
legacy links and files. Existing model algorithms, Gazebo renderer and
Hiwonder gait paths retain their separately approved contracts.
