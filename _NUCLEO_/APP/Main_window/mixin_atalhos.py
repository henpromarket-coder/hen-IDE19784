# 📁 _NUCLEO_/APP/Main_window/mixin_atalhos.py
"""MixinAtalhos — atalhos de edição/navegação do editor.

Parte do pacote main_window/ — ver main_window/__init__.py.
Gerado a partir da divisão de main_window.py (arquivo único de 4607 linhas).
"""


import atexit
import os
import shutil
import subprocess
import sys
import tempfile
from COMPARTILHADO_.UTILITARIOS.icones import icone_tema
from PySide6.QtWidgets import (
    QMainWindow,

    QWidget,

    QVBoxLayout,

    QHBoxLayout,

    QTabWidget,

    QSplitter,

    QPushButton,

    QMenuBar,

    QMenu,

    QFileDialog,

    QMessageBox,

    QInputDialog,

    QLabel,

    QApplication,

    QProgressBar,

    QDockWidget,

)

from _NUCLEO_.APP.navegador_abas import NavegadorAbas
from PySide6.QtGui import QTextCursor, QPainter, QColor, QBrush, QPainterPath, QRegion, QAction, QKeySequence, QPen
from PySide6.QtCore import QEvent, QRectF
from PySide6.QtCore import Qt, QTimer, QSize, QThread, Signal, QSettings
from ..tab_widget import TabWidget
from ..terminal_tab_widget import TerminalTabWidget

from CONFIGURA_.gerenciador_atalhos import GerenciadorAtalhos
from CONFIGURA_.gerenciador_tema import tema_global
from CONFIGURA_.gerenciador_configurar import config_global
from _NUCLEO_.APP.GerenciadorAbas_AutoSalve import GerenciadorAbas_AutoSalve
from CONFIGURA_ import (
    TITULO_APP,

    GEOMETRIA_APP,

    SPLITTER_PRINCIPAL,

    SPLITTER_COL1,

    SPLITTER_COL2,

    COR_MENU_BG,

    COR_MENU_TEXTO,

    COR_MENU_HOVER_BG,

    COR_MENU_HOVER_TEXTO,

    COR_MENU_ITEM,

    COR_MENU_ITEM_HOVER,

    COR_TOOLBAR_TERM_BG,

    COR_BTN_RUN_BG,

    COR_BTN_RUN_HOVER,

    ATALHO_NOVO_PROJETO,

    ATALHO_ABRIR_PROJETO,

    ATALHO_ABRIR_ARQUIVO,

    ATALHO_SALVAR,

    ATALHO_EXECUTAR,

    ATALHO_TAREFAS_PROJETO,

    ATALHO_TAREFAS_GLOBAIS,

    ATALHO_EDITAR_TEMA,

    ATALHO_EDITAR_ATALHOS,

    ATALHO_EDITOR_CONFIG,

    ATALHO_AUTOCOMPLETE,

    PASTA_PROJETOS,

    PASTA_APPDATA,

    ARQUIVO_CONFIG,

    ARQUIVO_ATALHOS,

    ARQUIVO_TEMA,

    COR_SUCESSO,

    COR_INFO,

    COR_AVISO,

    COR_CINZA_TEXTO,

    BORDA_CONTORNO_UI,

)

from ..barra_aba_topo import BarraTitulo
from ..barra_lateral_direita import BarraLateralDireita



class MixinAtalhos:
    """atalhos de edição/navegação do editor.

    Mixin combinado em MainWindow — depende dos atributos criados por
    MainWindowBase.__init__/_montar_ui (self.tabs, self.painel_arquivos, etc.)."""

    def _filetree_contexto(self):
        painel = getattr(self, "painel_arquivos", None)
        if painel is None:
            return None, None, None
        try:
            indice = painel._tree.currentIndex()
            caminho = (
                painel._model.filePath(painel._proxy.mapToSource(indice))
                if indice.isValid()
                else ""
            )
        except (AttributeError, RuntimeError):
            caminho = ""
        if caminho:
            import os
            pasta = (
                os.path.dirname(caminho)
                if os.path.isfile(caminho)
                else caminho
            )
        else:
            pasta = getattr(painel, "_caminho_atual", None)
        return painel, caminho, pasta

    def filetree_novo_arquivo(self):
        painel, _, pasta = self._filetree_contexto()
        if painel is not None and pasta:
            painel._criar_arquivo(pasta)

    def filetree_nova_pasta(self):
        painel, _, pasta = self._filetree_contexto()
        if painel is not None and pasta:
            painel._criar_pasta(pasta)

    def filetree_renomear(self):
        painel, caminho, _ = self._filetree_contexto()
        if painel is not None and caminho:
            painel._renomear(caminho)

    def filetree_copiar(self):
        painel, caminho, _ = self._filetree_contexto()
        if painel is not None and caminho:
            painel._copiar(caminho)

    def filetree_recortar(self):
        painel, caminho, _ = self._filetree_contexto()
        if painel is not None and caminho:
            painel._recortar(caminho)

    def filetree_colar(self):
        painel, _, _ = self._filetree_contexto()
        if painel is not None:
            painel._colar()

    def filetree_apagar(self):
        painel, _, _ = self._filetree_contexto()
        if painel is not None:
            painel._apagar_selecionados()

    def filetree_desfazer(self):
        painel, _, _ = self._filetree_contexto()
        if painel is not None:
            painel._desfazer()

    def filetree_abrir(self):
        painel, caminho, _ = self._filetree_contexto()
        if painel is None or not caminho:
            return
        import os
        if os.path.isfile(caminho):
            painel._notificar_arquivo_aberto(caminho)
        elif os.path.isdir(caminho):
            indice = painel._tree.currentIndex()
            if painel._tree.isExpanded(indice):
                painel._tree.collapse(indice)
            else:
                painel._tree.expand(indice)

    def filetree_abrir_previa(self):
        painel, caminho, _ = self._filetree_contexto()
        if painel is not None and caminho:
            import os
            if os.path.isfile(caminho):
                painel.arquivo_clicado_simples.emit(caminho)

    def desfazer(self):
        e = self.tabs.get_current_editor()

        if e:
            e.undo()

    def refazer(self):
        e = self.tabs.get_current_editor()

        if e:
            e.redo()

    def selecionar_tudo(self):
        e = self.tabs.get_current_editor()

        if e:
            e.selectAll()

    def recortar(self):
        e = self.tabs.get_current_editor()

        if e:
            e.cut()

    def copiar(self):
        e = self.tabs.get_current_editor()

        if e:
            e.copy()

    def colar(self):
        e = self.tabs.get_current_editor()

        if e:
            e.paste()

    # ══════════════════════════════════════════════════════════════════

    # Navegação

    # ══════════════════════════════════════════════════════════════════

    def ir_para_linha_dialogo(self):
        editor = self.tabs.get_current_editor()

        if not editor:
            return

        total = editor.document().blockCount()

        linha, ok = QInputDialog.getInt(

            self,

            "Ir para Linha",

            f"Número da linha (1 – {total}):",

            editor.textCursor().blockNumber() + 1,

            1,

            total,

        )

        if ok:
            editor.ir_para_linha(linha)

            editor.setFocus()

    def ir_para_inicio(self):
        e = self.tabs.get_current_editor()

        if not e:
            return

        c = e.textCursor()

        c.movePosition(QTextCursor.Start)

        e.setTextCursor(c)

        e.ensureCursorVisible()

    def ir_para_fim(self):
        e = self.tabs.get_current_editor()

        if not e:
            return

        c = e.textCursor()

        c.movePosition(QTextCursor.End)

        e.setTextCursor(c)

        e.ensureCursorVisible()

    def ir_para_definicao(self):
        e = self.tabs.get_current_editor()

        if e:
            e._ir_definicao.ir_para_definicao()

    def voltar_definicao(self):
        e = self.tabs.get_current_editor()

        if e:
            e._ir_definicao.voltar()

    def nova_linha_abaixo(self):
        e = self.tabs.get_current_editor()

        if not e:
            return

        cursor = e.textCursor()

        cursor.movePosition(QTextCursor.EndOfBlock)

        cursor.insertText("\n")

        e.setTextCursor(cursor)

        e.setFocus()

    def aumentar_fonte(self):
        e = self.tabs.get_current_editor()

        if e:
            e.aumentar_fonte()

    def diminuir_fonte(self):
        e = self.tabs.get_current_editor()

        if e:
            e.diminuir_fonte()

    def resetar_fonte(self):
        e = self.tabs.get_current_editor()

        if e:
            e.resetar_fonte()

    # ══════════════════════════════════════════════════════════════════

    # Manipulação de linhas

    # ══════════════════════════════════════════════════════════════════

    def mover_linha_cima(self):
        e = self.tabs.get_current_editor()

        if e:
            e.mover_linha_cima()

    def mover_linha_baixo(self):
        e = self.tabs.get_current_editor()

        if e:
            e.mover_linha_baixo()

    def comentar_linha(self):
        e = self.tabs.get_current_editor()

        if e:
            e.comentar_linha()

    def deletar_linha(self):
        e = self.tabs.get_current_editor()

        if e:
            e.deletar_linha()

    def duplicar_linha(self):
        e = self.tabs.get_current_editor()

        if e:
            e.duplicar_linha()

    def centralizar_linha_cursor(self):
        e = self.tabs.get_current_editor()

        if e:
            e.centralizar_linha_cursor()

    # ══════════════════════════════════════════════════════════════════

    # Múltiplos cursores

    # ══════════════════════════════════════════════════════════════════

    def adicionar_cursor_acima(self):
        e = self.tabs.get_current_editor()

        if e:
            e.adicionar_cursor_acima()

    def adicionar_cursor_abaixo(self):
        e = self.tabs.get_current_editor()

        if e:
            e.adicionar_cursor_abaixo()

    def selecionar_todas_ocorrencias(self):
        e = self.tabs.get_current_editor()

        if e:
            e.selecionar_todas_ocorrencias()

    def selecionar_proxima_ocorrencia(self):
        e = self.tabs.get_current_editor()

        if e:
            e.selecionar_proxima_ocorrencia()

    # ══════════════════════════════════════════════════════════════════

    # Dobramento

    # ══════════════════════════════════════════════════════════════════

    def recolher_bloco(self):
        e = self.tabs.get_current_editor()

        if e:
            e.recolher_bloco()

    def expandir_bloco(self):
        e = self.tabs.get_current_editor()

        if e:
            e.expandir_bloco()

    def recolher_tudo(self):
        e = self.tabs.get_current_editor()

        if e:
            e.recolher_tudo()

    def expandir_tudo(self):
        e = self.tabs.get_current_editor()

        if e:
            e.expandir_tudo()

    def formatar_codigo_nucleo(self):
        """Executa o formatador do editor ou informa quando não há suporte."""
        editor = self._editor_focado() or self.tabs.get_current_editor()
        if editor is None:
            self.statusBar().showMessage(
                "Não há editor ativo para formatar.", 5000
            )
            return

        for nome in ("formatar_documento", "formatar_codigo", "format_document"):
            formatar = getattr(editor, nome, None)
            if callable(formatar):
                formatar()
                return
        self.statusBar().showMessage(
            "Formatador indisponível para o editor atual.", 5000
        )

    # ══════════════════════════════════════════════════════════════════

    # Terminal

    # ══════════════════════════════════════════════════════════════════

    # ⚠️  função grande (89 linhas)

    def alternar_outline(self):
        """Ctrl+Shift+O — Abre/fecha o outline do editor com foco atual.

        Usa _editor_focado() em vez de self.tabs.get_current_editor() para
        funcionar corretamente também nos painéis secundários criados por
        split — antes, o atalho sempre agia sobre o painel principal.
        """

        editor = self._editor_focado()

        if editor and hasattr(editor, "toggle_outline"):
            editor.toggle_outline()
            # Foca a arvore do outline ao abrir (setas funcionam)
            if (getattr(editor, "_largura_outline", 0) > 0
                    and hasattr(editor, "_outline")
                    and hasattr(editor._outline, "_arvore")):
                QTimer.singleShot(50, editor._outline._arvore.setFocus)

    def alternar_editor(self):
        """Ctrl+Shift+E — Foca o editor para continuar digitando."""
        editor = self._editor_focado() or self.tabs.get_current_editor()
        if editor:
            editor.setFocus()

    # DEPOIS
