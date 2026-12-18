#ao; test_motor_profiles.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


RAIZ_PROJETO = Path(__file__).resolve().parents[1]
TEM_PYSIDE = importlib.util.find_spec("PySide6") is not None
try:
    TEM_QTWEBENGINE = (
        TEM_PYSIDE
        and importlib.util.find_spec("PySide6.QtWebEngineWidgets") is not None
    )
except (ImportError, ModuleNotFoundError, ValueError):
    TEM_QTWEBENGINE = False


@unittest.skipUnless(TEM_PYSIDE, "Os testes de MainWindow exigem PySide6.")
class MainWindowMotorProfileTests(unittest.TestCase):
    def _executar_em_processo_limpo(self, codigo: str, perfil: str) -> None:
        codigo = codigo.replace(
            "    janela.close()\n    app.processEvents()",
            "    _fechar_janela_e_aguardar_pool(janela, app)",
        )
        codigo = codigo.replace(
            "janela.close()\napp.processEvents()",
            "_fechar_janela_e_aguardar_pool(janela, app)",
        )
        codigo = r'''
from PySide6.QtCore import QThreadPool

def _fechar_janela_e_aguardar_pool(janela, app):
    janela.close()
    app.processEvents()
    assert QThreadPool.globalInstance().waitForDone(3000)
    app.processEvents()
''' + "\n" + codigo

        with tempfile.TemporaryDirectory() as dados_app:
            ambiente = os.environ.copy()
            ambiente.update({
                "HEN_PERFIL_MOTORES": perfil,
                "QT_QPA_PLATFORM": "offscreen",
                "APPDATA": dados_app,
                "LOCALAPPDATA": dados_app,
                "XDG_CONFIG_HOME": dados_app,
                "XDG_DATA_HOME": dados_app,
            })
            ambiente.pop("PYTHONPATH", None)
            resultado = subprocess.run(
                [sys.executable, "-c", codigo],
                cwd=RAIZ_PROJETO,
                env=ambiente,
                capture_output=True,
                text=True,
                timeout=90,
            )
        self.assertEqual(
            resultado.returncode,
            0,
            msg=f"stdout:\n{resultado.stdout}\nstderr:\n{resultado.stderr}",
        )

    def test_file_tree_is_core_and_accepts_theme_refresh(self):
        codigo = r'''
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from _NUCLEO_.APP.Main_window import MainWindow
from _NUCLEO_.FILE_TREE import PainelArquivos

janela = MainWindow(motores_ativos=())
assert isinstance(janela.painel_arquivos, PainelArquivos)
assert "FILE_TREE" not in janela._motor_loader.estados()
assert janela.painel_arquivos.atualizar_tema(janela._tema.dados()) is None
janela.close()
app.processEvents()
'''
        self._executar_em_processo_limpo(codigo, "normal")

    def test_file_tree_only_keeps_core_tree_and_closes_threads(self):
        codigo = r'''
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
from PySide6.QtCore import QThread
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
from _NUCLEO_.APP.Main_window import MainWindow

with tempfile.TemporaryDirectory() as projeto:
    raiz = Path(projeto)
    mensagens = []
    janela = MainWindow(ao_progredir=mensagens.append)
    janela._abrir_projeto_interno(
        str(raiz),
        ao_progredir=mensagens.append,
    )
    app.processEvents()

    for etapa in (
        "Carregando motores ativos...",
        "Construindo interface principal...",
        "Aplicando tema e configurações...",
        "Abrindo arquivos do projeto...",
        "Restaurando o workspace...",
        "Finalizando ambiente do editor...",
    ):
        assert etapa in mensagens, (etapa, mensagens)

    assert janela._motor_loader.perfil == "file_tree_only"
    assert hasattr(janela.painel_arquivos, "set_projeto")
    assert not janela._git_disponivel
    assert not janela.tabs.editor_disponivel
    assert not janela.terminal_tabs.terminal_disponivel
    assert janela._card_ia.isHidden()

    painel = janela.painel_arquivos
    criado = raiz / "novo.py"
    painel._finalizar_criacao_arquivo(str(raiz), criado.name)
    app.processEvents()
    assert criado.is_file()
    assert painel._model.index(str(criado)).isValid()

    renomeado = raiz / "renomeado.py"
    os.rename(criado, renomeado)
    janela.arquivo_renomeado(str(criado), str(renomeado))
    janela.arquivo_aberto(str(renomeado))
    janela.arquivo_apagado(str(renomeado))
    os.remove(renomeado)
    assert not renomeado.exists()

    from _NUCLEO_.FILE_TREE import painel as modulo_file_tree
    with patch.object(modulo_file_tree.subprocess, "run") as executar:
        painel._git_add(str(raiz))
        painel._disparar_git_status()
        executar.assert_not_called()
    assert not getattr(painel._timer_git, "isActive", lambda: False)()

    motores_proibidos = (
        "_MOTORES_.EDITORES",
        "_MOTORES_.GITS",
        "_MOTORES_.BUSCAS",
        "_MOTORES_.TERMINAIS",
        "_MOTORES_.AMBIENTE_python",
        "_MOTORES_.EXECUTAVEL",
        "_MOTORES_._VENV_HEN_",
        "_MOTORES_.INTELIGENCIA_ARTIFICIAL",
        "_MOTORES_.SAC",
    )
    assert not [
        nome for nome in sys.modules
        if any(nome == prefixo or nome.startswith(prefixo + ".")
               for prefixo in motores_proibidos)
    ]

    from _NUCLEO_.APP.Boas_Vindas import janela_picker as modulo_picker
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QLabel, QPushButton
    QSettings("hen", "hen_IDE").setValue(
        "janela_picker/motores_ativos", ["FILE_TREE"]
    )
    picker = modulo_picker.JanelaPicker(
        modo="dialog",
        motor_loader=janela._motor_loader,
    )
    assert len(picker._checks_motores) == 10
    assert picker._label_contagem_motores.text() == "0/10"
    botoes_motores = {
        botao.text()
        for botao in picker._painel_motores.findChildren(QPushButton)
    }
    assert botoes_motores == {"Marcar todos", "Desmarcar todos"}
    assert all(
        botao.height() == 25
        and "font-size: 9px" in botao.styleSheet()
        for botao in (
            picker._btn_marcar_todos_motores,
            picker._btn_desmarcar_todos_motores,
        )
    )
    assert all(
        check.minimumHeight() == 22
        and "font-size: 11px" in check.styleSheet()
        and "width: 15px; height: 15px" in check.styleSheet()
        for check in picker._checks_motores.values()
    )
    rotulos_motores = {
        label.text()
        for label in picker._painel_motores.findChildren(QLabel)
    }
    assert "Presets rápidos" not in rotulos_motores
    picker._btn_marcar_todos_motores.click()
    assert picker._label_contagem_motores.text() == "10/10"
    picker._btn_desmarcar_todos_motores.click()
    assert picker._label_contagem_motores.text() == "0/10"
    assert not picker._ambiente_python_ativo
    assert not picker._area_interp.isHidden()
    assert picker._toggle_venv.isEnabled()
    picker._toggle_venv.setChecked(True)
    assert picker._lista_python.isEnabled()
    assert picker._btn_atualizar_py.isEnabled()
    assert picker._efeito_opacidade_interp.opacity() == 1.0
    raizes_preview = picker._editor_templates._tree
    assert [
        raizes_preview.topLevelItem(indice).text(0)
        for indice in range(2)
    ] == [".venv", ".hen"]
    picker._toggle_venv.setChecked(False)
    assert not picker._lista_python.isEnabled()
    assert not picker._btn_atualizar_py.isEnabled()
    assert picker._efeito_opacidade_interp.opacity() == 0.42
    raizes_preview = picker._editor_templates._tree
    nomes_raiz_preview = [
        raizes_preview.topLevelItem(indice).text(0)
        for indice in range(raizes_preview.topLevelItemCount())
    ]
    assert ".hen" in nomes_raiz_preview
    assert ".venv" not in nomes_raiz_preview
    assert picker._thread_buscador is None
    assert "_BuscadorPython" not in vars(modulo_picker)
    assert not any(
        nome == "_MOTORES_.AMBIENTE_python"
        or nome.startswith("_MOTORES_.AMBIENTE_python.")
        for nome in sys.modules
    )
    picker.close()

    threads = list(janela.findChildren(QThread))
    for nome in ("_thread", "_thread_tamanho"):
        thread = getattr(painel, nome, None)
        if thread is not None and thread not in threads:
            threads.append(thread)
    janela.close()
    app.processEvents()
    for thread in threads:
        try:
            assert not thread.isRunning()
        except RuntimeError:
            # Qt já destruiu uma thread encerrada junto com o widget.
            pass
'''
        self._executar_em_processo_limpo(codigo, "file_tree_only")

    def test_normal_profile_boots_with_editor_and_terminal_engines(self):
        codigo = r'''
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from _NUCLEO_.APP.Main_window import MainWindow

janela = MainWindow()
assert janela._motor_loader.perfil == "normal"
assert hasattr(janela.painel_arquivos, "set_projeto")
assert janela.tabs.editor_disponivel
assert janela.terminal_tabs.terminal_disponivel
assert janela._motor_loader.motor_ativo("INTELIGENCIA_ARTIFICIAL")
assert janela._motor_loader.motor_ativo("SAC")
assert "SAC" in janela.painel_git._indices
assert not janela._card_ia.isHidden()
barra_ia = janela._barra_lateral_direita
assert not barra_ia._area_ia.isHidden()
assert len(barra_ia._acoes_ia) == len(janela.painel_ia._btns_header) + 1
assert all(acao.parent() is barra_ia._area_ia for acao in barra_ia._acoes_ia)
janela.close()
app.processEvents()
'''
        self._executar_em_processo_limpo(codigo, "normal")

    def test_navigator_only_profile_keeps_omnibox_enabled_without_search(self):
        codigo = r'''
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from _NUCLEO_.APP.Main_window import MainWindow

janela = MainWindow(motores_ativos={"NAVEGADOR"})
assert janela._motor_busca is None
assert janela._motor_loader.motor_ativo("NAVEGADOR")
assert janela._barra_central.isEnabled()
janela.close()
app.processEvents()
'''
        self._executar_em_processo_limpo(codigo, "normal")

    @unittest.skipUnless(
        TEM_QTWEBENGINE,
        "A integração visual exige PySide6.QtWebEngineWidgets.",
    )
    def test_navigator_stays_in_main_window_with_own_address_bar(self):
        codigo = r'''
import os
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox")
from PySide6.QtWidgets import QApplication, QLineEdit, QSizePolicy, QWidget
app = QApplication.instance() or QApplication([])
from _NUCLEO_.APP.Main_window import MainWindow

pid_inicial = os.getpid()
janela = MainWindow(motores_ativos={"NAVEGADOR"})
janela._barra_central.mostrar("arquivo")
assert janela._navegador_host._abrir_url_imediato(
    "https://example.com", False
) is None
app.processEvents()
painel = janela._navegador_host._painel

assert janela.tabs.currentWidget() is painel
assert janela.tabs.tabText(janela.tabs.currentIndex()) == "Navegador"
assert painel.window() is janela
assert janela._barra_central.isHidden()
endereco = painel.findChild(QLineEdit, "navegador_endereco")
assert endereco is not None
assert endereco.sizePolicy().horizontalPolicy() == QSizePolicy.Policy.Expanding
barra = painel.findChild(QWidget, "navegador_barra_endereco")
assert barra is not None
ordem = [
    barra.layout().itemAt(i).widget().objectName()
    for i in range(barra.layout().count())
]
assert ordem == [
    "navegador_botao_voltar",
    "navegador_botao_avancar",
    "navegador_botao_recarregar",
    "navegador_botao_inicio",
    "navegador_endereco",
    "navegador_botao_favorito",
    "navegador_botao_nova_aba",
    "navegador_botao_anonima",
]
terminal = janela.terminal_tabs.obter_aba_navegador()
assert terminal is not None
assert terminal.secao_atual == "devtools"
assert os.getpid() == pid_inicial

janela.tabs.setCurrentIndex(0)
app.processEvents()
assert not janela._barra_central.isHidden()

from pathlib import Path
raiz = Path.cwd()
for relativo in (
    "_MOTORES_/NAVEGADOR/painel_navegador.py",
    "_MOTORES_/NAVEGADOR/terminal_navegador.py",
    "_NUCLEO_/APP/navegador_host_adapter.py",
    "_MOTORES_/TERMINAIS/terminal_navegador.py",
):
    fonte = (raiz / relativo).read_text(encoding="utf-8")
    assert "subprocess.Popen" not in fonte
    assert "QApplication.quit" not in fonte
    assert "sys.executable" not in fonte

janela.close()
app.processEvents()
'''
        self._executar_em_processo_limpo(codigo, "normal")

    def test_editor_only_boots_editor_without_git_search_or_terminal_engines(self):
        codigo = r'''
import sys
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from _NUCLEO_.APP.Main_window import MainWindow

janela = MainWindow()
assert janela._motor_loader.perfil == "editor_only"
assert hasattr(janela.painel_arquivos, "set_projeto")
assert janela.tabs.editor_disponivel
assert janela._motor_busca is None
assert not janela.terminal_tabs.terminal_disponivel
editor = janela.tabs.add_new_tab()
assert editor is not None
assert editor._editor_host is janela._editor_host
motores_proibidos = (
    "_MOTORES_.GITS",
    "_MOTORES_.BUSCAS",
    "_MOTORES_.TERMINAIS",
    "_MOTORES_.INTELIGENCIA_ARTIFICIAL",
    "_MOTORES_.SAC",
)
assert not [
    nome for nome in sys.modules
    if any(nome == prefixo or nome.startswith(prefixo + ".")
           for prefixo in motores_proibidos)
]
janela.close()
app.processEvents()
'''
        self._executar_em_processo_limpo(codigo, "editor_only")

    def test_editor_git_boots_git_without_terminal_or_executable_engines(self):
        codigo = r'''
import sys
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from _NUCLEO_.APP.Main_window import MainWindow

janela = MainWindow()
assert janela._motor_loader.perfil == "editor_git"
assert hasattr(janela.painel_arquivos, "set_projeto")
assert janela.tabs.editor_disponivel
assert janela._git_disponivel
assert not janela.terminal_tabs.terminal_disponivel
assert janela.painel_git.executavel is None
assert not any(
    nome == "_MOTORES_.EXECUTAVEL" or nome.startswith("_MOTORES_.EXECUTAVEL.")
    for nome in sys.modules
)
janela.close()
app.processEvents()
'''
        self._executar_em_processo_limpo(codigo, "editor_git")

    def test_editor_terminal_boots_terminal_without_git_search_or_python_managers(self):
        codigo = r'''
import sys
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from _NUCLEO_.APP.Main_window import MainWindow

janela = MainWindow()
assert janela._motor_loader.perfil == "editor_terminal"
assert hasattr(janela.painel_arquivos, "set_projeto")
assert janela.tabs.editor_disponivel
assert janela.terminal_tabs.terminal_disponivel
assert janela._motor_busca is None
assert not janela._git_disponivel
proibidos = (
    "_MOTORES_.GITS",
    "_MOTORES_.BUSCAS",
    "_MOTORES_.AMBIENTE_python",
        "_MOTORES_._VENV_HEN_",
    "_MOTORES_.EXECUTAVEL",
    "_MOTORES_.INTELIGENCIA_ARTIFICIAL",
    "_MOTORES_.SAC",
)
assert not [
    nome for nome in sys.modules
    if any(nome == prefixo or nome.startswith(prefixo + ".")
           for prefixo in proibidos)
]
janela.close()
app.processEvents()
'''
        self._executar_em_processo_limpo(codigo, "editor_terminal")

    def test_editor_ambiente_keeps_python_and_package_panel_without_terminals(self):
        codigo = r'''
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from _NUCLEO_.APP.Main_window import MainWindow
from _NUCLEO_.contratos import CapabilityUnavailable

janela = MainWindow()
assert janela._motor_loader.perfil == "editor_ambiente"
assert janela._motor_loader.motor_ativo("AMBIENTE_python")
assert not janela.terminal_tabs.terminal_disponivel
assert janela.terminal_tabs._btn_pacotes.isEnabled()
assert not janela.terminal_tabs._btn_venv_hen.isEnabled()
assert isinstance(
    janela._environment_host.open_pip_log("migração"),
    CapabilityUnavailable,
)
assert isinstance(
    janela._environment_host.shared_python_executable(),
    CapabilityUnavailable,
)
janela.terminal_tabs.abrir_aba_pacotes()
assert janela.terminal_tabs.count() >= 2
janela.close()
app.processEvents()
'''
        self._executar_em_processo_limpo(codigo, "editor_ambiente")

    def test_editor_executable_keeps_build_engine_without_git_or_shared_venv(self):
        codigo = r'''
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from _NUCLEO_.APP.Main_window import MainWindow
from _NUCLEO_.contratos import CapabilityUnavailable

janela = MainWindow()
assert janela._motor_loader.perfil == "editor_executavel"
assert janela._motor_loader.motor_ativo("EXECUTAVEL")
assert janela.terminal_tabs.terminal_disponivel
assert not janela._motor_loader.motor_ativo("GITS")
assert isinstance(janela._executable_host.git_installed(), CapabilityUnavailable)
assert isinstance(
    janela._executable_host.shared_python_executable(),
    CapabilityUnavailable,
)
janela.close()
app.processEvents()
'''
        self._executar_em_processo_limpo(codigo, "editor_executavel")

    def test_lazy_executable_buttons_open_without_saving_or_building(self):
        codigo = r'''
import json
import tempfile
from pathlib import Path
from unittest.mock import patch
from PySide6.QtWidgets import QApplication, QPushButton

app = QApplication.instance() or QApplication([])
from _NUCLEO_.APP.Main_window import MainWindow
from _MOTORES_.EXECUTAVEL.executavel_explorer import ExecutavelExplorer

with tempfile.TemporaryDirectory() as pasta:
    projeto = Path(pasta)
    (projeto / "main.py").write_text("print('build local')\n", encoding="utf-8")
    (projeto / "VERSION").write_text("v1.0.0\n", encoding="utf-8")
    (projeto / ".gitignore").write_text(".venv/\n", encoding="utf-8")
    janela = MainWindow(
        motores_ativos={"EDITORES", "TERMINAIS", "EXECUTAVEL"}
    )
    janela.current_project_path = str(projeto)
    janela.painel_git.set_projeto(str(projeto))
    assert janela.painel_git.executavel is None
    assert janela.painel_git.mostrar_executavel() is None
    painel = janela.painel_git.executavel
    assert painel is not None
    assert painel._btn_local.text() == "Executável local"
    assert painel._btn_release.text() == "Release no GitHub"
    janela.show()
    app.processEvents()
    painel._nome.setText("Aplicativo de teste")
    painel._versao.setText("1.0.0")
    painel._entrada.setText("main.py")
    config = projeto / ".hen" / "executavel" / "executavel.json"
    assert not config.exists()

    with patch.object(
        ExecutavelExplorer, "_iniciar_build", autospec=True
    ) as iniciar_build, patch.object(
        ExecutavelExplorer, "_iniciar_release", autospec=True
    ) as iniciar_release:
        painel._btn_local.click()
        app.processEvents()
        explorer = janela.terminal_tabs.currentWidget()

        assert janela.terminal_tabs.isVisible()
        assert janela.terminal_tabs.tabText(
            janela.terminal_tabs.currentIndex()
        ) == "Executável"
        assert isinstance(explorer, ExecutavelExplorer)
        assert explorer._project_path == str(projeto.resolve())
        assert explorer._raiz_projeto() == str(projeto.resolve())
        assert "main.py" in explorer._txt_arvore.toPlainText()
        assert config.is_file()
        dados_local = json.loads(config.read_text(encoding="utf-8"))
        assert dados_local["nome"] == "Aplicativo de teste"
        assert dados_local["versao"] == "1.0.0"
        assert not (projeto / ".hen" / "executavel" / "arvore.txt").exists()
        iniciar_build.assert_not_called()
        iniciar_release.assert_not_called()

        painel._btn_release.click()
        app.processEvents()
        assert janela.terminal_tabs.currentWidget() is explorer
        assert explorer._modo == "release"
        assert explorer._btn_build.text() == "🚀  Enviar release"
        release_config = projeto / ".hen" / "release" / "release.json"
        assert release_config.is_file()
        assert json.loads(release_config.read_text(encoding="utf-8"))[
            "versao"
        ] == "1.0.0"
        iniciar_build.assert_not_called()
        iniciar_release.assert_not_called()

        painel._btn_local.click()
        app.processEvents()
        assert explorer._modo == "executavel"
        assert config.is_file()
        iniciar_build.assert_not_called()
        iniciar_release.assert_not_called()

        botao_salvar = next(
            botao for botao in explorer.findChildren(QPushButton)
            if botao.text().strip().startswith("⬆")
        )
        botao_salvar.click()
        app.processEvents()
        assert config.is_file()
        dados = json.loads(config.read_text(encoding="utf-8"))
        assert dados["nome"] == "Aplicativo de teste"
        assert dados["versao"] == "1.0.0"
        assert dados["ponto_entrada"] == "main.py"
        assert dados["modo"] == "executavel"

        explorer._btn_build.click()
        iniciar_build.assert_called_once_with(explorer)

    janela.close()
    app.processEvents()
'''
        self._executar_em_processo_limpo(codigo, "editor_executavel")

    def test_editor_venv_exposes_shared_venv_panel_without_terminals(self):
        codigo = r'''
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from _NUCLEO_.APP.Main_window import MainWindow

janela = MainWindow()
assert janela._motor_loader.perfil == "editor_venv"
assert not janela.terminal_tabs.terminal_disponivel
assert janela.terminal_tabs._btn_venv_hen.isEnabled()
assert not janela.terminal_tabs._btn_pacotes.isEnabled()
janela.close()
app.processEvents()
'''
        self._executar_em_processo_limpo(codigo, "editor_venv")

    def test_ia_only_loads_hen_tree_with_core_file_tree(self):
        codigo = r'''
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from _NUCLEO_.APP.Main_window import MainWindow
from _NUCLEO_.contratos import CapabilityUnavailable

janela = MainWindow()
assert janela._motor_loader.perfil == "ia_only"
assert janela._motor_loader.motor_ativo("INTELIGENCIA_ARTIFICIAL")
assert not janela._motor_loader.motor_ativo("GITS")
assert "FILE_TREE" not in janela._motor_loader.estados()
assert not janela._git_disponivel
assert "HenTree" in janela.painel_git._indices
assert not janela._card_ia.isHidden()
assert isinstance(janela._intelligence_host.refresh_file_tree(), CapabilityUnavailable)
assert janela._barra_lateral_direita._btn_fec is not None
janela.close()
app.processEvents()
'''
        self._executar_em_processo_limpo(codigo, "ia_only")

    def test_editor_ia_shows_hen_tree_without_git(self):
        codigo = r'''
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from _NUCLEO_.APP.Main_window import MainWindow

janela = MainWindow()
assert janela._motor_loader.perfil == "editor_ia"
assert hasattr(janela.painel_arquivos, "set_projeto")
assert janela.tabs.editor_disponivel
assert janela._motor_loader.motor_ativo("INTELIGENCIA_ARTIFICIAL")
assert not janela._git_disponivel
assert not janela._card_ia.isHidden()
assert "HenTree" in janela.painel_git._indices
janela.close()
app.processEvents()
'''
        self._executar_em_processo_limpo(codigo, "editor_ia")

    def test_main_window_uses_exact_picker_motor_selection(self):
        codigo = r'''
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from _NUCLEO_.APP.Main_window import MainWindow

janela = MainWindow(motores_ativos={"FILE_TREE", "EDITORES", "SAC"})
assert janela._motor_loader.motores_solicitados == (
    "EDITORES", "SAC",
)
assert janela._motor_loader.origem_perfil == "seletor visual"
assert janela._motor_loader.motor_ativo("SAC")
assert not janela._motor_loader.motor_ativo("GITS")
janela.close()
app.processEvents()
'''
        self._executar_em_processo_limpo(codigo, "normal")


if __name__ == "__main__":
    unittest.main()
