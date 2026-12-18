# 📁 _NUCLEO_/APP/editor_empty_state.py
"""Widgets leves para a tela exibida quando não há abas de editor abertas."""

from __future__ import annotations

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from COMPARTILHADO_.UTILITARIOS.icones import icone_tema
from CONFIGURA_ import CHAVE_PIX_APOIO, IMAGEM_LOGO, IMAGEM_PIX
from CONFIGURA_.gerenciador_tema import tema_global
from _NUCLEO_.APP.editor_empty_state_logic import (
    AtalhosDinamicos,
    atualizar_pagina_editor,
)


_ACOES_PRINCIPAIS = (
    (
        "ide::JanelaInicial",
        "Janela inicial",
        "mdi.home-outline",
        "abrir_janela_inicial",
    ),
    (
        "ide::AlternarPainelArquivos",
        "Explorador de arquivos",
        "mdi.folder-outline",
        "alternar_painel_arquivos",
    ),
    (
        "terminal::AlternarVisibilidade",
        "Terminal",
        "mdi.console",
        "alternar_terminal",
    ),
    (
        "ide::AlternarPainelGit",
        "Git / GitHub",
        "mdi.source-branch",
        "alternar_painel_git",
    ),
    (
        "ide::AlternarPainelIA",
        "Painel de IA",
        "mdi.robot-outline",
        "alternar_painel_ia",
    ),
    (
        "ide::AlternarEditor",
        "Editor",
        "mdi.code-braces",
        "alternar_editor",
    ),
    (
        "outline::AlternarFoco",
        "Outline",
        "mdi.file-document-outline",
        "alternar_outline",
    ),
    (
        "navegador::AbrirNavegador",
        "Navegador",
        "mdi.web",
        "abrir_navegador",
    ),
    (
        "busca::AbrirBarra",
        "Busca",
        "mdi.magnify",
        "abrir_busca",
    ),
)

_ACOES_CONFIGURACAO = (
    (
        "ide::AbrirTarefasDoProjeto",
        "Tarefas do projeto",
        "mdi.format-list-checks",
        "abrir_tarefas_projeto",
    ),
    (
        "ide::AbrirTarefasGlobais",
        "Tarefas globais",
        "mdi.format-list-bulleted",
        "abrir_tarefas",
    ),
    (
        "ide::AbrirArquivoConfiguracoes",
        "Tema da interface",
        "mdi.palette-outline",
        "abrir_arquivo_configuracoes",
    ),
    (
        "ide::AbrirArquivoAtalhos",
        "Atalhos",
        "mdi.keyboard-outline",
        "abrir_arquivo_atalhos",
    ),
    (
        "ide::AbrirEditorConfig",
        "Configurar editor",
        "mdi.code-braces",
        "abrir_configurar",
    ),
    (
        "ide::AbrirAutoComplete",
        "Autocompletar",
        "mdi.text-box-search-outline",
        "abrir_autocomplete",
    ),
    (
        "ide::AbrirConfiguracoesSAC",
        "SAC",
        "mdi.hexagon-outline",
        "abrir_configuracoes_sac",
    ),
    (
        "ide::AbrirExecutores",
        "Executores",
        "mdi.play-box-multiple-outline",
        "abrir_executores",
    ),
    (
        "ide::AbrirArquivoExecutavel",
        "Executável",
        "mdi.package-variant-closed",
        "abrir_executavel_config",
    ),
)


_ATALHOS_EDITOR_NATIVOS = (
    ("Salvar", "Ctrl+S"),
    ("Desfazer", "Ctrl+Z"),
    ("Início / fim", "Ctrl+Home / Ctrl+End"),
    ("Comentário", "Ctrl+/"),
    ("Ir para definição", "F12"),
    ("Voltar definição", "Alt+←"),
    ("Mover linha", "Alt+↑ / Alt+↓"),
    ("Múltiplos cursores", "Ctrl+Alt+↑ / Ctrl+Alt+↓"),
    ("Dobrar / expandir", "Ctrl+- / Ctrl++"),
    ("Recolher / expandir tudo", "Ctrl+Alt+- / Ctrl+Alt++"),
    ("Zoom pelo mouse", "Ctrl+roda"),
    ("Navegar entre abas", "Ctrl+Tab"),
)


class _LinhaAtalhoNativo(QFrame):
    def __init__(self, rotulo: str, sequencia: str, parent=None):
        super().__init__(parent)
        self.setObjectName("emptyNativeRow")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 5, 12, 5)
        layout.setSpacing(8)

        nome = QLabel(rotulo)
        nome.setObjectName("emptyActionLabel")
        nome.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(nome, 1)

        for indice, parte in enumerate(sequencia.split(" / ")):
            if indice:
                separador = QLabel("/")
                separador.setObjectName("emptyShortcutSeparator")
                separador.setAttribute(
                    Qt.WidgetAttribute.WA_TransparentForMouseEvents
                )
                layout.addWidget(separador)
            badge = QLabel(parte)
            badge.setObjectName("emptyShortcutBadge")
            badge.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            layout.addWidget(badge)


class _LinhaAtalho(QFrame):
    def __init__(self, janela, acao_id: str, rotulo: str, nome_icone: str,
                 metodo: str, parent=None):
        super().__init__(parent)
        self._janela = janela
        self._acao_id = acao_id
        self._metodo = metodo
        self.setObjectName("emptyAction")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(rotulo)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 5, 12, 5)
        layout.setSpacing(10)

        self._icone = QLabel()
        self._icone.setObjectName("emptyActionIcon")
        self._icone.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._nome_icone = nome_icone
        self._icone.setFixedSize(20, 20)
        layout.addWidget(self._icone)

        self._rotulo = QLabel(rotulo)
        self._rotulo.setObjectName("emptyActionLabel")
        self._rotulo.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(self._rotulo, 1)

        self._atalhos_layout = QHBoxLayout()
        self._atalhos_layout.setContentsMargins(0, 0, 0, 0)
        self._atalhos_layout.setSpacing(4)
        layout.addLayout(self._atalhos_layout)

    def definir_atalhos(self, sequencias: tuple[str, ...]) -> None:
        while self._atalhos_layout.count():
            item = self._atalhos_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        if not sequencias:
            self._adicionar_badge("—")
            return

        for indice, sequencia in enumerate(sequencias):
            if indice:
                separador = QLabel("/")
                separador.setObjectName("emptyShortcutSeparator")
                separador.setAttribute(
                    Qt.WidgetAttribute.WA_TransparentForMouseEvents
                )
                self._atalhos_layout.addWidget(separador)
            partes = [parte.strip() for parte in sequencia.split("+") if parte.strip()]
            for parte_indice, parte in enumerate(partes):
                if parte_indice:
                    separador = QLabel("+")
                    separador.setObjectName("emptyShortcutSeparator")
                    separador.setAttribute(
                        Qt.WidgetAttribute.WA_TransparentForMouseEvents
                    )
                    self._atalhos_layout.addWidget(separador)
                self._adicionar_badge(parte)

    def _adicionar_badge(self, texto: str) -> None:
        badge = QLabel(texto)
        badge.setObjectName("emptyShortcutBadge")
        badge.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._atalhos_layout.addWidget(badge)

    def atualizar_tema(self, cor_icone: str) -> None:
        icone = icone_tema(self._nome_icone, color=cor_icone, scale_factor=1.0)
        self._icone.setPixmap(icone.pixmap(QSize(18, 18)))

    def _disparar_acao(self) -> None:
        metodo = getattr(self._janela, self._metodo, None)
        if callable(metodo):
            metodo()
            return
        from LOG_.log import log

        log.erro(
            "editor_empty_state.py",
            "_disparar_acao",
            f"Ação '{self._acao_id}' sem handler '{self._metodo}'.",
        )

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._disparar_acao()
            event.accept()
            return
        super().mousePressEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self._disparar_acao()
            event.accept()
            return
        super().keyPressEvent(event)


class EditorEmptyState(QWidget):
    def __init__(self, janela, parent=None):
        super().__init__(parent)
        self._janela = janela
        self._atalhos_dinamicos = None
        self.setObjectName("editorEmptyState")

        # O conteúdo fica dentro de uma área rolável: quando o terminal sobe e
        # reduz a altura do editor, os widgets mantêm o tamanho natural e
        # aparece rolagem em vez de serem espremidos/cortados.
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self._scroll = QScrollArea(self)
        self._scroll.setObjectName("emptyScroll")
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self._scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        # Seletor só na própria área de rolagem: a regra sem seletor valia
        # para os filhos e apagava fundo/borda/hover dos botões.
        self._scroll.setStyleSheet(
            "QScrollArea#emptyScroll { background: transparent; border: none; }"
        )
        self._scroll.viewport().setAutoFillBackground(False)
        outer.addWidget(self._scroll)

        container = QWidget(self._scroll)
        container.setObjectName("emptyScrollContent")
        container.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        layout = QVBoxLayout(container)
        layout.setContentsMargins(24, 18, 24, 12)
        layout.setSpacing(12)
        layout.addStretch(1)

        conteudo = QWidget(container)
        conteudo.setObjectName("emptyContent")
        conteudo.setMaximumWidth(820)
        conteudo_layout = QVBoxLayout(conteudo)
        conteudo_layout.setContentsMargins(0, 0, 0, 0)
        conteudo_layout.setSpacing(8)

        self._logo = QLabel()
        self._logo.setObjectName("emptyLogo")
        self._logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._logo.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        pixmap = QPixmap(IMAGEM_LOGO)
        if not pixmap.isNull():
            self._logo.setPixmap(
                pixmap.scaled(
                    QSize(215, 165),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        opacidade = QGraphicsOpacityEffect(self._logo)
        opacidade.setOpacity(0.55)
        self._logo.setGraphicsEffect(opacidade)
        conteudo_layout.addSpacing(6)
        conteudo_layout.addWidget(self._logo)

        cabecalho = QLabel("hen IDE")
        cabecalho.setObjectName("emptyHeader")
        cabecalho.setAlignment(Qt.AlignmentFlag.AlignCenter)
        conteudo_layout.addWidget(cabecalho)

        titulo = QLabel("Abra um arquivo ou escolha uma ação")
        titulo.setObjectName("emptyTitle")
        titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        conteudo_layout.addWidget(titulo)

        aviso = QWidget(conteudo)
        aviso_layout = QHBoxLayout(aviso)
        aviso_layout.setContentsMargins(0, 0, 0, 6)
        aviso_layout.setSpacing(6)
        aviso_layout.addStretch(1)
        aviso_texto = QLabel(
            "Os atalhos nativos do editor não podem ser editados. "
            "Para ver ou editar os atalhos, use"
        )
        aviso_texto.setObjectName("emptyNativeNotice")
        aviso_layout.addWidget(aviso_texto)
        self._botao_atalhos = QPushButton("Ctrl+4")
        self._botao_atalhos.setObjectName("emptyShortcutLink")
        self._botao_atalhos.setCursor(Qt.CursorShape.PointingHandCursor)
        self._botao_atalhos.clicked.connect(self._abrir_atalhos)
        aviso_layout.addWidget(self._botao_atalhos)
        aviso_layout.addStretch(1)
        conteudo_layout.addWidget(aviso)

        self._linhas = {}
        colunas = QHBoxLayout()
        colunas.setContentsMargins(0, 0, 0, 0)
        colunas.setSpacing(12)
        coluna_paineis = QWidget(conteudo)
        layout_paineis = QVBoxLayout(coluna_paineis)
        layout_paineis.setContentsMargins(0, 0, 0, 0)
        layout_paineis.setSpacing(5)
        titulo_paineis = QLabel("Painéis")
        titulo_paineis.setObjectName("emptyShortcutColumnTitle")
        layout_paineis.addWidget(titulo_paineis)
        for acao_id, rotulo, nome_icone, metodo in _ACOES_PRINCIPAIS:
            linha = _LinhaAtalho(
                janela, acao_id, rotulo, nome_icone, metodo, coluna_paineis
            )
            self._linhas[acao_id] = linha
            layout_paineis.addWidget(linha)
        layout_paineis.addStretch(1)
        colunas.addWidget(coluna_paineis, 1)

        coluna_editor = QWidget(conteudo)
        layout_editor = QVBoxLayout(coluna_editor)
        layout_editor.setContentsMargins(0, 0, 0, 0)
        layout_editor.setSpacing(5)
        titulo_editor = QLabel("Editor")
        titulo_editor.setObjectName("emptyShortcutColumnTitle")
        layout_editor.addWidget(titulo_editor)
        for rotulo, sequencia in _ATALHOS_EDITOR_NATIVOS:
            layout_editor.addWidget(
                _LinhaAtalhoNativo(rotulo, sequencia, coluna_editor)
            )
        layout_editor.addStretch(1)
        colunas.addWidget(coluna_editor, 1)

        coluna_config = QWidget(conteudo)
        layout_config = QVBoxLayout(coluna_config)
        layout_config.setContentsMargins(0, 0, 0, 0)
        layout_config.setSpacing(5)
        titulo_config = QLabel("Configurações")
        titulo_config.setObjectName("emptyShortcutColumnTitle")
        layout_config.addWidget(titulo_config)
        for acao_id, rotulo, nome_icone, metodo in _ACOES_CONFIGURACAO:
            linha = _LinhaAtalho(
                janela, acao_id, rotulo, nome_icone, metodo, coluna_config
            )
            self._linhas[acao_id] = linha
            layout_config.addWidget(linha)
        layout_config.addStretch(1)
        colunas.addWidget(coluna_config, 1)

        conteudo_layout.addLayout(colunas)
        conteudo_layout.addSpacing(4)
        conteudo_layout.addWidget(
            self._montar_rodape(), 0, Qt.AlignmentFlag.AlignRight
        )
        layout.addWidget(conteudo, 0, Qt.AlignmentFlag.AlignHCenter)

        layout.addStretch(1)
        self._scroll.setWidget(container)
        self.atualizar_tema()
        self.atualizar_atalhos()

    def _abrir_atalhos(self) -> None:
        metodo = getattr(self._janela, "abrir_arquivo_atalhos", None)
        if callable(metodo):
            metodo()

    def _montar_rodape(self) -> QWidget:
        rodape = QFrame(self)
        rodape.setObjectName("emptySupport")
        rodape.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        rodape.setMinimumWidth(265)
        rodape.setMaximumWidth(300)
        layout = QHBoxLayout(rodape)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(14)

        self._qr_pix = QLabel()
        self._qr_pix.setObjectName("emptyPixQr")
        self._qr_pix.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pixmap = QPixmap(IMAGEM_PIX)
        if not pixmap.isNull():
            self._qr_pix.setPixmap(
                pixmap.scaled(
                    QSize(72, 72),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        layout.addWidget(self._qr_pix)

        texto = QVBoxLayout()
        texto.setContentsMargins(0, 0, 0, 0)
        texto.setSpacing(3)
        chamada = QLabel("Apoie a hen IDE")
        chamada.setObjectName("emptySupportTitle")
        chave = QLabel(f"Pix  {CHAVE_PIX_APOIO}")
        chave.setObjectName("emptyPixKey")
        texto.addWidget(chamada)
        texto.addWidget(chave)
        layout.addLayout(texto, 1)

        copiar = QPushButton("Copiar")
        copiar.setObjectName("emptyCopyPix")
        copiar.setCursor(Qt.CursorShape.PointingHandCursor)
        copiar.clicked.connect(self._copiar_chave_pix)
        layout.addWidget(copiar)
        return rodape

    def _copiar_chave_pix(self) -> None:
        QApplication.clipboard().setText(CHAVE_PIX_APOIO)
        self._janela.statusBar().showMessage("Chave Pix copiada.", 2500)

    def definir_gerenciador_atalhos(self, gerenciador) -> None:
        if (
            self._atalhos_dinamicos is not None
            and self._atalhos_dinamicos.gerenciador is gerenciador
        ):
            self._atalhos_dinamicos.recarregar()
            return
        self._atalhos_dinamicos = AtalhosDinamicos(
            gerenciador,
            tuple(self._linhas),
            self._aplicar_atalhos,
        )

    def atualizar_atalhos(self, *_args) -> None:
        if self._atalhos_dinamicos is None:
            self._aplicar_atalhos({acao: () for acao in self._linhas})
            return
        self._atalhos_dinamicos.recarregar()

    def _aplicar_atalhos(self, atalhos: dict[str, tuple[str, ...]]) -> None:
        for acao_id, linha in self._linhas.items():
            linha.definir_atalhos(atalhos[acao_id])

    def atualizar_tema(self, *_args) -> None:
        tema = tema_global()
        cores = {
            "fundo": tema.cor("interface.fundo_painel_central", "#0A1210"),
            "texto": tema.cor("interface.texto"),
            "texto_fraco": tema.cor("interface.texto_fraco"),
            "borda": tema.cor("interface.borda"),
            "destaque": tema.cor("interface.destaque"),
            "hover": tema.cor("interface.fundo_item_hover"),
            "icone": tema.cor("interface.icone"),
            "botao_fundo": tema.cor(
                "interface.botao_padrao_fundo",
                tema.cor("interface.fundo_item_hover"),
            ),
            "botao_texto": tema.cor(
                "interface.botao_padrao_texto",
                tema.cor("interface.texto"),
            ),
        }
        self.setStyleSheet(
            f"""
            QWidget#editorEmptyState {{
                background-color: {cores['fundo']};
                color: {cores['texto']};
            }}
            QLabel#emptyHeader {{
                color: {cores['texto']};
                font-size: 18px;
                font-weight: bold;
                letter-spacing: 2px;
                padding-top: 2px;
            }}
            QLabel#emptyTitle {{
                color: {cores['texto_fraco']};
                font-size: 13px;
                padding-bottom: 2px;
            }}
            QLabel#emptyNativeNotice {{
                color: {cores['texto_fraco']};
                font-size: 11px;
            }}
            QPushButton#emptyShortcutLink {{
                color: {cores['texto']};
                background-color: {cores['botao_fundo']};
                border: 1px solid {cores['borda']};
                border-radius: 4px;
                padding: 2px 6px;
                font-size: 10px;
            }}
            QPushButton#emptyShortcutLink:hover {{
                background-color: {cores['hover']};
                border-color: {cores['destaque']};
            }}
            QLabel#emptyShortcutColumnTitle {{
                color: {cores['texto_fraco']};
                font-size: 11px;
                font-weight: bold;
                letter-spacing: 1px;
                padding: 4px 6px;
            }}
            QFrame#emptyAction {{
                background-color: {cores['fundo']};
                border: 1px solid {cores['borda']};
                border-radius: 6px;
            }}
            QFrame#emptyAction:hover, QFrame#emptyAction:focus {{
                background-color: {cores['hover']};
                border-color: {cores['destaque']};
            }}
            QFrame#emptyNativeRow {{
                background-color: transparent;
                border: none;
                border-bottom: 1px solid {cores['hover']};
            }}
            QLabel#emptyActionLabel {{
                color: {cores['texto']};
                font-size: 12px;
            }}
            QLabel#emptyShortcutBadge {{
                color: {cores['texto_fraco']};
                background-color: {cores['botao_fundo']};
                border: 1px solid {cores['borda']};
                border-radius: 4px;
                padding: 2px 5px;
                font-size: 10px;
            }}
            QLabel#emptyShortcutSeparator {{
                color: {cores['texto_fraco']};
                font-size: 10px;
            }}
            QFrame#emptySupport {{
                background-color: {cores['fundo']};
                border: 1px solid {cores['borda']};
                border-radius: 6px;
            }}
            QLabel#emptySupportTitle {{
                color: {cores['texto']};
                font-size: 13px;
                font-weight: bold;
            }}
            QLabel#emptyPixKey {{
                color: {cores['texto_fraco']};
                font-size: 11px;
            }}
            QLabel#emptyPixQr {{
                border: 1px solid {cores['borda']};
                border-radius: 4px;
            }}
            QPushButton#emptyCopyPix {{
                color: {cores['botao_texto']};
                background-color: {cores['botao_fundo']};
                border: 1px solid {cores['borda']};
                border-radius: 4px;
                padding: 5px 9px;
            }}
            QPushButton#emptyCopyPix:hover {{
                background-color: {cores['hover']};
                border-color: {cores['destaque']};
            }}
            """
        )
        for linha in self._linhas.values():
            linha.atualizar_tema(cores["icone"])


class EditorArea(QStackedWidget):
    def __init__(self, tabs, empty_state: EditorEmptyState, parent=None):
        super().__init__(parent)
        self._tabs = tabs
        self._empty_state = empty_state
        self.addWidget(tabs)
        self.addWidget(empty_state)
        tabs.currentChanged.connect(lambda *_: self.atualizar_estado())
        tabs.aba_adicionada.connect(lambda *_: self.atualizar_estado())
        tabs.aba_fechada.connect(lambda *_: self.atualizar_estado())
        self.atualizar_estado()

    # Altura mínima da tela vazia no splitter: impede que o terminal suba e
    # esprema/corte os widgets. O restante do conteúdo rola dentro da página.
    _MIN_ALTURA_VAZIO = 260

    def minimumSizeHint(self) -> QSize:
        # O QStackedWidget soma o mínimo de todas as páginas, inclusive a tela
        # vazia escondida. Essa tela é alta e espremia o terminal no splitter.
        atual = self.currentWidget()
        if atual is self._empty_state:
            return QSize(0, self._MIN_ALTURA_VAZIO)
        if atual is None:
            return QSize(0, 0)
        return atual.minimumSizeHint()

    def sizeHint(self) -> QSize:
        atual = self.currentWidget()
        if atual is self._empty_state:
            return QSize(0, self._MIN_ALTURA_VAZIO)
        if atual is None:
            return QSize(0, 0)
        return atual.sizeHint()

    def atualizar_estado(self) -> None:
        atualizar_pagina_editor(self, self._tabs, self._empty_state)
        self.updateGeometry()
