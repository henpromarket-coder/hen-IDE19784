#ao; test_ai_web_context.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import unittest

from _MOTORES_.INTELIGENCIA_ARTIFICIAL.Ias._regexes import (
    mensagem_pede_contexto_web,
)


class WebContextRequestTests(unittest.TestCase):
    def test_detects_explicit_page_read_request_in_portuguese(self):
        self.assertTrue(
            mensagem_pede_contexto_web(
                "Veja que tipo de página está aberta no navegador e leia o conteúdo."
            )
        )
        self.assertTrue(
            mensagem_pede_contexto_web("Resume o que está nesta página.")
        )

    def test_does_not_attach_page_to_unrelated_messages(self):
        self.assertFalse(
            mensagem_pede_contexto_web("Como funciona uma fila em Python?")
        )
        self.assertFalse(
            mensagem_pede_contexto_web("O navegador está aberto?")
        )


if __name__ == "__main__":
    unittest.main()
