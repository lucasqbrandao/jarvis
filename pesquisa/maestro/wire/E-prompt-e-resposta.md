# E. Como mandar um pedido ao terminal e como ler a resposta (Maestri Wire)

Fonte: código do Maestri 0.31.3 (build 165), arquivo `index.linhas.js` (pasta `_trabalho/asar/out/main`).
Siglas de evidência: `L:NNNN` = linha de `index.linhas.js`. Marcas: observado (vi no código), inferido (deduzi), nao_encontrado.
Nada foi enviado à rede. Nenhum arquivo secreto foi aberto. Para textos de mensagens de erro que vivem no programa nativo, li apenas as frases soltas de `C:/Program Files/Maestri/resources/cli/maestri.exe` (o "core"), sem executá-lo.

## O que procurei

- Q1. A rota `POST /api/terminals/{id}/prompt`: método, campos do corpo, limites, o que é escrito no terminal, resposta de sucesso, erros, e o que acontece se o agente já está trabalhando.
- Q2. Todos os jeitos de ler o que o terminal mostra ou o que o agente disse: stream do terminal, stream do feed, qualquer rota de texto puro, processos.
- Q3. O cartão do terminal no feed do workspace, o significado de cada campo e como saber "o agente terminou e espera" sem ler a tela. O que faz `markTerminalSeen`.
- Q4. As capacidades `terminalInputText` e `terminalInputBytes` e a diferença para a rota de prompt.

Descoberta de contexto que muda tudo: existem DOIS caminhos de envio. Se o terminal está na "face de chat" (modo chat), o pedido segue por um caminho que guarda a conversa e o agente responde por `maestri say`. Se não está, o texto vai cru para o terminal. Detalhes abaixo.

## O que achei

### Parte 1. Enviar o pedido

**1. A rota só aceita POST, só o dono (Full control) e só com token.** (observado)
- O dispatcher monta rotas por método. `prompt` está dentro do analisador de POST: `L:43463 function GMe(t){...case"prompt":return{kind:"terminalPrompt",terminalId:r}`. Outro método em `/prompt` não casa nenhuma rota e dá 404 "Not found" (`L:47234`), não 405.
- O id precisa ser UUID; senão 400 "Invalid id" (`L:47237`, `L:43463 be(t[2])`).
- Tabela de permissões: `terminalPrompt:{access:"owner",scope:"terminal"}` (`tabela-permissoes.txt:102`). Dispositivo Read-only recebe 403 com a frase "This device has read-only access" (`L:47475`, `L:43451 NMe`). Sem token: 401 "Unauthorized" (`L:47472`).
- Workspace trancado: 403 "Workspace locked" (`L:47482`). Licença ainda não decidida: 503 (`L:47484`).
- O token vai no cabeçalho `Authorization: Bearer ...` (`L:48238 Gp`). Em GET aceita também `?token=`; em POST não.
- Formato de TODO erro: `{"error":{"code":"...","message":"..."}}`, onde code vem do status: 400 invalidRequest, 401 unauthorized, 403 forbidden, 404 notFound, 413 payloadTooLarge, 429 rateLimited, 500 internalError, 502/503 unavailable (`L:48158 writeError`, `L:48278 o4e`).

**2. Campos aceitos no corpo (JSON).** (observado, `L:25704 function kge/vge`)
- `text` (string) OU `segments` (lista). Os dois juntos: corpo inválido.
- Cada item de `segments` é `{"text":"..."}` ou `{"attachmentId":"<uuid>"}` (anexo enviado antes por `POST /api/terminals/{id}/attachments`).
- `clientMessageId` opcional (UUID). Serve para o cliente reconhecer a própria mensagem depois (ver item 13).
- Não existe campo de "enviar/Enter" nem de "só colar sem enviar". Só lê `text`, `segments`, `clientMessageId` (`L:25704 kge`). nao_encontrado de qualquer outro campo: busquei no corpo lido por `kge`; código minificado, mas a função é curta e li inteira.
- Content-Type não é exigido na rota de prompt (só em `/pair`, `L:47241`).

**3. Limites.** (observado + nao_encontrado do número)
- Corpo inteiro: máximo 8 MiB. Acima: 413 "Body too large" (`L:46818 maxBodyBytes:8*1024*1024`, `L:47610-47617`).
- `text` vazio é recusado. Texto acima de `maxPromptTextBytes` (em bytes UTF-8) é recusado. Lista de segments vazia ou acima de `maxPromptSegments` é recusada. A soma dos textos dos segments também respeita `maxPromptTextBytes` (`L:25704 $3`).
- O VALOR de `maxPromptTextBytes` e `maxPromptSegments` não está no JavaScript: vem do programa nativo (core) na pergunta `chatProtocol` (`L:54175`, `L:54401`). nao_encontrado. Busca: `maxPromptTextBytes|maxPromptSegments` em todo `asar/out` (só aparece na leitura do protocolo) e no `maestri.exe` (só o nome do campo, sem número). Só dá para saber medindo o app vivo (o controlador pode ler a resposta da pergunta ao vivo; o Jarvis pode descobrir mandando textos crescentes em terminal de teste).

**4. O que é escrito no terminal (caminho simples, terminal sem face de chat).** (observado, com um trecho inferido)
- Fluxo: `handleTerminalPrompt` confere o terminal, confere se está rodando, valida o corpo e chama `deliverPrompt` (`L:34010 yve`, `L:34006`).
- `deliverPrompt` (`L:25260`) faz fila por terminal (`inDeliveryLine`: um envio por vez), pede ao core um plano (`planPromptDelivery` com `stage:"full"`, o texto, `bracketed` = se o terminal ligou "bracketed paste", se é local, e o nome do binário do agente) e recebe uma lista de escritas `{data, delayMs}` (`L:54890 parseWrites`). Escreve a primeira (após o atraso dela), depois as demais, cada uma com seu atraso (`L:25266 replayPromptWrites`).
- Depois, em segundo plano, um laço de confirmação (`L:25262 confirmSubmitted`) pergunta ao core, a cada rodada, se o texto ainda está na caixa de entrada (`textBeforeCursor`). O core responde `check`, `enter` ou `done`. Em `enter`, o Maestri escreve outro `\r` (Enter). Se uma pessoa digitar no terminal no meio (`lastHumanInputAt`), o laço desiste.
- Os bytes exatos e os atrasos são decididos pelo core: nao_encontrado no JavaScript. Inferido: o core usa "bracketed paste" (o texto vai entre as marcas de colar) quando o terminal pediu isso, e termina com Enter. Base do inferido: o parâmetro `bracketed` enviado (`L:25260`) e as marcas `[200~` e `[201~` dentro do `maestri.exe`. Não vi os bytes sendo enviados.
- Por isso o Enter não é um campo seu: o Maestri cuida disso, inclusive tentando de novo.

**5. Resposta de sucesso.** (observado)
- HTTP 200 com corpo `{"ok":true}` (`L:25701 function K(t={ok:!0})`, usado em `L:34009`).
- Atenção: o sucesso é devolvido quando a PRIMEIRA escrita foi feita (`L:25260 Promise.race([s,a])`). Significa "o texto foi colado no terminal", NÃO "o agente leu" nem "o agente terminou".
- Efeito colateral: o Maestri limpa a marca de atenção do terminal e marca o feed como alterado (`L:34009 clearAttention(r), markFeedDirty()`).

**6. Erros possíveis e códigos.** (observado os nomes; nao_encontrado o status HTTP de cada um)
- A lista de recusas vem do core: `terminalNotFound, invalidId, invalidBody, invalidThread, busy, updateFailed, attachmentNotFound, attachmentDeleteFailed, conversationChanged, readOnlyDevice, workspaceLocked, unauthorized, malformedStreamTarget, terminalNotRunning, promptEmptyOrTooLarge, promptSegmentsEmptyOrTooNumerous, promptTextTooLarge, promptAttachmentNotFound, promptEmpty, notAcceptingMessages` (`L:54160 wj`). Cada uma chega ao JavaScript como par (status, texto) (`L:54419 parseRefusal`).
- Os textos, lidos no `maestri.exe`: "Terminal not found", "Terminal is not running", "Prompt is empty or too large", "Prompt segments are empty or too numerous", "Prompt text is too large", "Attachment not found or expired", "Terminal is not accepting messages", "Conversation is busy", "This device has read-only access", "Workspace locked".
- Os números de status HTTP dessas recusas estão no core, não no JavaScript: nao_encontrado. O Jarvis deve tratar pelo texto/estrutura da resposta e não pelo número.
- Mapa de quando cada uma ocorre (observado):
  - terminal não existe: recusa `terminalNotFound` (`L:33992`);
  - terminal sem processo rodando (parado, descarregado, saiu): `terminalNotRunning` (`L:33993`). "Descarregado" cai aqui porque descarregar encerra o processo (`L:25275 ...r.status="idle"`, inferido);
  - corpo inválido, texto vazio ou grande demais, anexo inexistente: as recusas de `prompt*` (`L:25704 $3`);
  - core indisponível ou falha ao escrever: 503 com a frase "This host cannot deliver the message right now, so it has not sent it" (`L:25704 rl`, `L:34008`);
  - falha de upload de anexo: 502 (`L:34003`).
- "Modo chat" não é erro: é um desvio. Se o terminal tem face de chat e não está descarregado, o pedido vai para `answerChatPrompt` (`L:45337-45341`, `L:5019-5025 prefersChatFace/showsChatFace`). Lá, não aceitar a mensagem (vazia, em limpeza de histórico, sem processo) vira `notAcceptingMessages` (`L:43338 Qxe`, `L:60039-60051`).

**7. Se o agente está no meio de uma tarefa.** (observado: não há trava; inferido: efeito)
- O handler NÃO consulta se o agente está ocupado. Escreve no terminal do mesmo jeito (`L:33986-34009`). A única recusa "ocupado" (`busy`/"Conversation is busy") é das rotas de chat durante limpeza de histórico (`L:60043`).
- Inferido: o que acontece depende do programa do agente (no Claude Code o texto digitado durante o trabalho normalmente entra numa fila). Não confirmei no código do Maestri.
- Regra prática: antes de mandar, olhar `isActive` e `needsAttention` do cartão (parte 3).

### Parte 2. Ler o que o terminal mostra ou o que o agente disse

**8. Stream do terminal: é WebSocket, e o token vai na URL.** (observado)
- `GET /api/terminals/{id}/stream?token=<token>` com `Upgrade: websocket` (`L:43338 resolveUpgrade`: `s.searchParams.get("token")`; `L:19825 terminalStreamPath`; `L:43495 bDe`).
- Quem pode abrir: qualquer dispositivo pareado, inclusive Read-only. Não há checagem de dono na abertura (`L:43482`, só o stream de uso dos agentes exige dono). Read-only só lê; não consegue digitar (`L:43473 acceptsInput`: `if(this.deps.isGuest(...))return!1`).
- Erros na abertura: 401 sem token válido; 404 "Terminal not found" se não há terminal transmissível; 403 "Workspace locked"; 400 "Unknown or malformed stream target" (`L:43482`).
- O que chega do servidor:
  - mensagens de TEXTO em JSON: `{"type":"geometry","cols":N,"rows":N}`, `{"type":"holder",...}`, `{"type":"held","by":"nome"}`, `{"type":"pong"}` (`L:43338 eFe`, `L:43473 send`);
  - mensagens BINÁRIAS: os bytes crus do terminal em UTF-8, com todos os códigos de cor e cursor (ANSI). Não é base64 e não é texto limpo (`L:43473 writeBinary(r,Buffer.from(n.data,"utf8"))`, cliente: `L:49802 this.decoder.decode(s.data)`).
- Quem se conecta recebe primeiro o estado atual: geometria, aviso de "holder" e UM quadro binário com a reconstrução da tela (`L:43473 sendOpening` → `encodeRemoteSnapshot`). Essa reconstrução é uma sequência ANSI que religa modos (tela alternativa, bracketed paste, mouse) e repinta até 500 linhas de histórico mais a tela visível (`L:24974 gfe`, `pfe=500`). Em tela alternativa (programas de tela cheia) não manda histórico. Depois vêm os dados ao vivo, sem repetir o que a reconstrução já cobriu (comparação de `seq`).
- Cursor de retomada: não há. O `seq` é interno e não é mostrado ao cliente. Quem reconecta recebe uma nova reconstrução. nao_encontrado de qualquer parâmetro `since`/`cursor` na URL: busquei por `searchParams.get` perto de `resolveSubscription` (`L:43482`); só leem `token`, `ws`, `floor`, `maxEdge`.
- Para virar texto legível o cliente precisa de um emulador de terminal (o próprio Maestri usa um, `L:49841 this.mirror`). A capacidade `feedSnapshots` não se refere a isso: é o feed (item 9).

**9. Stream do feed.** (observado)
- `GET /api/feed/stream?ws=<workspaceId>[&floor=...]&token=...` (WebSocket) (`L:19758 Iie="/api/feed/stream"`, `L:43482`). Qualquer dispositivo pareado.
- Cada mensagem é texto JSON `{"type":"feed","snapshot":{...}}`, com o retrato COMPLETO do workspace (`workspace, floors, items, canvas, epoch`), reenviado quando algo muda e só se for diferente do último; mudanças são juntadas em ~750 ms (`L:43339-43340`, `L:43338 tFe=750`, `L:36915`). O mesmo objeto sai em `GET /api/workspaces/{ws}/feed` (`L:45131-45136`).
- Também há mensagens de presença (quem está olhando). Não estudei o formato (fora da fatia).
- Gatilhos que provocam novo retrato: mudança de atividade/atenção dos terminais, de conversa de chat, de workspace, etc. (`L:46942-46950`).

**10. Não existe rota de texto puro com "a tela agora" ou "a saída recente".** (nao_encontrado, com ressalva)
- Busca: nos 235 tipos de rota (`tabela-permissoes.txt`) procurei nomes com terminal, stream, chat, process, input, seen; os únicos de terminal são `terminalMentions, terminalSettingsRead, terminalProcesses, discoverTerminalRoles, importTerminalRoles, stopTerminalProcess, endTerminalSession, terminalAgentAccounts, terminalFiles, stageAttachment, discardAttachment, terminalPrompt, restartTerminal, unloadTerminal, focusTerminal, killTerminal, markTerminalSeen, terminalSettingsWrite, createTerminal`. Também procurei `getPlainText|getScrollbackLines|scrollback` perto de handlers de rota. Código minificado: ausência não é prova, mas nenhuma dessas rotas devolve saída.
- Os substitutos que existem: (a) o campo `preview` do cartão (linhas visíveis da tela, em texto, item 12); (b) o chat (item 14); (c) o stream bruto (item 8).
- O comando `maestri check` conversa com o programa interno pelo pipe local (`MAESTRI_PIPE`, `L:58918`), não pela Wire. Inferido: não há equivalente exposto na Wire.

**11. `terminalProcesses`.** (observado)
- `GET /api/terminals/{id}/processes`, acesso "device" (`tabela-permissoes.txt:10`, `L:43463`). Resposta: `{"processes":[{"pid","name","memoryBytes"}], "session"?:{"location","processes":[...]}}` (`L:45066-45077`, `L:45108`). Lista de processos do terminal e uso de memória. Não traz saída nem estado do agente. `POST /api/terminals/{id}/processes/{pid}/stop` encerra um processo (só dono, `L:45079`).

### Parte 3. O cartão do terminal e "o agente terminou?"

**12. Campos do cartão.** (observado; `L:37071-37112` monta, `L:20681-20737` o cliente decodifica)
Cada terminal é um item `{"kind":"terminal","terminal":{...}}` dentro de `items` do feed.
- `id`, `name`, `agentType` (claude_code, codex, gemini_cli, antigravity_cli, open_code, generic_shell, custom; `L:6576 wm`), `icon`, `color?`, `nodeId`.
- `status` (texto): estado do PROCESSO, valores vistos no código: `idle`, `starting`, `running`, `exited`, `error`, `restored` (`L:25238 setStatus("starting")`, `L:25242 "error"`, `L:25240 "exited"`, `L:25275 "idle"`, `L:24753 "restored"`, `L:6590`). O cliente não valida a lista.
- `isRunning`: existe processo vivo (`L:25238 isRunning(e){return this.entries.get(e)?.pty!=null}`).
- `isActive` (opcional): o terminal está na lista "trabalhando" (`L:37090`, lista vinda do core, `L:59069-59073`).
- `needsAttention`: está na lista "precisa de atenção" (`L:37082`).
- `lastActiveAt`, `cols`, `rows`, `isLive` (tem tela viva), `isManager` (Maestro Mode ligado), `isUnloaded?`, `floorId?`, `floorName`, `roleName/roleColor/roleIcon?`, `accountName?`, `shortcutNumber?`, `memoryState?` (só quando não é "normal", `L:37656`), `theme`.
- `preview`: lista de strings = as linhas visíveis da tela, sem códigos de cor, passadas por um filtro do core (`L:37129-37139`; quantas linhas devolve: nao_encontrado, vem do core).
- `chatPreview?`: só se o terminal tem face de chat: `{conversationId, entries[], isWorking, unreadCount}` (`L:37120`, `L:20257-20262`).
- `maestroRequest?`: `{message, createdAt}`, só quando há atenção e o agente pediu a atenção do dono com mensagem (`L:37072 w`, `L:58890-58899`).
- `heldBy?`: quem "segura" o terminal para digitar (`L:37072 terminalHolder`).

**13. Como saber que o agente terminou a vez e espera, sem ler a tela.** (observado os sinais; inferido a regra)
- Sinal A, no feed (vale para qualquer terminal): `isActive` (trabalhando) e `needsAttention` (atenção). O core publica as duas listas em `terminalActivity {active, attention, working}` (`L:59069-59073`) e o servidor Wire copia para o cartão (`L:46942-46944`). A mensagem de celular da atenção se chama "Awaiting attention" (`L:56417`). Sequência esperada, inferida: ao enviar o pedido a atenção é limpa (`L:34009`); o agente passa a `isActive:true`; ao terminar fica `isActive` ausente/falso e `needsAttention:true`.
  - Cuidados: (i) o core decide por heurística de atividade da tela (campos `idleTimeout`, `activityByteThreshold`, `sustainedActivityThreshold` no `maestri.exe`; inferido, não li a regra); (ii) existe a opção por terminal `monitorActivity` (`L:34102`, `L:34231`, valor padrão `xd(command)`). Inferido: com ela desligada não há atenção/"trabalhando"; (iii) qualquer entrada digitada (stream) ou `seen` também limpa a atenção.
- Sinal B, no chat (só com face de chat): `status` da conversa: `idle`, `working`, `needsAttention`, `interrupted`, `unavailable.notRunning`, `unavailable.unloaded` (`L:54160 Cze`) e uma entrada de agente com `kind:"final"` (item 14). Este sinal é o mais exato porque o próprio agente declara o fim ao rodar `maestri say`.
- Sinal C, para o Maestro pedir ajuda ao dono: `maestroRequest.message` (item 12). Inferido: nasce quando o agente roda `maestri notify "mensagem"` (o `maestri.exe` descreve "Send the user a system notification"; a opção de interface diz "Notify when an agent asks for your attention"). Não confirmei a ligação exata.

**14. Chat: a única leitura estruturada da resposta do agente.** (observado, com partes inferidas)
- Rotas (todas sob `/api/terminals/{id}/chat`, tratadas por `handleChatRequest`, `L:47327`; as regras de dono estão em `L:43469 cDe`):
  - `GET .../chat` retorna o retrato da conversa (qualquer dispositivo). `GET .../chat/history`, `POST .../chat/history`, `GET .../chat/threads`, `GET .../chat/attachments/{id}`: leitura.
  - `PUT .../chat` liga/desliga a face de chat, corpo `{"enabled":bool,"showsShellWindow"?:bool}` (dono, `L:43338 Uxe case"mode"`).
  - `POST .../chat/read` (marca lido), `PUT/DELETE .../chat/thread`, `DELETE .../chat/history`, `DELETE .../chat/entries/{id}`: só dono.
  - WebSocket `GET /api/terminals/{id}/chat?token=`: empurra `{"type":"chat","snapshot":...}` a cada mudança (`L:43338 ChatSockets`, `Zxe`).
- Forma de cada entrada: `id, role ("user"|"agent"), ts, kind ("message"|"progress"|"final"|"divider"), text, segments, clientMessageId?, authorName?, agentType?` (`L:20218-20256`). O retrato também traz `conversationId, status, entries, unreadCount, canClear, activeSlot, threads, hasOlderOnRecord, turnInterrupted, showsShellWindow` (nomes lidos no `maestri.exe`; formato exato nao_encontrado no JavaScript porque o core monta o objeto).
- Como a resposta aparece: no caminho de chat o Maestri entrega o pedido ao agente com um cabeçalho "Below is a message from the user through Maestri Chat. Reply only via `maestri say`" e a instrução de que "Terminal text does not reach the user" (`L:58031-58037`, trecho da skill `maestri-chat`). O agente responde com `maestri say '...'` (resposta final) ou `maestri say --progress '...'` (andamento, a vez continua) (`L:58060-58070`). Cada `say` vira uma entrada `role:"agent"` com `kind` correspondente (`L:60149`, `appendReply`). Inferido: o pedido recebe um cabeçalho porque a skill o descreve; não vi o core montando o texto.
- Ligação pedido/resposta: o `clientMessageId` que o cliente manda é guardado numa tabela de correlação por `correlationWindowSeconds` (valor do core) e volta anexado à entrada de usuário no retrato (`L:43338 Qxe: n.add(m,d.clientMessageId,a.correlationWindowSeconds)`). Inferido: a resposta é a próxima entrada `role:"agent"`, `kind:"final"`, posterior a essa.
- Pré-condição: o terminal precisa ter a face de chat ligada (`prefersChatMode ?? startInChatMode`, e não descarregado: `L:5019-5025`). nao_encontrado se o terminal "Empresa · Maestro" está assim; precisa checar o campo `chatPreview` do cartão (só existe com face de chat, `L:37121`) ou `GET /api/terminals/{id}/settings` (`terminalSettingsRead`, `L:34093`, traz `maestroMode` e `monitorActivity`, `L:34231`; inferido que também traz o `startInChatMode` da aparência, `L:33962`, não confirmei que o campo está nesse corpo).
- Risco: ligar a face de chat em terminal que já roda tem efeitos que não consegui ver (a lista de efeitos de transição inclui `enterChatMode` e `resetSession`, `L:54160 Tze`). Testar antes em um terminal descartável.

**15. `markTerminalSeen`.** (observado)
- `POST /api/terminals/{id}/seen`, só dono. Faz `clearAttention` no terminal e marca o feed como alterado; responde `{"ok":true}`; terminal inexistente: 404 "Terminal not found" (`L:34089-34092`, `L:45354`, `L:43463 case"seen"`).
- Serve para o cliente dizer "já vi" e zerar `needsAttention`. Não envia nada ao agente.

### Parte 4. Entrada de teclas (`terminalInputText`, `terminalInputBytes`)

**16. São mensagens do WebSocket do terminal, não rotas HTTP.** (observado, `L:43473 handleText/handleBinary`)
- `{"type":"input","data":"texto"}` = capacidade `terminalInputText`.
- `{"type":"inputBytes","data":"<base64>"}` = capacidade `terminalInputBytes`.
- Quadro binário = bytes crus (o cliente do próprio Maestri usa só este, `L:49746 sendBinary`).
- Também aceitos: `{"type":"take"}` (assumir o terminal), `{"type":"resize","cols","rows"}`, `{"type":"ping"}`.
- Todas são anunciadas em `GET /api/info` (`L:43322 YEe`).
- Diferenças para `/prompt`:
  - o stream escreve as teclas exatamente como vieram (`writeFromPerson`, `L:25260`): sem Enter automático, sem plano de entrega, sem confirmação de envio, sem fila por terminal, sem desvio de chat, sem `clientMessageId`;
  - exige ser o "holder": o primeiro dispositivo de dono a digitar assume; outro dispositivo recebe `held` e seus teclados são ignorados (`L:43473 acceptsInput`); Read-only nunca digita;
  - cada entrada limpa a atenção (`clearAttention`) e conta como "pessoa digitando" (cancela a confirmação de envio do prompt, `L:25262`);
  - um único byte ESC (0x1B) interrompe a vez do agente (`L:43473 interruptOnLoneEscape` → `interruptTurn`). Atenção ao montar mensagens: um quadro de 1 byte com ESC interrompe o trabalho.
  - respostas automáticas do terminal (relatórios de cursor, cores) são escritas sem contar como pessoa (`L:41766 isTerminalReplyOnly`).

## O que não achei

- Os números `maxPromptTextBytes` e `maxPromptSegments`, os status HTTP de cada recusa e `correlationWindowSeconds`. Busca: os nomes em `asar/out` inteiro e no `maestri.exe`; moram no código nativo (core) e chegam por `chatProtocol` (`L:54175`). Código nativo não foi analisado além de frases soltas.
- Os bytes exatos e atrasos escritos no terminal pelo prompt (decididos pelo core em `promptDeliveryPlan`, `L:54818`). Busca: `data:`/`delayMs` só são lidos, nunca montados no JavaScript.
- O formato completo do retrato de chat (apenas os nomes das chaves no `maestri.exe`).
- Rota de texto puro da tela. Busca descrita no item 10.
- Cursor de retomada no stream. Busca descrita no item 8.
- Regra exata que faz o core marcar "trabalhando"/"atenção" (heurística nativa).

## Não sei

- Se o terminal "Empresa · Maestro" está com a face de chat ligada, e o que acontece ao ligá-la com o agente já rodando.
- Se um pedido enviado enquanto o Claude Code trabalha fica na fila ou atrapalha a tarefa.
- Se `maestri notify` é de fato o que preenche `maestroRequest`.
- Quantas linhas o `preview` do cartão devolve.
- Como o Maestri se comporta com duas pessoas/clientes digitando ao mesmo tempo no mesmo terminal além da regra de "holder".

## O que isto muda no desenho

- **Enviar com segurança**: usar só `POST /api/terminals/{id}/prompt` com `{"text":"...","clientMessageId":"<uuid>"}` e um token de dono. Tratar 200 `{"ok":true}` como "colado", nunca como "entendido". Antes de enviar, ver no cartão `isActive` e `needsAttention`; depois de enviar, esperar a sequência trabalhando, depois atenção. Não misturar com entrada por stream no mesmo terminal (ela cancela a confirmação de Enter e tem regra de holder).
- **Resposta mais confiável**: a leitura estruturada é o chat (`GET/WS .../chat`, entrada do agente com `kind:"final"` depois do nosso `clientMessageId`). Exige face de chat ligada e que o Maestro responda por `maestri say`. Sem chat, não há resposta estruturada: sobra o stream binário (precisa emulador de terminal, ex. biblioteca `pyte`) ou o `preview` do cartão (só a tela visível).
- **Alternativa barata sem chat** (inferido, não testado): no próprio pedido, instruir o Maestro a gravar a resposta final num arquivo combinado e a avisar com `maestri notify`; o Jarvis lê o arquivo e usa `needsAttention`/`maestroRequest` só como campainha.
- **Aviso de fim de vez**: assinar o WebSocket do feed (`/api/feed/stream?ws=`), com latência de cerca de 0,75 s, em vez de ficar consultando; ou o WebSocket de chat, que já traz o `status` da conversa.
- **Testar antes**: criar um terminal descartável com agente barato e verificar (1) limites de tamanho, (2) pedido durante trabalho, (3) efeito de `PUT .../chat {"enabled":true}`, (4) se `needsAttention` sobe de fato ao fim da vez. Só depois tocar no Maestro.
