# Conferência da afirmação F:A1 (resposta do agente chega ao Jarvis pelo chat)

Veredito: **refutada só num detalhe**. A cadeia principal está certa. Um ponto está errado: o `say` não grava `kind:"message"`. Um outro ponto é dedução: o nome exato `/chat/stream`.

## O que procurei
- Refiz o caminho no código principal (`index.linhas.js`), sem usar o relatório F-chat.md como prova.
- Busquei: `appendReply`, `chatAppendReply`, `newEntry`, `transcript.jsonl`, `drawEntry`, `onEvent`, `ChatSockets`, `isChatWirePath`, `chatSnapshot`, `snapshotAnswer`, `chatRouteIsOwnerOnly`.
- Li só os textos de ajuda do `resources/cli/maestri.exe` (sem executar o programa) para ver as opções do `maestri say`.
- Não mandei nada para a porta 7434. Não abri nenhum arquivo secreto.

## O que achei
1. (observado) O `say` só aceita dois tipos: progresso ou final. `index.linhas.js:54618-54619`: `case"chatAppendReply":{const o=C(n.kind);if(o!=="progress"&&o!=="final")throw cm(e,"kind");`. A ajuda do CLI diz o mesmo: `maestri say "text" | --file [path] | --progress` (sem `--progress`, a resposta é final). **O tipo `message` existe na lista geral** (`index.linhas.js:20218`: `Tae=["message","progress","final","divider"]`), mas o `say` não o usa. É aqui que a afirmação erra.
2. (observado) A resposta vira uma entrada com campos fixos. `index.linhas.js:60148-60149`: `rI({role:"agent",kind:e.kind,text:...,segments:o,author:...})`. Em `index.linhas.js:60761`, a função `newEntry` acrescenta `id` (em maiúsculas) e `ts` (em segundos).
3. (observado) A entrada é gravada no `transcript.jsonl` da conversa. `index.linhas.js:60155` chama `this.deps.store.append(s,e.conversationId)`. `index.linhas.js:35210-35213` mostra que o append prepara `transcriptPath`. `index.linhas.js:35438`: `O(this.conversationDirectory(e),"transcript.jsonl")`.
4. (observado) Depois disso o app emite um evento `append`. `index.linhas.js:60156` chama `drawReply`, que chama `drawEntry` (`60501`). `index.linhas.js:60479-60480`: `this.emit({kind:"append",conversationId:n.id,entry:...})`. Uma resposta `progress`/`final` também muda o estado da conversa (`60494-60498`).
5. (observado) Os dois lados usam o mesmo objeto. `index.linhas.js:64384` cria `Le=new sqe(`. A classe `sqe` vai de `59854` a `60792` e contém `onEvent` (59882), `emit` (60729), `appendReply` e `drawEntry`. `64387` liga as chamadas do core a `Le`. `64692-64693` faz `chatWire:{core:ne.chat,coordinator:Le,...}`.
6. (observado) O Wire escuta esse evento. `index.linhas.js:46947`: `e.chatWire.coordinator.onEvent(n=>this.chatSockets.changed(n))`. Em `43338`, o filtro `chatEventTouches` deixa passar `append` quando a conversa pertence ao terminal assistido.
7. (observado) A cada mudança, o servidor monta o retrato inteiro de novo e manda. Ele não manda só a novidade. `index.linhas.js:43338` (`ChatSockets.push`): `const a=ur({type:"chat",snapshot:s.built.snapshot});a!==r.lastSnapshot&&(...ja(n.socket,io("text",...)))`. Só envia se o retrato mudou.
8. (observado) O `GET` sem subcaminho devolve o mesmo retrato. `index.linhas.js:43338`: `case"snapshot":return yb(t,yd)`. `yb` chama `FA` (`chatSnapshot`), a mesma função do WebSocket. `index.linhas.js:43473` (`chatRouteIsOwnerOnly`): `case"GET ":` retorna falso. Isso quer dizer que qualquer aparelho pareado pode ler, inclusive "Read-only".
9. (observado) Quem monta o retrato é o programa nativo (core), não o JavaScript. `FA` repassa `entries:d.entries` a `e.core.wireSnapshot({...})` (`index.linhas.js:43338`). Por isso, o formato do JSON (nomes das chaves) não pode ser visto no JavaScript.
10. (inferido) O caminho exato `/api/terminals/{id}/chat/stream`. O JavaScript só confere o começo: `e[0]==="api"&&e[1]==="terminals"&&e[3]==="chat"` (`isChatWirePath`, `index.linhas.js:43338`). Quem escolhe a rota do WebSocket (`isUpgrade:!0`) é o core. O texto `/stream` existe no `maestri.exe`, mas `chat/stream` inteiro não aparece.

## O que não achei
- O texto `chat/stream` inteiro. Procurei em todo o `asar/out` e no `maestri.exe` (`grep -a`). Não achei. Em código Swift, textos curtos ficam guardados em pedaços. Por isso, não achar não prova que não existe.
- Nenhuma rota de chat está em `tabela-permissoes.txt` (busquei `chat`: 0 linhas). O chat tem um porteiro próprio (`answerChatRequest`, `index.linhas.js:43338`).

## Não sei
- Se o retrato traz o `text` da entrada sem mudanças. O JavaScript entrega as entradas ao core, mas o JSON final não aparece no código.
- Como o `maestri say` chega a `chatAppendReply`. Esse trecho passa pelo core nativo. Os nomes `chatAcceptsSay`, `sayFilePath` e `chatAppendReply` (`index.linhas.js:54585`) sugerem esse caminho.

## O que isto muda no desenho
- O Jarvis pode ouvir o chat pelo WebSocket, e um aparelho "Read-only" já serve para isso.
- Fim da resposta = entrada `role:"agent"` com `kind:"final"`. As entradas `progress` são avisos no meio do caminho. Não espere `message` vindo do agente.
- Cada mensagem do WebSocket traz o retrato inteiro. O Jarvis precisa comparar com o anterior pelo `id` das entradas.
- Antes de programar, o controlador precisa testar ao vivo duas coisas: a rota exata do WebSocket e o formato do retrato.
