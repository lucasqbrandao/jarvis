# Conferência G:A1 (papel do aparelho recém-pareado)

Veredito: REFUTADA (a parte central está certa, mas a frase "não consegue se rebaixar pela API" e "não tem outra trava" é larga demais).

Arquivo base: C:/Users/Pichau/projetos/Jarvis/pesquisa/maestro/_trabalho/asar/out/main/index.linhas.js

## O que confirmei (observado)
1. Aparelho novo nasce owner. Linha 47671: o registro novo tem `role:"owner"`. Só achei esse ponto de criação (busca por `role:"owner"` e `role:"guest"`: só 47671 cria; os outros só leem).
2. A rota `PUT /api/devices/{id}/role` existe. Linha 43463: `t[1]==="devices"&&t[3]==="role"` devolve `kind:"setDeviceRole"`. A tabela de permissões (linha 43451) diz `setDeviceRole:{access:"owner"}`.
3. A trava existe. Linhas 47456-47463: `if(n!==null&&I(n.id,r)&&a==="guest")` responde 409 "A device cannot make itself read-only". Só aceita "owner" ou "guest" (linha 8404, `Hc`). Papel inválido dá 400.
4. Nessa rota não há outra trava. O resto de `handleSetDeviceRole` só checa se o aparelho existe (404) e chama `setDeviceRole` (47150), que só troca o papel e derruba sockets presos ao papel antigo. Um owner pode rebaixar OUTRO aparelho por essa rota. Não há trava de "último owner" nela.

## O que o investigador não viu (observado)
5. Existe uma SEGUNDA rota de papel no mesmo servidor: `PUT /api/box/devices/{id}/role` (linha 43463, `WMe`: `e[1]==="box"`, `kind:"setBoxDeviceRole"`). Ela é atendida em 45114-45119 (`a1e`), exige token, e a tabela marca `ownerOnly`.
6. Essa rota tem travas diferentes (linha 43563, função `g8`): se o aparelho é o único owner, responde 409 "The last owner pairing cannot be removed or made read-only". Se é o próprio aparelho e não veio `confirmThisPairing:true`, responde 409 "This is the pairing this request came through".
7. Consequência: com `{"role":"guest","confirmThisPairing":true}` nessa rota, um aparelho PODE se rebaixar, desde que não seja o último owner. Ou seja, "não consegue se rebaixar pela API" não vale para a API inteira, só para `/api/devices/{id}/role`.

## O que não consegui provar
- Se a rota `/api/box/...` responde de fato no Maestri de mesa (e não só no modo "Box"). No código ela passa pelo mesmo servidor (45114) sem checar o modo, mas os dados `boxPages` podem vir vazios. Isso só se prova com teste ao vivo.
- Se o cabeçalho `maestri-requester-role` (43362, valor "owner") é posto pelo próprio cliente. A checagem `bK` (43463) que o usa vale só para rotas de partituras, não para a de papel. Para a rota de papel, o que importa é a tabela `ownerOnly`.
- A função `I` (comparação de ids) não foi achada no arquivo; é usada como igualdade de id em todo lugar. Inferido, não visto.

## O que isto muda no desenho
- Para o Jarvis: a frase certa é "em `/api/devices/{id}/role` um aparelho não se rebaixa (409); existe `/api/box/devices/{id}/role` que permite, com confirmação".
- Não se deve contar com "owner não vira read-only sozinho" como proteção. Só vale para uma das duas rotas.
- Rebaixar o Jarvis para Read-only só funciona se outro owner (o app no PC) fizer isso.
