#!/usr/bin/env bash
# Runs on the GPU host. This process owns the project even if SSH disappears.
set -euo pipefail
umask 077
id=${1:?Missing project identity}
[[ $id =~ ^scout-world-[0-9]{14}-[a-f0-9]{8}$ && ${PWD##*/} == "$id" ]]
[[ $(<owner) == "$id" ]]
pulse() {
  local value
  IFS= read -rt 30 value && [[ $value == "$id" ]]
}
compose() { docker compose -p "$id" -f compose.yaml "$@"; }
resources() {
  docker ps -aq --filter "label=com.docker.compose.project=$id" &&
  docker network ls -q --filter "label=com.docker.compose.project=$id"
}
cid=
monitor=
cleanup() {
  local rc=$? remaining
  trap - EXIT
  trap '' INT TERM HUP PIPE
  # A dead SSH peer cannot receive even diagnostic output during teardown.
  exec >>session.log 2>&1
  if [[ -n $cid ]]; then
    docker inspect --format '{{json .State}}' "$cid" > final-state.json || rc=1
    docker logs "$cid" >worker.log 2>&1 || rc=1
  fi
  compose down --timeout 10 || rc=1
  if [[ -n $monitor ]]; then
    if [[ $rc != 0 ]]; then kill "$monitor" 2>/dev/null || true; fi
    wait "$monitor" || rc=1
  fi
  remaining=$(resources) || exit 1
  [[ -z $remaining ]] || exit 1
  printf '%s\n' "$id" > stopped
  exit "$rc"
}
pulse || exit 2
before=$(resources)
[[ -z $before && ! -e stopped ]] || exit 2
trap cleanup EXIT
trap 'exit 130' INT TERM HUP PIPE
compose up -d >session.log 2>&1
cid=$(compose ps -aq artdeco)
[[ $cid =~ ^[a-f0-9]{64}$ ]]
identity=$(docker inspect --format '{{.Id}} {{.Image}} {{index .Config.Labels "org.puppypi.owner"}}' "$cid")
[[ $identity == "$cid sha256:"*" $id" ]]
docker wait "$cid" >exit-code 2>>session.log &
monitor=$!
printf '%s\n' "$identity"
while pulse; do
  kill -0 "$monitor" 2>/dev/null || exit 1
done
