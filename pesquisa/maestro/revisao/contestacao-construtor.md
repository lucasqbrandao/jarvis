# Contestação dos achados do construtor (segunda leitura)

Revisor: segundo leitor cético. Só leitura. Nenhuma chamada ao Maestri.
Base: desenho de 21/11, `jarvis/portao.py`, `jarvis/sessao.py`, estudos wire/E, F e I.

## Resumo

- C1 procede.
- C2 procede em parte.
- C3 procede.
- C4 procede em parte.
- C5 não procede.
- C6 procede.
- C7 procede.
- C8 procede em parte.

## C1. Texto do cartão x texto enviado: PROCEDE

- `portao.py:230` faz cinco cópias dos argumentos. A frase sai de `c_frase`; a execução usa `c_exec`, crua.
- `portao.py:368-373` limpa a frase (`texto.py:8-15` troca quebra de linha e tabulação por espaço), mascara e recusa acima de 800.
- Logo, o cartão pode mostrar texto diferente do enviado. A frase ainda leva um prefixo, então o texto útil fica abaixo de 800.
- O desenho (seção 7) diz que o portão "já garante" byte por byte. Isso é falso no código atual.
- `sessao.py:22` fixa `LIMITE_TEXTO = 4000` para a mensagem do usuário, o que confere com o `@maestro`.
- Conserto do construtor serve. Alternativa mais simples: recusar o envio se o texto mudar ao ser limpo ou mascarado. Em qualquer caso, corrigir a frase da seção 7 e o teste da seção 10.

## C2. Enviar com o Maestro ocupado: PROCEDE EM PARTE

- Real: a seção 6, passo 1, só confere "rodando". O estudo E (item 7) diz que o envio não olha se o agente está ocupado e manda olhar `isActive` e `needsAttention`.
- O construtor ignorou um sinal melhor: o feed traz o item `pendingPrompt` (agente esperando Y/n), em `wire/I-doc-publica.md:30`.
- Parte errada do conserto: "trabalhando deixa enviar" se apoia em fila que ninguém provou. O estudo E ("Não sei") diz que não se sabe se a mensagem entra na fila ou atrapalha a tarefa.
- Parte errada 2: bloquear por `needsAttention` pode bloquear depois de toda resposta (ver C7).
- Conserto certo: bloquear com `pendingPrompt` ou `maestroRequest`. Para "trabalhando", bloquear por padrão e pôr o teste "enviar durante o trabalho" no M0 (seção 8). O fracasso 5 da seção 3 (perder trabalho) pede isso.

## C3. Quando o acompanhador consulta: PROCEDE

- Seção 6 diz "enquanto há resposta pendente". O gate do M2 pede conversa feita à mão aparecendo na página. O objetivo 3 pede estado num relance. Isso não funciona sem consulta contínua.
- A seção 14 deixa ao construtor só o "intervalo exato", não o "quando". A regra de quando é decisão de desenho.
- Conserto: consultar sempre que o Jarvis e o Maestri estão abertos, mais devagar sem resposta pendente. Os números (30 a 60 s) ficam para o construtor.

## C4. Reserva "texto da tela": PROCEDE EM PARTE

- Parte errada: dizer que as rotas da reserva não estão na lista fechada. `GET .../feed` (traz `preview`) e `POST .../prompt` estão na seção 14.
- Parte real: sem chat, não há `clientMessageId` visível, nem fala "final", nem autor. O passo 3 e o fim de resposta deixam de existir.
- A seção 15 diz que "a ponte muda pouco". Isso é otimista demais.
- O desenho já prevê a reserva (seção 5 e M0, pergunta 3). Então "parar o projeto" contradiz o texto.
- Conserto certo: escrever na seção 8 que, na reserva, o envio só chega a "colado" (nunca "entregue"), sem marca de fim, e que ela exige portão próprio e novo "sim" dele.

## C5. "Maestro: livre" no M1 sem chat: NÃO PROCEDE

- A seção 14 já define a ordem: `PUT .../chat {"enabled": true}` é "só no `maestro-preparar`, com a confirmação dele".
- `maestro-preparar` é do M1. Logo, o chat é ligado no M1, com o "sim" dele (seção 13, item 1). O M0, pergunta 2, diz "ligado uma vez, com ele presente".
- A linha 4 do M0 já cobre os dois ramos: acorda, usa a conversa; não acorda, pode usar o painel.
- O conserto sugerido (`maestro-preparar` sem ligar o chat) contradiria a seção 14.
- Sobra só um canto: ele recusa o chat e o painel acorda terminais. Pouco provável; cabe uma frase, não um achado.

## C6. Feed traz a tela de todos os terminais: PROCEDE

- `wire/E` item 12 e `wire/I:30`: cada cartão leva `preview` e `chatPreview`. O feed não filtra por terminal.
- Achar o id do Maestro exige o feed (`B-maestri-publico.md:38`: não há rota de listar terminais).
- A seção 3 proíbe "ler terminais de diretores". A ponte só recusa terminal-alvo, não o conteúdo recebido. Nada diz onde descartar o resto.
- Conserto do construtor serve. Falta só acrescentar: `I:32` diz que assinar o feed acorda terminais, então o feed em `maestro_estado` depende da pergunta 4 do M0.

## C7. Sinal de "precisa do senhor" e seis estados: PROCEDE

- Seção 3 promete três estados. A seção 14 lista seis. O mapeamento não existe.
- Seção 6, passo 5: "esperando uma resposta dele" é ambíguo entre "terminou a vez" e "pede atenção".
- `wire/E` item 13 infere que `needsAttention` sobe também ao fim da vez. Se a faixa seguir isso, acende depois de toda resposta.
- Conserto do construtor é razoável. Incluir `pendingPrompt` entre os sinais de "esperando" (ver C2).

## C8. Página ao abrir ou recarregar: PROCEDE EM PARTE

- Real: `sessao.py:23` e `:120` guardam eventos só em memória (até 2000). A seção 11 diz que a conversa não é guardada. O desenho nada diz sobre o que a página mostra ao abrir.
- Real e mais concreto: a mensagem enviada aparece "para o Maestro" (seção 6) e volta no chat como entrada de usuário. Sem regra de junção, duplica. O retrato do chat devolve o `clientMessageId` (`wire/F` item 4.4), então a junção é possível.
- Limitado: o número "20 entradas" e a marca "anteriores" são detalhe de aparência (seção 14, "deixado a quem constrói").
- Conserto mínimo: uma frase no desenho dizendo que a página, ao abrir, mostra o fim da conversa e junta pelo `clientMessageId`. O resto fica para o construtor.
