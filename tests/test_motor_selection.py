#ao; test_motor_selection.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import os
import unittest
from pathlib import Path
from unittest.mock import patch

from _NUCLEO_.APP.motor_loader import (
    CATALOGO_MOTORES,
    MOTORES_DIAGNOSTICO,
    PRESETS_MOTORES,
    MotorLoader,
    dependencias_faltantes,
)


class MotorSelectionTests(unittest.TestCase):
    def test_catalog_exposes_friendly_names_and_descriptions_for_all_engines(self):
        self.assertEqual(
            {motor for _label, motor in MOTORES_DIAGNOSTICO},
            set(CATALOGO_MOTORES),
        )
        for motor, spec in CATALOGO_MOTORES.items():
            with self.subTest(motor=motor):
                self.assertTrue(spec.nome_exibicao)
                self.assertTrue(spec.descricao)

    def test_quick_presets_match_the_picker_combinations(self):
        self.assertEqual(
            PRESETS_MOTORES,
            {
                "Todos": frozenset(CATALOGO_MOTORES),
                "Só Editor": frozenset({"EDITORES", "TRADUTOR"}),
                "Editor + IA": frozenset({
                    "EDITORES", "INTELIGENCIA_ARTIFICIAL", "TRADUTOR",
                }),
                "Editor + SAC": frozenset({
                    "EDITORES", "SAC", "TRADUTOR",
                }),
                "Editor + Git": frozenset({
                    "EDITORES", "GITS", "TRADUTOR",
                }),
                "Editor + Terminal": frozenset({
                    "EDITORES", "TERMINAIS", "TRADUTOR",
                }),
                "Só IA": frozenset({"INTELIGENCIA_ARTIFICIAL", "TRADUTOR"}),
                "Só SAC": frozenset({"SAC", "TRADUTOR"}),
                "Só Navegador": frozenset({"NAVEGADOR", "TRADUTOR"}),
                "Editor + Navegador": frozenset({
                    "EDITORES", "NAVEGADOR", "TRADUTOR",
                }),
            },
        )

    def test_explicit_selection_overrides_profile_without_enabling_extras(self):
        loader = MotorLoader(
            perfil="normal",
            motores_ativos={"FILE_TREE", "EDITORES", "SAC"},
            ambiente={},
            argv=[],
        )

        self.assertEqual(
            loader.motores_solicitados,
            ("EDITORES", "SAC"),
        )
        self.assertEqual(loader.origem_perfil, "seletor visual")
        self.assertEqual(
            {nome for nome in CATALOGO_MOTORES if loader.motor_ativo(nome)},
            {"EDITORES", "SAC"},
        )

    def test_empty_explicit_selection_disables_every_engine(self):
        loader = MotorLoader(
            perfil="normal",
            motores_ativos=(),
            ambiente={},
            argv=[],
        )

        self.assertEqual(loader.motores_solicitados, ())
        self.assertFalse(any(loader.motor_ativo(nome) for nome in CATALOGO_MOTORES))

    def test_visual_selection_takes_precedence_over_invalid_saved_profile(self):
        loader = MotorLoader(
            motores_ativos={"SAC"},
            ambiente={"HEN_PERFIL_MOTORES": "perfil_inexistente"},
            argv=["--perfil-motores=perfil_inexistente"],
        )

        self.assertEqual(loader.perfil, "normal")
        self.assertEqual(loader.origem_perfil, "seletor visual")
        self.assertEqual(loader.motores_solicitados, ("SAC",))

    def test_git_does_not_require_another_optional_engine(self):
        selected = {"GITS"}

        self.assertEqual(dependencias_faltantes(selected), {})
        self.assertEqual(selected, {"GITS"})

        loader = MotorLoader(
            perfil="normal",
            motores_ativos=selected,
            ambiente={},
            argv=[],
        )
        self.assertEqual(loader.motores_solicitados, ("GITS",))
        self.assertEqual(loader.dependencias_invalidas(), {})
        self.assertTrue(loader.motor_ativo("GITS"))

    def test_new_project_process_receives_exact_picker_selection(self):
        from _NUCLEO_.APP.Boas_Vindas import lancador_projeto

        selection = ("EDITORES", "SAC")
        processo = type("ProcessoFake", (), {"pid": 123, "wait": lambda self: 0})()
        with (
            patch.object(
                lancador_projeto.subprocess, "Popen", return_value=processo
            ) as popen,
            patch.object(lancador_projeto.threading, "Thread") as thread,
        ):
            lancador_projeto.abrir_projeto_novo_processo(
                "/tmp/projeto", motores_ativos=selection
            )

        command = popen.call_args.args[0]
        options = popen.call_args.kwargs
        raiz = Path(lancador_projeto.__file__).resolve().parents[3]
        self.assertEqual(command[-1], "--motores-ativos=EDITORES,SAC")
        self.assertEqual(Path(command[1]), raiz / "main.py")
        self.assertEqual(Path(options["cwd"]), raiz)
        self.assertIn(
            str(raiz),
            options["env"]["PYTHONPATH"].split(os.pathsep),
        )
        self.assertTrue(thread.called)

    def test_nonzero_child_exit_is_logged(self):
        from _NUCLEO_.APP.Boas_Vindas import lancador_projeto

        processo = type("ProcessoFake", (), {"wait": lambda self: 17})()
        with patch.object(lancador_projeto, "_log") as log:
            lancador_projeto._monitorar_saida_processo(
                processo, ["python", "main.py"]
            )

        log.assert_called_once()
        self.assertTrue(log.call_args.kwargs["erro"])
        self.assertIn("código 17", log.call_args.args[1])


if __name__ == "__main__":
    unittest.main()
