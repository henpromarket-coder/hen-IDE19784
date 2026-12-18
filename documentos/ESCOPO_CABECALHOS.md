# Escopo — Cabeçalhos do SAC (hen-IDE)

Documento de referência para implementação. Consolida o que foi combinado.

## 1. Configuração no sac.json

```json
"cabecalhos": {
    "nome": true,
    "marcador": false,
    "texto": "Uma IDE para os brasileiros",
    "extensoes": [".py", ".txt", ".md", ".hen"]
}
```

- **nome**: inclui o nome final do arquivo. `true` por padrão.
- **marcador**: destaque visual no editor. `false` = comentário comum (`#`).
  `true` = usa o realce hen quando a extensão tiver. NÃO usar o símbolo `◆`; o nome fica simples (`# main.py`).
- **texto**: aceita várias linhas com `\n`; cada linha recebe a marcação da extensão.
- **extensoes**: limita os tipos de arquivo processados. Mantém compatibilidade com o formato atual do `sac.json` e não sobrescreve configuração do usuário.

## 2. Formato visual (Python, com texto)

```python
# main.py
#: ─────────────────/─────────────────────
#: Texto escolhido pelo usuário
#: Outra linha do texto
#: ─────────────────────/─────────────────
```

- Nome na primeira linha.
- Duas linhas decorativas (`/` em posição diferente em cima e embaixo, como no exemplo) delimitam a área de texto.
- Sem `# Fim` e sem `◆` depois do nome.
- Texto vazio: fica só a linha do nome.
- Cada linha do texto começa com o prefixo de comentário (`#:` quando estiver em realce).

## 3. Sintaxe por extensão

| Extensão | Comentário |
|---|---|
| `.py` | `#` |
| `.txt` | `#` |
| `.md` | Conferir: `#` em Markdown vira título. Definir comentário HTML ou outro padrão. |
| `.hen` | Conferir o realce do editor para `.hen`; se não houver, implementar. |
| `.html` | `<!-- -->` |
| `.json` | Só se estiver na lista; comentário invalida JSON. Deixar o aviso explicado na configuração e fora da lista padrão. |

O realce deve funcionar em `.hen` e `.txt` do editor. O prefixo de comentário vem da extensão, não da opção de realce.

## 4. Onde será aplicado

1. Ao criar arquivo pelo botão do editor (usa nome final e extensão).
2. Ao criar arquivos pela tela de boas-vindas (depois do nome final e conteúdo do template).
3. Pelo botão "Atualizar cabeçalhos", nos arquivos das extensões configuradas.

Os três fluxos chamam a mesma lógica do SAC. Template que já tiver cabeçalho não duplica.

## 5. Remoção e preservação

- Reconhecer o bloco pela estrutura (nome, separadores, linhas de texto), não só pela primeira linha ou pelo nome.
- Se houver imports/conteúdo antes do cabeçalho, localizar o bloco existente, atualizar e não deixar cópia antiga.
- Busca linha por linha, uma vez por execução do botão, nunca a cada tecla/salvamento.
- Muitos arquivos: rodar em segundo plano.
- Se não reconhecer com segurança, não apagar conteúdo do usuário: preservar e informar o problema.

## 6. Antes de alterar

Conferir o leitor atual de configuração, o botão existente, os realces de cada extensão e o fluxo de criação da tela de boas-vindas para manter compatibilidade.
