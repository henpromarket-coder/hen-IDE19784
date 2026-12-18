#ao; test_executable_actions.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import ast
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EXPLORER_PATH = ROOT / "_MOTORES_" / "EXECUTAVEL" / "executavel_explorer.py"
PANEL_PATH = ROOT / "_MOTORES_" / "EXECUTAVEL" / "painel_executavel.py"


def _class_method(path: Path, class_name: str, method_name: str) -> ast.FunctionDef:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    cls = next(
        node
        for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == class_name
    )
    return next(
        node
        for node in cls.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == method_name
    )


def _button_labels(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    labels = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        if not isinstance(node.func, ast.Name) or node.func.id != "QPushButton":
            continue
        if node.args and isinstance(node.args[0], ast.Constant):
            if isinstance(node.args[0].value, str):
                labels.append(node.args[0].value)
    return labels


class ExecutableActionsTests(unittest.TestCase):
    def test_update_button_exists_only_in_the_left_panel(self):
        panel_updates = [
            label for label in _button_labels(PANEL_PATH)
            if "Atualizar" in label
        ]
        explorer_updates = [
            label for label in _button_labels(EXPLORER_PATH)
            if "Atualizar" in label
        ]

        self.assertEqual(len(panel_updates), 1)
        self.assertEqual(explorer_updates, [])

    def test_auto_detection_is_visible_and_connected_for_both_modes(self):
        atualizar = ast.unparse(
            _class_method(
                EXPLORER_PATH,
                "ExecutavelExplorer",
                "_atualizar_botao_principal",
            )
        )
        construir = ast.unparse(
            _class_method(
                EXPLORER_PATH,
                "ExecutavelExplorer",
                "_construir_ui",
            )
        )
        detectar = ast.unparse(
            _class_method(
                EXPLORER_PATH,
                "ExecutavelExplorer",
                "_auto_detectar",
            )
        )

        self.assertIn("self._btn_auto.setVisible(True)", atualizar)
        self.assertIn(
            "self._btn_auto.clicked.connect(self._auto_detectar)",
            construir,
        )
        self.assertIn("modo=self._modo", detectar)


if __name__ == "__main__":
    unittest.main()
