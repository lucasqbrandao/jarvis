# H. Tudo continua funcionando com a janela do Maestri escondida na bandeja?

Fatia H da pesquisa "Jarvis acima do Maestro". Só leitura do código do app (Maestri 0.31.3, build 165).
Evidência: `index.linhas.js:LINHA` = arquivo `C:/Users/Pichau/projetos/Jarvis/pesquisa/maestro/_trabalho/asar/out/main/index.linhas.js`.
Marcas: **observado** (vi no código), **inferido** (concluí a partir do que vi), **nao_encontrado**.
Não fiz nenhuma chamada de rede, não abri segredos, não rodei o Maestri.

## Resposta curta

1. **Sim, com a janela escondida (fechada para a bandeja) o Wire continua servindo prompt, feed e stream.** O servidor HTTPS, os terminais (PTY) e o "espelho" da tela de cada terminal vivem no processo principal, não na janela. Nenhuma dessas três rotas chama a janela.
2. **Mas a janela só fica "escondida" se a opção "Fechar para a bandeja" estiver LIGADA.** Ela vem DESLIGADA de fábrica. Desligada, fechar a janela no Windows ENCERRA o Maestri inteiro (Wire, terminais, tudo).
3. O que para de funcionar sem a janela viva: portais (páginas web no canvas), pré-visualização de partitura, cores ao vivo do terminal, captura de tela de dispositivo. E "focar terminal" pelo Wire faz a janela escondida ABRIR na tela.

## O que procurei

- Q1: fechar a janela (`resolveWindowCloseAction`), o que é "bandeja disponível", o que Sair faz com terminais, o que acontece se o Maestri.exe for aberto de novo.
- Q2: onde nasce o servidor HTTPS, onde vivem os PTYs, quais rotas do Wire chamam a janela, `backgroundThrottling`, queda da janela (BOOT/HANG/GONE/RECOVER).
- Q3: os fatos de código por trás de "cartão de aprovação" e "agendador de rotinas" dependerem da janela.
- Q4: modo sem janela (`--headless`, `MAESTRI_HEADLESS=1`, arquivo `server-edition`) no Windows.
- Q5: bloqueio de sono (`sleepPrevention`) e reação a tela bloqueada/desligada.

Método: busquei textos literais (nomes de rota, chaves de configuração, rótulos de tela) no código minificado e li o entorno. Nomes de funções abaixo são os do código; os nomes legíveis vêm das chamadas `i(fn,"nome")` do próprio bundle.

## O que achei

### Q1. Fechar a janela, bandeja, Sair, segunda abertura

**1.1 (observado)** A regra de fechar é uma função de 1 linha, `resolveWindowCloseAction`:
`index.linhas.js:5998-6003` → `function FY(t,e,n=!1,r=!1){return e?"allow":t==="darwin"||n&&r?"hide":"quit"}`.
Parâmetros: plataforma, "já estou saindo", `closeToTray`, "bandeja disponível". Resultado:
- já saindo → deixa a janela fechar;
- macOS, OU (`closeToTray` ligado E bandeja disponível) → **esconde** a janela (`hide`);
- qualquer outro caso (inclui Windows com `closeToTray` desligado) → **sai do app** (`quit`).

**1.2 (observado)** Quem chama: `index.linhas.js:64837` `const X=FY(process.platform,Wi,n.getPreferences().closeToTray,Sc?.isAvailable()??!1);` dentro do `onClose` da janela principal (`index.linhas.js:64832-64846`). Se não for "allow": `preventDefault()`; se "hide" → `ln?.hide()` (a janela só é escondida, não destruída); se "quit" → `Pc()` (pedido de saída, ver 1.5).

**1.3 (observado)** "Bandeja disponível" = o objeto da bandeja existe. `isAvailable: () => l!==null` em `index.linhas.js:39860-39920` (`initTrayLifecycle`). A bandeja só é criada quando `closeToTray` está ligado (`isEnabled: ()=>n.getPreferences().closeToTray`, `index.linhas.js:64851`) e a plataforma é win32 ou linux (`index.linhas.js:8463-8464` `supportsTray`). Se criar o ícone der erro, `l=null` e o app volta a SAIR ao fechar. Ou seja, no Windows "disponível" na prática = `closeToTray` ligado + o ícone foi criado sem erro.

**1.4 (observado)** Padrões e texto da tela. Padrão `closeToTray:!1` e `resumeSessionsOnRelaunch:!0`, `confirmBeforeQuitting:!1` (`index.linhas.js:8616`). A tela diz (index-B--kIpNA.js): "Closing the window keeps Maestri running in the system tray. When off, closing quits Maestri and there is no tray icon." (rótulo pt-BR: "Fechar para a bandeja"). Menu da bandeja: "Show Maestri" e "Quit Maestri" (`index.linhas.js:39846-39855`); clique no ícone também mostra a janela (`LCe`, `n.on("click",t.onShow)`).
Risco pequeno: se o arquivo do ícone faltar, o código registra "the tray will render blank" mas mesmo assim conta como disponível (`index.linhas.js:39801`); a janela some e o ícone fica invisível.

**1.5 (observado)** O que Sair faz. `Pc()` (`index.linhas.js:64935-64950`) chama `app.quit()`; se `confirmBeforeQuitting` estiver ligado, mostra a caixa "Quit Maestri?" (e traz a janela à frente). O `before-quit` (`index.linhas.js:64888-64935`): marca "saindo", pinta uma tela de aviso (espera no máximo 300 ms, `index.linhas.js:39573-39600`, então não trava se a janela estiver escondida), **colhe um comando de retomada de cada terminal rodando que tenha comando de partida** (`aC`, `index.linhas.js:38396`, grava com `setTerminalResumeCommands`), e depois **encerra todos os terminais** (`d.terminateAllBegin()` / `terminateAllFinish()`), para o daemon `maestri.exe`, o Wire e sai.

**1.6 (observado)** Retomada ao reabrir: só se `resumeSessionsOnRelaunch` (padrão ligado). Ao subir um terminal, o app mescla o comando de retomada guardado (`index.linhas.js:43242`, `pendingTerminalResumeCommand` / `lastRunResumeCommand`). A própria tela diz: "It's best effort: it may not work with every CLI and will fail if the app quits unexpectedly." Ou seja: Sair limpo tenta retomar a sessão do agente; queda, kill ou desligamento brusco não.

**1.7 (observado)** Reabrir Maestri.exe com a janela escondida: `index.linhas.js:64207-64209` → `requestSingleInstanceLock()`; no segundo processo, `second-instance` chama `Zi.enqueueArguments(...)` e `Ui()` (`focusMainWindow`, `index.linhas.js:64134-64140`): restaura se minimizada, **mostra** se invisível, dá foco. O segundo processo (`!lock`) faz `app.quit()`. Nada é reiniciado. Isto é um jeito de "trazer a janela de volta" sem mexer na bandeja.

**1.8 (observado)** Outras coisas que NÃO fecham o app por engano: `window-all-closed` só sai se não estiver escondida/destruída e não for macOS (`index.linhas.js:64888`); o fim de sessão do Windows (logoff/desligar) marca `jj=!0` e pula a pergunta de confirmar (`index.linhas.js:64765`, `eje` em `64951`).

### Q2. O Wire depende da janela?

**2.1 (observado)** O servidor HTTPS nasce no **processo principal**: `createServer` de `node:https` importado em `index.linhas.js:79`, usado em `index.linhas.js:46989` (`const a=O6({key,cert,minVersion:"TLSv1.2"})`, método `start` da classe do Wire, `class KUe`, `index.linhas.js:46833`). É criado por `new KUe({...})` em `index.linhas.js:64683` e ligado por `no.syncWithPreferences()` em `index.linhas.js:64743`, **antes** de a janela ser criada (`index.linhas.js:64832`). Depende só da preferência do Wire ligada (`getRemote().enabled`), não da janela.

**2.2 (observado)** Os terminais (PTY) vivem no **processo principal**, via `node-pty` (`index.linhas.js:31` import; spawn em `index.linhas.js:25240`, com `useConptyDll:true` no Windows em `index.linhas.js:25499`). Para cada terminal o processo principal mantém um emulador de tela "headless" do xterm (`@xterm/headless`, `index.linhas.js:25060`) alimentado em `emitFeed` (`index.linhas.js:25256` `e.headless.feed(n)`), que gera o snapshot do stream. O `maestri.exe` minúsculo é outra coisa: é o **daemon "core"** (`IS="maestri.exe"`, `index.linhas.js:24972`; iniciado com `spawn(path,["--serve",token])` em `index.linhas.js:58620`, `windowsHide:true`), em `C:/Program Files/Maestri/resources/cli/maestri.exe`. Ele não guarda os PTYs; fala com o processo principal por stdin/stdout (quadros `ptyWrite`, `deliverPrompt`, `query`, `index.linhas.js:58667-58680`) e cuida de chat, rotinas de política, retomada de sessão, etc.

**2.3 (observado)** As 3 rotas que importam NÃO chamam a janela:
- **prompt** (`POST /api/terminals/{id}/prompt` → `terminalPrompt`, `index.linhas.js:43463` e `45337-45342`): terminal comum → `yve` (`index.linhas.js:33986-34006`): confere `ptyManager.isRunning`, e `await t.deliverPrompt(r,d)`, que é `e.ptyManager.deliverPrompt` (`index.linhas.js:46924`) — o mesmo `deliverPrompt` do processo principal que a janela usa por IPC (`index.linhas.js:43248`). Terminal em modo chat → `Qxe` (`index.linhas.js:43338`) → `coordinator.send` (daemon core). Nenhum `webContents`.
- **stream** (`/api/terminals/{id}/stream`, `bDe`, `index.linhas.js:43495`): `class gDe` "TerminalStreamHub" assina `ptyManager.onData` (`index.linhas.js:43473`).
- **feed** (`feedSnapshots`, `markFeedDirty`, temporizador `feedTickTimer`, `index.linhas.js:47032`): montado a partir de `workspaceStore`, `ptyManager`, `onActivity` do core etc. (`index.linhas.js:46940-46947`).
Também no processo principal e sem janela: o agendador de rotinas (ver 3.2).

**2.4 (observado)** Lista das rotas/ações do Wire que ENVIAM algo à janela por IPC (todas por `webContents.send`; existem só 20 pontos de envio no bundle, e o resto são eventos "espelho" para a tela do próprio host):
| Ação no Wire | O que chama | Se a janela não responder |
|---|---|---|
| `focusTerminal` (owner) | `Cve` → `eg` → `Vj`/`Ui` mostra e foca a janela + evento `terminalFocusRequested` (`index.linhas.js:34082`, `64157-64170`) | **Abre a janela escondida na tela** (efeito colateral) |
| revelar nó (`revealNode`) | `GW` (`index.linhas.js:64172`) | idem |
| recarregar portal (`reloadPortal`) | `portalReloadHost` → `remotePortalReloadRequest` (`index.linhas.js:43297`; espera 5 s, `63280-63300`) | resposta `null` após 5 s |
| pré-visualização de partitura | `partituraPreviewHost` → `remotePartituraPreviewRequest` (espera 8 s, `63250-63270`) | `null` após 8 s |
| recorte do design do portal | `designCropHost` → `portalDesignCropRequest` (`index.linhas.js:43254`) | sem resposta |
| captura de quadro de dispositivo | `deviceFrameCaptureRequest` (`index.linhas.js:64432`) | `false` se não há janela |
| cores ao vivo do terminal | a janela PUBLICA (`terminalPublishLiveColors`, `43254`) e o Wire só lê (`liveTerminalColors`) | sem dado → usa o padrão |
| portais (navegar, voltar, silenciar...) | `portalRegistry.webContentsFor(id)` | "Portal not loaded" 404 (`index.linhas.js:43338`) |
Os pedidos que esperam resposta têm tempo limite e devolvem vazio; não travam o Wire nem as demais rotas (**observado** nas classes `63251-63300`).

**2.5 (observado)** Janela escondida e economia de energia: na janela principal, `backgroundThrottling:!1` (`index.linhas.js:38885`, `webPreferences` de `uA`/`buildCanvasWindow`) — a página NÃO é freada quando escondida. As chaves extras `disable-renderer-backgrounding`, `disable-background-timer-throttling`, `disable-backgrounding-occluded-windows` existem, mas só no caminho headless (`h0e`, `index.linhas.js:38646-38647`, chamado por `cn&&h0e()` em `64119`). **Inferido:** com a janela escondida pelo botão fechar, o renderer continua rodando sem freio.

**2.6 (observado)** Queda do renderer: o "vigia" (`class sCe`, `index.linhas.js:39320-39500`) registra no arquivo de trilha:
- `GONE "renderer process gone"` (também `"gpu process gone"`) → `recover()`: **recarrega a janela no lugar**, até 3 vezes, com espera de 0 s, 2 s e 10 s (`CO=3`, `QS=[0,2e3,1e4]`), e zera o orçamento depois de 60 s saudáveis (`TO=6e4`);
- `HANG "renderer unresponsive"` → **só registra** ("none — logged only");
- esgotou as 3: no desktop abre caixa "The Maestri window stopped working and could not recover on its own" com a frase "Your agents are still running and their work is safe — only the window is gone" e botões "Reload Window" / "Quit Maestri"; no headless sai com código 1 para o serviço reiniciar (`giveUp`, `index.linhas.js:64779-64782`).
**Inferido:** como Wire, PTYs, emulador e daemon estão no processo principal (2.1-2.3), durante a queda e a recarga **o Wire não falha**; só as ações da tabela 2.4 dão vazio/404 e, ao recarregar, o terminal volta a mostrar. O texto "Your agents are still running" confirma que os agentes sobrevivem.

**2.7 (observado + inferido)** Um detalhe que pesa no desenho: na ABERTURA do app, quem pede o início de cada terminal é a janela. O componente do terminal chama `window.maestri.terminal.spawn(...)` depois de medir o xterm (`renderer/assets/index-CHaZ5ix8.js`, "initialise"; handler no processo principal `index.linhas.js:43248` `e(R.terminalSpawn,...)`). Não achei um iniciador de terminais no processo principal na subida do desktop. **Inferido:** se o Maestri for reaberto, o terminal do Maestro só volta a rodar depois que a janela carregou e mediu o terminal. Como não existe opção "iniciar escondido" (ver "não achei"), a janela aparece na abertura.

### Q3. "Cartão de aprovação" e "agendador de rotinas" dependem da janela?

**3.1 (observado)** O "cartão de aprovação" é o cartão do **Computer Use** (agente pedindo para controlar um app ou o computador). É uma **janela separada**, sempre no topo, sem botão na barra de tarefas, que o host abre (`PIe`/`startApprovalCardWindow`, `index.linhas.js:37950-38039`, `alwaysOnTop`, `skipTaskbar:!0`, `showInactive()`), com notificação do sistema "“X” wants to control ..." (`index.linhas.js:37913-37934`). Responde por IPC `maestri:approvalCard:answer`. Depende de a tela do computador do host estar presente e de alguém clicar ali. O Computer Use vem desligado (`computerUseEnabled:!1`, `index.linhas.js:8616`). **Inferido:** o cartão não depende da janela principal estar visível, mas depende do host ter tela e usuário; é de lá que vem a frase do fabricante.
(A tabela de permissões do Wire não tem rota para responder o cartão; só `hostSettings` e notificações. Ver "Não sei".)

**3.2 (observado)** O agendador de rotinas (`class Ade`, "RoutineScheduler", `index.linhas.js:24970`) roda no **processo principal** com `setInterval` (`unref`), sem tocar em janela. Entradas: lista de rotinas, `pty.isRunning/deliverPrompt`, acordar andar, atividade, notificar (`index.linhas.js:64268-64274`); é iniciado por `x.start()` (`64557`). **Inferido:** ele depende do app estar aberto (não "fechado de verdade"), não da janela visível. Se a rotina aponta para um terminal parado, ela tenta acordar ou pula (texto "is not running" em `24972`).

**3.3 (observado)** Frase do próprio app sobre o que depende do canvas: no texto de ajuda do modo servidor, "MAESTRI_HEADLESS_CANVAS=off runs a terminals-only host with no canvas ... terminals, notes and files work; previews, portals and live terminal colours do not." (`index.linhas.js:25627-25630`). É a lista do fabricante do que exige a janela do canvas viva.

### Q4. Sem janela (headless) no Windows

**4.1 (observado)** `readLaunchMode` = `zme` (`index.linhas.js:25524-25544`): modo "host" liga se houver `--headless`, ou `MAESTRI_HEADLESS=1`, ou o arquivo `server-edition` (parâmetro `n=es!==null`). Constantes: `Ume="--headless"`, `Hme="MAESTRI_HEADLESS"` (`25524`). **Não há teste de `process.platform` nesse caminho** (li a função inteira). `--help` e `-h` dão ajuda.

**4.2 (nao_encontrado)** Nenhum bloqueio por plataforma para headless: busquei `process.platform` junto de `headless/isHeadlessHost/gr()` e não achei. Prova negativa fraca (código minificado), mas a leitura direta de `zme`, `gr()` (`return Gi.kind==="host"`) e `Z8e` não mostra um. O texto de ajuda fala de systemd, Xvfb, root: ele foi pensado para Linux (**inferido**).

**4.3 (observado)** O `server-edition` NÃO existe nesta instalação: `C:/Program Files/Maestri/resources` tem `app.asar`, `cli`, `icons`, `wsl-runtime` etc., sem esse arquivo (listei a pasta). Então a edição é "maestri-host" (desktop) e o Maestri.exe abre normalmente (`cr="maestri-host"` quando `es===null`, `25524`). Só `--headless` ou `MAESTRI_HEADLESS=1` mudariam isso.

**4.4 (observado)** O que o headless muda (os `cn&&`/`!cn` de `index.linhas.js:64135-64952`): **não** cria bandeja (`64850`), nem bloqueio de sono (`64860`), nem selo/ícone de notificação (`64869`), nem checagem de atualização (`64884`), nem pergunta de confirmar ao sair (`64951`); `personAway` fica sempre verdadeiro (`64618`, `64697`); liga o Wire sozinho se estiver desligado e cria o primeiro workspace (`64736-64742`); abre um "socket de controle" para os comandos `maestri-host pair/status/...` (`46161-46163`); a segunda abertura NÃO traz janela: imprime "Maestri is already running for this user." e sai com 1 (`64209`).

**4.5 (observado)** **A janela ainda é criada** em headless, a menos que `MAESTRI_HEADLESS_CANVAS=off` (`oD()`, `64832` `if(!cn||oD()?(ln=D0e(...)`; log "[headless] creating the hidden canvas window" `64821`). Em `showOnce` (`38900`): com tela real e sem display privado, a janela fica "kept hidden (headless host on a real display)"; só é mostrada "inactive" se houver display privado (Ozone headless ou `MAESTRI_PRIVATE_DISPLAY=1`, `38653-38654`). O aviso do próprio código: "running on the real display ...: the canvas stays hidden, and portals will not render for clients" (`38658`).

**4.6 (inferido)** No Windows 11 desktop, `--headless` provavelmente SUBIRIA (não há trava), com a janela escondida e sem bandeja. Mas é um caminho não pensado para Windows: guarda segredos de outro jeito em modo servidor (`secretStorage:"encryptedOrOwnerOnlyFile"`, `64697`), usa chaves de GPU/sandbox do Linux, e o app de desktop já registrado pode se comportar diferente (identidade TLS, dispositivos pareados). Não rodei; não há como afirmar sem teste.

### Q5. Sono e bloqueio de tela

**5.1 (observado)** `sleepPrevention` tem 3 valores: `never`, `whileAgentsWork` (padrão), `whileAppIsOpen` (`index.linhas.js:8616`; rótulos "Never / While agents are working / While Maestri is open" em index-B--kIpNA.js). Quem aplica: `jCe` = `initKeepAwake` (`index.linhas.js:40000-40040`), só em win32/linux (`YJ`, `8466-8467`), e só fora do headless (`64860`).

**5.2 (observado)** Efeito: usa `powerSaveBlocker.start(...)` (`index.linhas.js:40032`): **no Windows o tipo é `"prevent-display-sleep"`** (nos outros, `"prevent-app-suspension"`). A tela diz: "Prevents automatic sleep so agents keep running unattended. On Windows, this also keeps the display on for as long as it applies."
- `whileAppIsOpen`: segura sempre que o app está aberto.
- `whileAgentsWork`: segura enquanto algum agente trabalha, mais **12 minutos de folga** depois que parou (`GCe=720*1e3`), mais enquanto houver rotina prevista nas próximas **4 horas** (`KCe=14400*1e3`); amostra a cada 15 s (`qCe`). 
- `never`: não segura.
**Inferido:** o bloqueador impede o sono automático por tempo ocioso; não impede que o usuário peça "Suspender" nem fechar tampa de notebook. Se o PC dormir, o Wire para de responder (o processo congela).

**5.3 (observado)** Reação a bloqueio/tela: só três usos de `powerMonitor` no código (`Xf`): `on("resume")` → `resumeSSHConnections()` (`64465`); `on("lock-screen")` e `on("unlock-screen")` → reenvia a "presença na mesa" (`reportDeskPresence`, `64666-64670`); e `getSystemIdleState` (`43324`): `isPersonAway` = bloqueado (`getSystemIdleState(1)==="locked"`), `isAwayFromDesk` = não ativo há 600 s. Isso só muda **notificações push** (o app só empurra ao celular se a pessoa estiver "longe", `index.linhas.js:43324` e `46899-46902`) e o selo "present" que outros computadores recebem. **Não** parei nem acordei o Wire, terminais ou rotinas por bloqueio ou tela apagada (**observado**: nenhum outro `powerMonitor.on("suspend"|"lock...")`; `suspend` aparece no bundle só em nomes sem relação, `suspendForStorageMove`, `suspendPairingCodes`).

## O que não achei

- **Início escondido / iniciar com o Windows / `--minimized`:** nenhuma opção. Busquei `openAtLogin`, `setLoginItemSettings`, `startMinimized`, `startHidden`, `launchAtLogin`, `--hidden`, `start-hidden` em `index.linhas.js` e "launch at login", "start at login", "Iniciar com o Windows" no texto da tela. Só achei `--hidden` num script de tmux/ssh (`index.linhas.js:21488`, outro assunto). Busca em código minificado: ausência provável, não provada (o instalador NSIS, que não li, poderia criar atalho de inicialização).
- **Rota do Wire que ligue/desligue `closeToTray` ou `sleepPrevention`:** nenhuma. `closeToTray` só aparece em `8616, 8658, 8938, 64837, 64851`. `hostSettings`/`updateHostSettings` só leem/gravam `agentUsage` e `completionBadges` (`index.linhas.js:43563`, funções `r8` e `P$e`). Então o Jarvis não consegue mudar "Fechar para a bandeja" pelo Wire; é preciso marcar na tela do Maestri (uma vez).
- **Rota do Wire para responder o cartão de aprovação do Computer Use:** não achei (nem na tabela de permissões nem nos `case` de `index.linhas.js:45200-45400`). Busquei `approval`, `approve` em todo o bundle.
- **Retomada automática dos terminais sem a janela:** não achei iniciador de terminais no processo principal na subida do desktop (busquei `enqueueSpawn`, `autoStart`, `bootTerminals`, `wakeAll`); só os caminhos `wakeFloorTerminals`/`startTerminal` do ciclo de vida de workspace (acordar sob demanda).
- **Qualquer `process.platform` que desligue headless no Windows:** não achei (ver 4.2).

## Não sei

- Qual é o valor ATUAL de `closeToTray` neste PC (o arquivo de configurações fica em `%APPDATA%/Maestri`, área proibida para mim). A tela do Maestri responde; vale conferir antes de qualquer teste.
- Se o Chromium no Windows freia a janela escondida em algum nível além de `backgroundThrottling:false` (oclusão nativa). O código só fixa a opção do Electron; só teste vivo mostra.
- O que acontece com as perguntas de cor do terminal (OSC 10/11, usadas por alguns agentes) com a janela fora do ar: no desktop quem responde é o xterm da janela; `setColorQueryColors` só é ligado no headless (`64460`). **Inferido** que, com a janela morta, essas respostas faltam até recarregar; pode haver tempo limite no agente.
- Se `useConptyDll:true` cria processos filhos extras (OpenConsole) além do `maestri.exe` do core. Não contei processos (rodar o Maestri/olhar processos fora do meu escopo).
- Se `closeToTray` ligado + janela escondida ainda deixa o terminal do Maestro "medir" o xterm numa reabertura do app (ver 2.7). Só teste de reabertura mostra.
- Se `headless` realmente sobe no Windows (não rodei, por regra).

## O que isto muda no desenho

- **O Jarvis pode mandar prompt, ler feed e stream com o Maestri na bandeja.** Pré-condição única: ligar "Fechar para a bandeja" (desligado por padrão). Sem isso, X na janela mata o Wire e os terminais.
- **Evite `focusTerminal` e revelar nó no Wire:** eles abrem a janela escondida na cara do usuário. Para tirar "atenção", use `markTerminalSeen` (não abre janela).
- **Portais, pré-visualização de partitura, cores ao vivo e captura de dispositivo exigem a janela/renderer vivo.** Se o Jarvis precisar de portal, trate resposta vazia e 404 como "indisponível agora", não como erro fatal.
- **Para reabrir o Maestri (se cair) o Jarvis deve rodar Maestri.exe de novo (traz a janela, não duplica)**, e esperar a janela carregar: os terminais só sobem depois disso (inferido). Sair/Reabrir tenta retomar a sessão do agente, "melhor esforço".
- **Não dependa de `--headless` no Windows por enquanto**: sem trava no código, mas não é caminho pensado para Windows e a janela continua sendo criada (escondida). Só vale se um teste vivo provar.
- **Cuidar do sono**: o padrão `whileAgentsWork` segura o PC acordado só com agente trabalhando (+12 min) ou rotina em até 4 h; o Jarvis esperando no escuro pode ver o Wire sumir se o PC dormir. Lock de tela não derruba nada, só muda push.
