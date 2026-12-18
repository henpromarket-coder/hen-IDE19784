#ao; test_lifecycle_theme_regressions.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import ast
import copy
import os
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock


ROOT = Path(__file__).parents[1]


def _metodo(relative_path: str, class_name: str, method_name: str, globais=None):
    arvore = ast.parse(
        (ROOT / relative_path).read_text(encoding="utf-8"),
        filename=relative_path,
    )
    classe = next(
        node
        for node in arvore.body
        if isinstance(node, ast.ClassDef) and node.name == class_name
    )
    metodo = next(
        node
        for node in classe.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == method_name
    )
    modulo = ast.Module(body=[metodo], type_ignores=[])
    namespace = dict(globais or {})
    exec(compile(ast.fix_missing_locations(modulo), relative_path, "exec"), namespace)
    return namespace[method_name]


def _qobject_valido(objeto) -> bool:
    return objeto is not None and getattr(objeto, "qt_valido", True)


class GitPanelLifecycleTests(unittest.TestCase):
    def test_invalid_cached_panel_recreates_screen_and_reopens_git(self):
        abrir_painel_novo = Mock()
        tela_nova = SimpleNamespace(_abrir_painel_git=abrir_painel_novo)
        recriar = Mock(return_value=tela_nova)
        tela_antiga = SimpleNamespace(
            _host=object(),
            _painel_terminal=SimpleNamespace(qt_valido=False),
            _painel_terminal_destruido=False,
            _cb_recriar_tela=recriar,
            _terminal=SimpleNamespace(erro=Mock()),
        )
        abrir_painel = _metodo(
            "_MOTORES_/GITS/c__git_ui_projeto/_projeto.py",
            "GitUIProjeto",
            "_abrir_painel_git",
            {"_qobject_valido": _qobject_valido},
        )

        abrir_painel(tela_antiga)

        self.assertIsNone(tela_antiga._painel_terminal)
        self.assertTrue(tela_antiga._painel_terminal_destruido)
        recriar.assert_called_once_with()
        abrir_painel_novo.assert_called_once_with()

    def test_parent_replaces_stale_screen_and_restores_active_project(self):
        class Stack:
            def __init__(self, widgets, atual):
                self.widgets = list(widgets)
                self.atual = atual

            def indexOf(self, widget):
                try:
                    return self.widgets.index(widget)
                except ValueError:
                    return -1

            def count(self):
                return len(self.widgets)

            def currentWidget(self):
                return self.atual

            def insertWidget(self, indice, widget):
                self.widgets.insert(indice, widget)

            def removeWidget(self, widget):
                self.widgets.remove(widget)

            def setCurrentWidget(self, widget):
                self.atual = widget

        entrada = object()
        conta = object()
        tela_antiga = SimpleNamespace(
            qt_valido=True,
            _caminho="/projeto",
            deleteLater=Mock(),
        )
        tela_nova = SimpleNamespace(abrir_projeto=Mock())
        pilha = Stack([entrada, conta, tela_antiga], tela_antiga)
        state = SimpleNamespace(
            _tela_projeto=tela_antiga,
            _pilha=pilha,
            _projeto_valido=Mock(return_value="/projeto"),
            _criar_tela_projeto=Mock(return_value=tela_nova),
        )
        recriar = _metodo(
            "_MOTORES_/GITS/git_ui.py",
            "PainelGitHub",
            "_recriar_tela_projeto",
            {"_qobject_valido": _qobject_valido, "_TELA_PROJETO": 2},
        )

        resultado = recriar(state)

        self.assertIs(resultado, tela_nova)
        self.assertEqual(pilha.widgets, [entrada, conta, tela_nova])
        self.assertIs(pilha.currentWidget(), tela_nova)
        tela_antiga.deleteLater.assert_called_once_with()
        tela_nova.abrir_projeto.assert_called_once_with("/projeto")

    def test_destroyed_signal_clears_cached_panel(self):
        arvore = ast.parse(
            (ROOT / "_MOTORES_/GITS/c__git_ui_projeto/_projeto.py").read_text(
                encoding="utf-8"
            )
        )
        classe = next(
            node for node in arvore.body
            if isinstance(node, ast.ClassDef) and node.name == "GitUIProjeto"
        )
        metodo = next(
            node for node in classe.body
            if isinstance(node, ast.FunctionDef)
            and node.name == "_ao_painel_terminal_destruido"
        )
        namespace = {}
        exec(
            compile(
                ast.fix_missing_locations(ast.Module(body=[metodo], type_ignores=[])),
                "git_ui_project_lifecycle",
                "exec",
            ),
            namespace,
        )
        state = SimpleNamespace(_painel_terminal=object(), _painel_terminal_destruido=False)

        namespace["_ao_painel_terminal_destruido"](state)

        self.assertIsNone(state._painel_terminal)
        self.assertTrue(state._painel_terminal_destruido)


class TerminalLifecycleTests(unittest.TestCase):
    def test_shutdown_stops_and_deletes_timer_once(self):
        timer = SimpleNamespace(
            qt_valido=True,
            stop=Mock(),
            deleteLater=Mock(),
        )
        backend = SimpleNamespace(encerrar_arvore=Mock())
        terminal = SimpleNamespace(_pty_timer=timer, _pty_backend=backend)
        encerrar = _metodo(
            "_MOTORES_/TERMINAIS/terminal_powershell.py",
            "PowerShellTerminalWidget",
            "encerrar_sessao",
            {"_qobject_valido": _qobject_valido},
        )

        encerrar(terminal)
        encerrar(terminal)

        self.assertIsNone(terminal._pty_timer)
        self.assertIsNone(terminal._pty_backend)
        timer.stop.assert_called_once_with()
        timer.deleteLater.assert_called_once_with()
        backend.encerrar_arvore.assert_called_once_with()

    def test_shutdown_skips_invalid_timer_wrapper(self):
        timer = SimpleNamespace(
            qt_valido=False,
            stop=Mock(),
            deleteLater=Mock(),
        )
        terminal = SimpleNamespace(
            _pty_timer=timer,
            _pty_backend=SimpleNamespace(encerrar_arvore=Mock()),
        )
        encerrar = _metodo(
            "_MOTORES_/TERMINAIS/terminal_powershell.py",
            "PowerShellTerminalWidget",
            "encerrar_sessao",
            {"_qobject_valido": _qobject_valido},
        )

        encerrar(terminal)

        timer.stop.assert_not_called()
        timer.deleteLater.assert_not_called()

    def test_tab_closer_checks_child_widget_and_process_validity(self):
        arvore = ast.parse(
            (ROOT / "_NUCLEO_/APP/terminal_tab_widget.py").read_text(
                encoding="utf-8"
            )
        )
        classe = next(
            node for node in arvore.body
            if isinstance(node, ast.ClassDef) and node.name == "TerminalTabWidget"
        )
        metodo = next(
            node for node in classe.body
            if isinstance(node, ast.FunctionDef) and node.name == "fechar_aba"
        )
        chamadas_validacao = {
            node.args[0].id
            for node in ast.walk(metodo)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "_qobject_valido"
            and node.args
            and isinstance(node.args[0], ast.Name)
        }

        self.assertIn("widget", chamadas_validacao)
        self.assertIn("terminal", chamadas_validacao)
        self.assertIn("proc", chamadas_validacao)


class ThemeAndPopupRegressionTests(unittest.TestCase):
    def test_git_branch_button_uses_current_palette(self):
        paleta = {
            "selecionado": "#f1f2f3",
            "texto": "#202124",
            "borda": "#a0a1a2",
            "hover": "#e2e3e4",
            "texto_fraco": "#626364",
            "painel": "#ffffff",
        }
        botao = SimpleNamespace(qt_valido=True, setStyleSheet=Mock())
        info = SimpleNamespace(qt_valido=True, setStyleSheet=Mock())
        state = SimpleNamespace(
            qt_valido=True,
            _btn_ver_alteracoes=botao,
            _lbl_info=info,
            _lbl_conta_lateral=None,
            _painel_terminal=None,
        )
        atualizar = _metodo(
            "_MOTORES_/GITS/c__git_ui_projeto/_projeto.py",
            "GitUIProjeto",
            "atualizar_tema",
            {
                "_qobject_valido": _qobject_valido,
                "aplicar_tema_widget_tree": Mock(),
                "paleta_widgets": lambda _tema: paleta,
                "tema_global": lambda: {},
            },
        )

        atualizar(state, {"theme": "light"})

        self.assertIn("#f1f2f3", botao.setStyleSheet.call_args.args[0])
        self.assertIn("#e2e3e4", botao.setStyleSheet.call_args.args[0])
        self.assertIn("#ffffff", info.setStyleSheet.call_args.args[0])

    def test_git_log_falls_back_to_interface_palette(self):
        class Tema:
            @staticmethod
            def cor(caminho, fallback):
                return {
                    "interface.fundo_painel": "#ffffff",
                    "interface.texto": "#101010",
                    "interface.borda": "#d0d0d0",
                    "interface.texto_fraco": "#606060",
                }.get(caminho, fallback)

        obter_cor = _metodo(
            "_MOTORES_/GITS/git_terminal.py",
            "GitTerminal",
            "_c",
            {"tema_global": Tema},
        )

        self.assertEqual(
            obter_cor(SimpleNamespace(), "terminal_fundo", "#0b0f14"),
            "#ffffff",
        )
        self.assertEqual(
            obter_cor(SimpleNamespace(), "terminal_texto", "#8fb3d9"),
            "#101010",
        )

    def test_executable_toolbar_styles_follow_active_palette(self):
        class Botao:
            def __init__(self):
                self.style = ""

            def setStyleSheet(self, style):
                self.style = style

        state = SimpleNamespace(
            _btn_auto=Botao(),
            _btn_salvar=Botao(),
            _btn_copiar_local=Botao(),
            _btn_limpar_release=Botao(),
            _btn_build=Botao(),
            _btn_stop=Botao(),
        )
        aplicar = _metodo(
            "_MOTORES_/EXECUTAVEL/executavel_explorer.py",
            "ExecutavelExplorer",
            "_aplicar_tema_botoes",
        )
        tema = {
            "interface.texto": "#202124",
            "interface.texto_desativado": "#707174",
            "interface.borda": "#c0c1c2",
            "interface.botao_padrao_fundo": "#fafafa",
            "interface.botao_padrao_texto": "#232425",
            "interface.fundo_item_hover": "#e8e9ea",
            "interface.botao_run_fundo": "#263b52",
            "interface.botao_run_texto": "#ffffff",
            "interface.botao_run_hover": "#34536f",
            "interface.fundo_painel": "#ffffff",
            "editor.erro": "#b42318",
        }

        aplicar(state, tema)

        self.assertIn("#fafafa", state._btn_auto.style)
        self.assertIn("#263b52", state._btn_build.style)
        self.assertIn("#b42318", state._btn_stop.style)

    def test_executable_sidebar_buttons_refresh_when_palette_changes(self):
        class Host:
            def __init__(self, tema):
                self.tema = tema

            def get_theme(self):
                return self.tema

        class Botao:
            def __init__(self):
                self.style = ""

            def setStyleSheet(self, style):
                self.style = style

        tema_claro = {
            "interface.fundo_painel": "#ffffff",
            "interface.texto": "#171717",
            "interface.texto_fraco": "#666666",
            "interface.borda": "#cccccc",
            "interface.inputs": "#ffffff",
            "interface.fundo_item_hover": "#eeeeee",
            "interface.botao_run_fundo": "#315f48",
            "interface.botao_run_hover": "#3f765a",
            "interface.botao_padrao_fundo": "#f5f5f5",
            "interface.botao_padrao_texto": "#202020",
            "interface.fundo_item_selecionado": "#dce8f2",
        }
        tema_alternativo = {
            **tema_claro,
            "interface.botao_padrao_fundo": "#f0e8ff",
            "interface.fundo_item_selecionado": "#ded0fa",
        }
        host = Host(tema_claro)
        state = SimpleNamespace(
            _host=host,
            _modo="executavel",
            _btn_local=Botao(),
            _btn_release=Botao(),
            _btn_atualizar=Botao(),
            setStyleSheet=Mock(),
        )
        atualizar = _metodo(
            "_MOTORES_/EXECUTAVEL/painel_executavel.py",
            "PainelExecutavel",
            "atualizar_tema",
            {"CapabilityUnavailable": type("CapabilityUnavailable", (), {})},
        )

        atualizar(state)
        self.assertIn("#dce8f2", state._btn_local.style)
        self.assertIn("#f5f5f5", state._btn_release.style)
        host.tema = tema_alternativo
        atualizar(state)
        self.assertIn("#ded0fa", state._btn_local.style)
        self.assertIn("#f0e8ff", state._btn_release.style)

    def test_git_log_styles_apply_light_palette_tokens(self):
        class Tema:
            @staticmethod
            def cor(caminho, fallback):
                return {
                    "interface.fundo_painel": "#ffffff",
                    "interface.texto": "#202124",
                    "interface.texto_fraco": "#62666a",
                    "interface.borda": "#c5c7c9",
                    "interface.botao_padrao_fundo": "#f3f4f5",
                    "interface.botao_padrao_texto": "#232425",
                    "interface.fundo_item_selecionado": "#e3edf7",
                    "interface.fundo_item_hover": "#edf2f6",
                    "editor.erro": "#b42318",
                }.get(caminho, fallback)

        class Widget:
            def __init__(self):
                self.style = ""

            def setStyleSheet(self, style):
                self.style = style

        state = SimpleNamespace(
            _c=lambda chave, fallback: {
                "terminal_fundo": "#ffffff",
                "terminal_texto": "#202124",
                "terminal_borda": "#c5c7c9",
            }.get(chave, fallback),
            _acao_recuperacao=Widget(),
            _btn_cancelar=Widget(),
            setStyleSheet=Mock(),
        )
        aplicar = _metodo(
            "_MOTORES_/GITS/git_terminal.py",
            "GitTerminal",
            "_aplicar_estilo",
            {"tema_global": Tema},
        )

        aplicar(state)

        self.assertIn("#ffffff", state.setStyleSheet.call_args.args[0])
        self.assertIn("#c5c7c9", state.setStyleSheet.call_args.args[0])
        self.assertIn("#b42318", state._btn_cancelar.style)

    def test_blocked_extension_popup_import_matches_name_used(self):
        relative_path = "_NUCLEO_/APP/Main_window/mixin_projeto.py"
        arvore = ast.parse((ROOT / relative_path).read_text(encoding="utf-8"))
        metodo = next(
            node
            for node in ast.walk(arvore)
            if isinstance(node, ast.FunctionDef)
            and node.name == "_avisar_extensao_bloqueada"
        )
        importou_alias = any(
            isinstance(node, ast.ImportFrom)
            and node.module == "COMPARTILHADO_.UTILITARIOS.hen_pou_pap"
            and any(
                alias.name == "henPopup" and alias.asname == "HenPopup"
                for alias in node.names
            )
            for node in metodo.body
        )
        chamou_alias = any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "HenPopup"
            for node in ast.walk(metodo)
        )

        self.assertTrue(importou_alias)
        self.assertTrue(chamou_alias)

    def test_blocked_extension_popup_runs_without_name_error(self):
        arvore = ast.parse(
            (ROOT / "_NUCLEO_/APP/Main_window/mixin_projeto.py").read_text(
                encoding="utf-8"
            )
        )
        metodo = copy.deepcopy(next(
            node
            for node in ast.walk(arvore)
            if isinstance(node, ast.FunctionDef)
            and node.name == "_avisar_extensao_bloqueada"
        ))
        metodo.body = [
            node for node in metodo.body if not isinstance(node, ast.ImportFrom)
        ]
        dialogo = SimpleNamespace(exec=Mock(), resultado=False)
        criar_popup = Mock(return_value=dialogo)
        namespace = {
            "os": os,
            "HenPopup": criar_popup,
            "QUrl": SimpleNamespace(fromLocalFile=lambda caminho: caminho),
            "QDesktopServices": SimpleNamespace(openUrl=Mock()),
        }
        exec(
            compile(
                ast.fix_missing_locations(
                    ast.Module(body=[metodo], type_ignores=[])
                ),
                "mixin_projeto_popup",
                "exec",
            ),
            namespace,
        )

        namespace["_avisar_extensao_bloqueada"](object(), "/tmp/app.exe")

        criar_popup.assert_called_once()
        dialogo.exec.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
