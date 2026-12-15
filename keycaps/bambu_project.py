#!/usr/bin/env python3
"""Reuse a saved Bambu profile with fresh keycap geometry (no sliced data)."""

import argparse
import json
import math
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


def _finite(value, description):
    try:
        value = float(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"Invalid {description}") from error
    if not math.isfinite(value):
        raise ValueError(f"Invalid {description}")
    return value


def _transform(element, description):
    """Return translation for a 3MF transform, rejecting rotations and scale."""
    value = element.get("transform")
    if value is None:
        return (0.0, 0.0, 0.0)
    try:
        matrix = [_finite(part, f"{description} transform") for part in value.split()]
    except ValueError as error:
        raise ValueError(f"Invalid {description} transform") from error
    if len(matrix) != 12:
        raise ValueError(f"Invalid {description} transform")
    identity = (1, 0, 0, 0, 1, 0, 0, 0, 1)
    if any(
        not math.isclose(actual, expected, abs_tol=1e-9)
        for actual, expected in zip(matrix[:9], identity)
    ):
        raise ValueError(f"Unsupported rotation or scale in {description} transform")
    return tuple(matrix[9:12])


def _resources(model):
    resources = model.find(tag("resources"))
    if resources is None:
        raise ValueError("Geometry model has no resources")
    by_id = {}
    for resource in resources:
        resource_id = resource.get("id")
        if not resource_id:
            raise ValueError("Geometry resource is missing an id")
        if resource_id in by_id:
            raise ValueError(f"Duplicate geometry resource id {resource_id}")
        by_id[resource_id] = resource
    materials = {
        resource_id: resource
        for resource_id, resource in by_id.items()
        if resource.tag == tag("basematerials")
    }
    if not materials:
        raise ValueError("Geometry model has no base-material resource")
    return by_id, materials


def _build_scene(model, by_id, materials, filament_count):
    builds = model.findall(tag("build"))
    if len(builds) != 1:
        raise ValueError("Geometry model must have exactly one build element")
    items = builds[0].findall(tag("item"))
    if not items:
        raise ValueError("Geometry model has no build items")

    assemblies = {}
    instances = []
    points = []
    for item in items:
        object_id = item.get("objectid")
        assembly = by_id.get(object_id)
        if assembly is None:
            raise ValueError(f"Build item references missing object {object_id}")
        components = assembly.find(tag("components"))
        if components is None:
            raise ValueError(f"Build item object {object_id} is not a cap assembly")
        item_translation = _transform(item, f"build item {object_id}")
        if object_id not in assemblies:
            assemblies[object_id] = (assembly, {})
        child_parts = assemblies[object_id][1]
        component_count = 0
        for component in components.findall(tag("component")):
            child_id = component.get("objectid")
            child = by_id.get(child_id)
            if child is None:
                raise ValueError(
                    f"Assembly {object_id} references missing object {child_id}"
                )
            mesh = child.find(tag("mesh"))
            if mesh is None:
                raise ValueError(
                    f"Assembly {object_id} child {child_id} is not a mesh object"
                )
            pid = child.get("pid")
            if pid not in materials:
                raise ValueError(
                    f"Mesh object {child_id} has a missing base-material reference"
                )
            try:
                pindex = int(child.get("pindex"))
            except (TypeError, ValueError) as error:
                raise ValueError(
                    f"Mesh object {child_id} has an invalid material index"
                ) from error
            material_bases = materials[pid].findall(tag("base"))
            if pindex < 0 or pindex >= len(material_bases):
                raise ValueError(
                    f"Mesh object {child_id} has an out-of-range material index"
                )
            extruder = pindex + 1
            if extruder > filament_count:
                raise ValueError(
                    f"Mesh object {child_id} needs unavailable extruder {extruder}"
                )

            component_translation = _transform(component, f"component {child_id}")
            vertices = mesh.findall(f"{tag('vertices')}/{tag('vertex')}")
            if not vertices:
                raise ValueError(f"Mesh object {child_id} has no vertices")
            for vertex in vertices:
                coords = tuple(
                    _finite(vertex.get(axis), f"vertex {axis} coordinate")
                    for axis in ("x", "y", "z")
                )
                points.append(
                    tuple(
                        coords[axis]
                        + component_translation[axis]
                        + item_translation[axis]
                        for axis in range(3)
                    )
                )
            child_parts.setdefault(child_id, (child, extruder))
            component_count += 1
        if component_count == 0:
            raise ValueError(f"Cap assembly {object_id} has no mesh components")
        instances.append((object_id, item))
    return assemblies, instances, points


def _bed_polygon(profile):
    try:
        raw_points = profile["printable_area"]
    except (KeyError, TypeError) as error:
        raise ValueError("Template has no printable bed area") from error
    if not isinstance(raw_points, list) or len(raw_points) < 3:
        raise ValueError("Template has an invalid printable bed area")
    polygon = []
    for point in raw_points:
        if not isinstance(point, str) or point.count("x") != 1:
            raise ValueError("Template has an invalid printable bed area")
        x, y = point.split("x")
        polygon.append((_finite(x, "bed coordinate"), _finite(y, "bed coordinate")))
    if max(x for x, _ in polygon) <= min(x for x, _ in polygon) or max(
        y for _, y in polygon
    ) <= min(y for _, y in polygon):
        raise ValueError("Template has an invalid printable bed area")
    return polygon


def _inside_bed(point, polygon):
    """Boundary-inclusive point-in-polygon test for printable_area."""
    x, y = point
    inside = False
    for start, end in zip(polygon, polygon[1:] + polygon[:1]):
        x1, y1 = start
        x2, y2 = end
        cross = (x - x1) * (y2 - y1) - (y - y1) * (x2 - x1)
        if (
            abs(cross) <= 1e-8
            and min(x1, x2) - 1e-8 <= x <= max(x1, x2) + 1e-8
            and min(y1, y2) - 1e-8 <= y <= max(y1, y2) + 1e-8
        ):
            return True
        if (y1 > y) != (y2 > y):
            crossing_x = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < crossing_x:
                inside = not inside
    return inside


def _center_on_bed(items, points, polygon):
    bed_x = [point[0] for point in polygon]
    bed_y = [point[1] for point in polygon]
    model_x = [point[0] for point in points]
    model_y = [point[1] for point in points]
    width = max(model_x) - min(model_x)
    depth = max(model_y) - min(model_y)
    bed_width = max(bed_x) - min(bed_x)
    bed_depth = max(bed_y) - min(bed_y)
    if width > bed_width or depth > bed_depth:
        raise ValueError("Keycaps exceed the template printer's bed size")
    shift_x = (min(bed_x) + max(bed_x) - min(model_x) - max(model_x)) / 2
    shift_y = (min(bed_y) + max(bed_y) - min(model_y) - max(model_y)) / 2
    if any(not _inside_bed((x + shift_x, y + shift_y), polygon) for x, y, _ in points):
        raise ValueError(
            "Keycaps do not fit inside the template printer's printable area"
        )

    for _, item in items:
        translation = _transform(item, "build item")
        item.set(
            "transform",
            "1 0 0 0 1 0 0 0 1 "
            f"{translation[0] + shift_x:.15g} "
            f"{translation[1] + shift_y:.15g} {translation[2]:.15g}",
        )


def _set_model_metadata(model, name, value):
    entries = model.findall(f"{tag('metadata')}[@name='{name}']")
    if entries:
        entries[0].text = value
        for duplicate in entries[1:]:
            model.remove(duplicate)
    else:
        entry = ET.Element(tag("metadata"), name=name)
        entry.text = value
        model.insert(0, entry)


def _model_settings(assemblies, instances, template_settings, filament_count):
    config = ET.Element("config")
    for object_id, (assembly, parts) in assemblies.items():
        obj = ET.SubElement(config, "object", id=object_id)
        metadata(obj, "name", assembly.get("name") or f"Keycap {object_id}")
        metadata(obj, "extruder", 1)
        for part_id, (part_object, extruder) in parts.items():
            part = ET.SubElement(obj, "part", id=part_id, subtype="normal_part")
            metadata(part, "name", part_object.get("name") or f"Part {part_id}")
            metadata(part, "extruder", extruder)

    template_plates = template_settings.findall("plate")
    if len(template_plates) != 1:
        raise ValueError("Template must have one plate")
    plate = ET.SubElement(config, "plate")
    metadata(plate, "plater_id", 1)
    metadata(plate, "print_sequence", "by layer")
    first_layer = (2, 1, *range(3, filament_count + 1))
    metadata(plate, "first_layer_print_sequence", " ".join(map(str, first_layer)))
    for key in (
        "bed_type",
        "other_layers_print_sequence",
        "other_layers_print_sequence_nums",
    ):
        entry = template_plates[0].find(f"metadata[@key='{key}']")
        if entry is not None:
            metadata(plate, key, entry.get("value", ""))

    occurrence_count = {}
    for identify_id, (object_id, _) in enumerate(instances, start=1):
        instance_id = occurrence_count.get(object_id, 0)
        occurrence_count[object_id] = instance_id + 1
        instance = ET.SubElement(plate, "model_instance")
        metadata(instance, "object_id", object_id)
        metadata(instance, "instance_id", instance_id)
        metadata(instance, "identify_id", identify_id)
    return config


def write_project(geometry_path, template_path, output):
    with zipfile.ZipFile(template_path) as template:
        try:
            profile_bytes = template.read(PROFILE)
            template_settings = ET.fromstring(template.read(SETTINGS))
            template_model = ET.fromstring(template.read(MODEL))
        except KeyError as error:
            raise ValueError(
                f"Template is missing required Bambu metadata: {error}"
            ) from error
    try:
        profile = json.loads(profile_bytes)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("Template has invalid project settings") from error
    application = template_model.findtext(f"{tag('metadata')}[@name='Application']", "")
    if not isinstance(application, str) or not application.startswith("BambuStudio-"):
        raise ValueError("Save the template with Bambu Studio's Save Project As")
    application_version = (
        template_model.findtext(
            f"{tag('metadata')}[@name='BambuStudio:3mfVersion']", "1"
        )
        or "1"
    )
    if not isinstance(profile, dict):
        raise ValueError("Template project settings must be a JSON object")
    filament_colours = profile.get("filament_colour")
    if not isinstance(filament_colours, list) or len(filament_colours) < 2:
        raise ValueError(
            "Template must have at least two filaments: black #1 and white #2"
        )
    filament_count = len(filament_colours)
    polygon = _bed_polygon(profile)

    with zipfile.ZipFile(geometry_path) as geometry:
        try:
            model = ET.fromstring(geometry.read(MODEL))
            relationships = geometry.read("_rels/.rels")
            content_types = geometry.read("[Content_Types].xml")
        except KeyError as error:
            raise ValueError(
                f"Geometry package is missing required 3MF data: {error}"
            ) from error

    by_id, materials = _resources(model)
    assemblies, instances, points = _build_scene(
        model, by_id, materials, filament_count
    )
    _center_on_bed(instances, points, polygon)

    ET.register_namespace("", CORE)
    model.set("xmlns:BambuStudio", "http://schemas.bambulab.com/package/2021")
    _set_model_metadata(model, "Application", application)
    _set_model_metadata(model, "BambuStudio:3mfVersion", application_version)
    _set_model_metadata(model, "Title", "UHK keycaps · white first")
    config = _model_settings(assemblies, instances, template_settings, filament_count)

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
