#ao; test_git_index_lock_recovery.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import importlib.util
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import call, patch

_CAMINHO_GIT_GERENTE = (
    Path(__file__).resolve().parents[1] / "_MOTORES_" / "GITS" / "git_gerente.py"
)
_SPEC_GIT_GERENTE = importlib.util.spec_from_file_location(
    "git_gerente_test_target", _CAMINHO_GIT_GERENTE
)
_MODULO_GIT_GERENTE = importlib.util.module_from_spec(_SPEC_GIT_GERENTE)
sys.modules[_SPEC_GIT_GERENTE.name] = _MODULO_GIT_GERENTE
_SPEC_GIT_GERENTE.loader.exec_module(_MODULO_GIT_GERENTE)
GerenciadorGit = _MODULO_GIT_GERENTE.GerenciadorGit


class GitIndexLockRecoveryTests(unittest.TestCase):
    def setUp(self):
        self._temporario = tempfile.TemporaryDirectory()
        self.raiz = Path(self._temporario.name)
        self.git_dir = self.raiz / ".git"
        self.git_dir.mkdir()
        self.lock = self.git_dir / "index.lock"
        self.git = GerenciadorGit()

    def tearDown(self):
        self._temporario.cleanup()

    def _criar_trava_antiga(self):
        self.lock.write_text("trava", encoding="utf-8")
        antigo = time.time() - 12
        os.utime(self.lock, (antigo, antigo))

    @patch.object(GerenciadorGit, "_git_em_execucao", return_value=(False, ""))
    def test_trava_antiga_e_removida_sem_apagar_arquivos_do_projeto(self, _):
        self._criar_trava_antiga()
        arquivo_projeto = self.raiz / "main.py"
        arquivo_projeto.write_text("print('ok')", encoding="utf-8")
        outra_trava = self.git_dir / "HEAD.lock"
        outra_trava.write_text("manter", encoding="utf-8")

        verificacao = self.git.verificar_index_lock(str(self.raiz))
        resultado = self.git.remover_index_lock(str(self.raiz))

        self.assertTrue(verificacao.ok)
        self.assertEqual(verificacao.saida, "pronto")
        self.assertTrue(resultado.ok)
        self.assertEqual(resultado.saida, "removido")
        self.assertFalse(self.lock.exists())
        self.assertTrue(arquivo_projeto.exists())
        self.assertTrue(outra_trava.exists())

    @patch.object(GerenciadorGit, "_git_em_execucao", return_value=(True, ""))
    def test_nao_remove_trava_quando_ha_processo_git_ativo(self, _):
        self._criar_trava_antiga()

        resultado = self.git.remover_index_lock(str(self.raiz))

        self.assertFalse(resultado.ok)
        self.assertIn("operação do Git em execução", resultado.erro)
        self.assertTrue(self.lock.exists())

    @patch.object(
        GerenciadorGit,
        "_git_em_execucao",
        return_value=(None, "Não consegui verificar se o Git está em execução."),
    )
    def test_nao_remove_trava_quando_nao_consegue_verificar_processos(self, _):
        self._criar_trava_antiga()

        resultado = self.git.remover_index_lock(str(self.raiz))

        self.assertFalse(resultado.ok)
        self.assertIn("Não consegui verificar", resultado.erro)
        self.assertTrue(self.lock.exists())

    @patch.object(GerenciadorGit, "_git_em_execucao", return_value=(False, ""))
    def test_nao_remove_trava_com_menos_de_dez_segundos(self, _):
        self.lock.write_text("trava recente", encoding="utf-8")

        resultado = self.git.remover_index_lock(str(self.raiz))

        self.assertFalse(resultado.ok)
        self.assertIn("trava é recente", resultado.erro)
        self.assertTrue(self.lock.exists())

    @patch.object(GerenciadorGit, "_git_em_execucao", return_value=(False, ""))
    def test_trava_ausente_pode_seguir_para_tentativa_de_salvamento(self, _):
        resultado = self.git.verificar_index_lock(str(self.raiz))

        self.assertTrue(resultado.ok)
        self.assertEqual(resultado.saida, "ausente")

    @patch.object(GerenciadorGit, "_git_em_execucao", return_value=(False, ""))
    def test_localiza_lock_em_worktree(self, _):
        git_dir_worktree = self.raiz / "dados" / "worktrees" / "projeto"
        git_dir_worktree.mkdir(parents=True)
        marcador = self.raiz / ".git"
        marcador.rmdir()
        marcador.write_text(
            f"gitdir: {git_dir_worktree.relative_to(self.raiz)}\n",
            encoding="utf-8",
        )
        lock_worktree = git_dir_worktree / "index.lock"
        lock_worktree.write_text("trava", encoding="utf-8")
        antigo = time.time() - 12
        os.utime(lock_worktree, (antigo, antigo))

        resultado = self.git.verificar_index_lock(str(self.raiz))

        self.assertTrue(resultado.ok)
        self.assertEqual(resultado.saida, "pronto")

    def test_classifica_erros_comuns_do_salvamento(self):
        casos = {
            "fatal: Unable to create '.git/index.lock': File exists.": "index_lock",
            "fatal: detected dubious ownership in repository": "diretorio_nao_confiavel",
            "Unable to create .git/refs/heads/main.lock: File exists": "outra_trava",
            "fatal: propriedade duvidosa no repositório": "diretorio_nao_confiavel",
            "Author identity unknown. Please tell me who you are.": "identidade",
            "error: you have unmerged paths.": "conflito",
            "pre-commit hook declined": "hook",
            "error: clean filter 'lfs' failed": "filtro_arquivo",
            "error: 'docs/child' does not have a commit checked out": "submodulo_sem_commit",
            "nothing to commit, working tree clean": "sem_alteracoes",
            "Operação demorou demais.": "timeout",
            "fatal: pathspec 'arquivo.txt' did not match any files": "pathspec",
            "Filename too long": "caminho_longo",
            "No space left on device": "sem_espaco",
            "Permission denied": "permissao",
            "fatal: bad config line 4 in file .git/config": "configuracao_invalida",
            "fatal: index file corrupt": "indice_corrompido",
            "fatal: bad object HEAD": "objetos_corrompidos",
            "fatal: not a git repository": "repositorio_invalido",
            "fatal: unexpected sample failure": "desconhecido",
        }

        for erro, esperado in casos.items():
            with self.subTest(erro=erro):
                self.assertEqual(
                    self.git.classificar_erro_salvamento(erro), esperado
                )

    @patch.object(
        GerenciadorGit,
        "_executar",
        return_value=_MODULO_GIT_GERENTE.ResultadoGit(True, "", ""),
    )
    def test_identidade_e_configurada_somente_no_repositorio(self, executar):
        resultado = self.git.configurar_identidade_local(
            str(self.raiz), "Hen", "hen@example.com"
        )

        self.assertTrue(resultado.ok)
        self.assertEqual(
            executar.call_args_list,
            [
                call(
                    ["config", "--local", "user.name", "Hen"],
                    str(self.raiz),
                ),
                call(
                    ["config", "--local", "user.email", "hen@example.com"],
                    str(self.raiz),
                ),
            ],
        )

    @patch.object(
        GerenciadorGit,
        "_executar",
        return_value=_MODULO_GIT_GERENTE.ResultadoGit(True, "", ""),
    )
    def test_caminhos_longos_sao_ativados_somente_no_repositorio(self, executar):
        resultado = self.git.ativar_caminhos_longos_local(str(self.raiz))

        self.assertTrue(resultado.ok)
        executar.assert_called_once_with(
            ["config", "--local", "core.longpaths", "true"],
            str(self.raiz),
        )

    @patch.object(
        GerenciadorGit,
        "_executar",
        return_value=_MODULO_GIT_GERENTE.ResultadoGit(True, "", ""),
    )
    def test_lista_somente_caminhos_exatos_como_globalmente_confiaveis(self, executar):
        resultado = self.git.adicionar_diretorio_seguro_global(str(self.raiz))

        self.assertTrue(resultado.ok)
        executar.assert_called_once_with(
            [
                "config",
                "--global",
                "--add",
                "safe.directory",
                str(self.raiz.resolve()),
            ],
            str(self.raiz),
        )

    @patch.object(
        GerenciadorGit,
        "_executar",
        return_value=_MODULO_GIT_GERENTE.ResultadoGit(
            True, "cache/tmp.bin\0dados/local.db\0", ""
        ),
    )
    def test_lista_arquivos_ignorados_sem_adiciona_los(self, executar):
        resultado = self.git.arquivos_ignorados(str(self.raiz))

        self.assertTrue(resultado.ok)
        self.assertEqual(
            resultado.saida, "cache/tmp.bin\ndados/local.db"
        )
        executar.assert_called_once_with(
            [
                "ls-files",
                "--others",
                "--ignored",
                "--exclude-standard",
                "-z",
            ],
            str(self.raiz),
        )

    @patch.object(
        GerenciadorGit,
        "_executar",
        return_value=_MODULO_GIT_GERENTE.ResultadoGit(
            False, "", "fatal: detected dubious ownership in repository"
        ),
    )
    def test_status_preserva_erro_em_vez_de_parecer_que_nao_ha_alteracoes(
        self, _
    ):
        arquivos, resultado = self.git.arquivos_alterados_resultado(
            str(self.raiz)
        )

        self.assertEqual(arquivos, [])
        self.assertFalse(resultado.ok)
        self.assertIn("dubious ownership", resultado.erro)


if __name__ == "__main__":
    unittest.main()
