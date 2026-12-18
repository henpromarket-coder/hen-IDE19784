#ao; test_main_window_layout_utils.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import unittest

from _NUCLEO_.APP.layout_utils import tamanhos_splitter_validos


class SplitterLayoutValidationTests(unittest.TestCase):
    def test_rejects_zero_sizes_that_hide_every_panel(self):
        padrao = [280, 900, 0]
        self.assertEqual(
            tamanhos_splitter_validos(
                [0, 0, 0], 3, padrao, ((0, 180), (1, 400), (2, 120))
            ),
            padrao,
        )

    def test_rejects_sizes_that_hide_a_required_panel(self):
        padrao = [280, 900, 0]
        self.assertEqual(
            tamanhos_splitter_validos(
                [0, 1100, 200], 3, padrao, ((0, 180), (1, 400))
            ),
            padrao,
        )

    def test_accepts_hidden_unavailable_right_placeholder(self):
        padrao = [280, 900, 0]
        tamanhos = [300, 1000, 0]
        self.assertEqual(
            tamanhos_splitter_validos(
                tamanhos, 3, padrao, ((0, 180), (1, 400))
            ),
            tamanhos,
        )

    def test_rejects_collapsed_git_and_terminal_panels(self):
        for tamanhos, padrao, minimo in (
            ([450, 0], [450, 150], ((0, 160), (1, 120))),
            ([500, 0], [500, 250], ((0, 300), (1, 120))),
        ):
            with self.subTest(tamanhos=tamanhos):
                self.assertEqual(
                    tamanhos_splitter_validos(
                        tamanhos, 2, padrao, minimo
                    ),
                    padrao,
                )

    def test_preserves_valid_custom_sizes(self):
        tamanhos = [240, 950, 210]
        self.assertEqual(
            tamanhos_splitter_validos(
                tamanhos, 3, [280, 900, 0], ((0, 180), (1, 400))
            ),
            tamanhos,
        )

    def test_rejects_malformed_or_negative_sizes(self):
        padrao = [500, 250]
        for tamanhos in ([100], [100, -1], "invalid", None):
            with self.subTest(tamanhos=tamanhos):
                self.assertEqual(
                    tamanhos_splitter_validos(tamanhos, 2, padrao, ((0, 160),)),
                    padrao,
                )


if __name__ == "__main__":
    unittest.main()
