# Assinatura Claude ou chave de API como cérebro (pesquisa em 2026-11-19)

## Achados

1. Termos que regem o Claude Code: Consumer Terms para Free, Pro, Max e Ultra; Commercial Terms para Team, Enterprise e API.
   - Fonte: https://code.claude.com/docs/en/legal-and-compliance (sem data)
   - Trecho: "Consumer Terms of Service - for Free, Pro, Max, and Ultra users"
2. O OAuth é exclusivo de quem compra o plano e serve ao "uso comum" do Claude Code e de apps nativos da Anthropic.
   - Mesma fonte. Trecho: "designed to support ordinary use of Claude Code and other native Anthropic applications"
3. Desenvolvedores que constroem produtos, inclusive com o Agent SDK, devem usar chave de API. É proibido oferecer login claude.ai em apps próprios ou rotear requisições pelas credenciais do plano "on behalf of their users".
   - Mesma fonte. Trecho: "including those using the Agent SDK, should use API key authentication through Claude Console"
4. Os limites anunciados de Pro, Max e Ultra pressupõem uso individual comum do Claude Code e do Agent SDK.
   - Mesma fonte. Trecho: "assume ordinary, individual usage of Claude Code and the Agent SDK"
5. É proibido coletar, guardar ou intermediar credenciais ou tokens de sessão do Claude.ai. O login tem de passar pelo fluxo da própria Anthropic.
   - Mesma fonte. Trecho: "developers may not collect, store, or intermediate Claude.ai credentials or session tokens"
6. A Anthropic pode fazer cumprir essas regras sem aviso prévio.
   - Mesma fonte. Trecho: "may do so without prior notice"
7. Artigo de ajuda "Use the Claude Agent SDK with your Claude plan" (atualizado "over 2 weeks ago", segundo o resumo do WebFetch)
   - Atualização de 2026-10-07: Max, Ultra e Team passam a incluir créditos mensais de API, válidos para a API, Managed Agents, Agent SDK e `claude -p` com chave de uma organização do Console vinculada. Quem entra com login do plano continua consumindo os limites da assinatura.
   - Atualização de 2026-06-15: mudanças anunciadas antes foram suspensas. Agent SDK, `claude -p` e apps de terceiros continuam consumindo os limites da assinatura.
   - Os valores em dólar, o rollover e o que acontece quando o crédito acaba ainda não foram confirmados (faltam no resumo da primeira leitura).

   - Texto completo, lido via exa: o corpo do artigo traz SÓ essas duas atualizações. A de 2026-10-07 é a mais nova e não contradiz a de junho: login do plano = limites da assinatura; chave de API da org vinculada = créditos mensais.
8. Créditos mensais de API: Max US$ 100, Ultra US$ 200, Team US$ 20 por assento Standard e US$ 100 por assento Premium (somados, teto de US$ 500). Pro, Free e Enterprise ficam de fora.
   - Fonte: https://support.claude.com/en/articles/17154008-monthly-api-credits-for-max-ultra-and-team-plans ("Updated this week"), confirmada por https://platform.claude.com/docs/en/about-claude/api-credits-for-subscribers (sem data)
   - Trecho: "I'm on a Pro plan. Can I get this credit? No."
9. Sem rollover: o crédito expira no fim de cada ciclo. Trecho: "Doesn't roll over. Unused credits expire at the end of each billing cycle."
10. Quando o crédito acaba e não há crédito comprado nem auto-reload, as requisições PARAM (hard stop) até o próximo ciclo e nada é cobrado no plano. Trecho: "API requests stop until your next monthly credits arrive. Usage is never charged to your Claude plan."
11. Vínculo: em claude.ai > Settings > Billing > API credits > "Link organization". Só uma org do Console por plano, e a troca só pelo suporte. Exige 7 dias no plano. Não precisa de cartão no Console.
   - Divergência de papéis: o help center pede "Owner, Admin, or Billing role"; a doc da plataforma lista "Admin or Billing".
12. Cobertura: API, Managed Agents, Agent SDK, Playground e `claude -p` rodado com chave da org vinculada. Ficam de fora o Claude Code interativo, o extra usage, as nuvens e o linked billing. Trecho: "API credits cover `claude -p` and the Claude Agent SDK when you run them yourself with an API key".
13. O crédito de Agent SDK anunciado em junho não existe. Trecho: "Is this the same as the Agent SDK credits announced in June? No. That credit isn't available."
14. Org vinculada sobe pelo menos ao tier Start (Build se o crédito passar de US$ 200). O uso pago com crédito conta no teto mensal de gasto, que reinicia no dia 1.
15. Artigo "Log in to your Claude account" ("Updated this week"): planos "can only be used by subscribers" e se destinam a "ordinary use of native Anthropic applications ... and Claude Code". Para ferramentas de terceiros, inclusive open source, o caminho preferido é a chave de API. A Anthropic pode, a seu critério, permitir algumas ferramentas de terceiros e cobrar esse uso dos usage credits. Proíbe ferramentas que "misrepresent their identity" ou que "route third-party traffic against subscription limits".

16. `claude setup-token` gera um token OAuth de UM ANO para "CI pipelines, scripts". Ele autentica na assinatura (exige plano Pro, Max, Ultra, Team ou Enterprise) e entra em CLAUDE_CODE_OAUTH_TOKEN. Só faz requisições de modelo, e o modo `--bare` não o lê.
   - Fonte: https://code.claude.com/docs/en/authentication (sem data)
   - Trecho: "For CI pipelines, scripts, or other environments where interactive browser login isn't available, generate a one-year OAuth token"
17. Precedência de credenciais: com ANTHROPIC_API_KEY definida, o modo `-p` SEMPRE usa a chave, ou seja, cobra na API em vez da assinatura. Trecho: "In non-interactive mode (`-p`), the key is always used when present."
18. A visão geral do Agent SDK diz que, salvo aprovação prévia, desenvolvedores terceiros não podem oferecer login claude.ai nem os limites do plano em seus produtos. Também diz que o uso do SDK é regido pelos Commercial Terms.
   - Fonte: https://code.claude.com/docs/en/agent-sdk/overview (sem data)
   - Trecho: "Anthropic does not allow third party developers to offer claude.ai login or rate limits for their products"
   - Tensão: legal-and-compliance põe Pro, Max e Ultra sob os Consumer Terms, mas o overview do SDK põe o SDK sob os Commercial Terms.

19. Consumer Terms (vigência 2025-10-08, sem versão mais nova no site), seção 3: é proibido acessar os Serviços "through automated or non-human means, whether through a bot, script", salvo via chave de API da Anthropic ou "where we otherwise explicitly permit it". A seção 2 proíbe compartilhar credenciais e disponibilizar a conta a terceiros. A seção 12 permite suspender sem aviso.
   - Fonte: https://www.anthropic.com/legal/consumer-terms
20. API via Console: é pré-paga ("Buy credits"). Sem crédito, a API para. O auto-reload é opcional e se liga ou desliga na página Billing. O crédito comprado expira em 1 ano e não é reembolsável. O artigo não informa compra mínima.
   - Fonte: https://support.claude.com/en/articles/8977456-how-do-i-pay-for-my-claude-api-usage ("Updated this week")
   - Trecho: "If you run out of credits, you can no longer call the API or use the playground until you add more."
21. Limite de gasto: cada tier tem um teto mensal (Start US$ 500, Build US$ 1.000, Scale US$ 200.000) e o usuário pode fixar um limite menor em platform.claude.com/settings/spend-limits. Ao atingi-lo, as requisições retornam erro HTTP 400 até o mês seguinte, ou seja, há teto rígido. Existem limites por workspace, mas o do workspace default pode não barrar todo uso.
   - Fonte: https://platform.claude.com/docs/en/api/rate-limits (sem data)
   - Trecho: "You can also set your own spend limit below your tier's cap to control costs"
   - Organizações novas podem começar no tier "Evaluation", com limites menores.

22. Artigo "Use Claude Code with your Pro, Max, or Ultra plan" ("over 2 weeks ago"): com ANTHROPIC_API_KEY definida, o Claude Code passa a cobrar pela API em vez de usar a assinatura. Os limites (janela de 5 h e semanal) são compartilhados entre Claude e Claude Code.
23. Doc headless: o modo `--bare` (recomendado para scripts, e que vai virar o padrão do `-p`) não lê OAuth e exige ANTHROPIC_API_KEY. Trecho: "bare mode doesn't use your subscription login". Também: "`--bare` ... will become the default for `-p` in a future release." Risco para o plano: um script que dependa do login da assinatura pode quebrar quando essa mudança chegar.
24. Página claude.com/pricing (sem data): Pro US$ 20/mês (US$ 17 no plano anual), Max US$ 100, Ultra US$ 200. O Max traz "$100 a month in API credits" e o Ultra, "$200 a month in API credits". A leitura pode ter omitido variantes do Max.
25. Preços da API (https://platform.claude.com/docs/en/about-claude/pricing, sem data), por milhão de tokens: Haiku 5.5 a US$ 0,10 de entrada e 0,50 de saída (prompts até 100 mil tokens); Sonnet 5.5 a 2 e 10; Opus 5.5 a 4 e 20. A Batch API dá 50% de desconto.

## Tabela de opcoes

| Cenário | Classificação | Frase que governa |
|---|---|---|
| (1) `claude -p` em scripts ou agendador próprios, logado na assinatura | PERMITIDO, com ressalva de "uso individual comum" | Artigo 15036540 (2026-10-07): "when you're signed in with your Claude plan, the Claude Agent SDK and `claude -p` still draw from your subscription limits"; legal: "assume ordinary, individual usage of Claude Code and the Agent SDK" |
| (2) Agent SDK autenticado pela assinatura num programa pessoal | AMBÍGUO, tolerado na prática | O artigo 15036540 aceita o uso com login do plano. Mas legal diz que desenvolvedores "including those using the Agent SDK, should use API key authentication", e o overview do SDK o põe sob os Commercial Terms |
| (3a) Token do `claude setup-token` em CLAUDE_CODE_OAUTH_TOKEN, consumido pelo `claude -p` ou pelo SDK | PERMITIDO (documentado para scripts) | authentication: "For CI pipelines, scripts ... generate a one-year OAuth token"; "authenticates with your Claude subscription" |
| (3b) O mesmo token usado pelo próprio programa direto contra a API, sem o binário do Claude Code | PROIBIDO | login: "third-party tools that misrepresent their identity to Anthropic's servers ... is prohibited"; legal: "may not collect, store, or intermediate Claude.ai credentials or session tokens" |

| Rota de custo zero | Para quem | Comportamento ao esgotar |
|---|---|---|
| Login da assinatura via `claude -p` ou SDK | Pro, Max, Ultra | Esgota a janela de 5 h ou a semanal, compartilhadas com o chat. Extra usage só se o usuário ativar |
| Créditos mensais de API na org vinculada | Max (US$ 100), Ultra (US$ 200) | Sem crédito comprado nem auto-reload, a API para até o próximo ciclo. Não precisa de cartão |
| API pré-paga | Qualquer conta, inclusive Pro | Sem crédito, para. Auto-reload opcional, limite de gasto configurável |

## Nao verificado
- Valor mínimo de compra de crédito no Console: nenhuma fonte oficial informa. Há relatos secundários de US$ 5 (issue de terceiros), sem confirmação.
- Crédito grátis para contas novas da API em 2026: nenhuma página oficial menciona. As páginas lidas mandam comprar crédito antes de usar (o que aponta para ausência), mas não há negação explícita.
- O "previously-announced change" de junho de 2026 sobre o Agent SDK: o conteúdo original não foi lido. O artigo 17154008 só diz que aquele crédito "isn't available".
- Se o Max tem variantes (5x/20x) com preços diferentes: a leitura da página de preços mostrou só US$ 100.
- Data exata de atualização dos artigos do help center: só "Updated this week" ou "over 2 weeks ago".
- Divergência de papéis no Console para vincular créditos (Owner/Admin/Billing x Admin/Billing).

## Fontes
- https://code.claude.com/docs/en/authentication
- https://code.claude.com/docs/en/agent-sdk/overview
- https://code.claude.com/docs/en/headless
- https://www.anthropic.com/legal/consumer-terms
- https://support.claude.com/en/articles/13189465-logging-in-to-your-claude-account
- https://support.claude.com/en/articles/17154008-monthly-api-credits-for-max-ultra-and-team-plans
- https://platform.claude.com/docs/en/about-claude/api-credits-for-subscribers
- https://support.claude.com/en/articles/8977456-how-do-i-pay-for-my-claude-api-usage
- https://support.claude.com/en/articles/8114531-i-created-a-claude-console-organization-how-do-i-start-using-the-claude-api
- https://support.claude.com/en/articles/11145838-use-claude-code-with-your-pro-or-max-plan
- https://platform.claude.com/docs/en/api/rate-limits
- https://platform.claude.com/docs/en/about-claude/pricing
- https://claude.com/pricing
- https://code.claude.com/docs/en/legal-and-compliance
- https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan
