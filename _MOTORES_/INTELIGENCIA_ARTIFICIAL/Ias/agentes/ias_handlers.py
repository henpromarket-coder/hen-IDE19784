# 📁 _PAINEL_DIREITO_/Ias/agentes/ias_handlers.py
"""
_HandlersMixin — handlers dos protocolos HEN-* e resolução de [VER:].

Extraído de painel_ia.py para reduzir o tamanho do arquivo principal.
PainelIA herda este mixin e ganha todos os métodos abaixo via self.

Métodos expostos:
  _executar_ferramentas      → HEN-CRIAR / HEN-DELETAR / HEN-LER / HEN-LISTAR / HEN-EDITAR / HEN-EXEC
  _patch_em_disco            → HEn-PATCH em arquivo fechado (BUG-PATCH-01)
  _aplicar_edicao_cirurgica  → HEn-PATCH no editor aberto (QTextCursor)
  _processar_hen_run        → HEn-RUN via RunOutputWidget (terminal de saída)
  _processar_hen_pwsh       → HEn-PWSH via RunOutputWidget (PowerShell/servidor)
  _processar_hen_del        → HEn-DEL com confirmação
  _processar_hen_git        → HEn-GIT
  _processar_hen_exec       → HEn-EXEC — edição em lote com sandbox Python (duas camadas)
  _instalar_pacote_pip       → botão pip rápido
  _processar_hen_pip        → HEN-PIP na .venv do projeto e registro em .hen/pacots_instal.json
  _resolver_ver              → substitui [VER: arquivo] no texto da mensagem
  _resolver_ver_resposta     → injeta conteúdo de [VER:] no histórico e re-chama IA
"""
import html
import os
import pathlib
import subprocess
import ast
import re
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, QThread, Qt, Slot

from LOG_.log import log
from COMPARTILHADO_.THREAD.diagnostico_workers import diagnostico_workers
from _NUCLEO_.contratos import CapabilityUnavailable
from .._regexes import (
    _RE_VER,
    _RE_CIRURGICO,
    _RE_HEN_PIP,
    _RE_HEN_PACOTES,
    _RE_HEN_RUN,
    _RE_HEN_PWSH,
    _RE_HEN_DEL,
    _RE_HEN_GIT,
    _RE_FERR_CRIAR,
    _RE_FERR_DELETAR,
    _RE_FERR_LER,
    _RE_FERR_LISTAR,
    _RE_FERR_BUSCAR,
    _RE_FERR_EDITAR,
    _RE_HEN_EXEC,
    _tarefa_tem_placeholder,
    _RE_PIP_MENTION,
    _RE_ARQUIVO_GERADO,
    _SHELLS_IA,
    filtrar_tarefas_repetidas,
)
from ..atividade_texto import contar_linhas_diff as _contar_linhas_diff
from ..ferramentas.ias_leitor import conteudo_arquivo


class _FerramentasUiRelay(QObject):
    """Entrega eventos do worker por slots Qt pertencentes à thread da UI."""

    def __init__(self, painel):
        super().__init__(painel)
        self._painel = painel

    @Slot(str, str, str)
    def pill_iniciada(self, tipo: str, caminho: str, token: str) -> None:
        self._painel._on_ferramenta_pill_iniciada(tipo, caminho, token)

    @Slot(str, str, bool, str, str)
    def pill_concluida(
        self,
        tipo: str,
        caminho: str,
        ok: bool,
        detalhe: str,
        token: str,
    ) -> None:
        self._painel._on_ferramenta_pill_concluida(
            tipo, caminho, ok, detalhe, token
        )

    @Slot(str)
    def log_ferramenta(self, mensagem: str) -> None:
        self._painel._on_ferramenta_log(mensagem)

    @Slot(object)
    def ferramentas_finalizadas(self, resultados: list) -> None:
        self._painel._on_ferramentas_finalizadas(resultados)

    @Slot(str)
    def erro_ferramenta(self, mensagem: str) -> None:
        self._painel._on_ferramenta_erro(mensagem)


class _HandlersMixin:
    """Mixin puro (sem QObject). Requer self com atributos de PainelIA."""

    if TYPE_CHECKING:
        # Implementado pelo _OrquestradorMixin, que é irmão deste mixin em
        # PainelIA. A declaração só existe para o verificador estático.
        def _resultado_ferramenta_async(self, resultado: str) -> None: ...

    # Compatibilidade com o formato de chamadas que alguns modelos emitem
    # quando recebem um histórico exportado com tool_call_start/tool_call_end.
    # O formato oficial da IDE continua sendo HEN-*, mas essas leituras não
    # podem ficar expostas como texto no chat sem serem executadas.
    _RE_CHAMADA_LEGADA = re.compile(
        r"\b(heim_list_files|hen_list_files|list_files|"
        r"heim_read_file|hen_read_file|read_file|"
        r"heim_write_file|hen_write_file|write_file|"
        r"heim_edit_file|hen_edit_file|edit_file|"
        r"apply_patch|replace_in_file|update_file)\s*\((.*?)\)",
        re.IGNORECASE | re.DOTALL,
    )
    _FERRAMENTAS_LEGADAS_LISTAR = {
        "heim_list_files", "hen_list_files", "list_files",
    }
    _FERRAMENTAS_LEGADAS_LER = {
        "heim_read_file", "hen_read_file", "read_file",
    }
    _FERRAMENTAS_LEGADAS_ESCREVER = {
        "heim_write_file", "hen_write_file", "write_file",
    }
    _FERRAMENTAS_LEGADAS_EDITAR = {
        "heim_edit_file", "hen_edit_file", "edit_file",
        "apply_patch", "replace_in_file", "update_file",
    }

    def _atualizar_arvore_host(self, raiz=None):
        host = getattr(self, "_host", None)
        if host is None:
            return CapabilityUnavailable(
                "refresh_file_tree", "O host do núcleo não foi conectado."
            )
        resultado = host.refresh_file_tree(str(raiz) if raiz else None)
        if isinstance(resultado, CapabilityUnavailable):
            log.info(
                "ias_handlers.py",
                "_atualizar_arvore_host",
                resultado.message,
            )
        return resultado

    @classmethod
    def _extrair_chamadas_legadas(cls, resposta: str) -> list[tuple[str, str]]:
        """Extrai chamadas textuais sem cortar strings que contenham ``)``."""
        nome_re = re.compile(
            r"\b(heim_list_files|hen_list_files|list_files|"
            r"heim_read_file|hen_read_file|read_file|"
            r"heim_write_file|hen_write_file|write_file|"
            r"heim_edit_file|hen_edit_file|edit_file|"
            r"apply_patch|replace_in_file|update_file)\s*\(",
            re.IGNORECASE,
        )
        chamadas: list[tuple[str, str]] = []
        for match in nome_re.finditer(resposta):
            inicio = match.end()
            profundidade = 1
            quote: str | None = None
            escapado = False
            fim = inicio
            for indice in range(inicio, len(resposta)):
                caractere = resposta[indice]
                if quote is not None:
                    if escapado:
                        escapado = False
                    elif caractere == "\\":
                        escapado = True
                    elif caractere == quote:
                        quote = None
                    continue
                if caractere in ("'", '"'):
                    quote = caractere
                elif caractere == "(":
                    profundidade += 1
                elif caractere == ")":
                    profundidade -= 1
                    if profundidade == 0:
                        fim = indice
                        break
            if profundidade == 0:
                chamadas.append((match.group(1), resposta[inicio:fim]))
        return chamadas

    def _processar_chamadas_legadas(self, resposta: str) -> bool:
        """Converte chamadas legadas em tarefas para o worker dedicado."""
        raiz = getattr(self, "_raiz", None)
        if raiz is None:
            return False
        chamadas = self._extrair_chamadas_legadas(resposta)
        if not chamadas:
            return False
        tarefas = []
        for nome_raw, argumentos_raw in chamadas:
            nome = nome_raw.lower()
            try:
                arvore = ast.parse(
                    f"_f({argumentos_raw})",
                    mode="eval",
                ).body
                argumentos = {
                    kw.arg: ast.literal_eval(kw.value)
                    for kw in arvore.keywords
                    if kw.arg
                }
                pos_args = [
                    ast.literal_eval(arg)
                    for arg in arvore.args
                ]
                caminho = (
                    argumentos.get("path")
                    or argumentos.get("file_path")
                    or argumentos.get("filename")
                )
                if caminho is None and pos_args:
                    caminho = pos_args[0]
                if not isinstance(caminho, str) or not caminho.strip():
                    raise ValueError("argumento path ausente ou inválido")
                caminho = caminho.strip()

                # O formato legado costuma trazer o caminho absoluto do
                # projeto. Converte-o para relativo antes de chamar a API
                # segura, que rejeita absolutos por padrão.
                alvo = pathlib.Path(caminho)
                if alvo.is_absolute():
                    try:
                        caminho = str(alvo.resolve().relative_to(raiz.resolve()))
                    except ValueError:
                        raise ValueError("caminho fora da raiz do projeto")

                if nome in self._FERRAMENTAS_LEGADAS_LISTAR:
                    tarefa = {"tipo": "LEGACY_LISTAR", "caminho": caminho}
                elif nome in self._FERRAMENTAS_LEGADAS_LER:
                    tarefa = {"tipo": "LEGACY_LER", "caminho": caminho}
                elif nome in self._FERRAMENTAS_LEGADAS_ESCREVER:
                    conteudo = next(
                        (
                            argumentos[chave]
                            for chave in ("content", "contents", "text")
                            if chave in argumentos
                        ),
                        None,
                    )
                    if conteudo is None and len(pos_args) > 1:
                        conteudo = pos_args[1]
                    if not isinstance(conteudo, str):
                        raise ValueError(
                            "argumento content/text ausente ou inválido"
                        )
                    tarefa = {
                        "tipo": "LEGACY_CRIAR",
                        "caminho": caminho,
                        "conteudo": conteudo,
                    }
                else:
                    antes = next(
                        (
                            argumentos[chave]
                            for chave in ("old", "before", "de", "search")
                            if chave in argumentos
                        ),
                        None,
                    )
                    depois = next(
                        (
                            argumentos[chave]
                            for chave in ("new", "after", "para", "replace")
                            if chave in argumentos
                        ),
                        None,
                    )
                    if antes is None and len(pos_args) > 1:
                        antes = pos_args[1]
                    if depois is None and len(pos_args) > 2:
                        depois = pos_args[2]
                    if not isinstance(antes, str) or not isinstance(depois, str):
                        raise ValueError(
                            "argumentos old/new (ou before/after) ausentes ou inválidos"
                        )
                    tarefa = {
                        "tipo": "LEGACY_EDITAR",
                        "caminho": caminho,
                        "de": antes,
                        "para": depois,
                    }
                tarefas.append(tarefa)
            except Exception as exc:
                log.erro(
                    "ias_handlers.py",
                    "_processar_chamadas_legadas",
                    str(exc),
                )
        if not tarefas:
            return False
        self._agendar_ferramentas(tarefas)
        return True

    # ── Ferramentas autônomas: HEN-CRIAR / HEN-DELETAR / HEN-LER / HEN-LISTAR / HEN-EDITAR ──

    def _executar_ferramentas(self, texto: str | list[dict]) -> bool:
        """Agenda tarefas extraídas e bloqueia placeholders só no código afetado."""
        tarefas = (
            [dict(tarefa) for tarefa in texto]
            if isinstance(texto, list)
            else self._tarefas_da_resposta(texto)
        )
        havia_tarefas = bool(tarefas)
        tarefas_seguras = []
        tarefas, repetidas = filtrar_tarefas_repetidas(
            tarefas,
            getattr(self, "_agente_acoes", []),
        )
        for tarefa in repetidas:
            alvo = (
                tarefa.get("caminho")
                or tarefa.get("comando")
                or tarefa.get("consulta")
                or tarefa.get("pacote")
                or tarefa["tipo"]
            )
            mensagem = (
                f"Repetição ignorada: {tarefa['tipo']} em '{alvo}' "
                "já foi executada com sucesso nesta tarefa."
            )
            self._chat.append_mensagem("sistema", mensagem)
            log.aviso("ias_handlers.py", "_executar_ferramentas", mensagem)
        for tarefa in tarefas:
            if _tarefa_tem_placeholder(tarefa):
                caminho = (
                    tarefa.get("caminho")
                    or tarefa.get("comando")
                    or tarefa["tipo"]
                )
                self._chat.append_mensagem(
                    "sistema",
                    f"Operação {tarefa['tipo']} bloqueada em '{caminho}': "
                    "o código contém um placeholder. As outras tarefas "
                    "continuam pelo fluxo normal.",
                )
                log.aviso(
                    "ias_handlers.py",
                    "_executar_ferramentas",
                    f"{tarefa['tipo']} bloqueada por placeholder em {caminho}",
                )
                continue
            if tarefa["tipo"] == "PIP" and not self._validar_instalacao_pacote(tarefa):
                continue
            tarefas_seguras.append(tarefa)
        self._agendar_ferramentas(tarefas_seguras)
        return havia_tarefas

    def _validar_instalacao_pacote(self, tarefa: dict) -> bool:
        validar_instalacao = getattr(
            self._host, "validate_project_package_install", None
        )
        resultado_validacao = (
            validar_instalacao(tarefa["pacote"])
            if callable(validar_instalacao)
            else CapabilityUnavailable(
                "install_project_package",
                "O host não disponibiliza validação de instalação.",
            )
        )
        if isinstance(resultado_validacao, CapabilityUnavailable):
            self._chat.append_mensagem("sistema", resultado_validacao.message)
            return False
        return True

    def _tarefas_da_resposta(self, texto: str) -> list[dict]:
        """Extrai protocolos reais e preserva a ordem textual."""
        tarefas: list[tuple[int, dict]] = []

        def adicionar(regex, tipo, campos):
            for match in regex.finditer(texto):
                valores = match.groups()
                tarefa = {"tipo": tipo}
                for indice, chave in enumerate(campos):
                    tarefa[chave] = valores[indice]
                tarefas.append((match.start(), tarefa))

        adicionar(_RE_FERR_CRIAR, "CRIAR", ("caminho", "conteudo"))
        adicionar(_RE_FERR_EDITAR, "EDITAR", ("caminho", "de", "para"))
        adicionar(_RE_FERR_DELETAR, "DELETAR", ("caminho",))
        adicionar(_RE_FERR_LER, "LER", ("caminho",))
        adicionar(_RE_FERR_LISTAR, "LISTAR", ("caminho",))
        adicionar(_RE_FERR_BUSCAR, "BUSCAR", ("consulta",))
        adicionar(_RE_CIRURGICO, "PATCH", ("caminho", "de", "para"))
        adicionar(_RE_HEN_EXEC, "EXEC", ("script",))
        adicionar(_RE_HEN_RUN, "RUN", ("comando",))
        adicionar(_RE_HEN_PWSH, "PWSH", ("comando",))
        adicionar(_RE_HEN_DEL, "DEL", ("caminho",))
        adicionar(_RE_HEN_GIT, "GIT", ("comando",))
        adicionar(_RE_HEN_PACOTES, "PACOTES", ("pacote",))
        adicionar(_RE_HEN_PIP, "PIP", ("pacote",))

        # Compatibilidade: blocos ```arquivo.py``` também são gravados pelo
        # worker, nunca pela MainThread.
        if not _RE_FERR_CRIAR.search(texto):
            tarefas_codigo = []
            for match in _RE_ARQUIVO_GERADO.finditer(texto):
                if match.group(1).lower() in _SHELLS_IA:
                    continue
                caminho = re.sub(
                    r"^#\s*📁?\s*", "", match.group(2).strip()
                ).strip()
                if (
                    not re.search(r"\.\w{1,6}$", caminho)
                    or " " in caminho
                    or any(c in caminho for c in ":*?<>|")
                ):
                    continue
                tarefas_codigo.append((
                    match.start(),
                    {
                        "tipo": "CRIAR",
                        "caminho": caminho.lstrip("/\\"),
                        "conteudo": match.group(3),
                    },
                ))
            tarefas.extend(tarefas_codigo)

        tarefas.sort(key=lambda item: item[0])
        saida = []
        for _, tarefa in tarefas:
            tarefa["caminho"] = str(tarefa.get("caminho", "")).strip()
            tarefa["comando"] = str(tarefa.get("comando", "")).strip()
            tarefa["pacote"] = str(tarefa.get("pacote", "")).strip()
            tarefa["script"] = str(tarefa.get("script", "")).strip()
            if tarefa["tipo"] == "PIP" and not self._validar_instalacao_pacote(tarefa):
                continue
            saida.append(tarefa)

        return saida

    def _aprovar_tarefas_ferramenta(self, tarefas: list[dict]) -> list[dict]:
        """Pede aprovação antes de qualquer ferramenta com efeitos colaterais."""
        if getattr(self, "_popup_confirmacao_ativa", False):
            log.aviso(
                "ias_handlers.py",
                "_aprovar_tarefas_ferramenta",
                "Popup já ativo; tarefas protegidas aguardam o diálogo atual.",
            )
            return [
                tarefa for tarefa in tarefas
                if tarefa["tipo"] not in {
                    "CRIAR", "EDITAR", "PATCH", "DELETAR", "DEL",
                    "EXEC", "RUN", "PWSH", "GIT", "PIP",
                    "LEGACY_CRIAR", "LEGACY_EDITAR",
                }
            ]
        tipos_com_aprovacao = {
            "CRIAR", "EDITAR", "PATCH", "DELETAR", "DEL",
            "EXEC", "RUN", "PWSH", "GIT", "PIP",
            "LEGACY_CRIAR", "LEGACY_EDITAR",
        }
        protegidas = [
            tarefa for tarefa in tarefas
            if tarefa["tipo"] in tipos_com_aprovacao
        ]
        if protegidas:
            descricao_tipo = {
                "CRIAR": "Criar/sobrescrever arquivo",
                "EDITAR": "Editar arquivo",
                "PATCH": "Aplicar patch",
                "DELETAR": "Excluir arquivo (com backup)",
                "DEL": "Excluir arquivo (com backup)",
                "EXEC": "Executar script na sandbox",
                "RUN": "Executar comando",
                "PWSH": "Executar comando PowerShell",
                "GIT": "Executar comando Git",
                "PIP": "Instalar pacote na .venv do projeto",
                "LEGACY_CRIAR": "Criar/sobrescrever arquivo",
                "LEGACY_EDITAR": "Editar arquivo",
            }
            linhas = []
            for tarefa in protegidas:
                partes = []
                if tarefa.get("caminho"):
                    partes.append(str(tarefa["caminho"]))
                for campo in (
                    "pacote", "comando", "script", "conteudo", "de", "para"
                ):
                    valor = str(tarefa.get(campo, "")).strip()
                    if valor:
                        partes.append(valor.replace("\n", " ")[:200])
                detalhe = " — ".join(partes)
                if detalhe:
                    detalhe = html.escape(detalhe[:500])
                    linhas.append(
                        f"&nbsp;&nbsp;• {descricao_tipo[tarefa['tipo']]}: "
                        f"<code>{detalhe}</code>"
                    )
                else:
                    linhas.append(
                        f"&nbsp;&nbsp;• {descricao_tipo[tarefa['tipo']]}"
                    )
            from COMPARTILHADO_.UTILITARIOS.hen_pou_pap import HenPopup
            self._popup_confirmacao_ativa = True
            try:
                aprovado = HenPopup.confirmar(
                    "Confirmar ações da IA",
                    f"A IA solicitou <b>{len(protegidas)}</b> operação(ões):"
                    f"<br><br>{'<br>'.join(linhas)}",
                    informativo=(
                        "A leitura/listagem não exige confirmação. Escritas, "
                        "instalações, exclusões e comandos só serão executados "
                        "após sua aprovação."
                    ),
                    parent=self,
                )
            finally:
                self._popup_confirmacao_ativa = False
            if not aprovado:
                self._chat.append_mensagem(
                    "sistema",
                    "As operações que exigem aprovação foram canceladas. "
                    "Ações somente de leitura ainda poderão ser executadas.",
                )
                tarefas = [
                    tarefa for tarefa in tarefas
                    if tarefa["tipo"] not in tipos_com_aprovacao
                ]
        return tarefas

    def _garantir_worker_ferramentas(self):
        if getattr(self, "_ferramentas_worker", None) is not None:
            return
        from ..ferramentas.ias_ferramentas_worker import FerramentasWorker

        thread = QThread()
        worker = FerramentasWorker()
        worker.moveToThread(thread)
        ui = self._ferramentas_ui_relay
        worker.pill_iniciada.connect(
            ui.pill_iniciada,
            Qt.ConnectionType.QueuedConnection,
        )
        worker.pill_concluida.connect(
            ui.pill_concluida,
            Qt.ConnectionType.QueuedConnection,
        )
        worker.log_ferramenta.connect(
            ui.log_ferramenta,
            Qt.ConnectionType.QueuedConnection,
        )
        worker.ferramentas_finalizadas.connect(
            ui.ferramentas_finalizadas,
            Qt.ConnectionType.QueuedConnection,
        )
        worker.erro_ferramenta.connect(
            ui.erro_ferramenta,
            Qt.ConnectionType.QueuedConnection,
        )
        thread.finished.connect(worker.deleteLater)
        self._ferramentas_thread = thread
        self._ferramentas_worker = worker
        thread.start()

    def _agendar_ferramentas(self, tarefas: list[dict]) -> None:
        if not tarefas:
            return
        if getattr(self, "_raiz", None) is None:
            log.erro(
                "ias_handlers.py",
                "_agendar_ferramentas",
                "Nenhum projeto ativo",
            )
            return
        tarefas, repetidas = filtrar_tarefas_repetidas(
            tarefas,
            getattr(self, "_agente_acoes", []),
        )
        for tarefa in repetidas:
            alvo = (
                tarefa.get("caminho")
                or tarefa.get("comando")
                or tarefa.get("consulta")
                or tarefa.get("pacote")
                or tarefa["tipo"]
            )
            mensagem = (
                f"Repetição ignorada: {tarefa['tipo']} em '{alvo}' "
                "já foi executada com sucesso nesta tarefa."
            )
            self._chat.append_mensagem("sistema", mensagem)
            log.aviso("ias_handlers.py", "_agendar_ferramentas", mensagem)
        if not tarefas:
            return
        tarefas = self._aprovar_tarefas_ferramenta(tarefas)
        if not tarefas:
            return
        self._garantir_worker_ferramentas()
        try:
            self._ferramentas_worker.reiniciar_cancelamento()
        except Exception as exc:
            log.erro(
                "ias_handlers.py",
                "_agendar_ferramentas",
                str(exc),
            )
        limite = 8
        turno = getattr(self, "_ferramentas_turno", 0)
        if turno + len(tarefas) > limite:
            self._chat.append_mensagem(
                "sistema",
                f"Limite de segurança atingido ({limite} ferramentas neste turno).",
            )
            return
        self._ferramentas_turno = turno + len(tarefas)
        self._barreira_ferramentas_ativa = True
        self._ferramentas_pendentes = 1
        self._chat.set_digitando(True)
        contextos = getattr(self, "_ferramentas_atividade_contextos", None)
        if not isinstance(contextos, dict):
            contextos = {}
            self._ferramentas_atividade_contextos = contextos
        for indice, tarefa in enumerate(tarefas):
            tarefa["token"] = f"{id(self)}:{turno}:{indice}"
            contextos[tarefa["token"]] = tarefa
        self._ferramentas_worker.executar_tarefas.emit({
            "tarefas": tarefas,
            "raiz": str(self._raiz),
            "timeout": float(
                self.config.get(
                    "timeout_ferramentas",
                    self.config.get("timeout", 120.0),
                )
            ),
        })

    def _cancelar_ferramentas(self) -> None:
        worker = getattr(self, "_ferramentas_worker", None)
        if worker is not None:
            try:
                worker.cancelar()
            except Exception as exc:
                log.erro("ias_handlers.py", "_cancelar_ferramentas", str(exc))

    @Slot(str, str, str)
    def _on_ferramenta_pill_iniciada(
        self, tipo: str, caminho: str, token: str
    ) -> None:
        try:
            pill = self._chat.iniciar_ferramenta(tipo, caminho)
            self._ferramentas_pills[token] = pill
            tarefa = getattr(
                self, "_ferramentas_atividade_contextos", {}
            ).get(token, {})
            if tipo in {"EDITAR", "PATCH"} and hasattr(
                pill, "definir_diferenca"
            ):
                adicionadas, removidas = _contar_linhas_diff(
                    tarefa.get("de", ""),
                    tarefa.get("para", ""),
                )
                pill.definir_diferenca(adicionadas, removidas)
                if hasattr(pill, "definir_diff"):
                    pill.definir_diff(
                        tarefa.get("de", ""),
                        tarefa.get("para", ""),
                    )
            status = {
                "CRIAR": f"Criando `{caminho}`...",
                "EDITAR": f"Editando `{caminho}`...",
                "PATCH": f"Aplicando patch em `{caminho}`...",
                "DELETAR": f"Apagando `{caminho}`...",
                "DEL": f"Apagando `{caminho}`...",
                "LER": f"Lendo `{caminho}`...",
                "LISTAR": f"Listando `{caminho}`...",
                "BUSCAR": f"Buscando `{caminho}`...",
                "EXEC": "Executando script Python...",
                "RUN": f"Executando `{caminho}`...",
                "PWSH": f"Executando PowerShell `{caminho}`...",
                "GIT": f"Executando Git `{caminho}`...",
                "PACOTES": f"Consultando pacotes `{caminho}`...",
                "PIP": f"Instalando `{caminho}`...",
            }.get(tipo, f"Executando {tipo.lower()}...")
            self._set_status("mdi.cog-outline", status, "E")
            self._chat.set_status_agente(status)
        except Exception as exc:
            log.erro("ias_handlers.py", "_on_ferramenta_pill_iniciada", str(exc))

    @Slot(str, str, bool, str, str)
    def _on_ferramenta_pill_concluida(
        self,
        _tipo: str,
        _caminho: str,
        ok: bool,
        detalhe: str,
        token: str,
    ) -> None:
        try:
            pill = self._ferramentas_pills.pop(token, None)
            getattr(
                self, "_ferramentas_atividade_contextos", {}
            ).pop(token, None)
            if pill is not None:
                pill.concluir(ok, detalhe)
        except Exception as exc:
            log.erro("ias_handlers.py", "_on_ferramenta_pill_concluida", str(exc))

    @Slot(str)
    def _on_ferramenta_log(self, mensagem: str) -> None:
        log.info("ias_handlers.py", "_on_ferramenta_log", mensagem)

    @Slot(object)
    def _on_ferramentas_finalizadas(self, resultados: list) -> None:
        try:
            if getattr(self, "_run_cancelado", False):
                getattr(
                    self, "_ferramentas_atividade_contextos", {}
                ).clear()
                self._chat.finalizar_atividades()
                self._ferramentas_pendentes = 0
                self._barreira_ferramentas_ativa = False
                self._resposta_pendente_ferramentas = None
                return
            for resultado in resultados:
                if resultado.get("tool") == "PIP" and resultado.get("ok"):
                    pacotes = resultado.get("packages")

                    spec = str(resultado.get("package_spec") or "")
                    if spec:
                        spec_registro = spec
                        try:
                            from _MOTORES_.AMBIENTE_python.hen_pacotes_util import (
                                normalizar_spec_pacote,
                            )

                            nome, versao = normalizar_spec_pacote(spec)
                            if not versao:
                                normalizado = re.sub(
                                    r"[-_.]+", "-", nome
                                ).casefold()
                                instalado = next(
                                    (
                                        pacote for pacote in (pacotes or [])
                                        if re.sub(
                                            r"[-_.]+",
                                            "-",
                                            str(pacote.get("nome", "")),
                                        ).casefold() == normalizado
                                    ),
                                    None,
                                )
                                if instalado:
                                    spec_registro = (
                                        f"{nome}=={instalado['versao']}"
                                    )
                        except (ImportError, ValueError, TypeError) as exc:
                            log.erro(
                                "ias_handlers.py",
                                "_on_ferramentas_finalizadas",
                                f"não foi possível normalizar pacote {spec!r}: {exc}",
                            )

                        registrar = getattr(
                            self._host, "register_installed_packages", None
                        )
                        falha_registro = (
                            registrar([spec_registro])
                            if callable(registrar)
                            else CapabilityUnavailable(
                                "register_installed_packages",
                                "O host não disponibiliza o registro de pacotes.",
                            )
                        )
                        if isinstance(falha_registro, CapabilityUnavailable):
                            aviso = (
                                "Pacote instalado, mas não registrado no projeto: "
                                + falha_registro.message
                            )
                            resultado["detail"] = (
                                f"{resultado.get('detail') or ''}\n{aviso}"
                            ).strip()
                            log.erro(
                                "ias_handlers.py",
                                "_on_ferramentas_finalizadas",
                                aviso,
                            )
                self._registrar_resultado_ferramenta(resultado)
                self._agente_acoes.append({
                    "ok": bool(resultado.get("ok")),
                    "identidade": tuple(
                        resultado.get("_task_identity") or ()
                    ),
                    "tool": str(resultado.get("tool") or "FERRAMENTA"),
                    "path": str(
                        resultado.get("path")
                        or resultado.get("caminho")
                        or resultado.get("comando")
                        or resultado.get("alvo")
                        or ""
                    ),
                    "summary": str(
                        resultado.get("summary")
                        or resultado.get("error")
                        or resultado.get("erro")
                        or ""
                    ),
                })
                if (
                    resultado.get("ok")
                    and resultado.get("tool") in {
                        "CRIAR", "EDITAR", "PATCH", "DEL", "EXEC"
                    }
                ):
                    self._atualizar_arvore_host(self._raiz)
                if (
                    resultado.get("ok")
                    and resultado.get("tool") in {"CRIAR", "EDITAR", "PATCH"}
                ):
                    self._reparo_terminal_pendente = False
            resumo = ", ".join(
                f"{resultado.get('tool', 'FERRAMENTA')}:"
                f"{'ok' if resultado.get('ok') else 'falha'}"
                for resultado in resultados
            )
            log.info(
                "ias_handlers.py",
                "_on_ferramentas_finalizadas",
                f"{len(resultados)} resultado(s) recebido(s): {resumo or 'nenhum'}",
            )
            getattr(
                self, "_ferramentas_atividade_contextos", {}
            ).clear()
            self._chat.finalizar_atividades()
            self._ferramentas_pendentes = 0
            self._chat.set_status_agente("Processando resultado da ferramenta...")
            self._finalizar_barreira_ferramentas()
        except Exception as exc:
            log.erro("ias_handlers.py", "_on_ferramentas_finalizadas", str(exc))
            getattr(
                self, "_ferramentas_atividade_contextos", {}
            ).clear()
            self._chat.finalizar_atividades()
            self._chat.append_mensagem(
                "sistema", f"Falha ao concluir ferramentas: {exc}"
            )
            self._ferramentas_pendentes = 0
            self._finalizar_barreira_ferramentas()

    @Slot(str)
    def _on_ferramenta_erro(self, mensagem: str) -> None:
        try:
            self._chat.append_mensagem(
                "sistema", f"Falha na execução da IA: {mensagem}"
            )
        except Exception as exc:
            log.erro("ias_handlers.py", "_on_ferramenta_erro", str(exc))

    # ── Edição cirúrgica no editor aberto (HEn-PATCH) ───────────────────────

    def _patch_em_disco(
        self, arquivo_alvo: str, antes: str, depois: str
    ) -> "pathlib.Path | None":
        """BUG-PATCH-01: aplica HEN-PATCH diretamente em disco quando o arquivo-alvo
        não está aberto no editor. Busca o arquivo a partir de self._raiz.
        Retorna o caminho completo se aplicou com sucesso, ou None se falhou."""
        if not self._raiz:
            return None
        from ..ferramentas import ias_ferramentas as _ft
        # Tenta resolução direta e depois busca recursiva
        _candidatos = [
            pathlib.Path(arquivo_alvo),
            pathlib.Path(pathlib.Path(arquivo_alvo).name),
        ]
        # Busca recursiva pelo nome do arquivo na raiz do projeto
        _nome = pathlib.Path(arquivo_alvo).name
        for _c in self._raiz.rglob(_nome):
            try:
                _rel = _c.resolve().relative_to(self._raiz.resolve())
            except ValueError:
                continue
            if _rel not in _candidatos:
                _candidatos.append(_rel)
        for _caminho_rel in _candidatos:
            try:
                _caminho = _ft._resolver_seguro(self._raiz, str(_caminho_rel))
            except (ValueError, PermissionError):
                continue
            if not _caminho.is_file():
                continue
            try:
                conteudo = _caminho.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue
            if antes not in conteudo:
                continue
            _res = _ft.editar_arquivo(self._raiz, str(_caminho.relative_to(self._raiz.resolve())),
                                       antes, depois)
            if not _res.get("ok"):
                log.erro("ias_handlers.py", "_patch_em_disco",
                         f"Falha ao escrever {_caminho}: {_res.get('error')}")
                return None
            log.ok("ias_handlers.py", "_patch_em_disco",
                   f"HEN-PATCH aplicado em disco: {_caminho}")
            return _caminho
        return None

    # ⚠️  função grande (93 linhas)
    def _aplicar_edicao_cirurgica(self, resposta: str) -> bool:
        """Detecta blocos HEN-PATCH na resposta e aplica no editor aberto.

        Cada edição vai para o stack de undo do editor (Ctrl+Z funciona).
        Retorna True se ao menos uma edição foi aplicada.
        """
        matches = _RE_CIRURGICO.findall(resposta)
        if not matches:
            return False

        host = getattr(self, "_host", None)
        aplicados = 0
        for arquivo_alvo, antes_raw, depois_raw in matches:
            arquivo_alvo = arquivo_alvo.strip()
            antes  = antes_raw.strip()
            depois = depois_raw.strip()

            pill = self._chat.iniciar_ferramenta("PATCH", arquivo_alvo)

            file_path = getattr(self, "_arquivo_ativo", None) or ""
            nome_aberto = pathlib.Path(file_path).name if file_path else ""
            resultado_editor = None
            alvo_aberto = bool(
                file_path
                and nome_aberto.casefold()
                == pathlib.Path(arquivo_alvo).name.casefold()
            )
            if alvo_aberto and host is not None:
                resultado_editor = host.apply_editor_patch(
                    file_path, antes, depois
                )
                if resultado_editor is None:
                    aplicados += 1
                    pill.concluir(
                        True, f"'{arquivo_alvo}' atualizado no editor; Ctrl+Z desfaz."
                    )
                    self._registrar_resultado_ferramenta({
                        "ok": True,
                        "tool": "PATCH",
                        "path": arquivo_alvo,
                        "summary": "Arquivo atualizado via HEN-PATCH",
                    })
                    continue

            # Se o arquivo não está aberto, ou o editor não está ativo no
            # perfil, aplica pelo resolver seguro da própria IA.
            caminho_disco = self._patch_em_disco(arquivo_alvo, antes, depois)
            if caminho_disco:
                if host is not None:
                    resultado_abertura = host.open_file(str(caminho_disco))
                    if isinstance(resultado_abertura, CapabilityUnavailable):
                        self._chat.append_mensagem(
                            "sistema", resultado_abertura.message
                        )
                aplicados += 1
                pill.concluir(
                    True, f"'{arquivo_alvo}' atualizado em disco."
                )
                self._registrar_resultado_ferramenta({
                    "ok": True,
                    "tool": "PATCH",
                    "path": arquivo_alvo,
                    "summary": "Arquivo atualizado via HEN-PATCH",
                })
            else:
                detalhe = (
                    resultado_editor.message
                    if isinstance(resultado_editor, CapabilityUnavailable)
                    else "arquivo ou trecho original não encontrado"
                )
                pill.concluir(
                    False,
                    f"'{arquivo_alvo}' não foi alterado: {detalhe}. "
                    f"Editor ativo: '{nome_aberto or '(nenhum)'}'.",
                )

        return aplicados > 0

    # ── HEN-RUN via RunOutputWidget ─────────────────────────────────────────
    # Executa o comando no terminal de saída (aba "IA › Run") em vez de poluir
    # o chat com cada linha. O chat recebe apenas ▶ início e ✅/❌ fim.

    def _processar_hen_run(self, resposta: str) -> None:
        """Solicita execução ao host, com confirmação e terminal opcional."""
        matches = _RE_HEN_RUN.findall(resposta)
        if not matches:
            return

        for cmd_raw in matches:
            cmd = cmd_raw.strip().rstrip("]`").strip()
            if not cmd:
                continue
            comandos = getattr(self, "_hen_run_comandos_turno", set())
            chave_cmd = cmd.casefold()
            if chave_cmd in comandos:
                self._chat.append_mensagem(
                    "sistema",
                    f"Execução repetida bloqueada neste turno: <code>{cmd}</code>",
                )
                continue
            comandos.add(chave_cmd)

            pill = self._chat.iniciar_ferramenta("RUN", cmd)
            task = diagnostico_workers.nova_task(
                "RUN",
                turn_id=getattr(self, "_diag_turn_id", None),
                pipeline_stage="RUN",
                project_root=getattr(self, "_raiz", None),
            )
            diagnostico_workers.start_requested(
                task, "RUN", getattr(self, "_diag_turn_id", None),
                source="hen_run", command_chars=len(cmd),
            )

            if not self._ferramenta_async_iniciada():
                return

            def _ao_terminar(code, saida, _cmd=cmd, _pill=pill, _task=task,
                             _turn=getattr(self, "_diag_turn_id", None)):
                diagnostico_workers.event(
                    "RESULT_EMITTED" if code == 0 else "ERROR",
                    task=_task,
                    component="RUN",
                    turn_id=_turn,
                    pipeline_stage="RUN",
                    return_code=code,
                    command_chars=len(_cmd),
                    output_chars=len(saida),
                )
                diagnostico_workers.event(
                    "RUN_EXIT",
                    task=_task,
                    component="RUN",
                    turn_id=_turn,
                    pipeline_stage="RUN",
                    return_code=code,
                )
                _pill.concluir(code == 0, f"código {code}", str(saida or ""))
                if getattr(self, "_run_cancelado", False):
                    self._resultado_ferramenta_async(
                        f"[RESULTADO HEN-RUN: {_cmd}]\n"
                        f"Código de saída: {code}\n(cancelado pelo usuário)"
                    )
                    return
                self._resultado_ferramenta_async(
                    f"[RESULTADO HEN-RUN: {_cmd}]\n"
                    f"Código de saída: {code}\n{saida}"
                )

            host = getattr(self, "_host", None)
            resultado = (
                host.run_project_command(
                    cmd,
                    shell="shell",
                    label="IA › Run",
                    on_finished=_ao_terminar,
                )
                if host is not None
                else CapabilityUnavailable(
                    "run_project_command", "O host do núcleo não foi conectado."
                )
            )
            if isinstance(resultado, CapabilityUnavailable):
                pill.concluir(False, resultado.message)
                self._chat.append_mensagem("sistema", resultado.message)
                self._resultado_ferramenta_async(
                    f"[RESULTADO HEN-RUN: {cmd}]\n{resultado.message}"
                )

    # ── Execução PowerShell por contrato do núcleo ────────────────────────────

    def _processar_hen_pwsh(self, resposta: str) -> None:
        """Solicita PowerShell ao host, com confirmação por comando."""
        matches = _RE_HEN_PWSH.findall(resposta)
        if not matches:
            return

        for cmd_raw in matches:
            cmd = cmd_raw.strip()
            if not cmd:
                continue

            pill = self._chat.iniciar_ferramenta("PWSH", cmd)
            task = diagnostico_workers.nova_task(
                "PWSH",
                turn_id=getattr(self, "_diag_turn_id", None),
                pipeline_stage="PWSH",
                project_root=getattr(self, "_raiz", None),
            )
            diagnostico_workers.start_requested(
                task, "PWSH", getattr(self, "_diag_turn_id", None),
                source="hen_pwsh", command_chars=len(cmd),
            )

            if not self._ferramenta_async_iniciada():
                return

            def _ao_terminar_pwsh(code, saida, _cmd=cmd, _pill=pill,
                                  _task=task,
                                  _turn=getattr(self, "_diag_turn_id", None)):
                diagnostico_workers.event(
                    "RESULT_EMITTED" if code == 0 else "ERROR",
                    task=_task,
                    component="PWSH",
                    turn_id=_turn,
                    pipeline_stage="PWSH",
                    return_code=code,
                    command_chars=len(_cmd),
                    output_chars=len(saida),
                )
                diagnostico_workers.event(
                    "RUN_EXIT",
                    task=_task,
                    component="PWSH",
                    turn_id=_turn,
                    pipeline_stage="PWSH",
                    return_code=code,
                )
                _pill.concluir(code == 0, f"código {code}", str(saida or ""))
                if getattr(self, "_run_cancelado", False):
                    self._resultado_ferramenta_async(
                        f"[RESULTADO HEN-PWSH: {_cmd}]\n"
                        f"Código de saída: {code}\n(cancelado pelo usuário)"
                    )
                    return
                self._resultado_ferramenta_async(
                    f"[RESULTADO HEN-PWSH: {_cmd}]\n"
                    f"Código de saída: {code}\n{saida}"
                )

            host = getattr(self, "_host", None)
            resultado = (
                host.run_project_command(
                    cmd,
                    shell="powershell",
                    label="IA › PowerShell",
                    on_finished=_ao_terminar_pwsh,
                )
                if host is not None
                else CapabilityUnavailable(
                    "run_project_command", "O host do núcleo não foi conectado."
                )
            )
            if isinstance(resultado, CapabilityUnavailable):
                pill.concluir(False, resultado.message)
                self._chat.append_mensagem("sistema", resultado.message)
                self._resultado_ferramenta_async(
                    f"[RESULTADO HEN-PWSH: {cmd}]\n{resultado.message}"
                )

    # ── HEn-EXEC — edição em lote com sandbox Python ─────────────────────────

    def _processar_hen_exec(self, resposta: str) -> None:
        """
        Detecta blocos HEn-EXEC na resposta e executa cada script com sandbox.

        Fluxo por bloco
        ───────────────
        1. Validação estática via AST (Camada 1) — rejeita antes de rodar.
        2. Execução com open() / Path.write_* interceptados (Camada 2).
        3. Backup automático de cada arquivo tocado antes de escrever.
        4. Log em .hen/ia/exec_log.jsonl.
        5. Pill colapsável no chat com resultado — script nunca aparece na tela.
        """
        if not getattr(self, "_raiz", None):
            return

        matches = _RE_HEN_EXEC.findall(resposta)
        if not matches:
            return

        from ..ferramentas import ias_ferramentas as _ft

        raiz = self._raiz
        self._set_status("mdi.head-cog", "Executando...", "E")

        for script_raw in matches:
            script = script_raw.strip()
            if not script:
                continue

            pill = self._chat.iniciar_ferramenta("EXEC", script[:44])
            task = diagnostico_workers.nova_task(
                "EXEC",
                turn_id=getattr(self, "_diag_turn_id", None),
                pipeline_stage="EXEC",
                project_root=raiz,
            )
            diagnostico_workers.start_requested(
                task, "EXEC", getattr(self, "_diag_turn_id", None),
                source="hen_exec",
            )
            res = _ft.executar_exec(raiz, script)

            if res["ok"]:
                n        = len(res["arquivos"])
                arquivos = res["arquivos"]
                if n == 0:
                    detalhe = "nenhum arquivo alterado"
                elif n == 1:
                    detalhe = f"1 arquivo: {arquivos[0]}"
                else:
                    detalhe = f"{n} arquivos: " + ", ".join(arquivos[:5])
                    if n > 5:
                        detalhe += f" (+{n - 5})"

                stdout = res.get("stdout", "").strip()
                pill.concluir(True, detalhe, stdout[:500] if stdout else "")
                self._registrar_resultado_ferramenta({
                    "ok": True,
                    "tool": "EXEC",
                    "path": "",
                    "summary": detalhe,
                })
                diagnostico_workers.event(
                    "RESULT_EMITTED",
                    task=task,
                    component="EXEC",
                    turn_id=getattr(self, "_diag_turn_id", None),
                    pipeline_stage="EXEC",
                    files_count=n,
                    stdout_chars=len(stdout),
                )

                # Atualiza painel de arquivos se houve escrita
                if n > 0:
                    self._atualizar_arvore_host(raiz)

            else:
                erro = res.get("erro", "erro desconhecido")
                pill.concluir(False, erro)
                self._registrar_resultado_ferramenta({
                    "ok": False,
                    "tool": "EXEC",
                    "path": "",
                    "summary": "Falha no HEN-EXEC",
                    "error": erro,
                })
                diagnostico_workers.event(
                    "ERROR",
                    task=task,
                    component="EXEC",
                    turn_id=getattr(self, "_diag_turn_id", None),
                    pipeline_stage="EXEC",
                    error=erro,
                )
                self.historico_chat.append({
                    "role": "assistant",
                    "content": (
                        f"[ERRO HEN-EXEC] {erro}\n"
                        "Revise o script: verifique caminhos (devem ser relativos à raiz), "
                        "imports permitidos e sintaxe Python. Tente novamente."
                    ),
                })
                self._salvar_historico_disco()
                self._iniciar_ia()
            diagnostico_workers.event(
                "RUN_EXIT",
                task=task,
                component="EXEC",
                turn_id=getattr(self, "_diag_turn_id", None),
                pipeline_stage="EXEC",
                files_count=len(res.get("arquivos", [])),
            )

    # ── Deleção de arquivo via HEn-DEL ──────────────────────────────────────

    def _processar_hen_del(self, resposta: str) -> None:
        """Detecta HEn-DEL: caminho na resposta, pede confirmação e deleta o arquivo."""
        if not self._raiz:
            return
        matches = _RE_HEN_DEL.findall(resposta)
        if not matches:
            return
        from COMPARTILHADO_.UTILITARIOS.hen_pou_pap import HenPopup
        from ..ferramentas import ias_ferramentas as _ft
        for rel in matches:
            rel = rel.strip()
            try:
                alvo = _ft._resolver_seguro(self._raiz, rel)
            except (ValueError, PermissionError):
                self._chat.append_mensagem("sistema", f"❌ HEN-DEL: caminho fora da raiz: '{rel}'.")
                continue
            if not alvo.exists():
                # Tenta pelo nome do arquivo
                for ap in list(self._arquivos_projeto.keys()):
                    if pathlib.Path(ap).name.lower() == pathlib.Path(rel).name.lower():
                        try:
                            alvo = _ft._resolver_seguro(
                                self._raiz,
                                str(pathlib.Path(ap).resolve().relative_to(self._raiz.resolve())),
                            )
                            break
                        except (ValueError, PermissionError):
                            continue
            if not alvo.exists():
                self._chat.append_mensagem("sistema", f"❌ HEn-DEL: '{rel}' não encontrado.")
                continue
            if not HenPopup.confirmar(
                "Deletar arquivo?",
                f"A IA quer deletar o arquivo:<br><br><code>{alvo}</code>",
                informativo="Um backup será criado em .hen/backups/ antes de deletar.",
                parent=self,
            ):
                self._chat.append_mensagem("sistema", f"⚠ Deleção de '{rel}' cancelada.")
                continue
            # Pill criada APÓS confirmação do usuário
            pill = self._chat.iniciar_ferramenta("DEL", rel)
            rel_alvo = str(alvo.relative_to(self._raiz.resolve()))
            res = _ft.deletar_arquivo(self._raiz, rel_alvo)
            pill.concluir(
                bool(res.get("ok")),
                res.get("summary") if res.get("ok") else res.get("error", ""),
            )
            if res.get("ok"):
                self._atualizar_arvore_host(self._raiz)
                self._registrar_resultado_ferramenta({
                    "ok": True,
                    "tool": "DEL",
                    "path": rel,
                    "summary": "Arquivo deletado com sucesso",
                })
            else:
                self._resultado_ferramenta_async(
                    f"[RESULTADO HEN-DEL: {rel}]\nFalha: {res.get('error', '')}"
                )

    # ── Operações git via HEn-GIT ────────────────────────────────────────────

    def _processar_hen_git(self, resposta: str) -> None:
        """Solicita operações Git ao host, que exige confirmação explícita."""
        if not self._raiz:
            return
        matches = _RE_HEN_GIT.findall(resposta)
        if not matches:
            return
        for cmd_raw in matches:
            comando = cmd_raw.strip()
            if not comando:
                continue
            if not comando.lower().startswith("git"):
                comando = "git " + comando
            comando = re.sub(
                r"\b(restore|checkout|add|clean)\.([ \t&|;]|$)",
                r"\1 .\2",
                comando,
            )
            pill = self._chat.iniciar_ferramenta("GIT", comando)
            if not self._ferramenta_async_iniciada():
                return

            def _ao_terminar(code, saida, _cmd=comando, _pill=pill):
                _pill.concluir(code == 0, f"código {code}", str(saida or ""))
                if code == 0 and self._raiz:
                    partes = _cmd.split()
                    try:
                        from COMPARTILHADO_.versionamento import (
                            registrar_commit,
                            registrar_push,
                        )
                        if "commit" in partes:
                            mensagem = re.search(
                                r'-m\s+"([^"]+)"|-m\s+\'([^\']+)\'', _cmd
                            )
                            texto = (
                                next(g for g in mensagem.groups() if g is not None)
                                if mensagem else "Commit via IA"
                            )
                            registrar_commit(str(self._raiz), texto)
                        elif "push" in partes and "tag" not in partes:
                            registrar_push(str(self._raiz))
                    except Exception as exc:
                        log.aviso(
                            "ias_handlers.py",
                            "_processar_hen_git",
                            f"não foi possível registrar a operação Git: {exc}",
                        )
                self._resultado_ferramenta_async(
                    f"[RESULTADO HEN-GIT: {_cmd}]\n"
                    f"Código de saída: {code}\n{saida}"
                )

            host = getattr(self, "_host", None)
            resultado = (
                host.run_git_command(command=comando, on_finished=_ao_terminar)
                if host is not None
                else CapabilityUnavailable(
                    "run_git_command", "O host do núcleo não foi conectado."
                )
            )
            if isinstance(resultado, CapabilityUnavailable):
                pill.concluir(False, resultado.message)
                self._chat.append_mensagem("sistema", resultado.message)
                self._resultado_ferramenta_async(
                    f"[RESULTADO HEN-GIT: {comando}]\n{resultado.message}"
                )

    # ── Instalação de pacote via HEN-PIP ─────────────────────────────────────

    def _instalar_pacote_pip(self, pacote: str) -> None:
        """Chamado pelo botão pip rápido no chat — instala um pacote diretamente."""
        resposta_fake = f"HEn-PIP: {pacote}"
        self._processar_hen_pip(resposta_fake)

    def _processar_hen_pip(self, resposta: str) -> None:
        """Delegação compatível: HEN-PIP usa o worker dedicado."""
        self._executar_ferramentas(resposta)

    # ── Resolução de [VER: arquivo] ───────────────────────────────────────────

    def _resolver_ver(self, texto: str) -> str:
        matches = _RE_VER.findall(texto)
        if not matches or not self._raiz:
            return texto

        extras = []
        for rel in matches:
            rel = rel.strip()
            abs_path = str(self._raiz / rel)
            conteudo = self._arquivos_projeto.get(abs_path)
            if not conteudo:
                for ap, ct in self._arquivos_projeto.items():
                    if pathlib.Path(ap).name == pathlib.Path(rel).name:
                        conteudo = ct
                        break
            if not conteudo:
                conteudo = conteudo_arquivo(abs_path)
            extras.append(f"\n[Conteúdo de {rel}]\n```\n{conteudo}\n```")

        return texto + "\n" + "\n".join(extras)

    def _resolver_ver_resposta(self, resposta: str) -> bool:
        matches = _RE_VER.findall(resposta)
        if not matches or not self._raiz:
            return False

        partes, nomes = [], []
        for rel in matches:
            rel = rel.strip()
            abs_path = str(self._raiz / rel)
            conteudo = self._arquivos_projeto.get(abs_path)
            if not conteudo:
                for ap, ct in self._arquivos_projeto.items():
                    if pathlib.Path(ap).name == pathlib.Path(rel).name:
                        conteudo = ct
                        break
            if not conteudo:
                conteudo = conteudo_arquivo(abs_path)
            partes.append(f"[Conteúdo de {rel}]\n```\n{conteudo}\n```")
            nomes.append(rel)
            self._chat.adicionar_contexto_externo(rel)
        if partes:
            self.historico_chat.append({
                "role": "user",
                "content": "Arquivos pedidos:\n\n" + "\n\n".join(partes)
                           + "\n\nAgora responda à pergunta original."
            })
            self._salvar_historico_disco()
            self._chat.append_mensagem("sistema", f"📂 {', '.join(nomes)}")
            return True

        return False
