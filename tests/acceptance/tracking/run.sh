#!/usr/bin/env bash
set -euo pipefail
umask 077
launcher_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
root="$(git -C "$launcher_dir" rev-parse --show-toplevel)"
cd "$root"
owned_worker=false
if [[ "${1:-}" == --owned-worker ]]; then
    owned_worker=true
    shift
fi
mode=${1:-duration}
case "$mode" in
    duration|availability|camera-gap|stop-ack|evidence-retry|landscape-preview|source-clock|vision-source-window) ;;
    *) printf 'Unknown tracking acceptance mode: %s\n' "$mode" >&2; exit 2 ;;
esac
relay_case=false
if [[ "$mode" == source-clock || "$mode" == vision-source-window ]]; then
    relay_case=true
else
    : "${PUPPYPI_HANDOFF_BOX:?Supply an operator-inspected source-pixel box.}"
fi
if ! "$owned_worker"; then
    exec python3 "${launcher_dir%/*}/common/launcher_owner.py" tracking "$launcher_dir/run.sh" "$mode"
fi
: "${SCOUT_TRACKING_ARTIFACTS:?Owned worker requires its private tracking directory}"
artifacts="$SCOUT_TRACKING_ARTIFACTS"
if [[ "${artifacts%/*}" != "$root/runs" || ! "${artifacts##*/}" =~ ^acceptance-tracking-[a-z0-9]+$ ||
      ! -d "$artifacts" || -L "$artifacts" ]]; then
    printf 'Invalid private tracking directory.\n' >&2
    exit 2
fi
tag="${artifacts##*/}"
export UV_PROJECT_ENVIRONMENT=.venv-dev
export PYTHONPATH="$PWD"
export SCOUT_GAZEBO_RUNTIME_IMAGE="puppypi-gazebo-runtime:${tag,,}"
export SCOUT_GAZEBO_RUN_DIR="$artifacts/runtime"
export PUPPYPI_APP_STATIC_DIR="$artifacts/web" TEACH_FIND_DATA_DIR="$artifacts/store"
export CUDA_VISIBLE_DEVICES=-1 PUPPYPI_TRACKING_ENABLED=1 PUPPYPI_TRACKING_DEVICE=cpu
export PUPPYPI_TRACKING_PROFILE=3 PUPPYPI_TRACKING_INITIAL_GAP_S=4
export PUPPYPI_TRACKING_OFFER_HZ="${PUPPYPI_TRACKING_OFFER_HZ:-5}"
case "$PUPPYPI_TRACKING_OFFER_HZ" in
    5) ;;
    6)
        if [[ "$mode" != duration || "${PUPPYPI_TRACKING_ADMISSION_SCHEDULE:-}" != fixed_slots ]]; then
            printf 'The 6 Hz acceptance experiment requires fixed slots and the duration charter.\n' >&2
            exit 2
        fi
        ;;
    *) printf 'Unknown tracking acceptance rate.\n' >&2; exit 2 ;;
esac
export PUPPYPI_TRACKING_SOURCES="$PWD/.upstream/tracking" PUPPYPI_TRACKING_WEIGHTS="$PWD/data/models/tracking"
export PUPPYPI_MEMORY_ENABLED=0 PUPPYPI_VISION_ENABLED=0 PUPPYPI_ENROLLMENT_ENABLED=0
if [[ "$mode" == duration ]]; then
    export PUPPYPI_TRACKING_SESSION_SECONDS=330
fi
unset PUPPYPI_OPERATOR_TOKEN
host=
worker=
cpu_run=
cpu_options=()
if [[ -n "${PUPPYPI_TRACKING_SIMULATOR_CPUS:-}" ]]; then
    if [[ "$mode" != duration ]]; then
        printf 'Simulator CPU placement requires the duration charter.\n' >&2
        exit 2
    fi
    cpu_options=(--simulator-cpus "$PUPPYPI_TRACKING_SIMULATOR_CPUS")
fi
worker_command=(.venv-tracking/bin/python -m teach_and_find.tracking.worker)
if [[ -n "${PUPPYPI_TRACKING_WORKER_CPUS:-}" ]]; then
    worker_command=(taskset --cpu-list "$PUPPYPI_TRACKING_WORKER_CPUS" "${worker_command[@]}")
fi
case "${PUPPYPI_TRACKING_WORKER_OMP_BINDING:-}" in
    "") ;;
    close)
        worker_command=(env OMP_PROC_BIND=close OMP_PLACES=threads "${worker_command[@]}")
        ;;
    close-passive)
        worker_command=(env OMP_PROC_BIND=close OMP_PLACES=threads OMP_WAIT_POLICY=passive "${worker_command[@]}")
        ;;
    *) printf 'Unknown OpenMP binding experiment.\n' >&2; exit 2 ;;
esac
if [[ -n "${PUPPYPI_TRACKING_WORKER_OMP_SPINCOUNT:-}" ]]; then
    if [[ ! "$PUPPYPI_TRACKING_WORKER_OMP_SPINCOUNT" =~ ^[0-9]+$ ]]; then
        printf 'The OpenMP spin count must be a nonnegative integer.\n' >&2
        exit 2
    fi
    worker_command=(env GOMP_SPINCOUNT="$PUPPYPI_TRACKING_WORKER_OMP_SPINCOUNT" "${worker_command[@]}")
fi

stop_owned() {
    local pid=$1 name=$2
    kill -TERM "$pid" 2>/dev/null || true
    for _ in {1..75}; do
        if ! kill -0 "$pid" 2>/dev/null; then
            wait "$pid" || true
            return 0
        fi
        sleep .2
    done
    printf '%s did not exit after SIGTERM.\n' "$name" >>"$artifacts/cleanup.log"
    kill -KILL "$pid" 2>/dev/null || true
    wait "$pid" || true
    return 1
}

cleanup() {
    local run_status=$? teardown_status=0
    trap '' HUP INT TERM
    trap - EXIT
    if [[ -n "$cpu_run" ]]; then
        .venv-dev/bin/python tests/acceptance/tracking/cpu_allocation.py "$cpu_run" "$host" "$worker" "${cpu_options[@]}" \
            >"$artifacts/cpu-end.json" 2>"$artifacts/cpu-end.log" || teardown_status=1
    fi
    if [[ -n "$worker" ]]; then
        stop_owned "$worker" worker || teardown_status=1
    fi
    if [[ -n "$host" ]]; then
        stop_owned "$host" host || teardown_status=1
    fi
    if docker image inspect "$SCOUT_GAZEBO_RUNTIME_IMAGE" >/dev/null 2>&1; then
        docker image rm "$SCOUT_GAZEBO_RUNTIME_IMAGE" >>"$artifacts/cleanup.log" 2>&1 || teardown_status=1
    fi
    if [[ -n "$(ss -ltnH '( sport = :18769 or sport = :18770 )')" ]] ||
       [[ "$relay_case" == true && -n "$(ss -ltnH '( sport = :18772 )')" ]]; then
        printf 'Tracking listener survived teardown.\n' >>"$artifacts/cleanup.log"
        teardown_status=1
    fi
    printf '{"run_exit_code":%d,"teardown_exit_code":%d}\n' "$run_status" "$teardown_status" \
        >"$artifacts/teardown-status.json"
    if (( teardown_status != 0 )); then exit "$teardown_status"; fi
    exit "$run_status"
}
if [[ -n "$(ss -ltnH '( sport = :18769 or sport = :18770 )')" ]] ||
   [[ "$relay_case" == true && -n "$(ss -ltnH '( sport = :18772 )')" ]]; then
    printf 'Tracking test ports already in use.\n' >&2
    exit 1
fi
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP
preflight_log="$artifacts/sdk-preflight.log"
if ! .venv-dev/bin/python scripts/vendor_sdk_runtime.py preflight >"$preflight_log" 2>&1; then
    cat "$preflight_log" >&2
    exit 1
fi
npm --prefix web run build -- --outDir "$PUPPYPI_APP_STATIC_DIR" >"$artifacts/build.log" 2>&1
.venv-dev/bin/python scripts/gazebo_session.py setup >"$artifacts/runtime-build.log" 2>&1
.venv-dev/bin/python scripts/gazebo_session.py run --observation-experiments \
    --backend hiwonder_sdk_qemu_v1 --sdk-profile joystick-autogait --scene furnished_room_v1 \
    --relay-port 18769 --app-port 18770 --render-threads 2 --jpeg-quality 50 \
    >"$artifacts/host.log" 2>&1 &
host=$!
for _ in {1..180}; do
    if curl --silent --fail http://127.0.0.1:18770/api/health >/dev/null; then break; fi
    kill -0 "$host"
    sleep .5
done
curl --silent --fail http://127.0.0.1:18770/api/health >"$artifacts/health.json"
.venv-dev/bin/python tests/acceptance/common/deployment_fingerprints.py \
    --deployment-id "${artifacts##*/}" \
    --app-root "$root" --data-dir "$TEACH_FIND_DATA_DIR" --bundle-dir "$PUPPYPI_APP_STATIC_DIR" \
    >"$artifacts/deployment-fingerprints.json"
shopt -s nullglob
pairing=("$SCOUT_GAZEBO_RUN_DIR"/*/pairing-code.txt)
[[ ${#pairing[@]} == 1 ]]
export PUPPYPI_HANDOFF_RUN="$artifacts/browser" PUPPYPI_HANDOFF_URL=http://127.0.0.1:18770
export PUPPYPI_HANDOFF_PAIRING_FILE="${pairing[0]}" PUPPYPI_HANDOFF_EXPECT_DEVICE=cpu
if [[ "$relay_case" == true ]]; then
    relay_options=()
    if [[ "$mode" == vision-source-window ]]; then relay_options+=(--vision-window); fi
    PUPPYPI_TRACKING_ENABLED=0 .venv-dev/bin/python tests/acceptance/tracking/source_clock.py \
        "$artifacts" 18769 18772 "${relay_options[@]}"
elif [[ "$mode" == availability ]]; then
    node tests/acceptance/tracking/availability.mjs >"$artifacts/browser.log" 2>&1
else
    "${worker_command[@]}" >"$artifacts/worker.log" 2>&1 &
    worker=$!
    if [[ "$mode" == duration && ( "${PUPPYPI_TRACKING_CAPTURE_CPU:-0}" == 1 || ${#cpu_options[@]} -gt 0 ||
        -n "${PUPPYPI_TRACKING_WORKER_OMP_BINDING:-}" || -n "${PUPPYPI_TRACKING_WORKER_OMP_SPINCOUNT:-}" ) ]]; then
        cpu_run="${pairing[0]%/*}"
        export PUPPYPI_HANDOFF_CPU_RUN="$cpu_run" PUPPYPI_HANDOFF_HOST_PID="$host" PUPPYPI_HANDOFF_WORKER_PID="$worker"
    fi
    if [[ "$mode" == landscape-preview ]]; then
        node tests/acceptance/tracking/landscape-preview.mjs >"$artifacts/browser.log" 2>&1
    elif [[ "$mode" == camera-gap ]]; then
        PUPPYPI_TRACKING_MANIFEST="${pairing[0]%/*}/manifest.json" \
            node tests/acceptance/tracking/camera-gap.mjs >"$artifacts/browser.log" 2>&1
    elif [[ "$mode" == stop-ack ]]; then
        node tests/acceptance/tracking/stop-ack.mjs >"$artifacts/browser.log" 2>&1
    elif [[ "$mode" == evidence-retry ]]; then
        node tests/acceptance/tracking/evidence-retry.mjs >"$artifacts/browser.log" 2>&1
    else
        PUPPYPI_HANDOFF_RECORD_VIDEO=1 node scripts/experiments/tracking/handoff.mjs \
            --live-acceptance >"$artifacts/browser.log" 2>&1
    fi
fi
