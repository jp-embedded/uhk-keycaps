"""Checks for source assets intentionally included in the public repository."""

import json
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET
import zipfile


ROOT = Path(__file__).resolve().parent.parent


class PublicationTests(unittest.TestCase):
    def test_example_has_generic_device_and_host_names(self):
        example = json.loads((ROOT / "UserConfiguration.example.json").read_text())
        self.assertEqual(example["deviceName"], "My UHK")
        self.assertEqual(
            [host["name"] for host in example["hostConnections"] if "name" in host],
            ["My PC"],
        )
        self.assertIn("DVO", [keymap["abbreviation"] for keymap in example["keymaps"]])

    def test_template_has_no_designer_account_or_connection_secrets(self):
        with zipfile.ZipFile(ROOT / "keycaps/bambu-template.3mf") as archive:
            model = ET.fromstring(archive.read("3D/3dmodel.model"))
            for entry in model:
                if entry.get("name") in ("DesignerUserId", "Designer", "DesignerCover"):
                    self.assertFalse((entry.text or "").strip(), entry.get("name"))
            profile = json.loads(archive.read("Metadata/project_settings.config"))
            for key in (
                "print_host",
                "printhost_apikey",
                "printhost_password",
                "printhost_user",
                "printhost_port",
                "bambu_access_code",
            ):
                self.assertFalse(profile.get(key), key)

    def test_readme_photos_have_no_exif_or_xmp_payloads(self):
        for name in ("uhk-keycaps.jpg", "keycap-undersides.jpg"):
            with self.subTest(name=name):
                data = (ROOT / "docs/images" / name).read_bytes()
                self.assertTrue(data.startswith(b"\xff\xd8"))
                self.assertNotIn(b"Exif\0\0", data)
                self.assertNotIn(b"http://ns.adobe.com/xap/1.0/", data)


if __name__ == "__main__":
    unittest.main()
