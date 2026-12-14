set -eu
docker run --rm --pull=never --name scout-room-sqjstbg1-navtest --label org.puppypi.owner=scout-room-sqjstbg1 --network none --cpus=2 --memory=2g --pids-limit=100 --cap-drop ALL --entrypoint /bin/bash -v "$PWD/.upstream/room-navigation-ros1:/nav:ro" -v "$RUN/netpbm/files/usr:/deps:ro" -w /tmp puppypi-gazebo-runtime:v1 -ec '
source /opt/ros/noetic/setup.bash
export ROS_PACKAGE_PATH=/nav:$ROS_PACKAGE_PATH
export LD_LIBRARY_PATH=/deps/lib:$LD_LIBRARY_PATH
rospack find navfn
g++ -std=c++14 -O2 -DROS_PACKAGE_NAME=\"navfn\" -I/nav/navfn/include -I/deps/include /nav/navfn/test/path_calc_test.cpp /nav/navfn/src/navfn.cpp /nav/navfn/src/read_pgm_costmap.cpp $(pkg-config --cflags --libs roscpp roslib) -L/deps/lib -lnetpbm -lgtest -lpthread -o /tmp/path_calc
/tmp/path_calc'
