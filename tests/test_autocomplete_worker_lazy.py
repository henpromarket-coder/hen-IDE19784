#ao; test_autocomplete_worker_lazy.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

"""Regressions for avoiding one eager Jedi process per restored editor tab."""

import ast
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def _method(path: Path, class_name: str, method_name: str) -> ast.FunctionDef:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            for member in node.body:
                if isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if member.name == method_name:
                        return member
    raise AssertionError(f"{class_name}.{method_name} was not found")


def _called_methods(node: ast.AST) -> set[str]:
    result = set()
    for child in ast.walk(node):
        if isinstance(child, ast.Call):
            function = child.func
            if isinstance(function, ast.Attribute):
                result.add(function.attr)
            elif isinstance(function, ast.Name):
                result.add(function.id)
    return result


class AutocompleteWorkerLazyTests(unittest.TestCase):
    def test_setting_project_path_does_not_start_a_worker(self):
        path = ROOT / "_MOTORES_" / "EDITORES" / "Autocomplete" / "autocomplete.py"
        method = _method(path, "GerenciadorAutocomplete", "set_project_path")
        calls = _called_methods(method)

        self.assertNotIn("WorkerSubprocess", calls)
        self.assertNotIn("Thread", calls)

    def test_jedi_worker_starts_asynchronously_only_from_a_query(self):
        path = ROOT / "_MOTORES_" / "EDITORES" / "Autocomplete" / "autocomplete.py"
        calculate = _method(path, "GerenciadorAutocomplete", "_calcular_complete")
        verify = _method(path, "GerenciadorAutocomplete", "_verificar_worker")
        restart = _method(
            path, "GerenciadorAutocomplete", "_tentar_reiniciar_worker"
        )

        self.assertIn("_tentar_reiniciar_worker", _called_methods(calculate))
        self.assertIn("_tentar_reiniciar_worker", _called_methods(verify))
        self.assertNotIn("WorkerSubprocess", _called_methods(verify))
        self.assertIn("WorkerSubprocess", _called_methods(restart))
        self.assertIn("Thread", _called_methods(restart))

    def test_session_tabs_remain_scheduled_through_the_qt_event_loop(self):
        path = ROOT / "_NUCLEO_" / "APP" / "GerenciadorAbas_AutoSalve.py"
        method = _method(path, "GerenciadorAbas_AutoSalve", "restaurar_sessao")

        self.assertIn("singleShot", _called_methods(method))
        self.assertIn("_abrir_sessao_item", _called_methods(method))


if __name__ == "__main__":
    unittest.main()
