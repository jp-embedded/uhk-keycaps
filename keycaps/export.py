#!/usr/bin/env python3
"""Export aligned black/clear STLs and a standard multipart 3MF using OpenSCAD."""

import argparse
import json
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


def write_3mf(body, legends, output):
    ET.register_namespace("", CORE)
    tag = lambda name: "{" + CORE + "}" + name
    model = ET.Element(
        tag("model"),
        {"unit": "millimeter", "{http://www.w3.org/XML/1998/namespace}lang": "en-US"},
    )
    ET.SubElement(
        model, tag("metadata"), {"name": "Title"}
    ).text = "UHK keycap prototype · black PETG / translucent PETG"
    resources = ET.SubElement(model, tag("resources"))
    materials = ET.SubElement(resources, tag("basematerials"), {"id": "4"})
    ET.SubElement(
        materials,
        tag("base"),
        {"name": "Black matte PETG", "displaycolor": "#151719FF"},
    )
    ET.SubElement(
        materials,
        tag("base"),
        {"name": "Translucent PETG legends", "displaycolor": "#D5F1F3FF"},
    )
    for object_id, path, name in (
        (1, body, "Black matte PETG body"),
        (2, legends, "Translucent PETG legends"),
    ):
        vertices, triangles = read_stl(path)
        obj = ET.SubElement(
            resources,
            tag("object"),
            {
                "id": str(object_id),
                "type": "model",
                "name": name,
                "pid": "4",
                "pindex": str(object_id - 1),
            },
        )
        mesh = ET.SubElement(obj, tag("mesh"))
        v_element = ET.SubElement(mesh, tag("vertices"))
        for point in vertices:
            ET.SubElement(
                v_element,
                tag("vertex"),
                dict(zip(("x", "y", "z"), (f"{v:.6f}" for v in point))),
            )
        t_element = ET.SubElement(mesh, tag("triangles"))
        for tri in triangles:
            ET.SubElement(
                t_element, tag("triangle"), dict(zip(("v1", "v2", "v3"), map(str, tri)))
            )
    obj = ET.SubElement(
        resources,
        tag("object"),
        {"id": "3", "type": "model", "name": "UHK caps · aligned material parts"},
    )
    components = ET.SubElement(obj, tag("components"))
    for object_id in (1, 2):
        ET.SubElement(components, tag("component"), {"objectid": str(object_id)})
    build = ET.SubElement(model, tag("build"))
    ET.SubElement(build, tag("item"), {"objectid": "3"})
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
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
    args = parser.parse_args(argv)
    if args.package:
        try:
            write_3mf(*args.package)
        except (ValueError, OSError) as error:
            parser.exit(1, f"error: {error}\n")
        return 0
    executable = shutil.which("openscad")
    if not executable:
        parser.exit(1, "OpenSCAD is required on PATH\n")
    if not args.model.is_file():
        parser.exit(1, "Run generate.py first\n")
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
            write_3mf(*temporary_files, temporary_package)
            for temporary, target in zip(
                temporary_files + [temporary_package], files + [package]
            ):
                temporary.replace(target)
    except (ValueError, OSError) as error:
        parser.exit(1, f"error: {error}\n")
    print(package)
    print(
        "Assign the body to black PETG and legends to translucent PETG in your slicer."
    )
    print(
        "This is a geometry 3MF, NOT a Bambu printer/AMS profile. Verify assignments before slicing."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
