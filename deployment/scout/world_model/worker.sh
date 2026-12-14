#!/usr/bin/env bash
# Foreground owner for a private GPU Compose project and its loopback tunnel.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../.." && pwd)
config=${1:-"$root/deployment/scout/physical-cluster.env"}
# shellcheck disable=SC1090
source "$config"
for port in "$GPU_WORLD_PORT" "$HOST_WORLD_PORT"; do
  [[ $port =~ ^[1-9][0-9]{0,4}$ && $port -le 65535 ]] || exit 2
done
if [[ -n $(ss -H -ltn "sport = :$HOST_WORLD_PORT") ]]; then
  echo "The local mapping port $HOST_WORLD_PORT is already in use." >&2
  exit 1
fi
id="scout-world-$(date -u +%Y%m%d%H%M%S)-$(openssl rand -hex 4)"
run="$root/runs/world-model/$id"
mkdir -p "$run/worker_pkg"
remote_root=$GPU_ARTDECO_ROOT
remote="$remote_root/scout-runs/$id"
results=${SCOUT_WORLD_RESULTS:-"$remote_root/physical-results"}
if [[ "${SCOUT_WORLD_DIAGNOSTIC:-0}" == 1 ]]; then results="$remote/results"; fi
for path in "$remote" "$results"; do
  [[ "$path" =~ ^/[A-Za-z0-9_./-]+$ && "$path" != *..* ]] || exit 2
done
target="$GPU_SSH_USER@$GPU_SSH_HOST"
ssh_opts=(-o ControlPath=none -o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=7 -o ServerAliveInterval=10 -o ServerAliveCountMax=3 -p "$GPU_SSH_PORT")
if [[ -n "${GPU_SSH_KEY:-}" ]]; then ssh_opts+=(-i "$GPU_SSH_KEY"); fi
gpu() { ssh "${ssh_opts[@]}" "$target" "$@"; }
tunnel=
# shellcheck disable=SC2329
cleanup() {
  local rc=$?
  trap - EXIT
  trap '' INT TERM HUP PIPE
  # Closing the only writer asks the remote owner to stop. If the link
  # already died, the remote owner still enforces its own pulse deadline.
  exec 7>&-
  rm -f "$run/owner.fifo"
  if [[ -n $tunnel ]]; then wait "$tunnel" || true; fi
  if gpu "cd '$remote' && for i in {1..50}; do test -f stopped && break; sleep 1; done
    grep -Fxq '$id' stopped && tar -cf - stopped session.log worker.log final-state.json exit-code" |
    tar -C "$run" -xf - stopped session.log worker.log final-state.json exit-code; then
    echo "Stopped $id. Worker log at $run/worker.log"
  else
    echo "Could not verify cleanup of $id. Inspect $remote/session.log and stopped." >&2
    rc=1
  fi
  exit "$rc"
}
echo "Starting $id at $target:$remote"
cp "$here"/{compose.yaml,worker-session.sh} "$run/"
echo "$id" > "$run/owner"
cp "$root"/teach_and_find/world_model/{geometry,preprocessing,nav_grid,gpu_worker}.py "$run/worker_pkg/"
cat > "$run/.env" <<EOF
ARTDECO_ROOT=$remote_root
ARTDECO_RESULTS=$results
ARTDECO_PORT=$GPU_WORLD_PORT
ARTDECO_IMAGE=$GPU_ARTDECO_IMAGE
ARTDECO_GPU=$GPU_WORLD_DEVICE
EOF
(cd "$run" && sha256sum worker_pkg/*.py compose.yaml worker-session.sh owner .env > manifest.sha256)
tar -C "$run" -cf - worker_pkg compose.yaml worker-session.sh owner .env manifest.sha256 | gpu "set -e; umask 077; mkdir -p '$remote_root/scout-runs'; mkdir '$remote'; mkdir -p '$results'; cd '$remote'; tar -xf -; sha256sum -c manifest.sha256"
trap cleanup EXIT
trap 'exit 130' INT TERM HUP
trap 'exit 1' PIPE
mkfifo "$run/owner.fifo"
ssh "${ssh_opts[@]}" -T -o ExitOnForwardFailure=yes -L "127.0.0.1:$HOST_WORLD_PORT:127.0.0.1:$GPU_WORLD_PORT" \
  "$target" "cd '$remote' && exec bash worker-session.sh '$id'" <"$run/owner.fifo" >"$run/remote-identity" &
tunnel=$!
exec 7>"$run/owner.fifo"
rm "$run/owner.fifo"
ready=0
deadline=$((SECONDS + 200))
while kill -0 "$tunnel" 2>/dev/null; do
  echo "$id" >&7
  if (( ! ready )); then
    if (( SECONDS > deadline )); then echo "GPU worker readiness timed out" >&2; exit 1; fi
    if read -r cid image owner < "$run/remote-identity"; then
      [[ $owner == "$id" && $cid =~ ^[a-f0-9]{64}$ && $image =~ ^sha256:[a-f0-9]{64}$ ]]
      cp "$run/remote-identity" "$run/identity"
      if ss -H -ltnp "sport = :$HOST_WORLD_PORT" | grep -q "pid=$tunnel," &&
         curl -fs --max-time 3 "http://127.0.0.1:$HOST_WORLD_PORT/health" > "$run/health.json"; then
        if [[ ${SCOUT_WORLD_DIAGNOSTIC:-0} == 1 ]]; then
          printf '%s %s %s\n' "$tunnel" "$HOST_WORLD_PORT" "$cid" > "$run/diagnostic-link"
        fi
        echo "Worker ready at http://127.0.0.1:$HOST_WORLD_PORT"
        ready=1
      fi
    fi
  fi
  sleep 2 7>&-
done
echo "Worker or SSH link exited unexpectedly" >&2
exit 1
