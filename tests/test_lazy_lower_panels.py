#ao; test_lazy_lower_panels.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import importlib.util
import os
import unittest


_TEM_QT = importlib.util.find_spec("PySide6") is not None


@unittest.skipUnless(_TEM_QT, "PySide6 não está instalado neste ambiente")
class LazyLowerPanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def test_panel_factory_runs_only_when_requested(self):
        from PySide6.QtWidgets import QLabel, QWidget
        from _NUCLEO_.APP.painel_abas_inferiores import PainelAbasInferiores

        carregamentos = []
        placeholder = QLabel("Carregamento adiado")
        painel = PainelAbasInferiores([
            ("Executável", "mdi.package-variant-closed", placeholder),
        ])
        real = QWidget()
        painel.registrar_fabrica_lazy(
            "Executável",
            lambda: (carregamentos.append("Executável"), real)[1],
        )

        self.assertEqual(carregamentos, [])
        self.assertIsNone(painel.executavel)

        self.assertIsNone(painel.mostrar_executavel())
        self.app.processEvents()

        self.assertEqual(carregamentos, ["Executável"])
        self.assertIs(painel.executavel, real)
        self.assertIs(painel._pilha.currentWidget(), real)
        painel.deleteLater()
        self.app.processEvents()


if __name__ == "__main__":
    unittest.main()
