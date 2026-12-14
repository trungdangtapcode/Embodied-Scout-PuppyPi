#!/usr/bin/env bash
# Foreground session for the mapping walk. Never use the physical relay.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../../.."
run=$(realpath "${1:?Supply the test root with its static bundle}")
trial="${2:?Select a fresh trial name}"
[[ "$trial" =~ ^[a-z0-9_-]+$ ]] || exit 2
source deployment/scout/physical-cluster.env
target="$run/gazebo/$trial"
test -s "$run/static/index.html"
mkdir -p "$run/gazebo"
mkdir "$target"
export CUDA_VISIBLE_DEVICES=-1 PUPPYPI_WORLD_MODEL_ENABLED=1 PUPPYPI_TELEMETRY_ENABLED=0
if [[ ${WORLD_TEST_SCOPE:-mapping} == drive-only ]]; then export PUPPYPI_WORLD_MODEL_ENABLED=0; fi
export PUPPYPI_APP_STATIC_DIR="$run/static" PUPPYPI_WAYPOINT_ENABLED=0
export PUPPYPI_WORLD_MODEL_URL="http://127.0.0.1:${WORLD_TEST_GPU_PORT:-$HOST_WORLD_PORT}"
exec .venv-dev/bin/python -u scripts/gazebo_session.py run --backend hiwonder_sdk_qemu_v1 \
  --sdk-profile joystick-autogait --scene furnished_room_v1 --render-threads 2 \
  --relay-port 18769 --app-port 18086 --data-dir "$target/data" --camera-hz "${3:-10}" \
  --camera-drop-every "${4:-0}" \
  --control-window-s "$CONTROL_WINDOW_S" --command-lease-s "$COMMAND_LEASE_S" \
  --frame-max-age-s "$FRAME_MAX_AGE_S" > "$target/server.log" 2>&1
