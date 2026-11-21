# Conferência I:A2 (doc pública do Wire contra o estudo B)

Veredito: CONFIRMADA, com duas ressalvas.

## Como conferi
- Busquei de novo a página https://www.themaestri.app/en/docs/wire (1.104 linhas, 146 mil caracteres) e a página /en/docs/chat. Não usei o relatório do investigador como prova.
- Li B-maestri-publico.md, linhas 27 e 94.
- Nenhuma chamada a Maestri ou localhost. Nenhum arquivo secreto.

## Ponto 1: POST /prompt "só digita" e a resposta viria do terminal
- B, linha 94 (seção "Não sei"): "O que li sugere que não: o POST só digita o texto; a resposta teria que ser lida pelo fluxo do terminal." Observado.
- B nunca abriu /docs/chat: a palavra "chat" só aparece na linha 44 de B, sobre o app de celular. Observado.
- Doc Wire, seção "Terminal chat" (linhas 544-578): "Sending still goes through POST …/prompt" e a resposta volta como `ChatEntry` com `role: user | agent`, por `GET …/chat` e pelo socket `…/chat/stream`. Observado.
- Doc /docs/chat: "the agent answers in words" e "the agent hands Maestri what it wants to say, instead of Maestri reading its output". Observado.
- Então existe via oficial de resposta fora do fluxo de bytes do terminal. O ponto de B está corrigido.

## Ponto 2: aprovação e rotinas "dependem da janela"
- B, linha 27, diz que a doc "diz" isso e depois chama de "inferência fraca". Observado.
- Doc, linha 796: rotinas rodam "through the same scheduler its own window drives". Isso diz que a mesma engine serve a janela e o Wire. Não diz que precisa da janela aberta. Observado.
- Doc, linha 811 (aprovações do Computer Use): "the host shows its approval card". Também não cita dependência de janela. As respostas do celular "count as pressing the card's button on the host". Observado.
- Busca por window, tray, background, quit, sleep, awake, screen no texto todo: nada que diga "precisa da janela aberta" ou "funciona com a janela fechada". Uma busca vazia não prova ausência, mas o texto foi lido inteiro nesses trechos.

## Ressalvas (o que a afirmação deixa de dizer)
1. "Contradiz" é forte para o ponto 2. A doc não contradiz B: ela é muda. B errou ao escrever que a doc "diz" que depende da janela. O certo é "a doc não diz nem que depende nem que não depende". A pergunta continua aberta e só o teste vivo (Maestri na bandeja) responde.
2. O chat só traz a resposta se a "face chat" do terminal estiver ligada (`PUT …/chat {enabled:true}`) e o agente entregar o texto pela skill de chat. A doc diz: "Terminal output is never parsed into chat messages" (linha 574). Se o Maestro não usar a skill, o chat fica vazio. Isso não foi testado.

## Itens confirmados de passagem
- Chat com capacidade `terminalChat`, GET/WS/histórico, enviar por POST /prompt: observado nas linhas 544-578.
