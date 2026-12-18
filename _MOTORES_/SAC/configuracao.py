# 📁 _MOTORES_/SAC/configuracao.py
"""Preferências globais do SAC, persistidas na pasta de configuração da IDE."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from threading import RLock
from typing import Any

_PADRAO = {
    "indice": {
        "extensoes_texto": [
            ".py", ".md", ".txt", ".rst", ".html", ".htm", ".css", ".scss",
            ".js", ".ts", ".jsx", ".tsx", ".json", ".yaml", ".yml", ".toml",
            ".sh", ".bat", ".sql",
        ],
        "pastas_ignorar": [],
    },
    "formatar": {
        "pastas_fixas_ignorar": [
            ".git", ".hen", ".venv", "venv", "env", "__pycache__",
            "node_modules", ".mypy_cache", ".pytest_cache",
        ],
        "pastas_ignorar": [],
        "arquivos_ignorar": [],
        "palavras_pulo_linha": ["return", "raise", "yield"],
        "stdlib_modulos": [],
        "prefixos_modulos_locais": ["_", "APP"],
    },
    "documentador": {
        "extensoes_docaveis": [
            ".py", ".md", ".txt", ".rst", ".html", ".htm", ".css", ".scss",
            ".js", ".ts", ".jsx", ".tsx", ".json", ".yaml", ".yml", ".toml",
            ".sh", ".bat", ".sql",
        ],
        "min_arquivos_pasta": 1,
        "system_prompt_docstrings": (
            "Você é um assistente técnico que escreve docstrings Google em "
            "português. Responda apenas com a docstring."
        ),
    },
    "diagnostico": {"limite_linhas_funcao": 50},
    "cabecalhos": {
        "nome": True,
        "marcador": "ao:",
        "texto": "hen-IDE feita por Brasileiros \npara Brasileiros!",
        "extensoes": [".hen", ".py", ".txt", ".md", ".html", ".js"],
    },
}

CODIGOS_TAG_CABECALHO = (
    "al", "vo", "po", "ao", "ca", "co", "ba", "ve", "ra", "ro", "mm", "la",
)
_RE_MARCADOR_CABECALHO = re.compile(r"^([a-z]{2})([:;])$")


def normalizar_marcador_cabecalho(valor) -> str:
    """Aceita False, None, "al:" ou "al;" e devolve o marcador válido."""
    if not isinstance(valor, str):
        return ""
    valor = valor.strip()
    coincidencia = _RE_MARCADOR_CABECALHO.match(valor)
    if not coincidencia or coincidencia.group(1) not in CODIGOS_TAG_CABECALHO:
        return ""
    return f"{coincidencia.group(1)}{coincidencia.group(2)}"


_instancia: "ConfiguracaoSAC | None" = None
_lock = RLock()


def _caminho_configuracao() -> Path:
    from CONFIGURA_ import PASTA_CONFIGURACOES

    return Path(PASTA_CONFIGURACOES) / "sac.json"


def _ler_json_com_comentarios(caminho: Path) -> Any:
    """Lê JSON aceitando comentários // fora de strings (como nucleo.json)."""
    texto = caminho.read_text(encoding="utf-8-sig")
    texto = re.sub(
        r'"(?:[^"\\]|\\.)*"|//[^\n]*',
        lambda m: m.group(0) if m.group(0).startswith('"') else '',
        texto,
    )
    return json.loads(texto)


class ConfiguracaoSAC:
    """Leitura e gravação segura das preferências globais do SAC."""

    def __init__(self, caminho: Path | None = None):
        self._caminho = caminho or _caminho_configuracao()
        self._dados = self._carregar()
        self._assinatura = self._assinatura_arquivo()

    def _assinatura_arquivo(self) -> tuple[int, int] | None:
        try:
            info = self._caminho.stat()
        except OSError:
            return None
        return info.st_mtime_ns, info.st_size

    def recarregar(self) -> None:
        """Refaz a leitura do arquivo em disco."""
        self._dados = self._carregar()
        self._assinatura = self._assinatura_arquivo()

    def _recarregar_se_mudou(self) -> None:
        atual = self._assinatura_arquivo()
        if atual is None and self._assinatura is not None:
            return
        if atual != self._assinatura:
            self.recarregar()

    def _carregar(self) -> dict[str, Any]:
        dados = json.loads(json.dumps(_PADRAO))
        candidatos = [self._caminho]
        if not self._caminho.exists():
            legacy = self._caminho.with_name("nucleo.json")
            if legacy.exists():
                candidatos.append(legacy)
            try:
                from CONFIGURA_ import ARQUIVO_SAC_PADRAO

                padrao = Path(ARQUIVO_SAC_PADRAO)
                if padrao.exists():
                    candidatos.append(padrao)
            except Exception:
                pass

        salvo = None
        for candidato in candidatos:
            if not candidato.exists():
                continue
            try:
                salvo = _ler_json_com_comentarios(candidato)
                break
            except FileNotFoundError:
                continue
            except (OSError, json.JSONDecodeError) as exc:
                from LOG_.log import log
                log.erro("configuracao.py", "_carregar", str(exc))
                return dados

        if salvo is None:
            return dados
        if isinstance(salvo, dict):
            for secao, valores in salvo.items():
                if isinstance(valores, dict):
                    dados.setdefault(secao, {}).update(valores)
            cabecalhos_salvos = salvo.get("cabecalhos")
            if isinstance(cabecalhos_salvos, dict):
                if "marcador" not in cabecalhos_salvos:
                    marcador_legado = (
                        cabecalhos_salvos.get("nome_marcador")
                        or cabecalhos_salvos.get("texto_marcador")
                    )
                    dados["cabecalhos"]["marcador"] = (
                        normalizar_marcador_cabecalho(marcador_legado)
                        if marcador_legado
                        else False
                    )
        return dados

    def obter(self, secao: str, chave: str, padrao=None):
        self._recarregar_se_mudou()
        return self._dados.get(secao, {}).get(chave, padrao)

    def salvar(self, valores: dict[str, Any]) -> None:
        self._recarregar_se_mudou()
        for secao, campos in valores.items():
            if isinstance(campos, dict):
                self._dados.setdefault(secao, {}).update(campos)
        self._caminho.parent.mkdir(parents=True, exist_ok=True)
        temporario = self._caminho.with_suffix(".json.tmp")
        temporario.write_text(
            json.dumps(self._dados, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        os.replace(temporario, self._caminho)
        self._assinatura = self._assinatura_arquivo()


def sac_config_global() -> ConfiguracaoSAC:
    """Retorna o gerenciador único das preferências SAC."""
    global _instancia
    with _lock:
        if _instancia is None:
            _instancia = ConfiguracaoSAC()
        return _instancia
