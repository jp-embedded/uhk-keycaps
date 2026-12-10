"""Focused integrity checks for the font-independent Fn icon paths."""

import math
import unittest

from fn_icons import FN_SYMBOLS, VECTOR_ICONS


class FnIconsTest(unittest.TestCase):
    def test_api_covers_all_visible_fn_labels(self):
        expected = {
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
        self.assertEqual(FN_SYMBOLS, expected)
        self.assertEqual(set(VECTOR_ICONS), set(expected.values()))
        self.assertEqual(len(VECTOR_ICONS), 13)

    def test_every_icon_has_finite_non_degenerate_contours(self):
        for symbol, contours in VECTOR_ICONS.items():
            with self.subTest(symbol=symbol):
                self.assertTrue(contours)
                for contour in contours:
                    self.assertGreaterEqual(len(set(contour)), 3)
                    self.assertNotEqual(
                        contour[0], contour[-1], "contours are implicitly closed"
                    )
                    self.assertTrue(
                        all(
                            math.isfinite(coord) for point in contour for coord in point
                        )
                    )
                    twice_area = sum(
                        x0 * y1 - x1 * y0
                        for (x0, y0), (x1, y1) in zip(
                            contour, contour[1:] + contour[:1]
                        )
                    )
                    self.assertGreater(
                        abs(twice_area), 1e-8, "polygon has nonzero area"
                    )

    def test_icon_bounds_are_within_nominal_size(self):
        for symbol, contours in VECTOR_ICONS.items():
            with self.subTest(symbol=symbol):
                xs = [x for contour in contours for x, _ in contour]
                ys = [y for contour in contours for _, y in contour]
                self.assertLessEqual(max(xs) - min(xs), 1.8)
                self.assertLessEqual(max(ys) - min(ys), 1.1)
                self.assertGreater(max(ys) - min(ys), 0.5)

    def test_icons_have_distinct_geometry_and_expected_components(self):
        signatures = {
            symbol: tuple(tuple(contour) for contour in contours)
            for symbol, contours in VECTOR_ICONS.items()
        }
        self.assertEqual(len(set(signatures.values())), len(VECTOR_ICONS))
        self.assertGreaterEqual(len(VECTOR_ICONS["⌨"]), 20)
        self.assertEqual(len(VECTOR_ICONS["⏮"]), 3)
        self.assertEqual(len(VECTOR_ICONS["⏯"]), 3)
        self.assertEqual(len(VECTOR_ICONS["🔇"]), 2)
        self.assertEqual(len(VECTOR_ICONS["🔉"]), 2)
        self.assertEqual(len(VECTOR_ICONS["🔊"]), 3)
        self.assertEqual(len(VECTOR_ICONS["↕🔒"]), 4)
        self.assertGreaterEqual(len(VECTOR_ICONS["🖩"]), 11)

        def bounds(symbol):
            points = [point for contour in VECTOR_ICONS[symbol] for point in contour]
            xs, ys = zip(*points)
            return min(xs), min(ys), max(xs), max(ys)

        self.assertEqual(
            bounds("🔢"), bounds("↕🔒")
        )  # Shared lock silhouette, distinct interior marks.
        minus_bounds, plus_bounds = bounds("☀−"), bounds("☀+")
        self.assertEqual(minus_bounds[1::2], plus_bounds[1::2])
        self.assertLess(
            abs(
                (minus_bounds[2] - minus_bounds[0]) - (plus_bounds[2] - plus_bounds[0])
            ),
            0.03,
        )
        self.assertNotEqual(bounds("⌨"), bounds("🔇"))
        self.assertNotEqual(bounds("⏮"), bounds("⏯"))
        self.assertNotEqual(bounds("✉"), bounds("🖩"))

    def test_previous_and_next_are_horizontal_mirrors(self):
        mirrored_previous = [
            [(-x, y) for x, y in contour] for contour in VECTOR_ICONS["⏮"]
        ]
        self.assertEqual(VECTOR_ICONS["⏭"], mirrored_previous)

    def test_previous_and_next_have_correct_facing_and_bar_sides(self):
        for symbol, points_left in (("⏮", True), ("⏭", False)):
            with self.subTest(symbol=symbol):
                contours = VECTOR_ICONS[symbol]
                triangles = [contour for contour in contours if len(contour) == 3]
                bars = [contour for contour in contours if len(contour) == 4]
                self.assertEqual(len(triangles), 2)
                self.assertEqual(len(bars), 1)

                bar_xs = [x for x, _ in bars[0]]
                if points_left:
                    self.assertLess(max(bar_xs), 0.0)
                else:
                    self.assertGreater(min(bar_xs), 0.0)

                for triangle in triangles:
                    xs = [x for x, _ in triangle]
                    tip_x = min(xs) if points_left else max(xs)
                    self.assertEqual(xs.count(tip_x), 1)
                    self.assertIn((tip_x, 0.0), triangle)

    def test_sun_ray_strokes_are_printable_width(self):
        rays = VECTOR_ICONS["☀−"][1:-1]
        self.assertEqual(len(rays), 8)
        for ray in rays:
            edge_lengths = [math.dist(a, b) for a, b in zip(ray, ray[1:] + ray[:1])]
            self.assertGreaterEqual(min(edge_lengths), 0.079)

    def test_lock_marks_have_clearance_from_body_bottom(self):
        number_icon = VECTOR_ICONS["🔢"]
        scroll_icon = VECTOR_ICONS["↕🔒"]
        body_bottom = min(y for _, y in number_icon[0])

        number = number_icon[-1]
        number_ys = [y for _, y in number]
        self.assertGreaterEqual(min(number_ys) - body_bottom, 0.075)
        self.assertGreaterEqual(
            max(x for x, _ in number) - min(x for x, _ in number), 0.20
        )

        for arrow in scroll_icon[2:]:
            xs = [x for x, _ in arrow]
            ys = [y for _, y in arrow]
            self.assertGreaterEqual(min(ys) - body_bottom, 0.075)
            self.assertGreaterEqual(max(xs) - min(xs), 0.20)
            self.assertGreaterEqual(max(ys) - min(ys), 0.09)


if __name__ == "__main__":
    unittest.main()
