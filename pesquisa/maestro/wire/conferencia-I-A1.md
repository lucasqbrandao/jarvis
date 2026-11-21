# Conferência I:A1 — resposta do agente pelo chat do terminal

Veredito: CONFIRMADA (com duas ressalvas pequenas, abaixo).

## O que refiz, direto da fonte
Fontes primárias: página do fabricante https://www.themaestri.app/en/docs/wire (baixei de novo, 1.105 linhas)
e https://www.themaestri.app/en/docs/chat; e o código do app (index.linhas.js).
Nenhuma requisição ao Maestri/localhost. Nenhum arquivo secreto aberto.

## Cada parte da afirmação
1. Rotas. Observado, doc Wire, tabela "Terminal chat" (linhas 550-556 do texto):
   `GET /api/terminals/{id}/chat` = ChatSnapshot; `WS .../chat/stream?token=...` = "an immediate
   {"type":"chat","snapshot":ChatSnapshot} text frame, then a replacement snapshot whenever the observed
   state changes"; `GET .../chat/history` = "the whole retained transcript". Capacidade `terminalChat` (linha 189).
2. Snapshot substitui, não soma. Observado, doc (linha 576): "do not merge snapshots as append-only events".
   Código confirma: index.linhas.js:43338 monta `{type:"chat",snapshot:...}` e só envia se `a!==r.lastSnapshot`.
3. ChatEntry. Observado, doc (linha 568): `role: user | agent`, `kind: message | progress | final | divider`.
   Código: index.linhas.js:20218 `Cae=["user","agent"],Tae=["message","progress","final","divider"]`.
4. Envio em POST .../prompt. Observado, doc (linha 574): "Sending still goes through POST …/prompt".
   Código: tabela-permissoes.txt tem `terminalPrompt:{access:"owner",scope:"terminal"}`.
5. Saída do terminal não vira chat. Observado, doc (linha 574): "Terminal output is never parsed into chat
   messages; only the coordinator's canonical transcript is synchronized." Em /docs/chat: "the agent hands
   Maestri what it wants to say, instead of Maestri reading its output" e "any CLI that can load a skill and
   run a shell command".
6. Ligar a face chat. Observado, doc (linha 552): `PUT /api/terminals/{id}/chat` `{enabled, showsShellWindow?}`.
   Código: index.linhas.js:43470, rota `PUT ` (sem sufixo) está na lista "só dono" (owner-only); GET e GET/POST history não.
7. "A doc não diz como a skill é instalada nem o que o history devolve com a face chat desligada."
   Observado como ausência: a página Wire não contém a palavra "skill"; a página chat só diz "can load a skill".
   Sobre face desligada, a doc só diz que leituras e socket "stay available while the process is stopped"
   (linha 546), que é sobre processo parado, não sobre face desligada. Busca: palavras skill, enabled, history,
   notRunning, unloaded nas duas páginas. Ausência em doc lida inteira é razoável; não é prova de que o app não faz.

## Ressalvas (não mudam o veredito)
- A frase "só contém o que o agente entrega via skill" junta duas páginas: "never parsed" está na Wire,
  "skill e shell" está em /docs/chat. Ambas existem; a segunda é texto de apresentação, não contrato de rota.
- "O modo documentado" é leitura razoável, mas a doc não diz que é o único: existem também o feed de bytes
  do terminal (capacidade terminalStreaming). O chat é o único que entrega a resposta já limpa.
- Detalhe novo útil: POST .../chat/history NÃO é pedido de leitura da transcrição; é pedido de "página anterior"
  e responde `{ok}` (a resposta chega no próximo snapshot do socket). Quem quiser a transcrição inteira usa GET.

## Limite
O roteamento de fato dos caminhos /chat/* é resolvido por um núcleo externo (`chatWire.core.wireRoute`,
index.linhas.js:43338), não por strings no bundle; por isso a tabela de permissões extraída não tem as rotas
de chat. Os caminhos vieram da doc; o código confirma só o comportamento (frame, kinds, dono-só no PUT).
