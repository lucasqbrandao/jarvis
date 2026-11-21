# Revisão de conformidade: "Jarvis acima do Maestro"

Revisor: conformidade, só leitura. Data: 21/11/2026.
Objeto: `docs/superpowers/specs/2026-11-21-jarvis-maestro-design.md` ("o desenho").
Contra quatro autoridades: (1) `ALFRED-PARA-O-CLAUDE.md`; (2) a v1 aprovada; (3) as regras da empresa; (4) as notas da conversa.
Não abri segredos, não falei com o Maestri, não rodei nenhum subcomando do programa de teste.
Limite: não abri `dados/` (proibido). O estado das fases da v1 vem da seção 15 da v1, não de `PROGRESSO.md`.

## Veredito curto

A frase "nenhuma regra da empresa muda" **não se sustenta como está escrita**. Há três mudanças reais (achados 2, 3 e 4).
Há também um caminho que fura a máscara de segredos da v1 (achado 1), e a seção 2 mistura palavras dele com leitura do autor (achados 7 e 8).
Nada disso exige refazer o desenho. São acertos de texto, uma regra de código e três decisões a levar a ele.

## Achados

### 1. CRÍTICO. O envio ao Maestro não passa pela máscara de segredos, nem na ida nem na volta
- Onde: desenho seções 6 (Envio direto), 7 (O texto que vai / que volta). v1 seção 15 (linha "O texto que ele digita passa pela máscara"). Código: `jarvis/laco.py:117` mascara só o texto que vai ao modelo; `jarvis/mascara.py:55` já tem `tem_chave`.
- Problema: `@maestro` "vai como foi escrita" e não passa pelo modelo. Logo, a máscara da v1 nunca roda nele. O Maestro hoje pede ao fundador "ação pontual" quando um passo precisa de credencial (`papeis/maestro.md`, Alçada). Com a janela do Jarvis como único ponto de conversa, colar um token ali fica fácil. O texto chega ao Maestro, fica no histórico do Maestri e vai à Anthropic. Viola `alcadas.md` ("Nunca, por ninguém: ler ou digitar senhas, tokens, chaves, códigos de login") e o Alfred seção 0, regra 2.
- Na volta: a fala do Maestro que `maestro_ler` entrega ao modelo também não é mascarada no desenho.
- Menor mudança: o desenho passa a dizer que `@maestro` e `maestro_enviar` **recusam** (não mascaram, porque o texto é exato) qualquer texto em que `tem_chave` acuse. E que toda fala do Maestro passa por `mascarar` antes de ir ao modelo ou ao banco. Mais um teste na seção 10.

### 2. IMPORTANTE. A credencial de controle total fica no mesmo usuário do Windows de todos os agentes da empresa
- Onde: desenho seção 7 ("O limite que fica") e seção 4 (Da empresa). `POLITICAS-GERAIS.md` (cabeçalho: "Controles de prompt não substituem as permissões técnicas"; item 20, hierarquia). `alcadas.md` (só o Maestro aprova permissão de outro agente).
- Problema: o desenho trata "outro programa com o seu usuário" como um vírus qualquer. Os "outros programas" são as dezenas de sessões Claude Code da empresa, com shell. A regra "ninguém lê credencial" é só de prompt. Um agente com texto injetado pode ler `Jarvis/maestri-wire` no cofre. Com ela comanda qualquer terminal, pula degrau da hierarquia e, se a rota existir, aprova pedido de permissão. Antes não havia credencial assim no cofre: parear exige o código na tela. Isto muda o modelo de ameaça da empresa. O texto que ele aprovou dizia só "controle total do Maestri".
- Não consegui verificar se algum agente já tem poder equivalente por outro caminho. O desenho também não.
- Menor mudança: escrever isso na seção 7; levar a ele na seção 13 como decisão com nome ("aceita que os agentes da empresa possam alcançar esta credencial?"); registrar a decisão em `registro/decisoes/` e pedir o parecer do Security (`POLITICAS-GERAIS.md` item 21: acesso privilegiado). O achado 5 reduz a janela de risco.

### 3. IMPORTANTE. Ligar o modo chat muda a configuração do Maestro, e o M0 não testa o Maestro de verdade
- Onde: desenho seções 13 (item 1), 8 (M0, linhas 2 e 3 da tabela), 3 (objetivo 5). `AGENTS.md` (manifesto é fonte única; não editar à mão `maestri/papeis/`). `POLITICAS-GERAIS.md` item 21. `pesquisa/maestro/wire/F-chat.md:66-69, :127, :135-136`.
- Problema, em quatro partes:
  - (a) O estudo recomenda pôr no preset "Empresa · Maestro" uma frase reforçando `maestri say` (`F-chat.md:136`). O desenho não diz isso a ele. Mudar preset é alçada do Maestro, pelo manifesto e pelo `gerar.mjs`, com revisão de outro agente. O desenho só fala de "ligar o modo" e de "pelo preset na próxima vez".
  - (b) Com chat ligado, toda mensagem ganha um cabeçalho do Maestri ("Reply only via `maestri say`", `F-chat.md:66-69`). O texto impresso no terminal "não chega ao usuário". Ninguém testou o que isso faz com os outros avisos do Maestro ao fundador (celular, Telegram, `maestro.md` Ferramentas).
  - (c) O M0 liga o chat num terminal "Teste Jarvis", um Claude Code comum. Não é o Maestro: sem preset da empresa, sem Maestro Mode, sem delegações em andamento. A resposta "sim" do M0 (tabela, linhas 2 e 3) não prova nada sobre o Maestro real.
  - (d) Não há volta combinada. O código tem `exitChatMode` (`F-chat.md:78`), mas o desenho não manda testá-lo nem diz como desfazer no Maestro.
- Menor mudança: trocar "nenhuma regra muda" por "a configuração do Maestro muda"; passar a mudança do preset pelo Maestro e pelo pacote da seção 21; incluir no M0 o teste de desligar o chat; incluir no M1 uma primeira virada do Maestro real, com ele presente e com a volta ensaiada.

### 4. IMPORTANTE. Texto redigido pelo modelo chega ao Maestro igual a texto do fundador
- Onde: desenho seção 15 (linha "Sem prefixo nas mensagens"), seção 7 ("O texto que vai ao Maestro"), seção 4 (Da empresa: "O Jarvis é o instrumento do fundador"). `alcadas.md` (só o fundador gasta e decide; decisões dele ficam registradas com as palavras dele). `POLITICAS-GERAIS.md` itens 4 e 20.
- Problema: no `@maestro` o autor é ele, então vale. Em `maestro_enviar` o autor é o Opus do Jarvis, que não é papel do manifesto. O Maestro lê "do usuário" e pode registrar como decisão do fundador algo que o modelo escreveu e um clique confirmou. O desenho assume que "instrumento do fundador" resolve. Nenhuma regra da empresa diz isso; é leitura do autor.
- Menor mudança: no caminho `maestro_enviar`, o código (não o modelo) acrescenta uma primeira linha fixa, "Redigido pelo Jarvis, confirmado pelo fundador", e o cartão a mostra. O `@maestro` continua sem marca. Registrar em `registro/decisoes/` que mensagem vinda do Jarvis, confirmada em cartão, vale como palavra dele.

### 5. IMPORTANTE. "Somente leitura primeiro" foi descartado sem ele saber
- Onde: desenho seção 15 (linha "Uma credencial só, de controle total"), seções 4 e 8. Notas, "Próximo passo combinado", item 2 (parear "só de leitura"; controle total "só se ele quiser"). Alfred Fase 6 (`ALFRED...:798`: "escopo mínimo, somente leitura primeiro"). Programa de teste: `wire_teste.py:49, 53, 466-468, 675` (credencial `...-leitura`; recusa listar com Controle total).
- Problema: o combinado, a regra do Alfred e o próprio programa de teste fazem leitura primeiro. O desenho decide por uma credencial forte desde o M1, e o M1 e o M2 só leem (o próprio desenho diz, seção 4, que ler funciona com Somente leitura). Alguém que já aprovou "leitura primeiro" não vê essa troca no texto. A razão dada ("dois pareamentos sem ganho real") ignora o ganho: semanas com no cofre só uma credencial que não manda nada.
- Menor mudança: M0 (etapa 1), M1 e M2 com o aparelho rebaixado por ele, na tela, a Somente leitura (o programa já exige isso). Controle total só no M3, com um "sim" próprio e entrada própria no cofre. Se ele preferir uma credencial só, isso vai para a seção 13 como decisão dele, não para a 15.

### 6. IMPORTANTE. O desenho não exige que as fases 0 a 4 da v1 estejam fechadas
- Onde: desenho seção 8 (sem pré-requisito). v1 seção 15 (últimas linhas: "diga oi" da Fase 0 ainda por fazer; "Dar qualquer fase como pronta" espera ele; correções de 21/11 sem segundo leitor). Alfred seção 0 regra 4 (linha 16); Fase 6 e a escada de autonomia (linhas 654-659).
- Problema: M1 a M5 dependem do laço, do portão e do adaptador da v1, que nunca fizeram uma chamada real segundo a própria v1. Pelo Alfred, "uma fase por vez, portão visto e confirmado". Além disso, o Wire é uma integração (Fase 6 do Alfred) e entra antes da voz (Fase 5). O Jarvis orquestrando o Maestro encosta no nível 4 da escada ("Orquestra"); o desenho não diz que fica no nível 2.
- Menor mudança: na seção 8, escrever "M1 só começa depois que ele fechar os portões da v1 (fases 0 a 4)". O M0, que é descartável e não usa o laço, pode andar antes. Dizer expressamente que o Jarvis continua no nível 2 ("faz quando pede") e que a faixa de estado é passiva.

### 7. IMPORTANTE. Seção 2, linhas 1 e 2: o significado das palavras dele foi trocado
- Onde: desenho seção 2 (linhas 1 e 2 da tabela); seção 11. Notas, "O que ele pediu" itens 1 e 2.
- Problema:
  - Linha 1: a decisão aparece como "O Jarvis deve coordenar a empresa". Ele escreveu "vire o maestro", "sem precisar do maestri", "delegando tarefas para diferentes modelos". O caminho A não faz nenhuma das três. O desenho lista só duas como "não cabem" (delegar, headless). Falta a terceira: ele pediu para **não precisar** do Maestri, e o A exige o Maestri aberto (seção 11, "Não funciona com o Maestri fechado").
  - Linha 2: ele escreveu "o jarvis substituiria apenas o papel de maestro". A coluna Decisão diz "ocupa só o lugar de quem fala com o Maestro". São coisas diferentes: substituir o Maestro, ou ficar acima dele como teclado. A segunda é leitura do autor, posta como decisão dele.
- Menor mudança: coluna Decisão só com as palavras dele. Acrescentar à lista "não cabem" o "sem precisar do Maestri / virar o Maestro". Perguntar a ele na seção 13: "o A ainda é o que o senhor quer, sabendo que o Jarvis não vira o Maestro?".

### 8. IMPORTANTE. Citações e premissas da seção 2 que não batem com as notas
- Onde: desenho seção 2 (linhas 3 e 4), seção 5 (tabela do papel). Notas linhas 16 e 18 e 53-62.
- Problemas:
  - A citação do texto que ele viu tira "A." e "(recomendo)". A escolha dele seguiu uma recomendação do autor. A v1 seção 2 marcava isso com cuidado ("viu e não contestou, diferente de ter decidido"). Aqui não.
  - Esse texto trazia uma afirmação do autor, "nenhuma regra da empresa muda", que ele aceitou como premissa. Os achados 2, 3 e 4 mostram que ela é parcial. O desenho a repete como objetivo 5 e na seção 1.
  - O caminho B aparece como "agente executor... muda alçadas e custa crédito a cada delegação". As notas dizem que B era "rodar o Jarvis dentro de um terminal do Maestri", descartado pelo autor "sem ele ver em detalhe". Nada nas notas mostra que ele viu esses custos.
  - A linha 4 cita "ja abri o maestri, faça todo o resto sozinho até eu voltar". Essa frase não está nas notas. Não consigo conferir.
  - Coisas descobertas depois e que a seção 2 não pode dar como aceitas: Wire escutando na rede inteira, abrir o Maestri à mão e só então fechar a janela, mudar o modo do terminal. O desenho as trata como proposta (seções 4, 7 e 13). Isso está certo.
- Menor mudança: citar o texto inteiro, com "(recomendo)"; dizer que a escolha seguiu a recomendação; descrever B como nas notas; citar a origem da linha 4 ou tirar as aspas.

### 9. IMPORTANTE. O envio direto escapa do portão, e o log não guarda o que foi enviado
- Onde: desenho seções 6 (Envio direto), 7 (O log), 12. v1 seção 7 ("A intenção vai para o log antes da ação. Se não der para gravar o log, a ação não acontece"). Alfred seção 6 item 9 (linha 839: o log diz "o que fez").
- Problema: a seção 12 lista o `@maestro` como divergência, mas não diz quais garantias do portão ele perde. O desenho não diz que o log é gravado **antes** do envio, nem que sem log não há envio. Nem que a parada é conferida antes. O log guarda só um resumo criptográfico; o texto fica "no histórico do Maestri". Na reserva (texto da tela) esse histórico não existe. Para "o que você fez hoje?" e para provar o fracasso "texto chegou sem ele ter escrito" falta o texto.
- Menor mudança: o `@maestro` usa o mesmo código de gravação de intenção, com falha fechada, e confere `parado`. O texto enviado vai para uma tabela em `dados/` (que pode ser apagada, como a conversa), e o log só guarda o resumo.

### 10. IMPORTANTE. O cartão "com o texto inteiro" bate no limite de 800 caracteres da v1
- Onde: desenho seção 7 ("Limite de tamanho por mensagem, na configuração") e seção 14 ("tamanhos máximos" ficam para quem constrói). v1 seção 15 (linha "Frase de confirmação com mais de 800 caracteres é recusada, não cortada"). Código: `jarvis/portao.py:21` e `:371`.
- Problema: a frase do cartão inclui o texto. Acima de ~800 caracteres o portão já recusa. Quem constrói vai ou subir o limite global (enfraquece a razão da v1: o corte escondia parte do que seria enviado) ou descobrir que mensagens longas ao Maestro nunca passam. Não é detalhe de construção: muda o que ele consegue pedir.
- Menor mudança: escrever na seção 7 que o teto de `maestro_enviar` cabe no limite de 800 da frase (texto mais a moldura), ou que o limite sobe só para essa ferramenta, com a janela do cartão mostrando tudo e a espera de 1 segundo mantida.

### 11. IMPORTANTE. As falas do Maestro: onde ficam guardadas não está claro, e dado de cliente pode passar por aqui
- Onde: desenho seção 6 (Página: "As falas do Maestro entram na conversa"), seção 11 ("Não guarda a conversa com o Maestro na memória do Jarvis"), seção 7 ("O modelo só recebe falas quando o senhor pede"). `jarvis/laco.py:119, 276` (`registrar_fala` grava a conversa no banco). `POLITICAS-GERAIS.md` item 22.
- Problema: três frases que um construtor lê de três jeitos. Se a fala entra na "conversa" do Jarvis, ela vai para o banco pesquisável, para a exportação e para a cópia de `dados/`, e pode voltar ao modelo como lembrança, contra a seção 11 e a seção 7. O Maestro cuida de produtos com dado de cliente. A regra "nenhum dado de cliente vai a IA" é dele de cumprir, mas o desenho abre uma segunda rota até a Anthropic (`maestro_ler`, resumo) sem aviso na tela e sem estar na seção 13.
- Menor mudança: dizer que as falas do Maestro vivem só na página, em memória, fora de `registrar_fala` e de `historico`. `maestro_ler` as entrega ao modelo sob pedido, com a máscara do achado 1. Pôr na seção 13 a pergunta: "o senhor aceita que resumo de fala do Maestro vá à Anthropic pela chave do Jarvis?", com um aviso de uma linha ao lado do botão de resumir.

### 12. MENOR. Cinco acertos pequenos
- A lista de lugares sempre negados da v1 (seção 7) não ganhou `.maestri` nem `%APPDATA%\Maestri` (contas, licença, registro de aparelhos do Wire). Acrescentar à lista e ao teste.
- A v1 (seção 6) manda o adaptador ignorar variáveis de ambiente. A ponte do Wire só diz "conecta em 127.0.0.1". Escrever "usa `http.client`, não `urllib`, e ignora proxy do ambiente", como o programa de teste já faz.
- Duas medições aparecem como "medido" na seção 4 (rede marcada como Pública; 2 processos Claude às 17h10) e não as achei em `pesquisa/maestro/`. O firewall (Privado e Público) está em `wire/G-pareamento-e-rede.md:111-112`. Citar a fonte ou trocar a marca. Alfred seção 0, regra 6.
- "Entregue" (seção 6, passo 3) quer dizer "a linha apareceu no chat do Maestri", não "o Maestro leu". Alfred regra 7. Trocar a palavra ou dizer isso na faixa.
- O terminal de teste do M0 (seção 13, item 4) é um terminal que o Maestro não criou e não conta. A máquina está a 94-96% de memória e o Maestro recusa recrutar abaixo de 1,5 GB (`maestro.md`, Capacidade). Avisar o Maestro, ou garantir que o teste só rode com memória livre.

## O que conferi e está certo

- O M0 só toca "Teste Jarvis" e recusa Maestro: confirmado em `wire_teste.py:572-585`.
- Sem pacote novo, sem WebSocket, sem notificação do fabricante: coerente com Alfred regra 3 e com a v1.
- Pedido de pareamento digitado por ele, sem eco: coerente com Alfred regra 2.
- Citações das linhas 1 e 2 da seção 2 batem palavra por palavra com as notas. O problema delas é o rótulo (achados 7 e 8).
- A seção 15 do desenho diz que nenhuma decisão é dele. Está certo.
