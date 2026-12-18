#ao; test_window_geometry.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import unittest

from _NUCLEO_.APP.window_geometry import (
    geometria_responsiva,
    geometria_monitor_responsiva,
    layout_inicia_maximizado,
    tamanhos_splitter_para_janela,
    tamanhos_splitter_proporcionais,
)


class WindowGeometryTests(unittest.TestCase):
    def test_restored_geometry_is_centered_inside_available_area(self):
        self.assertEqual(
            geometria_responsiva((-1920, 40, 1920, 1040)),
            (-1843, 81, 1766, 957),
        )

    def test_monitor_geometry_uses_available_geometry_without_a_display(self):
        class _Area:
            def x(self):
                return 100

            def y(self):
                return 40

            def width(self):
                return 1600

            def height(self):
                return 900

        class _Monitor:
            def availableGeometry(self):
                return _Area()

        self.assertEqual(
            geometria_monitor_responsiva(_Monitor()),
            (164, 76, 1472, 828),
        )

    def test_rejects_invalid_dimensions_and_fraction(self):
        with self.assertRaises(ValueError):
            geometria_responsiva((0, 0, 0, 900))
        with self.assertRaises(ValueError):
            geometria_responsiva((0, 0, 1000, 800), 0)

    def test_splitter_sizes_match_requested_proportions(self):
        self.assertEqual(
            tamanhos_splitter_proporcionais(1000, (0.18, 0.62, 0.20)),
            [180, 620, 200],
        )
        tamanhos = tamanhos_splitter_proporcionais(997, (0.74, 0.26))
        self.assertEqual(sum(tamanhos), 997)
        self.assertAlmostEqual(tamanhos[0] / sum(tamanhos), 0.74, places=2)

    def test_maximize_is_disabled_only_for_explicit_valid_monitor_state(self):
        screens = ["DISPLAY-1", "DISPLAY-2"]
        self.assertTrue(layout_inicia_maximizado({}, screens))
        self.assertTrue(layout_inicia_maximizado({"maximizado": True}, screens))
        self.assertFalse(
            layout_inicia_maximizado(
                {"maximizado": False, "monitor": "DISPLAY-2"}, screens
            )
        )
        self.assertTrue(
            layout_inicia_maximizado(
                {"maximizado": False, "monitor": "REMOVED"}, screens
            )
        )
        self.assertTrue(
            layout_inicia_maximizado({"maximizado": False}, screens)
        )

    def test_configured_splitter_sizes_are_only_used_without_a_screen(self):
        class Window:
            _hen_screen_detected = True

            def width(self):
                return 1000

            def height(self):
                return 700

        class Splitter:
            def width(self):
                return 1000

            def height(self):
                return 700

        window = Window()
        splitter = Splitter()
        self.assertEqual(
            tamanhos_splitter_para_janela(
                window, splitter, [280, 900, 0], (0.18, 0.62, 0.20),
                horizontal=True,
            ),
            [180, 620, 200],
        )
        window._hen_screen_detected = False
        self.assertEqual(
            tamanhos_splitter_para_janela(
                window, splitter, [280, 900, 0], (0.18, 0.62, 0.20),
                horizontal=True,
            ),
            [280, 900, 0],
        )


if __name__ == "__main__":
    unittest.main()
