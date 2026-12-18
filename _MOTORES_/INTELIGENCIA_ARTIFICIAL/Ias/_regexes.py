# 📁 _PAINEL_DIREITO_/Ias/_regexes.py
"""
Expressões regulares, constantes e helpers puros compartilhados entre
painel_ia.py, _HandlersMixin (ias_handlers.py) e _OrquestradorMixin
(ias_orquestrador.py).

Centralizar aqui elimina duplicação e evita o import circular que surgiria
se os mixins importassem diretamente de painel_ia.py.
"""
import os
import re


_RE_REFERENCIA_PAGINA_WEB = re.compile(
    r"\b(?:p[aá]gina|site|aba|navegador|browser|url|p[aá]gina web)\b",
    re.IGNORECASE,
)
_RE_PEDIDO_LEITURA_WEB = re.compile(
    r"\b(?:ler|leia|leitura|ver|veja|olha|olhe|analisa|analise|"
    r"resuma|resume|resumir|explique|descreva|detalha|identifica|"
    r"consegue|d[aá] conta|o que|que tipo|qual)\b",
    re.IGNORECASE,
)
_RE_ERRO_TERMINAL = re.compile(
    r"\bTraceback \(most recent call last\)|"
    r"\b(?:SyntaxError|IndentationError|ModuleNotFoundError|ImportError|"
    r"NameError|TypeError|ValueError|AttributeError|RuntimeError|"
    r"AssertionError|Exception)\b|"
    r"^\s*\[(?:ERRO|ERROR)\]|"
    r"^\s*(?:ERRO|ERROR|FATAL):",
    re.IGNORECASE | re.MULTILINE,
)


def contexto_terminal_tem_erro(contextos: list[dict] | None) -> bool:
    """Identifica erros explícitos nos anexos originados do terminal."""
    for contexto in contextos or []:
        if str(contexto.get("tipo") or "").strip().casefold() != "terminal":
            continue
        conteudo = str(contexto.get("conteudo") or "")
        if _RE_ERRO_TERMINAL.search(conteudo):
            return True
    return False


def mensagem_pede_contexto_web(texto: str) -> bool:
    """Detecta quando a mensagem pede explicitamente leitura da página aberta."""
    texto = str(texto or "")
    return bool(
        _RE_REFERENCIA_PAGINA_WEB.search(texto)
        and _RE_PEDIDO_LEITURA_WEB.search(texto)
    )


# ── Linguagens de shell — nunca salvar como arquivo (WinError 123) ───────────
_SHELLS_IA = frozenset({
    "sh", "bash", "shell", "zsh", "fish", "cmd",
    "batch", "bat", "console", "terminal",
    "ps1", "powershell", "dos",
})

# ── VER: token de leitura inline ─────────────────────────────────────────────
_RE_VER = re.compile(r"\[VER:\s*(.+?)\]", re.IGNORECASE)

# ── Arquivo gerado com # 📁 ───────────────────────────────────────────────────
_RE_ARQUIVO_GERADO = re.compile(
    r"```(\w*)\n"
    r"(?:#[^\S\n]*(?:📁[^\S\n]*))?"
    r"([^\n]+\.\w+)\n"
    r"([\s\S]*?)"
    r"```",
    re.MULTILINE,
)

# ── Placeholder / código omitido ──────────────────────────────────────────────
_RE_PLACEHOLDER = re.compile(
    r"#\s*\[.*?(método|metodo|restante|continuação|continuacao|implementa"
    r"|código|codigo|igual|resto|todo|aqui|omitido|anterior|same).*?\]"
    r"|#\s*\.{2,}"
    r"|#\s*(resto|restante|continuação|continuacao).*?(igual|omitido)"
    r"|#\s*\.\.\.\s*$"
    r"|\.\.\.\s*#\s*(resto|igual|código|codigo|omitido)"
    r"|#\s*\[resto\s+do\s+c[oó]digo\]"
    r"|#\s*mantém?\s+o\s+resto"
    r"|#\s*idem\s+anterior",
    re.IGNORECASE | re.MULTILINE,
)


def _tarefa_tem_placeholder(tarefa: dict) -> bool:
    """Verifica código incompleto somente em tarefas que executam código."""
    campo_codigo = {
        "CRIAR": "conteudo",
        "EDITAR": "para",
        "PATCH": "para",
        "EXEC": "script",
    }.get(tarefa.get("tipo"))
    if not campo_codigo:
        return False
    return bool(_RE_PLACEHOLDER.search(str(tarefa.get(campo_codigo) or "")))


def identidade_tarefa_ferramenta(tarefa: dict) -> tuple[str, ...]:
    """Identifica uma operação exata sem guardar o conteúdo em texto de log."""
    campos = (
        "tipo",
        "caminho",
        "conteudo",
        "de",
        "para",
        "consulta",
        "comando",
        "pacote",
        "script",
    )
    valores = []
    for campo in campos:
        valor = str(tarefa.get(campo, "") or "")
        if campo == "caminho":
            valor = (
                valor.strip()
                .replace("\\", "/")
                .replace("//", "/")
                .casefold()
            )
            while valor.startswith("./"):
                valor = valor[2:]
        elif campo in {"comando", "script", "consulta", "pacote"}:
            valor = " ".join(valor.strip().split()).casefold()
        valores.append(valor)
    return tuple(valores)


def filtrar_tarefas_repetidas(
    tarefas: list[dict],
    acoes_concluidas: list[dict],
) -> tuple[list[dict], list[dict]]:
    """Remove operações já concluídas ou duplicadas na mesma resposta."""
    tipos_com_efeito_persistente = {
        "CRIAR",
        "EDITAR",
        "PATCH",
        "DEL",
        "DELETAR",
        "LEGACY_CRIAR",
        "LEGACY_EDITAR",
    }
    vistas = {
        tuple(acao["identidade"])
        for acao in acoes_concluidas
        if (
            acao.get("ok")
            and acao.get("identidade")
            and acao.get("tool") in tipos_com_efeito_persistente
        )
    }
    novas = []
    repetidas = []
    for tarefa in tarefas:
        identidade = identidade_tarefa_ferramenta(tarefa)
        if identidade in vistas:
            repetidas.append(tarefa)
            continue
        vistas.add(identidade)
        novas.append(tarefa)
    return novas, repetidas


# ── Nomes de arquivo mencionados no chat ─────────────────────────────────────
_RE_ARQUIVO_MENCIONADO = re.compile(
    r"\b([\w][\w._/\\-]*\.(?:py|txt|json|md|yaml|yml|toml|ini|cfg))\b",
    re.IGNORECASE,
)

# ── HEN-PATCH (edição cirúrgica no editor aberto) ───────────────────────────
_RE_CIRURGICO = re.compile(
    r"HEN-PATCH:[ \t]*([^\r\n]+?\.py)[ \t]*\r?\n"
    r"[ \t]*ANTES:[ \t]*\r?\n"
    r"(?:[ \t]*```[^\r\n]*\r?\n)?"
    r"(.*?)(?=\r?\n[ \t]*DEPOIS:|\r?\n[ \t]*```|\Z)"
    r"(?:\r?\n[ \t]*```[ \t]*)?\r?\n[ \t]*DEPOIS:[ \t]*\r?\n"
    r"(?:[ \t]*```[^\r\n]*\r?\n)?"
    r"(.*?)(?=\r?\n[ \t]*```|\Z)",
    re.DOTALL | re.IGNORECASE,
)

# ── HEN-PIP ─────────────────────────────────────────────────────────────────
_RE_HEN_PIP = re.compile(r"HEN-PIP:\s*([^\r\n]+)", re.IGNORECASE)
_RE_HEN_PACOTES = re.compile(
    r"\bHEN-PACOTES\b[ \t]*:?[ \t]*([^\r\n]*)",
    re.IGNORECASE,
)

# ── HEN-RUN (execução autônoma — shell genérico) ────────────────────────────
# O protocolo pode aparecer dentro de uma lista/markdown. A remoção de
# delimitadores finais é feita pelo handler, pois `]` também pode ser um
# caractere legítimo dentro de aspas no comando.
_RE_HEN_RUN  = re.compile(r"HEN-RUN:\s*([^\r\n]+)", re.IGNORECASE)

# ── HEN-PWSH (PowerShell — scripts de servidor/automação) ───────────────────
_RE_HEN_PWSH = re.compile(r"HEN-PWSH:\s*([^\r\n]+)", re.IGNORECASE)

# ── HEN-DEL (deleção com confirmação) ───────────────────────────────────────
_RE_HEN_DEL = re.compile(r"HEN-DEL:\s*([^\r\n]+)", re.IGNORECASE)

# ── HEN-GIT ─────────────────────────────────────────────────────────────────
_RE_HEN_GIT = re.compile(r"HEN-GIT:\s*([^\r\n]+)", re.IGNORECASE)

# Detecta um protocolo HEN mesmo quando o bloco está incompleto ou malformado,
# para que a resposta não seja tratada como uma conclusão normal.
_RE_HEN_MARCADOR = re.compile(
    r"^[ \t]*(?:(?:[-*+]|\d+[.)])\s*|>\s*)*"
    r"HEN-(?:CRIAR|EDITAR|PATCH|DELETAR|DEL|LER|LISTAR|BUSCAR|"
    r"EXEC|RUN|PWSH|GIT|PACOTES|PIP)\b",
    re.IGNORECASE | re.MULTILINE,
)

# ── Ferramentas autônomas ─────────────────────────────────────────────────────
_RE_FERR_CRIAR = re.compile(
    r"HEN-CRIAR:[ \t]*(.+?)[ \t]*\r?\n"
    r"[ \t]*<<<CONTEUDO>>>[ \t]*\r?\n"
    r"(.*?)^[ \t]*<<<FIM>>>",
    re.DOTALL | re.IGNORECASE | re.MULTILINE,
)
_RE_FERR_DELETAR = re.compile(r"HEN-DELETAR:\s*([^\r\n]+)", re.IGNORECASE)
_RE_FERR_LER     = re.compile(r"HEN-LER:\s*([^\r\n]+)",     re.IGNORECASE)
_RE_FERR_LISTAR  = re.compile(r"HEN-LISTAR:\s*([^\r\n]+)",  re.IGNORECASE)
_RE_FERR_BUSCAR  = re.compile(r"HEN-BUSCAR:\s*([^\r\n]+)",  re.IGNORECASE)
_RE_FERR_EDITAR  = re.compile(
    r"HEN-EDITAR:[ \t]*(.+?)[ \t]*\r?\n"
    r"[ \t]*<<<DE>>>[ \t]*\r?\n"
    r"(.*?)^[ \t]*<<<PARA>>>[ \t]*\r?\n"
    r"(.*?)^[ \t]*<<<FIM>>>",
    re.DOTALL | re.IGNORECASE | re.MULTILINE,
)

# ── HEN-EXEC (execução em lote com sandbox Python) ──────────────────────────
_RE_HEN_EXEC = re.compile(
    r"HEN-EXEC[ \t]*\r?\n[ \t]*<<<SCRIPT>>>[ \t]*\r?\n"
    r"(.*?)^[ \t]*<<<FIM>>>",
    re.DOTALL | re.IGNORECASE | re.MULTILINE,
)


_ACOES_FERRAMENTA = {
    "CRIAR": (
        r"criar|gerar|implementar|construir|desenvolver|adicionar|incluir|"
        r"montar",
        r"cria|crie|criar|gera|gere|implementa|implemente|"
        r"construa|desenvolva|adicionar|adicione|adiciona|incluir|inclua|"
        r"inclui|montar|monte|monta",
    ),
    "EDITAR": (
        r"editar|alterar|modificar|ajustar|corrigir|consertar|arrumar|"
        r"refatorar|atualizar|remover|tirar|implementar|adicionar|incluir|"
        r"aplicar|fazer",
        r"edita|edite|altera|altere|modifica|modifique|ajusta|ajuste|"
        r"corrige|corrija|conserta|conserte|arruma|arrume|refatora|"
        r"refatore|atualiza|atualize|remove|remova|tira|tire|implementa|"
        r"implemente|adiciona|adicione|adicionar|incluir|inclui|inclua|"
        r"aplica|aplique|aplicar|faz|faça|fazer|muda|mude|alteração",
    ),
    "DELETAR": (
        r"deletar|excluir|apagar|remover|tirar",
        r"delete|deleta|apague|apaga|apagar|exclua|exclui|remova|remove|"
        r"remover|tira|tire|deletar|excluir",
    ),
    "EXECUTAR": (
        r"executar|rodar|testar",
        r"execute|executa|executar|rode|roda|rodar|teste|testa|testar",
    ),
    "INSTALAR": (
        r"instalar",
        r"instala|instale|instalar",
    ),
    "GIT": (
        r"verificar git (?:status|diff|log)|consultar git (?:status|diff|log)|"
        r"mostrar git (?:status|diff|log)|fazer commit|commitar|comitar|"
        r"commit(?:ar)?|fazer push|dar push|fazer pull|dar pull|"
        r"enviar push|enviar pull|publicar|(?:criar|crie|cria) (?:o )?reposit[oó]rio|"
        r"subir (?:para|pro) (?:o )?github|git (?:add|commit|push|pull|"
        r"restore|reset|clean|clone|init)",
        r"faz(?:er)? (?:o )?commit|faça (?:o )?commit|faz(?:er)? (?:o )?push|"
        r"faça (?:o )?push|faz(?:er)? (?:o )?pull|faça (?:o )?pull|"
        r"commita|commite|comita|comite|commitar|comitar|"
        r"(?:cria|crie) (?:o )?reposit[oó]rio|publica|publique|"
        r"consulte git (?:status|diff|log)|"
        r"verifique git (?:status|diff|log)|mostre git (?:status|diff|log)",
    ),
}


# Verbos que introduzem um pedido no português falado do dia a dia.
# "consegue" e "dá pra" faltavam: a frase "mano, consegue criar..." era
# lida como se o usuário não tivesse pedido nada.
_VERBOS_PEDIDO = (
    r"quero|preciso|pode|poderia|posso|consegue|consegues|"
    r"conseguiria|gostaria|necessito|solicito|vamos|tenta|tente|manda|mande|"
    r"faz|faça|d[áa] pra|d[áa] para|é possível|e possivel|pode ser"
)


def _trechos_da_mensagem(texto: str) -> list[str]:
    """Divide a mensagem em trechos, para cada verbo ser avaliado sozinho.

    Sem isso, "pode criar o repositório e comitar" perdia o verbo Git, porque
    o padrão exigia o verbo de pedido colado na ação.
    """
    trechos = [texto]
    for parte in re.split(r"\s+e\s+|[,;.!?\n]+", texto):
        parte = parte.strip()
        if parte:
            trechos.append(parte)
    return trechos


def mensagem_autoriza_ferramenta(mensagem: str, tipo: str) -> bool:
    """Confirma que a mensagem atual pede a categoria da operação."""
    tipo = str(tipo or "").upper()
    acoes = _ACOES_FERRAMENTA.get(tipo)
    if not acoes:
        return False

    texto = str(mensagem or "")
    if tipo == "CRIAR" and re.search(
        r"\bexecut(?:e|a|ar)\s+(?:a\s+)?cria[cç][aã]o\b",
        texto,
        re.IGNORECASE,
    ):
        return True
    infinitivos, imperativos = acoes
    pedido = re.compile(
        rf"\b(?:{_VERBOS_PEDIDO})\s+"
        rf"(?:que\s+)?(?:voc[êe]\s+|vc\s+)?(?:por favor\s+)?(?:{infinitivos})\b"
        rf"|\b(?:quero|preciso|gostaria|necessito)\s+que\s+"
        rf"(?:voc[êe]\s+)?(?:{imperativos})\b"
        rf"|(?:^|[,;.!?\n]\s*|(?:mano|agora|ent[ãa]o)\s+)"
        rf"(?:por favor\s+)?(?:voc[êe]\s+)?"
        rf"(?:{imperativos})\b",
        re.IGNORECASE,
    )
    for trecho in _trechos_da_mensagem(texto):
        for match in pedido.finditer(trecho):
            anterior = trecho[max(0, match.start() - 24):match.start()]
            if re.search(
                r"\b(?:não|nao|nunca|jamais)\s*$",
                anterior,
                re.IGNORECASE,
            ) and re.match(
                rf"(?:{_VERBOS_PEDIDO})\b",
                match.group(),
                re.IGNORECASE,
            ):
                continue
            return True
    return False


def mensagem_pede_operacao(mensagem: str) -> bool:
    """Detecta um pedido operacional explícito que requer ferramenta."""
    return any(
        mensagem_autoriza_ferramenta(mensagem, tipo)
        for tipo in ("CRIAR", "EDITAR", "DELETAR", "EXECUTAR", "INSTALAR", "GIT")
    )


_RE_ACAO_OPERACIONAL = re.compile(
    r"\b(?:criar|cria|crie|gerar|gera|gere|montar|monta|"
    r"colocar|coloca|coloque|adicionar|adiciona|adicione|"
    r"editar|edite|alterar|altere|modificar|modifique|"
    r"corrigir|corrija|reescrever|reescreva|refatorar|refatore|"
    r"arrumar|arrume|arruma|consertar|conserte|conserta|"
    r"reparar|repare|fazer|faça|apagar|apaga|apague|deletar|"
    r"delete|remover|remove|remova|executar|execute|rodar|roda|"
    r"rode|testar|testa|teste|instalar|instala|instale|commit|"
    r"commitar|commita|commite|revisar|revisa|revise|analisar|"
    r"analisa|analise|examinar|examina|verificar|verifica|"
    r"verifique|listar|lista|liste|ler|lê|leia)\b",
    re.IGNORECASE,
)

_RE_INTENCAO_ESCRITA = re.compile(
    r"\b(?:criar|cria|crie|gerar|gera|gere|montar|monta|monte|"
    r"colocar|coloca|coloque|adicionar|adiciona|adicione|"
    r"implementar|implementa|implemente|editar|edita|edite|"
    r"alterar|altera|altere|modificar|modifica|modifique|"
    r"ajustar|ajusta|ajuste|corrigir|corrige|corrija|"
    r"consertar|conserta|conserte|arrumar|arruma|arrume|"
    r"refatorar|refatora|refatore|atualizar|atualiza|atualize|"
    r"reescrever|reescreve|reescreva|mudar|muda|mude|"
    r"trocar|troca|troque|apagar|apaga|apague|deletar|deleta|delete|"
    r"excluir|exclui|exclua|remover|remove|remova)\b",
    re.IGNORECASE,
)
_RE_INTENCAO_EDICAO = re.compile(
    r"\b(?:editar|edita|edite|alterar|altera|altere|"
    r"modificar|modifica|modifique|ajustar|ajusta|ajuste|"
    r"corrigir|corrige|corrija|consertar|conserta|conserte|"
    r"arrumar|arruma|arrume|refatorar|refatora|refatore|"
    r"atualizar|atualiza|atualize|reescrever|reescreve|reescreva|"
    r"mudar|muda|mude|trocar|troca|troque)\b",
    re.IGNORECASE,
)
_RE_INTENCAO_EXECUCAO = re.compile(
    r"\b(?:executar|executa|execute|rodar|roda|rode|testar|testa|teste)\b",
    re.IGNORECASE,
)
_RE_INTENCAO_INSTALACAO = re.compile(
    r"\b(?:instalar|instala|instale)\b",
    re.IGNORECASE,
)
_RE_INTENCAO_GIT = re.compile(
    r"\b(?:git\s+(?:status|diff|log|add|commit|push|pull|restore|reset|"
    r"clean|checkout|switch|merge|rebase|stash|tag|init)|"
    r"(?:commit|commitar|commita|commite|comitar|comita|comite|"
    r"push|pull)|(?:criar|cria|crie)\s+(?:um\s+|o\s+)?"
    r"reposit[oó]rio)\b|"
    r"\b(?:status|diff|log)\s+(?:do\s+)?git\b",
    re.IGNORECASE,
)
_RE_INTENCAO_LEITURA = re.compile(
    r"\b(?:ler|lê|leia|leitura|buscar|busca|busque|procura|"
    r"procure|pesquisar|pesquisa|pesquise|listar|lista|liste)\b",
    re.IGNORECASE,
)


def _intencao_positiva(padrao: re.Pattern, mensagem: str) -> bool:
    """Ignora verbos de ação negados no mesmo trecho da mensagem."""
    trechos = re.split(
        r"\s+(?:e|mas|por[eé]m)\s+|[,;.!?\n]+",
        str(mensagem or ""),
        flags=re.IGNORECASE,
    )
    for trecho in trechos:
        for match in padrao.finditer(trecho):
            if re.search(
                r"\b(?:não|nao|nunca|jamais)\b",
                trecho[:match.start()],
                re.IGNORECASE,
            ):
                continue
            return True
    return False


def operacao_solicitada_concluida(pedido: str, acoes: list[dict]) -> bool:
    """Conta apenas resultados que satisfazem as operações pedidas."""
    realizadas = {
        str(acao.get("tool") or "").upper()
        for acao in (acoes or [])
        if acao.get("ok")
    }
    requisitos = []
    if _intencao_positiva(_RE_INTENCAO_ESCRITA, pedido):
        requisitos.append({
            "CRIAR", "EDITAR", "PATCH", "DELETAR", "DEL",
            "LEGACY_CRIAR", "LEGACY_EDITAR",
        })
    if _intencao_positiva(_RE_INTENCAO_EXECUCAO, pedido):
        requisitos.append({"EXEC", "RUN", "PWSH"})
    if _intencao_positiva(_RE_INTENCAO_INSTALACAO, pedido):
        requisitos.append({"PIP"})
    if _intencao_positiva(_RE_INTENCAO_GIT, pedido):
        requisitos.append({"GIT"})
    if (
        not requisitos
        and _intencao_positiva(_RE_INTENCAO_LEITURA, pedido)
    ):
        requisitos.append({"LER", "LISTAR", "BUSCAR"})
    if requisitos:
        return all(realizadas.intersection(requisito) for requisito in requisitos)
    return bool(realizadas)


def pedido_requer_edicao(pedido: str) -> bool:
    """Identifica pedido afirmativo para modificar código ou arquivos."""
    return _intencao_positiva(_RE_INTENCAO_EDICAO, pedido)


def pedido_acao_sem_ferramenta(
    pedido: str,
    *,
    resposta_tem_ferramenta: bool,
    acao_concluida: bool = False,
    reparo_terminal_pendente: bool = False,
) -> bool:
    """Decide se ainda cabe pedir ao agente uma ferramenta para o pedido."""
    if resposta_tem_ferramenta or acao_concluida:
        return False
    return bool(
        reparo_terminal_pendente
        or mensagem_pede_operacao(pedido)
        or _intencao_positiva(_RE_ACAO_OPERACIONAL, pedido)
    )


def resultado_operacional_claro(
    pedido: str,
    acoes: list[dict],
) -> str:
    """Produz uma conclusão visível e inequívoca para pedidos de edição."""
    escrita = {
        "CRIAR", "EDITAR", "PATCH", "DELETAR", "DEL",
        "LEGACY_CRIAR", "LEGACY_EDITAR",
    }
    escritas_ok = [
        acao for acao in (acoes or [])
        if acao.get("ok") and acao.get("tool") in escrita
    ]
    if escritas_ok:
        quantas = len(escritas_ok)
        return (
            f"Tarefa concluída — {quantas} alteração(ões) aplicada(s) com sucesso."
        )
    if pedido_acao_sem_ferramenta(
        pedido,
        resposta_tem_ferramenta=False,
        acao_concluida=False,
    ):
        return (
            "Tarefa finalizada — nenhuma alteração foi aplicada. "
            "Nenhuma ferramenta de escrita foi concluída com sucesso."
        )
    return "Tarefa concluída."


# ── pip install mencionado em texto livre ─────────────────────────────────────
_RE_PIP_MENTION = re.compile(r"pip\s+install\s+([\w\-\.]+)", re.IGNORECASE)

# ── Caminho raiz da IDE (3 níveis acima deste arquivo) ───────────────────────
_IDE_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
)


# ── N-01: heurística para identificar perguntas simples ──────────────────────
_CODIGO_COMPLEXO = (
    "`", "def ", "class ", "import ", "async ", "await ",
    "função", "funcao", "implementa", "implemente",
    "refatora", "refatorar", "refatore",
    "cria ", "crie ", "criar ",
    "gera ", "gere ", "gerar ",
    "adiciona ", "adicione ", "adicionar ",
)

_ESCOPO_AMPLO = (
    "módulo inteiro", "modulo inteiro",
    "projeto inteiro", "projeto todo",
    "toda a base", "base inteira",
    "todos os arquivos", "todas as pastas",
    "em todo o projeto", "no projeto inteiro",
    "alteração em massa", "alteracoes em massa",
    "alteração global", "alteracao global",
)

_ACOES_DESTRUTIVAS = (
    "deleta", "delete", "deletar",
    "apaga", "apague", "apagar",
    "remove", "remova", "remover",
    "git restore", "git reset", "git clean",
    "faz commit", "fazer commit", "commit ",
    "git push", "git pull",
)

_MULTIPLAS_ETAPAS = (
    "depois", "em seguida", "após", "apos",
    "por fim", "passo a passo", "etapas",
    "e também", "e tambem", "além disso", "alem disso",
)

_ACOES_COMPLEXAS = (
    "migra", "migre", "migrar",
    "reorganiza", "reorganize", "reorganizar",
    "reestrutura", "reestruture", "reestruturar",
    "desacopla", "desacople", "desacoplar",
    "integra", "integre", "integrar",
    "otimiza", "otimize", "otimizar",
    "crie testes", "criar testes",
    "atualiza os testes", "atualizar os testes",
    "executa os testes", "executar os testes",
)


def _eh_pergunta_simples(texto: str) -> bool:
    """
    Retorna True se a mensagem é simples o suficiente para pular
    Planejador e Crítico — economiza latência em perguntas diretas.

    Critérios:
      • não vazia
      • sem código ou palavras-chave de implementação
      • sem menção a múltiplos arquivos
      • sem escopo amplo ou múltiplas etapas
      • sem ação destrutiva ou tarefa estrutural

    O tamanho da mensagem não decide mais sozinho. Uma explicação longa
    e simples pode pular o Planejador; uma solicitação curta e complexa
    continua ativando a análise.
    """
    if not texto or not texto.strip():
        return False

    t = texto.lower()
    if any(k in t for k in _CODIGO_COMPLEXO):
        return False

    arquivos = {
        caminho.lower()
        for caminho in _RE_ARQUIVO_MENCIONADO.findall(texto)
    }
    if len(arquivos) >= 2:
        return False

    if any(k in t for k in _ESCOPO_AMPLO):
        return False

    if any(k in t for k in _ACOES_DESTRUTIVAS):
        return False

    if any(k in t for k in _MULTIPLAS_ETAPAS):
        return False

    if any(k in t for k in _ACOES_COMPLEXAS):
        return False

    return True
