# Revisao do plano - lente: fatos de plataforma e API

Notas de trabalho (escritas durante a revisao).

## Estado
- [ ] leitura do plano
- [ ] experimentos Python
- [ ] docs Anthropic

## Notas
- [x] leitura do plano (1703 linhas) e do desenho (secao 15 lida)

### Docs Anthropic (bundled claude-api 2.1.326)
- models.md:83 Opus 5.5 $4/$20, cache read 0.20; :89 Sonnet 5.5 $2/$10 cache read 0.10; :91 Haiku 5.5 $0.10/$0.50 ate 100K tokens de prompt, $0.50/$2.50 acima; "no server-side fallback"; :78 Fable 5.2 $8/$40, read 0.20, write5m $10. Tabela da Task 5 confere (Haiku acima de 100K nao modelado).
- prompt-caching.md:135 minimo 512 nos tres; :144 escrita 5m = 1.25x; :188-192 input_tokens = so o nao cacheado. CONFERE.
- model-migration.md:1946 (Opus 5.5) "Thinking counts toward max_tokens"; Haiku idem (sec. Haiku, item max_tokens). Risco: resumo com max_tokens 1024 em Haiku medium.
- Fallback: model-migration.md:1014-1024 "default" escala por categoria (cyber -> Opus 4.8); :2049 Opus 5.5 alvos Opus 5 / opus-4-8 (ambos $5/$25, fora de PRECOS); :1444 usage top-level cobre so a tentativa final, usage.iterations e a fonte por tentativa; :1446 ao ecoar, omitir thinking/tool_use ANTES do bloco fallback; bloco {"type":"fallback"} no content. Beta name e "default" conferem; caminho beta do SDK (client.beta.messages, betas=[...]) confere (python README:451).
- Haiku: fallbacks lista -> 400; "default" -> recusa fica (model-migration.md:2372). Plano ja exclui haiku.
- Breaking change 3 (model-migration.md:1636-1660): remover sequencia final (trailing run) de thinking e valido; editar/remover turno antigo mantendo os seguintes invalida. Corte do final do historico e troca da ultima msg do assistente: VALIDOS pelo texto.
- error-codes.md: 429 spend cap tem error.details.error_code "enforced_spend_limit_reached"; nenhum 400 de limite de gasto documentado -> desenho diz 400, docs dizem 429. Nao verificavel o texto do 400.
- python README:14 cliente le ANTHROPIC_API_KEY / ANTHROPIC_AUTH_TOKEN / perfil `ant auth login` do ambiente; :78 ANTHROPIC_BASE_URL; :86 ANTHROPIC_LOG. :53 SDK 1.x sobre httpx2. :57 max_retries=0 desliga. trust_env em 2.8.0: nao verificavel aqui.
- stop_reason (python README:423-431): end_turn, max_tokens, stop_sequence, tool_use, pause_turn, refusal; mais model_context_window_exceeded (model-migration.md:458).
- tool_result com is_error e string: tool-use-concepts.md:163, python tool-use.md:280-287; todos os resultados numa user: tool-use-concepts.md:165.

### Experimentos (Python 3.13.15, scratch em Temp/.../revisao-plano-fatos/)
- e1_http.py: metodo sem do_X -> 501 (send_error, corpo HTML, Connection: close, SEM cabecalhos proprios); vale para OPTIONS/PUT/DELETE/PATCH/HEAD/TRACE/FOO. Server header = "Jarvis " (version_string = server_version + ' ' + sys_version). porta 0 -> server_address[1] real. ThreadingHTTPServer: 2o pedido 0.001 s com o 1o dormindo 2 s. skip_host e request(headers={"Host":...}) funcionam. daemon_threads ja e True por padrao.
- e1b_body.py: resposta sem ler o corpo + keep-alive -> proximo pedido na mesma conexao recebe 414/501 (dessincroniza). Com close_connection + "Connection: close": ok. Corpo de 2 MB nao lido: 2/20 ConnectionAbortedError no cliente. StreamRequestHandler.setup usa settimeout(self.timeout): atributo timeout=60 vale.
- e2_sqlite.py: SQLite 3.53.1; backup existe; secure_delete padrao 0, ON -> 1, nao persiste ao reabrir; fts5 'secure-delete' aceito; com ele + PRAGMA, marcador some (maiuscula e minuscula); controle sem a opcao fts: minusculo continua no arquivo; journal_mode delete, nenhum -journal apos commit; check_same_thread=False serve outra thread.
- e3_paths.py: CreateJunction ok sem admin; resolve(strict) via juncao -> alvo; PROGRA~1 -> "C:\Program Files"; prefixo \?\ e MANTIDO por resolve; "C:name" resolve contra o cwd; "x.txt." e "x.txt " resolvem para "x.txt" (normaliza!). scandir juncao: is_symlink False, is_junction True, is_dir(follow_symlinks=False) True, stat(nofollow) S_ISDIR True, S_ISLNK False, atributo REPARSE True, tag 0xa0000003. os.symlink permitido nesta maquina.
- e4_win32.py: todas as chamadas funcionaram sem admin. 248 hwnds, 2 candidatas, 3 ocultas (cloaked); 393 processos, OpenProcess(0x1000) ok em 265 (127 erro 5, 1 erro 87); com o direito limitado QueryFullProcessImageNameW, K32GetProcessMemoryInfo e GetProcessTimes ok 265/265. 2 monitores, 1 principal. GetSystemDirectoryW = C:\WINDOWS\system32. CreateFileW(dir, BACKUP_SEMANTICS) + GetFinalPathNameByHandleW -> \?\..., em juncao devolve o alvo. SetProcessDpiAwarenessContext(-4) True (so neste processo).
- e5: DETACHED_PROCESS 0x8, CREATE_NEW_PROCESS_GROUP 0x200, getpass.getpass, import tkinter 8.6: ok.

### Achados em formacao
- http: 405 nao sai sozinho; erros de send_error sem cabecalhos; corpo nao lido exige fechar conexao.
- historico: caminhos de termino deixam user por ultimo ou tool_use sem tool_result (erro interno) -> streaming.md:76 diz que historico sem tool_result e rejeitado; error-codes.md:27 lista alternancia.
- fallback: custo (usage.iterations, precos opus-5/opus-4-8) e eco/execucao de tool_use antes do bloco fallback.
- resumo Haiku 1024 tokens com thinking medio; diga-oi plausivel.
- ambiente: SDK le ANTHROPIC_AUTH_TOKEN, perfil, ANTHROPIC_LOG; plano so trata base_url/proxy.
- limite de gasto: docs so documentam 429 enforced_spend_limit_reached.
- listar: juncao precisa de is_junction.
- Haiku acima de 100K tokens (menor).
- docs nao dizem se turnos user consecutivos sao aceitos (error-codes.md:27 lista "not alternating" como 400); nao ha doc sobre tools=[]; plano omite (seguro).
- pior caso "1 token/byte": thinking anterior preservado no contexto (prompt-caching.md:240) chega como assinatura; cobranca como entrada nao documentada -> nao verificavel.

## Estado final
- [x] leitura do plano  - [x] experimentos Python  - [x] docs Anthropic
- Resultado entregue via StructuredOutput (achados B1..B11).
