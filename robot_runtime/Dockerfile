FROM ros:noetic-ros-base-focal@sha256:72b8bc59035dc0a5b8e07aae28c16caa84192971d72d207c72ed734fb1d5e97d
LABEL org.opencontainers.image.title="PuppyPi Gazebo mixed-source runtime"
LABEL io.puppypi.owner="embodied-scout"
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    ros-noetic-gazebo-ros-pkgs ros-noetic-gazebo-ros-control \
    ros-noetic-ros-controllers ros-noetic-joint-state-publisher \
    ros-noetic-robot-state-publisher ros-noetic-xacro ros-noetic-cv-bridge \
    ros-noetic-kdl-parser xvfb && rm -rf /var/lib/apt/lists/*
COPY vendor/puppy_description /ws/src/puppy_description
COPY vendor/provenance.json /opt/puppypi/vendor/provenance.json
WORKDIR /ws
RUN /bin/bash -c 'source /opt/ros/noetic/setup.bash && catkin_make'
COPY native /opt/puppypi/native
RUN /bin/bash -c 'source /opt/ros/noetic/setup.bash && cmake -S /opt/puppypi/native -B /opt/puppypi/lib && cmake --build /opt/puppypi/lib -j2'
COPY puppypi_sim /opt/puppypi/puppypi_sim
COPY vendor/room_assets /opt/puppypi/vendor/room_assets
COPY scenes /opt/puppypi/scenes
COPY puppypi_edge_relay.py /opt/puppypi/puppypi_edge_relay.py
COPY entrypoint.sh /opt/puppypi/entrypoint.sh
ENV PYTHONPATH=/opt/puppypi
ENV GAZEBO_PLUGIN_PATH=/opt/puppypi/lib
ENV LIBGL_ALWAYS_SOFTWARE=1
ENV GAZEBO_MODEL_DATABASE_URI=""
ENV GAZEBO_MODEL_PATH=/opt/puppypi/vendor/room_assets/models
ENV ROS_HOSTNAME=localhost
ENV ROS_MASTER_URI=http://localhost:11311
ENV DISPLAY=:99
ENTRYPOINT ["/bin/bash", "/opt/puppypi/entrypoint.sh"]
