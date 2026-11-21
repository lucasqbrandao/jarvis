# Conferência H:A1 — janela escondida e o Wire

Veredito: CONFIRMADA, com duas condições que o relatório original não destacou.

## O que conferi (refiz do código, não só do relatório)
Tudo em index.linhas.js.

1. observado: o servidor HTTPS nasce no processo principal. `createServer as O6` do node:https (linha 78); `O6({key,cert,minVersion:"TLSv1.2"})` na linha 46989, dentro da classe KUe (46833). Instância `new KUe` na 64683.
2. observado: o servidor liga ou desliga pela preferência, não pela janela. `syncWithPreferences` (46952) lê `settingsStore.getRemote()`; se `!enabled`, para. É chamado na 64743, antes de criar a janela (64832).
3. observado: PTY e emulador ficam no principal. `emitFeed` grava no `headless` (xterm headless) e avisa os ouvintes de dados (25256). `@xterm/headless` importado na 25060 e 25223. `attach()` lê `headless.serializeLive()` (25238). (A linha 25240 citada para node-pty é o spawn; o import está na linha 31.)
4. observado: prompt não toca a janela. `handleTerminalPrompt` (33986-34010) só usa `ptyManager.isRunning`, `deliverPrompt`, `clearAttention`, `markFeedDirty`. `deliverPrompt` do Wire = `ptyManager.deliverPrompt` (46924). O plano de entrega e o "Enter de confirmação" vêm do processo "core" (25234, 25260, 54845), não do renderer. O caminho com imagens (`LG`, 34022) só usa caminho de arquivo/WSL/Docker, sem janela.
5. observado: stream não toca a janela. `TerminalStreamHub` (43473) assina `ptyManager.onData` e `onGeometry`; escreve no socket; entrada vai a `ptyManager.write/writeFromPerson`.
6. observado: feed não toca a janela. `FeedSockets.pushSnapshot` (43338-43346) usa `host.feed.snapshot`; `Kbe` (46891) recebe workspaceStore, ptyManager, previewLines (core, 64702) e atenção/trabalho vindos de `onActivity` (46943). O core recebe a saída do PTY direto do principal (59544).
7. observado: esconder só esconde. `onClose` chama `ln?.hide()` (64840); não destrói o renderer. `backgroundThrottling:!1` na 38885. Os ouvintes de "hide" (37727, 38272) tratam de visibilidade para uso de agentes, não de rotas.
8. observado (prova forte): existe modo sem janela. `MAESTRI_HEADLESS` / `MAESTRI_HEADLESS_CANVAS=off` (25524, 25552, 25627). O log da 64840 diz que sem canvas se perde "previews, live terminal colours or portals" — nada de prompt, feed ou stream.

## Condições que faltam no relatório original
- observado: esconder na bandeja só acontece se a opção "fechar para a bandeja" estiver ligada E a bandeja existir. `resolveWindowCloseAction` (6001): `darwin || (closeToTray && trayDisponível) ? "hide" : "quit"`. Sem isso, fechar a janela ENCERRA o app e o Wire cai.
- observado: o Wire precisa estar ligado nas preferências (item 2). Hoje está (porta 7434 ouvindo, medido pelo controlador).

## Fora do escopo da afirmação (não confirmado como "sem janela")
- Rotas que usam a janela/canvas: `captureDeviceFrame` (64717, usa `Z.current`), portais (`mountPortalsOnCanvas`, 47937), previews de imagem (decodificador em janela oculta, 43531). Não afetam prompt/feed/stream de texto.
- Terminal em modo chat usa outra função (`Qxe`, via chatWire, 45337); não li o corpo dela. Se o Maestro rodar em modo chat, vale testar ao vivo.

## O que não achei
- Nenhuma checagem de "janela visível" nas rotas de prompt, feed ou stream. Busca: `isVisible`, `getMainWindow`, `webContents`, `canvasWindows` nos trechos 33986-34060, 43338-43520, 46891-46950. Em código minificado, busca vazia não prova ausência.
- Teste ao vivo com a janela escondida não foi feito (regra: só leitura).
