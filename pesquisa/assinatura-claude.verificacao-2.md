# Verificação 2 (lente: recência e superação) — 2026-11-19

Notas de trabalho, escritas durante a verificação. Só conta como evidência o que foi lido na página oficial hoje.

## Páginas abertas (rodada 1, via exa fetch, texto integral)

1. support.claude.com/en/articles/15036540 (Agent SDK com plano) — "Updated over 2 weeks ago". Corpo tem SÓ duas atualizações: 2026-10-07 e 2026-06-15. Trecho de C1 lido literalmente.
2. code.claude.com/docs/en/legal-and-compliance — sem data. Trechos de C2 e C3 lidos. Novidade: parágrafo que diz que nada impede o usuário final de entrar no binário NÃO MODIFICADO do Claude Code com a própria assinatura. OAuth lista também Free, Team e Enterprise.
3. support.claude.com/en/articles/13189465 (login) — "Updated this week". Trecho de C5 lido. Atenção: terceiros podem ser permitidos "at its discretion" para quem ativou usage credits, com cobrança em usage credits.
4. support.claude.com/en/articles/17154008 (créditos mensais) — "Updated this week". Max $100, Ultra $200, Team $20/$100 por assento (teto $500). Free, Pro, Enterprise fora. 7 dias. Sem cartão. Uma org por plano.
   - FAQ `claude -p`: coberto com chave da org vinculada; runs do GitHub Action, extensão de IDE ou app desktop contam como Claude Code e NÃO são cobertos, mesmo com -p.
   - Papel no Console: Owner, Admin ou Billing.
5. platform.claude.com/docs/en/about-claude/api-credits-for-subscribers — sem data. Hard stop confirmado. Papel no Console: Admin ou Billing (diverge do help center). Tabela diz "Claude Code: No" sem a ressalva do -p.
   - Auto-reload dispara pelo saldo COMPRADO, mesmo com crédito incluído sobrando.
   - Google Play: crédito de $200 no upgrade pode chegar só na renovação.
6. support.claude.com/en/articles/8977456 (pagamento API) — "Updated this week". Pré-pago, para sem crédito, auto-reload opcional, expira em 1 ano, sem reembolso. Ressalva: requisição interrompida pelo cliente ainda é cobrada; orgs com faturamento mensal existem.

## Páginas abertas (rodada 2)

7. code.claude.com/docs/en/authentication (exa + WebFetch do .md com offset, texto bruto) — sem data. Lido literalmente: "generate a one-year OAuth token with `claude setup-token`"; "authenticates with your Claude subscription and requires a Pro, Max, Ultra, Team, or Enterprise plan"; "can only make model requests"; "Bare mode does not read CLAUDE_CODE_OAUTH_TOKEN"; "In non-interactive mode (-p), the key is always used when present".
   - Extra: o login feito por /login EXPIRA ("Your login expires in 3 days · run /login to renew"; sessões desassistidas param). Precedência: API key (3) > apiKeyHelper (4) > CLAUDE_CODE_OAUTH_TOKEN (5) > /login (7).
8. code.claude.com/docs/en/headless — sem data. Lido: "bare mode doesn't use your subscription login"; "--bare is the recommended mode for scripted and SDK calls, and will become the default for -p in a future release". Cita v2.1.286.
9. anthropic.com/legal/consumer-terms — "Effective Oct 8, 2025" (versão vigente exibida hoje). Seção 3, item 7 lido literalmente. Seção 12: suspensão/encerramento "at any time without notice" em caso de violação, sem reembolso.
10. platform.claude.com/docs/en/api/rate-limits — sem data. Start $500, Build $1.000, Scale $200.000. Limite próprio: HTTP 400 invalid_request_error, mensagem "states when access resumes". Teto do TIER devolve HTTP 429 (não 400) até 00:00 UTC do dia 1. Workspace do Claude Code pode devolver 429. Limite no workspace default pode não barrar Console/Managed Agents/Claude Code; o limite da organização vale para tudo. Orgs novas podem começar no tier Evaluation.
11. code.claude.com/docs/en/agent-sdk/overview — sem data. Nota: "Unless previously approved, Anthropic does not allow third party developers to offer claude.ai login or rate limits for their products". Licença: SDK "governed by Anthropic's Commercial Terms of Service".
12. claude.com/pricing — sem data. Pro $17 (anual, $200 adiantado) ou $20 mensal; Max $100 (5x, sem variantes); Ultra $200 (10x semanal, sem limite de 5 h p/ contas verificadas). Créditos de API: Max $100, Ultra $200, Team até $500, Pro "No". Fable: no Pro só via usage credits; no Max/Ultra até 50% do limite semanal. Preços sem imposto.

Busca (WebSearch) por mudança em novembro/2026 sobre SDK/claude -p: nada oficial mais novo que 2026-10-07. Resultados secundários são de maio/junho (mudança anunciada e depois pausada) — superados pelo artigo 15036540 lido hoje.

## Páginas abertas (rodada 3)

13. support.claude.com/en/articles/11145838 (Claude Code com Pro/Max/Ultra) — "Updated over 2 weeks ago". ANTHROPIC_API_KEY definida = cobrança na API. Limites compartilhados. Créditos mensais de API não servem no Claude Code nem nos apps.
14. code.claude.com/docs/en/agent-sdk/quickstart — sem data. Só documenta chave de API (e nuvens). Repete a nota sobre terceiros não oferecerem login claude.ai.
15. anthropic.com/news/2026-usage-policy-update — publicado 2026-10-08, vigência 2026-11-12. Nada sobre assinatura x API; sem impacto nas afirmações.
16. anthropic.com/legal — abriu, mas o texto extraído não trouxe a lista de documentos com datas. A data dos Consumer Terms veio da própria página dos termos (Oct 8, 2025).
17. support.claude.com/en/articles/12429409 (usage credits dos planos pagos) — "Updated over a week ago" (lido via trechos da página no exa search). Usage credits são opt-in (toggle em Settings > Usage), pré-pagos, com limite mensal; auto-reload opcional. Compras a partir de 2026-12-07 expiram em 12 meses.

Releitura ao vivo (WebFetch) de 15036540 e 17154008: mesmas datas, valores e frases da leitura via exa. Nenhuma divergência.

## Conflitos e superações encontrados
- Cobertura da imprensa de maio/junho de 2026 (orçamento separado para uso programático a partir de 15/06) está SUPERADA: o artigo 15036540 diz que a mudança foi pausada (15/06) e reafirma em 07/10 que login do plano = limites da assinatura.
- Junho dizia que "third-party app usage" consome a assinatura; o artigo de login (atualizado esta semana) diz que ferramentas de terceiros podem ser cobradas de usage credits, a critério da Anthropic. A atualização de 07/10 não repete "third-party app".
- Papel no Console para vincular: help center (Owner, Admin ou Billing) x doc da plataforma (Admin ou Billing).
- Doc da plataforma lista "Claude Code: No" na cobertura; o help center esclarece que `claude -p` com chave da org vinculada é coberto (faturado como Agent SDK).

## Veredictos finais
C1 confirmada | C2 confirmada | C3 imprecisa | C4 confirmada | C5 confirmada | C6 imprecisa | C7 confirmada | C8 confirmada | C9 confirmada | C10 confirmada | C11 confirmada | C12 confirmada

## Omissões relevantes
1. Pro não inclui Fable no limite do plano (só via usage credits pagos); Max/Ultra incluem até 50% do limite semanal — claude.com/pricing
2. `-p` iniciado por GitHub Action, extensão de IDE ou app desktop conta como Claude Code: créditos mensais de API não cobrem — artigo 17154008
3. Auto-reload dispara pelo saldo comprado mesmo com crédito incluído sobrando — platform api-credits-for-subscribers
4. Login de /login expira e sessões desassistidas param; para agendador, token de 1 ano e renovação anual — code.claude.com authentication
5. Usage credits do plano são opt-in, pré-pagos e com limite mensal; desligados, estourar o limite apenas bloqueia até o reset — artigo 12429409

## Veredictos parciais (rodada 2)
- C3: fatos conferem, mas a frase do legal mira "Developers building products or services"; a mesma página pressupõe uso individual do Agent SDK nos limites do plano. Imprecisa por omitir o qualificador.
- C4 confirmada. C5 confirmada. C11 confirmada (com ressalvas). C12 confirmada.
- C6: 1a frase confirmada; 2a frase é inferência do pesquisador, sem texto oficial que a diga.

## Veredictos parciais
- C1 confirmada (texto literal lido).
- C2 confirmada.
- C7 confirmada (Team também recebe; ressalva GitHub Action/IDE/desktop).
- C8 confirmada.
- C9 confirmada.
- C10 confirmada.
