"""Persistência do transcript principal da IA por projeto."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path


_NOME_HISTORICO = "chat_historico.json"
_LIMITE_MENSAGENS_PERSISTIDAS = 80


def caminho_historico_chat(raiz: Path) -> Path:
    return Path(raiz) / ".hen" / "ia" / _NOME_HISTORICO


def carregar_historico_chat(caminho: Path) -> list[dict]:
    if not caminho.exists():
        return []
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    if not isinstance(dados, list):
        raise ValueError(f"Formato inválido no histórico de chat: {caminho}")
    mensagens = [item for item in dados if isinstance(item, dict)]
    return mensagens[-_LIMITE_MENSAGENS_PERSISTIDAS:]


def salvar_historico_chat(caminho: Path, mensagens: list[dict]) -> int:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    persistidas = [
        mensagem
        for mensagem in mensagens
        if isinstance(mensagem, dict) and mensagem.get("role") != "system"
    ][-_LIMITE_MENSAGENS_PERSISTIDAS:]

    descritor, temporario = tempfile.mkstemp(
        prefix=f".{caminho.name}.",
        suffix=".tmp",
        dir=caminho.parent,
    )
    try:
        with os.fdopen(descritor, "w", encoding="utf-8") as arquivo:
            json.dump(persistidas, arquivo, ensure_ascii=False, indent=2)
            arquivo.flush()
            os.fsync(arquivo.fileno())
        os.replace(temporario, caminho)
    finally:
        if os.path.exists(temporario):
            os.unlink(temporario)

    return len(persistidas)


def remover_historico_legado(raiz: Path) -> None:
    caminho_legado = Path(raiz) / ".hen" / _NOME_HISTORICO
    caminho_legado.unlink(missing_ok=True)
