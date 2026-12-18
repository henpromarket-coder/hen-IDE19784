#ao; test_editor_empty_state.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import unittest
from pathlib import Path

from CONFIGURA_ import _ler_json
from _NUCLEO_.APP.editor_empty_state_logic import (
    AtalhosDinamicos,
    atualizar_pagina_editor,
)


ROOT = Path(__file__).resolve().parents[1]
ACOES_PRINCIPAIS = (
    "ide::AlternarPainelArquivos",
    "terminal::AlternarVisibilidade",
    "ide::AlternarPainelGit",
    "ide::AlternarPainelIA",
)


class _TabsFalsas:
    def __init__(self, contagem=0):
        self._contagem = contagem

    def count(self):
        return self._contagem

    def definir_contagem(self, contagem):
        self._contagem = contagem


class _StackFalso:
    def __init__(self):
        self.pagina = None

    def currentWidget(self):
        return self.pagina

    def setCurrentWidget(self, pagina):
        self.pagina = pagina


class _AtalhosFalsos:
    def __init__(self, atalhos):
        self.atalhos = atalhos
        self.atalhos_recarregados = _SinalFalso()

    def teclas_da_acao(self, acao):
        return list(self.atalhos.get(acao, ()))

    def recarregar(self):
        self.atalhos_recarregados.emit()


class _SinalFalso:
    def __init__(self):
        self._callbacks = []

    def connect(self, callback):
        self._callbacks.append(callback)

    def emit(self):
        for callback in self._callbacks:
            callback()


class EditorEmptyStateTests(unittest.TestCase):
    def test_alterna_entre_estado_vazio_e_abas_por_contagem(self):
        tabs = _TabsFalsas()
        vazio = object()
        stack = _StackFalso()

        self.assertIs(atualizar_pagina_editor(stack, tabs, vazio), vazio)
        self.assertIs(stack.currentWidget(), vazio)

        tabs.definir_contagem(1)
        self.assertIs(atualizar_pagina_editor(stack, tabs, vazio), tabs)
        self.assertIs(stack.currentWidget(), tabs)

        tabs.definir_contagem(0)
        self.assertIs(atualizar_pagina_editor(stack, tabs, vazio), vazio)
        self.assertIs(stack.currentWidget(), vazio)

    def test_le_atalhos_das_acoes_principais_do_json_e_reflete_reloads(self):
        dados = _ler_json(str(ROOT / "CONFIGURA_" / "atalhos.json"))
        mapa = {}
        for bloco in dados:
            for tecla, acao in bloco.get("atalhos", {}).items():
                mapa.setdefault(acao, []).append(tecla)

        gerenciador = _AtalhosFalsos(mapa)
        exibidos = []
        dinamicos = AtalhosDinamicos(
            gerenciador,
            ACOES_PRINCIPAIS,
            exibidos.append,
        )
        iniciais = dinamicos.atalhos

        self.assertEqual(iniciais["ide::AlternarPainelArquivos"], ("ctrl-shift-p",))
        self.assertEqual(
            iniciais["terminal::AlternarVisibilidade"],
            ("ctrl-shift-t",),
        )
        self.assertEqual(iniciais["ide::AlternarPainelGit"], ("ctrl-shift-g",))
        self.assertEqual(iniciais["ide::AlternarPainelIA"], ("ctrl-shift-i",))

        gerenciador.atalhos["ide::AlternarPainelArquivos"] = ["alt-p"]
        gerenciador.recarregar()
        atualizados = dinamicos.atalhos
        self.assertEqual(atualizados["ide::AlternarPainelArquivos"], ("alt-p",))
        self.assertEqual(exibidos[-1], atualizados)


if __name__ == "__main__":
    unittest.main()
