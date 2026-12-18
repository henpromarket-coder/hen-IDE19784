#ao; test_theme_widgets.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import unittest

from COMPARTILHADO_.UTILITARIOS.tema_widgets import (
    checkbox_stylesheet,
    paleta_widgets,
    recolorizar_stylesheet,
)


class ThemeWidgetTests(unittest.TestCase):
    def test_git_styles_recolor_dark_controls_from_the_active_palette(self):
        tema = {
            "interface": {
                "texto": "#f1f3f5",
                "texto_fraco": "#a0a8b0",
                "fundo": "#101820",
                "fundo_painel": "#18232d",
                "inputs": "#202e39",
                "borda": "#506274",
                "fundo_item_hover": "#314657",
                "fundo_item_selecionado": "#3a5870",
                "botao_run_fundo": "#69c59b",
                "botao_run_hover": "#88dbb4",
            }
        }
        paleta = paleta_widgets(tema)
        stylesheet = recolorizar_stylesheet(
            "QWidget { background:#0d1a0d; color:#c9d1d9; }"
            "QLineEdit { background:#0a0a0a; border:1px solid #2a2a2a; }"
            "QTabBar::tab:hover { background:#1e3a5f; }"
            "QFrame { background:#25170d; border:1px solid #704a20;"
            " color:#f0c27b; }"
            ".history { background:#0d1117; border-color:#21262d; }",
            paleta,
        )

        self.assertIn("background:#18232d", stylesheet)
        self.assertIn("color:#f1f3f5", stylesheet)
        self.assertIn("background:#202e39", stylesheet)
        self.assertIn("border:1px solid #506274", stylesheet)
        self.assertIn("background:#314657", stylesheet)
        self.assertIn("background:#18232d", stylesheet)
        self.assertIn("border:1px solid #506274", stylesheet)
        self.assertIn("color:#88dbb4", stylesheet)
        self.assertIn("border-color:#506274", stylesheet)
        self.assertNotIn("#0d1a0d", stylesheet)
        self.assertNotIn("#0a0a0a", stylesheet)
        self.assertNotIn("#25170d", stylesheet)
        self.assertNotIn("#0d1117", stylesheet)

    def test_theme_colors_are_not_reprocessed_as_legacy_colors(self):
        paleta = paleta_widgets(
            {
                "interface": {
                    "texto": "#eeeeee",
                    "texto_fraco": "#aaaaaa",
                    "fundo": "#111111",
                    "fundo_painel": "#0a0a0a",
                    "inputs": "#222222",
                    "borda": "#333333",
                    "fundo_item_hover": "#444444",
                    "fundo_item_selecionado": "#555555",
                    "botao_run_fundo": "#666666",
                    "botao_run_hover": "#777777",
                }
            }
        )
        stylesheet = recolorizar_stylesheet(
            "QWidget { background:#0d0d0d; }"
            "QLineEdit { background:#0a0a0a; }",
            paleta,
        )

        self.assertIn("background:#0a0a0a", stylesheet)
        self.assertIn("background:#222222", stylesheet)

    def test_checkbox_indicator_has_visible_unchecked_hover_and_checked_states(self):
        paleta = paleta_widgets(
            {
                "interface": {
                    "texto": "#eeeeee",
                    "texto_fraco": "#aaaaaa",
                    "inputs": "#202830",
                    "fundo_item_hover": "#334455",
                    "botao_run_fundo": "#65c99a",
                    "botao_run_hover": "#8ce0b8",
                }
            }
        )

        stylesheet = checkbox_stylesheet(paleta)

        self.assertIn("border: 1px solid #8ce0b8", stylesheet)
        self.assertIn("QCheckBox::indicator:hover", stylesheet)
        self.assertIn("QCheckBox::indicator:checked", stylesheet)
        self.assertIn("background: #65c99a", stylesheet)


if __name__ == "__main__":
    unittest.main()
