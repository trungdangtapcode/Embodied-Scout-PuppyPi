"""Published-specification corrections applied on top of the unchanged vendor model.

The vendor URDF inertials equal CAD mesh volume times 1000 kg/m^3 (a CAD export
default), and its joint limits are 0.5 N*m / 2 rad/s. This module replaces only
mass/inertia, joint effort/velocity limits and joint damping, using values and
sources recorded in the selected JSON profile. Vendor files are never edited;
geometry, kinematics, controller PID and contact parameters stay unchanged.
"""

import json
import math
from pathlib import Path
import struct

PROFILES = {"vendor_cad_v1", "puppypi_published_specs_v1"}
LEG_LINKS = [leg + "_link" + i for leg in ("lf", "rf", "lb", "rb") for i in ("1", "2")]
FOOT_LINKS = [leg + "_link3" for leg in ("lf", "rf", "lb", "rb")]
BODY_LINK = "base_dummy"


def load_profile(name):
    if name not in PROFILES:
        raise ValueError("Unknown physical model profile: " + str(name))
    if name == "vendor_cad_v1":
        return None
    return json.loads((Path(__file__).with_name(name + ".json")).read_text())


def stl_triangles(path):
    """Read metric vertices from a vendor STL (binary or ASCII)."""
    data = Path(path).read_bytes()
    if data[:5] == b"solid" and b"facet" in data[:400]:
        values = [float(v) for line in data.decode().splitlines() if line.strip().startswith("vertex")
                  for v in line.split()[1:4]]
        return [values[i:i + 9] for i in range(0, len(values), 9)]
    count = struct.unpack("<I", data[80:84])[0]
    return [struct.unpack_from("<9f", data, 96 + 50 * i) for i in range(count)]


def mesh_volume_m3(path):
    """Signed-tetrahedron volume of a closed STL mesh."""
    volume = 0.0
    for ax, ay, az, bx, by, bz, cx, cy, cz in stl_triangles(path):
        volume += (ax * (by * cz - bz * cy) - ay * (bx * cz - bz * cx) + az * (bx * cy - by * cx)) / 6.0
    if not math.isfinite(volume) or abs(volume) <= 0:
        raise ValueError("Mesh volume is not usable: " + str(path))
    return abs(volume)


def _set_mass(link, mass):
    inertial = link.find("inertial")
    old = float(inertial.find("mass").get("value"))
    inertial.find("mass").set("value", repr(mass))
    tensor = inertial.find("inertia")
    for key, value in list(tensor.attrib.items()):
        tensor.set(key, repr(float(value) * mass / old))
    return old


def apply_physical_model(model, name, mesh_dir):
    """Mutate the generated URDF tree; return an auditable record of every change."""
    profile = load_profile(name)
    record = {"profile": name, "changes": []}
    if profile is None:
        return record
    links = {link.get("name"): link for link in model.findall("link")}
    missing = [n for n in LEG_LINKS + FOOT_LINKS + [BODY_LINK] if n not in links or links[n].find("inertial") is None]
    if missing:
        raise ValueError("Vendor model lacks expected inertial links: " + ", ".join(missing))
    density = profile["leg_density_kg_m3"]["value"]
    for name_ in LEG_LINKS:
        mass = mesh_volume_m3(Path(mesh_dir) / (name_ + ".STL")) * density
        record["changes"].append({"link": name_, "mass_kg": [_set_mass(links[name_], mass), mass]})
    for name_ in FOOT_LINKS:
        mass = profile["foot_mass_kg"]["value"]
        record["changes"].append({"link": name_, "mass_kg": [_set_mass(links[name_], mass), mass]})
    others = sum(float(link.find("inertial/mass").get("value")) for key, link in links.items()
                 if key != BODY_LINK and link.find("inertial") is not None)
    body = profile["total_mass_kg"]["value"] - others
    if body <= 0:
        raise ValueError("Published total mass is smaller than the modelled legs")
    record["changes"].append({"link": BODY_LINK, "mass_kg": [_set_mass(links[BODY_LINK], body), body],
                              "inertia": "scaled by mass ratio from vendor CAD (uniform-density assumption)"})
    servo = profile["servo"]
    scale = profile["nominal_battery_v"] / servo["rated_v"]
    torque = servo["stall_torque_kgcm_at_rated_v"] * 9.80665 / 100 * scale
    speed = math.radians(60) / servo["seconds_per_60deg_at_rated_v"] * scale
    damping = torque / speed
    for joint in model.findall("joint"):
        if joint.get("type") != "revolute":
            continue
        limit = joint.find("limit")
        before = {"effort": float(limit.get("effort")), "velocity": float(limit.get("velocity"))}
        limit.set("effort", repr(torque))
        limit.set("velocity", repr(speed))
        dynamics = joint.find("dynamics")
        if dynamics is None:
            dynamics = joint.makeelement("dynamics", {})
            joint.append(dynamics)
        dynamics.set("damping", repr(damping))
        record["changes"].append({"joint": joint.get("name"), "limit_before": before,
                                  "effort_n_m": torque, "velocity_rad_s": speed, "damping_n_m_s_rad": damping})
    record["total_mass_kg"] = sum(float(link.find("inertial/mass").get("value"))
                                  for link in links.values() if link.find("inertial") is not None)
    return record
