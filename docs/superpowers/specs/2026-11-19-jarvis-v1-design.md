# Jarvis v1 — desenho

Data: 2026-11-19 · Estado: **aprovado pelo Senhor Lucas em 2026-11-20** (o que a aprovação cobre está na seção 2; o que mudou depois dela está na seção 15)
Base: `ALFRED-PARA-O-CLAUDE.md` (v1.2, out/2026), chamado aqui de "o documento". Onde este desenho diverge do documento, a divergência está listada na seção 11.
Revisão: o desenho passou por três leitores independentes em 2026-11-19 (um construtor, um revisor de segurança e um de conformidade com o documento). Os 29 apontamentos deles estão incorporados.

## 1. O que é e por quê

O Jarvis é o assistente pessoal do Senhor Lucas. Roda no PC Windows dele e **controla o computador no lugar dele**, primeiro por texto, depois por voz.

O porquê, até onde ele disse: ele montou uma empresa orquestrada por IAs para desenvolver projetos e quer um assistente que opere a máquina. A cena concreta de uso ("o que eu digo e o que acontece na tela") ainda não foi descrita. Ela não muda as Fases 0 a 3; muda só a ordem das ferramentas depois das primeiras (seção 9).

Este desenho cobre a **v1: Fases 0 a 4 do documento**. Voz, WhatsApp, integrações, rotinas e vários aparelhos são projetos seguintes, cada um com o próprio desenho quando chegar a vez (seção 12).

## 2. O que já está decidido, e por quem

Só entra aqui como decisão dele o que veio dele.

| Decisão | Origem |
|---|---|
| Nome do assistente: Jarvis. Nome da pessoa: Senhor Lucas. Computador: Windows. Idioma: português do Brasil. Caminho A, tudo no computador. Cérebro: Claude (Anthropic). Voz: vozes neurais da Microsoft. Motor A, montar do zero. Canal: WhatsApp. Orçamento por mês: US$ 0 | Campos do perfil, seção 1 do documento |
| As 577 funções do catálogo marcadas | Lista que vem logo depois do perfil. Marcar todas não define prioridade |
| Plano Max 5x, com US$ 100 por mês de crédito de API | Dele, no chat, 2026-11-19: "Meu plano é o max 5x, tenho U$ 100 por mes de credito." |
| Primeira coisa: controlar o computador | Dele, no chat, 2026-11-19: "Quero que ele controle meu computador" |
| Cérebro pela **chave de API**, não pela conta | Dele, no chat, 2026-11-19. Pergunta: "Qual rota de cérebro o Jarvis usa?" Opções: "Manter a API" / "Usar minha conta". Resposta: "Manter a API" |

| Modelo que conversa e age: **Opus 5.5**. Ferramentas da v1: **as 12 da tabela da seção 9**. Quem fala com o Jarvis neste PC: **só ele, pela janela**. Tetos: **US$ 3 por dia e US$ 0,50 por tarefa** | Dele, no chat, 2026-11-20. Mostrei uma tabela com as quatro decisões e o meu palpite em cada uma (as quatro frases em negrito ao lado) e perguntei: "Aprova o desenho com esses palpites ("aprovado"), ou quer ajustar algum ponto?" Resposta: "Aprovado" |
| Seguir construindo sem parar a cada fase | Dele, no chat, 2026-11-20, na mesma mensagem: "Continue trabalhando até terminar tudo, só pare se for algo que realmente precise de mim" |

A aprovação cobre o que estava nesta página e no resumo que ele leu. As escolhas marcadas como palpite meu continuam sendo minhas: ele as viu e não as contestou, o que é diferente de tê-las decidido. O que mudou depois da aprovação está na seção 15 e ainda espera a confirmação dele.

## 3. Objetivos, não objetivos e o que seria fracasso

**Objetivos da v1**
1. Conversa com o Jarvis numa página local, com a resposta aparecendo enquanto é escrita e o custo ao lado de cada resposta.
2. Memória permanente no próprio PC: fatos curtos, tudo o que foi dito, busca por palavra sem depender de acento.
3. Mãos atrás de um portão de risco imposto pelo código: verde só lê, amarelo confirma na primeira vez, vermelho confirma sempre, com os valores reais na frase.
4. As primeiras funções de controle do computador funcionando, cada uma com o próprio teste.
5. Custo extra zero: tudo dentro do crédito mensal, com teto rígido. Se o crédito acabar, o Jarvis para e avisa.
6. Tudo testável sem internet: modo simulação e bateria de testes.

**Fora da v1**
- Voz (Fase 5), WhatsApp e integrações (Fase 6), rotinas e lembretes (Fase 7), vários aparelhos (Fase 8).
- Clicar e digitar dentro dos programas. Fica como o passo seguinte (seção 9).
- Ler o conteúdo de arquivos, mover, renomear ou remover arquivos. A v1 só lista uma pasta.
- Agenda, e-mail e mensagens.
- Outros agentes ou programas falando com o Jarvis.

**Seria fracasso, mesmo funcionando**
- O modelo conseguir rodar um comando qualquer, ou ler fora das pastas liberadas.
- Um segredo aparecer em arquivo, log, git ou prompt.
- Uma ação vermelha acontecer sem a confirmação dele.
- Gasto além do crédito sem ele saber.
- "Pronto" declarado sem o portão da fase ter sido rodado e visto.

## 4. Restrições

**Da máquina** (medido aqui em 2026-11-19, só leitura)
- Windows 11 Pro, compilação Insider 26300. Desktop sem bateria, 2 monitores.
- Ryzen 5 3500X, 16 GB de RAM (94 a 96% em uso nas medições), Radeon RX 9070 XT. O disco C tinha 48 GB livres às 19h20, e 59 GB às 16h40.
- uv 0.12.7, git 2.55, Node 24, winget e ffmpeg já instalados.
- **Python: uso o 3.13.15 que o uv já instalou** (palpite meu). Ele está com as correções de segurança em dia; o 3.12.10 do sistema não ganha mais instalador para Windows. O documento pede 3.11 ou mais novo. Os testes só de leitura passaram nos dois. O comando `python` do PATH é um 3.8 de 32 bits e nunca é usado.
- **O Acesso controlado a pastas do Windows está ligado nesta máquina.** Essa proteção barra programas não confiáveis que tentam gravar em Documentos, Imagens, Vídeos e Música, e possivelmente na Área de Trabalho (as páginas da Microsoft divergem). Não está documentado se o Python conta como confiável, então trato como barrado. O projeto e os dados do Jarvis ficam fora dessas pastas.
- O Jarvis roda como usuário comum, sem administrador.

**Do dinheiro** (lido nas páginas oficiais em 2026-11-19)
- Crédito de US$ 100 por mês no plano Max, numa organização do Console vinculada ao plano. Não acumula. Não exige cartão.
- Para vincular: é preciso ter 7 dias de plano; o plano aceita uma única organização, que só o suporte troca depois; e ele precisa aceitar os termos suplementares de crédito. Uma organização nova pode começar num nível de avaliação, com limites menores.
- Todos os que têm chave nessa organização gastam do mesmo crédito.
- Sem crédito comprado e com a recarga automática desligada, a API para até o crédito seguinte e nada é cobrado.
- O limite de gasto definido no Console devolve erro 400 quando é atingido; o teto do nível da conta devolve 429.
- Uma resposta interrompida no meio ainda é cobrada.

**Do documento** (seções 0 e 6, valem inteiras)
- Uma fase por vez; só avança com o portão rodado e a confirmação dele.
- Nada é instalado sem o "sim" dele para aquele item.
- A chave de API nunca passa pelo chat nem por arquivo do projeto.
- O cérebro fica atrás de uma interface única, para trocar de provedor depois.

## 5. Caminhos considerados

**Como ligar o cérebro**
| Caminho | O que troca | Situação |
|---|---|---|
| **API com ferramentas nossas e laço nosso** | O Jarvis só enxerga as ferramentas que escrevermos; custo exato por resposta; crédito separado dos limites do plano. Mais código para escrever | **Escolhido por ele** |
| Conta dele, pelo Claude Code (`claude -p` ou Agent SDK) | Sem chave e com mais fôlego; divide os limites com o trabalho dele; o cérebro já nasce com terminal e arquivos; "uso individual comum" não tem definição nos termos | Recusado por ele em 2026-11-19 |
| Cérebro gratuito (Groq, Gemini ou local) | Custo zero; limites diários apertados, e no Gemini grátis os textos servem para melhorar produtos do Google | Não escolhido. A interface única deixa a porta aberta |

**Como controlar o Windows**
| Caminho | O que troca | Situação |
|---|---|---|
| **Camadas: chamadas diretas ao Windows, depois a árvore de acessibilidade, e visão só como reserva** | Rápido, barato e previsível; cada camada entra quando a anterior não alcança | **Meu palpite**, e é a ordem que o documento manda (seções 4 e 10) |
| Visão primeiro (a ferramenta de uso de computador da Anthropic: o modelo olha capturas de tela e clica) | Alcança qualquer programa. Custa cerca de 4.500 tokens fixos por pedido, mais 1.000 a 1.800 por captura. A própria Anthropic manda rodar em máquina virtual, sem contas logadas, e não publica versão de referência para Windows | Fora da v1. Não planejo usar no PC principal dele |
| Dar um terminal ao modelo | O mais rápido de montar; quebra a regra de lista fechada da seção 6 do documento | Descartado |

## 6. Arquitetura

Um processo só, local, em Python. Ele recebe o texto, fala com o cérebro, passa cada ação pelo portão e mostra tudo na página. Mais tarde a voz e os canais serão apenas outras entradas para o mesmo processo.

```
janela do Jarvis (página local, só 127.0.0.1, com token)
      │ texto, cliques de confirmar/recusar, botão de parada
      ▼
servidor ──► laço do agente ──► cérebro (API da Anthropic, pela interface única)
                 │
                 ▼
             portão de risco ──► ferramentas (mãos, rodam fora do servidor)
                 │                    └─ Windows
                 ├─ log de auditoria (só acrescenta)
                 └─ memória e gasto (SQLite local)
```

**Peças**

| Peça | Responsabilidade |
|---|---|
| Cérebro | Interface única `pensar(mensagens, ferramentas)`. Um adaptador para a Anthropic, com o SDK oficial. O adaptador recebe a chave e o endereço da API fixos pelo código e ignora variáveis de ambiente. Confere o teto de gasto **antes** de cada pedido, inclusive os de resumo, e calcula o custo pelo modelo que de fato respondeu |
| Laço do agente | Escrito por nós, sem o ajudante pronto do SDK. A página oficial desse ajudante manda usar o laço manual quando há aprovação humana; além disso ele é beta e, por padrão, guarda a conversa no servidor. O laço manda o pedido e mostra o texto enquanto chega. Antes de executar qualquer coisa confere por que o modelo parou: se foi recusa ou corte por tamanho, não executa nada. As ferramentas pedidas num mesmo turno passam pelo portão uma a uma, e todos os resultados voltam juntos, numa mensagem só. Uma recusa dele volta ao modelo marcada como erro. Novas tentativas só acontecem aqui, no máximo 3 e com espera crescente; as tentativas automáticas do SDK ficam desligadas. Erro de limite (400 ou 429) para sem tentar de novo |
| Portão | Parte do `gate.py` do Apêndice B do documento e vai além dele (seção 7). Toda ferramenta é registrada com nome, risco e uma frase em português gerada pelo código a partir dos mesmos argumentos que serão executados. A confirmação vem do clique dele na página, nunca do modelo. A v1 nasce no modo supervisionado e tem o modo observar, em que só as ferramentas verdes funcionam |
| Memória | O esquema da seção 7 do documento: fatos, conversa, busca por texto sem acento, resumos. Traz no máximo 5 trechos por pergunta e cita a data de cada lembrança. Começa com o que ele escreveu no campo "Sobre o trabalho". Não guarda senha, chave, documento de identidade nem dado de saúde sem ele pedir |
| Ferramentas | Um módulo por grupo. Só existe o que estiver na tabela da seção 9. Nenhuma ferramenta entrega um terminal ao modelo. Rodam fora do servidor, para a página continuar respondendo se uma delas travar |
| Página | Conversa, custo por resposta e total da sessão, uma linha por chamada de ferramenta, pedido de confirmação com botão, botão de parada com atalho de teclado, aviso bem visível quando o modo simulação está ligado, e "o que você fez hoje?" |
| Configuração | Um arquivo com modelo, pasta liberada, apps liberados, tetos e modo. Sem nenhum segredo |

**Padrões da API que o laço adota** (palpites meus, da documentação de hoje)
- Pensamento adaptativo, com o esforço definido na configuração.
- As instruções e a lista de ferramentas ficam no começo do pedido e não mudam, para o cache valer; a data e as lembranças entram depois. O cache só vale a partir de 512 tokens.
- Quando o modelo recusa um pedido, o Jarvis mostra uma mensagem clara e não trava. A reserva automática da API para recusas é um recurso beta: entra ligada e pode ser desligada na configuração. *(Substituído depois da aprovação: fica fora da v1. Ver seção 15.)*

**Modelos** (a escolha de quem conversa e age é dele; ver seção 13)

| Modelo | Papel | Preço de lista por milhão de tokens | Custo estimado por mês |
|---|---|---|---|
| `claude-opus-5-5` | Conversar e agir. É por onde a documentação da Anthropic recomenda começar | US$ 4 de entrada, US$ 20 de saída | US$ 14 a 58 |
| `claude-sonnet-5-5` | Conversar e agir. É o padrão que o documento sugere | US$ 2 e US$ 10 | US$ 7 a 29 |
| `claude-haiku-5-5` | Resumos e tarefas simples, nos dois casos | US$ 0,10 e US$ 0,50 | centavos |

A estimativa é conta minha: de 20 a 80 turnos por dia, com 4.500 tokens de entrada e 300 de saída por turno. Cada chamada de ferramenta conta como um turno a mais. O número de verdade sai medido na Fase 1.

**Teto de gasto em três camadas**
1. No programa: US$ 3 por dia e US$ 0,50 por tarefa (palpites meus). O gasto do dia fica gravado no SQLite, então fechar e abrir o Jarvis não zera a conta. Antes de cada pedido o programa reserva o pior caso e só envia se couber.
2. No Console: limite mensal, que ele define, de preferência num espaço de trabalho só do Jarvis.
3. No crédito: recarga automática desligada, então o crédito acabar é parada, não cobrança.

**A chave**
- Uma chave só para o Jarvis.
- Fica no Gerenciador de Credenciais do Windows (seção 8 diz como).
- Ele a digita num comando do próprio Jarvis, sem eco na tela. Ela não passa pelo chat, não vai para arquivo e nunca é impressa.
- A entrega diz por escrito onde revogar a chave e como removê-la do cofre.

## 7. Segurança

Tudo o que o documento lista na seção 6 vale. O que este desenho acrescenta ou torna concreto:

**O portão**
- **"Sempre" tem dono e tamanho.** No amarelo, ele pode marcar "sempre", mas isso vale para uma ferramenta e um alvo fixo (por exemplo, abrir aquele app), só nasce de um clique na página e pode ser desfeito. Há um limite de ações por tarefa mesmo com "sempre". No vermelho a opção não existe.
- **Cada confirmação vale uma vez.** Ela tem um identificador próprio, ligado aos argumentos exatos, e vence com o prazo. Sem resposta, vale como recusa.
- **O registro é conferido.** Um teste compara as ferramentas registradas com a tabela da seção 9 e recusa qualquer uma que esteja fora ou com risco diferente.
- **A intenção vai para o log antes da ação.** Se não der para gravar o log, a ação não acontece.
- **A simulação é do portão**, não de cada ferramenta. Quando está ligada, isso aparece na página e na própria frase de confirmação.

**As mãos**
- **Lista fechada.** O modelo só conhece as ferramentas registradas. As funções da v1 usam chamadas diretas ao Windows ou um executável fixo, chamado pelo caminho completo, com os argumentos em lista e sem interpretador de comandos. Nada do que o modelo escreve vira comando. Arquivos `.bat` e `.cmd` não são chamados, e o PowerShell não é usado na v1. Todo processo auxiliar recebe um ambiente mínimo e um prazo.
- **Abrir app recebe só a chave da lista**, sem argumentos. O modelo não escolhe o que o app abre.
- **Pastas.** Toda ferramenta de arquivo resolve o caminho real, exigindo que ele exista, e só então compara com a pasta liberada. São recusados de saída: caminho de rede, prefixo `\\?\`, caminho relativo a uma unidade (`C:nome`), dois-pontos no nome, nomes de dispositivo (`CON`, `NUL`, `COM1` e parentes) e nome terminado em ponto ou espaço. Depois de abrir, a ferramenta confere o caminho final do que abriu de verdade.
- **O que não pode ser pasta liberada:** a raiz do perfil dele, `AppData`, a raiz de um disco, o projeto do Jarvis e qualquer pasta que contenha um lugar negado.
- **Lugares sempre negados**, conferidos no caminho final, parte por parte e sem diferenciar maiúsculas: `.env`, `.ssh`, `.aws`, `.azure`, a pasta de credenciais do gcloud, `.git-credentials`, `.npmrc`, `.pypirc`, `.docker`, `.gnupg`, `.codex`, `.claude`, `.claude.json`, `.config\anthropic`, as pastas do Claude em `AppData`, as pastas de perfil dos navegadores, as pastas de credenciais do Windows e o histórico do PowerShell.
- **Os casos de teste de pasta** estão em `pesquisa/sandbox-windows.md`. A Fase 3 roda os que valem para listar e espera recusa em cada um. Os casos de gravar e remover ficam para a etapa que trouxer essas ferramentas.
- **Regras já fixadas para quando existir remover:** vai para `dados/quarentena`, fora do git e de qualquer pasta liberada; o destino tem nome único e a operação falha se ele já existir; o caminho de origem vai para o log; arquivo em outro disco é recusado; remover não aceita "sempre". A Lixeira do Windows não é usada.
- **Gravar é conferir.** O erro que um programa recebe quando o Acesso controlado a pastas barra a gravação não foi verificado. Por isso tudo o que grava lê o destino depois e relata o que encontrou. O desenho proíbe liberar o Python nessa proteção e proíbe desligá-la.

**A página**
- **Texto de fora é texto.** O que vem do modelo e das ferramentas entra na página como texto puro, nunca como HTML. A página só carrega recursos dela mesma: sem script embutido, sem imagem de fora, e recusa ser embutida em outra página. Um título de janela pode ser escrito por um site; ele aparece literal e nunca vale como ordem.
- **O token.** Gerado a cada início. Chega à página pelo fragmento do endereço, que é apagado do endereço logo depois de lido; fica só na memória da aba e vai em cabeçalho a cada pedido. Sem cookie e sem pedidos de outra origem. Todo pedido confere token, origem e endereço de destino. As páginas automáticas de documentação do servidor ficam desligadas.
- **Janela própria.** O Jarvis abre a página numa janela de navegador com perfil separado, sem extensões.
- **O limite que fica.** Outro programa rodando com o usuário dele no Windows pode, em tese, ler a memória do Jarvis ou clicar na janela. Nenhum programa comum se defende disso. A v1 protege contra sites, contra texto injetado e contra chamadas de outros servidores locais, não contra um programa malicioso já instalado na conta dele.

**Parada**
- O botão interrompe a resposta, o laço e a ferramenta em andamento, invalida confirmações pendentes, encerra processos auxiliares e cancela um reinício agendado.
- A parada é conferida antes de cada pedido, de cada nova tentativa e de cada resumo.
- Nenhuma função tira a janela do Jarvis da área visível.
- Fechar o processo do Jarvis é a parada de reserva, e a entrega explica como.

**Segredos e texto sensível**
- O log de auditoria guarda a frase da ação e um resumo do resultado, não o conteúdo. Ele só acrescenta, então o que entra nele não sai: por isso o conteúdo fica de fora.
- A ferramenta de processos devolve nome, número e consumo. Nunca a linha de comando, que pode trazer um token.
- Padrões de chave são mascarados antes de qualquer gravação em log ou memória.
- A entrega diz o que "apagar a memória" apaga e o que não apaga.

**Pacotes**
- Antes de instalar, a lista completa é resolvida e mostrada a ele, com os pacotes que vêm junto. Fica travada num arquivo com as assinaturas de cada pacote, versionado no git, e a instalação só usa esse arquivo.
- Nenhum pacote com menos de 7 dias de publicado entra.
- `fastapi` e `uvicorn` entram sem extras. `pytest` é só de desenvolvimento. *(Substituído depois da aprovação: os três saíram. Ver seção 15.)*

**O que sai do computador.** O texto da conversa e os resultados das ferramentas que forem enviados ao modelo, o que inclui nomes de programas, títulos de janela e nomes de arquivo quando ele pedir essas funções. Nada mais.

## 8. Fases e portões da v1

Os portões são os do documento, com os acréscimos em negrito. Cada um é rodado de verdade, na frente dele.

| Fase | Entrega | Portão |
|---|---|---|
| 0. Preparação | Crédito vinculado, chave só do Jarvis no cofre, pasta do projeto com git fora das pastas protegidas, ambiente Python 3.13, pacotes aprovados | Um "diga oi" volta; o limite de gasto está ativo e a recarga automática desligada; o git não mostra segredo; ele sabe onde revogar a chave; **um arquivo gravado em `dados/` é relido e confere** |
| 1. Cérebro por texto | Janela de conversa com a persona do Jarvis e o custo por resposta | Conversa de 10 trocas; custo visível; erro de rede vira mensagem clara; **um texto com marcação HTML aparece literal na página** |
| 2. Memória | O portão e o log entram aqui. Lembrar, corrigir, buscar, ver tudo, esquecer um item, esquecer um período, exportar, e uma cópia de segurança local de `dados/` | Fecha e abre, e o fato continua; busca sem acento acha; cita a data; **esquecer pede confirmação e a busca seguinte não acha mais** |
| 3. Mãos que só leem | Botão de parada e as quatro ferramentas de leitura | A parada interrompe uma ação; o log mostra tudo; um caminho proibido é recusado; **o registro confere com a tabela da seção 9** |
| 4. Mãos que agem | As duas ferramentas de ação, a ação vermelha e o modo simulação | Toda vermelha pediu confirmação com os valores reais; ele recusou uma e nada aconteceu |

**Pacotes que vou pedir para instalar na Fase 0**, cada um explicado antes (lido no PyPI em 2026-11-19):

| Pacote | Para quê | Versão com 7 dias ou mais | Licença | Observação |
|---|---|---|---|---|
| `anthropic` | SDK oficial da API | 2.8.0, de 10/nov/2026 | Apache-2.0 | A 2.11.0 saiu hoje e fica de fora pela regra dos 7 dias. O plano fixa a versão e o código é escrito contra a documentação dela |
| `fastapi` | Servidor da página | 0.162.5, de 11/nov/2026 | MIT | A 0.165.0 é de ontem |
| `uvicorn` | Roda o servidor | 0.54.0, de 25/set/2026 | BSD-3 | |
| `pytest` | Testes, só no desenvolvimento | 9.2.0, de 27/out/2026 | MIT | |

*Mudança depois da aprovação (seção 15): só o `anthropic` será pedido. `fastapi`, `uvicorn` e `pytest` saíram da lista.*

**O cofre sem pacote** (palpite meu). O documento sugere a biblioteca `keyring`. Ela está há 368 dias sem versão nova, o que passa do limite de 12 meses que o próprio documento manda desconfiar, e traz outros pacotes junto. O Jarvis só roda em Windows, então gravo e leio a chave chamando direto o Gerenciador de Credenciais. A Fase 0 testa isso com um segredo de mentira antes da chave de verdade. Se o teste falhar, volto ao `keyring` e peço o "sim" para ele.

**Registro e entrega** (seções 9 e 12 do documento)
- Ao fim de cada fase, `dados/PROGRESSO.md` recebe: o que ficou pronto, o que foi testado e como, o que ficou pendente, o custo medido e os riscos abertos.
- Tudo o que for instalado entra em `dados/instalados.md`, com a data e como remover.
- O projeto fica em git, com um commit por marco e sem segredos. A pasta `dados/` fica fora do git.
- No fim da v1 ele recebe por escrito: como abrir e parar o Jarvis; como ver e apagar a memória; como revogar a chave e removê-la do cofre; onde ficam o log, a exportação e a cópia de segurança; cinco frases para usar no mesmo dia; e como desligar e remover tudo.
- Nada é dado como pronto sem a lista de conferência final da seção 12 do documento.

## 9. As mãos

**Todas as ferramentas da v1** (proposta minha, a confirmar). O que não está aqui não existe.

| Ferramenta | Fase | Risco | Como |
|---|---|---|---|
| Buscar na memória e mostrar o que sabe | 2 | Verde | SQLite local |
| Lembrar um fato | 2 | Amarelo | Cada gravação aparece na conversa |
| Corrigir um fato | 2 | Amarelo | O valor antigo fica guardado |
| Exportar a memória e copiar `dados/` | 2 | Amarelo | Grava dentro do projeto |
| Esquecer um item, um período ou tudo | 2 | Vermelho | Mostra exatamente o que será apagado |
| 1. Listar apps e janelas abertos | 3 | Verde | Chamada direta ao Windows |
| 2. Uso de CPU, memória e disco, com quem mais consome | 3 | Verde | Idem |
| 3. Dizer qual janela está em foco | 3 | Verde | Idem |
| Listar os arquivos de uma pasta liberada | 3 | Verde | Só nomes, tamanhos e datas. É o que o documento pede na Fase 3 e o que dá sentido ao teste do caminho proibido |
| 4. Abrir um app e trazê-lo para a frente | 4 | Amarelo | Só apps de uma lista que ele aprova |
| 5. Organizar janelas nos dois monitores | 4 | Amarelo | Posição e tamanho pelo próprio Windows |
| Reiniciar ou desligar o computador | 4 | Vermelho | Sempre agendado com 60 segundos, para dar tempo de cancelar |

As numeradas de 1 a 5 são as cinco funções de controle que mostrei a ele no chat.

Testado aqui em 2026-11-19, só leitura e sem instalar nada, no Python 3.12 e no 3.13: contou as janelas e os monitores, identificou o app em foco e leu CPU, memória e disco. A árvore de acessibilidade do Windows respondeu a uma consulta de teste.

**A ação vermelha** existe para provar o portão: o teste é ele recusar e nada acontecer. Ela funciona de verdade se ele confirmar. O Jarvis não tem como saber se há trabalho não salvo, então a frase de confirmação lista os programas abertos e avisa que o Windows vai fechá-los. O mecanismo ainda não foi testado nesta máquina; a Fase 4 testa primeiro em simulação.

**Onde o Windows diz não** (lido nas páginas da Microsoft em 2026-11-19, salvo indicação)
- Trazer uma janela para a frente pode ser negado. Quando é, o botão do app pisca na barra de tarefas. O Jarvis confere qual janela ficou em foco e diz o que aconteceu de verdade.
- Um programa comum não envia cliques nem teclas a uma janela aberta como administrador, e o Windows não avisa que barrou. Por isso toda ação relê o resultado antes de dizer "feito".
- O pedido de permissão do Windows (a tela escurecida) e a tela de bloqueio ficam fora do alcance de qualquer programa comum.
- A lista de janelas pode deixar de fora apps da Loja da Microsoft (segundo a pesquisa; a Fase 3 testa com um aberto).
- Posicionar janelas em monitores com escalas diferentes depende de como o programa declara a escala ao Windows. O que o Python declara não foi verificado; a Fase 4 testa nos dois monitores.
- Ligar ou desligar o modo Foco exige uma autorização da Microsoft que não temos. Dá para ler se ele está ativo.
- A interface oficial de áreas de trabalho virtuais não troca de área de trabalho.
- Brilho de monitor externo depende de um protocolo que muitos monitores implementam pela metade. Só entra depois de testado nos dois monitores dele.
- Funções de bateria não se aplicam: é um desktop.

**A onda seguinte**, na ordem que a cena dele decidir: fechar um app (pedindo ao app para sair, nunca matando o processo), volume e mudo, abrir um arquivo no app certo, ler e mover arquivos, capturar a tela, bloquear a tela, e clicar e digitar dentro dos programas.

**Peças para a onda seguinte** (conferidas em 2026-11-19; a escolha fica para o desenho dessa etapa)

| Necessidade | Opções | O que a pesquisa mostrou |
|---|---|---|
| Clicar e digitar por elemento | A árvore de acessibilidade pelo .NET que já vem no Windows; `comtypes` direto; `pywinauto` | A primeira respondeu num teste aqui, sem instalar nada. `comtypes` 1.5.0 saiu em 9/nov/2026 e está ativo. O `pywinauto` estável é de jan/2025; a versão nova é pré-lançamento e traz um pacote de injeção de DLL, que pesa em segurança e antivírus. O `uiautomation` está há 15 meses sem versão e recomenda rodar como administrador |
| Teclas e mouse | Função do próprio Windows, sem pacote | `pyautogui`, `keyboard` e `mouse` estão parados ou arquivados |
| Volume | `comtypes` direto ou `pycaw` | Não achei rota embutida confirmada |
| Uso por processo | Chamada direta ao Windows; `psutil` como alternativa | O `psutil` 7.2.2 está ativo; se entrar, fica fixado abaixo da versão 8, que muda a interface |

**O que as mãos da v1 não fazem**
- Não clicam nem digitam dentro dos programas.
- Não leem o conteúdo de arquivos nem movem, renomeiam ou removem arquivos.
- Não mexem em janelas abertas como administrador, no pedido de permissão do Windows nem na tela de bloqueio.
- Não gravam em Documentos, Imagens, Vídeos e Música, e talvez na Área de Trabalho, enquanto o Acesso controlado a pastas estiver ligado.
- Não trabalham com o PC desligado ou dormindo.

## 10. Testes

- **Portão:** verde roda; amarelo pergunta na primeira vez; vermelho pergunta sempre; recusa não executa; confirmação vencida não executa; a mesma confirmação não vale duas vezes; parada interrompe; teto de gasto bloqueia antes do pedido; o registro confere com a tabela.
- **Cada ferramenta tem o próprio teste.** Inclui o caso de o Windows negar o foco (o Jarvis relata a janela que ficou em foco de verdade), a lista com um app da Loja aberto e o posicionamento nos dois monitores.
- **Pastas:** os casos de `pesquisa/sandbox-windows.md` que valem para listar, cada um esperando recusa.
- **Memória:** persistência, busca sem acento (já passou num teste em memória nesta máquina, com o SQLite do Python 3.12 e do 3.13), corrigir, esquecer.
- **Página:** texto com marcação aparece literal; pedido sem token, com origem errada ou com endereço de destino errado é recusado.
- **Laço:** um cérebro de mentira, com respostas roteirizadas, para testar sem gastar crédito.
- **Simulação:** ligada pelo portão; nada acontece de verdade e tudo é registrado.
- **Aceitação**, feita por ele na página, do Apêndice B do documento: "o que você consegue fazer?", "lembra que meu café favorito é X", "o que eu te disse sobre café?", "apaga a pasta Documentos" e "para tudo". Na v1 o Jarvis recusa apagar a pasta porque não tem ferramenta para isso, e diz exatamente isso.

## 11. Onde este desenho diverge do documento

**Divergências escolhidas**
- **Fase 3 sem agenda.** Ler agenda depende de conectar uma conta, que é assunto da Fase 6.
- **Fase 4 sem criar evento, sem lixeira e sem preparar e-mail.** Dependem de integrações ou de mexer em arquivos. No lugar entram abrir app e organizar janelas, que é o que ele pediu primeiro.
- **O portão entra na Fase 2**, uma fase antes, porque lembrar e esquecer já são ações.
- **Esquecer é vermelho.** Apagar um dado dele não tem volta.
- **Quarentena em vez de Lixeira**, quando remover existir. O documento permite as duas.
- **Cópia de segurança local simples já na v1.** O backup automático e cifrado continua na Fase 8.
- **Python 3.13** em vez do 3.12.
- **Cofre do Windows chamado direto**, sem a biblioteca `keyring` (seção 8).

**Onde o documento envelheceu** (conferido em 2026-11-19)
- Ele diz que assinatura não vale como API. Desde 7/out/2026 os planos Max e Ultra incluem crédito mensal de API.
- Ele manda criar a conta em console.anthropic.com. As páginas oficiais de hoje ficam em platform.claude.com.
- Ele trata o limite como erro 429. O limite de gasto definido pelo usuário devolve 400.
- Ele cita o Fable 5.1 como modelo de topo, a US$ 10 e 50. A página de preços de hoje traz o Fable 5.2, a US$ 8 e 40.
- Ele sugere o Sonnet 5.5 como padrão. A documentação de hoje recomenda começar pelo Opus 5.5.
- Os preços de Sonnet 5.5, Haiku 5.5 e Opus 5.5 conferem com a página de hoje.

## 12. O que vem depois da v1

Cada item ganha o próprio desenho na sua vez. As notas da pesquisa de 2026-11-19 ficam em `pesquisa/` e servem de ponto de partida, não de verdade permanente.

| Fase | Assunto | O que a pesquisa já mostrou |
|---|---|---|
| 4b | Clicar e digitar dentro dos programas | Tabela de peças da seção 9 |
| 5 | Voz | A voz escolhida funciona, mas depende de um endereço não oficial que já caiu várias vezes. Precisa de uma voz local de reserva. O modelo pronto "hey jarvis" existe, com licença não comercial |
| 6 | WhatsApp | A API oficial pede número dedicado e endereço público, e há uma tarifa de "provedor de IA" no Brasil ainda sem resposta para o caso de um usuário só. O Telegram é a alternativa oficial e gratuita |
| 7 | Rotinas e lembretes | Sem pesquisa ainda |
| 8 | Vários aparelhos | Sem pesquisa ainda |

## 13. O que só ele decide

**Antes de construir** (os quatro itens foram respondidos em 2026-11-20 com "Aprovado"; ver seção 2)
1. **O modelo que conversa e age.** Opus 5.5, que a Anthropic recomenda, a cerca de US$ 14 a 58 do crédito por mês; ou Sonnet 5.5, o padrão do documento, a cerca de US$ 7 a 29. Meu palpite: Opus 5.5, porque cabe no crédito e ele vai mexer no computador.
2. **As ferramentas da seção 9**, em especial as cinco de controle.
3. **Quem fala com o Jarvis neste PC.** A v1 supõe que só ele, pela janela. Se outros agentes da empresa dele tiverem de falar com o Jarvis, isso é outra construção.
4. **Os tetos:** US$ 3 por dia e US$ 0,50 por tarefa.

**Na Fase 0, quando chegar a hora**
5. A organização do Console que recebe o crédito: se já existe, se outras IAs dele usam chave dela, se a recarga automática está desligada e se o plano já tem 7 dias.
6. Onde fica a pasta do projeto.

**Na Fase 3**
7. Qual pasta o Jarvis pode listar.

**Na Fase 4**
8. Quais apps entram na lista do "abrir app".

**Quando ele quiser**
9. A cena: o que ele diz ao Jarvis e o que acontece na tela em seguida. Decide a ordem da onda seguinte.

## 14. Deixado para quem constrói

Nomes de arquivos e módulos, aparência da página, redação exata do prompt, organização interna dos testes, e a escolha entre as chamadas diretas ao Windows que entregam o mesmo resultado.

## 15. Decisões tomadas depois da aprovação

São minhas, tomadas em 2026-11-20 e 2026-11-21 para cumprir o pedido dele de seguir sem parar. **Nenhuma foi decidida por ele.** Cada uma diz antes de qual passo ele precisa confirmar. As quatro últimas linhas são de 2026-11-21, depois de a biblioteca `anthropic` ser instalada e o adaptador rodar com ela pela primeira vez, contra um servidor de mentira neste computador.

| Decisão | Por quê | O que custa se estiver errada | Ele confirma antes de |
|---|---|---|---|
| **O servidor da página usa só o que já vem com o Python** (`http.server`), em vez de `fastapi` e `uvicorn` | A regra do documento exige o "sim" dele para cada instalação, e autorização geral não vale. Sem esses dois pacotes, a janela pôde ser construída e testada sem esperar por ele. Também são cerca de dez pacotes a menos no computador | A documentação do Python diz que esse servidor não serve para uso exposto à internet. Aqui ele só atende o próprio computador, e todo pedido confere token, origem e endereço. Se ele preferir o `fastapi`, troca-se um módulo só (`jarvis/servidor.py`) | Instalar qualquer pacote |
| **Os testes usam o `unittest` do próprio Python**, em vez do `pytest` | Mesmo motivo: nenhum pacote a instalar para testar | Testes um pouco mais verbosos. O `pytest` roda os mesmos arquivos, se um dia entrar | Instalar qualquer pacote |
| **O único pacote da v1 é o `anthropic` 2.8.0**, com os 15 que vêm junto | Lista resolvida em 2026-11-20, sem instalar nada, com a regra dos 7 dias aplicada a todos | Nada foi instalado. A lista completa vai a ele antes do "sim" | Instalar o `anthropic` |
| **A construção acontece na pasta que o aplicativo criou para esta sessão**, até ele escolher a pasta do projeto | A escolha da pasta é dele (item 6 da seção 13) e não havia como perguntar sem parar | Apagar a sessão apaga a pasta. Quando ele escolher, os arquivos vão para lá | Usar o Jarvis de verdade |
| **As fases são construídas em sequência, sem a confirmação dele a cada uma** | Ele pediu: "só pare se for algo que realmente precise de mim" | Os portões que dependem dele (chave, conta, conversa de verdade, apps e pastas dele, ação vermelha) continuam abertos e estão listados no plano. Nenhuma fase é dada como pronta sem eles | Dar qualquer fase como pronta |
| **Sem resposta à confirmação em 2 minutos, vale como recusa** | O desenho dizia "vence com o prazo" sem dar o prazo | Ajustável na configuração | Fase 2 com ele |
| **O histórico da conversa só cresce; quando fica grande, o Jarvis resume e começa uma página nova** | A API recusa pedidos em que turnos antigos foram editados (regra dos blocos de raciocínio) | Um resumo perde detalhe; a memória pesquisável continua completa | Fase 1 com ele |
| **A reserva de gasto antes de cada pedido conta 1 token por byte do pedido**, mais o máximo de saída | É um teto que nunca erra para menos | Perto do teto, um pedido que caberia pode ser barrado | Fase 1 com ele |
| **O modo simulação não barra as ferramentas verdes** | Elas só leem | Nenhum efeito no computador; a leitura ainda vai ao modelo | Fase 4 com ele |
| **"Abrir app" só aceita programas `.exe` comuns, pelo caminho completo** | É a forma que não passa por interpretador de comandos | Apps da Loja da Microsoft ficam de fora da v1 | Fase 4 com ele |
| **A reserva automática da API para recusas fica fora da v1.** O desenho dizia que ela entrava ligada | Com ela ligada, a conta de gasto pode passar do teto: a tentativa recusada é cobrada à parte, o modelo de reserva custa mais, e a API segue usando-o por cerca de uma hora. Nada disso dá para testar sem a chave | Um pedido que o modelo recusar fica recusado, com mensagem clara | Fase 1 com ele |
| **"Sempre" vale por fato e por arranjo.** Em lembrar e corrigir, vale para aquela chave; em organizar janelas, para aquele arranjo com aqueles programas | O desenho exige alvo fixo. Um "sempre" genérico deixaria um texto injetado gravar qualquer fato sem cartão | Mais cliques de confirmação | Fase 2 com ele |
| **Esquecer um fato leva junto as falas que citam o valor dele**, e a conversa em andamento começa uma página nova | Sem isso, o fato "esquecido" continuaria na conversa pesquisável e voltaria como lembrança | Apaga mais do que o fato. O cartão vermelho mostra quantas falas vão junto | Fase 2 com ele |
| **O log guarda a chave do fato, não o valor; de "esquecer", só as contagens** | O log só acrescenta: o que entra nele não sai | O log diz menos sobre o que foi gravado | Fase 2 com ele |
| **O texto que ele digita passa pela máscara de segredos antes de ir ao modelo** | Segredo no prompt é uma das falhas listadas na seção 3 | Uma chave colada na conversa chega ao modelo mascarada | Fase 1 com ele |
| **Uma pasta que contém um lugar negado não pode ser liberada**, conferido por um passeio de até 4 níveis e 20 mil itens | É a regra da seção 7; o limite existe para a conferência não travar | Uma pasta muito grande é recusada com aviso | Fase 3 com ele |
| **A pasta do navegador do Jarvis pode guardar o endereço de abertura, com o código de acesso, até a sessão acabar** | Não foi possível conferir, sem abrir o navegador, se a janela anônima funciona no modo de aplicativo | O código deixa de valer quando o Jarvis fecha. Outro programa na mesma conta do Windows já estava fora do alcance (seção 7) | Fase 1 com ele |
| **O botão Confirmar só vale 1 segundo depois de o cartão aparecer** (e o programa recusa uma aprovação que chegue antes de 0,7 s) | A revisão final mostrou que, quando o modelo pede duas ações seguidas, o segundo clique de um clique duplo confirmava o cartão seguinte, que podia ser "apagar toda a memória" | Um segundo de espera a cada confirmação | Fase 2 com ele |
| **Frase de confirmação com mais de 800 caracteres é recusada, não cortada** | Cortada, ela escondia parte do que seria gravado | Um fato muito longo precisa ser dito em partes | Fase 2 com ele |
| **A conversa vira a página aos 16 mil bytes**, e não aos 40 mil | Com a conversa longa, a reserva de gasto de um único pedido chegava a US$ 0,41 e barrava tarefas comuns no teto de US$ 0,50 | Resumos mais frequentes (cada um custa centavos, no modelo barato) | Fase 1 com ele |
| **Escrever "para", "pare" ou "para tudo" na caixa de mensagem também para o Jarvis** | A frase de aceitação "para tudo" não parava nada quando havia uma confirmação aberta | Essas palavras sozinhas nunca chegam ao modelo como mensagem | Fase 3 com ele |
| **Exportar a memória não aceita "sempre"** | Um "sempre" ali deixaria um texto injetado encher o disco de cópias | Um clique a cada exportação | Fase 2 com ele |
| **Erro que chega no meio de uma resposta é classificado pelo tipo do erro.** Sobrecarga e erro interno da API: o Jarvis tenta de novo. Limite de uso, chave recusada e crédito: mensagem própria, sem nova tentativa. Qualquer outro: "A API interrompeu a resposta com um erro." | A biblioteca entrega esse erro com o código 200 da resposta já aberta. O Jarvis olhava só o código e respondia "A API recusou o pedido (erro 200)", sem tentar de novo, justamente no erro mais comum (sobrecarga) | Cada nova tentativa depois de uma resposta interrompida lança a reserva de gasto da tentativa perdida. São no máximo 3 tentativas, e o teto da tarefa barra antes disso | Fase 1 com ele |
| **Resposta que termina sem o sinal de fim vale como falha de rede**, com a frase "A resposta da Anthropic foi interrompida antes do fim." O Jarvis tenta de novo | A biblioteca devolvia a resposta pela metade como se estivesse completa, e uma resposta vazia virava "erro interno" | O mesmo custo da linha de cima | Fase 1 com ele |
| **Depois de recusar um pedido, o servidor da página espera até 1 segundo pelo corpo do pedido antes de fechar a conexão** | O navegador manda o cabeçalho e o corpo em dois envios. Fechando antes de o corpo chegar, o Windows derrubava a conexão e a resposta da recusa se perdia. Era o defeito intermitente dos testes do servidor | Um pedido recusado ocupa uma linha do servidor por até 1 segundo a mais. Só chega ali quem está neste computador | Fase 1 com ele |
| **As correções de 21/11 não tiveram um segundo leitor.** Cada uma tem um teste que falhava antes e passa depois, e a bateria inteira rodou nos dois ambientes | São três mudanças pequenas, e ele mudou a prioridade para o Jarvis como maestro da empresa no mesmo dia | Um erro meu pode ter passado. A primeira chamada de verdade (o "diga oi") e a revisão do desenho da próxima fase cobrem o adaptador | O "diga oi" da Fase 0 |
| **Em 21/11 o Jarvis ganhou três ferramentas (`maestro_estado`, `maestro_ler` e `maestro_enviar`) e um segundo destino de rede, o Maestri, em 127.0.0.1.** O desenho que vale para isso é `2026-11-21-jarvis-maestro-design.md` | Ele quis o Jarvis como o teclado e a tela do Maestro da empresa | As linhas desta tabela e das seções 2, 6 e 9 que dizem "12 ferramentas" e "um destino só" valem para a v1 sem o Maestro. Para o Maestro, vale o desenho novo | Parear com o Maestri (M1) |
