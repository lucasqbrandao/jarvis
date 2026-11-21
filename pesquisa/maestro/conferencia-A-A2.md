# Conferência da afirmação A:A2 (modo headless do Maestri)

Veredito: **confirmada**, com duas ressalvas pequenas.

## O que procurei
Fui direto ao arquivo original "C:/Program Files/Maestri/resources/app.asar" (176.628.258 bytes, 18/nov).
Não usei o relatório do investigador como fonte. Recortes salvos em `_trabalho/confA2-*.txt`.
Comandos: `grep -a -o -b -E` com contexto limitado e `dd` para fatiar bytes.

## O que achei
1. (observado) Texto de ajuda, byte ~157288938: "maestri-host  Start Maestri as a headless host (no window, no display)."
   e, byte 157289112: "maestri-host is maestri-app --headless with the switches a server needs."
   Byte 157289185: "MAESTRI_HEADLESS=1 also starts the headless host." (`_trabalho/confA2-help.txt`)
2. (observado) Código, byte 157282608: `Ume="--headless",Hme="MAESTRI_HEADLESS"` e na função
   `readLaunchMode`: `if(!(n||r.includes(Ume)||e[Hme]==="1"))return{kind:"desktop"}`.
   Ou seja, sem a flag ou a variável, abre o app normal. Bate com a afirmação.
3. (observado) Porta: `const vU=7434` (byte 156638997). Ajuda, byte 157293372:
   "The host listens on TCP port 7434 on every interface."
   Ressalva: é o **padrão**, dá para trocar: "config port <number>  Listen on another port (default 7434)."
4. (observado) Comandos na ajuda (`_trabalho/confA2-help2.txt`): pair, status, doctor, devices.
   Há mais: remove, password set/clear, license status/activate/pick, config.
5. (observado) Liga o Wire sozinho: byte 159116626 `cn&&!n.getRemote().enabled&&await n.setRemote({enabled:!0})`,
   e `cn=gr()` onde `gr()` é `isHeadlessHost` (byte 157288073: `function gr(){return Gi.kind==="host"}`).
   O ajuste "remote" é o que a tela chama de "Maestri Wire" (texto de tradução: `"remote":{"title":"Maestri Wire",...}`).
6. (observado) Feito para Linux: "install-service [user] (maestri-host only) Install and start the systemd service."
   e log "[headless] display backend: maestri-host's own Xvfb, display ...".

## O que não achei
- Nada que diga que o modo headless funciona ou não no Windows.
  Busca: `grep -a -o -E 'win32.{0,40}headless|headless.{0,60}win32'` no app.asar inteiro: vazio.
  Arquivo minificado e enorme: vazio não prova ausência.
- Não procurei um executável "maestri-host" separado na pasta do app.

## Não sei
- Se `Maestri.exe --headless` sobe de fato no Windows (não rodei, é proibido pelas regras).
- Ressalva de nome: "maestri-box" substitui "maestri-host" quando existe o arquivo `server-edition`
  (byte 157282608: `cr=es===null?"maestri-host":"maestri-box"`). Não muda a afirmação.
