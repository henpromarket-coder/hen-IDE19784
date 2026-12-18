#ao; editor_sozinho.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

"""Abre o CodeEditor isolado com um EditorHost falso para diagnóstico manual."""
from __future__ import annotations

import sys
import tempfile
import traceback
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def main() -> int:
    try:
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import (
            QApplication,
            QDockWidget,
            QLabel,
            QMainWindow,
            QPlainTextEdit,
            QToolBar,
        )
    except Exception:
        traceback.print_exc()
        print(
            "Não foi possível iniciar o Qt. Confira a instalação do PySide6; "
            "pressione Enter para encerrar.",
            file=sys.stderr,
        )
        try:
            input()
        except EOFError:
            pass
        return 2

    try:
        app = QApplication.instance() or QApplication(sys.argv)
        window = QMainWindow()
    except Exception:
        traceback.print_exc()
        print("Falha ao criar QApplication/janela; pressione Enter para encerrar.")
        try:
            input()
        except EOFError:
            pass
        return 2

    window.setWindowTitle("Diagnóstico isolado do CodeEditor")
    window.resize(1100, 720)
    window.setCentralWidget(QLabel("Preparando editor e projeto de teste…"))

    diagnostic_view = QPlainTextEdit()
    diagnostic_view.setReadOnly(True)
    diagnostic_dock = QDockWidget("Exceções e dependências", window)
    diagnostic_dock.setWidget(diagnostic_view)
    window.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, diagnostic_dock)
    diagnostic_dock.hide()

    def mostrar_excecao(rotulo: str, info) -> str:
        texto = "".join(traceback.format_exception(*info))
        registro = f"{rotulo}\n{texto}"
        print(registro, file=sys.stderr, flush=True)
        diagnostic_view.appendPlainText(registro)
        diagnostic_dock.show()
        window.statusBar().showMessage(
            "Ocorreu uma exceção; veja o painel inferior e o console."
        )
        return registro

    def excepthook(tipo, valor, tb):
        mostrar_excecao("Exceção não capturada", (tipo, valor, tb))

    sys.excepthook = excepthook

    projeto_temporario = None
    try:
        projeto_temporario = tempfile.TemporaryDirectory(
            prefix="hen-editor-sozinho-"
        )
        pasta_projeto = Path(projeto_temporario.name)
        arquivo_exemplo = pasta_projeto / "exemplo.py"
        arquivo_exemplo.write_text(
            "def saudacao(nome: str) -> str:\n"
            '    return f"Olá, {nome}!"\n'
            "\n"
            'print(saudacao("mundo"))\n',
            encoding="utf-8",
        )

        from _NUCLEO_.contratos import (
            EditorActionResult,
            EditorHost,
            EditorUsagesResult,
            CapabilityUnavailable,
        )
        from _MOTORES_.EDITORES.Editor import CodeEditor

        class FakeEditorHost:
            """Implementação local do contrato; não executa nem depura código."""

            def __init__(self, janela, raiz_projeto: Path):
                self._janela = janela
                self._raiz_projeto = str(raiz_projeto)

            @property
            def project_path(self) -> str:
                return self._raiz_projeto

            @property
            def git_available(self) -> bool:
                return False

            def get_indexer(self):
                return CapabilityUnavailable("get_indexer", "Sem indexador neste teste.")

            def open_file(
                self,
                path: str,
                line: int | None = None,
                position: int | None = None,
            ) -> EditorActionResult:
                self.show_status(f"Abertura fictícia: {path}")
                return None

            def open_search(self, mode=None, text="") -> EditorActionResult:
                return CapabilityUnavailable("open_search", "Busca global fictícia indisponível.")

            def get_search_state(self):
                return CapabilityUnavailable("get_search_state", "Busca fictícia indisponível.")

            def connect_search_actions(self, actions):
                return CapabilityUnavailable("connect_search_actions", "Busca fictícia indisponível.")

            def disconnect_search_actions(self, actions):
                return None

            def update_search_counter(self, text):
                return CapabilityUnavailable("update_search_counter", "Busca fictícia indisponível.")

            def close_search(self):
                return None

            def run_current_file(self) -> EditorActionResult:
                self.show_status("Execução fictícia solicitada pelo CodeEditor.")
                return None

            def run_file(self, path: str) -> EditorActionResult:
                self.show_status(f"Execução fictícia solicitada: {Path(path).name}")
                return None

            def start_debug(self) -> EditorActionResult:
                self.show_status("Depuração fictícia solicitada pelo CodeEditor.")
                return None

            def debug_file(self, path: str) -> EditorActionResult:
                self.show_status(f"Depuração fictícia solicitada: {Path(path).name}")
                return None

            def usages_for_file(self, path: str) -> EditorUsagesResult:
                self.show_status(f"Usages fictícios consultados: {Path(path).name}")
                return {}

            def get_theme(self):
                return {}

            def open_pip_log(self, title: str):
                return CapabilityUnavailable("open_pip_log", "Terminal fictício indisponível.")

            def refresh_package_manager(self) -> EditorActionResult:
                return CapabilityUnavailable(
                    "refresh_package_manager", "Gerenciador fictício indisponível."
                )

            def show_status(
                self, message: str, timeout_ms: int = 0
            ) -> EditorActionResult:
                self._janela.statusBar().showMessage(message, timeout_ms)
                return None

        host: EditorHost = FakeEditorHost(window, pasta_projeto)
        editor = CodeEditor(editor_host=host)
        editor.set_projeto(host.project_path)
        editor.load_file(str(arquivo_exemplo))
        window.setCentralWidget(editor)

        toolbar = QToolBar("Ações do host falso", window)
        window.addToolBar(toolbar)
        toolbar.addAction("Executar (falso)").triggered.connect(
            editor._executar_via_mainwindow
        )
        toolbar.addAction("Depurar (falso)").triggered.connect(
            editor._abrir_debugger_via_mainwindow
        )
        toolbar.addAction("Consultar usages").triggered.connect(
            editor._atualizar_code_lens
        )
        toolbar.addAction("Ver diagnóstico").triggered.connect(
            diagnostic_dock.show
        )
        window.statusBar().showMessage(
            "Projeto temporário carregado. Use as ações da barra superior."
        )
    except Exception:
        registro = mostrar_excecao("Falha ao preparar o CodeEditor isolado", sys.exc_info())
        tela_erro = QPlainTextEdit()
        tela_erro.setReadOnly(True)
        tela_erro.setPlainText(
            "A inicialização falhou. A janela ficará aberta para consulta.\n\n"
            + registro
        )
        window.setCentralWidget(tela_erro)

    window.show()
    print(
        "Teste aberto. A janela permanece até você fechá-la; "
        "exceções também aparecem no console."
    )
    try:
        return app.exec()
    except Exception:
        mostrar_excecao("Falha no loop de eventos Qt", sys.exc_info())
        window.show()
        try:
            return app.exec()
        except Exception:
            mostrar_excecao("O loop de eventos falhou novamente", sys.exc_info())
            print("A janela não pôde continuar; pressione Enter para encerrar.")
            try:
                input()
            except EOFError:
                pass
            return 1
    finally:
        if projeto_temporario is not None:
            projeto_temporario.cleanup()


if __name__ == "__main__":
    raise SystemExit(main())
