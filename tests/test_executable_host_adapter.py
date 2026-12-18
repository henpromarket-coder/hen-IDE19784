#ao; test_executable_host_adapter.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import unittest
import sys
import types
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

import _MOTORES_
from _NUCLEO_.APP.executable_host_adapter import LegacyMainWindowExecutableHost
from _NUCLEO_.contratos import CapabilityUnavailable, GitCommandResult

_PACOTE_GITS = "_MOTORES_.GITS"
if _PACOTE_GITS not in sys.modules:
    pacote_gits = types.ModuleType(_PACOTE_GITS)
    pacote_gits.__path__ = [
        str(Path(__file__).resolve().parents[1] / "_MOTORES_" / "GITS")
    ]
    sys.modules[_PACOTE_GITS] = pacote_gits
_MOTORES_.GITS = sys.modules[_PACOTE_GITS]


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


class ExecutableHostAdapterTests(unittest.TestCase):
    def _host(self, active=()):
        status_bar = _StatusBar()
        window = SimpleNamespace(
            _motor_loader=_Loader(active),
            current_project_path="/workspace/project",
            statusBar=lambda: status_bar,
        )
        return LegacyMainWindowExecutableHost(window), status_bar

    def test_project_and_status_are_provided_by_the_core(self):
        host, status_bar = self._host()

        self.assertEqual(host.project_path, "/workspace/project")
        self.assertIsNone(host.show_status("Build iniciado", 2000))
        self.assertEqual(status_bar.messages, [("Build iniciado", 2000)])

    def test_optional_engine_services_return_capability_unavailable(self):
        host, _ = self._host({"TERMINAIS"})

        self.assertIsInstance(host.shared_python_executable(), CapabilityUnavailable)
        self.assertIsInstance(host.shared_venv_path(), CapabilityUnavailable)
        self.assertIsInstance(host.git_installed(), CapabilityUnavailable)
        self.assertIsInstance(
            host.start_process(["python", "--version"], "/workspace"),
            CapabilityUnavailable,
        )

    def test_process_execution_uses_host_and_preserves_arguments(self):
        host, _ = self._host({"TERMINAIS"})
        process = object()
        with patch(
            "subprocess.Popen", return_value=process
        ) as popen:
            result = host.start_process(
                ["python", "-c", "print('ok')"], "/workspace/project"
            )

        self.assertIs(result, process)
        args, kwargs = popen.call_args
        self.assertEqual(args[0], ["python", "-c", "print('ok')"])
        self.assertEqual(kwargs["cwd"], "/workspace/project")

    def test_repository_url_is_sanitized_by_host(self):
        host, _ = self._host({"GITS"})
        fake_git = SimpleNamespace(
            _executar=lambda *args: SimpleNamespace(
                ok=True,
                saida="https://user:private-token@github.com/owner/project.git",
                erro="",
            )
        )
        with patch.object(host, "_git_manager", return_value=fake_git):
            result = host.github_repository_url("/workspace/project")

        self.assertEqual(result, "https://github.com/owner/project")
        self.assertNotIn("private-token", result)

    def test_github_account_login_and_repository_creation_stay_behind_host(self):
        host, _ = self._host({"GITS"})
        repository = {
            "name": "public-app",
            "owner": {"login": "hen"},
            "html_url": "https://github.com/hen/public-app",
            "clone_url": "https://github.com/hen/public-app.git",
            "private": False,
        }
        with (
            patch(
                "_MOTORES_.GITS.git_config.config_github",
                return_value=SimpleNamespace(login="hen", token="not-forwarded"),
            ),
            patch(
                "_MOTORES_.GITS.git_api.GitHubAPI.garantir_repositorio_publico",
                return_value=repository,
            ),
        ):
            self.assertEqual(host.github_account_login(), "hen")
            result = host.ensure_public_github_repository("public-app")

        self.assertEqual(result["owner"], "hen")
        self.assertEqual(result["name"], "public-app")
        self.assertFalse(result["private"])

    def test_missing_github_scopes_are_returned_through_the_host(self):
        host, _ = self._host({"GITS"})
        with patch(
            "_MOTORES_.GITS.git_api.GitHubAPI.escopos_ausentes",
            return_value=["workflow"],
        ) as check:
            self.assertEqual(
                host.github_missing_scopes(["repo", "workflow"]),
                ["workflow"],
            )
        check.assert_called_once_with({"repo", "workflow"})

    def test_external_secret_configuration_uses_private_origin_through_host(self):
        host, _ = self._host({"GITS"})
        with (
            patch.object(
                host,
                "github_repository_url",
                return_value="https://github.com/hen/private-code",
            ),
            patch(
                "_MOTORES_.GITS.git_api.GitHubAPI.configurar_secret_release_externo",
                return_value=True,
            ) as configure,
        ):
            result = host.configure_external_release_secret("/workspace/project")

        self.assertTrue(result)
        configure.assert_called_once_with("hen", "private-code")

    def test_git_results_are_returned_through_contract_types(self):
        host, _ = self._host({"GITS"})
        fake_git = SimpleNamespace(
            _executar=lambda *args: SimpleNamespace(
                ok=True, saida="ok", erro=""
            )
        )
        with patch.object(host, "_git_manager", return_value=fake_git):
            result = host.run_git(["status"], "/workspace/project")

        self.assertEqual(result, GitCommandResult(True, "ok", ""))

    def test_shared_venv_path_is_only_exposed_when_that_engine_is_active(self):
        host, _ = self._host({"VENV_HEN"})
        package = ModuleType("COMPARTILHADO_.APPDATA")
        package.appdata = SimpleNamespace(
            venv_compartilhada="/home/demo/.local/share/hen/_venv_hen_"
        )
        with patch.dict("sys.modules", {"COMPARTILHADO_.APPDATA": package}):
            self.assertEqual(
                host.shared_venv_path(),
                "/home/demo/.local/share/hen/_venv_hen_",
            )


if __name__ == "__main__":
    unittest.main()
