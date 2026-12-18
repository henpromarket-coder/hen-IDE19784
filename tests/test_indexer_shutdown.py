#ao; test_indexer_shutdown.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

"""Testes do encerramento cooperativo do indexador."""
import importlib.util
import unittest
from unittest.mock import Mock


_HAS_QT = importlib.util.find_spec("PySide6") is not None
if _HAS_QT:
    from _MOTORES_.EDITORES.Indexador.indexador import Indexador
else:
    Indexador = None


@unittest.skipUnless(_HAS_QT, "PySide6 não está instalado neste ambiente")
class IndexerShutdownTests(unittest.TestCase):
    def test_parar_solicita_interrupcao_e_aguarda_1500ms(self):
        indexador = object.__new__(Indexador)
        thread = Mock()
        thread.isRunning.return_value = True
        thread.wait.return_value = True
        indexador._thread = thread

        self.assertTrue(indexador.parar())

        thread.requestInterruption.assert_called_once_with()
        thread.quit.assert_called_once_with()
        thread.wait.assert_called_once_with(1500)
        thread.terminate.assert_not_called()

    def test_fechar_preserva_banco_se_thread_nao_encerrou(self):
        indexador = object.__new__(Indexador)
        indexador._thread = Mock()
        indexador._thread.isRunning.return_value = True
        indexador._thread.wait.return_value = False
        indexador.banco = Mock()

        self.assertFalse(indexador.fechar())
        indexador.banco.fechar.assert_not_called()


if __name__ == "__main__":
    unittest.main()
