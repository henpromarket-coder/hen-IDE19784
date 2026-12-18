#ao; test_github_license.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import tempfile
import unittest
from pathlib import Path

from COMPARTILHADO_.licenca_repositorio import (
    criar_arquivo_licenca,
    localizar_arquivo_licenca,
)
from _MOTORES_.GITS.git_api import GitHubAPI


class GitHubLicenseTests(unittest.TestCase):
    def test_creates_official_license_text_without_changing_its_content(self):
        with tempfile.TemporaryDirectory() as temporario:
            projeto = Path(temporario) / "projeto"
            projeto.mkdir()

            caminho, criada = criar_arquivo_licenca(
                str(projeto),
                "MIT License\n\nCopyright (c) [year] [fullname]\n",
            )

            self.assertTrue(criada)
            self.assertEqual(caminho, projeto / "LICENSE")
            self.assertEqual(
                caminho.read_text(encoding="utf-8"),
                "MIT License\n\nCopyright (c) [year] [fullname]\n",
            )

    def test_existing_license_is_preserved(self):
        with tempfile.TemporaryDirectory() as temporario:
            projeto = Path(temporario) / "projeto"
            projeto.mkdir()
            existente = projeto / "License.md"
            existente.write_text("licença personalizada\n", encoding="utf-8")

            caminho, criada = criar_arquivo_licenca(
                str(projeto),
                "novo texto de licença",
            )

            self.assertFalse(criada)
            self.assertEqual(caminho, existente)
            self.assertEqual(
                existente.read_text(encoding="utf-8"),
                "licença personalizada\n",
            )
            self.assertIsNone(localizar_arquivo_licenca(str(Path(temporario) / "outro")))

    def test_rejects_empty_license_body(self):
        with tempfile.TemporaryDirectory() as temporario:
            with self.assertRaises(ValueError):
                criar_arquivo_licenca(temporario, " \n ")

    def test_fetches_license_template_from_github_endpoint(self):
        api = GitHubAPI()
        chamadas = []
        api._get = lambda endpoint: chamadas.append(endpoint) or {
            "key": "mit",
            "body": "MIT License",
        }

        resultado = api.obter_modelo_licenca(" MIT ")

        self.assertEqual(chamadas, ["/licenses/mit"])
        self.assertEqual(resultado["body"], "MIT License")

    def test_rejects_invalid_license_api_response(self):
        api = GitHubAPI()
        api._get = lambda _endpoint: {"key": "mit"}

        self.assertIsNone(api.obter_modelo_licenca("mit"))


if __name__ == "__main__":
    unittest.main()
