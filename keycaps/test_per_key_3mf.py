#!/usr/bin/env python3
"""Unit tests for selectable per-key geometry 3MF exports."""

import collections
from contextlib import redirect_stderr
import io
import json
import os
from pathlib import Path
import shutil
import struct
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from unittest import mock

import export


NS = {"m": export.CORE}
TEST_TMP = "/tmp/opencode" if Path("/tmp/opencode").is_dir() else None


def tetrahedron(x, y, z=0, size=1):
    points = (
        (x, y, z),
        (x + size, y, z),
        (x, y + size, z),
        (x, y, z + size),
    )
    faces = ((0, 2, 1), (0, 1, 3), (0, 3, 2), (1, 2, 3))
    return [tuple(points[index] for index in face) for face in faces]


def write_stl(path, triangles):
    header = b"per-key fixture".ljust(80, b" ")
    data = bytearray(header + struct.pack("<I", len(triangles)))
    for triangle in triangles:
        data.extend(struct.pack("<3f", 0, 0, 0))
        data.extend(
            struct.pack(
                "<9f", *(coordinate for point in triangle for coordinate in point)
            )
        )
        data.extend(struct.pack("<H", 0))
    Path(path).write_bytes(data)


def mesh_triangles(obj):
    vertices = [
        tuple(float(vertex.get(axis)) for axis in ("x", "y", "z"))
        for vertex in obj.findall("m:mesh/m:vertices/m:vertex", NS)
    ]
    return [
        tuple(vertices[int(triangle.get(f"v{index}"))] for index in (1, 2, 3))
        for triangle in obj.findall("m:mesh/m:triangles/m:triangle", NS)
    ]


def fixture_manifest():
    return {
        "keys": [
            {
                "id": "L11",
                "plate_bounds_mm": [0, 0, 10, 10],
                "legends": {"base": {"text": "P\nQ"}},
                "base": "unused fallback",
                "text": "also unused",
            },
            {
                "id": "R03",
                "plate_bounds_mm": [20, 0, 30, 10],
                "legends": {"base": {"text": "X"}},
            },
            {
                "id": "FILTERED",
                "plate_bounds_mm": [40, 0, 50, 10],
                "legends": {"base": {"text": "Z"}},
            },
        ]
    }


class PerKey3MFTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_root = tempfile.TemporaryDirectory(
            prefix=f"test-per-key-3mf-{os.getpid()}-", dir=TEST_TMP
        )
        cls.root = Path(cls.temp_root.name)

    @classmethod
    def tearDownClass(cls):
        cls.temp_root.cleanup()

    def setUp(self):
        self.folder = Path(
            tempfile.mkdtemp(prefix=f"{self.id().rsplit('.', 1)[-1]}-", dir=self.root)
        )
        self.body_a = tetrahedron(1, 1) + tetrahedron(6, 6)
        self.body_b = tetrahedron(21, 1)
        self.legend_a = tetrahedron(2, 2) + tetrahedron(5, 5)
        self.body_path = self.folder / "body.stl"
        self.legend_path = self.folder / "legends.stl"
        write_stl(self.body_path, self.body_a + self.body_b)
        write_stl(self.legend_path, self.legend_a)
        self.output = self.folder / "plate.3mf"

    def read_model(self, path=None):
        with zipfile.ZipFile(path or self.output) as archive:
            return ET.fromstring(archive.read("3D/3dmodel.model"))

    def test_selectable_caps_keep_disconnected_meshes_and_materials(self):
        export.write_3mf(
            self.body_path, self.legend_path, self.output, manifest=fixture_manifest()
        )
        model = self.read_model()
        resources = model.find("m:resources", NS)
        objects = resources.findall("m:object", NS)
        meshes = [obj for obj in objects if obj.find("m:mesh", NS) is not None]
        assemblies = [
            obj for obj in objects if obj.find("m:components", NS) is not None
        ]
        self.assertEqual(len(assemblies), 2, "geometryless manifest keys are omitted")
        self.assertEqual(len(meshes), 3, "blank caps have no empty legend mesh")
        self.assertEqual(
            [assembly.get("name") for assembly in assemblies], ["L11 P Q", "R03 X"]
        )

        ids = [resource.get("id") for resource in resources]
        self.assertEqual(
            len(ids), len(set(ids)), "resource IDs must be globally unique"
        )
        items = model.findall("m:build/m:item", NS)
        self.assertEqual(len(items), 2)
        self.assertTrue(all("transform" not in item.attrib for item in items))

        by_name = {obj.get("name"): obj for obj in meshes}
        body_a = by_name["L11 P Q · black body"]
        legend_a = by_name["L11 P Q · white/translucent legends"]
        body_b = by_name["R03 X · black body"]
        self.assertEqual(len(mesh_triangles(body_a)), len(self.body_a))
        self.assertEqual(len(mesh_triangles(legend_a)), len(self.legend_a))
        self.assertEqual(len(mesh_triangles(body_b)), len(self.body_b))
        self.assertEqual(body_a.get("pindex"), "0")
        self.assertEqual(legend_a.get("pindex"), "1")
        self.assertEqual(body_b.get("pindex"), "0")
        self.assertEqual(len(assemblies[0].findall("m:components/m:component", NS)), 2)
        self.assertEqual(len(assemblies[1].findall("m:components/m:component", NS)), 1)

        source_body = collections.Counter(self.body_a + self.body_b)
        source_legends = collections.Counter(self.legend_a)
        exported_body = collections.Counter(
            mesh_triangles(body_a) + mesh_triangles(body_b)
        )
        exported_legends = collections.Counter(mesh_triangles(legend_a))
        self.assertEqual(exported_body, source_body)
        self.assertEqual(exported_legends, source_legends)
        self.assertEqual(sum(exported_body.values()), len(self.body_a + self.body_b))
        self.assertEqual(sum(exported_legends.values()), len(self.legend_a))

    def test_manifest_path_is_supported(self):
        manifest_path = self.folder / "manifest.json"
        manifest_path.write_text(json.dumps(fixture_manifest()), encoding="utf-8")
        export.write_3mf(
            self.body_path, self.legend_path, self.output, manifest=manifest_path
        )
        self.assertEqual(len(self.read_model().findall("m:build/m:item", NS)), 2)

    def test_rejects_straddlers_unknown_triangles_and_preserves_old_output(self):
        manifest = {
            "keys": [
                {"id": "A", "plate_bounds_mm": [0, 0, 5, 5]},
                {"id": "B", "plate_bounds_mm": [5, 0, 10, 5]},
            ]
        }
        straddler = [((4, 1, 0), (6, 1, 0), (4, 2, 0))]
        write_stl(self.body_path, straddler)
        write_stl(self.legend_path, [])
        self.output.write_bytes(b"previous package")
        with self.assertRaisesRegex(ValueError, "crosses per-key bounds"):
            export.write_3mf(
                self.body_path, self.legend_path, self.output, manifest=manifest
            )
        self.assertEqual(self.output.read_bytes(), b"previous package")

        write_stl(self.body_path, tetrahedron(20, 20))
        with self.assertRaisesRegex(ValueError, "unknown ownership"):
            export.write_3mf(
                self.body_path, self.legend_path, self.output, manifest=manifest
            )

    def test_rejects_overlapping_or_invalid_bounds(self):
        write_stl(self.body_path, tetrahedron(1, 1))
        write_stl(self.legend_path, [])
        overlapping = {
            "keys": [
                {"id": "A", "plate_bounds_mm": [0, 0, 6, 6]},
                {"id": "B", "plate_bounds_mm": [5, 5, 10, 10]},
            ]
        }
        with self.assertRaisesRegex(ValueError, "overlapping plate bounds"):
            export.write_3mf(
                self.body_path, self.legend_path, self.output, manifest=overlapping
            )

        for bounds, message in (
            ([0, 0, 0, 5], "invalid or empty"),
            ([0, 0, 5], "four finite"),
        ):
            with self.subTest(bounds=bounds):
                with self.assertRaisesRegex(ValueError, message):
                    export.write_3mf(
                        self.body_path,
                        self.legend_path,
                        self.output,
                        manifest={"keys": [{"id": "A", "plate_bounds_mm": bounds}]},
                    )

    def test_rejects_ambiguous_boundary_ownership_and_legend_without_body(self):
        touching = {
            "keys": [
                {"id": "A", "plate_bounds_mm": [0, 0, 5, 5]},
                {"id": "B", "plate_bounds_mm": [5, 0, 10, 5]},
            ]
        }
        write_stl(self.body_path, [((5, 1, 0), (5, 2, 0), (5, 1, 1))])
        write_stl(self.legend_path, [])
        with self.assertRaisesRegex(ValueError, "ambiguous ownership"):
            export.write_3mf(
                self.body_path, self.legend_path, self.output, manifest=touching
            )

        manifest = {
            "keys": [
                {
                    "id": "A",
                    "plate_bounds_mm": [0, 0, 5, 5],
                    "legends": {"base": {"text": "A"}},
                }
            ]
        }
        write_stl(self.body_path, [])
        write_stl(self.legend_path, tetrahedron(1, 1))
        with self.assertRaisesRegex(ValueError, "no black body geometry"):
            export.write_3mf(
                self.body_path, self.legend_path, self.output, manifest=manifest
            )

    def test_legacy_api_remains_one_two_part_assembly(self):
        export.write_3mf(self.body_path, self.legend_path, self.output)
        model = self.read_model()
        self.assertEqual(len(model.findall("m:resources/m:object", NS)), 3)
        self.assertEqual(
            len(model.findall("m:resources/m:object/m:components/m:component", NS)), 2
        )
        self.assertEqual(len(model.findall("m:build/m:item", NS)), 1)
        self.assertEqual(model.find("m:resources/m:basematerials", NS).get("id"), "4")
        self.assertIn("white or translucent", model.find("m:metadata", NS).text)
        self.assertNotIn("PETG", ET.tostring(model, encoding="unicode"))

    def test_package_cli_accepts_manifest_file(self):
        manifest_path = self.folder / "manifest.json"
        manifest_path.write_text(json.dumps(fixture_manifest()), encoding="utf-8")
        self.assertEqual(
            export.main(
                [
                    "--package",
                    str(self.body_path),
                    str(self.legend_path),
                    str(self.output),
                    "--manifest",
                    str(manifest_path),
                ]
            ),
            0,
        )
        self.assertEqual(len(self.read_model().findall("m:build/m:item", NS)), 2)

    def test_scene_plate_uses_model_sibling_manifest_and_part_render_stays_independent(
        self,
    ):
        model_path = self.folder / "keymap.scad"
        model_path.write_text("// fixture", encoding="utf-8")
        manifest_path = self.folder / "manifest.json"
        manifest_path.write_text(json.dumps(fixture_manifest()), encoding="utf-8")
        output = self.folder / "rendered"
        calls = []

        def fake_render(executable, model, part, path, definitions):
            calls.append(part)
            shutil.copyfile(
                self.body_path if part == "body" else self.legend_path, path
            )

        with (
            mock.patch.object(export.shutil, "which", return_value="openscad"),
            mock.patch.object(export, "render", side_effect=fake_render),
        ):
            result = export.main(
                [
                    "--scene",
                    "plate",
                    "--model",
                    str(model_path),
                    "--output",
                    str(output),
                ]
            )
        self.assertEqual(result, 0)
        self.assertEqual(calls, ["body", "legends"])
        self.assertEqual(
            len(self.read_model(output / "plate.3mf").findall("m:build/m:item", NS)), 2
        )

        isolated = self.folder / "without-manifest"
        isolated.mkdir()
        no_manifest_model = isolated / "other.scad"
        no_manifest_model.write_text("// fixture", encoding="utf-8")
        part_output = isolated / "only-body.stl"
        with (
            mock.patch.object(export.shutil, "which", return_value="openscad"),
            mock.patch.object(export, "render", side_effect=fake_render),
        ):
            self.assertEqual(
                export.main(
                    [
                        "--scene",
                        "plate",
                        "--model",
                        str(no_manifest_model),
                        "--part",
                        "body",
                        "--stl",
                        str(part_output),
                    ]
                ),
                0,
            )

        with (
            mock.patch.object(export.shutil, "which", return_value="openscad"),
            redirect_stderr(io.StringIO()) as captured,
            self.assertRaises(SystemExit) as stopped,
        ):
            export.main(
                [
                    "--scene",
                    "plate",
                    "--model",
                    str(no_manifest_model),
                    "--output",
                    str(output),
                ]
            )
        self.assertEqual(stopped.exception.code, 1)
        self.assertIn("plate manifest not found", captured.getvalue())

    def test_stale_manifest_is_rejected_before_rendering(self):
        model = self.folder / "keymap.scad"
        model.write_text("// fixture")
        (self.folder / "manifest.json").write_text(
            json.dumps({"keys": [{"id": "L11"}]})
        )
        with (
            mock.patch.object(export.shutil, "which", return_value="openscad"),
            mock.patch.object(export, "render") as render,
            redirect_stderr(io.StringIO()) as captured,
            self.assertRaises(SystemExit),
        ):
            export.main(["--scene", "plate", "--model", str(model)])
        render.assert_not_called()
        self.assertIn("plate_bounds_mm", captured.getvalue())


if __name__ == "__main__":
    unittest.main()
