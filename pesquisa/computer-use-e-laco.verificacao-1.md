# Verificacao 1 — computer use (Anthropic) + laco com portao humano

Data: 2026-11-19. Lente: numeros, datas, negativas. Canal: tudo abaixo veio de canal bruto
(curl -s das paginas .md de platform.claude.com, raw.githubusercontent.com, api.github.com, pypi.org/pypi/anthropic/json)
ou de leitura direta dos arquivos locais da skill claude-api empacotada (bundled-skills/2.1.326).
A unica pista de canal "resumo" (busca exa sobre creditos de API) foi reconfirmada por curl.

## Paginas lidas (bruto)
- platform.claude.com/docs/en/agents-and-tools/tool-use/computer-use-tool.md (132 KB)
- .../build-with-claude/vision.md
- .../agents-and-tools/tool-use/browser-use-sdk.md
- .../build-with-claude/prompt-caching.md
- .../build-with-claude/effort.md
- .../build-with-claude/refusals-and-fallback.md
- .../agents-and-tools/tool-use/overview.md, handle-tool-calls.md, parallel-tool-use.md, tool-runner.md, fine-grained-tool-streaming.md, tool-reference.md
- .../build-with-claude/handling-stop-reasons.md
- .../about-claude/models/overview.md, choosing-a-model.md; .../models/opus-5-5/overview.md, whats-new-opus-5-5.md
- .../release-notes/api.md
- .../about-claude/api-credits-for-subscribers.md
- raw GitHub: claude-quickstarts/{computer-use-demo,computer-toolset,computer-use-best-practices}/README.md
- raw GitHub: anthropic-sdk-python/{tools.md,computer-toolset.md,helpers.md}
- api.github.com: repo claude-quickstarts, commits por pasta (3), contents; pypi.org/pypi/anthropic/json

## Vereditos
- C1 confirmada. "The request needs no beta header." / "The toolset has 17 member tools" (contei 17 na tabela) / migracao: apagar `name`, `display_*`, `enable_zoom` ("The toolset rejects each of these fields"). tool-reference.md nao lista versao mais nova que 20260801. Classe do SDK para o toolset: beta.
- C2 confirmada. Linha 39 da doc + release notes: 400 "on every platform except Amazon Bedrock". Bedrock aceita computer_20251124 com header computer-use-2025-11-24.
- C3 confirmada. "about 4,500 ... about 4,590 on Claude Sonnet 5 and about 4,520 on the other supported models"; zoom "about 410"; screenshots/zoom "billed as image input".
- C4 confirmada. vision.md: formula ceil(w/28) x ceil(h/28); tabela 1920x1080 = 2,691 (tier alta resolucao, "Claude 4.7 and later models"). Conferi: 46x26=1196; 37x28=1036; 69x39=2691. Recomendacao de resolucao esta em computer-use-tool.md (nao em vision.md). A doc tambem diz "roughly 1,000–1,800 input tokens each".
- C5 confirmada. "the API doesn't downscale for you, so an oversized tool_result image is rejected with a validation error".
- C6 confirmada. Limitacoes 1-3 literais. Negativa conferida: unica ocorrencia de "latenc" na pagina e a linha qualitativa; sem numeros.
- C7 confirmada. Quatro precaucoes literais + classificadores ("automatically scan what the tool returns, such as screenshots"); opt-out via suporte.
- C8 confirmada. "with no credentials and no host mounts"; "confirm receives the tool and its input, not the screen"; "with no confirm it runs every call, including every click". Nuance: se o driver implementa type/key/hold_key, o construtor exige confirm (erro de configuracao).
- C9 confirmada com ressalva de data. MIT, archived=false, pushed_at 2026-11-06. Ultimo commit: computer-use-demo 2026-10-29; computer-toolset e computer-use-best-practices 2026-10-23. grep -i "windows|win32|wsl" vazio nos 3 READMEs e no computer-toolset.md do SDK; na doc so aparece "Windows key". Busca no GitHub (API sem auth) devolveu 0 itens — inconclusiva, nao usada.
- C10 confirmada. Texto fixo "Not executed: an earlier computer action in this turn failed."; bloco sem resposta => invalid_request_error; "make that check before each block runs".
- C11 imprecisa. A frase citada nao esta em overview.md (grep "drop it" = 0). As regras existem em: handle-tool-calls.md (is_error), parallel-tool-use.md ("single user message"), refusals-and-fallback.md (descartar saida parcial), handling-stop-reasons.md (max_tokens com tool_use incompleto => repetir com max_tokens maior), fine-grained-tool-streaming.md (eager_input_streaming opcional; JSON pode vir invalido => INVALID_JSON com is_error). "Validar contra o schema" e orientacao da skill (tool-use-concepts.md linha 71), nao exigencia da doc.
- C12 confirmada (tools.md + skill). Beta; thread por padrao; eager exige run_tools_eagerly=True E stream=True; defer_tool_call(). Divergencia entre fontes oficiais: tool-runner.md (web) manda usar o laco manual para aprovacao humana; a skill diz que o runner tambem serve.
- C13 confirmada. models/overview: "start with Claude Opus 5.5 for most workloads"; effort padrao medium (Opus 5.5 e Haiku 5.5), Sonnet 5.5 high; fallbacks="default" + server-side-fallback-2026-07-01 (beta); "Claude Haiku 5.5 has no server-side fallback". Opus 5.5: $4/$20 por MTok, 1M contexto, 128K saida, lancado 2026-09-22.
- C14 confirmada. 512 tokens (lista inclui Opus 5.5, Sonnet 5.5, Haiku 5.5); "tools, system, and messages (in that order)"; ate 4 breakpoints. Skill: exemplos com max_tokens=16000 (sem stream) e 64000 (stream); model-migration.md: "max_tokens > ~16000 -> must stream".

## Omissoes relevantes
1. Plano Max inclui US$ 100/mes de creditos de API (cobre Claude API e Agent SDK; nao cobre Claude Code); expiram a cada ciclo, sem acumular; acabou => requisicoes param; reivindicar ligando uma organizacao do Console, apos 7 dias de plano. https://platform.claude.com/docs/en/about-claude/api-credits-for-subscribers
2. tool-runner.md: "When you need human-in-the-loop approval ... use the manual loop instead." https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-runner
3. Message thread (padrao do runner) "keeps the conversation on the server" (beta); thread=False evita. https://raw.githubusercontent.com/anthropics/anthropic-sdk-python/main/helpers.md
4. README best-practices: rodar fora de VM e "strongly discouraged", "no safeguards"; para computer use com salvaguardas e usuario no laco, a Anthropic aponta o Cowork. https://raw.githubusercontent.com/anthropics/claude-quickstarts/main/computer-use-best-practices/README.md
5. Mais de 20 imagens numa requisicao ativa limite mais estrito por imagem; a doc manda podar screenshots antigas (manter 20 ou menos). https://platform.claude.com/docs/en/agents-and-tools/tool-use/computer-use-tool.md

## Nao verificado
- Se existe material oficial de Windows fora das paginas lidas (negativa limitada a doc, 3 READMEs e guia do SDK).
- Frase "don't drop it": nao localizada nos arquivos da skill que abri nem em overview.md.
