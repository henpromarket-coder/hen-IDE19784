#ao; test_atalhos.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

"""Regressões para o arquivo de atalhos e seu seed no AppData."""

import ast
import importlib.util
import tempfile
import unittest
from pathlib import Path

from CONFIGURA_ import (
    ATALHO_ABRIR_NAVEGADOR,
    _ler_json,
)
from COMPARTILHADO_.APPDATA.estrutura import (
    _arquivo_persistente_valido,
    garantir_estrutura,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_ROOT = PROJECT_ROOT / "CONFIGURA_"
SHORTCUTS_FILE = CONFIG_ROOT / "atalhos.json"
MAIN_WINDOW_ROOT = PROJECT_ROOT / "_NUCLEO_" / "APP" / "Main_window"


def _ler_mapa_acoes():
    """Lê _ACOES do código sem importar dependências Qt no teste estático."""
    source = (CONFIG_ROOT / "gerenciador_atalhos.py").read_text(encoding="utf-8")
    module = ast.parse(source)
    for node in module.body:
        if (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == "_ACOES"
        ):
            return ast.literal_eval(node.value)
    raise AssertionError("_ACOES não foi encontrado no gerenciador de atalhos")


def _ler_metodos_mainwindow():
    """Reúne os métodos declarados pela MainWindow e seus mixins-base."""
    classes = {}
    for caminho in MAIN_WINDOW_ROOT.glob("*.py"):
        module = ast.parse(caminho.read_text(encoding="utf-8"))
        for node in module.body:
            if isinstance(node, ast.ClassDef):
                classes[node.name] = node

    main_window = classes.get("MainWindow")
    if main_window is None:
        raise AssertionError("A classe MainWindow não foi encontrada")

    nomes_bases = [
        base.id if isinstance(base, ast.Name) else ast.unparse(base)
        for base in main_window.bases
    ]
    metodos = set()
    for nome_base in nomes_bases:
        base = classes.get(nome_base)
        if base is None:
            raise AssertionError(f"Classe-base da MainWindow ausente: {nome_base}")
        metodos.update(
            node.name
            for node in base.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        )
    return metodos


class AtalhosTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.blocos = _ler_json(str(SHORTCUTS_FILE))
        cls.acoes = _ler_mapa_acoes()
        cls.metodos_mainwindow = _ler_metodos_mainwindow()
        cls.atalhos = [
            (bloco.get("contexto", ""), tecla, acao)
            for bloco in cls.blocos
            for tecla, acao in bloco.get("atalhos", {}).items()
        ]

    def test_fabrica_com_comentarios_e_valida_e_semeada_no_appdata(self):
        self.assertTrue(_arquivo_persistente_valido(str(SHORTCUTS_FILE)))

        with tempfile.TemporaryDirectory(prefix="hen-atalhos-seed-") as tmp:
            criados = garantir_estrutura(tmp, str(CONFIG_ROOT))
            destino = Path(tmp) / "configuracoes" / "atalhos.json"

            self.assertTrue(destino.is_file())
            self.assertIn(str(destino), criados)
            self.assertEqual(destino.read_bytes(), SHORTCUTS_FILE.read_bytes())
            self.assertTrue(_ler_json(str(destino)))

    def test_todas_as_acoes_do_json_estao_mapeadas_e_existentes_na_mainwindow(self):
        self.assertTrue(self.atalhos)
        for contexto, tecla, acao in self.atalhos:
            with self.subTest(contexto=contexto, tecla=tecla, acao=acao):
                self.assertIn(acao, self.acoes, f"Ação sem entrada em _ACOES: {acao}")
                self.assertIn(
                    self.acoes[acao],
                    self.metodos_mainwindow,
                    f"Handler ausente na MainWindow: {self.acoes[acao]}",
                )

    def test_sequencias_nao_sao_vazias_ou_malformadas(self):
        modificadores = {"ctrl", "alt", "shift", "meta", "win"}
        nomes_de_tecla = {
            "backspace", "del", "down", "end", "enter", "esc", "home",
            "left", "pageup", "pagedown", "plus", "right", "return",
            "space", "tab", "up", "=", "/",
        }
        nomes_de_tecla.update(f"f{numero}" for numero in range(1, 13))

        for contexto, tecla, _acao in self.atalhos:
            with self.subTest(contexto=contexto, tecla=tecla):
                partes = tecla.casefold().split("-")
                self.assertTrue(tecla.strip(), "atalho vazio")
                self.assertTrue(all(partes), f"atalho com segmento vazio: {tecla}")
                self.assertNotIn(
                    "tab",
                    partes[-1:],
                    "Tab deve ser tratado pelo próprio editor, não globalmente",
                )
                self.assertNotIn(
                    "shift-tab",
                    {tecla.casefold()},
                    "Shift+Tab deve ser tratado pelo próprio editor",
                )
                self.assertTrue(
                    all(parte in modificadores for parte in partes[:-1]),
                    f"modificador inesperado em {tecla}",
                )
                final = partes[-1]
                self.assertTrue(
                    final in nomes_de_tecla
                    or (len(final) == 1 and final.isalnum()),
                    f"tecla final inválida em {tecla}",
                )

    def test_atribuições_de_paineis_projeto_e_configuracoes_estao_alinhadas(self):
        por_tecla = {tecla: acao for _contexto, tecla, acao in self.atalhos}
        esperados = {
            "ctrl-shift-p": "ide::AlternarPainelArquivos",
            "ctrl-shift-i": "ide::AlternarPainelIA",
            "ctrl-shift-n": "ide::NovoProjeto",
            "ctrl-shift-o": "ide::AbrirProjeto",
            "ctrl-3": "ide::AbrirArquivoConfiguracoes",
            "ctrl-5": "ide::AbrirEditorConfig",
            "ctrl-7": "ide::AbrirArquivoNucleo",
            "ctrl-8": "ide::AbrirExecutores",
            "ctrl-9": "ide::AbrirArquivoExecutavel",
            "f5": "editor::ExecutarCodigo",
            "ctrl-t": "terminal::NovoTerminal",
            "ctrl-shift-t": "terminal::AlternarVisibilidade",
            "ctrl-alt-f": "ide::FormatarCodigo",
        }
        for tecla, acao in esperados.items():
            with self.subTest(tecla=tecla):
                self.assertEqual(por_tecla.get(tecla), acao)

        self.assertNotIn("tab", por_tecla)
        self.assertNotIn("shift-tab", por_tecla)
        self.assertEqual(ATALHO_ABRIR_NAVEGADOR, "Ctrl+Shift+B")

    def test_ctrl_shift_b_abre_o_navegador_integrado(self):
        atalhos_navegador = {
            tecla: acao
            for contexto, tecla, acao in self.atalhos
            if contexto.casefold() == "navegador"
        }
        self.assertEqual(
            atalhos_navegador.get("ctrl-shift-b"),
            "navegador::AbrirNavegador",
        )
        self.assertEqual(self.acoes["navegador::AbrirNavegador"], "abrir_navegador")
        self.assertIn("abrir_navegador", self.metodos_mainwindow)

    @unittest.skipUnless(
        importlib.util.find_spec("PySide6"),
        "QKeySequence requer PySide6, ausente neste ambiente.",
    )
    def test_qkeysequence_aceita_todas_as_teclas(self):
        from PySide6.QtGui import QKeySequence

        from CONFIGURA_.gerenciador_atalhos import GerenciadorAtalhos

        for contexto, tecla, _acao in self.atalhos:
            with self.subTest(contexto=contexto, tecla=tecla):
                sequencia = QKeySequence(
                    GerenciadorAtalhos._converter_tecla(tecla)
                )
                self.assertFalse(sequencia.isEmpty(), f"tecla inválida: {tecla}")


if __name__ == "__main__":
    unittest.main()
