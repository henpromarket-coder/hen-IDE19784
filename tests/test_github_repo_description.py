#ao; test_github_repo_description.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import unittest
from unittest.mock import patch

from _MOTORES_.GITS.git_api import GitHubAPI


class GitHubRepositoryDescriptionTests(unittest.TestCase):
    def test_create_repository_sends_the_description_to_github(self):
        api = GitHubAPI()
        resposta = {"name": "meu-projeto"}

        with patch.object(api, "_post", return_value=resposta) as post:
            resultado = api.criar_repositorio(
                "meu projeto",
                descricao="Descrição curta",
                privado=True,
            )

        self.assertEqual(resultado, resposta)
        post.assert_called_once_with(
            "/user/repos",
            {
                "name": "meu-projeto",
                "description": "Descrição curta",
                "private": True,
                "auto_init": False,
            },
        )

    def test_create_repository_limits_description_to_350_characters(self):
        api = GitHubAPI()
        with patch.object(api, "_post", return_value={}) as post:
            api.criar_repositorio("demo", descricao="x" * 400)

        self.assertEqual(len(post.call_args.args[1]["description"]), 350)


if __name__ == "__main__":
    unittest.main()
