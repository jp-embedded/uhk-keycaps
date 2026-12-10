"""Small, font-independent vector icons for the visible Fn key legends.

Coordinates use a +Y-up system.  Each icon is a list of implicitly closed
polygon contours; contours are intended for even-odd filling.  All shapes are
original and use only simple polygons, with nested contours reserved for
outlines and their holes.
"""

from __future__ import annotations

import math


FN_SYMBOLS = {
    "QWR": "⌨",
    "Mute": "🔇",
    "Vol−": "🔉",
    "Vol+": "🔊",
    "Prev": "⏮",
    "Play": "⏯",
    "Next": "⏭",
    "Num": "🔢",
    "ScrLk": "↕🔒",
    "Bri−": "☀−",
    "Bri+": "☀+",
    "Mail": "✉",
    "Calc": "🖩",
}


Point = tuple[float, float]
Contour = list[Point]
Icon = list[Contour]


def _rect(x0: float, y0: float, x1: float, y1: float) -> Contour:
    """Return a counter-clockwise rectangle contour."""
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _circle(cx: float, cy: float, radius: float, segments: int = 32) -> Contour:
    return [
        (
            cx + radius * math.cos(2.0 * math.pi * index / segments),
            cy + radius * math.sin(2.0 * math.pi * index / segments),
        )
        for index in range(segments)
    ]


def _arc_strip(
    cx: float,
    cy: float,
    inner_radius: float,
    outer_radius: float,
    start_degrees: float,
    end_degrees: float,
    segments: int = 16,
) -> Contour:
    """Return a filled annular arc with closed ends."""
    angles = [
        math.radians(start_degrees + (end_degrees - start_degrees) * i / segments)
        for i in range(segments + 1)
    ]
    return [
        (cx + outer_radius * math.cos(a), cy + outer_radius * math.sin(a))
        for a in angles
    ] + [
        (cx + inner_radius * math.cos(a), cy + inner_radius * math.sin(a))
        for a in reversed(angles)
    ]


def _oriented_rect(
    cx: float, cy: float, angle: float, inner: float, outer: float, half_width: float
) -> Contour:
    """Rectangle centered on a radial segment, used for the sun rays."""
    ux, uy = math.cos(angle), math.sin(angle)
    vx, vy = -uy, ux
    return [
        (cx + ux * inner + vx * half_width, cy + uy * inner + vy * half_width),
        (cx + ux * outer + vx * half_width, cy + uy * outer + vy * half_width),
        (cx + ux * outer - vx * half_width, cy + uy * outer - vy * half_width),
        (cx + ux * inner - vx * half_width, cy + uy * inner - vy * half_width),
    ]


def _triangle(points: tuple[Point, Point, Point]) -> Contour:
    return list(points)


def _mirror_x(icon: Icon) -> Icon:
    return [[(-x, y) for x, y in contour] for contour in icon]


# Keyboard: a shell and inset, plus eighteen individually separated key caps.
_keyboard: Icon = [_rect(-0.64, -0.36, 0.64, 0.36), _rect(-0.56, -0.28, 0.56, 0.28)]
for _row_y in (0.15, 0.0, -0.15):
    for _column in range(6):
        _key_x = -0.50 + _column * 0.18
        _keyboard.append(_rect(_key_x, _row_y - 0.038, _key_x + 0.11, _row_y + 0.038))


# Media controls, all kept as disjoint filled components.  Next faces right;
# Previous is its exact horizontal mirror.
_next: Icon = [
    _triangle(((-0.56, 0.37), (-0.56, -0.37), (-0.20, 0.0))),
    _triangle(((-0.12, 0.37), (-0.12, -0.37), (0.24, 0.0))),
    _rect(0.35, -0.39, 0.43, 0.39),
]
_previous: Icon = _mirror_x(_next)
_play_pause: Icon = [
    _triangle(((-0.53, 0.39), (-0.53, -0.39), (-0.01, 0.0))),
    _rect(0.10, -0.37, 0.20, 0.37),
    _rect(0.34, -0.37, 0.44, 0.37),
]


# Speaker and sound-wave parts.  Arc strips are solid crescents, not strokes.
_speaker: Contour = [
    (-0.56, -0.16),
    (-0.36, -0.16),
    (-0.08, -0.35),
    (-0.08, 0.35),
    (-0.36, 0.16),
    (-0.56, 0.16),
]
_low_volume: Icon = [
    _speaker,
    _arc_strip(-0.10, 0.0, 0.22, 0.30, -58.0, 58.0),
]
_high_volume: Icon = [
    _speaker,
    _arc_strip(-0.10, 0.0, 0.22, 0.30, -58.0, 58.0),
    _arc_strip(-0.10, 0.0, 0.39, 0.47, -58.0, 58.0),
]
_mute_x: Contour = [
    (-0.30, -0.22),
    (-0.22, -0.30),
    (0.0, -0.08),
    (0.22, -0.30),
    (0.30, -0.22),
    (0.08, 0.0),
    (0.30, 0.22),
    (0.22, 0.30),
    (0.0, 0.08),
    (-0.22, 0.30),
    (-0.30, 0.22),
    (-0.08, 0.0),
]
_muted: Icon = [
    _speaker,
    [(_mute_x_x + 0.42, _mute_x_y) for _mute_x_x, _mute_x_y in _mute_x],
]


# Brightness marks: solid sun disc/rays and a single-contour +/- glyph.
_sun_center = (-0.37, 0.0)
_sun_rays = [
    _oriented_rect(*_sun_center, math.radians(angle), 0.24, 0.34, 0.04)
    for angle in range(0, 360, 45)
]
_sun_parts: Icon = [_circle(*_sun_center, 0.15), *_sun_rays]
_minus: Contour = _rect(0.16, -0.045, 0.49, 0.045)
_plus: Contour = [
    (-0.045, -0.18),
    (0.045, -0.18),
    (0.045, -0.045),
    (0.18, -0.045),
    (0.18, 0.045),
    (0.045, 0.045),
    (0.045, 0.18),
    (-0.045, 0.18),
    (-0.045, 0.045),
    (-0.18, 0.045),
    (-0.18, -0.045),
    (-0.045, -0.045),
]
_plus = [(x + 0.33, y) for x, y in _plus]


def _lock() -> tuple[Contour, Contour]:
    """Return a connected lock silhouette and the isolated shackle opening."""
    outer = [(-0.38, -0.38), (0.38, -0.38), (0.38, 0.04), (0.22, 0.04), (0.22, 0.21)]
    outer.extend(
        (
            0.22 * math.cos(math.radians(angle)),
            0.21 + 0.22 * math.sin(math.radians(angle)),
        )
        for angle in range(15, 181, 15)
    )
    outer.extend([(-0.22, 0.04), (-0.38, 0.04)])

    opening = [(-0.13, 0.04), (-0.13, 0.21)]
    opening.extend(
        (
            0.13 * math.cos(math.radians(angle)),
            0.21 + 0.13 * math.sin(math.radians(angle)),
        )
        for angle in range(165, -1, -15)
    )
    opening.append((0.13, 0.04))
    return outer, opening


_lock_outer, _lock_hole = _lock()
_digit_one: Contour = [
    (-0.095, -0.14),
    (-0.025, -0.06),
    (0.045, -0.06),
    (0.045, -0.22),
    (0.12, -0.22),
    (0.12, -0.30),
    (-0.12, -0.30),
    (-0.12, -0.22),
    (-0.03, -0.22),
    (-0.03, -0.14),
    (-0.095, -0.205),
]
_num_lock: Icon = [_lock_outer, _lock_hole, _digit_one]

_arrow_up: Contour = [
    (-0.12, -0.115),
    (0.0, -0.045),
    (0.12, -0.115),
    (0.0375, -0.115),
    (0.0375, -0.145),
    (-0.0375, -0.145),
    (-0.0375, -0.115),
]
_arrow_down: Contour = [
    (-0.12, -0.235),
    (-0.0375, -0.235),
    (-0.0375, -0.205),
    (0.0375, -0.205),
    (0.0375, -0.235),
    (0.12, -0.235),
    (0.0, -0.305),
]
_scroll_lock: Icon = [_lock_outer, _lock_hole, _arrow_up, _arrow_down]


# Envelope outline with a small filled chevron standing in for the folded flap.
_mail: Icon = [
    _rect(-0.56, -0.34, 0.56, 0.34),
    _rect(-0.48, -0.26, 0.48, 0.26),
    [
        (-0.40, 0.19),
        (-0.34, 0.19),
        (0.0, -0.035),
        (0.34, 0.19),
        (0.40, 0.19),
        (0.0, -0.105),
    ],
]


# Calculator shell, display, and nine separated keypad buttons.
_calculator: Icon = [_rect(-0.45, -0.50, 0.45, 0.50), _rect(-0.37, -0.42, 0.37, 0.42)]
_calculator.append(_rect(-0.28, 0.24, 0.28, 0.35))
for _button_y in (0.08, -0.10, -0.28):
    for _button_x in (-0.25, -0.05, 0.15):
        _calculator.append(
            _rect(_button_x, _button_y - 0.045, _button_x + 0.09, _button_y + 0.045)
        )


VECTOR_ICONS: dict[str, Icon] = {
    FN_SYMBOLS["QWR"]: _keyboard,
    FN_SYMBOLS["Mute"]: _muted,
    FN_SYMBOLS["Vol−"]: _low_volume,
    FN_SYMBOLS["Vol+"]: _high_volume,
    FN_SYMBOLS["Prev"]: _previous,
    FN_SYMBOLS["Play"]: _play_pause,
    FN_SYMBOLS["Next"]: _next,
    FN_SYMBOLS["Num"]: _num_lock,
    FN_SYMBOLS["ScrLk"]: _scroll_lock,
    FN_SYMBOLS["Bri−"]: [*_sun_parts, _minus],
    FN_SYMBOLS["Bri+"]: [*_sun_parts, _plus],
    FN_SYMBOLS["Mail"]: _mail,
    FN_SYMBOLS["Calc"]: _calculator,
}
