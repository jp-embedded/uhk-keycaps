"""Run with: python3 -m unittest discover -s keycaps -v"""

from collections import Counter
from contextlib import redirect_stderr
import copy
import io
import json
from pathlib import Path
import tempfile
import struct
from types import SimpleNamespace
import unittest
from unittest import mock
import xml.etree.ElementTree as ET
import zipfile

import export
import generate as gen


TEST_TMP = "/tmp/opencode" if Path("/tmp/opencode").is_dir() else None


class DecoderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.decoder = gen.ActionDecoder(gen.load_json(gen.HERE / "us-altgr-intl.json"))

    def basic(self, code, mask=0, **extra):
        return self.decoder.decode(self.basic_action(code, mask, **extra))

    @staticmethod
    def basic_action(code, mask=0, **extra):
        return {
            "keyActionType": "keystroke",
            "type": "basic",
            "scancode": code,
            "modifierMask": mask,
            **extra,
        }

    def test_danish_altgr(self):
        for code, letter in ((15, "Ø"), (26, "Å"), (29, "Æ")):
            self.assertEqual(self.basic(code, 64)[0], letter)

    def test_numpad_digits_have_no_prefix(self):
        for code, digit in zip(range(89, 99), "1234567890"):
            with self.subTest(code=code):
                self.assertEqual(self.basic(code)[0], digit)

    def test_other_numpad_labels_have_no_prefix(self):
        for code, label in (
            (84, "/"),
            (85, "*"),
            (86, "-"),
            (87, "+"),
            (99, "."),
            (103, "="),
        ):
            with self.subTest(code=code):
                self.assertEqual(self.basic(code)[0], label)

    def test_keypad_minus_and_equals_use_regular_key_glyphs(self):
        for regular, keypad, text in ((45, 86, "-"), (46, 103, "=")):
            with self.subTest(text=text):
                self.assertEqual(self.basic(regular)[0], text)
                self.assertEqual(self.basic(keypad)[0], text)

    def test_standalone_special_key_symbols(self):
        for code, symbol in (
            (40, "↵"),
            (41, "⎋"),
            (42, "⌫"),
            (43, "⇥"),
            (44, "␣"),
            (88, "↵"),
            (101, "☰"),
        ):
            with self.subTest(code=code):
                self.assertEqual(self.basic(code)[0], symbol)

    def test_navigation_keys_use_symbols_but_caps_lock_keeps_text(self):
        self.assertEqual(self.basic(57)[0], "Caps")
        for code, symbol in (
            (74, "↖"),
            (77, "↘"),
            (75, "⇞"),
            (78, "⇟"),
            (76, "⌦"),
            (70, "⎙"),
        ):
            with self.subTest(code=code):
                self.assertEqual(self.basic(code)[0], symbol)

    def test_shortcut_navigation_key_keeps_text_name(self):
        label = self.basic(74, 1)[0]
        self.assertEqual(label.replace("\n", ""), "Ctrl+Home")
        self.assertNotIn("↖", label)

    def test_modifier_key_symbols(self):
        for mask, symbol in (
            (1, "⌃"),
            (2, "⇧"),
            (4, "⌥"),
            (8, "⊞"),
            (16, "R⌃"),
            (32, "⇧"),
            (64, "AltGr"),
            (128, "R⊞"),
        ):
            with self.subTest(mask=mask):
                self.assertEqual(self.basic(None, mask)[0], symbol)
        self.assertEqual(self.basic(40, 1)[0], "Ctrl+\nEnter")

    def test_shifted_punctuation_is_not_normalized_away(self):
        for code, expected in ((30, "!"), (31, "@"), (36, "&"), (47, "{")):
            self.assertEqual(self.basic(code, 2)[0], expected)
        self.assertEqual(self.basic(30, 32)[0], "!")

    def test_shift_derives_all_host_snapshot_punctuation(self):
        for code, expected in (
            (54, "<"),
            (55, ">"),
            (52, '"'),
            (47, "{"),
            (48, "}"),
            (45, "_"),
            (46, "+"),
            (56, "?"),
            (49, "|"),
            (51, ":"),
            (53, "~"),
        ):
            with self.subTest(code=code):
                display, detail, unknown = self.decoder.shifted(self.basic_action(code))
                self.assertEqual(display, expected)
                self.assertIn("modifiers 2", detail)
                self.assertFalse(unknown)

    def test_shift_derivation_handles_letters_altgr_and_existing_shift(self):
        self.assertEqual(self.decoder.shifted(self.basic_action(4))[0], "A")
        # AltGr printables remain eligible for the host snapshot's shifted level.
        self.assertEqual(self.decoder.shifted(self.basic_action(15, 64))[0], "Ø")
        # OR-ing Shift into an already-shifted number-row action does not double it.
        self.assertEqual(self.decoder.shifted(self.basic_action(30, 2))[0], "!")

    def test_shift_derivation_skips_nontext_chords_and_secondary_roles(self):
        for action in (
            self.basic_action(None, 1),
            self.basic_action(40),
            self.basic_action(74),
            self.basic_action(4, 1),
            self.basic_action(4, 4),
            self.basic_action(4, 8),
            self.basic_action(4, 16),
            self.basic_action(4, 128),
            {"keyActionType": "keystroke", "type": "media", "scancode": 233},
            {"keyActionType": "keystroke", "type": "system", "scancode": 130},
            {"keyActionType": "runMacro", "macroIndex": 0},
        ):
            with self.subTest(action=action):
                display, _, unknown = self.decoder.shifted(action)
                self.assertEqual(display, "")
                self.assertFalse(unknown)

        shifted, detail, unknown = self.decoder.shifted(
            self.basic_action(4, secondaryRoleAction="leftCtrl")
        )
        self.assertEqual(shifted, "A")
        self.assertNotIn("secondary role", detail)
        self.assertFalse(unknown)

    def test_shift_does_not_add_labels_to_arrows_or_enter(self):
        for code in (40, 74, 79, 80, 81, 82):
            action = self.basic_action(code)
            shifted = self.decoder.shifted(action)
            self.assertEqual(shifted[0], "")

    def test_shortcut_modifiers_are_not_lost(self):
        self.assertEqual(self.basic(6, 1)[0], "Ctrl+C")
        self.assertEqual(self.basic(6, 3)[0], "Ctrl+Shift+C")
        self.assertEqual(self.basic(15, 4)[0], "Alt+L")

    def test_dead_keys_are_explicit(self):
        label, detail, unknown = self.basic(52, 64)
        self.assertEqual(label, "dead\n´")
        self.assertIn("dead_acute", detail)
        self.assertFalse(unknown)
        self.assertEqual(self.basic(52)[0], "'")

    def test_secondary_role_preserved(self):
        self.assertEqual(self.basic(41, secondaryRoleAction="leftCtrl")[0], "⎋\n⌃")
        self.assertEqual(self.basic(41, secondaryRoleAction="rightShift")[0], "⎋\n⇧")

    def test_media_and_system_use_hid_usages(self):
        self.assertEqual(
            self.decoder.decode(
                {"keyActionType": "keystroke", "type": "media", "scancode": 233}
            )[0],
            "Vol+",
        )
        self.assertEqual(
            self.decoder.decode(
                {"keyActionType": "keystroke", "type": "system", "scancode": 130}
            )[0],
            "☾",
        )

    def test_modifier_only_and_unknown_actions(self):
        self.assertEqual(
            self.decoder.decode({"keyActionType": "keystroke", "modifierMask": 64})[0],
            "AltGr",
        )
        self.assertTrue(self.basic(999)[2])
        self.assertTrue(
            self.decoder.decode({"keyActionType": "runMacro", "macroIndex": 0})[2]
        )

    def test_layer_and_keymap_switches(self):
        self.assertEqual(
            self.decoder.decode(
                {
                    "keyActionType": "switchLayer",
                    "layer": "mod",
                    "switchLayerMode": "hold",
                }
            )[0],
            "Mod",
        )
        self.assertEqual(
            self.decoder.decode(
                {"keyActionType": "switchKeymap", "keymapAbbreviation": "QWR"}
            )[0],
            "QWR",
        )


class GeometryDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings = gen.load_json(gen.HERE / "settings.json")
        cls.layout = gen.load_json(gen.HERE / "uhk60_layout.json")
        cls.lettering = gen.configured_lettering(
            cls.settings, gen.find_font(cls.settings)
        )
        cls.host = gen.load_json(gen.HERE / "us-altgr-intl.json")

    def test_ansi_inventory(self):
        keys = gen.physical_keys(self.layout)
        self.assertEqual(len(keys), 63)
        counts = Counter(k["width_u"] for k in keys)
        self.assertEqual(counts, {1: 47, 1.25: 7, 1.5: 2, 1.75: 4, 2.25: 3})
        ids = {k["id"] for k in keys}
        self.assertTrue({"R32", "L19"} <= ids)
        self.assertFalse({"L20", "L31", "R33"} & ids)

    def test_default_settings_valid(self):
        gen.validate_settings(self.settings)

    def test_source_layers_and_printed_legend_roles_are_distinct(self):
        self.assertEqual(gen.LAYERS, ("base", "mod", "fn"))
        self.assertEqual(gen.LEGEND_LAYERS, ("base", "shift", "mod", "fn"))
        self.assertEqual(self.settings["layers"], list(gen.LAYERS))
        self.assertEqual(
            self.settings["legend_style"]["slots"],
            {
                "base": "upper-left",
                "shift": "upper-right",
                "mod": "lower-left",
                "fn": "lower-right",
            },
        )

    def test_escape_uses_fallback_font(self):
        icon = gen.KEY_SYMBOLS["Esc"]
        primary = gen.Lettering(gen.find_font(self.settings))
        with self.assertRaisesRegex(ValueError, "Font has no glyph"):
            primary.outlines(icon)
        self.assertTrue(self.lettering.outlines(icon))

    def test_navigation_symbols_have_outlines_in_configured_font_chain(self):
        for symbol in ("↖", "↘", "⇞", "⇟", "⌦", "⎙"):
            with self.subTest(symbol=symbol):
                self.assertIn(symbol, gen.SYMBOL_LABELS)
                shape, heights = self.lettering.fit(
                    symbol,
                    [-7, -7, 7, -2.5],
                    4.5,
                    multi_character_height=2.6,
                )
                self.assertTrue(shape[0])
                self.assertTrue(shape[1])
                self.assertAlmostEqual(heights[0], 4.5)

    def test_small_modifier_symbol_fills_line_height(self):
        _, heights = self.lettering.fit("⌃", [-5, -5, 5, 5], 3.6)
        self.assertAlmostEqual(heights[0], 3.6)

    def test_arrow_glyphs_are_rotations_of_one_shape(self):
        up = self.lettering.outlines("↑")
        for arrow, (a, b, c, d) in gen.ARROW_ROTATIONS.items():
            with self.subTest(arrow=arrow):
                expected = [
                    [(a * x + b * y, c * x + d * y) for x, y in path] for path in up
                ]
                self.assertEqual(self.lettering.outlines(arrow), expected)

    def test_arrow_sizes_match_after_rotation(self):
        sizes = {}
        slot = gen.slot_box(1, "upper-right", self.settings)
        for arrow in "↑↓←→":
            shape, _ = self.lettering.fit(arrow, slot, 3.8)
            x0, y0, x1, y1 = shape[2]
            sizes[arrow] = (x1 - x0, y1 - y0)
            self.assertAlmostEqual((x0 + x1) / 2, (slot[0] + slot[2]) / 2, places=3)
            self.assertAlmostEqual((y0 + y1) / 2, (slot[1] + slot[3]) / 2, places=3)
        for arrow in "↑↓":
            self.assertAlmostEqual(sizes[arrow][1], 3.8, places=3)
            for horizontal in "←→":
                self.assertAlmostEqual(sizes[arrow][1], sizes[horizontal][0], places=3)
                self.assertAlmostEqual(sizes[arrow][0], sizes[horizontal][1], places=3)

    def test_sleep_moon_has_outlines(self):
        self.assertTrue(self.lettering.outlines("☾"))

    def test_bundled_fallback_does_not_need_fontconfig(self):
        with mock.patch.object(
            gen.subprocess, "run", side_effect=OSError("No fontconfig")
        ):
            self.assertEqual(
                gen.find_fallback_font(self.settings),
                gen.HERE / "fonts/NotoSansSymbols-Regular.ttf",
            )

    def test_secondary_symbol_reaches_target_height_and_long_label_shrinks(self):
        labels = {
            "base": ("", "test", False),
            "mod": ("⇧", "test", False),
            "fn": ("PrintScreen", "test", False),
        }
        _, report = gen.build_legends(
            labels, {}, "TEST", 1, self.settings, self.lettering, []
        )
        self.assertGreater(report["mod"]["height_mm"], report["fn"]["height_mm"])
        self.assertEqual(report["mod"]["slot"], "lower-left")
        self.assertEqual(report["fn"]["slot"], "lower-right")
        self.assertAlmostEqual(report["mod"]["height_mm"], 4.5)
        self.assertLess(report["fn"]["height_mm"], 2.6)

    def test_multi_character_text_caps_per_line_when_width_permits(self):
        slot = [-20, -5, 20, 5]
        for text in ("F1", "F2", "Esc", "Ctrl"):
            with self.subTest(text=text):
                shape, heights = self.lettering.fit(
                    text, slot, 4.5, multi_character_height=2.6
                )
                self.assertTrue(shape[0])
                self.assertAlmostEqual(heights[0], 2.6, places=2)

    def test_single_letter_and_punctuation_are_unchanged_with_text_cap(self):
        slot = [-7, 2.5, -0.5, 7]
        for text in ("A", "="):
            with self.subTest(text=text):
                legacy = self.lettering.fit(text, slot, 4.5)
                capped = self.lettering.fit(text, slot, 4.5, multi_character_height=2.6)
                self.assertEqual(capped, legacy)

    def test_symbol_lines_and_fn_vectors_ignore_text_cap(self):
        slot = [-20, -7, 20, 0]
        symbols = set(gen.FN_SYMBOLS.values()) | {"R⌃", "☀−", "☀+"}
        for symbol in symbols:
            with self.subTest(symbol=symbol):
                self.assertIn(symbol, gen.SYMBOL_LABELS)
                legacy = self.lettering.fit(symbol, slot, 4.5)
                capped = self.lettering.fit(
                    symbol, slot, 4.5, multi_character_height=2.6
                )
                self.assertEqual(capped, legacy)

    def test_brightness_icons_keep_full_size_independent_of_font_cap_height(self):
        slot = [-20, -7, 20, 0]
        for symbol in ("☀−", "☀+"):
            with self.subTest(symbol=symbol):
                expected = self.lettering.fit(symbol, slot, 4.5)
                with mock.patch.object(
                    self.lettering,
                    "reference_y",
                    (0, 2 * self.lettering.font["head"].unitsPerEm),
                ):
                    actual = self.lettering.fit(
                        symbol, slot, 4.5, multi_character_height=2.6
                    )
                self.assertEqual(actual, expected)
                self.assertAlmostEqual(actual[1][0], 4.5)

    def test_direct_legacy_fit_without_keyword_keeps_original_size(self):
        slot = [-20, -5, 20, 5]
        legacy = self.lettering.fit("F2", slot, 4.5)
        explicit_legacy = self.lettering.fit(
            "F2", slot, 4.5, multi_character_height=None
        )
        capped = self.lettering.fit("F2", slot, 4.5, multi_character_height=2.6)
        self.assertEqual(legacy, explicit_legacy)
        self.assertAlmostEqual(legacy[1][0], 4.5)
        self.assertAlmostEqual(capped[1][0], 2.6, places=2)

    def test_fit_supports_left_right_alignment_and_center_default(self):
        slot = [-7, -5, 7, 5]
        centered, _ = self.lettering.fit("H", slot, 4.5)
        explicit_center, _ = self.lettering.fit("H", slot, 4.5, align="center")
        left, _ = self.lettering.fit("H", slot, 4.5, align="left")
        right, _ = self.lettering.fit("H", slot, 4.5, align="right")
        self.assertEqual(centered, explicit_center)
        self.assertAlmostEqual((centered[2][0] + centered[2][2]) / 2, 0, places=3)
        self.assertAlmostEqual(left[2][0], slot[0], places=3)
        self.assertAlmostEqual(right[2][2], slot[2], places=3)
        with self.assertRaisesRegex(ValueError, "alignment"):
            self.lettering.fit("H", slot, 4.5, align="justify")

    def test_build_legends_applies_text_cap_independently_per_line(self):
        labels = {
            "base": ("F1", "test", False),
            "mod": ("Esc", "test", False),
            "fn": ("Ctrl", "test", False),
        }
        _, report = gen.build_legends(
            labels, {}, "TEST", 1, self.settings, self.lettering, []
        )
        for layer in gen.LAYERS:
            with self.subTest(layer=layer):
                self.assertLessEqual(report[layer]["height_mm"], 2.6)
                if layer == "fn":
                    # The fixed lower-right half-corner width-constrains CTRL.
                    self.assertLess(report[layer]["height_mm"], 2.6)
                else:
                    self.assertAlmostEqual(report[layer]["height_mm"], 2.6, places=2)

    def test_multiline_text_cap_keeps_original_line_spacing(self):
        rectangle = [[(0, 0), (1, 0), (1, 1), (0, 1)]]
        with (
            mock.patch.object(self.lettering, "outlines", return_value=rectangle),
            mock.patch.object(self.lettering, "reference_y", (0, 1)),
        ):
            shape, heights = self.lettering.fit(
                "AB\nCD", [-10, -10, 10, 10], 4.5, multi_character_height=2.6
            )
        centers = []
        for path in shape[1]:
            y_values = [shape[0][index][1] for index in path]
            centers.append((min(y_values) + max(y_values)) / 2)
        self.assertEqual(len(centers), 2)
        self.assertAlmostEqual(heights[0], 2.6)
        self.assertAlmostEqual(heights[1], 2.6)
        self.assertAlmostEqual(centers[0] - centers[1], 4.85)

    def test_lower_slots_always_use_half_width_even_when_both_are_used(self):
        labels = {
            "base": ("B", "test", False),
            "shift": ("<", "test", False),
            "mod": ("Ø", "test", False),
            "fn": ("F2", "test", False),
        }
        shapes, report = gen.build_legends(
            labels, {}, "TEST", 1, self.settings, self.lettering, []
        )
        self.assertEqual(
            {layer: report[layer]["slot"] for layer in gen.LEGEND_LAYERS},
            {
                "base": "upper-left",
                "shift": "upper-right",
                "mod": "lower-left",
                "fn": "lower-right",
            },
        )
        for layer in ("mod", "fn"):
            box = gen.slot_box(1, report[layer]["slot"], self.settings)
            self.assertLessEqual(box[2] - box[0], 7.5)
        self.assertLess(shapes[2][2][2], 0)
        self.assertGreater(shapes[3][2][0], 0)
        self.assertLess(shapes[2][2][2], shapes[3][2][0])

    def test_slot_box_ignores_legacy_full_lower_row_option(self):
        for slot in ("lower-left", "lower-right"):
            with self.subTest(slot=slot):
                half = gen.slot_box(1, slot, self.settings)
                legacy = gen.slot_box(1, slot, self.settings, full_lower_row=True)
                self.assertEqual(legacy, half)
                self.assertLessEqual(half[2] - half[0], 7.5)

    def test_upper_and_lower_legends_share_column_centers(self):
        labels = {
            layer: (text, "test", False)
            for layer, text in zip(gen.LEGEND_LAYERS, ("C", "<", "8", "F1"))
        }
        for width in (1, 1.75, 2.25):
            with self.subTest(width=width):
                shapes, report = gen.build_legends(
                    labels, {}, "TEST", width, self.settings, self.lettering, []
                )
                self.assertEqual(len(shapes), 4)
                centers = [(shape[2][0] + shape[2][2]) / 2 for shape in shapes]
                self.assertAlmostEqual(centers[0], centers[2], places=3)
                self.assertAlmostEqual(centers[1], centers[3], places=3)
                for layer, shape in zip(gen.LEGEND_LAYERS, shapes):
                    box = gen.slot_box(width, report[layer]["slot"], self.settings)
                    self.assertGreaterEqual(shape[2][0], box[0] - 0.0001)
                    self.assertLessEqual(shape[2][2], box[2] + 0.0001)

    def test_invalid_symbol_height_rejected(self):
        for value in (0, -1, float("nan")):
            settings = copy.deepcopy(self.settings)
            settings["legend_style"]["symbol_height"] = value
            with self.assertRaisesRegex(ValueError, "symbol_height"):
                gen.validate_settings(settings)

    def test_multi_character_height_is_optional_but_validated_when_present(self):
        settings = copy.deepcopy(self.settings)
        settings["legend_style"].pop("multi_character_height")
        gen.validate_settings(settings)
        for value in (None, "2.6", True, 0, -1, float("nan"), float("inf")):
            with self.subTest(value=value):
                settings = copy.deepcopy(self.settings)
                settings["legend_style"]["multi_character_height"] = value
                with self.assertRaisesRegex(ValueError, "multi_character_height"):
                    gen.validate_settings(settings)

    def test_invalid_depth_rejected(self):
        settings = copy.deepcopy(self.settings)
        settings["geometry"]["legend_depth"] = 2
        with self.assertRaises(ValueError):
            gen.validate_settings(settings)

    def test_holes_are_retained(self):
        shape, _ = self.lettering.fit("B", [-5, 3.2, -0.5, 7], 3.6)
        self.assertEqual(len(shape[1]), 3)  # outer outline plus two counters

    def test_punctuation_uses_font_scale_not_full_slot_height(self):
        period, _ = self.lettering.fit(".", [-7, 3.2, -0.5, 7], 3.6)
        letter, _ = self.lettering.fit("H", [-7, 3.2, -0.5, 7], 3.6)
        self.assertLess(period[2][3] - period[2][1], 1.8)
        self.assertGreater(letter[2][3] - letter[2][1], 3)

    def test_equals_uses_punctuation_scale_not_full_symbol_height(self):
        self.assertNotIn("=", gen.SYMBOL_LABELS)
        box = [-7, 2.5, -0.5, 7]
        equals, _ = self.lettering.fit("=", box, 4.5)
        letter, _ = self.lettering.fit("H", box, 4.5)
        self.assertLess(equals[2][3] - equals[2][1], letter[2][3] - letter[2][1])

    def test_keypad_operator_glyphs_match_regular_operator_size(self):
        decoder = gen.ActionDecoder(self.host)
        settings = copy.deepcopy(self.settings)
        settings["hide_repeated_legends"] = False
        settings["legend_style"].update(
            primary_height=3.6, secondary_height=3.6, symbol_height=3.6
        )
        for regular, keypad in ((45, 86), (46, 103)):
            with self.subTest(keypad=keypad):
                labels = {"fn": ("", "unused", False)}
                for layer, code in (("base", regular), ("mod", keypad)):
                    labels[layer] = decoder.decode(
                        {
                            "keyActionType": "keystroke",
                            "type": "basic",
                            "scancode": code,
                        }
                    )
                shapes, _ = gen.build_legends(
                    labels, {}, "TEST", 1, settings, self.lettering, []
                )
                self.assertEqual(len(shapes), 2)
                for axis in (0, 1):
                    self.assertAlmostEqual(
                        shapes[0][2][axis + 2] - shapes[0][2][axis],
                        shapes[1][2][axis + 2] - shapes[1][2][axis],
                        places=3,
                    )

    def test_mod_visual_duplicate_is_hidden_after_text_overrides(self):
        labels = {
            "base": ("-", "regular minus", False),
            "mod": ("other", "keypad minus", False),
            "fn": ("", "unused", False),
        }
        shapes, report = gen.build_legends(
            labels, {"mod": "-"}, "TEST", 1, self.settings, self.lettering, []
        )
        self.assertEqual(len(shapes), 1)
        self.assertEqual(report["mod"]["text"], "")
        self.assertIn("keypad minus", report["mod"]["action"])
        self.assertIn("same as base legend; hidden", report["mod"]["action"])

    def test_visual_duplicate_rule_uses_all_four_roles_and_can_be_disabled(self):
        labels = {layer: ("A", layer, False) for layer in gen.LEGEND_LAYERS}
        shapes, report = gen.build_legends(
            labels, {}, "TEST", 1, self.settings, self.lettering, []
        )
        self.assertEqual(len(shapes), 1)
        self.assertEqual(report["base"]["text"], "A")
        self.assertEqual(report["shift"]["text"], "")
        self.assertEqual(report["mod"]["text"], "")
        self.assertEqual(report["fn"]["text"], "")
        self.assertIn("same as base legend; hidden", report["shift"]["action"])
        self.assertIn("same as base legend; hidden", report["mod"]["action"])
        self.assertIn("same as base legend; hidden", report["fn"]["action"])
        settings = copy.deepcopy(self.settings)
        settings["hide_repeated_legends"] = False
        shapes, report = gen.build_legends(
            labels, {}, "TEST", 1, settings, self.lettering, []
        )
        self.assertEqual(len(shapes), 4)
        self.assertEqual(report["shift"]["text"], "A")
        self.assertEqual(report["mod"]["text"], "A")

    def test_visual_dedup_happens_after_uppercase_and_text_overrides(self):
        labels = {
            "base": ("a", "base action", False),
            "shift": ("A", "shift action", False),
            "mod": ("unused", "mod action", False),
            "fn": ("unused-fn", "fn action", False),
        }
        shapes, report = gen.build_legends(
            labels,
            {"base": "a", "shift": "a", "mod": "Bd", "fn": "Bk"},
            "TEST",
            1,
            self.settings,
            self.lettering,
            [],
        )
        self.assertEqual(len(shapes), 3)
        self.assertEqual(
            [report[layer]["text"] for layer in gen.LEGEND_LAYERS],
            ["A", "", "BD", "BK"],
        )
        self.assertIn("same as base legend; hidden", report["shift"]["action"])

        settings = copy.deepcopy(self.settings)
        settings["uppercase_letters"] = False
        _, report = gen.build_legends(
            labels,
            {"base": "a", "shift": "A", "mod": "Bd", "fn": "Bk"},
            "TEST",
            1,
            settings,
            self.lettering,
            [],
        )
        self.assertEqual(
            [report[layer]["text"] for layer in gen.LEGEND_LAYERS],
            ["a", "A", "Bd", "Bk"],
        )

    def test_uppercase_policy_covers_visible_text_but_not_icons(self):
        for text, expected in (
            ("Esc", "ESC"),
            ("Ctrl", "CTRL"),
            ("Fn", "FN"),
            ("Mod", "MOD"),
            ("Caps", "CAPS"),
            ("Bd", "BD"),
            ("Bk", "BK"),
            ("☀−", "☀−"),
        ):
            with self.subTest(text=text):
                _, report = gen.build_legends(
                    {"base": ("unused", "test", False)},
                    {"base": text},
                    "TEST",
                    1,
                    self.settings,
                    self.lettering,
                    [],
                )
                self.assertEqual(report["base"]["text"], expected)

    def test_all_derived_shift_punctuation_uses_upper_right_slot(self):
        decoder = gen.ActionDecoder(self.host)
        for code, expected in (
            (54, "<"),
            (55, ">"),
            (52, '"'),
            (47, "{"),
            (48, "}"),
            (45, "_"),
            (46, "+"),
            (56, "?"),
            (49, "|"),
            (51, ":"),
            (53, "~"),
        ):
            with self.subTest(code=code):
                shift_label = decoder.shifted(
                    {
                        "keyActionType": "keystroke",
                        "type": "basic",
                        "scancode": code,
                    }
                )
                _, report = gen.build_legends(
                    {"shift": shift_label},
                    {},
                    "TEST",
                    1,
                    self.settings,
                    self.lettering,
                    [],
                )
                self.assertEqual(report["shift"]["text"], expected)
                self.assertEqual(report["shift"]["slot"], "upper-right")
                self.assertEqual(set(report), set(gen.LEGEND_LAYERS))

    def test_fn_vector_symbols_render_without_fallback_fonts(self):
        lettering = gen.Lettering(gen.find_font(self.settings))
        for symbol in gen.FN_SYMBOLS.values():
            with self.subTest(symbol=symbol):
                shape, _ = lettering.fit(symbol, [-7, -7, 7, -2.5], 4.5)
                self.assertTrue(shape[0])
                self.assertTrue(shape[1])

    def test_four_printed_roles_fit_in_their_fixed_corners(self):
        labels = {
            "base": ("B", "test", False),
            "shift": ("<", "test", False),
            "mod": ("Ø", "test", False),
            "fn": ("Fn", "test", False),
        }
        shapes, report = gen.build_legends(
            labels, {}, "TEST", 1, self.settings, self.lettering, []
        )
        self.assertEqual(len(shapes), 4)
        self.assertEqual(
            {layer: report[layer]["slot"] for layer in gen.LEGEND_LAYERS},
            {
                "base": "upper-left",
                "shift": "upper-right",
                "mod": "lower-left",
                "fn": "lower-right",
            },
        )
        self.assertLess(shapes[0][2][2], 0)
        self.assertGreater(shapes[1][2][0], 0)
        self.assertLess(shapes[2][2][3], 0)
        self.assertLess(shapes[3][2][3], 0)

    def test_duplicate_slots_rejected(self):
        labels = {layer: (layer, "test", False) for layer in gen.LEGEND_LAYERS}
        with self.assertRaises(ValueError):
            gen.build_legends(
                labels,
                {"fn": {"slot": "upper-left"}},
                "TEST",
                1,
                self.settings,
                self.lettering,
                [],
            )

    def test_font_missing_glyph_is_not_silently_substituted(self):
        with self.assertRaises(ValueError):
            self.lettering.outlines("\U0010ffff")

    def test_homing_dimensions_and_front_position(self):
        settings = copy.deepcopy(self.settings)
        settings["homing_groove_position"] = "front"
        settings["geometry"].update(gen.HOMING_GROOVE_DEFAULTS)
        bounds = gen.homing_groove_bounds(settings)
        self.assertAlmostEqual(bounds[2] - bounds[0], 3.5)
        self.assertAlmostEqual(bounds[3] - bounds[1], 0.7)
        self.assertAlmostEqual(
            (bounds[1] + bounds[3]) / 2, -gen.typing_face_depth(settings) / 2 + 1.6
        )

    def test_centered_homing_groove_ignores_front_inset(self):
        settings = copy.deepcopy(self.settings)
        settings["homing_groove_position"] = "center"
        for inset in (0.2, 1.6, 8):
            settings["geometry"]["homing_groove_front_inset"] = inset
            bounds = gen.homing_groove_bounds(settings)
            self.assertAlmostEqual((bounds[0] + bounds[2]) / 2, 0)
            self.assertAlmostEqual((bounds[1] + bounds[3]) / 2, 0)
            self.assertAlmostEqual(
                bounds[2] - bounds[0], settings["geometry"]["homing_groove_length"]
            )
            self.assertAlmostEqual(
                bounds[3] - bounds[1], settings["geometry"]["homing_groove_width"]
            )
        settings["homing_groove_position"] = "other"
        with self.assertRaisesRegex(ValueError, "homing_groove_position"):
            gen.validate_settings(settings)

    def test_homing_key_list_and_dimensions_are_validated(self):
        for keys in (None, "L17", [17], ["L17", "L17"]):
            with self.subTest(keys=keys):
                settings = copy.deepcopy(self.settings)
                settings["homing_keys"] = keys
                with self.assertRaisesRegex(ValueError, "homing_keys"):
                    gen.validate_settings(settings)
        for name, value in (
            ("homing_groove_width", 4),
            ("homing_groove_depth", 1.2),
            ("homing_groove_front_inset", 0.2),
            ("homing_groove_front_inset", 16.6),
        ):
            with self.subTest(name=name, value=value):
                settings = copy.deepcopy(self.settings)
                settings["homing_keys"] = ["L17", "R16"]
                settings["homing_groove_position"] = "front"
                settings["geometry"].update(gen.HOMING_GROOVE_DEFAULTS)
                settings["geometry"][name] = value
                with self.assertRaises(ValueError):
                    gen.validate_settings(settings)

    def test_legacy_settings_without_homing_fields_remain_valid(self):
        settings = copy.deepcopy(self.settings)
        settings.pop("homing_keys", None)
        settings.pop("homing_groove_position", None)
        for name in gen.HOMING_GROOVE_DEFAULTS:
            settings["geometry"].pop(name, None)
        gen.validate_settings(settings)
        # Inactive default grooves must not reject a legacy thinner roof.
        settings["geometry"].update(roof=0.25, legend_depth=0.1, legend_backing=0.1)
        gen.validate_settings(settings)

    def test_wide_mounts_have_three_sockets_12_mm_apart(self):
        for key in ("L19", "R27", "R32"):
            with self.subTest(key=key):
                mount = self.layout["mount_overrides"][key]
                self.assertEqual(mount["switch_offset_mm"], [0, 0])
                self.assertEqual(mount["stabilizer_offsets_mm"], [[-12, 0], [12, 0]])
                self.assertIs(mount["verified"], True)


class ExampleConfigurationTests(GeometryDataTests):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # A stable public fixture keeps personal binding changes out of tests.
        cls.input_path = gen.HERE.parent / "UserConfiguration.example.json"
        cls.config = gen.load_json(cls.input_path)
        cls.result = gen.build(
            cls.config, cls.settings, cls.layout, {"keys": {}}, cls.lettering, cls.host
        )

    def test_navigation_cluster_follows_vim_direction_order(self):
        reports = {key["id"]: key for key in self.result[2]}
        for key_id, base, mod in (
            ("L11", "P", "↖"),
            ("L12", "Y", "↘"),
            ("L17", "U", "⇟"),
            ("L18", "I", "⇞"),
            ("L23", "J", "↓"),
            ("L24", "K", "↑"),
        ):
            with self.subTest(key=key_id):
                self.assertEqual(reports[key_id]["legends"]["base"]["text"], base)
                self.assertEqual(reports[key_id]["legends"]["mod"]["text"], mod)

    def test_actual_dvo_legends(self):
        caps, test_caps, reports, _, warnings = self.result
        keys = {k["id"]: k for k in reports}
        self.assertEqual(len(caps), 63)
        self.assertEqual(keys["L14"]["legends"]["mod"]["text"], "Å")
        self.assertEqual(keys["L15"]["legends"]["mod"]["text"], "Ø")
        self.assertEqual(keys["L16"]["legends"]["mod"]["text"], "Æ")
        self.assertEqual(keys["L13"]["legends"]["base"]["text"], "⎋\n⌃")
        self.assertTrue(
            all(set(key["legends"]) == set(gen.LEGEND_LAYERS) for key in reports)
        )
        self.assertTrue(all(c[8] for c in caps))
        self.assertTrue(
            all(
                not label["unresolved"]
                for k in reports
                for label in k["legends"].values()
            )
        )
        self.assertFalse(any("unresolved wide-key mount" in w for w in warnings))
        self.assertEqual(len(test_caps), 4)
        self.assertTrue(all(len(cap[9]) == 3 for cap in test_caps[1:]))

    def test_bicycle_uses_fn_corner_below_two_letters(self):
        cap, sample = self.result[1][0], self.result[3][0]
        self.assertEqual(cap[0], "TEST-BICYCLE")
        self.assertEqual(cap[4:6], [25, 0])
        self.assertEqual(
            [sample["legends"][layer]["text"] for layer in gen.LAYERS],
            ["B", "Ø", "\uf206"],
        )
        self.assertEqual(sample["legend_depth_mm"], 0.3)
        self.assertEqual(len(cap[9]), 3)
        x0, _, x1, y1 = cap[9][2][2]
        self.assertGreater(x0, 0)
        self.assertLess(y1, 0)
        self.assertLessEqual(sample["legends"]["fn"]["height_mm"], 4.5)
        self.assertGreater(sample["legends"]["fn"]["height_mm"], 3.0)
        self.assertEqual(sample["legends"]["shift"]["text"], "")

    def test_calibration_values_are_printed_in_fn_slot(self):
        test_caps, samples = self.result[1][1:], self.result[3][1:]
        self.assertEqual(
            [sample["legends"]["fn"]["text"] for sample in samples],
            ["SB", "BD", "BK"],
        )
        self.assertEqual(len({cap[0] for cap in test_caps}), 3)
        for cap, sample in zip(test_caps, samples):
            self.assertEqual(cap[0], sample["id"])
            self.assertEqual(cap[4:6], sample["center_xy_mm"])
            self.assertEqual(sample["legends"]["base"]["text"], "B")
            self.assertEqual(sample["legends"]["mod"]["text"], "Ø")
            self.assertEqual(sample["legends"]["base"]["height_mm"], 4.5)
            self.assertGreaterEqual(sample["legends"]["mod"]["height_mm"], 4.4)
            self.assertAlmostEqual(sample["legends"]["fn"]["height_mm"], 2.6)
            self.assertEqual(sample["socket_adjustment_mm"], 0)
            self.assertEqual(sample["legends"]["fn"]["slot"], "lower-right")
            self.assertLess(cap[9][2][2][3], 0)
        self.assertEqual(len({json.dumps(cap[9][2]) for cap in test_caps}), 3)
        self.assertEqual(
            [s["font_weight"] for s in samples], ["SemiBold", "Bold", "Black"]
        )
        self.assertTrue(all(s["legend_depth_mm"] == 0.3 for s in samples))
        self.assertEqual(len({json.dumps(cap[9][:2]) for cap in test_caps}), 3)

    def test_calibration_labels_follow_settings(self):
        settings = copy.deepcopy(self.settings)
        settings["test"]["font_weight_samples"]["Bold"] = "C"
        result = gen.build(
            self.config, settings, self.layout, {"keys": {}}, self.lettering, self.host
        )
        self.assertEqual(
            [sample["legends"]["fn"]["text"] for sample in result[3][1:]],
            ["SB", "C", "BK"],
        )

    def test_repeated_base_actions_and_empty_actions_are_hidden(self):
        reports = {r["id"]: r for r in self.result[2]}
        self.assertEqual(reports["L13"]["legends"]["mod"]["text"], "")
        self.assertEqual(reports["L08"]["legends"]["mod"]["text"], "")

    def test_repeated_mod_action_is_hidden_on_fn(self):
        config = self.repeated_function_key_fixture()
        reports = gen.build(
            config, self.settings, self.layout, {"keys": {}}, self.lettering, self.host
        )[2]
        key = next(r for r in reports if r["id"] == "L02")
        self.assertEqual(key["legends"]["mod"]["text"], "F2")
        self.assertEqual(key["legends"]["fn"]["text"], "")
        self.assertIn("same as mod; hidden", key["legends"]["fn"]["action"])

    def test_repeated_mod_action_can_be_shown_by_setting_or_override(self):
        config = self.repeated_function_key_fixture()
        settings = copy.deepcopy(self.settings)
        settings["hide_repeated_legends"] = False
        reports = gen.build(
            config, settings, self.layout, {"keys": {}}, self.lettering, self.host
        )[2]
        key = next(r for r in reports if r["id"] == "L02")
        self.assertEqual(key["legends"]["mod"]["text"], "F2")
        self.assertEqual(key["legends"]["fn"]["text"], "F2")
        reports = gen.build(
            config,
            self.settings,
            self.layout,
            {"keys": {"L02": {"fn": "F3"}}},
            self.lettering,
            self.host,
        )[2]
        key = next(r for r in reports if r["id"] == "L02")
        self.assertEqual(key["legends"]["fn"]["text"], "F3")

    def repeated_function_key_fixture(self):
        # Test duplicate-action behavior independently of the user's media bindings.
        config = copy.deepcopy(self.config)
        keymap = next(k for k in config["keymaps"] if k["abbreviation"] == "DVO")
        for name in ("mod", "fn"):
            layer = next(layer for layer in keymap["layers"] if layer["id"] == name)
            module = next(module for module in layer["modules"] if module["id"] == 1)
            module["keyActions"][2] = {
                "keyActionType": "keystroke",
                "type": "basic",
                "scancode": 59,
            }
        return config

    def test_configured_fn_words_become_symbols_and_ctrl_esc_are_separate(self):
        overrides = gen.load_json(gen.HERE / "legend_overrides.json")
        caps, _, reports, _, _ = gen.build(
            self.config,
            self.settings,
            self.layout,
            overrides,
            self.lettering,
            self.host,
        )
        keys = {key["id"]: key for key in reports}
        expected = {
            "L00": "⌨",
            "L01": "🔇",
            "L02": "🔉",
            "L03": "🔊",
            "L04": "⏮",
            "L05": "⏯",
            "L06": "⏭",
            "R00": "🔢",
            "R01": "↕🔒",
            "R02": "☀−",
            "R03": "☀+",
            "R04": "✉",
            "R05": "🖩",
        }
        for key_id, symbol in expected.items():
            self.assertEqual(keys[key_id]["legends"]["fn"]["text"], symbol)
        self.assertTrue(
            all(
                not any(c.isalpha() for c in key["legends"]["fn"]["text"])
                for key in reports
            )
        )
        self.assertEqual(keys["L13"]["legends"]["base"]["text"], "ESC")
        self.assertEqual(keys["L13"]["legends"]["base"]["slot"], "upper-left")
        self.assertEqual(keys["L13"]["legends"]["mod"]["text"], "CTRL")
        self.assertEqual(keys["L13"]["legends"]["mod"]["slot"], "lower-left")
        self.assertIn(
            "secondary role leftCtrl", keys["L13"]["legends"]["base"]["action"]
        )
        self.assertEqual(len(next(cap for cap in caps if cap[0] == "L13")[9]), 2)
        for layer in ("base", "mod"):
            self.assertAlmostEqual(keys["L13"]["legends"][layer]["height_mm"], 2.6)
        for key_id in ("R12", "R20"):
            self.assertEqual(keys[key_id]["legends"]["mod"]["text"], "")
            self.assertIn(
                "same as base legend; hidden", keys[key_id]["legends"]["mod"]["action"]
            )
        self.assertEqual(keys["L02"]["legends"]["mod"]["text"], "F2")
        self.assertAlmostEqual(keys["L02"]["legends"]["mod"]["height_mm"], 2.6)

    def test_native_keypad_multiply_legend_without_live_binding_assumption(self):
        config = copy.deepcopy(self.config)
        keymap = next(k for k in config["keymaps"] if k["abbreviation"] == "DVO")
        layer = next(layer for layer in keymap["layers"] if layer["id"] == "mod")
        module = next(module for module in layer["modules"] if module["id"] == 0)
        module["keyActions"][11] = {
            "keyActionType": "keystroke",
            "type": "basic",
            "scancode": 85,
        }
        reports = gen.build(
            config, self.settings, self.layout, {"keys": {}}, self.lettering, self.host
        )[2]
        legend = next(key for key in reports if key["id"] == "R11")["legends"]["mod"]
        self.assertEqual(legend["text"], "*")
        self.assertIn("usage 85; modifiers 0", legend["action"])
        self.assertGreater(legend["height_mm"], 3.5)

    def test_fn_symbol_override_remains_authoritative(self):
        overrides = {"keys": {"L02": {"fn": "Quieter"}}}
        reports = gen.build(
            self.config,
            self.settings,
            self.layout,
            overrides,
            self.lettering,
            self.host,
        )[2]
        self.assertEqual(
            next(k for k in reports if k["id"] == "L02")["legends"]["fn"]["text"],
            "QUIETER",
        )

    def test_distinct_actions_with_same_visible_symbol_are_deduplicated(self):
        config = copy.deepcopy(self.config)
        keymap = next(k for k in config["keymaps"] if k["abbreviation"] == "DVO")
        for layer, code in (("base", 4), ("mod", 40), ("fn", 88)):
            selected = next(l for l in keymap["layers"] if l["id"] == layer)
            module = next(m for m in selected["modules"] if m["id"] == 1)
            module["keyActions"][2] = {
                "keyActionType": "keystroke",
                "type": "basic",
                "scancode": code,
            }
        reports = gen.build(
            config, self.settings, self.layout, {"keys": {}}, self.lettering, self.host
        )[2]
        key = next(r for r in reports if r["id"] == "L02")
        self.assertEqual(key["legends"]["mod"]["text"], "↵")
        self.assertEqual(key["legends"]["fn"]["text"], "")
        self.assertIn("same as mod legend; hidden", key["legends"]["fn"]["action"])

    def test_override_can_hide_or_move_a_legend(self):
        overrides = {
            "keys": {"L14": {"mod": {"text": "å", "slot": "lower-left"}, "fn": None}}
        }
        reports = gen.build(
            self.config,
            self.settings,
            self.layout,
            overrides,
            self.lettering,
            self.host,
        )[2]
        key = next(k for k in reports if k["id"] == "L14")
        self.assertEqual(key["legends"]["mod"]["text"], "Å")
        self.assertEqual(key["legends"]["mod"]["slot"], "lower-left")
        self.assertEqual(key["legends"]["fn"]["text"], "")

    def test_unknown_override_key_rejected(self):
        with self.assertRaises(ValueError):
            gen.build(
                self.config,
                self.settings,
                self.layout,
                {"keys": {"L20": {}}},
                self.lettering,
                self.host,
            )

    def test_configured_space_key_is_completely_blank(self):
        overrides = gen.load_json(gen.HERE / "legend_overrides.json")
        caps, _, reports, _, _ = gen.build(
            self.config,
            self.settings,
            self.layout,
            overrides,
            self.lettering,
            self.host,
        )
        cap = next(cap for cap in caps if cap[0] == "R28")
        report = next(report for report in reports if report["id"] == "R28")
        self.assertEqual(cap[9], [])
        for layer in gen.LEGEND_LAYERS:
            self.assertEqual(report["legends"][layer]["text"], "")

    def test_configured_wheel_labels_hidden_and_altgr_uses_alt_symbol(self):
        overrides = gen.load_json(gen.HERE / "legend_overrides.json")
        caps, _, reports, _, _ = gen.build(
            self.config,
            self.settings,
            self.layout,
            overrides,
            self.lettering,
            self.host,
        )
        keys = {report["id"]: report for report in reports}
        for key_id in ("L23", "L24"):
            self.assertEqual(keys[key_id]["legends"]["fn"]["text"], "")
            self.assertIn("scroll", keys[key_id]["legends"]["fn"]["action"])
        self.assertEqual(keys["R30"]["legends"]["base"]["text"], "⌥")
        self.assertEqual(len(next(cap for cap in caps if cap[0] == "R30")[9]), 1)
        self.assertEqual(keys["L14"]["legends"]["mod"]["text"], "Å")
        self.assertEqual(keys["L15"]["legends"]["mod"]["text"], "Ø")
        self.assertEqual(keys["L16"]["legends"]["mod"]["text"], "Æ")

    def homing_fixture_settings(self):
        settings = copy.deepcopy(self.settings)
        settings["homing_keys"] = ["L17", "R16"]
        settings["homing_groove_position"] = "center"
        settings["geometry"].update(gen.HOMING_GROOVE_DEFAULTS)
        return settings

    def test_homing_preview_marks_only_index_caps_without_changing_legends(self):
        # Exercise the actual enlarged grooves, not the legacy-size fixture.
        settings = copy.deepcopy(self.settings)
        self.assertEqual(settings["homing_groove_position"], "center")
        geometry = settings["geometry"]
        self.assertEqual(
            [
                geometry[f"homing_groove_{dimension}"]
                for dimension in ("length", "width", "depth")
            ],
            [6.0, 1.6, 0.6],
        )
        self.assertAlmostEqual(geometry["roof"] - geometry["homing_groove_depth"], 0.6)
        result = gen.build(
            self.config, settings, self.layout, {"keys": {}}, self.lettering, self.host
        )
        disabled = copy.deepcopy(settings)
        disabled["homing_keys"] = []
        baseline = gen.build(
            self.config, disabled, self.layout, {"keys": {}}, self.lettering, self.host
        )
        self.assertEqual(result[0], baseline[0])
        image = ET.fromstring(gen.preview_svg(result[0], result[2], settings))
        markers = [
            node for node in image.iter() if node.get("class") == "homing-groove"
        ]
        self.assertEqual(len(markers), 2)
        for node in markers:
            self.assertAlmostEqual(
                float(node.get("y")), gen.homing_groove_bounds(settings)[1]
            )
            self.assertAlmostEqual(
                float(node.get("width")), geometry["homing_groove_length"]
            )
            self.assertAlmostEqual(
                float(node.get("height")), geometry["homing_groove_width"]
            )
        image = ET.fromstring(gen.preview_svg(baseline[0], baseline[2], disabled))
        self.assertFalse(
            [node for node in image.iter() if node.get("class") == "homing-groove"]
        )
        trial = ET.fromstring(gen.homing_preview_svg(result[0], result[2], settings))
        self.assertEqual(
            len(
                [node for node in trial.iter() if node.get("class") == "homing-groove"]
            ),
            2,
        )

    def test_unknown_homing_keys_and_oversized_grooves_are_rejected(self):
        settings = self.homing_fixture_settings()
        settings["homing_keys"] = ["L20"]
        with self.assertRaisesRegex(ValueError, "homing_keys"):
            gen.build(
                self.config,
                settings,
                self.layout,
                {"keys": {}},
                self.lettering,
                self.host,
            )
        settings = self.homing_fixture_settings()
        settings["geometry"]["homing_groove_length"] = 15
        with self.assertRaisesRegex(ValueError, "straight face width"):
            gen.build(
                self.config,
                settings,
                self.layout,
                {"keys": {}},
                self.lettering,
                self.host,
            )

    def test_homing_groove_cannot_overlap_a_legend_light_pocket(self):
        config = copy.deepcopy(self.config)
        keymap = next(k for k in config["keymaps"] if k["abbreviation"] == "DVO")
        layer = next(layer for layer in keymap["layers"] if layer["id"] == "fn")
        module = next(module for module in layer["modules"] if module["id"] == 1)
        module["keyActions"][17] = {
            "keyActionType": "keystroke",
            "type": "media",
            "scancode": 226,
        }
        settings = self.homing_fixture_settings()
        settings["homing_groove_position"] = "front"
        with self.assertRaisesRegex(ValueError, "homing groove overlaps"):
            gen.build(
                config,
                settings,
                self.layout,
                {"keys": {"L17": {"mod": None}}},
                self.lettering,
                self.host,
            )

    def test_centered_homing_groove_clears_all_four_corner_boxes(self):
        settings = self.homing_fixture_settings()
        bounds = gen.homing_groove_bounds(settings)
        margin = settings["geometry"]["light_pocket_margin"]
        for slot in gen.SLOTS:
            box = gen.slot_box(1, slot, settings)
            self.assertTrue(bounds[3] + margin < box[1] or bounds[1] - margin > box[3])
        caps, _, reports, _, _ = gen.build(
            self.config, settings, self.layout, {"keys": {}}, self.lettering, self.host
        )
        by_id = {cap[0]: cap for cap in caps}
        for key_id in ("L17", "R16"):
            self.assertTrue(by_id[key_id][9])
        report = next(key for key in reports if key["id"] == "R09")
        self.assertEqual(report["legends"]["base"]["text"], "C")
        self.assertEqual(report["legends"]["mod"]["text"], "8")
        base, mod = by_id["R09"][9]
        self.assertAlmostEqual(
            (base[2][0] + base[2][2]) / 2, (mod[2][0] + mod[2][2]) / 2, places=3
        )

    def test_generated_files_are_deterministic(self):
        with tempfile.TemporaryDirectory(dir=TEST_TMP) as directory:
            path = Path(directory)
            gen.write_outputs(path, self.input_path, self.settings, *self.result)
            first = {p.name: p.read_bytes() for p in path.iterdir()}
            gen.write_outputs(path, self.input_path, self.settings, *self.result)
            self.assertEqual(first, {p.name: p.read_bytes() for p in path.iterdir()})
            ET.parse(path / "layout.svg")
            ET.parse(path / "homing_map.svg")
            manifest = gen.load_json(path / "manifest.json")
            self.assertEqual(
                manifest["homing"]["keys"], self.settings.get("homing_keys", [])
            )
            self.assertEqual(
                manifest["homing"]["position"],
                self.settings.get("homing_groove_position", "front"),
            )
            self.assertEqual(
                json.loads((path / "manifest.json").read_text())["count"], 63
            )

    def test_missing_physical_action_fails(self):
        config = copy.deepcopy(self.config)
        dvo = next(k for k in config["keymaps"] if k["abbreviation"] == "DVO")
        layer = next(l for l in dvo["layers"] if l["id"] == "mod")
        layer["modules"] = []
        with self.assertRaisesRegex(ValueError, "Missing action"):
            gen.build(
                config,
                self.settings,
                self.layout,
                {"keys": {}},
                self.lettering,
                self.host,
            )

    def test_mount_guard_requires_boolean_verification(self):
        layout = copy.deepcopy(self.layout)
        mount = layout["mount_overrides"]["L19"]
        mount.update(
            switch_offset_mm=[0, 0], stabilizer_offsets_mm=[], verified="false"
        )
        result = gen.build(
            self.config, self.settings, layout, {"keys": {}}, self.lettering, self.host
        )
        self.assertFalse(next(cap for cap in result[0] if cap[0] == "L19")[8])
        mount["verified"] = True
        result = gen.build(
            self.config, self.settings, layout, {"keys": {}}, self.lettering, self.host
        )
        self.assertTrue(next(cap for cap in result[0] if cap[0] == "L19")[8])

    def test_plate_bounding_boxes_do_not_overlap(self):
        g = self.settings["geometry"]
        caps = self.result[0]
        for i, a in enumerate(caps):
            for b in caps[i + 1 :]:
                wa = g["bottom_width_1u"] + (a[1] - 1) * g["pitch"]
                wb = g["bottom_width_1u"] + (b[1] - 1) * g["pitch"]
                self.assertTrue(
                    abs(a[4] - b[4]) >= (wa + wb) / 2
                    or abs(a[5] - b[5]) >= g["bottom_width_1u"]
                )

    def test_manifest_plate_bounds_match_each_cap_footprint(self):
        geometry = self.settings["geometry"]
        caps = {cap[0]: cap for cap in self.result[0]}
        for report in self.result[2]:
            with self.subTest(key=report["id"]):
                cap = caps[report["id"]]
                x0, y0, x1, y1 = report["plate_bounds_mm"]
                width = geometry["bottom_width_1u"] + (cap[1] - 1) * geometry["pitch"]
                self.assertAlmostEqual(x1 - x0, width)
                self.assertAlmostEqual(y1 - y0, geometry["bottom_width_1u"])
                self.assertAlmostEqual((x0 + x1) / 2, cap[4])
                self.assertAlmostEqual((y0 + y1) / 2, cap[5])


class ExportFailureTests(unittest.TestCase):
    def test_second_material_failure_keeps_previous_export_pair(self):
        with tempfile.TemporaryDirectory(dir=TEST_TMP) as directory:
            folder = Path(directory)
            model = folder / "model.scad"
            model.write_text("// mock input")
            previous = {
                folder / name: b"previous export"
                for name in ("test-body.stl", "test-legends.stl", "test.3mf")
            }
            for path, content in previous.items():
                path.write_bytes(content)
            calls = []

            def render(command, **kwargs):
                calls.append(command)
                if len(calls) == 1:
                    # Enough binary STL for validation; never published.
                    output = Path(command[command.index("-o") + 1])
                    output.write_bytes(bytes(80) + struct.pack("<I", 1) + bytes(50))
                    return SimpleNamespace(returncode=0, stderr="")
                return SimpleNamespace(
                    returncode=1, stderr="ERROR: simulated second render failure\n"
                )

            with (
                mock.patch.object(export.shutil, "which", return_value="openscad"),
                mock.patch.object(export.subprocess, "run", side_effect=render),
                redirect_stderr(io.StringIO()) as captured,
                self.assertRaises(SystemExit) as stopped,
            ):
                export.main(["--model", str(model), "--output", str(folder)])
            self.assertEqual(stopped.exception.code, 1)
            self.assertIn("existing exports were not changed", captured.getvalue())
            self.assertEqual(len(calls), 2)
            for path, content in previous.items():
                self.assertEqual(path.read_bytes(), content)
            self.assertFalse(list(folder.glob(".export-*")))


class MeshTests(unittest.TestCase):
    """Check exported prototype files when present; not a replacement for a fit test."""

    def test_existing_meshes_and_3mf(self):
        folder = gen.HERE / "generated/meshes"
        files = list(folder.glob("*.stl"))
        if not files:
            self.skipTest("Run export.py to enable mesh checks")
        for path in files:
            with self.subTest(path=path.name):
                vertices, triangles = export.read_stl(path)
                self.assertGreater(len(triangles), 0)
                self.assertGreaterEqual(min(v[2] for v in vertices), -0.0001)
                edges = Counter()
                signed_volume = 0
                for a, b, c in triangles:
                    self.assertEqual(len({a, b, c}), 3, "Degenerate triangle")
                    for x, y in ((a, b), (b, c), (c, a)):
                        edges[tuple(sorted((x, y)))] += 1
                    p, q, r = vertices[a], vertices[b], vertices[c]
                    signed_volume += (
                        p[0] * (q[1] * r[2] - q[2] * r[1])
                        + p[1] * (q[2] * r[0] - q[0] * r[2])
                        + p[2] * (q[0] * r[1] - q[1] * r[0])
                    ) / 6
                self.assertTrue(
                    all(n == 2 for n in edges.values()), "Mesh has nonmanifold edges"
                )
                self.assertGreater(signed_volume, 0)
        for path in folder.glob("*.3mf"):
            with self.subTest(path=path.name), zipfile.ZipFile(path) as archive:
                model = ET.fromstring(archive.read("3D/3dmodel.model"))
                ns = {"m": export.CORE}
                objects = {
                    obj.get("id"): obj
                    for obj in model.findall("m:resources/m:object", ns)
                }
                items = model.findall("m:build/m:item", ns)
                self.assertTrue(items)
                for item in items:
                    assembly = objects[item.get("objectid")]
                    parts = assembly.findall("m:components/m:component", ns)
                    self.assertIn(len(parts), (1, 2))
                    roles = []
                    for part in parts:
                        mesh = objects[part.get("objectid")]
                        self.assertTrue(
                            mesh.findall("m:mesh/m:triangles/m:triangle", ns)
                        )
                        roles.append(mesh.get("pindex"))
                    self.assertIn("0", roles)
                    self.assertEqual(len(roles), len(set(roles)))
                    self.assertTrue(set(roles) <= {"0", "1"})


if __name__ == "__main__":
    unittest.main()
