#!/usr/bin/env python3
"""Convert a UHK export into font-independent OpenSCAD outlines and a legend proof."""

import argparse
import hashlib
import html
import json
import math
import os
from pathlib import Path
import subprocess
import sys

from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont

from fn_icons import FN_SYMBOLS, VECTOR_ICONS


HERE = Path(__file__).resolve().parent
LAYERS = ("base", "mod", "fn")
LEGEND_LAYERS = ("base", "shift", "mod", "fn")
LEGEND_SLOTS = dict(
    zip(LEGEND_LAYERS, ("upper-left", "upper-right", "lower-left", "lower-right"))
)
SLOTS = {"upper-left", "upper-right", "lower-left", "lower-right"}
BASIC = {
    40: "Enter",
    41: "Esc",
    42: "Bksp",
    43: "Tab",
    44: "Space",
    57: "Caps",
    70: "PrtSc",
    71: "ScrLk",
    72: "Pause",
    73: "Ins",
    74: "Home",
    75: "PgUp",
    76: "Del",
    77: "End",
    78: "PgDn",
    79: "→",
    80: "←",
    81: "↓",
    82: "↑",
    83: "Num",
    84: "/",
    85: "*",
    86: "-",
    87: "+",
    88: "Enter",
    99: ".",
    101: "Menu",
    103: "=",
}
BASIC.update({58 + i: f"F{i + 1}" for i in range(12)})
BASIC.update({89 + i: str(i + 1) for i in range(9)})
BASIC[98] = "0"
MEDIA = {
    111: "Bri+",
    112: "Bri−",
    181: "Next",
    182: "Prev",
    183: "Stop",
    205: "Play",
    226: "Mute",
    233: "Vol+",
    234: "Vol−",
    394: "Mail",
    402: "Calc",
}
SYSTEM = {129: "Power", 130: "☾", 131: "Wake"}
MOUSE = {
    "leftClick": "LMB",
    "rightClick": "RMB",
    "middleClick": "MMB",
    "scrollUp": "Wh↑",
    "scrollDown": "Wh↓",
    "scrollLeft": "Wh←",
    "scrollRight": "Wh→",
    "moveUp": "Ms↑",
    "moveDown": "Ms↓",
    "moveLeft": "Ms←",
    "moveRight": "Ms→",
}
MODIFIERS = [
    (1, "Ctrl"),
    (2, "Shift"),
    (4, "Alt"),
    (8, "Super"),
    (16, "RCtrl"),
    (32, "RShift"),
    (64, "AltGr"),
    (128, "RSuper"),
]
SECONDARY = {
    "leftCtrl": "Ctrl",
    "rightCtrl": "RCtrl",
    "leftShift": "Shift",
    "rightShift": "RShift",
    "leftAlt": "Alt",
    "rightAlt": "AltGr",
    "leftSuper": "Super",
    "rightSuper": "RSuper",
    "mod": "Mod",
    "fn": "Fn",
    "mouse": "Mouse",
    "fn2": "Fn2",
}
# Use pictograms on standalone keys, retaining text names inside shortcuts.
KEY_SYMBOLS = {
    "Esc": "⎋",
    "Enter": "↵",
    "Bksp": "⌫",
    "Tab": "⇥",
    "Space": "␣",
    "Menu": "☰",
    "Home": "↖",
    "End": "↘",
    "PgUp": "⇞",
    "PgDn": "⇟",
    "Del": "⌦",
    "PrtSc": "⎙",
    "Shift": "⇧",
    "RShift": "⇧",
    "Ctrl": "⌃",
    "RCtrl": "R⌃",
    "Alt": "⌥",
    "Super": "⊞",
    "RSuper": "R⊞",
}
BICYCLE_ICON = "\uf206"  # Nerd Fonts / Font Awesome bicycle
BRIGHTNESS_SYMBOLS = frozenset({"☀−", "☀+"})
SYMBOL_LABELS = (
    frozenset(KEY_SYMBOLS.values())
    | frozenset(FN_SYMBOLS.values())
    | {
        "/",
        "*",
        "−",
        "+",
        "→",
        "←",
        "↓",
        "↑",
        "☾",
        *BRIGHTNESS_SYMBOLS,
        BICYCLE_ICON,
    }
)
ARROW_ROTATIONS = {"→": (0, 1, -1, 0), "↓": (-1, 0, 0, -1), "←": (0, -1, 1, 0)}
DEAD_KEYS = {
    "dead_acute": "´",
    "dead_grave": "`",
    "dead_circumflex": "^",
    "dead_tilde": "~",
    "dead_diaeresis": "¨",
    "dead_abovering": "˚",
    "dead_cedilla": "¸",
    "dead_doubleacute": "˝",
    "dead_caron": "ˇ",
}


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


HOMING_GROOVE_DEFAULTS = {
    "homing_groove_length": 3.5,
    "homing_groove_width": 0.7,
    "homing_groove_depth": 0.3,
    "homing_groove_front_inset": 1.6,
}


def homing_parameters(settings):
    return {
        name: settings["geometry"].get(name, value)
        for name, value in HOMING_GROOVE_DEFAULTS.items()
    }


def typing_face_depth(settings):
    g = settings["geometry"]
    chamfer = g.get("face_chamfer", 1.0)
    return (
        g["top_width_1u"]
        + (g["bottom_width_1u"] - g["top_width_1u"]) * chamfer / g["height"]
        - 2 * chamfer
    )


def homing_groove_bounds(settings):
    params = homing_parameters(settings)
    length, width = params["homing_groove_length"], params["homing_groove_width"]
    cy = (
        0
        if settings.get("homing_groove_position", "front") == "center"
        else -typing_face_depth(settings) / 2 + params["homing_groove_front_inset"]
    )
    return [-length / 2, cy - width / 2, length / 2, cy + width / 2]


def homing_groove_svg(settings):
    x0, y0, x1, y1 = homing_groove_bounds(settings)
    return (
        f'<rect class="homing-groove" x="{x0}" y="{y0}" width="{x1 - x0}" '
        f'height="{y1 - y0}" rx="{(y1 - y0) / 2}" fill="#202326" '
        'stroke="#6b747b" stroke-width="0.12"/>'
    )


class ActionDecoder:
    def __init__(self, host, uppercase=True):
        self.host = host
        self.uppercase = uppercase

    def shifted(self, base_action):
        """Derive printable Shift+Base output; never invent a firmware layer or chord."""
        empty = ("", "Shift: no printable Base variant", False)
        if (
            base_action.get("keyActionType") != "keystroke"
            or base_action.get("type", "basic") != "basic"
        ):
            return empty
        code = base_action.get("scancode")
        mask = base_action.get("modifierMask", 0)
        if (
            code in BASIC
            or str(code) not in self.host["keys"]
            or not isinstance(mask, int)
            or not 0 <= mask <= 255
            or mask & (1 | 4 | 8 | 16 | 128)
        ):
            return empty
        shifted_action = dict(base_action)
        # Modifier masks are ORed: an explicitly shifted base does not shift twice.
        shifted_action["modifierMask"] = mask | 2
        shifted_action.pop("secondaryRoleAction", None)
        text, detail, unknown = self.decode(shifted_action)
        return text, "Shift + Base: " + detail, unknown

    def decode(self, action):
        """Return (display label, semantic detail, unresolved). No action is guessed."""
        kind = action.get("keyActionType", "none")
        if kind == "none":
            return "", "No action / firmware layer fallback", False
        if kind == "switchLayer":
            layer = action.get("layer", "?")
            label = {"mod": "Mod", "fn": "Fn", "fn2": "Fn2"}.get(layer, layer)
            mode = action.get("switchLayerMode", "?")
            if mode not in ("hold", "toggle", "holdAndDoubleTapToggle"):
                return "?", f"Unknown layer switch mode: {mode}", True
            if mode == "toggle":
                label += "↔"
            return label, f"Layer {layer}: {mode}", False
        if kind == "switchKeymap":
            label = action.get("keymapAbbreviation", "?")
            return label, f"Switch keymap to {label}", label == "?"
        if kind == "mouse":
            name = action.get("mouseAction", "?")
            return MOUSE.get(name, "?"), f"Mouse: {name}", name not in MOUSE
        if kind != "keystroke":
            return "?", f"Unsupported action: {kind}", True

        subtype = action.get("type", "basic")
        code = action.get("scancode")
        mask = action.get("modifierMask", 0)
        if not isinstance(mask, int) or mask < 0 or mask > 255:
            return "?", f"Invalid modifier mask: {mask}", True
        unknown = False
        if subtype in ("media", "system"):
            table = MEDIA if subtype == "media" else SYSTEM
            label = table.get(code, "?")
            unknown = code not in table
            if mask:
                label = "+".join(
                    [name for bit, name in MODIFIERS if mask & bit] + [label]
                )
            detail = f"HID {subtype} usage {code}; modifiers {mask}"
        elif subtype == "basic":
            if code is None or code == 0:
                label = "+".join(
                    KEY_SYMBOLS.get(name, name) for bit, name in MODIFIERS if mask & bit
                )
                return label, f"Modifier mask {mask}", not bool(label)
            # Ctrl, Left Alt, and Super are shortcuts, not text transformations.
            chord = bool(mask & (1 | 4 | 8 | 16 | 128))
            if code in BASIC:
                label = BASIC[code]
                prefix = [name for bit, name in MODIFIERS if mask & bit]
                if prefix:
                    chord_text = "+".join(prefix + [label])
                    label = (
                        "+".join(prefix) + "+\n" + label
                        if len(chord_text) > 8
                        else chord_text
                    )
                else:
                    label = KEY_SYMBOLS.get(label, label)
                detail = f"HID keyboard usage {code}; modifiers {mask}"
            else:
                level = (1 if mask & (2 | 32) else 0) + (2 if mask & 64 else 0)
                # Show modifiers explicitly on shortcuts; don't lose Ctrl to a control character.
                entry = self.host["keys"].get(str(code), [None] * 4)[
                    0 if chord else level
                ]
                if entry is None:
                    label, detail, unknown = (
                        "?",
                        f"Unmapped HID keyboard usage {code}",
                        True,
                    )
                else:
                    sym = entry["keysym"]
                    label = entry["text"]
                    if sym.startswith("dead_"):
                        label = "dead\n" + DEAD_KEYS.get(sym, sym.removeprefix("dead_"))
                    elif not label or any(ord(c) < 32 for c in label):
                        label, unknown = "?", True
                    if self.uppercase and label.isalpha():
                        label = label.upper()
                    if chord:
                        label = "+".join(
                            [name for bit, name in MODIFIERS if mask & bit] + [label]
                        )
                    detail = f"HID keyboard usage {code}; modifiers {mask}; XKB {sym}"
        else:
            return "?", f"Unknown keystroke type: {subtype}", True

        secondary = action.get("secondaryRoleAction")
        if secondary:
            role = SECONDARY.get(secondary)
            if role is None:
                role, unknown = "?", True
            label += "\n" + KEY_SYMBOLS.get(role, role)
            detail += f"; secondary role {secondary}"
        return label, detail, unknown


class OutlinePen(BasePen):
    """Flatten TrueType curves into polygons; outlines work without fonts in OpenSCAD."""

    def __init__(self, glyphset):
        super().__init__(glyphset)
        self.contours = []
        self.current = []

    def _moveTo(self, point):
        if self.current:
            self._closePath()
        self.current = [point]

    def _lineTo(self, point):
        self.current.append(point)

    def _qCurveToOne(self, control, end):
        start = self._getCurrentPoint()
        for i in range(1, 9):
            t, u = i / 8, 1 - i / 8
            self.current.append(
                tuple(
                    u * u * start[j] + 2 * u * t * control[j] + t * t * end[j]
                    for j in (0, 1)
                )
            )

    def _curveToOne(self, c1, c2, end):
        start = self._getCurrentPoint()
        for i in range(1, 13):
            t, u = i / 12, 1 - i / 12
            self.current.append(
                tuple(
                    u**3 * start[j]
                    + 3 * u * u * t * c1[j]
                    + 3 * u * t * t * c2[j]
                    + t**3 * end[j]
                    for j in (0, 1)
                )
            )

    def _closePath(self):
        if len(self.current) > 2:
            if self.current[-1] == self.current[0]:
                self.current.pop()
            self.contours.append(self.current)
        self.current = []

    def _endPath(self):
        self._closePath()


class Lettering:
    def __init__(
        self,
        font_path,
        fallback_path=None,
        o_slash_path=None,
        secondary_fallback_path=None,
    ):
        self.font = TTFont(font_path)
        self.glyphs = self.font.getGlyphSet()
        self.cmap = self.font.getBestCmap()
        self.metrics = self.font["hmtx"].metrics
        self.fallbacks = [
            TTFont(path) for path in (fallback_path, secondary_fallback_path) if path
        ]
        self.cache = {}
        self.o_slash = Lettering(o_slash_path) if o_slash_path else None
        reference = [p for contour in self.outlines("H") for p in contour]
        self.reference_y = (min(p[1] for p in reference), max(p[1] for p in reference))

    def outlines(self, text):
        if text in self.cache:
            return self.cache[text]
        if text in VECTOR_ICONS:
            units = self.font["head"].unitsPerEm
            contours = [
                [(x * units, y * units) for x, y in path] for path in VECTOR_ICONS[text]
            ]
            self.cache[text] = contours
            return contours
        if text in ARROW_ROTATIONS:
            # One canonical glyph keeps all directions identical in design.
            a, b, c, d = ARROW_ROTATIONS[text]
            contours = [
                [(a * x + b * y, c * x + d * y) for x, y in path]
                for path in self.outlines("↑")
            ]
            self.cache[text] = contours
            return contours
        contours, cursor = [], 0
        for character in text:
            # Match the primary font's cap height when substituting the heavier Ø.
            if character in "Øø" and self.o_slash:
                alternate = self.o_slash
                scale = (self.reference_y[1] - self.reference_y[0]) / (
                    alternate.reference_y[1] - alternate.reference_y[0]
                )
                contours.extend(
                    [(x * scale + cursor, y * scale) for x, y in path]
                    for path in alternate.outlines(character)
                )
                cursor += alternate.metrics[alternate.cmap[ord(character)]][0] * scale
                continue
            cmap, glyphs, metrics, units = self.cmap, self.glyphs, self.metrics, 1
            if ord(character) not in cmap:
                for fallback in self.fallbacks:
                    candidate = fallback.getBestCmap()
                    if ord(character) in candidate:
                        cmap, glyphs, metrics = (
                            candidate,
                            fallback.getGlyphSet(),
                            fallback["hmtx"].metrics,
                        )
                        units = (
                            self.font["head"].unitsPerEm / fallback["head"].unitsPerEm
                        )
                        break
            if ord(character) not in cmap:
                raise ValueError(f"Font has no glyph for {character!r} in {text!r}")
            name = cmap[ord(character)]
            pen = OutlinePen(glyphs)
            glyphs[name].draw(pen)
            contours.extend(
                [
                    [(x * units + cursor, y * units) for x, y in path]
                    for path in pen.contours
                ]
            )
            cursor += metrics[name][0] * units
        self.cache[text] = contours
        return contours

    def fit(self, text, slot, height, *, multi_character_height=None, align="center"):
        """Uniform scaling only: never stretch glyphs or clip them to a slot."""
        if align not in ("left", "center", "right"):
            raise ValueError(f"Unknown legend alignment: {align}")
        lines = text.splitlines()
        if len(lines) > 2:
            raise ValueError(f"At most two lines per legend are supported: {text!r}")
        xmin, ymin, xmax, ymax = slot
        line_height = min(
            height, (ymax - ymin - 0.35 * (len(lines) - 1)) / max(1, len(lines))
        )
        points, paths, heights = [], [], []
        for i, line in enumerate(lines):
            target_height = line_height
            if (
                multi_character_height is not None
                and len(line) > 1
                and line not in SYMBOL_LABELS
            ):
                target_height = min(line_height, multi_character_height)
            contours = self.outlines(line)
            if not contours:
                continue
            flat = [p for contour in contours for p in contour]
            x0, y0 = min(p[0] for p in flat), min(p[1] for p in flat)
            x1, y1 = max(p[0] for p in flat), max(p[1] for p in flat)
            # Cap-height typography: a period stays a dot, not a full-height square.
            reference_height = self.reference_y[1] - self.reference_y[0]
            if line in SYMBOL_LABELS:
                reference_height = y1 - y0
            if line in ("↑", "↓", "←", "→"):
                # Use the same scale after rotation, not equal glyph heights.
                reference_height = max(x1 - x0, y1 - y0)
            scale = min(
                (xmax - xmin) / (x1 - x0),
                target_height / reference_height,
                target_height / (y1 - y0),
            )
            cx = (xmin + xmax) / 2
            if align == "left":
                cx = xmin + (x1 - x0) * scale / 2
            elif align == "right":
                cx = xmax - (x1 - x0) * scale / 2
            cy = (ymin + ymax) / 2 + ((len(lines) - 1) / 2 - i) * (line_height + 0.35)
            origin_y = cy - sum(self.reference_y) / 2 * scale
            origin_y = max(
                cy - target_height / 2 - y0 * scale,
                min(origin_y, cy + target_height / 2 - y1 * scale),
            )
            if line in SYMBOL_LABELS:
                origin_y = cy - (y0 + y1) / 2 * scale
            heights.append((y1 - y0) * scale)
            for contour in contours:
                path = []
                for x, y in contour:
                    point = [
                        round(cx + (x - (x0 + x1) / 2) * scale, 4),
                        round(origin_y + y * scale, 4),
                    ]
                    # Rounding can collapse short edges. Avoid invalid polygon duplicates.
                    if not path or points[path[-1]] != point:
                        path.append(len(points))
                        points.append(point)
                if len(path) > 2:
                    paths.append(path)
        if not points:
            return None, []
        bbox = [
            min(p[0] for p in points),
            min(p[1] for p in points),
            max(p[0] for p in points),
            max(p[1] for p in points),
        ]
        return [points, paths, bbox], heights


def find_font(settings, explicit=None):
    if explicit or settings.get("font_file"):
        path = Path(explicit or settings["font_file"]).expanduser()
        if not path.is_absolute():
            path = HERE / path
    else:
        try:
            result = subprocess.run(
                ["fc-match", "-f", "%{file}", settings["font"]],
                capture_output=True,
                text=True,
                check=True,
            )
            path = Path(result.stdout)
        except (OSError, subprocess.CalledProcessError) as error:
            raise ValueError(
                "Set font_file in settings.json or use --font-file (TTF/OTF)"
            ) from error
    if not path.is_file():
        raise ValueError(f"Font not found: {path}")
    return path


def find_fallback_font(settings):
    if not settings.get("fallback_font_file") and not settings.get("fallback_font"):
        return None
    return find_font(
        {
            "font_file": settings.get("fallback_font_file"),
            "font": settings.get("fallback_font"),
        }
    )


def find_o_slash_font(settings):
    path = settings.get("o_slash_font_file")
    return find_font(settings, path) if path else None


def configured_lettering(settings, font_path):
    secondary = settings.get("secondary_fallback_font")
    return Lettering(
        font_path,
        find_fallback_font(settings),
        find_o_slash_font(settings),
        find_font({"font": secondary}) if secondary else None,
    )


def physical_keys(layout):
    keys, seen = [], set()
    for row in layout["rows"]:
        x = row["start_u"]
        for index, width in row["keys"]:
            module = row["module"]
            key_id = f"{'R' if module == 0 else 'L'}{index:02}"
            if key_id in seen:
                raise ValueError(f"Duplicate physical key {key_id}")
            if module not in (0, 1) or width <= 0:
                raise ValueError(f"Invalid physical key {key_id}")
            seen.add(key_id)
            keys.append(
                {
                    "id": key_id,
                    "module": module,
                    "index": index,
                    "width_u": width,
                    "x_u": x + width / 2,
                    "row": row["row"],
                }
            )
            x += width
    return keys


def validate_settings(settings):
    if settings["layers"] != list(LAYERS):
        raise ValueError(
            "UHK source layers must be base, mod, fn; Shift legends are derived from Base"
        )
    g = settings["geometry"]
    for name, value in g.items():
        if (
            not isinstance(value, (int, float))
            or not math.isfinite(value)
            or value <= 0
        ):
            raise ValueError(f"geometry.{name} must be a positive finite number")
    backing = g.get("legend_backing", 0)
    if (
        not g["legend_depth"] + backing
        <= g["roof"]
        < g["height"] - g["stem_socket_depth"]
    ):
        raise ValueError(
            "Need legend_depth + legend_backing <= roof < height - stem_socket_depth"
        )
    if not g["stem_socket_bar"] < g["stem_socket_span"] < g["stem_outer_diameter"]:
        raise ValueError("Stem must enclose the MX cross socket")
    if g["stem_socket_span"] + 2 * g["stem_leadin"] >= g["stem_outer_diameter"]:
        raise ValueError("Stem lead-in leaves no boss wall")
    if not 2 * g["wall"] < g["top_width_1u"] < g["bottom_width_1u"] < g["pitch"]:
        raise ValueError("Need 2*wall < top_width_1u < bottom_width_1u < pitch")
    if "face_chamfer" in g and g["face_chamfer"] > g["corner_radius"]:
        raise ValueError("face_chamfer must not exceed corner_radius")
    homing_keys = settings.get("homing_keys", [])
    homing_position = settings.get("homing_groove_position", "front")
    if homing_position not in ("center", "front"):
        raise ValueError("homing_groove_position must be center or front")
    if (
        not isinstance(homing_keys, list)
        or any(not isinstance(key, str) for key in homing_keys)
        or len(set(homing_keys)) != len(homing_keys)
    ):
        raise ValueError(
            "homing_keys must be a list of distinct physical key IDs; use [] to disable"
        )
    if homing_keys:
        params = homing_parameters(settings)
        length, width, depth, inset = (params[name] for name in HOMING_GROOVE_DEFAULTS)
        if not 0 < width <= length:
            raise ValueError("Homing groove needs 0 < width <= length")
        if not 0 < depth < g["roof"]:
            raise ValueError(
                "Homing groove depth must be positive and less than the roof thickness"
            )
        if width >= typing_face_depth(settings):
            raise ValueError("Homing groove width must remain inside the face")
        if (
            homing_position == "front"
            and not width / 2 < inset < typing_face_depth(settings) - width / 2
        ):
            raise ValueError(
                "Homing groove must remain inside the front/back face edges"
            )
    style = settings["legend_style"]
    if "multi_character_height" in style:
        multi_character_height = style["multi_character_height"]
        if (
            isinstance(multi_character_height, bool)
            or not isinstance(multi_character_height, (int, float))
            or not math.isfinite(multi_character_height)
            or multi_character_height <= 0
        ):
            raise ValueError(
                "legend_style.multi_character_height must be a positive finite number"
            )
    symbol_height = style.get("symbol_height", style["primary_height"])
    if (
        not isinstance(symbol_height, (int, float))
        or not math.isfinite(symbol_height)
        or symbol_height <= 0
    ):
        raise ValueError("legend_style.symbol_height must be a positive finite number")
    if set(style["slots"]) != set(LEGEND_LAYERS) or any(
        v not in SLOTS for v in style["slots"].values()
    ):
        raise ValueError("Base, Shift, Mod and Fn must each have a valid legend slot")
    if len(set(style["slots"].values())) != 4:
        raise ValueError("Global legend slots must be distinct")
    if (
        settings["plate"]["width"] <= g["bottom_width_1u"]
        or settings["plate"]["gap"] <= 0
    ):
        raise ValueError("Plate width/gap are invalid")
    samples = settings["test"]["font_weight_samples"]
    if (
        not isinstance(samples, dict)
        or len(samples) != 3
        or not all(isinstance(label, str) and label for label in samples.values())
        or len(set(samples.values())) != 3
    ):
        raise ValueError("The test plate requires three labeled font weights")


def slot_box(width, slot, settings, *, full_lower_row=False):
    g, style = settings["geometry"], settings["legend_style"]
    top_width = g["top_width_1u"] + (width - 1) * g["pitch"]
    edge = style["edge_margin"]
    half_gap = style["column_gap"] / 2
    left = [-top_width / 2 + edge, -half_gap]
    right = [half_gap, top_width / 2 - edge]
    outer_y = g["top_width_1u"] / 2 - edge
    target_height = max(
        style["primary_height"],
        style["secondary_height"],
        style.get("symbol_height", 0),
    )
    inner_y = max(0, outer_y - target_height)
    x0, x1 = left if slot.endswith("left") else right
    # Keep the legacy keyword accepted, but every legend now owns one corner.
    ymin, ymax = (
        (inner_y, outer_y) if slot.startswith("upper") else (-outer_y, -inner_y)
    )
    return [x0, ymin, x1, ymax]


def build_legends(labels, overrides, key_id, width, settings, lettering, warnings):
    shapes, report, used_slots = [], {}, set()
    for layer in LEGEND_LAYERS:
        text, detail, unknown = labels.get(layer, ("", f"No {layer} legend", False))
        slot = settings["legend_style"]["slots"][layer]
        if layer in overrides:
            override = overrides[layer]
            if isinstance(override, dict):
                text, slot = override.get("text", text), override.get("slot", slot)
            else:
                text = override
            unknown = (
                False  # Explicit user override resolves an otherwise unknown action.
            )
        if text is None:
            text = ""
        if not isinstance(text, str) or slot not in SLOTS:
            raise ValueError(f"Invalid {key_id}/{layer} legend override")
        if settings["uppercase_letters"]:
            text = text.upper()
        report[layer] = {
            "text": text,
            "slot": slot,
            "action": detail,
            "unresolved": unknown,
        }
        if settings["hide_repeated_legends"] and text:
            previous = next(
                (
                    name
                    for name in LEGEND_LAYERS[: LEGEND_LAYERS.index(layer)]
                    if report[name]["text"] == text
                ),
                None,
            )
            if previous is not None:
                report[layer]["text"] = ""
                report[layer]["action"] += f" (same as {previous} legend; hidden)"
                continue
        if not text:
            continue
        if slot in used_slots:
            raise ValueError(f"{key_id}: two visible legends occupy {slot}")
        used_slots.add(slot)

    for layer, legend in report.items():
        text, slot = legend["text"], legend["slot"]
        if not text:
            continue
        height = settings["legend_style"][
            "primary_height" if layer == "base" else "secondary_height"
        ]
        if all(line in SYMBOL_LABELS for line in text.splitlines()):
            height = max(height, settings["legend_style"].get("symbol_height", height))
        box = slot_box(width, slot, settings)
        shape, heights = lettering.fit(
            text,
            box,
            height,
            multi_character_height=settings["legend_style"].get(
                "multi_character_height"
            ),
            align="center",
        )
        if shape:
            shapes.append(shape)
            report[layer]["height_mm"] = round(min(heights), 3)
            if (
                any(c.isalnum() for c in text)
                and min(heights) < settings["legend_style"]["minimum_height"]
            ):
                warnings.append(
                    f"{key_id}/{layer}: text is only {min(heights):.2f} mm tall; consider an abbreviation"
                )
        if legend["unresolved"]:
            warnings.append(
                f"{key_id}/{layer}: {legend['action']}; supply a legend override"
            )
    return shapes, report


def action_signature(action):
    return {k: v for k, v in action.items() if k not in ("r", "g", "b")}


def build(config, settings, layout, overrides, lettering, host):
    maps = [k for k in config["keymaps"] if k["abbreviation"] == settings["keymap"]]
    if len(maps) != 1:
        raise ValueError(f"Expected exactly one {settings['keymap']} keymap")
    keymap = maps[0]
    layers = {
        l["id"]: {m["id"]: m["keyActions"] for m in l["modules"]}
        for l in keymap["layers"]
    }
    if any(layer not in layers for layer in LAYERS):
        raise ValueError("Selected map must contain base, mod and fn layers")
    keys, warnings, caps, reports = physical_keys(layout), [], [], []
    valid_ids = {k["id"] for k in keys}
    if set(overrides["keys"]) - valid_ids:
        raise ValueError(
            f"Unknown physical IDs in legend overrides: {set(overrides['keys']) - valid_ids}"
        )
    if set(layout["mount_overrides"]) - valid_ids:
        raise ValueError("Unknown physical ID in mount_overrides")
    homing_keys = settings.get("homing_keys", [])
    if set(homing_keys) - valid_ids:
        raise ValueError(
            f"Unknown physical IDs in homing_keys: {set(homing_keys) - valid_ids}"
        )
    decoder = ActionDecoder(host, settings["uppercase_letters"])
    g = settings["geometry"]
    x = y = 0
    for key in keys:
        key_id = key["id"]
        labels, actions = {}, {}
        for layer in LAYERS:
            try:
                action = layers[layer][key["module"]][key["index"]]
            except (KeyError, IndexError) as error:
                raise ValueError(f"Missing action for {key_id}/{layer}") from error
            actions[layer] = action
            labels[layer] = decoder.decode(action)
            if layer == "fn":
                text, detail, unknown = labels[layer]
                labels[layer] = (FN_SYMBOLS.get(text, text), detail, unknown)
            if layer != "base" and settings["hide_repeated_legends"]:
                repeated_layer = next(
                    (
                        previous
                        for previous in LAYERS[: LAYERS.index(layer)]
                        if action_signature(action)
                        == action_signature(actions[previous])
                    ),
                    None,
                )
                if repeated_layer is not None:
                    labels[layer] = (
                        "",
                        labels[layer][1] + f" (same as {repeated_layer}; hidden)",
                        labels[layer][2],
                    )
        labels["shift"] = decoder.shifted(actions["base"])
        shapes, legends = build_legends(
            labels,
            overrides["keys"].get(key_id, {}),
            key_id,
            key["width_u"],
            settings,
            lettering,
            warnings,
        )
        if key_id in homing_keys:
            top_width = typing_face_depth(settings) + (key["width_u"] - 1) * g["pitch"]
            face_radius = g["corner_radius"] - g.get("face_chamfer", 1.0)
            if (
                homing_parameters(settings)["homing_groove_length"]
                > top_width - 2 * face_radius
            ):
                raise ValueError(
                    f"{key_id}: homing groove exceeds the straight face width"
                )
            x0, y0, x1, y1 = homing_groove_bounds(settings)
            margin = g["light_pocket_margin"]
            for shape in shapes:
                bx0, by0, bx1, by1 = shape[2]
                if (
                    x0 < bx1 + margin
                    and x1 > bx0 - margin
                    and y0 < by1 + margin
                    and y1 > by0 - margin
                ):
                    raise ValueError(
                        f"{key_id}: homing groove overlaps a legend/light pocket; move the groove or change the legend"
                    )
        width = g["bottom_width_1u"] + (key["width_u"] - 1) * g["pitch"]
        if x + width > settings["plate"]["width"]:
            x, y = 0, y + g["bottom_width_1u"] + settings["plate"]["gap"]
        mount = layout["mount_overrides"].get(key_id)
        offset, stabs, ready = [0, 0], [], key["width_u"] < 2
        if mount is not None:
            offset = mount.get("switch_offset_mm")
            stabs = mount.get("stabilizer_offsets_mm")
            ready = (
                mount.get("verified") is True
                and offset is not None
                and stabs is not None
            )
            offset, stabs = offset or [0, 0], stabs or []
        for point in [offset] + stabs:
            if len(point) != 2 or any(
                not isinstance(n, (int, float)) or not math.isfinite(n) for n in point
            ):
                raise ValueError(f"{key_id}: invalid mount coordinate")
            if abs(point[0]) + g["stem_outer_diameter"] / 2 >= width / 2 - g["wall"]:
                raise ValueError(f"{key_id}: mount exceeds the shell's inner width")
            if (
                abs(point[1]) + g["stem_outer_diameter"] / 2
                >= g["bottom_width_1u"] / 2 - g["wall"]
            ):
                raise ValueError(f"{key_id}: mount exceeds the shell's inner depth")
        if not ready:
            warnings.append(f"{key_id}: unresolved wide-key mount; mesh export guarded")
        cap = [
            key_id,
            key["width_u"],
            key["x_u"] * g["pitch"],
            -key["row"] * g["pitch"],
            x + width / 2,
            y + g["bottom_width_1u"] / 2,
            offset,
            stabs,
            ready,
            shapes,
        ]
        caps.append(cap)
        reports.append(
            {
                **key,
                "legends": legends,
                "mount_status": "assumed-centered"
                if mount is None and ready
                else "specified"
                if ready
                else "unresolved",
                "switch_offset_mm": offset,
                "stabilizer_offsets_mm": stabs,
                "plate_center_mm": cap[4:6],
                "plate_bounds_mm": [x, y, x + width, y + g["bottom_width_1u"]],
            }
        )
        x += width + settings["plate"]["gap"]
    bicycle_labels = {
        layer: (text, "Synthetic bicycle test", False)
        for layer, text in zip(LAYERS, ("B", "Ø", BICYCLE_ICON))
    }
    shapes, legends = build_legends(
        bicycle_labels, {}, "TEST-BICYCLE", 1, settings, lettering, warnings
    )
    test_caps = [["TEST-BICYCLE", 1, 0, 0, 25, 0, [0, 0], [], True, shapes]]
    test_reports = [
        {
            "id": "TEST-BICYCLE",
            "kind": "bicycle",
            "center_xy_mm": [25, 0],
            "legends": legends,
            "legend_depth_mm": g["legend_depth"],
            "socket_adjustment_mm": 0,
        }
    ]
    # Keep B/Ø and a lower-right weight label on the comparison row.
    weights = settings["test"]["font_weight_samples"]
    family = settings["font"].split(":", 1)[0]
    paths = {
        weight: find_font({"font": f"{family}:style={weight}"}) for weight in weights
    }
    if len({path.resolve() for path in paths.values()}) != len(weights):
        raise ValueError(f"Install the distinct {family} weights: {', '.join(weights)}")
    for i, (weight, text) in enumerate(weights.items()):
        key_id = f"TEST-WEIGHT-{i}"
        sample_font = configured_lettering(settings, paths[weight])
        labels = {
            layer: (label, "Synthetic font-weight test", False)
            for layer, label in zip(LAYERS, ("B", "Ø", text))
        }
        shapes, legends = build_legends(
            labels, {}, key_id, 1, settings, sample_font, warnings
        )
        x, y = i * 25, 25
        test_caps.append([key_id, 1, 0, 0, x, y, [0, 0], [], True, shapes])
        test_reports.append(
            {
                "id": key_id,
                "kind": "weight",
                "font_weight": weight,
                "center_xy_mm": [x, y],
                "legends": legends,
                "legend_depth_mm": g["legend_depth"],
                "socket_adjustment_mm": 0,
            }
        )
    return caps, test_caps, reports, test_reports, warnings


def number(value):
    return f"{value:.4f}".rstrip("0").rstrip(".") if value else "0"


def svg_path(shape):
    points, paths = shape[:2]
    return " ".join(
        "M "
        + " L ".join(f"{number(points[i][0])},{number(points[i][1])}" for i in path)
        + " Z"
        for path in paths
    )


def preview_svg(caps, reports, settings):
    g = settings["geometry"]
    width = (
        max(
            cap[2] + (g["top_width_1u"] + (cap[1] - 1) * g["pitch"]) / 2 for cap in caps
        )
        + 4
    )
    height = 4 * g["pitch"] + g["pitch"] + 6
    pieces = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.2f}mm" height="{height:.2f}mm" '
        f'viewBox="-3 -13 {width:.2f} {height:.2f}" role="img" aria-label="Dvorak keycap legend proof">',
        '<rect x="-3" y="-13" width="100%" height="100%" fill="#292d32"/>',
    ]
    for cap, report in zip(caps, reports):
        w = g["top_width_1u"] + (cap[1] - 1) * g["pitch"]
        title = (
            cap[0]
            + ": "
            + "; ".join(
                f"{layer}={v['text'] or '—'}" for layer, v in report["legends"].items()
            )
        )
        pieces.append(
            f'<g transform="translate({cap[2]:.4f},{-cap[3]:.4f}) scale(1,-1)"><title>{html.escape(title)}</title>'
        )
        pieces.append(
            f'<rect x="{-w / 2}" y="{-g["top_width_1u"] / 2}" width="{w}" '
            f'height="{g["top_width_1u"]}" rx="{g["corner_radius"]}" fill="#101214" '
            f'stroke="{"#e9a23b" if not cap[8] else "#52575b"}" stroke-width="0.25"/>'
        )
        if cap[0] in settings.get("homing_keys", []):
            pieces.append(homing_groove_svg(settings))
        for shape in cap[9]:
            pieces.append(
                f'<path d="{svg_path(shape)}" fill="#d5f1f3" fill-rule="evenodd"/>'
            )
        pieces.append("</g>")
    pieces.append("</svg>")
    return "\n".join(pieces) + "\n"


def test_preview_svg(caps, test_caps, settings):
    samples = [(test_caps[0], 25, 0, "Bicycle")]
    samples += [
        (test_caps[i + 1], i * 25, 25, weight)
        for i, weight in enumerate(settings["test"]["font_weight_samples"])
    ]
    wider = next((cap for cap in caps if cap[0] == "L30"), None)
    if wider:
        samples.append((wider, 25, 50, "L30 · 1.75U"))
    g = settings["geometry"]
    pieces = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="700" height="780" viewBox="-15 -64 80 89">',
        '<rect x="-15" y="-64" width="80" height="89" fill="#f2f4f6"/>',
    ]
    for cap, x, y, label in samples:
        w = g["top_width_1u"] + (cap[1] - 1) * g["pitch"]
        pieces.append(f'<g transform="translate({x},{-y})">')
        pieces.append(
            f'<rect x="{-w / 2}" y="{-g["top_width_1u"] / 2}" width="{w}" '
            f'height="{g["top_width_1u"]}" rx="{g["corner_radius"]}" fill="#151719"/>'
        )
        # SVG's downwards Y plus unflipped glyphs matches the print-side mirror.
        for shape in cap[9]:
            pieces.append(
                f'<path d="{svg_path(shape)}" fill="#d5f1f3" fill-rule="evenodd"/>'
            )
        pieces.append(
            f'<text x="0" y="12" text-anchor="middle" font-family="sans-serif" '
            f'font-size="2">{html.escape(label)}</text></g>'
        )
    pieces.append("</svg>")
    return "\n".join(pieces) + "\n"


def homing_preview_svg(caps, reports, settings):
    ids = settings.get("homing_keys", [])
    if not ids:
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" width="600" height="100" viewBox="0 0 60 10">'
            '<text x="2" y="6" font-family="sans-serif" font-size="3">Homing grooves disabled</text></svg>\n'
        )
    by_id, report_by_id = (
        {cap[0]: cap for cap in caps},
        {report["id"]: report for report in reports},
    )
    g = settings["geometry"]
    selected = [by_id[key] for key in ids]
    widest = max(g["bottom_width_1u"] + (cap[1] - 1) * g["pitch"] for cap in selected)
    spacing = widest + 6.9
    width = (len(selected) - 1) * spacing + widest + 8
    left = -widest / 2 - 4
    pieces = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}mm" height="32mm" '
        f'viewBox="{left} -12 {width} 32">',
        f'<rect x="{left}" y="-12" width="{width}" height="32" fill="#f2f4f6"/>',
    ]
    for i, cap in enumerate(selected):
        w = typing_face_depth(settings) + (cap[1] - 1) * g["pitch"]
        x = i * spacing
        pieces.append(
            f'<g transform="translate({x},0) scale(1,-1)"><title>{html.escape(cap[0])}: recessed homing groove</title>'
        )
        outside = g["bottom_width_1u"] + (cap[1] - 1) * g["pitch"]
        pieces.append(
            f'<rect x="{-outside / 2}" y="{-g["bottom_width_1u"] / 2}" width="{outside}" '
            f'height="{g["bottom_width_1u"]}" rx="{g["corner_radius"]}" fill="#30353a"/>'
        )
        pieces.append(
            f'<rect x="{-w / 2}" y="{-typing_face_depth(settings) / 2}" width="{w}" '
            f'height="{typing_face_depth(settings)}" rx="{g["corner_radius"] - g.get("face_chamfer", 1.0)}" fill="#151719"/>'
        )
        pieces.append(homing_groove_svg(settings))
        for shape in cap[9]:
            pieces.append(
                f'<path d="{svg_path(shape)}" fill="#d5f1f3" fill-rule="evenodd"/>'
            )
        label = (
            cap[0]
            + " · "
            + (report_by_id[cap[0]]["legends"]["base"]["text"] or "blank")
        )
        pieces.append(
            f'</g><text x="{x}" y="13" text-anchor="middle" font-family="sans-serif" '
            f'font-size="2.2">{html.escape(label)}</text>'
        )
    pieces.append("</svg>")
    return "\n".join(pieces) + "\n"


def html_proof(reports, warnings, homing_keys=None):
    rows = []
    for report in reports:
        cells = [html.escape(report["id"]), f"{report['width_u']:g}U"]
        for layer in LEGEND_LAYERS:
            legend = report["legends"][layer]
            cells.append(
                f'<span title="{html.escape(legend["action"], quote=True)}">'
                + html.escape(legend["text"] or "—").replace("\n", "<br>")
                + "</span>"
            )
        cells.append(report["mount_status"])
        rows.append("<tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>")
    homing_section = ""
    if homing_keys:
        homing_section = (
            "<h2>Homing groove trial</h2><p>Readable typing-face view. "
            "Grooves are recessed into black PETG; gray outlines only make them visible in this diagram. "
            "Use the homing export scene for the two-cap trial.</p>"
            '<img src="homing_map.svg" alt="Homing groove caps" style="max-width:650px">'
        )
    return (
        """<!doctype html><html lang="en"><meta charset="utf-8"><title>UHK DVO keycaps</title>
<style>body{font:16px system-ui;max-width:1250px;margin:2em auto;padding:0 1em;color:#20242a}
img{width:100%;height:auto}table{border-collapse:collapse;width:100%}td,th{border:1px solid #ccc;padding:.4em;text-align:left}
code{background:#eee;padding:.15em}li{margin:.4em 0}</style>
<h1>UHK-60 ANSI · DVO · US AltGr international</h1>
<p>Exact printable glyph outlines, readable from above: Base upper-left, Shift upper-right, Mod lower-left, Fn lower-right.
Shift punctuation is derived from the Base action and host layout, not an extra UHK layer.
Text is uppercase, duplicate legends and empty actions are omitted, and every group keeps its own corner. Hover a cap for its physical ID;
hover table legends for action details. Amber outlines mark unresolved wide-key mounts.</p>
<img src="layout.svg" alt="Dvorak cap layout">
<p><b>Prototype, not a fit-certified replacement set.</b> Test sockets, travel and brightness first.
Generated STLs are face-down; their text looks mirrored from above in the slicer, deliberately.</p>
<h2>Warnings</h2><ul>"""
        + "".join(f"<li>{html.escape(w)}</li>" for w in warnings)
        + """</ul>
<h2>Test plate reference</h2><p>Viewed from above the bed (+X right, +Y up).
The letters are intentionally mirrored for face-down printing. Captions are a reference only and are not printed.</p>
<img src="test_map.svg" alt="Test plate with bicycle and font-weight captions" style="max-width:700px">
"""
        + homing_section
        + """<h2>Legend proof</h2><table><thead><tr><th>Physical ID</th><th>Size</th><th>Base</th><th>Shift</th><th>Mod</th><th>Fn</th><th>Mount</th></tr></thead><tbody>
"""
        + "\n".join(rows)
        + "</tbody></table></html>\n"
    )


def write_outputs(
    output, input_path, settings, caps, test_caps, reports, test_reports, warnings
):
    output.mkdir(parents=True, exist_ok=True)
    header = "// Generated by generate.py; edit settings/overrides/layout instead. Units: mm.\n"
    assignments = {
        **settings["geometry"],
        "homing_keys": settings.get("homing_keys", []),
        "homing_groove_position": settings.get("homing_groove_position", "front"),
        "cap_data": caps,
        "test_caps": test_caps,
    }
    scad = header
    for name, value in assignments.items():
        scad += (
            name
            + " = "
            + json.dumps(value, ensure_ascii=False, separators=(",", ":"))
            + ";\n"
        )
    model_path = Path(os.path.relpath(HERE / "keycaps.scad", output)).as_posix()
    scad += f"include <{model_path}>\n"
    (output / "keymap.scad").write_text(scad, encoding="utf-8")
    (output / "layout.svg").write_text(
        preview_svg(caps, reports, settings), encoding="utf-8"
    )
    (output / "test_map.svg").write_text(
        test_preview_svg(caps, test_caps, settings), encoding="utf-8"
    )
    (output / "homing_map.svg").write_text(
        homing_preview_svg(caps, reports, settings), encoding="utf-8"
    )
    (output / "index.html").write_text(
        html_proof(reports, warnings, settings.get("homing_keys", [])), encoding="utf-8"
    )
    manifest = {
        "source": input_path.name,
        "source_sha256": hashlib.sha256(input_path.read_bytes()).hexdigest(),
        "keymap": settings["keymap"],
        "host_layout": settings["host_layout"],
        "source_layers": list(LAYERS),
        "legend_groups": list(LEGEND_LAYERS),
        "count": len(caps),
        "warnings": warnings,
        "keys": reports,
        "homing": {
            "keys": settings.get("homing_keys", []),
            "position": settings.get("homing_groove_position", "front"),
            **homing_parameters(settings),
        },
        "test": {
            "samples": test_reports,
            "font_weight_row_y_mm": 25,
            "font_weight_samples": settings["test"]["font_weight_samples"],
            "sample_x_mm": [0, 25, 50],
        },
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "input", nargs="?", type=Path, default=HERE.parent / "UserConfiguration.json"
    )
    parser.add_argument("--settings", type=Path, default=HERE / "settings.json")
    parser.add_argument("--layout", type=Path, default=HERE / "uhk60_layout.json")
    parser.add_argument(
        "--overrides", type=Path, default=HERE / "legend_overrides.json"
    )
    parser.add_argument("--output", type=Path, default=HERE / "generated")
    parser.add_argument("--font-file", type=Path)
    parser.add_argument(
        "--allow-unknown",
        action="store_true",
        help="Allow explicit ? legends for unsupported actions",
    )
    args = parser.parse_args(argv)
    try:
        settings, layout, overrides = map(
            load_json, (args.settings, args.layout, args.overrides)
        )
        validate_settings(settings)
        if settings["host_layout"] != "us-altgr-intl":
            raise ValueError(
                "Only the bundled us-altgr-intl host layout is currently supported"
            )
        host = load_json(HERE / "us-altgr-intl.json")
        font = find_font(settings, args.font_file)
        lettering = configured_lettering(settings, font)
        result = build(
            load_json(args.input), settings, layout, overrides, lettering, host
        )
        caps, test_caps, reports, test_reports, warnings = result
        unknown = [
            f"{r['id']}/{layer}"
            for r in reports
            for layer, label in r["legends"].items()
            if label["unresolved"]
        ]
        if unknown and not args.allow_unknown:
            raise ValueError(
                "Unresolved actions at "
                + ", ".join(unknown)
                + "; add overrides or use --allow-unknown"
            )
        write_outputs(
            args.output.resolve(),
            args.input,
            settings,
            caps,
            test_caps,
            reports,
            test_reports,
            warnings,
        )
    except (ValueError, KeyError, TypeError, OSError) as error:
        parser.exit(1, f"error: {error}\n")
    print(f"Generated {len(caps)} caps using {font.name}: {args.output / 'index.html'}")
    for warning in warnings:
        print("WARNING: " + warning)
    return 0


if __name__ == "__main__":
    sys.exit(main())
