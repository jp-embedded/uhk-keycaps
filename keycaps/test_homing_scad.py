"""OpenSCAD integration checks for the body-only homing grooves."""

import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import export


HERE = Path(__file__).resolve().parent
OPENSCAD = shutil.which("openscad")


def mesh_volume(vertices, triangles):
    """Return signed volume so inverted winding is also detected."""
    volume = 0.0
    for a, b, c in triangles:
        va, vb, vc = vertices[a], vertices[b], vertices[c]
        volume += (
            va[0] * (vb[1] * vc[2] - vb[2] * vc[1])
            + va[1] * (vb[2] * vc[0] - vb[0] * vc[2])
            + va[2] * (vb[0] * vc[1] - vb[1] * vc[0])
        ) / 6.0
    return volume


def mesh_components(vertices, triangles):
    adjacency = [set() for _ in vertices]
    for triangle in triangles:
        for a, b in zip(triangle, triangle[1:] + triangle[:1]):
            adjacency[a].add(b)
            adjacency[b].add(a)
    seen = set()
    components = 0
    for start in range(len(vertices)):
        if start in seen:
            continue
        components += 1
        stack = [start]
        seen.add(start)
        while stack:
            for neighbor in adjacency[stack.pop()]:
                if neighbor not in seen:
                    seen.add(neighbor)
                    stack.append(neighbor)
    return components


def mesh_facets(vertices, triangles):
    return {
        tuple(sorted(vertices[index] for index in triangle)) for triangle in triangles
    }


@unittest.skipUnless(OPENSCAD, "OpenSCAD is required for SCAD integration tests")
class HomingScadTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Use the preferred workspace when available, otherwise the OS temp dir.
        temp_root = "/tmp/opencode" if Path("/tmp/opencode").is_dir() else None
        cls.tempdir = tempfile.TemporaryDirectory(
            prefix="homing-scad-",
            dir=temp_root,
        )
        cls.work = Path(cls.tempdir.name)
        cls.settings = json.loads((HERE / "settings.json").read_text())
        cls.geometry = cls.settings["geometry"]
        cls.keys = ["L17", "R16"]  # Fixture independent of the user's enabled-key list.
        active_position = cls.settings.get("homing_groove_position", "center")

        # A minimal, generated-model-shaped fixture: centers at 0/25/50,
        # with no glyph polygons that could hide a legend/body interaction.
        records = [
            '["L17",1,0,0,0,0,[0,0],[],true,[]]',
            '["R16",1,0,0,25,0,[0,0],[],true,[]]',
            '["R00",1,0,0,50,0,[0,0],[],true,[]]',
        ]
        source = HERE / "keycaps.scad"
        cls.models = {}
        for name in (
            "baseline",
            "active",
            "legacy",
            "custom_baseline",
            "custom",
            "custom_legacy",
        ):
            model_geometry = dict(cls.geometry)
            model_geometry.setdefault("face_chamfer", 1.0)
            if name in ("custom_baseline", "custom", "custom_legacy"):
                model_geometry["homing_groove_length"] += 0.9
                model_geometry["homing_groove_depth"] += 0.15
                model_geometry["face_chamfer"] = 1.3
            definitions = [
                f"{key} = {json.dumps(value)};"
                for key, value in model_geometry.items()
                if name != "legacy"
                or not key.startswith("homing_groove_")
                and key != "face_chamfer"
            ]
            if name != "legacy":
                homing_keys = (
                    []
                    if name in ("baseline", "custom_baseline")
                    else ["R16"]
                    if name in ("custom", "custom_legacy")
                    else cls.keys
                )
                definitions += [f"homing_keys = {json.dumps(homing_keys)};"]
            if name in ("baseline", "active"):
                position = active_position
            elif name in ("custom_baseline", "custom"):
                position = "front"
            else:
                position = None
            if position is not None:
                definitions += [f"homing_groove_position = {json.dumps(position)};"]
            model = cls.work / f"{name}.scad"
            model.write_text(
                "\n".join(definitions)
                + "\ncap_data = [\n"
                + ",\n".join(records)
                + f"\n];\ntest_caps = [];\ninclude <{source}>;\n"
            )
            cls.models[name] = model
            if name in ("custom_baseline", "custom", "custom_legacy"):
                cls.custom_geometry = model_geometry

    @classmethod
    def tearDownClass(cls):
        cls.tempdir.cleanup()

    def render(self, model, name, scene="plate"):
        output = self.work / f"{name}.stl"
        command = [
            OPENSCAD,
            "--hardwarnings",
            "--export-format",
            "binstl",
            "-o",
            str(output),
            "-D",
            f"scene={json.dumps(scene)}",
            "-D",
            'part="body"',
            "-D",
            'orientation="print"',
            str(model),
        ]
        result = subprocess.run(
            command,
            env={**os.environ, "QT_QPA_PLATFORM": "offscreen"},
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(
            result.returncode,
            0,
            f"OpenSCAD render failed:\n{result.stdout}\n{result.stderr}",
        )
        self.assertTrue(output.is_file(), result.stderr)
        return export.read_stl(output)

    def assert_closed_positive_mesh(self, vertices, triangles):
        edge_counts = {}
        for triangle in triangles:
            a, b, c = (vertices[index] for index in triangle)
            ab = tuple(b[i] - a[i] for i in range(3))
            ac = tuple(c[i] - a[i] for i in range(3))
            cross = (
                ab[1] * ac[2] - ab[2] * ac[1],
                ab[2] * ac[0] - ab[0] * ac[2],
                ab[0] * ac[1] - ab[1] * ac[0],
            )
            self.assertGreater(sum(value * value for value in cross), 1e-16)
            for first, second in zip(triangle, triangle[1:] + triangle[:1]):
                edge = tuple(sorted((first, second)))
                edge_counts[edge] = edge_counts.get(edge, 0) + 1
        self.assertTrue(edge_counts)
        self.assertTrue(all(count == 2 for count in edge_counts.values()))
        self.assertGreater(mesh_volume(vertices, triangles), 0)

    @staticmethod
    def print_groove_center_y(geometry, position="front"):
        if position == "center":
            return 0
        chamfer = geometry.get("face_chamfer", 1.0)
        flat_depth = (
            geometry["top_width_1u"]
            + (geometry["bottom_width_1u"] - geometry["top_width_1u"])
            * chamfer
            / geometry["height"]
            - 2 * chamfer
        )
        raw_y = -flat_depth / 2 + geometry["homing_groove_front_inset"]
        return -raw_y

    def test_grooves_are_body_only_exact_and_homing_scene_is_compact(self):
        baseline = self.render(self.models["baseline"], "baseline")
        active = self.render(self.models["active"], "active")
        legacy = self.render(self.models["legacy"], "legacy")
        custom_baseline = self.render(self.models["custom_baseline"], "custom_baseline")
        custom = self.render(self.models["custom"], "custom")
        custom_legacy = self.render(self.models["custom_legacy"], "custom_legacy")

        for vertices, triangles in (
            baseline,
            active,
            legacy,
            custom_baseline,
            custom,
            custom_legacy,
        ):
            self.assert_closed_positive_mesh(vertices, triangles)

        self.assertEqual(set(legacy[0]), set(baseline[0]))
        self.assertEqual(
            mesh_facets(*legacy),
            mesh_facets(*baseline),
            "missing homing globals must preserve old model geometry",
        )
        self.assertEqual(
            mesh_facets(*custom_legacy),
            mesh_facets(*custom),
            "a missing position in an older model must retain the explicit front inset",
        )
        length = self.geometry["homing_groove_length"]
        width = self.geometry["homing_groove_width"]
        depth = self.geometry["homing_groove_depth"]
        expected_per_groove = (
            (length - width) * width + math.pi * (width / 2) ** 2
        ) * depth
        removed = mesh_volume(*baseline) - mesh_volume(*active)
        self.assertAlmostEqual(
            removed, 2 * expected_per_groove, delta=2 * expected_per_groove * 0.01
        )

        # A nondefault length/depth and a one-key list must affect only R16.
        custom_length = self.custom_geometry["homing_groove_length"]
        custom_depth = self.custom_geometry["homing_groove_depth"]
        custom_expected = (
            (custom_length - width) * width + math.pi * (width / 2) ** 2
        ) * custom_depth
        custom_removed = mesh_volume(*custom_baseline) - mesh_volume(*custom)
        self.assertAlmostEqual(
            custom_removed, custom_expected, delta=custom_expected * 0.01
        )
        custom_floor = [
            custom[0][index]
            for triangle in custom[1]
            if all(abs(custom[0][index][2] - custom_depth) < 1e-4 for index in triangle)
            for index in triangle
        ]
        self.assertTrue(custom_floor)
        self.assertTrue(all(15 < point[0] < 35 for point in custom_floor))
        self.assertAlmostEqual(
            max(point[0] for point in custom_floor)
            - min(point[0] for point in custom_floor),
            custom_length,
            delta=0.03,
        )

        # Only the two marked caps have new floor faces at the configured
        # depth; the active fixture places those floors at the face center.
        floor_z = depth
        expected_center_y = self.print_groove_center_y(self.geometry, "center")
        floor_triangles = [
            triangle
            for triangle in active[1]
            if all(abs(active[0][index][2] - floor_z) < 1e-4 for index in triangle)
        ]
        self.assertTrue(floor_triangles, "expected horizontal groove floors")
        floor_points = {
            index: active[0][index]
            for triangle in floor_triangles
            for index in triangle
        }
        self.assertTrue(
            all(
                abs(point[1] - expected_center_y) <= width / 2 + 0.02
                for point in floor_points.values()
            )
        )
        self.assertFalse(any(40 < point[0] < 60 for point in floor_points.values()))
        for center_x in (0, 25):
            local = [
                point
                for point in floor_points.values()
                if abs(point[0] - center_x) <= length / 2 + 0.02
            ]
            self.assertTrue(local)
            xs = [point[0] for point in local]
            ys = [point[1] for point in local]
            self.assertAlmostEqual(max(xs) - min(xs), length, delta=0.03)
            self.assertAlmostEqual(max(ys) - min(ys), width, delta=0.03)
            self.assertAlmostEqual((min(xs) + max(xs)) / 2, center_x, delta=0.02)
            self.assertAlmostEqual(
                (min(ys) + max(ys)) / 2, expected_center_y, delta=0.02
            )

        custom_center_y = self.print_groove_center_y(self.custom_geometry)
        self.assertAlmostEqual(
            (
                min(point[1] for point in custom_floor)
                + max(point[1] for point in custom_floor)
            )
            / 2,
            custom_center_y,
            delta=0.02,
        )

        homing = self.render(self.models["active"], "homing", scene="homing")
        self.assert_closed_positive_mesh(*homing)
        self.assertEqual(mesh_components(*homing), 2)
        xs = [point[0] for point in homing[0]]
        self.assertAlmostEqual(
            min(xs), -self.geometry["bottom_width_1u"] / 2, delta=0.02
        )
        self.assertAlmostEqual(
            max(xs), 25 + self.geometry["bottom_width_1u"] / 2, delta=0.02
        )


if __name__ == "__main__":
    unittest.main()
