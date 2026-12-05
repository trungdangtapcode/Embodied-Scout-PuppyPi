"""Candidate overrides require exact fields and the actual contact blocks."""
import xml.etree.ElementTree as ET
import pytest
from robot_runtime.puppypi_sim.calibration_candidate import apply_candidate


def test_contact_block_is_selected_among_multiple_gazebo_references():
    model = ET.Element("robot")
    for leg in ("lf", "rf", "lb", "rb"):
        material = ET.SubElement(model, "gazebo", reference=leg + "_link3")
        ET.SubElement(material, "material").text = "Gazebo/Black"
        contact = ET.SubElement(model, "gazebo", reference=leg + "_link3")
        ET.SubElement(contact, "mu1").text = ".4"
        ET.SubElement(contact, "mu2").text = ".4"
    joint = ET.SubElement(model, "joint", type="revolute")
    apply_candidate(model, {"foot_mu": .6, "joint_p": 3, "joint_damping": .04})
    assert len(model.findall("gazebo/material")) == 4
    assert all(float(x.text) == .6 for x in model.findall("gazebo/mu1"))
    assert joint.find("dynamics").get("damping") == "0.04"
    with pytest.raises(ValueError, match="Unknown or out-of-envelope"):
        apply_candidate(model, {"foot_mu": .6, "joint_p": 3})
