#!/usr/bin/env bash
# Foreground replay host. Only the case directory and app data are writable.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../.." && pwd)
cd "$root"
run=${1:?Select an empty run directory}
mkdir -p "$run"
run=$(realpath "$run")
[[ ! -e "$run/container.id" ]] || { echo "Use a new run directory"; exit 2; }
kit="${PUPPYPI_NOETIC_PACKAGE:-$root/.upstream/puppypi-device-20261112/noetic/files/home/ubuntu/puppypi/src/puppy_control}"
datasets="${WORLD_REPLAY_DATA:-$root/runs/2026-12-11-artdeco-trial}"
raw="${WORLD_REPLAY_RAW:-$root/runs/2026-12-11-lightnav-tracking-probe/pi_frame.jpg}"
profile="$root/robot_runtime/puppypi_sim/camera_profiles/head_camera.yaml"
for source in "$kit/msg/Pose.msg" "$kit/msg/Velocity.msg" "$datasets"/{puppypi_sample,gazebo_scan}/intr.yaml "$raw" "$profile"; do
  test -f "$source" || { echo "Missing recorded source or ROS package $source"; exit 1; }
done
sha256sum "$raw" "$profile" "$datasets"/{puppypi_sample,gazebo_scan}/{intr.yaml,images/*.jpg} > "$run/sources.sha256"
name="scout-map-replay-$(openssl rand -hex 6)"
echo "$name" > "$run/owner"
echo '{"source":"pi_raw"}' > "$run/request.json"
case ${2:-direct} in
  direct) network=(-p "127.0.0.1:${WORLD_REPLAY_PORT:-18768}:18765") ;;
  kit)
    mkdir -p "$run/home/docker/src" "$run/catkin" "$run/bridge"
    # A rootless Docker engine maps the host runner to its namespace UID 0.
    uid=$(docker run --rm --network none --label "org.puppypi.owner=$name" --memory 64m --cpus 0.5 --pids-limit 8 \
      -v "$run:/case:ro" --entrypoint stat \
      puppypi-gazebo-runtime:v1 -c '%u:%g' /case)
    network=(--network none --user "$uid" -e HOME=/tmp -e ROS_IP=127.0.0.1
      -e REPLAY_KIT=1 -v "$run/home/docker/src:/home/ubuntu/share/src"
      -v "$run/catkin:/home/ubuntu/puppypi")
    ;;
  *) exit 2 ;;
esac
cleanup() {
  trap - EXIT
  trap '' INT TERM HUP
  if [[ -s "$run/container.id" ]]; then
    container=$(cat "$run/container.id")
    owner=$(docker inspect -f '{{index .Config.Labels "org.puppypi.owner"}}' "$container" 2>/dev/null || true)
    if [[ "$owner" == "$name" ]]; then
      docker logs "$container" > "$run/noetic.log" 2>&1 || true
      docker rm -f "$container" >/dev/null
    fi
    [[ -z $(docker ps -aq --filter "label=org.puppypi.owner=$name") ]]
  fi
}
trap cleanup EXIT
trap 'exit 130' INT TERM HUP
docker run -d --init --cpus 2 --memory 3g --pids-limit 256 --name "$name" --label "org.puppypi.owner=$name" \
  --cidfile "$run/container.id" "${network[@]}" \
  -v "$kit:/kit:ro" -v "$here:/scenario:ro" -v "$root/scripts:/relay:ro" -v "$run:/run-case" \
  -v "$datasets/puppypi_sample:/samples/puppypi_sample:ro" -v "$datasets/gazebo_scan:/samples/gazebo_scan:ro" \
  -v "$profile:/samples/head_camera.yaml:ro" -v "$raw:/samples/pi_frame.jpg:ro" \
  --entrypoint bash puppypi-gazebo-runtime:v1 /scenario/noetic.sh
docker logs -f "$(cat "$run/container.id")" &
logs=$!
wait "$logs"
status=$(docker inspect -f '{{.State.ExitCode}}' "$(cat "$run/container.id")")
cleanup
exit "$status"
