#ao; test_executable_theme.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication
except ImportError:
    QIcon = None
    QApplication = None


@unittest.skipUnless(QApplication is not None, "PySide6 indisponível")
class ExecutableThemeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_external_release_checkbox_is_visible_and_uses_active_theme(self):
        from _MOTORES_.EXECUTAVEL.painel_executavel import PainelExecutavel

        class Host:
            project_path = None

            @staticmethod
            def get_theme():
                return {
                    "interface.fundo_painel": "#18232d",
                    "interface.texto": "#f1f3f5",
                    "interface.texto_fraco": "#a0a8b0",
                    "interface.borda": "#506274",
                    "interface.inputs": "#202e39",
                    "interface.fundo_item_hover": "#314657",
                    "interface.botao_run_fundo": "#69c59b",
                    "interface.botao_run_hover": "#88dbb4",
                    "interface.botao_padrao_fundo": "#f5f6f7",
                    "interface.botao_padrao_texto": "#202124",
                    "interface.fundo_item_selecionado": "#dce9f5",
                }

        with patch(
            "_MOTORES_.EXECUTAVEL.painel_executavel.icone_tema",
            return_value=QIcon(),
        ):
            painel = PainelExecutavel(Host())

        checkbox = painel._chk_release_externo
        self.assertTrue(checkbox.isHidden())
        painel._modo = "release"
        painel._atualizar_campos_release_externo()
        painel.atualizar_tema()

        self.assertFalse(checkbox.isHidden())
        self.assertIn("QCheckBox::indicator", painel.styleSheet())
        self.assertIn("#69c59b", painel.styleSheet())
        self.assertIn("#202e39", painel.styleSheet())
        self.assertIn("#f5f6f7", painel._btn_local.styleSheet())
        self.assertIn("#dce9f5", painel._btn_release.styleSheet())
        self.assertIn("#f5f6f7", painel._btn_atualizar.styleSheet())
        painel.deleteLater()


if __name__ == "__main__":
    unittest.main()
