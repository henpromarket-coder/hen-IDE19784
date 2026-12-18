# 📁 _NUCLEO_/APP/editor_empty_state_logic.py
"""Lógica sem dependência de Qt para o estado vazio da área do editor."""

from collections.abc import Callable, Iterable


def pagina_editor_para_contagem(tab_count: int, tabs, empty_state):
    return empty_state if tab_count == 0 else tabs


def atualizar_pagina_editor(stack, tabs, empty_state):
    pagina = pagina_editor_para_contagem(tabs.count(), tabs, empty_state)
    if stack.currentWidget() is not pagina:
        stack.setCurrentWidget(pagina)
    return pagina


def atalhos_para_acoes(gerenciador, acoes: Iterable[str]) -> dict[str, tuple[str, ...]]:
    if gerenciador is None:
        return {acao: () for acao in acoes}

    return {
        acao: tuple(
            tecla
            for tecla in gerenciador.teclas_da_acao(acao)
            if isinstance(tecla, str) and tecla.strip()
        )
        for acao in acoes
    }


class AtalhosDinamicos:
    def __init__(
        self,
        gerenciador,
        acoes: Iterable[str],
        ao_atualizar: Callable[[dict[str, tuple[str, ...]]], None],
    ):
        self._gerenciador = gerenciador
        self._acoes = tuple(acoes)
        self._ao_atualizar = ao_atualizar
        self._atalhos = {}

        sinal = getattr(gerenciador, "atalhos_recarregados", None)
        if sinal is not None:
            sinal.connect(self.recarregar)
        self.recarregar()

    @property
    def atalhos(self) -> dict[str, tuple[str, ...]]:
        return dict(self._atalhos)

    @property
    def gerenciador(self):
        return self._gerenciador

    def recarregar(self, *_args) -> None:
        self._atalhos = atalhos_para_acoes(self._gerenciador, self._acoes)
        self._ao_atualizar(self.atalhos)
