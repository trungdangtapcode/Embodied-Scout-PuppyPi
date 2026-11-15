"""Apply explicit room/camera/physical overlays to the acquired vendor model.

This deployment wrapper invokes original xacro, spawn_model, Gazebo and ROS
controllers. Selected overlays are recorded; body poses are never scripted.
"""

import difflib
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET
from xml.dom import minidom

from .calibration_candidate import apply_candidate, pid_override
from .camera_model import BrownCamera, load_camera_profile
from .physical_model import apply_physical_model
from .world_assets import copy_world


def verify_vendor_sources(description, provenance):
    """Require the unchanged acquired manufacturer package before using it."""
    manifest = json.loads(Path(provenance).read_text())
    for filename, expected in manifest["files"].items():
        source = Path(description) / filename
        if not source.is_file() or hashlib.sha256(source.read_bytes()).hexdigest() != expected:
            raise RuntimeError("Required vendor source is missing or changed: " + filename)
    return manifest


def adapt_vendor_launch(source, output, sdk_joints=None, candidate=None):
    """Adapt original launch inputs while preserving the vendor's node graph."""
    root = ET.fromstring(source)
    include = root.find("include[@file='$(find gazebo_ros)/launch/empty_world.launch']")
    description = root.find("param[@name='robot_description']")
    spawn = root.find("node[@name='urdf_spawner']")
    required = {"joint_state_publisher", "urdf_spawner", "controller_spawner", "robot_state_publisher"}
    if (include is None or description is None or spawn is None
            or "command" not in description.attrib
            or not required <= {n.get("name") for n in root.findall("node")}
            or root.find("rosparam[@file='$(find puppy_description)/config/gazebo_control.yaml']") is None):
        raise RuntimeError("Required original vendor launch structure is missing")
    for name, value in (("world_name", str(output / "room.world")), ("gui", "false")):
        arg = include.find("arg[@name='{}']".format(name))
        if arg is None:
            raise RuntimeError("Required original launch argument is missing: " + name)
        arg.set("value", value)
    del description.attrib["command"]
    description.set("textfile", str(output / "robot.urdf"))
    if sdk_joints is not None:
        tokens = spawn.attrib["args"].split()
        actual = {}
        for i, token in enumerate(tokens):
            if token == "-J":
                actual[tokens[i + 1]] = i + 2
        if set(actual) != set(sdk_joints):
            raise RuntimeError("Original vendor launch joint layout differs from SDK")
        for name, index in actual.items():
            tokens[index] = str(sdk_joints[name])
        spawn.set("args", " ".join(tokens))
    if candidate is not None:
        pid_override(root, output, candidate)
    formatted = minidom.parseString(ET.tostring(root, encoding="utf-8")).toprettyxml(indent="  ")
    return "\n".join(line for line in formatted.splitlines() if line.strip()) + "\n"


def prepare(config, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    verify_vendor_sources("/ws/src/puppy_description", "/opt/puppypi/vendor/provenance.json")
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
    camera = load_camera_profile(config["camera_model"])
    if camera is not None:
        cam = sensor.find("sensor/camera")
        sensor_model = BrownCamera(camera)
        width, height = sensor_model.render_width, sensor_model.render_height
        render_K = sensor_model.render_K.reshape(-1).tolist()
        cam.find("image/width").text = str(width)
        cam.find("image/height").text = str(height)
        cam.find("horizontal_fov").text = str(2 * math.atan(width / (2 * camera["K"][0])))
        intrinsic = ET.SubElement(ET.SubElement(cam, "lens"), "intrinsics")
        for key, value in (("fx", render_K[0]), ("fy", render_K[4]),
                           ("cx", render_K[2]), ("cy", render_K[5]), ("s", 0)):
            ET.SubElement(intrinsic, key).text = str(value)
    (output / "camera-model.json").write_text(json.dumps({"profile": config["camera_model"],
                                                         "calibration": camera}, indent=2))
    model.append(sensor)
    physical = apply_physical_model(model, config["physical_model"],
                                    "/ws/src/puppy_description/meshes")
    candidate = config.get("calibration_candidate")
    if candidate is not None:
        apply_candidate(model, candidate)
        physical["experimental_calibration_candidate"] = candidate
        physical["physical_validation"] = "UNVERIFIED; never applied to live defaults"
    (output / "physical-model.json").write_text(json.dumps(physical, indent=2) + "\n")
    print(json.dumps({"event": "physical_model_applied", "profile": physical["profile"],
                      "total_mass_kg": physical.get("total_mass_kg")}), flush=True)
    ET.ElementTree(model).write(str(output / "robot.urdf"), encoding="unicode")
    # World composition is declarative SDF; Gazebo owns rendering and contact.
    copy_world(config["scene"], output / "room.world")
    joints = None
    if config["backend"] == "hiwonder_sdk_qemu_v1":
        initial = json.loads(Path("/session/vendor-sdk-initial.json").read_text())
        if (initial["sdk_sha256"] != config["vendor_sdk_sha256"]
                or initial["driver_sha256"] != config["vendor_sdk_driver_sha256"]
                or initial.get("profile_key") != config["vendor_sdk_profile"]
                or initial.get("callback") != config["vendor_sdk_callback"]
                or initial.get("board_sha256") != config["vendor_sdk_board_sha256"]
                or initial.get("servo_policy", {}).get("method") != config["vendor_sdk_servo_policy"]):
            raise RuntimeError("SDK spawn target source mismatch")
        joints = initial["initial"]["positions"]
        expected = {leg + "_joint" + str(i) for leg in ("lf", "rf", "lb", "rb") for i in (1, 2)}
        if set(joints) != expected or not all(math.isfinite(v) for v in joints.values()):
            raise RuntimeError("SDK spawn joint targets invalid")
        # Initial pose comes from the unchanged SDK, not a new custom solver.
        # Runtime body motion still comes exclusively from Gazebo dynamics.
    # The actual original launch remains the source of nodes/controllers/rates.
    source_path = Path("/ws/src/puppy_description/launch/gazebo.launch")
    source = source_path.read_text()
    adapted = adapt_vendor_launch(source, output, joints, candidate)
    (output / "simulation.launch").write_text(adapted)
    patch = "".join(difflib.unified_diff(source.splitlines(True), adapted.splitlines(True),
                                      fromfile=str(source_path), tofile="simulation.launch"))
    (output / "vendor-launch.patch").write_text(patch)
    manifest = {"source_path": str(source_path), "source_sha256": hashlib.sha256(source_path.read_bytes()).hexdigest(),
                "adapted_sha256": hashlib.sha256(adapted.encode()).hexdigest(),
                "patch_sha256": hashlib.sha256(patch.encode()).hexdigest(),
                "modifications": ["world", "headless GUI", "camera-bearing description"]
                    + (["original SDK initial joints"] if joints else [])
                    + (["experimental calibration PID override"] if candidate is not None else [])}
    (output / "vendor-launch.json").write_text(json.dumps(manifest, indent=2))
    print(json.dumps({"event": "original_vendor_launch_adapted", **manifest}), flush=True)


if __name__ == "__main__":
    prepare(json.loads(Path(sys.argv[1]).read_text()), sys.argv[2])
