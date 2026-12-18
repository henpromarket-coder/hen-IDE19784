import ast
import glob
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


ROOT = Path(__file__).parents[1]


def _extrair_funcoes():
    caminho = (
        ROOT
        / "_MOTORES_"
        / "EDITORES"
        / "Funcionalidades"
        / "ir_para_definicao.py"
    )
    arvore = ast.parse(caminho.read_text(encoding="utf-8"), filename=str(caminho))
    nomes = {
        "_arquivo_fonte_valido",
        "_candidatos_modulo",
        "_site_packages_projeto",
        "_resolver_fonte_site_packages",
        "_resolver_fonte_instalado",
    }
    corpo = [
        node for node in arvore.body
        if isinstance(node, ast.FunctionDef) and node.name in nomes
    ]
    namespace = {
        "json": json,
        "glob": glob,
        "os": os,
        "subprocess": subprocess,
        "sys": sys,
        "_ARQ": "teste",
        "log": SimpleNamespace(aviso=lambda *args: None),
    }
    exec(
        compile(ast.Module(body=corpo, type_ignores=[]), str(caminho), "exec"),
        namespace,
    )
    return namespace


class TesteResolucaoDefinicaoCongelada(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.funcoes = _extrair_funcoes()

    def test_rejeita_arquivo_dentro_do_meipass_frozen(self):
        valido = self.funcoes["_arquivo_fonte_valido"]
        with tempfile.TemporaryDirectory() as temp:
            antigo_frozen = getattr(sys, "frozen", None)
            antigo_meipass = getattr(sys, "_MEIPASS", None)
            try:
                sys.frozen = True
                sys._MEIPASS = temp
                caminho = os.path.join(
                    temp,
                    "COMPARTILHADO_",
                    "APPDATA",
                    "__init__.py",
                )
                os.makedirs(os.path.dirname(caminho), exist_ok=True)
                Path(caminho).write_text("# pacote", encoding="utf-8")
                self.assertFalse(valido(caminho))
            finally:
                if antigo_frozen is None:
                    delattr(sys, "frozen")
                else:
                    sys.frozen = antigo_frozen
                if antigo_meipass is None:
                    delattr(sys, "_MEIPASS")
                else:
                    sys._MEIPASS = antigo_meipass

    def test_resolve_modulo_e_pacote_no_projeto(self):
        candidatos = self.funcoes["_candidatos_modulo"]
        with tempfile.TemporaryDirectory() as projeto:
            atual = os.path.join(projeto, "main.py")
            lista_modulo = candidatos(
                projeto,
                atual,
                "COMPARTILHADO_.APPDATA.gerenciador",
            )
            lista_pacote = candidatos(
                projeto,
                atual,
                "COMPARTILHADO_.APPDATA",
            )

            self.assertIn(
                os.path.join(
                    projeto,
                    "COMPARTILHADO_",
                    "APPDATA",
                    "gerenciador.py",
                ),
                lista_modulo,
            )
            self.assertIn(
                os.path.join(
                    projeto,
                    "COMPARTILHADO_",
                    "APPDATA",
                    "__init__.py",
                ),
                lista_pacote,
            )

    def test_busca_dependencia_com_o_python_da_venv_do_projeto(self):
        resolver = self.funcoes["_resolver_fonte_instalado"]
        with tempfile.TemporaryDirectory() as projeto:
            relativo_python = (
                Path(".venv") / "Scripts" / "python.exe"
                if os.name == "nt"
                else Path(".venv") / "bin" / "python"
            )
            python_venv = Path(projeto) / relativo_python
            python_venv.parent.mkdir(parents=True)
            python_venv.touch()
            origem = Path(projeto) / ".venv" / "lib" / "site-packages" / "pacote" / "__init__.py"
            origem.parent.mkdir(parents=True)
            origem.write_text("# fonte do pacote", encoding="utf-8")
            resposta = json.dumps({"origin": str(origem), "locations": []})
            processo = SimpleNamespace(returncode=0, stdout=resposta, stderr="")

            with patch("subprocess.run", return_value=processo) as executar:
                resultado = resolver("pacote", projeto)

            self.assertEqual(resultado, str(origem))
            comando = executar.call_args.args[0]
            self.assertEqual(comando[0], str(python_venv))
            self.assertEqual(comando[1], "-S")
            self.assertIn("PathFinder.find_spec", comando[3])

    def test_modulo_sem_arquivo_fonte_nao_e_resolvido(self):
        resolver = self.funcoes["_resolver_fonte_instalado"]
        with tempfile.TemporaryDirectory() as projeto:
            relativo_python = (
                Path(".venv") / "Scripts" / "python.exe"
                if os.name == "nt"
                else Path(".venv") / "bin" / "python"
            )
            python_venv = Path(projeto) / relativo_python
            python_venv.parent.mkdir(parents=True)
            python_venv.touch()
            processo = SimpleNamespace(returncode=0, stdout="", stderr="")

            with patch("subprocess.run", return_value=processo):
                resultado = resolver("sys", projeto)

            self.assertIsNone(resultado)

    def test_busca_modulo_na_site_packages_sem_subprocesso(self):
        resolver = self.funcoes["_resolver_fonte_site_packages"]
        with tempfile.TemporaryDirectory() as projeto:
            site_packages = (
                Path(".venv") / "Lib" / "site-packages"
                if os.name == "nt"
                else Path(".venv") / "lib" / "python3.14" / "site-packages"
            )
            origem = Path(projeto) / site_packages / "pacote" / "modulo.py"
            origem.parent.mkdir(parents=True)
            origem.write_text("# fonte do modulo", encoding="utf-8")

            self.assertEqual(
                resolver("pacote.modulo", projeto),
                str(origem),
            )

    def test_python_venv_resolve_fonte_da_stdlib_sem_importar(self):
        resolver = self.funcoes["_resolver_fonte_instalado"]
        with tempfile.TemporaryDirectory() as projeto:
            with patch(
                "COMPARTILHADO_.processos.venv_projeto.python_venv_projeto",
                return_value=sys.executable,
            ):
                fonte_os = resolver("os", projeto)
                fonte_sys = resolver("sys", projeto)

            self.assertTrue(fonte_os and fonte_os.endswith(f"{os.sep}os.py"))
            self.assertIsNone(fonte_sys)


if __name__ == "__main__":
    unittest.main()
