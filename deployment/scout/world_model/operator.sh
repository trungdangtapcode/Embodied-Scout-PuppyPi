#!/usr/bin/env bash
# Shared Scout process for a loopback ROS relay and a separate ARTDECO worker.
set -euo pipefail
umask 077
run=$(realpath "${1:?Select a private run directory with static/ and pairing-code}")
# shellcheck source=deployment/scout/physical-cluster.env
source "${2:?Select the operator environment file}"
mode=${3:-camera}
[[ -s "$run/pairing-code" && -s "$run/static/index.html" ]]
export PUPPYPI_APP_STATIC_DIR="$run/static"
PUPPYPI_OPERATOR_TOKEN=$(cat "$run/pairing-code")
export PUPPYPI_OPERATOR_TOKEN
export CUDA_VISIBLE_DEVICES=-1 PUPPYPI_WORLD_MODEL_ENABLED=1 PUPPYPI_TELEMETRY_ENABLED=0
export PUPPYPI_WORLD_MODEL_URL="http://127.0.0.1:$PI_WORLD_PORT"
export PUPPYPI_WAYPOINT_ENABLED=0 PUPPYPI_WAYPOINT_ACTUATION_ENABLED=0
export PUPPYPI_MEMORY_ENABLED=0 PUPPYPI_TRACKING_ENABLED=0 PUPPYPI_VISION_ENABLED=0
export PUPPYPI_ENROLLMENT_ENABLED=0 PUPPYPI_SEARCH_ENABLED=0
flags=()
case $mode in
  camera) ;;
  manual)
    [[ $ALLOW_MOTION == 1 && $WONDERPI_NORMAL == 1 ]] || exit 2
    flags+=(--allow-motion --wonderpi-normal)
    if [[ $CONTINUOUS_DRIVE == 1 ]]; then flags+=(--continuous-drive); fi
    if [[ $PREPARE_RELAY == 1 ]]; then flags+=(--prepare-relay); fi
    ;;
  *) exit 2 ;;
esac
exec "$PI_PYTHON" -u -m teach_and_find.mobile --robot relay --relay-host 127.0.0.1 \
  --relay-port "$PI_RELAY_PORT" --relay-robot-id "$PI_WORLD_ROBOT_ID" --host 127.0.0.1 \
  --port "$PI_WORLD_SCOUT_PORT" --data-dir "$run/data" "${flags[@]}" \
  --control-window-s "$CONTROL_WINDOW_S" --command-lease-s "$COMMAND_LEASE_S" \
  --frame-max-age-s "$FRAME_MAX_AGE_S" > "$run/scout.log" 2>&1
