#!/usr/bin/env bash
# A private namespace, with no interface to other containers or the host.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
case "${1:?Select operator or worker}" in
  operator) listen=18087; destination=18086 ;;
  worker) listen=18577; destination=18576 ;;
  *) exit 2 ;;
esac
case "${2:?Select moderate, severe or remote}" in
  moderate) delay=150; jitter=40; loss=1 ;;
  severe) delay=400; jitter=100; loss=2 ;;
  remote) delay=90; jitter=30; loss=1 ;;
  *) exit 2 ;;
esac
test -n "${3:?Select a fresh link evidence directory}"
mkdir "$3"
run=$(realpath "$3")
owner="scout-netem-$(openssl rand -hex 6)"
echo "$owner" > "$run/owner"
printf 'source_port=%s\ndestination_port=%s\ndelay_ms=%s\njitter_ms=%s\nloss_percent=%s\n' \
  "$listen" "$destination" "$delay" "$jitter" "$loss" > "$run/parameters"
mkdir -p "$run"/{tools,bridge}
# Use iproute2 from this machine without installing or modifying any packages.
for executable in tc ip; do
  bin=$(command -v "$executable")
  cp -L "$bin" "$run/tools/"
  ldd "$bin" | awk '/=> \// {print $3} /^[[:space:]]*\// {print $1}' | xargs -n1 cp -L -t "$run/tools/"
done
(cd "$run/tools" && sha256sum ./*) > "$run/tools.sha256"
host_pid=""
cleanup() {
  trap - EXIT INT TERM HUP
  if [[ -n "$host_pid" ]]; then kill "$host_pid" 2>/dev/null || true; wait "$host_pid" || true; fi
  if [[ -s "$run/container.id" ]]; then
    cid=$(cat "$run/container.id")
    if [[ $(docker inspect -f '{{index .Config.Labels "org.puppypi.owner"}}' "$cid" 2>/dev/null || true) == "$owner" ]]; then
      if [[ $(docker inspect -f '{{.State.Paused}}' "$cid") == true ]]; then docker unpause "$cid" >/dev/null; fi
      docker exec "$cid" /n/ld-linux-x86-64.so.2 --library-path /n /n/tc -s -j qdisc show dev lo > "$run/final.json" || true
      docker logs "$cid" > "$run/inside.log" 2>&1 || true
      docker rm -f "$cid" >/dev/null
    fi
    [[ -z $(docker ps -aq --filter "label=org.puppypi.owner=$owner") ]]
  fi
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM
docker run -d --init --name "$owner" --network none --cap-drop ALL --cap-add NET_ADMIN \
  --label "org.puppypi.owner=$owner" --cpus 0.5 --memory 192m --pids-limit 32 --read-only \
  --cidfile "$run/container.id" -v "$run/tools:/n:ro" -v "$here/pipe.py:/pipe.py:ro" \
  -v "$run/bridge:/bridge" -w /bridge --entrypoint bash puppypi-gazebo-runtime:v1 -ec '
    /n/ld-linux-x86-64.so.2 --library-path /n /n/ip link set dev lo mtu 1500
    /n/ld-linux-x86-64.so.2 --library-path /n /n/tc qdisc add dev lo root netem limit 400 delay "$1" "$2" loss random "$3"
    exec python3 -B /pipe.py --inside 30001 30001' netem "${delay}ms" "${jitter}ms" "${loss}%" >/dev/null
cid=$(cat "$run/container.id")
for _ in {1..50}; do
  [[ -S "$run/bridge/to-link.sock" ]] && break
  sleep 0.1
done
test -S "$run/bridge/to-link.sock" || { docker logs "$cid"; exit 1; }
docker exec "$cid" /n/ld-linux-x86-64.so.2 --library-path /n /n/tc -s -j qdisc show dev lo > "$run/initial.json"
cd "$run/bridge"
python3 -B "$here/pipe.py" "$listen" "$destination" &
host_pid=$!
wait "$host_pid"
