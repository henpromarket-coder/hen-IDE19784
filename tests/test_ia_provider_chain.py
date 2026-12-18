#ao; test_ia_provider_chain.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import unittest

from _MOTORES_.INTELIGENCIA_ARTIFICIAL.Ias._chunks import (
    limite_menor_para_custo,
)
from _MOTORES_.INTELIGENCIA_ARTIFICIAL.Ias.cadeia_provedores import (
    ErroCadeiaProvedores,
    executar_cadeia,
)


class _Logger:
    def aviso(self, *args):
        pass

    def erro(self, *args):
        pass


class TestCadeiaProvedores(unittest.TestCase):
    def test_tenta_provedores_em_ordem_e_para_no_primeiro_sucesso(self):
        candidatos = [
            (1, {"nome": "primeiro"}),
            (2, {"nome": "segundo"}),
            (3, {"nome": "terceiro"}),
        ]
        tentativas = []

        def executar(config, _mensagens):
            tentativas.append(config["nome"])
            if config["nome"] != "terceiro":
                raise RuntimeError(f"falha em {config['nome']}")
            return {"content": "resposta"}

        resultado = executar_cadeia(
            "principal",
            candidatos,
            [],
            executar,
            extrair_conteudo=lambda resposta: resposta["content"],
            logger=_Logger(),
        )

        self.assertEqual(tentativas, ["primeiro", "segundo", "terceiro"])
        self.assertEqual(resultado["content"], "resposta")

    def test_falha_final_informa_todos_os_provedores_tentados(self):
        candidatos = [
            (1, {"nome": "primeiro"}),
            (2, {"nome": "segundo"}),
        ]

        def executar(config, _mensagens):
            raise RuntimeError(f"falha em {config['nome']}")

        with self.assertRaises(ErroCadeiaProvedores) as contexto:
            executar_cadeia(
                "planejador",
                candidatos,
                [],
                executar,
                logger=_Logger(),
            )

        erro = contexto.exception
        self.assertEqual([falha[0] for falha in erro.falhas], ["primeiro", "segundo"])
        self.assertIn("primeiro", str(erro))
        self.assertIn("segundo", str(erro))

    def test_orcamento_em_voo_nao_reduz_tokens_para_repetir_no_mesmo_provedor(self):
        erro = RuntimeError("HTTP 402 in_flight_budget_exhausted")

        self.assertIsNone(limite_menor_para_custo(erro, 2048))

    def test_orcamento_por_peso_ainda_permite_reduzir_tokens(self):
        erro = RuntimeError("HTTP 402 weight_exceeds_budget")

        self.assertEqual(limite_menor_para_custo(erro, 2048), 1024)

    def test_reducao_de_tokens_para_quando_atinge_limite_minimo(self):
        erro = RuntimeError("HTTP 402 weight_exceeds_budget")
        limite = 4096
        tentativas = []

        while limite is not None:
            limite = limite_menor_para_custo(erro, limite)
            if limite is not None:
                tentativas.append(limite)

        self.assertEqual(tentativas, [2048, 1024, 512, 256])


if __name__ == "__main__":
    unittest.main()
