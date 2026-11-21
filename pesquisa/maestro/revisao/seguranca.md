# Revisão de segurança — "Jarvis acima do Maestro"

Revisor: agente de segurança, só leitura. Data: 21/11.
Objeto: `docs/superpowers/specs/2026-11-21-jarvis-maestro-design.md` ("o desenho"),
conferido contra o código da v1 em `jarvis/` e os estudos em `pesquisa/maestro/`.
Nada foi enviado ao Maestri. Nenhum segredo foi aberto. Nenhum código foi mudado.

Por que isto pesa: pelo `empresa/alcadas.md:11`, gastar dinheiro, falar em nome do fundador
e apagar sem volta são "só o fundador, sempre pelo Maestro". Um texto que chega ao Maestro
pelo chat vale como palavra do fundador. Cada byte que sai conta.

## Achados (mais grave primeiro)

### 1. CRÍTICO — O cartão vermelho não mostra os bytes que saem
- Onde: §7 "O texto que vai ao Maestro" ("byte por byte. O portão já garante isso na v1");
  `jarvis/portao.py:242` e `:368-373`; `jarvis/texto.py:6-8`; execução com a cópia crua `portao.py:230,338`.
- O que está errado: o cartão mostra `limpar_texto(mascarar(texto))`, cortado em 800. O envio usa o texto cru.
  Quebra de linha vira espaço no cartão. Um segredo aparece mascarado no cartão e sai inteiro.
  Caracteres invisíveis (U+200B a U+200D, U+FEFF, "tag" U+E0000 a U+E007F) nem são limpos:
  somem na tela e o Maestro (um Claude) os lê. Dá para esconder uma ordem dentro de um texto inocente.
- Por que importa: o senhor confirma uma coisa e o Maestro recebe outra. É o fracasso nº 1 do §3.
- Menor correção: `maestro_enviar` recusa (não reescreve) qualquer texto em que
  `limpar(mascarar(t)) != t`, ou que tenha caractere de controle, de formato ou invisível
  (categorias Unicode Cc exceto `\n`, Cf, Co, Cn). O cartão mostra as quebras de linha.
  Teste novo no §10: casos com `\n`, U+2028, U+200B, U+E0041 e "token: abcdef123".

### 2. CRÍTICO — "Parar" não cancela o envio que já começou, e o prazo engana
- Onde: §7 ("Parar cancela um envio que ainda não saiu"); `portao.py:410-416`; `tipos.py:24` (prazo 15 s).
- O que está errado: ao apertar Parar ou ao vencer o prazo, o portão responde na hora "parado" ou
  "tempo esgotado", mas a linha de execução da ferramenta continua e pode fazer o POST depois.
  O envio tem conferência prévia mais até 10 s de espera (§6, passos 1 e 3): passa dos 15 s.
- Por que importa: o senhor para porque mudou de ideia; o Jarvis diz "parado"; o texto chega.
  Ou o Jarvis diz "falhou", o modelo pede de novo e o Maestro recebe duas vezes (o fabricante avisa: §4).
- Menor correção: a ponte confere `parado` logo antes do POST. Depois que o POST começou, o resultado
  só pode ser "entregue" ou "não sei se chegou", nunca "parado". Prazo da ferramenta maior que a soma
  dos passos. Teste com Wire de mentira lento antes e durante o POST.

### 3. CRÍTICO — Sem modo chat, o texto entra cru no terminal do Maestro
- Onde: §5 (reserva "texto da tela") e §8 (linha "se não" do `maestri say`); `wire/E-prompt-e-resposta.md` §4 e §16.
- O que está errado: com o chat desligado, o POST cola o texto direto no terminal (o core decide os bytes).
  O desenho não filtra ESC, Ctrl-C, `\r`, nem texto que começa com `!` (no Claude Code roda um comando
  de shell sem passar pelo modelo) ou `/` (comando interno). E sem chat não há `clientMessageId`
  para conferir a entrega (§3, fracasso nº 3). Parte disto é inferida; o M0 não testa.
- Por que importa: um texto pode interromper o Maestro no meio de uma migração ou rodar comando.
- Menor correção: só enviar com a face de chat confirmada (conferida antes de cada envio).
  Sem chat, o Jarvis só lê. Recusar texto com caracteres de controle e com `!` ou `/` no começo,
  nos dois caminhos (`@maestro` e `maestro_enviar`).

### 4. IMPORTANTE — O `@maestro` não tem regra escrita
- Onde: §6 "Envio direto"; §5 ("mais tarde, a voz"); `sessao.py:209-235`; `janela.py:31`.
- O que está errado: não diz onde se lê o prefixo (página ou servidor), se aceita "@Maestro",
  "@maestro:", espaço antes, nem que deve fugir de `Sessao.enviar` (senão vai à memória, `laco.py:119`,
  e ao modelo). Não diz o que acontece com tarefa ou cartão aberto. E "o Enter é a confirmação" só
  vale para texto digitado na janela: voz e WhatsApp não podem herdar isso.
  Além disso, quem tem o código da página (vai na linha de comando do navegador) manda ao Maestro sem cartão.
- Menor correção: rota própria no servidor, regra `^@maestro(\s|$)` sem diferenciar maiúsculas,
  o mesmo filtro do achado 1, nada na memória. Escrever no desenho: canal que não seja o teclado
  da janela passa sempre pelo cartão vermelho. Testes da regra no §10.

### 5. IMPORTANTE — O log grava o texto inteiro, ao contrário do §7 "O log"
- Onde: §7 "O log"; `portao.py:253-254`, `:262-263`, `:349-350`; `sessao.py:394-395` (aba "hoje").
- O que está errado: sem `frase_log` próprio, o portão grava a frase do cartão (o texto todo)
  na intenção e no resultado, num log que nunca apaga. O desenho não manda definir `frase_log`.
  E um SHA-256 de texto curto ("faça o deploy") se adivinha por tentativa.
- Menor correção: `frase_log` = "mensagem ao Maestro, N caracteres, id X". Resumo com HMAC de chave
  guardada no cofre, ou nenhum. Teste: o log não contém o texto enviado.

### 6. IMPORTANTE — A conversa com o Maestro acaba na memória do Jarvis
- Onde: §11 ("Não guarda a conversa com o Maestro na memória") e §7 ("só quando o senhor pede");
  `laco.py:276`, `laco.py:118`, `laco.py:321`, `sessao.py:134`.
- O que está errado: o resultado de `maestro_ler` fica no histórico entre tarefas. O resumo que o
  Jarvis faz é gravado por `registrar_fala` e volta depois como "lembrança". Uma fala maliciosa do
  Maestro pode reaparecer dias depois, numa tarefa em que `maestro_enviar` está disponível.
- Menor correção: tarefa que chamou `maestro_ler` não grava a resposta final na memória, e o
  resultado da ferramenta sai do histórico ao fim da tarefa. Teste no §10.

### 7. IMPORTANTE — O feed do workspace está liberado, e ele traz a empresa toda
- Onde: §14 (`GET /api/workspaces/{ws}/feed`); §8 (pergunta "acorda terminais?");
  `wire/I-doc-publica.md` item 11 ("assinar o feed como owner ACORDA os terminais"); E §12 (`preview`).
- O que está errado: o feed traz o texto da tela (`preview`) de todos os terminais, inclusive diretores,
  e `maestroRequest`. Se `maestro_estado` usar isso, telas de diretores vão à Anthropic
  (§3 "fora": ler diretores; `POLITICAS-GERAIS.md` regra 22). E pode acordar terminais numa máquina sem memória.
- Menor correção: feed e `GET /api/workspaces` só no `maestro-preparar`, com ele presente.
  No dia a dia, só `GET .../chat` do terminal fixado. `maestro_estado` devolve só um estado da lista,
  nunca texto. Antes de cada envio, conferir que o terminal fixado ainda é o Maestro
  (dados gravados no preparo), não só que o id existe.

### 8. IMPORTANTE — Esquecer não revoga, e a credencial nunca vence
- Onde: §6 (`maestro-esquecer`), §14 (lista sem `DELETE /api/devices/{id}`), §4 (30 dias);
  `spike/wire_teste.py:53,56,742-751`; `wire/G-pareamento-e-rede.md` itens 10 e 11.
- O que está errado: apagar do cofre deixa um aparelho de controle total vivo no Maestri.
  Com o Jarvis consultando, os 30 dias nunca chegam: a credencial vira permanente.
  O aparelho do teste M0 se chama "Jarvis-sonda-leitura", mas nasce com controle total, e é outro
  aparelho além do "Jarvis": ficam dois. Nenhum portão (M0, M5) manda revogar o da sonda.
- Menor correção: incluir `DELETE /api/devices/{próprio id}` só no `maestro-esquecer`, antes de
  apagar o cofre. Portão do M0 termina com a sonda revogada e a lista de aparelhos conferida.
  Escrever a regra de renovação (novo pareamento a cada N dias) ou aceitar o risco por escrito.

### 9. IMPORTANTE — A máscara da v1 não reconhece a credencial do Wire
- Onde: §7 "A credencial" ("Nunca vai para ... log ... prompt"); `mascara.py:6-24`; `portao.py:196`.
- O que está errado: o token são 64 hex soltos, e vai como `Bearer <hex>`. Nenhum padrão casa.
  Texto de exceção vai ao modelo e ao log pelo portão. O desenho não diz qual mecanismo protege.
- Menor correção: mascarar pelo valor (registrar o token lido na máscara), mais padrões
  `Bearer\s+\S+` e `[0-9a-f]{64}`. Ler o cofre a cada pedido, sem guardar em atributo.
  Teste: exceção com o token sai mascarada no log, na página e para o modelo.

### 10. IMPORTANTE — Não há freio de emergência para o Maestro
- Onde: §7 ("Parar não desfaz"), §11; `web/app.js:30-36`; `wire/I-doc-publica.md` item 3.
- O que está errado: "pare" na janela para só o Jarvis. "@maestro pare" entra na fila, atrás da
  vez em curso. O Maestri está escondido. O senhor vê um deploy errado começar e não tem botão.
- Menor correção: com o Maestro "trabalhando", a faixa diz "Para interromper o Maestro, abra o
  Maestri e aperte Esc", com o Maestri na lista de programas da v1. Escrever isso no §11.

### 11. MENOR — O acompanhador não tem prazo nem teto
- Onde: §6 "Acompanhador" e passo 4; §4 (memória no limite); `spike/wire_teste.py:57` (8 MiB).
- O que está errado: espera "enquanto há resposta pendente", sem fim, relendo a conversa inteira.
  Resposta que nunca fecha deixa a consulta para sempre. Resposta enorme pesa na página.
- Menor correção: espera máxima (ex.: 30 min) e aviso "sem resposta final"; teto de leitura
  (ex.: 1 MiB) e de exibição por fala; intervalo que cresce.

### 12. MENOR — A conferência "quem escuta na porta" roda uma vez só, e com folga
- Onde: §7 "Com quem o Jarvis fala"; `spike/wire_teste.py:358-403`.
- O que está errado: lê a chave, confere o Windows, e só depois abre a conexão do `/pair`.
  Um programa local que ocupe `127.0.0.1:7434` nesse intervalo (endereço exato ganha do `[::]`
  do Maestri) recebe o código e repassa. A fixação da chave protege depois do pareamento.
- Menor correção: conferir antes e depois do `/pair`, exigindo o mesmo PID, e repetir a conferência
  a cada abertura do Jarvis. Dizer o que fazer se o Maestri mudar de porta.

## As três mudanças que mais reduzem risco
1. Um portão único para o texto que sai (achados 1, 3, 4): recusar, nunca reescrever; cartão igual
   ao enviado; enviar só com chat confirmado.
2. Envio honesto (achado 2): conferir Parar logo antes do POST; depois disso, só "entregue" ou "não sei".
3. Credencial menor no tempo e no alcance (achados 7, 8, 9): feed só no preparo, esquecer revoga
   no Maestri, sonda do M0 revogada, máscara pelo valor.
