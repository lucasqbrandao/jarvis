# Contestação da revisão "fatos"

Segundo leitor, só leitura. Fui ao lugar que cada achado nomeia: o desenho, o programa de teste (`spike/wire_teste.py`), os relatórios E a I e as conferências. Nada foi enviado ao Maestri.

## Resumo

- Nenhum achado caiu por inteiro.
- F3 e F4 procedem como estão.
- F1, F2, F5, F6 e F7 procedem em parte. Em cada um, o problema existe, mas um pedaço foi lido a mais ou a correção sugerida é larga demais.

## F1. Dois caminhos de envio: PROCEDE EM PARTE

Procede:
- Seção 6, passo 3, manda achar o identificador "na conversa". Isso só existe com face de chat (E-E1 itens 8 e 9; E-E2 itens 3 e 4).
- A seção 5 descreve a reserva (texto da tela) sem dizer que ela perde a conferência de entrega. A seção 8 só fala em "perda dita na entrega", sem dizer qual.
- O passo 1 não confere a face de chat. Seção 14 não pede UUID, e E item 2 diz que o campo é UUID.

Não procede:
- "Passa a colar cru sem avisar". Pelo passo 3, sem identificador em 10 segundos a página mostra "não sei se chegou". O defeito é uma mensagem de estado ruim, não silêncio.
- A correção "recusar se não houver face de chat" mata a reserva que a seção 5 mantém de propósito.

Correção certa: o passo 1 lê a face. Com chat, confere pelo identificador (UUID, guardando o id da entrada ao aparecer, porque a correlação expira, E-E2 item 30). Sem chat, a seção 5 diz que o "entregue" vira "colado, sem conferência".

## F2. Terminal do Maestro: PROCEDE EM PARTE

Procede:
- Três presets ativos têm Maestro Mode (A item 3, A-A6 item 6, C item 45). O desenho (seções 6, 7 e 14) fixa "pelo identificador" mas não diz como o `maestro-preparar` escolhe. Seção 15 só diz "nomes se repetem".
- O id certo é `TerminalCard.id` (I item 9); `nodeId` é outra coisa. Id que não é UUID dá 400 (E item 1). O desenho só diz "identificador".

Não procede:
- "A trava do M0 não separa o Maestro dos diretores". O M0 não precisa separar. `wire_teste.py:578` recusa qualquer terminal com `isManager` e, depois, `:580` exige o nome exato "Teste Jarvis". Diretores são recusados também. A trava é mais estrita do que o achado supõe.
- "Ler o feed acorda terminais". I item 11 diz que **assinar** o feed (WebSocket) acorda. O desenho consulta por GET, e isso é exatamente a pergunta 4 do M0. Falta só dizer o que o `maestro-preparar` faz se a resposta for "sim".

Correção certa: `maestro-preparar` lista candidatos (nome, andar, tipo, id) e o dono escolhe e confirma pelo nome. Não usar `isManager` para escolher. A frase sobre o M0 sai.

## F3. Bytes escritos no terminal: PROCEDE

- Seção 7: "exatamente o que será enviado, byte por byte". E item 4 e "O que não achei": os bytes escritos no terminal (colar entre marcas, Enter) vêm do núcleo nativo e são inferidos. F item 3.4: no chat o Maestri ainda acrescenta cabeçalho.
- O risco dos caracteres de controle é concreto. A v1 limpa texto para exibir com `limpar_texto` (`jarvis/texto.py`), que troca controle por espaço. Se o cartão usar isso, mostra um texto e envia outro. Se não usar, o controle fica invisível no cartão.
- Correção do achado serve. Acrescento: incluir também os caracteres de direção de texto que a v1 já trata como perigosos (U+202A a U+202E e U+2066 a U+2069).

## F4. Seção 13.1 e plano B: PROCEDE

- "As conversas dele com os diretores não mudam (código)". Os diretores devolvem por `maestri ask "Empresa · Maestro"` (C item 8). Nenhum relatório leu como o `ask` entra num terminal em face de chat. O apoio é só o texto da skill (F item 3.5). O rótulo "(código)" não se sustenta.
- "Muda duas coisas" omite a terceira: digitar direto no terminal passa a ser pela caixa do chat (F "Não sei" 3). E item 14 cita `resetSession` na lista de efeitos da virada.
- Plano B "pelo preset": F-A2 ressalva 1 diz que preset só muda terminal novo ou `recruit --replace`. C item 40 mostra terminal que seguiu com o comando antigo do preset. O preset vem de `maestri/presets.json` da empresa (C item 6). Mexer nele é mexer na empresa, contra o objetivo 5.
- Correção do achado serve.

## F5. Estado e envio durante o trabalho: PROCEDE EM PARTE

Procede:
- Nenhuma pergunta do M0 testa se o estado sobe e desce, nem se o pedido de permissão aparece. I item 26 diz que a doc não explica como o pedido é detectado. A promessa "avisa que há um pedido" (seção 11) e "precisa do senhor" (seção 6, passo 5) não tem prova.

Não procede por inteiro:
- O desenho usa o estado da **conversa** (seção 14), que E item 13 chama de o sinal mais exato. O achado critica a heurística do cartão (`needsAttention` do feed), que é o outro sinal.
- Enviar com o Maestro ocupado: I item 3 traz a doc dizendo que, no chat, "working does not forbid another composed message". A lacuna de E é do caminho sem chat. O que falta provar é o que o Claude Code faz com a mensagem, não se o Maestri aceita.

Correção certa: pôr no M0 só duas coisas, transição do estado e envio durante o trabalho no chat. Até lá, a faixa não promete "precisa do senhor".

## F6. Recusas do Wire e licença: PROCEDE EM PARTE

Procede:
- O desenho não cita 403 "Workspace locked" nem o 503 de licença não decidida (E item 1). A seção 6 só lista Maestri fechado, Wire desligado, credencial recusada, terminal parado.
- `409` vem da doc (I item 1). E item 6 manda tratar recusa pelo texto, não pelo número. As duas respostas de "não enviado" (503 do núcleo, `notAcceptingMessages`) não são distinguidas.
- B item 23: ninguém sabe se o plano grátis cobre o Wire.

Narrower:
- "O Maestri está em teste com 1 workspace" não está medido. A item 22 achou só o texto da tela ("Trial", "Limited to 1 workspace") no código. C item 42 diz "plano gratuito com um workspace só". B item 22 diz que o grátis tem todos os recursos.
- F-chat 4.6 não viu checagem de licença no caminho do chat. O 503 de licença é do caminho de prompt.

Correção certa: licença e workspace trancado entram na seção 6. Tratar recusa pelo texto, número como dica. Uma pergunta ao dono na seção 13, não no M0.

## F7. Reabrir, atualizar, cair: PROCEDE EM PARTE

Procede:
- O M0 não testa fechar e reabrir. H "Não sei" (último item) diz que só um teste de reabertura mostra se o terminal volta. O uso da seção 4 ("abrir normalmente e depois fechar a janela") depende disso.
- Nenhum relatório mostra que o id do terminal sobrevive à reabertura.

Não procede:
- "Só o caso feliz está tratado". A seção 7 já diz: se a chave do servidor mudar, o Jarvis para e avisa. Se o identificador sumir, para e pede `maestro-preparar`. A seção 4 já avisa que os terminais só voltam com a janela carregada, marcado "inferido". Seção 6 trata terminal parado.
- "Registrar que os fatos 'código' são do build 165". O cabeçalho já diz Maestri 0.31.3. É só redação.

Correção certa: uma linha no M0 (fechar, reabrir, ver se o Maestro volta com o mesmo id e a mesma chave) e uma frase na seção 4 dizendo que atualização automática e queda também param o Maestro.
