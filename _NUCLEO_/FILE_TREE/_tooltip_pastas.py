# 📁 _NUCLEO_/FILE_TREE/_tooltip_pastas.py
"""Helpers sem dependência de Qt para tooltips de estatísticas de pastas."""

import os
import time
from collections.abc import Callable


def _chave_caminho(caminho: str) -> str:
    return os.path.normcase(os.path.abspath(caminho))


def contar_conteudo_pasta(
    caminho: str,
    limite: int = 20_000,
    cancelado: Callable[[], bool] | None = None,
) -> dict | None:
    """Conta itens e bytes sem seguir links simbólicos; ``None`` indica cancelamento."""
    pastas = arquivos = tamanho = visitados = 0
    truncado = False
    pilha = [caminho]

    while pilha:
        if cancelado is not None and cancelado():
            return None
        atual = pilha.pop()
        try:
            with os.scandir(atual) as entradas:
                for entrada in entradas:
                    if cancelado is not None and cancelado():
                        return None
                    if visitados >= limite:
                        truncado = True
                        break
                    visitados += 1
                    try:
                        if entrada.is_dir(follow_symlinks=False):
                            pastas += 1
                            pilha.append(entrada.path)
                        elif entrada.is_file(follow_symlinks=False):
                            arquivos += 1
                            tamanho += entrada.stat(follow_symlinks=False).st_size
                    except OSError:
                        continue
        except OSError:
            continue
        if truncado:
            break

    return {
        "pastas": pastas,
        "arquivos": arquivos,
        "bytes": tamanho,
        "truncado": truncado,
    }


def formatar_resumo_pasta(
    resultado: dict,
    formatar_tamanho: Callable[[int], str],
) -> str:
    if resultado["truncado"]:
        contagens = (
            f"≥ {resultado['pastas']} pastas • "
            f"≥ {resultado['arquivos']} arquivos"
        )
        tamanho = f"≥ {formatar_tamanho(resultado['bytes'])}"
        aviso = "<br><i>Contagem e tamanho parciais: limite de segurança atingido.</i>"
        return f"{contagens}<br>{tamanho}{aviso}"

    if resultado["pastas"] == 0 and resultado["arquivos"] == 0:
        return "Pasta vazia • 0 B"

    contagens = (
        f"{resultado['pastas']} pastas • "
        f"{resultado['arquivos']} arquivos"
    )
    return f"{contagens}<br>{formatar_tamanho(resultado['bytes'])}"


class CacheTooltipPastas:
    """Cache em memória com expiração TTL e invalidação por caminho."""

    def __init__(self, ttl: float = 20.0, relogio: Callable[[], float] = time.monotonic):
        self._ttl = ttl
        self._relogio = relogio
        self._itens: dict[str, tuple[float, str]] = {}

    def obter(self, caminho: str) -> str | None:
        chave = _chave_caminho(caminho)
        item = self._itens.get(chave)
        if item is None:
            return None
        instante, resultado = item
        if self._relogio() - instante >= self._ttl:
            self._itens.pop(chave, None)
            return None
        return resultado

    def guardar(self, caminho: str, texto: str) -> None:
        self._itens[_chave_caminho(caminho)] = (self._relogio(), texto)

    def invalidar(self, caminho: str | None = None) -> None:
        if caminho is None:
            self._itens.clear()
            return
        alvo = _chave_caminho(caminho)
        for chave in tuple(self._itens):
            try:
                comum = os.path.commonpath((alvo, chave))
            except ValueError:
                continue
            if comum == alvo or comum == chave:
                self._itens.pop(chave, None)
