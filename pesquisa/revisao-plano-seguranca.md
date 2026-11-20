# Revisao do plano Jarvis v1 - lente: conformidade com o desenho e seguranca

Data: 2026-11-20. Revisor: subagente (so leitura; nao edita plano nem desenho; nada instalado).
Lidos inteiros: plano (1703 linhas), desenho (366 linhas), pesquisa/sandbox-windows.md (118 linhas).

## Notas de trabalho (em andamento)

### Candidatos a achado (a confirmar)
- "sempre" com alvo "qualquer" em lembrar_fato/corrigir_fato (e alvo = arranjo em organizar_janelas) contradiz desenho 7 "uma ferramenta e um alvo fixo"; ferramenta_fim nao traz a frase, entao gravacao com "sempre" nao aparece na conversa (desenho 9 "Cada gravacao aparece na conversa").
- Simulacao/modo trocados durante confirmacao pendente: plano nao fixa o valor do passo 5 para os passos 10/11.
- Parar nao interrompe a ferramenta (thread daemon continua); energia pode agendar depois do cancelar; Ctrl+C (encerrar) nao cancela reinicio; ENTREGA diz que fechar e parada de reserva.
- Sessao: parado compartilhado; enviar desliga parado enquanto thread velha pode estar viva.
- Mascara: regex chave=valor \S{6,} casa "[SEGREDO" -> nao idempotente; teste do plano falha se seguido ao pe da letra. (verificar com python)
- Texto do usuario vai sem mascara para o historico (prompt). Global Constraints proibem segredo em prompt.
- Reserva de gasto pelo preco de config.modelo, mas fallback do servidor pode responder com outro modelo.
- Repeticao apos erro: "repete o pedido" sem dizer que reserva de novo.
- Reserva so em memoria: fechar no meio perde o lancamento.
- diga-oi fora do Gasto.
- Portao gate "erro de rede vira mensagem clara": teste so exercita o laco com CerebroFalso; traducao de erros do adaptador sem teste.
- Gate "git sem segredo": teste olha dados/ (fora do git); e a busca por sk-ant no historico sempre acha as chaves falsas dos testes.
- Aceitacao (5 frases) so com CerebroDemonstracao; nenhuma tarefa V roda as 5 com o modelo de verdade.
- validar_pasta_liberada nao recusa pasta que contem lugar negado (desenho 7).
- Frase de confirmacao sem limpeza de controle/bidi para texto vindo do modelo (memoria).
- esquecer: frase com textos de falas vai para o log que so acrescenta.
- Parada antes de nova tentativa e de resumo sem teste.
- Servidor: send_error padrao sem CABECALHOS_SEGUROS; corpo nao lido com keep-alive.
- Token no historico do perfil do navegador (desenho: "fica so na memoria da aba").
- Pagina mostra total do dia, desenho pede total da sessao.
- ENTREGA sem teste (gate "ele sabe onde revogar").
- persona: escapar <contexto> so em "valores" (teste so fato); trechos/resumo.

### Verificacoes feitas
- Todos os 36 nomes de teste citados na tabela de portoes e no Review Focus existem no plano (grep "def <nome>": 1 cada).
- Mascara: regex chave=valor do plano rodada no Python 3.13 (-I, scratchpad): "senha: [SEGREDO MASCARADO]" vira "senha: [SEGREDO MASCARADO] MASCARADO]" -> test_e_idempotente falha.
- Literal "sk-ant-api03" aparece no plano em linhas 276, 291, 297, 1385, 1620, 1644 (todas em testes) -> busca no historico do git sempre acha.
- Fallback do servidor: notas do revisor de fatos (pesquisa/revisao-plano-fatos.md, linha 17) dizem que Opus 5.5 cai para Opus 5 / opus-4-8 ($5/$25, fora de PRECOS) e que usage top-level cobre so a ultima tentativa.

### Novos achados durante a analise
- esquecer fato nao apaga as falas que contem o valor; buscar_memoria devolve o trecho -> portao da Fase 2 ("a busca seguinte nao acha mais") falha ao vivo; teste do plano nao reproduz (sem fala). Historico da sessao tambem guarda. buscar_memoria nao devolve id -> esquecer tipo "fala" inutilizavel pelo modelo.
- Fato gravado vai para o bloco <contexto> confiavel (FATOS) em toda mensagem: "sempre"+"qualquer" = injecao persistente sem confirmacao.
- cancelar() da energia devolve True sem olhar o codigo de saida de /a.
- Checklist 20: plano diz que v1 nao roda comandos, mas abrir_app lanca .exe; falta recusar exe dentro de pasta liberada/projeto.

### Conferido sem defeito (resumo)
Servidor: ordem metodo->Host->caminho->token->Origin->Sec-Fetch-Site, Host exato 127.0.0.1:porta (DNS rebinding), token so em cabecalho com compare_digest, sem CORS (preflight cai em 405), estaticos em memoria, CSP/XFO/nosniff, erro 500 sem vazar. Pagina: so textContent, token fora do endereco e fora de storage. Portao: intencao antes da acao, vermelho sem sempre, decisao so com id certo e dentro do prazo, saida fora do log. Pastas: itens 1-15 do checklist cobertos pela ordem do resolver_dentro + teste. Cofre: prefixo Jarvis/ e sem enumerar. Energia: caminho fixo da System32, ambiente minimo, prazo. Processos sem linha de comando.

Estado: analise concluida; achados enviados no StructuredOutput.
