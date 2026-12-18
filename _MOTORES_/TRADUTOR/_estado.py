# 📁 _MOTORES_/TRADUTOR/_estado.py
"""Estado global em memória do tradutor, compartilhado por todas as superfícies."""

from __future__ import annotations

from threading import RLock

_lock = RLock()
_ativo = True


def traducao_ativa() -> bool:
    """Informa se as próximas mensagens devem ser traduzidas."""
    with _lock:
        return _ativo


def definir_traducao_ativa(ativo: bool) -> None:
    """Ativa ou desativa a tradução para todas as superfícies da sessão."""
    if not isinstance(ativo, bool):
        raise TypeError("traducao_ativa precisa ser bool.")
    global _ativo
    with _lock:
        _ativo = ativo
