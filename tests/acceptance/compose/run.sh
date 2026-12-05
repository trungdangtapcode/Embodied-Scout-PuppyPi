#!/usr/bin/env bash
set -euo pipefail

launcher_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
root="$(git -C "$launcher_dir" rev-parse --show-toplevel)"
cd "$root"
journeys_dir="$root/tests/acceptance/compose"
# shellcheck source=tests/acceptance/compose/scenarios.sh
source "$launcher_dir/scenarios.sh"
owned_worker=false
if [[ "${1:-}" == --owned-worker ]]; then
    owned_worker=true
    shift
fi
scenario=${1:-operator}
if [[ "$scenario" == --list || "$scenario" == --list-with-evidence ]]; then
    for name in "${!compose_scenarios[@]}"; do
        read -r profile journey reports <<<"${compose_scenarios[$name]}"
        if [[ "$scenario" == --list-with-evidence ]]; then
            printf '%s\t%s\t%s\n' "$name" "$profile" "$reports"
        else
            printf '%s\t%s\n' "$name" "$profile"
        fi
    done | LC_ALL=C sort
    exit
fi
if [[ ! "$scenario" =~ ^[a-z][a-z-]*$ || ! -v 'compose_scenarios[$scenario]' ]]; then
    printf 'Unknown hosted scenario: %s\n' "$scenario" >&2
    exit 2
fi
read -r profile browser_entrypoint reports <<<"${compose_scenarios[$scenario]}"
if [[ "$profile" != android && ! -f "$journeys_dir/$browser_entrypoint" ]]; then
    printf 'Compose acceptance journey is missing for %s.\n' "$scenario" >&2
    exit 2
fi
export SCOUT_ACCEPTANCE_ARCHIVE_QUOTA_BYTES=67108864
case "$scenario" in
    android-connection)
        if ! "$owned_worker"; then
            python3 tests/acceptance/android/device.py
        fi
        ;;
    archive) export PUPPYPI_TELEMETRY_ARCHIVE_BYTES=1048576 ;;
    archive-duration) unset PUPPYPI_TELEMETRY_ARCHIVE_BYTES ;;
    archive-recovery)
        export PUPPYPI_TELEMETRY_ARCHIVE_BYTES=1048576 SCOUT_ACCEPTANCE_ARCHIVE_QUOTA_BYTES=1048576
        ;;
    collector-recovery) unset PUPPYPI_TELEMETRY_ARCHIVE_BYTES ;;
    recording-storage)
        unset PUPPYPI_TELEMETRY_ARCHIVE_BYTES
        export SCOUT_ACCEPTANCE_CONSOLE_OVERRIDE=tests/acceptance/compose/recording/recording-storage.compose.yaml
        ;;
esac
if ! "$owned_worker"; then
    exec python3 "${launcher_dir%/*}/common/launcher_owner.py" compose "$launcher_dir/run.sh" "$scenario"
fi
: "${SCOUT_ACCEPTANCE_ARTIFACTS:?Owned worker requires its private Compose directory}"
if [[ "${SCOUT_ACCEPTANCE_ARTIFACTS%/*}" != "$root/runs" ||
      ! "${SCOUT_ACCEPTANCE_ARTIFACTS##*/}" =~ ^acceptance-compose-[a-z0-9]+$ ||
      ! -d "$SCOUT_ACCEPTANCE_ARTIFACTS" || -L "$SCOUT_ACCEPTANCE_ARTIFACTS" ]]; then
    printf 'Invalid private Compose directory.\n' >&2
    exit 2
fi
id="${SCOUT_ACCEPTANCE_ARTIFACTS##*/}"
id="${id,,}"
export SCOUT_SIMULATION_PROJECT="$id-sim" SCOUT_CONSOLE_PROJECT="$id-console"
export SCOUT_SIMULATION_NETWORK="$id" SCOUT_SIMULATOR_NAME=acceptance-robot
export SCOUT_SIMULATOR_DIR="$SCOUT_ACCEPTANCE_ARTIFACTS/simulator"
export SCOUT_DATA_DIR="$SCOUT_ACCEPTANCE_ARTIFACTS/evidence"
export SCOUT_APP_IMAGE="scout-console:$id"
export SCOUT_OPERATOR_PORT="${SCOUT_OPERATOR_PORT:-18481}" SCOUT_ADMIN_PORT="${SCOUT_ADMIN_PORT:-18484}"
export UV_PROJECT_ENVIRONMENT="${UV_PROJECT_ENVIRONMENT:-.venv-dev}"

if [[ "$profile" == private-engine && -n "${SCOUT_ACCEPTANCE_ENGINE_DIR:-}" ]]; then
    : "${SCOUT_ACCEPTANCE_PREBUILT_IMAGE:?The private engine needs the built Scout image}"
    if [[ "$scenario" != engine-restart || "${DOCKER_HOST:-}" != unix:///tmp/scout-engine-*/run/docker.sock ]]; then
        printf 'The nested browser charter requires its private Docker Engine.\n' >&2
        exit 2
    fi
fi

sim=(docker compose -p "$SCOUT_SIMULATION_PROJECT" -f deployment/simulation/compose.yaml -f "$SCOUT_SIMULATOR_DIR/services.json")
console=(docker compose -p "$SCOUT_CONSOLE_PROJECT" -f deployment/scout/compose.single-robot.yaml)
if [[ "$scenario" == recording-storage ]]; then
    console+=(-f "$SCOUT_ACCEPTANCE_CONSOLE_OVERRIDE")
fi
network_requested=false
runtime_image=
pairing_file=
cleanup() {
    local run_status=$? teardown_status=0
    local network_id
    trap '' HUP INT TERM
    trap - EXIT
    if [[ -n "$pairing_file" ]]; then
        rm -f -- "$pairing_file" || teardown_status=1
    fi
    if "$network_requested"; then
        "${console[@]}" logs --no-color >"$SCOUT_ACCEPTANCE_ARTIFACTS/console.log" 2>&1 || true
        "${sim[@]}" logs --no-color >"$SCOUT_ACCEPTANCE_ARTIFACTS/simulation.log" 2>&1 || true
        "${console[@]}" down >>"$SCOUT_ACCEPTANCE_ARTIFACTS/cleanup.log" 2>&1 || teardown_status=1
        python3 -m deployment.simulation.compose_teardown --project "$SCOUT_SIMULATION_PROJECT" \
            --directory "$SCOUT_SIMULATOR_DIR" >>"$SCOUT_ACCEPTANCE_ARTIFACTS/cleanup.log" 2>&1 || teardown_status=1
        if ! network_id="$(docker network ls -q --filter "name=^$SCOUT_SIMULATION_NETWORK$" \
                --filter label=io.puppypi.owner=embodied-scout 2>>"$SCOUT_ACCEPTANCE_ARTIFACTS/cleanup.log")"; then
            teardown_status=1
        elif [[ -n "$network_id" ]]; then
            docker network rm "$network_id" >>"$SCOUT_ACCEPTANCE_ARTIFACTS/cleanup.log" 2>&1 || teardown_status=1
        fi
    fi
    if docker image inspect "$SCOUT_APP_IMAGE" >/dev/null 2>&1; then
        docker image rm "$SCOUT_APP_IMAGE" >>"$SCOUT_ACCEPTANCE_ARTIFACTS/cleanup.log" 2>&1 || teardown_status=1
    fi
    if [[ -n "$runtime_image" ]] && docker image inspect "$runtime_image" >/dev/null 2>&1; then
        docker image rm "$runtime_image" >>"$SCOUT_ACCEPTANCE_ARTIFACTS/cleanup.log" 2>&1 || teardown_status=1
    fi
    printf '{"run_exit_code":%d,"teardown_exit_code":%d}\n' "$run_status" "$teardown_status" \
        >"$SCOUT_ACCEPTANCE_ARTIFACTS/teardown-status.json"
    if (( teardown_status != 0 )); then exit "$teardown_status"; fi
    exit "$run_status"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

preflight_log="$SCOUT_ACCEPTANCE_ARTIFACTS/sdk-preflight.log"
if ! uv run --locked --extra dev --extra app python scripts/vendor_sdk_runtime.py preflight >"$preflight_log" 2>&1; then
    cat "$preflight_log" >&2
    exit 1
fi
if [[ "$profile" == private-engine && -z "${SCOUT_ACCEPTANCE_ENGINE_DIR:-}" ]]; then
    interruption=term
    if [[ "$scenario" == engine-crash-restart ]]; then interruption=kill; fi
    exec "$UV_PROJECT_ENVIRONMENT/bin/python" "$journeys_dir/engine_restart.py" \
        --operator-port "$SCOUT_OPERATOR_PORT" --admin-port "$SCOUT_ADMIN_PORT" \
        --interruption "$interruption" --compose-launcher "$launcher_dir/run.sh"
fi
mkdir -m 700 "$SCOUT_DATA_DIR"
if [[ "${SCOUT_BUILD_GAZEBO_RUNTIME:-0}" == 1 && "$scenario" != engine-restart ]]; then
    runtime_image="puppypi-gazebo-runtime:$id"
    export SCOUT_GAZEBO_RUNTIME_IMAGE="$runtime_image" SCOUT_GAZEBO_RUN_DIR="$SCOUT_ACCEPTANCE_ARTIFACTS/runtime"
    uv run --locked --extra dev --extra app python scripts/gazebo_session.py setup \
        >"$SCOUT_ACCEPTANCE_ARTIFACTS/runtime-build.log" 2>&1
fi
if [[ "$scenario" == engine-restart ]]; then
    docker image tag "$SCOUT_ACCEPTANCE_PREBUILT_IMAGE" "$SCOUT_APP_IMAGE"
else
    bash deployment/scout/build.sh "$SCOUT_APP_IMAGE" >"$SCOUT_ACCEPTANCE_ARTIFACTS/build.log" 2>&1
fi
prepare=(uv run --locked --extra dev --extra app python scripts/gazebo_session.py prepare-compose
    --backend hiwonder_sdk_qemu_v1 --sdk-profile joystick-autogait --scene furnished_room_v1
    --compose-dir "$SCOUT_SIMULATOR_DIR")
if [[ "$scenario" == engine-restart ]]; then
    # Prepare verifies the vendor registry digest on the source daemon.
    # The prepared Compose service executes the same imported image ID.
    DOCKER_HOST="${SCOUT_ACCEPTANCE_SOURCE_HOST:-}" \
        DOCKER_CONTEXT="${SCOUT_ACCEPTANCE_SOURCE_CONTEXT:-}" "${prepare[@]}"
    python3 - "$SCOUT_SIMULATOR_DIR/services.json" "$SCOUT_ACCEPTANCE_SDK_DIGEST" "$SCOUT_ACCEPTANCE_SDK_IMAGE_ID" <<'PY'
import json
from pathlib import Path
import sys

path = Path(sys.argv[1])
services = json.loads(path.read_text())
sdk = services["services"]["sdk"]
if sdk["image"] != sys.argv[2]:
    raise RuntimeError("The prepared SDK digest differs from the imported image's pin.")
sdk["image"] = sys.argv[3]
path.write_text(json.dumps(services, indent=2) + "\n")
PY
else
    "${prepare[@]}"
fi
network_requested=true
docker network create --label io.puppypi.owner=embodied-scout "$SCOUT_SIMULATION_NETWORK" >/dev/null
"${sim[@]}" up -d --wait --wait-timeout 60 >"$SCOUT_ACCEPTANCE_ARTIFACTS/simulation-up.log" 2>&1
"${console[@]}" up -d --wait --wait-timeout 40 >"$SCOUT_ACCEPTANCE_ARTIFACTS/console-up.log" 2>&1
{
    mapfile -t containers < <("${sim[@]}" ps -q)
    mapfile -t scout < <("${console[@]}" ps -q)
    docker inspect --format '{{.Name}} {{.Image}} {{json .NetworkSettings.Ports}}' "${containers[@]}" "${scout[@]}"
    printf 'Source HEAD: '
    git rev-parse HEAD
    git status --short
} >"$SCOUT_ACCEPTANCE_ARTIFACTS/deployment.txt"
"${console[@]}" exec -T scout python - --deployment-id "${SCOUT_ACCEPTANCE_ARTIFACTS##*/}" \
    <tests/acceptance/common/deployment_fingerprints.py \
    >"$SCOUT_ACCEPTANCE_ARTIFACTS/deployment-fingerprints.json"
status=0
if [[ "$scenario" == android-connection ]]; then
    pairing_file="$SCOUT_ACCEPTANCE_ARTIFACTS/android-pairing.txt"
    (umask 077; "${console[@]}" exec -T scout cat /run/scout/pairing-code.txt >"$pairing_file")
    python3 tests/acceptance/android/connection.py \
        --adb "$SCOUT_ANDROID_ADB" --serial "$SCOUT_ANDROID_SERIAL" --apk "$SCOUT_ANDROID_APK" \
        --server "${SCOUT_ANDROID_SERVER:-http://10.0.2.2:$SCOUT_OPERATOR_PORT}" \
        --pairing-code-file "$pairing_file" --output "$SCOUT_ACCEPTANCE_ARTIFACTS/android" || status=$?
else
    node "$journeys_dir/$browser_entrypoint" || status=$?
fi
if [[ "$scenario" == recording-storage ]]; then
    "${console[@]}" cp scout:/tmp/recording-storage-after.sqlite3 \
        "$SCOUT_ACCEPTANCE_ARTIFACTS/evidence/console-recordings.sqlite3" || status=1
fi
exit "$status"
