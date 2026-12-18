#ao; test_template_tree_model.py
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
from _NUCLEO_.APP.Boas_Vindas.modelo_templates import (
    ArvoreTemplates,
    aplicar_edicao_modal,
)


class TemplateTreeModelTests(unittest.TestCase):
    def test_adds_nested_files_and_folders(self):
        tree = ArvoreTemplates()
        folder = tree.adicionar_pasta(nome="src")
        nested = tree.adicionar_pasta(folder, nome="utils")
        file_path = tree.adicionar_arquivo(
            nested, nome="config", ext=".json", conteudo="{}"
        )

        self.assertEqual(
            tree.dados(),
            [{
                "tipo": "pasta",
                "nome": "src",
                "filhos": [{
                    "tipo": "pasta",
                    "nome": "utils",
                    "filhos": [{
                        "tipo": "arquivo",
                        "nome": "config",
                        "ext": ".json",
                        "conteudo": "{}",
                    }],
                }],
            }],
        )
        self.assertEqual(tree.obter(file_path)["nome"], "config")

    def test_modal_edit_updates_name_extension_and_content(self):
        tree = ArvoreTemplates([{
            "tipo": "arquivo",
            "nome": "main",
            "ext": ".py",
            "conteudo": "",
        }])

        aplicar_edicao_modal(
            tree,
            (0,),
            nome="app",
            ext=".py",
            conteudo='print("{{nome}}: {{descricao}}")',
        )

        self.assertEqual(
            tree.obter((0,)),
            {
                "tipo": "arquivo",
                "nome": "app",
                "ext": ".py",
                "conteudo": 'print("{{nome}}: {{descricao}}")',
            },
        )

    def test_removes_a_folder_with_its_nested_items(self):
        tree = ArvoreTemplates([{
            "tipo": "pasta",
            "nome": "src",
            "filhos": [{
                "tipo": "arquivo",
                "nome": "main",
                "ext": ".py",
                "conteudo": "",
            }],
        }])

        removed = tree.remover((0,))

        self.assertEqual(removed["nome"], "src")
        self.assertEqual(tree.dados(), [])

    def test_saves_edited_tree_through_versioned_template_store(self):
        tree = ArvoreTemplates()
        tree.adicionar_pasta(nome="src")
        tree.adicionar_arquivo((0,), nome="main", ext=".py", conteudo="pass")

        with tempfile.TemporaryDirectory() as temporary:
            template_file = Path(temporary) / "templates_projeto.json"
            with (
                patch.object(
                    gerenciador_templates, "_ARQUIVO", str(template_file)
                ),
                patch.object(gerenciador_templates, "PASTA_APPDATA", temporary),
            ):
                tree.salvar(gerenciador_templates.salvar)
                saved = json.loads(template_file.read_text(encoding="utf-8"))

        self.assertEqual(saved["versao"], 2)
        self.assertEqual(saved["templates"], tree.dados())

    def test_rejects_adding_children_to_a_file(self):
        tree = ArvoreTemplates([{
            "tipo": "arquivo",
            "nome": "main",
            "ext": ".py",
            "conteudo": "",
        }])

        with self.assertRaises(ValueError):
            tree.adicionar_arquivo((0,), nome="nested")


if __name__ == "__main__":
    unittest.main()
