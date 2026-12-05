"""Published-spec physical corrections are explicit, auditable and fail closed."""

import math
import struct
import xml.etree.ElementTree as ET

import pytest

from robot_runtime.puppypi_sim.physical_model import apply_physical_model, load_profile, mesh_volume_m3
from robot_runtime.puppypi_sim.scene import apply_chassis_collision

LEGS = [leg + "_link" + i for leg in ("lf", "rf", "lb", "rb") for i in ("1", "2")]
FEET = [leg + "_link3" for leg in ("lf", "rf", "lb", "rb")]


def cube_stl(path, side):
    """Binary STL of an axis-aligned cube with outward normals."""
    s = side
    v = [(0, 0, 0), (s, 0, 0), (s, s, 0), (0, s, 0), (0, 0, s), (s, 0, s), (s, s, s), (0, s, s)]
    faces = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
             (2, 3, 7), (2, 7, 6), (1, 2, 6), (1, 6, 5), (3, 0, 4), (3, 4, 7)]
    data = bytearray(80) + struct.pack("<I", len(faces))
    for a, b, c in faces:
        data += struct.pack("<12fH", 0, 0, 0, *v[a], *v[b], *v[c], 0)
    path.write_bytes(bytes(data))


def model():
    root = ET.Element("robot", name="puppy")
    for name, mass in [("base_dummy", 0.0656)] + [(n, 0.01) for n in LEGS] + [(n, 0.0391) for n in FEET]:
        link = ET.SubElement(root, "link", name=name)
        inertial = ET.SubElement(link, "inertial")
        ET.SubElement(inertial, "mass", value=str(mass))
        ET.SubElement(inertial, "inertia", ixx="1e-6", iyy="2e-6", izz="3e-6", ixy="0", ixz="0", iyz="0")
    ET.SubElement(root, "link", name="virtual_camera_optical")
    for i in range(8):
        joint = ET.SubElement(root, "joint", name="j%d" % i, type="revolute")
        ET.SubElement(joint, "limit", lower="-2", upper="2", effort="0.5", velocity="2")
    ET.SubElement(root, "joint", name="fixed", type="fixed")
    return root


def test_mesh_volume_matches_closed_geometry(tmp_path):
    cube_stl(tmp_path / "c.STL", 0.02)
    assert mesh_volume_m3(tmp_path / "c.STL") == pytest.approx(8e-6)


def test_solid_chassis_uses_vendor_mesh_bounds_without_replacing_its_visual(tmp_path):
    cube_stl(tmp_path / "base_link.STL", 0.02)
    mesh = '<geometry><mesh filename="package://puppy_description/meshes/base_link.STL"/></geometry>'
    urdf = ET.fromstring(f'<robot><link name="base_dummy"><visual>{mesh}</visual>'
                         f'<collision><origin xyz="0 0 0"/>{mesh}</collision></link></robot>')
    details = apply_chassis_collision(urdf, tmp_path)
    assert details["size_m"] == pytest.approx([0.02] * 3)
    assert details["center_m"] == pytest.approx([0.01] * 3)
    assert urdf.find(".//collision/geometry/mesh") is None
    assert urdf.find(".//visual/geometry/mesh") is not None


def test_published_specs_set_total_mass_servo_limits_and_damping(tmp_path):
    for name in LEGS:
        cube_stl(tmp_path / (name + ".STL"), 0.02)
    urdf = model()
    record = apply_physical_model(urdf, "puppypi_published_specs_v1", tmp_path)
    links = {l.get("name"): l for l in urdf.findall("link")}
    assert record["total_mass_kg"] == pytest.approx(0.720)
    assert float(links["lf_link1"].find("inertial/mass").get("value")) == pytest.approx(8e-6 * 2700)
    assert float(links["lf_link3"].find("inertial/mass").get("value")) == pytest.approx(0.002)
    # Inertia scales with the mass ratio of each corrected link.
    assert float(links["lf_link1"].find("inertial/inertia").get("ixx")) == pytest.approx(1e-6 * 8e-6 * 2700 / 0.01)
    torque = 6 * 9.80665 / 100 * 7.4 / 8.4
    speed = math.radians(60) / 0.06 * 7.4 / 8.4
    revolute = [j for j in urdf.findall("joint") if j.get("type") == "revolute"]
    assert all(float(j.find("limit").get("effort")) == pytest.approx(torque) for j in revolute)
    assert all(float(j.find("limit").get("velocity")) == pytest.approx(speed) for j in revolute)
    assert all(float(j.find("dynamics").get("damping")) == pytest.approx(torque / speed) for j in revolute)
    assert urdf.find("joint[@name='fixed']/dynamics") is None


def test_vendor_profile_is_unchanged_and_unknown_profiles_fail(tmp_path):
    urdf = model()
    before = ET.tostring(urdf)
    assert apply_physical_model(urdf, "vendor_cad_v1", tmp_path)["changes"] == []
    assert ET.tostring(urdf) == before
    with pytest.raises(ValueError, match="Unknown physical model"):
        load_profile("tuned_to_pass")


def test_missing_vendor_mesh_fails_instead_of_keeping_placeholder_mass(tmp_path):
    with pytest.raises(FileNotFoundError):
        apply_physical_model(model(), "puppypi_published_specs_v1", tmp_path)
