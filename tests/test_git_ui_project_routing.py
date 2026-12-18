#ao; test_git_ui_project_routing.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import tempfile
import unittest
from pathlib import Path
from types import MethodType, SimpleNamespace
from unittest.mock import Mock, patch

try:
    from _MOTORES_.GITS import git_ui
    from _MOTORES_.GITS.b__git_ui_conta import GitUIConta
except ImportError:
    git_ui = None
    GitUIConta = None


class GitUIProjectRoutingTests(unittest.TestCase):
    def setUp(self):
        if git_ui is None:
            self.skipTest("PySide6 indisponível")
        self.pilha = SimpleNamespace(setCurrentIndex=Mock(), currentIndex=Mock())
        self.tela_conta = SimpleNamespace(
            atualizar_usuario=Mock(),
            set_projeto=Mock(),
        )
        self.tela_projeto = SimpleNamespace(
            _caminho="",
            abrir_projeto=Mock(),
            atualizar_conta=Mock(),
        )
        self.widget = SimpleNamespace(
            _projeto_atual=None,
            _pilha=self.pilha,
            _tela_conta=self.tela_conta,
            _tela_projeto=self.tela_projeto,
            push_realizado=SimpleNamespace(emit=Mock()),
        )
        self.widget._projeto_valido = MethodType(
            git_ui.PainelGitHub._projeto_valido, self.widget
        )
        self.widget._mostrar_projeto = MethodType(
            git_ui.PainelGitHub._mostrar_projeto, self.widget
        )
        self.widget._ir_para_conta = MethodType(
            git_ui.PainelGitHub._ir_para_conta, self.widget
        )

    def test_active_session_routes_set_project_to_project_screen(self):
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary) / "Email_Replit"
            project.mkdir()
            session = SimpleNamespace(esta_logado=lambda: True)

            with patch.object(git_ui, "config_github", return_value=session):
                git_ui.PainelGitHub.set_projeto(self.widget, str(project))

            self.assertEqual(self.widget._projeto_atual, str(project.resolve()))
            self.tela_projeto.abrir_projeto.assert_called_once_with(
                str(project.resolve())
            )
            self.pilha.setCurrentIndex.assert_called_with(git_ui._TELA_PROJETO)
            self.tela_conta.set_projeto.assert_called_with(str(project.resolve()))

    def test_authentication_and_account_switch_restore_active_project(self):
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary) / "Email_Replit"
            project.mkdir()
            self.widget._projeto_atual = str(project)
            session = SimpleNamespace(esta_logado=lambda: True)

            with patch.object(git_ui, "config_github", return_value=session):
                git_ui.PainelGitHub._ao_autenticado(self.widget)
                git_ui.PainelGitHub._ao_conta_trocada(self.widget)

            self.assertEqual(
                self.pilha.setCurrentIndex.call_args_list[-1].args[0],
                git_ui._TELA_PROJETO,
            )
            self.tela_projeto.atualizar_conta.assert_called_once_with()

    def test_push_and_refresh_restore_project_screen_after_async_work(self):
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary) / "Email_Replit"
            project.mkdir()
            self.widget._projeto_atual = str(project)
            session = SimpleNamespace(esta_logado=lambda: True)

            with patch.object(git_ui, "config_github", return_value=session):
                git_ui.PainelGitHub._ao_push_realizado(self.widget)
                git_ui.PainelGitHub._ao_atualizacao_realizada(self.widget)

            self.assertEqual(
                self.pilha.setCurrentIndex.call_args_list[-1].args[0],
                git_ui._TELA_PROJETO,
            )
            self.widget.push_realizado.emit.assert_called_once_with()

    def test_account_screen_button_is_named_for_and_opens_active_project(self):
        opened = []
        button = SimpleNamespace(
            setVisible=Mock(),
            setText=Mock(),
        )
        state = SimpleNamespace(
            _caminho_local="",
            _btn_criar=SimpleNamespace(setVisible=Mock()),
            _btn_publicar=SimpleNamespace(setVisible=Mock()),
            _btn_abrir_projeto_atual=button,
            _terminal=SimpleNamespace(projeto_reconhecido=Mock()),
            _cb_abrir_projeto_atual=opened.append,
        )
        state._ao_abrir_projeto_atual = MethodType(
            GitUIConta._ao_abrir_projeto_atual, state
        )

        GitUIConta.set_projeto(state, "/projects/Email_Replit")
        GitUIConta._ao_abrir_projeto_atual(state)

        button.setText.assert_called_once_with(
            "Abrir projeto atual (Email_Replit)"
        )
        button.setVisible.assert_called_once_with(True)
        self.assertEqual(opened, ["/projects/Email_Replit"])


if __name__ == "__main__":
    unittest.main()
