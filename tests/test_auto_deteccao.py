#ao; test_auto_deteccao.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from _MOTORES_.EXECUTAVEL import config, requirements
from _MOTORES_.EXECUTAVEL.exec_local import analise
from _MOTORES_.EXECUTAVEL.release.gerador_workflow import gerar_workflow_release


class AutoDeteccaoTests(unittest.TestCase):
    def test_detection_pipeline_refreshes_requirements_and_analysis_once(self):
        with tempfile.TemporaryDirectory() as temporario:
            raiz = Path(temporario)
            campos = {
                "dependencias": ["requests==2.0"],
                "add_data": [],
                "hidden_imports": [],
            }
            etapas = []
            with (
                patch.object(analise, "gerar_requirements") as gerar_reqs,
                patch.object(
                    analise, "analisar_projeto", return_value=campos
                ) as analisar,
                patch.object(analise, "salvar_campos_auto") as salvar,
                patch.object(analise, "gerar_arvore") as gerar_arvore,
            ):
                resultado = analise.executar_auto_deteccao(
                    str(raiz),
                    ["plugin_dinamico"],
                    "/fake/project/.venv/python",
                    progresso=etapas.append,
                )

            self.assertEqual(resultado, campos)
            gerar_reqs.assert_called_once_with(
                "/fake/project/.venv/python", str(raiz.resolve())
            )
            analisar.assert_called_once()
            salvar.assert_called_once_with(str(raiz.resolve()), campos)
            gerar_arvore.assert_not_called()
            self.assertEqual(len(etapas), 3)

    def test_detection_reports_missing_project_virtualenv(self):
        with tempfile.TemporaryDirectory() as temporario:
            with patch.object(analise, "achar_python_projeto", return_value=None):
                with self.assertRaisesRegex(RuntimeError, "uma .venv"):
                    analise.executar_auto_deteccao(temporario)

    def test_release_detection_updates_only_release_and_adds_frozen_packages(self):
        with tempfile.TemporaryDirectory() as temporario:
            raiz = Path(temporario)
            (raiz / "main.py").write_text(
                "from PySide6 import QtWidgets\n",
                encoding="utf-8",
            )
            assets = raiz / "assets"
            assets.mkdir()
            (assets / "style.qss").write_text("QWidget {}", encoding="utf-8")
            (raiz / "requirements.txt").write_text(
                "root-package==1.0\n",
                encoding="utf-8",
            )
            (raiz / ".gitignore").write_text(".hen/\n", encoding="utf-8")
            config.salvar_config_release(
                str(raiz),
                {
                    "nome": "Desktop",
                    "requirements": [
                        "manual-package==3.0",
                        "requests==0.1",
                    ],
                },
            )
            resultado_pip = SimpleNamespace(
                returncode=0,
                stdout="PySide6==6.8.1\nrequests==2.32.0\n",
                stderr="",
            )

            with (
                patch.object(
                    requirements.subprocess,
                    "run",
                    return_value=resultado_pip,
                ) as executar_pip,
                patch.object(
                    analise,
                    "gerar_hidden_imports",
                    return_value=["PySide6.QtWidgets"],
                ),
            ):
                campos = analise.executar_auto_deteccao(
                    str(raiz),
                    ["manual-package==3.0", "requests==0.1"],
                    "/fake/project/.venv/python",
                    modo="release",
                )

            caminho_release = (
                raiz / ".hen" / "release" / "release.json"
            )
            release = config.ler_config_release_se_existir(str(raiz))
            requisitos = release["requirements"]
            executar_pip.assert_called_once()
            self.assertEqual(
                Path(executar_pip.call_args.kwargs["cwd"]),
                raiz.resolve(),
            )
            self.assertEqual(
                Path(executar_pip.call_args.args[0][0]),
                Path("/fake/project/.venv/python"),
            )
            self.assertEqual(
                Path(
                    # The generated requirements file stays in the Release mode.
                    raiz / ".hen" / "release" / "requirements.txt"
                ).read_text(encoding="utf-8").splitlines(),
                requisitos,
            )
            self.assertIn("PySide6==6.8.1", requisitos)
            self.assertIn("requests==2.32.0", requisitos)
            self.assertNotIn(
                "PySide6",
                (raiz / "requirements.txt").read_text(encoding="utf-8"),
            )
            self.assertIn("root-package==1.0", requisitos)
            self.assertIn("manual-package==3.0", requisitos)
            self.assertEqual(
                sum(item.casefold().startswith("requests") for item in requisitos),
                1,
            )
            self.assertIn("PySide6==6.8.1", campos["dependencias"])
            self.assertIn("PySide6.QtWidgets", release["hidden_imports"])
            self.assertTrue(any(
                item["origem"] == "assets/style.qss"
                for item in release["add_data"]
            ))
            self.assertTrue(caminho_release.is_file())
            self.assertFalse(
                (raiz / ".hen" / "executavel" / "executavel.json").exists()
            )
            self.assertFalse(
                (raiz / ".hen" / "executavel" / "requirements.txt").exists()
            )
            self.assertTrue(
                (raiz / ".hen" / "release" / "arvore.txt").is_file()
            )
            gerar_workflow_release(str(raiz))
            self.assertIn(
                "PySide6==6.8.1",
                (
                    raiz / ".hen" / "release" / "requirements.txt"
                ).read_text(encoding="utf-8"),
            )


if __name__ == "__main__":
    unittest.main()
