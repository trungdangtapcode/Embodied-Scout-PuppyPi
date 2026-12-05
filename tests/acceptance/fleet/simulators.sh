# shellcheck shell=bash

targets=()
declare -A simulator_relays=()

load_simulators() {
    local registry=$1 table=$2 robot relay
    uv run --locked --extra dev --extra app python -m deployment.simulation.targets "$registry" >"$table" || return
    while IFS=$'\t' read -r robot relay; do
        targets+=("$robot")
        simulator_relays["$robot"]="$relay"
    done <"$table"
}

sim() {
    local robot=$1
    shift
    SCOUT_SIMULATOR_NAME="${simulator_relays[$robot]}" docker compose -p "$SCOUT_FLEET_PROJECT-$robot" \
        -f deployment/simulation/compose.yaml -f "$SCOUT_FLEET_PROFILES/$robot/services.json" "$@"
}

prepare_simulators() {
    local scenario=$1
    shift
    local robot scene render_threads alpha_cpu_period="${SCOUT_FLEET_ALPHA_CPU_PERIOD_US:-}"
    local -a runtime_options
    if [[ "$scenario" == drive-loss ]]; then
        alpha_cpu_period="${alpha_cpu_period:-${SCOUT_DRIVE_LOSS_GAZEBO_CPU_PERIOD_US:-}}"
    fi
    for robot in "${targets[@]}"; do
        scene=furnished_room_v1
        if [[ "$robot" == bravo ]]; then scene=diagnostic_room_v1; fi
        render_threads=2
        runtime_options=("$@")
        if [[ "$robot" == alpha && ( "$scenario" == drive-obstacles || "$scenario" == drive-loss ) ]]; then
            render_threads="${SCOUT_FLEET_ALPHA_RENDER_THREADS:-2}"
            if [[ "${SCOUT_FLEET_ALPHA_SEPARATE_BRIDGE:-0}" == 1 ]]; then
                if [[ -n "${SCOUT_FLEET_ALPHA_GAZEBO_CPUS:-}${SCOUT_FLEET_ALPHA_GAZEBO_CPU_SET:-}" ||
                    ( "$scenario" == drive-loss && -n "${SCOUT_DRIVE_LOSS_GAZEBO_CPUS:-}" ) ]]; then
                    printf '%s\n' 'Separate bridge and combined Gazebo CPU diagnostics require different profiles.' >&2
                    return 1
                fi
                runtime_options+=(--bridge-cpus "${SCOUT_FLEET_ALPHA_BRIDGE_CPUS:-1}")
                if [[ -n "${SCOUT_FLEET_ALPHA_BRIDGE_OPENCV_THREADS:-}" ]]; then
                    runtime_options+=(--bridge-opencv-threads "$SCOUT_FLEET_ALPHA_BRIDGE_OPENCV_THREADS")
                fi
            fi
        fi
        if [[ "$robot" == alpha && -n "$alpha_cpu_period" ]]; then
            runtime_options+=(--cpu-period-us "$alpha_cpu_period")
        fi
        if [[ "$scenario" == drive-loss && "$robot" == alpha && -n "${SCOUT_DRIVE_LOSS_ALPHA_PHYSICAL_MODEL:-}" ]]; then
            runtime_options+=(--physical-model "$SCOUT_DRIVE_LOSS_ALPHA_PHYSICAL_MODEL")
        fi
        uv run --locked --extra dev --extra app python scripts/gazebo_session.py prepare-compose \
            --backend hiwonder_sdk_qemu_v1 --sdk-profile joystick-autogait --render-threads "$render_threads" \
            --scene "$scene" --compose-dir "$SCOUT_FLEET_PROFILES/$robot" "${runtime_options[@]}"
    done
}
