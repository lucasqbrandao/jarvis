# Revisao do plano Jarvis v1 - lente do construtor

Notas de trabalho (parciais, vao sendo escritas durante a leitura).

## Estado
- Plano lido inteiro (1703 linhas). Desenho: falta conferir secao 15 e precos.
- Script de conta: scratchpad/revisao-plano-construtor/c1.py

## Conferido e OK (contas)
- Task 5: 0.0148, 0.005, 0.048, 0.22384, teto_da_tarefa (0.0148+0.49>0.5; +0.48 passa), reserva pendente 0.6>0.5, dia 2.9+0.2>3.
- Task 8: custo Uso(100,20) opus = 0.0008; 20/11/2026 e sexta-feira (weekday 4).
- Task 12: calcular lado_a_lado M1/M2, uma_por_monitor, maximizar: todos batem.
- Task 2: cada caso de CASOS casa com o padrao listado (contagens de caracteres conferidas).
- Task 11: casos 01-16 coerentes com a ordem do resolver_dentro.
- Task 13: estado() tem 13 chaves.

## Achados (rascunho)
- A1 (Task 2) regex chave=valor `\S{6,}` casa com "[SEGREDO" (8 nao-espacos) -> mascarar nao e idempotente;
  confirmado: 'senha: [SEGREDO MASCARADO]' -> 'senha: [SEGREDO MASCARADO] MASCARADO]'. test_e_idempotente falha.
- A2 (Task 1) regex de segredo da config casa com o campo `max_tokens` (contem "token") -> qualquer config.json com
  max_tokens e recusada como segredo; config.exemplo.json (padroes) nao carrega; "conferir" (Task 16) reprova.
- A3 (Task 13 x 11/12) test_nada_de_terminal_no_pacote proibe "powershell"/"pwsh" em todo jarvis/, mas apps.py tem
  powershell.exe/pwsh.exe em EXECUTAVEIS_PROIBIDOS (test_validar_app) e pastas.py tem ("powershell","psreadline").
- A4 (Tasks 10/11/12 x 13) esquema e descricao das ferramentas nao fixados: tabela da Task 10 diz esquema `{}`;
  Task 13 exige conferir_esquema (type object + additionalProperties False) e descricao >= 20 chars.
- A5 (Ordem) Task 12 consome jarvis.ferramentas.pastas (Task 11), mas dependencia lista so 6 e 10.
- A6 (Task 13) test_sem_resposta_vira_recusa precisa de relogio manual; montar_sessao nao recebe relogio.
- A7 (Task 12 x 13) EstadoEnergia nao tem metodo publico de agendar; test_parar_cancela_reinicio_agendado precisa.
- A8 (Task 8) resumo da virada de pagina: plano nao diz que o texto vai para montar_contexto(resumo=...).
- A9 (Task 7) test_adaptador_sem_pacote_avisa depende de o pacote faltar; anthropic ausente hoje (find_spec None),
  mas V2 roda a bateria inteira no .venv com anthropic -> teste quebra e faz chamada de rede com chave "x".
- A10 (Task 16 x 13) conferir precisa de um Portao com as 12 ferramentas; Sessao nao expoe portao e Consumes da 16 nao
  traz Portao/montar; test_conferir_reprova_registro_divergente depende de como montar itera TABELA_V1.
- A11 (Tasks 9/12 x desenho 7) alvo "qualquer" (lembrar/corrigir) e alvo = arranjo (organizar) contrariam "sempre vale
  para uma ferramenta e um alvo fixo".
- A12 (Task 13) evento estado quando reinicio e agendado: sem mecanismo (EstadoEnergia sem aviso).
- A13 (Task 16) Consumes sem Auditoria e custo_usd; ENTREGA pede conteudo do desenho que o implementador nao recebe.
- A14 (Task 9) frase de exportar diz "copiar a pasta dados/" mas copia so 3 arquivos.
- A15 (Task 6) falha ao gravar linha de decisao/resultado: comportamento nao decidido.
- A16 (Task 11 x desenho 7) "qualquer pasta que contenha um lugar negado" nao pode ser liberada: plano nao implementa.

## Conferido sem defeito
- Interfaces Consumes x Produces: Tasks 8, 9, 12, 13, 14, 16 batem em nome/ordem/tipo (Janela, Monitor, Portao, Gasto,
  Memoria, Laco, fabricas, criar_servidor, montar_sessao, cofre).
- Ondas: nenhum arquivo com dois donos na mesma onda.
- Estado final: revisao concluida.
