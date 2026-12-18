"""Formatação independente de Qt para o registro de atividades."""

from __future__ import annotations

import difflib
from html import escape
from pathlib import Path


def nome_atividade(cmd: str, arg: str) -> str:
    cmd = cmd.upper()
    argumento = str(arg or "").strip()
    if cmd in {"CRIAR", "EDITAR", "PATCH", "DELETAR", "DEL", "LER", "LISTAR"}:
        nome = Path(argumento.replace("\\", "/")).name or argumento
        verbos = {
            "CRIAR": "Criou",
            "EDITAR": "Editou",
            "PATCH": "Editou",
            "DELETAR": "Removeu",
            "DEL": "Removeu",
            "LER": "Leu",
            "LISTAR": "Listou",
        }
        return f"{verbos[cmd]} {nome}"
    if cmd == "BUSCAR":
        return f"Buscou '{argumento}'"
    if cmd in {"RUN", "PWSH", "GIT", "EXEC"}:
        return f"Executou: {argumento}" if argumento else "Executou um comando"
    if cmd == "PIP":
        return f"Instalou {argumento}"
    if cmd == "PACOTES":
        return f"Consultou pacotes: {argumento}"
    return f"Executou {cmd.lower()}: {argumento}".rstrip(": ")


def categoria_atividade(cmd: str) -> str:
    cmd = cmd.upper()
    if cmd in {"CRIAR", "EDITAR", "PATCH", "DELETAR", "DEL", "LER", "LISTAR"}:
        return "arquivos"
    if cmd in {"RUN", "PWSH", "GIT", "EXEC"}:
        return "comandos"
    if cmd == "BUSCAR":
        return "buscas"
    if cmd in {"PIP", "PACOTES"}:
        return "pacotes"
    return cmd.lower()


def rotulo_operacao(cmd: str, arg: str, quantidade_no_grupo: int) -> str:
    if quantidade_no_grupo > 1:
        return nome_atividade(cmd, arg)
    categoria = categoria_atividade(cmd)
    if categoria == "arquivos":
        argumento = str(arg or "").replace("\\", "/").rstrip("/")
        return Path(argumento).name or argumento
    if categoria in {"comandos", "buscas"}:
        return str(arg or "").strip()
    return nome_atividade(cmd, arg)


def texto_detalhe(texto: str) -> str:
    linhas = str(texto or "").splitlines()
    if len(linhas) > 30:
        linhas = linhas[:30] + ["… (saída limitada a 30 linhas)"]
    return "\n".join(linhas)


def contar_linhas_diff(antes: str, depois: str) -> tuple[int, int]:
    linhas_antes = str(antes or "").splitlines()
    linhas_depois = str(depois or "").splitlines()
    adicionadas = 0
    removidas = 0
    for operacao, a1, a2, d1, d2 in difflib.SequenceMatcher(
        a=linhas_antes,
        b=linhas_depois,
        autojunk=False,
    ).get_opcodes():
        if operacao in {"replace", "insert"}:
            adicionadas += d2 - d1
        if operacao in {"replace", "delete"}:
            removidas += a2 - a1
    return adicionadas, removidas


def diff_texto(antes: str, depois: str) -> str:
    linhas = list(
        difflib.unified_diff(
            str(antes or "").splitlines(),
            str(depois or "").splitlines(),
            fromfile="antes",
            tofile="depois",
            lineterm="",
        )
    )
    return texto_detalhe("\n".join(linhas))


def resumo_grupo(
    categoria: str,
    operacoes: list[dict],
    adicionadas: int = 0,
    removidas: int = 0,
    cor_adicao: str = "#a6e3a1",
    cor_remocao: str = "#f38ba8",
) -> str:
    if not operacoes:
        return "Trabalhando..."

    if categoria == "arquivos":
        verbos = {
            "CRIAR": ("Criou", "arquivo", "arquivos"),
            "EDITAR": ("Editou", "arquivo", "arquivos"),
            "PATCH": ("Editou", "arquivo", "arquivos"),
            "DELETAR": ("Removeu", "arquivo", "arquivos"),
            "DEL": ("Removeu", "arquivo", "arquivos"),
            "LER": ("Leu", "arquivo", "arquivos"),
            "LISTAR": ("Listou", "pasta", "pastas"),
        }
        if len(operacoes) == 1:
            texto = escape(
                nome_atividade(operacoes[0]["cmd"], operacoes[0]["arg"])
            )
        else:
            contagens: dict[str, int] = {}
            ordem: list[str] = []
            for operacao in operacoes:
                verbo = (
                    "EDITAR" if operacao["cmd"] == "PATCH"
                    else operacao["cmd"]
                )
                if verbo not in contagens:
                    contagens[verbo] = 0
                    ordem.append(verbo)
                contagens[verbo] += 1
            partes = []
            for indice, verbo in enumerate(ordem):
                acao, singular, plural = verbos[verbo]
                quantidade = contagens[verbo]
                nome = singular if quantidade == 1 else plural
                if indice:
                    acao = acao.lower()
                partes.append(f"{acao} {quantidade} {nome}")
            texto = ", ".join(partes)
        if adicionadas or removidas:
            texto += (
                f' <span style="color:{cor_adicao}">+{adicionadas}</span>'
                f' <span style="color:{cor_remocao}">-{removidas}</span>'
            )
        return texto

    if categoria == "comandos":
        if len(operacoes) == 1:
            return escape(
                nome_atividade(operacoes[0]["cmd"], operacoes[0]["arg"])
            )
        return f"Executou {len(operacoes)} comandos"

    if categoria == "buscas":
        if len(operacoes) == 1:
            operacao = operacoes[0]
            consulta = escape(str(operacao["arg"]).strip())
            arquivos = set(operacao.get("arquivos", ()))
            if arquivos:
                quantidade = len(arquivos)
                sufixo = "arquivo" if quantidade == 1 else "arquivos"
                return f"Buscou '{consulta}' em {quantidade} {sufixo}"
            return f"Buscou '{consulta}'"
        return f"Buscou em {len(operacoes)} consultas"

    if categoria == "agentes":
        if len(operacoes) == 1:
            return escape(operacoes[0]["arg"])
        return f"Pensou em {len(operacoes)} etapas"

    if len(operacoes) == 1:
        return escape(
            nome_atividade(operacoes[0]["cmd"], operacoes[0]["arg"])
        )
    return f"Executou {len(operacoes)} ações"
