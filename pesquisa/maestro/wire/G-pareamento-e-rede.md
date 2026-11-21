# G. Pareamento, dispositivos, papéis e exposição de rede do Maestri Wire

Fonte: código do app (Maestri 0.31.3, build 165), extraído do app.asar.
Siglas de evidência: `L:NNNN` = `index.linhas.js` linha NNNN (pasta `_trabalho/asar/out/main`).
`R:` = renderer (`_trabalho/asar/out/renderer/assets`). Cada item é marcado como
observado (vi no código ou na tela), inferido (concluí) ou nao_encontrado.

## O que procurei

- Q1. Como se pareia: código de seis dígitos, senha, bloqueio por erro, resposta, onde o token fica guardado.
- Q2. Papéis (Full control = owner, Read-only = guest), rota que muda papel, se um aparelho se rebaixa sozinho, expiração por inatividade, rotação de token.
- Q3. Em que endereço o Wire escuta e quais configurações mexem nisso; firewall; `/api/info`; anúncio na rede; push.
- Q4. Certificado e chave TLS: onde ficam, se duram, o que os recria.
- Q5. Os nomes exatos dos botões e abas da tela do Wire, em inglês e português.

Método: busquei textos literais (caminhos, mensagens de erro, nomes de chaves) e li o código em volta.
Não enviei nenhuma requisição ao Maestri. Não abri arquivos secretos.
Fiz duas consultas passivas fora do código: li as regras do Firewall do Windows (somente leitura)
e procurei textos dentro do binário `resources/cli/maestri.exe` (só leitura de bytes, nada executado).

## O que achei

### Q1. Pareamento

1. **Rota.** `POST /pair`, sem token, corpo JSON (se não for `application/json`: erro 415). Corpo máximo 16 KiB.
   - `L:43463` `if(qe(t,"pair"))return{kind:"pair"}` (dentro do tratador de POST). `L:47241-47243` exige o Content-Type. `L:46818` `maxPairBodyBytes:16*1024`. (observado)
   - Corpo aceito (`parsePairRequest`, `L:48218-48237`): `code` OU `password` (nunca os dois), mais `deviceName` (até 80 caracteres, padrão "Phone"), `deviceIdentifier` (até 128) e `profileName` (até 80). (observado)

2. **O código de seis dígitos só existe com a janela de pareamento aberta.**
   - A janela abre quando a sub-aba "Pairing/Pareamento" fica na tela e fecha ao sair dela. No renderer: `useEffect(()=>(window.maestri.remote.beginPairingWindow()...,()=>{...endPairingWindow()` (R:index-CHaZ5ix8.js, componente `gDt`). O texto da tela confirma: "A pairing code appears here while this tab is open." (observado)
   - Fechar a janela do Maestri, navegar ou o processo da tela cair também fecha: `L:43297` (`destroyed`, `render-process-gone`, `did-start-navigation`). (observado)
   - Sem janela aberta, `handlePair` recusa o caminho do código: `if(!this.pairingWindowOpen||!this.consumeCode(...))` → 401 "Invalid pairing credential" (`L:47654-47656`). (observado)

3. **Vida e uso único do código.** Seis dígitos aleatórios, validade de 5 minutos, uso único.
   - `HEe=300*1e3,zL=6` (`L:43322`); `randomPairingCode` (`L:48186`) nunca repete o código anterior (`L:47204-47206`).
   - `consumeCode`: ao acertar, zera o código vivo (`this.liveCode=null`) e só então confere a validade (`L:47212-47214`).
   - Depois de um pareamento por código, a tela ganha um código novo (`L:47690` `l&&this.refreshPairingOffer()`); e há renovação automática ao vencer (`L:47188-47190`). (observado)
   - O código também vem dentro do QR: `{protocolVersion, scheme:"https", host, port, pairingCode, expiresAt, serverKeyHash, alternateHosts}` (`L:47191-47200`). (observado)
   - Nenhuma rota do Wire entrega o código: a tabela de permissões só tem `pair` e `info` como públicas e nada parecido com "pedir código". Ou seja, só se lê o código na tela do Maestri. (observado na tabela; ausência em código minificado = inferido)

4. **Pareamento por senha.** Funciona sem a janela aberta; basta existir uma senha.
   - A senha é definida em Settings > Wire > Manual. Mínimo 8 caracteres (`iy=8`, `L:43322`; `setPassword` `L:47126-47127`). (observado)
   - Guardada como hash PBKDF2-SHA256, 210.000 iterações, sal de 16 bytes (`fi`, `L:46496-46497`; `lUe` `L:46515`), na chave `remoteCompanionPasswordHash`. (observado)
   - Sem senha, o pareamento por senha devolve 503 "Password not set" (`L:47659-47662`). (observado)
   - `requiresPassword` em `/api/info` é só `passwordHash` não vazio (`L:47859`): avisa ao cliente se o pareamento manual por senha está ligado. (observado)
   - O código continua funcionando mesmo com senha definida (os dois caminhos são independentes em `L:47653-47666`). (observado)

5. **Limite e bloqueio de tentativas erradas: existe.** (`Gu`, `L:46498-46499`; `L:48120-48127`; `L:46541-46551`)
   - 5 erros livres por endereço de origem, 10 erros livres no total (global). Depois, bloqueio de 30 s, que dobra a cada erro, até no máximo 1 hora. O contador "esquece" após 15 minutos sem erro. Resposta do bloqueio: 429 com `Retry-After`.
   - Trecho: `freeAttempts:5,globalFreeAttempts:10,baseLockoutMs:30*1e3,maxLockoutMs:3600*1e3,decayMs:900*1e3`.
   - Bloqueio global também **apaga o código vivo** até o fim do bloqueio (`suspendPairingCodes`, `L:47215-47218`).
   - Efeito prático: tudo que vem do próprio PC tem a mesma origem (127.0.0.1). Um programa local que erre senha 6 vezes trava o Jarvis por 30 s. (inferido)
   - Em caso de sucesso, os contadores zeram (`clearPairingFailures`, `L:47667`). (observado)

6. **Resposta do pareamento** (`L:47695-47702`): `{token, deviceId, deviceName, protocolVersion, role}`. O `role` vem como `"owner"` (ver item 8).
   - O token são 32 bytes aleatórios em hexadecimal (64 caracteres) (`cUe`, `L:46501-46505`; validação `axe=64` em `L:43322`). (observado)
   - Todo pareamento dispara notificação do Windows: "New device paired" / pt-BR "Novo dispositivo pareado" (`notifyDevicePaired`, `L:48109`; textos `L:48301-48330`). (observado)

7. **Onde fica o registro do aparelho.** No arquivo `preferences.json` da raiz de dados (padrão `~/.maestri`), chave `remoteCompanionPairedDevices`.
   - `dl()` = `dataRoot/preferences.json` (`L:4468`); `persist()` grava nele (`L:23259-23264`); a chave é lida em `L:8750` e gravada em `L:8999`. A raiz padrão é `~/.maestri` (`L:4387`), mas pode ser movida por `storage-location.json` ou pela variável `MAESTRI_DATA_DIR` (`L:4385-4420`). (observado)
   - Só o hash do token fica guardado: SHA-256 em base64 (`rj`, `L:46507-46509`), conferido com comparação de tempo constante (`u_`, `L:46510-46513`). O token em si não é guardado. (observado)
   - Campos do registro (`L:47671`): `id, name, tokenHash, createdAt, lastSeenAt, lastSeenIP, role, deviceIdentifier, push, profileName`. (observado)
   - No Windows o app NÃO restringe o arquivo ao dono: a função que faz `chmod` só roda fora do Windows (`L:23266-23267` `if(process.platform!=="win32")`). (observado)
   - Backup e restauração não levam os aparelhos pareados (`delete r[VE]`, `L:10771-10772`). (observado)
   - Não abri o arquivo.

### Q2. Papéis e dispositivos

8. **Todo aparelho recém-pareado nasce `owner` (Full control).** Não existe campo para pedir `guest` no `/pair`. `L:47671` `...,role:"owner",deviceIdentifier:...`. Papéis válidos: só `owner` e `guest` (`Hc`, `L:8404-8406`). (observado)

9. **Mudar papel.** `PUT /api/devices/{deviceId}/role` com corpo `{"role":"owner"|"guest"}`.
   - Rota: `L:43463` (no tratador de PUT, `kind:"setDeviceRole"`, `t.length===4 ... t[3]==="role"`). Acesso exigido: `owner` (tabela, linha `setDeviceRole:{access:"owner",scope:"none"}`).
   - Tratador (`L:47456-47469`). Trecho decisivo: `if(n!==null&&I(n.id,r)&&a==="guest"){this.writeError(e,409,"A device cannot make itself read-only")`.
   - Ou seja: **um aparelho NÃO consegue se rebaixar a Read-only nele mesmo** (erro 409). Um `guest` nem chega ao tratador (acesso `owner` → 403 "This device has read-only access", `L:47475-47477`). (observado)
   - O código não tem nenhuma outra trava: um owner pode rebaixar OUTRO aparelho, inclusive o único outro owner. Ao mudar, as conexões ligadas ao papel antigo são derrubadas (`dropRoleBoundSockets`, `L:47150-47154` e `L:47580`). (observado)
   - Contorno (inferido do código, não testado): a ferramenta se pareia duas vezes com nomes ou identificadores diferentes, e o primeiro token (owner) rebaixa o segundo a `guest`. Precisa de duas credenciais de pareamento (ou a senha). O mesmo `deviceIdentifier` substitui o registro antigo por um novo `owner` (`L:47677-47678`): quem tem o código ou a senha volta a ser owner.

10. **`renameDevice` e `revokeDevice` (acesso "custom").** O tratador decide sozinho (`L:47422-47455`).
    - `PUT /api/devices/{id}/name` com `{"name":"..."}` (1 a 80 caracteres, `df`, `L:20266`). `DELETE /api/devices/{id}` (`L:43463`, tratador DELETE).
    - Regra: `if(!I(n.id,r)&&this.isGuest(n.id))` → 403 "This device has read-only access". Em português: um aparelho Read-only só pode renomear ou revogar a si mesmo. Owner pode com qualquer um. Id inexistente → 404. (observado)
    - `GET /api/devices` (acesso `device`, qualquer pareado) devolve `{devices:[{id,name,createdAt,lastSeenIP?,lastSeenAt?,role}]}` (`L:45142-45143`, `c1e` `L:45636-45650`). Não marca qual é "eu"; o `deviceId` vem na resposta do `/pair`. (observado)

11. **Expira por inatividade: 30 dias.** `aUe=720*3600*1e3` (`L:46500`); `verifyBearer` compara com `lastSeenAt ?? createdAt` e remove o registro se passou (`L:48092-48103`). Só é conferido quando o token é apresentado. A marca `lastSeenAt` é atualizada no máximo a cada 60 s (`lastSeenGranularityMs`, `L:46818`; `L:48104-48108`). (observado)

12. **Mandar `Authorization: Bearer <token>` no `/pair` = rotação de token.** `L:47672-47684`.
    - Com código ou senha válidos E um token existente no cabeçalho, o mesmo aparelho mantém `id`, `name`, `role`; recebe token novo; o antigo deixa de valer. `createdAt` é renovado. As conexões abertas daquele aparelho são derrubadas (`dropSessions`, `L:47688`).
    - Ainda exige credencial de pareamento: não renova só com o token. Token de cabeçalho que não bate com nenhum aparelho é ignorado (vira aparelho novo). (observado)
    - Detalhe de segurança: nas rotas GET o token também é aceito na URL (`?token=`) (`L:47254`). Evitar. (observado)

### Q3. Exposição de rede

13. **Onde escuta.** Por padrão, em TODAS as interfaces, porta 7434, só com TLS. `a.listen(e,c)` (sem endereço) em `L:47011`; padrão da porta `vU=7434` (`L:8403`) lido em `L:8835-8837`. O que você mediu ([::]:7434) confere. (observado)

14. **Chaves e efeitos.** (leitura de `L:8750`, `L:8999`, `L:46952-47013`)

| Chave em preferences.json | Padrão | Efeito no código | Tela (EN / PT-BR) |
|---|---|---|---|
| `remoteCompanionEnabled` | desligado | `false` → `stop()`: nada escuta. `true` → `start()` (`L:46954-46965`) | Toggle "Maestri Wire" / "Maestri Wire" (Settings > Wire) |
| `remoteCompanionPort` | 7434 | porta do `listen`; vale 1-65535, senão erro "invalidPort" (`L:46959-46964`) | "Port" / "Porta" (aba Network / Rede) |
| `remoteCompanionTailnetOnly` | desligado | continua escutando em tudo, mas derruba na hora toda conexão cujo endereço de origem não seja: 127.0.0.1, ::1, 100.64.0.0/10 ou fd7a:115c:a1e0 (Tailscale) (`L:47019-47020`, `ij` `L:48247-48249`, `cv` `L:43322`). Também some com os endereços de rede local da lista de anúncio (`L:48141-48152`) | "Private network only" / "Somente rede privada"; dica: "Refuse connections from this network; only your private network reaches Maestri." / "Recusa conexões desta rede; apenas sua rede privada alcança o Maestri." |
| `remoteCompanionListenAddress` | vazio (= todas) | `listen(porta, endereço)`: escuta só nesse IP (`L:47011`). Valida: tem de ser IP, sem `%zona` (`L:43316`, `av`/`_Ee`) | **Nenhuma na versão Windows com janela.** Veja item 15 |
| `remoteCompanionPasswordHash` | vazio | senha do pareamento manual (item 4) | Aba Manual: "Password" / "Senha" |

15. **Não há campo na tela para "só este computador".** Não achei `setListenAddress` na lista de comandos internos da janela (`L:43156`, `L:43297`) nem no preload nem no renderer (contagem 0 nos dois). Observado.
    - `listenAddress` só se altera pelo comando do modo "headless/box": `maestri config listen-address <IP|all>` (`L:25524`, `L:25548`, `L:46083`, `L:47115`). Esse modo só liga com `--headless`, `MAESTRI_HEADLESS=1` ou na edição "box" (`L:25524` `if(!(n||r.includes(Ume)||e[Hme]==="1"))return{kind:"desktop"}`). Não testei e não devo rodar o Maestri. (observado no código)
    - Também pode ser escrito direto no `preferences.json` (a chave é lida em `L:8750`). Se o app relê o arquivo com ele aberto, não sei; não achei observador de arquivo (busca em `L:23150-23182`, termos watch/reload). Fechar o app antes seria o caminho seguro. (inferido)
    - `MAESTRI_PORT` e `MAESTRI_LISTEN_ADDRESS` (`L:25552`, `L:48178`) "fixam" rede, mas o código que as liga parece valer só para o host headless (`L:64727`, dentro de `...cn?{...}:{}`, com `cn=gr()`, `L:64117`). (inferido)
    - O único jeito pela tela que fecha a porta para a rede local é "Private network only": sem Tailscale, na prática sobra só o próprio computador. Ver "O que isto muda".

16. **Firewall do Windows: o app não cria regra.** Busca no bundle principal e no preload por `netsh`, `advfirewall`, `NetFirewall`, `FirewallRule`: 0 resultados (só há dicas de firewall para Linux, `L:25637`, `L:64015`). Observado, mas busca em código minificado não prova ausência.
    - O instalador (NSIS) não está no disco para eu ler. O desinstalador não tem esses termos.
    - **Neste PC existem 4 regras de entrada**, todas "Allow", para `C:\program files\maestri\maestri.exe`, qualquer porta, qualquer origem: TCP e UDP, perfis Privado e Público. Nomes no formato `TCP Query User{GUID}C:\program files\maestri\maestri.exe`. (observado ao vivo, somente leitura)
    - O prefixo "Query User" é o das regras que o próprio Windows cria quando alguém clica em "Permitir acesso" no aviso do firewall. Então foram criadas pelo Windows, não pelo app. (inferido)
    - Consequência: o Windows deixa a LAN e redes públicas chegarem na 7434. Quem barra é só o app (tailnetOnly) ou a senha/token.

17. **O que `/api/info` entrega sem token, e por que é público.** (`infoFor`, `L:47846-47878`; capacidades `L:47897-47898`)
    - Sem token: `name` (nome do computador), `protocolVersion`, `capabilities` (lista), `requiresPassword`. Com token a mais: `activeWorkspaceId`, `role` (o papel do chamador), `profile`, `hosts` (endereços acessíveis), `version`/`edition`/`updateAvailable`. (observado)
    - O `GET /api/info` com seu token é o jeito de o Jarvis conferir o próprio `role`. (inferido)
    - Por que é público: o cliente precisa saber o `protocolVersion` e se há `requiresPassword` antes de se parear. O código não explica; é a razão que sobra. (inferido)
    - Vazamento: qualquer um que alcance a porta descobre o nome do PC e que o Maestri está lá.
    - Há também uma checagem do cabeçalho `Host`: só aceita `localhost`, IPs, `*.local`, `*.ts.net` e nomes anunciados; senão 403 "Forbidden host" (`L:47222-47224`, `lK` `L:43358`). O Jarvis deve usar `https://127.0.0.1:7434` ou `localhost`. (observado)

18. **Anúncio na rede (mDNS/Bonjour): não achei.** Busca no bundle principal por `mdns`, `bonjour`, `zeroconf`, `multicast`, `dns-sd`, `ssdp`, `createSocket("udp` → 0 resultados. O que existe: a lista `hosts` (endereços IP das placas de rede + `<nome-do-pc>.local`) que o app calcula e põe no QR e em `/api/info` com token (`reachableHosts`, `L:48131-48153`; `localHostname`, `L:48259-48261`). Na versão com janela, não há anúncios extras (`advertising:{}` vazio, `L:64698-64701`). (observado; nao_encontrado para mDNS)

19. **Push: o app contata um servidor do fabricante (Evercraft/Maestri), mas só se um aparelho pediu push.**
    - Para ter push, o aparelho chama `PUT /api/push/registration` (`L:45148-45152`, `L:43463`). Sem isso, nada sai: `if(r.push===null)continue` (`planDevices`, `L:43324`). Também não sai nada com o Wire desligado (`if(!n.enabled)return`). (observado)
    - O envio é um `POST` JSON feito pelo app (`Id.fetch(e.url,{method:"POST"...` `L:43324`, classe `RemotePush`). A URL e o corpo vêm do núcleo em Swift. Dentro de `resources/cli/maestri.exe` achei o texto `https://push.maestri.dev/v1/send`. (observado no binário; que é ESSA a URL usada na prática = inferido)
    - O que sai: o núcleo recebe `notification` (tipo, título, subtítulo, texto, ids de workspace/terminal/andar) e, por aparelho, `grant`, `keyId` e uma chave guardada localmente (`L:43324`). O conteúdo exato do corpo enviado eu não vejo no JS. (nao_encontrado: busca por `push.maestri` no bundle JS → só no binário)
    - O Jarvis não precisa registrar push. Fica sem tráfego.

### Q4. Identidade TLS

20. **Arquivos** (só nomes), em `%APPDATA%\Maestri\remote\`: `identity.bin` (chave privada, cifrada com o cofre do Windows via Electron `safeStorage`), `certificate.der` (certificado). `L:46565` `mUe="identity.bin"...gUe="certificate.der"`; pasta `identityDirectory:O(we.getPath("userData"),"remote")` (`L:64696`). Também `push-keys` e `attachments` na mesma pasta (construtor do servidor, perto de `L:46935`). (observado)

21. **Persistência.** A chave é carregada se existir (`kUe`, `L:46571-46580`), senão criada (EC P-256, `m_`). O certificado é reusado se a chave pública bate (`bUe`), senão refeito (`IUe`): autoassinado, nome "Maestri", validade de 10 anos (`wUe`, `L:46565`), sem campo SAN (só basicConstraints, keyUsage, extKeyUsage; `L:46673-46676`). (observado)
    - **A impressão digital ("Security key"/"Chave de segurança") é o SHA-256 da CHAVE PÚBLICA, não do certificado** (`L:46567`: `Ln("sha256").update(o)` com `o=SUe(n)`, a chave pública em SPKI). Por isso fica estável enquanto `identity.bin` existir, mesmo que o certificado seja refeito. O QR leva `serverKeyHash` = mesmo hash em base64 (`L:47196`). (observado)
    - Sobrevive a reinício. Sobre atualização do app: a pasta `userData` não faz parte da instalação, então em princípio sobrevive; não verifiquei o instalador. (inferido)
    - Como não há SAN, um cliente Python comum falhará na verificação de nome. O cliente precisa ignorar o nome e conferir o hash da chave pública (fixar a chave), como o Maestri Remote faz. (inferido do formato do certificado)

22. **O que recria a chave:** só a ausência/apagamento de `identity.bin`. As mensagens de erro dizem: "Delete ... to start over, which un-pairs every device" (`L:46645`). Também falha, sem recriar, se o arquivo vier de outro usuário ou computador do Windows (não decifra; `L:46630-46640`). Não achei botão nem comando para "gerar nova chave" (busca: resetIdentity, regenerate, rotate key, new security key → 0). (observado; busca em minificado não prova ausência)
    - Se a chave mudar, os tokens guardados continuam existindo, mas todo cliente que fixou a chave antiga recusa o PC. (inferido)

### Q5. Rótulos da tela (inglês / português do Brasil)

Fonte: locale no `index-B--kIpNA.js` (o arquivo `en-BQ6H4uO7.js` NÃO tem esses textos; é de acessibilidade matemática). Uso: `index-CHaZ5ix8.js`.

23. **Como chegar:** janela "Settings" / "Configurações" (título `preferences.title`) → aba **"Wire"** (nas duas línguas). Abas da janela: General, Terminal, Agents, Shortcuts, **Wire**, License, Updates, Data, About (`E3t`, R:index-CHaZ5ix8.js). (observado)

24. **Seção:** título "Maestri Wire" nas duas línguas, com o interruptor "Maestri Wire". Subtítulo de navegação "Section" / "Seção". As sub-abas só aparecem com o Wire ligado (`c.enabled?`). Ordem no código: `["pairing","manual","network","devices","profile"]`. (observado)

| Elemento | English | Português (BR) |
|---|---|---|
| Sub-aba 1 | Pairing | Pareamento |
| Sub-aba 2 | Manual | Manual |
| Sub-aba 3 | Network | Rede |
| Sub-aba 4 | Devices | Dispositivos |
| Sub-aba 5 | Profile | Perfil |
| Estado | Status: Running / Starting / Not running | Status: Executando / Iniciando / Inativo |
| Rótulo do código | Pairing code | Código de pareamento |
| Texto quando sem código | A pairing code appears here while this tab is open. | Um código de pareamento aparece aqui enquanto esta aba estiver aberta. |
| Botão | Refresh now / "Refreshes in {{duration}}" | Renovar agora / "Renova em {{duration}}" |
| Chave de segurança | Security key (aba Manual) | Chave de segurança |
| Senha | Password / Update password / Confirm | Senha / Atualizar senha / Confirmar |
| Endereços | Addresses; "Tools on this computer only" (127.0.0.1) | Endereços; "Só ferramentas neste computador" |
| Rede | Reachable on / This network / Private network / Not connected / Turned off below | Acessível por / Esta rede / Rede privada / Não conectado / Desativado abaixo |
| Interruptor de rede | Private network only | Somente rede privada |
| Porta | Port | Porta |
| Acesso do aparelho | Access for {{name}}: **Full control** / **Read-only** | Acesso de {{name}}: **Controle total** / **Somente leitura** |
| Títulos da lista | Can use this PC remotely | Podem usar este PC remotamente |
| Ações | Rename {{name}} / Revoke {{name}} | Renomear {{name}} / Revogar {{name}} |
| Aviso | A paired device can run commands on this computer. Pair only devices you trust. | Um dispositivo pareado pode executar comandos neste computador. Pareie apenas dispositivos confiáveis. |

   - A aba Manual só mostra "Addresses" e "Security key" depois que existe uma senha (`e.hasPassword?...:null`, R: `ManualSection`). Sem senha: "Manual pairing is off. Set a password to turn it on." / "O pareamento manual está desligado. Defina uma senha para ligá-lo." (observado)
   - O código aparece na aba "Pairing/Pareamento".

## O que não achei

- **Botão ou campo de tela para "só este computador"** (endereço de escuta 127.0.0.1). Busca: `setListenAddress` e `remoteSetListenAddress` no preload, no renderer e na lista de comandos internos (`L:43156`, `L:43297`). Só existe em linha de comando headless. Busca em minificado não prova ausência, mas a lista de comandos internos é explícita.
- **Regra de firewall criada pelo app ou instalador.** Busca: `netsh`, `advfirewall`, `NetFirewall`, `FirewallRule`, `firewall` no bundle principal e no preload; e `netsh` no desinstalador. O instalador em si não está no disco.
- **Anúncio mDNS/Bonjour/SSDP.** Busca: `mdns`, `bonjour`, `zeroconf`, `multicast`, `dns-sd`, `ssdp`, `createSocket("udp` no bundle principal.
- **Rota do Wire que entregue ou gere código de pareamento.** Busca: tabela de permissões (235 rotas), termos pair/pairing/code/box.
- **Comando ou botão para trocar a chave TLS.** Busca: `resetIdentity`, `regenerate`, `rotate`, `new security key`.
- **Observador de arquivo que releia `preferences.json` com o app aberto.** Busca: `watch`, `reload` em torno do carregador de preferências (`L:23150-23182`) e `fs.watch`/`watchFile` com "prefer/settings".
- **Corpo exato do push enviado a `push.maestri.dev`.** Está no binário Swift, não no JS.
- **Se o instalador mexe em `userData`** numa atualização.

## Não sei

- Se o corpo do push vai cifrado de ponta a ponta. A existência de uma chave por aparelho sugere que sim; não confirmei.
- Se o app aplica `remoteCompanionListenAddress` escrito à mão no `preferences.json` sem reiniciar.
- Se `MAESTRI_LISTEN_ADDRESS` vale na versão com janela (parece que não).
- Se a chave TLS sobrevive a uma atualização por instalador (a pasta é de dados do usuário, mas não vi o script).
- Se o aviso do Windows Firewall é a origem das quatro regras (muito provável pelo nome, mas é dedução).

## O que isto muda no desenho

- **Jarvis já nasce com poder total.** Um token novo é owner e não consegue se rebaixar (PUT `/api/devices/{seu id}/role` com `guest` dá 409). Isso combina com o que ele precisa, pois enviar prompts ao terminal do Maestro é rota "owner". A proteção então não vem do papel: vem de proteger o token e de a porta ficar fechada para a rede.
- **Rebaixar só serve para leitura.** Se um dia o Jarvis precisar de uma credencial só de leitura, a forma é parear uma segunda vez e rebaixar essa segunda com o token da primeira. Não é barreira contra quem tem senha ou código.
- **Restringir ao próprio PC:** na tela, ligar Settings > Wire > Network (Rede) > "Private network only" ("Somente rede privada"). Sem Tailscale, isso deixa passar só 127.0.0.1 e ::1. O Jarvis, local, segue funcionando. Quebra: celular na mesma rede Wi-Fi (app Maestri Remote) e o pareamento "Another Computer" a partir de outro computador na LAN. Se houver Tailscale, aparelhos da tailnet continuam entrando. O fechamento total (só 127.0.0.1) existe só por linha de comando headless ou edição de arquivo: não recomendo como primeira opção.
- **Cliente do Jarvis:** conectar em `https://127.0.0.1:7434`, sem verificar nome (o certificado não tem SAN) e FIXANDO o SHA-256 da chave pública (o "Security key" da aba Manual). Guardar o token fora do código; ele vale 30 dias sem uso, então o Jarvis deve fazer pelo menos uma chamada por mês.
- **Como parear sozinho:** o código só existe com a aba "Pairing" aberta (vale 5 min). Para automatizar, o dono define uma senha (8+ caracteres) em Manual; aí o Jarvis se pareia com `{"password":...}`. Cuidado com o bloqueio: 5 erros por origem local.
- **Efeitos colaterais a avisar ao dono:** cada pareamento mostra notificação do Windows; o Jarvis não deve registrar push (evita tráfego para `push.maestri.dev`); a regra de firewall do Windows já deixa a LAN chegar na 7434.
