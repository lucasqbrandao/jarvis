# Revisão de fatos: "Jarvis acima do Maestro"

Só leitura. Nada foi enviado ao Maestri. Li o desenho, as notas, A a D, E a I e as 16 conferências.

## Resumo

- Nenhuma marca "medido" é contrariada por algum relatório.
- 12 achados. Nenhum crítico. Sete importantes, cinco menores.
- Mais sério: o envio tem dois caminhos, não um (F1). Três presets são "Maestro" para o Maestri (F2).

## Achados (do mais grave ao menos)

### F1 (importante). Dois caminhos de envio; a conferência de entrega só vale em um
Onde: seção 6 passo 3; seção 5 (reserva "texto da tela"); seção 14.
Fonte: conferência E-E1 itens 8 e 9; E-E2 itens 3 e 4; E item 4 e 5.
- O Maestri decide pela "face" do terminal. Com face de chat, o texto vira mensagem de chat. Sem ela, é colado cru no terminal.
- Sem face de chat o `clientMessageId` é lido e jogado fora. O 200 quer dizer só "colado".
- Com face de chat, o id liga a mensagem do usuário, numa lista `correlations`, por tempo limitado. Não liga a resposta.
- O desenho diz "relê a conversa e procura o identificador". Isso só funciona com face de chat. Na reserva (texto da tela) não existe.
- O dono pode trocar a face na janela do Maestri a qualquer hora (há atalho). O Jarvis passaria a colar texto cru sem avisar.
- O desenho também não diz se o Maestro hoje está em chat (E, "Não sei"). §13.1 supõe que não.
Por que importa: a promessa de "nunca dizer enviado sem conferir" não se cumpre no caminho de reserva. A mensagem chega e a página diz "não sei se chegou".
Correção mínima:
- Passo 1: ler a conversa e exigir face de chat ligada antes de cada envio. Senão recusar com frase clara.
- Dizer na seção 5 que a reserva perde a conferência de entrega.
- Guardar o id da entrada do usuário assim que aparecer.
- Usar UUID no `clientMessageId` (E item 2).

### F2 (importante). Como achar "o terminal do Maestro" não está definido, e três presets são Maestro
Onde: seção 6 (Ponte), seção 7 (terminal fixado), seção 8 (última linha), seção 14 (`maestro-preparar`).
Fonte: A item 3 e 17; conferência A-A6 item 6; C item 45.
- "Empresa · Maestro", "Empresa · Diretor" e "Empresa · Tech lead" têm `maestroMode` ligado. Todos têm `isManager` verdadeiro.
- A trava do M0 ("recusa terminal marcado como Maestro") não separa o Maestro dos diretores.
- O desenho não diz como `maestro-preparar` escolhe. Nomes repetem (seção 15). Errar manda "ordem do fundador" a um diretor, contra "nada pula degrau" (C item 28).
- O id certo é `TerminalCard.id`, não `nodeId` (I item 2). Id que não é UUID dá 400 (E item 1).
- Para listar terminais é preciso ler o feed. Como dono, assinar o feed acorda terminais (I item 11). O "se sim" da pergunta 4 do M0 só trata `maestro_estado`. Não trata `maestro-preparar`, a máquina tem pouca memória (C item 35 e 37).
Correção mínima: `maestro-preparar` lista os candidatos (nome, andar, tipo) e o dono escolhe. Pede confirmação com o nome. Avisa antes de ler o feed. Não usar `isManager` como critério de "é o Maestro", nem no M0.

### F3 (importante). Os bytes que o Maestri escreve no terminal são desconhecidos
Onde: seção 7 ("O texto que vai ao Maestro"); seção 10 (Envio).
Fonte: E item 4 e "O que não achei" (bytes e atrasos vêm do núcleo nativo).
- Que o Maestri usa "bracketed paste" e termina com Enter é só inferido (E item 4).
- No caminho de chat o Maestri ainda acrescenta um cabeçalho ao texto (F item 3.4).
- "O cartão mostra exatamente o que será enviado, byte por byte" vale para o corpo do POST. Não vale para o que chega ao terminal.
- Texto escrito pelo modelo pode levar caracteres de controle. Eles não aparecem no cartão. Se o núcleo não limpar, podem agir como teclas (fuga do modo colar).
Correção mínima:
- `maestro_enviar` e `@maestro` recusam caracteres de controle, exceto nova linha e tabulação.
- Incluir no M0 um teste com sequência de fuga, no terminal "Teste Jarvis".
- Trocar a frase do cartão por "o texto do cartão é o texto do POST".

### F4 (importante). Promessas de §13.1 e plano B de §8 acima do que o código mostra
Onde: seção 13 item 1; seção 8 linha 2 da tabela.
Fonte: F itens 3.5 e 3.6; F "Não sei" 2 e 3; E item 14 (último ponto); conferência F-A2 ressalva 1.
- §13.1 diz que "muda duas coisas" e que as conversas com diretores "não mudam (código)".
- Nenhum relatório leu o código de entrega do `maestri ask` num terminal em face de chat. O apoio é o texto da skill ("sem o cabeçalho o agente responde no terminal").
- F lista uma terceira mudança, sem resposta: o dono perde a digitação direta no terminal (F "Não sei" 3).
- E avisa que a lista de efeitos da virada inclui `resetSession`.
- Plano B "pelo preset na próxima vez": a conferência F-A2 diz que mudar só o preset não muda um terminal já existente. Só vale em terminal novo ou em `recruit --replace`.
- Mexer no preset da empresa muda um arquivo da empresa e os scripts de "prova de preset" (C item 13). Isso contraria "nenhuma regra da empresa muda".
Correção mínima: trocar "muda duas coisas" por "muda ao menos duas; outras não foram vistas". Tirar "(código)" da frase dos diretores. Pôr no M0: um `ask` de outro terminal chega ao Maestro em face de chat? Corrigir o plano B.

### F5 (importante). O estado "livre / trabalhando / precisa do senhor" e o envio durante o trabalho não estão provados
Onde: seção 3 objetivo 3; seção 6 passo 5; seção 11 ("Avisa que há um pedido"); seção 8 (M0).
Fonte: E item 7 e 13; E "Não sei" 2; I itens 3, 10 e 26.
- `needsAttention` vem de heurística do núcleo (E item 13). Depende de `monitorActivity` do terminal. A doc o define como "terminou ou pediu alguém" (I item 10).
- Logo "precisa do senhor" pode acender a cada fim de turno. Pode não acender num pedido de permissão. A doc não explica como o pedido de permissão é detectado (I item 26).
- Ninguém sabe se um envio durante o trabalho entra na fila ou atrapalha (E e I, "Não sei"). O E recomendou testar. O M0 do desenho não testa.
- §11 só trata de digitação simultânea. Não trata de enviar com o Maestro ocupado, o caso mais comum.
Correção mínima: acrescentar ao M0: (a) o estado sobe e desce como esperado; (b) enviar durante o trabalho; (c) um pedido de permissão aparece no estado? Até lá, a faixa mostra o estado do chat sem prometer "precisa do senhor".

### F6 (importante). Recusas do Wire que o desenho não conhece; licença do Maestri
Onde: seção 6 ("Quando o Maestri não atende"); seção 11; seção 14 (`401`, `409`).
Fonte: E item 1 e 6; A item 22; B itens 22 e 23; C item 42.
- Há 403 "Workspace locked" e 503 quando a licença ainda não foi decidida (E item 1). O desenho não lista nenhum dos dois.
- O Maestri está em teste, limitado a 1 workspace (A item 22). A licença da empresa está sem resposta (C item 42, "F9"). B não sabe se o plano grátis cobre o Wire. Se o teste vence, o caminho todo pode cair. Seção 11 e M0 não falam disso.
- `409` vem só da doc (I item 1). O E diz que os números de status moram no núcleo. Manda tratar pelo texto, não pelo número (E item 6).
- O E achou duas respostas de "não enviado" (503 do núcleo; `notAcceptingMessages` no chat). O desenho só distingue "dúvida" de "recusa" por 401 e 409.
Correção mínima: pôr licença e workspace trancado em §6 e §11. Perguntar no M0 se a rota de prompt e a de chat respondem com licença em teste. Em §14, tratar recusas pelo texto e deixar o número como dica.

### F7 (importante). Reabrir, atualizar ou cair: o desenho só trata do caso feliz
Onde: seção 4 (reinício e atualização); seção 8 (M0); seção 15 ("terminal fixado").
Fonte: H itens 1.5, 1.6, 2.7 e "Não sei"; conferência H-A2 ressalva 2; A itens 1 e 21; G "Não sei" 4.
- Nenhum relatório diz que o id do terminal sobrevive a reabrir, reiniciar ou atualizar. O desenho depende disso para o Maestro "fixado".
- Sair mata os terminais. A retomada é melhor esforço e falha se o app cair (H 1.6).
- O Maestri se atualiza sozinho, com instalador silencioso (A item 1). Isso reinicia tudo. O desenho cita a atualização só como risco de formato.
- O renderer já caiu por falta de memória em 19/11 (A item 21). A janela escondida seguiria recarregando até 3 vezes, e depois abre uma caixa (H 2.6).
- Terminais só voltam com a janela carregada. Isso é inferido e o M0 não o testa (H 2.7).
- Se a chave TLS sobrevive à atualização por instalador, ninguém sabe (G "Não sei"). Se mudar, o Jarvis para e o dono precisa parear de novo, com a janela visível.
Correção mínima: acrescentar ao M0: fechar e reabrir o Maestri e ver se o Maestro volta rodando, com o mesmo id e a mesma chave. Dizer em §4 que atualização e queda param o Maestro. Registrar que todos os fatos "código" são do build 165.

### F8 (menor). Conta de custo da seção 16: não se reproduz e fica abaixo do modelo da D
Onde: seção 16, itens 3 e 4 do bloco "Custo".
- A conta do resumo está certa: 6.000 / 2,2 = 2.727 tokens, e 2.727 x US$ 4 / 1.000.000 = US$ 0,0109.
- Mas é só a entrada da resposta. Faltam a parte fixa, o histórico (sem cache, D item 17 e Parte 5), a saída e o segundo pedido do laço de ferramenta (chamar `maestro_ler`, depois responder).
- "Dez trocas = US$ 0,15 a 0,35" não sai das linhas anteriores. Dez envios pelo modelo dão 0,05 a 0,20. Com um resumo de 0,011 cada, 0,16 a 0,31. Se o resumo for uma mensagem própria (0,005 a 0,02 mais 0,011), 0,21 a 0,51.
- Com os parâmetros da D (histórico de 3.600 tokens, saída 150 e 400), um resumo custa cerca de US$ 0,06 a 0,09, três vezes o desenho.
- Os "6 mil bytes" vêm do tamanho de arquivos de handoff (C item 33). C não mediu a fala do Maestro (C "O que não achei").
Correção mínima: dizer o que é uma "troca", escrever a conta, e marcar a faixa como "a medir no M5". O limite diário de US$ 3 não está em risco com dez trocas.

### F9 (menor). Pareamento: frases largas e números soltos
Onde: seção 4 (Wire): erros, rebaixamento e 30 dias.
Fonte: G itens 5, 9, 10, 11; conferência G-A1; G "O que isto muda".
- "Cinco erros travam" é impreciso. São 5 erros livres por origem, 10 no total. O bloqueio vem depois. Tudo do PC tem a mesma origem 127.0.0.1 (G item 5), e o bloqueio global apaga o código vivo.
- "Ele não consegue se rebaixar sozinho": a conferência G-A1 achou `PUT /api/box/devices/{id}/role`, que permite com confirmação, se houver outro dono. Vale só para `/api/devices/{id}/role`. Também: o mesmo token pode rebaixar e revogar OUTROS aparelhos (G item 9 e 10), inclusive o celular do dono.
- Os 30 dias só passam se o aparelho for usado. G recomenda uma chamada por mês. O desenho não pede isso, e repareamento exige a janela visível.
Correção mínima: corrigir as frases. Acrescentar ao M5 o aviso dos 30 dias.

### F10 (menor). "Segura o PC acordado" omite a tela ligada
Onde: seção 11, 2o item.
Fonte: H item 5.2; A item 3 (`whileAppIsOpen`).
- No Windows o bloqueio é do tipo "evitar apagar a tela". O Maestri aberto, mesmo escondido, deixa a tela ligada o dia todo. Isso não impede o dono de suspender manualmente.
Correção mínima: dizer na entrega.

### F11 (menor). Dois programas se chamam maestri.exe
Onde: seção 7 ("Com quem o Jarvis fala").
Fonte: H item 2.2.
- O Wire é do `Maestri.exe` principal. O núcleo (`resources/cli/maestri.exe`) é outro processo, de nome igual (o Windows não distingue maiúsculas). O núcleo não escuta TCP.
- "É o Maestri.exe da pasta de instalação" pode ser lido como só o nome. O programa de teste já usa o caminho inteiro.
Correção mínima: escrever o caminho completo `C:\Program Files\Maestri\Maestri.exe`.

### F12 (menor). As notas, base declarada do desenho, ainda trazem frases refutadas
Onde: `2026-11-21-jarvis-maestro-notas.md` linhas 37 e 58.
Fonte: conferência I-A2 (ponto 1); G item 8; I item 17.
- Linha 37 diz que o POST "só digita" e que a resposta vem do fluxo do terminal. I-A2 refutou isso.
- Linha 58 planeja parear "só de leitura". Não existe: todo aparelho nasce com controle total e só o dono rebaixa na tela.
- A linha 33 diz "não conferida por mim", mas o desenho cita as notas como base.
Correção mínima: marcar estas linhas como superadas.

## Alegações "código" e "doc" sem problema

Conferidas e sustentadas: fechar para a bandeja (H, H-A1, H-A2); modo sem janela (A, B-A2, H 4); controle total para enviar e leitura com só leitura (E, F-A1 item 8); código de pareamento, 5 minutos, 30 dias, aviso do Windows (G); "Somente rede privada" (G-A2); beta e sem proteção contra duplicata (I 5 e 27); mudanças do Wire em agosto, setembro e novembro (B 24).
A "versão mais nova" da doc é só inferida (I item 28; B item 5 não explica a numeração). O desenho diz "pode", o que basta.

## Lacunas dos relatórios que o desenho não cobre

Fora do quadro do M0 e da seção 11. Os de maior efeito estão nos achados.
- Maestro hoje em face de chat? F1. Enviar com o Maestro ocupado? F5.
- Id do terminal estável; chave TLS após atualização. F7.
- Bytes escritos no terminal. F3. Licença e plano grátis. F6.
- `say` fora de pedido muda a face sozinho? F4.
- Respostas de cor (OSC) com a janela morta (H "Não sei" 3). Pequeno.
- Já cobertos: janela escondida com chat; sessão preservada ao ligar o chat; `say`; feed acorda terminais; formato e limites.

## Verificação da seção 16

- 6.000 / 2,2 = 2.727 tokens. Certo.
- 2.727 x US$ 4 / 1.000.000 = US$ 0,0109. Certo, "cerca de 0,011".
- US$ 0,005 a 0,02 por mensagem e tetos de US$ 3 e US$ 0,50: conferem com D (não abri o PROGRESSO.md).
- O resto: F8.
