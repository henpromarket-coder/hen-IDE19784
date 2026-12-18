# 📁 _PAINEL_DIREITO_/Ias/memoria/nos/respondedor.py
"""
Nó respondedor — IA principal. Sempre executado.

Monta o payload completo (system + contextos + histórico),
chama o ProvedorHen para papel "principal" e devolve AIMessage.

Usa provedor_para_papel("principal") de ias_Config.py — mesma
fonte de verdade que o IAWorker atual. Zero duplicação.

Streaming: aceita 'config: RunnableConfig' injetado pelo LangGraph,
repassa ao provedor.stream() para que on_llm_new_token dispare os
callbacks registrados em GrafoWorker (→ Signal chunk_emitido).
"""

from __future__ import annotations
from typing import TYPE_CHECKING
from langchain_core.messages import AIMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from LOG_.log import log
from ...cadeia_provedores import executar_cadeia
from ...ias_Config import provedores_priorizados_com_fallback
from ..provedor import ProvedorHen
if TYPE_CHECKING:
    from ..estado import EstadoHen
_SYSTEM_BASE = """\
Você é o assistente de programação da IDE hen (Python + PySide6).
Você é técnico, direto e profissional. Este projeto é 100% desktop.
Nunca sugira soluções web, frameworks web ou aplicações mobile.

REGRAS OBRIGATÓRIAS:
- Mostre ANTES e DEPOIS ao entregar código — nunca o arquivo inteiro.
- Marque com [INFORMAÇÃO NÃO CONFIRMADA] qualquer suposição.
- Nunca antecipe implementações sem instrução explícita.
- Nunca use print() — use log.info() / log.erro() / log.ok().
- Todo processamento pesado em QThread — nunca na thread principal.
- Operação autônoma: agir com HEN-* → receber resultado real → continuar.
- Máximo de 8 passos por tarefa.
- Nunca diga que criou/editou antes de o resultado confirmar."""

_TEMPLATE_SYSTEM = """\
{base}

=== CONTEXTO DO PROJETO ===
{contexto_projeto}

=== CONTEXTO SEMÂNTICO RELEVANTE ===
{contexto_semantico}

=== RESUMO DE SESSÕES ANTERIORES ===
{resumo}"""

def respondedor(state: "EstadoHen", config: RunnableConfig = None) -> dict:
    """
    Nó respondedor.

    Parâmetros:
        state  — estado do grafo
        config — injetado pelo LangGraph com os callbacks de GrafoWorker
                 (inclui _EmissorChunk que dispara Signal chunk_emitido)

    Entrada usada:
        state["messages"]            — histórico (inclui plano se planejador rodou)
        state["contexto_projeto"]    — resumo.md + índice
        state["contexto_semantico"]  — trechos FAISS
        state["resumo"]              — consolidação de mensagens antigas

    Retorna:
        messages — AIMessage name="respondedor" com resposta completa
        fase     — "respondendo"
    """
    system_content = _TEMPLATE_SYSTEM.format(
        base=_SYSTEM_BASE,
        contexto_projeto=state.get("contexto_projeto", "") or "",
        contexto_semantico=state.get("contexto_semantico", "") or "",
        resumo=state.get("resumo", "") or "",
    )

    mensagens = list(state["messages"])
    prompt_panel = "\n\n".join(
        str(getattr(msg, "content", "") or "")
        for msg in mensagens
        if isinstance(msg, SystemMessage)
        and str(getattr(msg, "content", "") or "").strip()
    )
    if prompt_panel:
        system_content = (
            prompt_panel
            + "\n\n"
            + system_content
        )
    msgs_para_ia = [SystemMessage(content=system_content)] + [
        msg for msg in mensagens if not isinstance(msg, SystemMessage)
    ]

    log.info("memoria/nos/respondedor.py", "respondedor",
             f"Enviando {len(msgs_para_ia)} msgs para IA principal...")

    candidatos = provedores_priorizados_com_fallback("principal")

    def executar_stream(cfg: dict, mensagens: list):
        provedor = ProvedorHen.de_provedor_hen(cfg)
        if len(candidatos) == 1:
            stream_config = config
        else:
            stream_config = {"callbacks": []} if config is not None else None
        stream_kwargs = (
            {"config": stream_config}
            if stream_config is not None
            else {}
        )
        return list(provedor.stream(mensagens, **stream_kwargs))

    def texto_chunks(chunks: list) -> str:
        return "".join(str(chunk.content or "") for chunk in chunks)

    chunks = executar_cadeia(
        "principal",
        candidatos,
        msgs_para_ia,
        executar_stream,
        extrair_conteudo=texto_chunks,
    )
    conteudo = texto_chunks(chunks)

    if len(candidatos) > 1 and config is not None:
        callbacks = (
            config.get("callbacks", [])
            if isinstance(config, dict)
            else []
        )
        if not isinstance(callbacks, (list, tuple)):
            callbacks = getattr(callbacks, "handlers", [callbacks])
        for chunk in chunks:
            token = str(chunk.content or "")
            if token:
                for callback in callbacks:
                    callback.on_llm_new_token(token)

    log.ok("memoria/nos/respondedor.py", "respondedor",
           f"Resposta recebida ({len(conteudo)} chars)")

    return {

        "fase": "respondendo",
        "messages": [AIMessage(content=conteudo, name="respondedor")],
    }
