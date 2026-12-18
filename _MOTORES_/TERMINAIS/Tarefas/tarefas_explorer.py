# 📁 _MOTORES_/TERMINAIS/Tarefas/tarefas_explorer.py
"""
TarefasExplorer — painel visual para edição de tarefas F2-F10.

Cada tarefa é uma árvore expansível no estilo da Árvore de Arquivos
(FileTree): setas desenhadas, linhas de guia e abertura animada.

  ▼ F2   [nome da tarefa]                    [▶] [✕]   ← raiz da tarefa
    ├─▼ O que essa tecla vai fazer?
    │   ├─▸ Executar um comando
    │   ├─▼ Executar um arquivo Python (.py)
    │   │   └─ Arquivo / Argumentos / dica
    │   ├─▸ Executar um arquivo PowerShell (.ps1)
    │   └─▸ Abrir uma pasta
    ├─▼ Diretório
    │   └─ $PROJETO / dica
    ├─▼ Descrição
    │   └─ campo de texto
    └─▼ Opções
        └─ [□ Mostrar terminal] [□ Pausar ao terminar]

Tipos de ação disponíveis:
  "Executar comando"     → campo "Comando" livre
  "Executar Python"      → campo "Arquivo .py" + "Argumentos"
  "Script PowerShell"    → campo "Arquivo .ps1"
  "Abrir pasta"          → campo "Caminho da pasta"

JSON gerado por tarefa:
  {
    "atalho":          "f3",
    "nome":            "▶ Executar",
    "tipo":            "comando",
    "comando":         "python $ARQUIVO",
    "arquivo":         "",
    "argumentos":      "",
    "diretorio":       "$PROJETO",
    "descricao":       "",
    "mostrar_terminal": true,
    "pausar":          false
  }
"""

from __future__ import annotations
import json
import os
import re
import subprocess
from PySide6.QtCore import Qt, QSize, Signal, QRectF
from PySide6.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QScrollArea, QSizePolicy,
    QVBoxLayout, QWidget,
)

from CONFIGURA_ import PASTA_TAREFAS, TAREFAS_FKEYS
from CONFIGURA_.gerenciador_tema import tema_global
from LOG_.log import log
from COMPARTILHADO_.UTILITARIOS.icones import icone_tema
from COMPARTILHADO_.UTILITARIOS.arvore_visual import NoArvore
from _NUCLEO_.contratos import CapabilityUnavailable
from COMPARTILHADO_.ajuda import criar_botao_ajuda
from COMPARTILHADO_.ajuda.conteudos import tarefas as _ajuda_tarefas
_ARQ = "tarefas_explorer.py"

_TIPOS_ACAO = [
    ("— Escolha o tipo de ação —",     ""),
    ("Executar um comando",            "comando"),
    ("Executar um arquivo Python (.py)",      "python"),
    ("Executar um arquivo PowerShell (.ps1)", "powershell"),
    ("Abrir uma pasta",                "pasta"),
]
_TIPOS_CHAVE = [t[1] for t in _TIPOS_ACAO]
_TIPOS_LABEL = {chave: label for label, chave in _TIPOS_ACAO if chave}

_FKEYS_EXIB = [k.upper() for k in TAREFAS_FKEYS]  # ["F2","F3",...,"F10"]


def _paleta() -> dict:
    """Cores do painel — mesma paleta da Árvore de Arquivos (painel_arquivos)."""
    t = tema_global()
    return {
        "fundo":      t.cor("painel_arquivos.fundo", t.cor("editor.fundo", "#0a0a0a")),
        "fundo_meio": t.cor("painel_arquivos.fundo_grad_meio", ""),
        "fundo_fim":  t.cor("painel_arquivos.fundo_grad_fim", ""),
        "texto":      t.cor("painel_arquivos.texto", "#e0e0e0"),
        "fraco":      t.cor("painel_arquivos.texto_fraco", "#888888"),
        "destaque":   t.cor("painel_arquivos.cabecalho_texto",
                            t.cor("painel_arquivos.texto_destaque", "#4a90d9")),
        "borda":      t.cor("painel_arquivos.item_selecionado", "#264f78"),
        "hover":      t.cor("painel_arquivos.item_hover",
                            t.cor("interface.fundo_item_hover", "#1a1a2e")),
        "selecionado": t.cor("painel_arquivos.item_selecionado", "#264f78"),
        "input":      t.cor("interface.inputs", t.cor("editor.fundo", "#0a0a0a")),
        "calha":      t.cor("editor.fundo_calha", "#020202"),
    }


# ─────────────────────────────────────────────────────────────────────────────
class _LinhaGalho(QWidget):
    """Linha clicável de um galho — mesmo visual de item da Árvore de Arquivos."""

    clicada = Signal()

    def __init__(self, texto: str, destaque: bool = False, parent=None):
        super().__init__(parent)
        self._texto = texto
        self._destaque = bool(destaque)
        self._selecionado = False
        self._hover = False
        self.setFixedHeight(26)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

    def definir_selecionado(self, selecionado: bool) -> None:
        selecionado = bool(selecionado)
        if selecionado != self._selecionado:
            self._selecionado = selecionado
            self.update()

    def enterEvent(self, event):
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicada.emit()
            event.accept()
            return
        super().mousePressEvent(event)

    def paintEvent(self, event):
        p = _paleta()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        caixa = self.rect().adjusted(0, 1, -2, -1)

        if self._selecionado:
            fundo = QColor(p["selecionado"])
            fundo.setAlpha(100)
            borda = QColor(p["destaque"])
            borda.setAlpha(105)
            painter.setBrush(fundo)
            painter.setPen(QPen(borda, 1))
            painter.drawRoundedRect(caixa, 6, 6)
            indicador = QRectF(caixa.left() + 1, caixa.top() + 4, 3,
                               max(8, caixa.height() - 8))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(p["destaque"]))
            painter.drawRoundedRect(indicador, 1.5, 1.5)
        elif self._hover:
            fundo = QColor(p["hover"])
            fundo.setAlpha(90)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(fundo)
            painter.drawRoundedRect(caixa, 6, 6)

        fonte = QFont(self.font())
        fonte.setPixelSize(11)
        fonte.setBold(self._destaque or self._selecionado)
        painter.setFont(fonte)
        if self._selecionado:
            cor = p["texto"]
        elif self._destaque:
            cor = p["destaque"]
        else:
            cor = p["texto"] if self._hover else p["fraco"]
        painter.setPen(QColor(cor))
        painter.drawText(
            caixa.adjusted(8, 0, -6, 0),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            self._texto,
        )
        painter.end()


# ─────────────────────────────────────────────────────────────────────────────
class _CardTarefa(QWidget):
    """
    Card individual de uma tarefa — árvore expansível (padrão FileTree).
    """

    def __init__(self, dados: dict, idx: int, parent=None):
        super().__init__(parent)
        self._dados  = dados
        self._idx    = idx
        self._construir()
        self._aplicar_dados(dados)

    # ── Construção ────────────────────────────────────────────────────────

    def _construir(self):
        p      = _paleta()
        borda  = p["borda"]
        texto  = p["texto"]
        inp    = p["input"]

        self.setSizePolicy(QSizePolicy.Policy.Expanding,
                           QSizePolicy.Policy.Maximum)

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)

        # ── Raiz da árvore: cabeçalho da tarefa ───────────────────────────
        self._raiz = NoArvore(0, eh_ultimo=False, parent=self)
        raiz.addWidget(self._raiz)

        self._cab = QWidget()
        self._cab.setStyleSheet("background: transparent; border: none;")
        self._cab.setMinimumHeight(34)
        lay_cab = QHBoxLayout(self._cab)
        lay_cab.setContentsMargins(4, 3, 4, 3)
        lay_cab.setSpacing(6)

        # ComboBox atalho
        self._cb_atalho = QComboBox()
        self._cb_atalho.addItems(_FKEYS_EXIB)
        self._cb_atalho.setFixedWidth(54)
        self._cb_atalho.setFixedHeight(24)
        self._cb_atalho.setStyleSheet(self._estilo_combo(p["destaque"], borda, inp))
        lay_cab.addWidget(self._cb_atalho)

        # Nome
        self._ed_nome = QLineEdit()
        self._ed_nome.setPlaceholderText("Nome da tarefa")
        self._ed_nome.setFixedHeight(24)
        self._ed_nome.setSizePolicy(QSizePolicy.Policy.Expanding,
                                    QSizePolicy.Policy.Fixed)
        self._ed_nome.setStyleSheet(self._estilo_input(inp, texto, borda))
        lay_cab.addWidget(self._ed_nome)

        # botão ▶
        btn_run = QPushButton()
        btn_run.setIcon(icone_tema("mdi.play"))
        btn_run.setIconSize(QSize(14, 14))
        btn_run.setFixedSize(24, 24)
        btn_run.setToolTip("Executar agora")
        btn_run.setStyleSheet(
            "QPushButton { background: transparent; border: none; border-radius: 3px; }"
            f"QPushButton:hover {{ background: {p['hover']}; }}"
        )
        btn_run.clicked.connect(self._executar)
        lay_cab.addWidget(btn_run)

        # botão ✕
        btn_del = QPushButton()
        btn_del.setIcon(icone_tema("mdi.delete-outline"))
        btn_del.setIconSize(QSize(14, 14))
        btn_del.setFixedSize(24, 24)
        btn_del.setToolTip("Remover tarefa")
        btn_del.setStyleSheet(
            "QPushButton { background: transparent; border: none; border-radius: 3px; }"
            f"QPushButton:hover {{ background: {p['hover']}; }}"
        )
        btn_del.clicked.connect(self._solicitar_remocao)
        lay_cab.addWidget(btn_del)
        self._raiz.adicionar_conteudo(self._cab)

        # ── Campos dinâmicos (criados uma vez, movidos entre os galhos) ───
        self._ed_comando    = self._linha("Comando:",    "python $ARQUIVO", inp, texto, borda, vars_btn=True)
        self._ed_arquivo    = self._linha("Arquivo:",    "caminho/do/arquivo.py", inp, texto, borda)
        self._ed_args       = self._linha("Argumentos:", "--argumento valor", inp, texto, borda, vars_btn=True)
        self._ed_pasta_path = self._linha("Pasta:",      "caminho/da/pasta", inp, texto, borda, vars_btn=True)

        self._lbl_dica = QLabel("")
        self._lbl_dica.setWordWrap(True)

        # ── Galho 1: "O que essa tecla vai fazer?" ────────────────────────
        self._no_tipos = self._raiz.novo_filho(eh_ultimo=False)
        self._linha_tipos = _LinhaGalho("O que essa tecla vai fazer?", destaque=True)
        self._linha_tipos.clicada.connect(self._no_tipos.alternar)
        self._no_tipos.adicionar_conteudo(self._linha_tipos)

        self._btn_tipo   = {}   # chave -> _LinhaGalho
        self._no_tipo    = {}   # chave -> NoArvore (linha do tipo)
        self._area_galho = {}   # chave -> QWidget (área de campos)
        self._lay_area_galho = {}  # chave -> QVBoxLayout
        self._wrap_galho = {}   # chave -> NoArvore (folha dos campos)

        tipos_validos = [(lbl, ch) for lbl, ch in _TIPOS_ACAO if ch]
        for i, (label, chave) in enumerate(tipos_validos):
            ultimo = (i == len(tipos_validos) - 1)
            no_t = self._no_tipos.novo_filho(eh_ultimo=ultimo)
            linha = _LinhaGalho(label, destaque=False)
            linha.clicada.connect(lambda _=None, k=chave: self._escolher_tipo(k))
            no_t.adicionar_conteudo(linha)
            self._btn_tipo[chave] = linha
            self._no_tipo[chave] = no_t

            area = QWidget()
            area.setStyleSheet("background: transparent;")
            lay_area = QVBoxLayout(area)
            lay_area.setContentsMargins(2, 2, 6, 4)
            lay_area.setSpacing(4)
            self._area_galho[chave] = area
            self._lay_area_galho[chave] = lay_area

            wrap = no_t.novo_filho(eh_ultimo=True, centro=14)
            wrap.adicionar_conteudo(area)
            wrap.definir_aberto(True, animar=False)
            self._wrap_galho[chave] = wrap

        # ── Galho 2: "Diretório" ──────────────────────────────────────────
        self._no_dir = self._raiz.novo_filho(eh_ultimo=False)
        self._linha_dir = _LinhaGalho("Diretório", destaque=True)
        self._linha_dir.clicada.connect(self._no_dir.alternar)
        self._no_dir.adicionar_conteudo(self._linha_dir)

        dir_content = QWidget()
        dir_content.setStyleSheet("background: transparent;")
        lay_dir = QVBoxLayout(dir_content)
        lay_dir.setContentsMargins(2, 2, 6, 4)
        lay_dir.setSpacing(4)
        self._ed_diretorio = self._linha("", "$PROJETO", inp, texto, borda, vars_btn=True)
        lay_dir.addWidget(self._ed_diretorio["widget"])
        self._lbl_dica_dir = QLabel(
            "$PROJETO = a pasta do seu projeto atual. Se quiser rodar em "
            "outro lugar, apague e digite o caminho completo da pasta."
        )
        self._lbl_dica_dir.setWordWrap(True)
        self._lbl_dica_dir.setStyleSheet(f"color: {p['fraco']}; font-size: 9px; background: transparent;")
        lay_dir.addWidget(self._lbl_dica_dir)
        self._wrap_dir = self._no_dir.novo_filho(eh_ultimo=True, centro=14)
        self._wrap_dir.adicionar_conteudo(dir_content)
        self._wrap_dir.definir_aberto(True, animar=False)

        # ── Galho 3: "Descrição" ──────────────────────────────────────────
        self._no_desc = self._raiz.novo_filho(eh_ultimo=False)
        self._linha_desc = _LinhaGalho("Descrição", destaque=True)
        self._linha_desc.clicada.connect(self._no_desc.alternar)
        self._no_desc.adicionar_conteudo(self._linha_desc)

        desc_content = QWidget()
        desc_content.setStyleSheet("background: transparent;")
        lay_desc = QVBoxLayout(desc_content)
        lay_desc.setContentsMargins(2, 2, 6, 4)
        lay_desc.setSpacing(4)
        self._ed_descricao = self._linha("", "Descrição opcional", inp, texto, borda)
        lay_desc.addWidget(self._ed_descricao["widget"])
        self._wrap_desc = self._no_desc.novo_filho(eh_ultimo=True, centro=14)
        self._wrap_desc.adicionar_conteudo(desc_content)
        self._wrap_desc.definir_aberto(True, animar=False)

        # ── Galho 4: "Opções" ─────────────────────────────────────────────
        self._no_opc = self._raiz.novo_filho(eh_ultimo=True)
        self._linha_opc = _LinhaGalho("Opções", destaque=True)
        self._linha_opc.clicada.connect(self._no_opc.alternar)
        self._no_opc.adicionar_conteudo(self._linha_opc)

        opc_content = QWidget()
        opc_content.setStyleSheet("background: transparent;")
        lay_opc = QVBoxLayout(opc_content)
        lay_opc.setContentsMargins(2, 2, 6, 4)
        lay_opc.setSpacing(6)
        self._chk_mostrar = QCheckBox("Mostrar terminal")
        self._chk_mostrar.setChecked(True)
        self._chk_mostrar.setStyleSheet(f"color: {p['fraco']}; font-size: 10px; background: transparent;")
        lay_opc.addWidget(self._chk_mostrar)
        self._chk_pausar = QCheckBox("Pausar ao terminar")
        self._chk_pausar.setStyleSheet(f"color: {p['fraco']}; font-size: 10px; background: transparent;")
        lay_opc.addWidget(self._chk_pausar)
        self._wrap_opc = self._no_opc.novo_filho(eh_ultimo=True, centro=14)
        self._wrap_opc.adicionar_conteudo(opc_content)
        self._wrap_opc.definir_aberto(True, animar=False)

        # galhos 2/3/4 só fazem sentido depois que um tipo foi escolhido
        self._campos_pos_escolha = [self._no_dir, self._no_desc, self._no_opc]

        # estado inicial: raiz e seção de tipos abertas (sem animação)
        self._raiz.definir_aberto(True, animar=False)
        self._no_tipos.definir_aberto(True, animar=False)
        self._escolher_tipo("")

    # ── Campos dinâmicos ─────────────────────────────────────────────────

    def _linha(self, label: str, placeholder: str, inp, texto, borda, vars_btn: bool = False) -> dict:
        """Cria linha label + QLineEdit [+ botão de variáveis], retorna dict."""
        w = QWidget()
        w.setStyleSheet("background: transparent;")
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        if label:
            lbl = QLabel(label)
            lbl.setFixedWidth(72)
            lbl.setStyleSheet(f"color: {_paleta()['fraco']}; font-size: 10px; background: transparent;")
            lay.addWidget(lbl)
        ed = QLineEdit()
        ed.setPlaceholderText(placeholder)
        ed.setFixedHeight(24)
        ed.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        ed.setStyleSheet(self._estilo_input(inp, texto, borda))
        lay.addWidget(ed)
        if vars_btn:
            _p_v = _paleta()
            _verde_v = _p_v["destaque"]
            _fundo_v = _p_v["input"]
            _borda_v = _p_v["borda"]
            _hover_v = _p_v["hover"]
            btn_v = QPushButton("Variáveis  ▾")
            btn_v.setFixedHeight(24)
            btn_v.setMinimumWidth(92)
            btn_v.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_v.setToolTip(
                "Clique pra inserir uma variável no campo:\n"
                "$PYTHON — Python do venv\n"
                "$PROJETO — pasta do projeto\n"
                "$ARQUIVO — arquivo do editor\n"
                "$VENV    — pasta .venv\n"
                "$TAREFAS — pasta de tarefas"
            )
            btn_v.setStyleSheet(
                f"QPushButton {{ background: {_fundo_v}; color: {_verde_v}; border: 1px solid {_borda_v}; "
                f"border-radius: 3px; font-size: 10px; font-weight: bold; padding: 2px 8px; }}"
                f"QPushButton:hover {{ background: {_hover_v}; border-color: {_verde_v}; }}"
            )
            from PySide6.QtWidgets import QMenu
            from PySide6.QtCore import QPoint
            _VARS = ["$PYTHON", "$PROJETO", "$ARQUIVO", "$VENV", "$TAREFAS"]
            def _abrir_menu_vars(checked=False, _ed=ed, _btn=btn_v):
                menu = QMenu(_btn)
                menu.setStyleSheet(
                    f"QMenu {{ background: {_fundo_v}; color: {_verde_v}; border: 1px solid {_borda_v}; "
                    f"font-size: 11px; }} QMenu::item:selected {{ background: {_hover_v}; }}"
                )
                for v in _VARS:
                    act = menu.addAction(v)
                    act.triggered.connect(lambda _, var=v, e=_ed: e.insert(var))
                menu.exec(_btn.mapToGlobal(QPoint(0, _btn.height())))
            btn_v.clicked.connect(_abrir_menu_vars)
            lay.addWidget(btn_v)

        return {"widget": w, "ed": ed}

    _DICAS = {
        "":           "Escolha um tipo de ação na lista acima pra continuar.",
        "comando":    "Digite o comando exatamente como digitaria no terminal. "
                      "Ex: python -m uvicorn api.main:app --reload",
        "python":     "Escolha o arquivo .py que quer rodar. "
                      "Argumentos são opcionais.",
        "powershell": "Escolha o arquivo .ps1 que quer executar.",
        "pasta":      "Escolha a pasta que quer abrir no explorador de arquivos do sistema.",
    }

    @staticmethod
    def _mover(lay, widget: QWidget) -> None:
        lay.addWidget(widget)
        widget.setVisible(True)

    def _escolher_tipo(self, tipo: str):
        self._tipo_atual = tipo

        # tira os campos dinâmicos de onde quer que estejam (galho anterior)
        for lay_area in self._lay_area_galho.values():
            while lay_area.count():
                item = lay_area.takeAt(0)
                w = item.widget() if item else None
                if w is not None:
                    w.setParent(None)

        # recoloca os campos certos dentro do galho escolhido
        if tipo == "comando":
            self._mover(self._lay_area_galho["comando"], self._ed_comando["widget"])
        elif tipo == "python":
            lay = self._lay_area_galho["python"]
            self._mover(lay, self._ed_arquivo["widget"])
            self._mover(lay, self._ed_args["widget"])
        elif tipo == "powershell":
            self._mover(self._lay_area_galho["powershell"], self._ed_arquivo["widget"])
        elif tipo == "pasta":
            self._mover(self._lay_area_galho["pasta"], self._ed_pasta_path["widget"])

        self._lbl_dica.setText(self._DICAS.get(tipo, ""))
        self._lbl_dica.setStyleSheet(
            f"color: {_paleta()['fraco']}; font-size: 10px; background: transparent;"
        )
        if tipo:
            self._mover(self._lay_area_galho[tipo], self._lbl_dica)
        else:
            self._lbl_dica.setParent(None)

        # o tipo escolhido abre a seta (▼) e os demais ficam fechados (▶)
        for chave, linha in self._btn_tipo.items():
            selecionado = (chave == tipo)
            linha.definir_selecionado(selecionado)
            self._no_tipo[chave].definir_aberto(selecionado)

        # campos comuns (diretório, descrição, opções) só aparecem
        # depois que um tipo foi escolhido
        for campo in getattr(self, "_campos_pos_escolha", []):
            campo.setVisible(tipo != "")

    # ── Toggle / expandir / colapsar ──────────────────────────────────────

    def _toggle(self):
        self._raiz.alternar()

    def expandir_tudo(self):
        self._raiz.definir_aberto(True, animar=False)
        self._no_tipos.definir_aberto(True, animar=False)
        for chave, no in self._no_tipo.items():
            no.definir_aberto(chave == self._tipo_atual, animar=False)
        for no in (self._no_dir, self._no_desc, self._no_opc):
            no.definir_aberto(True, animar=False)

    def colapsar_tudo(self):
        self._raiz.definir_aberto(False, animar=False)

    # ── Leitura / escrita de dados ────────────────────────────────────────

    def _aplicar_dados(self, d: dict):
        atalho = d.get("atalho", "").lower()
        try:
            idx_atalho = TAREFAS_FKEYS.index(atalho)
        except ValueError:
            idx_atalho = 0
        self._cb_atalho.setCurrentIndex(idx_atalho)
        self._ed_nome.setText(d.get("nome", ""))

        tipo = d.get("tipo", "")
        if tipo not in _TIPOS_CHAVE:
            tipo = ""

        self._ed_comando["ed"].setText(d.get("comando", ""))
        self._ed_arquivo["ed"].setText(d.get("arquivo", ""))
        self._ed_args["ed"].setText(d.get("argumentos", ""))
        self._ed_pasta_path["ed"].setText(d.get("caminho_pasta", ""))
        self._ed_diretorio["ed"].setText(d.get("diretorio", "$PROJETO"))
        self._ed_descricao["ed"].setText(d.get("descricao", ""))
        self._chk_mostrar.setChecked(d.get("mostrar_terminal", True))
        self._chk_pausar.setChecked(d.get("pausar", False))

        self._escolher_tipo(tipo)

    def coletar(self) -> dict | None:
        """Retorna o dict da tarefa atual, ou None se vazio."""
        nome    = self._ed_nome.text().strip()
        tipo    = self._tipo_atual
        atalho  = TAREFAS_FKEYS[self._cb_atalho.currentIndex()]

        comando = ""
        arquivo = ""
        args    = ""
        pasta_p = ""
        if tipo == "comando":
            comando = self._ed_comando["ed"].text().strip()
        elif tipo == "python":
            arquivo = self._ed_arquivo["ed"].text().strip()
            args    = self._ed_args["ed"].text().strip()
            comando = f"$PYTHON {arquivo} {args}".strip()
        elif tipo == "powershell":
            arquivo = self._ed_arquivo["ed"].text().strip()
            comando = f"& {arquivo}"
        elif tipo == "pasta":
            pasta_p = self._ed_pasta_path["ed"].text().strip()
            comando = f"explorer {pasta_p}" if os.name == "nt" else f"xdg-open {pasta_p}"

        if not tipo or (not nome and not comando):
            return None

        dados = {
            "atalho":          atalho,
            "nome":            nome,
            "tipo":            tipo,
            "comando":         comando,
            "diretorio":       self._ed_diretorio["ed"].text().strip() or "$PROJETO",
            "descricao":       self._ed_descricao["ed"].text().strip(),
            "mostrar_terminal": self._chk_mostrar.isChecked(),
            "pausar":          self._chk_pausar.isChecked(),
        }
        # só grava a chave extra que o tipo realmente usa — evita
        # campos vazios e irrelevantes poluindo o tarefas.json
        if tipo in ("python", "powershell"):
            dados["arquivo"] = arquivo
        if tipo == "python":
            dados["argumentos"] = args
        if tipo == "pasta":
            dados["caminho_pasta"] = pasta_p

        return dados

    # ── Ações ─────────────────────────────────────────────────────────────

    def _executar(self):
        d = self.coletar()
        if not d:
            return

        try:
            from CONFIGURA_.gerenciador_tarefas import gerenciador_tarefas
            gt = gerenciador_tarefas()
            if gt:
                gt.executar(d)
        except Exception as e:
            log.aviso(_ARQ, "_executar", f"erro ao executar: {e}")

    def _solicitar_remocao(self):
        explorer = self._encontrar_explorer()
        if explorer:
            explorer._remover_card(self)

    def _encontrar_explorer(self) -> "TarefasExplorer | None":
        p = self.parent()
        while p:
            if isinstance(p, TarefasExplorer):
                return p
            p = p.parent() if hasattr(p, "parent") else None
        return None

    # ── Estilos ───────────────────────────────────────────────────────────

    @staticmethod
    def _estilo_combo(verde, borda, fundo):
        p = _paleta()
        fundo_lista = p["input"]
        hover       = p["hover"]

        return (
            f"QComboBox {{ background: {fundo}; color: {verde}; border: 1px solid {borda}; "
            f"border-radius: 3px; padding: 2px 6px; font-size: 11px; font-weight: bold; }}"
            f"QComboBox::drop-down {{ border: none; width: 16px; }}"
            f"QComboBox QAbstractItemView {{ background: {fundo_lista}; color: {verde}; "
            f"selection-background-color: {hover}; border: 1px solid {borda}; }}"
        )

    @staticmethod
    def _estilo_input(fundo, texto, borda):
        foco = tema_global().cor("interface.borda_foco", _paleta()["destaque"])

        return (
            f"QLineEdit {{ background: {fundo}; color: {texto}; border: 1px solid {borda}; "
            f"border-radius: 3px; padding: 2px 6px; font-size: 11px; }}"
            f"QLineEdit:focus {{ border-color: {foco}; }}"
        )


# ─────────────────────────────────────────────────────────────────────────────
class TarefasExplorer(QWidget):
    """Painel visual para edição e execução de tarefas.json."""

    def __init__(
        self,
        caminho: str,
        modo: str = "projeto",
        parent=None,
        terminal_host=None,
    ):
        super().__init__(parent)
        self._caminho = caminho
        self._modo    = modo
        self._terminal_host = terminal_host
        self._cards: list[_CardTarefa] = []
        self._construir_ui()
        self._carregar()

    # ── UI principal ──────────────────────────────────────────────────────

    def _construir_ui(self):
        p        = _paleta()
        calha    = p["calha"]
        fraco    = p["fraco"]
        destaque = p["destaque"]

        self.setStyleSheet(
            "QWidget { background-color: transparent; }"
            f"QLabel {{ color: {fraco}; }}"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # ── Barra de topo (28px, mesmo padrão da Árvore de Arquivos) ───────
        self._barra_topo = QWidget()
        self._barra_topo.setFixedHeight(28)
        self._barra_topo.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._barra_topo.setStyleSheet(f"background: {calha};")
        lay_topo = QHBoxLayout(self._barra_topo)
        lay_topo.setContentsMargins(5, 2, 5, 2)
        lay_topo.setSpacing(3)

        self._lbl_icone_topo = QLabel()
        self._lbl_icone_topo.setPixmap(
            icone_tema("mdi.lightning-bolt-outline").pixmap(14, 14)
        )
        self._lbl_icone_topo.setStyleSheet("background: transparent;")
        lay_topo.addWidget(self._lbl_icone_topo)

        self._lbl_titulo = QLabel(
            "Tarefas Globais" if self._modo == "global" else "Tarefas Locais"
        )
        self._lbl_titulo.setStyleSheet(
            f"color: {destaque}; font-size: 13px; font-weight: bold; "
            "background: transparent;"
        )
        lay_topo.addWidget(self._lbl_titulo)
        lay_topo.addStretch(1)
        layout.addWidget(self._barra_topo)

        # ── Barra de ações (botões-ícone, como na Árvore de Arquivos) ─────
        barra_acoes = QHBoxLayout()
        barra_acoes.setContentsMargins(2, 1, 2, 1)
        barra_acoes.setSpacing(2)

        self._btn_ajuda = criar_botao_ajuda(
            _ajuda_tarefas.texto, titulo="Como usar Tarefas (F2–F10)",
            tooltip="Ajuda — como usar tarefas", parent=self,
        )
        barra_acoes.addWidget(self._btn_ajuda)

        self._btn_pasta = self._criar_botao_icone(
            "mdi.folder-open-outline",
            f"Abrir pasta de tarefas\n{PASTA_TAREFAS}",
            self._abrir_pasta,
        )
        barra_acoes.addWidget(self._btn_pasta)

        self._btn_expandir = self._criar_botao_icone(
            "mdi.arrow-expand-all", "Expandir tudo", self._expandir_tudo,
        )
        barra_acoes.addWidget(self._btn_expandir)

        self._btn_colapsar = self._criar_botao_icone(
            "mdi.arrow-collapse-all", "Colapsar tudo", self._colapsar_tudo,
        )
        barra_acoes.addWidget(self._btn_colapsar)

        self._btn_add = self._criar_botao_icone(
            "mdi.plus",
            "Adicionar tarefa (máx. 9 — F2 a F10)",
            self._adicionar,
        )
        barra_acoes.addWidget(self._btn_add)

        self._btn_salvar = self._criar_botao_icone(
            "mdi.content-save-outline",
            "Salvar tarefas.json",
            self._salvar,
        )
        barra_acoes.addWidget(self._btn_salvar)

        barra_acoes.addStretch(1)
        self._lbl_vars = QLabel("$PYTHON   $PROJETO   $ARQUIVO   $VENV   $TAREFAS")
        self._lbl_vars.setStyleSheet(
            f"color: {fraco}; font-size: 10px; background: transparent;"
        )
        barra_acoes.addWidget(self._lbl_vars)
        layout.addLayout(barra_acoes)

        # ── Scroll com as árvores de tarefas ──────────────────────────────
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        self._scroll = scroll

        self._corpo = QWidget()
        self._corpo.setStyleSheet("background: transparent;")
        self._lay_corpo = QVBoxLayout(self._corpo)
        self._lay_corpo.setContentsMargins(6, 6, 8, 10)
        self._lay_corpo.setSpacing(6)
        self._lay_corpo.addStretch()
        scroll.setWidget(self._corpo)
        layout.addWidget(scroll)

        self._aplicar_tema()

    def _criar_botao_icone(self, icone: str, tooltip: str, slot) -> QPushButton:
        btn = QPushButton()
        btn.setFixedSize(20, 20)
        btn.setIcon(icone_tema(icone))
        btn.setIconSize(QSize(13, 13))
        btn.setToolTip(tooltip)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(slot)
        btn.setStyleSheet(self._estilo_btn_icone())
        return btn

    @staticmethod
    def _estilo_btn_icone() -> str:
        p = _paleta()
        return (
            "QPushButton { background: transparent; border: none; border-radius: 3px; }"
            f"QPushButton:hover {{ background: {p['hover']}; }}"
        )

    def _aplicar_tema(self):
        p = _paleta()
        self._fundo_cor_ini = p["fundo"]
        self._fundo_cor_mei = p["fundo_meio"]
        self._fundo_cor_fim = p["fundo_fim"]
        self.update()

        if hasattr(self, "_barra_topo"):
            self._barra_topo.setStyleSheet(f"background: {p['calha']};")
        if hasattr(self, "_lbl_icone_topo"):
            self._lbl_icone_topo.setPixmap(
                icone_tema("mdi.lightning-bolt-outline").pixmap(14, 14)
            )
        if hasattr(self, "_lbl_titulo"):
            self._lbl_titulo.setStyleSheet(
                f"color: {p['destaque']}; font-size: 13px; font-weight: bold; "
                "background: transparent;"
            )
        if hasattr(self, "_lbl_vars"):
            self._lbl_vars.setStyleSheet(
                f"color: {p['fraco']}; font-size: 10px; background: transparent;"
            )
        for nome in ("_btn_pasta", "_btn_add", "_btn_salvar",
                     "_btn_expandir", "_btn_colapsar"):
            btn = getattr(self, nome, None)
            if btn is not None:
                btn.setStyleSheet(self._estilo_btn_icone())
        if hasattr(self, "_scroll"):
            self._scroll.setStyleSheet(
                "QScrollArea { background: transparent; border: none; }"
                f"QScrollBar:vertical {{ width: 6px; background: transparent; }}"
                f"QScrollBar::handle:vertical {{ background: {p['selecionado']}; "
                "border-radius: 3px; min-height: 20px; }"
                "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }"
            )

    def paintEvent(self, event):
        painter = QPainter(self)
        cor_ini = getattr(self, "_fundo_cor_ini", _paleta()["fundo"])
        cor_fim = getattr(self, "_fundo_cor_fim", "")
        if cor_fim:
            cor_mei = getattr(self, "_fundo_cor_mei", "")
            grad = QLinearGradient(0, 0, 0, self.height())
            grad.setColorAt(0.0, QColor(cor_ini))
            if cor_mei:
                grad.setColorAt(0.5, QColor(cor_mei))
            grad.setColorAt(1.0, QColor(cor_fim))
            painter.fillRect(self.rect(), QBrush(grad))
        else:
            painter.fillRect(self.rect(), QColor(cor_ini))
        painter.end()

    def atualizar_tema(self, tema=None):
        self._aplicar_tema()
        self._carregar()

    # ── Carregamento ──────────────────────────────────────────────────────

    def _carregar(self):  # remove cards existentes
        for card in self._cards:
            self._lay_corpo.removeWidget(card)
            card.deleteLater()
        self._cards.clear()

        for idx, dados in enumerate(self._ler_json()):
            self._inserir_card(dados)

    def _ler_json(self) -> list[dict]:
        if not os.path.exists(self._caminho):
            return []

        try:
            with open(self._caminho, encoding="utf-8") as f:
                texto = re.sub(r"//[^\n]*", "", f.read())
            dados = json.loads(texto)
            lista = dados.get("tarefas", dados) if isinstance(dados, dict) else dados
            if not isinstance(lista, list):
                return []

            # Migrar formato antigo (sem campo "atalho") → atribui sequencialmente
            resultado = []
            for i, item in enumerate(lista):
                if "atalho" not in item and i < len(TAREFAS_FKEYS):
                    item = dict(item)
                    item["atalho"] = TAREFAS_FKEYS[i]
                if "tipo" not in item:
                    item = dict(item)
                    item["tipo"] = "comando"
                resultado.append(item)

            return resultado

        except Exception as e:
            log.aviso(_ARQ, "_ler_json", f"erro ao ler '{self._caminho}': {e}")

        return []

    # ── Cards ──────────────────────────────────────────────────────────────

    def _inserir_card(self, dados: dict) -> _CardTarefa:
        card = _CardTarefa(dados, len(self._cards), parent=self._corpo)
        pos  = self._lay_corpo.count() - 1   # antes do stretch
        self._lay_corpo.insertWidget(pos, card)
        self._cards.append(card)
        return card

    def _remover_card(self, card: _CardTarefa):
        if card in self._cards:
            self._cards.remove(card)
            self._lay_corpo.removeWidget(card)
            card.deleteLater()
            self._salvar()

    def _adicionar(self):
        if len(self._cards) >= len(TAREFAS_FKEYS):
            log.aviso(_ARQ, "_adicionar", "limite de 9 tarefas atingido")
            return

        # escolhe a primeira f-key ainda não usada
        usados = {TAREFAS_FKEYS[c._cb_atalho.currentIndex()] for c in self._cards}
        livre  = next((k for k in TAREFAS_FKEYS if k not in usados), TAREFAS_FKEYS[0])
        self._inserir_card({
            "atalho": livre,
            "nome":   "",
            "mostrar_terminal": True,
            "pausar": False,
        })

    # ── Expandir / colapsar tudo ──────────────────────────────────────────

    def _expandir_tudo(self):
        for card in self._cards:
            card.expandir_tudo()

    def _colapsar_tudo(self):
        for card in self._cards:
            card.colapsar_tudo()

    # ── Salvar ────────────────────────────────────────────────────────────

    def _salvar(self):
        """Grava as tarefas no JSON e notifica o gerenciador de atalhos."""
        # ── coletar dados dos cards ──
        dados = [c.coletar() for c in self._cards]
        dados = [d for d in dados if d]

        # ── validar caminho ──
        pasta = os.path.dirname(self._caminho)
        if pasta:
            os.makedirs(pasta, exist_ok=True)

        # ── gravar JSON ──
        try:
            with open(self._caminho, "w", encoding="utf-8") as f:
                json.dump(dados, f, ensure_ascii=False, indent=2)
        except Exception as e:
            log.erro(_ARQ, "_salvar", f"erro ao salvar: {e}")
            self._status(f"❌ Erro ao salvar: {e}", erro=True)
            return

        # ── recarregar atalhos ──
        try:
            from CONFIGURA_.gerenciador_tarefas import gerenciador_tarefas
            gt = gerenciador_tarefas()
            if gt:
                if self._modo == "projeto":
                    gt.carregar_projeto_do_caminho(self._caminho)
                else:
                    gt.carregar_globais()
        except Exception as e:
            log.aviso(_ARQ, "_salvar", f"erro ao notificar gerenciador: {e}")

        log.ok(_ARQ, "_salvar", f"{len(dados)} tarefa(s) salvas → {self._caminho}")
        self._status(f"✓ {len(dados)} tarefa(s) salvas")

    def _status(self, msg: str, erro: bool = False) -> None:
        """Exibe mensagem de status pelo contrato do núcleo, quando disponível."""
        exibir = getattr(self._terminal_host, "show_status", None)
        if not callable(exibir):
            return
        resultado = exibir(msg, 4000, error=erro)
        if isinstance(resultado, CapabilityUnavailable):
            log.aviso(
                _ARQ,
                "_status",
                "a mensagem não pôde ser encaminhada ao núcleo",
                resultado.message,
            )

    def _recarregar_se_necessario(self):
        self._carregar()

    def _abrir_pasta(self):
        os.makedirs(PASTA_TAREFAS, exist_ok=True)
        if os.name == "nt":
            os.startfile(PASTA_TAREFAS)
        else:
            subprocess.Popen(["xdg-open", PASTA_TAREFAS])
