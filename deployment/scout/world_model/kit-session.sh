#!/usr/bin/env bash
# Runs from a unique package on the Pi, under the foreground SSH terminal.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
sha256sum --quiet -c manifest.sha256
source ./operator.env
exec 9>"$HOME/.scout-world.lock"
flock -n 9 || { echo "A mapping operator is running." >&2; exit 1; }
"$PI_PYTHON" -m teach_and_find.mobile --help >/dev/null
"$PI_PYTHON" - "$PI_WORLD_PORT" <<'PY'
import json, sys, urllib.request
with urllib.request.urlopen("http://127.0.0.1:%s/health" % sys.argv[1], timeout=8) as result:
    if not json.load(result).get("ready"):
        raise RuntimeError("ARTDECO is unavailable over the reverse forward")
PY
for port in "$PI_WORLD_SCOUT_PORT" "$PI_RELAY_PORT"; do
  [[ -z $(ss -H -ltn "sport = :$port") ]] || { echo "Port $port is already in use." >&2; exit 1; }
done
# The vendor image mounts this host directory into /home/ubuntu/share/src.
# A per-run directory keeps ownership records and log files separate.
relay="$HOME/docker/src/scout-edge/$RUN_ID"
kit="/home/ubuntu/share/src/scout-edge/$RUN_ID"
mkdir -p "$(dirname "$relay")"
mkdir "$relay"
cp edge/*.py "$relay/"
docker exec -i "$PI_ROS_CONTAINER" bash -ec "cd '$kit'; sha256sum --quiet -c -" < edge.sha256
relay_process() {
  docker exec "$PI_ROS_CONTAINER" python3 "$kit/$1.py"
}
operator=
cleanup() {
  local rc=$?
  trap - EXIT
  trap '' INT TERM HUP
  if [[ -n $operator ]]; then
    kill -TERM "$operator" 2>/dev/null || true
    wait "$operator" 2>/dev/null || true
  fi
  relay_process stop > relay-stop.json || rc=1
  exit "$rc"
}
trap cleanup EXIT
trap 'exit 130' INT TERM HUP
relay_process start > relay-start.json
./operator.sh "$PWD" operator.env "$MODE" 9>&- &
operator=$!
echo "Scout $MODE on the kit. See $PWD/scout.log for startup and camera diagnostics."
wait "$operator"
operator=
