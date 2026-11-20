# Verificação 1 — assinatura Claude (lente: leitura literal do texto que governa) — 2026-11-19

## Páginas abertas e lidas (texto integral via exa fetch)

1. support.claude.com/en/articles/15036540 (Agent SDK com o plano) — "Updated over 2 weeks ago". Corpo traz SÓ duas atualizações: 2026-10-07 e 2026-06-15. Texto confere com o trecho de C1.
   - Detalhe literal: a de 2026-06-15 diz "Agent SDK, claude -p, and third-party app usage still draw from your subscription limits". A de 2026-10-07 repete só "Agent SDK and claude -p" (não menciona mais apps de terceiros).
2. code.claude.com/docs/en/legal-and-compliance — lida inteira.
   - "Advertised usage limits for Pro, Max, and Ultra plans assume ordinary, individual usage of Claude Code and the Agent SDK." (confere)
   - OAuth "intended exclusively for purchasers of Claude Free, Pro, Max, Ultra, Team, and Enterprise ... designed to support ordinary use of Claude Code and other native Anthropic applications".
   - "Developers building products or services ... including those using the Agent SDK, should use API key authentication" — sujeito da frase = desenvolvedores de produtos/serviços; proibição dura = "third-party developers ... on behalf of their users".
   - "developers may not collect, store, or intermediate Claude.ai credentials or session tokens" — sujeito = developers.
   - "Nor does it prevent an end user from signing in to the unmodified Claude Code binary with their own Claude subscription".
   - "may do so without prior notice" (confere).
3. support.claude.com/en/articles/13189465 (login) — "Updated this week". Lida inteira.
   - "Use of third-party tools that misrepresent their identity to Anthropic's servers, attempt to route third-party traffic against subscription limits ... is prohibited" (confere C5).
   - Caminho "preferred" para ferramentas de terceiros = chave de API ou linked billing. Anthropic "may at its discretion allow paid subscribers who have enabled usage credits to use certain third-party tools" e pode cobrar de usage credits.
   - Seção Developers: "building a product, application, or tool for others" -> API key.

4. code.claude.com/docs/en/authentication — lida (exa truncou em 25k; WebFetch devolveu a página inteira em markdown).
   - "generate a one-year OAuth token with `claude setup-token`" (confere). "This token authenticates with your Claude subscription and requires a Pro, Max, Ultra, Team, or Enterprise plan. It can only make model requests". "Bare mode does not read CLAUDE_CODE_OAUTH_TOKEN" (confere).
   - "It does not save the token anywhere; copy it and set it as the CLAUDE_CODE_OAUTH_TOKEN environment variable".
   - Precedência: 1 cloud provider, 2 ANTHROPIC_AUTH_TOKEN, 3 ANTHROPIC_API_KEY ("In non-interactive mode (-p), the key is always used when present"), 4 apiKeyHelper, 5 CLAUDE_CODE_OAUTH_TOKEN, 6 perfis, 7 /login. Logo "sempre" vale abaixo de cloud provider/AUTH_TOKEN/gateway.
   - ACHADO NOVO: o login de /login EXPIRA ("Your login expires in 3 days · run /login to renew"; "Renewing early matters most for sessions that run unattended"). Sem outra credencial: "Login reached its time limit" / "Login expired". Duração não informada nesta página.
   - A página NÃO diz que o token possa ser usado fora do Claude Code; só descreve o uso via variável lida pelo Claude Code.
5. code.claude.com/docs/en/headless — lida (trechos). "Set ANTHROPIC_API_KEY before running it, because bare mode doesn't use your subscription login"; "In bare mode, Claude Code never reads OAuth credentials or the system keychain"; "--bare is the recommended mode for scripted and SDK calls, and will become the default for -p in a future release" (confere C12).
6. support 17154008 (créditos mensais) — "Updated this week". Lida inteira. Max $100, Ultra $200, Team $20/$100 por assento (teto $500). "Free, Pro, and Enterprise plans aren't eligible." Não é automático: precisa "claim" (vincular org) e aceitar "Supplemental Credit Terms". "No payment method needed". 7 dias. "You can link only one Console organization ... To change it later, contact support." Papel no Console: Owner, Admin ou Billing.
   - FAQ claude -p: cobre quando "you run them yourself with an API key from your linked Claude Console organization". EXCEÇÃO: "Runs started by the Claude Code GitHub Action, an IDE extension or the Claude desktop app count as Claude Code usage, so API credits don't cover them, even with -p."
   - Não cobre: Claude Code interativo, extra usage, nuvens, linked billing.
7. platform.claude.com/docs/en/about-claude/api-credits-for-subscribers — lida inteira. "API requests stop until your next monthly API credits arrive. Usage is never charged to your Claude plan." Papel: Admin ou Billing (diverge do help center). "Auto-reload is based only on your purchased balance. It reloads when that balance reaches your threshold, even if included credits remain." Uso pago com crédito conta no teto mensal de gasto. Tabela diz "Claude Code: No" sem distinguir -p (o help center distingue).
8. code.claude.com/docs/en/agent-sdk/overview — lida inteira. Nota: "Unless previously approved, Anthropic does not allow third party developers to offer claude.ai login or rate limits for their products, including agents built on the Claude Agent SDK." Licença: "Use of the Claude Agent SDK is governed by Anthropic's Commercial Terms of Service, including when you use it to power products and services that you make available to your own customers and end users".
9. support 8977456 (pagar API) — "Updated this week". Lida inteira. Pré-pago; "If you run out of credits, you can no longer call the API or use the playground until you add more."; auto-reload opcional (liga/desliga na Billing); "Credits expire one year from the purchase date ... All credit purchases are non-refundable." Exceção: organizações com faturamento mensal (via Sales) pagam em atraso — não é o caso de pessoa física.
   - Detalhe: auto-reload ligado com saldo abaixo do mínimo cobra na hora ("Turn on and purchase").

10. anthropic.com/legal/consumer-terms — lida inteira (exa) + conferida ao vivo (WebFetch): "Effective Oct 8, 2025". 
   - §3 item 7 literal: "Except when you are accessing our Services via an Anthropic API Key or where we otherwise explicitly permit it, to access the Services through automated or non-human means, whether through a bot, script, or otherwise." (confere)
   - §2: "You may not share your Account login information, Anthropic API key, or Account credentials with anyone else. You also may not make your Account available to anyone else."
   - §3 item 2: proíbe desenvolver produtos concorrentes ou revender.
   - §12 Supplemental terms: "guidelines, rules, or supplemental terms that may be posted on the Services ... If these Terms conflict with Supplemental Terms, the Supplemental Terms will govern". É este o gancho textual que liga as páginas de ajuda/docs ao contrato — os Termos NÃO dizem em lugar nenhum que a doc do claude -p é a "permissão explícita" do item 7; isso é inferência do pesquisador (razoável, mas inferência).
   - §12 Termination: suspensão "at any time without notice to you if we believe that you have breached these Terms"; por violação, sem reembolso.
   - Cabeçalho: Commercial Terms regem "any Anthropic API key, the Anthropic Console".
11. platform.claude.com/docs/en/api/rate-limits — lida inteira. Start $500 / Build $1.000 / Scale $200.000. "You can also set your own spend limit below your tier's cap to control costs". "When usage reaches a spend limit you set, requests return HTTP 400 with error type invalid_request_error ... states when access resumes. Raise or remove the limit to restore access sooner." (confere C11). Teto do TIER devolve 429 (não 400). Workspace Claude Code: pode devolver 429 com retry-after. Tier Evaluation: orgs novas podem começar nele, com limites abaixo; a tabela de spend cap só lista Start/Build/Scale.
12. support 11145838 (Claude Code com Pro/Max/Ultra) — "Updated over 2 weeks ago". Lida inteira. "If you have an ANTHROPIC_API_KEY environment variable set ... Claude Code will use this API key ... resulting in API usage charges rather than using your subscription's included usage." Limites: Pro e Max = sessão de 5 h + semanal; Ultra = semanal (contas verificadas sem limite de 5 h); limite semanal separado p/ Fable em Max/Ultra; "shared across Claude and Claude Code". "Usage credits" (uso extra) é opt-in: "Decline the API credit option".
13. code.claude.com/docs/en/agent-sdk/quickstart — lida inteira. Só documenta ANTHROPIC_API_KEY e nuvens; repete a nota "Unless previously approved, Anthropic does not allow third party developers to offer claude.ai login or rate limits for their products". Não documenta login do plano para o SDK (mas authentication cita "Agent SDK logins" com conta claude.ai, e o SDK "runs the Claude Code binary").

## Buscas
- WebSearch (domínios oficiais): nenhuma página de nov/2026 que substitua o artigo 15036540. O artigo continua sendo o estado vigente.
- "Supplemental Credit Terms": existem anthropic.com/legal/credit-terms e /consumer-credit-terms e /promotion-credit-terms — não lidas até aqui.

14. support 12429409 (usage credits dos planos pagos) — "Updated over a week ago". Lida inteira. Uso extra é opt-in em Settings > Usage; habilitado, ao esgotar o limite as requisições passam a "pay-as-you-go ... at standard API pricing" até o teto mensal ou o saldo acabar com auto-reload desligado. Vale para Claude e Claude Code.
- code.claude.com/docs/en/errors: NÃO lida (640 mil caracteres; só a tabela inicial). Duração do login de /login continua desconhecida.

## Vereditos (lente: leitura literal; quem o texto obriga)

| ID | Veredito | Observação |
|---|---|---|
| C1 | confirmada | Texto literal confere; é a atualização mais nova; nenhuma página oficial posterior achada. "Consome limites" é regra de cobrança, não licença irrestrita. |
| C2 | confirmada | Frases literais conferem. "ordinary" não é definido em nenhuma página. |
| C3 | imprecisa | Leitura estreita demais: "should" + sujeito "developers building products or services"; proibição dura só para oferecer a terceiros. A própria página legal põe o Agent SDK no "ordinary, individual usage" do plano. Tensão real: overview diz Commercial Terms; quickstart só documenta chave de API. |
| C4 | confirmada | Um ano, assinatura, CI/scripts, variável, bare não lê: tudo literal. Uso pelo SDK é inferência (SDK executa o binário). |
| C5 | confirmada | Frase literal confere. Quem obriga o assinante: artigo de login + Consumer Terms §3.7. A frase "collect, store, or intermediate" da página legal obriga desenvolvedores, não o dono do token. |
| C6 | imprecisa | Primeira metade literal. Segunda metade é inferência: nenhum texto diz que a doc do -p é a "permissão explícita". |
| C7 | confirmada | Team também recebe; exige vincular org; -p iniciado por GitHub Action, IDE ou desktop não é coberto. |
| C8 | confirmada | Parada rígida só sem crédito comprado e sem auto-reload. |
| C9 | confirmada | Divergência de papéis entre help center e doc da plataforma. |
| C10 | confirmada | Exceção: orgs faturadas via vendas. |
| C11 | confirmada | 400 = limite próprio; teto do tier = 429. Tier Evaluation possível. |
| C12 | confirmada | "Sempre" abaixo de nuvem/AUTH_TOKEN/gateway na precedência. |

## Omissões relevantes
1. Login de /login expira e precisa ser renovado; execução não assistida falha (authentication, "Renew an expiring login"). Duração não informada.
2. Usage credits do plano são opt-in; e a Anthropic pode cobrar ferramentas de terceiros dos usage credits em vez dos limites (12429409 + 13189465).
3. Consumer Terms §12: suspensão sem aviso se a Anthropic "acreditar" em violação, sem reembolso.
4. Só a chave de API é isenta, por texto expresso, da vedação a acesso automatizado (§3.7); ela cai nos Commercial Terms.
5. Auto-reload do Console dispara pelo saldo comprado "even if included credits remain" (api-credits-for-subscribers).

## Não verificado
- Duração do login de /login; texto dos Supplemental Credit Terms; Commercial Terms (não lidos).
