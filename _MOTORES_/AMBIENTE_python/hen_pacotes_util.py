# 📁 _MOTORES_/AMBIENTE_python/hen_pacotes_util.py
# -*- coding: utf-8 -*-
"""
Utilitário compartilhado para registrar/remover/listar pacotes instalados
pelo hen (via editor ou terminal). Escreve .hen/pacots_instal.json no projeto
ativo — apenas os pacotes explicitamente instalados pelo usuário, sem as
dependências transitivas.
"""
import json
import os
import re
from datetime import datetime

ARQUIVO_JSON = os.path.join(".hen", "pacots_instal.json")
_SPEC_PACOTE = re.compile(
    r"^\s*([A-Za-z0-9][A-Za-z0-9_.-]*)"
    r"(?:\[[A-Za-z0-9_,.-]+\])?"
    r"\s*(?:(==|>=|<=|~=|!=|>|<)\s*([A-Za-z0-9.*+!-]+))?\s*$"
)

def _caminho(projeto: str) -> str:
    if not projeto:

        return ""

    return os.path.join(projeto, ARQUIVO_JSON)

# ⚠️  except genérico vazio
def registrar(projeto: str, modulo: str, versao: str = "") -> None:
    """Adiciona ou atualiza um pacote no pacots_instal.json."""
    cam = _caminho(projeto)
    if not cam:
        raise ValueError("Não há projeto para registrar o pacote.")

    try:
        dados: dict = {}
        if os.path.exists(cam):
            with open(cam, "r", encoding="utf-8") as f:
                dados = json.load(f)
            if not isinstance(dados, dict):
                raise ValueError("O registro de pacotes não contém um objeto JSON.")
        dados[modulo] = {
            "versao":       versao,
            "instalado_em": datetime.now().isoformat(timespec="seconds"),
        }
        os.makedirs(os.path.dirname(cam), exist_ok=True)
        with open(cam, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=2)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        raise RuntimeError(
            f"Não foi possível registrar {modulo!r} em {cam}: {exc}"
        ) from exc

# ⚠️  except genérico vazio
def remover(projeto: str, modulo: str) -> None:
    """Remove um pacote do pacots_instal.json."""
    cam = _caminho(projeto)
    if not cam or not os.path.exists(cam):

        return

    try:
        with open(cam, "r", encoding="utf-8") as f:
            dados = json.load(f)
        dados.pop(modulo, None)
        with open(cam, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

def listar(projeto: str) -> dict:
    """Retorna dict {nome: {versao, instalado_em}} do pacots_instal.json."""
    cam = _caminho(projeto)
    if not cam or not os.path.exists(cam):

        return {}

    try:
        with open(cam, "r", encoding="utf-8") as f:

            return json.load(f)

    except Exception:

        return {}

def extrair_nome_versao(token: str) -> tuple[str, str]:
    """
    'watchdog-3.0.0' → ('watchdog', '3.0.0')
    'requests'       → ('requests', '')
    """
    import re
    m = re.match(r'^([\w.\-]+?)-([\d][\w.]*)$', token)
    if m:

        return m.group(1), m.group(2)

    return token, ""


def normalizar_spec_pacote(spec: str) -> tuple[str, str]:
    """Valida um requisito pip e retorna nome e versão exata, se informada."""
    match = _SPEC_PACOTE.fullmatch(str(spec or ""))
    if not match:
        raise ValueError(f"Especificação de pacote inválida: {spec!r}")
    versao = match.group(3) if match.group(2) == "==" else ""
    return match.group(1), versao or ""
