#!/usr/bin/env bash
# Use only with a private replay, a diagnostic GPU and a new evidence directory.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")/.." && pwd)
replay=$(realpath "${1:?Supply the Noetic kit replay directory}")
worker=$(realpath "${2:?Supply the running diagnostic worker directory}")
trial=$(realpath -m "${3:?Supply a fresh output directory}")
cd "$here/../../.."
source "$here/worker/reserve.sh"
reserve_diagnostic_worker "$worker"
name=$(cat "$replay/owner")
container=$(cat "$replay/container.id")
[[ $name =~ ^scout-map-replay-[0-9a-f]{12}$ && $container =~ ^[a-f0-9]{64}$ ]]
identity=$(docker inspect -f '{{.Name}} {{.HostConfig.NetworkMode}} {{index .Config.Labels "org.puppypi.owner"}}' "$container")
[[ $identity == "/$name none $name" && -S "$replay/bridge/to-link.sock" ]]
[[ -z $(ss -H -ltn 'sport = :18768 or sport = :18083') ]]
mkdir "$trial"
export DOCKER_CONFIG=${DOCKER_CONFIG:-"$HOME/.docker"}
export CUDA_VISIBLE_DEVICES=-1
{
  printf 'source %q\n' "$PWD/deployment/scout/physical-cluster.env"
  printf 'PI_PYTHON=%q\nPI_ROS_CONTAINER=%q\n' "$PWD/.venv-dev/bin/python" "$name"
  echo PI_RELAY_PORT=18768 PI_WORLD_ROBOT_ID=mapping-replay
  echo ALLOW_MOTION=0 WONDERPI_NORMAL=0 CONTINUOUS_DRIVE=0 PREPARE_RELAY=0
} > "$trial/kit.env"
HOME="$replay/home" scripts/start_physical_cluster.sh --world-model --config "$trial/kit.env" --check > "$trial/bundle.log"
bundle=$(awk '/^Bundle / {print $2}' "$trial/bundle.log")
[[ $bundle == "$PWD"/runs/world-model/kit-* ]]
grep -qx 'MODE=camera' "$bundle/operator.env"
grep -qx 'ALLOW_MOTION=0' "$bundle/operator.env"
printf '%s\n' "$worker" > "$trial/gpu-worker"
edge="$replay/home/docker/src/scout-edge/${bundle##*/}"
session=
bridge=
cleanup() {
  local rc=$?
  trap - EXIT
  trap '' TERM HUP INT
  if [[ -n $session ]]; then
    kill -TERM "$session" 2>/dev/null || true
    wait "$session" || true
  fi
  if [[ -n $bridge ]]; then
    kill -TERM "$bridge" 2>/dev/null || true
    wait "$bridge" || true
  fi
  if ! grep -q '"alive": false' "$bundle/relay-stop.json"; then rc=1; fi
  [[ -z $(ss -H -ltn 'sport = :18768 or sport = :18083') ]] || rc=1
  echo "$rc" > "$trial/exit-code"
  exit "$rc"
}
trap cleanup EXIT
trap 'exit 130' TERM HUP INT
echo '{"source":"pi_raw"}' > "$replay/initial.tmp"
mv "$replay/initial.tmp" "$replay/request.json"
HOME="$replay/home" "$bundle/kit-session.sh" > "$trial/session.log" 2>&1 &
session=$!
for _ in {1..150}; do
  kill -0 "$session"
  if [[ -s $edge/process.json ]]; then break; fi
  sleep .1
done
grep -q '"allow_motion": false' "$edge/process.json"
(cd "$replay/bridge" && exec python3 -B "$here/network/pipe.py" 18768 30001) > "$trial/bridge.log" 2>&1 &
bridge=$!
for _ in {1..150}; do
  kill -0 "$bridge" "$session"
  if curl --silent --fail --max-time 1 http://127.0.0.1:18083/api/health > "$trial/health.json"; then break; fi
  sleep .1
done
test -s "$trial/health.json"
WORLD_REPLAY_KIT=1 WORLD_SCOUT_PORT=18083 WORLD_CASE=all timeout 200s \
  node "$here/browser.mjs" "$bundle" "$replay" "$trial/browser" |& tee "$trial/browser.log"
