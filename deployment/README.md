# Scout Compose deployment

## Shared operator runtime acceptance

The single-robot and Fleet entry points should share the Scout operator
container contract. The entry points own the application command, mode
specific mounts and shutdown budget. Fleet Admin retains its own service
definition and management-only mount. The simulator services and optional
physical, tracking and memory layers keep their existing owners.

The Scout image runs the console serving path from prepared runtime files.
`scripts/gazebo_session.py serve-compose` enters that path before loading
the host's Gazebo build and container provisioning modules. The image
stages `deployment/simulation/operator_host.py` for the serving path.

The rebuilt image passed the single-robot session-boundary,
camera-replacement and recording-storage journeys. The browser recovered
its session, reopened the same captured evidence, observed the new camera
source and resumed recording after the evidence mount had room again.
All three hosted deployments recorded clean teardown.
[Hosted Compose matrix](../runs/acceptance-matrix-rh25x8kk/matrix.json)

Compare the original and revised configurations with Docker Compose's
resolved model. Include the single-robot recording-storage override,
Fleet without Admin, and Fleet with Admin and each optional layer.
Check the service count, effective commands, networks, published ports,
mount permissions, health checks and feature environment. Then exercise
the documented startup and teardown from the real browser, including
single-robot Drive and capture, Fleet service recovery and the available
optional profiles. Preserve each hosted result separately from configuration
equivalence. [Compose service extension](https://docs.docker.com/compose/how-tos/multiple-compose-files/extends/)

Both operator entry points extend [the shared service fragment](scout/operator-runtime.yaml).
The first extraction put the common evidence mount first and changed the
service hash through mount ordering. Each entry point now owns its mounts
in their original order. This retains the container recreation inputs
when the image is unchanged. The original models, intermediate differences
and final models are in `runs/compose-operator-runtime-rAEpE6Nk/`.
Docker Compose 2.40.2 resolved all 16 comparisons to identical JSON and
service hashes, including configured ports and a relative evidence path.
[Compose up behavior](https://docs.docker.com/reference/cli/docker/compose/up/)

The hosted Fleet matrix in `runs/acceptance-matrix-mutn798c/` passed
three distinct overlay cases. Mixed Fleet kept two unavailable physical
entries offline while it stopped and recovered the actual simulator.
Mind Palace exposed the intended `MODEL_KEY_REQUIRED` worker failure
with the Memory layer enabled. Tracking used original SAM and Cutie on CPU,
transferred the worker slot and recovered after the owned supervisor was
killed. The recorded tracking paint is evidence for the tested handoff.
The existing sustained tracking acceptance has its own charter.

The single-robot repeats on the final files are
`runs/acceptance-compose-5b56b720ba68/` and
`runs/acceptance-compose-58a804edcd0c/`. The first measured 13.10 cm
of Gazebo forward travel, reopened the exact captured JPEG after restart,
and recovered from an original SDK failure. The second replaced the
evidence bind with the existing tmpfs overlay. Filling it produced
`RECORDING_FILESYSTEM_FULL`, after which the browser created a new
recording once space was available. The previous recording and the
failed session remained in a database that passed its integrity check.

The Fleet recovery matrix in `runs/acceptance-matrix-sehfu80a/` passed
both module ordering and Scout restart. The first resumed Telemetry
from the same paired Admin tab after Scout was restarted. The second
interrupted held Drive and recording, re-paired explicitly, reopened the
original recording and completed a fresh Drive cycle. The browser used
the Compose arguments recorded by the owner of each deployment.

One intermediate storage repeat received a termination signal during
startup. Its owner recorded interruption and released the scoped image
before the successful retry. The final Docker and loopback inventory in
`runs/compose-operator-runtime-rAEpE6Nk/cleanup-verification.json`
confirmed release of the resources of all ten deployments.

## Single-robot Compose

The single-robot profile runs the same Scout operator and Admin UI with the
Gazebo renderer and original Hiwonder ARM SDK via QEMU. The two browser
listeners are published on loopback. The Gazebo relay is reachable only on
the deployment's Docker network. Admin and operator issue separate credentials.
This profile has one Scout container with both listeners, one Gazebo container
and its isolated SDK container. The [fleet design](../docs/77-fleet-console-redesign.md)
specifies the remaining shared-client, motion handoff and service-management work.

The [Gazebo CLI](../scripts/gazebo_session.py) validates the selected
profile and dispatches the command. [Runtime preparation](simulation/runtime_container.py)
builds the Gazebo image and writes the service overlay. The
[operator host](simulation/operator_host.py) owns the evidence-store
lock and app wiring used by both deployments. In a native session, the
[lifetime owner](simulation/native_session.py) starts and tears down the
local processes and containers. In Compose, Docker owns the service
lifetime. See the [hosted layout charter](../tests/acceptance/gazebo-deployment-layout.md).

## Start locally

Use Docker Engine and Compose v2 on Linux. The hosted acceptance run uses
rootless Docker. Prepare the
[pinned local SDK and Gazebo image](../docs/69-vendor-sdk-gazebo-experiment.md#reproducible-entry-points)
and install the frontend dependencies with `npm --prefix web ci`. Choose a
new simulator slot with a directory that does not already exist.

```bash
export SCOUT_SIMULATION_NETWORK=scout-local
export SCOUT_SIMULATOR_NAME=puppypi-sim
export SCOUT_SIMULATOR_DIR="$PWD/runs/compose-local/simulator"
export SCOUT_DATA_DIR="$PWD/data/compose-local"
export SCOUT_APP_IMAGE=scout-console:local
export UV_PROJECT_ENVIRONMENT=.venv-dev

mkdir -p "$SCOUT_DATA_DIR"
bash deployment/scout/build.sh "$SCOUT_APP_IMAGE"
uv run --locked --extra dev --extra app python scripts/gazebo_session.py prepare-compose \
  --backend hiwonder_sdk_qemu_v1 --sdk-profile joystick-autogait --compose-dir "$SCOUT_SIMULATOR_DIR"
docker network create --label io.puppypi.owner=embodied-scout "$SCOUT_SIMULATION_NETWORK"
docker compose -p scout-local-sim -f deployment/simulation/compose.yaml \
  -f "$SCOUT_SIMULATOR_DIR/services.json" up -d --wait
docker compose -p scout-local -f deployment/scout/compose.single-robot.yaml up -d --wait
```

Open `http://127.0.0.1:18081` for Scout and `http://127.0.0.1:18084` for
Admin. Set `SCOUT_OPERATOR_PORT` and `SCOUT_ADMIN_PORT` before starting to
use different loopback ports. Read the two codes locally. They rotate when
the Scout container restarts.

```bash
docker compose -p scout-local -f deployment/scout/compose.single-robot.yaml \
  exec -T scout cat /run/scout/pairing-code.txt
docker compose -p scout-local -f deployment/scout/compose.single-robot.yaml \
  exec -T scout cat /run/scout/admin-access-code.txt
```

The prepared SDK checksums and service definitions are in the simulator
directory. Use that directory for only one simulator service pair. To stop and
restart the pair with Scout open, use `stop` and `up -d --wait` in the
`scout-local-sim` project. The Gazebo healthcheck requires a fresh JPEG from
the configured controller/backend and relay. It occupies at most one of the
relay's eight connections for a bounded read every three seconds. Inspect
`docker inspect --format '{{json .State.Health}}' <gazebo-container>` for the
latest probe results. If fresh RGB is present but the bridge reports a
controller fault, the log includes the bridge fault, the SDK timeout stage
when available and any failed recovery reason. Build the simulator image
with `make gazebo-setup` before preparing an updated Compose project.
The SDK healthcheck validates the startup record, the socket pathname and
the kernel listener without taking the SDK's single RPC connection.
Prepare fresh service definitions when upgrading so Compose mounts the
updated probe with the SDK guest. Gazebo's `/tmp` holds per-incarnation Xvfb locks and
the generated world. The evidence store persists across restarts.

Admin supports the existing Telemetry archive actions here. The single-robot
container profile has no model-worker control or Docker control through Admin.

## Shut down

```bash
docker compose -p scout-local -f deployment/scout/compose.single-robot.yaml down
python3 -m deployment.simulation.compose_teardown --project scout-local-sim \
  --directory "$SCOUT_SIMULATOR_DIR"
docker network rm "$SCOUT_SIMULATION_NETWORK"
```

The simulator teardown command verifies the selected Compose project's
directory, removes its containers, then reclaims any Unix socket left
by a killed SDK guest. It uses the guest's ownership lock and retains
the prepared configuration, logs and evidence for inspection.

The [hosted browser regression](../tests/acceptance/README.md#single-robot-compose-regression)
creates its own projects and captures the stop/restart behavior on the same
operator tab.

## Start a simulator fleet

The fleet operator can use one browser origin for three or more prepared
simulators. Fleet Admin runs in a separate container and pairs independently.
The SDK and Gazebo pairs publish no ports. The host-owned supervisor accepts
only Start and Stop for the registry's prepared Compose projects. It
communicates with the two consoles via owner-only Unix sockets.

Prepare the SDK runtime and install the web dependencies as above. The example
uses three simulator IDs and separate evidence stores under one data directory.
Use an owner-only management directory with a short absolute path so Unix socket
paths fit Linux's address limit. The loopback ports default to 18081 and 18084.
Choose different ports if the single-robot console is running.

```bash
export SCOUT_FLEET_PROJECT=scout-local-fleet
export SCOUT_SIMULATION_NETWORK="$SCOUT_FLEET_PROJECT"
export SCOUT_FLEET_REGISTRY="$PWD/deployment/scout/fleet.example.json"
export SCOUT_FLEET_PROFILES="$PWD/runs/local-fleet/simulators"
export SCOUT_FLEET_MANAGEMENT="$PWD/runs/local-fleet/management"
export SCOUT_DATA_DIR="$PWD/data/local-fleet"
export SCOUT_APP_IMAGE=scout-console:local
export UV_PROJECT_ENVIRONMENT=.venv-dev

mkdir -p "$SCOUT_DATA_DIR" "$SCOUT_FLEET_PROFILES"
mkdir -p -m 700 "$SCOUT_FLEET_MANAGEMENT"
bash deployment/scout/build.sh "$SCOUT_APP_IMAGE"

uv run --locked --extra dev --extra app python -m deployment.simulation.targets \
  "$SCOUT_FLEET_REGISTRY" >"$SCOUT_FLEET_MANAGEMENT/simulators.tsv"
while IFS=$'\t' read -r robot relay; do
  uv run --locked --extra dev --extra app python scripts/gazebo_session.py prepare-compose \
    --backend hiwonder_sdk_qemu_v1 --sdk-profile joystick-autogait \
    --render-threads 2 --compose-dir "$SCOUT_FLEET_PROFILES/$robot"
done <"$SCOUT_FLEET_MANAGEMENT/simulators.tsv"

docker network create --label io.puppypi.owner=embodied-scout "$SCOUT_SIMULATION_NETWORK"
fleet=(docker compose -p "$SCOUT_FLEET_PROJECT" -f deployment/scout/compose.fleet.yaml \
       -f deployment/scout/compose.fleet-admin.yaml)
"${fleet[@]}" up -d --wait
"${fleet[@]}" exec -T scout cat /run/scout/pairing-code.txt
"${fleet[@]}" exec -T scout-admin cat /run/scout/admin-access-code.txt

uv run --locked --extra dev --extra app python -m deployment.simulation.supervisor \
  --project "$SCOUT_FLEET_PROJECT" --registry "$SCOUT_FLEET_REGISTRY" \
  --profiles "$SCOUT_FLEET_PROFILES" --management-dir "$SCOUT_FLEET_MANAGEMENT" \
  --cpu-budget 30 --memory-budget-mib 15000
```

Open Admin and start the desired simulators. The example budget admits
three default prepared pairs on the reference host. Each pair reserves 10
CPU and 4864 MiB of configured container capacity. Select an appropriate
budget for the actual host. The admission check counts this fleet's owned
Compose projects. Use the dashboard for normal service operations so
they pass through that gate.

### Experimental isolated ROS bridge

To try the measured layout for Alpha, use this preparation command for that
ID in the Fleet setup above. It assigns 6.5 CPUs to the Gazebo world, 1.5 to
the ROS bridge, and 2 to the original SDK. The target still reserves 10 CPUs
and 4864 MiB. Scout uses the same Alpha relay DNS name. Start and Stop remain
available through Admin.

```bash
uv run --locked --extra dev --extra app python scripts/gazebo_session.py prepare-compose \
  --backend hiwonder_sdk_qemu_v1 --sdk-profile joystick-autogait \
  --scene furnished_room_v1 --cpu-period-us 100000 --render-threads 4 \
  --bridge-cpus 1.5 --bridge-opencv-threads 1 \
  --compose-dir "$SCOUT_FLEET_PROFILES/alpha"
```

The split is opt-in. Prepare the layout while the target is stopped, before
starting the Fleet supervisor. The [browser evidence](../tests/acceptance/fleet/operator/drive/drive-obstacles.md#vary-only-alphas-software-render-workers)
covers short wall and cube approaches on the reference host. Its camera
timing remains close to the Drive limit in some runs.

The two columns in `simulators.tsv` come from the validated Fleet
registry. The ID identifies the profile directory, browser route and
Compose project suffix. The relay host is the Gazebo service alias on
the private network. It can differ from the ID. Retain the table with
the management directory for this deployment. Physical entries produce
no simulator rows.
[Hosted alias case](../tests/acceptance/fleet/physical/mixed-relay-alias.md)

When Start fails at SDK or Gazebo readiness, the Admin row shows the latest failed
probe from that simulator and keeps the maintenance hold. The probe can
explain why motion is locked even while the camera still shows RGB. The
operation record in the management directory retains the probe timestamp
and the Compose error for further investigation.

If the SDK is unhealthy and Docker confirms Gazebo has never started for
that pair, use **Start simulator** again. With Scout disconnected from
that simulator and disarmed, the supervisor can replace the failed SDK
process under the maintenance hold. It releases the hold only after a
fresh Gazebo bridge and a new original SDK zero receipt. A previously
started simulator follows its existing recovery path.

To prepare an explicit shorter CFS renewal period, add
`--cpu-period-us 20000` to the selected simulator's
`prepare-compose` invocation. An eight-CPU Gazebo profile then uses
160 ms of aggregate CPU per 20 ms period. The supervisor derives the
reservation from the resulting period and quota. This option has
[hosted diagnostic evidence](../docs/79-fleet-acceptance.md#bridge-side-receive-timing).

Fleet operator pairing expires after eight hours by default. The Scout
service accepts `PUPPYPI_OPERATOR_SESSION_SECONDS` as a positive integer
number of seconds when a deployment needs a different interval. The
independent Admin session does not receive that setting from Fleet Compose.

An Admin Stop acquires a maintenance hold. Scout records receipt of Halt at
the bridge and then confirms a separate zero through the original SDK. The
SDK receipt includes the maintenance request ID, SDK session, sample
sequence and stop count. Compose Stop requires that receipt. A failed action
keeps the hold when it has already been acquired.

When only the SDK has exited, Start stops the surviving simulator container
under the same hold and lets Compose start the original pair with a new SDK
session. Start waits for readiness and a fresh camera, then confirms zero in
the restored SDK before releasing the hold. The operator still chooses a robot
and explicitly arms it.

If both services are running but a fresh bridge report shows a controller
fault, Start can restart that simulator pair. The supervisor acquires the
maintenance hold and verifies that both Scout and the bridge report disarmed
control. It then stops and starts the two services for that simulator only.
A fresh camera source and an original-SDK zero receipt are required before
the hold is released. This is the Admin recovery path after Drive reports
that the simulator session must be restarted on the host.

Keep the same management directory when restarting the Fleet supervisor. It
contains the last accepted operation for each robot. If the supervisor exits
during a Compose action, its replacement returns the original operation ID and
refuses new actions while the original Compose CLI is alive. Once the CLI
exits, the interrupted operation is reported as failed, and its robot is held
in maintenance until a new explicit Start verifies camera readiness and the
original SDK's zero acknowledgement.

For teardown, stop simulators in Admin, stop the foreground supervisor,
and use `"${fleet[@]}" down` in the original shell. For each prepared ID,
remove its stopped containers using its exact project and two Compose files,
then remove the deployment's private network.

```bash
while IFS=$'\t' read -r robot relay; do
  SCOUT_SIMULATOR_NAME="$relay" python3 -m deployment.simulation.compose_teardown \
    --project "$SCOUT_FLEET_PROJECT-$robot" --directory "$SCOUT_FLEET_PROFILES/$robot"
done <"$SCOUT_FLEET_MANAGEMENT/simulators.tsv"
docker network rm "$SCOUT_SIMULATION_NETWORK"
```

The [fleet browser suite](../tests/acceptance/fleet/README.md) runs
the same entry points in a disposable deployment.
The [cold-start journey](../tests/acceptance/fleet/admin/cold-start.md)
starts Scout and Admin before any simulator containers. It uses the
dashboard to start, stop and restart the original Gazebo/SDK pairs.

## Start a mixed PuppyPi and Gazebo Fleet

Use the same core Fleet and Admin services with the
[physical overlay](scout/compose.fleet-physical.yaml) and
[mixed registry example](scout/fleet.mixed.example.json). Prepare one
Gazebo/SDK pair with the ID and relay name from the registry. The Pi
entries use the installed Hiwonder ROS driver and its Scout relay.
They need neither a simulator profile nor a host container. The
example starts each physical entry in camera-only mode.

Use the actual SSH endpoints for both kits, with verified SSH host keys.
Set these alongside the Fleet variables used above:

```bash
export SCOUT_FLEET_REGISTRY="$PWD/deployment/scout/fleet.mixed.example.json"
export SCOUT_FLEET_RELAYS="$(mktemp -d /tmp/scout-relays.XXXXXXXX)"

uv run --locked --extra dev --extra app python -m deployment.simulation.targets \
  "$SCOUT_FLEET_REGISTRY" >"$SCOUT_FLEET_MANAGEMENT/simulators.tsv"
while IFS=$'\t' read -r robot relay; do
  uv run --locked --extra dev --extra app python scripts/gazebo_session.py prepare-compose \
    --backend hiwonder_sdk_qemu_v1 --sdk-profile joystick-autogait \
    --render-threads 2 --compose-dir "$SCOUT_FLEET_PROFILES/$robot"
done <"$SCOUT_FLEET_MANAGEMENT/simulators.tsv"

for kit in pi-a pi-b; do
  if [[ "$kit" == pi-a ]]; then
    ssh_target="$PI_A_SSH_TARGET"
    ssh_port="$PI_A_SSH_PORT"
  else
    ssh_target="$PI_B_SSH_TARGET"
    ssh_port="$PI_B_SSH_PORT"
  fi
  python scripts/pi_relay.py deploy --robot-id "$kit" --relay-dir "$SCOUT_FLEET_RELAYS" \
    --ssh-target "$ssh_target" --ssh-port "$ssh_port" --wonderpi-normal
  python scripts/pi_relay.py control-forward --robot-id "$kit" --relay-dir "$SCOUT_FLEET_RELAYS" \
    --ssh-target "$ssh_target" --ssh-port "$ssh_port"
done

fleet=(docker compose -p "$SCOUT_FLEET_PROJECT" -f deployment/scout/compose.fleet.yaml \
       -f deployment/scout/compose.fleet-admin.yaml \
       -f deployment/scout/compose.fleet-physical.yaml)
"${fleet[@]}" up -d --wait
```

Start the same host simulator supervisor against the mixed registry. It
manages the Gazebo/SDK pair. The two Pi entries report their own state in
Admin and expose their built-in modules. Scout consumes the camera and
command sockets through a private mount and publishes the same Operator
and Admin HTTP ports. The forwarding syntax follows the
[OpenSSH manual](https://man.openbsd.org/ssh#L).

For an authorized floor trial, follow the
[mixed commissioning charter](../tests/acceptance/fleet/physical/physical.md).
Match the registry Drive mode and the Pi deployment's existing WonderPi
Normal settings. Use `wonderpi_normal_bounded` with
`--allow-motion --wonderpi-normal` on the Pi.
`wonderpi_normal_continuous` additionally requires
`--continuous-drive` for an explicitly commissioned continuous profile.
Stop the current single-robot console for that kit before enabling Fleet
Drive. Scout verifies the kit ID on each SSH channel and requires the
same relay session plus a zero acknowledgement from **Recover connection**
before Arm.

Use `python scripts/pi_relay.py disconnect --robot-id … --ssh-target … --ssh-port …`
to close both local SSH masters for that kit. Use `stop` with the same
identity and endpoint to stop the Pi-side relay as well.

## Optional Fleet model workers


Prepare the existing CPU SAM 2.1 environment once with `make enrollment-setup`.
After the Fleet operator has created the target evidence directories, launch
the registration supervisor with the same registry, evidence root and
owner-only management directory.

```bash
uv run --locked --extra dev --extra app python -m deployment.registration.supervisor \
  --registry "$SCOUT_FLEET_REGISTRY" --data-dir "$SCOUT_DATA_DIR" \
  --management-dir "$SCOUT_FLEET_MANAGEMENT"
```

In Fleet Admin, select the robot's **Modules**, expand **Camera registration**
and use **Start worker** or **Stop worker**. Camera registration and
Interactive tracking share one local CPU model slot across the Fleet.
Each worker uses the selected
robot's evidence store. Its work is outside the simulator reservations above.
Pause or finish an editing draft before stopping its worker. Stopping the
supervisor stops its worker; a supervisor failure requires restarting this
entry point and starting the worker explicitly in Admin. Saved references
remain in the robot's store.

The supervisor acquires the shared CPU slot before spawning a local model
worker. The child inherits the locked descriptor, so restarting the
supervisor cannot release a slot still held by a worker that is shutting
down. During that interval, Admin Start returns a conflict. Retry when the
previous worker has exited. Recorded-memory API workers use their existing
request budget.

### Interactive tracking

Prepare the pinned SAM/Cutie source and weights once with `make tracking-setup`.
Prepare the Fleet simulator profiles with `--observation-experiments` and
use the optional tracking overlay after the base and Admin Compose files.
Export the same tracking configuration to the host supervisor and Compose.
The managed profile requires CPU. Keep these variables set when running the
registration and tracking supervisor command above.

```bash
repo_root="$(pwd -P)"
export PUPPYPI_TRACKING_ENABLED=1 PUPPYPI_TRACKING_DEVICE=cpu
export PUPPYPI_TRACKING_SOURCES="$repo_root/.upstream/tracking"
export PUPPYPI_TRACKING_WEIGHTS="$repo_root/data/models/tracking"
docker compose -p "$SCOUT_FLEET_PROJECT" \
  -f deployment/scout/compose.fleet.yaml \
  -f deployment/scout/compose.fleet-admin.yaml \
  -f deployment/scout/compose.fleet-tracking.yaml up -d --wait
```

The overlay passes the asset paths to the operator for profile matching.
Model files and PyTorch stay on the host. Use **Interactive tracking → Start
worker** in the selected robot's Admin panel. Only the matching managed
PID, profile and fresh ready heartbeat enable target selection. **Stop
worker** terminates the active generation. A fresh launch requires a new
selection and shares the same CPU slot as Camera registration.
The operator admits camera frames to the managed tracking feed only while a
target session is active. Current camera and Drive keep their separate paths.

The default profile version is 2. The opt-in hosted test uses version 3 and
the existing explicit four-second initial handoff envelope. To select that
profile on both sides, also export `PUPPYPI_TRACKING_PROFILE=3` and
`PUPPYPI_TRACKING_INITIAL_GAP_S=4` before starting both the operator and
the host supervisor. This option leaves the sustained timing and quality
gates in force.

Set `PUPPYPI_TRACKING_THREADS` before starting both processes to select a
different Torch thread count for a declared host experiment. The default
is eight. The Compose overlay and managed worker carry the same setting,
and the preview records the real Torch thread count and Linux CPU affinity.

The CPU worker also accepts the opt-in
`PUPPYPI_TRACKING_CPU_LAYOUT=channels_last_interleaved` for a declared layout
experiment. Export it before starting the operator and host supervisor.
The saved profile identifies the setting and the preview records the actual
worker layout. `recorded` remains the default execution profile.
`PUPPYPI_TRACKING_CPU_ENCODER=jit_frozen` selects the optional frozen
original PixelEncoder at 640 × 480 on CPU. It prepares its graph before
the worker reports ready. The saved profile and worker provenance identify
the unqualified experiment. `eager` is the default. The
[hosted comparison](../docs/80-observation-acceptance.md#frozen-original-cutie-pixel-encoder)
records timing failures and the pixel differences on the longer sequence.
[Fleet tracking charter](../tests/acceptance/fleet/perception/tracking.md)

### Mind Palace recorded memory

Prepare `.venv-memory` and the pinned upstream once with `make memory-setup`.
Prepare the same Fleet simulator profiles with `--observation-experiments`.
Add the memory overlay to the existing Scout and Admin Compose deployment.

```bash
export PUPPYPI_MEMORY_ENABLED=1
docker compose -p "$SCOUT_FLEET_PROJECT" \
  -f deployment/scout/compose.fleet.yaml \
  -f deployment/scout/compose.fleet-admin.yaml \
  -f deployment/scout/compose.fleet-memory.yaml up -d --wait
```

Launch the host supervisor documented above with the same
`PUPPYPI_MEMORY_ENABLED` value and the configured worker credentials in
its environment. The overlay passes the optional model and upstream
settings to Scout. The key stays in the host worker environment. Use
the selected robot's **Modules → Mind Palace → Start worker** to process
queued captures and questions for that store. Admin readiness reflects
the owned process and its fresh heartbeat. A provider request is needed
to qualify remote service access.

**Stop worker** ends the owned consumer. Already queued jobs remain
available for explicit restart. Interrupted running jobs retain their
terminal status and evidence. An API request already sent to a provider
may already have incurred a charge. The operator can read recorded
history while the worker is off. Set the existing
`PUPPYPI_MEMORY_BUDGET_FILE` and `PUPPYPI_MEMORY_GLOBAL_CALL_BUDGET` in the
host supervisor environment to share an explicit cap across its memory
workers. [Fleet Mind Palace acceptance](../tests/acceptance/fleet/evidence/memory.md)
