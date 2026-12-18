# 📁 CONFIGURA_/gerenciador_executores.py
"""Leitura e persistência de executores de linguagem."""

from __future__ import annotations

import copy
import json
import os
import shutil
import tempfile

from PySide6.QtCore import QFileSystemWatcher, QObject, QTimer, Signal

from CONFIGURA_ import ARQUIVO_EXECUTORES, _ler_json
from LOG_.log import log

_ARQ = "gerenciador_executores.py"
_instancia: GerenciadorExecutores | None = None


def exec_global() -> "GerenciadorExecutores":
    """Retorna a instância compartilhada pelo Explorer e pelos terminais."""
    global _instancia
    if _instancia is None:
        _instancia = GerenciadorExecutores()
    return _instancia


class GerenciadorExecutores(QObject):
    """Mantém executores.json em memória e persiste alterações com segurança."""

    executores_alterados = Signal()

    def __init__(self, caminho: str | None = None) -> None:
        super().__init__()
        self._caminho = os.fspath(caminho or ARQUIVO_EXECUTORES)
        self._dados: dict[str, dict] = {}

        self._watcher = QFileSystemWatcher(self)
        self._watcher.fileChanged.connect(self._ao_arquivo_alterado)
        self._timer_reload = QTimer(self)
        self._timer_reload.setSingleShot(True)
        self._timer_reload.setInterval(400)
        self._timer_reload.timeout.connect(self._recarregar_externo)

        self.carregar()
        self._sincronizar_watcher()

    def carregar(self, caminho: str | None = None) -> bool:
        """Carrega o arquivo indicado; em erro, preserva o último estado válido."""
        destino = os.fspath(caminho or self._caminho)
        try:
            dados = _ler_json(destino)
        except (OSError, ValueError, UnicodeError) as exc:
            log.erro(_ARQ, "carregar", f"não foi possível ler '{destino}'", str(exc))
            return False

        if not isinstance(dados, dict) or any(
            not isinstance(nome, str) or not isinstance(config, dict)
            for nome, config in dados.items()
        ):
            log.erro(_ARQ, "carregar", f"formato inválido em '{destino}'")
            return False

        self._caminho = destino
        self._dados = dados
        self._sincronizar_watcher()
        return True

    def recarregar(self) -> bool:
        """Restaura em memória a última configuração válida gravada em disco."""
        if not self.carregar():
            return False
        self.executores_alterados.emit()
        return True

    def linguagens(self) -> list[str]:
        return list(self._dados)

    def get_config(self, linguagem: str) -> dict:
        config = self._dados.get(linguagem, {})
        return copy.deepcopy(config)

    def get_comando(self, linguagem: str) -> str:
        comando = self._dados.get(linguagem, {}).get("comando", "")
        return comando if isinstance(comando, str) else ""

    def ferramenta_disponivel(self, linguagem: str) -> bool:
        comando = self.get_comando(linguagem).strip()
        executavel = comando.split(maxsplit=1)[0] if comando else ""
        return bool(executavel and shutil.which(executavel))

    def set_config(self, linguagem: str, config: dict) -> bool:
        if not isinstance(linguagem, str) or not linguagem.strip():
            log.erro(_ARQ, "set_config", "nome de linguagem inválido")
            return False
        if not isinstance(config, dict):
            log.erro(_ARQ, "set_config", f"configuração inválida para '{linguagem}'")
            return False

        novos_dados = copy.deepcopy(self._dados)
        novos_dados[linguagem] = copy.deepcopy(config)
        if not self._salvar_dados(novos_dados):
            return False

        self._dados = novos_dados
        self._sincronizar_watcher()
        self.executores_alterados.emit()
        return True

    def set_comando(self, linguagem: str, comando: str) -> bool:
        if linguagem not in self._dados:
            log.erro(_ARQ, "set_comando", f"linguagem não configurada: '{linguagem}'")
            return False
        if not isinstance(comando, str):
            log.erro(_ARQ, "set_comando", f"comando inválido para '{linguagem}'")
            return False

        config = self.get_config(linguagem)
        config["comando"] = comando
        return self.set_config(linguagem, config)

    def salvar(self) -> bool:
        """Persiste os dados atuais e notifica os Explorers conectados."""
        if not self._salvar_dados(self._dados):
            return False
        self._sincronizar_watcher()
        self.executores_alterados.emit()
        return True

    def _salvar_dados(self, dados: dict[str, dict]) -> bool:
        temporario = None
        try:
            pasta = os.path.dirname(os.path.abspath(self._caminho))
            os.makedirs(pasta, exist_ok=True)
            descritor, temporario = tempfile.mkstemp(
                prefix=".executores-",
                suffix=".tmp",
                dir=pasta,
            )
            with os.fdopen(descritor, "w", encoding="utf-8") as arquivo:
                json.dump(dados, arquivo, ensure_ascii=False, indent=2)
                arquivo.write("\n")
            os.replace(temporario, self._caminho)
            return True
        except (OSError, TypeError, ValueError) as exc:
            log.erro(_ARQ, "_salvar_dados", f"não foi possível salvar '{self._caminho}'", str(exc))
            return False
        finally:
            if temporario and os.path.exists(temporario):
                try:
                    os.unlink(temporario)
                except OSError as exc:
                    log.aviso(_ARQ, "_salvar_dados", f"arquivo temporário não removido: {exc}")

    def _sincronizar_watcher(self) -> None:
        if os.path.isfile(self._caminho) and self._caminho not in self._watcher.files():
            if not self._watcher.addPath(self._caminho):
                log.aviso(_ARQ, "_sincronizar_watcher", f"não foi possível monitorar '{self._caminho}'")

    def _ao_arquivo_alterado(self, _caminho: str) -> None:
        self._sincronizar_watcher()
        self._timer_reload.start()

    def _recarregar_externo(self) -> None:
        self.recarregar()
