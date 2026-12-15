#!/usr/bin/env python3
"""Export aligned black/clear STLs and a standard multipart 3MF using OpenSCAD."""

import argparse
from collections.abc import Mapping
import json
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile


HERE = Path(__file__).resolve().parent
CORE = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
BOUNDS_TOLERANCE_MM = 1e-4


def read_stl(path):
    """Read OpenSCAD binary STL, retaining triangle winding and deduplicating vertices."""
    data = path.read_bytes()
    if len(data) < 84:
        raise ValueError(f"Not a binary STL: {path}")
    count = struct.unpack_from("<I", data, 80)[0]
    if len(data) != 84 + 50 * count:
        raise ValueError(f"Invalid binary STL size: {path}")
    vertices, triangles, lookup = [], [], {}
    for i in range(count):
        triangle = []
        for j in range(3):
            point = struct.unpack_from("<fff", data, 84 + 50 * i + 12 + 12 * j)
            if point not in lookup:
                lookup[point] = len(vertices)
                vertices.append(point)
            triangle.append(lookup[point])
        triangles.append(triangle)
    return vertices, triangles


def _tag(name):
    return "{" + CORE + "}" + name


def _model(title):
    model = ET.Element(
        _tag("model"),
        {"unit": "millimeter", "{http://www.w3.org/XML/1998/namespace}lang": "en-US"},
    )
    ET.SubElement(model, _tag("metadata"), {"name": "Title"}).text = title
    return model


def _materials(resources, object_id):
    materials = ET.SubElement(resources, _tag("basematerials"), {"id": str(object_id)})
    ET.SubElement(
        materials,
        _tag("base"),
        {"name": "Black body", "displaycolor": "#151719FF"},
    )
    ET.SubElement(
        materials,
        _tag("base"),
        {"name": "White or translucent legends", "displaycolor": "#D5F1F3FF"},
    )


def _mesh_object(resources, object_id, vertices, triangles, name, material_id, pindex):
    obj = ET.SubElement(
        resources,
        _tag("object"),
        {
            "id": str(object_id),
            "type": "model",
            "name": name,
            "pid": str(material_id),
            "pindex": str(pindex),
        },
    )
    mesh = ET.SubElement(obj, _tag("mesh"))
    v_element = ET.SubElement(mesh, _tag("vertices"))
    for point in vertices:
        ET.SubElement(
            v_element,
            _tag("vertex"),
            dict(zip(("x", "y", "z"), (f"{v:.6f}" for v in point))),
        )
    t_element = ET.SubElement(mesh, _tag("triangles"))
    for tri in triangles:
        ET.SubElement(
            t_element, _tag("triangle"), dict(zip(("v1", "v2", "v3"), map(str, tri)))
        )
    return obj


def _mesh_object_from_stl(resources, object_id, path, name, material_id, pindex):
    vertices, triangles = read_stl(path)
    return _mesh_object(
        resources, object_id, vertices, triangles, name, material_id, pindex
    )


def _write_archive(model, output):
    """Write a complete 3MF beside output, then atomically replace output."""
    ET.register_namespace("", CORE)
    output = Path(output)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            prefix=f".{output.name}.", suffix=".tmp", dir=output.parent, delete=False
        ) as staged:
            temporary = Path(staged.name)
        with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(
                "[Content_Types].xml",
                """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>""",
            )
            archive.writestr(
                "_rels/.rels",
                """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>""",
            )
            archive.writestr(
                "3D/3dmodel.model",
                ET.tostring(model, encoding="utf-8", xml_declaration=True),
            )
        temporary.replace(output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _load_manifest(manifest):
    if isinstance(manifest, Mapping):
        return manifest
    path = Path(manifest)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError(f"cannot read manifest {path}: {error}") from error
    if not isinstance(data, Mapping):
        raise ValueError(f"manifest {path} must contain a JSON object")
    return data


def _key_records(manifest):
    keys = manifest.get("keys")
    if not isinstance(keys, list) or not keys:
        raise ValueError("manifest must contain a non-empty 'keys' list")
    records, seen_ids = [], set()
    for position, key in enumerate(keys):
        if not isinstance(key, Mapping):
            raise ValueError(f"manifest key {position} must be an object")
        key_id = key.get("id")
        if not isinstance(key_id, str) or not key_id.strip():
            raise ValueError(f"manifest key {position} has no physical id")
        if key_id in seen_ids:
            raise ValueError(f"duplicate physical id in manifest: {key_id}")
        seen_ids.add(key_id)
        bounds = key.get("plate_bounds_mm")
        if (
            not isinstance(bounds, (list, tuple))
            or len(bounds) != 4
            or any(
                isinstance(value, bool) or not isinstance(value, (int, float))
                for value in bounds
            )
        ):
            raise ValueError(f"{key_id}: plate_bounds_mm must be four finite numbers")
        try:
            converted_bounds = tuple(float(value) for value in bounds)
        except (OverflowError, TypeError, ValueError) as error:
            raise ValueError(
                f"{key_id}: plate_bounds_mm must be four finite numbers"
            ) from error
        if not all(math.isfinite(value) for value in converted_bounds):
            raise ValueError(f"{key_id}: plate_bounds_mm must be four finite numbers")
        xmin, ymin, xmax, ymax = converted_bounds
        if xmin >= xmax or ymin >= ymax:
            raise ValueError(f"{key_id}: invalid or empty plate_bounds_mm {bounds!r}")
        records.append(
            {"id": key_id, "bounds": (xmin, ymin, xmax, ymax), "report": key}
        )

    for index, first in enumerate(records):
        ax0, ay0, ax1, ay1 = first["bounds"]
        for second in records[index + 1 :]:
            bx0, by0, bx1, by1 = second["bounds"]
            overlap_x = min(ax1, bx1) - max(ax0, bx0)
            overlap_y = min(ay1, by1) - max(ay0, by0)
            if overlap_x > 0 and overlap_y > 0:
                raise ValueError(
                    f"overlapping plate bounds for {first['id']} and {second['id']}"
                )
    return records


def _base_label(report):
    legends = report.get("legends")
    candidate = None
    if isinstance(legends, Mapping):
        base = legends.get("base")
        if isinstance(base, Mapping):
            candidate = base.get("text")
        elif isinstance(base, str):
            candidate = base
    if candidate is None:
        candidate = report.get("base")
    if isinstance(candidate, Mapping):
        candidate = candidate.get("text")
    if candidate is None:
        candidate = report.get("text")
    label = " ".join(str(candidate or "").split())
    return label or "(blank)"


def _assign_triangles(vertices, triangles, records, part):
    assigned = [[] for _ in records]
    for triangle_index, triangle in enumerate(triangles):
        points = [vertices[index] for index in triangle]
        tri_xmin = min(point[0] for point in points)
        tri_ymin = min(point[1] for point in points)
        tri_xmax = max(point[0] for point in points)
        tri_ymax = max(point[1] for point in points)
        contained = []
        intersects = []
        for key_index, record in enumerate(records):
            xmin, ymin, xmax, ymax = record["bounds"]
            if (
                tri_xmax >= xmin - BOUNDS_TOLERANCE_MM
                and tri_xmin <= xmax + BOUNDS_TOLERANCE_MM
                and tri_ymax >= ymin - BOUNDS_TOLERANCE_MM
                and tri_ymin <= ymax + BOUNDS_TOLERANCE_MM
            ):
                intersects.append(key_index)
                if (
                    tri_xmin >= xmin - BOUNDS_TOLERANCE_MM
                    and tri_xmax <= xmax + BOUNDS_TOLERANCE_MM
                    and tri_ymin >= ymin - BOUNDS_TOLERANCE_MM
                    and tri_ymax <= ymax + BOUNDS_TOLERANCE_MM
                ):
                    contained.append(key_index)
        if len(contained) == 1:
            assigned[contained[0]].append(triangle)
        elif len(contained) > 1:
            owners = ", ".join(records[index]["id"] for index in contained)
            raise ValueError(
                f"{part} triangle {triangle_index} has ambiguous ownership ({owners})"
            )
        elif intersects:
            owners = ", ".join(records[index]["id"] for index in intersects)
            raise ValueError(
                f"{part} triangle {triangle_index} crosses per-key bounds near {owners}"
            )
        else:
            raise ValueError(
                f"{part} triangle {triangle_index} has unknown ownership; it is outside all key bounds"
            )
    if sum(map(len, assigned)) != len(triangles):
        raise ValueError(
            f"internal error: not every {part} triangle was assigned exactly once"
        )
    return assigned


def _subset_mesh(vertices, triangles):
    subset_vertices, subset_triangles, lookup = [], [], {}
    for triangle in triangles:
        local = []
        for source_index in triangle:
            point = vertices[source_index]
            if point not in lookup:
                lookup[point] = len(subset_vertices)
                subset_vertices.append(point)
            local.append(lookup[point])
        subset_triangles.append(local)
    return subset_vertices, subset_triangles


def _write_per_key_3mf(body, legends, output, manifest):
    body_vertices, body_triangles = read_stl(body)
    legend_vertices, legend_triangles = read_stl(legends)
    records = _key_records(_load_manifest(manifest))
    body_by_key = _assign_triangles(body_vertices, body_triangles, records, "body")
    legends_by_key = _assign_triangles(
        legend_vertices, legend_triangles, records, "legend"
    )

    # Validate that every key with legend geometry also has its supporting body,
    # and omit filtered/unresolved manifest entries that have no geometry at all.
    selected = []
    for record, body_for_key, legends_for_key in zip(
        records, body_by_key, legends_by_key
    ):
        key_id = record["id"]
        if legends_for_key and not body_for_key:
            raise ValueError(f"{key_id}: legend geometry has no black body geometry")
        if body_for_key:
            selected.append((record, body_for_key, legends_for_key))
    if not selected:
        raise ValueError("no key geometry was found in the body and legend STLs")

    model = _model(
        "UHK keycaps · selectable black bodies / white or translucent legends"
    )
    resources = ET.SubElement(model, _tag("resources"))
    material_id = 1
    _materials(resources, material_id)
    next_id = material_id + 1
    build = ET.SubElement(model, _tag("build"))
    for record, body_for_key, legends_for_key in selected:
        key_id = record["id"]
        name = f"{key_id} {_base_label(record['report'])}"
        body_id, next_id = next_id, next_id + 1
        body_part_vertices, body_part_triangles = _subset_mesh(
            body_vertices, body_for_key
        )
        _mesh_object(
            resources,
            body_id,
            body_part_vertices,
            body_part_triangles,
            f"{name} · black body",
            material_id,
            0,
        )
        legend_id = None
        if legends_for_key:
            legend_id, next_id = next_id, next_id + 1
            legend_part_vertices, legend_part_triangles = _subset_mesh(
                legend_vertices, legends_for_key
            )
            _mesh_object(
                resources,
                legend_id,
                legend_part_vertices,
                legend_part_triangles,
                f"{name} · white/translucent legends",
                material_id,
                1,
            )
        assembly_id, next_id = next_id, next_id + 1
        assembly = ET.SubElement(
            resources,
            _tag("object"),
            {"id": str(assembly_id), "type": "model", "name": name},
        )
        components = ET.SubElement(assembly, _tag("components"))
        ET.SubElement(components, _tag("component"), {"objectid": str(body_id)})
        if legend_id is not None:
            ET.SubElement(components, _tag("component"), {"objectid": str(legend_id)})
        # No transform: source STL vertices remain in their original plate coordinates.
        ET.SubElement(build, _tag("item"), {"objectid": str(assembly_id)})
    _write_archive(model, output)


def write_3mf(body, legends, output, *, manifest=None):
    """Package aligned STLs, optionally as individually selectable manifest keys.

    With no manifest, preserve the legacy two-material-part, single-assembly 3MF.
    ``manifest`` may be a JSON file path or a mapping with a ``keys`` list whose
    entries provide ``id`` and ``plate_bounds_mm`` (xmin, ymin, xmax, ymax).
    """
    if manifest is None:
        model = _model("UHK keycaps · black body / white or translucent legends")
        # Keep the existing resource IDs and component layout for sample scenes.
        resources = ET.SubElement(model, _tag("resources"))
        _materials(resources, 4)
        _mesh_object_from_stl(resources, 1, body, "Black body", 4, 0)
        _mesh_object_from_stl(
            resources, 2, legends, "White or translucent legends", 4, 1
        )
        assembly = ET.SubElement(
            resources,
            _tag("object"),
            {"id": "3", "type": "model", "name": "UHK caps · aligned material parts"},
        )
        components = ET.SubElement(assembly, _tag("components"))
        for object_id in (1, 2):
            ET.SubElement(components, _tag("component"), {"objectid": str(object_id)})
        build = ET.SubElement(model, _tag("build"))
        ET.SubElement(build, _tag("item"), {"objectid": "3"})
        _write_archive(model, output)
        return
    _write_per_key_3mf(body, legends, output, manifest)


def render(executable, model, part, output, definitions):
    command = [
        executable,
        "--hardwarnings",
        "--export-format",
        "binstl",
        "-o",
        str(output.resolve()),
    ]
    for name, value in {**definitions, "part": part}.items():
        command += ["-D", f"{name}={json.dumps(value)}"]
    command.append(str(model.resolve()))
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen"}
    result = subprocess.run(command, env=env, capture_output=True, text=True)
    print(result.stderr, end="", file=sys.stderr)
    # Some OpenSCAD versions return success for assertion failures.
    if result.returncode or "ERROR:" in result.stderr or not output.is_file():
        raise ValueError(
            f"OpenSCAD failed exporting {part}; existing exports were not changed"
        )
    read_stl(output)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--scene", choices=("test", "key", "plate", "homing"), default="test"
    )
    parser.add_argument(
        "--key-id", default="R00", help="Stable physical ID for --scene key"
    )
    parser.add_argument("--model", type=Path, default=HERE / "generated/keymap.scad")
    parser.add_argument("--output", type=Path, default=HERE / "generated/meshes")
    parser.add_argument("--socket-adjustment", type=float, default=0)
    parser.add_argument(
        "--skip-unresolved",
        action="store_true",
        help="Omit unresolved mounts from the plate",
    )
    parser.add_argument(
        "--allow-unverified-mounts",
        action="store_true",
        help="Export provisional centered mounts, NOT a proven wide-key fit",
    )
    parser.add_argument(
        "--part",
        choices=("body", "legends"),
        help="Render only this part to --stl (used by Tup)",
    )
    parser.add_argument("--stl", type=Path, help="Output path for --part")
    parser.add_argument(
        "--package",
        nargs=3,
        type=Path,
        metavar=("BODY", "LEGENDS", "OUTPUT"),
        help="Only combine two aligned STLs into a multipart 3MF (used by Tup)",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        help="Split plate STL triangles into selectable per-key objects using this manifest",
    )
    args = parser.parse_args(argv)
    manifest = args.manifest
    if manifest is None and args.scene == "plate" and not args.part:
        manifest = args.model.with_name("manifest.json")
    if args.package:
        try:
            if manifest is not None and not manifest.is_file():
                raise ValueError(f"manifest not found: {manifest}")
            write_3mf(*args.package, manifest=manifest)
        except (ValueError, OSError) as error:
            parser.exit(1, f"error: {error}\n")
        return 0
    executable = shutil.which("openscad")
    if not executable:
        parser.exit(1, "OpenSCAD is required on PATH\n")
    if not args.model.is_file():
        parser.exit(1, "Run generate.py first\n")
    if not args.part and args.scene == "plate" and not manifest.is_file():
        parser.exit(1, f"plate manifest not found: {manifest}; run generate.py first\n")
    if manifest is not None and not args.part:
        try:
            # Refuse stale manifests before spending minutes rendering a full plate.
            _key_records(_load_manifest(manifest))
        except ValueError as error:
            parser.exit(1, f"error: {error}\n")
    definitions = {
        "scene": args.scene,
        "orientation": "print",
        "key_id": args.key_id,
        "socket_adjustment": args.socket_adjustment,
        "skip_unresolved": args.skip_unresolved,
        "allow_unverified_mounts": args.allow_unverified_mounts,
    }
    if args.part:
        if not args.stl:
            parser.exit(1, "--part requires --stl\n")
        try:
            render(executable, args.model, args.part, args.stl, definitions)
        except (ValueError, OSError) as error:
            parser.exit(1, f"error: {error}\n")
        return 0
    args.output.mkdir(parents=True, exist_ok=True)
    stem = args.scene + ("-" + args.key_id if args.scene == "key" else "")
    if args.skip_unresolved:
        stem += "-resolved"
    if args.allow_unverified_mounts:
        stem += "-UNVERIFIED"
        print(
            "WARNING: provisional wide-key mounts; measure before using.",
            file=sys.stderr,
        )
    files = [args.output / f"{stem}-{part}.stl" for part in ("body", "legends")]
    package = args.output / f"{stem}.3mf"
    try:
        # Stage the pair together: a failed second render must not replace only
        # the black mesh and leave an old, misaligned clear mesh beside it.
        with tempfile.TemporaryDirectory(
            prefix=".export-", dir=args.output
        ) as directory:
            staging = Path(directory)
            temporary_files = [staging / path.name for path in files]
            for part, output in zip(("body", "legends"), temporary_files):
                render(executable, args.model, part, output, definitions)
            temporary_package = staging / package.name
            write_3mf(*temporary_files, temporary_package, manifest=manifest)
            for temporary, target in zip(
                temporary_files + [temporary_package], files + [package]
            ):
                temporary.replace(target)
    except (ValueError, OSError) as error:
        parser.exit(1, f"error: {error}\n")
    print(package)
    if manifest is not None:
        print(
            "Each key is a selectable object with black body and white/translucent legend parts."
        )
    else:
        print(
            "Assign the body to black filament and legends to white or translucent filament in your slicer."
        )
    print(
        "This is a geometry 3MF, NOT a Bambu printer/AMS profile. Verify assignments before slicing."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
