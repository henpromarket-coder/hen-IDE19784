#ao; test_log_session_rotation.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import importlib.util
import logging
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from LOG_ import log as modulo_log


RAIZ_PROJETO = Path(__file__).resolve().parents[1]


class LogSessionRotationTests(unittest.TestCase):
    def test_main_log_starts_clean_and_reactivation_appends(self):
        with tempfile.TemporaryDirectory() as diretorio:
            pasta = Path(diretorio)
            arquivo = pasta / "hen.log"
            arquivo.write_text("marcador-sessao-anterior\n", encoding="utf-8")
            logger = logging.Logger("hen.test.session.rotation")

            with (
                patch.object(modulo_log, "_PASTA_LOG", pasta),
                patch.object(modulo_log, "_ARQUIVO_LOG", arquivo),
                patch.object(
                    modulo_log, "_ler_preferencia_logs", return_value=True
                ),
                patch.object(
                    modulo_log.logging, "getLogger", return_value=logger
                ),
            ):
                sistema = modulo_log._SistemaLog()
                try:
                    conteudo = arquivo.read_text(encoding="utf-8")
                    self.assertNotIn("marcador-sessao-anterior", conteudo)
                    self.assertIn("SESSÃO INICIADA", conteudo)

                    sistema.configurar_arquivos_ativos(False)
                    arquivo.write_text(
                        "marcador-reativacao-mesma-sessao\n",
                        encoding="utf-8",
                    )
                    sistema.configurar_arquivos_ativos(True)
                    self.assertIn(
                        "marcador-reativacao-mesma-sessao",
                        arquivo.read_text(encoding="utf-8"),
                    )
                finally:
                    sistema.encerrar()

    def test_main_log_is_not_created_or_truncated_when_disabled(self):
        with tempfile.TemporaryDirectory() as diretorio:
            pasta = Path(diretorio)
            arquivo = pasta / "hen.log"
            arquivo.write_text("marcador-preservado\n", encoding="utf-8")
            logger = logging.Logger("hen.test.session.disabled")

            with (
                patch.object(modulo_log, "_PASTA_LOG", pasta),
                patch.object(modulo_log, "_ARQUIVO_LOG", arquivo),
                patch.object(
                    modulo_log, "_ler_preferencia_logs", return_value=False
                ),
                patch.object(
                    modulo_log.logging, "getLogger", return_value=logger
                ),
            ):
                sistema = modulo_log._SistemaLog()

            self.assertFalse(sistema.habilitado)
            self.assertEqual(
                arquivo.read_text(encoding="utf-8"), "marcador-preservado\n"
            )
            sistema.encerrar()

    def _carregar_diagnostico_workers(
        self, pasta: Path, ativo: bool, nome_modulo: str
    ):
        configuracao = types.ModuleType("CONFIGURA_")
        configuracao.PASTA_LOGS = pasta
        configuracao.logs_arquivos_ativos = lambda: ativo
        caminho = (
            RAIZ_PROJETO
            / "COMPARTILHADO_"
            / "THREAD"
            / "diagnostico_workers.py"
        )
        spec = importlib.util.spec_from_file_location(nome_modulo, caminho)
        modulo = importlib.util.module_from_spec(spec)
        sys.modules[nome_modulo] = modulo
        try:
            with patch.dict(sys.modules, {"CONFIGURA_": configuracao}):
                spec.loader.exec_module(modulo)
        except Exception:
            sys.modules.pop(nome_modulo, None)
            raise
        return modulo

    def test_worker_log_starts_clean_only_when_enabled(self):
        with tempfile.TemporaryDirectory() as diretorio:
            pasta = Path(diretorio)
            arquivo = pasta / "hen_workers.log"
            arquivo.write_text("marcador-worker-anterior\n", encoding="utf-8")
            modulo = self._carregar_diagnostico_workers(
                pasta, True, "diagnostico_workers_rotation_enabled_test"
            )
            try:
                modulo.event("BOOT", "STARTUP", "test-boot")
                modulo._fechar_log()
                conteudo = arquivo.read_text(encoding="utf-8")
                self.assertNotIn("marcador-worker-anterior", conteudo)
                self.assertIn('event="BOOT"', conteudo)

                modulo.configurar_arquivos_ativos(False)
                arquivo.write_text(
                    "marcador-worker-reativado\n", encoding="utf-8"
                )
                modulo.configurar_arquivos_ativos(True)
                modulo.event("RESUMED", "STARTUP", "test-reactivated")
                modulo._fechar_log()
                self.assertIn(
                    "marcador-worker-reativado",
                    arquivo.read_text(encoding="utf-8"),
                )
            finally:
                modulo._fechar_log()
                sys.modules.pop(modulo.__name__, None)

    def test_worker_log_is_preserved_when_disabled(self):
        with tempfile.TemporaryDirectory() as diretorio:
            pasta = Path(diretorio)
            arquivo = pasta / "hen_workers.log"
            arquivo.write_text("marcador-worker-preservado\n", encoding="utf-8")
            modulo = self._carregar_diagnostico_workers(
                pasta, False, "diagnostico_workers_rotation_disabled_test"
            )
            try:
                modulo._abrir_log(limpar_sessao=True)
                self.assertIsNone(modulo.LOG_HANDLE)
                self.assertEqual(
                    arquivo.read_text(encoding="utf-8"),
                    "marcador-worker-preservado\n",
                )
            finally:
                modulo._fechar_log()
                sys.modules.pop(modulo.__name__, None)


if __name__ == "__main__":
    unittest.main()
