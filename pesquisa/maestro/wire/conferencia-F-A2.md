# Conferência da afirmação F:A2 (chat do Maestro)

Veredito: **confirmada, com duas ressalvas pequenas**.

## O que procurei
- No código principal (index.linhas.js): a rota `terminalPrompt`, as funções `FT`/`Qc`, a rota de chat `mode`, `enterChatMode`/`exitChatMode`, o portão de "só leitura", a criação e a troca de terminal com preset.
- No código da janela (renderer/assets/PresenceCursor-BukIyEIe.js): quem chama `PUT .../chat`.
- O texto da skill `maestri-chat` embutido no bundle, e a string do cabeçalho dentro do `cli/maestri.exe` (só li o texto do arquivo, não executei nada).

## O que achei
1. **observado** — O POST /prompt escolhe o caminho pela "cara" do terminal. index.linhas.js:45339-45342: `if(c!==null&&FT(c.terminal)){ ... Qxe(...chatWire...) ... return} ... yve(...)`. A rota é `/api/terminals/{id}/prompt` (43463: `case"prompt":return{kind:"terminalPrompt"`), e só o Full control pode usar (tabela-permissoes.txt:102 `terminalPrompt:{access:"owner"`).
2. **observado** — "Cara chat" quer dizer `prefersChatMode`, depois `startInChatMode`, e o terminal não pode estar descarregado. 5020-5024: `return t.prefersChatMode??t.startInChatMode??!1` e `return Qc(t)&&!t.isUnloaded`.
3. **observado** — Com o terminal na cara Terminal, o texto vai cru para o terminal. `yve` (33986-34006) monta o texto e chama `t.deliverPrompt(r,d)`. O `deliverPrompt` (25260) escreve no PTY. Não cria nenhuma mensagem de chat.
4. **observado** — Com a cara chat, o texto vira mensagem de chat. `Qxe` (43338) chama `e.coordinator.send(...)`, e o `send` (60038-60060) grava a mensagem do usuário na conversa (`role:"user",kind:"message"`) e depois a entrega ao agente.
5. **observado** — O agente precisa responder com `maestri say`. Texto da skill no bundle (58027-58038): o cabeçalho "Below is a message from the user through Maestri Chat" e "Reply only via `maestri say`. Terminal text does not reach the user." O mesmo texto de cabeçalho está dentro de `resources/cli/maestri.exe`. A resposta entra na conversa pela requisição `chatAppendReply` (54617-54621), que chama `appendReply` e grava `role:"agent"` (60127-60149). Há também uma resposta `notInChat` (54595) para quem usa o say fora do chat.
6. **observado** — Dá para ligar a cara chat pelo Wire com `PUT /api/terminals/{id}/chat` e corpo `{enabled:true}`. Na janela: `function Au(e,t,n){const r={enabled:n};return w(e,S("PUT",z(t),r),Kt)}o(Au,"setChatMode")` e `z(e)` = `${F(e)}/chat`, com `F(e)` = `/api/terminals/${e}` (PresenceCursor-BukIyEIe.js:22). No servidor, a rota `mode` chama `enterChatMode`/`exitChatMode` (43338). O `enterChatMode` grava `prefersChatMode:!0` (60004-60013).
7. **observado/inferido** — Só o Full control consegue mudar. Portão local (43338, Bxe): `s.mutating&&r.isGuest()?Ir(c.readOnlyDevice)`. Guarda do relay (43473, `chatRouteIsOwnerOnly`): `case"PUT ":...return!0`. Quem traduz "PUT /chat" para a rota `mode` é o núcleo (`e.core.wireRoute`, fora do JavaScript). Isso eu deduzi pelo cliente da janela, não vi a tabela do núcleo.
8. **observado** — A janela também liga e desliga: IPC `R.chatEnter` → `chatCoordinator.enterChatMode` (43291).

## Ressalvas (onde o código diz algo mais estreito ou diferente)
- **Ressalva 1 (preset).** "Preset startInChatMode só vale para terminal novo" não é bem assim. Existe um caminho de *substituição* (replace), usado pelo gerente pela ferramenta `maestri`: ele aplica um preset a um terminal que já existe e chama `enterChatMode` ou `exitChatMode` conforme o preset (29355 `const wo=ED(Se.agentPresets,ot.presetId)` e 29405 `await(wo.startInChatMode?t.chatFace.enterChatMode(...):t.chatFace.exitChatMode(...))`). Num terminal que já existe, mudar só o preset não muda a cara: o terminal guarda o próprio `prefersChatMode` (6976). Essa parte é **inferida**.
- **Ressalva 2 (corpo do PUT).** Se o corpo levar também `showsShellWindow`, a rota `mode` NÃO troca a cara: só grava a opção da janela do shell (43338: `u===void 0?await(n.enabled?...enterChatMode...):await o.workspaceStore.updateTerminalChat(l,{showsShellWindowDuringTurns:u})`). Para virar a cara, mande só `{enabled:true}`.

## O que não achei
- A tabela do núcleo que liga método e caminho à rota `mode`. Ela não está no JavaScript (`e.core.wireRoute`). Procurei por `route:"mode"`, `"enabled"` e `showsShellWindow"` no bundle principal. Não achar isso no código minificado não prova que não existe.

## Não sei
- Se o Claude Code do Maestro sempre segue a skill e responde com `maestri say`. Isso depende do agente, não do Maestri.

## O que isto muda no desenho
- O Jarvis só recebe respostas estruturadas se o terminal do Maestro estiver na cara chat.
- Para ligar a cara chat, use `PUT /api/terminals/{id}/chat` com `{enabled:true}` e nada mais no corpo. Precisa de pareamento Full control.
- Na cara Terminal, o /prompt só "digita" no terminal, e a resposta teria que ser lida da tela.
