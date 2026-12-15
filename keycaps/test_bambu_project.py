"""Tests Bambu project packaging with small, standard 3MF XML fixtures."""

from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile

import bambu_project as bp


CORE = bp.CORE
TEST_TMP = "/tmp/opencode" if Path("/tmp/opencode").is_dir() else None


def tag(name):
    return f"{{{CORE}}}{name}"


def add_mesh(resources, object_id, name, pindex, bounds):
    obj = ET.SubElement(
        resources,
        tag("object"),
        id=str(object_id),
        type="model",
        name=name,
        pid="17",
        pindex=str(pindex),
    )
    mesh = ET.SubElement(obj, tag("mesh"))
    vertices = ET.SubElement(mesh, tag("vertices"))
    x0, y0, x1, y1 = bounds
    for x, y, z in ((x0, y0, 0), (x1, y0, 0), (x0, y1, 1)):
        ET.SubElement(vertices, tag("vertex"), x=str(x), y=str(y), z=str(z))
    triangles = ET.SubElement(mesh, tag("triangles"))
    ET.SubElement(triangles, tag("triangle"), v1="0", v2="1", v3="2")
    return obj


def add_assembly(resources, object_id, name, *child_ids):
    obj = ET.SubElement(
        resources, tag("object"), id=str(object_id), type="model", name=name
    )
    components = ET.SubElement(obj, tag("components"))
    for child_id in child_ids:
        ET.SubElement(components, tag("component"), objectid=str(child_id))
    return obj


def geometry_model(kind="two-caps"):
    model = ET.Element(tag("model"), unit="millimeter")
    ET.SubElement(model, tag("metadata"), name="Title").text = "Geometry input"
    resources = ET.SubElement(model, tag("resources"))
    materials = ET.SubElement(resources, tag("basematerials"), id="17")
    ET.SubElement(materials, tag("base"), name="Body", displaycolor="#111111FF")
    ET.SubElement(materials, tag("base"), name="Legend", displaycolor="#FFFFFFFF")

    if kind == "legacy":
        add_mesh(resources, 1, "Legacy body mesh", 0, (0, 0, 10, 10))
        add_mesh(resources, 2, "Legacy legend mesh", 1, (0, 0, 10, 10))
        add_assembly(resources, 3, "Legacy cap assembly", 1, 2)
        items = [(3, None)]
    else:
        add_mesh(resources, 41, "L11 body", 0, (0, 10, 10, 20))
        add_mesh(resources, 42, "L11 legends", 1, (0, 10, 10, 20))
        add_mesh(resources, 43, "Space body", 0, (30, 10, 40, 20))
        add_assembly(resources, 90, "L11 P", 41, 42)
        # A blank-space cap has a body component and intentionally no legend.
        add_assembly(resources, 91, "R28 blank", 43)
        items = [(90, None), (91, None)]

    build = ET.SubElement(model, tag("build"))
    for object_id, transform in items:
        attrs = {"objectid": str(object_id)}
        if transform:
            attrs["transform"] = transform
        ET.SubElement(build, tag("item"), attrs)
    return model


class BambuProjectTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="bambu-project-", dir=TEST_TMP)
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.geometry = self.directory / "geometry.3mf"
        self.template = self.directory / "template.3mf"
        self.output = self.directory / "output.3mf"
        self.profile_bytes = (
            b'{\n  "filament_colour": ["#000000", "#ffffff", "#123456"],\n'
            b'  "printable_area": ["0x0", "100x0", "100x100", "0x100"],\n'
            b'  "custom_profile_value": "keep exact bytes"\n}\n'
        )
        self.make_template()

    def make_template(self, profile_bytes=None, plate_count=1):
        settings = ET.Element("config")
        for _ in range(plate_count):
            plate = ET.SubElement(settings, "plate")
            for key, value in (
                ("bed_type", "Textured PEI"),
                ("other_layers_print_sequence", "2 1 3"),
                ("other_layers_print_sequence_nums", "2"),
            ):
                ET.SubElement(plate, "metadata", key=key, value=value)
            old_instance = ET.SubElement(plate, "model_instance")
            ET.SubElement(old_instance, "metadata", key="object_id", value="999")
        ET.SubElement(settings, "object", id="999")
        template_model = ET.Element(tag("model"))
        ET.SubElement(
            template_model, tag("metadata"), name="Application"
        ).text = "BambuStudio-UnitTest"
        ET.SubElement(
            template_model, tag("metadata"), name="BambuStudio:3mfVersion"
        ).text = "1"
        ET.SubElement(
            template_model, tag("metadata"), name="DesignerUserId"
        ).text = "template-private-id"
        old_resources = ET.SubElement(template_model, tag("resources"))
        ET.SubElement(old_resources, tag("object"), id="999", type="model")
        profile_bytes = profile_bytes or self.profile_bytes
        with zipfile.ZipFile(self.template, "w") as archive:
            archive.writestr(bp.PROFILE, profile_bytes)
            archive.writestr(bp.SETTINGS, ET.tostring(settings))
            archive.writestr(bp.MODEL, ET.tostring(template_model))
            archive.writestr("3D/Objects/old_slice.model", b"old sliced model")
            archive.writestr("Metadata/slice_info.config", b"old sliced settings")

    def write_geometry(self, model=None):
        model = model if model is not None else geometry_model()
        with zipfile.ZipFile(self.geometry, "w") as archive:
            archive.writestr("[Content_Types].xml", b"fixture content types")
            archive.writestr("_rels/.rels", b"fixture relationships")
            archive.writestr(bp.MODEL, ET.tostring(model))

    def build(self, model=None):
        self.write_geometry(model)
        bp.write_project(self.geometry, self.template, self.output)
        with zipfile.ZipFile(self.output) as archive:
            return (
                ET.fromstring(archive.read(bp.MODEL)),
                ET.fromstring(archive.read(bp.SETTINGS)),
                archive.read(bp.PROFILE),
            )

    @staticmethod
    def metadata_values(element):
        return {
            entry.get("key"): entry.get("value")
            for entry in element.findall("metadata")
        }

    def test_legacy_three_object_geometry_keeps_two_material_parts(self):
        model, settings, profile_bytes = self.build(geometry_model("legacy"))
        self.assertEqual(profile_bytes, self.profile_bytes)
        objects = {
            obj.get("id"): obj
            for obj in model.find(tag("resources")).findall(tag("object"))
        }
        self.assertEqual(
            {key: obj.get("name") for key, obj in objects.items()},
            {
                "1": "Legacy body mesh",
                "2": "Legacy legend mesh",
                "3": "Legacy cap assembly",
            },
        )
        self.assertEqual(
            [
                component.get("objectid")
                for component in objects["3"].find(tag("components"))
            ],
            ["1", "2"],
        )
        config_object = settings.find("object")
        self.assertEqual(config_object.get("id"), "3")
        parts = {
            part.get("id"): self.metadata_values(part)
            for part in config_object.findall("part")
        }
        self.assertEqual(parts["1"]["extruder"], "1")
        self.assertEqual(parts["2"]["extruder"], "2")

    def test_per_key_assemblies_keep_names_mapping_instances_and_common_centering(self):
        source = geometry_model()
        source_items = source.find(tag("build")).findall(tag("item"))
        source_vertices = {
            obj.get("id"): [
                vertex.attrib.copy()
                for vertex in obj.findall(
                    f"{tag('mesh')}/{tag('vertices')}/{tag('vertex')}"
                )
            ]
            for obj in source.find(tag("resources")).findall(tag("object"))
            if obj.find(tag("mesh")) is not None
        }
        model, settings, profile_bytes = self.build(source)
        self.assertEqual(profile_bytes, self.profile_bytes)

        objects = {
            obj.get("id"): obj
            for obj in model.find(tag("resources")).findall(tag("object"))
        }
        self.assertEqual(objects["90"].get("name"), "L11 P")
        self.assertEqual(objects["91"].get("name"), "R28 blank")
        self.assertEqual(
            [
                component.get("objectid")
                for component in objects["90"].find(tag("components"))
            ],
            ["41", "42"],
        )
        self.assertEqual(
            [
                component.get("objectid")
                for component in objects["91"].find(tag("components"))
            ],
            ["43"],
        )
        output_vertices = {
            obj.get("id"): [
                vertex.attrib.copy()
                for vertex in obj.findall(
                    f"{tag('mesh')}/{tag('vertices')}/{tag('vertex')}"
                )
            ]
            for obj in objects.values()
            if obj.find(tag("mesh")) is not None
        }
        self.assertEqual(output_vertices, source_vertices)
        self.assertEqual(
            [obj.get("id") for obj in settings.findall("object")], ["90", "91"]
        )
        self.assertEqual(
            [self.metadata_values(obj)["name"] for obj in settings.findall("object")],
            ["L11 P", "R28 blank"],
        )
        parts = {
            (obj.get("id"), part.get("id")): self.metadata_values(part)
            for obj in settings.findall("object")
            for part in obj.findall("part")
        }
        self.assertEqual(parts[("90", "41")]["name"], "L11 body")
        self.assertEqual(parts[("90", "41")]["extruder"], "1")
        self.assertEqual(parts[("90", "42")]["name"], "L11 legends")
        self.assertEqual(parts[("90", "42")]["extruder"], "2")
        self.assertEqual(parts[("91", "43")]["extruder"], "1")
        self.assertEqual(len(settings.findall("object[@id='91']/part")), 1)

        instances = settings.findall("plate/model_instance")
        self.assertEqual(len(instances), 2)
        instance_values = [self.metadata_values(instance) for instance in instances]
        self.assertEqual(
            [entry["object_id"] for entry in instance_values], ["90", "91"]
        )
        self.assertEqual(
            [entry["instance_id"] for entry in instance_values], ["0", "0"]
        )
        self.assertEqual(len({entry["identify_id"] for entry in instance_values}), 2)

        shifts = []
        for item, source_item in zip(model.find(tag("build")), source_items):
            values = list(map(float, item.get("transform").split()))
            self.assertEqual(item.get("objectid"), source_item.get("objectid"))
            shifts.append((values[9], values[10]))
        self.assertEqual(shifts, [(30.0, 35.0), (30.0, 35.0)])
        self.assertAlmostEqual((30 + 40) / 2, 35)
        self.assertAlmostEqual((60 + 70) / 2, 65)
        self.assertEqual(
            self.metadata_values(settings.find("plate"))["first_layer_print_sequence"],
            "2 1 3",
        )
        self.assertEqual(
            self.metadata_values(settings.find("plate"))["other_layers_print_sequence"],
            "2 1 3",
        )
        self.assertEqual(
            self.metadata_values(settings.find("plate"))[
                "other_layers_print_sequence_nums"
            ],
            "2",
        )
        self.assertEqual(
            self.metadata_values(settings.find("plate"))["bed_type"], "Textured PEI"
        )
        self.assertEqual(
            model.findtext(f"{tag('metadata')}[@name='Application']"),
            "BambuStudio-UnitTest",
        )
        self.assertEqual(
            model.findtext(f"{tag('metadata')}[@name='BambuStudio:3mfVersion']"), "1"
        )
        self.assertIsNone(model.find(f"{tag('metadata')}[@name='DesignerUserId']"))
        self.assertIsNone(settings.find("object[@id='999']"))
        with zipfile.ZipFile(self.output) as archive:
            self.assertNotIn("3D/Objects/old_slice.model", archive.namelist())
            self.assertNotIn("Metadata/slice_info.config", archive.namelist())

    def test_existing_translation_is_composed_for_bounds_and_each_item_shift(self):
        model = geometry_model()
        second = model.find(tag("build")).findall(tag("item"))[1]
        second.set("transform", "1 0 0 0 1 0 0 0 1 5 0 0")
        result, _, _ = self.build(model)
        transforms = [
            list(map(float, item.get("transform").split()))
            for item in result.find(tag("build"))
        ]
        self.assertEqual(transforms[0][9:11], [27.5, 35.0])
        self.assertEqual(transforms[1][9:11], [32.5, 35.0])
        self.assertEqual(transforms[1][9] - transforms[0][9], 5.0)

    def test_missing_filaments_rejected(self):
        bad_profile = b'{"filament_colour": ["#000000"], "printable_area": ["0x0", "10x0", "10x10", "0x10"]}'
        self.make_template(profile_bytes=bad_profile)
        self.write_geometry()
        with self.assertRaisesRegex(ValueError, "at least two filaments"):
            bp.write_project(self.geometry, self.template, self.output)

    def test_missing_material_resource_rejected(self):
        model = geometry_model()
        resources = model.find(tag("resources"))
        resources.remove(resources.find(tag("basematerials")))
        self.write_geometry(model)
        with self.assertRaisesRegex(ValueError, "no base-material"):
            bp.write_project(self.geometry, self.template, self.output)

    def test_dangling_component_reference_rejected(self):
        model = geometry_model()
        model.find(
            f"{tag('resources')}/{tag('object')}[@id='90']/{tag('components')}/{tag('component')}"
        ).set("objectid", "404")
        self.write_geometry(model)
        with self.assertRaisesRegex(ValueError, "references missing object 404"):
            bp.write_project(self.geometry, self.template, self.output)

    def test_over_bed_scene_rejected(self):
        model = geometry_model()
        wide_mesh = model.find(f"{tag('resources')}/{tag('object')}[@id='41']")
        vertices = wide_mesh.findall(f"{tag('mesh')}/{tag('vertices')}/{tag('vertex')}")
        vertices[1].set("x", "101")
        self.write_geometry(model)
        with self.assertRaisesRegex(ValueError, "exceed.*bed size"):
            bp.write_project(self.geometry, self.template, self.output)

    def test_template_requires_one_plate(self):
        self.make_template(plate_count=2)
        self.write_geometry()
        with self.assertRaisesRegex(ValueError, "one plate"):
            bp.write_project(self.geometry, self.template, self.output)


if __name__ == "__main__":
    unittest.main()
