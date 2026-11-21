# I - O que a documentação pública do Maestri Wire diz (leitura integral)

Data: 2026-11-21. Escrito para o dono: frases curtas, sem jargão onde der.

## O que procurei

- A página https://www.themaestri.app/en/docs/wire, lida INTEIRA: 146.156 caracteres, 1.105 linhas. Usei o leitor web_fetch_exa, que devolve o texto da página (não é resumo de modelo). O harness gravou o texto num arquivo de resultado; li esse arquivo em fatias, do começo ao fim, e confirmei a última linha (aviso "Warning" sobre token vazado). Abaixo, "linha N" = linha desse texto lido.
- Depois, as páginas /en/docs/chat, /en/docs/maestro e /en/docs/routines, também inteiras (são curtas).
- Os dez temas pedidos: (1) enviar prompt, (2) stream do terminal, (3) feed e status, (4) chat para terceiros, (5) papéis e pareamento sem clique, (6) limites de pareamento e validade do token, (7) rede e conselhos de segurança, (8) o que depende da janela, (9) aprovar pedido de permissão, (10) versão e aviso de beta.
- Citações: só identificadores (rotas, campos, códigos). O resto é paráfrase.

## O que achei

### 1. Enviar um prompt (seção "Terminals", tabela, linha 489; receita "Send a prompt to an agent", linha 1051)

1. Rota: `POST /api/terminals/{id}/prompt`, exige papel de escrita (owner). Corpo: `{text}` ou `{segments: [{text} | {attachmentId}]}`. Erro documentado: `409` se o terminal "not running". Receita com curl: `-d '{"text":"Run the tests and report what fails."}'`. Observado.
2. O `{id}` é o id do TERMINAL (`TerminalCard.id`), não o do nó do canvas (`nodeId`). A doc avisa que são ids diferentes (linha 336). Observado.
3. "Rodando" tem definição só em parte: `isRunning` quer dizer "existe um processo"; `isLive` quer dizer "o host carregou o terminal"; `isUnloaded` é terminal posto para dormir à mão, e `POST …/restart` acorda (linhas 340-342). A doc NÃO diz se um agente ocupado (trabalhando) recusa o prompt: o único erro listado é o 409 de "não rodando". No modo chat, diz que "working does not forbid another composed message" (a mensagem entra na fila; linha 574). Observado + lacuna.
4. Efeito colateral: enviar prompt ou entrada limpa o "precisa de atenção" do terminal, como clicar nele no host (nota, linha 509). Observado.
5. Não há idempotência: `clientMessageId` é só correlação e "never retry an ambiguous send automatically" (linha 574). Observado. Importante: não repetir envio sozinho.

### 2. Stream do terminal (linhas 488, 511-529)

6. `WS /api/terminals/{id}/stream?token=…`, leitura para qualquer dispositivo; entrada só com Full control (owner). Ao conectar o servidor manda `{"type":"geometry","cols":N,"rows":N}` e logo depois UM quadro binário com a TELA ATUAL (ANSI). Depois, cada quadro binário é saída bruta do PTY. Não é reenvio do histórico completo, só da tela visível. Observado.
7. Texto ou bytes: cliente manda `{"type":"input","data":"texto utf-8"}` (capacidade `terminalInputText`) ou `{"type":"inputBytes","data":"base64"}` (`terminalInputBytes`), ou quadro binário = bytes crus. Quadros do cliente têm de ser mascarados (RFC 6455); quadro maior que 1 MiB ou sem máscara fecha o socket. Guest: entrada descartada, `resize` permitido. Observado.
8. A doc diz que é preciso um emulador de terminal (xterm.js) para desenhar os bytes; para só saber o que o agente faz, use `preview` do feed (texto simples). Observado (linha 529).

### 3. Feed do workspace e status (linhas 283-346)

9. `GET /api/workspaces/{ws}/feed?floor=…` devolve um `FeedSnapshot`; `WS /api/feed/stream?ws=…` manda snapshot completo ao conectar e a cada mudança (no mínimo 750 ms entre eles). Não há rota de "listar terminais": eles vêm em `items[].terminal` (`TerminalCard`). Cada cartão tem `id, name, agentType, status, isRunning, isLive, isManager, needsAttention, isActive, preview: [String], maestroRequest?`. Item `pendingPrompt` = "o agente espera uma resposta Y/n". Observado.
10. Significado: `needsAttention` = agente terminou ou pediu alguém; `isActive` = monitor de atividade diz que está trabalhando agora; `isManager` = terminal em Maestro Mode (o Maestro). `maestroRequest {message, createdAt}` = o que um Maestro pediu ao humano, enquanto o pedido está de pé. `status` é descrito só como "o status vivo do terminal", SEM lista de valores (nao_encontrado na doc). Só o chat tem lista: `idle`, `working`, `needsAttention`, `notRunning`, `unloaded` (linha 564). Observado + lacuna.
11. Cuidado: assinar o feed como owner ACORDA os terminais do workspace (linha 304). Observado.

### 4. Chat para clientes de terceiros (seção "Terminal chat", linhas 544-578; e página /docs/chat)

12. Rotas (capacidade `terminalChat`): `GET /api/terminals/{id}/chat` (`ChatSnapshot`), `WS …/chat/stream?token=` (snapshot ao conectar e a cada mudança), `GET …/chat/history` (transcrição inteira), `POST …/chat/history` (pedir página anterior), `PUT …/chat` `{enabled}` (liga ou desliga a "face chat"), `PUT/DELETE …/chat/thread`, `POST …/chat/read`, anexos. Observado.
13. Forma da mensagem: `ChatEntry`: `id, role: user|agent, ts, kind: message|progress|final|divider, text, segments, authorName?, agentType?, clientMessageId?`. A resposta do agente chega como entrada `role: agent` num snapshot que SUBSTITUI o anterior (não é evento incremental); `status` e `turnInterrupted` vêm no mesmo snapshot. Enviar continua sendo `POST …/prompt`. Observado.
14. A doc diz que "Terminal output is never parsed into chat messages": só a transcrição que o coordenador do host registra. Em /docs/chat: o agente ENTREGA ao Maestri o que quer dizer (via skill e comando de shell); funciona com qualquer CLI "que carregue uma skill e rode um comando de shell". Ou seja, a resposta só aparece no chat se o agente usar esse caminho. A doc não diz como a skill é instalada no agente. Observado + lacuna.
15. Sete "threads" por terminal (slots 0 a 6), conversa de cada thread é separada; `conversationId` muda ao trocar de thread. Troca é recusada com `canSelect: false` durante um turno. Observado.

### 5. Papéis e pareamento sem clique do dono (linhas 131-135, 85-120, 1019-1030)

16. Dois papéis: `owner` (Full control) e `guest` (Read-only). Guest: toda rota de escrita dá `403`; pode ler tudo e mandar `resize`. Papel muda por `PUT /api/devices/{id}/role` (por um owner) ou pela aba Devices. "A device cannot make itself a guest" (`409`). Observado.
17. O papel NÃO é pedido no `POST /pair`: a resposta traz `"role":"owner"` e a receita manda "demotar" depois, na aba Devices. Não há campo para parear já como Read-only. Observado.
18. Sem clique do dono: o código de seis dígitos só é emitido "while this tab is open" (aba Pairing aberta no host). Pareamento por senha só existe se o dono definiu uma senha em Settings > Wire > Manual; sem senha, `503` ("manual pairing is off"). Logo, a primeira vez exige o dono (abrir a aba e ler o código, ou definir senha). A doc não oferece pareamento automático. Cada pareamento gera notificação no host. Observado. (Medição do controlador: `requiresPassword` false, então hoje só vale o código; inferido.)

### 6. Limites de pareamento e validade (linhas 28, 116-129)

19. Código: vale 5 minutos, uso único. Freio por endereço de origem: 5 falhas grátis, depois espera de 30 s que dobra até 1 hora, com decaimento após 15 minutos parado. Freio do servidor inteiro: 10 falhas, mesmo esquema; esse bloqueio global aposenta o código ativo. `429` traz `Retry-After`. Erros: `401` credencial errada, `415` tipo errado, `503` senha desligada. Observado.
20. Token: 64 caracteres hex minúsculos, o host guarda só o SHA-256. Vai em `Authorization: Bearer`; em GET pode ir `?token=`; em WebSocket sempre `?token=`. Dispositivo parado 30 dias é esquecido e precisa parear de novo; token revogado ou esquecido dá `401` em tudo ("stop retrying and ask the person to pair again"). Observado.
21. `deviceIdentifier` opcional: parear de novo com o mesmo identificador substitui o registro do próprio dispositivo (mesmo id e papel, token novo). Observado.

### 7. Rede e segurança (linhas 26-59, 124-135, 1103)

22. Porta única 7434 "by default", só HTTPS/WSS, TLS 1.2 mínimo, HTTP/1.1, certificado autoassinado com fixação de chave (SHA-256 da chave pública, `serverKeyHash`). Cabeçalho `Host` só pode ser IP, `localhost`, nome `.local` ou `.ts.net` (senão `403`, contra DNS rebinding). Sem CORS. Corpo máximo 8 MiB; 64 conexões ao mesmo tempo; 20 s para entregar o pedido. Observado.
23. Opções de rede documentadas: a aba Network mostra o endereço Wi-Fi e o do Tailscale; "Private network only" recusa tudo que não vem por Tailscale. NÃO há opção "só este computador" descrita na doc (nao_encontrado; busquei "this computer", "loopback", "127.0.0.1", "localhost only" e "bind" no texto inteiro; o único `localhost` é como valor permitido no `Host`). Não diz como mudar a porta. Observado + lacuna.
24. Conselho aos autores de ferramentas: pareie como Read-only o que só observa; dê ao nome do pareamento um nome claro ("Micro bridge"); fixe a chave em vez de `--insecure` em algo que você mantém; mantenha tokens fora do controle de versão; o host avisa a cada novo pareamento. Aviso final: qualquer coisa que um dispositivo pareado pode fazer, um token vazado também pode, até ser revogado ou expirar em 30 dias. Observado.

### 8. O que depende da janela do host (varri o texto por "window", "tray", "background", "quit", "sleep", "awake")

25. A doc do Wire NÃO afirma que a janela precisa estar aberta nem que pode estar fechada. Só pistas: (a) rotinas rodam "through the same scheduler its own window drives" (linha 796); (b) `POST …/focus` e `activate` mexem na tela do host (trazem o app para a frente; linhas 219, 498); (c) ao exportar/importar/backup "nothing opens on its screen" (linha 963); (d) push não sai "while the person is at the host's computer"; (e) existe a edição sem tela (Box), cujas rotas `/api/box/…` só ela lista. Para o host desktop, nada sobre bandeja ou janela fechada. nao_encontrado (busca no texto inteiro; ausência no texto não prova que funciona). Observado + lacuna.

### 9. Aprovar ou negar pedido de permissão do agente

26. Dois mecanismos distintos: (a) prompt Y/n do agente: `POST /api/terminals/{id}/approve` e `/reject` (escrita), `409` se não há pedido pendente; item `pendingPrompt` no feed indica qual terminal (linhas 329, 494, 1049). (b) "Computer Use approvals" (agente quer usar um app ou controlar o computador): `GET /api/computer-use/approvals`, `WS …/approvals/socket`, `POST …/approvals/{id}/answer` com `{"answer":"dontAllow"|"allowForAnHour"|"allow"}`; só owner, `403` com `reason: computerUseOff` se a função estiver desligada (linhas 811-851). Observado. A doc NÃO explica como o host detecta o pedido de permissão do Claude Code (menus numerados) como `pendingPrompt`; não diz se `approve` serve para esses menus. nao_encontrado.

### 10. Versão e beta

27. "Maestri Wire is in beta" e "shapes may still change before it leaves beta"; `protocolVersion` (hoje 1) marca mudança incompatível; cliente "should refuse a host with a different version". Adições vêm por capacidades e campos opcionais; o cliente deve tolerar campos, enums, tipos de item e de mensagem desconhecidos; já o pedido é estrito (enum desconhecido dá `400`). "Gate every optional affordance on the matching flag, and never probe a route". Linhas 13, 179, 1097-1101. Observado.
28. A doc exemplifica `version: "0.60.0"` e se descreve "as the current build enforces it". O instalado é 0.31.3 (build 165). Pode haver rotas na doc que o instalado ainda não tem; o `/api/info` do controlador (capacidades) é a verdade para esta máquina. Inferido.

### Páginas complementares

29. /docs/maestro: Maestro Mode é uma opção do terminal (caixa "Maestro" na aba Details); o agente ganha a skill de gerente (`/maestri-manager`); invocação "mention @Maestro in the first prompt"; qualquer agente pode `maestri notify`. Nenhuma rota Wire é citada ali. No Wire, o Maestro aparece como `isManager`/`maestroMode` do terminal, `maestroRequest`, e `POST …/terminals` aceita `maestroMode` e `roleId`. Observado.
30. /docs/routines: criação em File > Routines, intervalo, agente-alvo, encadeamento com `&&`; não diz se o app precisa estar aberto. No Wire, as rotinas têm rotas próprias (`GET/POST /api/routines`, ação `run|enable|disable`), só owner. Observado.

## O que não achei

- Lista de valores de `TerminalCard.status` (busquei "status" e "idle"/"running" em todo o texto; só o chat tem lista).
- Opção "só este computador" para a rede; como mudar a porta (busca por "this computer", "localhost", "loopback", "port", "bind").
- Qualquer menção a bandeja, janela fechada, iniciar com o Windows (busca por window, tray, background, quit, sleep, awake, Windows).
- Pareamento já como Read-only; pareamento sem o dono tocar na tela (busca por "role" em /pair, "guest", "read-only").
- Como o chat é alimentado quando o agente não usa a skill de chat; se `GET …/chat/history` devolve algo com a face chat desligada (a doc diz só que leitura e socket "stay available while the process is stopped").
- Prova de que `approve` funciona com os menus de permissão do Claude Code.
- Limite de tamanho do `text` do prompt (só 8 MiB geral por pedido).
- Em todos os casos: ausência no texto de uma doc em beta não prova ausência no app; só o código (`index.linhas.js`) ou teste vivo prova.

## Não sei

- Se o Maestri Windows continua atendendo o Wire com a janela escondida na bandeja (teste vivo do controlador).
- Se o agente ocupado aceita `POST …/prompt` e enfileira, ou se o texto cai no meio do trabalho.
- Se a resposta de um Claude Code dentro de um terminal "Empresa · Maestro" chega ao chat sem que o dono ligue a face chat uma vez.
- Se esta versão instalada (0.31.3) tem todas as rotas da doc.

## O que isto muda no desenho

- Ler a resposta do Maestro: usar o chat (`GET …/chat`, `WS …/chat/stream`, `GET …/chat/history`), não o stream de bytes. Para isso a face chat do terminal Maestro precisa estar ligada (`PUT …/chat {enabled:true}`) e o agente precisa usar a skill de chat. Testar isso primeiro, ao vivo. Plano B: ler `preview` do feed, ou o stream com emulador.
- Jarvis precisa de papel owner (enviar prompt é escrita). Então o token dele é poderoso: guardar fora do código, nunca registrar em log, e avisar o dono ao parear ("Jarvis" como nome do dispositivo).
- O primeiro pareamento exige o dono: abrir Settings > Wire > Pairing e ler o código de 6 dígitos (vale 5 minutos), ou definir uma senha. Depois o token dura enquanto o Jarvis falar com o host ao menos a cada 30 dias; em `401`, parar e pedir novo pareamento.
- Falar com o Wire só por `localhost`/IP/`.local`, com chave fixada (certificado autoassinado). Não existe "só este computador": o Wire escuta em toda a rede; se isso incomoda, usar "Private network only" ou firewall do Windows (fora da doc).
- Não usar `focus`, `activate` nem assinatura de feed sem necessidade: trazem o app para a frente ou acordam terminais; isso quebra o "Maestri escondido na bandeja". Gatear tudo pelas capacidades do `/api/info`.
- Não repetir envio automático de prompt (sem idempotência) e tratar 409 como "terminal não rodando".
- Contradição com o estudo B: o estudo B concluiu que o POST de prompt "só digita" e que a resposta teria de sair do fluxo do terminal, e que aprovação e rotinas "dependem da janela". A doc completa mostra o chat como via oficial de resposta, e não afirma dependência de janela (só a frase do agendador). Corrigir B nesses dois pontos.
