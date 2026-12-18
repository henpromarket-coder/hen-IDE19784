#ao; test_ia_provider_fallback.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import unittest

from _MOTORES_.INTELIGENCIA_ARTIFICIAL.Ias.cadeia_provedores import (
    executar_cadeia,
)
from _MOTORES_.INTELIGENCIA_ARTIFICIAL.Ias.prioridades_provedores import (
    ciclar_prioridade,
    prioridade_atual,
    provedores_priorizados,
)


class _LoggerFalso:
    def __init__(self):
        self.avisos = []
        self.erros = []

    def aviso(self, *args):
        self.avisos.append(args)

    def erro(self, *args):
        self.erros.append(args)


class CadeiaProvedoresTests(unittest.TestCase):
    def test_fallback_1_2_3_preserva_payload_completo(self):
        payload = [
            {"role": "system", "content": "Regras do projeto"},
            {"role": "user", "content": "Corrija o erro"},
            {"role": "system", "content": "Contexto: arquivo e saída do terminal"},
        ]
        candidatos = [
            (1, {"id": "a", "nome": "Bot A", "base_url": "https://a"}),
            (2, {"id": "b", "nome": "Bot B", "base_url": "https://b"}),
            (3, {"id": "c", "nome": "Bot C", "base_url": "https://c"}),
        ]
        logger = _LoggerFalso()
        tentativas = []

        def executar(config, mensagens):
            tentativas.append((config, mensagens))
            if config["id"] in {"a", "b"}:
                raise TimeoutError(f"falha simulada em {config['nome']}")
            return {"content": "resposta final"}

        resposta = executar_cadeia(
            "principal",
            candidatos,
            payload,
            executar,
            extrair_conteudo=lambda resultado: resultado["content"],
            logger=logger,
        )

        self.assertEqual(resposta["content"], "resposta final")
        self.assertEqual([config["id"] for config, _ in tentativas], ["a", "b", "c"])
        self.assertTrue(all(mensagens is payload for _, mensagens in tentativas))
        self.assertEqual(
            [mensagens for _, mensagens in tentativas],
            [payload, payload, payload],
        )
        self.assertEqual(len(logger.avisos), 2)
        self.assertIn("Bot A' (1°)", logger.avisos[0][2])
        self.assertIn("Bot B' (2°)", logger.avisos[0][2])
        self.assertIn("Bot C' (3°)", logger.avisos[1][2])

    def test_resposta_vazia_avanca_para_o_proximo_provedor(self):
        logger = _LoggerFalso()
        usados = []
        resultado = executar_cadeia(
            "hen",
            [(1, {"id": "a"}), (2, {"id": "b"})],
            [{"role": "user", "content": "analisar"}],
            lambda config, mensagens: (
                usados.append(config["id"]) or
                ("" if config["id"] == "a" else "análise")
            ),
            logger=logger,
        )

        self.assertEqual(resultado, "análise")
        self.assertEqual(usados, ["a", "b"])
        self.assertEqual(len(logger.avisos), 1)

    def test_lista_respeita_prioridades_com_slots_vazios(self):
        provedores = {
            "a": {"id": "a", "nome": "Bot A"},
            "b": {"id": "b", "nome": "Bot B"},
        }

        candidatos = provedores_priorizados([None, "b", None, "a"], provedores)

        self.assertEqual(
            candidatos,
            [(2, provedores["b"]), (4, provedores["a"])],
        )

    def test_celula_cicla_de_dash_ate_total_e_volta_a_dash(self):
        slots = []
        ids = {"a", "b", "c"}
        prioridades = []
        for _ in range(4):
            slots, prioridade = ciclar_prioridade(slots, "a", 3, ids)
            prioridades.append(prioridade)

        self.assertEqual(prioridades, [1, 2, 3, 0])
        self.assertEqual(prioridade_atual(slots, "a"), 0)
        self.assertEqual(slots, [])

    def test_prioridade_ocupada_troca_sem_duplicar_bots(self):
        slots, prioridade = ciclar_prioridade(
            ["a", "b"],
            "a",
            3,
            {"a", "b", "c"},
        )

        self.assertEqual(prioridade, 2)
        self.assertEqual(slots, ["b", "a"])
        self.assertEqual(len([slot for slot in slots if slot]), len(set(slots)))

    def test_bot_novo_toma_prioridade_um_sem_perder_os_existentes(self):
        slots, prioridade = ciclar_prioridade(
            ["a", "b", None],
            "c",
            3,
            {"a", "b", "c"},
        )

        self.assertEqual(prioridade, 1)
        self.assertEqual(slots, ["c", "b", "a"])


if __name__ == "__main__":
    unittest.main()
