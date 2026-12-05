"""Apply explicit room/camera/physical overlays to the acquired vendor model.

This deployment wrapper invokes original xacro, spawn_model, Gazebo and ROS
controllers. Selected overlays are recorded; body poses are never scripted.
"""

import difflib
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET
from xml.dom import minidom

import numpy as np

from .calibration_candidate import apply_candidate, pid_override
from .camera_model import BrownCamera, load_camera_profile
from .physical_model import BODY_LINK, apply_physical_model, stl_triangles
from .world_assets import add_acceptance_contact_filter, copy_world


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


def apply_chassis_collision(model, mesh_dir):
    """Use a solid Gazebo box with the original chassis mesh's exact local bounds."""
    chassis = model.find(f"link[@name='{BODY_LINK}']/collision")
    geometry = chassis.find("geometry")
    mesh = geometry.find("mesh")
    filename = mesh.get("filename")
    if filename != "package://puppy_description/meshes/base_link.STL" or mesh.get("scale") is not None:
        raise ValueError("Unexpected vendor chassis collision mesh")
    vertices = np.asarray(stl_triangles(mesh_dir / "base_link.STL")).reshape(-1, 3)
    lower, upper = vertices.min(axis=0), vertices.max(axis=0)
    size = upper - lower
    if not np.isfinite(size).all() or np.any(size <= 0):
        raise ValueError("Vendor chassis collision mesh has invalid bounds")
    center = (lower + upper) / 2
    origin = chassis.find("origin")
    if any(float(val) for key in ("xyz", "rpy") for val in origin.get(key, "0 0 0").split()):
        raise ValueError("Vendor chassis collision mesh has an unexpected origin")
    origin.set("xyz", " ".join(map(str, center)))
    geometry.remove(mesh)
    ET.SubElement(geometry, "box", size=" ".join(map(str, size)))
    return {"shape": "cad_bounds_box", "source": filename, "size_m": size.tolist(), "center_m": center.tolist()}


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
    # The original gazebo_ros_camera treats updateRate=0 as publishing at the
    # sensor's update rate. An independent plugin throttle can discard a
    # rendered frame that the capture-clock wrapper still reports.
    sensor = ET.fromstring('''<gazebo reference="camera_link">
      <sensor name="virtual_rgb" type="camera">
        <always_on>true</always_on><update_rate>{rate}</update_rate>
        <pose>0 {lens} 0 0 0 {yaw}</pose>
        <camera><horizontal_fov>{fov}</horizontal_fov>
          <image><width>{width}</width><height>{height}</height><format>R8G8B8</format></image>
          <clip><near>{near}</near><far>20</far></clip>
        </camera>
        <plugin name="clocked_original_ros_camera" filename="libpuppypi_clocked_camera.so">
          <robotNamespace>/puppypi</robotNamespace><cameraName>rgb</cameraName>
          <imageTopicName>image_raw</imageTopicName><cameraInfoTopicName>camera_info</cameraInfoTopicName>
          <frameName>virtual_camera_optical</frameName><updateRate>0</updateRate>
          <metadataTopic>/puppypi/rgb/capture_clock</metadataTopic>
        </plugin>
      </sensor></gazebo>'''.format(
        rate=config["camera_hz"], lens=-lens, yaw=-math.pi / 2,
        fov=config["camera_horizontal_fov_rad"], width=config["camera_width"],
        height=config["camera_height"], near=config["camera_clip_near_m"]))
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
                                                         "calibration": camera,
                                                         "lens_offset_m": lens,
                                                         "near_clip_m": config["camera_clip_near_m"]}, indent=2))
    model.append(sensor)
    mesh_dir = Path("/ws/src/puppy_description/meshes")
    physical = apply_physical_model(model, config["physical_model"], mesh_dir)
    physical["chassis_collision"] = apply_chassis_collision(model, mesh_dir)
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
    if os.environ.get("PUPPYPI_GAZEBO_ACCEPTANCE_CONTACT_FILTER") == "1":
        add_acceptance_contact_filter(output / "room.world", Path("/session"))
    else:
        (output / "contact-observer.json").unlink(missing_ok=True)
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
                "modifications": ["world", "headless GUI", "camera-bearing description", "CAD-bounded chassis collider"]
                    + (["original SDK initial joints"] if joints else [])
                    + (["experimental calibration PID override"] if candidate is not None else [])}
    (output / "vendor-launch.json").write_text(json.dumps(manifest, indent=2))
    print(json.dumps({"event": "original_vendor_launch_adapted", **manifest}), flush=True)


if __name__ == "__main__":
    prepare(json.loads(Path(sys.argv[1]).read_text()), sys.argv[2])
