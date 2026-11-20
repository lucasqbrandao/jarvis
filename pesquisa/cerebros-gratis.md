# Cerebros a custo zero com tool calling (pesquisa de 2026-11-19)

Status: EM ANDAMENTO. Observacao de metodo: as paginas foram lidas via WebFetch (resumo por modelo pequeno sobre o texto da pagina); frases citadas sao as retornadas por essa leitura.

## Achados

### a) Google Gemini API (free tier)
- A1. ai.google.dev/gemini-api/docs/pricing e /rate-limits redirecionam (301) para aistudio.google.com/docs/pricing e /docs/rate-limits.
- A2. Modelos com entrada e saida "Free of charge" na aba Standard (pricing): Gemini 4 Hydrogen, Gemini 3.8 Flash, Gemini 3.6 Flash, Gemini 3.5 Flash-Lite, Gemini 3.1 Flash-Lite, Gemini 3 Flash Preview, Gemini 2.5 Flash-Lite, alem de modelos Live/TTS/Transcribe. Gemini 2.5 Pro e 2.5 Flash: gratis mas depreciados, redirecionam apos 2026-12-01. Free tier "Not available": Gemini 4 Carbon/Argon/Neon, 3.1 Pro Preview, Omni, imagem. Fonte: https://aistudio.google.com/docs/pricing (sem data na pagina).
- A3. Privacidade: linha "Used to improve our products" = "Yes" no free tier e "No" no pago (aba Standard). Fonte: mesma pagina.
- A4. Limites RPM/TPM/RPD por modelo do free tier NAO aparecem mais na pagina de rate limits; a pagina diz que limites "can be viewed in Google AI Studio" ("View your active rate limits in AI Studio"). Unica linha numerica: Gemini Decision 1 (200 RPM, 50.000 TPM, 10.000 RPD). Free tier: "Active project or free trial; some projects need verification." Fonte: https://aistudio.google.com/docs/rate-limits (sem data).

- A5. Brasil consta da lista de regioes disponiveis da Gemini API / AI Studio: linha "* Brazil". Fonte: https://aistudio.google.com/docs/available-regions (sem data).

### b) Groq
- B1. Tabela de limites (unica tabela visivel, abas "Free Plan Limits" / "Developer Plan Limits"): openai/gpt-oss-120b, openai/gpt-oss-20b e qwen/qwen3.8-27b = 30 RPM, 1K RPD, 8K TPM, 200K TPD; whisper-large-v3 e whisper-large-v3-turbo = 20 RPM, 2K RPD, 7.2K ASH (segundos de audio/hora), 28.8K ASD. AMBIGUIDADE: o texto diz "the limits shown below are the base limits for the Developer plan", mas a pagina tem aba "Free Plan Limits" e os valores coincidem com o que historicamente era o free. Nao foi possivel separar as duas abas no texto extraido. Fonte: https://console.groq.com/docs/rate-limits (sem data).
- B2. llama-3.3-70b-versatile e llama-3.1-8b-instant aparecem como "Production" na pagina de modelos, mas NAO aparecem na tabela de rate limits; nenhum Llama 4 listado. Fonte: https://console.groq.com/docs/models (sem data).
- B3. Tool use: "All models hosted on Groq support tool use." Paralelo: sim para qwen3.8-27b, minimax-m2.7, muse-spark-open, llama-3.3-70b, llama-3.1-8b; nao para gpt-oss-20b/120b. Fonte: https://console.groq.com/docs/tool-use (sem data).

### c) OpenRouter
- C1. Variantes ":free": 20 requisicoes/min; 50/dia com menos de 10 creditos comprados (historico); 1.000/dia com pelo menos 10 creditos comprados. Fonte: https://openrouter.ai/docs/api/reference/limits (sem data).
- C2. API publica https://openrouter.ai/api/v1/models consultada em 2026-11-19: 479 modelos, 13 com sufixo ":free", TODOS com "tools" em supported_parameters e preco 0/0: inclusionai/ling-3.2-flash, baidu/ernie-5.5-flash-preview, liquid/lfm-3-1.7b, particle-ai/particle-1, recursive/flint-v1.0, nvidia/nemotron-3.5-super-vl, dots-studio/dots-3-note-preview (expira 2026-12-31), nvidia/nemotron-3.5-lightning, cohere/north-mini-code, nvidia/nemotron-3-ultra-550b-a55b, nvidia/nemotron-3-nano-omni-30b-a3b-reasoning, google/gemma-4-26b-a4b-it, google/gemma-4-31b-it. Nota: "tools" no supported_parameters indica que o endpoint aceita o parametro, nao a qualidade do tool calling.

### e) Modelos locais (Ryzen 5 3500X, 16 GB RAM, RX 9070 XT 16 GB VRAM)
- E1. Ollama, lista ROCm no Windows: so RX 7900 XTX/XT/GRE, 7800 XT, 7700 XT, 7600 XT, 7600 e PRO W7xxx. RX 9070 XT (gfx1201) aparece apenas na tabela Linux. Vulkan: "Vulkan is enabled by default when the backend is installed"; no Windows "most GPU vendors drivers come bundled with Vulkan support". A pagina nao diz explicitamente que a 9070 XT funciona via Vulkan no Windows. Fonte: https://docs.ollama.com/gpu (sem data).
- E2. LM Studio, requisitos: x64 com AVX2; "At least 16GB of RAM is recommended"; "at least 4GB of dedicated VRAM is recommended". A pagina NAO menciona CUDA/Vulkan/ROCm nem AMD. Fonte: https://lmstudio.ai/docs/app/system-requirements (sem data).
- E3. Ollama library, gemma4 (tag "tools"): e4b q4_K_M 6.6 GB; 12b q4_K_M 8.0 GB, q8_0 13 GB, qat 7.2 GB; 26b-a4b qat 16 GB, q4_K_M 18 GB; 31b q4_K_M 20 GB. Contexto 128K (e2b/e4b) e 256K (12b+). Fonte: https://ollama.com/library/gemma4/tags (sem data).
- E4. Ollama library, qwen3.8 (tags "tools", "vision", "thinking"): so 27b; q4_K_M 18 GB, q8_0 30 GB. Nao cabe inteiro em 16 GB de VRAM. Fonte: https://ollama.com/library/qwen3.8/tags (sem data).
- E5. Teto pratico (inferencia minha, nao fonte): arquivos <= ~13 GB cabem na VRAM com folga para contexto; 16-18 GB exigem offload parcial para os 16 GB de RAM do sistema, que tambem rodam Windows e o app.

- E6. Gemma 4 (cartao oficial, redirecionado de ai.google.dev para gemma.ai): "Out-of-the-box support for 35+ languages, pre-trained on 140+ languages"; "Native support for structured tool use"; tamanhos E2B, E4B, 12B, 26B A4B, 31B; licenca Apache 2.0. Fonte: https://gemma.ai/models/gemma-4/model-card/ (sem data; rodape (c) 2026). Portugues nao citado nominalmente.
- E7. llama.cpp: ultima release v1.0.0 ("13 Nov", ano nao exibido); README cita binarios pre-compilados e instalacao por PowerShell/winget, mas o texto extraido nao listou os backends (Vulkan/HIP). Fonte: https://github.com/ggml-org/llama.cpp e /releases/latest.

### d) Outros free tiers
- D1. Cerebras: o "free" e um Free Trial com US$5 em creditos que expiram 30 dias apos concedidos (NAO e US$0 permanente). Limites: gpt-oss-120b 5 RPM, 30K TPM sem cache, 1M TPD; qwen-3.8-27b 300 RPM, 150K TPM sem cache (total 750K "temporarily increased"). Fonte: https://inference-docs.cerebras.ai/support/rate-limits (sem data).
- D2. Mistral: URL de tiers retornou 404; nao verificado.
- D3. GitHub Models e Cloudflare Workers AI: nao consultados (orcamento).

## Tabela de opcoes

| Provedor / modelo | Custo | Limites | Tool calling | Portugues | Privacidade | Fonte (data) |
|---|---|---|---|---|---|---|
| Gemini API free (3.8 Flash, 3.6 Flash, 3.5/3.1/2.5 Flash-Lite, 4 Hydrogen, 3 Flash Preview) | US$0 | numeros so no AI Studio (login) | nao verificado nesta pesquisa (doc de function calling nao aberta) | nao verificado | free: "Used to improve our products" = Yes | aistudio.google.com/docs/pricing (sem data) |
| Groq gpt-oss-120b / gpt-oss-20b / qwen3.8-27b | US$0 (plano Free) | 30 RPM, 1K RPD, 8K TPM, 200K TPD (tabela ambigua Free x Developer) | sim; "All models hosted on Groq support tool use" | nao documentado | nao verificado | console.groq.com/docs/rate-limits, /tool-use (sem data) |
| Groq whisper-large-v3(-turbo) | US$0 | 20 RPM, 2K RPD, 7.2K s audio/h, 28.8K s/dia | n/a | n/a | nao verificado | idem |
| OpenRouter 13 modelos ":free" (ex.: gemma-4-31b-it, nemotron-3.5-super-vl) | US$0 | 20 RPM; 50/dia (<10 creditos) ou 1.000/dia (>=10 creditos comprados) | "tools" em supported_parameters dos 13 | depende do modelo | nao verificado | openrouter.ai/docs/api/reference/limits; api/v1/models (2026-11-19) |
| Cerebras | trial US$5 / 30 dias | 5-300 RPM conforme modelo | nao verificado | nao verificado | nao verificado | inference-docs.cerebras.ai (sem data) |
| Local: gemma4:12b (Ollama) | US$0 | hardware | sim (tag tools; card: tool use nativo) | 35+ idiomas | local | ollama.com/library/gemma4/tags; gemma.ai model card |
| Local: gemma4:26b-a4b qat 16 GB / qwen3.8:27b q4 18 GB | US$0 | excede ou encosta nos 16 GB VRAM | sim (tag tools) | nao documentado (qwen) | local | ollama.com |

## Nao verificado
- Suporte a function calling no free tier do Gemini (doc nao aberta) e politica de dados detalhada nos termos.
- Privacidade/retencao de dados no Groq e nos provedores ":free" do OpenRouter.
- Velocidade (tokens/s) de qualquer modelo na RX 9070 XT: nenhuma fonte aberta.
- Funcionamento confirmado da RX 9070 XT via Vulkan no Ollama Windows e backends do LM Studio/llama.cpp para AMD no Windows.
- Mistral, GitHub Models, Cloudflare Workers AI.
- Limites numericos por modelo do free tier Gemini (so visiveis dentro do AI Studio, com login).
- Se a tabela do Groq e do plano Free ou Developer (pagina contraditoria); se Llama 3.3 70B esta no plano Free.

## Fontes
- https://aistudio.google.com/docs/pricing (sem data) — aberta
- https://aistudio.google.com/docs/rate-limits (sem data) — aberta
- https://aistudio.google.com/docs/available-regions (sem data) — aberta
- https://console.groq.com/docs/rate-limits (sem data) — aberta (2x)
- https://console.groq.com/docs/models (sem data) — aberta
- https://console.groq.com/docs/tool-use (sem data) — aberta
- https://openrouter.ai/docs/api/reference/limits (sem data) — aberta
- https://openrouter.ai/api/v1/models (consulta 2026-11-19) — aberta
- https://docs.ollama.com/gpu (sem data) — aberta
- https://ollama.com/search?c=tools — aberta
- https://ollama.com/library/gemma4/tags, https://ollama.com/library/qwen3.8/tags — abertas
- https://lmstudio.ai/docs/app/system-requirements (sem data) — aberta
- https://gemma.ai/models/gemma-4/model-card/ (sem data) — aberta
- https://github.com/ggml-org/llama.cpp e /releases/latest — abertas
- https://inference-docs.cerebras.ai/support/rate-limits (sem data) — aberta
- https://docs.mistral.ai/deployment/ai-studio/tier — 404

Status: CONCLUIDO dentro do orcamento (parcial em d e e).
