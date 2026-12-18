"""Definições e adaptação das chamadas estruturadas às ferramentas locais."""

from __future__ import annotations

import json
import pathlib
from typing import Any


INSTRUCAO_FERRAMENTAS = (
    "PRIORIDADE: as ferramentas estruturadas desta mensagem estão disponíveis. "
    "Elas substituem instruções antigas do prompt que peçam para escrever HEN-* "
    "como texto. Para agir, chame read_file/list_files/search_files para leitura "
    "e busca; write_file/edit_file/apply_patch/delete_file para alterações; "
    "run_command/run_python_script/run_powershell/git_command para execução; "
    "list_packages/install_package para pacotes. Nunca simule uma chamada nem "
    "descreva uma ação no lugar de chamá-la. Se o provedor/modelo não conseguir "
    "emitir uma chamada estruturada, use o protocolo HEN-* textual compatível. "
    "Aguarde o resultado real e então continue ou responda. A IDE pedirá "
    "aprovação antes de operações protegidas."
)


_OBJETO = {"type": "object", "additionalProperties": False}


def _ferramenta(nome: str, descricao: str, propriedades: dict, obrigatorios=()):
    return {
        "type": "function",
        "function": {
            "name": nome,
            "description": descricao,
            "parameters": {
                **_OBJETO,
                "properties": propriedades,
                "required": list(obrigatorios),
            },
        },
    }


_CAMINHO = {"type": "string", "description": "Caminho relativo à raiz do projeto."}
_TEXTO = {"type": "string"}

FERRAMENTAS_IA = [
    _ferramenta("read_file", "Lê um arquivo do projeto.", {"path": _CAMINHO}, ("path",)),
    _ferramenta("list_files", "Lista arquivos e pastas do projeto.", {"path": _CAMINHO}, ("path",)),
    _ferramenta(
        "search_files",
        "Procura um texto literal nos arquivos do projeto.",
        {"query": _TEXTO},
        ("query",),
    ),
    _ferramenta(
        "write_file",
        "Cria ou substitui um arquivo do projeto.",
        {"path": _CAMINHO, "content": _TEXTO},
        ("path", "content"),
    ),
    _ferramenta(
        "edit_file",
        "Substitui um trecho exato de um arquivo.",
        {"path": _CAMINHO, "old": _TEXTO, "new": _TEXTO},
        ("path", "old", "new"),
    ),
    _ferramenta(
        "apply_patch",
        "Aplica uma substituição cirúrgica em um arquivo.",
        {"path": _CAMINHO, "old": _TEXTO, "new": _TEXTO},
        ("path", "old", "new"),
    ),
    _ferramenta("delete_file", "Exclui um arquivo do projeto.", {"path": _CAMINHO}, ("path",)),
    _ferramenta(
        "run_command",
        "Executa um comando no diretório do projeto.",
        {"command": _TEXTO},
        ("command",),
    ),
    _ferramenta(
        "run_python_script",
        "Executa um script Python no ambiente protegido do projeto.",
        {"script": _TEXTO},
        ("script",),
    ),
    _ferramenta(
        "run_powershell",
        "Executa um comando PowerShell no diretório do projeto.",
        {"command": _TEXTO},
        ("command",),
    ),
    _ferramenta(
        "git_command",
        "Executa um comando Git no repositório do projeto.",
        {"command": _TEXTO},
        ("command",),
    ),
    _ferramenta(
        "list_packages",
        "Consulta os pacotes instalados na .venv do projeto.",
        {"package": _TEXTO},
    ),
    _ferramenta(
        "install_package",
        "Instala um pacote na .venv do projeto.",
        {"package": _TEXTO},
        ("package",),
    ),
]


def mensagens_com_ferramentas(mensagens: list[dict]) -> list[dict]:
    """Acrescenta a instrução de uso sem alterar o histórico original."""
    resultado = [dict(mensagem) for mensagem in mensagens]
    instrucao = {"role": "system", "content": INSTRUCAO_FERRAMENTAS}
    indice_system = next(
        (i for i, mensagem in enumerate(resultado) if mensagem.get("role") == "system"),
        None,
    )
    resultado.insert(indice_system + 1 if indice_system is not None else 0, instrucao)
    return resultado


def provedor_nao_suporta_ferramentas(exc: Exception) -> bool:
    """Reconhece erros de compatibilidade para ativar o protocolo textual."""
    texto = str(exc).casefold()
    menciona_ferramenta = any(
        termo in texto for termo in ("tool", "function", "ferrament")
    )
    menciona_suporte = any(
        termo in texto
        for termo in (
            "not support",
            "doesn't support",
            "doesnt support",
            "unsupported",
            "unknown parameter",
            "unknown field",
            "unrecognized",
            "extra inputs",
            "does not support",
            "not available",
            "unavailable",
            "not enabled",
            "disabled",
            "not implemented",
            "not allowed",
        )
    )
    return menciona_ferramenta and menciona_suporte


def tarefas_de_chamadas(
    chamadas: list[dict],
    raiz: pathlib.Path | str | None = None,
) -> list[dict]:
    """Converte chamadas OpenAI/Ollama validadas em tarefas do worker local."""
    tarefas = []
    raiz_path = pathlib.Path(raiz).resolve() if raiz else None
    for chamada in chamadas:
        if not isinstance(chamada, dict):
            raise ValueError("A chamada de ferramenta recebida não é um objeto.")
        funcao = chamada.get("function", {})
        if not isinstance(funcao, dict):
            raise ValueError("A definição da função chamada está inválida.")
        nome = str(funcao.get("name", "")).casefold()
        argumentos: Any = funcao.get("arguments", {})
        if isinstance(argumentos, str):
            try:
                argumentos = json.loads(argumentos)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Argumentos inválidos para {nome}: {exc}") from exc
        if not isinstance(argumentos, dict):
            raise ValueError(f"Os argumentos de {nome or 'ferramenta'} devem ser um objeto.")

        def texto(chave: str, *, obrigatorio: bool = True, padrao: str = "") -> str:
            valor = argumentos.get(chave, padrao)
            if not isinstance(valor, str) or (obrigatorio and not valor.strip()):
                raise ValueError(f"Argumento {chave!r} ausente ou inválido para {nome}.")
            return valor

        if nome in {"read_file", "list_files", "delete_file"}:
            tipo = {
                "read_file": "LER",
                "list_files": "LISTAR",
                "delete_file": "DELETAR",
            }[nome]
            tarefa = {"tipo": tipo, "caminho": texto("path")}
        elif nome == "write_file":
            tarefa = {
                "tipo": "CRIAR",
                "caminho": texto("path"),
                "conteudo": texto("content", obrigatorio=False),
            }
        elif nome in {"edit_file", "apply_patch"}:
            tarefa = {
                "tipo": "EDITAR" if nome == "edit_file" else "PATCH",
                "caminho": texto("path"),
                "de": texto("old", obrigatorio=False),
                "para": texto("new", obrigatorio=False),
            }
        elif nome == "search_files":
            tarefa = {"tipo": "BUSCAR", "consulta": texto("query")}
        elif nome in {"run_command", "run_powershell", "git_command"}:
            tarefa = {
                "tipo": {
                    "run_command": "RUN",
                    "run_powershell": "PWSH",
                    "git_command": "GIT",
                }[nome],
                "comando": texto("command"),
            }
        elif nome == "run_python_script":
            tarefa = {"tipo": "EXEC", "script": texto("script")}
        elif nome == "list_packages":
            tarefa = {
                "tipo": "PACOTES",
                "pacote": texto("package", obrigatorio=False),
            }
        elif nome == "install_package":
            tarefa = {"tipo": "PIP", "pacote": texto("package")}
        else:
            raise ValueError(f"A ferramenta {nome or '(sem nome)'} não é reconhecida.")

        caminho = tarefa.get("caminho")
        if caminho:
            alvo = pathlib.Path(caminho)
            if ".." in alvo.parts:
                raise ValueError("O caminho solicitado não pode sair da raiz do projeto.")
            if alvo.is_absolute():
                if raiz_path is None:
                    raise ValueError("Caminhos absolutos não são aceitos sem projeto ativo.")
                try:
                    tarefa["caminho"] = str(alvo.resolve().relative_to(raiz_path))
                except ValueError as exc:
                    raise ValueError("O caminho solicitado está fora da raiz do projeto.") from exc

        tarefas.append(tarefa)
    return tarefas
