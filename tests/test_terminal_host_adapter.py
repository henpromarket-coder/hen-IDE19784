#ao; test_terminal_host_adapter.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from _NUCLEO_.APP.terminal_host_adapter import LegacyMainWindowTerminalHost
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


class TerminalHostAdapterTests(unittest.TestCase):
    def _host(self, ativos=()):
        status_bar = _StatusBar()
        window = SimpleNamespace(
            _motor_loader=_MotorLoader(ativos),
            current_project_path="/workspace/projeto",
            statusBar=lambda: status_bar,
            terminal_tabs=SimpleNamespace(atualizar_aba_pacotes=lambda: None),
        )
        return LegacyMainWindowTerminalHost(window), window, status_bar

    def test_project_path_is_exposed(self):
        host, _, _ = self._host()

        self.assertEqual(host.project_path, "/workspace/projeto")

    def test_missing_project_python_returns_capability_unavailable(self):
        host, window, _ = self._host()
        window.current_project_path = None

        result = host.python_executable()

        self.assertIsInstance(result, CapabilityUnavailable)
        self.assertEqual(result.capability, "python_executable")

    def test_disabled_python_engines_do_not_block_terminal_status(self):
        host, _, status_bar = self._host()

        self.assertIsNone(host.show_status("Terminal pronto", 1000))
        self.assertEqual(status_bar.messages, [("Terminal pronto", 1000)])
        self.assertIsInstance(
            host.register_installed_packages("/workspace/projeto", ["demo==1.0"]),
            CapabilityUnavailable,
        )
        self.assertIsInstance(host.refresh_package_manager(), CapabilityUnavailable)

    def test_project_without_venv_returns_explicit_unavailable(self):
        host, window, _ = self._host()
        with tempfile.TemporaryDirectory() as projeto:
            window.current_project_path = projeto

            result = host.python_executable()

        self.assertIsInstance(result, CapabilityUnavailable)
        self.assertIn("Python da IDE não será usado", result.message)

    def test_project_venv_remains_available_when_optional_engines_are_disabled(self):
        host, window, _ = self._host()
        with tempfile.TemporaryDirectory() as projeto:
            pasta_bin = "Scripts" if os.name == "nt" else "bin"
            nome_python = "python.exe" if os.name == "nt" else "python"
            executavel = Path(projeto) / ".venv" / pasta_bin / nome_python
            executavel.parent.mkdir(parents=True)
            executavel.touch()
            window.current_project_path = projeto

            result = host.python_executable()

        self.assertEqual(result, str(executavel))

    def test_windows_project_venv_layout_is_resolved(self):
        host, window, _ = self._host()
        with tempfile.TemporaryDirectory() as projeto:
            executavel = os.path.join(
                projeto, ".venv", "Scripts", "python.exe"
            )
            os.makedirs(os.path.dirname(executavel))
            Path(executavel).touch()
            window.current_project_path = projeto

            with patch("COMPARTILHADO_.processos.venv_projeto.os.name", "nt"):
                result = host.python_executable()

        self.assertEqual(result, executavel)


if __name__ == "__main__":
    unittest.main()
