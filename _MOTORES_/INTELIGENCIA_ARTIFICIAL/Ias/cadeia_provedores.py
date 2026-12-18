"""Execução sequencial de provedores mantendo o mesmo payload da tarefa."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

from LOG_.log import log


class ErroCadeiaProvedores(RuntimeError):
    """Falha resumida depois de tentar todos os provedores configurados."""

    def __init__(self, papel: str, falhas: list[tuple[str, int, Exception]]):
        self.papel = papel
        self.falhas = tuple(falhas)
        detalhes = "\n".join(
            f"- {nome} ({prioridade}º): {str(erro).replace(chr(10), ' ')[:350]}"
            for nome, prioridade, erro in falhas
        )
        super().__init__(
            f"Nenhum dos {len(falhas)} provedores configurados para "
            f"'{papel}' conseguiu responder.\n{detalhes}"
        )


def executar_cadeia(
    papel: str,
    candidatos: Sequence[tuple[int, dict]],
    mensagens: Any,
    executar: Callable[[dict, Any], Any],
    *,
    extrair_conteudo: Callable[[Any], Any] | None = None,
    logger=log,
) -> Any:
    if not candidatos:
        raise RuntimeError(f"Nenhum provedor configurado para o papel '{papel}'.")

    ultimo_erro: Exception | None = None
    falhas: list[tuple[str, int, Exception]] = []
    for indice, (prioridade, config) in enumerate(candidatos):
        nome = str(config.get("nome") or config.get("modelo") or config.get("id") or "IA")
        try:
            resultado = executar(config, mensagens)
            conteudo = (
                extrair_conteudo(resultado)
                if extrair_conteudo is not None
                else getattr(resultado, "content", resultado)
            )
            if conteudo is None or not str(conteudo).strip():
                raise RuntimeError("o provedor retornou uma resposta vazia")
            return resultado
        except Exception as exc:
            ultimo_erro = exc
            falhas.append((nome, prioridade, exc))
            if indice + 1 < len(candidatos):
                proxima_prioridade, proxima_config = candidatos[indice + 1]
                proximo_nome = str(
                    proxima_config.get("nome")
                    or proxima_config.get("modelo")
                    or proxima_config.get("id")
                    or "IA"
                )
                logger.aviso(
                    "cadeia_provedores.py",
                    "executar_cadeia",
                    f"Papel '{papel}': bot '{nome}' ({prioridade}°) falhou: "
                    f"{exc}; tentando '{proximo_nome}' "
                    f"({proxima_prioridade}°).",
                )
            else:
                logger.erro(
                    "cadeia_provedores.py",
                    "executar_cadeia",
                    f"Papel '{papel}': bot '{nome}' ({prioridade}°) falhou; "
                    f"cadeia esgotada: {exc}",
                )

    if ultimo_erro is None:
        raise RuntimeError(f"Nenhuma tentativa foi realizada para o papel '{papel}'.")
    raise ErroCadeiaProvedores(papel, falhas) from ultimo_erro
