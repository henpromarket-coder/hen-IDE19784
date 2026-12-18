#ao; test_git_ignore_global_feature.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import importlib.util
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]


def _carregar_modulo(nome, caminho):
    spec = importlib.util.spec_from_file_location(nome, caminho)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


_ignore_mod = _carregar_modulo(
    "git_ignore_global_test_target",
    ROOT / "_MOTORES_" / "GITS" / "git_ignore_global.py",
)
_gerente_mod = _carregar_modulo(
    "git_gerente_ignore_feature_test_target",
    ROOT / "_MOTORES_" / "GITS" / "git_gerente.py",
)
_seguranca_mod = _carregar_modulo(
    "git_callback_safety_test_target",
    ROOT / "_MOTORES_" / "GITS" / "git_callback_safety.py",
)

IgnoreGlobalGit = _ignore_mod.IgnoreGlobalGit
GerenciadorGit = _gerente_mod.GerenciadorGit
ResultadoGit = _gerente_mod.ResultadoGit


class IgnoreGlobalGitTests(unittest.TestCase):
    def test_default_ignore_rules_are_only_the_requested_essential_paths(self):
        self.assertEqual(
            list(_ignore_mod.PADROES_IGNORE_GLOBAL_PADRAO),
            [
                "dist/",
                "build/",
                "__pycache__/",
                ".hein/",
                ".hen/executavel/",
                ".hen/release/",
            ],
        )

    def test_defaults_are_saved_under_the_configured_appdata_folder(self):
        with tempfile.TemporaryDirectory() as temporario:
            with patch.object(_ignore_mod, "PASTA_APPDATA", temporario):
                gerenciador = IgnoreGlobalGit()

            self.assertEqual(Path(gerenciador.arquivo).parent, Path(temporario))
            self.assertTrue(gerenciador.arquivo.is_file())
            self.assertEqual(
                gerenciador.carregar(),
                list(_ignore_mod.PADROES_IGNORE_GLOBAL_PADRAO),
            )

    def test_configures_git_global_excludes_file_to_the_appdata_file(self):
        with tempfile.TemporaryDirectory() as temporario:
            gerenciador = IgnoreGlobalGit(temporario)
            resultado = SimpleNamespace(
                returncode=0,
                stdout="",
                stderr="",
            )
            with (
                patch.object(
                    gerenciador,
                    "_config_excludes_existente",
                    return_value=None,
                ),
                patch.object(_ignore_mod.subprocess, "run", return_value=resultado) as run,
            ):
                caminho, aviso = gerenciador.arquivo_para_git("git")

            self.assertEqual(aviso, "")
            self.assertEqual(caminho, str(gerenciador.arquivo.resolve()))
            self.assertEqual(
                run.call_args.args[0],
                [
                    "git",
                    "config",
                    "--global",
                    "--replace-all",
                    "core.excludesFile",
                    str(gerenciador.arquivo.resolve()),
                ],
            )

    def test_preserves_existing_global_rules_in_appdata_combined_file(self):
        with tempfile.TemporaryDirectory() as temporario:
            raiz = Path(temporario)
            pasta_appdata = raiz / "appdata"
            pasta_appdata.mkdir()
            original = raiz / "gitignore-global"
            original.write_text("legacy-cache/\n*.private\n", encoding="utf-8")
            gerenciador = IgnoreGlobalGit(pasta_appdata)
            resultado = SimpleNamespace(returncode=0, stdout="", stderr="")

            with (
                patch.object(
                    gerenciador,
                    "_config_excludes_existente",
                    return_value=str(original),
                ),
                patch.object(_ignore_mod.subprocess, "run", return_value=resultado),
            ):
                caminho, aviso = gerenciador.arquivo_para_git("git")

            self.assertEqual(aviso, "")
            self.assertEqual(caminho, str(gerenciador.arquivo_combinado.resolve()))
            combinado = gerenciador.arquivo_combinado.read_text(encoding="utf-8")
            self.assertIn("legacy-cache/", combinado)
            self.assertIn(".hein/", combinado)
            self.assertEqual(
                gerenciador.arquivo_origem.read_text(encoding="utf-8").strip(),
                str(original),
            )

            with (
                patch.object(
                    gerenciador,
                    "_config_excludes_existente",
                    return_value=str(gerenciador.arquivo_combinado),
                ),
                patch.object(_ignore_mod.subprocess, "run", return_value=resultado),
            ):
                caminho_segunda_chamada, aviso = gerenciador.arquivo_para_git("git")

            self.assertEqual(aviso, "")
            self.assertEqual(caminho_segunda_chamada, caminho)
            self.assertEqual(
                gerenciador.arquivo_combinado.read_text(encoding="utf-8"),
                combinado,
            )

    def test_adds_and_removes_one_anchored_path_rule(self):
        with tempfile.TemporaryDirectory() as temporario:
            gerenciador = IgnoreGlobalGit(temporario)
            regra = gerenciador.adicionar_caminho("dados/arquivo.db")

            self.assertEqual(regra, "/dados/arquivo.db")
            self.assertIn(regra, gerenciador.carregar())
            self.assertTrue(gerenciador.remover_regra(regra))
            self.assertNotIn(regra, gerenciador.carregar())
            with self.assertRaises(ValueError):
                gerenciador.adicionar_caminho("../fora.txt")


class GitIgnoreCacheTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.git = shutil.which("git")

    def setUp(self):
        if not self.git:
            self.skipTest("Git não está instalado")
        self._temporario = tempfile.TemporaryDirectory()
        self.raiz = Path(self._temporario.name)
        self.repo = self.raiz / "repo"
        self.repo.mkdir()
        self._git("init", "-q")
        self._git("config", "user.name", "Teste")
        self._git("config", "user.email", "teste@example.invalid")

    def tearDown(self):
        if hasattr(self, "_temporario"):
            self._temporario.cleanup()

    def _git(self, *args, check=True):
        return subprocess.run(
            [self.git, *args],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=check,
        )

    def _commit_arquivo(self, caminho: str, conteudo: str):
        arquivo = self.repo / caminho
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_text(conteudo, encoding="utf-8")
        self._git("add", "-f", "--", caminho)
        self._git("commit", "-m", f"adiciona {caminho}")
        return arquivo

    def _configurar_remoto(self):
        remoto = self.raiz / "remoto.git"
        subprocess.run(
            [self.git, "init", "--bare", str(remoto)],
            capture_output=True,
            text=True,
            check=True,
        )
        branch = self._git("branch", "--show-current").stdout.strip()
        self._git("remote", "add", "origin", str(remoto))
        self._git("push", "-u", "origin", branch)
        return branch, self._git("rev-parse", "HEAD").stdout.strip()

    def test_heavy_file_limit_is_100_mib_and_flags_only_files_over_it(self):
        from CONFIGURA_ import LIMITE_ARQUIVO_GIT_GRANDE_BYTES

        limite = 100 * 1024 * 1024
        self.assertEqual(LIMITE_ARQUIVO_GIT_GRANDE_BYTES, limite)
        no_limite = self.repo / "no-limite.bin"
        acima = self.repo / "acima.bin"
        with no_limite.open("wb") as arquivo:
            arquivo.truncate(limite)
        with acima.open("wb") as arquivo:
            arquivo.truncate(limite + 1)

        git = GerenciadorGit()
        ignore = self.raiz / "ignore-global.txt"
        ignore.write_text("", encoding="utf-8")
        with (
            patch.object(git, "_arquivo_ignore_global", return_value=(str(ignore), "")),
            patch.object(
                git,
                "_executar",
                return_value=ResultadoGit(
                    True,
                    "no-limite.bin\0acima.bin\0",
                    "",
                ),
            ),
        ):
            pesados, resultado = git.arquivos_pesados(
                str(self.repo),
                caminho_arquivo_ignore=str(ignore),
            )

        self.assertTrue(resultado.ok, resultado.erro)
        self.assertEqual([item["caminho"] for item in pesados], ["acima.bin"])
        self.assertEqual(pesados[0]["tamanho_bytes"], limite + 1)

    def test_global_cleanup_untracks_files_without_deleting_them(self):
        arquivo = self._commit_arquivo(".env", "SEGREDO_DE_TESTE=nao-real\n")
        ignore = self.raiz / "git_ignore_global.txt"
        ignore.write_text(".env\n", encoding="utf-8")

        resultado = GerenciadorGit().limpar_cache_ignore_global(
            str(self.repo),
            caminho_arquivo=str(ignore),
        )

        self.assertTrue(resultado.ok, resultado.erro)
        self.assertIn(".env", resultado.saida)
        self.assertTrue(arquivo.is_file())
        rastreado = self._git("ls-files", "--error-unmatch", ".env", check=False)
        self.assertNotEqual(rastreado.returncode, 0)

    def test_project_gitignore_cleanup_untracks_files_without_deleting_them(self):
        arquivo = self._commit_arquivo("local/private.db", "dados\n")
        (self.repo / ".gitignore").write_text("local/\n", encoding="utf-8")
        ignore = self.raiz / "git_ignore_global.txt"
        ignore.write_text("", encoding="utf-8")

        resultado = GerenciadorGit().limpar_cache_gitignore(
            str(self.repo),
            caminho_arquivo_ignore=str(ignore),
        )

        self.assertTrue(resultado.ok, resultado.erro)
        self.assertIn("local/private.db", resultado.saida)
        self.assertTrue(arquivo.is_file())
        rastreado = self._git(
            "ls-files",
            "--error-unmatch",
            "local/private.db",
            check=False,
        )
        self.assertNotEqual(rastreado.returncode, 0)

    def test_bulk_index_cleanup_sends_pathspecs_over_stdin(self):
        git = GerenciadorGit()
        caminhos = [f"cache/item-{indice:05d}.bin" for indice in range(8000)]
        chamadas = []

        def executar(args, pasta=None, **kwargs):
            chamadas.append((args, kwargs))
            return ResultadoGit(True, "", "")

        with patch.object(git, "_executar", side_effect=executar):
            resultado = git._remover_arquivos_do_indice(str(self.repo), caminhos)

        self.assertTrue(resultado.ok, resultado.erro)
        self.assertEqual(len(chamadas), 1)
        args, kwargs = chamadas[0]
        self.assertIn("--pathspec-from-file=-", args)
        self.assertIn("--pathspec-file-nul", args)
        self.assertNotIn(caminhos[0], args)
        self.assertEqual(kwargs["input_data"].count("\0"), len(caminhos))
        self.assertLess(sum(len(arg) + 1 for arg in args), 4000)

    def test_old_git_cleanup_fallback_uses_short_argument_batches(self):
        git = GerenciadorGit()
        caminhos = [f"diretorio-{indice:03d}/arquivo-{indice:03d}.bin" for indice in range(240)]
        chamadas = []

        def executar(args, pasta=None, **kwargs):
            chamadas.append(args)
            if len(chamadas) == 1:
                return ResultadoGit(
                    False,
                    "",
                    "error: unknown option `pathspec-from-file`",
                )
            return ResultadoGit(True, "", "")

        with patch.object(git, "_executar", side_effect=executar):
            resultado = git._remover_arquivos_do_indice(str(self.repo), caminhos)

        self.assertTrue(resultado.ok, resultado.erro)
        self.assertGreater(len(chamadas), 2)
        for args in chamadas[1:]:
            self.assertLess(sum(len(arg) + 1 for arg in args), 4000)

    def test_save_size_estimate_counts_changed_files_and_skips_deletions(self):
        editado = self._commit_arquivo("editado.txt", "original\n")
        removido = self._commit_arquivo("removido.txt", "remover\n")
        editado.write_bytes(b"conteudo atualizado")
        removido.unlink()
        novo = self.repo / "novo.bin"
        novo.write_bytes(b"arquivo novo")

        tamanho, resultado = GerenciadorGit().tamanho_alteracoes_pendentes(
            str(self.repo)
        )

        self.assertTrue(resultado.ok, resultado.erro)
        self.assertEqual(
            tamanho,
            len(b"conteudo atualizado") + len(b"arquivo novo"),
        )

    def test_lists_and_purges_pending_large_file_without_deleting_disk_content(self):
        self._commit_arquivo("base.txt", "base\n")
        _, base = self._configurar_remoto()
        grande = self.repo / "dist" / "pacote.bin"
        grande.parent.mkdir()
        grande.write_bytes(b"x" * (10 * 1024 * 1024 + 23))
        outro = self.repo / "alteracao.txt"
        outro.write_text("conteúdo que deve permanecer\n", encoding="utf-8")
        self._git("add", "--", "dist/pacote.bin", "alteracao.txt")
        self._git("commit", "-m", "v0.1.3 — pacote pesado")
        ignore = self.raiz / "ignore-global.txt"
        ignore.write_text("dist/\n", encoding="utf-8")

        git = GerenciadorGit()
        listagem = git.arquivos_bloqueados(
            str(self.repo),
            caminho_arquivo_ignore=str(ignore),
        )
        item = next(
            registro
            for registro in listagem["arquivos"]
            if registro["caminho"] == "dist/pacote.bin"
        )
        self.assertTrue(listagem["ok"], listagem.get("erro"))
        self.assertIn("Ignore Global", item["motivos"])
        self.assertIn("Preso no commit v0.1.3", item["motivos"])
        self.assertGreater(item["tamanho_bytes"], 0)
        self.assertTrue(item["commits_pendentes"])

        resultado = git.purgar_commit_pendente(
            str(self.repo),
            "dist/pacote.bin",
            caminho_arquivo_ignore=str(ignore),
        )

        self.assertTrue(resultado.ok, resultado.erro)
        self.assertEqual(self._git("rev-parse", "HEAD").stdout.strip(), base)
        self.assertTrue(grande.is_file())
        self.assertEqual(grande.stat().st_size, 10 * 1024 * 1024 + 23)
        self.assertEqual(outro.read_text(encoding="utf-8"), "conteúdo que deve permanecer\n")
        self.assertNotEqual(
            self._git(
                "ls-files",
                "--error-unmatch",
                "dist/pacote.bin",
                check=False,
            ).returncode,
            0,
        )
        self.assertIn(
            "alteracao.txt",
            self._git("diff", "--cached", "--name-only").stdout,
        )

    def test_blocked_history_cleanup_uses_remote_base_and_keeps_files(self):
        self._commit_arquivo("base.txt", "base\n")
        _, base = self._configurar_remoto()
        bloqueado = self.repo / "dist" / "pacote.bin"
        bloqueado.parent.mkdir()
        bloqueado.write_bytes(b"pacote local\n")
        outro = self.repo / "alteracao.txt"
        outro.write_text("conteúdo mantido\n", encoding="utf-8")
        self._git("add", "--", "dist/pacote.bin", "alteracao.txt")
        self._git("commit", "-m", "versão bloqueada")
        ignore = self.raiz / "ignore-global.txt"
        ignore.write_text("dist/\n", encoding="utf-8")

        resultado = GerenciadorGit().limpar_historico_bloqueado(
            str(self.repo),
            ["dist/pacote.bin"],
            caminho_arquivo_ignore=str(ignore),
        )

        self.assertTrue(resultado.ok, resultado.erro)
        self.assertEqual(self._git("rev-parse", "HEAD").stdout.strip(), base)
        self.assertTrue(bloqueado.is_file())
        self.assertEqual(bloqueado.read_bytes(), b"pacote local\n")
        self.assertEqual(outro.read_text(encoding="utf-8"), "conteúdo mantido\n")
        self.assertNotEqual(
            self._git(
                "ls-files",
                "--error-unmatch",
                "dist/pacote.bin",
                check=False,
            ).returncode,
            0,
        )
        self.assertIn(
            "alteracao.txt",
            self._git("diff", "--cached", "--name-only").stdout,
        )

    def test_blocked_history_cleanup_without_remote_base_rebuilds_initial_commit(self):
        self._commit_arquivo("base.txt", "base\n")
        bloqueado = self.repo / "dist" / "pacote.bin"
        bloqueado.parent.mkdir()
        bloqueado.write_bytes(b"bloqueado\n")
        outro = self.repo / "main.py"
        outro.write_text("print('mantido')\n", encoding="utf-8")
        self._git("add", "--", "dist/pacote.bin", "main.py")
        self._git("commit", "-m", "versão local bloqueada")
        self._git("remote", "add", "origin", str(self.raiz / "remoto-vazio.git"))
        ignore = self.raiz / "ignore-global.txt"
        ignore.write_text("dist/\n", encoding="utf-8")
        hash_anterior = self._git("rev-parse", "HEAD").stdout.strip()

        resultado = GerenciadorGit().limpar_historico_bloqueado(
            str(self.repo),
            ["dist/pacote.bin"],
            caminho_arquivo_ignore=str(ignore),
        )

        self.assertTrue(resultado.ok, resultado.erro)
        hashes_raiz = self._git(
            "rev-list", "--max-parents=0", "HEAD"
        ).stdout.splitlines()
        self.assertEqual(len(hashes_raiz), 1)
        self.assertNotEqual(hashes_raiz[0], hash_anterior)
        self.assertEqual(
            self._git("log", "-1", "--format=%s").stdout.strip(),
            "Histórico limpo para remover arquivos bloqueados",
        )
        self.assertTrue(bloqueado.is_file())
        self.assertTrue(outro.is_file())
        self.assertEqual(outro.read_text(encoding="utf-8"), "print('mantido')\n")
        self.assertNotEqual(
            self._git(
                "cat-file", "-e", "HEAD:dist/pacote.bin", check=False
            ).returncode,
            0,
        )

    def test_reset_git_local_removes_metadata_and_preserves_project_files(self):
        arquivo = self._commit_arquivo("main.py", "print('nao apagar')\n")
        resultado = GerenciadorGit().apagar_git_local(str(self.repo))

        self.assertTrue(resultado.ok, resultado.erro)
        self.assertFalse((self.repo / ".git").exists())
        self.assertTrue(arquivo.is_file())
        self.assertEqual(arquivo.read_text(encoding="utf-8"), "print('nao apagar')\n")

    def test_blocked_list_distinguishes_project_and_global_ignore_rules(self):
        self._commit_arquivo("base.txt", "base\n")
        self._configurar_remoto()
        for caminho in ("private/settings.txt", "shared/secret.bin"):
            arquivo = self.repo / caminho
            arquivo.parent.mkdir(parents=True, exist_ok=True)
            arquivo.write_text("conteúdo de teste\n", encoding="utf-8")
        self._git("add", "--", "private/settings.txt", "shared/secret.bin")
        self._git("commit", "-m", "v0.1.4 — arquivos de configuração")
        (self.repo / ".gitignore").write_text("private/\n", encoding="utf-8")
        ignore = self.raiz / "ignore-global.txt"
        ignore.write_text("/shared/secret.bin\n", encoding="utf-8")

        resultado = GerenciadorGit().arquivos_bloqueados(
            str(self.repo),
            caminho_arquivo_ignore=str(ignore),
        )

        self.assertTrue(resultado["ok"], resultado.get("erro"))
        por_caminho = {
            item["caminho"]: item for item in resultado["arquivos"]
        }
        self.assertIn(".gitignore", por_caminho["private/settings.txt"]["motivos"])
        self.assertIn(
            "Preso no commit v0.1.4",
            por_caminho["private/settings.txt"]["motivos"],
        )
        self.assertIn("Ignore Global", por_caminho["shared/secret.bin"]["motivos"])
        self.assertEqual(
            por_caminho["shared/secret.bin"]["regra_global"],
            "/shared/secret.bin",
        )

    def test_deleting_intermediate_commit_stashes_and_restores_local_changes(self):
        (self.repo / "base.txt").write_text("base\n", encoding="utf-8")
        self._git("add", "base.txt")
        self._git("commit", "-m", "base")
        (self.repo / "target.txt").write_text("remover do histórico\n", encoding="utf-8")
        self._git("add", "target.txt")
        self._git("commit", "-m", "commit intermediário")
        hash_alvo = self._git("rev-parse", "HEAD").stdout.strip()
        (self.repo / "depois.txt").write_text("commit posterior\n", encoding="utf-8")
        self._git("add", "depois.txt")
        self._git("commit", "-m", "commit posterior")

        (self.repo / "staged.txt").write_text("preparado\n", encoding="utf-8")
        self._git("add", "staged.txt")
        (self.repo / "base.txt").write_text("alteração não preparada\n", encoding="utf-8")
        (self.repo / "novo.txt").write_text("arquivo não rastreado\n", encoding="utf-8")

        resultado = GerenciadorGit().apagar_versao(
            str(self.repo),
            hash_alvo,
        )

        self.assertTrue(resultado.ok, resultado.erro)
        historico = self._git("log", "--format=%s").stdout
        self.assertNotIn("commit intermediário", historico)
        self.assertIn("commit posterior", historico)
        self.assertTrue((self.repo / "staged.txt").is_file())
        self.assertTrue((self.repo / "novo.txt").is_file())
        status = self._git("status", "--porcelain").stdout
        self.assertIn("A  staged.txt", status)
        self.assertIn(" M base.txt", status)
        self.assertIn("?? novo.txt", status)
        self.assertNotIn("hen-ide-auto-stash-apagar", self._git("stash", "list").stdout)

    def test_deleting_head_commit_stashes_and_restores_local_changes(self):
        self._commit_arquivo("base.txt", "base\n")
        alvo = self._commit_arquivo("alvo.txt", "commit a apagar\n")
        hash_alvo = self._git("rev-parse", "HEAD").stdout.strip()
        staged = self.repo / "staged.txt"
        staged.write_text("alteração preparada\n", encoding="utf-8")
        self._git("add", "staged.txt")
        (self.repo / "base.txt").write_text("mudança local\n", encoding="utf-8")
        novo = self.repo / "novo.txt"
        novo.write_text("arquivo não rastreado\n", encoding="utf-8")

        resultado = GerenciadorGit().apagar_versao(
            str(self.repo),
            hash_alvo,
        )

        self.assertTrue(resultado.ok, resultado.erro)
        self.assertTrue(alvo.is_file())
        self.assertEqual(alvo.read_text(encoding="utf-8"), "commit a apagar\n")
        self.assertTrue(staged.is_file())
        self.assertTrue(novo.is_file())
        self.assertEqual((self.repo / "base.txt").read_text(encoding="utf-8"), "mudança local\n")
        status = self._git("status", "--porcelain").stdout
        self.assertIn("A  staged.txt", status)
        self.assertIn(" M base.txt", status)
        self.assertIn("?? novo.txt", status)
        self.assertNotIn("hen-ide-auto-stash-apagar", self._git("stash", "list").stdout)

    def test_failed_intermediate_rebase_restores_stashed_changes(self):
        (self.repo / "shared.txt").write_text("base\n", encoding="utf-8")
        self._git("add", "shared.txt")
        self._git("commit", "-m", "base")
        (self.repo / "shared.txt").write_text("alvo\n", encoding="utf-8")
        self._git("commit", "-am", "commit alvo")
        hash_alvo = self._git("rev-parse", "HEAD").stdout.strip()
        (self.repo / "shared.txt").write_text("posterior\n", encoding="utf-8")
        self._git("commit", "-am", "commit posterior")
        (self.repo / "local.txt").write_text("alteração local\n", encoding="utf-8")
        self._git("add", "local.txt")
        (self.repo / "novo.txt").write_text("não rastreado\n", encoding="utf-8")

        resultado = GerenciadorGit().apagar_versao(str(self.repo), hash_alvo)

        self.assertFalse(resultado.ok)
        self.assertIn("Rebase falhou", resultado.erro)
        self.assertEqual(
            self._git("log", "-1", "--format=%s").stdout.strip(),
            "commit posterior",
        )
        self.assertEqual((self.repo / "local.txt").read_text(encoding="utf-8"), "alteração local\n")
        self.assertEqual((self.repo / "novo.txt").read_text(encoding="utf-8"), "não rastreado\n")
        self.assertIn("A  local.txt", self._git("status", "--porcelain").stdout)
        self.assertNotIn("hen-ide-auto-stash-apagar", self._git("stash", "list").stdout)

    def test_save_automatically_untracks_global_ignored_files_before_add(self):
        segredo = self._commit_arquivo(".env", "SEGREDO_DE_TESTE=nao-real\n")
        arquivo_normal = self._commit_arquivo("main.py", "print('antes')\n")
        arquivo_normal.write_text("print('depois')\n", encoding="utf-8")
        ignore = self.raiz / "git_ignore_global.txt"
        ignore.write_text(".env\n", encoding="utf-8")

        resultado = GerenciadorGit().salvar_versao(
            str(self.repo),
            "v0.1.1 — atualiza exemplo",
            caminho_arquivo_ignore=str(ignore),
        )

        self.assertTrue(resultado.ok, resultado.erro)
        self.assertTrue(segredo.is_file())
        rastreado = self._git("ls-files", "--error-unmatch", ".env", check=False)
        self.assertNotEqual(rastreado.returncode, 0)

    def test_save_force_stages_version_even_when_project_ignores_it(self):
        self._commit_arquivo(".gitignore", "VERSION\n")
        arquivo_normal = self._commit_arquivo("main.py", "antes\n")
        (self.repo / "VERSION").write_text("v0.1.1\n", encoding="utf-8")
        arquivo_normal.write_text("depois\n", encoding="utf-8")
        ignore = self.raiz / "git_ignore_global.txt"
        ignore.write_text("", encoding="utf-8")

        resultado = GerenciadorGit().salvar_versao(
            str(self.repo),
            "v0.1.1 — inclui versão",
            caminho_arquivo_ignore=str(ignore),
        )

        self.assertTrue(resultado.ok, resultado.erro)
        self.assertEqual(
            self._git("show", "HEAD:VERSION").stdout,
            "v0.1.1\n",
        )

    def test_history_includes_semver_badge_and_local_date_time(self):
        arquivo = self.repo / "VERSION"
        arquivo.write_text("v0.1.0\n", encoding="utf-8")
        self._git("add", "VERSION")
        self._git("commit", "-m", "v0.1.0 — primeira versão")

        git = GerenciadorGit()
        ignore = self.raiz / "ignore-global.txt"
        ignore.write_text("", encoding="utf-8")
        with patch.object(
            git,
            "_arquivo_ignore_global",
            return_value=(str(ignore), ""),
        ):
            historico = git.historico(str(self.repo), limite=5)

        self.assertEqual(len(historico), 1)
        self.assertEqual(historico[0]["versao"], "v0.1.0")
        self.assertEqual(historico[0]["tamanho_bytes"], len(b"v0.1.0\n"))
        self.assertRegex(historico[0]["quando"], r"\d{2}/\d{2}/\d{4} \d{2}:\d{2}")


class GitUICallbackSafetyTests(unittest.TestCase):
    def test_history_stays_inside_save_without_a_separate_versions_tab(self):
        source = (
            ROOT / "_MOTORES_" / "GITS" / "c__git_ui_projeto" / "_projeto.py"
        ).read_text(encoding="utf-8")
        self.assertIn("lay_salvar.addWidget(self._painel_historico_inline, 1)", source)
        self.assertIn("lay_salvar.addLayout(linha_salvar)", source)
        self.assertNotIn('abas.addTab(painel_versoes, "Versões")', source)
        self.assertIn('abas.addTab(abas_alteracoes, "Alterações")', source)
        self.assertIn('abas.addTab(self._painel_ignore_completo, "Ignore Global")', source)
        self.assertIn('abas.addTab(painel_avancado, "Mais / Avançado")', source)
        self.assertNotIn('abas.addTab(self._painel_arquivos_bloqueados, "Bloqueados")', source)

    def test_discards_callback_when_widget_is_invalid_or_runtime_error_occurs(self):
        chamadas = []
        callback = lambda resultado: chamadas.append(resultado)

        self.assertFalse(
            _seguranca_mod.executar_callback_qt_seguro(
                object(), callback, "ignorado", lambda _widget: False
            )
        )

        def runtime_error(_widget):
            raise RuntimeError("C++ object was deleted")

        self.assertFalse(
            _seguranca_mod.executar_callback_qt_seguro(
                object(), callback, "ignorado", runtime_error
            )
        )
        self.assertEqual(chamadas, [])

    def test_delivers_callback_while_widget_is_valid(self):
        chamadas = []
        entregue = _seguranca_mod.executar_callback_qt_seguro(
            object(),
            chamadas.append,
            "concluido",
            lambda _widget: True,
        )

        self.assertTrue(entregue)
        self.assertEqual(chamadas, ["concluido"])

    def test_save_button_label_contains_the_next_semver(self):
        self.assertEqual(
            _seguranca_mod.formatar_rotulo_botao_salvar("v0.1.5"),
            "Salvar no Git (v0.1.5)",
        )

    def test_save_and_history_size_labels_use_the_shared_byte_format(self):
        self.assertEqual(
            _seguranca_mod.formatar_rotulo_botao_salvar("v0.1.5", 14 * 1024),
            "Salvar no Git (v0.1.5 · 14.0 KB)",
        )
        self.assertEqual(_seguranca_mod.formatar_tamanho(7), "7 B")
        self.assertEqual(_seguranca_mod.formatar_tamanho(724 * 1024 * 1024), "724.0 MB")


class GitSelectivePushTests(unittest.TestCase):
    def test_pushes_the_selected_pending_hash_to_the_current_branch(self):
        git = GerenciadorGit()
        sucesso = ResultadoGit(True, "", "")
        resposta_branch = ResultadoGit(True, "develop", "")

        with (
            patch.object(
                git,
                "_arquivo_ignore_global",
                return_value=("/tmp/ignore-global.txt", ""),
            ),
            patch.object(git, "limpar_cache_ignore_global", return_value=sucesso),
            patch.object(git, "_validar_ignorados_pendentes", return_value=sucesso),
            patch.object(git, "_executar", return_value=resposta_branch),
            patch.object(
                git,
                "_executar_autenticado",
                return_value=sucesso,
            ) as push,
        ):
            resultado = git.enviar_ate_versao(
                "/tmp/projeto",
                "token-de-teste",
                "abc1234def",
            )

        self.assertTrue(resultado.ok)
        push.assert_called_once_with(
            ["push", "origin", "abc1234def:develop"],
            "/tmp/projeto",
            "token-de-teste",
            cancel_event=None,
        )


if __name__ == "__main__":
    unittest.main()
