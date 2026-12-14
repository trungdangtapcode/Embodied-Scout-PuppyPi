#!/usr/bin/env bash
# Exercise the kit entry point with the recorded camera. Never enable motion on replay.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../../.."
run=$(realpath "${1:?Select the run directory containing the isolated static build}")
source deployment/scout/physical-cluster.env
if [[ ! -s "$run/pairing-code" ]]; then openssl rand -hex 24 > "$run/pairing-code"; fi
if [[ -f "$run/scout.log" ]]; then mv "$run/scout.log" "$run/scout-$(date +%s%N).log"; fi
{
  printf 'PI_PYTHON=%q\n' "$PWD/.venv-dev/bin/python"
  printf 'PI_RELAY_PORT=%q\n' "${WORLD_REPLAY_PORT:-18768}"
  printf 'PI_WORLD_PORT=%q\n' "$HOST_WORLD_PORT"
  printf 'PI_WORLD_SCOUT_PORT=%q\n' "$HOST_WORLD_SCOUT_PORT"
  echo PI_WORLD_ROBOT_ID=mapping-replay
  for key in CONTROL_WINDOW_S COMMAND_LEASE_S FRAME_MAX_AGE_S; do
    printf '%s=%q\n' "$key" "${!key}"
  done
} > "$run/replay.env"
exec deployment/scout/world_model/operator.sh "$run" "$run/replay.env" camera
