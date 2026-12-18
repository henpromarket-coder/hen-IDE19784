#ao; test_environment_host_adapter.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import unittest
from types import SimpleNamespace

from _NUCLEO_.APP.environment_host_adapter import LegacyMainWindowEnvironmentHost
from _NUCLEO_.contratos import CapabilityUnavailable


class _Loader:
    def __init__(self, active):
        self.active = set(active)

    def motor_ativo(self, name):
        return name in self.active


class _StatusBar:
    def __init__(self):
        self.messages = []

    def showMessage(self, message, timeout=0):
        self.messages.append((message, timeout))

    def setStyleSheet(self, style):
        pass


class EnvironmentHostAdapterTests(unittest.TestCase):
    def _host(self, active=()):
        status_bar = _StatusBar()
        terminal_tabs = SimpleNamespace(
            abrir_aba_pip=lambda title: SimpleNamespace(
                title=title,
                lines=[],
                append_log=lambda text: None,
                ao_concluir=lambda sucesso, msg="": None,
            )
        )
        window = SimpleNamespace(
            _motor_loader=_Loader(active),
            current_project_path="/workspace/project",
            terminal_tabs=terminal_tabs,
            statusBar=lambda: status_bar,
            opened_files=[],
            selected_python=[],
        )
        window.abrir_arquivo = window.opened_files.append
        window._ao_python_picker_selecionado = window.selected_python.append
        return LegacyMainWindowEnvironmentHost(window), window, status_bar

    def test_project_path_and_python_selection_do_not_need_neighbor_engines(self):
        host, window, _ = self._host({"EDITORES"})

        self.assertEqual(host.project_path, "/workspace/project")
        self.assertIsNone(host.set_selected_python("/python/project"))
        self.assertEqual(window.selected_python, ["/python/project"])
        self.assertIsNone(host.open_file("/workspace/project/requirements.txt"))
        self.assertEqual(
            window.opened_files, ["/workspace/project/requirements.txt"]
        )

    def test_disabled_terminals_and_shared_venv_return_explicit_unavailable(self):
        host, _, _ = self._host({"EDITORES"})

        self.assertIsInstance(host.open_pip_log("pip"), CapabilityUnavailable)
        self.assertIsInstance(
            host.shared_python_executable(), CapabilityUnavailable
        )

    def test_status_still_works_when_optional_engines_are_disabled(self):
        host, _, status_bar = self._host()

        self.assertIsNone(host.show_status("Instalação concluída", 3000))
        self.assertEqual(status_bar.messages, [("Instalação concluída", 3000)])


if __name__ == "__main__":
    unittest.main()
