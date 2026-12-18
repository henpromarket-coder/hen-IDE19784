#ao; test_session_restore_progress.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


_TEM_QT = importlib.util.find_spec("PySide6") is not None


class _Tabs:
    def __init__(self):
        self.opened = []
        self.editores = {}
        self.current_index = None

    def add_new_tab(self, caminho):
        self.opened.append(caminho)
        self.editores[len(self.opened) - 1] = type(
            "Editor", (), {"file_path": caminho}
        )()
        self.current_index = len(self.opened) - 1

    def setCurrentIndex(self, indice):
        self.current_index = indice


@unittest.skipUnless(_TEM_QT, "PySide6 não está instalado neste ambiente")
class SessionRestoreProgressTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def test_restoring_session_reports_each_file_and_completion(self):
        from PySide6.QtTest import QTest
        from _NUCLEO_.APP.GerenciadorAbas_AutoSalve import (
            GerenciadorAbas_AutoSalve,
        )

        with tempfile.TemporaryDirectory() as diretorio:
            raiz = Path(diretorio)
            arquivos = [raiz / "main.py", raiz / "utils.py"]
            for arquivo in arquivos:
                arquivo.write_text("pass\n", encoding="utf-8")
            sessao = raiz / "sessao.json"
            sessao.write_text(
                json.dumps({
                    "abas": [str(arquivos[0]), str(arquivos[1])],
                    "ativo": str(arquivos[1]),
                    "projeto": str(raiz),
                }),
                encoding="utf-8",
            )

            tabs = _Tabs()
            manager = GerenciadorAbas_AutoSalve(tabs)
            mensagens = []
            primeira_aba = []
            conclusoes = []
            with patch(
                "_NUCLEO_.APP.GerenciadorAbas_AutoSalve."
                "_caminho_sessao_leitura",
                return_value=str(sessao),
            ):
                resultado = manager.restaurar_sessao(
                    projeto_esperado=str(raiz),
                    ao_progredir=mensagens.append,
                    ao_aba_inicial=lambda: primeira_aba.append(True),
                    ao_concluir=lambda: conclusoes.append(True),
                )

            self.assertEqual(resultado, (True, str(raiz)))
            QTest.qWait(20)
            self.assertEqual(tabs.opened, [str(arquivos[1])])
            self.assertEqual(primeira_aba, [True])
            self.assertEqual(conclusoes, [])

            QTest.qWait(120)
            self.app.processEvents()

            self.assertEqual(len(tabs.opened), 2)
            self.assertEqual(
                tabs.opened,
                [str(arquivos[1]), str(arquivos[0])],
            )
            self.assertEqual(tabs.current_index, 0)
            self.assertEqual(len(mensagens), 2)
            self.assertIn("Abrindo arquivo 1 de 2", mensagens[0])
            self.assertIn("utils.py", mensagens[0])
            self.assertIn("Abrindo arquivo 2 de 2", mensagens[1])
            self.assertEqual(conclusoes, [True])


if __name__ == "__main__":
    unittest.main()
