"""Explicit offline calibration candidate overlay; never a live default."""

import math
import xml.etree.ElementTree as ET


def apply_candidate(model, parameters):
    bounds = {"foot_mu": (.1, 1.2), "joint_p": (1., 20.), "joint_damping": (.005, .15)}
    if set(parameters) != set(bounds) or any(
            type(parameters[k]) not in (int, float) or not math.isfinite(parameters[k])
            or not low <= parameters[k] <= high for k, (low, high) in bounds.items()):
        raise ValueError("Unknown or out-of-envelope calibration candidate")
    for leg in ("lf", "rf", "lb", "rb"):
        contacts = [g for g in model.findall("gazebo[@reference='{}_link3']".format(leg))
                    if g.find("mu1") is not None and g.find("mu2") is not None]
        if len(contacts) != 1:
            raise ValueError("Original foot contact configuration missing")
        for name in ("mu1", "mu2"):
            contacts[0].find(name).text = str(parameters["foot_mu"])
    for joint in model.findall("joint"):
        if joint.get("type") == "revolute":
            dynamics = joint.find("dynamics")
            if dynamics is None:
                dynamics = ET.SubElement(joint, "dynamics")
            dynamics.set("damping", str(parameters["joint_damping"]))


def pid_override(root, output, parameters):
    # These are the names in the pinned original gazebo_control.yaml. Preserve
    # controller types, joints, I/D terms, effort bounds and node graph.
    for number in range(1, 9):
        ET.SubElement(root, "param", name="/puppy/joint{}_position_controller/pid/p".format(number),
                      value=str(parameters["joint_p"]))
