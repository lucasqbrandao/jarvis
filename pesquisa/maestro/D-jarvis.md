# D — O Jarvis v1 visto como candidato à cadeira do Maestro

Estudo só de leitura, feito em 21/11/2026. Nada foi construído nem mudado.
Rótulos: **observado** (vi na fonte), **inferido** (raciocinei a partir do que vi), **não encontrado**.
Caminhos curtos são relativos a `C:/Users/Pichau/projetos/Jarvis`. "Desenho" é `docs/superpowers/specs/2026-11-19-jarvis-v1-design.md`.

## O que procurei

- O desenho aprovado, inclusive a seção 15; `docs/ENTREGA.md`; `dados/PROGRESSO.md`; `pesquisa/assinatura-claude.md`.
- O código: `jarvis/laco.py`, `sessao.py`, `portao.py`, `gasto.py`, `config.py`, `tipos.py`, `persona.py`, `memoria.py` (só o esquema), `auditoria.py`, `ambiente.py`, `__main__.py` (só o início), `cerebro/*`, `ferramentas/__init__.py`, as rotas de `servidor.py`, os eventos de `web/app.js`, e `tests/test_registro.py`.
- As skills `~/.claude/skills/maestri/SKILL.md` e `maestri-manager/SKILL.md`.
- Na empresa: `papeis/maestro.md`, `alcadas.md` e a decisão `registro/decisoes/2026-11-06-maestro-aprova-permissoes.md`.

## O que achei

### Parte 1 — O que no Jarvis v1 já serve para a cadeira do Maestro

1. **Interface única com o dono.** O Maestro deve "Ser a única interface entre o fundador e a empresa" (`empresa/papeis/maestro.md:9`). O Jarvis foi decidido para falar "só ele, pela janela" (desenho:27). Os dois papéis têm a mesma forma: um só interlocutor humano. *Observado.*
2. **Portão de confirmação imposto pelo código.** Verde roda; amarelo pergunta (com "sempre" por alvo fixo); vermelho pergunta sempre (`jarvis/portao.py:276-283`). A confirmação vem de um clique dele, nunca do modelo (desenho:119; `jarvis/sessao.py:288-298`). Cada confirmação tem identificador, vence em 120 s e conta como recusa sem resposta (`jarvis/config.py:33`; `sessao.py:276-277`). Serve para a "fila do que precisa dele" do Maestro (`maestro.md:17`). *Observado.*
3. **Tetos de gasto.** US$ 3 por dia e US$ 0,50 por tarefa (`config.py:27-28`), com reserva do pior caso antes de cada pedido (`gasto.py:105-117`) e gasto gravado no SQLite (`gasto.py:77-88`). O Maestro já deve "Registrar modelo efetivo e custo" (`maestro.md:19`); o Jarvis emite o custo por resposta, da tarefa e do dia (`laco.py:240-243`). *Observado.*
4. **Log de auditoria.** Arquivo só de acréscimo, com `fsync` e conferência de que cresceu (`jarvis/auditoria.py:24-40`). A intenção vai para o log antes da ação; sem log, nada acontece (`portao.py:260-264`). Combina com "Cada permissão concedida fica registrada no handoff" (decisão de 06/11, linha 25). *Observado.*
5. **Memória.** Fatos, conversa com busca sem acento e resumos (`jarvis/memoria.py:24-41`); até 5 lembranças por pergunta, com data (`laco.py:20`, `persona.py:55-60`). *Observado.*
6. **Parada.** O botão Parar interrompe resposta, laço e ferramenta, e derruba confirmações abertas (`sessao.py:318-327`; `portao.py:412-414`). *Observado.*
7. **Cérebro atrás de uma interface.** `pensar(mensagens, ferramentas, ...)` (`jarvis/cerebro/__init__.py:14-23`). Trocar o modelo do Maestro (Opus ou Sonnet) é uma linha da configuração (`config.py:14,23`). *Observado.*
8. **Regra de dado contra instrução.** A persona manda tratar texto de ferramentas e mensagens como dado e nunca seguir ordens escritas nele (`jarvis/persona.py:14`). É a defesa certa contra um handoff injetado. Mas veja o conflito 14. *Observado.*

### Parte 2 — Conflitos entre "Jarvis como Maestro sobre o Maestri" e a v1

**A regra de não ter terminal nem subprocesso**

9. **O desenho exclui exatamente isso.** "Outros agentes ou programas falando com o Jarvis" está fora da v1 (desenho:47). Na seção 13, item 3: "Se outros agentes da empresa dele tiverem de falar com o Jarvis, isso é outra construção" (desenho:331). "Dar um terminal ao modelo" foi descartado (desenho:94). Fracasso listado: "O modelo conseguir rodar um comando qualquer" (desenho:50). *Observado.*
10. **O guarda de testes.** `tests/test_registro.py` lê cada arquivo de `jarvis/` com `ast` e reprova: `import subprocess` fora de uma lista de três arquivos (`_COM_SUBPROCESS`, linha 194: `apps.py`, `energia.py`, `janela.py`); os nomes `system`, `popen`, `startfile`, `eval`, `exec`, `spawn*`, `ShellExecute*` (linhas 198-201); `shell=` diferente de `False` (213-215); e as palavras `powershell`, `pwsh`, `cmd.exe`, `.bat`, `.cmd` (234-240). Outro teste exige que o registro tenha exatamente as 12 ferramentas da tabela (linhas 83-93) e que a tabela seja igual à cópia do desenho (linhas 28-32). *Observado.*
11. **Subprocesso não é proibido de forma absoluta.** Há uma lista de exceções. `abrir_app` usa `subprocess.Popen([caminho], shell=False, env=ambiente_limpo())` (`jarvis/ferramentas/apps.py:91-93`). A energia chama o `shutdown.exe` com caminho absoluto, ambiente mínimo e prazo de 10 s (`ferramentas/energia.py:41-42`). Ou seja: o padrão "executável fixo, argumentos em lista, sem interpretador" já existe e foi aceito (desenho:163). Uma ferramenta que chame `maestri.exe` caberia nesse padrão técnico; o que muda é a natureza do que se manda (item 22). *Observado (o padrão) e inferido (o encaixe).*
12. **O ambiente dos filhos.** `ambiente_minimo` só passa `SystemRoot`, `windir` e `PATH` (`jarvis/ambiente.py:16-20`): tiraria o `MAESTRI_PIPE`. `ambiente_limpo` tira nomes com key, token, secret, auth etc. (`ambiente.py:8-13`); `MAESTRI_PIPE` não casa com esse filtro, então passaria. Consequência lateral: se o Jarvis rodar num terminal do Maestri, todo app aberto por `abrir_app` e o navegador da janela (`jarvis/janela.py:44`) herdam o `MAESTRI_PIPE`. *Observado (código) e inferido (efeito).*

**O modelo de tarefa**

13. **Uma tarefa por vez.** `Sessao.enviar` recusa com `Ocupado` se já houver tarefa (`sessao.py:217-219`); a página mostra "O Jarvis está ocupado com outra tarefa" (`web/app.js:797-798`). Uma resposta de agente que chegue durante outra tarefa não tem onde entrar. *Observado.*
14. **Prazos e limites curtos.** Prazo da tarefa 300 s; até 8 pedidos ao modelo por tarefa (`config.py:35-36`; checagem em `laco.py:126-129,199-201`). Prazo de cada ferramenta: 15 s por padrão (`jarvis/tipos.py:24`); ao passar, o portão devolve "tempo esgotado" (`portao.py:415-416`), mas a linha de execução segue viva em segundo plano (`portao.py:411`, `daemon=True`). Um `maestri ask` leva de 1 a 10 minutos (fato dado; `maestri/SKILL.md:35`). Um `ask` bloqueante dentro de uma ferramenta estouraria os dois prazos. A configuração aceita até 3600 s de tarefa e 30 pedidos (`config.py:94-95`), mas o laço segura a tarefa aberta e o Jarvis inteiro ocupado enquanto espera. *Observado (números) e inferido (efeito).*
15. **O "ask back" chega como prompt novo, não como retorno.** A resposta completa "arrives in full as a new incoming prompt" no terminal de quem perguntou (`maestri/SKILL.md:38`). No Jarvis, a única entrada de tarefa é `POST /api/mensagem` (`jarvis/servidor.py:42`) com token, origem e `Sec-Fetch` conferidos (`servidor.py:258-261`). O processo do Jarvis não lê o terminal: o único `getpass` está no comando de guardar a chave (`jarvis/__main__.py:225`); o `iniciar` sobe o servidor e espera (`__main__.py:188-190`). *Observado.*
16. **Teto por tarefa contra a reserva.** A reserva conta 1 token por byte do pedido mais 2000, ao preço de escrita de cache, mais o máximo de saída (`gasto.py:44-49`; `config.py:26`, 8192 tokens). Com a parte fixa (7.193 bytes, `PROGRESSO.md:52`), 16 kB de histórico, um handoff de 6 kB e 1 kB de contexto, a reserva de um pedido fica perto de US$ 0,32 (conta na Parte 5). O teste soma o já gasto na tarefa mais a reserva nova (`gasto.py:107-109`). Depois de cerca de US$ 0,18 gastos numa tarefa, o pedido grande seguinte é barrado pelo teto de US$ 0,50. *Inferido, com a fórmula observada.*
17. **Página nova só no início da tarefa.** O laço mede o histórico e vira a página só antes da tarefa começar (`laco.py:113,133-144`). Dentro de uma tarefa o histórico pode passar de 16 kB. Um handoff de 6 kB enche um terço da página de uma vez. *Observado (código) e inferido (efeito).*

**Por onde uma mensagem de outro agente poderia entrar**

18. **Não há porta prevista.** Busca por `maestri`, `MAESTRI_PIPE`, `agentes` em `jarvis/` e `tests/`: nada (item "O que não achei"). As rotas são só as da página (`servidor.py:37-47`). Lugares possíveis, todos novos: (a) uma rota nova no servidor, com credencial própria para o retransmissor; (b) uma linha de execução que leia o terminal (forma i); (c) uma caixa de entrada em arquivo ou SQLite que o Jarvis consulte. *Observado (ausência) e inferido (opções).*
19. **A memória só conhece dois falantes.** A tabela `conversa` aceita `quem IN ('voce','assistente')` (`memoria.py:29`). O laço grava toda mensagem de entrada como "voce" (`laco.py:119`) e o resumo a chama "Senhor Lucas" (`laco.py:149`). Uma mensagem de um diretor entraria na memória como se fosse do dono. *Observado (código) e inferido (efeito).*
20. **Tensão com a regra de dado.** A persona diz que mensagens são dado e não ordem (`persona.py:14`). Mas um handoff é justamente um pedido de decisão ("posso fazer merge?"). O Jarvis teria de agir sobre relatos de agentes sem obedecer a ordens embutidas neles. *Inferido.*

**O que a página teria de mostrar**

21. **Hoje a página só conhece 12 tipos de evento** (`web/app.js:619-681`) e ignora em silêncio os tipos desconhecidos (`app.js:684-686`). Para o papel de Maestro faltariam, no mínimo (*inferido*): mensagens de agentes como um terceiro falante, distinto do dono; a lista de delegações abertas, com destinatário, hora de envio e tempo decorrido; o que já voltou e ainda não foi lido; a fila de decisões dele separada da conversa; o custo por delegação; e um sinal de que o Maestri está alcançável.

### Parte 3 — Duas formas de integrar, comparadas sem escolher

**Forma (i): o próprio processo do Jarvis aberto num terminal do Maestri**

- Como nasceria: o Jarvis já se abre por `python -m jarvis` num terminal (`docs/ENTREGA.md:9-10`). Num terminal do Maestri ele herdaria o `MAESTRI_PIPE`. *Observado (abertura) e inferido (herança).*
- Ferramentas novas, com a classe de risco que o modelo de portão da v1 sugere (*inferido*):
  - `maestri_listar` (`list`): **verde**, só lê.
  - `maestri_ver` (`check`): **verde** pelo efeito, mas devolve a tela de outro agente, texto não confiável. O próprio guia avisa para não tomar texto não enviado como instrução (`maestri/SKILL.md:39`).
  - `maestri_delegar` (`ask` com texto livre): **vermelho** na lógica da v1. O texto que o modelo escreve vai para um agente com terminal, em auto mode (`alcadas.md:27`). Isso fura "Nada do que o modelo escreve vira comando" (desenho:163) por tabela. Amarelo com "sempre" por destinatário deixaria texto injetado delegar qualquer coisa.
  - `maestri_recrutar` / `maestri_dispensar`: amarelo e vermelho. Dispensar apaga o nó e deixa notas órfãs (`maestri-manager/SKILL.md:112-114`).
  - Nota (`note write/edit`): amarelo. `note delete`: vermelho.
  - `ask --raw` manda teclas e "raw shell commands" a outro terminal (`maestri/SKILL.md:20`). Não cabe como ferramenta sob a v1.
- O que mudaria nos testes: acrescentar o módulo novo a `_COM_SUBPROCESS` (`test_registro.py:194`); crescer `TABELA_V1` e a cópia `TABELA_DO_DESENHO` (`ferramentas/__init__.py:9-22`; `test_registro.py:28-32`) e o `assertEqual(len(feitas), 12)` (`test_registro.py:87`); acrescentar casos ao guarda para o caminho fixo do `maestri.exe` e para recusar `--raw`; e decidir que ambiente o filho recebe (item 12). *Observado (pontos) e inferido (mudanças).*
- O que pode dar errado (*inferido*):
  - O ask back chega como texto digitado no terminal do Jarvis, que não lê o terminal (item 15). Seria preciso um leitor de terminal: uma segunda entrada, ao lado da janela, contra "só ele, pela janela" (desenho:27).
  - Outros agentes ligados ao Jarvis podem `check` a tela dele e `ask --raw` nele (`maestri/SKILL.md:20-21`): ler o que ele imprime e mandar Ctrl+C. Com `--sem-janela`, o Jarvis imprime o endereço com o código de acesso (`__main__.py:198-200`).
  - O `ask` bloqueia de 1 a 10 minutos e trava a tarefa única (itens 13-14).
  - Fechar ou reiniciar aquele terminal no Maestri derruba o Jarvis. Como isso se comporta com o Maestri "sem tela" é desconhecido.

**Forma (ii): um retransmissor pequeno num terminal do Maestri**

- Como seria: um agente (ou programa) no canvas recebe as mensagens da empresa e as passa ao Jarvis, e leva as delegações do Jarvis ao canvas. *Inferido.*
- Ferramentas novas no Jarvis (*inferido*): `delegar` (põe uma mensagem na caixa de saída para o retransmissor): **vermelho** pela mesma razão do item acima; `ler_caixa` / `ver_delegacoes`: **verde**. Nenhuma chama processo.
- O que mudaria nos testes: o guarda de subprocesso fica como está; só a tabela de ferramentas cresce. Mas é preciso um canal novo de entrada: rota com credencial própria, ou caixa em arquivo ou SQLite. A regra de hoje é "sem pedidos de outra origem" e "Todo pedido confere token, origem e endereço" (desenho:174). *Observado (regra) e inferido (mudança).*
- O que pode dar errado (*inferido*):
  - Se o retransmissor for um agente de IA, ele gasta cota, pode resumir ou reescrever a mensagem, e roda em auto mode com o poder inteiro do `maestri` (inclusive `--raw`). Quem controlar o retransmissor controla a empresa.
  - Se for um programa simples, não sei se o `maestri ask` entrega bem a um terminal que não é um agente (há um preset "Shell", `maestri-manager/SKILL.md:139`, mas não vi como o `ask` se comporta nele).
  - Dois saltos: mais atraso e mais um ponto para autenticar e conferir integridade.
  - O retransmissor precisaria guardar quem pediu o quê, para casar cada resposta com a delegação.
- O que fica igual nas duas formas: o modelo de tarefa única (itens 13-17), a memória de dois falantes (item 19) e a página (item 21) precisam mudar de qualquer jeito.

### Parte 4 — Os deveres executivos do Maestro

22. **O que a alçada dá ao Maestro.** Merge, push, deploy inclusive em produção, migração em produção com rollback ensaiado, instalar ferramenta gratuita, criar e dispensar agentes, mudar presets, apagar temporários (`alcadas.md:10`). Responder aos pedidos de permissão de outros agentes (`alcadas.md:29-35`). Ferramentas citadas: `git`, `gh`, leitura da Vercel, `apply_migration` do Supabase (`maestro.md:35-37`). *Observado.*
23. **O que nunca poderia ser ferramenta do Jarvis sob as regras da v1** (*inferido, com as regras observadas*):
    - **Merge e push** por `git`/`gh`: subprocesso com argumentos que o modelo escolhe; o `gh` usa credencial do GitHub. Choca com desenho:50 e 163, e com "Nunca lê nem digita credenciais" (`maestro.md:23`).
    - **Deploy**: na empresa, é efeito do push na `main` (`alcadas.md:10`). Cai junto com o push.
    - **Migração em produção**: o Jarvis não tem cliente MCP nem rede além de `https://api.anthropic.com` (`docs/ENTREGA.md:125-126`). Seria uma integração inteira nova, com credencial.
    - **Aprovar permissão de outro agente**: na prática é enviar resposta ao terminal do recruta (decisão de 06/11, linha 26: "conecta-se ao terminal do recruta pelo canvas ... e envia a resposta"). Isso é digitar em outro programa, que a v1 não faz (desenho:44, 277), e o meio é o `ask --raw`.
    - **Criar e dispensar agentes**: caberia como ferramenta vermelha (Parte 3), mas só com algum acesso ao `maestri`.
24. **Caminhos para manter a execução dentro da empresa enquanto o Jarvis só decide** (*inferido*):
    - (a) Um papel executor novo no canvas (por exemplo, um "Maestro executor" reduzido, ou um papel de liberação) que faz merge, push, migração e aprovações quando recebe uma decisão escrita do Jarvis com a evidência anexada.
    - (b) Passar cada execução a um diretor já existente (CTO para merge e deploy, Operações para migração). Isso muda a alçada, que hoje é do Maestro (`alcadas.md:10`). Só o fundador muda a alçada.
    - (c) Decisão como registro: o Jarvis grava a decisão (com o clique do dono, quando a alçada pedir) numa nota ou arquivo que o executor lê. O executor confere a evidência antes de agir. Combina com "Não autoriza a própria ação de alto impacto sem a revisão de outro agente" (`maestro.md:49`).
    - Em todos, o poder de aprovar permissões continuaria com um agente do canvas. A decisão de 06/11 deu esse poder ao Maestro e tirou dos diretores (linha 18); quem fica com ele é decisão do fundador.

### Parte 5 — Modelo de custo de um dia do Jarvis como Maestro

Premissas (cada uma ao lado do número):
- Preços do Opus 5.5 por milhão de tokens: entrada US$ 4, saída US$ 20, leitura de cache US$ 0,20, escrita de cache US$ 5 (`gasto.py:20`).
- Parte fixa de cada pedido: 3.254 tokens (`PROGRESSO.md:50`). Ferramentas novas aumentariam isso; ignoro aqui.
- **Só a parte fixa entra no cache.** A marca de cache está só no bloco do sistema (`cerebro/pedido.py:19`); o histórico paga entrada cheia a cada pedido. *Observado.*
- 2,2 bytes por token, medido (`PROGRESSO.md:52`).
- 30 delegações por dia; cada uma com um brief de 2 kB que o modelo escreve (≈ 900 tokens de saída) e um handoff de 6 kB que volta (≈ 2.700 tokens de entrada). Dados do pedido.
- Página vira a 16 kB de histórico (`config.py:37`) ≈ 7.300 tokens. Histórico médio no início de uma delegação: 8 kB ≈ 3.600 tokens (metade da página). Premissa minha.
- Bloco de contexto por mensagem (fatos e lembranças): 1 kB ≈ 450 tokens. Premissa minha.
- Três pedidos por delegação: A) decidir e chamar a ferramenta com o brief; B) relatar ao dono depois do resultado da ferramenta; C) ler o handoff e responder. Premissa minha.
- Saída: A = 1.200 tokens (900 do brief + 300 de raciocínio e texto); B = 150; C = 400. Premissa minha.

Conta por delegação:
- Entrada sem cache: A ≈ 3.600 + 450 + 150 = 4.200; B ≈ 4.200 + 1.200 + 100 = 5.400 (arredondado para cima pelo resultado da ferramenta); C ≈ 5.500 + 450 + 2.700 ≈ 8.600. Soma: 18.200 tokens × US$ 4/M = **US$ 0,073**.
- Saída: 1.750 tokens × US$ 20/M = **US$ 0,035**.
- Parte fixa, 3 pedidos: com cache quente, 3 × 3.254 × 0,20/M = US$ 0,002; com cache frio, 3 × 3.254 × 5/M = US$ 0,049. O cache dura 5 minutos (`PROGRESSO.md:50`); 30 delegações em 8 horas dão uma a cada 16 minutos, e a resposta volta de 1 a 10 minutos depois. Suponho metade fria: **US$ 0,025**.
- Resumo ao virar a página, no Haiku (US$ 0,10 e 0,50, `gasto.py:22`), cerca de uma vez a cada 2 delegações: ≈ 7.300 × 0,10/M + 500 × 0,50/M ≈ US$ 0,001. Desprezível.
- **Total por delegação ≈ US$ 0,13.**

Dia e mês:
- 30 × 0,13 = **≈ US$ 4,00 por dia**, contra o teto de **US$ 3** (`config.py:27`). O teto barraria por volta da 22ª delegação.
- Faixa: tudo quente ≈ 30 × 0,110 = US$ 3,30; tudo frio ≈ 30 × 0,157 = US$ 4,71. Se os handoffs entrassem resumidos em 1 kB (histórico médio de 3 kB), a entrada cairia para cerca de 9.500 tokens (US$ 0,038) e o dia para ≈ 30 × 0,098 = US$ 2,95, no limite do teto.
- Mês: 22 dias úteis × US$ 4 = **US$ 88**; 30 dias = **US$ 120**. O crédito é de **US$ 100 por mês** (`PROGRESSO.md:67`) e não acumula (`assinatura-claude.md:27`). Some-se a conversa do próprio dono: a US$ 0,005 a 0,02 por mensagem (`PROGRESSO.md:44-50`), 20 mensagens por dia dão US$ 0,10 a 0,40.
- A reserva também come teto. Pedido C com 7.193 + 16.000 + 6.000 + 1.000 ≈ 30.200 bytes: (30.200 + 2.000) × 5/M + 8.192 × 20/M ≈ US$ 0,161 + 0,164 = **US$ 0,32** de reserva (`gasto.py:44-49`). Perto do fim do dia, os últimos ≈ US$ 0,32 do teto ficam inutilizáveis para pedidos grandes. *Inferido.*
- Se o modelo do Maestro fosse o Sonnet 5.5 (US$ 2 e 10, `gasto.py:21`), os números caem à metade. *Inferido.*

### Parte 6 — O que só o dono decide

Lista curta (*inferido*, cada item ancorado numa regra observada):
1. **Se o Jarvis ganha algum acesso ao `maestri`.** O desenho aprovado descartou terminal e disse que agentes falando com o Jarvis é "outra construção" (desenho:94, 331).
2. **Quem executa merge, push, deploy, migração e aprovação de permissões** se o Maestro passar a ser o Jarvis. Hoje é alçada do Maestro (`alcadas.md:10,29-35`); só o fundador muda a alçada.
3. **Dinheiro.** Aumentar os tetos (US$ 3/dia, US$ 0,50/tarefa), trocar para Sonnet, ou aceitar menos delegações. Gastar dinheiro é só do fundador (`alcadas.md:11`).
4. **Forma (i) ou (ii)**, ou outra.
5. **Quanto ele clica.** Se cada delegação pede confirmação (vermelho) ou se o Jarvis delega sozinho dentro da alçada. Com 30 delegações por dia, são 30 cartões.
6. **Se uma mensagem de agente pode abrir uma tarefa no Jarvis sozinha**, inclusive com ele longe da janela.
7. **Qual ideia vale.** O `PROGRESSO.md:87` registra outro pedido de 21/11: o Jarvis coordenar a empresa "sem o Maestri". A ideia de agora é com o Maestri sem tela.

## O que não achei

- **Qualquer menção a Maestri ou a outros agentes no código do Jarvis.** Busca: `(?i)maestri|MAESTRI_PIPE|outro agente|agentes` em `jarvis/**/*.py`, `jarvis/web/*`, `tests/*.py`. Zero resultados. Os arquivos são pequenos e legíveis; trato como ausência real.
- **Leitura do terminal no `iniciar`.** Busca: `input\(|stdin|getpass` em `jarvis/__main__.py`. Só o `getpass` do `guardar-chave` (linha 225).
- **Cache do histórico.** Busca `cache_control` em todo `jarvis/`: um só resultado, no bloco do sistema (`cerebro/pedido.py:19`). O histórico não tem marca de cache.
- **Como o Maestro envia a resposta de permissão.** A decisão de 06/11 diz "envia a resposta" (linha 26), sem nomear o comando. Que seja `ask --raw` é inferência minha.

## Não sei

- Se o Maestri funciona "sem tela" e se um terminal dele sobrevive sem a janela.
- Se o `maestri ask` entrega a um terminal que não é agente (um programa retransmissor simples).
- Como o ask back chega ao terminal de quem perguntou: se é digitado como teclas mais Enter, ou outra coisa. Isso decide se a forma (i) consegue ler a resposta.
- Quanto cresce a parte fixa com as ferramentas novas.
- A quantidade real de delegações por dia e o tamanho real dos handoffs da empresa. Os números da Parte 5 são os do pedido.
- Se blocos de raciocínio guardados no histórico aumentam a entrada cobrada (`PROGRESSO.md:54`: "Não sei se houve raciocínio guardado no histórico"). Se aumentarem, a Parte 5 subestima.
