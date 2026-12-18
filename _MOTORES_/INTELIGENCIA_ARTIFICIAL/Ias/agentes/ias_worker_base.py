# 📁 _PAINEL_DIREITO_/Ias/ias_worker_base.py
"""
_WorkerBase — base compartilhada para workers de IA secundários.
Elimina duplicação de _rede() / _ollama() em CriticoWorker, PlanejadorWorker
e HenWorker. Cada subclasse implementa _mensagens() e emite seu próprio signal.

IMP-03: extração de _WorkerBase
"""
from PySide6.QtCore import QObject
from LOG_.log import log
from ..cadeia_provedores import executar_cadeia


class _WorkerBase(QObject):
    """
    Base para workers de IA não-streaming (Critico, Planejador, HenWorker).

    Interface esperada nas subclasses:
      - self.config: dict ou lista de (prioridade, config)
      - self._mensagens() -> list — monta o payload de mensagens
      - Um Signal próprio para emitir o resultado

    Uso:
      texto = self._chamar(max_tokens=256, temperature=0.1)
      self.meu_signal.emit(texto)
    """

    papel = "auxiliar"

    def _chamar(self, max_tokens: int = 512, temperature: float = 0.2) -> str:
        """Chama a IA (rede ou Ollama) e retorna o texto da resposta.
        Tenta cada provedor configurado com o mesmo payload de mensagens."""
        candidatos = (
            self.config
            if isinstance(self.config, list)
            else [(1, self.config)]
        )
        mensagens = self._mensagens()

        def executar(config: dict, payload: list) -> str:
            configuracao_anterior = self.config
            self.config = config
            try:
                if self.config.get("tipo") == "interna":
                    return self._ollama(max_tokens, payload)
                return self._rede(max_tokens, temperature, payload)
            finally:
                self.config = configuracao_anterior

        return executar_cadeia(
            self.papel,
            candidatos,
            mensagens,
            executar,
            extrair_conteudo=lambda texto: texto,
        )

    def _rede(
        self,
        max_tokens: int,
        temperature: float,
        mensagens: list | None = None,
    ) -> str:
        """Chama qualquer IA externa com API compatível com OpenAI."""
        from openai import OpenAI
        import re as _re

        base_url = (self.config.get("base_url") or "").strip().rstrip("/")
        if base_url and not base_url.startswith("http"):
            base_url = "https://" + base_url
        # remove /chat/completions do final se o usuário colou a URL completa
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
        client = OpenAI(
            base_url=base_url,
            api_key=chave,
            timeout=self.config.get("timeout", 120),
        )
        resp = client.chat.completions.create(
            model=self.config.get("modelo", ""),
            messages=mensagens if mensagens is not None else self._mensagens(),
            max_tokens=max_tokens,
            temperature=temperature,
            stream=False,
        )
        return resp.choices[0].message.content or ""

    def _ollama(self, max_tokens: int, mensagens: list | None = None) -> str:
        """Chama IA local via Ollama (protocolo próprio, sem streaming)."""
        import requests

        base = (
            self.config.get("base_url")
            or self.config.get("ollama_url")
            or "http://localhost:11434"
        )
        url  = f"{base.rstrip('/')}/api/chat"
        body = {
            "model":    self.config.get("modelo", "llama3"),
            "messages": mensagens if mensagens is not None else self._mensagens(),
            "stream":   False,
        }
        r = requests.post(
            url,
            json=body,
            timeout=self.config.get("timeout", 120),
        )
        r.raise_for_status()
        return r.json().get("message", {}).get("content", "")
