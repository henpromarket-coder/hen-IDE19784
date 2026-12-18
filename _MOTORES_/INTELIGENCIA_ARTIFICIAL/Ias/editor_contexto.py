from __future__ import annotations

import pathlib


def formatar_diagnosticos_editor(
    caminho: str | None,
    diagnosticos: list[dict] | None,
    modificado: bool,
) -> str:
    """Cria contexto compacto dos erros atuais sem anexar o código-fonte."""
    itens = []
    for item in diagnosticos or []:
        if not isinstance(item, dict):
            continue
        try:
            linha = int(item.get("linha", 0))
        except (TypeError, ValueError):
            continue
        if linha < 1:
            continue
        severidade = str(item.get("severidade") or "error").casefold()
        if severidade not in {"error", "warning"}:
            severidade = "error"
        mensagem = " ".join(str(item.get("mensagem") or "").split())
        itens.append((linha, severidade, mensagem[:400]))

    if not itens:
        return ""

    itens.sort(key=lambda item: (item[0], item[1], item[2]))
    nome = pathlib.PurePath(str(caminho or "")).name or "(arquivo sem nome)"
    linhas = [
        "## Diagnósticos atuais do editor",
        f"Arquivo em foco: {nome}",
        "Use esses diagnósticos ao corrigir este arquivo. Corrija os erros antes "
        "de executá-lo e valide novamente depois da edição.",
    ]
    if modificado:
        linhas.append(
            "O buffer tem alterações não salvas. Não execute a cópia em disco "
            "como se fosse o conteúdo atual."
        )
    for linha, severidade, mensagem in itens[:30]:
        detalhe = mensagem or "sem descrição"
        linhas.append(f"- Linha {linha} [{severidade}]: {detalhe}")
    if len(itens) > 30:
        linhas.append(f"- Mais {len(itens) - 30} diagnóstico(s) omitido(s).")
    return "\n".join(linhas)
