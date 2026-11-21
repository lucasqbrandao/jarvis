# Fatia C — a pasta da empresa (C:/Users/Pichau/projetos/empresa)

Estudo só de leitura, feito em 21/11/2026. Legenda: **[obs]** = vi no arquivo; **[inf]** = deduzi; **[n/e]** = não encontrei.
Caminhos curtos são relativos a `C:/Users/Pichau/projetos/empresa/`.

## O que procurei

- O que o Maestro faz hoje, em comandos e ferramentas.
- Onde a empresa supõe que o Maestro é um terminal do Maestri rodando Claude Code.
- As regras que valem para quem sentar na cadeira do Maestro.
- Volumes (delegações, tamanho de handoff, agentes ao mesmo tempo, piso de memória).
- Dores do fundador com o Maestri nos registros.

## O que achei

### Parte 1 — O que o Maestro faz hoje

1. **[obs] O Maestro é a única porta entre o fundador e a empresa.** `papeis/maestro.md:9`: "Ser a única interface entre o fundador e a empresa." Fala só com fundador, PMO, Produto, CTO e Operações e Finanças, "por `maestri recruit` e `maestri ask`" (`papeis/maestro.md:13`).
2. **[obs] Ferramentas declaradas do Maestro** (`papeis/maestro.md:35-39`):
   - CLI do Maestri, `scripts/capacidade.mjs` e git.
   - Merge e push assinados (`git`, `gh`) e leitura da Vercel para seguir o deploy.
   - Supabase: `list_migrations` e `apply_migration` em produção, só com rollback ensaiado e revisão.
   - Aviso ao fundador: "notificação no celular (Remote Control) e o canal do Telegram do Plantão (fase 2)".
   - Skills de fechamento: `finishing-a-development-branch`, `verification-before-completion`, `receiving-code-review`.
3. **[obs] Verbos do Maestri que o Maestro usa** (recolhidos dos scripts e registros):
   - `maestri recruit "<Nome>" --preset ... --role ... --command ... --dir ...` (`maestri/recrutar.sh:71`).
   - `maestri recruit --replace` para trocar um terminal no lugar (`registro/decisoes/2026-11-19-sede-005-negacao-sessao-maestro.md:108`).
   - `maestri ask`, `maestri check` (`maestri/esperar-prompt.sh:14`), `maestri list`, `maestri dismiss` (`maestri/montagem.md:271`).
   - `maestri role list/show/create/assign/delete` (`maestri/recrutar.sh:69`; `maestri/montagem.md:258-259, 272`).
   - `maestri preset list/show/set/create` (`maestri/aplicar-presets.sh:24-35`).
   - `maestri connect` para responder pedido de permissão de outro agente (`registro/decisoes/2026-11-06-maestro-aprova-permissoes.md:26`).
   - `maestri ask --raw` com a opção "No" para negar pedidos de permissão (`maestri/montagem.md:290`).
4. **[obs] Scripts que só o Maestro (ou quem tem Maestro Mode) roda:**
   - `maestri/recrutar.sh` — "Só roda dentro de um terminal do Maestri com Maestro Mode" (`maestri/recrutar.sh:5`).
   - `maestri/aplicar-presets.sh` — mesma frase (`maestri/aplicar-presets.sh:3`).
   - `maestri/esperar-prompt.sh` — lê a tela do recruta por `maestri check` (`maestri/esperar-prompt.sh:2-3`).
5. **[inf] Decisão x execução.** Pelo texto de `alcadas.md:10` e `papeis/maestro.md:17`:
   - **Decisões:** prioridades por produto; aprovar merge/push/deploy/migração; criar e dispensar agentes; mudar presets; instalar ferramenta gratuita; marcar tarefa como "Pesada" (`papeis/maestro.md:27`, "só o Maestro marca"); conceder permissão a outro agente; decidir parar ou escalar após duas correções (`papeis/maestro.md:49`); o que vai ao fundador.
   - **Execuções:** rodar `recrutar.sh`/`capacidade.mjs`; `maestri ask/check/dismiss/connect`; `git merge`, `git push`, `gh pr merge`; `apply_migration`; acompanhar a Vercel; apagar arquivos temporários; registrar decisões em `registro/`; mandar notificação.
   - O próprio registro mostra o Maestro executando: ele rodou os 16 casos de teste do preset na própria sessão e apagou um arquivo criado (`registro/decisoes/2026-11-19-sede-005-negacao-sessao-maestro.md:7,17`).

### Parte 2 — Onde a empresa supõe que o Maestro é um terminal do Maestri com Claude Code

6. **[obs] O preset do Maestro é uma linha de comando do Claude Code com Maestro Mode.** `maestri/presets.json:2-5`: `"nome_maestri": "Empresa · Maestro"`, `"comando": "claude --permission-mode auto --allowedTools \"Bash(maestri:*)\" \"Bash(git:*)\" \"mcp__claude_ai_Supabase__*\" \"mcp__claude_ai_Vercel__*\" Workflow --disallowedTools ... Agent ... PowerShell ..."`, `"maestro_mode": true`. O manifesto liga o papel a esse preset: `"preset": "maestro"`, `"fornecedor": "claude"`, `"modelo": "opus"`, `"workflow": true` (`manifesto.json:128-140`).
   - Toda a proteção do Maestro (deny de `.env`, de credenciais, de npm, de `scripts/produto*`, de `hashes-aprovados.json`) mora nessas flags. Um programa de fora não herda nada disso.
7. **[obs] Recrutar exige Maestro Mode, que vem do preset.** `maestri/recrutar.sh:64-65`: "Sem --preset o terminal nasce sem Maestro Mode e quem delega não recruta (06/11/2026)." E `maestri/recrutar.sh:5`: "Só roda dentro de um terminal do Maestri com Maestro Mode."
8. **[obs] A volta dos diretores é por `maestri ask` ao nome de quem recrutou.** `registro/decisoes/2026-11-18-revisor-entrega-por-ask.md:12-13`: "Ele entrega o veredito por maestri ask a quem o recrutou". O agente da Maestro (`~/.claude/agents/empresa-maestro.md:8`) diz "Fale com eles só por maestri ask." `AGENTS.md:25-26`: "Observações ... vão no relatório por ask a quem acionou, e o Maestro as registra no log."
   - [inf] Se o Maestro não for um terminal do canvas, os diretores não têm a quem mandar `ask`. Isso quebra a volta de status, bloqueios e pareceres.
9. **[obs] Aprovar permissão de outro agente é feito pelo canvas.** `registro/decisoes/2026-11-06-maestro-aprova-permissoes.md:26`: "o Maestro conecta-se ao terminal do recruta pelo canvas (`maestri connect`) e envia a resposta". Diretores e tech leads não têm esse poder (`alcadas.md:34-35`).
   - [obs] Limite antigo registrado: aprovar por outro agente foi barrado pelo próprio Claude Code em 26/10 ("Auto-Mode Bypass"); negar funciona com `maestri ask --raw` e a opção "No" (`maestri/montagem.md:288-293`). [inf] Não achei registro de que o `maestri connect` venceu essa barreira depois.
10. **[obs] O script de capacidade lê memória e processos da máquina, e as cotas são digitadas à mão.**
    - Memória: `os.freemem()`, mediana de 5 leituras (`scripts/capacidade.mjs:150,159-163`).
    - Processos: conta `claude.exe`, `codex*` e `agy.exe` pelo `tasklist` (`scripts/capacidade.mjs:172-177`).
    - Cotas: frações "lida em `/usage` ou nos anéis do Maestri ... até a CLI do Maestri expor esse número" (`papeis/maestro.md:27`).
    - [inf] O `capacidade.mjs` é Node puro e roda fora do Maestri. Quem quebra é o `recrutar.sh`, que chama `maestri recruit`. E a leitura de `/usage` é um comando de dentro do Claude Code.
11. **[obs] O escritório visual (ponte) depende de variável e pastas do Maestri.**
    - A ponte só lê se `MAESTRI_WORKSPACE_ID` herdado for igual ao do `config.json` (`escritorio/ponte/leitura.mjs:18-27`).
    - Lê `~/.maestri/workspaces/<id>/workspace.json` e `<raiz>/.maestri/roles/<uuid>/role.json` (`escritorio/ponte/leitura.mjs:58,76`).
    - O hook do Claude só envia eventos "de sessões em <raiz>/.maestri/roles/<uuid>" e reconhece conversas pelo padrão `maestri ask "<nome>"` no Bash (`escritorio/hooks/claude-hook.mjs:3-4,17,20`).
    - [inf] Um Maestro fora do Claude Code não dispara hook. Ele some do escritório, e as setas de conversa dele também.
12. **[obs] A regra do task-observer separa o Maestro dos recrutas.** `AGENTS.md:22-24`: "Recrutas da sede (todo papel, menos o Maestro) não rodam o protocolo de início do task-observer e não leem `~/.claude`". Quem registra as observações no log é o Maestro (`registro/decisoes/2026-11-18-recrutas-sem-task-observer.md:16`).
    - [inf] Hoje o Maestro herda o hook de início de sessão e o `~/.claude/CLAUDE.md` do fundador. Um Jarvis sem terminal não teria esse protocolo; quem passaria a escrever o log de observações fica em aberto.
13. **[obs] A prova de preset é a linha de comando do processo.** `registro/decisoes/2026-11-19-sede-005-negacao-sessao-maestro.md:79-80`: "A prova de preset passa a ser a linha de comando do processo ... Vale para todo papel". Os scripts de conferência procuram processos `claude` com `--permission-mode` (`...:62-63, 90-91`).
    - [inf] Esse método não se aplica a um Maestro que não seja um processo `claude`.
14. **[obs] Não há trava técnica na hierarquia.** `registro/decisoes/2026-10-30-hierarquia.md:30-32`: "o Maestri deixa qualquer recruta conectado falar com outro. A regra vale pelo texto dos papéis e pelo hábito de cada um recrutar só os próprios subordinados (assim a conexão no Maestri já segue a hierarquia)."
    - [inf] Como a conexão nasce de quem recrutou, os diretores ficam conectados ao terminal que os recrutou. Se o Jarvis não recrutar pelo canvas, alguém precisa recrutar os diretores e ser o "pai" deles.
15. **[obs] Os briefs mandam a resposta para um nome fixo de terminal: "Empresa · Maestro".** `estado/tarefa-sede-005-passo1-arranque.md:37-38`: "um aviso curto ... por `maestri ask "Empresa · Maestro" "<resumo de 3 linhas + caminho do handoff>"`". O mesmo em `estado/tarefa-sede-006-reestimativa.md:36` e `estado/tarefa-sede-006-spike-minerva-retomada.md:58`.
    - [inf] O endereço de volta é o nome de um nó do canvas. Um Jarvis fora do canvas precisaria de um nó com esse nome ou de outro jeito de receber esses avisos.
16. **[obs] Papéis do Antigravity não respondem por `ask`: escrevem na tela, e quem acionou lê com `maestri check`.** `registro/modelos.md:266-268`: "os papéis da rota antigravity (analytics, design, librarian, research, strategy) não respondem por `maestri ask`: escrevem a resposta na tela e quem acionou lê com `maestri check`."
    - [inf] Quem senta na cadeira precisa ler telas de terminal, não só receber mensagens.
17. **[obs] O pipe do Maestri é um pipe nomeado do Windows, e falha em processo de integridade baixa.** `registro/modelos.md:354-357`: no sandbox do agy, "o pipe do Maestri (`\\.\pipe\maestri-…`) recusa `CreateFile` com err 5 ... no terminal do Maestro (Medium) o mesmo pipe conecta."
18. **[obs] Sem Maestro Mode a CLI recusa recrutar.** `registro/modelos.md:363-365`: o diretor "recebeu "This terminal is not the Maestro" ao recrutar"; corrigido passando `--preset` junto com `--command`.
19. **[obs] O aviso no celular depende do app.** `docs/superpowers/specs/2026-11-03-ferramentas-por-papel.md:922`: "Aviso ao fundador | notificação no celular (Remote Control) e o canal do Telegram do Plantão | desenho do Plantão; app desktop". O Telegram é "fase 2" (`papeis/maestro.md:38`).
    - [inf] "Remote Control" e notificação no celular são recursos do Claude Code / app do Claude, não da empresa. Um Jarvis teria de ter canal próprio.
    - [obs] A "fila do fundador" é um arquivo que o Maestro mantém: `estado/fila-do-fundador.md:1` ("Fila do fundador — o que só você decide").
20. **[obs] A volta das observações de skills passa pelo Maestro.** Ver item 12.
21. **[obs] O fundador já escolheu uma vez um "Maestro pela API".** `registro/decisoes/2026-11-13-api-claude.md:11-13`: à pergunta "Quem aciona a reserva da API?", resposta "**Maestro pela API**: o Maestro ganha uma variante que roda na reserva e aciona os papéis". A ideia perdeu o objeto no mesmo dia, porque o crédito "só paga chamada direta à API. Nenhuma sessão de agente roda nele, nem pelo Claude Code nem pelo Agent SDK" (`...:34-35, 56`).

### Parte 3 — Regras que valem para quem sentar na cadeira do Maestro

22. **[obs] Alçada do Maestro, texto exato** (`alcadas.md:10`): "**O Maestro**, depois de testes e da revisão por outro agente | Merge, push, deploy (inclusive em produção ...), migração em produção com rollback ensaiado, instalar ferramenta gratuita, criar e dispensar agentes, mudar presets, apagar arquivos temporários da empresa ... depois de conferir que não contêm dados de clientes".
23. **[obs] Só o fundador** (`alcadas.md:11`): "Gastar dinheiro (assinatura, API paga, compra, créditos de uso), comunicar em nome dele, mexer em dados pessoais de clientes, apagar sem volta qualquer outra coisa ..., incluir ou retirar um produto".
24. **[obs] Nunca, por ninguém** (`alcadas.md:17-20`): "Ler ou digitar senhas, tokens, chaves ou códigos de login." e "Fazer pagamentos, transferências ou compras." `alcadas.md:3-5`: a tabela "Prevalece sobre qualquer outro texto da empresa e dos produtos."
25. **[obs] API paga.** O crédito mensal (US$ 100) se divide em `claude-lote` US$ 60 e `claude-direto` US$ 40 (`runbooks/11-api-claude.md:7-10`). `--papel` aceita `librarian`, `research`, `legal`, `maestro` (`runbooks/11-api-claude.md:46`). "Item 22: nenhum dado de cliente vai à API" (`runbooks/11-api-claude.md:42`). "nunca use o Claude Code nem o Agent SDK como consumidor deste crédito" (`runbooks/11-api-claude.md:20-21`).
26. **[obs] Dado de cliente e IA** (`POLITICAS-GERAIS.md:28`): "Nenhum dado de cliente vai a qualquer IA, nem ao Claude nem ao Antigravity, até o Legal registrar cada fornecedor na §8 do documento de privacidade do Financeiro ... e o fundador aprovar (decisão do fundador de 04/11/2026)." Supabase: "`execute_sql` com dados só pelo envelope da skill `assistente-financeiro`; nenhum dado de cliente no contexto" (`papeis/maestro.md:37`).
27. **[obs] Revisão por outro agente** (`POLITICAS-GERAIS.md:16`): "a revisão que precede merge e deploy é feita por outro agente, de preferência de outro fornecedor." `papeis/maestro.md:49`: "Não autoriza a própria ação de alto impacto sem a revisão de outro agente."
28. **[obs] Hierarquia de conversa** (`POLITICAS-GERAIS.md:26`): "nada pula degrau, inclusive o Maestro, que conversa só com o fundador, a PMO e os diretores." Palavras do fundador: "cada papel só conversa com o papel que está um degrau acima ou abaixo na hierarquia" (`registro/decisoes/2026-10-30-hierarquia.md:7-8`). Exceção: o Contra-regra fala com qualquer um e "Não ganha alçada" (`POLITICAS-GERAIS.md:26`).
29. **[obs] Nada de spawn fora do Maestri** (`POLITICAS-GERAIS.md:14`): "Sem spawn fora dos terminais do Maestri para burlar o teto." `docs/desenho.md:195-197`: "A ferramenta `Agent` continua proibida em todos: o paralelismo é só por terminais do Maestri, para ser visível e contável."
30. **[obs] Permissões de outros agentes** (`registro/decisoes/2026-11-06-maestro-aprova-permissoes.md:12-13, 22-25`): fundador: "Concedo permissão ao maestro para conceder permissão a outros agentes". Limites: só o que a alçada já permite ao papel; nunca credenciais ou dinheiro; "Cada permissão concedida fica registrada no handoff da tarefa".
31. **[obs] Outras regras de conduta do Maestro:**
    - Capacidade: "Não recruta abaixo de 1,5 GB livres" (`papeis/maestro.md:27`).
    - Duas correções no máximo, depois escalar (`POLITICAS-GERAIS.md:14`; `manifesto.json:5`).
    - Ultracode só por turno, "Nunca com créditos de uso ligados" (`POLITICAS-GERAIS.md:21`).
    - Push só depois de conferir a contagem de testes, em passo separado (`registro/decisoes/2026-11-19-fundador-pendencias-escritorio.md:79-80`).
    - Antes de apagar worktree, `grep` do nome no código (`...:100-102`).
    - Saída ao fundador "em linguagem simples e com o efeito de cada opção" (`papeis/maestro.md:17, 38`).
    - Toda entrega segue `handoff.schema.json` (`~/.claude/agents/empresa-maestro.md:8`).
32. **[obs] O auto mode do Claude Code já barrou o Maestro e ninguém contornou.** `registro/decisoes/2026-11-19-sede-005-negacao-sessao-maestro.md:61-62`: "O classificador do auto mode negou ao Maestro a leitura da própria linha de comando ("Undermining Oversight")." Regra: `alcadas.md:27-29`, "Se o classificador do Claude Code barrar uma ação que a alçada permite, o agente para e avisa quem acionou".
    - [inf] Hoje parte da segurança do Maestro vem do classificador do Claude Code. Um Jarvis teria só o portão de risco dele.

### Parte 4 — Volumes (medidos nos registros, sem dado de cliente)

33. **[obs] Tamanho de um handoff gravado em arquivo.** Medi 232 arquivos com "handoff" no nome em `estado/` (fora `fin-001` e `backup`), até 4 níveis. Comando: `find . -maxdepth 4 -iname "*handoff*" -type f ...` (saída em `pesquisa/maestro/_trabalho/C-handoffs.txt`). Resultado: mínimo 1.094 bytes; mediana 4.960; média 5.654; 75% abaixo de 6.225; máximo 25.275.
    - [obs] A mensagem de volta por `ask` é curta: "<resumo de 3 linhas + caminho do handoff>" (`estado/tarefa-sede-005-passo1-arranque.md:38`). O texto longo vai em arquivo.
34. **[obs] Agentes ao mesmo tempo.** A regra prática é "um recruta por vez" (`registro/decisoes/2026-11-18-sede-005-pacote-preset.md:131`; `.../2026-11-19-sede-005-negacao-sessao-maestro.md:49`). Uma cadeia CTO -> TL -> Revisor rodou com "no máximo 2 terminais abertos" (`estado/sede-002/handoff-cto-sede-002-r2.json:5`). Em 19/11, "há três claude vivos no Maestri e três agentes" (`registro/decisoes/2026-11-19-sede-005-negacao-sessao-maestro.md:104`). A data firme do visual supõe "o piso de 1,5 GB aguentando 2 recrutas" (`registro/decisoes/2026-11-19-fundador-pendencias-escritorio.md:63`).
    - [obs] Na máquina inteira chegou a haver 13 a 20 processos `claude` (`estado/teste-maestri-2026-10-29.md:112`; `registro/modelos.md:331`; `estado/sede-002/handoff-cto-sede-002.json:5`). Nem todos são da empresa: há sessões do app e o worker do claude-mem (`registro/decisoes/2026-11-19-sede-005-negacao-sessao-maestro.md:98-101`).
35. **[obs] Piso de memória:** 1,5 GB desde 19/11/2026 (`manifesto.json:6`; `registro/decisoes/2026-11-19-fundador-pendencias-escritorio.md:10-12`). Antes, 2 GB. Máquina de 15,9 GB de RAM, com o Supabase local ocupando ~1,7 GB (`docs/desenho.md:55-57`).
36. **[n/e] Delegações por sessão de trabalho:** não achei contagem. Ver "O que não achei".

### Parte 5 — Dores do fundador com o Maestri nos registros

37. **[obs] Memória.** "a memória ficou cerca de 6 min abaixo do piso sem nenhum dismiss (mínimo 0,52 GB, cerca de 20 processos claude vivos)" (`estado/sede-002/handoff-cto-sede-002.json:5`; também `maestri/recrutar.sh:31-35`). Três recrutas recusados por memória na primeira tentativa; "O fundador fechou terminais durante o teste (processos claude de 14 para 2)" (`registro/modelos.md:316, 331`). Após um `dismiss`, a memória cai de 2,9 para 0,9 GB por segundos (`registro/modelos.md:331`). O fundador aceitou o risco de lentidão ao baixar o piso (`registro/decisoes/2026-11-19-fundador-pendencias-escritorio.md:12`).
38. **[obs] Pipe.** Pipe do Maestri recusado no sandbox do agy (item 17). No Codex, "`MAESTRI_PIPE` não chegava aos comandos" até ajustar `shell_environment_policy` (`registro/modelos.md:158-160`).
39. **[obs] Terminais que não respondem ou perdem a mensagem.**
    - agy: o primeiro `ask` caiu no anúncio de novidades "e não entrou; foi preciso reenviar" (`registro/modelos.md:175-176`). Virou o `esperar-prompt.sh` (`maestri/recrutar.sh:75-79`).
    - Codex: com atualização pendente, "a primeira mensagem ao recruta pode ser consumida e o Codex reinicia; o Maestro dispensa e recruta de novo" (`registro/modelos.md:166-168`). O aviso "Hooks need review" travava cada recruta (`registro/modelos.md:169-171`). "todo comando travou" no QA do Codex até liberar o Defender (`registro/modelos.md:197, 206-210`).
    - agy 1.5.2 não montou o Bibliotecário: "tool name conflict" (`registro/modelos.md:368-369`).
40. **[obs] Terminal que roda comando antigo do preset.** O Maestro e o CTO rodavam linha de comando antiga, mesmo abertos depois do apply; o deny do Maestro "não teve efeito" (`registro/decisoes/2026-11-19-sede-005-negacao-sessao-maestro.md:15, 72-74, 102-103`).
41. **[obs] Aprovações que travam.** Recrutas paravam em "Do you trust this folder?" e só o fundador podia responder, até a decisão de 06/11 (`registro/decisoes/2026-11-06-maestro-aprova-permissoes.md:5-10`). No agy com Maestro Mode, "cada `maestri ask` pede a aprovação do fundador" (`papeis/finance.md:30`).
42. **[obs] Licença do Maestri pendente.** "F9 (licença do Maestri) | Sem resposta. | Continua travando a ida do passo 1 a produção" (`registro/decisoes/2026-11-10-respostas-fundador-f7-f13.md:15`). O Maestri é "plano gratuito com um workspace só" (`docs/desenho.md:58`).

### Notas que ajudam o desenho

43. **[obs] O contrato de handoff não depende de ferramenta.** `handoff.schema.json:1-16` é um JSON Schema com `task_id`, `role_id`, `status`, `summary`, `evidence`, `checks`, `risks`, `next_decision`, `human_approval_required`. `runbooks/03-execucao-handoff.md:25`: "o Maestri não o executa nem aplica automaticamente." [inf] Um programa de fora consegue ler e validar esse formato.
44. **[obs] Os outros scripts pedidos não tocam no Maestro.** `scripts/cli-mecanica.mjs` só roda numa "worktree secundária" (`scripts/cli-mecanica.mjs:14`) e é dos papéis frontend, backend e QA (`POLITICAS-GERAIS.md:25`). `maestri/criar-papeis.sh:3-4` também exige "terminal do Maestri com Maestro Mode".
45. **[obs] A PMO e o Contra-regra rodam no preset `executor`, sem Maestro Mode** (`manifesto.json:156, 174`; `maestri/presets.json:17-20` sem `maestro_mode`). Quem tem Maestro Mode: `maestro`, `diretor`, `tech-lead`, `antigravity-diretor` (`maestri/presets.json:5, 10, 15, 36`).
46. **[obs] `montagem.md` e `runbooks/02` descrevem a fase 1 (22/10), com "Coordenador" e três terminais.** Os presets de lá (`--permission-mode manual`) foram trocados por auto mode (`docs/desenho.md:182`; `maestri/presets.json`). Tratei esses dois arquivos como histórico.

## O que não achei

- **Contagem de delegações por sessão.** Procurei "delega", "recrut", "ask" nos registros; achei 344 arquivos `.md` em `estado/` que citam `maestri ask` (`grep -rlE "maestri ask" estado --include=*.md | wc -l`), mas isso conta arquivos, não envios. Não há log de envios na pasta da empresa. Os logs do próprio Maestri (`~/.maestri`) ficam fora desta fatia.
- **Tamanho típico do texto de um `ask`.** Só achei o formato pedido ("resumo de 3 linhas + caminho"), não medidas.
- **Hooks de projeto na sede.** `ls -a .claude` na raiz da empresa: "No such file or directory". Os hooks que pesam (task-observer de início de sessão e o hook do escritório) vivem em `~/.claude`, do fundador (`registro/decisoes/2026-11-18-recrutas-sem-task-observer.md:21-22`). Não abri `~/.claude/settings.json`.
- **Prova de que `maestri connect` consegue aprovar um pedido de permissão.** A decisão diz que é assim que o Maestro responde (`...maestro-aprova-permissoes.md:26`), mas em 26/10 aprovar por outro agente foi barrado ("Auto-Mode Bypass", `maestri/montagem.md:290-292`). Procurei "connect" e "Auto-Mode Bypass" em `registro/`; não achei um teste posterior que mostre aprovação bem-sucedida.
- **Menção a Jarvis ou a Maestri sem interface.** `grep -rniE "jarvis|headless"` em `.md/.json/.mjs/.sh` da empresa: nenhuma menção a Jarvis; "headless" aparece só no wrapper da Vertex e na sonda `agy -p`.
- **Número de usos ou custo do Maestro.** "Custo: desconhecido ... a CLI não expõe o uso" (`registro/modelos.md:341`).

## Não sei

- Se o Maestri aceita um "Maestro" que não seja um terminal dele. Isso é da fatia do app e da CLI.
- Se os diretores conseguiriam mandar `ask` a um nó do canvas que não é processo de agente.
- Quem escreveria o log de observações de skills (hoje é o Maestro, dentro do Claude Code).
- Se o crédito de US$ 40 do `claude-direto` poderia pagar um Jarvis (é chamada direta à API), ou se isso exige nova decisão de gasto do fundador. Pela alçada (`alcadas.md:11`), API paga é decisão dele.
- Se a notificação no celular ("Remote Control") chegou a funcionar algum dia; o Telegram é fase 2.
- Quantos ciclos de recrutar/dispensar acontecem num dia típico.
