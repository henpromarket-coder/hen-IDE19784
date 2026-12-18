"""Ajudantes puros do streaming do provedor.

Ficam sem dependência de LangChain para poderem ser testados em qualquer
ambiente (o venv de teste não instala langchain_core).
"""


def texto_do_chunk(chunk) -> str:
    """Extrai o texto de um chunk de streaming.

    ChatGenerationChunk não tem `.content` — o texto mora em
    `chunk.message.content`. Ler `.content` direto quebrava TODO streaming
    com AttributeError e forçava a chamada síncrona em cada resposta.
    """
    conteudo = getattr(chunk, "content", None)
    if conteudo:
        return str(conteudo)
    mensagem = getattr(chunk, "message", None)
    conteudo = getattr(mensagem, "content", "") if mensagem is not None else ""

    return str(conteudo or "")


def limite_menor_para_custo(exc: Exception, limite: int) -> int | None:
    """Devolve um teto de tokens menor quando o provedor recusa por custo.

    Reduzir max_tokens pode resolver `weight_exceeds_budget`; erros de
    orçamento simultâneo não são corrigidos repetindo no mesmo provedor.
    """
    texto = str(exc).lower()
    if "in_flight_budget_exhausted" in texto or "in-flight budget" in texto:
        return None
    if not any(t in texto for t in ("402", "insufficient", "credits", "budget")):
        return None
    limite = int(limite or 0)
    if limite <= 256:
        return None

    return max(256, limite // 2)


def erro_orcamento_simultaneo(exc: Exception | str) -> bool:
    """Indica um limite de requisições concorrentes, não um limite de saldo."""
    texto = str(exc).lower()
    return (
        "in_flight_budget_exhausted" in texto
        or "in-flight budget" in texto
    )


def erro_limite_prompt(exc: Exception | str) -> bool:
    """Indica que o provedor recusou o tamanho do prompt enviado."""
    texto = str(exc).lower()
    return (
        "prompt tokens limit exceeded" in texto
        or "prompt is too long" in texto
        or "context length exceeded" in texto
        or "maximum context length" in texto
        or ("prompt" in texto and "too many" in texto)
    )


def resposta_vazia(exc: Exception | str) -> bool:
    texto = str(exc).casefold()
    return "resposta vazia" in texto or "returned an empty response" in texto


def timeout_provedor(exc: Exception | str) -> bool:
    texto = str(exc).casefold()
    return (
        "read timed out" in texto
        or "timeout" in texto
        or "timed out" in texto
    )


def erro_dependencia_local(exc: Exception | str) -> bool:
    texto = str(exc).casefold()
    return (
        "partially initialized module" in texto
        or "circular import" in texto
        or "module not found" in texto
        or "no module named" in texto
        or "dependency" in texto
    )


def montar_mensagens_requisicao(
    mensagens: list[dict],
    *,
    limite_mensagens: int = 24,
    limite_conteudo_chars: int = 12_000,
) -> list[dict]:
    """Mantém todas as mensagens no disco, mas limita o contexto enviado."""
    sistema = []
    conversa = []
    limite_mensagens = max(4, int(limite_mensagens or 24))
    limite_conteudo_chars = max(1_000, int(limite_conteudo_chars or 12_000))

    for mensagem in mensagens:
        if not isinstance(mensagem, dict):
            continue
        copia = dict(mensagem)
        conteudo = str(copia.get("content") or "")
        if len(conteudo) > limite_conteudo_chars:
            copia["content"] = (
                conteudo[:limite_conteudo_chars]
                + "\n\n[CONTEÚDO ANTIGO REDUZIDO PARA CONTEXTO DA IA]"
            )
        if copia.get("role") == "system":
            sistema.append(copia)
        else:
            conversa.append(copia)

    return sistema + conversa[-limite_mensagens:]
