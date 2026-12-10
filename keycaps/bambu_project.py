#!/usr/bin/env python3
"""Reuse a saved Bambu profile with fresh keycap geometry (no sliced data)."""

import argparse
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile

from export import CORE


MODEL = "3D/3dmodel.model"
PROFILE = "Metadata/project_settings.config"
SETTINGS = "Metadata/model_settings.config"


def tag(name):
    return f"{{{CORE}}}{name}"


def metadata(element, key, value):
    ET.SubElement(element, "metadata", key=key, value=str(value))


def xml(element):
    return ET.tostring(element, encoding="utf-8", xml_declaration=True)


def write_project(geometry_path, template_path, output):
    with zipfile.ZipFile(template_path) as template:
        profile_bytes = template.read(PROFILE)
        profile = json.loads(profile_bytes)
        template_settings = ET.fromstring(template.read(SETTINGS))
        template_model = ET.fromstring(template.read(MODEL))
    application = template_model.findtext(f"{tag('metadata')}[@name='Application']", "")
    if not application.startswith("BambuStudio-"):
        raise ValueError("Save the template with Bambu Studio's Save Project As")
    filament_count = len(profile["filament_colour"])
    if filament_count < 2:
        raise ValueError("Template must have at least two filaments: black #1 and white #2")
    plate = template_settings.find("plate")
    if plate is None or len(template_settings.findall("plate")) != 1:
        raise ValueError("Template must have one plate")

    with zipfile.ZipFile(geometry_path) as geometry:
        model = ET.fromstring(geometry.read(MODEL))
        relationships = geometry.read("_rels/.rels")
        content_types = geometry.read("[Content_Types].xml")

    ET.register_namespace("", CORE)
    model.set("xmlns:BambuStudio", "http://schemas.bambulab.com/package/2021")
    for name, value in (("Application", application), ("BambuStudio:3mfVersion", "1")):
        model.insert(0, ET.Element(tag("metadata"), name=name))
        model[0].text = value
    model.find(f"{tag('metadata')}[@name='Title']").text = "UHK keycaps · white first"

    # Move the complete multipart object together, leaving its parts aligned.
    bed = [tuple(map(float, point.split("x"))) for point in profile["printable_area"]]
    vertices = [(float(v.get("x")), float(v.get("y"))) for v in model.iter(tag("vertex"))]
    shifts = []
    for bed_axis, model_axis in zip(zip(*bed), zip(*vertices)):
        if max(model_axis) - min(model_axis) > max(bed_axis) - min(bed_axis):
            raise ValueError("Keycaps exceed the template printer's bed size")
        shifts.append((min(bed_axis) + max(bed_axis) - min(model_axis) - max(model_axis)) / 2)
    model.find(f"{tag('build')}/{tag('item')}").set(
        "transform", f"1 0 0 0 1 0 0 0 1 {shifts[0]:.6f} {shifts[1]:.6f} 0"
    )

    config = ET.Element("config")
    obj = ET.SubElement(config, "object", id="3")
    metadata(obj, "name", "UHK keycaps")
    metadata(obj, "extruder", 1)
    for part_id, name in ((1, "Black body"), (2, "White legends")):
        part = ET.SubElement(obj, "part", id=str(part_id), subtype="normal_part")
        metadata(part, "name", name)
        metadata(part, "extruder", part_id)

    output_plate = ET.SubElement(config, "plate")
    metadata(output_plate, "plater_id", 1)
    metadata(output_plate, "print_sequence", "by layer")
    first_layer = (2, 1, *range(3, filament_count + 1))
    metadata(output_plate, "first_layer_print_sequence", " ".join(map(str, first_layer)))
    for key in ("bed_type", "other_layers_print_sequence", "other_layers_print_sequence_nums"):
        entry = plate.find(f"metadata[@key='{key}']")
        if entry is not None:
            output_plate.append(entry)
    instance = ET.SubElement(output_plate, "model_instance")
    metadata(instance, "object_id", 3)
    metadata(instance, "instance_id", 0)
    metadata(instance, "identify_id", 1)

    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", relationships)
        archive.writestr(MODEL, xml(model))
        archive.writestr(PROFILE, profile_bytes)
        archive.writestr(SETTINGS, xml(config))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("geometry", "template", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        write_project(args.geometry, args.template, args.output)
    except (OSError, ValueError, KeyError, ET.ParseError, zipfile.BadZipFile) as error:
        parser.exit(1, f"Bambu project: {error}\n")


if __name__ == "__main__":
    main()
