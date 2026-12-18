#ao; test_sac_copiar_cabecalhos.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from _MOTORES_.SAC.formatar_codigo import (
    _inserir_nome_no_topo,
    atualizar_cabecalhos,
)


class SACHeaderSyncTests(unittest.TestCase):
    def test_canonical_root_header_is_left_unchanged(self):
        with tempfile.TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            arquivo = raiz / "main.py"
            arquivo.write_text("# main.py\nprint('ok')\n", encoding="utf-8")

            self.assertFalse(_inserir_nome_no_topo(arquivo, raiz))
            self.assertEqual(
                arquivo.read_text(encoding="utf-8"),
                "# main.py\nprint('ok')\n",
            )

    def test_canonical_nested_header_is_left_unchanged(self):
        with tempfile.TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            arquivo = raiz / "pkg" / "main.py"
            arquivo.parent.mkdir()
            arquivo.write_text(
                "# 📁 pkg/main.py\nprint('ok')\n",
                encoding="utf-8",
            )

            self.assertFalse(_inserir_nome_no_topo(arquivo, raiz))

    def test_stale_recognized_header_is_replaced_without_losing_body(self):
        with tempfile.TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            arquivo = raiz / "pkg" / "main.py"
            arquivo.parent.mkdir()
            source = "# 📁 old_pkg/main.py\n# comentário mantido\nprint('ok')\n"
            arquivo.write_text(source, encoding="utf-8")

            self.assertTrue(_inserir_nome_no_topo(arquivo, raiz))
            self.assertEqual(
                arquivo.read_text(encoding="utf-8"),
                "# 📁 pkg/main.py\n# comentário mantido\nprint('ok')\n",
            )

    def test_unrelated_leading_comment_is_preserved(self):
        with tempfile.TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            arquivo = raiz / "main.py"
            source = "# Edit main.py after migration checks.\nprint('ok')\n"
            arquivo.write_text(source, encoding="utf-8")

            self.assertTrue(_inserir_nome_no_topo(arquivo, raiz))
            self.assertEqual(
                arquivo.read_text(encoding="utf-8"),
                "# main.py\n" + source,
            )

    def test_header_sync_updates_hash_comment_files_and_keeps_bom(self):
        with tempfile.TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            arquivo = raiz / "main.py"
            arquivo.write_bytes(b"\xef\xbb\xbfprint('ok')\r\n")
            arquivo_com_nome_do_formatador = raiz / "formatar_codigo.py"
            arquivo_com_nome_do_formatador.write_text(
                "print('não ignorar')\n",
                encoding="utf-8",
            )
            texto = raiz / "README.txt"
            texto.write_text("Descrição do projeto.\n", encoding="utf-8")
            shell = raiz / "run.sh"
            shell.write_text(
                "#!/usr/bin/env bash\necho pronto\n",
                encoding="utf-8",
            )
            yaml = raiz / "config.yaml"
            yaml.write_text("app: demo\n", encoding="utf-8")
            dockerfile = raiz / "Dockerfile"
            dockerfile.write_text("FROM python:3\n", encoding="utf-8")
            javascript = raiz / "app.js"
            javascript.write_text("console.log('ok')\n", encoding="utf-8")
            markdown = raiz / "README.md"
            markdown.write_text("# Título\n", encoding="utf-8")
            ambiente = raiz / ".venv" / "lib" / "ignored.py"
            ambiente.parent.mkdir(parents=True)
            ambiente.write_text("print('ignored')\n", encoding="utf-8")

            total, atualizados, erros = atualizar_cabecalhos(raiz)

            self.assertEqual((total, atualizados, erros), (6, 6, []))
            self.assertEqual(
                arquivo.read_bytes(),
                b"\xef\xbb\xbf# main.py\r\nprint('ok')\r\n",
            )
            self.assertTrue(
                arquivo_com_nome_do_formatador.read_text(
                    encoding="utf-8"
                ).startswith("# formatar_codigo.py\n")
            )
            self.assertEqual(
                texto.read_text(encoding="utf-8"),
                "# README.txt\nDescrição do projeto.\n",
            )
            self.assertEqual(
                shell.read_text(encoding="utf-8"),
                "#!/usr/bin/env bash\n# run.sh\necho pronto\n",
            )
            self.assertTrue(
                yaml.read_text(encoding="utf-8").startswith("# config.yaml\n")
            )
            self.assertTrue(
                dockerfile.read_text(encoding="utf-8").startswith(
                    "# Dockerfile\n"
                )
            )
            self.assertEqual(javascript.read_text(encoding="utf-8"),
                             "console.log('ok')\n")
            self.assertEqual(markdown.read_text(encoding="utf-8"), "# Título\n")

    def test_shebang_stays_first_when_replacing_old_header(self):
        with tempfile.TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            arquivo = raiz / "run.sh"
            arquivo.write_text(
                "# old.sh\n#!/usr/bin/env bash\necho pronto\n",
                encoding="utf-8",
            )

            self.assertTrue(_inserir_nome_no_topo(arquivo, raiz))
            self.assertEqual(
                arquivo.read_text(encoding="utf-8"),
                "#!/usr/bin/env bash\n# run.sh\necho pronto\n",
            )

    def test_python_encoding_cookie_stays_in_first_two_lines(self):
        with tempfile.TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            arquivo = raiz / "main.py"
            arquivo.write_text(
                "# coding: latin-1\nprint('ok')\n",
                encoding="utf-8",
            )

            self.assertTrue(_inserir_nome_no_topo(arquivo, raiz))
            self.assertEqual(
                arquivo.read_text(encoding="utf-8"),
                "# coding: latin-1\n# main.py\nprint('ok')\n",
            )


PY_SIDE6_DISPONIVEL = importlib.util.find_spec("PySide6") is not None


@unittest.skipUnless(
    PY_SIDE6_DISPONIVEL,
    "Testes de clipboard precisam do PySide6.",
)
class SACClipboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication

        cls._QApplication = QApplication
        cls._app = QApplication.instance() or QApplication([])
        cls._app.setQuitOnLastWindowClosed(False)

        from _MOTORES_.SAC.painel_sac_terminal import PainelSACTerminal

        cls._PainelSACTerminal = PainelSACTerminal

    def setUp(self):
        self._temp = tempfile.TemporaryDirectory()
        sac = SimpleNamespace(
            _conhecimento=SimpleNamespace(pasta_sac=Path(self._temp.name))
        )
        self._painel = self._PainelSACTerminal(sac)
        self._painel.resize(600, 350)
        self._painel.show()
        self._app.processEvents()
        self._QApplication.clipboard().clear()

    def tearDown(self):
        self._painel.close()
        self._temp.cleanup()

    def test_active_text_tabs_are_copied_as_plain_text(self):
        for widget, texto in (
            (self._painel._arvore, "Árvore para copiar"),
            (self._painel._alertas, "Alertas para copiar"),
            (self._painel._docs, "Documentos para copiar"),
        ):
            with self.subTest(aba=texto):
                widget.setPlainText(texto)
                self._painel._abas.setCurrentWidget(widget)

                self._painel._copiar_aba_atual()

                self.assertEqual(self._QApplication.clipboard().text(), texto)

    def test_instructions_are_copied_as_plain_text(self):
        self._painel._abas.setCurrentWidget(self._painel._instrucoes)

        self._painel._copiar_aba_atual()

        texto = self._QApplication.clipboard().text()
        self.assertIn("Botões do painel", texto)
        self.assertNotIn("\ufffc", texto)

    def test_graph_is_copied_as_image(self):
        self._painel._grafo._scene.clear()
        self._painel._grafo._scene.addText("Grafo de teste")
        self._painel._abas.setCurrentWidget(self._painel._grafo)
        self._app.processEvents()

        self._painel._copiar_aba_atual()

        self.assertFalse(self._QApplication.clipboard().image().isNull())


if __name__ == "__main__":
    unittest.main()
