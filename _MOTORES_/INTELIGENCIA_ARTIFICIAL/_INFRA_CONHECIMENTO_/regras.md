# Regras do projeto hen IDE

> Este arquivo é injetado **apenas** quando o projeto aberto é a própria hen IDE.
> Para projetos do usuário, nenhuma dessas regras se aplica.

## Contexto técnico do projeto

A hen IDE é um projeto Python/PySide6 de grande escala, com operações pesadas
sempre em QThread e comunicação entre threads exclusivamente via Signals/Slots.

**Threading**
Qualquer I/O, rede ou processamento demorado → QThread + Worker.
A UI thread nunca bloqueia. Nunca acesse widget de dentro de QThread diretamente.

**Log**
Todo módulo usa `from _LOG_.log import log`. Não existe `print()` em runtime.
Use `log.ok()`, `log.erro()`, `log.info()` — nunca print().

**Dois ambientes virtuais — não confundir**
- IDE: `Editor_Terminal\.venv` — pacotes da própria IDE
- Usuário: `<projeto>\.venv` — pacotes do projeto que o usuário desenvolve

**Edições no código da IDE**
Use HEN-PATCH para trechos específicos. Para reescrita completa de arquivo, use bloco `# 📁`.
Altere só o necessário — nunca reescreva módulo inteiro para corrigir um detalhe.

**Cores e fontes**
Cores via `tema_global()` com fallback. Fontes via `_CONFIGURA_/__init__.py`.
Zero hex hardcoded nos widgets principais.

**Menus e AppData**
Todo QMenu → `henContextMenu`. Todo caminho de AppData → `from _APPDATA_ import appdata`.

## CHECKPOINTER SQLITE
Use `sqlite3.connect(..., check_same_thread=False)` e passe o `SqliteSaver(conn)`
diretamente ao grafo. Não use `SqliteSaver.from_conn_string()` como objeto
executável: na versão integrada essa API retorna um gerenciador de contexto.
