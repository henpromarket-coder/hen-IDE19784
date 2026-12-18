#ao; test_shared_venv_host_adapter.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import unittest
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

from _NUCLEO_.APP.shared_venv_host_adapter import LegacyMainWindowSharedVenvHost
from _NUCLEO_.contratos import CapabilityUnavailable


class _Loader:
    def __init__(self, active):
        self.active = set(active)

    def motor_ativo(self, name):
        return name in self.active


class SharedVenvHostAdapterTests(unittest.TestCase):
    def _host(self, active=()):
        return LegacyMainWindowSharedVenvHost(
            SimpleNamespace(_motor_loader=_Loader(active))
        )

    def test_disabled_shared_venv_returns_explicit_unavailable(self):
        host = self._host()

        self.assertIsInstance(host.venv_path(), CapabilityUnavailable)
        self.assertIsInstance(host.python_executable(), CapabilityUnavailable)
        self.assertIsInstance(host.venv_exists(), CapabilityUnavailable)

    def test_active_shared_venv_exposes_paths_and_state(self):
        host = self._host({"VENV_HEN"})
        package = ModuleType("COMPARTILHADO_.APPDATA")
        package.appdata = SimpleNamespace(
            venv_compartilhada="/home/user/.local/share/hen/_venv_hen_",
            python_compartilhado="/home/user/.local/share/hen/_venv_hen_/bin/python",
            venv_compartilhada_existe=True,
        )

        with patch.dict("sys.modules", {"COMPARTILHADO_.APPDATA": package}):
            self.assertEqual(
                host.venv_path(),
                "/home/user/.local/share/hen/_venv_hen_",
            )
            self.assertEqual(
                host.python_executable(),
                "/home/user/.local/share/hen/_venv_hen_/bin/python",
            )
            self.assertTrue(host.venv_exists())


if __name__ == "__main__":
    unittest.main()
