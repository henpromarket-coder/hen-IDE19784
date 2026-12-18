# 📁 _PAINEL_DIREITO_/Ias/ias_leitor.py
"""
Leitura do projeto com contexto inteligente baseado em AST real.

Estratégia:
  SEMPRE começa com índice AST compacto (poucos tokens).
  A IA pede arquivos específicos com: [VER: caminho/arquivo.py]
  ias_janela.py injeta o conteúdo completo automaticamente.

  Isso evita explodir o contexto mandando 500 arquivos de uma vez.
"""

import json
import os
import subprocess
from pathlib import Path
from COMPARTILHADO_.processos.processo_sem_console import (
    opcoes_processo_sem_console,
)
from .ias_ast_scanner import escanear_projeto, indice_para_ia
# ─────────────────────────────────────────────────────────────────────────────
# Configuração
# ─────────────────────────────────────────────────────────────────────────────

EXTS_TEXTO = {
    ".py", ".js", ".ts", ".jsx", ".tsx",
    ".html", ".css", ".json", ".yaml", ".yml",
    ".md", ".txt", ".toml", ".cfg", ".ini",
    ".env.example", ".sh", ".bat", ".sql",
}

MAX_BYTES_POR_ARQUIVO = 200_000   # 200KB por arquivo
TIMEOUT_INVENTARIO_PACOTES = 60


def listar_pacotes_venv(raiz: Path) -> tuple[list[dict[str, str]], str | None]:
    """Consulta todos os pacotes da .venv do projeto, sem usar o Python da IDE."""
    from COMPARTILHADO_.processos.venv_projeto import python_venv_projeto

    python = python_venv_projeto(str(raiz))
    if not python:
        return [], "A .venv do projeto não está disponível."

    try:
        resultado = subprocess.run(
            [
                python,
                "-m",
                "pip",
                "list",
                "--format=json",
                "--disable-pip-version-check",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=TIMEOUT_INVENTARIO_PACOTES,
            check=False,
            **opcoes_processo_sem_console(capturar_saida=True),
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return [], f"Não foi possível consultar os pacotes da .venv: {exc}"

    if resultado.returncode != 0:
        detalhe = (resultado.stderr or resultado.stdout or "").strip()
        return [], (
            "pip list terminou com código "
            f"{resultado.returncode}"
            + (f": {detalhe}" if detalhe else "")
        )

    try:
        pacotes = json.loads(resultado.stdout)
    except json.JSONDecodeError as exc:
        return [], f"pip list retornou JSON inválido: {exc}"
    if not isinstance(pacotes, list) or any(
        not isinstance(item, dict)
        or not isinstance(item.get("name"), str)
        or not isinstance(item.get("version"), str)
        for item in pacotes
    ):
        return [], "pip list retornou uma estrutura de pacotes inválida."

    return sorted(
        (
            {"nome": item["name"], "versao": item["version"]}
            for item in pacotes
        ),
        key=lambda item: item["nome"].casefold(),
    ), None

# ─────────────────────────────────────────────────────────────────────────────
# Funções principais
# ─────────────────────────────────────────────────────────────────────────────

def descobrir_raiz() -> Path:
    """
    Busca marcador de projeto (.git, .hen, pyproject.toml, setup.py) subindo
    a partir de ias_leitor.py. Fallback: sobe 2 níveis como antes.
    """
    _marcadores = {".git", ".hen", "pyproject.toml", "setup.py"}
    atual = Path(__file__).resolve().parent
    for _ in range(10):
        if any((atual / m).exists() for m in _marcadores):

            return atual

        pai = atual.parent
        if pai == atual:  # chegou na raiz do sistema de arquivos
            break
        atual = pai
    # fallback: comportamento original (2 níveis acima)

    return Path(__file__).resolve().parents[2]

def ler_projeto( raiz: Path, pastas_ignorar: set[str] | None = None, arquivos_ignorar: set[str] | None = None, ) -> dict[str, str]:
    """
    Percorre `raiz` recursivamente e retorna {caminho_absoluto: conteudo}.
    Ignora .hen/, __pycache__, .git, node_modules automaticamente.
    """
    _ignorar_sempre = {".hen", "__pycache__", ".git", "node_modules", ".venv", "venv", ".mypy_cache"}
    pastas_ignorar   = (pastas_ignorar or set()) | _ignorar_sempre
    arquivos_ignorar = arquivos_ignorar or set()
    resultado: dict[str, str] = {}

    for dirpath, dirnames, filenames in os.walk(raiz):
        dirnames[:] = [
            d for d in dirnames
            if d not in pastas_ignorar and not d.startswith(".")
        ]
        for nome in filenames:
            if nome in arquivos_ignorar:
                continue
            caminho = Path(dirpath) / nome
            if caminho.suffix.lower() not in EXTS_TEXTO:
                continue
            try:
                if caminho.stat().st_size > MAX_BYTES_POR_ARQUIVO:
                    continue
                conteudo = caminho.read_text(encoding="utf-8", errors="replace")
                resultado[str(caminho)] = conteudo
            except Exception:
                continue

    return resultado

# ⚠️  except genérico vazio
def resumo_para_ia( arquivos: dict[str, str], raiz: Path, hen=None, ) -> str:
    """
    Gera SEMPRE o índice AST compacto.
    A IA usa [VER: arquivo.py] para pedir o código completo quando precisar.
    Se hen for passado, salva o grafo de deps em .hen/dependencias.json.
    Se existir hen_contexto.md na raiz do projeto, injeta no início do contexto.
    """
    if not arquivos:

        return ""

    projeto_ast = escanear_projeto(raiz, arquivos)
    if hen:
        try:
            hen.salvar_deps(projeto_ast.para_dict())
        except Exception:
            pass

    indice = indice_para_ia(projeto_ast, raiz)

    # Injeta hen_contexto.md se existir na raiz do projeto
    ctx_path = raiz / "hen_contexto.md"
    if ctx_path.exists():
        try:
            ctx = ctx_path.read_text(encoding="utf-8", errors="replace").strip()
            if ctx:
                indice = (
                    "## Documentação do Projeto (hen_contexto.md)\n"
                    + ctx
                    + "\n\n---\n\n"
                    + indice
                )
        except Exception:
            pass

    return indice

def conteudo_arquivo(caminho: str) -> str:
    """
    Retorna o conteúdo COMPLETO de um arquivo para injeção sob demanda.
    Chamado quando a IA usa [VER: arquivo.py].
    Sem limite de linhas — a IA precisa ver o arquivo inteiro.
    """
    try:

        return Path(caminho).read_text(encoding="utf-8", errors="replace")

    except Exception as e:

        return f"# Erro ao ler {caminho}: {e}"

def conteudo_multiplos(caminhos: list[str], raiz: Path) -> str:
    """
    Injeta múltiplos arquivos de uma vez no contexto.
    Usado quando a IA pede vários arquivos ou o usuário arrasta vários.
    """
    partes = []
    for caminho in caminhos:
        try:
            rel = str(Path(caminho).relative_to(raiz))
        except ValueError:
            rel = Path(caminho).name
        conteudo = conteudo_arquivo(caminho)
        partes.append(f"## {rel}\n```\n{conteudo}\n```")

    return "\n\n".join(partes)
