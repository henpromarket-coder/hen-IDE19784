#ao; test_git_repository_state.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import importlib.util
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import MethodType, SimpleNamespace
from unittest.mock import Mock, patch

_ROOT = Path(__file__).resolve().parents[1]


def _carregar_modulo_isolado(nome: str, caminho: Path):
    especificacao = importlib.util.spec_from_file_location(nome, caminho)
    modulo = importlib.util.module_from_spec(especificacao)
    sys.modules[nome] = modulo
    especificacao.loader.exec_module(modulo)
    return modulo


_conta_exibicao = _carregar_modulo_isolado(
    "git_repository_state_conta_exibicao",
    _ROOT / "_MOTORES_" / "GITS" / "conta_exibicao.py",
)
_git_gerente = _carregar_modulo_isolado(
    "git_repository_state_git_gerente",
    _ROOT / "_MOTORES_" / "GITS" / "git_gerente.py",
)

deve_exibir_acoes_repositorio = _conta_exibicao.deve_exibir_acoes_repositorio
extrair_nome_repositorio = _conta_exibicao.extrair_nome_repositorio
formatar_rotulo_repositorio = _conta_exibicao.formatar_rotulo_repositorio
GerenciadorGit = _git_gerente.GerenciadorGit

try:
    from _MOTORES_.GITS.c__git_ui_projeto._projeto import GitUIProjeto
except ImportError:
    GitUIProjeto = None

class GitRepositoryHeaderTests(unittest.TestCase):
    def test_missing_origin_never_uses_a_local_folder_label(self):
        for remoto in (None, "", "   "):
            with self.subTest(remoto=remoto):
                self.assertEqual(
                    formatar_rotulo_repositorio(remoto),
                    "Nenhum repositório",
                )

    def test_origin_label_uses_repository_name_from_supported_urls(self):
        urls = (
            "https://github.com/henriq-ls/hen-Diario.git",
            "git@github.com:henriq-ls/hen-Diario.git",
            "ssh://git@github.com/henriq-ls/hen-Diario.git",
        )
        for remoto in urls:
            with self.subTest(remoto=remoto):
                self.assertEqual(
                    extrair_nome_repositorio(remoto),
                    "hen-Diario",
                )
                self.assertEqual(
                    formatar_rotulo_repositorio(remoto),
                    "hen-Diario",
                )

    def test_create_and_connect_actions_only_show_for_logged_in_without_origin(self):
        self.assertTrue(deve_exibir_acoes_repositorio(True, False))
        self.assertFalse(deve_exibir_acoes_repositorio(False, False))
        self.assertFalse(deve_exibir_acoes_repositorio(True, True))

    @unittest.skipIf(GitUIProjeto is None, "PySide6 indisponível")
    def test_project_panel_shows_actions_for_logged_in_project_without_origin(self):
        area = SimpleNamespace(setVisible=Mock())
        projeto = SimpleNamespace(_caminho="/projects/hen-Diario", _area_acoes_repo=area)
        cfg = SimpleNamespace(esta_logado=lambda: True)

        with patch(
            "_MOTORES_.GITS.c__git_ui_projeto._projeto.config_github",
            return_value=cfg,
        ):
            GitUIProjeto._atualizar_acoes_repositorio(projeto, False)

        area.setVisible.assert_called_once_with(True)


class GitRepositoryInitializationTests(unittest.TestCase):
    def setUp(self):
        self.git = GerenciadorGit()
        self.temp = tempfile.TemporaryDirectory()
        self.project = Path(self.temp.name) / "local-only-project"
        self.project.mkdir()

    def tearDown(self):
        self.temp.cleanup()

    def test_folder_without_git_returns_clean_history_and_pending_state(self):
        with patch.object(self.git, "_executar") as executar:
            self.assertFalse(self.git.eh_repositorio_git(str(self.project)))
            self.assertEqual(self.git.historico(str(self.project)), [])
            pendentes = self.git.commits_pendentes(str(self.project))
            self.assertTrue(pendentes["ok"])
            self.assertEqual(pendentes["commits"], [])
            self.assertEqual(pendentes["tamanho_total_bytes"], 0)
            executar.assert_not_called()

    def test_git_marker_must_be_a_valid_metadata_directory(self):
        marcador = self.project / ".git"
        marcador.write_text("not a repository", encoding="utf-8")
        self.assertTrue(self.git.tem_git(str(self.project)))
        self.assertFalse(self.git.eh_repositorio_git(str(self.project)))

    @unittest.skipUnless(shutil.which("git"), "Git CLI indisponível")
    def test_initialized_empty_repository_is_valid_but_has_no_pending_commits(self):
        inicializado = self.git.inicializar(str(self.project))
        self.assertTrue(inicializado.ok, inicializado.erro)
        self.assertTrue(self.git.eh_repositorio_git(str(self.project)))
        self.assertFalse(self.git.tem_commit(str(self.project)))
        pendentes = self.git.commits_pendentes(str(self.project))
        self.assertTrue(pendentes["ok"])
        self.assertEqual(pendentes["commits"], [])


class GitPushRefreshTests(unittest.TestCase):
    @unittest.skipIf(GitUIProjeto is None, "PySide6 indisponível")
    def test_push_refresh_chains_history_before_pending_commits(self):
        projeto = SimpleNamespace(
            _commits_pendentes_cache={"commits": ["stale"]},
            _painel_historico_inline=object(),
            _painel_commits_pendentes=object(),
            _ao_historico=Mock(),
        )
        projeto._carregar_commits_pendentes = MethodType(
            lambda self: None,
            projeto,
        )

        GitUIProjeto._atualizar_historico_e_pendentes(projeto)

        self.assertIsNone(projeto._commits_pendentes_cache)
        projeto._ao_historico.assert_called_once()
        callback = projeto._ao_historico.call_args.kwargs["ao_concluir"]
        self.assertEqual(callback.__self__, projeto)
        self.assertTrue(callable(callback))


if __name__ == "__main__":
    unittest.main()
