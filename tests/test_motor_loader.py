#ao; test_motor_loader.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, sentinel

from _NUCLEO_.APP.motor_loader import (
    CATALOGO_MOTORES,
    MOTORES_DIAGNOSTICO,
    MotorLoader,
    carregar_painel_git,
    normalizar_selecao_motores,
)
from _NUCLEO_.contratos import (
    CapabilityUnavailable,
    MotorAusente,
    MotorDependenciaIndisponivel,
    MotorDesativado,
    MotorEstado,
    MotorFalhou,
)


class MotorLoaderTests(unittest.TestCase):
    def test_processes_ui_events_after_each_successful_motor_import(self):
        eventos = []
        loader = MotorLoader(
            motores_ativos={"SAC"},
            argv=[],
            processar_eventos=lambda: eventos.append("processado"),
        )
        modulo = SimpleNamespace(PainelSAC=sentinel.painel_sac)

        with patch(
            "_NUCLEO_.APP.motor_loader.import_module",
            return_value=modulo,
        ):
            resultado = loader.carregar_motor("SAC")

        self.assertIs(resultado, sentinel.painel_sac)
        self.assertEqual(eventos, ["processado"])

    def test_reports_progress_before_importing_each_active_motor(self):
        mensagens = []
        loader = MotorLoader(
            motores_ativos={"SAC"},
            argv=[],
            ao_progredir=mensagens.append,
        )
        modulo = SimpleNamespace(PainelSAC=sentinel.painel_sac)

        with patch(
            "_NUCLEO_.APP.motor_loader.import_module",
            return_value=modulo,
        ):
            loader.carregar_motor("SAC")

        self.assertEqual(len(mensagens), 1)
        self.assertIn("Carregando motor SAC:", mensagens[0])

    def test_normal_profile_enables_every_catalogued_engine(self):
        loader = MotorLoader(perfil="normal", argv=[])

        self.assertEqual(set(loader.estados()), set(CATALOGO_MOTORES))
        self.assertTrue(all(loader.motor_ativo(name) for name in CATALOGO_MOTORES))
        self.assertEqual(CATALOGO_MOTORES["SAC"].dependencias, ())
        self.assertEqual(loader.dependencias_invalidas(), {})

    def test_full_profile_enables_all_catalogued_engines(self):
        loader = MotorLoader(perfil="full", argv=[])

        self.assertEqual(len(CATALOGO_MOTORES), 11)
        self.assertEqual(
            tuple(CATALOGO_MOTORES),
            (
                "EDITORES",
                "TERMINAIS",
                "GITS",
                "BUSCAS",
                "AMBIENTE_python",
                "EXECUTAVEL",
                "VENV_HEN",
                "INTELIGENCIA_ARTIFICIAL",
                "SAC",
                "TRADUTOR",
                "NAVEGADOR",
            ),
        )
        self.assertEqual(set(loader.estados()), set(CATALOGO_MOTORES))
        self.assertTrue(all(loader.motor_ativo(name) for name in CATALOGO_MOTORES))
        self.assertEqual(loader.dependencias_invalidas(), {})

    def test_legacy_picker_selection_ignores_file_tree(self):
        selecionados, desconhecidos = normalizar_selecao_motores(
            ["FILE_TREE", "EDITORES", "VENV_HEN"]
        )

        self.assertEqual(selecionados, {"EDITORES", "VENV_HEN"})
        self.assertNotIn("NAVEGADOR", selecionados)
        self.assertEqual(desconhecidos, set())
        loader = MotorLoader(
            motores_ativos=["FILE_TREE", "EDITORES", "VENV_HEN"],
            argv=[],
        )
        self.assertEqual(loader.motores_solicitados, ("EDITORES", "VENV_HEN"))

    def test_navigator_package_and_contract_import_without_webengine(self):
        import subprocess
        import sys

        codigo = (
            "import sys; "
            "import _MOTORES_.NAVEGADOR; "
            "from _NUCLEO_.contratos import NavegadorHost; "
            "assert not any(name.startswith('PySide6.QtWebEngine') "
            "for name in sys.modules)"
        )
        subprocess.run([sys.executable, "-c", codigo], check=True)

    def test_navigator_is_independent_from_terminal_and_is_diagnosed(self):
        loader = MotorLoader(motores_ativos={"NAVEGADOR"}, argv=[])

        self.assertTrue(loader.motor_ativo("NAVEGADOR"))
        self.assertEqual(tuple(CATALOGO_MOTORES)[-1], "NAVEGADOR")
        self.assertEqual(loader.dependencias_invalidas(), {})
        self.assertIn(
            ("NAVEGADOR", "ATIVO"),
            loader.resumo_diagnostico(),
        )
        self.assertIn(("NAVEGADOR", "NAVEGADOR"), MOTORES_DIAGNOSTICO)
        self.assertEqual(
            CATALOGO_MOTORES["NAVEGADOR"].dependencias,
            (),
        )

    def test_translator_loads_without_qt(self):
        import sys

        loader = MotorLoader(motores_ativos={"TRADUTOR"}, argv=[])
        traduzir = loader.carregar_motor("TRADUTOR")

        self.assertTrue(callable(traduzir))
        self.assertEqual(traduzir("Everything up-to-date"), "Tudo atualizado")
        self.assertFalse(
            any(nome == "PySide6" or nome.startswith("PySide6.") for nome in sys.modules)
        )

    def test_translator_is_in_the_boot_motor_selector_catalog(self):
        spec = CATALOGO_MOTORES["TRADUTOR"]
        picker = (
            Path(__file__).resolve().parents[1]
            / "_NUCLEO_"
            / "APP"
            / "Boas_Vindas"
            / "janela_picker.py"
        ).read_text(encoding="utf-8")

        self.assertEqual(spec.nome_exibicao, "Tradução offline")
        self.assertIn("for nome, spec in CATALOGO_MOTORES.items():", picker)
        self.assertIn("QCheckBox(spec.nome_exibicao or nome)", picker)

    def test_legacy_profile_file_tree_key_is_ignored(self):
        with tempfile.TemporaryDirectory() as directory:
            config_path = Path(directory) / "profiles.json"
            config_path.write_text(
                json.dumps({
                    "perfil_ativo": "legado",
                    "perfis": {
                        "legado": {
                            "FILE_TREE": True,
                            "EDITORES": True,
                        }
                    },
                }),
                encoding="utf-8",
            )
            loader = MotorLoader(caminho_config=config_path, argv=[])

        self.assertTrue(loader.motor_ativo("EDITORES"))
        self.assertFalse(loader.motor_ativo("NAVEGADOR"))
        self.assertNotIn("FILE_TREE", loader.estados())

    def test_profiles_for_remaining_engines_have_valid_dependencies(self):
        for profile, enabled in {
            "editor_ambiente": {"EDITORES", "AMBIENTE_python", "TRADUTOR"},
            "editor_executavel": {
                "EDITORES", "TERMINAIS", "EXECUTAVEL", "TRADUTOR"
            },
            "editor_venv": {"EDITORES", "VENV_HEN", "TRADUTOR"},
        }.items():
            with self.subTest(profile=profile):
                loader = MotorLoader(perfil=profile, argv=[])
                self.assertEqual(
                    {name for name in CATALOGO_MOTORES if loader.motor_ativo(name)},
                    enabled,
                )
                self.assertEqual(loader.dependencias_invalidas(), {})

    def test_editor_only_enables_only_editor_optional_engine(self):
        loader = MotorLoader(perfil="editor_only", argv=[])

        self.assertTrue(loader.motor_ativo("EDITORES"))
        self.assertTrue(loader.motor_ativo("TRADUTOR"))
        for nome in set(CATALOGO_MOTORES) - {"EDITORES", "TRADUTOR"}:
            self.assertFalse(loader.motor_ativo(nome), nome)
        self.assertEqual(loader.dependencias_invalidas(), {})

    def test_file_tree_only_keeps_the_global_translator_available(self):
        loader = MotorLoader(perfil="file_tree_only", argv=[])

        self.assertEqual(loader.motores_solicitados, ("TRADUTOR",))
        self.assertNotIn("FILE_TREE", loader.estados())

    def test_ia_profiles_have_no_required_motor_dependencies(self):
        loader = MotorLoader(perfil="ia_only", argv=[])

        self.assertEqual(
            {name for name in CATALOGO_MOTORES if loader.motor_ativo(name)},
            {"INTELIGENCIA_ARTIFICIAL", "TRADUTOR"},
        )
        self.assertEqual(
            CATALOGO_MOTORES["INTELIGENCIA_ARTIFICIAL"].dependencias, ()
        )
        self.assertEqual(
            CATALOGO_MOTORES["INTELIGENCIA_ARTIFICIAL"].pacote,
            "_MOTORES_.INTELIGENCIA_ARTIFICIAL",
        )
        self.assertEqual(
            CATALOGO_MOTORES["INTELIGENCIA_ARTIFICIAL"].simbolo, "PainelIA"
        )

    def test_disabled_ia_engine_is_not_imported(self):
        loader = MotorLoader(perfil="file_tree_only", argv=[])

        with patch("_NUCLEO_.APP.motor_loader.import_module") as importar:
            with self.assertRaises(MotorDesativado):
                loader.carregar_motor("INTELIGENCIA_ARTIFICIAL")

        importar.assert_not_called()

    def test_editor_ia_profile_enables_editor_and_ia(self):
        loader = MotorLoader(perfil="editor_ia", argv=[])

        self.assertEqual(
            {name for name in CATALOGO_MOTORES if loader.motor_ativo(name)},
            {"EDITORES", "INTELIGENCIA_ARTIFICIAL", "TRADUTOR"},
        )
        self.assertEqual(loader.dependencias_invalidas(), {})

    def test_editor_git_enables_git_without_terminal_or_executable(self):
        loader = MotorLoader(perfil="editor_git", argv=[])

        self.assertTrue(loader.motor_ativo("EDITORES"))
        self.assertTrue(loader.motor_ativo("GITS"))
        for nome in set(CATALOGO_MOTORES) - {
            "EDITORES", "GITS", "TRADUTOR"
        }:
            self.assertFalse(loader.motor_ativo(nome), nome)
        self.assertEqual(loader.dependencias_invalidas(), {})

    def test_editor_terminal_enables_editor_and_terminals(self):
        loader = MotorLoader(perfil="editor_terminal", argv=[])

        for nome in ("EDITORES", "TERMINAIS"):
            self.assertTrue(loader.motor_ativo(nome), nome)
        for nome in set(CATALOGO_MOTORES) - {
            "EDITORES",
            "TERMINAIS",
            "TRADUTOR",
        }:
            self.assertFalse(loader.motor_ativo(nome), nome)
        self.assertEqual(loader.dependencias_invalidas(), {})

    def test_environment_selects_profile_and_cli_overrides_it(self):
        from_environment = MotorLoader(
            ambiente={"HEN_PERFIL_MOTORES": "file_tree_only"},
            argv=[],
        )
        from_cli = MotorLoader(
            ambiente={"HEN_PERFIL_MOTORES": "file_tree_only"},
            argv=["--perfil-motores", "normal"],
        )

        self.assertEqual(from_environment.perfil, "file_tree_only")
        self.assertEqual(from_cli.perfil, "normal")

    def test_disabled_engine_is_not_imported(self):
        loader = MotorLoader(perfil="file_tree_only", argv=[])

        with patch("_NUCLEO_.APP.motor_loader.import_module") as importar:
            with self.assertRaises(MotorDesativado):
                loader.carregar_motor("EDITORES")

        importar.assert_not_called()
        self.assertEqual(loader.estado("EDITORES"), MotorEstado.DESATIVADO)

    def test_dependency_conflict_is_reported_without_auto_enabling(self):
        with tempfile.TemporaryDirectory() as diretorio:
            config_path = Path(diretorio) / "profiles.json"
            config_path.write_text(
                json.dumps({
                    "perfil_ativo": "conflito",
                    "perfis": {
                        "conflito": {
                            "EXECUTAVEL": True,
                            "TERMINAIS": False,
                        }
                    },
                }),
                encoding="utf-8",
            )
            loader = MotorLoader(
                caminho_config=config_path,
                argv=[],
            )

        self.assertEqual(loader.estado("EXECUTAVEL"), MotorEstado.BLOQUEADO)
        self.assertEqual(
            loader.dependencias_invalidas()["EXECUTAVEL"], ("TERMINAIS",)
        )
        with patch("_NUCLEO_.APP.motor_loader.import_module") as importar:
            with self.assertRaises(MotorDependenciaIndisponivel):
                loader.carregar_motor("EXECUTAVEL")
        importar.assert_not_called()

    def test_missing_engine_has_an_explicit_absent_state(self):
        loader = MotorLoader(motores_ativos={"GITS"}, argv=[])
        erro = ModuleNotFoundError(
            "No module named '_MOTORES_.GITS'",
            name="_MOTORES_.GITS",
        )

        with patch(
            "_NUCLEO_.APP.motor_loader.import_module",
            side_effect=erro,
        ):
            with self.assertRaises(MotorAusente):
                loader.carregar_motor("GITS")

        self.assertEqual(loader.estado("GITS"), MotorEstado.AUSENTE)

    def test_internal_import_failure_is_not_misreported_as_missing_motor(self):
        loader = MotorLoader(motores_ativos={"GITS"}, argv=[])
        erro = ModuleNotFoundError("No module named 'PySide6'", name="PySide6")

        with patch(
            "_NUCLEO_.APP.motor_loader.import_module",
            side_effect=erro,
        ):
            with self.assertRaises(MotorFalhou) as capturado:
                loader.carregar_motor("GITS")

        self.assertIs(capturado.exception.erro, erro)
        self.assertEqual(loader.estado("GITS"), MotorEstado.FALHOU)

    def test_legacy_git_adapter_reports_disabled_git(self):
        loader = MotorLoader(perfil="file_tree_only", argv=[])

        resultado = carregar_painel_git(loader)

        self.assertIsInstance(resultado, CapabilityUnavailable)
        self.assertEqual(resultado.capability, "git")
        self.assertIn("GITS", resultado.message)


class TranslatorSelectionTests(unittest.TestCase):
    def setUp(self):
        from _MOTORES_.TRADUTOR import definir_traducao_ativa, traducao_ativa

        self._traducao_anterior = traducao_ativa()
        self.addCleanup(definir_traducao_ativa, self._traducao_anterior)

    def test_selected_translator_is_enabled_for_the_session(self):
        from _MOTORES_.TRADUTOR import traducao_ativa

        loader = MotorLoader(motores_ativos={"TRADUTOR"}, argv=[])
        loader.aplicar_selecao_tradutor()

        self.assertTrue(traducao_ativa())

    def test_unselected_translator_is_disabled_for_the_session(self):
        from _MOTORES_.TRADUTOR import traducao_ativa

        loader = MotorLoader(motores_ativos=set(), argv=[])
        loader.aplicar_selecao_tradutor()

        self.assertFalse(traducao_ativa())


if __name__ == "__main__":
    unittest.main()
