#ao; test_git_sidebar_account.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import ast
import importlib.util
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
GITS = ROOT / "_MOTORES_" / "GITS"
PROJECT_UI = GITS / "c__git_ui_projeto" / "_projeto.py"
ORCHESTRATOR = GITS / "git_ui.py"
ACCOUNT_FORMATTER_PATH = GITS / "conta_exibicao.py"


def _load_account_formatter():
    spec = importlib.util.spec_from_file_location(
        "git_account_display_test_module",
        ACCOUNT_FORMATTER_PATH,
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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


def _method_text(path: Path, class_name: str, method_name: str) -> str:
    return ast.unparse(_class_method(path, class_name, method_name))


class GitSidebarAccountTests(unittest.TestCase):
    def test_login_and_disconnected_labels_are_formatted(self):
        formatter = _load_account_formatter()

        self.assertEqual(formatter.formatar_rotulo_conta(True, "hen-riqls"), "@hen-riqls")
        self.assertEqual(formatter.formatar_rotulo_conta(False, "hen-riqls"), "Desconectado")
        tooltip = formatter.formatar_tooltip_conta(
            True,
            "hen-riqls",
            ["repo", "workflow"],
            "hen-riqls/hen-IDE",
        )
        self.assertIn("Conta conectada: @hen-riqls", tooltip)
        self.assertIn("Escopos ativos: repo, workflow", tooltip)
        self.assertIn("Repositório: hen-riqls/hen-IDE", tooltip)

    def test_sidebar_label_is_visible_and_uses_theme_account_color(self):
        construir = _method_text(
            PROJECT_UI,
            "GitUIProjeto",
            "_construir_ui",
        )
        atualizar = _method_text(
            PROJECT_UI,
            "GitUIProjeto",
            "_atualizar_rotulo_conta_lateral",
        )

        self.assertIn(
            "QLabel('Desconectado')",
            construir,
        )
        self.assertIn("raiz.addWidget(self._lbl_conta_lateral)", construir)
        self.assertIn(
            "interface.botao_padrao_texto",
            atualizar,
        )
        self.assertIn(
            "self._lbl_conta_lateral.setText(formatar_rotulo_conta(logado, login))",
            atualizar,
        )

    def test_open_account_switch_and_disconnect_refresh_sidebar_label(self):
        abrir_projeto = _method_text(
            PROJECT_UI,
            "GitUIProjeto",
            "abrir_projeto",
        )
        atualizar_conta = _method_text(
            PROJECT_UI,
            "GitUIProjeto",
            "atualizar_conta",
        )
        sair_conta = _method_text(
            PROJECT_UI,
            "GitUIProjeto",
            "_acao_sair_conta",
        )
        trocar_conta = _method_text(
            ORCHESTRATOR,
            "PainelGitHub",
            "_ao_conta_trocada",
        )

        self.assertIn("self._atualizar_estado_remoto()", abrir_projeto)
        self.assertIn("self._atualizar_estado_remoto()", atualizar_conta)
        self.assertIn("self._atualizar_estado_remoto()", sair_conta)
        self.assertIn("self._tela_projeto.atualizar_conta()", trocar_conta)


if __name__ == "__main__":
    unittest.main()
