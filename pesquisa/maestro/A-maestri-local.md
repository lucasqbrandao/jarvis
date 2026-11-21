# A — O que o Maestri instalado nesta máquina consegue fazer

Fatia A do estudo "Jarvis no lugar do Maestro". Só leitura. Fontes locais.
Legenda: [observado] = vi na fonte; [inferido] = conclusão minha; [não encontrado] = procurei e não achei.

## O que procurei

- Versão e build: `resources/build-info.json`, `app-update.yml`, `wsl-runtime/manifest.json`, `~/.maestri/manifest.json`.
- Comportamento sem janela (bandeja, segundo plano, iniciar com o Windows, modo headless): no `app.asar` como texto e no `preferences.json`.
- Como o CLI fala com o app (MAESTRI_PIPE e outras variáveis MAESTRI_*): strings do `maestri.exe`, `app.asar`, skills.
- O que "Maestro", "Maestro Mode" e "Maestro powers" significam: skills e `app.asar`.
- Lista de verbos do CLI: skills e strings do `maestri.exe`.
- Recursos, limites, licença, logs.

## O que achei

Arquivo de apoio (strings do CLI, extraídas por mim):
`C:/Users/Pichau/projetos/Jarvis/pesquisa/maestro/_trabalho/cli-strings.txt`
(comando: `grep -a -o -E '[[:print:]]{6,}' maestri.exe`; 67.460 linhas). Citações "cli-strings:N" apontam para ele.

### Versão

1. [observado] Instalado: Maestri 0.31.3, build 165, commit `5f73f62e`, gerado em 18/11/2026. Ainda não aberto nesta versão.
   - `package.json` dentro do `app.asar` (byte 176626039): `"name": "maestri", "version": "0.31.3"`, autor "Evercraft Labs".
   - `resources/build-info.json` → `"sha": "5f73f62e..."`, `"build": 165`. `maestri.exe --version` → `5f73f62e`.
   - `updater.log:12640` (19/11 19:30Z): "Executing: ...Maestri-Setup-0.31.3-x64.exe with args: --updated,/S".
   - `~/.maestri/manifest.json:4` ainda diz `"appVersion": "0.30.10"` (gravado em 17/11, última vez que o app rodou; `updater.log:11522`).
   - `montagem.md:7-9` registra a montagem conferida na 0.26.0 / CLI `1bf806c5`. Os comandos podem ter mudado desde então.
2. [observado] Atualização automática de `https://updates.maestri.dev/win/x64/` (`resources/app-update.yml:2`). O `updater.log` tem 788 KB.

### Preferências atuais (Q1, Q2, Q5)

3. [observado] `~/.maestri/preferences.json` hoje contém:
   - linha 196: `"closeToTray": true` (fechar a janela manda para a bandeja);
   - linha 438: `"sleepPrevention": "whileAppIsOpen"`;
   - linhas 215-216: `"remoteCompanionEnabled": true`, `"remoteCompanionTailnetOnly": false`;
   - linhas 197-198: `"computerUseBypassPermissions": true`, `"computerUseEnabled": true`;
   - linhas 208, 436, 439: `dockerEnabled`, `sandboxEnabled`, `sshEnabled` = true;
   - linha 194: `"autosaveIntervalSeconds": 30`.
   - 16 presets de agente (`agentPresets`), 27 papéis (`rolePresets`).
   - Presets com `maestroMode: true`: "Empresa · Maestro", "Empresa · Diretor", "Empresa · Tech lead" (ativos) e "Empresa · Antigravity diretor" (inativo). Os presets padrão (Claude Code, Codex, Antigravity, OpenCode, Shell) vêm com `maestroMode: false`.
   - Campos de cada preset: `agentType, codexDaemonMigration, color, command, icon, id, isActive, maestroMode, name, startInChatMode`. Não abri os comandos.
4. [observado] Ícones da bandeja existem em `resources/icons`: `tray.ico`, `tray.png`, `tray@2x.png`, `computer-use-tray-dark/light.*`.

### Como o CLI fala com o app (Q2)

5. [observado] No Windows local, o CLI usa um named pipe. Texto do `maestri debug` (cli-strings:57647-57648):
   "Pipe names are unique per daemon run (\\.\pipe\maestri-<token>); two daemons do not share a pipe name."
   E (cli-strings:57661): "Stale MAESTRI_PIPE: this terminal's env points at a dead daemon token. Restart the terminal from inside Maestri."
   - O nome do pipe muda a cada execução do daemon. Um terminal antigo perde o acesso.
   - O diagnóstico inspeciona IntegrityLevel, token restrito e a DACL do pipe (cli-strings:57610-57700). Ou seja: o pipe tem controle de acesso por usuário/nível de integridade.
6. [observado] A identidade de quem chama vai junto em variáveis próprias, não no pipe. Variáveis achadas no binário (contagem de nomes únicos): `MAESTRI_PIPE`, `MAESTRI_TERMINAL_ID`, `MAESTRI_WORKSPACE_ID`, `MAESTRI_SESSION`, `MAESTRI_TOKEN`, `MAESTRI_HOST`, `MAESTRI_SOCKET`, `MAESTRI_TRANSPORT`, `MAESTRI_TMUX`, `MAESTRI_CLI`, `MAESTRI_DATA_DIR`, `MAESTRI_HOME`, `MAESTRI_REAL_HOME`, `MAESTRI_FLOOR_NAME`, `MAESTRI_FLOOR_PATH`, `MAESTRI_BRANCH_NAME`, `MAESTRI_PROJECT_NAME`, `MAESTRI_ROOT_PATH`, `MAESTRI_TUNNEL_HTTP`, `MAESTRI_SECRET_STORE`, `MAESTRI_LICENSE_DEV`, `MAESTRI_ACCOUNT_API_KEY`, `MAESTRI_ACCOUNT_SIGN_IN`.
   - Sem `MAESTRI_TERMINAL_ID` o CLI recusa: "only available inside Maestri terminals (MAESTRI_TERMINAL_ID not set)." (cli-strings:57835).
   - As rotinas expõem também `$MAESTRI_WORKSPACE_NAME`, `$MAESTRI_WORKSPACE_DIR`, `$MAESTRI_ROUTINE_NAME`, `$MAESTRI_TERMINAL_NAME` ao `--pre-run` (`maestri-routines/SKILL.md:47`).
7. [observado] Para terminais remotos (SSH, contêiner, WSL), o transporte é HTTP com três cabeçalhos. Script embutido (cli-strings:52080):
   `curl ... -H "X-Terminal-ID:$MAESTRI_TERMINAL_ID" -H "X-Maestri-Token:$MAESTRI_TOKEN" -H "X-Workspace-ID:$MAESTRI_WORKSPACE_ID" ... -d '{"args":["help"]}' "http://$MAESTRI_HOST/cli"`.
   - Também por socket Unix (`--unix-socket "$MAESTRI_SOCKET"`, cli-strings:53868) e por tmux (cli-strings:53843-53856).
   - O corpo é `{"args":[...]}`: os mesmos argumentos da linha de comando. A rota é `/cli`.
   - [inferido] O app aceita chamadas HTTP que levam terminal, token e workspace. Mas o token é dado pelo app a cada terminal. Não há caminho documentado para um processo de fora obter um.

Arquivos de apoio do `app.asar` (trechos extraídos com `grep -a -o -E` ou por posição de byte com Python): `_trabalho/asar-*.txt`.

### Rodar sem janela (Q1)

8. [observado] Fechar a janela no Windows esconde em vez de sair, quando "Fechar para a bandeja" está ligado. Função `resolveWindowCloseAction` (`_trabalho/asar-tray.txt` e busca direta):
   `function FY(t,e,n=!1,r=!1){return e?"allow":t==="darwin"||n&&r?"hide":"quit"}`
   - `n` = preferência `closeToTray`; `r` = bandeja disponível. Com os dois, a janela só é escondida (`ln?.hide()`). O processo e os terminais continuam.
   - Rótulo na tela (inglês): "Close to tray" / dica "Closing the window keeps Maestri running in the system tray. When off, closing quits Maestri and there is no tray icon." Em pt-BR: "Fechar para a bandeja".
   - Padrão de fábrica: `closeToTray:!1` (desligado). Nesta máquina está ligado (achado 3).
9. [observado] Menu do ícone da bandeja: só "Show Maestri" e "Quit Maestri". Dica do ícone: `Maestri <versão> · <estado>` (função `buildMenu`/`applyTrayState`). Há um segundo ícone de bandeja para o Computer Use, com "stop" por terminal que esteja usando apps.
10. [observado] Outras chaves de preferência ligadas a isso (padrões no código, `asar-tray.txt:142`): `sleepPrevention:"whileAgentsWork"` (aqui: `"whileAppIsOpen"`), `resumeSessionsOnRelaunch:!0`, `confirmBeforeQuitting:!1`, `notifyOnAttention`, `flashTaskbarOnAttention`.
    - Dica de "confirmar antes de sair": "Asks before quitting, so closing the window by mistake doesn't stop your running agents." Ou seja: sair do app para os agentes.
    - Ao sair (`before-quit`), o app grava as sessões para retomar (`resumeEnabled: resumeSessionsOnRelaunch`).
11. [observado] Existe um MODO HEADLESS no próprio app. Texto de ajuda embutido (byte 157288555 do `app.asar`, salvo em `_trabalho/asar-jme-full.txt`):
    - "maestri-host                      Start Maestri as a headless host (no window, no display)."
    - "maestri-host is maestri-app --headless with the switches a server needs."
    - "MAESTRI_HEADLESS=1 also starts the headless host."
    - "install-service [user]    (maestri-host only) Install and start the systemd service."
    - "The host listens on TCP port 7434 on every interface."
    - Comandos do host: `pair`, `status`, `doctor`, `devices`, `remove`, `password set/clear`, `license status/activate/pick`, `config port/listen-address`.
    - Variáveis: `MAESTRI_HEADLESS_CANVAS=off` ("terminals-only host with no canvas"), `MAESTRI_HEADLESS_GPU_SANDBOX=off`, `MAESTRI_HEADLESS_LEAN`, `MAESTRI_PUBLIC_HOST`, `MAESTRI_PORT`.
    - O leitor de argumentos (`readLaunchMode`, `_trabalho/asar-zme2.txt`) troca para modo host quando há `--headless` na linha de comando ou `MAESTRI_HEADLESS=1` no ambiente. Não achei nesse trecho nenhum teste de sistema operacional.
    - Há também uma edição "maestri-box" (arquivo `server-edition` em `resources`). Nesta instalação o arquivo não existe (`ls resources` não mostra), logo é a edição desktop.
    - [inferido] O modo foi escrito pensando em servidor Linux: fala de systemd, Xvfb, `--ozone-platform=headless`, root e `--no-sandbox` (`_trabalho/asar-headless.txt`). Se funciona no Windows é desconhecido. Não testei (regra 2).
    - [observado] No modo headless o app liga o Wire sozinho: `cn&&!n.getRemote().enabled&&await n.setRemote({enabled:!0})` (`asar-headless.txt`). E cria um workspace se não houver nenhum.

### Um programa de fora mandar prompt para um agente (Q2)

12. [observado] O caminho oficial é o "Maestri Wire". Texto da tela de configurações (inglês, `_trabalho/asar-remote-sec.txt`):
    - "Maestri Wire" — "Allow other devices and tools to connect securely to Maestri and control it through the {{wire}} protocol."
    - "A paired device can run commands on this computer. Pair only devices you trust."
    - Aba Manual: "Give one of these to whatever is pairing manually: {{remote}}, or a tool of your own. It will be asked to confirm this computer's security key the first time." Pareamento manual exige senha ("Manual pairing is off. Set a password to turn it on.").
    - Endereço "Tools on this computer only" (loopback) aparece como opção.
    - Dispositivos têm nível de acesso: "Full control" ou "Read-only". Podem ser revogados.
    - Rede: porta configurável; "Private network only" recusa a rede local.
    - "{{remote}} is the iPhone, iPad and Android app for {{wire}}."
    - A preferência que liga isso é `remoteCompanionEnabled`, hoje `true` (achado 3). Na hora da leitura o app estava fechado e nada escutava na 7434 (`netstat -ano | grep ':7434 '` vazio; `tasklist` sem `Maestri.exe`).
13. [observado] O Wire expõe uma API HTTP com rotas por terminal. Do roteador (`grep -a -o` por `case"prompt"`):
    `if(t.length===4&&t[0]==="api"&&t[1]==="terminals"){... case"attachments" ... case"prompt":return{kind:"terminalPrompt",terminalId:r}; case"restart" ... case"unload" ... case"focus" ... case"kill" ... case"seen" ...}`
    - Também `/api/terminals/<id>/stream` (fluxo do terminal), `/api/feed/stream`, `/api/agent-usage/stream`, `/api/routines`, `/api/roles`, `/api/partituras`, `/api/agent-presets`, `/api/workspaces`, `/api/devices`, `/api/settings` e outras (contagem de literais `"/api/..."`).
    - O prompt é entregue por `handleTerminalPrompt` → `t.deliverPrompt(r,d)`; recusa se o terminal não existe ou não está rodando.
    - [inferido] Isso é exatamente "mandar um prompt para um terminal do canvas" por fora do CLI. Exige parear como dispositivo (TLS, chave de segurança, código ou senha). Não achei documentação pública do protocolo dentro da instalação.
    - [inferido] Diferença importante: pelo Wire o prompt chega "como o usuário". Pelo CLI chega de um terminal identificado (`maestri ask` tem remetente e "ask back"). Não vi no Wire o equivalente a esperar a resposta como o `ask` faz; vi o fluxo `/stream` para ler a saída.
14. [observado] Outras vias que NÃO servem para um processo de fora:
    - Rotinas (`maestri routine`) disparam um comando ou prompt num terminal em horário marcado. Só um terminal Maestro cria (`maestri-routines/SKILL.md:14`). O app dispara sozinho depois.
    - Chat (`maestri say`, `maestri recall`): é o caminho de volta do agente para a pessoa no "Maestri Chat". As mensagens chegam com um cabeçalho próprio (`maestri-chat/SKILL.md:10-16`).
    - Portal e Computer Use: o agente controla um navegador ou apps. Não é entrada para outros programas.
    - `maestri recruit --space "Mac Studio"`: recrutar em outro computador pareado (cli-strings:57238). Ainda exige um terminal Maestro.
    - Pasta `%APPDATA%/Maestri/remote`: contém só `certificate.der` e `identity.bin` (nomes; não abri). [inferido] É a identidade TLS do Wire.
    - WSL runtime: `resources/wsl-runtime/manifest.json` traz binários `maestri-linux-x86_64`/`aarch64` estáticos e `"relayProtocolVersion": 1`. [inferido] É o CLI para terminais dentro do WSL, falando por relé com o app.

### O que é "Maestro" para o Maestri (Q3)

15. [observado] "Maestro Mode" é uma chave por terminal. Texto da tela (`_trabalho/asar-maestro2.txt`):
    - "Promotes this terminal to a conductor that can direct the rest of the canvas:"
    - "Recruit agents — Spin up new connected terminals on any floor and assign them roles."
    - "Manage roles — Create, edit, and reuse roles and presets for the team."
    - "Schedule routines — Set up recurring commands and reminders."
    - "Provision workspaces — Create new workspaces and floors."
    - Menu do terminal: "Turn On Maestro Mode" / "Turn Off Maestro Mode".
16. [observado] A trava é aplicada pelo app, não pelo CLI. No código do app, cada rota exclusiva confere `V.isManager` e responde `{status:403, body:"This terminal is not the Maestro. Toggle Maestro on the terminal in the canvas to unlock this command."}` (`asar-maestro2.txt`, função `managerWorkspace`; código de erro `notManagerMode`).
17. [observado] Pode haver mais de um Maestro. O campo é por terminal (`isManager`). A partitura conecta você "only to its Maestros when it has any" (`maestri-manager/SKILL.md:135`). A UI tem filtro "Maestros only" para selos de atenção. Nesta máquina, três presets ativos já nascem Maestro (achado 3).
18. [observado] O que só o Maestro faz (marcados "(Maestro only)" no `maestri help`, cli-strings:57236-57560): `recruit` (inclusive `--replace`, `--space`), `dismiss`, `band add/remove/dissolve`, `partitura *`, `preset *`, `role *`, `routine *`, `workspace *`, `space *`, `floor *` (exceto `floor status` da própria floor), `arrange` de outro terminal ou banda, `floor status --floor` de outra floor. Também vê no `maestri list` as conexões de cada recruta e alcança notas e portais deles (`maestri-manager/SKILL.md:229`).
    - "Maestro powers only change with an explicit `--preset`" (`maestri-manager/SKILL.md:71`): o poder vem do preset (`maestroMode`) ou da chave no canvas.
    - Qualquer terminal (Maestro ou não) pode: `list`, `ask`, `check`, `notify`, `note *`, `portal *`, `computer *`, `say`/`recall` (só no Chat), `connect` (dentro da própria árvore), `floor status`, `debug`, `help`.
    - [inferido] `connect` aparece sem "(Maestro only)" no help, mas a skill limita as pontas à "team tree" de quem chama.

### Lista de verbos do CLI (Q4)

Fonte: `maestri help` embutido no binário (cli-strings:57060-57560) e as oito skills. Uma linha cada.

19. [observado] Verbos:
    - `list` — lista agentes, notas e portais ligados a você; seu nome aparece em "You:".
    - `ask` — manda prompt a um agente ligado e espera ele ficar ocioso; `--batch` (vários em paralelo, JSON), `--raw` (bytes crus, teclas).
    - `check` — lê o que o terminal do agente mostra agora, sem enviar nada.
    - `notify` — notificação do sistema para o usuário (até 500 caracteres).
    - `say` — resposta ao usuário no Maestri Chat (texto, `--file`, `--attach`, `--progress`).
    - `recall` — memória das sete conversas por cor do Chat (`list`, `attachment`).
    - `note` — `create`, `import`, `read`, `write`, `edit`, `stack`, `unstack`, `delete` de notas adesivas.
    - `portal` — navegador embutido ou Android: `create`, `devices`, `edit`, `close`, `snapshot`, `click`, `fill`, `type`, `key`, `focus`, `select`, `check/uncheck`, `selectall`, `clear`, `navigate`, `back/forward`, `reload`, `screenshot`, `a11y`, `tap`, `scroll`, `scrollintoview`, `hover`, `drag`, `upload`, `swipe`, `button`, `home`, `lock`, `launch`, `terminate`, `text`, `wait`, `evaluate`, `html`, `logs-start`, `logs`, `info`, `resize`, `ua`.
    - `computer` — controla outros apps do Windows em segundo plano: `apps`, `snapshot`, `screenshot`, `click`, `double-click`, `right-click`, `move`, `drag`, `draw`, `focus`, `type`, `fill`, `key`, `scroll`, `pinch`, `rotate`, `menu`, `window`, `open`, `wait`, `control`, `displays`, `release`.
    - `recruit` — cria um terminal-agente ligado a você (Maestro).
    - `dismiss` — para e remove um recruta (Maestro).
    - `connect` — liga dois nós (agente, banda, nota, fichário, portal).
    - `band` — `create`, `add`, `remove`, `dissolve` de grupos de agentes.
    - `partitura` — `list`, `insert`, `create`, `update`, `delete` de times salvos (Maestro).
    - `arrange` — renomeia ou muda ícone/cor.
    - `preset` — `list`, `show`, `create`, `set`, `delete` (Maestro).
    - `role` — `list`, `show`, `create`, `write`, `edit`, `assign`, `delete` (Maestro).
    - `routine` — `list`, `show`, `create`, `edit`, `enable`, `disable`, `run`, `delete` (Maestro).
    - `workspace` — `create`, `rename`, `move`, `list`, `unload` (Maestro; sem apagar).
    - `floor` — `create`, `list`, `land`, `delete`, `set-dir`, `status`, `unload`.
    - `space` — `list`, `create`, `edit`, `move`, `delete` (páginas da barra lateral, inclusive de outros computadores).
    - `debug` — diagnóstico do transporte (pipe, token, integridade).
    - `help` / `--help` / `--version`.

### Recursos, limites, licença e registros (Q5)

20. [observado] Há limite de memória por terminal, desligado por padrão: `memoryLimitEnabled:!1`, `memoryLimitMB:2048`. Rótulo: "Memory limit per terminal" — "Kill child processes when total memory exceeds the limit. The shell stays alive." Nesta máquina a chave não aparece no `preferences.json` (lista de chaves acima), logo vale o padrão (desligado). Na edição servidor ("box") liga por padrão (`[box] memory limit per terminal on by default`).
21. [observado] Sinal de peso real: `window-trace.log`, 19/11/2026 15:38-15:39Z: "HANG renderer unresponsive", depois "GONE renderer process gone reason=oom", recarregado ("RECOVER ... attempt=1 of=3"). A tela (renderer) caiu por falta de memória; o processo principal seguiu.
22. [observado] Licença: tela mostra "Trial", "{{days}} days remaining", "Limited to 1 workspace" (`asar-remote-sec2.txt`). No modo headless: "license pick [<workspace>] — After the trial, with more than one workspace: ... choose ... the one that stays free." Não abri `license.json` (regra 3).
23. [observado] Registros locais que existem: `~/.maestri/window-trace.log` ("always on · MAESTRI_WINDOW_TRACE=0 disables"; só saúde da janela: BOOT, GPU, LOAD, HANG, GONE, RECOVER) e `~/.maestri/updater.log` (atualizações). Nenhum dos dois registra o que os agentes dizem ou fazem.
    - `workspaces/<id>/terminals` está vazio; `notes` tem 1 entrada; `files` vazio; `snapshots` existe.
    - `usage/providers/*.json` são receitas de "anéis de uso de plano" (Claude, Codex, Antigravity). O guia diz: "Maestri itself never reads tokens or calls vendor APIs; it only runs what these files say." (`usage/providers/AGENTS.md`).
    - [inferido] Para outro programa acompanhar os agentes, as vias vistas são: `maestri check` (só de dentro), o fluxo `/api/terminals/<id>/stream` e `/api/feed/stream` do Wire (pareado), e os próprios registros de cada CLI de agente (fora desta fatia).


## O que não achei

- Iniciar com o Windows / iniciar minimizado. [não encontrado]
  Busca: `grep -a -o -E` no `app.asar` inteiro por `openAtLogin|setLoginItemSettings|launchAtLogin|startAtLogin|start-minimized|startMinimized`. Zero resultados para login; os de "minimized" eram de outras bibliotecas. O bundle é minificado e tem 176 MB: ausência não está provada.
- Limite de número de agentes/terminais. [não encontrado]
  Busca: `maxTerminals|terminalLimit|MAX_TERMINALS|maxAgents|agentLimit|tooManyTerminals` no `app.asar`. Nada. Só achei "Up to {{max}} active presets" (presets no Quick Start) e o limite de 1 workspace no trial.
- Termos de licença sobre automação. [não encontrado]
  Busca: `End User License|EULA|Terms of (Service|Use)|maestri.dev/(terms|legal|eula)` no `app.asar`. Nada. Não abri `license.json`.
- Documentação do protocolo Wire dentro da instalação. [não encontrado]
  Busca: `wireProtocol|WIRE_PROTOCOL|wire.maestri|maestri.dev/wire|docs.maestri`. Só os textos de tela.
- Registro em arquivo das conversas dos agentes. [não encontrado] Pastas olhadas por nome: `workspaces/<id>/{files,notes,snapshots,terminals}`, `usage`, `prompts`, `backups`, `git-hosts`. Não abri os `.maestribak` nem `workspace.json`.
- Teste de plataforma que proíba o modo headless no Windows. [não encontrado] Olhei o leitor de argumentos (`readLaunchMode`) e os trechos com `[headless]`. É uma busca parcial num arquivo minificado.

## Não sei

- Se `Maestri.exe --headless` (ou `MAESTRI_HEADLESS=1`) roda de fato no Windows, e o que acontece com terminais, Wire e licença nesse modo. Só testando, e isso está fora das regras deste estudo.
- Se, com a janela escondida na bandeja, algo para por falta de janela (por exemplo portais ou o "canvas" que roda no renderer). O código não esconde o processo, só a janela.
- Se os terminais sobrevivem ao fechamento do app no Windows. O app grava sessões para "retomar" (`resumeSessionsOnRelaunch`), o que sugere que os processos morrem e o agente reabre com `--resume`. Sessões persistentes via tmux existem (`localTmuxEnabled`, padrão desligado), mas parecem ser de WSL/Linux.
- O formato exato das mensagens do Wire (autenticação, corpo do `POST /api/terminals/<id>/prompt`, se o prompt pode ir a qualquer terminal ou só aos de certo workspace, e se há resposta síncrona como no `ask`).
- Se um dispositivo pareado "Full control" pode ligar/desligar Maestro Mode ou criar rotinas pela API (`/api/routines` existe; não li os detalhes).
- Se o Wire, ligado na versão desktop, escuta em todas as interfaces na porta 7434 (como diz a ajuda do modo host) ou em outra porta. A preferência `remoteCompanionPort` não está gravada aqui.

