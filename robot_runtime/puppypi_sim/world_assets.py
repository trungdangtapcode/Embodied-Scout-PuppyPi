"""Resolve authored worlds and require the actual pinned third-party assets."""

import hashlib
import json
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
SCENES = {"diagnostic_room_v1", "furnished_room_v1"}


def verify_assets(root):
    """Fail before Gazebo can silently omit an unavailable visual resource."""
    manifest = json.loads((root / "provenance.json").read_text())
    for item in manifest["files"]:
        path = root / item["path"]
        if not path.is_file():
            raise RuntimeError("Required room asset is missing: " + item["path"])
        if hashlib.sha256(path.read_bytes()).hexdigest() != item["sha256"]:
            raise RuntimeError("Required room asset hash mismatch: " + item["path"])


def copy_world(name, destination, root=ROOT):
    if name not in SCENES:
        raise ValueError("Unknown Gazebo scene: " + str(name))
    if name == "furnished_room_v1":
        verify_assets(root / "vendor/room_assets")
        if not (root / "scenes/materials/scripts/floor.material").is_file():
            raise RuntimeError("Required room floor material is missing")
    shutil.copyfile(root / "scenes" / (name + ".world"), destination)


def add_acceptance_contact_filter(destination, session):
    """Attach the explicit native measurement plugin to the copied test world."""
    declaration = json.loads((session / "contact-filter.json").read_text())
    models = declaration["models"]
    plugin = session / "gazebo-contact-filter.so"
    plugin_sha256 = hashlib.sha256(plugin.read_bytes()).hexdigest()
    if plugin_sha256 != declaration["plugin_sha256"]:
        raise RuntimeError("The native contact observer does not match its build receipt")
    authored = destination.read_bytes()
    tree = ET.fromstring(authored)
    world = tree.find("world")
    names = {model.get("name") for model in world.findall("model") if model.findtext("static") == "true"}
    for include in world.findall("include"):
        uri = include.findtext("uri", "")
        if uri.startswith("model://"):
            names.add(include.findtext("name") or uri[len("model://"):])
    if not models or not set(models) <= names:
        raise ValueError("The native contact observer requires declared static models in this world")
    observer = ET.SubElement(world, "plugin", name="scout_acceptance_contacts", filename=str(plugin))
    for name in models:
        ET.SubElement(observer, "model").text = name
    adapted = ET.tostring(tree, encoding="utf-8")
    destination.write_bytes(adapted)
    receipt = {"authored_world_sha256": hashlib.sha256(authored).hexdigest(),
               "adapted_world_sha256": hashlib.sha256(adapted).hexdigest(),
               "models": models, "plugin_sha256": plugin_sha256,
               "topic": "~/scout_acceptance_contacts/contacts"}
    (destination.parent / "contact-observer.json").write_text(json.dumps(receipt, indent=2) + "\n")
