#ao; test_project_templates.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from CONFIGURA_ import gerenciador_templates


class ProjectTemplatesTests(unittest.TestCase):
    def _item_main(self):
        return {
            "tipo": "arquivo",
            "nome": "main",
            "ext": ".py",
            "conteudo": "print('ok')",
        }

    def test_default_template_does_not_add_readme(self):
        with tempfile.TemporaryDirectory() as temporario:
            arquivo_templates = Path(temporario) / "templates_projeto.json"
            with (
                patch.object(gerenciador_templates, "_ARQUIVO", str(arquivo_templates)),
                patch.object(gerenciador_templates, "PASTA_APPDATA", temporario),
            ):
                templates = gerenciador_templates.carregar()

        self.assertEqual([item["nome"] for item in templates], ["main"])

    def test_saving_templates_does_not_add_readme(self):
        with tempfile.TemporaryDirectory() as temporario:
            arquivo_templates = Path(temporario) / "templates_projeto.json"
            itens = [self._item_main()]

            with (
                patch.object(gerenciador_templates, "_ARQUIVO", str(arquivo_templates)),
                patch.object(gerenciador_templates, "PASTA_APPDATA", temporario),
            ):
                gerenciador_templates.salvar(itens)
                dados = json.loads(arquivo_templates.read_text(encoding="utf-8"))
                carregados = gerenciador_templates.carregar()

        self.assertEqual(dados["versao"], 2)
        self.assertEqual(dados["templates"], itens)
        self.assertEqual(carregados, itens)

    def test_empty_extension_is_preserved_and_legacy_duplicate_is_removed(self):
        with tempfile.TemporaryDirectory() as temporario:
            arquivo_templates = Path(temporario) / "templates_projeto.json"
            arquivo_templates.write_text(
                json.dumps([
                    self._item_main(),
                    {
                        "tipo": "arquivo",
                        "nome": ".gitignore",
                        "ext": "",
                        "conteudo": "*.log",
                    },
                    {
                        "tipo": "arquivo",
                        "nome": ".gitignore",
                        "ext": ".py",
                        "conteudo": "",
                    },
                    {
                        "tipo": "arquivo",
                        "nome": "README",
                        "ext": ".txt",
                        "conteudo": "",
                    },
                ]),
                encoding="utf-8",
            )

            with patch.object(
                gerenciador_templates, "_ARQUIVO", str(arquivo_templates)
            ):
                templates = gerenciador_templates.carregar()

        self.assertEqual(
            [(item["nome"], item["ext"]) for item in templates],
            [("main", ".py"), (".gitignore", "")],
        )

    def test_legacy_gitignore_py_becomes_extensionless_gitignore(self):
        with tempfile.TemporaryDirectory() as temporario:
            arquivo_templates = Path(temporario) / "templates_projeto.json"
            arquivo_templates.write_text(
                json.dumps([{
                    "tipo": "arquivo",
                    "nome": ".gitignore",
                    "ext": ".py",
                    "conteudo": ".venv/\n",
                }]),
                encoding="utf-8",
            )

            with patch.object(
                gerenciador_templates, "_ARQUIVO", str(arquivo_templates)
            ):
                templates = gerenciador_templates.carregar()

        self.assertEqual(templates[0]["nome"], ".gitignore")
        self.assertEqual(templates[0]["ext"], "")
        self.assertEqual(templates[0]["conteudo"], ".venv/\n")

    def test_custom_readme_content_is_preserved(self):
        with tempfile.TemporaryDirectory() as temporario:
            arquivo_templates = Path(temporario) / "templates_projeto.json"
            readme = {
                "tipo": "arquivo",
                "nome": "README",
                "ext": ".txt",
                "conteudo": "Instruções do projeto",
            }
            arquivo_templates.write_text(json.dumps([readme]), encoding="utf-8")

            with patch.object(
                gerenciador_templates, "_ARQUIVO", str(arquivo_templates)
            ):
                templates = gerenciador_templates.carregar()

        self.assertEqual(templates, [readme])

    def test_user_added_empty_readme_survives_versioned_save(self):
        with tempfile.TemporaryDirectory() as temporario:
            arquivo_templates = Path(temporario) / "templates_projeto.json"
            readme = {
                "tipo": "arquivo",
                "nome": "README",
                "ext": ".txt",
                "conteudo": "",
            }

            with (
                patch.object(gerenciador_templates, "_ARQUIVO", str(arquivo_templates)),
                patch.object(gerenciador_templates, "PASTA_APPDATA", temporario),
            ):
                gerenciador_templates.salvar([readme])
                templates = gerenciador_templates.carregar()

        self.assertEqual(templates, [readme])

    def test_nested_folders_round_trip(self):
        itens = [
            {
                "tipo": "pasta",
                "nome": "src",
                "filhos": [
                    {
                        "tipo": "arquivo",
                        "nome": "main",
                        "ext": ".py",
                        "conteudo": "print('ok')",
                    },
                    {
                        "tipo": "pasta",
                        "nome": "utils",
                        "filhos": [
                            {
                                "tipo": "arquivo",
                                "nome": "config",
                                "ext": ".json",
                                "conteudo": "{}",
                            }
                        ],
                    },
                ],
            }
        ]

        with tempfile.TemporaryDirectory() as temporario:
            arquivo_templates = Path(temporario) / "templates_projeto.json"
            with (
                patch.object(gerenciador_templates, "_ARQUIVO", str(arquivo_templates)),
                patch.object(gerenciador_templates, "PASTA_APPDATA", temporario),
            ):
                gerenciador_templates.salvar(itens)
                carregados = gerenciador_templates.carregar()

        self.assertEqual(carregados, itens)

    def test_removed_template_stays_removed_after_save_and_reload(self):
        with tempfile.TemporaryDirectory() as temporario:
            arquivo_templates = Path(temporario) / "templates_projeto.json"
            readme = {
                "tipo": "arquivo",
                "nome": "README",
                "ext": ".txt",
                "conteudo": "texto escolhido pelo usuário",
            }

            with (
                patch.object(gerenciador_templates, "_ARQUIVO", str(arquivo_templates)),
                patch.object(gerenciador_templates, "PASTA_APPDATA", temporario),
            ):
                gerenciador_templates.salvar([self._item_main(), readme])
                gerenciador_templates.salvar([self._item_main()])
                carregados = gerenciador_templates.carregar()

        self.assertEqual(carregados, [self._item_main()])


if __name__ == "__main__":
    unittest.main()
