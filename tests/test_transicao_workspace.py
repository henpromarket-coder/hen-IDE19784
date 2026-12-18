#ao; test_transicao_workspace.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import unittest

from _NUCLEO_.APP.transicao_workspace import (
    transicionar_picker_para_mainwindow,
)


class _Overlay:
    def __init__(self, eventos):
        self.eventos = eventos

    def set_mensagem(self, mensagem):
        self.eventos.append(("mensagem", mensagem))

    def fechar_suave(self):
        self.eventos.append(("fechar_suave",))


class WorkspaceTransitionTests(unittest.TestCase):
    def test_picker_closes_only_after_main_window_is_shown(self):
        eventos = []
        janela = object()
        resultado = transicionar_picker_para_mainwindow(
            overlay=_Overlay(eventos),
            construir_main=lambda: (eventos.append(("construir",)), janela)[1],
            exibir_main=lambda value: eventos.append(("exibir", value)),
            fechar_picker=lambda: eventos.append(("fechar_picker",)),
            processar_eventos=lambda: eventos.append(("processar_eventos",)),
        )
        self.assertIs(resultado, janela)
        self.assertEqual(
            eventos,
            [
                ("mensagem", "Inicializando núcleo e motores..."),
                ("processar_eventos",),
                ("construir",),
                ("mensagem", "Abrindo workspace..."),
                ("exibir", janela),
                ("processar_eventos",),
                ("fechar_picker",),
            ],
        )

    def test_failed_construction_keeps_picker_and_fades_overlay(self):
        eventos = []

        def falhar():
            eventos.append(("construir",))
            raise RuntimeError("falha de teste")

        with self.assertRaisesRegex(RuntimeError, "falha de teste"):
            transicionar_picker_para_mainwindow(
                overlay=_Overlay(eventos),
                construir_main=falhar,
                exibir_main=lambda _window: eventos.append(("exibir",)),
                fechar_picker=lambda: eventos.append(("fechar_picker",)),
                processar_eventos=lambda: eventos.append(("processar_eventos",)),
            )
        self.assertEqual(
            eventos,
            [
                ("mensagem", "Inicializando núcleo e motores..."),
                ("processar_eventos",),
                ("construir",),
                ("fechar_suave",),
            ],
        )


if __name__ == "__main__":
    unittest.main()
