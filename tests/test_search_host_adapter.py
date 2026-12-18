#ao; test_search_host_adapter.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import unittest
from types import SimpleNamespace

from _NUCLEO_.APP.search_host_adapter import LegacyMainWindowSearchHost
from _NUCLEO_.contratos import CapabilityUnavailable


class _MotorLoader:
    def __init__(self, ativos):
        self.ativos = set(ativos)

    def motor_ativo(self, nome):
        return nome in self.ativos


class _StatusBar:
    def __init__(self):
        self.messages = []

    def showMessage(self, message, timeout=0):
        self.messages.append((message, timeout))


class SearchHostAdapterTests(unittest.TestCase):
    def _window(self, ativos):
        status_bar = _StatusBar()
        eventos = []
        window = SimpleNamespace(
            _motor_loader=_MotorLoader(ativos),
            current_project_path="/workspace/projeto",
            statusBar=lambda: status_bar,
            abrir_arquivo=lambda path: eventos.append(("abrir", path)),
            _ao_navegar_outline=lambda path, line: eventos.append(
                ("navegar", path, line)
            ),
            salvar_arquivo=lambda: eventos.append(("salvar",)),
            eventos=eventos,
        )
        return window, status_bar

    def test_project_path_is_exposed(self):
        window, _ = self._window({"EDITORES"})

        self.assertEqual(
            LegacyMainWindowSearchHost(window).project_path,
            "/workspace/projeto",
        )

    def test_open_file_returns_unavailable_when_editor_is_disabled(self):
        window, _ = self._window(set())

        result = LegacyMainWindowSearchHost(window).open_file("/tmp/a.py", 3)

        self.assertIsInstance(result, CapabilityUnavailable)
        self.assertEqual(result.capability, "open_file")
        self.assertEqual(window.eventos, [])

    def test_open_search_result_uses_core_navigation(self):
        window, _ = self._window({"EDITORES"})

        result = LegacyMainWindowSearchHost(window).open_file(
            "/tmp/a.py", line=7, column=2
        )

        self.assertIsNone(result)
        self.assertEqual(window.eventos, [("navegar", "/tmp/a.py", 7)])

    def test_commands_return_unavailable_when_editor_is_disabled(self):
        window, status_bar = self._window(set())

        result = LegacyMainWindowSearchHost(window).execute_command("save")

        self.assertIsInstance(result, CapabilityUnavailable)
        self.assertEqual(result.capability, "execute_command")
        self.assertEqual(window.eventos, [])
        self.assertEqual(status_bar.messages, [])

    def test_editor_command_dispatches_through_adapter(self):
        window, _ = self._window({"EDITORES"})

        result = LegacyMainWindowSearchHost(window).execute_command("save")

        self.assertIsNone(result)
        self.assertEqual(window.eventos, [("salvar",)])


if __name__ == "__main__":
    unittest.main()
