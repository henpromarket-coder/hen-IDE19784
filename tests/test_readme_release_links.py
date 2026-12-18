#ao; test_readme_release_links.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import tempfile
import unittest
from pathlib import Path

from _MOTORES_.EXECUTAVEL.release.readme_links import (
    MARCADOR_FIM,
    MARCADOR_INICIO,
    atualizar_conteudo_readme,
    atualizar_readme_release,
)


class ReadmeReleaseLinksTests(unittest.TestCase):
    def test_creates_readme_and_all_four_links_for_target_repository(self):
        with tempfile.TemporaryDirectory() as temporario:
            caminho = Path(temporario) / "README.md"
            atualizar_readme_release(
                caminho,
                "hen/public-app",
                "app-teste.exe",
                "v1.2.3",
                "Aplicativo de Teste",
            )
            conteudo = caminho.read_text(encoding="utf-8")

        self.assertTrue(conteudo.startswith("# Aplicativo de Teste\n"))
        self.assertEqual(conteudo.count(MARCADOR_INICIO), 1)
        self.assertEqual(conteudo.count(MARCADOR_FIM), 1)
        self.assertIn(
            "https://github.com/hen/public-app/releases/latest",
            conteudo,
        )
        self.assertIn(
            "https://github.com/hen/public-app/releases/download/"
            "v1.2.3/app-teste.exe",
            conteudo,
        )
        self.assertIn(
            "https://github.com/hen/public-app/archive/refs/tags/v1.2.3.zip",
            conteudo,
        )
        self.assertIn(
            "https://github.com/hen/public-app/archive/refs/tags/v1.2.3.tar.gz",
            conteudo,
        )
        self.assertEqual(conteudo.count("- ["), 4)

    def test_replaces_section_idempotently_and_preserves_other_readme_text(self):
        conteudo = (
            "# Documentação do projeto\n\n"
            "Texto inicial que deve continuar.\n\n"
            f"{MARCADOR_INICIO}\n"
            "links antigos\n"
            f"{MARCADOR_FIM}\n\n"
            "Texto final que também deve continuar.\n"
        )

        primeira = atualizar_conteudo_readme(
            conteudo,
            "hen/public-app",
            "app-teste.exe",
            "v2.0.0",
            "Aplicativo",
        )
        segunda = atualizar_conteudo_readme(
            primeira,
            "hen/public-app",
            "app-teste.exe",
            "v2.0.0",
            "Aplicativo",
        )

        self.assertEqual(primeira, segunda)
        self.assertIn("Texto inicial que deve continuar.", segunda)
        self.assertIn("Texto final que também deve continuar.", segunda)
        self.assertNotIn("links antigos", segunda)
        self.assertEqual(segunda.count(MARCADOR_INICIO), 1)
        self.assertEqual(segunda.count(MARCADOR_FIM), 1)
        self.assertIn("/download/v2.0.0/app-teste.exe", segunda)
        self.assertNotIn("/download/v1.2.3/", segunda)

    def test_appends_to_existing_readme_and_preserves_crlf(self):
        conteudo = "# Aplicativo\r\n\r\nDescrição existente.\r\n"
        atualizado = atualizar_conteudo_readme(
            conteudo,
            "hen/private-app",
            "Nome do App.exe",
            "v3.0.0",
            "Aplicativo",
        )

        self.assertTrue(atualizado.startswith("# Aplicativo\r\n\r\n"))
        self.assertIn("Descrição existente.\r\n", atualizado)
        self.assertNotIn("\n", atualizado.replace("\r\n", ""))
        self.assertIn("Nome-do-App.exe", atualizado)
        self.assertIn("/download/v3.0.0/Nome-do-App.exe", atualizado)

    def test_refuses_to_write_through_readme_symlink(self):
        with tempfile.TemporaryDirectory() as temporario:
            raiz = Path(temporario)
            destino = raiz / "outside.md"
            readme = raiz / "README.md"
            destino.write_text("preservado\n", encoding="utf-8")
            readme.symlink_to(destino)

            with self.assertRaisesRegex(ValueError, "link simbólico"):
                atualizar_readme_release(
                    readme,
                    "hen/public-app",
                    "app-teste.exe",
                    "v1.0.0",
                    "Aplicativo",
                )

            self.assertEqual(
                destino.read_text(encoding="utf-8"),
                "preservado\n",
            )


if __name__ == "__main__":
    unittest.main()
