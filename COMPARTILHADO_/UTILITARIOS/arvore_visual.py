# 📁 COMPARTILHADO_/UTILITARIOS/arvore_visual.py
"""
Desenho de árvore (guias + setas) igual ao da Árvore de Arquivos (FileTree).

Usado por painéis que devem abrir e fechar como a FileTree:
  - pintar_seta()  → desenha a seta "V" (aberta) ou ">" (fechada)
  - SetaArvore     → seta clicável (chevron) para cabeçalhos
  - GuiaRamo       → coluna esquerda de uma linha da árvore
  - NoArvore       → nó expansível com animação de abertura
"""
from __future__ import annotations

from PySide6.QtCore import (
    QEasingCurve, QPointF, QPropertyAnimation, QSize, Qt, Signal,
)
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QHBoxLayout, QSizePolicy, QVBoxLayout, QWidget,
)

from CONFIGURA_.gerenciador_tema import tema_global

PASSO = 16          # recuo por nível — o mesmo da Árvore de Arquivos
_DURACAO_MS = 140   # duração da abertura / fechamento


def _chave_cor(ativa: bool) -> QColor:
    t = tema_global()
    if ativa:
        c = QColor(t.cor("painel_arquivos.texto_destaque",
                         t.cor("interface.destaque", "#4a90d9")))
        c.setAlpha(220)
        return c
    return QColor(t.cor("painel_arquivos.texto_fraco",
                        t.cor("interface.texto_fraco", "#888888")))


def _cor_guia(ativa: bool = False) -> QColor:
    c = _chave_cor(ativa)
    c.setAlpha(220 if ativa else 105)
    return c


def _cor_seta(ativa: bool = False) -> QColor:
    return _chave_cor(ativa)


def pintar_seta(painter: QPainter, x: float, y: float, aberta: bool,
                cor: QColor, tamanho: float = 1.0) -> None:
    """Desenha a seta da FileTree: 'V' quando aberta, '>' quando fechada."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setPen(QPen(cor, 1.6, Qt.PenStyle.SolidLine,
                        Qt.PenCapStyle.RoundCap))
    s = tamanho
    seta = QPainterPath()
    if aberta:
        seta.moveTo(x - 4 * s, y - 1.5 * s)
        seta.lineTo(x, y + 2.5 * s)
        seta.lineTo(x + 4 * s, y - 1.5 * s)
    else:
        seta.moveTo(x - 2 * s, y - 4 * s)
        seta.lineTo(x + 2 * s, y)
        seta.lineTo(x - 2 * s, y + 4 * s)
    painter.drawPath(seta)
    painter.restore()


class SetaArvore(QWidget):
    """Seta (chevron) clicável no estilo da Árvore de Arquivos."""

    clicada = Signal()

    def __init__(self, aberta: bool = False, parent=None):
        super().__init__(parent)
        self._aberta = bool(aberta)
        self._hover = False
        self.setFixedSize(18, 18)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setToolTip("Abrir ou fechar")

    def set_aberta(self, aberta: bool) -> None:
        aberta = bool(aberta)
        if aberta != self._aberta:
            self._aberta = aberta
            self.update()

    def esta_aberta(self) -> bool:
        return self._aberta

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
        painter = QPainter(self)
        cor = _cor_seta(self._hover or self._aberta)
        pintar_seta(painter, self.width() / 2.0, self.height() / 2.0,
                    self._aberta, cor)
        painter.end()


class GuiaRamo(QWidget):
    """Coluna esquerda de uma linha da árvore: guias + seta (se tiver filhos)."""

    clicada = Signal()

    def __init__(self, nivel: int = 0, eh_ultimo: bool = False,
                 ancestrais_prox=None, centro: int | None = None, parent=None):
        super().__init__(parent)
        self._nivel = max(0, int(nivel))
        self._eh_ultimo = bool(eh_ultimo)
        self._ancestrais_prox = list(ancestrais_prox or [])
        self._centro = centro
        self._tem_filhos = False
        self._aberto = False
        self._ativa = False
        self._hover = False
        self.setFixedWidth((self._nivel + 1) * PASSO)
        self.setSizePolicy(QSizePolicy.Policy.Fixed,
                           QSizePolicy.Policy.Expanding)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

    def configurar_seta(self, tem_filhos: bool, aberto: bool = False) -> None:
        self._tem_filhos = bool(tem_filhos)
        self._aberto = bool(aberto)
        self.setCursor(Qt.CursorShape.PointingHandCursor if tem_filhos
                       else Qt.CursorShape.ArrowCursor)
        self.update()

    def configurar_ramo(self, eh_ultimo: bool,
                        ancestrais_prox=None) -> None:
        self._eh_ultimo = bool(eh_ultimo)
        if ancestrais_prox is not None:
            self._ancestrais_prox = list(ancestrais_prox)
        self.update()

    def set_aberto(self, aberto: bool) -> None:
        self._aberto = bool(aberto)
        self.update()

    def set_ativa(self, ativa: bool) -> None:
        if ativa != self._ativa:
            self._ativa = bool(ativa)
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
        # Clicar na seta (ou na coluna da seta) abre/fecha o nó.
        if (event.button() == Qt.MouseButton.LeftButton
                and self._tem_filhos):
            x_seta = (self._nivel + 0.5) * PASSO
            if event.position().x() >= x_seta - 9:
                self._aberto = not self._aberto
                self.update()
                self.clicada.emit()
                event.accept()
                return
        super().mousePressEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        h = float(self.height())
        y = h / 2.0
        if self._centro is not None:
            y = min(y, float(self._centro))
        x_nivel = lambda n: (n + 0.5) * PASSO

        # Guias dos ancestrais que ainda têm irmão abaixo.
        for n, tem_prox in enumerate(self._ancestrais_prox):
            if not tem_prox:
                continue
            cor = _cor_guia(False)
            painter.setPen(QPen(cor, 1.15, Qt.PenStyle.SolidLine,
                                Qt.PenCapStyle.RoundCap))
            x = x_nivel(n) + 0.5
            painter.drawLine(QPointF(x, 0), QPointF(x, h))

        # Conector deste item (filhos de alguém).
        if self._nivel >= 1:
            cor = _cor_guia(self._ativa)
            painter.setPen(QPen(cor, 1.15, Qt.PenStyle.SolidLine,
                                Qt.PenCapStyle.RoundCap))
            x_pai = x_nivel(self._nivel - 1) + 0.5
            x_con = x_nivel(self._nivel) - 5
            if self._eh_ultimo:
                raio = min(4.0, PASSO / 4.0, max(0.0, y))
                caminho = QPainterPath()
                caminho.moveTo(x_pai, 0)
                caminho.lineTo(x_pai, y - raio)
                caminho.quadTo(x_pai, y, x_pai + raio, y)
                caminho.lineTo(x_con, y)
                painter.drawPath(caminho)
            else:
                painter.drawLine(QPointF(x_pai, 0), QPointF(x_pai, h))
                painter.drawLine(QPointF(x_pai, y), QPointF(x_con, y))

        # Seta (só em nós que têm filhos).
        if self._tem_filhos:
            cor = _cor_seta(self._ativa or self._hover)
            pintar_seta(painter, x_nivel(self._nivel), y, self._aberto, cor)
        painter.end()


class NoArvore(QWidget):
    """Nó expansível no estilo da Árvore de Arquivos.

    A linha tem [GuiaRamo][conteúdo]. Os filhos ficam num container abaixo
    e abrem/fecham com animação de altura.
    """

    aberto_alterado = Signal(bool)

    def __init__(self, nivel: int = 0, eh_ultimo: bool = False,
                 ancestrais_prox=None, centro: int | None = None,
                 parent=None):
        super().__init__(parent)
        self._nivel = max(0, int(nivel))
        self._eh_ultimo = bool(eh_ultimo)
        self._ancestrais_prox = list(ancestrais_prox or [])
        self._centro = centro
        self._aberto = False
        self._tem_filhos = False
        self._anim = None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        self._linha = QWidget(self)
        self._linha.setStyleSheet("background: transparent;")
        self._lay_linha = QHBoxLayout(self._linha)
        self._lay_linha.setContentsMargins(0, 0, 0, 0)
        self._lay_linha.setSpacing(0)

        self._guia = GuiaRamo(
            self._nivel, self._eh_ultimo, self._ancestrais_prox,
            centro=self._centro, parent=self._linha,
        )
        self._guia.clicada.connect(self.alternar)
        self._guia.enterEvent = self._guia_enter
        self._guia.leaveEvent = self._guia_leave
        self._lay_linha.addWidget(self._guia)
        lay.addWidget(self._linha)

        self._filhos_w = QWidget(self)
        self._filhos_w.setStyleSheet("background: transparent;")
        self._lay_filhos = QVBoxLayout(self._filhos_w)
        self._lay_filhos.setContentsMargins(0, 0, 0, 0)
        self._lay_filhos.setSpacing(0)
        self._filhos_w.setMaximumHeight(0)
        self._filhos_w.setVisible(False)
        lay.addWidget(self._filhos_w)

    # ── Construção ────────────────────────────────────────────────────────

    def adicionar_conteudo(self, widget: QWidget) -> None:
        self._lay_linha.addWidget(widget, 1)

    def adicionar_filho(self, no: "NoArvore",
                        atualizar_irmaos: bool = False) -> None:
        if atualizar_irmaos:
            quantidade = self._lay_filhos.count()
            if quantidade:
                anterior = self._lay_filhos.itemAt(quantidade - 1).widget()
                if isinstance(anterior, NoArvore):
                    anterior.configurar_ramo(False)

            ancestrais = list(self._ancestrais_prox)
            if self._nivel >= 1:
                ancestrais.append(not self._eh_ultimo)
            no.configurar_ramo(True, ancestrais)
        self._tem_filhos = True
        self._guia.configurar_seta(True, self._aberto)
        self._lay_filhos.addWidget(no)

    def novo_filho(self, eh_ultimo: bool = False,
                   centro: int | None = None,
                   atualizar_irmaos: bool = False) -> "NoArvore":
        """Cria e adiciona um filho já com nível e guias corretos."""
        prox = list(self._ancestrais_prox)
        if self._nivel >= 1:
            prox.append(not self._eh_ultimo)
        filho = NoArvore(
            self._nivel + 1, eh_ultimo=eh_ultimo, ancestrais_prox=prox,
            centro=centro, parent=self._filhos_w,
        )
        self.adicionar_filho(filho, atualizar_irmaos)
        return filho

    # ── Estado ────────────────────────────────────────────────────────────

    @property
    def guia(self) -> GuiaRamo:
        return self._guia

    @property
    def nivel(self) -> int:
        return self._nivel

    def esta_aberto(self) -> bool:
        return self._aberto

    def configurar_ramo(self, eh_ultimo: bool,
                        ancestrais_prox=None) -> None:
        self._eh_ultimo = bool(eh_ultimo)
        if ancestrais_prox is not None:
            self._ancestrais_prox = list(ancestrais_prox)
        self._guia.configurar_ramo(
            self._eh_ultimo, self._ancestrais_prox
        )

        ancestrais_filho = list(self._ancestrais_prox)
        if self._nivel >= 1:
            ancestrais_filho.append(not self._eh_ultimo)
        quantidade = self._lay_filhos.count()
        for indice in range(quantidade):
            filho = self._lay_filhos.itemAt(indice).widget()
            if isinstance(filho, NoArvore):
                filho.configurar_ramo(
                    indice == quantidade - 1, ancestrais_filho
                )

    def alternar(self) -> None:
        self.definir_aberto(not self._aberto)

    def _guia_enter(self, event):
        self._guia._hover = True
        self._guia.update()

    def _guia_leave(self, event):
        self._guia._hover = False
        self._guia.update()

    def _parar_anim(self) -> None:
        if self._anim is not None:
            try:
                self._anim.stop()
            except RuntimeError:
                pass
            self._anim = None

    def definir_aberto(self, aberto: bool, animar: bool = True) -> None:
        aberto = bool(aberto)
        if not self._tem_filhos:
            return
        if aberto == self._aberto:
            self._guia.set_aberto(aberto)
            return
        self._aberto = aberto
        self._guia.set_aberto(aberto)
        self._parar_anim()

        if aberto:
            self._filhos_w.setVisible(True)
            self._filhos_w.setMaximumHeight(0)
            self._filhos_w.layout().activate()
            alvo = max(1, self._filhos_w.sizeHint().height())
            if not animar:
                self._filhos_w.setMaximumHeight(16777215)
            else:
                anim = QPropertyAnimation(self._filhos_w, b"maximumHeight", self)
                anim.setDuration(_DURACAO_MS)
                anim.setStartValue(0)
                anim.setEndValue(alvo)
                anim.setEasingCurve(QEasingCurve.Type.OutCubic)
                anim.finished.connect(self._fim_abertura)
                anim.start()
                self._anim = anim
        else:
            atual = self._filhos_w.height()
            if not animar or atual <= 1:
                self._filhos_w.setVisible(False)
                self._filhos_w.setMaximumHeight(0)
            else:
                anim = QPropertyAnimation(self._filhos_w, b"maximumHeight", self)
                anim.setDuration(_DURACAO_MS)
                anim.setStartValue(atual)
                anim.setEndValue(0)
                anim.setEasingCurve(QEasingCurve.Type.InCubic)
                anim.finished.connect(self._fim_fechamento)
                anim.start()
                self._anim = anim
        self.aberto_alterado.emit(aberto)

    def _fim_abertura(self) -> None:
        try:
            self._filhos_w.setMaximumHeight(16777215)
        except RuntimeError:
            pass
        self._anim = None

    def _fim_fechamento(self) -> None:
        try:
            self._filhos_w.setVisible(False)
            self._filhos_w.setMaximumHeight(0)
        except RuntimeError:
            pass
        self._anim = None
