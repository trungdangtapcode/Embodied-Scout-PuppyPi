#!/usr/bin/env bash
set -euo pipefail

launcher_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
root="$(git -C "$launcher_dir" rev-parse --show-toplevel)"
cd "$root"
journeys_dir="$root/tests/acceptance/fleet"
# shellcheck source=tests/acceptance/fleet/scenarios.sh
source "$launcher_dir/scenarios.sh"
owned_worker=false
if [[ "${1:-}" == --owned-worker ]]; then
    owned_worker=true
    shift
fi
mode="${1:-fleet}"
if [[ "$mode" == --list || "$mode" == --list-with-evidence ]]; then
    for scenario in "${!fleet_scenarios[@]}"; do
        read -r profile entrypoint reports <<<"${fleet_scenarios[$scenario]}"
        if [[ "$mode" == --list-with-evidence ]]; then
            printf '%s\t%s\t%s\n' "$scenario" "$profile" "$reports"
        else
            printf '%s\t%s\n' "$scenario" "$profile"
        fi
    done | LC_ALL=C sort
    exit
fi
if [[ "$mode" == all ]]; then
    printf 'Legacy all runs registration-and-fleet. Use matrix.py for the full Fleet catalog.\n' >&2
    mode=registration-and-fleet
fi
if [[ ! "$mode" =~ ^[a-z][a-z-]*$ || ! -v 'fleet_scenarios[$mode]' ]]; then
    printf 'Unknown Fleet acceptance mode: %s\n' "$mode" >&2
    exit 2
fi
read -r profile entrypoint reports <<<"${fleet_scenarios[$mode]}"
if [[ -z "$reports" ]]; then
    printf 'Fleet acceptance evidence is missing for %s.\n' "$mode" >&2
    exit 2
fi
if [[ "$mode" != fleet && ( -z "$entrypoint" || ! -f "$journeys_dir/$entrypoint" ) ]]; then
    printf 'Fleet acceptance journey is missing for %s.\n' "$mode" >&2
    exit 2
fi
if ! "$owned_worker"; then
    exec python3 "${launcher_dir%/*}/common/launcher_owner.py" fleet "$launcher_dir/run.sh" "$mode"
fi

journey() {
    local entry=$1
    shift
    node "$journeys_dir/$entry" "$@"
}

# shellcheck source=tests/acceptance/fleet/simulators.sh
source "$launcher_dir/simulators.sh"

: "${SCOUT_FLEET_ARTIFACTS:?Owned worker requires its private Fleet directory}"
if [[ "${SCOUT_FLEET_ARTIFACTS%/*}" != "$root/runs" ||
      ! "${SCOUT_FLEET_ARTIFACTS##*/}" =~ ^acceptance-fleet-[a-z0-9]+$ ||
      ! -d "$SCOUT_FLEET_ARTIFACTS" || -L "$SCOUT_FLEET_ARTIFACTS" ]]; then
    printf 'Invalid private Fleet directory.\n' >&2
    exit 2
fi
id="${SCOUT_FLEET_ARTIFACTS##*/}"
id="${id,,}"
export SCOUT_FLEET_PROJECT="$id"
export SCOUT_FLEET_REGISTRY="$root/deployment/scout/fleet.example.json"
export SCOUT_FLEET_PROFILES="$SCOUT_FLEET_ARTIFACTS/simulators"
export SCOUT_FLEET_MANAGEMENT="$SCOUT_FLEET_ARTIFACTS/management"
export SCOUT_DATA_DIR="$SCOUT_FLEET_ARTIFACTS/evidence"
export SCOUT_SIMULATION_NETWORK="$id" SCOUT_APP_IMAGE="scout-console:$id"
export SCOUT_OPERATOR_PORT="${SCOUT_OPERATOR_PORT:-18481}"
export SCOUT_ADMIN_PORT="${SCOUT_ADMIN_PORT:-18484}"
export UV_PROJECT_ENVIRONMENT="${UV_PROJECT_ENVIRONMENT:-.venv-dev}"
if [[ "$mode" == session-expiry || "$mode" == phone-observer-expiry ]]; then
    export PUPPYPI_OPERATOR_SESSION_SECONDS=24
fi
if [[ "$mode" == archive-isolation ]]; then
    export PUPPYPI_TELEMETRY_ARCHIVE_BYTES=1048576
fi
mkdir -m 700 "$SCOUT_DATA_DIR" "$SCOUT_FLEET_PROFILES" "$SCOUT_FLEET_MANAGEMENT"
if [[ "$mode" == library && -n "${SCOUT_LIBRARY_RECOVERY_REPORT:-}" ]]; then
    python3 "$journeys_dir/evidence/prepare-library-recovery.py" \
        "$SCOUT_LIBRARY_RECOVERY_REPORT" "$SCOUT_FLEET_ARTIFACTS"
    entrypoint=evidence/library-recovery.mjs
fi
fleet=(docker compose -p "$id" -f deployment/scout/compose.fleet.yaml -f deployment/scout/compose.fleet-admin.yaml)
simulation_options=()
if [[ "$mode" == drive-dispatch ]]; then
    probe="$journeys_dir/operator/drive/probes"
    export SCOUT_DISPATCH_PROBE_SOURCE="$probe/dispatch_order_probe.py"
    fleet+=(-f "$probe/dispatch-order.compose.yaml")
fi
if [[ "$mode" == mixed-offline || "$mode" == mixed-relay-alias ]]; then
    export SCOUT_FLEET_REGISTRY="$root/deployment/scout/fleet.mixed.example.json"
    if [[ "$mode" == mixed-relay-alias ]]; then
        export SCOUT_FLEET_REGISTRY="$journeys_dir/physical/mixed-relay-alias.json"
    fi
    export SCOUT_FLEET_RELAYS="$SCOUT_FLEET_ARTIFACTS/relays"
    mkdir -m 700 "$SCOUT_FLEET_RELAYS"
    fleet+=(-f deployment/scout/compose.fleet-physical.yaml)
fi
if [[ "$profile" == tracking ]]; then
    fleet+=(-f deployment/scout/compose.fleet-tracking.yaml)
    simulation_options+=(--observation-experiments)
    export PUPPYPI_TRACKING_ENABLED=1 PUPPYPI_TRACKING_DEVICE=cpu
    export PUPPYPI_TRACKING_SOURCES="$root/.upstream/tracking" PUPPYPI_TRACKING_WEIGHTS="$root/data/models/tracking"
    export PUPPYPI_TRACKING_PROFILE=3 PUPPYPI_TRACKING_INITIAL_GAP_S=4
fi
if [[ "$profile" == memory* ]]; then
    fleet+=(-f deployment/scout/compose.fleet-memory.yaml)
    simulation_options+=(--observation-experiments)
    export PUPPYPI_MEMORY_ENABLED=1
    export PUPPYPI_MEMORY_BUDGET_FILE="$SCOUT_FLEET_ARTIFACTS/no-paid-attempts.json"
    export PUPPYPI_MEMORY_GLOBAL_CALL_BUDGET=0
    if [[ "$mode" == memory-interruption ]]; then
        export PUPPYPI_MEMORY_GLOBAL_CALL_BUDGET=1
        printf '%s\n' '{"limit":1,"attempts":1,"reserved_at":[]}' >"$PUPPYPI_MEMORY_BUDGET_FILE"
    fi
    if [[ "$profile" == memory ]]; then
        unset OPENAI_API_KEY
    else
        : "${OPENAI_API_KEY:?A real configured key is required to verify worker readiness. Paid calls are blocked.}"
    fi
fi
# Browser journeys use the same project and overlays for credentials and service recovery.
python3 -c 'import json, sys; print(json.dumps(sys.argv[1:]))' "${fleet[@]:1}" \
    >"$SCOUT_FLEET_ARTIFACTS/scout-compose-args.json"
supervisor_pid=
registration_pid=
network_created=false
runtime_image=
contact_build=
fleet_cpu_budget=30
if [[ "$mode" == paused-simulator ]]; then fleet_cpu_budget=20; fi

start_supervisor() {
    local cpu_budget=$1
    "$UV_PROJECT_ENVIRONMENT/bin/python" -m deployment.simulation.supervisor --project "$id" \
        --registry "$SCOUT_FLEET_REGISTRY" --profiles "$SCOUT_FLEET_PROFILES" \
        --management-dir "$SCOUT_FLEET_MANAGEMENT" --cpu-budget "$cpu_budget" --memory-budget-mib 15000 \
        >"$SCOUT_FLEET_ARTIFACTS/supervisor-$cpu_budget.log" 2>&1 &
    supervisor_pid=$!
    for _ in {1..40}; do
        if [[ -S "$SCOUT_FLEET_MANAGEMENT/supervisor.sock" ]]; then return; fi
        kill -0 "$supervisor_pid" || return 1
        sleep .25
    done
    printf 'Host supervisor did not open its socket.\n' >&2
    return 1
}

stop_supervisor() {
    if [[ -n "$supervisor_pid" ]]; then
        kill -TERM "$supervisor_pid" 2>/dev/null || true
        local status=0
        wait "$supervisor_pid" || status=$?
        supervisor_pid=
        return "$status"
    fi
}

reclaim_model_socket() {
    flock -n "$SCOUT_FLEET_MANAGEMENT/registration.lock" \
        rm -f -- "$SCOUT_FLEET_MANAGEMENT/registration.sock"
}

reap_model_supervisor() {
    local status=0
    wait "$registration_pid" || status=$?
    registration_pid=
    case "$mode:$status" in
        tracking:137|registration:137|registration-and-fleet:137)
            printf 'Model supervisor exited with status 137; reclaiming its socket.\n' \
                >>"$SCOUT_FLEET_ARTIFACTS/cleanup.log"
            reclaim_model_socket
            ;;
        *) return "$status" ;;
    esac
}

record_health() {
    local containers
    mapfile -t containers < <("$@" ps -aq)
    if (( ${#containers[@]} )); then
        docker inspect --format '{{.Name}} {{.State.Status}} {{json .State.Health}}' "${containers[@]}"
    fi
}

cleanup() {
    local run_status=$? teardown_status=0
    # Once cleanup owns the session, repeated terminal signals must not cut it short.
    trap '' INT TERM
    trap - EXIT
    if [[ -n "$registration_pid" ]]; then
        kill -TERM "$registration_pid" 2>/dev/null || true
        reap_model_supervisor || teardown_status=1
    fi
    stop_supervisor || teardown_status=1
    if [[ -n "$contact_build" ]] && docker container inspect "$contact_build" >/dev/null 2>&1; then
        docker container rm -f "$contact_build" >>"$SCOUT_FLEET_ARTIFACTS/cleanup.log" 2>&1 || teardown_status=1
    fi
    if "$network_created"; then
        {
            record_health "${fleet[@]}" || true
            for robot in "${targets[@]}"; do
                record_health sim "$robot" || true
            done
        } >"$SCOUT_FLEET_ARTIFACTS/health-before-teardown.log" 2>&1
        "${fleet[@]}" stop >>"$SCOUT_FLEET_ARTIFACTS/cleanup.log" 2>&1 || teardown_status=1
        "${fleet[@]}" logs --no-color >"$SCOUT_FLEET_ARTIFACTS/scout.log" 2>&1 || true
        "${fleet[@]}" down >>"$SCOUT_FLEET_ARTIFACTS/cleanup.log" 2>&1 || teardown_status=1
        for robot in "${targets[@]}"; do
            sim "$robot" logs --no-color >"$SCOUT_FLEET_ARTIFACTS/$robot.log" 2>&1 || true
            SCOUT_SIMULATOR_NAME="${simulator_relays[$robot]}" \
                python3 -m deployment.simulation.compose_teardown --project "$SCOUT_FLEET_PROJECT-$robot" \
                --directory "$SCOUT_FLEET_PROFILES/$robot" >>"$SCOUT_FLEET_ARTIFACTS/cleanup.log" 2>&1 || teardown_status=1
        done
        docker network rm "$SCOUT_SIMULATION_NETWORK" >>"$SCOUT_FLEET_ARTIFACTS/cleanup.log" 2>&1 || teardown_status=1
    fi
    local socket
    for socket in scout.sock supervisor.sock registration.sock; do
        if [[ -S "$SCOUT_FLEET_MANAGEMENT/$socket" ]]; then
            printf 'Owned management socket survived shutdown: %s.\n' "$socket" >>"$SCOUT_FLEET_ARTIFACTS/cleanup.log"
            if [[ "$socket" == registration.sock ]]; then
                reclaim_model_socket || printf 'Model supervisor still owns its socket.\n' >>"$SCOUT_FLEET_ARTIFACTS/cleanup.log"
            else
                rm -f "$SCOUT_FLEET_MANAGEMENT/$socket"
            fi
            teardown_status=1
        fi
    done
    if docker image inspect "$SCOUT_APP_IMAGE" >/dev/null 2>&1; then
        docker image rm "$SCOUT_APP_IMAGE" >>"$SCOUT_FLEET_ARTIFACTS/cleanup.log" 2>&1 || teardown_status=1
    fi
    if [[ -n "$runtime_image" ]] && docker image inspect "$runtime_image" >/dev/null 2>&1; then
        docker image rm "$runtime_image" >>"$SCOUT_FLEET_ARTIFACTS/cleanup.log" 2>&1 || teardown_status=1
    fi
    printf '{"run_exit_code":%d,"teardown_exit_code":%d}\n' "$run_status" "$teardown_status" \
        >"$SCOUT_FLEET_ARTIFACTS/teardown-status.json"
    if (( teardown_status != 0 )); then exit "$teardown_status"; fi
    exit "$run_status"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

load_simulators "$SCOUT_FLEET_REGISTRY" "$SCOUT_FLEET_ARTIFACTS/simulators.tsv"
preflight_log="$SCOUT_FLEET_ARTIFACTS/sdk-preflight.log"
if ! uv run --locked --extra dev --extra app python scripts/vendor_sdk_runtime.py preflight >"$preflight_log" 2>&1; then
    cat "$preflight_log" >&2
    exit 1
fi
if [[ "${SCOUT_BUILD_GAZEBO_RUNTIME:-0}" == 1 ]]; then
    runtime_image="puppypi-gazebo-runtime:$id"
    export SCOUT_GAZEBO_RUNTIME_IMAGE="$runtime_image" SCOUT_GAZEBO_RUN_DIR="$SCOUT_FLEET_ARTIFACTS/runtime"
    uv run --locked --extra dev --extra app python scripts/gazebo_session.py setup \
        >"$SCOUT_FLEET_ARTIFACTS/runtime-build.log" 2>&1
fi
if [[ "$mode" == sdk-timeout-recovery && "${SCOUT_SDK_PAUSE_AFTER_VELOCITY:-0}" == 1 ]]; then
    export PUPPYPI_SDK_RPC_TRACE=1
fi
prepare_simulators "$mode" "${simulation_options[@]}"
if [[ "$mode" == drive-loss && -n "${SCOUT_DRIVE_LOSS_BRIDGE_PERIOD_MS:-}" ]]; then
    python3 - "$SCOUT_FLEET_PROFILES/alpha/profile.json" "$SCOUT_DRIVE_LOSS_BRIDGE_PERIOD_MS" <<'PY'
import json
from pathlib import Path
import sys

path = Path(sys.argv[1])
period = int(sys.argv[2])
if period not in (10, 20):
    raise SystemExit("The bridge cadence comparison uses 10 ms and 20 ms profiles.")
profile = json.loads(path.read_text())
profile["control_period_s"] = period / 1000
path.write_text(json.dumps(profile, indent=2) + "\n")
PY
fi
if [[ "$mode" == sdk-timeout-recovery && "${SCOUT_SDK_PAUSE_AFTER_VELOCITY:-0}" == 1 ]]; then
    python3 "$journeys_dir/operator/recovery/pause-after-velocity.py" \
        --prepare "$SCOUT_FLEET_PROFILES/alpha"
fi
alpha_gazebo_cpus="${SCOUT_FLEET_ALPHA_GAZEBO_CPUS:-}"
alpha_gazebo_cpu_set="${SCOUT_FLEET_ALPHA_GAZEBO_CPU_SET:-}"
if [[ "$mode" == drive-loss ]]; then
    alpha_gazebo_cpus="${alpha_gazebo_cpus:-${SCOUT_DRIVE_LOSS_GAZEBO_CPUS:-}}"
fi
if [[ ( -n "$alpha_gazebo_cpus" || -n "$alpha_gazebo_cpu_set" ) &&
    ( "$mode" == drive-loss || "$mode" == drive-obstacles ) ]]; then
    cpu_args=()
    if [[ -n "$alpha_gazebo_cpus" ]]; then cpu_args+=(--cpus "$alpha_gazebo_cpus"); fi
    if [[ -n "$alpha_gazebo_cpu_set" ]]; then cpu_args+=(--cpu-set "$alpha_gazebo_cpu_set"); fi
    cpu_delta="$(python3 "$journeys_dir/operator/drive/probes/configure-gazebo-cpu.py" \
        "$SCOUT_FLEET_PROFILES/alpha" "${cpu_args[@]}")"
    fleet_cpu_budget=$((fleet_cpu_budget + cpu_delta))
fi
if [[ "$mode" == drive-obstacles || ( "$mode" == drive-loss &&
    ( "${SCOUT_DRIVE_LOSS_CONTACT_PROBE:-0}" == 1 || "${SCOUT_DRIVE_LOSS_WORLD_POSE_PROBE:-0}" == 1 ) ) ]]; then
    contact_build="$id-contact-build"
    contact_scope=global
    if [[ "$mode" == drive-obstacles ]]; then
        export SCOUT_FLEET_OBSTACLE_CONTACT_FILTER="${SCOUT_FLEET_OBSTACLE_CONTACT_FILTER:-1}"
        if [[ "$SCOUT_FLEET_OBSTACLE_CONTACT_FILTER" == 1 ]]; then contact_scope=obstacles; fi
    elif [[ "${SCOUT_DRIVE_LOSS_CONTACT_PROBE:-0}" == 1 ]]; then
        contact_scope="${SCOUT_DRIVE_LOSS_CONTACT_SOURCE:-global}"
    fi
    bash "$journeys_dir/operator/drive/probes/build-contact-probe.sh" "$SCOUT_FLEET_PROFILES/alpha" "$contact_build" \
        "$contact_scope" \
        >"$SCOUT_FLEET_ARTIFACTS/gazebo-contact-build.log" 2>&1
fi
bash deployment/scout/build.sh "$SCOUT_APP_IMAGE" >"$SCOUT_FLEET_ARTIFACTS/build.log" 2>&1
docker network create --label io.puppypi.owner=embodied-scout "$SCOUT_SIMULATION_NETWORK" >/dev/null
network_created=true
if [[ "$mode" != fleet-cold-start && "$mode" != simulator-startup-diagnostics && "$mode" != sdk-startup-diagnostics ]]; then
    for robot in "${targets[@]}"; do
        sim "$robot" up -d --wait --wait-timeout 60 >"$SCOUT_FLEET_ARTIFACTS/$robot-up.log" 2>&1
    done
fi
if [[ "$mode" == drive-loss && -n "${SCOUT_DRIVE_LOSS_ALPHA_PHYSICAL_MODEL:-}" ]]; then
    alpha_receipt="$SCOUT_FLEET_ARTIFACTS/alpha-physical-model.json"
    sim alpha exec -T gazebo cat /tmp/puppypi-scene/physical-model.json >"$alpha_receipt"
    python3 - "$alpha_receipt" "$SCOUT_DRIVE_LOSS_ALPHA_PHYSICAL_MODEL" <<'PY'
import json
from pathlib import Path
import sys

receipt, expected = sys.argv[1:]
actual = json.loads(Path(receipt).read_bytes())["profile"]
if actual != expected:
    raise SystemExit(f"Expected Alpha dynamics profile {expected}; Gazebo applied {actual}.")
PY
fi
"${fleet[@]}" up -d --wait --wait-timeout 40 >"$SCOUT_FLEET_ARTIFACTS/scout-up.log" 2>&1
start_supervisor "$fleet_cpu_budget"
{
    for robot in "${targets[@]}"; do
        mapfile -t containers < <(sim "$robot" ps -q)
        if (( ${#containers[@]} )); then
            docker inspect --format '{{.Name}} {{.Image}} {{json .NetworkSettings.Ports}}' "${containers[@]}"
        else
            printf '%s has no running containers at initial deployment.\n' "$robot"
        fi
    done
    mapfile -t scout < <("${fleet[@]}" ps -q)
    docker inspect --format '{{.Name}} {{.Image}} {{json .NetworkSettings.Ports}}' "${scout[@]}"
    git rev-parse HEAD
    git status --short
} >"$SCOUT_FLEET_ARTIFACTS/deployment.txt"
"${fleet[@]}" exec -T scout python - --deployment-id "${SCOUT_FLEET_ARTIFACTS##*/}" \
    <tests/acceptance/common/deployment_fingerprints.py \
    >"$SCOUT_FLEET_ARTIFACTS/deployment-fingerprints.json"
if [[ "$profile" != gazebo ]]; then
    "$UV_PROJECT_ENVIRONMENT/bin/python" -m deployment.registration.supervisor \
        --registry "$SCOUT_FLEET_REGISTRY" --data-dir "$SCOUT_DATA_DIR" \
        --management-dir "$SCOUT_FLEET_MANAGEMENT" >"$SCOUT_FLEET_ARTIFACTS/registration-supervisor.log" 2>&1 &
    registration_pid=$!
    for _ in {1..40}; do
        if [[ -S "$SCOUT_FLEET_MANAGEMENT/registration.sock" ]]; then break; fi
        kill -0 "$registration_pid"
        sleep .25
    done
    export SCOUT_TEST_REGISTRATION_PID="$registration_pid"
    case "$mode" in
        tracking|registration|registration-and-fleet)
            journey "$entrypoint"
            ;;
        tracking-source-restart|workload-isolation)
            journey "$entrypoint"
            kill -TERM "$registration_pid"
            ;;
        memory-overview|memory-capture-source)
            journey "$entrypoint"
            kill -TERM "$registration_pid"
            ;;
        memory*)
            journey "$entrypoint" "$mode"
            ;;
        *)
            printf 'No worker journey registered for %s.\n' "$mode" >&2
            exit 2
            ;;
    esac
    reap_model_supervisor
fi
case "$mode" in
    fleet|registration-and-fleet)
        journey operator/selection/fleet-handoff.mjs
        journey admin/admin.mjs
        journey admin/admin.mjs sdk-loss
        stop_supervisor
        start_supervisor 20
        journey admin/admin.mjs budget
        ;;
    sdk-loss)
        journey "$entrypoint" sdk-loss
        ;;
    simulator-startup-diagnostics)
        journey "$entrypoint" startup-diagnostics
        ;;
    sdk-startup-diagnostics)
        journey "$entrypoint" sdk-startup-diagnostics
        ;;
    scout-crash)
        journey "$entrypoint" crash
        ;;
    landscape-firefox)
        LIBGL_ALWAYS_SOFTWARE=1 journey "$entrypoint" firefox
        ;;
    supervisor-loss|supervisor-stop-loss)
        SCOUT_TEST_SUPERVISOR_PID="$supervisor_pid" journey "$entrypoint" "$mode"
        wait "$supervisor_pid" || test "$?" -eq 137
        supervisor_pid=
        ;;
    admin-journal-failure)
        SCOUT_TEST_SUPERVISOR_PID="$supervisor_pid" journey "$entrypoint"
        ;;
    *)
        if [[ "$profile" == gazebo ]]; then
            journey "$entrypoint"
        fi
        ;;
esac
