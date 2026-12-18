#ao; test_project_gitignore_defaults.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import tempfile
import unittest
from pathlib import Path

from COMPARTILHADO_.gitignore_projeto import garantir_gitignore


class ProjectGitignoreDefaultTests(unittest.TestCase):
    def test_creates_default_only_when_file_is_missing(self):
        with tempfile.TemporaryDirectory() as temporario:
            projeto = Path(temporario)
            criado = garantir_gitignore(str(projeto))
            primeiro_conteudo = (projeto / ".gitignore").read_text(encoding="utf-8")

            (projeto / ".gitignore").write_text(
                "# regras do usuário\n*.meuarquivo\n",
                encoding="utf-8",
            )
            criado_de_novo = garantir_gitignore(str(projeto))
            conteudo_preservado = (projeto / ".gitignore").read_text(
                encoding="utf-8"
            )

        self.assertTrue(criado)
        self.assertIn(".venv/", primeiro_conteudo)
        self.assertFalse(criado_de_novo)
        self.assertEqual(conteudo_preservado, "# regras do usuário\n*.meuarquivo\n")

    def test_existing_gitignore_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as temporario:
            gitignore = Path(temporario) / ".gitignore"
            gitignore.write_text("node_modules/\n", encoding="utf-8")

            self.assertFalse(garantir_gitignore(temporario))
            self.assertEqual(gitignore.read_text(encoding="utf-8"), "node_modules/\n")


if __name__ == "__main__":
    unittest.main()
