#!/usr/bin/env bash
# Isolated physical 3D World profile. No LightNav or automatic motion.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../.." && pwd)
config="$root/deployment/scout/physical-cluster.env"
MODE=camera
check=0
while (( $# )); do
  case $1 in
    --config) config=${2:?Supply a configuration path}; shift ;;
    --manual-drive) MODE=manual ;;
    --check) check=1 ;;
    *) echo "Usage: $0 [--config FILE] [--check] [--manual-drive]" >&2; exit 2 ;;
  esac
  shift
done
# shellcheck source=deployment/scout/physical-cluster.env
source "$config"
cd "$root"
for port in "$HOST_WORLD_PORT" "$HOST_WORLD_SCOUT_PORT" "$PI_RELAY_PORT" "$PI_WORLD_PORT" "$PI_WORLD_SCOUT_PORT"; do
  [[ $port =~ ^[1-9][0-9]{0,4}$ && $port -le 65535 ]] || exit 2
done
[[ $PI_WORLD_ROBOT_ID =~ ^[a-z0-9][a-z0-9-]{0,62}$ ]] || exit 2
if [[ $MODE == manual ]]; then [[ $ALLOW_MOTION == 1 && $WONDERPI_NORMAL == 1 ]] || exit 2; fi
RUN_ID="kit-$(date -u +%Y%m%d%H%M%S)-$(openssl rand -hex 4)"
run="$root/runs/world-model/$RUN_ID"
mkdir -p "$run/edge"
make app-build APP_BUILD_DIR="$run/static" > "$run/build.log" 2>&1 || { tail -16 "$run/build.log" >&2; exit 1; }
test -s "$run/static/index.html"
tar --exclude='__pycache__' --exclude='*.pyc' --exclude='teach_and_find/mobile/static' \
  -cf - teach_and_find | tar -xf - -C "$run"
cp "$here"/{operator,kit-session}.sh "$run/"
openssl rand -hex 24 > "$run/pairing-code"
# Export an allowlist, never a copy of the SSH settings or host credentials.
if [[ "$PI_PYTHON" == "$HOME/"* ]]; then PI_PYTHON="/home/$PI_SSH_USER/${PI_PYTHON#"$HOME"/}"; fi
for key in MODE RUN_ID PI_ROS_CONTAINER PI_PYTHON PI_WORLD_PORT PI_WORLD_SCOUT_PORT PI_RELAY_PORT \
    PI_WORLD_ROBOT_ID CONTROL_WINDOW_S COMMAND_LEASE_S FRAME_MAX_AGE_S ALLOW_MOTION \
    WONDERPI_NORMAL CONTINUOUS_DRIVE PREPARE_RELAY; do
  printf '%s=%q\n' "$key" "${!key}"
done > "$run/operator.env"
.venv-dev/bin/python - "$run" "$MODE" "$CONTINUOUS_DRIVE" "$PI_WORLD_ROBOT_ID" "$PI_RELAY_PORT" <<'PY'
import shutil, sys
from pathlib import Path
from scripts.pi_relay import CONTAINER_DIR, FILES, manager
run = Path(sys.argv[1])
motion = sys.argv[2] == "manual"
for file in FILES:
    shutil.copyfile(Path("scripts") / file, run / "edge" / file)
for action in ("start", "stop"):
    source = manager(action, motion, motion, motion and sys.argv[3] == "1", sys.argv[4],
                     container_dir=f"{CONTAINER_DIR}/{run.name}", port=int(sys.argv[5]))
    compile(source, action, "exec")
    (run / "edge" / (action + ".py")).write_text(source)
PY
(
  cd "$run"
  (cd edge && sha256sum -- *.py) > edge.sha256
  checksums=$(find . -type f -print0 | sort -z | xargs -0 sha256sum)
  printf '%s\n' "$checksums" > manifest.sha256
  sha256sum --quiet -c manifest.sha256
  bash -n kit-session.sh
  bash -n operator.sh
  "$root/.venv-dev/bin/python" -B -m teach_and_find.mobile --help > /dev/null
)
echo "Bundle $run"
if ((check)); then
  ARTDECO_IMAGE="$GPU_ARTDECO_IMAGE" ARTDECO_PORT="$GPU_WORLD_PORT" ARTDECO_GPU="$GPU_WORLD_DEVICE" \
    ARTDECO_ROOT="$GPU_ARTDECO_ROOT" ARTDECO_RESULTS="$GPU_ARTDECO_ROOT/physical-results" \
    docker compose -f "$here/compose.yaml" config -q
  echo "Offline package and Compose checks passed. No SSH or robot session was opened."
  exit 0
fi
[[ -z $(ss -H -ltn "sport = :$HOST_WORLD_SCOUT_PORT") ]] || { echo "Scout port is busy." >&2; exit 1; }
target="$PI_SSH_USER@$PI_SSH_HOST"
opts=(-o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=8 -o ServerAliveInterval=10
      -o ServerAliveCountMax=3 -o ExitOnForwardFailure=yes -p "$PI_SSH_PORT")
if [[ -n ${PI_SSH_KEY:-} ]]; then opts+=(-i "$PI_SSH_KEY"); fi
remote="scout-world/$RUN_ID"
tar -cf - -C "$run" . | ssh "${opts[@]}" "$target" \
  "set -eu; umask 077; mkdir -p scout-world; mkdir '$remote'; tar -xf - -C '$remote'"
echo "Operator at http://127.0.0.1:$HOST_WORLD_SCOUT_PORT when ready. Pairing code in $run/pairing-code"
exec ssh -tt "${opts[@]}" \
  -L "127.0.0.1:$HOST_WORLD_SCOUT_PORT:127.0.0.1:$PI_WORLD_SCOUT_PORT" \
  -R "127.0.0.1:$PI_WORLD_PORT:127.0.0.1:$HOST_WORLD_PORT" \
  "$target" "exec bash '$remote/kit-session.sh'"
