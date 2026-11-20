# Verificacao 1 — cerebros gratis (lente: numeros, datas e negativas) — 2026-11-19

Status: CONCLUIDO. 17 paginas abertas e lidas (texto integral via exa fetch ou curl bruto; nenhum veredito apoiado em resumo de IA).

## Paginas abertas e o que cada uma diz

1. https://aistudio.google.com/docs/pricing — lida inteira.
   - Free of charge (entrada e saida): Gemini 4 Hydrogen, 3.8 Flash, 3.6 Flash, 3.5 Flash-Lite, 3.1 Flash-Lite, 3 Flash Preview, 2.5 Flash-Lite. CONFERE (C1).
   - "Not available" no Free Tier: Gemini 4 Carbon, Argon, Neon ("is not available on the Free tier"), 3.1 Pro Preview. CONFERE (C1).
   - Linha "Used to improve our products": Yes (free) / No (paid). CONFERE (C2). O asterisco do card aponta para /docs/terms (nao lido).
   - Bloco "Gemma 4": Input/Output "Free of charge" no Free Tier, "Not available" no pago (OMISSAO do pesquisador).
   - 2.5 Pro e 2.5 Flash: gratis, mas depreciados; em 2026-12-01 redirecionam (2.5 Pro -> 3.8 Flash; 2.5 Flash -> 3.5 Flash-Lite). 2.5 Flash-Lite sem aviso de depreciacao.
   - Grounding com Google Search: "Not available" no free tier dos modelos 3.x/4; so 2.5 Flash/Flash-Lite tem 500 RPD gratis. Code execution, URL context, File search: "Free of charge".
2. https://aistudio.google.com/docs/rate-limits — lida inteira.
   - Sem tabela RPM/TPM/RPD por modelo para o free tier; "can be viewed in Google AI Studio" / "View your active rate limits in AI Studio". CONFERE (C3).
   - Excecao numerica: Gemini Decision 1 (Free 200 RPM / 50.000 TPM / 10.000 RPD). Omni e Genie 4: Free "Not supported".
   - Limites por projeto, nao por chave; RPD zera a meia-noite do Pacifico.
   - Brasil NAO esta nesta pagina.
   - Login: curl em https://aistudio.google.com/rate-limit devolve 302 para accounts.google.com/ServiceLogin. CONFERE.
3. https://aistudio.google.com/docs/available-regions — "Brazil" na lista. CONFERE (C3; URL diferente da citada na afirmacao).
4. https://console.groq.com/docs/rate-limits — lida em 3 formas (render, .md, HTML bruto).
   - Tabela visivel: gpt-oss-120b, gpt-oss-20b, qwen/qwen3.8-27b = 30 / 1K / 8K / 200K; whisper-large-v3 e -turbo = 20 / 2K / - / - / 7.2K / 28.8K.
   - HTML bruto: componente RateLimitsTableWrapper com "freeRows" e "devRows". Os valores acima estao em freeRows (aba "Free Plan Limits", selecionada por padrao).
   - devRows: gpt-oss-120b / gpt-oss-20b / qwen3.8-27b = 1K RPM, 500K RPD, 250K TPM; whisper-large-v3 = 300 RPM, 200K RPD, 200K ASH, 4M ASD; whisper-large-v3-turbo = 400 RPM, 200K RPD, 400K ASH, 4M ASD.
   - Logo a "ambiguidade" de C4/C6 se resolve: os numeros sao do plano FREE. A frase "base limits for the Developer plan" refere-se a outra aba.
   - Nem freeRows nem devRows contem llama-3.3-70b-versatile ou llama-3.1-8b-instant.
5. https://console.groq.com/docs/tool-use — "All models hosted on Groq support tool use". Tabela: gpt-oss-20b/120b sem parallel tool use; qwen3.8-27b, minimax-m2.7, muse-spark-open, llama-3.3-70b, llama-3.1-8b com parallel. CONFERE (C5).
6. https://console.groq.com/docs/models — Production: "Llama 3.3 70B **Enterprise**" e "Llama 3.1 8B **Enterprise**", preco "Contact Sales", rate limits "Contact Sales". gpt-oss-120b: 250K TPM / 1K RPM (coluna "RATE LIMITS (DEVELOPER PLAN)") — bate com devRows. Nenhum Llama 4. C5 IMPRECISA: Llama 3.3 70B e Production, mas so Enterprise.
7. https://openrouter.ai/docs/api/reference/limits (.md) — tabela: "Less than 10 | 20 | 50" e "At least 10 | 20 | 1000" (creditos comprados all time / RPM / RPD). CONFERE (C7). Extra: saldo negativo gera 402 inclusive em modelos free; teto maior concedido a partir de 1 credito abaixo do limiar.
8. https://openrouter.ai/api/v1/models — recontado por script: 479 modelos, 13 ":free", todos com "tools" e pricing 0/0; dots-studio/dots-3-note-preview:free com expiration_date 2026-12-31. CONFERE (C8). Extra: existe "openrouter/free" (roteador, preco zero).
9. https://inference-docs.cerebras.ai/support/rate-limits — "$5 in Free Trial credits"; "expire 30 days after they're granted"; "Is there a permanently free tier? No."; gpt-oss-120b 5 RPM; qwen-3.8-27b 300 RPM. CONFERE (C9). Extra: creditos so apos "adding a verified payment method"; sem isso API/Playground ficam inativos.
10. https://docs.ollama.com/gpu — Windows ROCm: RX 7900 XTX/XT/GRE, 7800 XT, 7700 XT, 7600 XT, 7600 + PRO W7900..W7500. 9070 XT so na tabela Linux e em gfx1201. "Vulkan is enabled by default when the backend is installed." Nada sobre 9070 XT no Windows. CONFERE (C10).
11. https://ollama.com/library/gemma4/tags — tags vision/tools/thinking/audio; e4b-it-q4_K_M 6.6GB; 12b-it-q4_K_M 8.0GB; 12b-it-q8_0 13GB; 12b-it-qat 7.2GB; 26b-a4b-it-qat 16GB; 26b-a4b-it-q4_K_M 18GB; 31b-it-q4_K_M 20GB; 31b-it-qat 19GB. CONFERE (C11, C12).
12. https://ollama.com/library/qwen3.8/tags — so 27b; q4_K_M 18GB, 256K; q8_0 30GB. CONFERE (C12).
13. https://gemma.ai/models/gemma-4/model-card/ — "License: Apache 2.0"; "Function Calling -- Native support for structured tool use, enabling agentic workflows."; "Out-of-the-box support for 35+ languages, pre-trained on 140+ languages". CONFERE (C11). Portugues nao citado nominalmente.
14. https://console.groq.com/docs/your-data — "By default, Groq does not retain customer data for inference requests"; logs de abuso/confiabilidade ate 30 dias; ZDR disponivel a todos; dados nos EUA.
15. https://openrouter.ai/docs/guides/privacy/logging — configuracao de treino separada para modelos free e pagos; tabela: NVIDIA "retained for unknown period / May train"; Liquid "May train"; Google AI Studio "55 days / Does not train".
16. https://aistudio.google.com/docs/function-calling — sem tabela de modelos suportados (busca no texto bruto: zero ocorrencias).
17. https://aistudio.google.com/docs/models/gemini-3.8-flash — "Function calling Supported"; entrada 1.048.576 tokens; saida 65.536; atualizado em setembro de 2026.

Nao abriu: https://aistudio.google.com/docs/models/gemma-4 (so casca da pagina).

## Vereditos

| id | veredito | observacao |
|---|---|---|
| C1 | confirmada | lista e negativas conferem na pagina de precos |
| C2 | confirmada | Yes/No em todos os modelos gratuitos |
| C3 | confirmada | Brasil esta em /docs/available-regions, nao na URL citada; login confirmado por 302 |
| C4 | imprecisa | numeros certos; NAO e ambiguo: sao freeRows (plano Free). Developer = 1K RPM / 500K RPD / 250K TPM |
| C5 | imprecisa | Llama 3.3 70B e 3.1 8B sao "Enterprise / Contact Sales"; fora do Free e do Developer |
| C6 | imprecisa | numeros certos; sao do plano Free. Developer: 300-400 RPM, 200K RPD, 200K-400K ASH, 4M ASD |
| C7 | confirmada | tabela literal |
| C8 | confirmada | recontado por script |
| C9 | confirmada | + exige metodo de pagamento verificado |
| C10 | confirmada | |
| C11 | confirmada | tamanhos vem da pagina de tags do Ollama; "cabe em 16 GB" e inferencia |
| C12 | confirmada | "offload" e inferencia |

## Omissoes relevantes

1. Gemma 4 hospedado na Gemini API e "Free of charge" — https://aistudio.google.com/docs/pricing
2. Gemini 3.8 Flash: "Function calling Supported"; mas Grounding com Google Search "Not available" no free tier dos modelos 3.x/4 — https://aistudio.google.com/docs/models/gemini-3.8-flash e /docs/pricing
3. Groq nao retem dados de inferencia por padrao; ZDR para todos — https://console.groq.com/docs/your-data
4. Cerebras: trial so ativa com metodo de pagamento verificado — https://inference-docs.cerebras.ai/support/rate-limits
5. OpenRouter: provedores NVIDIA e Liquid "May train"; 5 dos 13 modelos :free sao NVIDIA e 1 Liquid; opt-out de treino bloqueia roteamento para eles — https://openrouter.ai/docs/guides/privacy/logging
