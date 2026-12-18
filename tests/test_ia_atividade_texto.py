#ao; test_ia_atividade_texto.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import unittest

from _MOTORES_.INTELIGENCIA_ARTIFICIAL.Ias.atividade_texto import (
    contar_linhas_diff,
    diff_texto,
    nome_atividade,
    resumo_grupo,
    texto_detalhe,
)


class TestAtividadeTexto(unittest.TestCase):
    def test_rotula_ferramentas_em_portugues(self):
        self.assertEqual(nome_atividade("LER", "src/ias.py"), "Leu ias.py")
        self.assertEqual(
            nome_atividade("RUN", "git status"),
            "Executou: git status",
        )

    def test_resume_grupo_de_arquivos_com_contagem_de_diff(self):
        operacoes = [
            {"cmd": "EDITAR", "arg": "ias.py"},
            {"cmd": "EDITAR", "arg": "painel_ia.py"},
            {"cmd": "EDITAR", "arg": "ias_handlers.py"},
            {"cmd": "LER", "arg": "arvore_visual.py"},
        ]

        texto = resumo_grupo(
            "arquivos",
            operacoes,
            adicionadas=20,
            removidas=22,
            cor_adicao="#00ff00",
            cor_remocao="#ff0000",
        )

        self.assertIn("Editou 3 arquivos, leu 1 arquivo", texto)
        self.assertIn(">+20</span>", texto)
        self.assertIn(">-22</span>", texto)

    def test_resume_comandos_e_busca_por_arquivos_distintos(self):
        comandos = [
            {"cmd": "GIT", "arg": "git status"},
            {"cmd": "RUN", "arg": "pytest"},
        ]
        busca = [{
            "cmd": "BUSCAR",
            "arg": "PainelChat",
            "arquivos": {"src/ias.py", "src/painel.py"},
        }]

        self.assertEqual(
            resumo_grupo("comandos", comandos),
            "Executou 2 comandos",
        )
        self.assertEqual(
            resumo_grupo("buscas", busca),
            "Buscou 'PainelChat' em 2 arquivos",
        )

    def test_calcula_linhas_adicionadas_e_removidas(self):
        self.assertEqual(
            contar_linhas_diff("inicio\nantigo\nfim", "inicio\nnovo\nextra\nfim"),
            (2, 1),
        )

    def test_limita_detalhe_a_trinta_linhas(self):
        linhas = texto_detalhe("\n".join(f"linha {n}" for n in range(35)))

        self.assertEqual(len(linhas.splitlines()), 31)
        self.assertTrue(linhas.endswith("… (saída limitada a 30 linhas)"))

    def test_formata_diff_selecionavel_com_limite_de_linhas(self):
        diff = diff_texto("valor = 1", "valor = 2")

        self.assertIn("-valor = 1", diff)
        self.assertIn("+valor = 2", diff)
        self.assertIn("--- antes", diff)
        self.assertIn("+++ depois", diff)


if __name__ == "__main__":
    unittest.main()
