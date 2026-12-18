#ao; test_executor_flow.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

"""Regressions for executores.json persistence and Explorer tab lifecycle."""

import ast
import importlib.util
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from CONFIGURA_ import ARQUIVO_EXECUTORES


ROOT = Path(__file__).resolve().parents[1]


class _Signal:
    def __init__(self):
        self._callbacks = []

    def connect(self, callback):
        self._callbacks.append(callback)

    def emit(self, *args):
        for callback in list(self._callbacks):
            callback(*args)


class _SignalDescriptor:
    def __set_name__(self, _owner, name):
        self._name = f"_signal_{name}"

    def __get__(self, instance, _owner):
        if instance is None:
            return self
        return instance.__dict__.setdefault(self._name, _Signal())


def _carregar_gerenciador():
    class QObject:
        def __init__(self, *_args, **_kwargs):
            pass

    class QFileSystemWatcher:
        def __init__(self, *_args, **_kwargs):
            self.fileChanged = _Signal()
            self._files = set()

        def files(self):
            return list(self._files)

        def addPath(self, caminho):
            self._files.add(caminho)
            return True

    class QTimer:
        def __init__(self, *_args, **_kwargs):
            self.timeout = _Signal()

        def setSingleShot(self, _value):
            pass

        def setInterval(self, _value):
            pass

        def start(self):
            pass

    qtcore = types.ModuleType("PySide6.QtCore")
    qtcore.QFileSystemWatcher = QFileSystemWatcher
    qtcore.QObject = QObject
    qtcore.QTimer = QTimer
    qtcore.Signal = _SignalDescriptor
    pyside = types.ModuleType("PySide6")
    pyside.__path__ = []
    pyside.QtCore = qtcore

    caminho = ROOT / "CONFIGURA_" / "gerenciador_executores.py"
    spec = importlib.util.spec_from_file_location("_hen_test_gerenciador_executores", caminho)
    modulo = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {"PySide6": pyside, "PySide6.QtCore": qtcore}):
        spec.loader.exec_module(modulo)
    return modulo


def _carregar_metodos_fluxo():
    from CONFIGURA_ import ARQUIVO_AUTOCOMPLETE, ARQUIVO_TEMA, PASTA_APPDATA

    fontes = {
        "mixin": ROOT / "_NUCLEO_" / "APP" / "Main_window" / "mixin_abas.py",
        "terminal": ROOT / "_NUCLEO_" / "APP" / "terminal_tab_widget.py",
    }
    metodos = []
    for caminho, nome_classe, nomes in (
        (fontes["mixin"], "MixinAbas", {"_ao_trocar_aba_editor_json", "_ao_fechar_aba_terminal"}),
        (fontes["terminal"], "TerminalTabWidget", {"fechar_aba"}),
    ):
        arvore = ast.parse(caminho.read_text(encoding="utf-8"))
        classe = next(
            no for no in arvore.body
            if isinstance(no, ast.ClassDef) and no.name == nome_classe
        )
        metodos.extend(
            no for no in classe.body
            if isinstance(no, ast.FunctionDef) and no.name in nomes
        )

    harness = ast.Module(
        body=[
            ast.ClassDef(
                name="FluxoHarness",
                bases=[],
                keywords=[],
                body=metodos,
                decorator_list=[],
            )
        ],
        type_ignores=[],
    )
    namespace = {
        "os": os,
        "ARQUIVO_AUTOCOMPLETE": ARQUIVO_AUTOCOMPLETE,
        "ARQUIVO_TEMA": ARQUIVO_TEMA,
        "PASTA_APPDATA": PASTA_APPDATA,
        "_qobject_valido": lambda widget: widget is not None,
        "PainelLogs": type("PainelLogs", (), {}),
        "QProcess": type("QProcess", (), {"NotRunning": 0}),
    }
    exec(compile(ast.fix_missing_locations(harness), "<executor-flow-test>", "exec"), namespace)
    return namespace["FluxoHarness"]


class ExecutorManagerTests(unittest.TestCase):
    def setUp(self):
        self.modulo = _carregar_gerenciador()
        self.temp = tempfile.TemporaryDirectory(prefix="hen-executores-")
        self.caminho = Path(self.temp.name) / "executores.json"
        self.caminho.write_text(
            json.dumps({
                "JavaScript": {
                    "comando": "node",
                    "instalacao_url": "https://nodejs.org",
                    "instalacao_dica": "Instale Node.js",
                },
                "Lua": {"comando": "lua"},
            }),
            encoding="utf-8",
        )
        self.gerenciador = self.modulo.GerenciadorExecutores(str(self.caminho))

    def tearDown(self):
        self.temp.cleanup()

    def test_carrega_salva_e_restaura_comandos_sem_perder_metadados(self):
        self.assertEqual(self.gerenciador.linguagens(), ["JavaScript", "Lua"])
        self.assertTrue(self.gerenciador.set_comando("JavaScript", "node --version"))
        persistido = json.loads(self.caminho.read_text(encoding="utf-8"))
        self.assertEqual(persistido["JavaScript"]["comando"], "node --version")
        self.assertEqual(persistido["JavaScript"]["instalacao_url"], "https://nodejs.org")
        self.assertEqual(self.gerenciador.get_comando("JavaScript"), "node --version")

        persistido["JavaScript"]["comando"] = "node"
        self.caminho.write_text(json.dumps(persistido), encoding="utf-8")
        self.assertTrue(self.gerenciador.recarregar())
        self.assertEqual(self.gerenciador.get_comando("JavaScript"), "node")

    def test_json_invalido_preserva_ultimo_estado_carregado(self):
        self.caminho.write_text("{", encoding="utf-8")
        self.assertFalse(self.gerenciador.carregar())
        self.assertEqual(self.gerenciador.get_comando("Lua"), "lua")


class ExecutorExplorerLifecycleTests(unittest.TestCase):
    def test_abre_fecha_no_x_e_reabre_com_nova_instancia(self):
        from CONFIGURA_ import ARQUIVO_EXECUTORES

        fluxo = _carregar_metodos_fluxo()
        explorer_criados = []

        class ExecutorExplorer:
            def __init__(self):
                self._caminho = ARQUIVO_EXECUTORES
                self.recarregamentos = 0
                self.removido = False
                explorer_criados.append(self)

            def _recarregar_se_necessario(self):
                self.recarregamentos += 1

            def deleteLater(self):
                self.removido = True

        class Editor:
            file_path = ARQUIVO_EXECUTORES

        class EditorTabs:
            def __init__(self):
                self.editores = [Editor()]

            def get_current_editor(self):
                return self.editores[0] if self.editores else None

            def count(self):
                return len(self.editores)

            def widget(self, indice):
                return self.editores[indice]

            def fechar_aba(self, indice):
                self.editores.pop(indice)

        class MotorLoader:
            def carregar_modulo(self, _motor, submodulo):
                if submodulo == "Debug.painel_debug":
                    return types.SimpleNamespace(PainelDebug=type("PainelDebug", (), {}))
                if submodulo == "Mult_Terminais.terminal_executor":
                    return types.SimpleNamespace(ExecutorTerminal=type("ExecutorTerminal", (), {}))
                if submodulo == "Mult_Terminais.html_visor":
                    return types.SimpleNamespace(HTMLVisorTerminal=type("HTMLVisorTerminal", (), {}))
                raise AssertionError(f"Módulo inesperado: {submodulo}")

        class Signal:
            def __init__(self):
                self.callback = None

            def emit(self, widget):
                if self.callback:
                    self.callback(widget)

        class TerminalTabs(fluxo):
            def __init__(self, janela):
                self.janela = janela
                self.terminal_disponivel = True
                self._motor_loader = MotorLoader()
                self.terminais = {}
                self.aba_vai_fechar = Signal()
                self.aba_vai_fechar.callback = janela._ao_fechar_aba_terminal
                self.abas = [(types.SimpleNamespace(), "Logs")]
                self.visivel = False

            def count(self):
                return len(self.abas)

            def widget(self, indice):
                return self.abas[indice][0]

            def addTab(self, widget, _icone, titulo):
                self.abas.append((widget, titulo))
                return len(self.abas) - 1

            def setCurrentIndex(self, indice):
                self.indice_atual = indice

            def setVisible(self, visivel):
                self.visivel = visivel

            def removeTab(self, indice):
                self.abas.pop(indice)

            def _reindexar(self):
                pass

        class Janela(fluxo):
            def __init__(self):
                self.tabs = EditorTabs()
                self._motor_loader = MotorLoader()
                self._guard_fechando_terminal = False
                self.terminal_tabs = TerminalTabs(self)

            def _carregar_tipo_motor(self, _motor, submodulo, _nome):
                if submodulo == "json_explorer":
                    return type("JsonExplorer", (), {})
                if submodulo == "Mult_Terminais.executor_explorer":
                    return ExecutorExplorer
                raise AssertionError(f"Tipo de motor inesperado: {submodulo}")

            def statusBar(self):
                return types.SimpleNamespace(showMessage=lambda *_args: None)

        fechar_aba = next(
            no for no in fluxo.__dict__.values()
            if getattr(no, "__name__", "") == "fechar_aba"
        )

        # A implementação real do fechamento usa a mesma classe harness.
        TerminalTabs.fechar_aba = fechar_aba
        janela = Janela()

        icones = types.ModuleType("COMPARTILHADO_.UTILITARIOS.icones")
        icones.icone_tema = lambda _nome: None
        with patch.dict(sys.modules, {"COMPARTILHADO_.UTILITARIOS.icones": icones}):
            janela._ao_trocar_aba_editor_json()
            primeiro = explorer_criados[-1]
            self.assertTrue(janela.terminal_tabs.visivel)
            self.assertEqual(len(explorer_criados), 1)
            janela._ao_trocar_aba_editor_json()
            self.assertEqual(len(explorer_criados), 1)
            self.assertEqual(primeiro.recarregamentos, 1)

            janela.terminal_tabs.fechar_aba(1)
            self.assertTrue(primeiro.removido)
            self.assertEqual(janela.tabs.editores, [])
            self.assertEqual(janela.terminal_tabs.count(), 1)

            janela.tabs.editores.append(Editor())
            janela._ao_trocar_aba_editor_json()

        self.assertEqual(len(explorer_criados), 2)
        self.assertIsNot(explorer_criados[-1], primeiro)
        self.assertEqual(janela.terminal_tabs.count(), 2)


if __name__ == "__main__":
    unittest.main()
