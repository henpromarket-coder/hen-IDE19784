#ao; test_git_host_adapter.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import unittest
from types import SimpleNamespace

from _NUCLEO_.APP.git_host_adapter import LegacyMainWindowGitHost
from _NUCLEO_.contratos import CapabilityUnavailable


class _MotorLoader:
    def __init__(self, ativos):
        self.ativos = set(ativos)

    def motor_ativo(self, nome):
        return nome in self.ativos


class _TerminalTabs:
    terminal_disponivel = True

    def __init__(self):
        self.tabs = []
        self.current_index = None
        self.visible = False

    def count(self):
        return len(self.tabs)

    def tabText(self, index):
        return self.tabs[index][1]

    def removeTab(self, index):
        self.tabs.pop(index)

    def addTab(self, widget, title):
        self.tabs.append((widget, title))
        return len(self.tabs) - 1

    def setCurrentIndex(self, index):
        self.current_index = index

    def setVisible(self, visible):
        self.visible = visible


class _FileTree:
    def __init__(self):
        self.staging_entries = 0

    def entrar_modo_staging(self):
        self.staging_entries += 1


class GitHostAdapterTests(unittest.TestCase):
    def _window(self, ativos, project="/workspace/project"):
        window = SimpleNamespace(
            _motor_loader=_MotorLoader(ativos),
            current_project_path=project,
            terminal_tabs=_TerminalTabs(),
            painel_arquivos=_FileTree(),
        )
        return window

    def test_project_path_is_exposed(self):
        window = self._window({"TERMINAIS"})
        self.assertEqual(
            LegacyMainWindowGitHost(window).project_path,
            "/workspace/project",
        )

    def test_disabled_terminal_returns_capability_unavailable(self):
        window = self._window({"GITS"})
        widget = SimpleNamespace()

        result = LegacyMainWindowGitHost(window).open_git_panel(widget)

        self.assertIsInstance(result, CapabilityUnavailable)
        self.assertEqual(result.capability, "open_git_panel")
        self.assertIn("TERMINAIS", result.message)
        self.assertEqual(window.terminal_tabs.tabs, [])
        self.assertEqual(window.painel_arquivos.staging_entries, 0)

    def test_active_terminal_opens_panel_and_enters_staging_without_tree_motor(self):
        window = self._window({"TERMINAIS", "GITS"})
        widget = SimpleNamespace()

        result = LegacyMainWindowGitHost(window).open_git_panel(widget)

        self.assertIsNone(result)
        self.assertEqual(window.terminal_tabs.tabs, [(widget, "⎇  Git")])
        self.assertEqual(window.terminal_tabs.current_index, 0)
        self.assertTrue(window.terminal_tabs.visible)
        self.assertTrue(widget._is_git_terminal)
        self.assertEqual(window.painel_arquivos.staging_entries, 1)

    def test_missing_terminal_widget_returns_explicit_unavailable(self):
        window = self._window({"TERMINAIS"})
        window.terminal_tabs.terminal_disponivel = False

        result = LegacyMainWindowGitHost(window).open_git_panel(SimpleNamespace())

        self.assertIsInstance(result, CapabilityUnavailable)
        self.assertIn("terminais", result.message.lower())

    def test_staging_requires_an_open_project(self):
        window = self._window({"TERMINAIS"}, project=None)

        result = LegacyMainWindowGitHost(window).set_staging_mode(True)

        self.assertIsInstance(result, CapabilityUnavailable)
        self.assertEqual(result.capability, "file_staging")
        self.assertEqual(window.painel_arquivos.staging_entries, 0)


if __name__ == "__main__":
    unittest.main()
