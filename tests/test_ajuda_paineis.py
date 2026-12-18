#ao; test_ajuda_paineis.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

"""Testes do cache de atalhos e da ajuda padronizada dos painéis."""

from __future__ import annotations

import importlib
import importlib.util
import json
import os
import pkgutil
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from COMPARTILHADO_.UTILITARIOS.menu_atalhos import RegistroAtalhosMenu

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    if importlib.util.find_spec("PySide6") is None:
        raise ImportError("PySide6 não está instalado")
    from PySide6.QtWidgets import QApplication, QMainWindow, QPushButton

    from CONFIGURA_.gerenciador_atalhos import GerenciadorAtalhos
    from COMPARTILHADO_.ajuda import criar_botao_ajuda
    PY_SIDE6_DISPONIVEL = True
except ImportError:
    PY_SIDE6_DISPONIVEL = False


if PY_SIDE6_DISPONIVEL:
    class _JanelaTeste(QMainWindow):
        def alternar_painel_arquivos(self):
            pass
else:
    class _JanelaTeste:
        pass


class _SinalFalso:
    def __init__(self):
        self._slots = []

    def connect(self, slot):
        self._slots.append(slot)

    def disconnect(self, slot):
        self._slots.remove(slot)

    def emit(self):
        for slot in tuple(self._slots):
            slot()


class _AcaoMenuFalsa:
    def __init__(self):
        self.rotulo = ""
        self.atalhos_instalados = []

    def setText(self, texto):
        self.rotulo = texto

    def setShortcut(self, atalho):
        self.atalhos_instalados.append(atalho)


class _GerenciadorAtalhosFalso:
    def __init__(self, mapa=None):
        self.mapa = mapa or {}
        self.atalhos_recarregados = _SinalFalso()

    def tecla_da_acao(self, acao, fallback="—"):
        return self.mapa.get(acao, fallback)


class TestRegistroAtalhosMenu(unittest.TestCase):
    def test_rotulo_usa_cache_e_atualiza_apos_recarga_sem_atalho_duplicado(self):
        registro = RegistroAtalhosMenu()
        action = _AcaoMenuFalsa()
        registro.registrar(
            action,
            "Árvore de Arquivos",
            "ide::AlternarPainelArquivos",
        )
        self.assertEqual(action.rotulo, "Árvore de Arquivos")

        gerenciador = _GerenciadorAtalhosFalso(
            {"ide::AlternarPainelArquivos": "Ctrl+Shift+P"}
        )
        registro.conectar(gerenciador)
        self.assertEqual(
            action.rotulo,
            "Árvore de Arquivos\tCtrl+Shift+P",
        )
        self.assertEqual(action.atalhos_instalados, [])

        gerenciador.mapa["ide::AlternarPainelArquivos"] = "Ctrl+Alt+P"
        gerenciador.atalhos_recarregados.emit()
        self.assertEqual(
            action.rotulo,
            "Árvore de Arquivos\tCtrl+Alt+P",
        )

        del gerenciador.mapa["ide::AlternarPainelArquivos"]
        gerenciador.atalhos_recarregados.emit()
        self.assertEqual(action.rotulo, "Árvore de Arquivos")


@unittest.skipUnless(PY_SIDE6_DISPONIVEL, "PySide6 não está instalado")
class TestGerenciadorAtalhosAjuda(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        GerenciadorAtalhos._instancia_ref = None
        self.tempdir = tempfile.TemporaryDirectory()
        self.caminho = Path(self.tempdir.name) / "atalhos.json"
        self.janela = _JanelaTeste()
        self.gerenciador = None

    def tearDown(self):
        if self.gerenciador is not None:
            arquivos = self.gerenciador._watcher.files()
            if arquivos:
                self.gerenciador._watcher.removePaths(arquivos)
        self.janela.close()
        self.janela.deleteLater()
        self.app.processEvents()
        self.tempdir.cleanup()
        GerenciadorAtalhos._instancia_ref = None

    def _gerenciador(self):
        if self.gerenciador is None:
            self.gerenciador = GerenciadorAtalhos(self.janela)
            self.janela._atalhos = self.gerenciador
        return self.gerenciador

    def _gravar(self, atalhos):
        self.caminho.write_text(
            json.dumps(
                [{"contexto": "Global", "atalhos": atalhos}],
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

    def _carregar_atalhos_arvore(self, tecla):
        self._gravar({tecla: "ide::AlternarPainelArquivos"})
        self.assertTrue(self._gerenciador().carregar(str(self.caminho)))

    def test_cache_retorna_teclas_formatadas_e_todas_as_variantes(self):
        self._gravar(
            {
                "ctrl-shift-p": "ide::AlternarPainelArquivos",
                "ctrl-alt-p": "ide::AlternarPainelArquivos",
            }
        )

        gerenciador = self._gerenciador()
        self.assertTrue(gerenciador.carregar(str(self.caminho)))
        self.assertEqual(
            gerenciador.tecla_da_acao("ide::AlternarPainelArquivos"),
            "Ctrl+Shift+P",
        )
        self.assertEqual(
            gerenciador.teclas_da_acao("ide::AlternarPainelArquivos"),
            ["Ctrl+Shift+P", "Ctrl+Alt+P"],
        )
        self.assertEqual(
            gerenciador.tecla_da_acao("ausente", fallback="sem tecla"),
            "sem tecla",
        )

    def test_tecla_de_prefere_cache_sem_reler_arquivo(self):
        self._carregar_atalhos_arvore("ctrl-shift-p")
        self._gravar({"ctrl-alt-p": "ide::AlternarPainelArquivos"})

        from COMPARTILHADO_.ajuda.atalhos import tecla_de

        self.assertEqual(
            tecla_de("ide::AlternarPainelArquivos"),
            "Ctrl+Shift+P",
        )

    def test_tooltip_muda_apos_sinal_de_recarga(self):
        botao = criar_botao_ajuda(
            "<b>Ajuda</b>",
            tooltip="Abrir arquivos",
            acao_atalho="ide::AlternarPainelArquivos",
            parent=self.janela,
        )
        self.assertIsInstance(botao, QPushButton)

        self._gravar({"ctrl-shift-p": "ide::AlternarPainelArquivos"})
        gerenciador = self._gerenciador()
        self.assertTrue(gerenciador.carregar(str(self.caminho)))
        self.assertEqual(botao.toolTip(), "Abrir arquivos (Ctrl+Shift+P)")

        self._gravar({"ctrl-alt-p": "ide::AlternarPainelArquivos"})
        gerenciador._ao_arquivo_alterado(str(self.caminho))
        self.assertEqual(botao.toolTip(), "Abrir arquivos (Ctrl+Alt+P)")

        self._gravar({})
        gerenciador._ao_arquivo_alterado(str(self.caminho))
        self.assertEqual(botao.toolTip(), "Abrir arquivos")

    def test_sinal_emitido_a_cada_carregamento_valido(self):
        gerenciador = self._gerenciador()
        recebidos = []
        gerenciador.atalhos_recarregados.connect(
            lambda: recebidos.append(True)
        )
        self._carregar_atalhos_arvore("ctrl-shift-p")
        self.assertTrue(gerenciador.carregar(str(self.caminho)))
        self.assertEqual(len(recebidos), 2)

    def test_tecla_de_le_arquivo_quando_nao_ha_gerenciador(self):
        self._gravar({"ctrl-alt-p": "ide::AlternarPainelArquivos"})
        GerenciadorAtalhos._instancia_ref = None

        from COMPARTILHADO_.ajuda import atalhos as modulo_atalhos

        with patch.object(modulo_atalhos, "ARQUIVO_ATALHOS", str(self.caminho)):
            self.assertEqual(
                modulo_atalhos.tecla_de("ide::AlternarPainelArquivos"),
                "Ctrl+Alt+P",
            )


class TestConteudosAjudaPainel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if PY_SIDE6_DISPONIVEL:
            cls.app = QApplication.instance() or QApplication([])

    def test_todos_os_modulos_de_conteudo_geram_html(self):
        raiz = Path(__file__).resolve().parents[1]
        prefixo = "COMPARTILHADO_.ajuda"
        fake_modules = {}
        if not PY_SIDE6_DISPONIVEL:
            ajuda = types.ModuleType(prefixo)
            ajuda.__path__ = [str(raiz / "COMPARTILHADO_" / "ajuda")]
            fake_modules[prefixo] = ajuda

            atalhos = types.ModuleType(f"{prefixo}.atalhos")
            atalhos.tecla_de = lambda _acao: "Ctrl+X"
            fake_modules[f"{prefixo}.atalhos"] = atalhos

            tema = types.ModuleType("CONFIGURA_.gerenciador_tema")

            class _TemaTeste:
                @staticmethod
                def cor(_chave, fallback):
                    return fallback

            tema.tema_global = lambda: _TemaTeste()
            fake_modules["CONFIGURA_.gerenciador_tema"] = tema

        nomes_modulos = [
            "busca",
            "editor",
            "editor_status",
            "filetree",
            "git_terminal",
            "ia",
            "navegador",
            "outline",
            "painel_ia",
            "painel_inferior",
            "tarefas",
            "terminal",
        ]
        chaves_modulos = [
            f"{prefixo}.conteudos",
            *(f"{prefixo}.conteudos.{nome}" for nome in nomes_modulos),
        ]
        anteriores = {
            chave: sys.modules[chave]
            for chave in chaves_modulos
            if chave in sys.modules
        }
        try:
            with patch.dict(sys.modules, fake_modules):
                for chave in chaves_modulos:
                    sys.modules.pop(chave, None)
                pacote = importlib.import_module(f"{prefixo}.conteudos")
                modulos = sorted(
                    item.name
                    for item in pkgutil.iter_modules(pacote.__path__)
                    if not item.ispkg
                )
                self.assertEqual(set(modulos), set(nomes_modulos))

                for nome in modulos:
                    with self.subTest(modulo=nome):
                        modulo = importlib.import_module(
                            f"{prefixo}.conteudos.{nome}"
                        )
                        html = modulo.texto()
                        self.assertIsInstance(html, str)
                        self.assertIn("<h3", html)
        finally:
            for chave in chaves_modulos:
                sys.modules.pop(chave, None)
            sys.modules.update(anteriores)


class TestIntegracaoAjudaPainel(unittest.TestCase):
    def test_paineis_principais_declararam_conteudo_e_acao(self):
        raiz = Path(__file__).resolve().parents[1]
        esperados = {
            "_NUCLEO_/FILE_TREE/painel.py": "ide::AlternarPainelArquivos",
            "_NUCLEO_/APP/painel_abas_inferiores.py": "ide::AlternarPainelGit",
            "_NUCLEO_/APP/tab_widget.py": "ide::AlternarEditor",
            "_MOTORES_/EDITORES/Funcionalidades/barra_status.py": "outline::AlternarFoco",
            "_NUCLEO_/APP/terminal_tab_widget.py": "terminal::AlternarVisibilidade",
            "_MOTORES_/INTELIGENCIA_ARTIFICIAL/Ias/painel_ia.py": "ide::AlternarPainelIA",
            "_MOTORES_/NAVEGADOR/painel_navegador.py": "navegador::AbrirNavegador",
        }
        for caminho, acao in esperados.items():
            with self.subTest(painel=caminho):
                fonte = (raiz / caminho).read_text(encoding="utf-8")
                self.assertIn("criar_botao_ajuda", fonte)
                self.assertIn(acao, fonte)

    def test_mainwindow_registra_rotulos_e_atualiza_apos_carregar_atalhos(self):
        raiz = Path(__file__).resolve().parents[1]
        fonte = (raiz / "_NUCLEO_/APP/Main_window/base.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("def _registrar_acao_menu_atalho", fonte)
        self.assertIn("self._registro_menu_atalhos.conectar(self._atalhos)", fonte)
        self.assertIn("self._registro_menu_atalhos.atualizar()", fonte)
        for acao in (
            "ide::AlternarPainelArquivos",
            "ide::AlternarPainelGit",
            "ide::AlternarPainelIA",
            "terminal::AlternarVisibilidade",
            "navegador::AbrirNavegador",
            "ide::NovoProjeto",
            "ide::AbrirArquivoAtalhos",
        ):
            with self.subTest(acao=acao):
                self.assertIn(f'"{acao}"', fonte)


if __name__ == "__main__":
    unittest.main()
