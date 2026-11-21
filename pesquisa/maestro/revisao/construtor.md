# Revisão do construtor: "Jarvis acima do Maestro"

Papel: engenheiro que recebe o desenho e precisa montar o plano, sem poder falar com o autor.
Só leitura. Nada foi enviado ao Maestri. Nenhum segredo foi aberto.
Li o desenho, as notas, a v1 (desenho e código) e os estudos E, F, G, H, I.
Só entram aqui as perguntas em que um palpite errado muda o que eu construo.
Fora: o que a seção 14 deixa ao construtor e o que o M0 já prova.

## Perguntas importantes (em ordem)

### 1. O que exatamente vai ao Maestro: o texto do cartão ou o texto digitado?
Onde: seção 7 ("O texto que vai ao Maestro"), seção 9, seção 3 (fracasso 1).
O desenho diz que o cartão mostra o texto "byte por byte" e que "o portão já garante isso na v1". O código não garante.
- `portao.py:368-373` limpa e mascara a frase do cartão. `texto.py:8-15` troca quebra de linha e caracteres de controle por espaço.
- `portao.py:21` recusa frase com mais de 800 caracteres. Com a moldura, sobram uns 750 para o recado.
- `portao.py:230-242` monta a frase de uma cópia dos argumentos e executa com outra cópia, sem limpeza.
- `sessao.py:22` limita o texto digitado a 4000 caracteres e o envia ao modelo já mascarado.
Resultado: texto com quebra de linha, ou com algo que pareça chave, aparece no cartão diferente do que seria enviado.
Também não sei se o caminho do modelo pode ficar limitado a uns 750 caracteres. A seção 7 fala em limite "na configuração", mas o teto de 800 é regra aprovada da v1.
Resposta que eu assumiria: sai exatamente o texto limpo e mascarado que o cartão mostra. Caminho do modelo: recusa acima de uns 700 caracteres, sem quebras de linha, e a recusa diz isso. Caminho `@maestro`: mesma limpeza, limite de 4000, e a página mostra o que de fato saiu.

### 2. Pode enviar quando o Maestro está trabalhando ou pedindo atenção?
Onde: seção 6 (passo 1 do envio), seção 11 (pedidos de sim ou não).
O passo 1 só confere se o terminal está rodando. O estudo E (item 7) mostra que a rota de envio não olha se o agente está ocupado.
Se o Maestro estiver num pedido de permissão, um texto com Enter pode responder a esse pedido. O desenho promete que o Jarvis não aprova nada.
Resposta que eu assumiria: "pedindo atenção" bloqueia o envio, com a frase "responda no Maestri". "Trabalhando" deixa enviar, e o cartão diz que a mensagem entra na fila. "Interrompido", "parado" e "descarregado" bloqueiam.

### 3. Quando o acompanhador consulta a conversa?
Onde: seção 6 (peça "Acompanhador"), seção 3 (objetivo 3), seção 8 (M1 e M2).
A peça diz que ele consulta "enquanto há resposta pendente". Isso não casa com três coisas do mesmo desenho:
- o gate do M2, que quer ver na página uma conversa feita à mão no Maestri;
- a faixa de estado do M1 e o aviso "o Maestro precisa do senhor";
- falas que o Maestro manda sem ninguém ter perguntado (terminou uma delegação horas depois). Com o Maestri escondido, o senhor nunca as veria.
Isso muda a carga sobre o Maestri, que já está no limite de memória.
Resposta que eu assumiria: consulta sempre que o Jarvis está aberto e o Maestri atende. A cada poucos segundos com resposta pendente ou Maestro trabalhando, e a cada 30 a 60 segundos no resto. Só a rota de chat do Maestro.

### 4. E se o M0 disser que o chat não serve? A reserva "texto da tela" é construída?
Onde: seção 5 (como ler), seção 8 (M0, pergunta 3), seção 14 (lista fechada), seção 3 (fracasso 3).
No texto da tela, o envio devolve só "colado" (estudo E, item 5). Não há `clientMessageId` visível, nem fala "final", nem autor. O passo 3 ("achar o identificador") e o "fim da resposta" deixam de existir. "Entregue" não pode ser dito sem violar a seção 3.
A reserva também não tem as rotas dela na lista fechada.
Resposta que eu assumiria: se o chat falhar, o projeto para e volta ao senhor. Não construo a reserva. Se ele quiser a reserva, preciso de um desenho próprio, com "colado" no lugar de "entregue".

### 5. De onde vem "livre" no M1 se o chat do Maestro ainda estiver desligado?
Onde: seção 8 (M1 e M0, pergunta 4), seção 13 item 1.
O gate do M1 pede "Maestro: livre". A linha 4 do M0 diz que, se o painel acordar terminais, o estado vem só da conversa. A conversa só existe com o chat ligado, e o item 1 da seção 13 diz que isso o senhor decide "depois do teste". Não dá para saber se o M1 depende dessa decisão.
Resposta que eu assumiria: o senhor responde ao item 1 antes do M1. O `maestro-preparar` do M1 só grava o terminal. Ligar o chat é um passo à parte, no começo do M2.

### 6. A ponte pode baixar o feed, que traz a tela de todos os terminais?
Onde: seção 3 (fora: terminais de diretores), seção 6 (ponte), seção 14 (`GET /api/workspaces/{ws}/feed`), seção 4 (dado de cliente).
O estudo E (item 12) mostra que o feed devolve, por terminal, `preview` (linhas da tela) e `chatPreview`. A ponte "recusa terminal que não seja o do Maestro", mas o feed não dá para filtrar no pedido. O Jarvis receberia as telas de todos os diretores.
Resposta que eu assumiria: o feed só roda no `maestro-preparar`, com o senhor presente. Fica só o cartão do Maestro (id, nome, `isManager`, `isRunning`, `isActive`, `needsAttention`, `maestroRequest`). O resto é descartado antes de qualquer log, e nada disso vai ao modelo. `maestro_estado` usa o feed só se o M0 mostrar que ele não acorda terminais.

### 7. Que sinal acende "o Maestro precisa do senhor"?
Onde: seção 6 (passo 5), seção 9 (`maestro_estado`), seção 14 (estados da conversa).
No estudo E (item 13), `needsAttention` também liga quando o agente simplesmente terminou a vez. Se a faixa acender por isso, fica acesa depois de toda resposta.
A seção 14 lista seis estados e a seção 3 promete três: livre, trabalhando, esperando. Não diz como seis viram três.
Resposta que eu assumiria: acende quando o status da conversa é "pedindo atenção" ou há `maestroRequest`. Uma fala "final" sozinha não acende. "Interrompido", "parado" e "descarregado" viram "Maestro parado". Se o M0 mostrar que o status sobe a cada fim de vez, uso só `maestroRequest`.

### 8. O que a página mostra ao abrir, recarregar ou reiniciar o Jarvis?
Onde: seção 6 (página), seção 11 ("não guarda a conversa"), `sessao.py:23` e `sessao.py:120` (eventos só em memória, 2000 no máximo).
A conversa fica só no Maestri. Depois de reiniciar o Jarvis ou recarregar a página, não sei quanto mostrar nem de onde.
Também não sei como evitar fala duplicada (a que o Jarvis acabou de enviar volta no chat).
Resposta que eu assumiria: ao ligar, mostrar as últimas 20 entradas da conversa ativa, marcadas como "anteriores", e depois só as novas. Marca de leitura só em memória. Sem duplicar: junto pelo id da entrada e pelo `clientMessageId`.

## Perguntas menores

### 9. O que `maestro_enviar` devolve ao modelo na dúvida, no prazo ou no Parar?
Onde: seção 6 (passo 3), seção 7 (Parar), `portao.py:411-416`, `tipos.py:25` (prazo padrão de 15 s).
Se o prazo ou o Parar chega, o portão devolve "tempo esgotado" ou "parado" e abandona a thread. A thread pode ainda enviar, e o log registra o resultado errado. O modelo pode chamar de novo e gerar duplicata.
Resposta que eu assumiria: a ferramenta confere `parado` logo antes do POST e grava o próprio resultado real no log. O retorno na dúvida diz "não sei se chegou; não reenvie". O prazo da ferramenta é de uns 30 s.

### 10. O `@maestro` pode ser enviado enquanto uma tarefa do Jarvis roda?
Onde: seção 6 (envio direto), `sessao.py:209-235` (uma tarefa por vez, `Ocupado`).
Resposta que eu assumiria: sim. Ele não ocupa a vaga da tarefa e não entra no histórico do modelo nem na memória. Tem trava própria e grava no log antes de enviar.

### 11. Como o `maestro-preparar` reconhece o terminal do Maestro?
Onde: seção 7 (terminal fixado pelo identificador), seção 8 (M1).
O desenho diz que fixa o identificador, mas não diz como acha o terminal.
Resposta que eu assumiria: `isManager` verdadeiro e nome "Empresa · Maestro". Se houver exatamente um, mostra o nome e pede "sim". Se houver zero ou mais de um, para.

### 12. Como testar o HTTPS e a chave fixada sem chave privada no repositório?
Onde: seção 10 (Wire de mentira, chave do servidor).
A biblioteca padrão não gera certificado. A seção 10 proíbe chave privada, até a de teste.
Resposta que eu assumiria: separo transporte (HTTPS e chave fixada) de protocolo. O protocolo é testado com conexão falsa em memória. O HTTPS e a chave fixada usam um certificado gerado na hora pelo `openssl` que já vem com o Git, em pasta temporária apagada ao fim. O teste é pulado se não houver `openssl`.
