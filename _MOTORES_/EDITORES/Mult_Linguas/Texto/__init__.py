# 📁 _MOTORES_/EDITORES/Mult_Linguas/Texto/__init__.py
from __future__ import annotations
import re
from PySide6.QtGui import (
    QColor,
    QFont,
    QSyntaxHighlighter,
    QTextCharFormat,
    QTextDocument,
)

from _MOTORES_.EDITORES.Mult_Linguas.Base.provider import LanguageProvider

# Linha de texto pura é dobrável se não tem recuo E tem conteúdo —
# funciona como "título de seção" para o bloco recuado abaixo.
_RE_TXT_FOLD = re.compile(r'^\S.+')
_PALETA_TAGS_TXT = {
    "al": "#3B82F6", "vo": "#E53935", "po": "#000000",
    "ao": "#FBC02D", "ca": "#9E9E9E", "co": "#00ACC1",
    "ba": "#F5F5F5", "ve": "#43A047", "ra": "#EC407A",
    "ro": "#8E24AA", "mm": "#8D6E43", "la": "#FB8C00",
}
_CODIGOS_TAGS_TXT = list(_PALETA_TAGS_TXT)
_N_TAGS_TXT = len(_CODIGOS_TAGS_TXT)


class _RealceCabecalhoTexto(QSyntaxHighlighter):
    def __init__(self, document: QTextDocument) -> None:
        super().__init__(document)
        self._formato = QTextCharFormat()
        self._fmt_tag_fundo = {}
        self._fmt_tag_fonte = {}
        self._formato_marcador = QTextCharFormat()
        self.aplicar_tema({})

    def aplicar_tema(self, tema: dict) -> None:
        sintaxe = tema.get("editor", {}).get("sintaxe", {})
        editor = tema.get("editor", {})
        fundo_editor = QColor(
            editor.get("fundo", "#0d0d0d")
        )
        self._formato.setForeground(
            QColor(sintaxe.get("comentario", "#5c6370"))
        )
        self._formato.setFontWeight(int(QFont.Weight.DemiBold))
        self._formato_marcador = QTextCharFormat()
        self._formato_marcador.setFontPointSize(1)
        self._formato_marcador.setForeground(fundo_editor)
        self._formato_marcador.setBackground(fundo_editor)
        for codigo, hexadecimal in _PALETA_TAGS_TXT.items():
            fundo = QTextCharFormat()
            cor_fundo = QColor(hexadecimal)
            cor_fundo.setAlpha(70)
            fundo.setBackground(cor_fundo)
            self._fmt_tag_fundo[codigo] = fundo
            fonte = QTextCharFormat()
            fonte.setForeground(QColor(hexadecimal))
            self._fmt_tag_fonte[codigo] = fonte
        self.rehighlight()

    def highlightBlock(self, texto: str) -> None:
        estado = self.previousBlockState()
        eh_nome = texto.startswith("# ") and texto.rstrip().endswith(".txt")
        eh_comentario = texto.startswith("# ")
        eh_bloco = estado == 1 or eh_nome

        if eh_bloco and eh_comentario:
            self.setFormat(0, len(texto), self._formato)
            if "─" in texto and "/" in texto:
                corpo = texto[2:]
                esquerda = corpo.split("/", 1)[0]
                self.setCurrentBlockState(0 if len(esquerda) >= 23 else 1)
            elif eh_nome:
                self.setCurrentBlockState(1)
            else:
                self.setCurrentBlockState(estado or 1)
            return
        self.setCurrentBlockState(0)


class TextoProvider(LanguageProvider):
    extensions    = [
        '.txt', '.log', '.csv',
        '.ini', '.cfg', '.conf', '.toml',
    ]
    name          = 'Texto'
    outline_mode  = 'none'
    lint          = False
    autocomplete  = 'none'
    spell_check   = True   # verifica texto puro completo em PT-BR

    # barra inferior do Outline — tudo oculto
    status_rotulo_a = ''
    status_rotulo_b = ''
    mostrar_erros   = False
    rotulo_erros    = ''

    def create_highlighter(self, document: QTextDocument) -> QSyntaxHighlighter:
        from CONFIGURA_.gerenciador_tema import tema_global
        highlighter = _RealceCabecalhoTexto(document)
        highlighter.aplicar_tema(tema_global().dados())
        return highlighter

    def folding_fn(self, texto: str, ext: str, proximo_texto: str = '') -> bool:
        """Linhas sem recuo com conteúdo são dobráveis SOMENTE se a próxima
        linha está indentada — evita seta em cada linha do arquivo."""
        if not _RE_TXT_FOLD.match(texto):
            return False
        # Há próximo e ele começa com espaço/tab → bloco indentado abaixo
        return bool(proximo_texto) and (
            proximo_texto.startswith(' ') or proximo_texto.startswith('\t')
        )


LANGUAGE_PROVIDER = TextoProvider()
