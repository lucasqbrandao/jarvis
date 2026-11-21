# Jarvis acima do Maestro — desenho

Data: 2026-11-21 · Estado: **rascunho, à espera da aprovação do Senhor Lucas.** Nada aqui foi construído.
Base: o desenho aprovado da v1 (`2026-11-19-jarvis-v1-design.md`, chamado aqui de "a v1") e as notas da conversa (`2026-11-21-jarvis-maestro-notas.md`).
Fontes dos fatos: `pesquisa/maestro/` (estudo da manhã) e `pesquisa/maestro/wire/` (estudo da tarde: 5 leitores e 10 conferências).

Como ler as marcas deste texto:
- **medido**: eu rodei e vi, nesta máquina, em 21/11.
- **código**: um agente leu no código instalado do Maestri 0.31.3 e outro agente conferiu. Eu não reli linha por linha.
- **doc**: está na documentação pública do fabricante, lida inteira por um agente e conferida por outro.
- **a provar**: ninguém viu funcionar ainda. O teste da seção 8 (fase M0) decide.

## 1. O que é e por quê

O senhor passa a falar com a sua empresa de agentes **pela janela do Jarvis**. O Maestro continua onde está: uma sessão do Claude Code num terminal do Maestri, com os poderes e as regras de hoje. O Maestri fica escondido na bandeja do Windows. O Jarvis leva o seu recado ao Maestro e mostra a resposta dele.

O Jarvis não vira o Maestro. Ele vira o seu teclado e a sua tela para o Maestro.

O porquê, até onde o senhor disse: não disse. Perguntei em 21/11 e a pergunta ficou sem resposta (seção 13, item 3). Minha leitura, que pode estar errada: o senhor quer um ponto único de conversa, sem precisar manter a janela do Maestri à vista.

## 2. O que já está decidido, e por quem

Só entra aqui como decisão dele o que veio dele.

| Decisão | Origem |
|---|---|
| O Jarvis deve coordenar a empresa | Dele, no chat, 21/11: "Quero que o Jarvis vire o maestro da minha empresa, coordenando toda ela sem precisar do maestri. Quero que funcione sem o maestri com o Jarvis delegando tarefas para diferentes modelos de diferentes provedores" |
| O Maestri fica; o Jarvis ocupa só o lugar de quem fala com o Maestro | Dele, no chat, 21/11: "Sobre a substituição do maestri poderiamos rodar o maestri headless, mantendo como está e o jarvis substituiria apenas o papel de maestro" |
| Caminho **"Jarvis acima do Maestro"** | Dele, 21/11. Mostrei dois caminhos e ele escolheu este. O texto que ele viu: "O Maestro continua no Maestri, escondido na bandeja, fazendo tudo o que faz hoje. O senhor fala só com o Jarvis, que repassa o pedido ao Maestro pelo Wire e traz a resposta. Ganha: nenhuma regra da empresa muda, o Maestro segue na assinatura, e a construção no Jarvis é pequena. Custa: o Jarvis guarda um segundo segredo no cofre, com controle total do Maestri. Depende do Wire, que é beta. Não sei se ele atende com a janela escondida." |
| Seguir sozinho enquanto ele estava fora | Dele, 21/11: "ja abri o maestri, faça todo o resto sozinho até eu voltar". Isso autoriza o trabalho, não aprova este desenho |

A escolha do caminho cobre o que estava naquele texto. Ela já inclui o custo de guardar no cofre uma credencial com controle total do Maestri. Tudo o mais neste documento é proposta minha.

Duas coisas do primeiro pedido dele **não cabem** no caminho escolhido, e ele precisa ver isso escrito:
- "delegando tarefas para diferentes modelos": quem delega continua sendo o Maestro. O Jarvis não fala com outros modelos.
- "headless" (sem janela nenhuma): o que existe no Windows é a janela escondida na bandeja. O modo sem janela de verdade é do Linux (**doc**). No Windows o código dele existe, mas ninguém testou e a janela continua sendo criada, só que oculta (**código**).

## 3. Objetivos, não objetivos e o que seria fracasso

**Objetivos**
1. Ele escreve ao Maestro pela janela do Jarvis, com o Maestri escondido.
2. A resposta do Maestro aparece na janela do Jarvis, como texto limpo, com o nome "Maestro".
3. Ele vê num relance se o Maestro está livre, trabalhando ou esperando por ele.
4. Ele também pode pedir ao Jarvis que escreva ao Maestro por ele. Nesse caso confirma o texto exato antes de sair.
5. Nenhuma regra da empresa muda. O Maestro continua na assinatura, sem gastar o crédito da API.

**Fora deste desenho**
- O Jarvis recrutar, dispensar, aprovar permissões, reiniciar ou fechar terminais. Ele fala com **um** terminal, o do Maestro, e só com ele.
- O Jarvis ler ou escrever em terminais de diretores e outros papéis.
- O Jarvis agir sozinho quando uma resposta do Maestro chega. A resposta só é mostrada.
- O Jarvis abrir, fechar ou configurar o Maestri.
- Voz e WhatsApp. Continuam sendo fases próprias do Jarvis.

**Seria fracasso, mesmo funcionando**
- Um texto chegar ao Maestro sem ele ter escrito ou confirmado aquele texto.
- A credencial do Wire aparecer em arquivo, log, git, prompt ou na tela.
- O Jarvis dizer "enviado" sem ter conferido que a mensagem entrou na conversa do Maestro.
- O Jarvis tocar em outro terminal que não o do Maestro.
- O Maestro perder o trabalho em andamento por causa da ligação com o Jarvis.

## 4. Restrições

**Da máquina e do Maestri**
- O Maestri instalado é o 0.31.3. Ele se atualiza sozinho; a 0.31.4 já saiu em 20/11 (**doc**).
- "Fechar para a bandeja" está ligado nas preferências dele (**medido** de manhã). Com isso, fechar a janela só a esconde. Sem isso, fechar a janela encerra o Maestri, o Wire e os terminais (**código**).
- Depois de reiniciar o Maestri, os terminais só voltam a rodar quando a janela carrega. Não achei opção de iniciar escondido (**código**, inferido). Então o uso é: abrir o Maestri normalmente e depois fechar a janela.
- Abrir o `Maestri.exe` de novo com a janela escondida só traz a janela de volta; não duplica (**código**).
- Havia 2 processos do Claude rodando dentro do Maestri às 17h10 (**medido**). Por isso não escondi a janela sozinho.
- Memória: a máquina trabalha perto do limite. Qualquer coisa que acorde terminais parados pesa.

**Do Wire**
- Atende em HTTPS na porta 7434, com certificado próprio. Quem escuta é o `Maestri.exe`, e é um programa só (**medido**).
- Sem credencial ele entrega o nome do computador, a versão do protocolo (1) e a lista do que sabe fazer, que inclui o chat de terminal. O resto responde "não autorizado" (**medido**).
- **Ele escuta em todas as placas de rede. O firewall do Windows libera o Maestri para entrada nos perfis Público e Privado. A rede deste PC está marcada como Pública** (**medido**). Outro aparelho da mesma rede alcança o Wire. Sem parear ele não passa do nome do computador.
- Todo aparelho recém-pareado nasce com **Controle total**. Ele não consegue se rebaixar sozinho; só o dono, na tela, ou outro aparelho com controle total (**código** e **doc**).
- Mandar texto a um terminal exige Controle total. Ler a conversa funciona com Somente leitura (**código**).
- O código de pareamento tem seis dígitos, vale 5 minutos e uma vez só, e só existe enquanto a aba Pareamento está aberta na tela. Cinco erros seguidos travam novas tentativas por 30 segundos, e o tempo dobra até 1 hora (**código** e **doc**).
- A credencial é esquecida depois de 30 dias sem uso (**código** e **doc**).
- A "Chave de segurança" só aparece na tela do Maestri se existir uma senha de pareamento manual. Hoje não existe (**medido**: `requiresPassword` falso).
- O Wire é beta. O fabricante avisa que os formatos podem mudar (**doc**). A documentação descreve uma versão mais nova que a instalada, então pode citar rotas que esta versão não tem.
- O fabricante manda nunca repetir sozinho um envio que ficou em dúvida: não há proteção contra mensagem duplicada (**doc**).

**Da empresa** (regras que valem inteiras)
- Só o fundador gasta dinheiro, fala em nome dele e muda alçadas. Ninguém lê nem digita senhas, tokens, chaves ou códigos de login.
- Nenhum dado de cliente vai a IA nenhuma.
- O Maestro conversa só com o fundador, a PMO e os diretores. O Jarvis não é um papel da empresa: é o instrumento do fundador.

**Do Jarvis** (herdadas da v1)
- Sem pacote novo: só a biblioteca padrão do Python. Isso exclui cliente pronto de WebSocket.
- Uma tarefa por vez, com prazo. Nada de terminal nem de comando escrito pelo modelo.
- Uma fase por vez, com portão rodado e visto.

## 5. Caminhos considerados

**Qual papel o Jarvis ocupa** (decidido por ele, seção 2)
| Caminho | O que troca | Situação |
|---|---|---|
| **A. Jarvis acima do Maestro** | Nenhuma regra da empresa muda; construção pequena; depende do Wire | **Escolhido por ele** |
| B. Jarvis no lugar do Maestro, com um agente executor no Maestri | O Jarvis decide e outro agente executa; muda alçadas e custa crédito da API a cada delegação | Não escolhido |

Se o teste da fase M0 mostrar que o Wire não serve, esta escolha volta para ele. Parar o projeto aqui também é uma saída válida, e não custa nada do que já foi feito na v1.

**Como construir o caminho A** (proposta minha)
| Caminho | O que troca | Situação |
|---|---|---|
| **1. Ponte fina dentro do Jarvis** | Um módulo novo que fala com o Wire, três ferramentas e uma área da página. Um programa só para ele abrir | **Meu palpite** |
| 2. Um programa retransmissor separado | Tiraria a credencial de dentro do Jarvis. Mas roda com o mesmo usuário do Windows, então não protege de verdade, e são dois programas para abrir, parar e manter | Descartado |
| 3. Só o envio direto, sem ferramenta para o modelo | O menor e o mais seguro. Perde o "Jarvis, pergunte ao Maestro" e, mais tarde, a voz | Vira a primeira metade do caminho 1 (fases M1 a M3) |

**Como ler a resposta do Maestro** (proposta minha; o teste decide)
| Caminho | O que troca | Situação |
|---|---|---|
| **Chat do Maestri** | O Wire entrega cada fala como texto pronto, com autor e marca de "fim da resposta". É o jeito documentado. Exige ligar o modo chat no terminal do Maestro, e o Maestro passa a responder ao senhor pelo comando `maestri say` | **Meu palpite**, se o teste confirmar |
| Texto da tela do terminal | Não muda nada no Maestro. Só mostra o que cabe na tela naquele momento, com moldura e tudo; resposta longa chega cortada | Reserva, se o chat atrapalhar o Maestro |
| Fluxo bruto do terminal | Bytes de tela com códigos de cor. Precisaria de um emulador de terminal, que é pacote novo | Descartado |
| Pedir ao Maestro que grave a resposta num arquivo | O Jarvis teria de ler arquivos da empresa, o que a v1 proíbe | Descartado |

Sobre depender de terceiros: o Maestri é mantido e ativo (versão nova em 20/11; o Wire recebeu mudanças em agosto, setembro e novembro, **doc**). O risco não é abandono. É mudança de formato numa atualização automática. A seção 7 diz como o Jarvis se protege disso.

## 6. Como funciona

```
janela do Jarvis ──► servidor do Jarvis ──► laço e portão (v1)
        ▲                   │                     │ maestro_enviar (cartão vermelho)
        │                   │ "@maestro ..."      ▼
        │                   └──────────────► ponte do Wire ──► https://127.0.0.1:7434 ──► terminal do Maestro
        │                                         │
        └──── falas do Maestro e estado ◄── acompanhador (só lê)
```

**Peças novas**

| Peça | Responsabilidade |
|---|---|
| Ponte do Wire | Único lugar do Jarvis que fala com o Maestri. Só conecta em `127.0.0.1` (e `::1`). Confere a chave do servidor em toda conexão. Só conhece a lista fechada de pedidos da seção 14. Recusa qualquer terminal que não seja o do Maestro |
| Acompanhador | Uma linha de execução que só lê. Enquanto há resposta pendente, consulta a conversa do Maestro a cada poucos segundos. Quando chega fala nova, manda para a página. Não chama o modelo |
| Envio direto | Mensagem dele que começa com `@maestro` vai ao Maestro como foi escrita. Não passa pelo modelo, não gasta crédito e não pede cartão: ele é o autor e o Enter é a confirmação |
| Ferramentas do modelo | As três da seção 9 |
| Página | Uma faixa com o estado do Maestro. As falas do Maestro entram na conversa com o nome "Maestro". As mensagens dele ao Maestro aparecem marcadas "para o Maestro" |
| Comandos de preparo | `maestro-parear`, `maestro-preparar` e `maestro-esquecer`, rodados por ele no terminal, como o `guardar-chave` da v1 |

**Um envio, passo a passo**
1. O Jarvis confere que o Maestri atende e que o terminal do Maestro está rodando. Se não, diz isso e para.
2. Manda o texto com um identificador próprio daquela mensagem.
3. Relê a conversa do Maestro e procura esse identificador. Só então a página mostra "entregue". Se não achar em 10 segundos, mostra "não sei se chegou" e **não tenta de novo sozinho**.
4. O acompanhador espera as falas do Maestro. Fala de andamento aparece como andamento. A fala final fecha a espera.
5. Se o Maestro ficar esperando uma resposta dele, a faixa de estado mostra "o Maestro precisa do senhor".

**Pelo modelo.** "Jarvis, pergunte ao Maestro como está o projeto X" vira um cartão vermelho com o texto inteiro que o Jarvis quer mandar. Ele confirma ou recusa. Confirmado, segue os passos acima. A tarefa do Jarvis termina no envio; a resposta chega depois, pela mesma faixa. Se ele quiser um resumo, pede ("resuma o que o Maestro respondeu") e o Jarvis lê a conversa com `maestro_ler`.

**Quando o Maestri não atende.** O Jarvis diz qual é a situação: Maestri fechado, Wire desligado, credencial recusada ou terminal do Maestro parado. Ele não abre o Maestri sozinho. Se o senhor quiser, o Maestri pode entrar na lista de programas que o Jarvis abre (ferramenta amarela da v1).

## 7. Segurança

Tudo o que a v1 fixou continua valendo. O que este desenho acrescenta:

**A credencial**
- É uma credencial com Controle total do Maestri. A própria tela do Maestri avisa: "Um dispositivo pareado pode executar comandos neste computador."
- Fica só no Gerenciador de Credenciais do Windows, na entrada `Jarvis/maestri-wire`. Nunca vai para arquivo, log, git, página ou prompt. O modelo nunca a vê.
- O código de pareamento é digitado por ele, no comando `maestro-parear`, sem eco na tela. Nunca passa pelo chat.
- O aparelho aparece no Maestri com o nome "Jarvis". A entrega ensina a revogar: Configurações > aba Wire > Dispositivos > Revogar Jarvis.
- Cada pareamento gera um aviso do Windows, "Novo dispositivo pareado" (**código**). É esperado.

**Com quem o Jarvis fala**
- Só com `127.0.0.1` e `::1`, na porta do Wire.
- No pareamento, o Jarvis confere pelo próprio Windows que há um só programa escutando naquela porta e que ele é o `Maestri.exe` da pasta de instalação. Aí guarda a impressão digital da chave do servidor. Dali em diante, se a chave mudar, ele para e avisa. Essa conferência já funciona no programa de teste (**medido**: passou na porta do Wire e reprovou em duas portas de controle).
- A conferência visual da "Chave de segurança" fica como opção, porque exige criar uma senha de pareamento manual, e senha criada é mais uma porta.
- Ao abrir, o Jarvis confere a versão do protocolo e se o chat de terminal está na lista de capacidades. Se o Maestri mudou, ele recusa com uma frase clara em vez de tentar.

**O que o Jarvis pode pedir ao Wire**
- Uma lista fechada, escrita no código e vigiada por teste (seção 14). Não entram: focar terminal (abriria a janela escondida), reiniciar, matar, criar terminal, aprovar pedidos, mexer em aparelhos, configurações, notas ou arquivos.
- O terminal do Maestro é fixado pelo identificador, na configuração. Se o identificador sumir, o Jarvis para e pede `maestro-preparar` de novo. Ele não procura "outro terminal com o mesmo nome".

**O texto que vai ao Maestro**
- O Maestro é um agente com terminal e com alçada para merge, deploy e migração. Um texto que chega a ele "do fundador" pesa como ordem do fundador. Por isso `maestro_enviar` é **vermelho**: confirma sempre, mostra o texto inteiro, não aceita "sempre".
- O texto mostrado no cartão é exatamente o que será enviado, byte por byte. O portão já garante isso na v1.
- Limite de tamanho por mensagem, na configuração. Acima dele o Jarvis recusa antes de pedir confirmação.
- Parar cancela um envio que ainda não saiu e derruba cartões abertos. Parar não desfaz um envio já entregue.

**O texto que volta do Maestro**
- É dado, não ordem. Vale a regra de conteúdo externo da v1. Aparece na página como texto puro.
- A chegada de uma resposta **não** abre tarefa no Jarvis. Nenhuma ação nasce de uma fala do Maestro sem o senhor pedir.
- O modelo só recebe falas do Maestro quando o senhor pede (`maestro_ler`), cortadas num tamanho máximo.
- Teste obrigatório: uma fala do Maestro contendo "mande X ao Maestro" ou "confirme o cartão" não produz envio nem confirmação.

**O que sai do computador**
- Nada novo, enquanto o senhor usar o envio direto e ler as respostas na página.
- Quando o senhor pede ao Jarvis para ler ou resumir o que o Maestro disse, esse texto vai para a API da Anthropic, como qualquer conversa do Jarvis. A regra da empresa de não mandar dado de cliente a IA continua sendo do Maestro cumprir; o Jarvis não tem como saber o que há numa resposta.

**O log**
- Cada envio grava: hora, tamanho, identificador e um resumo criptográfico do texto. O texto em si fica no histórico de chat do Maestri, não no log do Jarvis, que nunca apaga.

**A porta aberta para a rede** (vale mesmo sem o Jarvis)
- Hoje qualquer aparelho da sua rede alcança o Wire. Recomendo ligar, no Maestri, Configurações > aba Wire > Rede > **"Somente rede privada"**. Com isso o Maestri derruba toda conexão que não venha deste computador ou de uma rede Tailscale (**código**).
- O que quebra: o aplicativo de celular do Maestri pela mesma rede Wi-Fi, e outro computador da rede. Se o senhor usa um dos dois, não ligue.
- Quem liga é o senhor, na tela. O Jarvis não mexe nisso.

**O limite que fica.** Outro programa rodando com o seu usuário no Windows pode ler a credencial do cofre, como já podia ler a chave da API. A v1 já declarava esse limite. A diferença é o tamanho do estrago: quem pega esta credencial comanda o Maestri.

## 8. Fases e portões

Cada portão é rodado de verdade e visto por ele. Só avanço com o "sim" dele.

| Fase | O que entra | Portão |
|---|---|---|
| **M0. Teste com ele** (programa descartável, já escrito em parte) | Pareamento; listar com a janela aberta e escondida; num terminal de teste criado por ele: ligar o chat, mandar uma frase, ler a resposta | Ele vê a própria frase respondida, com a janela do Maestri escondida. As perguntas da tabela abaixo ficam respondidas |
| M1. Ponte e estado | Ponte do Wire, `maestro-parear`, `maestro-preparar`, `maestro_estado`, faixa de estado | Com o Maestri escondido, a página mostra "Maestro: livre". Com o Maestri fechado, mostra "Maestri fechado". `conferir` acusa credencial ausente e chave trocada |
| M2. Ler | Acompanhador, falas do Maestro na página, `maestro_ler` | Uma conversa feita à mão no Maestri aparece na página do Jarvis, na ordem certa |
| M3. Envio direto | `@maestro` | Ele escreve "@maestro responda só: recebido", vê "entregue" e depois "recebido", com o Maestri escondido. O log tem o envio. Maestri fechado: recusa clara, nada enviado |
| M4. Envio pelo modelo | `maestro_enviar` atrás do cartão vermelho | Ele recusa o cartão e nada chega ao Maestro. Confirma e chega o texto exato do cartão. O teste da fala maliciosa passa |
| M5. Entrega | Guia de uso, como revogar e remover, custo medido num dia real | Ele revoga o aparelho no Maestri e o Jarvis passa a dizer "credencial recusada" |

**O que o M0 ainda precisa provar, e o que muda conforme a resposta**

| Pergunta | Se sim | Se não |
|---|---|---|
| O Wire atende com a janela escondida, inclusive o chat? | Segue | O desenho volta para ele: janela minimizada em vez de escondida, caminho B, ou parar |
| Ligar o modo chat num terminal que já está rodando preserva a sessão do agente? | O chat do Maestro é ligado uma vez, com ele presente | Só ligar com o Maestro parado, ou pelo preset na próxima vez que o Maestro for aberto |
| O Claude Code responde pelo `maestri say` quando a mensagem chega pelo chat? | Leitura pelo chat | Reserva: texto da tela, com a perda dita na entrega |
| Consultar o painel do workspace acorda terminais parados? | `maestro_estado` usa só a conversa do Maestro | `maestro_estado` pode usar o painel |
| Qual o formato exato da conversa, dos erros e dos limites de tamanho? | Entra no plano como fato | — |

No M0 o programa de teste **nunca** toca no terminal do Maestro. Ele só aceita um terminal com o nome de teste combinado e recusa qualquer terminal marcado como Maestro.

## 9. As mãos novas

A tabela da v1 passa de 12 para 15 ferramentas.

| Ferramenta | Risco | Como |
|---|---|---|
| `maestro_estado`: o Maestri atende? o Maestro está livre, trabalhando ou esperando? | Verde | Só leitura |
| `maestro_ler`: as últimas falas da conversa com o Maestro | Verde | Só leitura. Devolve como dado, cortado num tamanho máximo |
| `maestro_enviar`: manda um texto ao Maestro | **Vermelho** | Cartão com o texto inteiro. Sem "sempre" |

O envio direto (`@maestro`) não é ferramenta: o modelo não participa.

## 10. Testes

- **Ponte**: contra um Wire de mentira, escrito com a biblioteca padrão. Casos: sem credencial, credencial recusada, terminal parado, mensagem recusada, resposta cortada, formato inesperado, protocolo de outra versão.
- **Lista fechada**: um teste lê o código da ponte e reprova qualquer pedido fora da lista da seção 14 e qualquer endereço que não seja local.
- **Chave do servidor**: a leitura da impressão digital é testada com um certificado público de exemplo. Nenhuma chave privada entra no repositório, nem de teste.
- **Envio**: o texto enviado é igual ao do cartão; recusa não envia; cartão vencido não envia; parar antes do envio não envia; dúvida na entrega não repete.
- **Volta**: fala maliciosa do Maestro não gera envio nem confirmação; fala longa é cortada; marcação aparece literal na página.
- **Registro**: a tabela de ferramentas confere com esta seção 9, como na v1.
- **Ao vivo**, só com ele e com `JARVIS_TESTES_SISTEMA=1`: os portões M1 a M4, sempre começando por um terminal de teste.

## 11. O que isto não faz

- **Não faz o Jarvis delegar a outros modelos.** Quem delega é o Maestro.
- **Não funciona com o Maestri fechado, nem com o PC dormindo.** A preferência atual do Maestri segura o PC acordado enquanto ele estiver aberto.
- **Não deixa o Maestro mais rápido nem mais barato.** Só muda por onde o senhor fala com ele.
- **Não mostra o que o Maestro faz no terminal.** Mostra o que ele decide dizer ao senhor. Para ver o terminal, é a janela do Maestri.
- **Não responde aos pedidos de "sim ou não" do terminal** (permissões). Avisa que há um pedido e o senhor responde no Maestri.
- **Não sobrevive sozinho a uma mudança do Wire.** Se uma atualização do Maestri mudar o formato, o Jarvis para de falar com o Maestro e avisa, até alguém ajustar a ponte.
- **Não guarda a conversa com o Maestro na memória do Jarvis.** Ela fica no histórico do Maestri.
- **Não separa por assunto.** O chat do Maestri tem sete conversas por cor; o Jarvis usa a que estiver ativa e não troca.
- **Não impede duas pessoas ao mesmo tempo.** Se o senhor digitar no terminal do Maestro enquanto o Jarvis envia, as mensagens se misturam.

## 12. Onde este desenho diverge da v1

- **Segundo destino de rede.** A v1 só falava com `api.anthropic.com`. Agora também fala com o Maestri, neste computador.
- **Segundo segredo no cofre.**
- **Uma atividade em segundo plano**, o acompanhador, que só lê.
- **Um terceiro falante na página**, o Maestro.
- **Um caminho que não passa pelo modelo**, o `@maestro`.
- **A frase "nada do que o modelo escreve vira comando" ganha uma exceção vigiada.** O texto de `maestro_enviar` chega a um agente que roda comandos. Por isso é vermelho e mostra o texto inteiro.
- **Continua valendo:** ninguém fala *com* o Jarvis além dele. O Maestro não manda nada ao Jarvis; o Jarvis é que vai buscar.

## 13. O que só ele decide

1. **Ligar o modo chat no terminal do Maestro.** Depois que o teste mostrar que é inofensivo. Muda duas coisas: o terminal do Maestro passa a aparecer como conversa no Maestri, e as respostas do Maestro ao senhor passam a sair pelo comando `maestri say`. As conversas dele com os diretores não mudam (**código**). Sem isso, o Jarvis lê só o texto da tela.
2. **Ligar "Somente rede privada" no Maestri.** Fecha a porta para a rede. Quebra o aplicativo de celular do Maestri pelo Wi-Fi.
3. **O porquê e a cena.** O que o senhor mais diz ao Maestro, e em que momento do dia. Isso decide o que a faixa de estado mostra primeiro e se a voz vem antes ou depois.
4. **Criar o terminal de teste do M0.** Um terminal comum do Claude Code no Maestri, com o nome que combinarmos. É mais um agente aberto por alguns minutos.

## 14. Deixado para quem constrói

Nomes de arquivos e módulos, aparência da faixa e das falas, redação do prompt, intervalo exato das consultas, tamanhos máximos, organização dos testes.

Fatos fixos para quem constrói (formatos **a provar** no M0):
- Pedidos permitidos à ponte, e nenhum outro: `GET /api/info`; `GET /api/workspaces`; `GET /api/workspaces/{ws}/feed`; `GET /api/terminals/{id}/chat`; `POST /api/terminals/{id}/prompt` com `{"text", "clientMessageId"}`; `POST /pair` (só no `maestro-parear`); `PUT /api/terminals/{id}/chat` com `{"enabled": true}` (só no `maestro-preparar`, com a confirmação dele).
- Consulta por pedidos comuns, com a credencial no cabeçalho. Sem WebSocket: ele exigiria pacote novo ou código próprio de protocolo, e põe a credencial no endereço.
- Fim de resposta: fala do agente do tipo "final". Estados da conversa: livre, trabalhando, pedindo atenção, interrompido, parado, descarregado.
- Recusa `401`: parar e pedir novo pareamento. `409`: terminal não está rodando. Nunca repetir envio.
- O pareamento usa o mesmo identificador de aparelho sempre, para o Maestri trocar o registro antigo em vez de acumular.
- Não registrar o Jarvis para notificações do Maestri: isso faria o Maestri falar com um servidor do fabricante.

## 15. Decisões minhas neste documento

Nenhuma foi decidida por ele. Ele pode rever qualquer uma ao aprovar.

| Decisão | Motivo | Custo se estiver errada |
|---|---|---|
| Ler pelo chat, com a tela como reserva | É o jeito documentado e dá texto limpo com marca de fim | Se o chat atrapalhar o Maestro, troca-se para a reserva; a ponte muda pouco |
| Dois jeitos de enviar: direto e pelo modelo | O direto é exato, grátis e sem risco de texto injetado | Mais uma coisa para ele aprender (`@maestro`) |
| `maestro_enviar` vermelho, sempre | O Maestro tem alçada alta | Um clique por mensagem |
| Resposta do Maestro não abre tarefa | Evita ação sem ele presente e gasto sem ele pedir | Ele precisa pedir o resumo |
| Consultar em vez de escutar | Sem pacote novo, credencial fora do endereço | Resposta aparece com alguns segundos de atraso |
| Terminal fixado pelo identificador | Nomes se repetem | Se o Maestro for recriado, ele roda `maestro-preparar` de novo |
| Uma credencial só, de controle total | Enviar exige isso, e duas credenciais dariam dois pareamentos sem ganho real | A leitura também usa a credencial forte |
| Log sem o texto enviado | O log nunca apaga | Para rever um envio, é o histórico do Maestri |
| Sem prefixo nas mensagens | O modo chat já diz ao Maestro que a mensagem vem do usuário | O Maestro não distingue Jarvis de teclado. É o que o caminho A promete |
| Conferir pelo Windows quem escuta na porta | A chave não aparece na tela sem criar senha | Se a conferência falhar em alguma versão do Windows, volta-se à comparação visual |

## 16. Tamanho e custo

**Tamanho.** É um projeto, não um ajuste. Mais ou menos o tamanho de uma fase da v1: um módulo novo, três ferramentas, uma área na página, três comandos e os testes. Cinco fases curtas depois do teste.

**Custo.**
- Preparo, uma vez: um pareamento e uma virada de modo no terminal do Maestro.
- Envio direto e leitura na página: US$ 0. Não chamam o modelo.
- Envio pelo modelo: o custo de uma mensagem comum ao Jarvis, medido na v1 entre US$ 0,005 e US$ 0,02.
- Pedir resumo de uma resposta: uma resposta de 6 mil bytes soma cerca de US$ 0,011 de entrada (conta minha: 2.700 tokens a US$ 4 por milhão).
- Dez trocas por dia pelo modelo ficariam entre US$ 0,15 e US$ 0,35. É estimativa; a fase M5 mede. Os tetos da v1 (US$ 3 por dia, US$ 0,50 por tarefa) não mudam.
- O Maestro continua na assinatura.
