#ao; test_editor_isolado.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from _NUCLEO_.contratos import CapabilityUnavailable


def _qt_disponivel() -> bool:
    try:
        return importlib.util.find_spec("PySide6") is not None
    except (ImportError, ValueError):
        return False


@unittest.skipUnless(_qt_disponivel(), "PySide6 não está instalado neste ambiente.")
class EditorIsoladoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def test_EDITORES_abre_arquivo_sem_mainwindow_e_explicita_servicos_ausentes(self):
        from _MOTORES_.EDITORES.Editor import CodeEditor

        editor = None
        try:
            editor = CodeEditor()
            with tempfile.TemporaryDirectory(prefix="hen-editor-isolado-") as tmp:
                arquivo = Path(tmp) / "exemplo.py"
                arquivo.write_text("valor = 42\n", encoding="utf-8")

                editor.load_file(str(arquivo))
                self.assertEqual(editor.toPlainText(), "valor = 42\n")
                self.assertIsInstance(
                    editor._abrir_arquivo_hen(str(arquivo)),
                    CapabilityUnavailable,
                )
                self.assertIsInstance(
                    editor._executar_via_mainwindow(),
                    CapabilityUnavailable,
                )
                self.assertIsInstance(
                    editor._abrir_debugger_via_mainwindow(),
                    CapabilityUnavailable,
                )
        finally:
            if editor is not None:
                editor.encerrar_threads_bg()
                editor.deleteLater()
            self.app.processEvents()

    def test_provider_python_tem_fallback_sem_listagem_de_pastas(self):
        import _MOTORES_.EDITORES.Mult_Linguas as registry

        registro_original = dict(registry._registro)
        padrao_original = registry._provider_padrao
        try:
            registry._registro.clear()
            registry._provider_padrao = None
            with patch.object(
                registry.Path,
                "iterdir",
                side_effect=OSError("pastas do bundle não enumeráveis"),
            ):
                registry._descobrir()

            self.assertEqual(registry.get_provider(".py").name, "Python")
        finally:
            registry._registro.clear()
            registry._registro.update(registro_original)
            registry._provider_padrao = padrao_original


if __name__ == "__main__":
    unittest.main()
