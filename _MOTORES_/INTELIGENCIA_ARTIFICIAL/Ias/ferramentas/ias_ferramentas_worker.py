"""Worker dedicado para execução sequencial das ferramentas da IA."""

from __future__ import annotations

import os
import pathlib
import re
import shlex
import threading

from PySide6.QtCore import QObject, Signal, Slot

from LOG_.log import log
from .._regexes import identidade_tarefa_ferramenta
from . import ias_ferramentas as _ft


def _nome_pacote_normalizado(nome: str) -> str:
    return re.sub(r"[-_.]+", "-", nome).casefold()


def _buscar_pacote_instalado(
    pacotes: list[dict[str, str]],
    nome: str,
) -> dict[str, str] | None:
    nome_normalizado = _nome_pacote_normalizado(nome)
    return next(
        (
            pacote
            for pacote in pacotes
            if _nome_pacote_normalizado(str(pacote.get("nome", "")))
            == nome_normalizado
        ),
        None,
    )


class FerramentasWorker(QObject):
    """Executa tarefas da IA em uma QThread própria, sem tocar na UI."""

    executar_tarefas = Signal(object)
    pill_iniciada = Signal(str, str, str)
    pill_concluida = Signal(str, str, bool, str, str)
    log_ferramenta = Signal(str)
    ferramentas_finalizadas = Signal(object)
    erro_ferramenta = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cancelar_evento = threading.Event()
        self._processo = None
        self.executar_tarefas.connect(self.processar)

    @Slot()
    def cancelar(self) -> None:
        """Cancela a fila e mata somente o subprocesso atual da IA."""
        self._cancelar_evento.set()
        processo = self._processo
        if processo is not None:
            try:
                processo.kill()
            except Exception:
                pass

    @Slot()
    def reiniciar_cancelamento(self) -> None:
        """Permite uma nova carga depois de cancelar a anterior."""
        self._cancelar_evento.clear()

    @Slot(object)
    def processar(self, carga: object) -> None:
        """Processa uma carga de tarefas em ordem estrita."""
        resultados: list[dict] = []
        try:
            dados = carga if isinstance(carga, dict) else {}
            tarefas = dados.get("tarefas", [])
            timeout = float(dados.get("timeout", 120.0))
            raiz = pathlib.Path(dados.get("raiz", "")).resolve()
            self._processo = None

            for tarefa in tarefas:
                if self._cancelar_evento.is_set():
                    break
                token = str(tarefa.get("token", ""))
                tipo = str(tarefa.get("tipo", ""))
                tipo_ui = {
                    "LEGACY_LISTAR": "LISTAR",
                    "LEGACY_LER": "LER",
                    "LEGACY_CRIAR": "CRIAR",
                    "LEGACY_EDITAR": "EDITAR",
                }.get(tipo, tipo)
                caminho = str(
                    tarefa.get("caminho")
                    or tarefa.get("comando")
                    or tarefa.get("pacote")
                    or ""
                )
                self.pill_iniciada.emit(tipo_ui, caminho, token)
                try:
                    resultado = self._executar_tarefa(
                        tarefa, raiz, timeout
                    )
                except Exception as exc:
                    resultado = {
                        "ok": False,
                        "tool": tipo,
                        "path": caminho,
                        "summary": "Falha na execução da ferramenta",
                        "error": str(exc),
                    }
                    log.erro(
                        "ias_ferramentas_worker.py",
                        "processar",
                        str(exc),
                    )
                resultado["_task_identity"] = identidade_tarefa_ferramenta(
                    tarefa
                )
                resultados.append(resultado)
                resumo_ui = str(
                    resultado.get("summary")
                    or resultado.get("error")
                    or "Concluído"
                )
                saida_ui = str(
                    resultado.get("detail")
                    or resultado.get("conteudo")
                    or resultado.get("listagem")
                    or resultado.get("stdout")
                    or resultado.get("stderr")
                    or resultado.get("error")
                    or ""
                ).strip()
                if saida_ui and saida_ui != resumo_ui:
                    resumo_ui = f"{resumo_ui}\n{saida_ui}"
                self.pill_concluida.emit(
                    tipo_ui,
                    caminho,
                    bool(resultado.get("ok")),
                    resumo_ui,
                    token,
                )
                self.log_ferramenta.emit(
                    f"{tipo}: {caminho} — "
                    f"{'ok' if resultado.get('ok') else 'falha'}"
                )
        except Exception as exc:
            log.erro("ias_ferramentas_worker.py", "processar", str(exc))
            self.erro_ferramenta.emit(str(exc))
        finally:
            self._processo = None
            self.ferramentas_finalizadas.emit(resultados)

    def _executar_tarefa(
        self,
        tarefa: dict,
        raiz: pathlib.Path,
        timeout: float,
    ) -> dict:
        tipo = str(tarefa.get("tipo", ""))
        caminho = str(tarefa.get("caminho", ""))

        if tipo == "CRIAR":
            return _ft.criar_arquivo(
                raiz, caminho, str(tarefa.get("conteudo", ""))
            )
        if tipo == "EDITAR":
            return _ft.editar_arquivo(
                raiz,
                caminho,
                str(tarefa.get("de", "")),
                str(tarefa.get("para", "")),
            )
        if tipo == "PATCH":
            return self._aplicar_patch(
                raiz,
                caminho,
                str(tarefa.get("de", "")),
                str(tarefa.get("para", "")),
            )
        if tipo in ("DELETAR", "DEL"):
            return _ft.deletar_arquivo(raiz, caminho)
        if tipo == "LER":
            return _ft.ler_arquivo(raiz, caminho)
        if tipo == "LISTAR":
            return _ft.listar_diretorio(raiz, caminho)
        if tipo == "BUSCAR":
            consulta = str(tarefa.get("consulta", "")).strip()
            return _ft.buscar_texto(raiz, consulta)
        if tipo == "EXEC":
            resultado = _ft.executar_exec(
                raiz, str(tarefa.get("script", ""))
            )
            resultado["tool"] = "EXEC"
            resultado["path"] = ""
            return resultado
        if tipo == "RUN":
            return self._comando(
                raiz,
                str(tarefa.get("comando", "")),
                timeout,
                shell=True,
                tool="RUN",
            )
        if tipo == "PWSH":
            comando = self._comando_pwsh(
                str(tarefa.get("comando", ""))
            )
            return self._comando(
                raiz, comando, timeout, shell=False, tool="PWSH"
            )
        if tipo == "GIT":
            comando = str(tarefa.get("comando", ""))
            if not comando.casefold().startswith("git"):
                comando = "git " + comando
            return self._comando(
                raiz,
                comando,
                timeout,
                shell=os.name == "nt",
                tool="GIT",
            )
        if tipo == "PACOTES":
            from .ias_leitor import listar_pacotes_venv
            from _MOTORES_.AMBIENTE_python.hen_pacotes_util import (
                normalizar_spec_pacote,
            )

            pacotes, erro = listar_pacotes_venv(raiz)
            if erro:
                return {
                    "ok": False,
                    "tool": "PACOTES",
                    "path": str(tarefa.get("pacote", "")),
                    "summary": "Não foi possível consultar os pacotes da .venv",
                    "error": erro,
                }

            consulta = str(tarefa.get("pacote", "")).strip()
            if not consulta:
                detalhe = "\n".join(
                    f"- {pacote['nome']}=={pacote['versao']}"
                    for pacote in pacotes
                ) or "(nenhum pacote instalado na .venv do projeto)"
                return {
                    "ok": True,
                    "tool": "PACOTES",
                    "path": "venv do projeto",
                    "summary": f"{len(pacotes)} pacote(s) instalado(s)",
                    "detail": detalhe,
                }

            if re.search(r"(?:==|>=|<=|~=|!=|>|<)", consulta):
                return {
                    "ok": False,
                    "tool": "PACOTES",
                    "path": consulta,
                    "summary": "Informe somente o nome do pacote para consultar",
                    "error": "HEN-PACOTES aceita um nome de pacote, sem restrição de versão.",
                }
            try:
                nome, _ = normalizar_spec_pacote(consulta)
            except ValueError as exc:
                return {
                    "ok": False,
                    "tool": "PACOTES",
                    "path": consulta,
                    "summary": "Consulta de pacote inválida",
                    "error": str(exc),
                }

            instalado = _buscar_pacote_instalado(pacotes, nome)
            if instalado:
                detalhe = (
                    f"{instalado['nome']}=={instalado['versao']} está instalado."
                )
            else:
                detalhe = f"{nome} não está instalado na .venv do projeto."
            return {
                "ok": True,
                "tool": "PACOTES",
                "path": nome,
                "summary": "Consulta de pacote concluída",
                "detail": detalhe,
            }
        if tipo == "PIP":
            pacote = str(tarefa.get("pacote", ""))
            from _MOTORES_.AMBIENTE_python.hen_pacotes_util import (
                normalizar_spec_pacote,
            )

            try:
                normalizar_spec_pacote(pacote)
            except ValueError as exc:
                return {
                    "ok": False,
                    "tool": "PIP",
                    "path": pacote,
                    "summary": "Especificação de pacote inválida",
                    "error": str(exc),
                }

            python = self._python_projeto(raiz)
            if not python:
                return {
                    "ok": False,
                    "tool": "PIP",
                    "path": pacote,
                    "summary": "A .venv do projeto não está disponível",
                    "error": (
                        "Instalação bloqueada: a .venv do projeto não está "
                        "disponível; o Python da IDE não será usado."
                    ),
                }

            from .ias_leitor import listar_pacotes_venv

            pacotes, erro = listar_pacotes_venv(raiz)
            if erro:
                return {
                    "ok": False,
                    "tool": "PIP",
                    "path": pacote,
                    "summary": (
                        "Instalação cancelada porque não foi possível "
                        "verificar os pacotes instalados"
                    ),
                    "error": erro,
                }
            nome, versao = normalizar_spec_pacote(pacote)
            instalado = _buscar_pacote_instalado(pacotes, nome)
            tem_restricao = bool(
                re.search(r"(?:==|>=|<=|~=|!=|>|<)", pacote)
            )
            if instalado and (
                not tem_restricao
                or (versao and instalado["versao"] == versao)
            ):
                return {
                    "ok": True,
                    "tool": "PIP",
                    "path": pacote,
                    "summary": "Pacote já instalado; nenhuma instalação executada",
                    "detail": f"{instalado['nome']}=={instalado['versao']}",
                    "package_spec": pacote,
                    "packages": pacotes,
                    "already_installed": True,
                }

            resultado = self._comando(
                raiz,
                [
                    python,
                    "-m",
                    "pip",
                    "install",
                    pacote,
                ],
                timeout,
                shell=False,
                tool="PIP",
            )
            resultado["package_spec"] = pacote
            if resultado.get("ok"):
                pacotes, erro = listar_pacotes_venv(raiz)
                resultado["packages"] = pacotes
                resultado["packages_error"] = erro
            return resultado
        if tipo == "LEGACY_LISTAR":
            return _ft.listar_diretorio(raiz, caminho)
        if tipo == "LEGACY_LER":
            return _ft.ler_arquivo(raiz, caminho)
        if tipo == "LEGACY_CRIAR":
            return _ft.criar_arquivo(
                raiz, caminho, str(tarefa.get("conteudo", ""))
            )
        if tipo == "LEGACY_EDITAR":
            return _ft.editar_arquivo(
                raiz,
                caminho,
                str(tarefa.get("de", "")),
                str(tarefa.get("para", "")),
            )

        return {
            "ok": False,
            "tool": tipo,
            "path": caminho,
            "summary": "Tipo de ferramenta desconhecido",
            "error": f"tipo não suportado: {tipo}",
        }

    def _aplicar_patch(
        self,
        raiz: pathlib.Path,
        caminho: str,
        antes: str,
        depois: str,
    ) -> dict:
        candidatos = [pathlib.Path(caminho)]
        if caminho:
            candidatos.append(pathlib.Path(caminho).name)
        nome = pathlib.Path(caminho).name
        for item in raiz.rglob(nome):
            try:
                relativos = item.resolve().relative_to(raiz.resolve())
            except ValueError:
                continue
            if relativos not in candidatos:
                candidatos.append(relativos)

        for relativo in candidatos:
            try:
                alvo = _ft._resolver_seguro(raiz, str(relativo))
            except (ValueError, PermissionError):
                continue
            if not alvo.is_file():
                continue
            resultado = _ft.editar_arquivo(
                raiz,
                str(alvo.relative_to(raiz.resolve())),
                antes,
                depois,
            )
            if resultado.get("ok"):
                resultado["tool"] = "PATCH"
                resultado["path"] = caminho
                return resultado
        return {
            "ok": False,
            "tool": "PATCH",
            "path": caminho,
            "summary": "Arquivo ou trecho original não encontrado",
            "error": "arquivo ou trecho original não encontrado",
        }

    def _comando(
        self,
        raiz: pathlib.Path,
        comando: str | list[str],
        timeout: float,
        *,
        shell: bool,
        tool: str,
    ) -> dict:
        if isinstance(comando, str) and not shell:
            comando = (
                shlex.split(comando, posix=os.name != "nt")
                if os.name != "nt"
                else comando
            )
        resultado = _ft.executar_comando_isolado(
            raiz,
            comando,
            timeout=timeout,
            shell=shell,
            ao_criar_processo=self._registrar_processo,
        )
        resultado["tool"] = tool
        return resultado

    @staticmethod
    def _comando_pwsh(comando: str) -> list[str]:
        executavel = "powershell.exe" if os.name == "nt" else "pwsh"
        return [
            executavel,
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            comando,
        ]

    @staticmethod
    def _python_projeto(raiz: pathlib.Path) -> str:
        from COMPARTILHADO_.processos.venv_projeto import python_venv_projeto

        return python_venv_projeto(str(raiz))

    def _registrar_processo(self, processo) -> None:
        self._processo = processo
