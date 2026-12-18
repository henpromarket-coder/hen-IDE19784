"""Regras puras para atribuir prioridades únicas aos provedores por papel."""

from __future__ import annotations


def provedores_priorizados(
    slots: list,
    provedores_por_id: dict[str, dict],
) -> list[tuple[int, dict]]:
    if not isinstance(slots, list):
        return []
    resultado = []
    vistos = set()
    for prioridade, provedor_id in enumerate(slots, start=1):
        if not isinstance(provedor_id, str) or provedor_id not in provedores_por_id:
            continue
        if provedor_id in vistos:
            continue
        vistos.add(provedor_id)
        resultado.append((prioridade, provedores_por_id[provedor_id]))
    return resultado


def prioridade_atual(slots: list, provedor_id: str) -> int:
    try:
        return slots.index(provedor_id) + 1
    except ValueError:
        return 0


def normalizar_prioridades(
    slots: list,
    limite: int,
    provedores_validos: set[str],
) -> list[str | None]:
    normalizados: list[str | None] = []
    vistos: set[str] = set()
    for valor in list(slots or [])[:limite]:
        if (
            isinstance(valor, str)
            and valor in provedores_validos
            and valor not in vistos
        ):
            normalizados.append(valor)
            vistos.add(valor)
        else:
            normalizados.append(None)

    while normalizados and normalizados[-1] is None:
        normalizados.pop()
    return normalizados


def ciclar_prioridade(
    slots: list,
    provedor_id: str,
    limite: int,
    provedores_validos: set[str],
) -> tuple[list[str | None], int]:
    """Avança uma célula; prioridades ocupadas são trocadas sem duplicidade."""
    atualizados = normalizar_prioridades(slots, limite, provedores_validos)
    atual = prioridade_atual(atualizados, provedor_id)

    if atual == 0:
        if limite <= 0:
            return atualizados, 0
        if not atualizados:
            atualizados.append(provedor_id)
        else:
            if atualizados[0] is not None:
                livre = next(
                    (
                        indice
                        for indice in range(1, limite)
                        if indice >= len(atualizados)
                        or atualizados[indice] is None
                    ),
                    None,
                )
                if livre is None:
                    raise ValueError(
                        "Não há prioridade livre para inserir o provedor."
                    )
                while len(atualizados) <= livre:
                    atualizados.append(None)
                atualizados[livre] = atualizados[0]
            atualizados[0] = provedor_id
        return normalizar_prioridades(atualizados, limite, provedores_validos), 1

    indice_atual = atual - 1
    proxima = atual + 1 if atual < limite else 0
    if proxima == 0:
        atualizados[indice_atual] = None
        return normalizar_prioridades(atualizados, limite, provedores_validos), 0

    indice_proximo = proxima - 1
    while len(atualizados) <= indice_proximo:
        atualizados.append(None)
    ocupante = atualizados[indice_proximo]
    atualizados[indice_atual] = ocupante
    atualizados[indice_proximo] = provedor_id
    return normalizar_prioridades(atualizados, limite, provedores_validos), proxima
