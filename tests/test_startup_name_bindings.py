#ao; test_startup_name_bindings.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import ast
import unittest
from pathlib import Path


ROOT = Path(__file__).parents[1]


def _imports_as(source: str, module: str) -> set[str]:
    tree = ast.parse(source)
    return {
        alias.asname or alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module == module
        for alias in node.names
    }


class StartupNameBindingTests(unittest.TestCase):
    def test_main_window_imports_the_shortcut_constant_it_uses(self):
        base = (ROOT / "_NUCLEO_" / "APP" / "Main_window" / "base.py").read_text(
            encoding="utf-8"
        )
        self.assertIn(
            "ATALHO_NOVO_PROJETO",
            _imports_as(base, "CONFIGURA_"),
        )

    def test_git_dialog_modules_bind_the_popup_name_they_use(self):
        files = (
            "_MOTORES_/GITS/b__git_ui_conta.py",
            "_MOTORES_/GITS/c__git_ui_projeto/_paineis_status_diff.py",
            "_MOTORES_/GITS/c__git_ui_projeto/_paineis_branches_guardados.py",
            "_MOTORES_/GITS/c__git_ui_projeto/_projeto.py",
        )
        for relative_path in files:
            with self.subTest(path=relative_path):
                source = (ROOT / relative_path).read_text(encoding="utf-8")
                self.assertIn(
                    "HenPopup",
                    _imports_as(source, "COMPARTILHADO_.UTILITARIOS.hen_pou_pap"),
                )

    def test_local_popup_imports_do_not_use_a_different_capitalization(self):
        files = (
            "_NUCLEO_/APP/Boas_Vindas/janela_picker.py",
            "_MOTORES_/EDITORES/Autocomplete/quick_fix.py",
        )
        for relative_path in files:
            with self.subTest(path=relative_path):
                tree = ast.parse(
                    (ROOT / relative_path).read_text(encoding="utf-8")
                )
                referencias = [
                    node
                    for node in ast.walk(tree)
                    if isinstance(node, ast.Name)
                    and node.id == "HenPopup"
                    and isinstance(node.ctx, ast.Load)
                ]
                self.assertFalse(referencias)


if __name__ == "__main__":
    unittest.main()
