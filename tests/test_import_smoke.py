#ao; test_import_smoke.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import subprocess
import sys
import unittest
from pathlib import Path


_IMPORT_SMOKE = r'''
import importlib
import os
import sys
import types

try:
    from PySide6.QtCore import QObject
    import qtawesome
    _HAS_REAL_QT = True
except (ImportError, OSError):
    _HAS_REAL_QT = False
    for name in tuple(sys.modules):
        if name == "PySide6" or name.startswith("PySide6.") \
                or name == "qtawesome" or name.startswith("qtawesome."):
            del sys.modules[name]

    class EnumValue:
        def __getattr__(self, _name):
            return EnumValue()
        def __or__(self, _other):
            return EnumValue()
        def __and__(self, _other):
            return EnumValue()

    class BoundSignal:
        def connect(self, *_args, **_kwargs):
            pass
        def emit(self, *_args, **_kwargs):
            pass
        def disconnect(self, *_args, **_kwargs):
            pass

    class SignalDescriptor:
        def __get__(self, _obj, _owner):
            return BoundSignal()

    def Signal(*_args, **_kwargs):
        return SignalDescriptor()

    def Slot(*_args, **_kwargs):
        return lambda function: function

    class QtMeta(type):
        def __getattr__(cls, _name):
            return EnumValue()

    class QtObject(metaclass=QtMeta):
        def __init__(self, *_args, **_kwargs):
            pass
        def __getattr__(self, _name):
            return lambda *_args, **_kwargs: None

    class QtStubModule(types.ModuleType):
        def __getattr__(self, name):
            if name == "Qt":
                return EnumValue()
            if name == "Signal":
                return Signal
            if name == "Slot":
                return Slot
            if name == "Property":
                return property
            if name.startswith("Q"):
                return QtMeta(name, (QtObject,), {})
            raise AttributeError(name)

    pyside = types.ModuleType("PySide6")
    pyside.__path__ = []
    sys.modules["PySide6"] = pyside
    for suffix in (
        "QtCore", "QtWidgets", "QtGui", "QtSvg",
        "QtPrintSupport", "QtWebEngineWidgets", "QtWebChannel",
    ):
        module = QtStubModule(f"PySide6.{suffix}")
        setattr(pyside, suffix, module)
        sys.modules[module.__name__] = module

    shiboken = types.ModuleType("shiboken6")
    shiboken.isValid = lambda _obj: True
    shiboken.delete = lambda _obj: None
    sys.modules["shiboken6"] = shiboken

    qtawesome = types.ModuleType("qtawesome")
    qtawesome.icon = lambda *_args, **_kwargs: QtObject()
    qtawesome.load_font = lambda *_args, **_kwargs: None
    sys.modules["qtawesome"] = qtawesome

class _BlockQtNetwork:
    def find_spec(self, fullname, _path=None, _target=None):
        if fullname == "PySide6.QtNetwork":
            raise ModuleNotFoundError(
                "No module named 'PySide6.QtNetwork'",
                name=fullname,
            )

sys.meta_path.insert(0, _BlockQtNetwork())
sys.modules.pop("PySide6.QtNetwork", None)
sys.modules["PySide6"].__dict__.pop("QtNetwork", None)
if _HAS_REAL_QT:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])

from _MOTORES_.GITS.git_config import ConfiguracaoGitHub
from _MOTORES_.GITS.git_autentica import GerenciadorAuth
from _MOTORES_.GITS.git_api import GitHubAPI
from _MOTORES_.GITS.git_gerente import GerenciadorGit
from _NUCLEO_.APP.Boas_Vindas import janela_picker
import _MOTORES_.GITS.c__git_ui_projeto._projeto
from _MOTORES_.EXECUTAVEL.release import processo_release
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import mock
import COMPARTILHADO_.versionamento as versionamento

assert janela_picker._QTNETWORK_INDISPONIVEL

class StatusLabel:
    def __init__(self):
        self.text = ""
        self.visible = False
    def setText(self, text):
        self.text = text
    def show(self):
        self.visible = True

class LoadButton:
    def __init__(self):
        self.enabled = True
    def setEnabled(self, enabled):
        self.enabled = enabled

picker = SimpleNamespace(
    _gh_status_lbl=StatusLabel(),
    _gh_btn_carregar=LoadButton(),
)
janela_picker.JanelaPicker._ao_clicar_carregar_repos(picker)
assert "indisponível" in picker._gh_status_lbl.text
assert not picker._gh_btn_carregar.enabled

from CONFIGURA_ import ARQUIVO_EXECUTORES
from _MOTORES_.TERMINAIS.Mult_Terminais import executor_explorer
from _NUCLEO_.APP.Main_window import mixin_abas
from COMPARTILHADO_.UTILITARIOS import icones

executor_explorer.tema_global = lambda: SimpleNamespace(
    cor=lambda *_args: "#000000"
)
MixinAbas = mixin_abas.MixinAbas
icones.icone_tema = lambda *_args: None
executor_explorer.ExecutorExplorer._build = lambda self: setattr(
    self,
    "_vlay",
    SimpleNamespace(insertWidget=lambda *_args: None),
)
ExecutorExplorer = executor_explorer.ExecutorExplorer

class Editor:
    file_path = ARQUIVO_EXECUTORES

class EditorTabs:
    def get_current_editor(self):
        return Editor()

class TerminalTabs:
    terminal_disponivel = True
    def __init__(self):
        self.tabs = []
    def count(self):
        return len(self.tabs)
    def addTab(self, widget, *_args):
        self.tabs.append(widget)
        return len(self.tabs) - 1
    def setCurrentIndex(self, _index):
        pass

class MainWindowStub(MixinAbas):
    def __init__(self, executor_type=ExecutorExplorer):
        self.tabs = EditorTabs()
        self.terminal_tabs = TerminalTabs()
        self._executor_type = executor_type
        self.status_messages = []
    def _carregar_tipo_motor(self, _motor, _submodulo, nome):
        if nome == "JsonExplorer":
            return type("JsonExplorerStub", (), {})
        if nome == "ExecutorExplorer":
            return self._executor_type
        return None
    def statusBar(self):
        return SimpleNamespace(
            showMessage=lambda message, _timeout: self.status_messages.append(message)
        )

window = MainWindowStub()
window._ao_trocar_aba_editor_json()
assert len(window.terminal_tabs.tabs) == 1
assert window.terminal_tabs.tabs[0]._gerenciador_indisponivel

class MissingExecutorManager:
    def __init__(self):
        import CONFIGURA_.gerenciador_executores

window = MainWindowStub(MissingExecutorManager)
window._ao_trocar_aba_editor_json()
assert not window.terminal_tabs.tabs
assert window.status_messages

instances = (
    ConfiguracaoGitHub(),
    GerenciadorAuth(),
    GitHubAPI(),
    GerenciadorGit(),
)
assert [type(instance).__name__ for instance in instances] == [
    "ConfiguracaoGitHub", "GerenciadorAuth", "GitHubAPI", "GerenciadorGit"
]
print("GitHub and Launcher imports/instances OK")

class ReleaseHost:
    def __init__(self):
        self.calls = []
    def github_session_available(self):
        return True
    def git_has_repository(self, _path):
        return True
    def github_repository_url(self, _path):
        return "https://github.com/example/project.git"
    def github_missing_scopes(self, _scopes):
        return []
    def git_branch(self, _path):
        return "main"
    def run_git(self, arguments, _path, authenticated=False):
        self.calls.append((list(arguments), authenticated))
        return SimpleNamespace(ok=True, saida="", erro="")

with TemporaryDirectory() as temporary:
    root = Path(temporary)
    (root / "VERSION").write_text("v0.1.11\n", encoding="utf-8")
    release_dir = root / ".hen" / "release"
    release_dir.mkdir(parents=True)
    (release_dir / "release.json").write_text(
        '{"nome":"Aplicativo","versao":"0.1.11"}', encoding="utf-8"
    )
    host = ReleaseHost()
    thread = processo_release.ProcessoReleaseThread(
        str(root), "v0.1.11", ["release.json"], host
    )
    with (
        mock.patch.object(processo_release, "atualizar_readme_release"),
        mock.patch.object(
            versionamento, "obter_versao_atual", return_value="v0.1.11"
        ),
        mock.patch.object(versionamento, "comparar_versoes", return_value=0),
    ):
        thread.run()

remote_calls = [
    (arguments, authenticated)
    for arguments, authenticated in host.calls
    if arguments and arguments[0] in {"ls-remote", "fetch", "pull", "push"}
]
assert remote_calls and all(authenticated for _, authenticated in remote_calls)
assert any(arguments[0] == "ls-remote" for arguments, _ in remote_calls)
assert any(arguments[0] == "push" for arguments, _ in remote_calls)
print("Release tag lookup and push use authenticated Git")
'''


class TestApplicationImportSmoke(unittest.TestCase):
    def test_imports_and_instantiates_real_github_modules_and_launcher(self):
        root = Path(__file__).resolve().parents[1]
        result = subprocess.run(
            [sys.executable, "-c", _IMPORT_SMOKE],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=90,
        )
        self.assertEqual(
            result.returncode,
            0,
            msg=f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}",
        )
        self.assertIn("GitHub and Launcher imports/instances OK", result.stdout)


if __name__ == "__main__":
    unittest.main()
