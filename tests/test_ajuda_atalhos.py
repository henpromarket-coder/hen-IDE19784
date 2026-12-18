#ao; test_ajuda_atalhos.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

"""Testes sem Qt para atalhos dinâmicos nos botões de ajuda."""

import ast
import copy
import importlib.util
from pathlib import Path
import types
import unittest
import weakref
from unittest.mock import patch

from CONFIGURA_ import _ler_json


PROJECT_ROOT = Path(__file__).resolve().parents[1]
AJUDA_ROOT = PROJECT_ROOT / "COMPARTILHADO_" / "ajuda"
GERENCIADOR_PATH = PROJECT_ROOT / "CONFIGURA_" / "gerenciador_atalhos.py"
SHORTCUTS_FACTORY = PROJECT_ROOT / "CONFIGURA_" / "atalhos.json"
AJUDA_INIT_PATH = AJUDA_ROOT / "__init__.py"
TERMINAL_HELP_PATH = AJUDA_ROOT / "conteudos" / "terminal.py"


def _carregar_modulo_atalhos_ajuda():
    """Carrega o módulo puro sem executar o pacote Qt de ajuda."""
    spec = importlib.util.spec_from_file_location(
        "hen_test_ajuda_atalhos", AJUDA_ROOT / "atalhos.py"
    )
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def _carregar_funcao_manager(nome: str):
    """Extrai uma função independente do arquivo que também importa Qt."""
    arvore = ast.parse(GERENCIADOR_PATH.read_text(encoding="utf-8"))
    if nome == "tecla_da_acao":
        classe = next(
            no for no in arvore.body
            if isinstance(no, ast.ClassDef) and no.name == "GerenciadorAtalhos"
        )
        funcao = next(
            no for no in classe.body
            if isinstance(no, ast.FunctionDef) and no.name == nome
        )
    else:
        funcao = next(
            no for no in arvore.body
            if isinstance(no, ast.FunctionDef) and no.name == nome
        )
    modulo = ast.Module(body=[funcao], type_ignores=[])
    namespace = {}
    exec(compile(ast.fix_missing_locations(modulo), str(GERENCIADOR_PATH), "exec"), namespace)
    return namespace[nome]


def _carregar_atualizador_tooltip(resolver):
    """Executa a classe real de atualização com doubles leves, sem depender do Qt."""
    arvore = ast.parse(AJUDA_INIT_PATH.read_text(encoding="utf-8"))
    classe = next(
        no for no in arvore.body
        if isinstance(no, ast.ClassDef) and no.name == "_AtualizadorTooltip"
    )

    class _QObjectFalso:
        def __init__(self, _parent=None):
            pass

    class _QTimerFalso:
        @staticmethod
        def singleShot(_intervalo, callback):
            callback()

    namespace = {
        "QObject": _QObjectFalso,
        "QPushButton": _BotaoFalso,
        "QTimer": _QTimerFalso,
        "weakref": weakref,
        "tecla_de": resolver,
    }
    modulo = ast.Module(body=[classe], type_ignores=[])
    exec(
        compile(ast.fix_missing_locations(modulo), str(AJUDA_INIT_PATH), "exec"),
        namespace,
    )
    return namespace["_AtualizadorTooltip"]


def _carregar_conteudo_terminal(teclas):
    """Carrega o conteúdo real com o resolvedor e o tema controlados pelo teste."""
    atalhos = types.ModuleType("COMPARTILHADO_.ajuda.atalhos")
    atalhos.tecla_de = lambda acao: teclas.get(acao, "—")

    tema = types.ModuleType("CONFIGURA_.gerenciador_tema")

    class _TemaTeste:
        @staticmethod
        def cor(_chave, fallback):
            return fallback

    tema.tema_global = lambda: _TemaTeste()
    spec = importlib.util.spec_from_file_location(
        "hen_test_conteudo_terminal", TERMINAL_HELP_PATH
    )
    modulo = importlib.util.module_from_spec(spec)
    with patch.dict(
        "sys.modules",
        {
            "COMPARTILHADO_.ajuda.atalhos": atalhos,
            "CONFIGURA_.gerenciador_tema": tema,
        },
    ):
        spec.loader.exec_module(modulo)
    return modulo


class _SinalFalso:
    def __init__(self):
        self._slots = []

    def connect(self, slot):
        self._slots.append(slot)

    def emit(self):
        for slot in tuple(self._slots):
            slot()


class _GerenciadorFalso:
    def __init__(self, mapa):
        self.mapa = mapa
        self.atalhos_recarregados = _SinalFalso()

    def tecla_da_acao(self, acao, fallback="—"):
        return self.mapa.get(acao, fallback)


class _BotaoFalso:
    def __init__(self, pai=None):
        self.tooltip = ""
        self._pai = pai

    def setToolTip(self, texto):
        self.tooltip = texto

    def parentWidget(self):
        return self._pai


class _ResolverAtalhoFalso:
    def __init__(self, gerente):
        self.gerente = gerente

    def __call__(self, acao):
        return self.gerente.tecla_da_acao(acao)

class AjudaAtalhosTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ajuda_atalhos = _carregar_modulo_atalhos_ajuda()

    def test_consulta_em_memoria_e_fallback_da_api(self):
        metodo = _carregar_funcao_manager("tecla_da_acao")
        gerente = type(
            "GerenteFalso",
            (),
            {"_teclas_por_acao": {"ide::AlternarPainelIA": ["Ctrl+Alt+I"]}},
        )()

        self.assertEqual(
            metodo(gerente, "ide::AlternarPainelIA"),
            "Ctrl+Alt+I",
        )
        self.assertEqual(
            metodo(gerente, "ide::AcaoRemovida", fallback=""),
            "",
        )
        self.assertEqual(
            metodo(gerente, "ide::AcaoRemovida", fallback="Sem atalho"),
            "Sem atalho",
        )

    def test_recarregamento_reconstroi_mapa_a_partir_do_json(self):
        mapear = _carregar_funcao_manager("_mapear_teclas_por_acao")
        blocos = _ler_json(str(SHORTCUTS_FACTORY))
        converter = lambda tecla: tecla.upper()
        acoes = {"ide::AlternarPainelIA"}
        registrar = lambda tecla, acao, _contexto: (
            converter(tecla) if acao in acoes else None
        )

        primeiro = mapear(blocos, registrar)
        self.assertEqual(primeiro["ide::AlternarPainelIA"], ["CTRL-SHIFT-I"])

        alterados = copy.deepcopy(blocos)
        for bloco in alterados:
            atalhos = bloco.get("atalhos", {})
            for tecla, acao in tuple(atalhos.items()):
                if acao == "ide::AlternarPainelIA":
                    del atalhos[tecla]
                    atalhos["ctrl-alt-i"] = acao

        segundo = mapear(alterados, registrar)
        self.assertEqual(segundo["ide::AlternarPainelIA"], ["CTRL-ALT-I"])

        for bloco in alterados:
            for tecla, acao in tuple(bloco.get("atalhos", {}).items()):
                if acao == "ide::AlternarPainelIA":
                    del bloco["atalhos"][tecla]
        sem_acao = mapear(alterados, registrar)
        self.assertNotIn("ide::AlternarPainelIA", sem_acao)

    def test_tooltip_muda_apos_sinal_de_hot_reload_e_omite_acao_removida(self):
        acao = "ide::AlternarPainelIA"
        gerente = _GerenciadorFalso({acao: "Ctrl+Shift+I"})
        resolver = _ResolverAtalhoFalso(gerente)
        atualizador_tipo = _carregar_atualizador_tooltip(resolver)
        janela = type("JanelaFalsa", (), {"_atalhos": gerente})()
        botao = _BotaoFalso(janela)
        atualizador = atualizador_tipo(botao, "Como usar o painel de IA", acao)
        self.assertEqual(
            botao.tooltip,
            "Como usar o painel de IA (Ctrl+Shift+I)",
        )

        gerente.mapa[acao] = "Ctrl+Alt+I"
        gerente.atalhos_recarregados.emit()
        self.assertEqual(
            botao.tooltip,
            "Como usar o painel de IA (Ctrl+Alt+I)",
        )

        gerente.mapa.clear()
        gerente.atalhos_recarregados.emit()
        self.assertEqual(botao.tooltip, "Como usar o painel de IA")
        self.assertIsNotNone(atualizador)

    def test_tooltip_de_terminal_lista_apenas_atalhos_configurados(self):
        modulo = _carregar_conteudo_terminal(
            {"terminal::AlternarVisibilidade": "Ctrl+Shift+T"}
        )
        html = modulo.texto()
        self.assertIn("Ctrl+Shift+T", html)
        self.assertNotIn("<code>—</code>", html)
        self.assertNotIn("Novo terminal", html)
        self.assertNotIn("Fechar o terminal ativo", html)

    def test_botoes_e_conteudos_dos_paineis_usam_acoes_dinamicas(self):
        componentes = {
            "_NUCLEO_/FILE_TREE/painel.py": "ide::AlternarPainelArquivos",
            "_NUCLEO_/APP/tab_widget.py": "ide::AlternarEditor",
            "_NUCLEO_/APP/painel_abas_inferiores.py": "ide::AlternarPainelGit",
            "_NUCLEO_/APP/terminal_tab_widget.py": "terminal::AlternarVisibilidade",
            "_MOTORES_/INTELIGENCIA_ARTIFICIAL/Ias/painel_ia.py": "ide::AlternarPainelIA",
            "_MOTORES_/NAVEGADOR/painel_navegador.py": "navegador::AbrirNavegador",
        }
        for caminho, acao in componentes.items():
            with self.subTest(caminho=caminho, acao=acao):
                fonte = (PROJECT_ROOT / caminho).read_text(encoding="utf-8")
                self.assertIn("acao_atalho", fonte)
                self.assertIn(acao, fonte)

        conteudos = {
            "busca.py": "busca::BuscarNoProjeto",
            "editor.py": "ide::AlternarEditor",
            "editor_status.py": "ide::AlternarEditor",
            "outline.py": "outline::AlternarFoco",
            "terminal.py": "terminal::NovoTerminal",
            "ia.py": "ide::AlternarPainelIA",
            "painel_ia.py": "ide::AlternarPainelIA",
            "navegador.py": "navegador::AbrirNavegador",
            "painel_inferior.py": "ide::AlternarPainelGit",
        }
        for arquivo, acao in conteudos.items():
            with self.subTest(conteudo=arquivo):
                fonte = (AJUDA_ROOT / "conteudos" / arquivo).read_text(
                    encoding="utf-8"
                )
                self.assertIn(acao, fonte)
                self.assertIn("tecla_de", fonte)

        filetree = (AJUDA_ROOT / "conteudos" / "filetree.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("não têm `tecla_de()` dinâmico", filetree)
        self.assertIn("<b>Ctrl+Z</b>", filetree)

        inferior = (AJUDA_ROOT / "conteudos" / "painel_inferior.py").read_text(
            encoding="utf-8"
        )
        for aba in ("Git", "Executável", "HenTree", "SAC"):
            with self.subTest(aba_inferior=aba):
                self.assertIn(f"<b>{aba}</b>", inferior)


if __name__ == "__main__":
    unittest.main()
