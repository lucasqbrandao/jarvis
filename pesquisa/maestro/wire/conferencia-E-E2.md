# Conferência E:E2 — resposta do agente pelo chat

Veredito: **confirmada, com ressalvas** (o núcleo vale; três pontos são mais estreitos do que o texto diz).

## O que procurei
- No código principal (index.linhas.js): o leitor da entrada de chat, as rotas `/api/terminals/{id}/chat`, o envio de pedido com `clientMessageId`, a regra da "face de chat", e o registro das respostas de `maestri say`.
- Termos: `"chat"`, `clientMessageId`, `"final"`, `acceptsSay`, `terminalPrompt`, `showsChatFace`. Também a tabela de permissões.

## O que achei
1. **Formato da entrada (observado).** index.linhas.js:20218 `Cae=["user","agent"],Tae=["message","progress","final","divider"]`; :20240-20245 entrada com `id, role, ts, kind, text, segments`, e opcionais `clientMessageId, authorName, agentType`. Ressalva: esse leitor se chama `readRemoteChatEntry` (:20256), é o lado cliente do próprio Maestri. Quem monta a resposta no servidor é `core.wireSnapshot` (:43338), fora deste JavaScript. O formato no fio é inferido por esse leitor.
2. **Rotas de chat (observado).** :43338 `isChatWirePath`: `api/terminals/{id}/chat...`. Rotas em `runRoute` (:43338): snapshot, mode, thread, clearThread, clearHistory, deleteEntry, read, history, threadPreviews, loadHistory, attachment. WebSocket manda `{type:"chat",snapshot}` (:43338, classe `ChatSockets`). Essas rotas NÃO estão na tabela de permissões; o portão é próprio (`answerChatRequest`, :43338): precisa estar pareado; aparelho só-leitura é barrado só em rota que altera.
3. **Correlação do pedido (observado, mais estreito).** :45335-45340 `case"terminalPrompt"`: só vai para o caminho de chat se `FT(c.terminal)` (face de chat visível). Lá, `n.add(m,d.clientMessageId,a.correlationWindowSeconds)` (:43338, `answerChatPrompt`). Ressalvas: (a) a ligação é entre o id da entrada do **pedido** e o `clientMessageId`, entregue numa lista `correlations` {entryId, clientMessageId} do snapshot; a resposta do agente não carrega o id; (b) vale só por uma janela de tempo (`correlationWindowSeconds`, :54401) e fica na memória.
4. **Sem face de chat o id é jogado fora (observado).** :33986-34010 `handleTerminalPrompt` lê o pedido, mas só digita o texto no terminal (`deliverPrompt`). Nenhuma correlação.
5. **`maestri say` grava entrada do agente (observado).** :54617-54620 `chatAppendReply` aceita só `kind` `progress` ou `final`; :60149 grava `role:"agent",kind:e.kind`. A skill (:58031-58070) manda responder com `maestri say` e usar `--progress` para aviso no meio. Que `say` simples vira `final` é **inferido** (o CLI é binário à parte).
6. **Regra da face de chat (observado).** :5020-5025 `prefersChatFace = prefersChatMode ?? startInChatMode ?? false`; `showsChatFace = prefersChatFace && !isUnloaded`.
7. **`maestri say` aceita mais casos (observado, diverge do texto).** :60093-60098 `acceptsSay` é verdadeiro se a sessão já entrou em modo chat, OU a face está preferida, OU já existe histórico de chat. Ou seja, "exige face ligada" vale para o **envio correlacionado**, não para o say.
8. **Ler o chat não tem portão de face no JS (observado).** `chatSnapshot` (:43338) só lê a conversa ativa e passa `prefersChatMode` ao core. Se o core recusa sem modo chat, não sei.
9. **O modo chat pode ser ligado pela Wire (observado).** rota `mode` chama `enterChatMode` / `exitChatMode` (:43338). É rota que altera (exige dono).

## O que não achei
- Prova de que "sem chat só há stream ANSI ou preview". Procurei na tabela por text, scroll, buffer, output, snapshot, preview, stream, transcript, history: nada de leitura de texto do terminal. Código minificado: busca vazia não prova ausência.

## Não sei
- O formato exato que o core devolve no GET (o core está fora deste JS).
- Se o Maestro está hoje em modo chat (não sondei, por regra).

## O que isto muda no desenho
- O caminho bom é: Maestro com face de chat ligada, pedido por `terminalPrompt` com `clientMessageId`, resposta lida no chat.
- A correlação marca o pedido, não a resposta: o Jarvis acha a resposta pelas entradas do agente depois do pedido, até um `final`.
- A correlação expira; o Jarvis deve guardar o id da entrada do pedido assim que ela aparecer.
- Dá para ligar o modo chat pela própria Wire (rota `mode`), com token de dono.
