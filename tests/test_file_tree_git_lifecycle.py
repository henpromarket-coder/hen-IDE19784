#ao; test_file_tree_git_lifecycle.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import importlib.util
import os
import unittest


_TEM_QT = importlib.util.find_spec("PySide6") is not None


@unittest.skipUnless(_TEM_QT, "PySide6 não está instalado neste ambiente")
class FileTreeGitLifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def test_thread_is_retained_until_finished_then_released(self):
        from PySide6.QtCore import QObject, QThread
        from _NUCLEO_.FILE_TREE.painel import (
            _THREADS_GIT_EM_EXECUCAO,
            _liberar_thread_git,
            _reter_thread_git,
        )

        thread = QThread()
        worker = QObject()
        worker.moveToThread(thread)
        par = (thread, worker)
        retencao_painel = []
        _reter_thread_git(thread, worker, retencao_painel)
        thread.finished.connect(
            lambda tp=thread, wk=worker, retidas=retencao_painel:
                _liberar_thread_git(tp, wk, retidas)
        )
        thread.finished.connect(worker.deleteLater)

        try:
            thread.start()
            self.assertTrue(thread.isRunning())
            self.assertTrue(any(item[0] is thread for item in _THREADS_GIT_EM_EXECUCAO))
            self.assertTrue(any(item[0] is thread for item in retencao_painel))
            thread.quit()
            self.assertTrue(thread.wait(1000))
            self.app.processEvents()
            self.assertFalse(
                any(item[0] is thread for item in _THREADS_GIT_EM_EXECUCAO)
            )
            self.assertFalse(any(item[0] is thread for item in retencao_painel))
        finally:
            if thread.isRunning():
                thread.quit()
                thread.wait(1000)
            if par in _THREADS_GIT_EM_EXECUCAO:
                _liberar_thread_git(thread, worker, retencao_painel)

    def test_cooperative_stop_requests_interruption_and_retains_thread(self):
        from PySide6.QtCore import QObject, QThread
        from _NUCLEO_.FILE_TREE.painel import (
            _THREADS_GIT_EM_EXECUCAO,
            _liberar_thread_git,
            _reter_thread_git,
            _solicitar_parada_thread_git,
        )

        thread = QThread()
        worker = QObject()
        worker.moveToThread(thread)
        retencao_painel = []
        _reter_thread_git(thread, worker, retencao_painel)
        thread.finished.connect(
            lambda tp=thread, wk=worker, retidas=retencao_painel:
                _liberar_thread_git(tp, wk, retidas)
        )
        thread.finished.connect(worker.deleteLater)

        try:
            thread.start()
            self.assertTrue(thread.isRunning())
            _solicitar_parada_thread_git(thread, worker)
            self.assertTrue(thread.isInterruptionRequested())
            self.assertTrue(any(item[0] is thread for item in _THREADS_GIT_EM_EXECUCAO))
            self.assertTrue(thread.wait(1000))
            self.app.processEvents()
            self.assertFalse(any(item[0] is thread for item in _THREADS_GIT_EM_EXECUCAO))
        finally:
            if thread.isRunning():
                thread.quit()
                thread.wait(1000)
            if any(item[0] is thread for item in _THREADS_GIT_EM_EXECUCAO):
                _liberar_thread_git(thread, worker, retencao_painel)


if __name__ == "__main__":
    unittest.main()
