# 📁 _PAINEL_DIREITO_/Ias/memoria/nos/consolidador.py
"""
Nó consolidador — comprime o histórico quando tokens > 70% do limite.

Responsabilidade única:
    Pega as N mensagens mais antigas (nunca a SystemMessage),
    pede à IA um resumo de 4 linhas e substitui pelo parágrafo curto.
    Resultado: janela de tokens estável em conversas longas.

Roda ANTES do planejador/respondedor — se tokens estiverem OK, é no-op.
Usa papel "principal" — consolidação não exige um papel dedicado.
"""

from __future__ import annotations
from typing import TYPE_CHECKING
from langchain_core.messages import HumanMessage, RemoveMessage, SystemMessage
from langgraph.graph.message import REMOVE_ALL_MESSAGES
from LOG_.log import log
from ...cadeia_provedores import executar_cadeia
from ...ias_Config import provedores_priorizados_com_fallback
from ..provedor import ProvedorHen
if TYPE_CHECKING:
    from ..estado import EstadoHen
# Percentual do limite de tokens que dispara a consolidação.
LIMIAR = 0.70

# Mensagens mais antigas a comprimir por rodada.
N_COMPRIMIR = 10

# Limite padrão — conservador para ser compatível com qualquer modelo.
# Se o modelo for maior (ex: 128k), a consolidação disparará mais tarde.
LIMITE_TOKENS_PADRAO = 32_000

PROMPT_CONSOLIDACAO = """\
Você é um compressor de contexto técnico.
Abaixo estão mensagens antigas de uma conversa sobre o projeto hen IDE (Python/PySide6).
Resuma em NO MÁXIMO 4 linhas, mantendo apenas fatos técnicos com impacto futuro:
decisões tomadas, arquivos modificados, problemas resolvidos.
Descarte conversa sem impacto técnico.

MENSAGENS:
{mensagens}

RESUMO (máx. 4 linhas):"""

# ⚠️  função grande (73 linhas)
def consolidador(state: "EstadoHen") -> dict:
    """
    Nó consolidador.

    Entrada usada:
        state["tokens_estimados"] — contagem tiktoken pré-envio
        state["messages"]         — histórico atual

    Retorna (apenas campos alterados):
        messages — lista sem as N mensagens comprimidas
        resumo   — parágrafo gerado + resumo anterior (acumulado)

    Retorna {} se o limiar não for atingido (no-op).
    """
    tokens = state.get("tokens_estimados", 0)
    limiar = int(LIMITE_TOKENS_PADRAO * LIMIAR)

    if tokens < limiar:
        log.info("memoria/nos/consolidador.py", "consolidador",
                 f"Tokens {tokens} < limiar {limiar} — sem consolidação")

        return {}

    messages = list(state["messages"])
    system_msgs = [m for m in messages if isinstance(m, SystemMessage)]
    outras = [m for m in messages if not isinstance(m, SystemMessage)]

    if len(outras) <= N_COMPRIMIR:
        log.info("memoria/nos/consolidador.py", "consolidador",
                 "Mensagens insuficientes para comprimir")

        return {}

    a_comprimir = outras[:N_COMPRIMIR]
    a_manter = outras[N_COMPRIMIR:]

    texto = "\n".join(
        f"[{m.__class__.__name__}]: {m.content}" for m in a_comprimir
    )

    log.info("memoria/nos/consolidador.py", "consolidador",
             f"Comprimindo {len(a_comprimir)} mensagens via IA...")

    try:
        msgs_ia = [
            SystemMessage(content="Você é um compressor de contexto técnico conciso."),
            HumanMessage(content=PROMPT_CONSOLIDACAO.format(mensagens=texto)),
        ]
        resultado = executar_cadeia(
            "principal",
            provedores_priorizados_com_fallback("principal"),
            msgs_ia,
            lambda cfg, mensagens: ProvedorHen.de_provedor_hen(cfg).invoke(mensagens),
        )
        novo_resumo = resultado.content.strip()
    except Exception as exc:
        log.erro("memoria/nos/consolidador.py", "consolidador",
                 f"Erro ao gerar resumo via IA: {exc} — usando fallback textual")
        # Fallback: extrai as últimas frases de cada mensagem
        linhas = [m.content[:120] for m in a_comprimir if m.content]
        novo_resumo = "Contexto comprimido (fallback): " + " | ".join(linhas[:5])

    resumo_anterior = state.get("resumo", "") or ""
    resumo_final = (
        (resumo_anterior + "\n" + novo_resumo).strip()
        if resumo_anterior
        else novo_resumo
    )

    log.ok("memoria/nos/consolidador.py", "consolidador",
           f"Comprimidas {len(a_comprimir)} msgs — resumo: {len(novo_resumo)} chars")

    return {

        "messages": [
            RemoveMessage(id=REMOVE_ALL_MESSAGES),
            *system_msgs,
            *a_manter,
        ],
        "resumo": resumo_final,
    }
