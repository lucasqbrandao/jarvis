# F - Maestri Chat como canal limpo para as respostas do Maestro

Versão do app: Maestri 0.31.3 (build 165). Só leitura do código. Nenhuma chamada de rede feita.
Siglas: L = `index.linhas.js` (linha). "observado" = vi no código. "inferido" = deduzi. "nao_encontrado" = procurei e não achei.

Aviso sobre o código: as regras do chat (tabela de rotas, formato do "retrato" da conversa, texto do cabeçalho) moram num programa separado, o "core" (`maestri.exe` em `resources/cli`, escrito em Swift). O JavaScript só faz perguntas a ele (`this.ask("chatWireRoute", ...)`, L54230). Por isso, onde o JavaScript não mostra um detalhe, usei os textos soltos que existem dentro de `maestri.exe` (lidos com `grep -a`, sem executar nada). Esses textos vêm em pedaços e valem menos que o JavaScript.

## O que procurei

1. O que é "modo chat" nesta versão: campos, função de teste, capacidades, rotas do Wire.
2. De onde vêm as mensagens do chat. Quais agentes são lidos. Como a resposta chega a um cliente Wire.
3. O que muda para o agente. Se dá para ligar/desligar o modo chat por rota do Wire.
4. Se um cliente de terceiros (o Jarvis) consegue mandar mensagem e receber a resposta como texto estruturado, e se algo exige a nuvem do fabricante.

## O que achei

### 1. O que é o modo chat

1.1 (observado) Cada terminal tem dois campos de chat. `startInChatMode` é o "começar em modo chat" (vem do preset). `prefersChatMode` é a "cara" atual do terminal. A função que testa é `Qc`:
`function Qc(t){return t.prefersChatMode??t.startInChatMode??!1}` (L5020, nome original "prefersChatFace"). `FT(t)` = `Qc(t)&&!t.isUnloaded` (L5023, "showsChatFace"). Ou seja: terminal está "em chat" quando prefere chat e não está descarregado. Existe também `showsShellWindowDuringTurns` (L5026), que decide se a janela do terminal aparece durante o turno.

1.2 (observado) Na tela, o preset tem a opção "Start in Chat Mode" e as caras "Terminal / Chat / Prompt Composer" (`renderer/assets/index-B--kIpNA.js`). Há atalho "Swap chat and terminal". O arquivo `en-BQ6H4uO7.js` que o enunciado indicava NÃO tem textos da interface (é tabela de alfabetos); usei `index-B--kIpNA.js`.

1.3 (observado) O nome "chatWire" é o objeto interno que junta o core e o coordenador do chat (L43338 `this.host.chatWire`, L46926, L64693 `core:ne.chat,coordinator:Le`). Não é uma rota.

1.4 (observado) Capacidades anunciadas em `/api/info`: `"terminalChat"`, `"chatThreadPreviews"` e `"chatFontSize"` (lista `advertisedCapabilities`, L47897-47898). `chatFontSize` é só tamanho de letra do chat.

1.5 (observado) Nenhuma rota de chat está em `tabela-permissoes.txt` (busquei chat, thread, say, recall, message: só `terminalPrompt`, `markTerminalSeen`, `savedPrompts`). Motivo: as rotas `/api/terminals/{id}/chat...` têm porteiro próprio, `handleChatRequest` (L47232 chama, L47327 define). Quem está pensando "Read-only vs Full control" precisa olhar a função `chatRouteIsOwnerOnly` (L43469-43472), não a tabela.

### 2. Rotas do Wire ligadas ao chat

Prefixo de todas: `/api/terminals/{id}/chat` (`isChatWirePath`, L43338). Método e subcaminho vêm de `chatRouteIsOwnerOnly` (L43469-43472). O nome do tipo de rota vem da lista `["snapshot","mode","history","clearHistory","read","thread","clearThread","attachment","deleteEntry","deleteAttachment","loadHistory","threadPreviews"]` (L54160) e do `switch` em `Uxe` (L43338). A ligação método+caminho -> nome é inferida (o core decide e não consigo ver).

| Método e caminho | Nome interno | Quem pode | Observação |
|---|---|---|---|
| GET `/chat` | snapshot | qualquer aparelho (inclui Read-only) | retrato da conversa |
| PUT `/chat` | mode | só Full control | liga/desliga o chat (ver 3.2) |
| GET `/chat/stream` | (stream) | qualquer aparelho | WebSocket, ver 4.2 |
| GET `/chat/history` | history | qualquer aparelho | histórico completo |
| POST `/chat/history` | loadHistory | qualquer aparelho | corpo `{conversationId, beforeEntryId}` (L43338 `jxe`); carrega parte mais antiga |
| GET `/chat/threads` | threadPreviews | qualquer aparelho | prévia das outras conversas ("fios") |
| DELETE `/chat/history` | clearHistory | só Full control | apaga o histórico |
| POST `/chat/read` | read | só Full control | marca como lido |
| PUT `/chat/thread` | thread | só Full control | troca o fio ativo; corpo tem `slot` (inferido) |
| DELETE `/chat/thread` | clearThread | só Full control | limpa um fio |
| GET `/chat/attachments/{id}` | attachment | qualquer aparelho | baixa anexo |
| DELETE `/chat/entries/{id}` | deleteEntry | só Full control | apaga uma mensagem |
| DELETE `/chat/attachments/{id}` | deleteAttachment | só Full control | apaga anexo |

2.1 (observado) A regra de "Read-only" é dupla: no porteiro do relé (L43469) e dentro de `Bxe`, que recusa com "readOnlyDevice" qualquer rota que o core marque como `mutating` quando o aparelho é convidado (L43338: `s.mutating&&r.isGuest()?Ir(c.readOnlyDevice)`).

2.2 (observado) Mandar mensagem NÃO é rota de chat. É a rota comum `POST /api/terminals/{id}/prompt` (`terminalPrompt`, só Full control). Ela está no ramo POST do roteador (L43463, entre `parsePost` e `parsePut`). O corpo é `{text}` ou `{segments:[{text}|{attachmentId}]}`, mais `clientMessageId` opcional (`kge`/`vge`, L25704). Anexos entram antes por `POST /api/terminals/{id}/attachments` (`stageAttachment`).

2.3 (observado) O que o servidor faz com o prompt (L45337-45342): se `FT(terminal)` (está em chat), usa `Qxe` (caminho do chat); se não, usa `yve` (cola o texto no terminal e pronto). Esta é a ponte entre "terminal" e "chat".

2.4 (inferido) Chaves do retrato (só pedaços de texto no `maestri.exe`): `terminal, enabled, status, conversationId, unreadCount, entries, threads, activeSlot, turnInterrupted, canClear, appearance`. Valores de `status` (observado, L54160): `idle, working, needsAttention, interrupted, unavailable.notRunning, unavailable.unloaded`. Não consegui ver o formato exato de cada entrada do retrato (ver "Não achei").

### 3. De onde vêm as mensagens e o que muda para o agente

3.1 (observado, e corrige o enunciado) Os dois arquivos em `main/chunks` NÃO leem arquivos de transcrição de Claude Code, Codex ou outro. Eles leem o arquivo PRÓPRIO do Maestri, `transcript.jsonl`, uma linha JSON por mensagem: `{id, role:"user"|"agent", ts, kind:"message"|"progress"|"final"|"divider", text, segments, author:{agentType,name}}` (`chat-transcript-reader-B4luxoi-.js`: `_` decodifica, `S` valida kind, `N` valida role). O `search-worker` só junta as de kind `message` ou `final`, de trás para frente (`chat-transcript-search-worker-DCkqtX9I.js`). Logo, o chat não depende de qual agente é: depende de o agente chamar `maestri say`.

3.2 (observado) Onde ficam os arquivos: pasta `chats/<id da conversa>/transcript.jsonl` e `say/<id>.md` dentro da pasta de dados do Maestri (L35203-35206, L35436-35441; `chatsDir` L4492 sobre `dataRoot` L4461). A pasta de dados é a do `manifest.json` (provável `~/.maestri`; não abri nada lá). Ainda não existe `chats` lá hoje (só listei nomes). Inferido: aparece quando houver a primeira conversa.

3.3 (observado) Tipos de agente que o Maestri reconhece como autor: `claude_code, codex, gemini_cli, antigravity_cli, open_code, generic_shell, custom` (`wm`, L6576). É só rótulo do autor. Procurei trava do chat por tipo de agente e não achei (ver "Não achei").

3.4 (observado) Como a mensagem chega ao agente: o coordenador (`send`, L60038) grava a mensagem do usuário no transcript e depois `deliver` (L60518) pede um "plano de entrega" ao core e COLA o texto no terminal (`ptyManager.deliverPrompt`). O texto colado ganha um cabeçalho. Texto do cabeçalho (confirmado no `maestri.exe` e na skill):

    Below is a message from the user through Maestri Chat.
    Reply only via `maestri say`. If the maestri-chat skill isn't already loaded, load it first.
    thread: blue

3.5 (observado) O que o agente precisa fazer (skill `maestri-chat/SKILL.md`, igual à embutida no app em L58030-58085): responder SÓ com `maestri say` ("Terminal text does not reach the user"). Formas: `maestri say <<'EOF' ... EOF`, `maestri say 'curto'`, `--file`, `--attach`, `--progress` (aviso intermediário; o turno continua). O último `say` sem `--progress` fecha o turno. `maestri recall` lê o histórico do fio. Mensagem SEM o cabeçalho = o agente responde direto no terminal.

3.6 (observado) São sete fios por terminal, com nomes de cor (blue, purple, pink, red, orange, yellow, green na skill). `send` entrega SEMPRE no fio ativo (`l.activeSlot`, L60046-60049). O aparelho que manda precisa antes escolher o fio (`PUT /chat/thread`), e isso muda também a tela do dono (mesma "cara" do terminal).

3.7 (observado) Quando o terminal NÃO está em chat e o agente chama `say`, o `maestri.exe` devolve "This terminal isn't in Maestri Chat - just respond normally in the terminal." O app aceita `say` se o terminal está em chat, já entrou em chat, ou já tem histórico (`acceptsSay`, L60093-60098).

3.8 (observado) Ligar/desligar por Wire: SIM. `PUT /api/terminals/{id}/chat` (só Full control). Em `Uxe` caso "mode" (L43338): `enabled` obrigatório (se faltar, "invalidBody"); `enabled:true` chama `enterChatMode`, `false` chama `exitChatMode` (L60004, L60024). Se o corpo trouxer `showsShellWindow`, só esse ajuste é salvo e o liga/desliga NÃO roda. Nomes das chaves do corpo (`enabled`, `showsShellWindow`, `slot`) são inferidos pelas strings do core.

3.9 (observado) Outros caminhos para colocar um terminal em chat: (a) preset com "startInChatMode": terminal novo nasce em chat (L29466, L34549); (b) `POST /api/workspaces/{ws}/terminals` com `presetId` (e `appearance.startInChatMode` opcional) cria terminal já em chat (`zG`, L34495-34550); (c) inferido: ao substituir um terminal existente por um preset, o código aplica a cara do preset (L29405, trecho do "manager"; não vi a rota Wire que chega ali); (d) botão/atalho na janela. A rota de configurações do terminal (`terminalSettingsWrite`, `Ave` L34097) NÃO muda o modo chat (só tamanho/fonte do chat).

3.10 (observado) No preset, `maestroMode` e `startInChatMode` são campos separados (L43496, L30564). Não achei amarra entre Maestro Mode e chat.

### 4. Cliente de terceiros: mandar e receber

4.1 (observado) Autenticação: `Authorization: Bearer <token>`; em GET e no WebSocket também vale `?token=<token>` na URL (`Gp(e)??searchParams.get("token")`, L47328, L43475). Há conferência do cabeçalho Host (`lK(e.headers.host, advertisedNames)`, "Forbidden host", L43475): o cliente deve usar um nome/endereço que o Maestri anuncia.

4.2 (observado) Entrega ao vivo: `GET /api/terminals/{id}/chat/stream` abre WebSocket. Cada vez que o chat daquele terminal muda, o servidor refaz o retrato e manda um texto JSON `{"type":"chat","snapshot":{...}}`, só se for diferente do anterior (`ChatSockets.push`, L43338). O cliente só precisa responder `ping` com pong (L43482). Também dá para ler por polling em `GET /chat`.

4.3 (observado) Cadeia da resposta do agente até o cliente: `maestri say` -> `appendReply`/`persistReply` (L60127-60165) grava linha `{role:"agent", kind:"final"|"progress"...}` no transcript -> `drawReply`/`drawEntry` (L60478-60500) emite evento "append" -> `chatWire.coordinator.onEvent -> chatSockets.changed` (L46947) -> WebSocket manda o retrato novo. Texto vem como texto (campo `text` da entrada; imagens/arquivos como `segments` com id de anexo).

4.4 (observado) Como o cliente liga a pergunta à resposta: manda `clientMessageId` (uuid) no prompt; o servidor guarda por um tempo o par entrada-do-usuário -> clientMessageId (`ChatSendCorrelations`, L43338) e devolve a lista `correlations` no retrato. Entradas de resposta têm `kind:"final"` (fecha) ou `"progress"` (parcial); `status` volta a `idle` quando acaba (inferido pela lista de status e por `drawReply`, que aplica o evento "reply" com `replyKind`).

4.5 Sequência provável (observado nas partes de código; "inferido" onde marcado):
1. `GET /api/info` (público) confere `terminalChat` nas capacidades. (observado)
2. Parear e obter token Full control. (fora desta fatia; só Full control manda prompt)
3. Achar o id do terminal do Maestro (feed `GET /api/workspaces`/feed; fora desta fatia).
4. `GET /api/terminals/{id}/chat` e ver `enabled` e `status`. (campos: inferido)
5. Se `enabled` falso: `PUT /api/terminals/{id}/chat` com `{"enabled":true}`. (corpo: inferido)
6. Se o fio ativo não é o do Jarvis: `PUT /api/terminals/{id}/chat/thread` com `{"slot":N}`. (corpo: inferido)
7. Abrir `GET /api/terminals/{id}/chat/stream?token=...` (WebSocket) e ler `{"type":"chat","snapshot"}`. (observado)
8. `POST /api/terminals/{id}/prompt` com `{"text":"...","clientMessageId":"<uuid>"}`. (observado)
9. Esperar no stream uma entrada `role:"agent"` com `kind:"final"` depois da entrada do usuário com o mesmo `clientMessageId`. (inferido)

4.6 (observado + inferido) Nuvem: nada no caminho do chat chama a internet. Os únicos endereços do fabricante no JavaScript são de atualização (`updates.maestri.dev`, L40355, L45925). O registro de "push" (`pushRegistration`) é rota separada para celulares e não é usada por chat via WebSocket. Conta/licença: `licenseDecided()` é checada em outras rotas (portais, L43482); não vi essa checagem no caminho do chat. Isso é "inferido por ausência"; ver "Não achei".

### 5. As duas respostas decisivas

D1 (observado na cadeia; inferido nos nomes exatos das chaves) O chat dá ao cliente de terceiros a resposta do agente como texto estruturado: uma entrada com `role:"agent"`, `kind`, `text`, `ts`, `id`, mais `status` e `correlations`, entregue por WebSocket ou por polling. Isso é melhor do que ler a tela do terminal.

D2 (observado) O terminal do Maestro precisa (a) estar em modo chat (`prefersChatMode` verdadeiro) e (b) o agente (Claude Code) precisa responder com `maestri say` quando a mensagem tem o cabeçalho (a skill `maestri-chat` já está instalada em `~/.claude/skills/maestri-chat`). Hoje, com o terminal na cara "Terminal", o prompt vai cru para o terminal e a resposta NÃO fica estruturada. A virada pode ser feita por `PUT /chat {"enabled":true}`, pela janela, ou pelo preset "Empresa - Maestro" com `startInChatMode` (este só vale para terminal novo ou reaplicação do preset).

## O que não achei

- Formato exato do retrato (`snapshot`) e das entradas dele. Busca: strings `entries`, `kind`, `role`, `text` no `maestri.exe` (vêm em pedaços de 8 bytes) e no JavaScript (`wireSnapshot`, L54235, só repassa). O core Swift monta o JSON e não há esquema no JavaScript. Para fechar: o controlador faz `GET /api/terminals/{id}/chat` num terminal de teste.
- Corpo JSON exato de `PUT /chat`, `PUT /chat/thread`. Busca: `chatWireGuard` no JavaScript (L54200: só repassa o corpo ao core). As chaves `enabled`, `showsShellWindow`, `slot` aparecem só como strings do core.
- Trava do chat por tipo de agente. Busca: `ChatMode`, `startInChatMode`, `agentType` perto de `chat`, `supportsChat`, no `index.linhas.js`. Nada. Em código minificado, resultado vazio não prova ausência.
- Limites de tamanho (`maxPromptTextBytes`, `maxPromptSegments`, `correlationWindowSeconds`, `pageCap`). São valores que o core entrega em `protocol()` (L54167 `parseProtocol`); não estão no JavaScript.
- Cabeçalho completo com todos os atributos (o exemplo da skill tem `thread: blue`; a ajuda do CLI fala em "atributo `thread` em cada tag de mensagem"). O texto exato do plano de entrega é montado no core.
- Pasta de dados real (`VB()`, `dataRoot`). Não segui até o fim; `~/.maestri` é a candidata (tem `manifest.json`). Não abri nada lá.
- Checagem de licença/conta no caminho do chat: busca por `licenseDecided`, `isLicensed` perto de `handleChatRequest`/`Bxe`. Nada, mas ausência em código minificado não prova.
- Nomes dos sete fios: a skill diz blue, purple, pink, red, orange, yellow, green; no `maestri.exe` apareceu também "graphite" (pode ser de outra lista de cores). Não resolvi.

## Não sei

- Se, com o Maestro (Claude Code com Maestro Mode) em modo chat, ele sempre obedece ao cabeçalho e usa `maestri say`. Só teste real mostra.
- Se `maestri say` fora de um pedido (turno "não solicitado") faz o terminal entrar em chat sozinho. O código tem o efeito `enterChatMode` na lista de efeitos (L54160 `Tze`, L60502-60516), mas a regra de quando dispara está no core.
- O que o dono perde na janela quando o terminal fica na cara "Chat" (digitar direto no terminal passa a ser pela caixa do chat; `showsShellWindowDuringTurns` mostra o terminal durante o turno).
- Se dois "donos" (o dono na janela e o Jarvis) mexendo no fio ativo se atrapalham. O código mostra que o fio ativo é um só por terminal.
- Como o Jarvis acha o id do terminal do Maestro e obtém o token (outras fatias).

## O que isto muda no desenho

- Use o chat como canal de volta: Jarvis manda `POST .../prompt` e escuta o WebSocket `.../chat/stream` esperando uma entrada `agent` com `kind:"final"`. Isso dá texto limpo, sem ler tela de terminal.
- O Maestro precisa ser trocado para modo chat (uma vez): `PUT .../chat {"enabled":true}` com token Full control, ou ligar na janela. Alterar só o preset não muda terminal já existente.
- O Maestro (Claude Code) precisa obedecer ao cabeçalho e responder por `maestri say`. A skill já existe. Vale pôr no preset "Empresa - Maestro" uma frase reforçando isso, e testar com uma pergunta simples antes de depender.
- Reserve um fio (cor) para o Jarvis e fixe-o com `PUT .../chat/thread` antes de cada envio; use `clientMessageId` para casar pergunta e resposta; trate `progress` como andamento e `final` como fim.
- Guarde o token com o mínimo de poder: ler o chat funciona com aparelho Read-only, mas mandar mensagem exige Full control. A URL do WebSocket leva o token (`?token=`); usar só em 127.0.0.1.
- Antes de construir: o controlador deve conferir com um terminal de teste o formato real de `GET .../chat` e do prompt de volta (itens "Não achei" 1 e 2).
