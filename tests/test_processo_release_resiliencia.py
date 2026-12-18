#ao; test_processo_release_resiliencia.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import ast
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


class _SignalRecorder:
    def __init__(self):
        self.values = []

    def emit(self, *values):
        self.values.append(values)


class _LocalGitHost:
    def __init__(self):
        self.commands = []

    def run_git(self, arguments, project_path, authenticated=False):
        arguments = list(arguments)
        self.commands.append((arguments, authenticated))
        resultado = subprocess.run(
            ["git", *arguments],
            cwd=project_path,
            text=True,
            capture_output=True,
            check=False,
        )
        return SimpleNamespace(
            ok=resultado.returncode == 0,
            saida=resultado.stdout,
            erro=resultado.stderr,
        )


@unittest.skipUnless(shutil.which("git"), "Git não está instalado")
class ProcessoReleaseResilienciaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raiz = Path(__file__).resolve().parents[1]
        arquivo = (
            raiz
            / "_MOTORES_"
            / "EXECUTAVEL"
            / "release"
            / "processo_release.py"
        )

        qt_core = types.ModuleType("PySide6.QtCore")
        qt_core.Signal = lambda *_args, **_kwargs: None
        pyside = types.ModuleType("PySide6")
        pyside.QtCore = qt_core

        thread_module = types.ModuleType(
            "COMPARTILHADO_.THREAD.thread_segura"
        )

        class ThreadStub:
            def __init__(self, *_args, **_kwargs):
                pass

            def isInterruptionRequested(self):
                return False

            def requestInterruption(self):
                pass

        thread_module._ThreadSegura = ThreadStub
        stubs = {
            "PySide6": pyside,
            "PySide6.QtCore": qt_core,
            "COMPARTILHADO_.THREAD.thread_segura": thread_module,
        }
        spec = importlib.util.spec_from_file_location(
            "_processo_release_resiliencia_test",
            arquivo,
        )
        modulo = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, stubs):
            spec.loader.exec_module(modulo)
        cls._thread_release = modulo.ProcessoReleaseThread

    @staticmethod
    def _metodo(caminho, nome):
        arvore = ast.parse(Path(caminho).read_text(encoding="utf-8"))
        return next(
            no
            for no in ast.walk(arvore)
            if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef))
            and no.name == nome
        )

    @staticmethod
    def _finalmente_do_metodo(metodo):
        return next(
            no.finalbody
            for no in ast.walk(metodo)
            if isinstance(no, ast.Try) and no.finalbody
        )

    @staticmethod
    def _nomes_chamados(arvores):
        return {
            no.func.attr
            for arvore in arvores
            for no in ast.walk(arvore)
            if isinstance(no, ast.Call) and isinstance(no.func, ast.Attribute)
        }

    @staticmethod
    def _atributo_zerado(arvores, nome):
        return any(
            isinstance(alvo, ast.Attribute)
            and alvo.attr == nome
            and isinstance(no.value, ast.Constant)
            and no.value.value is False
            for arvore in arvores
            for no in ast.walk(arvore)
            if isinstance(no, ast.Assign)
            for alvo in no.targets
        )

    def _git(self, cwd, *arguments, check=True):
        resultado = subprocess.run(
            ["git", *arguments],
            cwd=cwd,
            text=True,
            capture_output=True,
            check=False,
        )
        if check and resultado.returncode:
            self.fail(
                f"git {' '.join(arguments)} falhou: "
                f"{resultado.stdout}\n{resultado.stderr}"
            )
        return resultado

    def _criar_repositorios_divergentes(self, conflito):
        temporario = tempfile.TemporaryDirectory()
        raiz = Path(temporario.name)
        remoto = raiz / "origin.git"
        local = raiz / "local"
        clone_remoto = raiz / "clone-remoto"
        remoto.mkdir()
        local.mkdir()

        self._git(raiz, "init", "--bare", str(remoto))
        self._git(local, "init")
        self._git(local, "checkout", "-b", "main")
        self._git(local, "config", "user.name", "Teste Release")
        self._git(
            local,
            "config",
            "user.email",
            "release@example.invalid",
        )

        config_release = local / ".hen" / "release" / "release.json"
        workflow = (
            local
            / ".github"
            / "workflows"
            / "release-executavel.yml"
        )
        config_release.parent.mkdir(parents=True)
        workflow.parent.mkdir(parents=True)
        config_release.write_text("nome: base\nversao: 1.0.0\n", encoding="utf-8")
        workflow.write_text("name: workflow base\n", encoding="utf-8")
        self._git(local, "add", ".")
        self._git(local, "commit", "-m", "base")
        self._git(local, "remote", "add", "origin", str(remoto))
        self._git(local, "push", "-u", "origin", "main")
        self._git(
            raiz,
            "clone",
            "--branch",
            "main",
            str(remoto),
            str(clone_remoto),
        )
        self._git(clone_remoto, "config", "user.name", "Teste Release")
        self._git(
            clone_remoto,
            "config",
            "user.email",
            "release@example.invalid",
        )

        config_release.write_text(
            "nome: release-local\nversao: 2.0.0\n",
            encoding="utf-8",
        )
        workflow.write_text("name: workflow local\n", encoding="utf-8")
        self._git(local, "add", ".")
        self._git(local, "commit", "-m", "arquivos de release locais")
        self._git(local, "tag", "-a", "v2.1.0", "-m", "Release v2.1.0")

        if conflito:
            config_clone = (
                clone_remoto / ".hen" / "release" / "release.json"
            )
            config_clone.write_text(
                "nome: release-remoto\nversao: 1.5.0\n",
                encoding="utf-8",
            )
            self._git(clone_remoto, "add", ".")
            self._git(clone_remoto, "commit", "-m", "alteração conflitante")
        else:
            (clone_remoto / "alteracao-remota.txt").write_text(
                "commit remoto\n",
                encoding="utf-8",
            )
            self._git(clone_remoto, "add", ".")
            self._git(clone_remoto, "commit", "-m", "alteração remota")
        self._git(clone_remoto, "push", "origin", "main")

        config_release.write_text(
            "nome: release-local-nao-commitado\nversao: 2.1.0\n",
            encoding="utf-8",
        )
        workflow.write_text(
            "name: workflow local nao commitado\n",
            encoding="utf-8",
        )
        return temporario, raiz, remoto, local, config_release, workflow

    def _worker(self, local, host):
        worker = self._thread_release(
            str(local),
            "v2.1.0",
            [".github/workflows/release-executavel.yml"],
            host,
        )
        worker.linha = _SignalRecorder()
        return worker

    def test_divergencia_rebaseia_com_autostash_e_reenvia(self):
        temporario, _, remoto, local, config_release, workflow = (
            self._criar_repositorios_divergentes(conflito=False)
        )
        self.addCleanup(temporario.cleanup)
        host = _LocalGitHost()
        worker = self._worker(local, host)

        worker._push_branch_resiliente(str(remoto), "main", "v2.1.0")

        self.assertEqual(
            config_release.read_text(encoding="utf-8"),
            "nome: release-local-nao-commitado\nversao: 2.1.0\n",
        )
        self.assertEqual(
            workflow.read_text(encoding="utf-8"),
            "name: workflow local nao commitado\n",
        )
        self.assertTrue((local / "alteracao-remota.txt").is_file())
        self.assertIn(
            ["pull", "--rebase", "--autostash", "origin", "main"],
            [comando for comando, _autenticado in host.commands],
        )
        self.assertEqual(host.commands[0][0], ["fetch", "origin", "main"])
        pushes = [
            comando
            for comando, _autenticado in host.commands
            if comando and comando[0] == "push"
        ]
        self.assertEqual(pushes[0][:2], ["push", "-u"])
        self.assertEqual(pushes[1][:2], ["push", "--follow-tags"])
        self.assertEqual(
            self._git(local, "rev-parse", "v2.1.0^{commit}").stdout.strip(),
            self._git(local, "rev-parse", "HEAD").stdout.strip(),
        )
        self.assertEqual(
            self._git(remoto, "rev-parse", "refs/tags/v2.1.0^{}").stdout.strip(),
            self._git(local, "rev-parse", "HEAD").stdout.strip(),
        )
        self.assertFalse(
            any(
                comando[0] == "push" and "--force" in comando
                for comando, _autenticado in host.commands
            )
        )
        publicado = self._git(
            remoto,
            "show",
            "main:.github/workflows/release-executavel.yml",
        )
        self.assertEqual(publicado.stdout, "name: workflow local\n")

    def test_conflito_aborta_rebase_e_preserva_arquivos_locais(self):
        temporario, _, remoto, local, config_release, workflow = (
            self._criar_repositorios_divergentes(conflito=True)
        )
        self.addCleanup(temporario.cleanup)
        host = _LocalGitHost()
        worker = self._worker(local, host)

        with self.assertRaisesRegex(
            RuntimeError,
            "histórico local.*divergiu do GitHub",
        ) as erro:
            worker._push_branch_resiliente(str(remoto), "main", "v2.1.0")

        self.assertIn("foi abortado", str(erro.exception))
        self.assertIn("Git → GitHub → Baixar", str(erro.exception))
        self.assertEqual(
            config_release.read_text(encoding="utf-8"),
            "nome: release-local-nao-commitado\nversao: 2.1.0\n",
        )
        self.assertEqual(
            workflow.read_text(encoding="utf-8"),
            "name: workflow local nao commitado\n",
        )
        rebase_path = self._git(
            local,
            "rev-parse",
            "--git-path",
            "rebase-merge",
        ).stdout.strip()
        self.assertFalse((local / rebase_path).exists())
        comandos = [comando for comando, _autenticado in host.commands]
        self.assertIn(["rebase", "--abort"], comandos)
        self.assertFalse(
            any(
                comando[0] == "push" and "--force" in comando
                for comando in comandos
            )
        )
        self.assertEqual(
            self._git(local, "rev-parse", "v2.1.0^{commit}").stdout.strip(),
            self._git(local, "rev-parse", "HEAD").stdout.strip(),
        )
        remoto_atual = self._git(
            local,
            "show",
            "origin/main:.hen/release/release.json",
        )
        self.assertEqual(
            remoto_atual.stdout,
            "nome: release-remoto\nversao: 1.5.0\n",
        )

    def test_primeiro_envio_continua_quando_branch_remota_nao_existe(self):
        with tempfile.TemporaryDirectory() as temporario:
            raiz = Path(temporario)
            remoto = raiz / "origin.git"
            local = raiz / "local"
            remoto.mkdir()
            local.mkdir()
            self._git(raiz, "init", "--bare", str(remoto))
            self._git(local, "init")
            self._git(local, "checkout", "-b", "main")
            self._git(local, "config", "user.name", "Teste Release")
            self._git(
                local,
                "config",
                "user.email",
                "release@example.invalid",
            )
            (local / "main.py").write_text("print('release')\n", encoding="utf-8")
            self._git(local, "add", ".")
            self._git(local, "commit", "-m", "release inicial")
            self._git(local, "remote", "add", "origin", str(remoto))
            host = _LocalGitHost()
            worker = self._worker(local, host)

            worker._push_branch_resiliente(str(remoto), "main")

            self.assertEqual(
                self._git(remoto, "rev-parse", "refs/heads/main").returncode,
                0,
            )
            self.assertIn("fetch", host.commands[0][0])

    def test_run_emite_sinal_de_falha_em_finally(self):
        class HostQueFalha:
            def github_session_available(self):
                raise RuntimeError("erro simulado no host")

        worker = self._thread_release(
            "/tmp/projeto",
            "v1.0.0",
            [],
            HostQueFalha(),
        )
        worker.linha = _SignalRecorder()
        worker.concluido = _SignalRecorder()

        worker.run()

        self.assertEqual(
            worker.concluido.values,
            [(False, "erro simulado no host")],
        )

    def test_prepara_readme_privado_ou_externo_e_o_inclui_nos_arquivos(self):
        for destino_externo, url, repositorio_esperado in (
            (
                None,
                "https://github.com/private-owner/private-code.git",
                "private-owner/private-code",
            ),
            (
                {
                    "habilitado": True,
                    "owner": "public-owner",
                    "nome": "public-releases",
                },
                "https://github.com/private-owner/private-code.git",
                "public-owner/public-releases",
            ),
        ):
            with self.subTest(repositorio=repositorio_esperado):
                with tempfile.TemporaryDirectory() as temporario:
                    raiz = Path(temporario)
                    pasta_release = raiz / ".hen" / "release"
                    pasta_release.mkdir(parents=True)
                    (pasta_release / "release.json").write_text(
                        json.dumps({"nome": "Meu Aplicativo"}),
                        encoding="utf-8",
                    )
                    worker = self._thread_release(
                        str(raiz),
                        "v1.2.3",
                        [".github/workflows/release-executavel.yml"],
                        None,
                        release_externo=destino_externo,
                    )
                    worker.linha = _SignalRecorder()

                    worker._atualizar_readme_release(url)

                    readme = (raiz / "README.md").read_text(encoding="utf-8")
                    self.assertIn(
                        f"https://github.com/{repositorio_esperado}/releases/latest",
                        readme,
                    )
                    self.assertIn(
                        f"https://github.com/{repositorio_esperado}/releases/"
                        "download/v1.2.3/Meu-Aplicativo.exe",
                        readme,
                    )
                    self.assertIn("README.md", worker._arquivos)

    def test_run_atualiza_readme_antes_de_preparar_arquivos_para_commit(self):
        raiz = Path(__file__).resolve().parents[1]
        metodo_run = self._metodo(
            raiz / "_MOTORES_/EXECUTAVEL/release/processo_release.py",
            "run",
        )
        chamadas = []
        for no in ast.walk(metodo_run):
            if (
                not isinstance(no, ast.Call)
                or not isinstance(no.func, ast.Attribute)
                or no.func.attr not in {"_atualizar_readme_release", "run_git"}
            ):
                continue
            primeiro_argumento = None
            if (
                no.func.attr == "run_git"
                and no.args
                and isinstance(no.args[0], ast.List)
                and no.args[0].elts
                and isinstance(no.args[0].elts[0], ast.Constant)
            ):
                primeiro_argumento = no.args[0].elts[0].value
            chamadas.append((no.lineno, no.func.attr, primeiro_argumento))
        chamadas.sort()
        atualizar = next(
            linha
            for linha, nome, _primeiro_argumento in chamadas
            if nome == "_atualizar_readme_release"
        )
        preparar = next(
            linha
            for linha, nome, primeiro_argumento in chamadas
            if nome == "run_git" and primeiro_argumento == "add"
        )

        self.assertLess(atualizar, preparar)

    def test_finalizadores_ui_liberam_estado_botoes_e_cursor(self):
        raiz = Path(__file__).resolve().parents[1]
        explorer = self._metodo(
            raiz / "_MOTORES_/EXECUTAVEL/executavel_explorer.py",
            "_ao_release_concluido",
        )
        git_ui = self._metodo(
            raiz / "_MOTORES_/GITS/c__git_ui_projeto/_projeto.py",
            "_finalizar_cancelamento_git",
        )
        finalizer_explorer = self._finalmente_do_metodo(explorer)
        finalizer_git = self._finalmente_do_metodo(git_ui)

        self.assertTrue(
            self._atributo_zerado(
                finalizer_explorer,
                "_operacao_em_andamento",
            )
        )
        self.assertTrue(
            {"_travar_btn_build", "_restaurar_cursor_release"}
            <= self._nomes_chamados(finalizer_explorer)
        )
        self.assertTrue(
            self._atributo_zerado(
                finalizer_git,
                "_operacao_em_andamento",
            )
        )
        self.assertTrue(
            {"_bloquear_botoes", "_restaurar_cursor_operacao_git"}
            <= self._nomes_chamados(finalizer_git)
        )


if __name__ == "__main__":
    unittest.main()
