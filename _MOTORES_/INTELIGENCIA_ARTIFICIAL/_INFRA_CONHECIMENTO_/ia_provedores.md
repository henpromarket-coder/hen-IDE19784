# Sistema de IA — como funciona internamente

## Plano inicial de provedores

A integração deve ser organizada por protocolo, não pelo nome comercial da IA.
O mesmo modelo pode estar disponível por protocolos diferentes.

### Fase 1: Ollama local

- Categoria: provedora interna.
- Tipo interno na configuração: `interna`.
- Protocolo: API nativa do Ollama em `POST /api/chat`.
- URL padrão: `http://localhost:11434`.
- Detecta modelos instalados por `GET /api/tags`.
- Objetivo desta fase: garantir leitura, edição, busca, execução e fallback
  textual HEN com modelos instalados no computador.
- Limitação: o modelo precisa aceitar `tools` na API do Ollama para chamadas
  estruturadas. Quando não aceita, o motor remove `tools` e usa HEN-*.

### Fase 1: OpenRouter

- Categoria: provedora externa.
- Tipo interno na configuração: `externa`.
- Protocolo: OpenAI Chat Completions compatível.
- URL padrão: `https://openrouter.ai/api/v1`.
- Pode oferecer modelos OpenAI, Anthropic, Google, DeepSeek e Meta por uma
  única API.
- É a forma mais simples de testar Claude e Gemini no início, sem criar
  integrações diretas para os dois protocolos nativos.
- O nome real do modelo deve ser enviado exatamente como cadastrado no
  OpenRouter.
- O cadastro externo oferece **Detectar modelos da plataforma**. No OpenRouter,
  consulta `GET /api/v1/models`, filtra os modelos que anunciam `tools` e
  salva os nomes encontrados no AppData da IDE.

### Fase 1: OpenAI direto

- Categoria: provedora externa.
- Tipo interno na configuração: `externa`.
- Protocolo: OpenAI Chat Completions compatível.
- URL padrão: `https://api.openai.com/v1`.
- Pode ser usada com chave própria.
- Deve ser tratada como uma integração separada do OpenRouter, ainda que ambas
  usem o formato compatível com OpenAI.

### Fase 2: Anthropic direto

- O diálogo da IDE oferece uma URL padrão da Anthropic, mas a implementação
  atual não possui um adaptador HTTP separado para o protocolo nativo da
  Anthropic.
- Antes de anunciar suporte direto completo, é necessário implementar:
  1. autenticação no formato da Anthropic;
  2. conversão de mensagens para o formato nativo;
  3. conversão das chamadas de ferramentas;
  4. interpretação do formato de streaming;
  5. testes reais com Claude.
- Até esse adaptador existir, Claude pode ser testado pelo OpenRouter.

### Fase 2: Google Gemini direto

- Não existe adaptador direto para a API nativa do Gemini no fluxo atual.
- Nomes Gemini sugeridos via OpenRouter são modelos disponibilizados pelo
  OpenRouter, não uma conexão direta com Google.
- O uso direto exige um adaptador específico para o protocolo da Google,
  incluindo autenticação, mensagens, ferramentas e streaming.
- Até esse adaptador existir, Gemini pode ser testado pelo OpenRouter.

### Compatibilidade genérica

OpenAI, Groq, Mistral, Together, DeepSeek e outros endpoints podem ser usados
quando realmente forem compatíveis com OpenAI Chat Completions e aceitarem
`tools` / `tool_choice`.

`Personalizado...` significa apenas que o usuário pode informar URL e modelo;
não garante compatibilidade automática com o protocolo do serviço.

## Protocolo implementado hoje

Existem duas categorias técnicas:

- **Ollama nativo:** `/api/chat`, com `model`, `messages`, `stream` e
  `tools` opcionais.
- **OpenAI-compatible:** SDK OpenAI apontado para uma `base_url`, com
  `chat.completions`, `messages`, `stream`, `tools` e `tool_choice`.

A conversão das chamadas estruturadas produz tarefas locais do tipo ler,
criar, editar, apagar, buscar, listar, executar, Git e pacotes.
O caminho textual HEN-* continua como fallback para provedores ou modelos que
recusam ferramentas estruturadas.

## Ferramentas versus respostas textuais

- Uma ferramenta estruturada é preferida quando o provedor aceita.
- Se o provedor recusar `tools`, `tool_choice`, `function calling` ou
  parâmetros similares, o motor tenta repetir sem `tools`.
- Nesse caso, o modelo deve devolver o protocolo HEN-* correspondente.
- O motor valida caminhos, separa operações protegidas e solicita aprovação
  antes de edição, criação, exclusão, execução ou instalação.
- Uma leitura bem-sucedida não é considerada conclusão de um pedido que também
  exige editar ou executar.

## Ordem recomendada de implantação

1. Ollama local com um modelo que já confirme suporte a ferramentas.
2. OpenRouter com OpenAI, Anthropic ou Gemini, usando a API compatível.
3. OpenAI direto.
4. Anthropic direto após adaptador nativo.
5. Gemini direto após adaptador nativo.
6. Outros provedores somente depois de testes de streaming e chamadas
   estruturadas.

## Papéis dos agentes
- **principal** → IA que responde ao usuário (obrigatório)
- **planejador** → IA auxiliar que gera plano de raciocínio antes da principal (opcional)
- **critico** → IA auxiliar que revisa a resposta da principal (opcional)

## Pipeline de resposta
1. Usuário envia mensagem
2. Se planejador configurado e pergunta não é simples → PlanejadorWorker gera plano oculto
3. IAWorker (principal) recebe histórico + plano + contexto → streaming para o chat
4. `_on_fim` detecta tokens especiais na resposta:
   - `[VER: arquivo.py]` → injeta arquivo e re-chama a IA (máx. 5 iterações)
   - `HEN-PATCH` → aplica edição cirúrgica no editor
   - `HEN-PACOTES[: pacote]` → consulta sob demanda o estado da venv do projeto
   - `HEN-PIP: pacote` → instala pacote ausente na venv do usuário
   - `HEN-RUN: cmd` → propõe execução de comando (se autonomia ativa)
   - blocos `# 📁 caminho/arquivo.py` → salva arquivo no disco
5. Se crítico configurado → revisão automática (não para perguntas simples)

## Contexto injetado no system prompt (em ordem)
1. `_SYSTEM_BASE` → instruções base de comportamento
2. `_INFRA_CONHECIMENTO_/` → esta base de conhecimento da IDE
3. Bloco PROJETO ATIVO → nome, raiz, estrutura de pastas, modo bootstrap/normal
4. Instruções adicionais do usuário (se configuradas em ⚙)
5. Memória persistente do projeto (henManager)
6. Contexto do _NUCLEO_ (se conectado via set_nucleo)
7. Índice AST do projeto (resumo_para_ia)

## hen_contexto.md
Se existir na raiz do projeto, é injetado no índice AST.
É o lugar ideal para o usuário descrever o projeto em linguagem natural.
A IDE pode criar este arquivo automaticamente para projetos novos.
