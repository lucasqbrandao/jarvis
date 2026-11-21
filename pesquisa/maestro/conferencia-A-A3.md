# Conferência da afirmação A:A3 (Maestri Wire)

Veredito: **refutada em um ponto** (o resto confere).

## O que procurei
- Textos de interface, rotas e permissões do Wire no `C:/Program Files/Maestri/resources/app.asar` (grep -a -o com contexto curto; recortes em `_trabalho/chk-A3*.txt`).
- A preferência em `C:/Users/Pichau/.maestri/preferences.json`.

## O que achei
1. observado: o Wire existe e é feito para ferramentas externas. Texto da interface: "Allow other devices and tools to connect securely to Maestri and control it through the {{wire}} protocol." e "Give one of these to whatever is pairing manually: {{remote}}, or a tool of your own." (app.asar, chk-A3.txt).
2. observado: um dispositivo pareado recebe um de dois níveis: "owner":"Full control" e "guest":"Read-only" (mesmo trecho).
3. observado: rota `/api/terminals/<id>/prompt` vira `{kind:"terminalPrompt"}` (`case"prompt":return{kind:"terminalPrompt",terminalId:r}`), e há `terminalPromptPath` e `terminalStreamPath` = `/api/terminals/${t}/stream`, com o parser `bDe` (chk-A3e.txt).
4. observado: `handleTerminalPrompt` (função yve) chama `t.deliverPrompt(r,d)` (chk-A3.txt).
5. observado, e é a correção: a tabela de permissões diz `terminalPrompt:{access:"owner",scope:"terminal"}`. Ou seja, **só "Full control" pode mandar prompt**. "Read-only" não basta. A afirmação dá a entender que qualquer um dos dois serve.
6. observado: se o terminal estiver em modo chat (`FT(c.terminal)`), o pedido vai para outra função (Qxe, via chatWire), não para yve/deliverPrompt. Então "chama deliverPrompt" vale para o terminal comum, não para todos.
7. observado: `preferences.json:215` `"remoteCompanionEnabled": true`; linha 216 `"remoteCompanionTailnetOnly": false`.

## O que não achei
- O método HTTP (POST) da rota de prompt. Olhei 5000 bytes antes do roteador (offset 158175394) e não há checagem de método nesse trecho. Os verbos vizinhos (restart, kill) sugerem POST. inferido, não provado.

## Não sei
- Se o Wire está de fato rodando agora, nem quais dispositivos estão pareados. Não abri app nem dados de pareamento (podem conter chaves).
