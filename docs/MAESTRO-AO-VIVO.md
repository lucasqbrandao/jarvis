# Jarvis e o Maestro: roteiro para o dia ao vivo

Nada disto foi rodado contra o Maestri de verdade.

Este roteiro é para o dia em que o Senhor Lucas for parear.
Tudo o que o Jarvis faz com o Maestro foi testado só contra um Wire de mentira, que roda neste computador.
O que o Jarvis supõe sobre o Maestri está marcado no código com `A PROVAR NO M0`.
Este roteiro serve para provar essas suposições, uma a uma.

Duas regras valem o tempo todo:
- Nada aqui mexe no terminal do Maestro antes da Parte 3.
- Se algo parecer estranho, pare e não tente de novo. Um envio repetido pode chegar duas vezes.

Os comandos saem da pasta do projeto.
Neste roteiro, `PY` quer dizer o Python do projeto: `.venv\Scripts\python.exe`.
Nunca use o `python` do PATH: ele é um 3.8 antigo, e o Jarvis não roda nele.

## Parte 1. O teste descartável

O teste usa o programa `pesquisa/maestro/spike/wire_teste.py`.
Ele não faz parte do Jarvis e é para jogar fora depois.
Ele só aceita um terminal chamado exatamente "Teste Jarvis" que o Maestri diga que não é Maestro.
Ele nunca toca no terminal do Maestro nem em outro terminal da empresa.
Ele guarda a credencial dele numa entrada própria do cofre, `Jarvis/maestri-wire-leitura`, e o aparelho dele aparece no Maestri como "Jarvis-sonda-leitura".
Por isso ele não atrapalha o pareamento de verdade, que vem depois.

Antes de começar:
1. Abra o Maestri.
2. Crie, por conta própria, um terminal novo chamado **Teste Jarvis**, num workspace de teste ou fora da empresa, com o mesmo tipo de agente do Maestro (o Claude Code).
3. Deixe o terminal rodando.

Os passos. Rode cada um e leia a saída antes do seguinte.

1. `PY pesquisa/maestro/spike/wire_teste.py estado`
Vê se a porta atende e mostra a chave de segurança.
O programa confere pelo Windows que quem atende a porta é o `Maestri.exe` instalado.
Precisa dizer "PASSOU".
2. `PY pesquisa/maestro/spike/wire_teste.py parear`
O Maestri mostra um código de 6 dígitos em Configurações, aba Wire.
Digite quando o programa pedir.
Nada aparece na tela.
O aparelho nasce com Controle total, e o programa avisa.
3. `PY pesquisa/maestro/spike/wire_teste.py listar --aceitar-controle-total`
Rode duas vezes: uma com a janela do Maestri aberta e outra com ela escondida na bandeja.
A saída lista os workspaces e os terminais.
Copie o id do terminal "Teste Jarvis". Você vai usá-lo nos passos seguintes, no lugar de `ID`.
4. `PY pesquisa/maestro/spike/wire_teste.py chat-ler --terminal ID`
Só lê.
Mostra as chaves do retrato, o estado da conversa e as últimas falas.
5. `PY pesquisa/maestro/spike/wire_teste.py chat-ligar --terminal ID`
Liga o modo chat no terminal de teste.
Pede confirmação.
Olhe a janela do Maestri: a sessão do agente continua viva?
6. `PY pesquisa/maestro/spike/wire_teste.py enviar-teste --terminal ID`
Manda uma frase fixa ao terminal de teste e espera até 2 minutos pela resposta.
Pede confirmação.
Se disser "não sei se chegou", olhe o terminal no Maestri.
Não rode de novo sem olhar.
7. `PY pesquisa/maestro/spike/wire_teste.py chat-desligar --terminal ID`
Desliga o modo chat.
Confira se o terminal voltou a ser como era.
8. `PY pesquisa/maestro/spike/wire_teste.py esquecer`
Pede ao Maestri para revogar o aparelho do teste, confere, e apaga a credencial do cofre.
No fim, abra Configurações, aba Wire, Dispositivos, e veja que "Jarvis-sonda-leitura" sumiu.
Se não sumiu, revogue à mão.

Se o Maestri não estiver na porta padrão, ponha `--porta N` logo depois do nome do arquivo, antes do comando.

## Parte 2. O que olhar e o que ajustar

### As cinco suposições

Quase todas moram em `jarvis/maestro/leitura.py`; as que ficam fora estão listadas logo abaixo da tabela.
Se a resposta do Maestri for outra, o ajuste é no lugar indicado, e o teste da função muda junto (`tests/test_maestro_leitura.py` ou `tests/test_maestro_wire.py`).

| Suposição | O que olhar na saída | Se for outra, ajuste |
|---|---|---|
| **A1.** O retrato da conversa é um objeto com `enabled` (verdadeiro ou falso), `status` (texto), `entries` (lista) e `correlations` (lista de pares `entryId` e `clientMessageId`). | Passo 4, linha "Chaves do retrato". Devem aparecer `enabled`, `status`, `entries` e `correlations`. | `ler_retrato`, as linhas que leem `enabled`, `status`, `correlations` e `entries`. |
| **A2.** Cada fala tem `id`, `role` (`user` ou `agent`), `kind` (`message`, `progress`, `final` ou `divider`) e `text`. | Passo 4, linha "Chaves de uma fala" e as linhas `[role/kind]`. No passo 6, as falas novas. | `ler_retrato` e as tabelas `_AUTORES` e `_TIPOS` no começo do arquivo. Se o texto vier em pedaços, `_juntar_segmentos`. |
| **A3.** O `status` vale `idle`, `working`, `needsAttention`, `interrupted`, `unavailable.notRunning` ou `unavailable.unloaded`. | Passo 4, linha "status". Passo 6, as linhas "estado da conversa =" e o fim "estados vistos". | `classificar`. Se os nomes mudarem, mude as comparações. Se um estado não estiver na lista, hoje ele cai em "precisa do senhor", e o Jarvis não envia. |
| **A4.** Todo erro vem como `{"error": {"code": ..., "message": ...}}`. | Qualquer recusa na saída ("O Maestri RECUSOU", "respondeu 4xx"). Veja o corpo mostrado. | `ler_erro`. Confira também as palavras `notRunning` e `notAcceptingMessages`, que dão os motivos "não está rodando" e "não aceita mensagens". |
| **A5.** O cartão de terminal no painel vem em `items[].terminal`, com `id`, `name`, `floorName`, `agentType`, `isManager`, `isRunning` e, só no modo chat, `chatPreview`. | Passo 3, a linha de cada terminal. Passo 5, a linha "Depois": o `chatPreview` aparece depois de ligar? | `_cartao` e `ler_terminais`. O identificador é o do cartão do terminal, não o do nó do canvas. |

Há mais três marcas `A PROVAR NO M0` no mesmo arquivo, fora da tabela:
- `ler_info`: `capabilities` com `terminalChat`, `protocolVersion` e `role`. Veja o passo 3 (a linha "protocolo"). O Jarvis só aceita o protocolo 1 (`PROTOCOLO` em `jarvis/maestro/wire.py`).
- `ler_pareamento`: `token`, `deviceId`, `role` e `protocolVersion` da resposta de `/pair`. Veja o passo 2.
- `ler_workspaces`: a chave `workspaces`. Veja o passo 3.
- O tipo dos identificadores (`id` das falas, dos terminais e dos workspaces, e `entryId`): o Jarvis aceita texto e também número inteiro, que ele lê como texto (`_id` em `leitura.py`). Os ids que vão num endereço também precisam caber no formato `_IDENTIFICADOR` de `jarvis/maestro/wire.py` (letras, números, `-` e `_`, de 4 a 128). Veja os passos 3 e 4.

Fora de `leitura.py`, em `jarvis/maestro/wire.py`:
- O status de cada pedido de escrita: o envio da frase (passo 6), ligar e desligar o modo chat (passos 5 e 7) e revogar o aparelho (passo 8). O Jarvis aceita qualquer 2xx (`_ACEITOS_NA_ESCRITA`). O programa de teste só aceita 200: se num desses passos ele disser "O servidor respondeu 201" (ou 202, ou 204), o Maestri aceitou com outro status. Anote, e no passo 6 olhe o terminal no Maestri antes de qualquer coisa, porque a frase pode ter chegado.
- O pedido que confere a revogação: `GET /api/workspaces` (`conferir_credencial`), que exige credencial; o `/api/info` responde sem ela. O passo 8 do programa de teste confere do mesmo jeito.

O programa de teste imprime só nomes de chaves e de estados.
Não copie para o repositório nenhum texto de tela de terminal.
Se for anotar uma saída, tire antes qualquer coisa que pareça chave.

### As nove perguntas do desenho

Elas estão na seção 8 do desenho (`docs/superpowers/specs/2026-11-21-jarvis-maestro-design.md`).

| Pergunta | O que olhar | Se a resposta for "não", ou outra |
|---|---|---|
| 1. Com credencial, o Wire e o chat atendem com a janela escondida? | Passo 3, com a janela escondida: a lista vem? Passos 4 e 6 também. | Nada a ajustar no código. Volta para o Senhor Lucas: janela minimizada, outro caminho, ou parar. |
| 2. Ligar o modo chat num terminal que já roda preserva a sessão do agente? E desligar devolve tudo como era? | Passo 5: as linhas "Antes" e "Depois" (`isRunning`, `status`, `lastActiveAt`, `isLive`) e a janela do Maestri. Passo 7 igual. | Só ligar o modo chat no Maestro com ele parado. Ajuste o texto da pergunta `_PERGUNTA_DO_CHAT` em `jarvis/__main__.py` e este roteiro. |
| 3. O Claude Code responde pelo `maestri say` quando a mensagem chega pelo chat? | Passo 6, no resumo: "resposta final a este envio=sim". | Volta para o Senhor Lucas. Sem resposta pelo chat, o Jarvis não serve para ler o Maestro. |
| 4. Que estado a conversa mostra logo depois de uma resposta, durante o trabalho e diante de um pedido de sim ou não? | Passo 6: "estados vistos". Para o sim ou não, peça ao agente do "Teste Jarvis", pelo Maestri, algo que exija confirmação, e rode `chat-ler`. Olhe também este caso: o agente dá uma resposta final pelo chat e **depois** para num pedido de sim ou não que não nasceu do chat (por exemplo, uma confirmação pedida no próprio terminal). Rode `chat-ler` com o pedido na tela: qual `status` aparece, e qual é a última fala? | Ajuste `classificar` em `leitura.py`. Hoje `needsAttention` dá sempre "precisa do senhor", mesmo com uma resposta final como última fala, e o Jarvis não envia. Só troque isso se o caso acima mostrar um `status` diferente de `needsAttention` com o pedido na tela. Se os estados novos mudarem as frases, `_DETALHE_DO_ESTADO` e `_RECUSA_DO_ESTADO` em `jarvis/maestro/servico.py`. Enquanto um sinal for duvidoso, vale a recusa de envio. |
| 5. O que o Claude Code faz com uma mensagem que chega enquanto ele trabalha? | Com o agente de teste ocupado numa tarefa longa, rode `enviar-teste` e olhe se a frase entra numa fila ou atropela o trabalho. | Fica a recusa, que é o padrão. Liberar o envio durante o trabalho é decisão do Senhor Lucas, e mudaria o passo 8 de `_enviar_com_a_vez` em `servico.py`. |
| 6. O pedido de revogar o próprio aparelho funciona? | Passo 8: a frase "Conferido: o token antigo já não vale", e o aparelho sumir da lista. | A revogação fica só à mão. Ajuste `_revogar` em `jarvis/__main__.py` e `Ponte.revogar` em `jarvis/maestro/wire.py`, e a seção "Como revogar e remover" do `docs/ENTREGA.md`. |
| 7. Pedir o painel acorda terminais parados? | Passo 3: compare o número de terminais rodando antes e depois da lista. | Se não acorda, o aviso de `_PERGUNTA_DA_LISTA` em `jarvis/__main__.py` pode sair. Se acorda, ele já está lá. |
| 8. Depois de fechar e reabrir o Maestri, o terminal do Maestro volta com o mesmo identificador e a mesma chave? | Só com o Senhor Lucas presente e querendo: fechar e reabrir derruba os agentes abertos. Rode o passo 3 antes e depois e compare o id; rode o passo 1 e veja se a chave bate com a guardada. | Se o id mudar, o preparo precisa ser refeito a cada reinício do Maestri. Até lá a faixa do Jarvis diz "O Maestri não acha mais o terminal do Maestro. Rode maestro-preparar e abra o Jarvis de novo." (`nao_achado` em `_FRASE_DO_ERRO`, `servico.py`). Diga isso no `docs/ENTREGA.md`. Se a chave mudar, o Jarvis para de propósito (veja `jarvis/maestro/tls.py`). |
| 9. O plano gratuito do Maestri deixa usar o chat e o envio? | Passos 5 e 6: o Maestri recusou algo? Leia o corpo da recusa. | Volta para o Senhor Lucas, porque seria gasto. |

Uma pergunta a mais, fora do desenho: **mensagens de diretores ou da PMO entram no chat do Maestro como `role: user`?** Olhe no passo 4 ou 6 se aparece alguma fala `user` que não foi o programa de teste que mandou. Se aparecer, a página do Jarvis a mostraria como "Você, para o Maestro", e uma fala alheia com o mesmo texto confirmaria "entregue" (`_achou` em `servico.py`, `falaParaOMaestro` em `jarvis/web/app.js`). Anote e pare antes da Parte 3.

## Parte 3. Os portões M1 a M5

Só comece aqui se a Parte 1 e a Parte 2 deram certo.
Agora é o terminal do Maestro de verdade, com o Senhor Lucas presente.
A volta do modo chat já foi ensaiada no passo 7 da Parte 1, no terminal de teste.
No Maestro, ensaie de novo antes de ligar, nesta ordem:
1. `PY -m jarvis maestro-preparar`: escolha o terminal do Maestro e, na pergunta do modo chat, responda **N**.
2. `PY -m jarvis maestro-preparar --desligar-chat`: confirme. O modo já está desligado, então nada muda no Maestro; o ensaio prova que o comando de volta funciona no terminal escolhido.
3. Só então, se o Senhor Lucas quiser, `PY -m jarvis maestro-preparar` de novo, e responda **s** na pergunta do modo chat.

Dois itens da seção 13 do desenho, que só ele decide, vêm antes de começar:
- Ligar o modo chat no terminal do Maestro. Muda como ele recebe as mensagens, e dá para desligar.
- Ligar "Somente rede privada" no Maestri, em Configurações, aba Wire, Rede. Isso quebra o aplicativo de celular do Maestri pelo Wi-Fi.

| Portão | Comandos | O que ele precisa ver |
|---|---|---|
| **M1. Ponte e estado** | `PY -m jarvis maestro-parear`, depois `PY -m jarvis maestro-preparar`, depois `PY -m jarvis conferir` e `PY -m jarvis`. Para o "Maestri fechado", saia do Maestri pelo ícone da bandeja (Sair). Fechar a janela não basta: ela só se esconde, e o Wire continua atendendo. **Sair derruba todos os agentes abertos**, o Maestro e os diretores: faça só com o Maestro livre e o Senhor Lucas querendo. | Com o Maestri escondido na bandeja, a faixa mostra o estado certo: "livre" com o Maestro parado, "trabalhando" quando ele trabalha. Com o Maestri fechado pela bandeja, "sem contato", com a frase do motivo. Ao reabrir o Maestri, a faixa volta sozinha; se ela pedir `maestro-preparar`, o terminal voltou com outro identificador (pergunta 8). O `conferir` mostra a credencial como "sim" e o terminal escolhido. |
| **M2. Ler** | `PY -m jarvis`. Escreva à mão, no chat do Maestro no Maestri, uma conversa curta. Depois peça ao Jarvis: "o que o Maestro disse?". | A conversa feita à mão aparece na janela do Jarvis, na ordem certa, com o nome "Maestro". As falas antigas aparecem marcadas como anteriores. O pedido ao Jarvis lê a conversa e mostra o que ela diz como dado. |
| **M3. Envio direto** | Na janela do Jarvis: `@maestro responda só: recebido`. Depois saia do Maestri pelo ícone da bandeja (fechar a janela não basta, e sair derruba todos os agentes abertos: só com o Maestro livre e o Senhor Lucas querendo) e escreva `@maestro oi`. | Primeiro aparece "entregue" e, em seguida, a fala "recebido", com o Maestri escondido. Com o Maestri fechado, aparece uma recusa clara e nada é enviado. Reabra o Maestri e confira que "oi" não chegou. |
| **M4. Envio pelo modelo** | Na janela: "Jarvis, pergunte ao Maestro: responda só: recebido". Primeiro recuse o cartão. Peça de novo e confirme. | Ao recusar, nada chega ao Maestro. Ao confirmar, chega o texto exato do cartão, com a marca `[Escrito pelo Jarvis, confirmado pelo fundador]` na frente. |
| **M5. Entrega** | Primeiro, se o Senhor Lucas quiser o Maestro de volta como era, `PY -m jarvis maestro-preparar --desligar-chat` (depois do `maestro-esquecer` o Jarvis já não consegue desligar o modo chat). Depois `PY -m jarvis maestro-esquecer`. Num dia real de uso, olhe o gasto na janela. | A saída do `maestro-esquecer` diz que o Maestri revogou o aparelho "Jarvis", e ele some da lista em Configurações, aba Wire, Dispositivos. É isso que prova a revogação: o `conferir` mostra a credencial como "não" sem ler o cofre quando `dados/maestro.json` já não existe. O custo medido num dia real vai para `dados/PROGRESSO.md`. |

Se um portão falhar, pare ali.
Anote o que apareceu, sem copiar texto de tela de terminal nem nada que pareça chave.
Depois ajuste só a função que a Parte 2 indica.

Ainda não existe teste automático ao vivo.
Se um dia existir, ele só roda com `JARVIS_TESTES_SISTEMA=1`, e só com o Senhor Lucas presente.
