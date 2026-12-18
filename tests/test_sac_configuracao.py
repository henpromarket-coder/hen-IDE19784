#ao; test_sac_configuracao.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import tempfile
import unittest
from pathlib import Path

from _MOTORES_.SAC.configuracao import ConfiguracaoSAC


class SACConfigurationTests(unittest.TestCase):
    def test_preferences_are_saved_and_loaded_by_section(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "sac.json"
            cfg = ConfiguracaoSAC(caminho)
            cfg.salvar({
                "indice": {
                    "extensoes_texto": [".py", ".rs"],
                    "pastas_ignorar": ["build"],
                },
                "documentador": {
                    "extensoes_docaveis": [".md"],
                    "min_arquivos_pasta": 3,
                },
                "diagnostico": {"limite_linhas_funcao": 80},
            })

            carregada = ConfiguracaoSAC(caminho)
            self.assertEqual(
                carregada.obter("indice", "extensoes_texto"),
                [".py", ".rs"],
            )
            self.assertEqual(
                carregada.obter("indice", "pastas_ignorar"), ["build"]
            )
            self.assertEqual(
                carregada.obter("documentador", "min_arquivos_pasta"), 3
            )
            self.assertEqual(
                carregada.obter("diagnostico", "limite_linhas_funcao"), 80
            )


if __name__ == "__main__":
    unittest.main()
