# Contestação da revisão "sonda" (wire_teste.py)

Arquivo checado: pesquisa/maestro/spike/wire_teste.py.
Fatos de apoio: pesquisa/maestro/wire/E-prompt-e-resposta.md.
Nada foi executado contra o Maestri. Só leitura.

## S1 - Trava do terminal de teste não é refeita depois do "s"
Veredito: procede em parte.
- Real: a conferência (linhas 652 e 671) vem antes do input() (655 e 682). Nada é conferido de novo depois do "s".
- Impreciso: o PUT (659) e o POST (698) usam o id (args.terminal), não o cartão velho. O cartão velho só serve para mostrar e para checar isRunning (678).
- A janela é de segundos e com o dono presente. Reconferir depois do "s" reduz o risco, mas não zera: sempre sobra o tempo entre a conferência e o envio.
- Correção certa: chamar _terminal_de_teste de novo logo depois do "s" e parar se nome, isManager ou isRunning mudaram.

## S2 - Trava falha aberta e aceita cartão ambíguo
Veredito: procede em parte (a gravidade está inflada).
- Real e pequeno: se isManager faltar, só sai um aviso (583-584) e segue (E item 12 lista o campo como sempre presente). Mas a trava do nome (580) ainda barra o Maestro, salvo se o Maestro se chamasse "Teste Jarvis".
- Não procede: "outro terminal com o mesmo nome". O alvo é escolhido pelo id (567), não pelo nome. Um segundo "Teste Jarvis" não desvia o envio.
- Fraco: duplicata de id. Os ids são UUID, únicos no app. Nada no estudo indica o contrário.
- Fraco: item com "terminal" sem kind (507). E item 12 diz que todo terminal vem como kind "terminal". Nenhum outro tipo de item com chave "terminal" foi achado.
- Correção que vale: tratar isManager ausente como erro (exigir `is False`). O resto é endurecimento opcional.

## S3 - Erro depois do POST apaga o resumo
Veredito: procede em parte.
- Real: requisitar (202-223) vira timeout, reset e 401 em Falha. TEMPO é 5 s (52). O sucesso do POST volta na primeira escrita (E item 5). Um timeout no POST (698) sobe até main (781) com "Problema: A conversa falhou...", sem dizer se a frase foi entregue. O dono pode rodar de novo e enviar duas vezes.
- Real: qualquer Falha dentro do laço (709) aborta e perde o Resumo (735).
- Corrigindo o relato: no erro do laço a linha "POST .../prompt respondeu 200" (699) já foi impressa. Então o envio não fica escondido nesse caso. Só o POST com timeout esconde.
- Correção certa: try em volta do POST com a frase "não sei se foi entregue; olhe o terminal; não rode de novo sem olhar". No laço, tratar Falha como nova tentativa e sempre imprimir o Resumo.

## S4 - "Resposta final do agente = sim" pode ser falso
Veredito: procede em parte.
- Real: qualquer agent/final novo conta (732). Nada liga ao clientMessageId. Se a leitura prévia vier com status diferente de 200 (687-693) ou sem lista, vistas fica vazio e um final antigo conta como resposta.
- Não procede: a chave cortada em 300 caracteres (614). E item 14 diz que toda entrada tem `id`, então o corte quase não é usado.
- Especulativo: _entradas variar entre leituras (610). O estudo não mostra outra lista com "role".
- Atenuante: é sonda descartável, o dono lê as falas impressas.
- Correção certa: achar a entrada de usuário com clientMessageId igual à marca e aceitar só agent/final depois dela (E item 14, linha 125, mas lá é inferido). Se a leitura prévia falhar, marcar o resultado como incerto.

## S5 - chat-ligar não confere o papel e não diz "nada mudado"
Veredito: procede em parte (o título "mente" exagera).
- Real: chat-ligar (650-666) não chama /api/info. O parear manda rebaixar para Somente leitura (432), e o PUT de um aparelho guest é recusado. O dono só descobre depois da pergunta.
- Real: com PUT diferente de 200 o código imprime o status (660), espera 3 s, imprime Depois e a tabela (662-665), sem dizer "recusado, nada mudado". Não mente: o status aparece. Só não conclui.
- Parcial: com 200, o "Depois" já traz a marca "modo chat" (519-520) quando o chatPreview existe. Falta só dizer isso em palavras.
- Real: o risco de reiniciar a sessão do agente (E item 14, linha 127) só aparece depois do fato (666). A pergunta de confirmação (654) não o cita.
- Corpo do PUT: certo (E item 14, linha 120).
- Correção certa: exigir owner antes de perguntar; em status diferente de 200 dizer "recusado, nada mudado" e sair; pôr o risco de reinício na pergunta.
