# Conferência da afirmação E:E1 (enviar pedido pelo Wire)

Veredito: **refutada (a fonte diz algo mais estreito)**. Quase tudo bate, mas só para terminal SEM "face de chat". A afirmação fala como se fosse sempre assim.

## O que procurei
- A rota `prompt` no roteador, o método aceito, a regra de dono, a leitura do corpo, o handler e a escrita no terminal.
- Arquivo: `asar/out/main/index.linhas.js` (abaixo "L:"), mais `tabela-permissoes.txt`.

## O que achei
1. **Só POST.** observado. `case"prompt":return{kind:"terminalPrompt"...}` fica dentro de `GMe` (L:43463), e `pv` só chama `GMe` para POST: `case"POST":return GMe(n)` (L:43463). Rota nula vira 404: `if(s===null){this.writeError(n,404,"Not found")` (L:47233-47235).
2. **Só dono, com Bearer.** observado. `terminalPrompt:{access:"owner",scope:"terminal"}` (tabela-permissoes.txt:102). Sem token: `status:401` (L:47472-47473). Read-only: `if(kK(e)&&this.isGuest(n.id))return{status:403,...}` (L:47475), mensagem "This device has read-only access" (L:43451 NMe). Token por `?token=` só vale para GET (L:47255), então POST precisa do cabeçalho.
3. **Corpo.** observado. `kge` lê só `clientMessageId`, `text`, `segments`; `text` e `segments` juntos = corpo inválido (`if(o!==null||!Array.isArray(s))return null`); cada segmento é `text` ou `attachmentId` (L:25704). Não há campo de Enter/submit no leitor (inferido: campos extras são ignorados).
4. **Resposta 200 {"ok":true}.** observado. `function K(t={ok:!0}){return{kind:"json",value:t}}` (L:25701).
5. **Caminho simples (sem face de chat): "colado", não "entendido".** observado. `handleTerminalPrompt` faz `await t.deliverPrompt(r,d)` e depois `K()` (L:34006-34009); `deliverPrompt` termina em `Promise.race([s,a])`, e `s` resolve logo após a primeira escrita (`this.writeIfCurrentPty(e,l,d.data),o()`), antes do resto e da confirmação (L:25260).
6. **Nova tentativa de Enter pelo Maestri.** observado. `confirmSubmitted` escreve `"\r"` ("submit follow-up Enter", L:25262). O plano de escrita (inclusive bracketed paste e o Enter inicial) vem de um "planner" do core nativo: `bracketed:c.headless.bracketedPasteMode` (L:25260). O conteúdo do plano não está no JS: inferido.
7. **Sem checagem de ocupado no caminho simples.** observado. `yve` só recusa terminal inexistente, parado, corpo ruim (L:33986-34009). As entregas ficam em fila por terminal (`inDeliveryLine`, L:25260), não são recusadas.

## Onde a afirmação erra (o que é mais estreito)
8. **Há um segundo caminho.** observado. No handler: `if(c!==null&&FT(c.terminal)){... Qxe(...)}` senão `yve(...)` (L:45337-45342). `FT` = `showsChatFace` = `prefersChatMode ?? startInChatMode` e não descarregado (L:5020-5025).
9. **No caminho de chat o 200 NÃO quer dizer "primeira escrita no PTY".** observado. `Qxe` manda por `e.coordinator.send(l,f,h,m)` e devolve `K()` só se `p.accepted`; senão 503 ou `notAcceptingMessages` (L:43338). Ou seja, ali existe uma recusa "não aceita mensagens agora". O `clientMessageId` só é usado neste caminho (`n.add(m,d.clientMessageId,...)`, L:43338); no caminho simples ele é lido e descartado (L:33986-34009).

## O que não achei
- Os limites `maxPromptTextBytes` e `maxPromptSegments`: vêm do core (`s.refusals`, `t.maxPromptTextBytes`, L:25704), não do JS.
- As regras de aceitação do `coordinator.send`: só vi `cause:"notAccepting"` e `"coreUnavailable"` (L:59842-59845). Busca: `notAccepting|accepted:!1` no bundle principal. Busca vazia em código minificado não prova ausência.

## Não sei
- Se o terminal "Empresa · Maestro" está com face de chat. Isso decide qual caminho vale.

## O que isto muda no desenho
- Antes de enviar, o Jarvis precisa saber se o terminal do Maestro tem face de chat (campo `chatPreview` no cartão).
- Sem face de chat: 200 = texto colado; confirmar entrega lendo a tela depois.
- Com face de chat: 200 = aceito pela conversa; pode vir recusa `notAcceptingMessages`; `clientMessageId` serve para casar resposta.
- Em ambos: só token de dono (Full control) no cabeçalho Bearer, só POST.
