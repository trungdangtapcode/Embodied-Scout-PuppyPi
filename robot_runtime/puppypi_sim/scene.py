"""Attach an authored virtual RGB sensor/room to the unchanged vendor dynamics.

This deployment wrapper invokes original xacro, spawn_model, Gazebo and ROS
controllers. It never changes inertias, joint limits, contact or body poses.
"""

import json
import math
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET


def prepare(config, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    urdf = subprocess.check_output([
        "xacro", "/ws/src/puppy_description/urdf/puppy.urdf.xacro",
    ], text=True)
    model = ET.fromstring(urdf)
    ET.SubElement(model, "link", name="virtual_camera_optical")
    joint = ET.SubElement(model, "joint", name="virtual_camera_optical_joint", type="fixed")
    ET.SubElement(joint, "parent", link="camera_link")
    ET.SubElement(joint, "child", link="virtual_camera_optical")
    lens = config["camera_lens_offset_m"]
    ET.SubElement(joint, "origin", xyz="0 {} 0".format(-lens), rpy="{} 0 {}".format(-math.pi / 2, math.pi))
    sensor = ET.fromstring('''<gazebo reference="camera_link">
      <sensor name="virtual_rgb" type="camera">
        <always_on>true</always_on><update_rate>{rate}</update_rate>
        <pose>0 {lens} 0 0 0 {yaw}</pose>
        <camera><horizontal_fov>{fov}</horizontal_fov>
          <image><width>{width}</width><height>{height}</height><format>R8G8B8</format></image>
          <clip><near>0.015</near><far>20</far></clip>
        </camera>
        <plugin name="clocked_original_ros_camera" filename="libpuppypi_clocked_camera.so">
          <robotNamespace>/puppypi</robotNamespace><cameraName>rgb</cameraName>
          <imageTopicName>image_raw</imageTopicName><cameraInfoTopicName>camera_info</cameraInfoTopicName>
          <frameName>virtual_camera_optical</frameName><updateRate>{rate}</updateRate>
          <metadataTopic>/puppypi/rgb/capture_clock</metadataTopic>
        </plugin>
      </sensor></gazebo>'''.format(
        rate=config["camera_hz"], lens=-lens, yaw=-math.pi / 2,
        fov=config["camera_horizontal_fov_rad"], width=config["camera_width"], height=config["camera_height"]))
    model.append(sensor)
    ET.ElementTree(model).write(str(output / "robot.urdf"), encoding="unicode")
    # Authored scene geometry only. Identities never enter the control/perception path.
    world = '''<sdf version="1.6"><world name="authored_room">
      <include><uri>model://sun</uri></include>
      <include><uri>model://ground_plane</uri></include>
      <physics name="default" type="ode"><max_step_size>0.001</max_step_size>
        <real_time_update_rate>1000</real_time_update_rate></physics>
      {objects}</world></sdf>'''
    objects = []
    for name, xyz, size, color in (
        ("blue_cube", "0.95 0.25 0.10", "0.2 0.2 0.2", "0.05 0.25 0.9 1"),
        ("orange_cube", "1.15 -0.35 0.15", "0.24 0.24 0.3", "0.9 0.3 0.05 1"),
        ("back_wall", "2 0 0.5", "0.08 4 1", "0.65 0.7 0.72 1"),
        ("left_wall", "0 2 0.5", "4 0.08 1", "0.5 0.65 0.6 1"),
    ):
        objects.append('''<model name="{}"><static>true</static><pose>{} 0 0 0</pose>
          <link name="body"><collision name="contact"><geometry><box><size>{}</size></box></geometry></collision>
          <visual name="surface"><geometry><box><size>{}</size></box></geometry>
          <material><ambient>{}</ambient><diffuse>{}</diffuse></material></visual></link></model>'''.format(name, xyz, size, size, color, color))
    (output / "room.world").write_text(world.format(objects="\n".join(objects)))
    # Original vendor spawn preset and controller set; deployment-only world,
    # GUI and description arguments differ from the preserved vendor launch.
    (output / "simulation.launch").write_text('''<launch>
      <include file="$(find gazebo_ros)/launch/empty_world.launch">
        <arg name="world_name" value="{root}/room.world"/>
        <arg name="gui" value="false"/><arg name="paused" value="true"/>
        <arg name="use_sim_time" value="true"/>
      </include>
      <param name="robot_description" textfile="{root}/robot.urdf"/>
      <node name="urdf_spawner" pkg="gazebo_ros" type="spawn_model" output="screen"
        args="-urdf -model puppy -param robot_description -z 0.1 -J lf_joint1 0.8 -J rf_joint1 0.8 -J rb_joint1 0.8 -J lb_joint1 0.8 -J lf_joint2 0 -J rf_joint2 0 -J rb_joint2 0 -J lb_joint2 0"/>
      <rosparam file="$(find puppy_description)/config/gazebo_control.yaml" command="load"/>
      <node name="controller_spawner" pkg="controller_manager" type="spawner" ns="/puppy" output="screen"
        args="joint_state_controller joint1_position_controller joint2_position_controller joint3_position_controller joint4_position_controller joint5_position_controller joint6_position_controller joint7_position_controller joint8_position_controller"/>
      <node name="robot_state_publisher" pkg="robot_state_publisher" type="robot_state_publisher">
        <remap from="/joint_states" to="/puppy/joint_states"/>
      </node>
    </launch>'''.format(root=output))


if __name__ == "__main__":
    prepare(json.loads(Path(sys.argv[1]).read_text()), sys.argv[2])
