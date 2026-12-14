#!/usr/bin/env bash
# One fresh Gazebo + real Chromium trial. The caller owns the diagnostic GPU worker.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
root=$(realpath "${1:?Select the evidence root with static/index.html}")
worker=${2:?Select a live diagnostic worker run or --drive-only}
if [[ $worker != --drive-only ]]; then worker=$(realpath "$worker"); fi
scenario=${3:?Select a scenario}
trial=${4:-"$scenario-$(date -u +%Y%m%d%H%M%S)"}
mode=${5:---test}
[[ $mode == --test || $mode == --serve ]] || exit 2
cd "$here/../../.."
[[ $trial =~ ^[a-z0-9_-]+$ && -s "$root/static/index.html" ]] || exit 2
command -v setpriv >/dev/null || { echo "Missing setpriv from util-linux" >&2; exit 2; }
export PUPPYPI_SDK_RPC_TRACE=${PUPPYPI_SDK_RPC_TRACE:-0}
[[ $PUPPYPI_SDK_RPC_TRACE == 0 || $PUPPYPI_SDK_RPC_TRACE == 1 ]] || exit 2
export WORLD_TEST_SCOPE=mapping
if [[ $worker == --drive-only ]]; then
  export WORLD_TEST_SCOPE=drive-only
else
  source "$here/worker/reserve.sh"
  reserve_diagnostic_worker "$worker"
fi
hz=3
omit=5
operator=
remote=
unset WORLD_TEST_OUTAGE WORLD_TEST_RECOVER_ONLY WORLD_TEST_DISCONNECT WORLD_TEST_BROWSER_PORT WORLD_TEST_DISPLAY_GAP WORLD_TEST_TRANSFERS WORLD_TEST_WALL WORLD_TEST_VARIABLE
case "$scenario" in
  clean) hz=10; omit=0 ;;
  slow) omit=0 ;;
  omissions) ;;
  moderate|severe) operator=$scenario ;;
  low-fps) hz=1.5; operator=moderate ;;
  low-fps-severe) hz=1.5; operator=severe ;;
  display-gap) operator=moderate; export WORLD_TEST_DISPLAY_GAP=1 ;;
  idle-gap) operator=moderate; export WORLD_TEST_DISPLAY_GAP=idle ;;
  silent) operator=moderate; export WORLD_TEST_DISPLAY_GAP=silent ;;
  variable)
    [[ $mode == --test && $WORLD_TEST_SCOPE == mapping ]] || { echo "Changing reception needs a mapping trial" >&2; exit 2; }
    hz=1.5; operator=moderate; remote=remote
    export WORLD_TEST_VARIABLE=1
    ;;
  wall|wall-field)
    [[ $mode == --test && $WORLD_TEST_SCOPE == mapping ]] || { echo "Wall needs a mapping trial" >&2; exit 2; }
    if [[ $scenario == wall-field ]]; then hz=1.5; operator=moderate; remote=remote; fi
    export WORLD_TEST_WALL=1
    ;;
  measured)
    export WORLD_TEST_TRANSFERS=${FIELD_OBSERVATIONS:-runs/2026-12-10-lightnav-physical/offboard-control-diagnostics.json}
    [[ -s $WORLD_TEST_TRANSFERS ]] || { echo "Missing transfer observations: $WORLD_TEST_TRANSFERS" >&2; exit 1; }
    ;;
  worker) remote=remote ;;
  mixed) operator=moderate; remote=remote ;;
  extreme) operator=severe; remote=remote ;;
  field) hz=1.5; operator=moderate; remote=remote ;;
  edge) hz=1.5; operator=severe; remote=remote ;;
  outage) remote=remote; export WORLD_TEST_OUTAGE="$root/gazebo/$trial/worker-link" ;;
  disconnect) operator=moderate; export WORLD_TEST_DISCONNECT="$root/gazebo/$trial/operator-link" ;;
  *) echo "Unsupported mapping trial: $scenario" >&2; exit 2 ;;
esac
if [[ $WORLD_TEST_SCOPE == drive-only && -n $remote ]] ||
   [[ $WORLD_TEST_SCOPE == mapping && -n ${WORLD_TEST_DISPLAY_GAP:-} ]]; then
  echo "Scenario $scenario is incompatible with $WORLD_TEST_SCOPE" >&2
  exit 2
fi
if [[ $mode == --serve && ( $scenario == outage || $scenario == disconnect || -n ${WORLD_TEST_DISPLAY_GAP:-} || $scenario == measured ) ]]; then
  echo "Interruptions require a test observer. Use mixed or extreme for manual Drive." >&2
  exit 2
fi
for listen in 18086 18087 18769 18577; do
  [[ -z $(ss -H -ltn "sport = :$listen") ]] || { echo "Busy test port $listen" >&2; exit 1; }
done
target="$root/gazebo/$trial"
[[ ! -e $target ]] || { echo "Trial directory already exists. Choose a new name. $target" >&2; exit 2; }
pids=()
cleanup() {
  local rc=$?
  trap - EXIT
  trap '' INT TERM HUP
  if [[ -f $target/identities ]]; then
    while read -r id name; do
      if [[ $(docker inspect -f '{{.Name}}' "$id" 2>/dev/null) == "/$name" ]]; then
        docker logs "$id" > "$target/$name.log" 2>&1 || true
        pid=$(docker inspect -f '{{.State.Pid}}' "$id")
        if [[ -r /proc/$pid/cgroup ]]; then
          path=$(cut -d: -f3 "/proc/$pid/cgroup")
          cat "/sys/fs/cgroup$path/cpu.stat" > "$target/$name.cpu" || true
        fi
      fi
    done < "$target/identities"
  fi
  for pid in "${pids[@]}"; do kill -TERM "$pid" 2>/dev/null || true; done
  for pid in "${pids[@]}"; do wait "$pid" || true; done
  for listen in 18086 18087 18769 18577; do
    if [[ -n $(ss -H -ltn "sport = :$listen") ]]; then echo "Open test port $listen" >&2; rc=1; fi
  done
  for link in "$target"/*-link; do
    [[ -d $link ]] || continue
    if [[ ! -s $link/final.json ]]; then echo "Missing netem counters" >&2; rc=1; fi
  done
  if [[ -d $target ]]; then printf '%s\n' "$rc" > "$target/exit-code"; fi
  echo "Trial $trial exited $rc. Evidence in $target"
  exit "$rc"
}
trap cleanup EXIT
trap 'exit 130' HUP TERM
if [[ $mode == --serve ]]; then
  trap 'exit 0' INT
else
  trap 'exit 130' INT
fi
ready() {
  local listen=$1 pid=$2
  for _ in {1..360}; do
    kill -0 "$pid" 2>/dev/null || return 1
    if [[ -n $(ss -H -ltn "sport = :$listen") ]]; then return; fi
    sleep 0.25
  done
  echo "Startup timeout on $listen" >&2
  return 1
}
export WORLD_TEST_GPU_PORT=18576 WORLD_TEST_BROWSER_PORT=18086
if [[ -n $remote ]]; then export WORLD_TEST_GPU_PORT=18577; fi
# Each owner still runs its own scoped cleanup when this parent vanishes.
setpriv --pdeathsig TERM "$here/gazebo.sh" "$root" "$trial" "$hz" "$omit" &
pids+=("$!")
ready 18086 "$!"
session=$(awk '/^Session artifacts: / {print $3; exit}' "$target/server.log")
[[ $session == "$PWD"/runs/gazebo/* && -s $session/profile.json ]]
printf '%s\n' "$WORLD_TEST_SCOPE" > "$target/scope"
if [[ $WORLD_TEST_SCOPE == mapping ]]; then printf '%s\n' "$worker" > "$target/gpu-worker"; fi
printf '%s\n' "$scenario" > "$target/scenario"
printf '%s\n' "$PUPPYPI_SDK_RPC_TRACE" > "$target/sdk-rpc-trace"
echo "SDK RPC trace = $PUPPYPI_SDK_RPC_TRACE"
printf '%s\n' "$session" > "$target/session"
(cd "$root/static" && sha256sum index.html assets/*.js assets/*.css) > "$target/assets.sha256"
for name in "puppypi-gazebo-${session##*/}" "puppypi-vendor-sdk-${session##*/}"; do
  docker inspect --format '{{.Id}}' "$name" | awk -v name="$name" '{print $1, name}'
done > "$target/identities"
if [[ -n $remote ]]; then
  setpriv --pdeathsig TERM "$here/network/netem.sh" worker "$remote" "$target/worker-link" &
  pids+=("$!")
  ready 18577 "$!"
fi
if [[ -n $operator ]]; then
  setpriv --pdeathsig TERM "$here/network/netem.sh" operator "$operator" "$target/operator-link" &
  pids+=("$!")
  ready 18087 "$!"
  export WORLD_TEST_BROWSER_PORT=18087
fi
if [[ $mode == --serve ]]; then
  echo "interactive" > "$target/mode"
  echo "Gazebo $scenario at http://127.0.0.1:$WORLD_TEST_BROWSER_PORT"
  echo "Pairing code file $session/pairing-code.txt"
  echo "Manual session. Press Ctrl+C to stop this test host and its links."
  wait -n "${pids[@]}"
else
  setpriv --pdeathsig TERM timeout 260s node "$here/gazebo.mjs" "$session" "$target/walk" |& tee "$target/walk.log"
fi
