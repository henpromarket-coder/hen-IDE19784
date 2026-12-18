#ao; test_venv_criacao_projeto.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from COMPARTILHADO_.processos.ambiente_python_projeto import (
    preparar_ambiente_python_projeto,
)
from COMPARTILHADO_.processos.venv_projeto import (
    criar_venv_projeto,
    python_global_sistema,
    python_venv_projeto,
)


class CriacaoVenvProjetoTests(unittest.TestCase):
    def _caminho_python_venv(self, projeto):
        if os.name == "nt":
            return Path(projeto) / ".venv" / "Scripts" / "python.exe"
        return Path(projeto) / ".venv" / "bin" / "python"

    def test_cria_com_o_python_selecionado(self):
        with tempfile.TemporaryDirectory() as tmp:
            projeto = Path(tmp) / "projeto"
            projeto.mkdir()
            python_selecionado = Path(tmp) / "python-selecionado"
            python_selecionado.touch()

            def simular_venv(comando, **_kwargs):
                self.assertEqual(comando[0], str(python_selecionado))
                self.assertEqual(comando[1:3], ["-m", "venv"])
                self._caminho_python_venv(projeto).parent.mkdir(
                    parents=True, exist_ok=True
                )
                self._caminho_python_venv(projeto).touch()
                return type("Resultado", (), {"returncode": 0, "stderr": "", "stdout": ""})()

            with patch(
                "COMPARTILHADO_.processos.venv_projeto.subprocess.run",
                side_effect=simular_venv,
            ) as executar:
                resultado = criar_venv_projeto(str(projeto), str(python_selecionado))

            self.assertEqual(resultado, str(self._caminho_python_venv(projeto)))
            executar.assert_called_once()

    def test_preserva_venv_valida_existente_sem_recriar(self):
        with tempfile.TemporaryDirectory() as tmp:
            projeto = Path(tmp) / "projeto"
            projeto.mkdir()
            python_venv = self._caminho_python_venv(projeto)
            python_venv.parent.mkdir(parents=True)
            python_venv.touch()
            python_selecionado = Path(tmp) / "python-selecionado"
            python_selecionado.touch()

            with patch(
                "COMPARTILHADO_.processos.venv_projeto.subprocess.run"
            ) as executar:
                resultado = criar_venv_projeto(
                    str(projeto), str(python_selecionado)
                )

            self.assertEqual(resultado, str(python_venv))
            executar.assert_not_called()

    def test_nao_apaga_venv_incompleta(self):
        with tempfile.TemporaryDirectory() as tmp:
            projeto = Path(tmp) / "projeto"
            projeto.mkdir()
            pasta_venv = projeto / ".venv"
            pasta_venv.mkdir()
            marcador = pasta_venv / "preservar.txt"
            marcador.write_text("dados existentes", encoding="utf-8")
            python_selecionado = Path(tmp) / "python-selecionado"
            python_selecionado.touch()

            with self.assertRaises(FileExistsError):
                criar_venv_projeto(str(projeto), str(python_selecionado))

            self.assertEqual(marcador.read_text(encoding="utf-8"), "dados existentes")
            self.assertEqual(python_venv_projeto(str(projeto)), "")

    def test_resolve_python_global_sem_usar_venv_da_ide(self):
        with tempfile.TemporaryDirectory() as tmp:
            python_global = Path(tmp) / "Python" / "python"
            python_global.parent.mkdir()
            python_global.touch()
            prefixo_ide = Path(tmp) / "ide" / ".venv"

            with (
                patch(
                    "COMPARTILHADO_.processos.venv_projeto.shutil.which",
                    return_value=str(python_global),
                ),
                patch(
                    "COMPARTILHADO_.processos.venv_projeto.sys.prefix",
                    str(prefixo_ide),
                ),
                patch(
                    "COMPARTILHADO_.processos.venv_projeto.sys.base_prefix",
                    str(Path(tmp) / "base"),
                ),
            ):
                resultado = python_global_sistema({"PATH": tmp})

            self.assertEqual(resultado, str(python_global))

    def test_python_global_nao_substitui_python_da_venv_do_projeto(self):
        with tempfile.TemporaryDirectory() as tmp:
            python_global = Path(tmp) / "Python" / "python"
            python_global.parent.mkdir()
            python_global.touch()

            with self.assertRaisesRegex(ValueError, "só pode ser executado pelo Python"):
                preparar_ambiente_python_projeto(
                    str(python_global),
                    {
                        "PATH": tmp,
                        "VIRTUAL_ENV": str(Path(tmp) / "ide" / ".venv"),
                        "PYTHONPATH": "caminho-da-ide",
                    },
                )

    def test_pacotes_global_compativel_sao_fallback_de_import(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            projeto_venv = raiz / "projeto" / ".venv"
            global_venv = raiz / "appdata" / "_venv_hen_"

            if os.name == "nt":
                python_projeto = projeto_venv / "Scripts" / "python.exe"
                site_projeto = projeto_venv / "Lib" / "site-packages"
                site_global = global_venv / "Lib" / "site-packages"
            else:
                python_projeto = projeto_venv / "bin" / "python"
                site_projeto = projeto_venv / "lib" / "python3.12" / "site-packages"
                site_global = global_venv / "lib" / "python3.12" / "site-packages"

            python_projeto.parent.mkdir(parents=True)
            python_projeto.touch()
            (projeto_venv / "pyvenv.cfg").write_text(
                "version = 3.12.4\n", encoding="utf-8"
            )
            site_projeto.mkdir(parents=True)
            (global_venv / "pyvenv.cfg").parent.mkdir(parents=True)
            (global_venv / "pyvenv.cfg").write_text(
                "version = 3.12.8\n", encoding="utf-8"
            )
            site_global.mkdir(parents=True)

            with patch("COMPARTILHADO_.APPDATA.appdata") as appdata:
                appdata.venv_compartilhada_existe = True
                appdata.venv_compartilhada = str(global_venv)
                ambiente = preparar_ambiente_python_projeto(
                    str(python_projeto), {"PATH": "system-path"}
                )

            self.assertEqual(
                ambiente["PYTHONPATH"].split(os.pathsep),
                [str(site_projeto), str(site_global)],
            )

    def test_pacotes_global_incompativeis_sao_ignorados(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            projeto_venv = raiz / "projeto" / ".venv"
            global_venv = raiz / "appdata" / "_venv_hen_"

            if os.name == "nt":
                python_projeto = projeto_venv / "Scripts" / "python.exe"
                site_projeto = projeto_venv / "Lib" / "site-packages"
                site_global = global_venv / "Lib" / "site-packages"
            else:
                python_projeto = projeto_venv / "bin" / "python"
                site_projeto = projeto_venv / "lib" / "python3.12" / "site-packages"
                site_global = global_venv / "lib" / "python3.11" / "site-packages"

            python_projeto.parent.mkdir(parents=True)
            python_projeto.touch()
            (projeto_venv / "pyvenv.cfg").write_text(
                "version = 3.12.4\n", encoding="utf-8"
            )
            site_projeto.mkdir(parents=True)
            (global_venv / "pyvenv.cfg").parent.mkdir(parents=True)
            (global_venv / "pyvenv.cfg").write_text(
                "version = 3.11.9\n", encoding="utf-8"
            )
            site_global.mkdir(parents=True)

            with patch("COMPARTILHADO_.APPDATA.appdata") as appdata:
                appdata.venv_compartilhada_existe = True
                appdata.venv_compartilhada = str(global_venv)
                ambiente = preparar_ambiente_python_projeto(
                    str(python_projeto), {"PATH": "system-path"}
                )

            self.assertEqual(
                ambiente["PYTHONPATH"].split(os.pathsep),
                [str(site_projeto)],
            )


if __name__ == "__main__":
    unittest.main()
