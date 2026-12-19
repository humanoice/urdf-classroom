"""Check a bounded classroom subset of URDF before sending it to Three.js."""

import math
import re
from pathlib import Path

from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
MESHES = {p.name: p for p in (ROOT / "model/meshes").glob("*.STL")}
SCHEMA = etree.DTD(str(Path(__file__).with_name("urdf.dtd")))
DIMENSIONS = {"xyz": 3, "rpy": 3, "scale": 3, "size": 3, "rgba": 4}
POSITIVE = {"length", "radius", "size", "value"}
RESERVED = {
    "__proto__",
    "constructor",
    "prototype",
    "toString",
    "valueOf",
    "hasOwnProperty",
}


class Invalid(ValueError):
    def __init__(self, line, message):
        self.line = line or 1
        super().__init__(message)


def check_fields(node):
    for key, raw in node.items():
        if key == "filename":
            if raw not in {"../meshes/" + name for name in MESHES}:
                raise Invalid(node.sourceline, "Use a supplied ../meshes/*.STL file")
            continue
        if key in ("name", "link"):
            if not raw and node.tag == "material" and node.find("color") is not None:
                continue  # RoboParty uses unnamed inline colors.
            if not re.fullmatch(r"[\w.:-]+", raw) or raw in RESERVED:
                raise Invalid(node.sourceline, f"Invalid {key} on <{node.tag}>")
            continue
        if key == "type":
            continue
        count = DIMENSIONS.get(key, 1)
        parts = raw.split()
        try:
            values = [float(v) for v in parts]
        except ValueError:
            values = []
        if (
            len(values) != count
            or "_" in raw
            or not raw.isascii()
            or not all(math.isfinite(v) and abs(v) <= 1e12 for v in values)
        ):
            raise Invalid(node.sourceline, f"{key} requires {count} finite number(s)")
        if key in POSITIVE and min(values) <= 0:
            raise Invalid(node.sourceline, f"{key} must be positive")
        if key == "rgba" and not all(0 <= v <= 1 for v in values):
            raise Invalid(node.sourceline, "RGBA values must be between 0 and 1")
        if node.tag == "axis" and not any(values):
            raise Invalid(node.sourceline, "Joint axis cannot be zero")
        node.set(key, " ".join(parts))


def named(root, tag):
    names = set()
    for node in root.findall(tag):
        name = node.get("name")
        if not name or name in names:
            raise Invalid(node.sourceline, f"Expected a unique {tag} name")
        names.add(name)
    return names


def check_tree(root):
    links = named(root, "link")
    named(root, "joint")
    materials = named(root, "material")
    for material in root.iter("material"):
        if material.find("color") is None and (
            material.getparent() is root or material.get("name") not in materials
        ):
            raise Invalid(material.sourceline, "Define this material with a color")
    if not 1 <= len(links) <= 128:
        raise Invalid(root.sourceline, "Use between 1 and 128 links")
    parents = {}
    for joint in root.findall("joint"):
        parent = joint.find("parent").get("link")
        child = joint.find("child").get("link")
        if parent not in links or child not in links:
            raise Invalid(
                joint.sourceline, "Parent and child must reference declared links"
            )
        if child in parents:
            raise Invalid(joint.sourceline, f"{child} already has a parent")
        parents[child] = parent
        current = parent
        while current in parents:
            if current == child:
                raise Invalid(joint.sourceline, "Joint creates a cycle")
            current = parents[current]
        if joint.get("type") in ("revolute", "prismatic"):
            limit = joint.find("limit")
            if limit is None or not {"lower", "upper"} <= set(limit.keys()):
                raise Invalid(joint.sourceline, "Provide lower and upper joint limits")
            if float(limit.get("lower")) > float(limit.get("upper")):
                raise Invalid(limit.sourceline, "Lower limit exceeds upper limit")
    if len(links - parents.keys()) != 1:
        raise Invalid(root.sourceline, "Connect all links into one tree")


def validate(xml):
    if "<!DOCTYPE" in xml or "\x00" in xml:
        raise Invalid(1, "Document types and null bytes are disabled")
    parser = etree.XMLParser(
        encoding="UTF-8",
        resolve_entities=False,
        load_dtd=False,
        no_network=True,
        remove_comments=True,
        remove_pis=True,
    )
    try:
        root = etree.fromstring(xml.encode("utf-8"), parser)
    except etree.XMLSyntaxError as exc:
        raise Invalid(exc.lineno, exc.msg) from exc
    if root.tag != "robot":
        raise Invalid(root.sourceline, "Expected <robot> at the root")
    if not SCHEMA.validate(root):
        error = SCHEMA.error_log[0]
        raise Invalid(error.line, error.message)
    required = {
        "visual": ["geometry"],
        "collision": ["geometry"],
        "joint": ["parent", "child"],
        "inertial": ["mass", "inertia"],
    }
    if len(root.findall(".//geometry")) > 256:
        raise Invalid(1, "Use at most 256 shapes")
    for node in root.iter():
        check_fields(node)
        for tag in required.get(node.tag, []):
            if node.find(tag) is None:
                raise Invalid(node.sourceline, f"Missing <{tag}> in <{node.tag}>")
        if node.tag not in ("robot", "link") and len({e.tag for e in node}) != len(
            node
        ):
            raise Invalid(node.sourceline, f"Duplicate element in <{node.tag}>")
    check_tree(root)
    return etree.tostring(root, encoding="unicode")
