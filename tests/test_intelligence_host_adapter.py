#ao; test_intelligence_host_adapter.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import importlib
import json
import tempfile
import unittest
from pathlib import Path

from _NUCLEO_.APP.intelligence_host_adapter import (
    LegacyMainWindowIntelligenceHost,
)
from _NUCLEO_.contratos import CapabilityUnavailable


class _Loader:
    def __init__(self, active):
        self.active = set(active)

    def motor_ativo(self, name):
        return name in self.active

    def carregar_modulo(self, motor, module):
        return importlib.import_module(
            f"_MOTORES_.{motor}.{module}"
        )


class _Panel:
    def __init__(self):
        self.projects = []
        self.revealed = []

    def set_projeto(self, path):
        self.projects.append(path)

    def revelar_arquivo(self, path):
        self.revealed.append(path)


class _Window:
    def __init__(self, active, project=None):
        self._motor_loader = _Loader(active)
        self.current_project_path = project


class IntelligenceHostAdapterTests(unittest.TestCase):
    def test_project_context_is_sent_to_ia_and_hen_tree(self):
        window = _Window({"INTELIGENCIA_ARTIFICIAL"})
        host = LegacyMainWindowIntelligenceHost(window)
        ia_panel = _Panel()
        hen_tree = _Panel()
        host.anexar_paineis(ia_panel, hen_tree)

        self.assertIsNone(host.set_project("/workspace/project"))
        self.assertEqual(ia_panel.projects, ["/workspace/project"])
        self.assertEqual(hen_tree.projects, ["/workspace/project"])

    def test_optional_engines_return_capability_unavailable(self):
        host = LegacyMainWindowIntelligenceHost(
            _Window({"INTELIGENCIA_ARTIFICIAL"}, "/workspace/project")
        )
        callback = lambda _code, _output: None

        results = (
            host.set_active_file(None),
            host.open_file("/workspace/project/main.py"),
            host.apply_editor_patch(
                "/workspace/project/main.py", "before", "after"
            ),
            host.refresh_file_tree(),
            host.refresh_git(),
            host.run_project_command(
                "python main.py",
                shell="sh",
                label="IA",
                on_finished=callback,
            ),
            host.run_git_command("status", on_finished=callback),
            host.package_installed("requests"),
            host.install_project_package("requests", on_finished=callback),
            host.open_shared_venv(),
            host.prepare_shared_runtime((("numpy", "numpy==2.4.6"),)),
        )
        self.assertTrue(all(isinstance(result, CapabilityUnavailable) for result in results))

    def test_file_tree_refresh_uses_core_panel_without_optional_engine_check(self):
        window = _Window({"INTELIGENCIA_ARTIFICIAL"}, "/workspace/project")
        window.painel_arquivos = _Panel()
        host = LegacyMainWindowIntelligenceHost(window)

        self.assertIsNone(host.refresh_file_tree())
        self.assertEqual(window.painel_arquivos.projects, ["/workspace/project"])

    def test_open_path_reveals_directory_in_core_tree(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            child = root / "src"
            child.mkdir()
            window = _Window({"INTELIGENCIA_ARTIFICIAL"}, str(root))
            window.painel_arquivos = _Panel()
            host = LegacyMainWindowIntelligenceHost(window)

            self.assertIsNone(host.open_path(str(child)))
            self.assertEqual(window.painel_arquivos.revealed, [str(child)])

    def test_open_path_rejects_paths_outside_project(self):
        host = LegacyMainWindowIntelligenceHost(
            _Window({"INTELIGENCIA_ARTIFICIAL"}, "/workspace/project")
        )

        resultado = host.open_path("/workspace/other/secrets.txt")

        self.assertIsInstance(resultado, CapabilityUnavailable)
        self.assertIn("fora da raiz", resultado.message)

    def test_page_context_is_requested_explicitly_from_navigator_host(self):
        window = _Window({"INTELIGENCIA_ARTIFICIAL", "NAVEGADOR"})
        window._navegador_host = type(
            "NavigatorHost",
            (),
            {
                "obter_contexto_pagina_ativa": lambda self: {
                    "url": "https://example.com",
                    "titulo": "Example",
                    "conteudo_texto": "Conteúdo visível",
                }
            },
        )()
        host = LegacyMainWindowIntelligenceHost(window)

        self.assertEqual(
            host.obter_contexto_pagina_ativa(),
            {
                "url": "https://example.com",
                "titulo": "Example",
                "conteudo_texto": "Conteúdo visível",
            },
        )

    def test_page_context_is_unavailable_when_navigator_is_disabled(self):
        host = LegacyMainWindowIntelligenceHost(
            _Window({"INTELIGENCIA_ARTIFICIAL"})
        )

        self.assertIsInstance(
            host.obter_contexto_pagina_ativa(),
            CapabilityUnavailable,
        )

    def test_hen_pip_registration_writes_project_registry_and_refreshes_panel(self):
        with tempfile.TemporaryDirectory() as directory:
            window = _Window(
                {"INTELIGENCIA_ARTIFICIAL", "AMBIENTE_python"},
                directory,
            )
            window.terminal_tabs = type(
                "TerminalTabs",
                (),
                {"atualizar_aba_pacotes": lambda self: None},
            )()
            host = LegacyMainWindowIntelligenceHost(window)

            self.assertIsNone(
                host.register_installed_packages(["requests==2.32.0"])
            )

            caminho = Path(directory) / ".hen" / "pacots_instal.json"
            dados = json.loads(caminho.read_text(encoding="utf-8"))
            self.assertEqual(dados["requests"]["versao"], "2.32.0")

    def test_hen_pip_validation_refuses_missing_project_venv(self):
        with tempfile.TemporaryDirectory() as directory:
            host = LegacyMainWindowIntelligenceHost(
                _Window(
                    {"INTELIGENCIA_ARTIFICIAL", "AMBIENTE_python"},
                    directory,
                )
            )

            resultado = host.validate_project_package_install("requests")

        self.assertIsInstance(resultado, CapabilityUnavailable)
        self.assertIn(".venv", resultado.message)


if __name__ == "__main__":
    unittest.main()
