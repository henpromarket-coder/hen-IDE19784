# 📁 _PAINEL_DIREITO_/Ias/ias_works.py

import json
from PySide6.QtCore import Signal, QObject
import requests
from LOG_.log import log
from COMPARTILHADO_.THREAD.diagnostico_workers import diagnostico_workers
from .._chunks import limite_menor_para_custo
from ..ferramentas.ias_tool_calling import (
    FERRAMENTAS_IA,
    mensagens_com_ferramentas,
    provedor_nao_suporta_ferramentas,
)

try:
    # Carregado no thread da interface, antes dos workers externos, para evitar
    # inicialização circular concorrente de httpx/OpenAI em várias QThreads.
    import httpx  # noqa: F401
    from openai import OpenAI as _OpenAI
    _OPENAI_IMPORT_ERROR = ""
except Exception as exc:
    _OpenAI = None
    _OPENAI_IMPORT_ERROR = str(exc)

class IAWorker(QObject):
    resposta_chunk = Signal(str)
    resposta_fim   = Signal(str)
    chamadas_ferramentas = Signal(object)
    erro           = Signal(str)

    def __init__(self, mensagens: list, config: dict):
        super().__init__()
        self.mensagens  = mensagens
        self.config     = config
        self._cancelado = False   # IMP-15: flag de cancelamento
        self._resp      = None    # IMP-15: referência à resposta Ollama para fechar

    # IMP-15: cancelamento real — define flag e fecha conexão Ollama se ativa
    def cancelar(self):
        self._cancelado = True
        diagnostico_workers.cancel(self, reason="user_orchestrator")
        if self._resp is not None:
            try:
                self._resp.close()
            except Exception:
                pass

    def rodar(self):
        nome   = self.config.get("nome", "IA")
        tipo   = self.config.get("tipo", "?")
        modelo = self.config.get("modelo", "?")
        log.info("ias_works.py", "rodar",
                 f"[IAWorker] Iniciando '{nome}' | tipo={tipo} | modelo={modelo}")
        diagnostico_workers.run_enter(self, provider=nome, provider_type=tipo)
        try:
            if tipo == "interna":
                self._ollama()
            else:
                self._rede()
        except Exception as e:
            if self._cancelado:
                log.info("ias_works.py", "rodar",
                         f"[IAWorker] '{nome}' cancelado — exceção suprimida: {e}")
                return   # cancelado → não emite erro nem fim
            diagnostico_workers.error(self, e)
            log.erro("ias_works.py", "rodar", f"[IAWorker] ERRO em '{nome}': {e}")
            self.erro.emit(str(e))
        finally:
            diagnostico_workers.run_exit(self, cancelled=self._cancelado)

    def _rede(self):
        """Chama qualquer IA externa com API compatível com OpenAI (OpenRouter,
        ChatGPT, Groq, Mistral, etc.) — só muda base_url e chave."""
        if _OpenAI is None:
            raise RuntimeError(
                "Dependência local de IA indisponível: "
                f"{_OPENAI_IMPORT_ERROR or 'OpenAI/httpx não carregou'}"
            )
        import re as _re
        base_url = (self.config.get("base_url") or "").strip().rstrip("/")
        # garante protocolo — sem https:// o httpx constrói URL errada (path duplicado)
        if base_url and not base_url.startswith("http"):
            base_url = "https://" + base_url
        # remove /chat/completions do final se o usuário colou a URL completa do endpoint
        base_url = _re.sub(r"/chat/completions$", "", base_url).rstrip("/")
        if not base_url:
            raise ValueError(
                f"URL não configurada para '{self.config.get('nome', 'IA')}'. "
                "Edite o provedor e preencha a URL da API."
            )
        chave = (
            self.config.get("chave")
            or self.config.get("chave_rede")
            or self.config.get("openrouter_key")
            or ""
        )
        modelo = self.config.get("modelo", "")
        chave_status = "configurada" if chave else "vazia"
        log.info("ias_works.py", "_rede",
                 f"URL={base_url} | modelo={modelo} | chave={chave_status}")
        client = _OpenAI(
            base_url=base_url,
            api_key=chave,
            timeout=self.config.get("timeout", 120),
        )
        mensagens = mensagens_com_ferramentas(self.mensagens)
        argumentos = {
            "model": modelo,
            "messages": mensagens,
            "max_tokens": self.config.get("max_tokens", 4096),
            "temperature": 0.7,
            "stream": True,
            "tools": FERRAMENTAS_IA,
            "tool_choice": "auto",
        }
        limite_tokens = argumentos["max_tokens"]
        while True:
            try:
                stream = client.chat.completions.create(**argumentos)
                break
            except Exception as exc:
                if provedor_nao_suporta_ferramentas(exc) and "tools" in argumentos:
                    log.aviso(
                        "ias_works.py",
                        "_rede",
                        f"Provedor sem suporte a chamadas de ferramenta; usando HEN textual: {exc}",
                    )
                    argumentos.pop("tools")
                    argumentos.pop("tool_choice")
                    argumentos["messages"] = self.mensagens
                    continue
                novo_limite = limite_menor_para_custo(exc, limite_tokens)
                if novo_limite is None:
                    raise
                log.aviso(
                    "ias_works.py",
                    "_rede",
                    f"limite de créditos excedido; tentando max_tokens={novo_limite}",
                )
                limite_tokens = novo_limite
                argumentos["max_tokens"] = novo_limite
        full = ""
        chamadas: dict[int, dict] = {}
        chunks = 0
        diagnostico_workers.event(
            "STREAM_START",
            task=getattr(self, "_hen_diag_task", None),
            component=getattr(self, "_hen_diag_component", None),
            turn_id=getattr(self, "_hen_diag_turn_id", None),
            pipeline_stage=getattr(self, "_hen_diag_stage", None),
            provider=nome if "nome" in locals() else self.config.get("nome", "IA"),
        )
        for chunk in stream:
            if self._cancelado:          # IMP-15: aborta o loop ao cancelar
                log.info("ias_works.py", "_rede", "Cancelado no meio do stream")
                return
            delta = chunk.choices[0].delta.content or ""
            if delta:
                full += delta
                chunks += 1
                self.resposta_chunk.emit(delta)
            for chamada in chunk.choices[0].delta.tool_calls or []:
                indice = chamada.index
                acumulada = chamadas.setdefault(indice, {
                    "id": "",
                    "type": "function",
                    "function": {"name": "", "arguments": ""},
                })
                if chamada.id:
                    acumulada["id"] = chamada.id
                if chamada.function and chamada.function.name:
                    acumulada["function"]["name"] += chamada.function.name
                if chamada.function and chamada.function.arguments:
                    acumulada["function"]["arguments"] += chamada.function.arguments
        if self._cancelado:
            return
        chamadas_ordenadas = [
            chamadas[indice] for indice in sorted(chamadas)
        ]
        if chamadas_ordenadas:
            self.chamadas_ferramentas.emit(chamadas_ordenadas)
        if not full.strip() and not chamadas_ordenadas:
            raise RuntimeError(
                f"O provedor '{self.config.get('nome', 'IA')}' retornou uma resposta vazia."
            )
        log.ok("ias_works.py", "_rede", f"Resposta recebida ({len(full)} chars)")
        diagnostico_workers.result(
            self, result_kind="stream_complete", chunks=chunks, chars=len(full)
        )
        self.resposta_fim.emit(full)

    def _ollama(self):
        """Chama IA local via Ollama (protocolo próprio)."""
        base = (
            self.config.get("base_url")
            or self.config.get("ollama_url")
            or "http://localhost:11434"
        )
        url    = f"{base.rstrip('/')}/api/chat"
        modelo = self.config.get("modelo", "llama3")
        log.info("ias_works.py", "_ollama", f"POST {url} | modelo={modelo}")
        body = {
            "model":    modelo,
            "messages": mensagens_com_ferramentas(self.mensagens),
            "stream":   True,
            "tools":    FERRAMENTAS_IA,
        }
        # IMP-15: guarda referência para cancelar() poder fechar a conexão
        self._resp = requests.post(
            url,
            json=body,
            stream=True,
            timeout=self.config.get("timeout", 120),
        )
        if self._resp.status_code in {400, 404, 422} and provedor_nao_suporta_ferramentas(
            RuntimeError(self._resp.text)
        ):
            log.aviso(
                "ias_works.py",
                "_ollama",
                "Provedor sem suporte a chamadas de ferramenta; usando HEN textual.",
            )
            self._resp.close()
            body["messages"] = self.mensagens
            body.pop("tools")
            self._resp = requests.post(
                url,
                json=body,
                stream=True,
                timeout=self.config.get("timeout", 120),
            )
        try:
            self._resp.raise_for_status()
            full = ""
            chamadas: list[dict] = []
            for line in self._resp.iter_lines():
                if self._cancelado:      # IMP-15: sai do loop ao cancelar
                    log.info("ias_works.py", "_ollama", "Cancelado no meio do stream")
                    return
                if not line:
                    continue
                data  = json.loads(line)
                delta = data.get("message", {}).get("content", "")
                if delta:
                    full += delta
                    self.resposta_chunk.emit(delta)
                chamadas.extend(
                    data.get("message", {}).get("tool_calls", []) or []
                )
                if data.get("done"):
                    break
        finally:
            self._resp = None   # libera referência após uso
        if self._cancelado:
            return
        if chamadas:
            self.chamadas_ferramentas.emit(_normalizar_chamadas_ollama(chamadas))
        if not full.strip() and not chamadas:
            raise RuntimeError(
                f"O provedor '{self.config.get('nome', 'IA')}' retornou uma resposta vazia."
            )
        log.ok("ias_works.py", "_ollama", f"Resposta recebida ({len(full)} chars)")
        diagnostico_workers.result(
            self, result_kind="stream_complete", chunks=len(full), chars=len(full)
        )
        self.resposta_fim.emit(full)


def _normalizar_chamadas_ollama(chamadas: list[dict]) -> list[dict]:
    normalizadas = []
    for chamada in chamadas:
        funcao = chamada.get("function", {})
        argumentos = funcao.get("arguments", {})
        if isinstance(argumentos, dict):
            argumentos = json.dumps(argumentos, ensure_ascii=False)
        normalizadas.append({
            "id": chamada.get("id", ""),
            "type": "function",
            "function": {
                "name": funcao.get("name", ""),
                "arguments": argumentos,
            },
        })
    return normalizadas
