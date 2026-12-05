# Scout host administration

Build the standalone dashboard, then enable its loopback listener when starting
the Gazebo console:

```bash
make admin-build
make gazebo-vendor-sdk GAZEBO_ARGS='--admin-port 18084'
```

Open `http://127.0.0.1:18084` on the host and enter the code from the
`admin-access-code.txt` file printed by the launcher. The code belongs to that
run and the file is mode 0600. The operator console stays on port 18081 and
uses its own pairing code. The admin listener binds only to loopback and stays
outside the operator tunnel.

The dashboard shows the host's effective configuration, observed runtime status
and process location for each exposed module. Select a row for its method,
diagnostic, heartbeat age or launch prerequisites. **Refresh** requests a new
snapshot. An interrupted refresh retains the last snapshot and its timestamp.

| Runtime | Deployment boundary | Status source |
| --- | --- | --- |
| Scout API, library, checklists, room history and Replay | Host Python environment | Active host, configuration, or current recording state |
| Live camera and Drive | Gazebo and Hiwonder QEMU containers, or the physical relay for a physical session | Camera freshness and actual control readiness or fault |
| Enrollment, detection, tracking, Mind Palace and station search | Dedicated Python worker environments | Bounded read of the shared evidence store's durable worker heartbeats |
| Waypoint preview | Dedicated CUDA worker | Existing MiniCPM provenance/health check and probe state |
| Phone observer | Phone browser and host | Current external camera-session receipt age |

`GET /api/modules` is served only by the admin listener and requires its own
authenticated session. The snapshot issues no motion challenge or inference. The browser
keeps one request in flight, polls every five seconds only while the page is
open and visible, and retains the previous observation when a refresh fails.
Worker readiness is separate from the feature flag and from model-quality
acceptance. The Gazebo profile blocks object comparison and station search.
Tracking and Mind Palace require its explicit observation-experiments profile.

In Fleet, when a worker supervisor cannot report its process state, the
affected rows show **Unknown** with the reason visible and withhold their
worker actions. Camera, Drive and Telemetry continue to report through
their own runtime paths.

## Manage camera registration in the dashboard

On an admin-enabled Gazebo console with registration off at launch, expand
**Camera registration** and choose **Start worker**. This starts the prepared
CPU registration worker from `.venv-tracking`, using the existing original
SAM 2.1 source and checkpoint and the console's own store. The dashboard waits
for a fresh, matching-worker heartbeat before reporting **Ready**. **Stop worker**
releases the owned worker; pause or finish an editing draft first. A host-wide
lock allows one admin-managed CPU registration worker in this checkout. A
separate per-store lock excludes other interactive model workers using that
store. Provision the environment and assets once with `make enrollment-setup`
if they are missing.

These controls act on the current run. A fresh launcher starts with its
configured profile. A console launched with registration already enabled
retains its configured worker owner. The admin processes only the explicit
registration start/stop endpoints, and operator pairing provides no access to
them. Prepared environment, process started, heartbeat ready and validated
model output are distinct states.

Chromium exercised start, real SAM selection from a Gazebo frame, a denied
stop while editing, save, stop, restart, and a second stop. The reference
survived both cycles. In a separate isolated run, killing the host serving
process while the worker was ready released worker, model child, ports,
containers and locks in 1.97 s. Results are under
`runs/2026-12-02-admin-worker/`.

## Start other optional Scout workers

Fleet deployments with the [Mind Palace overlay](../deployment/README.md#mind-palace-recorded-memory)
expose **Start worker** and **Stop worker** in the selected robot's Mind
Palace row. The host supervisor starts the existing pinned memory
entry point. Configure the worker environment during deployment.

The [calibrated native Search host](29-complete-teach-search-memory.md#admin-start-and-stop-on-the-calibrated-host)
also exposes **Start worker** and **Stop worker** for Station search.
It uses its own loopback Admin origin and the original Search worker.
The Fleet Gazebo profile requires its own Search calibration before
it can enable that module.

For optional workers, each applicable row shows the host flag, setup target
and worker start command. **Copy command** copies that exact worker invocation
with the current evidence store where applicable. Prepare the dependency,
enable the host flag on the next launch and run the worker against the same
store. Its status moves from Waiting to Ready only when its heartbeat is
eligible. These other workers are operated through their existing host launch
commands.

For example, to select the explicitly experimental Gazebo tracking profile:

```bash
make tracking-setup
PUPPYPI_TRACKING_ENABLED=1 make gazebo-vendor-sdk \
  GAZEBO_ARGS='--sdk-profile joystick-autogait --physical-model vendor_cad_v1 --observation-experiments --data-dir data/scout-modules --admin-port 18084'
```

In a separate host terminal in the repository:

```bash
TEACH_FIND_DATA_DIR=data/scout-modules make tracking-worker
```

## Multi-repository deployment proposal

Use Docker Compose as the lifecycle interface for containerized workloads.
Check the Compose files into their owning repositories, give every deployment
its own stable project name, and use profiles for optional services that share
the same project lifecycle. A heavy group that needs independent teardown can
have its own Compose project. On one host, Dockge is a stack-oriented UI option.
Portainer can manage multiple Docker environments and offers Git-backed stack
deployment. The Scout dashboard uses the Gazebo session manager and separate
worker environments. It provides lifecycle controls for the registration
worker and status or launch instructions for other modules.
[Docker Compose profiles](https://docs.docker.com/compose/how-tos/profiles/)
[Dockge](https://github.com/louislam/dockge)
[Portainer stack management](https://docs.portainer.io/user/docker/stacks/edit)

| Operation | Proposed contract |
| --- | --- |
| Start | Check the shared host budget, then run `docker compose -p <project> up -d --wait --wait-timeout <seconds>`. Define healthchecks that measure dependency readiness, then smoke-test the actual app path. Record the image/config revision and startup result. |
| Stop one service | Run `docker compose -p <project> stop <service>`. If the service must also release its container, remove the stopped container with `docker compose -p <project> rm -f <service>`. |
| Tear down a stack | Use `docker compose -p <project> down --remove-orphans` with the same Compose files. Verify project-owned containers and networks are gone and expected external/shared resources are available. Keep named data volumes during routine teardown. |
| Restore | Start the recorded Compose revision against the persistent volumes. Check data access and app readiness again. |

[Compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
[Compose down](https://docs.docker.com/reference/cli/docker/compose/down/)

Configure per-service CPU and RAM limits and reserve headroom for the host.
Compose limits apply to individual services. A shared start gate would check
aggregate RAM/CPU, published ports and exclusive GPU capacity across projects
before accepting a start. If operators can bypass that gate, it cannot enforce
the host budget. A GUI can expose the lifecycle and its outcome. Docker
privileges belong to host administration.
[Docker resource constraints](https://docs.docker.com/engine/containers/resource_constraints/)

A disposable Alpine probe on this host exercised Compose v2.40.2 with a named
volume and a healthcheck. The first teardown removed its containers and network
and preserved the volume. The next start passed the healthcheck and read the
original file. Final teardown removed the disposable volume as well. The log
is in `runs/2026-12-02-host-admin/compose-probe.log`.

## Repeatable lifecycle tests

The [lifecycle suite](../tests/lifecycle/README.md) runs real Docker Compose
stop/start and fault scenarios, and separate end-to-end browser checks against
Scout, Gazebo and the Hiwonder SDK via QEMU. Each invocation uses its own
deployment and data store.

The 2026-12-02 host run used Docker Engine 28.5.1 in rootless mode, Compose
v2.40.2 and Playwright Chromium. The Compose HTTP fixture passed ten full
teardown and restart cycles (6.06–6.24 s to healthy HTTP), five optional
worker cycles and parallel startup of two isolated projects. Port conflict and
unhealthy dependency tests rejected startup with one and two created containers
remaining, respectively. A project-scoped teardown followed by retry restored
each test. The fixture also recovered after a container kill and served the
data written before that kill. The final checks found no fixture containers,
networks or volumes. See `runs/lifecycle-compose-5ba1eae6fc/compose-results.json`.

Scout's three graceful start/stop cycles passed. Fresh camera images and
disarmed Drive were ready after 14.04–15.49 s. In Chromium, a capture made
through Camera tools survived restart byte-for-byte and rendered in Replay.
A Forward press after restart moved the Gazebo body 9.86 cm along its initial
heading, then STOP received a zero acknowledgement. The initial exploratory
Drive attempt did not observe a nonzero command. Its script did not wait for
Forward to become enabled after Arm. The recorded E2E attempt asserts that
readiness transition before pressing the button. SDK loss, admin port conflict,
SIGTERM and a second launcher targeting the same store also passed their scoped
checks.

**Initial failure on abrupt launcher death.** Killing only the Scout launcher with
SIGKILL left both the Gazebo and SDK containers and all three test listeners
alive. The test harness removed the two exact containers and shut down the
orphaned test processes after recording the failure.
See `runs/lifecycle-scout-c0fd229710/scout-results.json` and
the preserved exploratory run at `runs/2026-12-02-lifecycle/`.

### Launcher supervision

The foreground launcher now hands ownership of the evidence-store lock,
containers and host processes to a supervisor in a separate POSIX session.
Only the foreground launcher holds the write end of a lifetime pipe. Closing
that descriptor, either during a graceful stop or when the kernel kills only
the launcher, wakes the supervisor. The supervisor checks cancellation at
startup boundaries and waits on the same pipe during normal operation.
It completes an in-flight Docker create before removing the owned container.
Teardown first stops the console so its runtime can revoke motion and flush its
recorder, then removes only the run's processes and containers and releases the
store lock. The supervisor does not rearm or start a replacement session.
[Python subprocess session and descriptor options](https://docs.python.org/3.12/library/subprocess.html#popen-constructor)
[Linux pipe semantics](https://man7.org/linux/man-pages/man7/pipe.7.html)

On the same host, killing only the repaired launcher after readiness released
both containers, all three listeners and the store lock in 1.67 s. Killing it
after SDK container creation and before the console started released the test
resources in 3.43 s. The harness waited for automatic release before invoking
any fallback cleanup. This test covers the launcher PID with a healthy Docker
daemon and a surviving supervisor.

The Chromium switch test killed the furnished-room launcher while Forward was
held at 16 cm/s and recording was active. The UI locked Drive on disconnect.
The supervisor released the session in 1.96 s. A diagnostic-room deployment
then started on the same ports against an empty store. Drive moved its
simulated body 13.86 cm forward, STOP acknowledged zero and Replay displayed
its own capture. Returning to the furnished-room store recovered the original
capture byte-for-byte and the shutdown recording with 10 samples. The scene
started disarmed, then accepted a new Forward gesture, moved 11.89 cm and
acknowledged STOP. All ten Scout lifecycle scenarios passed, and no test
listeners or containers remained. See
`runs/lifecycle-scout-8d232913f7/scout-results.json` and the switch screenshots.

Aggregate CPU/RAM/GPU admission, Dockge/Portainer deployment and physical
robot behavior remain untested.

## Multi-robot host diagnostic

The 2026-12-02 fleet diagnostic launched two additional, independent Gazebo
processes with the original Hiwonder SDK via QEMU alongside the existing Scout
session. All three served current JPEGs with distinct camera source IDs.
Each new console kept its own pairing session and recording store. Using the
actual Chromium Drive controls moved simulator A 13.19 cm and simulator B
12.55 cm in separate trials. In each trial the other test simulator remained
disarmed and its SDK command counter did not increase. After A shut down,
B kept publishing new frames and the original Scout session was still healthy.
Both test sessions were cleaned up. See
`runs/2026-12-02-fleet-diagnostic/result.json` and the browser screenshots.

This successful diagnostic covers independent per-instance isolation on one
host. A shared fleet registry, robot selection and command routing remain a
design proposal. The known physical SSH forward on port 2222 refused the
connection. The two-physical-robots plus Gazebo test remains blocked pending
reachable endpoints for the PuppyPis.

The [fleet console redesign](77-fleet-console-redesign.md) records the actual
cross-port session collision and the proposed single-origin operator interface,
robot-scoped APIs and motion handoff acceptance criteria.
