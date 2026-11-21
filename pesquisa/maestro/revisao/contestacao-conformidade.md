# Contestação do relatório de conformidade

Segundo leitor, só leitura. Conferi cada achado no desenho, no código da v1, nas regras da empresa e nos estudos.
Não abri segredos nem falei com o Maestri.
Resultado: 0 "procede", 10 "procede em parte", 0 "não procede". Em vários achados o núcleo é real, mas a prova ou a correção sugerida está errada.

## C1 — procede em parte
- Real: `@maestro` pula o laço, então a máscara da ida nunca roda. O desenho não diz nada sobre máscara (busca por "máscara": zero resultados).
- Errado: a volta já é mascarada. `jarvis/sessao.py:43-56` mascara texto, argumento e resultado de ferramenta antes de cada pedido ao modelo. `jarvis/portao.py:393` mascara a saída de toda ferramenta. `maestro_ler` passa pelos dois. O desenho diz que a v1 continua valendo.
- Correção certa: `tem_chave` (`mascara.py:55`) só vê chaves de fornecedor. Não vê "senha: abc123" nem o token do Wire (64 hex). Recusar quando `mascarar(texto) != texto`.

## I1 — procede em parte
- Real: o desenho (seção 7, "O limite que fica") fala de "outro programa" em geral. Os leitores realistas são as sessões da empresa, com shell. O Wire tem `/approve` (`wire/I-doc-publica.md:65`), e a credencial controla qualquer terminal.
- Errado: POLITICAS item 21 é o pacote de melhoria da empresa, feito pelo People Operations. O Jarvis é projeto pessoal do fundador, então esse item não se aplica. O parecer do Security é opcional.
- Correção certa: escrever o risco na seção 7 e pôr a pergunta na seção 13. Sem o parecer obrigatório.

## I2 — procede em parte
- Real: o desenho não traz volta para o chat do Maestro. `exitChatMode` existe (`F-chat.md` 3.8) e o M0 não o testa. O M0 também não prova nada sobre o Maestro real (terminal comum). A primeira virada real fica no `maestro-preparar` do M1, sem ensaio de volta.
- Errado, (a): a seção 13 item 1 e a seção 16 já dizem que o terminal do Maestro muda de modo. "Nenhuma regra muda" trata de regras, não de configuração. Pacote do item 21: não se aplica.
- Errado, (b): o efeito sobre aviso por celular ou Telegram é palpite do revisor, sem fonte.
- Correção certa: testar o desligar no M0 e ensaiar a volta antes de virar o Maestro real.

## I3 — procede em parte
- Real: a seção 4 põe "o Jarvis é o instrumento do fundador" entre as "regras que valem inteiras". É leitura do autor, não regra.
- Errado: a seção 15 ("Sem prefixo") já diz o custo: "O Maestro não distingue Jarvis de teclado". O cartão mostra o texto e ele confirma. A linha fixa por código é opção de desenho, não correção de defeito.
- Correção certa: tirar a frase da lista de regras. A linha fixa fica como pergunta a ele.

## I4 — procede em parte
- Real: o desenho não diz que o M0 etapa 1 é só leitura. O programa de teste já faz assim (`wire_teste.py:467`). A justificativa "sem ganho real" ignora a janela sem credencial forte.
- Errado: a seção 15 registra a troca como decisão do autor ("Nenhuma foi decidida por ele") e o custo. Não está escondida.
- Errado: M1 não é só leitura. A seção 14 põe `PUT .../chat` no `maestro-preparar`, e isso exige Controle total.
- Correção certa: M0 etapa 1 em leitura. M1 e M2 em leitura só se o chat for ligado à mão na janela, ou se o preparar subir para o M3.

## I5 — procede em parte
- Real: a regra "intenção no log antes da ação, sem log não há ação" (v1 seção 7) vive no portão, e `@maestro` o contorna. O desenho não a repete para ele nem fala de parada.
- Errado: o log só com resumo é escolha declarada na seção 15, com o custo. O texto só falta no histórico na reserva (texto da tela).
- Correção certa: `@maestro` grava a intenção com falha fechada e confere `parado`. Guardar o texto em tabela é opcional.

## I6 — procede em parte
- Real: a seção 8 não exige que a v1 esteja fechada. A v1 seção 15 diz que o "diga oi" e os portões continuam abertos. M1 em diante usa laço e portão.
- Errado: o nível 4 não vale. A seção 3 ("Fora deste desenho") proíbe recrutar e agir sozinho, e a resposta "só é mostrada". Isso já é o nível 2.
- Errado: a ordem Wire antes da voz foi decisão dele (v1 seção 15, última linha). A seção 13 item 3 pergunta de novo.
- Correção certa: uma frase na seção 8 com o pré-requisito. O M0 pode andar antes.

## I7 — procede em parte
- Real: a coluna Decisão da linha 2 ("ocupa só o lugar de quem fala com o Maestro") não é a frase dele ("substituiria apenas o papel de maestro"). "Sem precisar do maestri" não está na lista "não cabem".
- Errado: as duas citações batem palavra por palavra com as notas, linhas 7 e 8. A seção 1 diz "O Jarvis não vira o Maestro". A seção 11 diz "Não funciona com o Maestri fechado". Ele escolheu A vendo "O Maestro continua no Maestri".
- Correção certa: coluna Decisão com as palavras dele. Duas linhas a mais em "não cabem".

## I8 — procede em parte
- Real: a citação (seção 2, linha 3) omite "A. ... (recomendo)" das notas, linha 16. A linha 4 não tem fonte nas notas (busquei em todo o projeto).
- Errado: o caminho B da seção 5 bate com as notas, linha 18: "B. Jarvis no lugar do Maestro, com um agente executor". O "rodar o Jarvis dentro de um terminal" é uma terceira opção, e a seção 5 não a cita.
- Correção certa: citar o texto inteiro com "(recomendo)", dizer a origem da linha 4 e listar a terceira opção descartada.

## I9 — procede em parte
- Real: `portao.py:21` e `:368-372` recusam frase acima de 800. O cartão com o texto inteiro bate nisso (seção 7). A seção 14 deixa "tamanhos máximos" ao construtor. A recusa também vale para o texto limpo, com quebras viradas em espaço.
- Reduzido: é um limite que o construtor descobre no primeiro teste. Mas muda o que ele consegue pedir.
- Correção certa: dizer na seção 7 qual é o teto de `maestro_enviar` e se ele sobe o limite só nessa ferramenta.

## I10 — procede em parte
- Real: o desenho não impede que o resumo de `maestro_ler` vá para a memória. `laco.py:276` grava toda resposta final com `registrar_fala`. O resultado da ferramenta também fica no histórico da sessão. Isso contradiz a seção 11.
- Errado: a seção 7 ("O que sai do computador") já avisa que a fala lida ou resumida vai à Anthropic. A seção 11 já diz "Não guarda... na memória". Falta só pôr isso na seção 13 e um aviso na tela.
- Errado: "fora do histórico" não cabe, pois `maestro_ler` devolve resultado ao modelo, que fica no histórico. O certo é a tarefa com `maestro_ler` não gravar a resposta final na memória.
