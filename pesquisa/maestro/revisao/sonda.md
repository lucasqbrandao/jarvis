# Revisão da sonda do Wire (wire_teste.py, commit 6e2e51b)

Arquivo: pesquisa/maestro/spike/wire_teste.py (793 linhas).
Só li o código, o diff e os relatórios E, F, G. Rodei apenas py_compile e --help (ambos passam).
Rodei também dois testes soltos de Python, sem rede e sem importar a sonda: tamanho da estrutura do Windows e cabeçalho HTTP.
O Python deste PC é 3.8.5 de 32 bits. Nada do código quebra nele.
Nenhuma chamada foi feita ao Maestri.

## Resultado em uma frase

Não achei caminho para tocar em terminal de outro nome nem para vazar o token. Achei 5 defeitos importantes e 6 menores.
Os importantes são: a trava do nome não é refeita antes de enviar; ela falha aberta; um erro depois do envio apaga o resumo; a resposta final pode ser falsa; e o chat-ligar mente quando falha.

## Importantes

### 1. A trava do terminal de teste não é refeita depois da confirmação (linhas 652-659 e 671-698)
- O terminal é conferido na linha 652 (chat-ligar) e 671 (enviar-teste).
- Depois vem `input()` (655 e 682). O dono pode demorar minutos.
- O PUT (659) e o POST (698) usam o cartão velho. Nome, Maestro e "rodando" nunca mais são olhados.
- Se o terminal for renomeado nessa janela, o texto vai para outro terminal. Isso quebra a promessa do cabeçalho do arquivo.
- Correção mínima: logo depois do "s", chamar `_terminal_de_teste` de novo e usar o cartão novo. Parar se algo mudou.

### 2. A trava falha aberta e aceita cartão ambíguo (linhas 500-511, 553-569, 578-584)
- `_cartoes` aceita qualquer item com `terminal` em forma de dicionário, sem olhar `kind` (507). Só o formato plano exige `kind == "terminal"`.
- `_achar_cartao` devolve o PRIMEIRO cartão com o id (567). Não confere se há dois.
- Se `isManager` não vem, o código só avisa e segue (583-584). O relatório E (item 12) lista `isManager` como campo sempre presente. Ausência é forma inesperada.
- Nada olha se há outro terminal com o mesmo nome "Teste Jarvis" em outro workspace.
- Correção mínima: exigir `kind == "terminal"` nos dois formatos. Exigir `cartao.get("isManager") is False`. Recusar se mais de um cartão tiver o id.

### 3. Depois do POST, qualquer erro apaga o resumo e esconde que a frase já foi enviada (linhas 698-733)
- `requisitar` troca timeout, reset de conexão e 401 por `Falha`. Quem pega é só o `main` (780): imprime "Problema: ..." e sai.
- O POST espera a primeira escrita no terminal. O relatório E (item 5) diz que isso pode demorar. O tempo limite é 5 s (`TEMPO`). O texto pode ser entregue e o programa dizer "falhou".
- O mesmo vale para um erro isolado em qualquer rodada do laço de 120 s (709). Um único timeout aborta tudo.
- O dono lê "Problema" e roda de novo. A frase vai duas vezes.
- Correção mínima: pôr o POST num try. Se falhar depois de enviar, escrever "NÃO sei se foi entregue. Olhe o terminal. Não rode de novo sem olhar." Dar ao POST um tempo maior (30 s). No laço, tratar `Falha` como "tento de novo" e sempre imprimir o Resumo.

### 4. "Resposta final do agente = sim" pode ser falso (linhas 686-693, 726-733, 592-614)
- A linha 732 aceita qualquer entrada nova `agent/final`. Não liga com a nossa entrada de usuário (o `clientMessageId`). O relatório E (item 14) descreve essa ligação.
- Se a leitura de antes falhar (não 200) ou `_entradas` não achar lista, `vistas` fica vazio (686-693). Na 1ª rodada todo o histórico vira "novo". Uma resposta velha conta como final.
- `_entradas` escolhe a MAIOR lista que tenha `role` (610). Pode pegar a lista errada, ou outra a cada leitura. As chaves mudam e entradas velhas parecem novas.
- Sem `id`, a chave é um JSON cortado em 300 caracteres (614). Uma resposta igual à de um teste anterior pode colidir. Aí dá falso "não chegou".
- Correção mínima: achar no retrato a entrada de usuário cujo `clientMessageId` é a marca. Só aceitar `agent/final` DEPOIS dela na lista. Se a leitura de antes falhar, avisar que o resultado é incerto. Preferir a chave `entries` à adivinhação.

### 5. chat-ligar diz coisas falsas quando falha (linhas 650-666)
- Não confere o papel do aparelho. Se o dono seguiu o aviso de rebaixar para "Somente leitura" (parear, 430-433), ele confirma "s" e o PUT dá 403.
- Com PUT não 200 (660), o código segue assim mesmo: espera 3 s, imprime "Depois", a tabela antes→depois e "Se o terminal parou ou reiniciou...". Nunca diz "NADA foi mudado".
- Com PUT 200 também não confere se o chat ligou (`enabled`, ou a marca "modo chat" no cartão). A tabela é só ruído.
- O aviso antes do "s" (654) não fala do risco já citado no relatório E (item 14): ligar o chat num terminal rodando pode reiniciar a sessão do agente.
- O corpo do PUT está certo: `json.dumps({"enabled": True})` dá exatamente `{"enabled": true}`.
- Correção mínima: antes de perguntar, olhar `/api/info` e exigir `owner`. Com status diferente de 200, imprimir "O Maestri recusou. Nada foi mudado." e sair. Com 200, ler `GET .../chat` e dizer se `enabled` ficou verdadeiro. Pôr o risco de reinício na pergunta.

## Menores

### 6. "entregue" tem outro significado (linhas 715-717 e 735)
- O único sinal de entrega do protocolo é POST 200 `{"ok":true}`. Isso quer dizer "colado no terminal" (relatório E, item 5).
- A sonda chama de "entregue" o fato de o uuid aparecer no JSON do chat. Isso só acontece em modo chat.
- Com chat desligado, o resumo diz "entregue=não vi" mesmo com POST 200. O dono pode concluir que o envio falhou.
- Correção: o resumo deve dizer "POST: 200 (colado no terminal)" e "marca vista no chat: sim/não".

### 7. Exceção fora da lista imprime traceback, e um traceback pode mostrar o token (linhas 778-788)
- `main` só captura `Falha`, `ErroCofre` e Ctrl-C.
- Testei: http.client levanta `ValueError("Invalid header value b'Bearer ...'")` se o valor do Cofre tiver caractere de controle. O Python 3.8 imprime essa mensagem com o token.
- Só acontece se o Cofre for adulterado ou tiver um valor ruim. O token gravado pelo parear é validado como 64 hex (407), então é raro.
- O mesmo caminho dá traceback em `IndexError` de certificado malformado (`_der_ler`) e em lista inesperada em `_achar_cartao` (557, `ws.get`).
- Correção: um `except Exception as e` final que imprime só `type(e).__name__`. No `_sessao`, recusar token que não seja 64 hex.

### 8. A conferência nova pode derrubar o `estado` (linha 347)
- `conferir_quem_escuta` pode levantar `OSError` ou `ValueError`. Hoje só `Falha` é capturada em `main`. Se levantar, o `estado` morre antes de comparar com a chave guardada.
- Em `parear` isso recusa, o que é correto.
- Correção: no `estado`, pôr `try/except Exception` e imprimir "conferência não pôde rodar".

### 9. Se o Cofre falhar depois do pareamento, sobra um aparelho com Controle total (linhas 405-417)
- O `/pair` já foi aceito. Se `cofre.guardar` (409) falhar, o token se perde. O aparelho "Jarvis-sonda-leitura" fica pareado como owner no Maestri.
- A mensagem "Problema no Cofre" não manda revogar.
- Rodar `parear` de novo troca o registro (mesmo `deviceIdentifier`), mas o dono não sabe disso.
- Correção: capturar `ErroCofre` ao redor de 409 e imprimir "O Maestri já pareou. Revogue 'Jarvis-sonda-leitura' em Dispositivos ou rode parear de novo."

### 10. O roteiro puxa o dono para os dois lados (linhas 430-433, 466-469)
- `parear` diz que rebaixar é "obrigatório para o teste". `listar` recusa aparelho owner.
- A segunda etapa (`enviar-teste`, `chat-ligar`) EXIGE owner.
- O dono não tem como copiar o id do terminal sem o `--aceitar-controle-total`. A mensagem de recusa do `listar` não cita essa opção.
- Correção: na recusa do `listar`, citar `listar --aceitar-controle-total`. No fim do `parear`, dizer "para a etapa 2 (chat), volte para Controle total".

### 11. "Esta frase, e só ela" não é exato (linhas 680-682)
- Em modo chat, o Maestri põe um cabeçalho antes da frase (relatório F, item 3.4). Fora do modo chat, ele cola o texto e aperta Enter no que estiver rodando no terminal.
- A sonda não olha `agentType`. Se "Teste Jarvis" for um shell comum, a frase vira comando.
- Correção: dizer isso na pergunta. Mostrar `agentType` e se há "modo chat" na linha do cartão antes do "s".

## O que conferi e está certo

- (a) O id de rota só vem de `args.terminal`, depois de passar pela regex `[0-9A-Fa-f-]{8,64}` (574). `quote` não altera nada. O cartão é achado pelo mesmo id. O nome é comparado exato, sem trim nem lower (580).
- (b) Código, senha e token não são impressos, nem gravados em disco. O token só vai para o Cofre. O pino guarda só a chave pública. Nenhum caminho de envio usa endereço fora de `127.0.0.1` ou `::1`.
- (b) O pino é conferido em `connect()` antes de qualquer byte ser enviado (194-199). A conexão só é preguiçosa, e o `Falha` sai antes do cabeçalho.
- (c) `MIB_TCPROW_OWNER_PID` tem 6 DWORD. `MIB_TCP6ROW_OWNER_PID` tem 56 bytes (medi). O deslocamento 4 após `dwNumEntries` está certo. A classe 3 é a de escuta com PID.
- (c) `ntohs(porta & 0xFFFF)` está certo. O handle é fechado em `finally`.
- (c) Dois listeners do MESMO pid passam, e isso está certo: é o Maestri. Outro pid, ou caminho ilegível, ou caminho diferente do exato, reprova. Uma pasta de nome parecido não passa, porque a comparação é de igualdade.
- (c) Um listener em outro endereço soma pid e reprova. É conservador, não perigoso.
- (c) `parear` realmente recusa: `if not conferir...: raise Falha` (368). Erro de `ctypes` também aborta.
- (f) O `listar` melhorou: o relatório E mostra `{"kind":"terminal","terminal":{...}}`, e o formato antigo lia campos do lugar errado. O resto de `parear` e `listar` não mudou.
- (d) O POST acontece uma vez no código. Não há laço de reenvio. O laço de espera termina em 120 s. O corpo do POST é só `text` (fixo) e `clientMessageId`. Status diferente de 200 no POST para tudo, sem repetir.
