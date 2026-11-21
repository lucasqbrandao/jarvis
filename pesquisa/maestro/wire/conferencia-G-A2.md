# Conferência G:A2 (só este computador x rede privada)

Veredito: CONFIRMADA (com duas ressalvas pequenas, abaixo).

## O que refiz no código (index.linhas.js)
1. Interruptor da tela: index-CHaZ5ix8.js chama `window.maestri.remote.setTailnetOnly(s)` com o rótulo `preferences.remote.network.tailnetOnly`. Em index-B--kIpNA.js o texto é "Private network only" / "Somente rede privada" e a dica é "Refuse connections from this network; only your private network reaches Maestri." (observado).
2. Filtro: index.linhas.js:47019-47020 `e.on("connection", r => { this.tailnetOnly && (r instanceof ZW && ij(r.remoteAddress) || r.destroy()) })`. Ou seja, o socket é aceito e depois destruído se a origem não passar em `ij` (observado).
3. `ij` (48247-48249): aceita só "127.0.0.1", "::1", IPv4 100.x com segundo octeto 64 a 127 (função `cv`, 43322) ou texto começando com "fd7a:115c:a1e0" (observado). Logo, celular na mesma Wi-Fi (192.168.x) e outro PC pela LAN são derrubados (inferido, direto do filtro).
4. O app continua escutando em todas as interfaces: 47010 `r===null ? a.listen(e,c) : a.listen(e,r,c)`; com listenAddress nulo usa `listen(porta)` (observado).
5. Bind exclusivo (`remoteCompanionListenAddress`) existe: lido em 8750, gravado em 8999, listado em 10766, aplicado por `setListenAddress` (47115) (observado).
6. Esse bind NÃO está na tela: busca por "listenAddress|ListenAddress|listen-address" em preload/index.js e em todos os renderer/assets/*.js deu zero arquivos (observado; busca por literal em código minificado não prova ausência total, mas o preload não expõe nada com esse nome).
7. Só alcançável por CLI/headless: `config listen-address <IP|all>` e `config pin --listen-address` (25548, 25568, 25610); comando de controle `setListenAddress` em 46083, servido por um socket de controle com log "[headless]" (46161-46163). Sem `--headless`/MAESTRI_HEADLESS/server-edition o parser devolve `kind:"desktop"` (25524) (observado). Que o socket de controle não existe no Maestri de janela é inferido pelo prefixo "[headless]".
8. Edição de preferences.json: a chave é lida na inicialização (8750), então editar o arquivo funciona (inferido; não testei).

## Ressalvas
- "derruba conexões": é uma conexão aceita e fechada logo após o handshake TCP, não recusada na porta. Para o cliente dá no mesmo (falha).
- O bind em 127.0.0.1 também pode vir de `pinnedNetwork` (network.conf do serviço, 47077/47118), outro caminho que não é a tela.

## Não sei
- Se uma versão futura põe o campo na tela (só vale para a 0.31.3 build 165).
- Se o app relê preferences.json em execução ou só ao abrir (não testado).

## O que muda no desenho
- Para o Jarvis acima do Maestro na mesma máquina, "Somente rede privada" já basta e deixa 127.0.0.1 funcionando, sem mexer em arquivo.
- Se quiser só loopback de verdade, é preciso editar preferences.json (remoteCompanionListenAddress = 127.0.0.1) com o app fechado, e isso é decisão do dono.
