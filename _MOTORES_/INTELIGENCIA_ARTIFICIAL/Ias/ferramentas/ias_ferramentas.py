# _PAINEL_DIREITO_/Ias/ias_ferramentas.py
"""
Funções puras de acesso ao disco e ao terminal do projeto.

Nenhuma dependência de Qt. Todas recebem `raiz: pathlib.Path` como primeiro
argumento e retornam dict com chave "ok" booleana — nunca lançam exceção.

Regras gerais
─────────────
• Caminhos sempre relativos à raiz — absolutos são rejeitados.
• Backups sempre em raiz/.hen/backups/<timestamp>_<nome>.
• Logging via log.info() / log.erro() — nunca print().
"""

import datetime
import difflib
import os
import pathlib
import re
import shlex
import subprocess
import shutil
import tokenize
import uuid

from LOG_.log import log
from COMPARTILHADO_.processos.processo_sem_console import opcoes_processo_sem_console

_MOD = "ias_ferramentas.py"


# ── Helpers internos ──────────────────────────────────────────────────────────

def _backup(raiz: pathlib.Path, alvo: pathlib.Path) -> pathlib.Path:
    """Cria backup obrigatório e falha explicitamente se não conseguir."""
    pasta_bak = raiz / ".hen" / "backups"
    pasta_bak.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    nome_bak = f"{ts}_{uuid.uuid4().hex[:8]}_{alvo.name}"
    destino = pasta_bak / nome_bak
    shutil.copy2(alvo, destino)
    log.info(_MOD, "_backup", f"Backup: {nome_bak}")
    todos = sorted(
        (p for p in pasta_bak.iterdir() if p.is_file()),
        key=lambda p: p.stat().st_mtime,
    )
    for antigo in todos[:max(0, len(todos) - 50)]:
        try:
            antigo.unlink()
        except OSError as exc:
            log.erro(_MOD, "_backup", f"Falha ao remover backup antigo {antigo.name}: {exc}")
    return destino


def _resultado(
    tool: str,
    *,
    ok: bool,
    path: str = "",
    summary: str = "",
    detail: str = "",
    files_changed: list[str] | None = None,
    error: str | None = None,
    **extra,
) -> dict:
    """Contrato único consumido por histórico, UI e pipeline."""
    return {
        "ok": ok,
        "tool": tool,
        "path": path,
        "summary": summary,
        "detail": detail,
        "files_changed": files_changed or [],
        "error": error,
        # Chaves antigas permanecem para compatibilidade temporária.
        "erro": error,
        **extra,
    }


def _resolver_seguro(raiz: pathlib.Path, caminho: str, *, permitir_raiz: bool = False) -> pathlib.Path:
    """Resolve um caminho e garante que ele permaneça dentro de raiz."""
    if not isinstance(caminho, str) or not caminho.strip():
        raise ValueError("caminho vazio ou inválido")
    bruto = pathlib.Path(caminho.strip())
    if bruto.is_absolute() or bruto.drive:
        raise ValueError("caminho absoluto não permitido")
    raiz_res = raiz.resolve()
    destino = (raiz_res / bruto).resolve(strict=False)
    if not destino.is_relative_to(raiz_res):
        raise PermissionError("caminho fora da raiz do projeto")
    if destino == raiz_res and not permitir_raiz:
        raise ValueError("a raiz do projeto não é um arquivo válido")
    # Um symlink existente que aponta para fora já foi eliminado pelo resolve().
    return destino


def _validar_relativo(caminho: str) -> str | None:
    """Compatibilidade: valida sintaxe relativa sem conhecer a raiz."""
    try:
        p = pathlib.Path(caminho)
        if p.is_absolute() or p.drive:
            return "caminho absoluto não permitido"
        if any(parte == ".." for parte in p.parts):
            return "caminho fora da raiz do projeto"
    except (TypeError, ValueError):
        return "caminho inválido"
    return None


# ── API pública ───────────────────────────────────────────────────────────────

def criar_arquivo(raiz: pathlib.Path, caminho: str, conteudo: str) -> dict:
    """
    Cria (ou substitui) um arquivo relativo a raiz.

    • Cria pastas intermediárias automaticamente (mkdir parents).
    • Se o arquivo já existir: backup em .hen/backups/ antes de sobrescrever.

    Retorna
    -------
    {"ok": True, "caminho": str}  — sucesso
    {"ok": False, "erro": str}    — falha
    """
    try:
        destino = _resolver_seguro(raiz, caminho)

        if destino.exists():
            _backup(raiz, destino)

        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(conteudo, encoding="utf-8")
        log.info(_MOD, "criar_arquivo", f"Criado: {caminho}")
        return _resultado("CRIAR", ok=True, path=caminho,
                          summary="Arquivo criado com sucesso",
                          files_changed=[caminho])

    except Exception as exc:
        log.erro(_MOD, "criar_arquivo", str(exc))
        return _resultado("CRIAR", ok=False, path=caminho,
                          summary="Falha ao criar arquivo", error=str(exc))


def deletar_arquivo(raiz: pathlib.Path, caminho: str) -> dict:
    """
    Deleta um arquivo relativo a raiz.

    • Backup obrigatório em .hen/backups/ antes de apagar.

    Retorna
    -------
    {"ok": True}                 — sucesso
    {"ok": False, "erro": str}   — falha
    """
    try:
        alvo = _resolver_seguro(raiz, caminho)
        if not alvo.exists():
            return _resultado("DEL", ok=False, path=caminho,
                              summary="Arquivo não encontrado",
                              error=f"arquivo não encontrado: {caminho}")

        _backup(raiz, alvo)
        alvo.unlink()
        log.info(_MOD, "deletar_arquivo", f"Deletado: {caminho}")
        return _resultado("DEL", ok=True, path=caminho,
                          summary="Arquivo deletado com sucesso",
                          files_changed=[caminho])

    except Exception as exc:
        log.erro(_MOD, "deletar_arquivo", str(exc))
        return _resultado("DEL", ok=False, path=caminho,
                          summary="Falha ao deletar arquivo", error=str(exc))


def ler_arquivo(raiz: pathlib.Path, caminho: str) -> dict:
    """
    Lê o conteúdo de um arquivo relativo a raiz (UTF-8, fallback latin-1).

    Retorna
    -------
    {"ok": True, "conteudo": str}  — sucesso
    {"ok": False, "erro": str}     — falha
    """
    try:
        alvo = _resolver_seguro(raiz, caminho)
        if not alvo.exists():
            return _resultado("LER", ok=False, path=caminho,
                              summary="Arquivo não encontrado",
                              error=f"arquivo não encontrado: {caminho}")

        try:
            conteudo = alvo.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            conteudo = alvo.read_text(encoding="latin-1")

        log.info(_MOD, "ler_arquivo", f"Lido: {caminho} ({len(conteudo)} chars)")
        return _resultado("LER", ok=True, path=caminho,
                          summary="Arquivo lido com sucesso", conteudo=conteudo)

    except Exception as exc:
        log.erro(_MOD, "ler_arquivo", str(exc))
        return _resultado("LER", ok=False, path=caminho,
                          summary="Falha ao ler arquivo", error=str(exc))


def executar_comando(raiz: pathlib.Path, comando: str, terminal_widget) -> None:
    """
    Envia o comando para o terminal_widget do projeto via método público.

    Não executa subprocess direto — roteia pelo terminal Qt existente.
    Se terminal_widget for None, loga o erro e retorna sem ação.

    Métodos tentados em ordem
    ─────────────────────────
    enviar_comando(cmd)  →  run_command(cmd)  →  send_input(cmd + "\\n")
    """
    if terminal_widget is None:
        log.erro(
            _MOD, "executar_comando",
            f"terminal_widget é None — comando não enviado: {comando!r}",
        )
        return

    try:
        if hasattr(terminal_widget, "enviar_comando"):
            terminal_widget.enviar_comando(comando)
        elif hasattr(terminal_widget, "run_command"):
            terminal_widget.run_command(comando)
        elif hasattr(terminal_widget, "send_input"):
            terminal_widget.send_input(comando + "\n")
        else:
            log.erro(
                _MOD, "executar_comando",
                f"terminal_widget ({type(terminal_widget).__name__}) não possui "
                "método de envio reconhecido (enviar_comando / run_command / send_input)",
            )
            return

        log.info(_MOD, "executar_comando", f"Comando enviado: {comando!r}")

    except Exception as exc:
        log.erro(_MOD, "executar_comando", str(exc))


def executar_comando_isolado(
    raiz: pathlib.Path,
    comando: str | list[str],
    *,
    timeout: float = 120.0,
    shell: bool = False,
    ao_criar_processo=None,
) -> dict:
    """Executa um comando em subprocesso próprio, sem usar terminal interativo."""
    erro_sintaxe = validar_sintaxe_comando_python(raiz, comando)
    if erro_sintaxe:
        return _resultado(
            "RUN",
            ok=False,
            path=str(comando),
            summary="Execução bloqueada por erro de sintaxe",
            detail=erro_sintaxe,
            error="Corrija o erro de sintaxe antes de executar o arquivo.",
            comando=str(comando),
        )

    processo = None
    try:
        kwargs = {
            "cwd": str(raiz),
            "stdout": subprocess.PIPE,
            "stderr": subprocess.STDOUT,
            "text": True,
            "encoding": "utf-8",
            "errors": "replace",
            "shell": shell,
        }
        if os.name == "nt":
            kwargs["creationflags"] = getattr(
                subprocess, "CREATE_NO_WINDOW", 0
            )
        processo = subprocess.Popen(comando, **kwargs)
        if ao_criar_processo is not None:
            ao_criar_processo(processo)
        try:
            saida, _ = processo.communicate(timeout=max(1.0, float(timeout)))
        except subprocess.TimeoutExpired:
            processo.kill()
            saida, _ = processo.communicate()
            return _resultado(
                "RUN",
                ok=False,
                path=str(comando),
                summary="Tempo limite excedido",
                detail=saida or "",
                error=f"timeout após {timeout:g}s",
                comando=str(comando),
                codigo_saida=processo.returncode,
            )
        return _resultado(
            "RUN",
            ok=processo.returncode == 0,
            path=str(comando),
            summary=(
                "Comando concluído"
                if processo.returncode == 0
                else f"Comando terminou com código {processo.returncode}"
            ),
            detail=saida or "",
            error=(
                None
                if processo.returncode == 0
                else f"Código de saída: {processo.returncode}"
            ),
            comando=str(comando),
            codigo_saida=processo.returncode,
        )
    except Exception as exc:
        log.erro(_MOD, "executar_comando_isolado", str(exc))
        return _resultado(
            "RUN",
            ok=False,
            path=str(comando),
            summary="Falha ao executar comando",
            error=str(exc),
            comando=str(comando),
        )


def validar_sintaxe_comando_python(
    raiz: pathlib.Path,
    comando: str | list[str],
) -> str | None:
    """Valida o arquivo Python alvo de comandos diretos antes de executá-los."""
    try:
        argumentos = (
            [str(parte) for parte in comando]
            if isinstance(comando, list)
            else shlex.split(str(comando), posix=os.name != "nt")
        )
    except ValueError:
        return None
    if not argumentos:
        return None

    executavel = re.split(r"[\\/]", argumentos[0].strip("\"'"))[-1].casefold()
    if not re.fullmatch(r"(?:python(?:\d+(?:\.\d+)*)?|py)(?:\.exe)?", executavel):
        return None
    if any(flag in argumentos[1:] for flag in ("-c", "-m")):
        return None

    script = next(
        (
            argumento
            for argumento in argumentos[1:]
            if not argumento.startswith("-")
            and argumento.strip("\"'").casefold().endswith(".py")
        ),
        None,
    )
    if not script:
        return None

    raiz_resolvida = raiz.resolve()
    alvo = pathlib.Path(script.strip("\"'"))
    if not alvo.is_absolute():
        alvo = raiz_resolvida / alvo
    try:
        alvo = alvo.resolve()
        if not alvo.is_relative_to(raiz_resolvida) or not alvo.is_file():
            return None
        with tokenize.open(alvo) as arquivo:
            codigo = arquivo.read()
        import ast

        ast.parse(codigo, filename=str(alvo))
    except SyntaxError as exc:
        linha = exc.lineno or 1
        coluna = exc.offset or 1
        return (
            f"{alvo}: linha {linha}, coluna {coluna}: "
            f"{exc.msg}. A execução não foi iniciada."
        )
    except (OSError, UnicodeError):
        return None
    return None


def checar_imports_faltando(conteudo: str, raiz: pathlib.Path) -> list:
    """
    Analisa os imports de um arquivo Python e retorna lista dos pacotes
    externos que não estão instalados no ambiente do projeto.

    Filtra stdlib, built-ins e módulos/pastas do próprio projeto.
    Retorna lista vazia se o conteúdo não for Python válido.
    """
    import ast, sys, subprocess, platform

    nomes: set = set()
    try:
        tree = ast.parse(conteudo)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    nomes.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom):
                if node.module and node.level == 0:   # absolutos apenas
                    nomes.add(node.module.split(".")[0])
    except SyntaxError:
        return []

    if not nomes:
        return []

    stdlib = getattr(sys, "stdlib_module_names", set())
    pastas_projeto: set = set()
    if raiz and raiz.exists():
        try:
            pastas_projeto = {p.stem for p in raiz.iterdir() if p.is_dir()}
        except Exception:
            pass

    externos = {
        n for n in nomes
        if n not in stdlib
        and n not in sys.builtin_module_names
        and not n.startswith("_")
        and n not in pastas_projeto
    }
    if not externos:
        return []

    # Descobre somente os ambientes permitidos: projeto atual e _venv_hen_
    # global. O sys.executable pertence à IDE e nunca é candidato.
    is_win = platform.system() == "Windows"
    pips_show: list[list[str]] = []
    for pasta_venv in (".venv", "venv", "env"):
        candidato = (
            raiz / pasta_venv
            / ("Scripts" if is_win else "bin")
            / ("pip.exe" if is_win else "pip")
        )
        if candidato.is_file():
            pips_show.append([str(candidato), "show"])
            break

    try:
        from COMPARTILHADO_.APPDATA import appdata

        if appdata.venv_compartilhada_existe:
            pips_show.append([appdata.python_compartilhado, "-m", "pip", "show"])
    except (ImportError, OSError, AttributeError):
        pass

    faltando = []
    for pkg in sorted(externos):
        encontrado = False
        for pip_show in pips_show:
            try:
                r = subprocess.run(
                    pip_show + [pkg],
                    capture_output=True,
                    timeout=5,
                    **opcoes_processo_sem_console(capturar_saida=True),
                )
                if r.returncode == 0:
                    encontrado = True
                    break
            except OSError:
                continue
        if not encontrado:
            faltando.append(pkg)

    return faltando


def listar_diretorio(raiz: pathlib.Path, caminho: str) -> dict:
    """
    Lista o conteúdo de um diretório relativo a raiz.

    Retorna arquivos e subpastas formatados como árvore de texto simples.

    Retorna
    -------
    {"ok": True, "listagem": str}  — sucesso
    {"ok": False, "erro": str}     — falha
    """
    try:
        alvo = _resolver_seguro(raiz, caminho, permitir_raiz=True)
        if not alvo.exists():
            return _resultado("LISTAR", ok=False, path=caminho,
                              summary="Diretório não encontrado",
                              error=f"diretório não encontrado: {caminho}")
        if not alvo.is_dir():
            return _resultado("LISTAR", ok=False, path=caminho,
                              summary="Caminho não é diretório",
                              error=f"não é um diretório: {caminho}")

        linhas: list[str] = []
        for item in sorted(alvo.iterdir(), key=lambda p: (p.is_file(), p.name.lower())):
            prefixo = "📁 " if item.is_dir() else "📄 "
            linhas.append(f"{prefixo}{item.name}")

        if not linhas:
            listagem = "(diretório vazio)"
        else:
            listagem = "\n".join(linhas)

        log.info(_MOD, "listar_diretorio", f"Listado: {caminho} ({len(linhas)} itens)")
        return _resultado("LISTAR", ok=True, path=caminho,
                          summary="Diretório listado com sucesso",
                          listagem=listagem)

    except Exception as exc:
        log.erro(_MOD, "listar_diretorio", str(exc))
        return _resultado("LISTAR", ok=False, path=caminho,
                          summary="Falha ao listar diretório", error=str(exc))


def buscar_texto(
    raiz: pathlib.Path,
    consulta: str,
    *,
    extensoes: set[str] | None = None,
    limite: int = 200,
) -> dict:
    """Busca texto literal nos arquivos de texto do projeto.

    Retorna caminho relativo, número da linha e trecho correspondente.
    Caminhos, binários e diretórios pesados são ignorados.
    """
    try:
        consulta = str(consulta or "").strip()
        if not consulta:
            return _resultado(
                "BUSCAR",
                ok=False,
                summary="Consulta vazia",
                error="Informe o texto a procurar em HEN-BUSCAR.",
            )

        ignorar = {
            ".git", ".venv", "__pycache__", "node_modules", ".hen",
            "dist", "build",
        }
        extensoes_ignoradas = {
            ".pyc", ".pyo", ".so", ".dll", ".exe", ".jpg", ".jpeg",
            ".png", ".gif", ".bmp", ".ico", ".webp", ".zip", ".tar",
            ".gz", ".sqlite", ".db",
        }
        limite = max(1, min(int(limite), 500))
        encontrados: list[str] = []
        arquivos_examinados = 0

        for alvo in sorted(raiz.rglob("*")):
            if len(encontrados) >= limite:
                break
            if not alvo.is_file():
                continue
            partes = {parte.casefold() for parte in alvo.parts}
            if partes.intersection(ignorar):
                continue
            if alvo.suffix.casefold() in extensoes_ignoradas:
                continue
            if extensoes and alvo.suffix.casefold() not in {
                ext.casefold() if ext.startswith(".") else f".{ext.casefold()}"
                for ext in extensoes
            }:
                continue
            try:
                texto = alvo.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            arquivos_examinados += 1
            for numero, linha in enumerate(texto.splitlines(), start=1):
                if consulta.casefold() in linha.casefold():
                    relativo = alvo.resolve().relative_to(raiz.resolve()).as_posix()
                    encontrados.append(
                        f"{relativo}:{numero}: {linha.strip()[:500]}"
                    )
                    if len(encontrados) >= limite:
                        break

        if not encontrados:
            detalhe = f"Nenhuma ocorrência de {consulta!r} encontrada."
        else:
            detalhe = "\n".join(encontrados)
            if len(encontrados) >= limite:
                detalhe += f"\nLimite de {limite} ocorrência(s) atingido."

        log.info(
            _MOD,
            "buscar_texto",
            f"Consulta={consulta!r} | arquivos={arquivos_examinados} "
            f"| resultados={len(encontrados)}",
        )
        return _resultado(
            "BUSCAR",
            ok=True,
            path=consulta,
            summary=f"{len(encontrados)} ocorrência(s) encontrada(s)",
            detail=detalhe,
            result_count=len(encontrados),
            files_examined=arquivos_examinados,
            listagem=detalhe,
        )
    except Exception as exc:
        log.erro(_MOD, "buscar_texto", str(exc))
        return _resultado(
            "BUSCAR",
            ok=False,
            summary="Falha ao buscar no projeto",
            error=str(exc),
        )


def _indentacao(linha: str) -> str:
    """Devolve os espaços e tabulações iniciais de uma linha."""
    return linha[: len(linha) - len(linha.lstrip())]


def _localizar_trecho(conteudo: str, de: str) -> "tuple[int, int, str] | None":
    """Acha o bloco `de` no conteúdo e devolve (início, fim, texto_real).

    A primeira tentativa é a comparação exata. Se ela falhar, aceita duas
    diferenças comuns nas respostas do modelo: espaço no fim da linha e
    indentação diferente. Só aceita quando existe uma única ocorrência —
    editar no lugar errado é pior do que não editar.
    """
    indice = conteudo.find(de)
    if indice >= 0:
        return indice, indice + len(de), de

    linhas = [linha.rstrip() for linha in de.replace("\r\n", "\n").split("\n")]
    while linhas and not linhas[0].strip():
        linhas.pop(0)
    while linhas and not linhas[-1].strip():
        linhas.pop()
    if not linhas:
        return None

    candidatos = (
        # Mesma indentação, espaço à direita ou fim de linha diferente.
        "(?m)^" + r"[ \t]*\r?\n[ \t]*".join(re.escape(l) for l in linhas),
        # Indentação diferente: compara só o texto de cada linha.
        "(?m)^[ \t]*" + r"[ \t]*\r?\n[ \t]*".join(
            re.escape(l.strip()) for l in linhas
        ),
    )
    for padrao in candidatos:
        try:
            achados = list(re.finditer(padrao, conteudo))
        except re.error:
            continue
        if len(achados) == 1:
            achado = achados[0]
            return achado.start(), achado.end(), achado.group(0)
    return None


def _reindentar(para: str, de_indent: str, alvo_indent: str) -> str:
    """Ajusta a indentação do bloco novo quando o bloco antigo não batia."""
    if de_indent == alvo_indent:
        return para
    novas = []
    for linha in para.split("\n"):
        if not linha.strip():
            novas.append(linha)
        elif de_indent and linha.startswith(de_indent):
            novas.append(alvo_indent + linha[len(de_indent):])
        elif not de_indent:
            novas.append(alvo_indent + linha)
        else:
            novas.append(linha)
    return "\n".join(novas)


def _trecho_mais_proximo(conteudo: str, de: str) -> str:
    """Devolve o trecho real do arquivo mais parecido com o bloco pedido.

    Serve de dica no erro: o modelo vê o texto verdadeiro e tenta de novo com
    o bloco exato, em vez de repetir o mesmo bloco errado.
    """
    primeira = next((l.strip() for l in de.splitlines() if l.strip()), "")
    if not primeira:
        return ""
    linhas = conteudo.replace("\r\n", "\n").split("\n")
    melhor_indice, melhor_nota = -1, 0.0
    for indice, linha in enumerate(linhas):
        nota = difflib.SequenceMatcher(None, primeira, linha.strip()).ratio()
        if nota > melhor_nota:
            melhor_indice, melhor_nota = indice, nota
    if melhor_indice < 0 or melhor_nota < 0.5:
        return ""
    total = max(1, len([l for l in de.splitlines() if l.strip()]))
    trecho = "\n".join(
        linhas[melhor_indice: melhor_indice + total + 1]
    ).rstrip()[:800]
    return (
        f"linha {melhor_indice + 1} (semelhança {melhor_nota:.0%}):\n{trecho}"
    )


def editar_arquivo(raiz: pathlib.Path, caminho: str, de: str, para: str) -> dict:
    """
    Substitui a primeira ocorrência de `de` por `para` no arquivo.
    A comparação é exata; se falhar, aceita diferença só de espaço no fim da
    linha ou de indentação, desde que o bloco seja único no arquivo.
    Retorna
    -------
    {"ok": True}               — sucesso
    {"ok": False, "erro": str} — falha
    """
    try:
        alvo = _resolver_seguro(raiz, caminho)
        if not alvo.exists():
            return _resultado("EDITAR", ok=False, path=caminho,
                              summary="Arquivo não encontrado",
                              error=f"arquivo não encontrado: {caminho}")
        try:
            conteudo = alvo.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            conteudo = alvo.read_text(encoding="latin-1")
        local = _localizar_trecho(conteudo, de)
        if local is None:
            dica = _trecho_mais_proximo(conteudo, de)
            erro = "trecho DE não encontrado no arquivo"
            if dica:
                erro += (
                    ". Trecho real mais próximo — "
                    f"{dica}. Use este texto exato no HEN-EDITAR."
                )
            else:
                erro += ". Leia o arquivo com HEN-LER e use o texto exato."
            return _resultado("EDITAR", ok=False, path=caminho,
                              summary="Trecho não encontrado",
                              error=erro)
        inicio, fim, real = local
        texto_para = _reindentar(
            para,
            _indentacao(de.strip("\n").split("\n")[0]) if de.strip("\n") else "",
            _indentacao(real.split("\n")[0]),
        )
        _backup(raiz, alvo)
        novo = conteudo[:inicio] + texto_para + conteudo[fim:]
        alvo.write_text(novo, encoding="utf-8")
        log.info(_MOD, "editar_arquivo", f"Editado: {caminho}")
        return _resultado("EDITAR", ok=True, path=caminho,
                          summary="Arquivo editado com sucesso",
                          files_changed=[caminho])
    except Exception as exc:
        log.erro(_MOD, "editar_arquivo", str(exc))
        return _resultado("EDITAR", ok=False, path=caminho,
                          summary="Falha ao editar arquivo", error=str(exc))


# ── HEN-EXEC ─────────────────────────────────────────────────────────────────

def validar_script_escopo(script: str, raiz: pathlib.Path) -> "str | None":
    """
    Camada 1 — validação estática do script HEN-EXEC via AST.

    Retorna mensagem de erro se encontrar construção proibida, None se aprovado.

    Proibições verificadas
    ----------------------
    • Imports de rede : requests, urllib, socket, httpx, aiohttp
    • Execução de shell: subprocess, commands
    • Código dinâmico : eval, exec, compile, __import__
    • Introspecção    : importlib
    • Atributos OS    : os.system, os.popen
    """
    import ast as _ast

    _IMPORTS_PROIBIDOS = {
        "requests", "urllib", "socket", "httpx", "aiohttp",
        "subprocess", "commands", "importlib",
    }
    _CALLS_PROIBIDAS   = {"eval", "exec", "compile", "__import__"}
    _ATTRS_PROIBIDOS   = {"system", "popen"}   # os.system / os.popen

    if not script or not script.strip():
        return "HEN-EXEC vazio: nenhum código foi informado."

    try:
        tree = _ast.parse(script)
    except SyntaxError as exc:
        return f"SyntaxError no script: {exc}"

    if not tree.body:
        return "HEN-EXEC vazio: nenhum código foi informado."

    for node in _ast.walk(tree):
        # Imports
        if isinstance(node, (_ast.Import, _ast.ImportFrom)):
            nomes: list[str] = []
            if isinstance(node, _ast.Import):
                nomes = [a.name.split(".")[0] for a in node.names]
            elif node.module:
                nomes = [node.module.split(".")[0]]
            for nome in nomes:
                if nome in _IMPORTS_PROIBIDOS:
                    return f"import proibido no HEN-EXEC: '{nome}'"
        # Chamadas
        if isinstance(node, _ast.Call):
            func = node.func
            if isinstance(func, _ast.Name) and func.id in _CALLS_PROIBIDAS:
                return f"chamada proibida no HEN-EXEC: '{func.id}()'"
            if isinstance(func, _ast.Attribute) and func.attr in _ATTRS_PROIBIDOS:
                return f"chamada proibida no HEN-EXEC: '{func.attr}()'"

    return None


def _registrar_exec_log(
    raiz: pathlib.Path,
    arquivos: list,
    stdout: str,
    erro: "str | None",
) -> None:
    """Escreve entrada em .hen/ia/exec_log.jsonl (append)."""
    import json, datetime
    try:
        log_path = raiz / ".hen" / "ia" / "exec_log.jsonl"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        entrada = {
            "timestamp": datetime.datetime.now().isoformat(timespec="seconds"),
            "arquivos":  arquivos,
            "stdout":    stdout[:2000],   # máx 2 KB por entrada
            "erro":      erro,
            "ok":        erro is None,
        }
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entrada, ensure_ascii=False) + "\n")
        log.info(_MOD, "_registrar_exec_log",
                 f"exec_log: {len(arquivos)} arquivo(s), ok={erro is None}")
    except Exception as exc:
        log.erro(_MOD, "_registrar_exec_log", str(exc))


def executar_exec(raiz: pathlib.Path, script: str) -> dict:
    """
    Executa o script HEN-EXEC com duas camadas de proteção.

    Camada 1 — AST estático : validar_script_escopo() antes de rodar.
    Camada 2 — Runtime      : intercepta open() e Path.write_* para
                              bloquear escritas fora da raiz do projeto.
                              Backup automático em .hen/backups/ antes
                              de qualquer escrita.

    Retorna
    -------
    {"ok": True,  "stdout": str, "arquivos": list[str]}
    {"ok": False, "erro":   str, "stdout": str, "arquivos": list[str]}
    """
    import builtins as _bt
    import contextlib
    import io

    # ── Camada 1 ─────────────────────────────────────────────────────────────
    erro_estatico = validar_script_escopo(script, raiz)
    if erro_estatico:
        return {"ok": False, "erro": erro_estatico, "stdout": "", "arquivos": []}

    raiz_res        = raiz.resolve()
    arquivos_tocados: list[str] = []

    # ── Camada 2 — interceptação runtime ─────────────────────────────────────
    _open_original  = _bt.open
    _wt_original    = pathlib.Path.write_text
    _wb_original    = pathlib.Path.write_bytes

    def _resolver_runtime(path) -> pathlib.Path:
        """Resolve caminhos relativos do script sempre a partir da raiz."""
        candidato = pathlib.Path(path)
        if not candidato.is_absolute():
            candidato = raiz_res / candidato
        return candidato.resolve(strict=False)

    def _open_seguro(path, mode="r", *args, **kwargs):
        p = _resolver_runtime(path)
        if any(c in str(mode) for c in ("w", "a", "x")):
            if not p.is_relative_to(raiz_res):
                raise PermissionError(
                    f"HEN-EXEC: escrita fora da raiz bloqueada: {p}"
                )
            if p.exists():
                _backup(raiz, p)
            _rel = str(p.relative_to(raiz_res)) if p.is_relative_to(raiz_res) else str(p)
            if _rel not in arquivos_tocados:
                arquivos_tocados.append(_rel)
        return _open_original(path, mode, *args, **kwargs)

    def _write_text_seguro(self_p, data, *args, **kwargs):
        p = _resolver_runtime(self_p)
        if not p.is_relative_to(raiz_res):
            raise PermissionError(f"HEN-EXEC: escrita fora da raiz bloqueada: {p}")
        if self_p.exists():
            _backup(raiz, self_p)
        _rel = str(p.relative_to(raiz_res)) if p.is_relative_to(raiz_res) else str(p)
        if _rel not in arquivos_tocados:
            arquivos_tocados.append(_rel)
        return _wt_original(p, data, *args, **kwargs)

    def _write_bytes_seguro(self_p, data):
        p = _resolver_runtime(self_p)
        if not p.is_relative_to(raiz_res):
            raise PermissionError(f"HEN-EXEC: escrita fora da raiz bloqueada: {p}")
        if self_p.exists():
            _backup(raiz, self_p)
        _rel = str(p.relative_to(raiz_res)) if p.is_relative_to(raiz_res) else str(p)
        if _rel not in arquivos_tocados:
            arquivos_tocados.append(_rel)
        return _wb_original(p, data)

    # Builtins seguros — remove eval/exec/compile/open do namespace.
    # __import__ é mantido: o AST já bloqueou imports perigosos antes de chegar aqui.
    # Removê-lo quebraria qualquer 'import' ou 'from X import Y' no script.
    _safe_bt = {k: v for k, v in vars(_bt).items()
                if k not in {"eval", "exec", "compile", "open"}}
    _safe_bt["open"] = _open_seguro

    stdout_buf = io.StringIO()
    stdout_saida = ""
    erro_exec: "str | None" = None

    try:
        _bt.open              = _open_seguro
        pathlib.Path.write_text  = _write_text_seguro   # type: ignore[method-assign]
        pathlib.Path.write_bytes = _write_bytes_seguro  # type: ignore[method-assign]

        _globals = {
            "__builtins__": _safe_bt,
            "pathlib":      pathlib,
            "raiz":         raiz,
        }
        with contextlib.redirect_stdout(stdout_buf):
            exec(compile(script, "<hen_exec>", "exec"), _globals)  # noqa: S102

        stdout_saida = stdout_buf.getvalue()

    except Exception as exc:
        erro_exec    = str(exc)
        stdout_saida = stdout_buf.getvalue()

    finally:
        _bt.open                 = _open_original
        pathlib.Path.write_text  = _wt_original   # type: ignore[method-assign]
        pathlib.Path.write_bytes = _wb_original    # type: ignore[method-assign]

    # Log com open original já restaurado
    _registrar_exec_log(raiz, arquivos_tocados, stdout_saida, erro_exec)

    if erro_exec:
        log.erro(_MOD, "executar_exec", erro_exec)
        return {"ok": False, "erro": erro_exec,
                "stdout": stdout_saida, "arquivos": arquivos_tocados}

    log.ok(_MOD, "executar_exec",
           f"concluído — {len(arquivos_tocados)} arquivo(s) tocado(s)")
    return {"ok": True, "stdout": stdout_saida, "arquivos": arquivos_tocados}
