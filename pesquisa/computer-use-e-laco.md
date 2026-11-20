# Computer use (Anthropic) como camada reserva + laco de ferramentas com portao humano

Data da pesquisa: 2026-11-19. Skill carregada: claude-api (bundled 2.1.326). Todas as citacoes abaixo vieram de canal bruto (curl da pagina .md da doc, raw GitHub, API PyPI/GitHub) ou dos arquivos locais da skill.

## Achados

### (a) Ferramenta computer use hoje
Fonte: platform.claude.com/docs/en/agents-and-tools/tool-use/computer-use-tool.md (curl, HTTP 200, 132 KB).
- Tipo atual: `computer_toolset_20260801`. Uma entrada `{"type": "computer_toolset_20260801"}` em `tools`, sem `name` e sem dimensoes de tela. 17 ferramentas-membro (key, hold_key, type, cursor_position, mouse_move, left_mouse_down/up, left_click, left_click_drag, right/middle/double/triple_click, scroll, wait, screenshot, zoom). `configs` desliga membros (ex.: zoom).
- Chamadas: blocos `tool_use` cujo `name` e o membro, com `"toolset_name": "computer"`, frequentemente varios por turno (batch). Cada `tool_result` ecoa `toolset_name`; imagem so para screenshot/zoom; "OK" basta para o resto.
- Header beta: "The request needs no beta header." (GA na Messages API, status "Available").
- Modelos com o toolset (Claude API): Fable 5.2/5.1/5, Mythos 5.2/5.1/5, Mythos Preview, Opus 5.5, Opus 5, Sonnet 5.5, Sonnet 5, Haiku 5.5, Opus 4.8. Opus 5.5 / Sonnet 5.5 / Haiku 5.5 / Fable 5.2 / Mythos 5.2 retornam 400 para `computer_20251124` na Claude API (Bedrock ainda aceita com beta).
- Versoes antigas em beta: `computer_20251124` (header `computer-use-2025-11-24`; Opus 4.7/4.6, Sonnet 4.6, Opus 4.5 so tem esta) e `computer_20250124` (header `computer-use-2025-01-24`; Haiku 4.5, Sonnet 4.5).
- Managed Agents: "Not available".
- Lote (batch): rodar blocos em ordem, parar na primeira falha; falha = `is_error: true`; posteriores = `is_error: true` com texto exato "Not executed: an earlier computer action in this turn failed." Bloco sem resposta => `invalid_request_error`. "If your application asks a human to confirm consequential actions, make that check before each block runs".
- Cliente implementa: captura de tela, mouse, teclado, zoom; redimensionar screenshots (API NAO reduz imagem de tool_result: rejeita com erro de validacao) e reescalar coordenadas.
- Custo: toolset com membros padrao ~4.500 tokens de entrada (~4.520; ~4.590 no Sonnet 5); desligar zoom tira ~410. Screenshots/zoom cobrados como imagem de entrada.
- Imagem (vision.md, curl): custo = ceil(w/28) x ceil(h/28) tokens visuais; modelos 4.7+ ate 2.576 px no lado maior e 4.784 tokens visuais. Tabela oficial: 1920x1080 = 2.691 tokens no tier alta resolucao. Calculo meu pela formula: 1280x720 ~ 1.196; 1024x768 ~ 1.036.
- Resolucao recomendada: "For general desktop tasks, use 1024x768 or 1280x720"; "Avoid resolutions above 1920x1080".
- Limitacoes: latencia pode ser lenta demais para interacao humano-IA (focar em tarefas onde velocidade nao e critica); coordenadas podem ser erradas/alucinadas; selecao de ferramenta pode errar; confiabilidade menor em apps de nicho ou varios apps; scroll; planilhas; "Do not use Claude for tasks requiring perfect precision or sensitive user information without human oversight."

### (b) Seguranca oficial
- Precaucoes: (1) VM ou container dedicado com privilegios minimos; (2) nao dar acesso a dados sensiveis como "account login information"; (3) internet restrita a allowlist de dominios; (4) humano confirma decisoes com consequencia real (cookies, transacoes financeiras, termos).
- Prompt injection: "Claude follows commands found in content even when they conflict with your instructions" (paginas, imagens).
- Classificadores escaneiam o que a ferramenta retorna (screenshots) e fazem o modelo checar se a instrucao veio do usuario; opt-out via suporte; "The precautions listed earlier remain important even with these classifiers".
- Pagina do SDK (browser-use-sdk.md, "Run the computer toolset safely"): isolar desktop em container/VM minimo por sessao "with no credentials and no host mounts"; `confirm` recebe ferramenta e input, NAO a tela; manter terminais/Executar/lancadores fora do desktop; recusar input absurdo com ToolError; tratar tudo na tela (inclusive titulos de janela e clipboard) como nao confiavel. "The SDK itself asks no one": sem `confirm` roda tudo, inclusive cliques.
- Nada na doc autoriza uso direto no desktop pessoal com contas logadas; as orientacoes vao no sentido oposto (isolamento, sem credenciais).

### (c) Implementacao de referencia
- computer-use-demo (claude-quickstarts, MIT, nao arquivado, ultimo commit na pasta 2026-10-29): Docker com desktop Linux (Xvfb, Mutter, Tint2), X11+VNC, Streamlit. README: aviso "Computer use is a beta feature" (texto antigo); suporta selecionar o toolset na barra lateral.
- computer-toolset (claude-quickstarts): exemplo minimo VNC em Python e TypeScript, "It is not production code"; precisa de servidor VNC (exemplo com TigerVNC Xvnc, Linux).
- computer-use-best-practices (claude-quickstarts): "It targets **macOS only**" (pyautogui, sandbox-exec), roda em VM macOS descartavel.
- Windows: nenhuma das tres paginas menciona Windows (grep "windows" sem resultado no demo e no exemplo VNC; best-practices e so macOS). Nao ha implementacao de referencia Windows publicada pela Anthropic.
- SDK Python: `BetaAbstractComputerToolset20260801` (beta) — o SDK nao traz driver de desktop; voce implementa os membros. Driver que implementa type/key/hold_key exige `confirm` (senao erro de configuracao). PyPI: anthropic 2.11.0, publicado 2026-11-19, Apache-2.0, requires_python >=3.10, wheel py3-none-any (roda em Windows).

### (d) Laco com portao humano (skill claude-api + SDK repo)
- Laco manual (`client.messages.create`/`stream`): checar `stop_reason` (end_turn, tool_use, pause_turn, max_tokens, refusal, stop_sequence); anexar `response.content` inteiro; para cada `tool_use`, portao inline antes de executar; recusa = `tool_result` com `is_error: true` (a skill sugere resultado "user declined"); TODAS as respostas no MESMO user message, uma por `tool_use_id`; `refusal` => nao executar ferramentas do turno; `max_tokens` com tool_use => nao executar (input truncado). Streaming: `eager_input_streaming: true` por ferramenta; validar input parseado contra o schema (falha => `is_error` com `INVALID_JSON`); `ValueError` do iterador do stream => reemitir turno; capturar so ValueError, nao erros tipados da API.
- Tool runner (`client.beta.messages.tool_runner`, `@beta_tool`): BETA. Portao: dentro da funcao da ferramenta (retornar recusa / levantar `ToolError`) ou inspecionar a mensagem gerada no `for message in runner` e usar `set_messages_params()` / `append_messages()` antes de executar; `generate_tool_call_response()` (nome so na skill), `until_done()`, `max_iterations`, `close()`. Runner retoma `pause_turn` sozinho. Por padrao o runner usa message thread (beta) — `thread=False` para mandar o historico todo. Com `stream=True` + `run_tools_eagerly=True` a ferramenta roda assim que a chamada termina de ser escrita (perigoso para portao; usar `defer_tool_call()`).
- Decisao: o laco manual encaixa melhor num portao que espera clique numa pagina web local (FastAPI) por tempo indeterminado e precisa persistir estado em SQLite: o ponto de interceptacao e explicito, sem dependencia beta, sem threads de servidor por padrao. O runner tambem suporta portao (dentro da funcao), mas bloquear a funcao esperando o clique e a semantica beta/threads pesam contra. Para o computer toolset do SDK, `confirm` e o portao oficial.

### (e) Padroes para app novo (skill + doc ao vivo)
- Modelo padrao: `claude-opus-5-5`; ajudante barato: `claude-sonnet-5-5` ou `claude-haiku-5-5` (geracao atual).
- Opus 5.5: thinking sempre adaptativo (disabled/budget_tokens = 400); effort padrao `medium` (doc effort.md ao vivo); setar `output_config.effort` explicitamente. Haiku 5.5 tambem `medium`. Sonnet 5.5 `high`.
- tool_choice forcado (`any`/`tool`) da 400 no Opus 5.5 e Sonnet 5.5: usar `auto` + `strict: true`.
- Fallback de recusa: `betas=["server-side-fallback-2026-07-01"]` + `fallbacks="default"` (doc ao vivo). Haiku 5.5 sem fallback server-side (middleware cliente ou retry manual).
- Cache: ordem tools -> system -> messages; `cache_control` (max 4 breakpoints); minimo cacheavel 512 tokens para Opus 5.5, Sonnet 5.5, Haiku 5.5 (prompt-caching.md ao vivo). Leitura de cache Opus 5.5/Sonnet 5.5 = 0,05x entrada.
- max_tokens: ~16000 sem streaming; ~64000 com streaming.

## Tabela (a)-(c)

| Item | Estado em 2026-11-19 | Fonte |
|---|---|---|
| Tipo | `computer_toolset_20260801` (17 membros) | computer-use-tool.md |
| Beta header | Nao precisa (GA) | idem |
| Modelos | Opus 5.5, Sonnet 5.5, Haiku 5.5, Opus 5, Sonnet 5, Opus 4.8, Fable/Mythos | idem |
| Cliente implementa | screenshot, mouse, teclado, zoom, redimensionar e reescalar | idem |
| Custo fixo | ~4.500 tokens por requisicao | idem |
| Custo screenshot | ceil(w/28)*ceil(h/28); 1280x720 ~1.196 | vision.md |
| Resolucao | 1024x768 ou 1280x720; evitar >1920x1080 | computer-use-tool.md |
| Seguranca | VM/container, sem logins, allowlist, humano confirma | idem |
| Referencia | Docker Linux; exemplo VNC; best-practices macOS | claude-quickstarts |
| Windows | Sem referencia oficial | idem |

## Nao verificado
- Metodo `generate_tool_call_response()` do runner: so aparece nos arquivos da skill, nao no tools.md do SDK lido.
- Latencia numerica do computer use: a doc nao da numero, so o aviso qualitativo.
- Se o classificador de prompt injection atua tambem com driver local Windows (doc nao distingue ambiente).
- README do computer-use-demo ainda chama o recurso de "beta" (texto antigo vs doc atual GA).

## Fontes
- https://platform.claude.com/docs/en/agents-and-tools/tool-use/computer-use-tool.md (curl)
- https://platform.claude.com/docs/en/build-with-claude/vision.md (curl)
- https://platform.claude.com/docs/en/agents-and-tools/tool-use/browser-use-sdk.md (curl)
- https://platform.claude.com/docs/en/build-with-claude/prompt-caching.md (curl)
- https://platform.claude.com/docs/en/build-with-claude/effort.md (curl)
- https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback.md (curl)
- https://raw.githubusercontent.com/anthropics/claude-quickstarts/main/computer-use-demo/README.md
- https://raw.githubusercontent.com/anthropics/claude-quickstarts/main/computer-toolset/README.md
- https://raw.githubusercontent.com/anthropics/claude-quickstarts/main/computer-use-best-practices/README.md
- https://raw.githubusercontent.com/anthropics/anthropic-sdk-python/main/computer-toolset.md
- https://raw.githubusercontent.com/anthropics/anthropic-sdk-python/main/tools.md
- https://pypi.org/pypi/anthropic/json ; https://api.github.com/repos/anthropics/claude-quickstarts
- Skill claude-api: shared/tool-use-concepts.md, python/claude-api/tool-use.md, streaming.md, README.md, shared/prompt-caching.md
