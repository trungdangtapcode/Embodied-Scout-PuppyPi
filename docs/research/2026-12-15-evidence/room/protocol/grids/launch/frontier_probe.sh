set -eu
docker run --rm --pull=never --name scout-room-sqjstbg1-rosprobe --label org.puppypi.owner=scout-room-sqjstbg1 --network none --cpus=2 --memory=2g --pids-limit=100 --cap-drop ALL --entrypoint /bin/bash -v "$PWD/.upstream/room-navigation-ros1:/nav:ro" -v "$PWD/.upstream/room-explore-ros1:/explore:ro" -v "$RUN/probes:/probe:ro" -v "$RUN/maps:/maps" -w /maps puppypi-gazebo-runtime:v1 -ec '
source /opt/ros/noetic/setup.bash
g++ -std=c++14 -O2 -I/nav/navfn/include -I/nav/costmap_2d/include -I/explore/explore/include /probe/frontier_probe.cpp /nav/navfn/src/navfn.cpp /nav/costmap_2d/src/costmap_2d.cpp /explore/explore/src/frontier_search.cpp $(pkg-config --cflags --libs roscpp) -lboost_thread -lpthread -o /maps/probe
for f in /maps/*.in;do base=${f%.in};echo "$base";/maps/probe "$base" > "$base.ros" || { rc=$?; test "$rc" = 5 && grep -qx invalid_seed "$base.ros" || exit "$rc"; };head -n11 "$base.ros";done'
