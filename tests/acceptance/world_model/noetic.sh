#!/usr/bin/env bash
# Inside an isolated Noetic container. Use original kit message definitions.
set -eo pipefail
source /opt/ros/noetic/setup.bash
workspace=/tmp/catkin
if [[ ${REPLAY_KIT:-} == 1 ]]; then workspace=/home/ubuntu/puppypi; fi
mkdir -p "$workspace/src/puppy_control"
cd "$workspace"
cp -r /kit/{msg,srv,CMakeLists.txt,package.xml} src/puppy_control/
catkin_make -j2 >/tmp/catkin.log || { tail -80 /tmp/catkin.log; exit 1; }
source devel/setup.bash
roscore >/tmp/roscore.log 2>&1 &
for _ in {1..50}; do rosnode list >/dev/null 2>&1 && break; sleep 0.2; done
if [[ ${REPLAY_KIT:-} == 1 ]]; then
  cd /run-case/bridge
  python3 -u /scenario/replay_camera.py /replay/image_raw:=/usb_cam/image_raw \
    /replay/camera_info:=/usb_cam/camera_info >/run-case/replay.jsonl &
  publisher=$!
  python3 -B /scenario/network/pipe.py --inside 30001 18768 &
  wait -n "$publisher" "$!"
  exit 1
fi
python3 -u /scenario/replay_camera.py >/run-case/replay.jsonl &
publisher=$!
python3 -u /relay/puppypi_ros1_relay.py --host 0.0.0.0 --port 18765 --robot-id mapping-replay --image-topic /replay/image_raw &
relay=$!
wait -n "$publisher" "$relay"
