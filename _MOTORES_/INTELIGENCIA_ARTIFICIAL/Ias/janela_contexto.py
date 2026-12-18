"""Limita o histórico enviado ao modelo sem alterar o histórico persistido."""

from __future__ import annotations

LIMITE_CARACTERES_HISTORICO = 48_000
_AVISO_HISTORICO_OMITIDO = (
    "[Mensagens antigas omitidas desta solicitação para manter o contexto "
    "dentro do limite do modelo. O histórico completo continua salvo.]"
)


def limitar_historico(
    historico: list[dict],
    limite_caracteres: int = LIMITE_CARACTERES_HISTORICO,
) -> tuple[list[dict], int, int]:
    """Mantém prompts de sistema e o trecho mais recente da conversa.

    Nunca modifica ``historico`` nem descarta a mensagem mais recente, mesmo
    se ela própria exceder o limite. Retorna (mensagens, omitidas, caracteres).
    """
    limite = max(1, int(limite_caracteres))
    sistemas = [
        mensagem
        for mensagem in historico
        if str(mensagem.get("role", "")).casefold() == "system"
    ]
    conversa = [
        mensagem
        for mensagem in historico
        if str(mensagem.get("role", "")).casefold() != "system"
    ]
    tamanho_sistema = sum(
        len(str(mensagem.get("content") or ""))
        for mensagem in sistemas
    )
    reserva_aviso = len(_AVISO_HISTORICO_OMITIDO) if sistemas else 0
    disponivel = max(0, limite - tamanho_sistema - reserva_aviso)

    recentes: list[dict] = []
    tamanho_recente = 0
    for mensagem in reversed(conversa):
        tamanho = len(str(mensagem.get("content") or ""))
        if recentes and tamanho_recente + tamanho > disponivel:
            break
        recentes.insert(0, mensagem)
        tamanho_recente += tamanho
        if tamanho_recente >= disponivel:
            break

    omitidas = len(conversa) - len(recentes)
    if omitidas:
        aviso = dict(sistemas[0]) if sistemas else {
            "role": "system",
            "content": "",
        }
        aviso["content"] = (
            str(aviso.get("content") or "")
            + "\n\n"
            + _AVISO_HISTORICO_OMITIDO
        )
        if sistemas:
            sistemas[0] = aviso
        else:
            sistemas.append(aviso)

    mensagens = sistemas + recentes
    caracteres = sum(
        len(str(mensagem.get("content") or ""))
        for mensagem in mensagens
    )
    return mensagens, omitidas, caracteres
