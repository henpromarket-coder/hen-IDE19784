#ao; test_project_file_tree.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from COMPARTILHADO_.projeto_arquivos import (
    criar_arquivos_projeto,
    ler_metadados_projeto,
    localizar_readme,
    nome_diretorio_valido,
    salvar_metadados_projeto,
    sugerir_descricao_repositorio,
    sugerir_nome_diretorio,
)


class ProjectFileTreeTests(unittest.TestCase):
    def test_importing_nucleo_package_does_not_import_pyside(self):
        codigo = (
            "import sys; import _NUCLEO_; "
            "assert not any(name == 'PySide6' or name.startswith('PySide6.') "
            "for name in sys.modules)"
        )
        subprocess.run([sys.executable, "-c", codigo], check=True)

    @unittest.skipUnless(
        importlib.util.find_spec("PySide6"),
        "O teste de exportação da árvore exige PySide6.",
    )
    def test_legacy_file_tree_import_reexports_core_panel(self):
        from _NUCLEO_.FILE_TREE import PainelArquivos as CorePainelArquivos
        from _MOTORES_.FILE_TREE import PainelArquivos as LegacyPainelArquivos

        self.assertIs(LegacyPainelArquivos, CorePainelArquivos)

    def test_creates_nested_tree_and_preserves_extensionless_gitignore(self):
        with tempfile.TemporaryDirectory() as temporario:
            projeto = Path(temporario) / "novo"
            templates = [
                {
                    "tipo": "arquivo",
                    "nome": ".gitignore",
                    "ext": "",
                    "conteudo": "minhas-regras/\n",
                },
                {
                    "tipo": "arquivo",
                    "nome": "INSTALL",
                    "ext": ".txt",
                    "conteudo": "instalação\n",
                },
                {
                    "tipo": "pasta",
                    "nome": "src",
                    "filhos": [
                        {
                            "tipo": "arquivo",
                            "nome": "main",
                            "ext": ".py",
                            "conteudo": "print('oi')",
                        },
                        {
                            "tipo": "pasta",
                            "nome": "dados",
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
                },
            ]

            primeiro_python = criar_arquivos_projeto(str(projeto), templates)

            self.assertEqual(Path(primeiro_python), projeto / "src" / "main.py")
            self.assertEqual(
                (projeto / ".gitignore").read_text(encoding="utf-8"),
                "minhas-regras/\n",
            )
            self.assertEqual(
                (projeto / "INSTALL.txt").read_text(encoding="utf-8"),
                "instalação\n",
            )
            self.assertEqual(
                (projeto / "src" / "dados" / "config.json").read_text(
                    encoding="utf-8"
                ),
                "{}\n",
            )
            self.assertFalse((projeto / ".gitignore.py").exists())
            self.assertFalse((projeto / "README.txt").exists())

    def test_creates_default_gitignore_only_when_missing(self):
        with tempfile.TemporaryDirectory() as temporario:
            projeto = Path(temporario) / "novo"
            criar_arquivos_projeto(str(projeto), [])
            gitignore = projeto / ".gitignore"
            padrao = gitignore.read_text(encoding="utf-8")
            self.assertIn(".venv/", padrao)
            self.assertIn(".hen/", padrao)

            gitignore.write_text("regras próprias\n", encoding="utf-8")
            criar_arquivos_projeto(str(projeto), [])

            self.assertEqual(
                gitignore.read_text(encoding="utf-8"),
                "regras próprias\n",
            )

    def test_finds_existing_readme_without_requiring_md_extension(self):
        with tempfile.TemporaryDirectory() as temporario:
            projeto = Path(temporario) / "novo"
            projeto.mkdir()
            readme = projeto / "README.txt"
            readme.write_text("conteúdo existente\n", encoding="utf-8")

            self.assertEqual(localizar_readme(str(projeto)), readme)
            self.assertEqual(
                readme.read_text(encoding="utf-8"),
                "conteúdo existente\n",
            )

    def test_template_gitignore_does_not_overwrite_existing_project_file(self):
        with tempfile.TemporaryDirectory() as temporario:
            projeto = Path(temporario) / "existente"
            projeto.mkdir()
            gitignore = projeto / ".gitignore"
            gitignore.write_text("arquivo do usuário\n", encoding="utf-8")

            criar_arquivos_projeto(
                str(projeto),
                [{
                    "tipo": "arquivo",
                    "nome": ".gitignore",
                    "ext": "",
                    "conteudo": "template diferente\n",
                }],
            )

            self.assertEqual(
                gitignore.read_text(encoding="utf-8"),
                "arquivo do usuário\n",
            )

    def test_replaces_project_metadata_markers_in_nested_template_content(self):
        with tempfile.TemporaryDirectory() as temporario:
            projeto = Path(temporario) / "novo"
            conteudo_template = (
                "# {{nome}}\n{{descricao}}\n"
                "A palavra nome sem marcador deve permanecer.\n"
                "{{nao_conhecido}}\n"
            )
            templates = [{
                "tipo": "pasta",
                "nome": "docs",
                "filhos": [{
                    "tipo": "arquivo",
                    "nome": "README",
                    "ext": ".txt",
                    "conteudo": conteudo_template,
                }],
            }]

            criar_arquivos_projeto(
                str(projeto),
                templates,
                {
                    "nome": "Meu projeto",
                    "descricao": "Descrição de teste",
                },
            )

            self.assertEqual(
                (projeto / "docs" / "README.txt").read_text(encoding="utf-8"),
                "# Meu projeto\n"
                "Descrição de teste\n"
                "A palavra nome sem marcador deve permanecer.\n"
                "{{nao_conhecido}}\n",
            )
            self.assertEqual(templates[0]["filhos"][0]["conteudo"], conteudo_template)

    def test_template_markers_remain_when_no_values_are_passed(self):
        with tempfile.TemporaryDirectory() as temporario:
            projeto = Path(temporario) / "novo"

            criar_arquivos_projeto(
                str(projeto),
                [{
                    "tipo": "arquivo",
                    "nome": "README",
                    "ext": ".txt",
                    "conteudo": "{{nome}} — {{descricao}}",
                }],
            )

            self.assertEqual(
                (projeto / "README.txt").read_text(encoding="utf-8"),
                "{{nome}} — {{descricao}}\n",
            )

    def test_directory_name_is_suggested_safely_from_project_name(self):
        self.assertEqual(
            sugerir_nome_diretorio("Minha aplicação / V2."),
            "Minha_aplicação_V2",
        )
        self.assertEqual(sugerir_nome_diretorio("CON"), "_CON")
        self.assertTrue(nome_diretorio_valido("Minha_aplicação_V2"))
        self.assertFalse(nome_diretorio_valido("../fora"))
        self.assertFalse(nome_diretorio_valido("nome."))

    def test_project_metadata_is_saved_locally_and_read_back(self):
        with tempfile.TemporaryDirectory() as temporario:
            projeto = Path(temporario) / "novo"
            caminho = salvar_metadados_projeto(
                str(projeto),
                "Minha aplicação",
                "Descrição de teste",
            )

            self.assertEqual(caminho, projeto / ".hen" / "projeto.json")
            self.assertEqual(
                ler_metadados_projeto(str(projeto)),
                {
                    "nome": "Minha aplicação",
                    "descricao": "Descrição de teste",
                },
            )

    def test_repository_description_prefers_saved_project_metadata(self):
        with tempfile.TemporaryDirectory() as temporario:
            projeto = Path(temporario)
            (projeto / "README.md").write_text(
                "# Título\n\nTexto diferente do README.\n",
                encoding="utf-8",
            )
            salvar_metadados_projeto(
                str(projeto),
                "Minha aplicação",
                "Descrição original do projeto",
            )

            self.assertEqual(
                sugerir_descricao_repositorio(str(projeto)),
                "Descrição original do projeto",
            )

    def test_repository_description_falls_back_to_readme_prose(self):
        with tempfile.TemporaryDirectory() as temporario:
            projeto = Path(temporario)
            (projeto / "README.md").write_text(
                "# Minha aplicação\n\n"
                "Uma **descrição** com [Python](https://python.org).\n\n"
                "## Instalação\n\npip install exemplo\n",
                encoding="utf-8",
            )

            self.assertEqual(
                sugerir_descricao_repositorio(str(projeto)),
                "Uma descrição com Python.",
            )

    def test_repository_description_is_limited_to_github_length(self):
        with tempfile.TemporaryDirectory() as temporario:
            projeto = Path(temporario)
            salvar_metadados_projeto(str(projeto), "Longo", "palavra " * 100)

            descricao = sugerir_descricao_repositorio(str(projeto))
            self.assertLessEqual(len(descricao), 350)
            self.assertTrue(descricao.endswith("…"))

    def test_rejects_paths_that_escape_the_project(self):
        with tempfile.TemporaryDirectory() as temporario:
            projeto = Path(temporario) / "novo"
            with self.assertRaises(ValueError):
                criar_arquivos_projeto(
                    str(projeto),
                    [{
                        "tipo": "arquivo",
                        "nome": "../fora",
                        "ext": ".txt",
                        "conteudo": "não deve gravar",
                    }],
                )
            self.assertFalse(projeto.exists())


if __name__ == "__main__":
    unittest.main()
