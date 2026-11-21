# Contestação dos achados de segurança

Segunda leitura, só leitura. Cada achado foi conferido no lugar que ele cita.
Nada foi enviado ao Maestri. Nenhum segredo foi aberto.

## 1. Cartão não mostra os bytes enviados — PROCEDE
- Confirmado: `portao.py:242` monta a frase com `limpar_texto(mascarar(...))`, e `:230,:338`
  mandam a cópia crua (`c_exec`). `texto.py:6-8` troca `\n` por espaço e não limpa U+200B-D, U+FEFF
  nem os "tags" U+E0000-E007F. A frase "o portão já garante isso" (§7) é falsa: o portão só garante
  que cartão e execução partem dos mesmos argumentos.
- Correção ao achado: acima de 800 caracteres o portão não corta, ele recusa (`:370-372`,
  `_FraseLonga`). Isso conflita com o "limite configurável" do §7, que o desenho não notou.
- A sugestão tem um furo: `limpar(mascarar(t)) != t` já recusa todo `\n`, porque `\n` está na
  faixa limpa. Para aceitar quebras de linha, o portão também precisa mudar. Mais simples:
  recusar texto com quebra de linha em `maestro_enviar`.

## 2. Parar e o prazo não seguram um POST em andamento — PROCEDE EM PARTE
- Confirmado: `portao.py:410-416` devolve "parado" ou "tempo esgotado", e a thread da ferramenta
  (`daemon`) segue sem ser cancelada. Se ela já saiu do passo 1, faz o POST depois.
- O que está errado na correção: "conferir `parado` antes do POST" usa o evento global, e
  `sessao.py:~218` faz `self._parado.clear()` ao começar a próxima tarefa. A thread antiga pode
  ver o evento já limpo. O certo é um sinal de cancelamento por chamada, que o portão liga ao
  devolver "parado" ou "tempo esgotado", e que a ponte confere logo antes do POST.
- O resto vale: depois do POST só "entregue" ou "não sei se chegou"; prazo da ferramenta acima
  da soma dos passos (`tipos.py:24`, padrão 15 s).

## 3. Sem modo chat, o texto entra cru — PROCEDE EM PARTE
- Real: o desenho não diz o que acontece ao enviar sem chat (§13 item 1 só fala em "ler"). O M0 não
  testa esse caso. Sem chat não há `clientMessageId` para provar a entrega.
- Mais estreito: a parte de ESC e Ctrl-C se apoia em `E-prompt-e-resposta.md` §16, que trata do
  WebSocket de teclas, rota que o Jarvis não usa. Para `/prompt`, §4 diz que os bytes são do core
  e o "bracketed paste" é inferido. O filtro de caracteres de controle já sai da correção do achado 1.
  `!` e `/` só importam sem chat; com chat o Maestri embrulha a mensagem (E §14, inferido).
- Correção certa e barata: só enviar com a face de chat conferida antes de cada envio. Sem chat,
  só ler. Com isso o filtro de `!` e `/` fica desnecessário.

## 4. Regra do @maestro indefinida — PROCEDE EM PARTE
- Real: o desenho não diz onde se lê o prefixo, maiúsculas, `@maestro:`, nem o que fazer com
  tarefa em andamento (`sessao.py:209-235` lança `Ocupado`) ou cartão aberto.
- Já tratado: "não passa pelo modelo" (§6) e "não guarda na memória" (§11) já mandam fugir de
  `Sessao.enviar`. Voz e WhatsApp estão fora deste desenho (§3), não é defeito de agora.
- "Token da página envia sem cartão" não é novo: o mesmo `X-Jarvis-Token` autoriza
  `/api/confirmar` (`servidor.py:43`), e o §7 já declara o limite de programa local do mesmo usuário.
- Ficam como correção: rota própria no servidor, regra escrita, mesmo filtro do achado 1, testes.

## 5. O log grava o texto enviado — PROCEDE
- Confirmado: sem `frase_log`, `portao.py:253-254` copia a frase do cartão (o texto todo) para a
  intenção (`:262`) e o resultado (`:349`). Isso contradiz o §7 "O log" e o §15, e o §10 não tem teste.
- A sugestão de HMAC com chave no cofre é exagero (mais um segredo). Basta `frase_log` com tamanho e
  id, sem resumo, e um teste "o log não contém o texto". O caminho `@maestro` nem passa pelo portão:
  o desenho precisa dizer quem grava o log dele.

## 6. Falas do Maestro vão para a memória — PROCEDE
- Confirmado: `laco.py:276` grava a resposta final com `registrar_fala("assistente", ...)`. Ela volta
  em `montar_contexto` como "o Jarvis disse" (`persona.py:60`). O resultado da ferramenta fica no
  histórico (`laco.py:321`) até virar a página. Isso quebra o §11.
- Limite do dano: a lembrança é um trecho curto (`memoria.py:229`, 8 palavras) e `maestro_enviar`
  sempre pede cartão. A correção sugerida é a certa.

## 7. Feed do workspace — PROCEDE EM PARTE
- Real: §14 libera `GET .../feed`, que traz o `preview` de todos os terminais (E §12), sem dizer
  quais campos a ponte guarda. Isso esbarra no "fora deste desenho" do §3 (terminais de diretores).
- Já tratado: se consultar acorda terminais é a pergunta 4 do M0 (§8). "Telas de diretores vão à
  Anthropic" só acontece se o construtor repassar o feed ao modelo, e `maestro_estado` devolve um estado.
- Fraco: "o id só prova que o terminal existe". Um UUID não é reaproveitado por outro terminal.
- Correção: escrever que a ponte guarda só o estado do cartão do Maestro e descarta o resto, e
  que o feed só roda no `maestro-preparar`.

## 8. Esquecer não revoga, credencial nunca vence — PROCEDE EM PARTE
- Real: o desenho não diz o que `maestro-esquecer` faz; a versão de teste só imprime um aviso
  (`wire_teste.py:748-751`). A sonda do M0 (`Jarvis-sonda-leitura`, `:53,:56`) é um aparelho à parte,
  de controle total, e nenhum portão manda revogá-la. Isso é lacuna concreta.
- Já escolhido por ele: o §7 e o M5 ensinam a revogar à mão, e §7 exclui "mexer em aparelhos".
  `DELETE /api/devices/{id}` existe (G itens 10-11), mas pô-lo na lista é decisão de desenho, não
  conserto. O mínimo: o `esquecer` imprime como revogar, e o portão do M0 inclui revogar a sonda.
- A credencial "permanente" com uso frequente é consequência do caminho aprovado (G:200 manda usar
  ao menos uma vez por mês). Basta o desenho dizer isso.

## 9. Máscara não reconhece o token do Wire — PROCEDE
- Confirmado: 64 hex (G item 7); `mascara.py:6-24` não tem padrão que case, e o portão manda o
  texto de exceção ao modelo e ao log (`portao.py:195-196`). O §7 promete sem dizer o mecanismo.
  A sonda já mascara 32+ hex por conta própria (`wire_teste.py:64`), então é viável.

## 10. Sem freio de emergência — PROCEDE
- Confirmado: "pare" na janela só para o Jarvis (`app.js:30-36`). No modo chat, mensagem durante o
  trabalho entra na fila (I item 3). O §11 não avisa que o Jarvis não interrompe o Maestro.
  Correção: uma linha no §11 e o aviso na faixa.
