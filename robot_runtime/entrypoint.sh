#!/bin/bash
set -e
source /opt/ros/noetic/setup.bash
source /ws/devel/setup.bash
mode="${1:-combined}"
case "$mode" in
    bridge) exec python3 -m puppypi_sim.ros_node /session/profile.json ;;
    combined|world) ;;
    *) printf 'Unknown simulator entrypoint mode: %s\n' "$mode" >&2; exit 2 ;;
esac
python3 -m puppypi_sim.scene /session/profile.json /tmp/puppypi-scene
Xvfb :99 -screen 0 1280x800x24 -ac -nolisten tcp &
xvfb_pid=$!
roslaunch /tmp/puppypi-scene/simulation.launch &
launch_pid=$!
bridge_pid=""
cleanup() {
    if [ -n "$bridge_pid" ]; then kill -INT "$bridge_pid" 2>/dev/null || true; fi
    kill -INT "$launch_pid" 2>/dev/null || true
    kill "$xvfb_pid" 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 143' TERM
trap 'exit 130' INT
if [[ "$mode" == world ]]; then
    wait "$launch_pid"
    exit
fi
python3 -m puppypi_sim.ros_node /session/profile.json &
bridge_pid=$!
wait "$bridge_pid"
