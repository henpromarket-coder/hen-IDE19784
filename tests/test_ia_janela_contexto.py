#ao; test_ia_janela_contexto.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import unittest

from _MOTORES_.INTELIGENCIA_ARTIFICIAL.Ias.janela_contexto import (
    limitar_historico,
)


class TestJanelaContexto(unittest.TestCase):
    def test_preserva_prompt_e_janela_recente_sem_mutar_historico(self):
        historico = [
            {"role": "system", "content": "instruções"},
            {"role": "user", "content": "antigo " * 20},
            {"role": "assistant", "content": "resposta antiga"},
            {"role": "user", "content": "pergunta atual"},
        ]
        original = [dict(mensagem) for mensagem in historico]

        mensagens, omitidas, caracteres = limitar_historico(historico, 140)

        self.assertEqual(omitidas, 2)
        self.assertEqual(mensagens[-1], historico[-1])
        self.assertIn("instruções", mensagens[0]["content"])
        self.assertIn("Mensagens antigas omitidas", mensagens[0]["content"])
        self.assertEqual(historico, original)
        self.assertEqual(
            caracteres,
            sum(len(mensagem["content"]) for mensagem in mensagens),
        )

    def test_mantem_mensagem_atual_mesmo_se_ela_exceder_o_limite(self):
        atual = {"role": "user", "content": "x" * 100}

        mensagens, omitidas, caracteres = limitar_historico(
            [{"role": "system", "content": "sistema"}, atual],
            limite_caracteres=20,
        )

        self.assertEqual(omitidas, 0)
        self.assertEqual(mensagens[-1], atual)
        self.assertGreater(caracteres, 20)

    def test_historico_curto_permanece_inalterado(self):
        historico = [
            {"role": "system", "content": "sistema"},
            {"role": "user", "content": "pergunta"},
        ]

        mensagens, omitidas, _ = limitar_historico(historico, 100)

        self.assertEqual(mensagens, historico)
        self.assertEqual(omitidas, 0)

    def test_historico_longo_fica_limitado_e_preserva_a_ultima_pergunta(self):
        historico = [{"role": "system", "content": "instruções"}]
        for indice in range(99):
            historico.append(
                {
                    "role": "user" if indice % 2 == 0 else "assistant",
                    "content": f"mensagem-{indice} " + ("x" * 1_000),
                }
            )
        historico.append({"role": "user", "content": "pedido atual"})

        mensagens, omitidas, caracteres = limitar_historico(historico)

        self.assertGreater(omitidas, 0)
        self.assertLessEqual(caracteres, 48_000)
        self.assertEqual(mensagens[-1]["content"], "pedido atual")


if __name__ == "__main__":
    unittest.main()
