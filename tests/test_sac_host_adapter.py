#ao; test_sac_host_adapter.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import unittest

from _NUCLEO_.APP.sac_host_adapter import MainWindowSACHost
from _NUCLEO_.contratos import CapabilityUnavailable


class _Loader:
    def __init__(self, active):
        self.active = set(active)

    def motor_ativo(self, name):
        return name in self.active


class _Window:
    current_project_path = "/tmp/project"

    def __init__(self, active=()):
        self._motor_loader = _Loader(active)
        self.messages = []
        self._painel_sac = None

    def statusBar(self):
        return self

    def showMessage(self, message, *_args):
        self.messages.append(message)


class SACHostAdapterTests(unittest.TestCase):
    def test_project_path_and_status_are_exposed_without_widgets(self):
        host = MainWindowSACHost(_Window())
        self.assertEqual(host.project_path, "/tmp/project")
        self.assertIsNone(host.show_status("SAC pronto"))

    def test_editor_and_ai_are_optional_capabilities(self):
        host = MainWindowSACHost(_Window())
        self.assertIsInstance(host.open_file("/tmp/project/NOTAS.hen"), CapabilityUnavailable)
        self.assertIsInstance(host.obter_provedores_ia(), CapabilityUnavailable)

    def test_terminal_is_optional(self):
        host = MainWindowSACHost(_Window())
        self.assertIsInstance(host.abrir_sac_terminal(object()), CapabilityUnavailable)

    def test_saved_file_and_commit_notifications_reach_the_sac_panel(self):
        class _Panel:
            def __init__(self):
                self.saved = []
                self.commits = 0

            def ao_arquivo_salvo(self, path):
                self.saved.append(path)

            def gerar_para_commit(self):
                self.commits += 1

        window = _Window({"GITS"})
        panel = _Panel()
        window._painel_sac = panel
        host = MainWindowSACHost(window)

        self.assertIsNone(host.ao_arquivo_salvo("/tmp/project/app.py"))
        self.assertIsNone(host.notificar_commit())
        self.assertEqual(panel.saved, ["/tmp/project/app.py"])
        self.assertEqual(panel.commits, 1)

    def test_commit_notification_is_unavailable_without_git(self):
        window = _Window()
        window._painel_sac = object()
        host = MainWindowSACHost(window)
        self.assertIsInstance(host.notificar_commit(), CapabilityUnavailable)


if __name__ == "__main__":
    unittest.main()
