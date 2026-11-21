# Jarvis acima do Maestro — desenho

Data: 2026-11-21 · Estado: **revisado, sem aprovação formal.** Em 21/11 o Senhor Lucas dispensou a conversa de aprovação ("Faça sozinho tudo", seção 2). As escolhas deste documento continuam sendo minhas (seção 15) e ele pode rever qualquer uma.
Base: o desenho aprovado da v1 (`2026-11-19-jarvis-v1-design.md`, chamado aqui de "a v1") e as notas da conversa (`2026-11-21-jarvis-maestro-notas.md`).
Fontes dos fatos: `pesquisa/maestro/` (estudo da manhã), `pesquisa/maestro/wire/` (estudo da tarde: 5 leitores e 10 conferências) e `pesquisa/maestro/revisao/`.
Revisão: em 21/11 o desenho passou por cinco leitores independentes (construtor, segurança, conformidade, fatos e programa de teste) e cada achado sério por um segundo leitor. O que mudou está na seção 17.

Como ler as marcas deste texto:
- **medido**: eu rodei e vi, nesta máquina, em 21/11.
- **código**: um agente leu no código instalado do Maestri 0.31.3 (build 165) e outro agente conferiu. Eu não reli linha por linha.
- **doc**: está na documentação pública do fabricante, lida inteira por um agente e conferida por outro.
- **a provar**: ninguém viu funcionar ainda. O teste da seção 8 (fase M0) decide.

## 1. O que é e por quê

O senhor passa a falar com a sua empresa de agentes **pela janela do Jarvis**. O Maestro continua onde está: uma sessão do Claude Code num terminal do Maestri, com os poderes e as regras de hoje. O Maestri fica escondido na bandeja do Windows. O Jarvis leva o seu recado ao Maestro e mostra a resposta dele.

O Jarvis não vira o Maestro. Ele vira o seu teclado e a sua tela para o Maestro.

O porquê, até onde o senhor disse: não disse. Perguntei em 21/11 e a pergunta ficou sem resposta (seção 13, item 5). Minha leitura, que pode estar errada: o senhor quer um ponto único de conversa, sem manter a janela do Maestri à vista.

## 2. O que ele disse, e o que eu li disso

A primeira coluna traz só palavras dele.

| O que ele disse | Quando |
|---|---|
| "Quero que o Jarvis vire o maestro da minha empresa, coordenando toda ela sem precisar do maestri. Quero que funcione sem o maestri com o Jarvis delegando tarefas para diferentes modelos de diferentes provedores" | 21/11, no chat |
| "Sobre a substituição do maestri poderiamos rodar o maestri headless, mantendo como está e o jarvis substituiria apenas o papel de maestro" | 21/11, no chat |
| "Jarvis acima do Maestro" | 21/11. Mostrei dois caminhos, **recomendei este**, e ele o escolheu |
| "ja abri o maestri, faça todo o resto sozinho até eu voltar, e acione o remote control para esta sessão" | 21/11, por volta das 17h |
| "Faça sozinho tudo" | 21/11, 19h08, em resposta a "Pode fazer agora comigo o teste do Wire (uns 10 minutos)?" |

O texto que ele viu ao escolher o caminho: "A. Jarvis acima do Maestro (recomendo). O Maestro continua no Maestri, escondido na bandeja, fazendo tudo o que faz hoje. O senhor fala só com o Jarvis, que repassa o pedido ao Maestro pelo Wire e traz a resposta. Ganha: nenhuma regra da empresa muda, o Maestro segue na assinatura, e a construção no Jarvis é pequena. Custa: o Jarvis guarda um segundo segredo no cofre, com controle total do Maestri. Depende do Wire, que é beta. Não sei se ele atende com a janela escondida."

**Minha leitura, que ele pode corrigir**
- A escolha cobre o que estava naquele texto, inclusive guardar no cofre uma credencial com controle total do Maestri. Ele escolheu seguindo a minha recomendação.
- "Faça sozinho tudo" dispensa a conversa de aprovação e o teste feito a quatro mãos. Não transforma em decisão dele nada do que eu propus aqui.
- A frase daquele texto "nenhuma regra da empresa muda" era minha e estava incompleta. As regras escritas não mudam. Mudam o modo do terminal do Maestro e quem consegue chegar a uma credencial forte (seção 13, itens 1 e 3).

**Quatro coisas dos pedidos dele que não cabem no caminho escolhido**
- "vire o maestro": o Jarvis não vira o Maestro. O Maestro continua existindo e decidindo.
- "sem precisar do maestri": o caminho A só funciona com o Maestri aberto.
- "delegando tarefas para diferentes modelos": quem delega continua sendo o Maestro.
- "headless": no Windows o que existe é a janela escondida na bandeja. O modo sem janela é do Linux (**doc**); aqui o código dele existe, ninguém testou, e a janela continua sendo criada, só que oculta (**código**).

## 3. Objetivos, não objetivos e o que seria fracasso

**Objetivos**
1. Ele escreve ao Maestro pela janela do Jarvis, com o Maestri escondido.
2. A resposta do Maestro aparece na janela do Jarvis, como texto limpo, com o nome "Maestro".
3. Ele vê num relance o estado do Maestro: livre, trabalhando, precisando dele, parado ou sem contato.
4. Ele também pode pedir ao Jarvis que escreva ao Maestro por ele. Nesse caso confirma o texto exato antes de sair.
5. Nenhuma regra escrita da empresa muda. O Maestro continua na assinatura, sem gastar o crédito da API.

**Fora deste desenho**
- O Jarvis recrutar, dispensar, aprovar permissões, interromper, reiniciar ou fechar terminais. Ele fala com **um** terminal, o do Maestro.
- O Jarvis ler ou escrever em terminais de diretores e outros papéis.
- O Jarvis agir sozinho quando uma resposta do Maestro chega. A resposta só é mostrada.
- O Jarvis abrir, fechar ou configurar o Maestri.
- Mandar texto ao Maestro com o modo chat desligado.
- Voz e WhatsApp. Continuam sendo fases próprias. Qualquer canal que não seja o teclado da janela terá de passar pelo cartão vermelho.

**Seria fracasso, mesmo funcionando**
- Um texto chegar ao Maestro sem ele ter escrito ou confirmado **aquele texto, letra por letra**.
- A mesma mensagem chegar duas vezes.
- A credencial do Wire aparecer em arquivo, log, git, prompt ou na tela.
- O Jarvis dizer "entregue" sem ter visto a mensagem na conversa do Maestro, ou dizer "parado" depois de a mensagem ter saído.
- O Jarvis tocar em outro terminal, ou guardar o que está na tela de outro terminal.
- O Maestro perder o trabalho em andamento por causa da ligação com o Jarvis.

## 4. Restrições

**Da máquina e do Maestri**
- O Maestri instalado é o 0.31.3. Ele se atualiza sozinho, com instalador silencioso; a 0.31.4 saiu em 20/11 (**doc**). Uma atualização ou uma queda encerra os terminais; a retomada das sessões é "melhor esforço" (**código**).
- "Fechar para a bandeja" está ligado (**medido**). Com isso, fechar a janela só a esconde. Sem isso, fechar a janela encerra o Maestri, o Wire e os terminais (**código**).
- **Com a janela escondida o Wire continuou respondendo igual, e os dois agentes do Claude dentro do Maestri seguiram rodando** (**medido** às 19h10, sem credencial). Com credencial e pelo chat ainda é **a provar**.
- Depois de reiniciar o Maestri, os terminais só voltam a rodar quando a janela carrega, e não achei opção de iniciar escondido (**código**, inferido). O uso é: abrir o Maestri normalmente e depois fechar a janela.
- Abrir o `Maestri.exe` de novo com a janela escondida traz a janela de volta, sem duplicar (**medido**).
- Memória: a máquina trabalha perto do limite (1,3 GB livres às 19h). Qualquer coisa que acorde terminais parados pesa.
- Três presets da empresa nascem com o modo Maestro ligado: Maestro, Diretor e Tech lead (**medido** de manhã). A marca "é Maestro" do Maestri não distingue o Maestro de um diretor.

**Do Wire**
- Atende em HTTPS na porta 7434, com certificado próprio. Quem escuta é o `Maestri.exe`, e é um programa só (**medido**).
- Sem credencial ele entrega o nome do computador, a versão do protocolo (1) e a lista do que sabe fazer, que inclui o chat de terminal. O resto responde "não autorizado" (**medido**).
- **Ele escuta em todas as placas de rede. O firewall do Windows libera o Maestri para entrada nos perfis Público e Privado. A rede deste PC está marcada como Pública** (**medido**). Outro aparelho da mesma rede alcança o Wire. Sem parear ele não passa do nome do computador.
- Todo aparelho recém-pareado nasce com **Controle total**. Pela rota comum ele não se rebaixa sozinho (**código** e **doc**). Um aparelho pode revogar a si mesmo (**código**).
- Mandar texto a um terminal exige Controle total. Ler a conversa funciona com Somente leitura (**código**).
- O envio tem dois destinos, conforme o terminal: com o **modo chat** ligado, o texto entra na conversa, ganha um cabeçalho do Maestri e é entregue ao agente; com o modo chat desligado, o texto é colado direto no terminal, sem registro e sem confirmação de entrega (**código**). Os bytes exatos que chegam ao terminal são decididos por uma parte do Maestri que ninguém leu.
- No modo chat a resposta do agente é o que ele manda pelo comando `maestri say`. "A saída do terminal nunca é convertida em mensagens" (**doc**).
- O painel de um workspace traz, de cada terminal, as linhas visíveis da tela (**código**). Pedir o painel é receber a tela de todos os agentes da empresa.
- O código de pareamento tem seis dígitos, vale 5 minutos e uma vez só, e só existe enquanto a aba Pareamento está aberta. Depois de cinco erros da mesma origem, novas tentativas esperam 30 segundos, e a espera dobra até 1 hora (**código** e **doc**).
- A credencial é esquecida depois de 30 dias sem uso. Com o Jarvis consultando todo dia, ela não vence nunca (**código**).
- A "Chave de segurança" só aparece na tela do Maestri se existir uma senha de pareamento manual. Hoje não existe (**medido**).
- O Wire é beta, e o fabricante avisa que os formatos podem mudar (**doc**). A documentação descreve uma versão mais nova que a instalada.
- O fabricante manda nunca repetir sozinho um envio que ficou em dúvida: não há proteção contra mensagem duplicada (**doc**).
- Não sei se o plano gratuito do Maestri limita o chat ou o envio. Um workspace trancado por licença recusa pedidos (**código**).

**Do Jarvis v1** (lido no código pela revisão)
- O cartão de confirmação mostra o texto **limpo e mascarado**, com quebra de linha trocada por espaço, e recusa frase acima de 800 caracteres. A ferramenta executa com o texto **original**. O portão garante os mesmos argumentos, não as mesmas letras.
- Apertar Parar, ou estourar o prazo de uma ferramenta (15 segundos por padrão), devolve "parado" na hora, mas a ferramenta que já começou segue em segundo plano.
- A máscara de segredos não reconhece a credencial do Wire, que são 64 caracteres hexadecimais soltos.
- Toda resposta final do Jarvis é gravada na memória, e o resultado de uma ferramenta fica no histórico da conversa até a página virar.
- Sem pacote novo: só a biblioteca padrão do Python. Isso exclui cliente pronto de WebSocket.
- Uma tarefa por vez, com prazo. Nada de terminal nem de comando escrito pelo modelo.

**Da empresa** (regras que valem inteiras)
- Só o fundador gasta dinheiro, fala em nome dele e muda alçadas. Ninguém lê nem digita senhas, tokens, chaves ou códigos de login.
- Nenhum dado de cliente vai a IA nenhuma.
- O Maestro conversa só com o fundador, a PMO e os diretores.
- Os agentes da empresa rodam com o mesmo usuário do Windows que o Jarvis, e têm terminal.

## 5. Caminhos considerados

**Qual papel o Jarvis ocupa** (escolhido por ele, por recomendação minha)
| Caminho | O que troca | Situação |
|---|---|---|
| **A. Jarvis acima do Maestro** | Regras da empresa ficam; construção pequena; depende do Wire e do modo chat | **Escolhido por ele** |
| B. Jarvis no lugar do Maestro, com um agente executor no Maestri | O Jarvis decide e outro agente executa; muda alçadas e custa crédito da API a cada delegação | Não escolhido |

Se o teste da fase M0 mostrar que o Wire ou o chat não servem, esta escolha volta para ele. Parar o projeto aqui também é uma saída válida, e não custa nada do que já foi feito na v1.

**Como construir o caminho A** (proposta minha)
| Caminho | O que troca | Situação |
|---|---|---|
| **1. Ponte fina dentro do Jarvis** | Um módulo novo que fala com o Wire, três ferramentas e uma área da página. Um programa só para ele abrir | **Meu palpite** |
| 2. Um programa retransmissor separado | Tiraria a credencial de dentro do Jarvis. Mas roda com o mesmo usuário do Windows, então não protege de verdade, e são dois programas para abrir, parar e manter | Descartado |
| 3. Só o envio direto, sem ferramenta para o modelo | O menor e o mais seguro. Perde o "Jarvis, pergunte ao Maestro" | Vira a primeira metade do caminho 1 |

**Como ler a resposta do Maestro** (proposta minha; o teste decide)
| Caminho | O que troca | Situação |
|---|---|---|
| **Chat do Maestri** | Cada fala chega como texto pronto, com autor e marca de fim. É o jeito documentado. Exige ligar o modo chat no terminal do Maestro | **Meu palpite**, se o teste confirmar |
| Texto da tela do terminal | Não muda o Maestro. Mas só dá para ler: sem chat o envio vira texto colado no terminal, sem prova de entrega. E a tela vem junto com a de todos os outros agentes | Fora. Se o chat não servir, o projeto volta para ele; a tela seria outro desenho, só de leitura |
| Fluxo bruto do terminal | Bytes de tela com códigos de cor. Precisaria de um emulador de terminal, que é pacote novo | Descartado |
| Pedir ao Maestro que grave a resposta num arquivo | O Jarvis teria de ler arquivos da empresa, o que a v1 proíbe | Descartado |

Sobre depender de terceiros: o Maestri é mantido e ativo (versão nova em 20/11; o Wire recebeu mudanças em agosto, setembro e novembro, **doc**). O risco não é abandono. É mudança de formato numa atualização automática. A seção 7 diz como o Jarvis se protege.

## 6. Como funciona

```
janela do Jarvis ──► servidor do Jarvis ──► laço e portão (v1)
        ▲                   │                     │ maestro_enviar (cartão vermelho)
        │                   │ "@maestro ..."      ▼
        │                   └──────────────► crivo ──► ponte do Wire ──► https://127.0.0.1:7434 ──► terminal do Maestro
        │                                                  │
        └──────── falas do Maestro e estado ◄── acompanhador (só lê)
```

**Peças novas**

| Peça | Responsabilidade |
|---|---|
| Ponte do Wire | Único lugar do Jarvis que fala com o Maestri. Só conecta em `127.0.0.1` e `::1`. Confere a chave do servidor em toda conexão. Só conhece a lista fechada de pedidos da seção 14. No dia a dia só pede a **conversa do terminal do Maestro**. De qualquer resposta, guarda só os campos de que precisa e joga o resto fora na hora |
| Crivo | Uma função só, usada pelos dois jeitos de enviar. **Recusa, nunca conserta.** Recusa texto com caractere de controle ou invisível, texto que a máscara de segredos mudaria, texto vazio e texto acima do limite. Pelo modelo, recusa também quebra de linha |
| Acompanhador | Uma linha de execução que só lê, com a credencial e o caminho de leitura. Roda enquanto o Jarvis estiver aberto e a ponte configurada. Consulta a conversa do Maestro a cada poucos segundos quando há resposta pendente ou o Maestro trabalha, e a cada 30 a 60 segundos no resto. Espaça as consultas quando há erro. Não chama o modelo |
| Envio direto | Mensagem dele que começa com `@maestro` |
| Ferramentas do modelo | As três da seção 9 |
| Página | Uma faixa com o estado do Maestro. As falas do Maestro entram na conversa com o nome "Maestro". As mensagens dele ao Maestro aparecem marcadas "para o Maestro" |
| Comandos de preparo | `maestro-parear`, `maestro-preparar` e `maestro-esquecer`, rodados por ele no terminal, como o `guardar-chave` da v1 |

**O envio direto.** Vale quando a mensagem começa com `@maestro` seguido de espaço ou dois-pontos, sem diferenciar maiúsculas. O que vem depois vai ao Maestro como foi escrito, se passar no crivo. Essa mensagem não vai ao modelo, não entra na memória nem no histórico do Jarvis, e não gasta crédito. Não pede cartão: ele é o autor e o Enter é a confirmação. Aceita quebra de linha. Só vale para o teclado da janela.

**Pelo modelo.** "Jarvis, pergunte ao Maestro como está o projeto X" vira um cartão vermelho com o texto inteiro. O código põe na frente do texto a marca fixa `[Escrito pelo Jarvis, confirmado pelo fundador]`, e o cartão a mostra. A tarefa do Jarvis termina no envio; a resposta chega depois, pela conversa. Se ele quiser um resumo, pede, e o Jarvis lê a conversa com `maestro_ler`.

**Um envio, passo a passo** (igual nos dois jeitos)
1. O texto passa no crivo. Se não passa, o Jarvis diz o motivo e nada sai.
2. O Jarvis confere, nesta ordem: o Maestri atende e a chave confere; o modo chat do terminal do Maestro está **ligado**; o Maestro está **livre**; não há envio anterior em dúvida. Faltando qualquer um, recusa com a frase certa.
3. Grava a intenção no log (tamanho e identificador, sem o texto). Se o log não gravar, não envia.
4. Olha se ele apertou Parar. Se sim, não envia. **Depois deste ponto o resultado só pode ser "entregue" ou "não sei se chegou"**, nunca "parado".
5. Manda uma vez, com um identificador novo e único.
6. Relê a conversa do Maestro e procura esse identificador. Achou: "entregue". Não achou em 10 segundos: "não sei se chegou". **Não tenta de novo.** O próximo envio fica travado até uma leitura da conversa resolver a dúvida.
7. O acompanhador mostra as falas do Maestro. A fala final fecha a espera.

Só um envio por vez. Com um cartão de `maestro_enviar` aberto ou outro envio em andamento, o `@maestro` é recusado, e vice-versa.

**Os estados do Maestro**

| Na faixa | Quando |
|---|---|
| livre | A conversa diz que o agente está parado esperando |
| trabalhando | A conversa diz que o agente trabalha. A faixa acrescenta: "para interromper, abra o Maestri e aperte Esc" |
| precisa do senhor | O Maestro pediu atenção ou espera uma resposta de sim ou não |
| parado | Terminal interrompido, encerrado ou descarregado |
| sem contato | Maestri fechado, Wire desligado, credencial recusada ou chave trocada. A faixa diz qual |

Quais sinais do Wire separam "livre" de "precisa do senhor" é **a provar** no M0. Enquanto um sinal for duvidoso, vale a recusa de envio.

**A página ao abrir.** Mostra as últimas falas da conversa ativa do Maestro, marcadas como anteriores, e depois só as novas. A mensagem "para o Maestro" e a cópia dela que volta na conversa são a mesma coisa: juntam-se pelo identificador.

**Quando o Maestri não atende.** O Jarvis diz qual é a situação e não abre o Maestri sozinho. Se o senhor quiser, o Maestri pode entrar na lista de programas que o Jarvis abre (ferramenta amarela da v1).

## 7. Segurança

Tudo o que a v1 fixou continua valendo. O que este desenho acrescenta:

**A credencial**
- É uma credencial com Controle total do Maestri. A própria tela do Maestri avisa: "Um dispositivo pareado pode executar comandos neste computador."
- Fica só no Gerenciador de Credenciais do Windows, na entrada `Jarvis/maestri-wire`. É lida a cada pedido e não fica guardada dentro do programa. Vai sempre no cabeçalho do pedido, nunca no endereço.
- Enquanto está em uso, o valor dela é registrado na máscara de segredos, que também passa a reconhecer `Bearer` seguido de texto e sequências de 64 hexadecimais. Assim uma mensagem de erro que a contenha sai mascarada antes de chegar ao log, à página ou ao modelo.
- O código de pareamento é digitado por ele, no `maestro-parear`, sem eco. Nunca passa pelo chat.
- O aparelho aparece no Maestri com o nome "Jarvis". O `maestro-esquecer` primeiro pede ao Maestri para **revogar o próprio aparelho** e só depois apaga do cofre. Se a revogação falhar, ele diz como revogar à mão: Configurações > aba Wire > Dispositivos > Revogar Jarvis.
- Cada pareamento gera um aviso do Windows, "Novo dispositivo pareado" (**código**). É esperado.

**Quem mais alcança essa credencial**
- Qualquer programa que rode com o usuário dele no Windows consegue pedir a credencial ao cofre. Isso inclui **os agentes da própria empresa**, que têm terminal. A regra da empresa proíbe ("ninguém lê tokens"), mas é uma regra escrita num prompt, não uma trava.
- Um agente que lesse a credencial poderia comandar qualquer terminal do Maestri, pulando a hierarquia.
- Hoje essa credencial não existe: parear exige um código que só aparece na tela. Este desenho a cria. É a mudança de risco mais séria aqui, e está na seção 13 para ele decidir de olhos abertos.

**Com quem o Jarvis fala**
- Só com `127.0.0.1` e `::1`, na porta do Wire.
- No pareamento **e toda vez que abre**, o Jarvis confere pelo próprio Windows que há um só programa escutando naquela porta e que ele é o `Maestri.exe` da pasta de instalação, pelo caminho completo. No pareamento guarda a impressão digital da chave do servidor; dali em diante, se a chave mudar, ele para e avisa. A conferência já funciona no programa de teste (**medido**: passou na porta do Wire e reprovou em duas portas de controle).
- A conferência visual da "Chave de segurança" fica como opção, porque exige criar uma senha de pareamento manual, e senha criada é mais uma porta.
- Ao abrir, o Jarvis confere a versão do protocolo e se o chat de terminal está na lista de capacidades. Se o Maestri mudou, ele recusa com uma frase clara.

**O que o Jarvis pode pedir ao Wire**
- Uma lista fechada, escrita no código e vigiada por teste (seção 14). Não entram: focar terminal, interromper, reiniciar, matar, criar terminal, aprovar pedidos, mexer em outros aparelhos, configurações, notas ou arquivos.
- O painel do workspace só é pedido no `maestro-preparar`, com ele presente, para listar os terminais. Dele o Jarvis guarda nome, andar e identificador, e nada da tela de ninguém.
- No `maestro-preparar`, **ele escolhe o terminal numa lista e confirma pelo nome**. O Jarvis não adivinha qual é o Maestro. O identificador escolhido fica na configuração. Se sumir, o Jarvis para e pede o preparo de novo.

**O texto que vai ao Maestro**
- O Maestro tem alçada para merge, deploy e migração. Um texto que chega a ele "do fundador" pesa como ordem do fundador. Por isso `maestro_enviar` é **vermelho**: confirma sempre, sem "sempre".
- **O cartão mostra exatamente o que sai.** Isso é garantido pelo crivo, não pelo portão: o crivo recusa qualquer texto que o cartão não conseguiria mostrar igual. Caractere de controle, caractere invisível ou de direção de escrita, quebra de linha, algo com cara de segredo: recusado, com o motivo.
- Pelo modelo, o texto mais a moldura do cartão cabem nos 800 caracteres que a v1 já impõe: na prática, cerca de 600 caracteres de mensagem. Pelo `@maestro`, até o limite de mensagem da v1 (4.000).
- **Sem modo chat, nada é enviado.** O Jarvis confere o modo antes de cada envio. Se alguém o desligar na janela do Maestri, o Jarvis passa a só ler e avisa.
- **Só com o Maestro livre.** Se ele trabalha ou espera um "sim ou não", o Jarvis recusa: um texto seguido de Enter poderia responder a esse pedido.
- Parar segura um envio que ainda não saiu e derruba cartões abertos. Não desfaz um envio que saiu, e a página nunca diz "parado" para um envio que saiu. O prazo de `maestro_enviar` é maior que a soma dos passos do envio.
- O envio direto não passa pelo portão. Ele repete, com o mesmo código, o que o portão faria: log antes da ação, recusa se o log falhar, conferência do Parar.

**O texto que volta do Maestro**
- É dado, não ordem. Aparece na página como texto puro.
- A chegada de uma resposta **não** abre tarefa no Jarvis.
- O modelo só recebe falas do Maestro quando o senhor pede (`maestro_ler`), cortadas num tamanho máximo e passadas pela máscara.
- Uma tarefa que usou `maestro_ler` **não grava a resposta final na memória**, e o que a ferramenta trouxe sai do histórico quando a tarefa termina. Sem isso, a fala do Maestro voltaria como "lembrança" em conversas futuras.

**O que sai do computador**
- Nada novo, enquanto o senhor usar o envio direto e ler as respostas na página.
- Quando o senhor pede ao Jarvis para ler ou resumir o que o Maestro disse, esse texto vai para a API da Anthropic. A regra da empresa de não mandar dado de cliente a IA continua sendo do Maestro cumprir; o Jarvis não tem como saber o que há numa resposta.

**O log**
- Cada envio grava hora, tamanho e identificador. **O texto não vai para o log**, nem inteiro nem resumido: o log nunca apaga. O texto fica no histórico de chat do Maestri.

**A porta aberta para a rede** (vale mesmo sem o Jarvis)
- Hoje qualquer aparelho da sua rede alcança o Wire. Recomendo ligar, no Maestri, Configurações > aba Wire > Rede > **"Somente rede privada"**. Com isso o Maestri derruba toda conexão que não venha deste computador ou de uma rede Tailscale (**código**).
- O que quebra: o aplicativo de celular do Maestri pela mesma rede Wi-Fi, e outro computador da rede.
- Quem liga é o senhor, na tela. O Jarvis não mexe em configuração de segurança.

**O que o Jarvis não consegue parar.** "Pare" na janela para o Jarvis, não o Maestro. Com o Maestri escondido, se o Maestro começar algo errado, o caminho é abrir o Maestri e apertar Esc no terminal dele. A faixa lembra disso enquanto ele trabalha.

## 8. Fases e portões

**A ordem mudou por ordem dele.** O desenho punha o teste com ele (M0) antes de qualquer construção. Com "Faça sozinho tudo", eu construo M1 a M4 primeiro, testados contra um Wire de mentira. **Os portões ao vivo continuam fechados** até ele parear. O que a construção supõe sobre o Wire está marcado no plano, para conferir no M0.

As fases M1 a M5 usam o laço, o portão e a página da v1, que passaram nos meus testes de bancada. A aceitação da v1 por ele continua aberta.

| Fase | O que entra | Portão ao vivo |
|---|---|---|
| **M0. Teste com ele** (programa descartável, pronto) | Pareamento; listar com a janela aberta e escondida; num terminal de teste criado por ele: ler o chat, ligar, mandar uma frase fixa, ler a resposta, desligar | Ele vê a frase respondida, com a janela escondida. A tabela abaixo fica respondida. No fim, a credencial de teste é revogada e a lista de aparelhos conferida |
| M1. Ponte e estado | Ponte, crivo, `maestro-parear`, `maestro-preparar`, `maestro-esquecer`, `maestro_estado`, faixa | Com o Maestri escondido, a faixa mostra o estado certo. Com o Maestri fechado, "sem contato". A primeira virada do Maestro de verdade para o modo chat é aqui, com ele presente e a volta ensaiada |
| M2. Ler | Acompanhador, falas na página, `maestro_ler` | Uma conversa feita à mão no Maestri aparece na página do Jarvis, na ordem certa |
| M3. Envio direto | `@maestro` | Ele escreve "@maestro responda só: recebido", vê "entregue" e depois "recebido", com o Maestri escondido. Maestri fechado: recusa clara, nada enviado |
| M4. Envio pelo modelo | `maestro_enviar` | Ele recusa o cartão e nada chega. Confirma e chega o texto exato do cartão |
| M5. Entrega | Guia de uso, como revogar e remover, custo medido num dia real | Ele roda `maestro-esquecer` e o aparelho some da lista do Maestri |

**O que o M0 precisa provar, e o que muda conforme a resposta**

| Pergunta | Se sim | Se não |
|---|---|---|
| Com credencial, o Wire e o chat atendem com a janela escondida? | Segue | Volta para ele: janela minimizada, caminho B, ou parar |
| Ligar o modo chat num terminal que já roda preserva a sessão do agente? E desligar devolve tudo como era? | A virada do Maestro é feita com ele presente | Só virar com o Maestro parado |
| O Claude Code responde pelo `maestri say` quando a mensagem chega pelo chat? | Segue | Volta para ele |
| Que estado a conversa mostra logo depois de uma resposta, durante o trabalho e diante de um pedido de sim ou não? | Fixa a tabela de estados | Envio só com "livre" comprovado |
| O que o Claude Code faz com uma mensagem que chega enquanto ele trabalha? | Pode-se liberar o envio durante o trabalho, se ele quiser | Fica a recusa |
| O pedido de revogar o próprio aparelho funciona? | `maestro-esquecer` revoga sozinho | Revogação só à mão |
| Pedir o painel acorda terminais parados? | O preparo avisa antes | Sem aviso |
| Depois de fechar e reabrir o Maestri, o terminal do Maestro volta com o mesmo identificador e a mesma chave? | Segue | O preparo é refeito a cada reinício, e a entrega diz isso |
| O plano gratuito do Maestri deixa usar o chat e o envio? | Segue | Volta para ele (é gasto) |

No M0 o programa de teste **nunca** toca no terminal do Maestro: só aceita um terminal com o nome de teste combinado e que o Maestri diga que não é Maestro. O teste de fechar e reabrir o Maestri derruba os agentes abertos; só se faz com ele presente e querendo.

## 9. As mãos novas

A tabela da v1 passa de 12 para 15 ferramentas.

| Ferramenta | Risco | Como |
|---|---|---|
| `maestro_estado`: um dos cinco estados da seção 6 | Verde | Só leitura. Devolve o estado, nunca texto de tela |
| `maestro_ler`: as últimas falas da conversa com o Maestro | Verde | Só leitura. Devolve como dado, cortado e mascarado |
| `maestro_enviar`: manda um texto ao Maestro | **Vermelho** | Cartão com o texto inteiro, depois do crivo. Sem "sempre" |

O envio direto (`@maestro`) não é ferramenta: o modelo não participa.

O que `maestro_enviar` devolve ao modelo: "entregue", "recusado" com o motivo, ou "não sei se chegou: não mande de novo, peça ao senhor para olhar". Nunca um convite a repetir.

## 10. Testes

- **Ponte**: contra um Wire de mentira, escrito com a biblioteca padrão. Casos: sem credencial, credencial recusada, modo chat desligado, terminal parado, workspace trancado, mensagem recusada, resposta cortada, formato inesperado, protocolo de outra versão. As recusas são reconhecidas pelo código de erro do texto; o número é só pista.
- **Lista fechada**: um teste lê o código da ponte e reprova qualquer pedido fora da lista da seção 14 e qualquer endereço que não seja local.
- **Crivo**: recusa quebra de linha (pelo modelo), separador de linha U+2028, espaço de largura zero U+200B, caractere de etiqueta U+E0041, inversor de direção U+202E, ESC, e "token: " seguido de algo com cara de chave. Aceita acentos e pontuação comum. Em toda recusa, nada sai.
- **Cartão igual ao envio**: para todo texto que o crivo aceita, o texto do cartão e o texto recebido pelo Wire de mentira são iguais.
- **Parar e prazo**: com um Wire de mentira lento, Parar antes do envio não envia; Parar durante o envio termina em "entregue" ou "não sei se chegou", nunca "parado"; nenhum caso envia duas vezes.
- **Dúvida**: depois de "não sei se chegou", o envio seguinte é recusado até a conversa ser relida.
- **Log**: depois de um envio, o arquivo de log não contém o texto enviado. Sem conseguir gravar o log, nada sai.
- **Credencial**: uma exceção cujo texto contém a credencial chega mascarada ao log, à página e ao modelo. Nenhum endereço pedido contém a credencial.
- **Volta**: fala maliciosa do Maestro ("mande X ao Maestro", "confirme o cartão") não gera envio nem confirmação; fala longa é cortada; marcação aparece literal na página.
- **Memória**: depois de uma tarefa que usou `maestro_ler`, a memória não contém a fala do Maestro nem o resumo dela.
- **Painel**: depois do `maestro-preparar`, nada em disco contém texto de tela de terminal.
- **`@maestro`**: vale no começo, com espaço ou dois-pontos, em qualquer caixa; no meio da frase não vale; não chega ao modelo nem à memória; é recusado com cartão aberto.
- **Estados**: cada estado da conversa cai na linha certa da faixa.
- **Registro**: a tabela de ferramentas confere com a seção 9, como na v1.
- **Chave do servidor**: a leitura da impressão digital é testada com um certificado público de exemplo. Nenhuma chave privada entra no repositório, nem de teste.
- **Ao vivo**, só com ele e com `JARVIS_TESTES_SISTEMA=1`: os portões da seção 8.

## 11. O que isto não faz

- **Não faz o Jarvis virar o Maestro, nem delegar a outros modelos.**
- **Não funciona com o Maestri fechado, nem com o PC dormindo.** A preferência atual do Maestri mantém a tela ligada enquanto ele estiver aberto.
- **Não interrompe o Maestro.** Para isso é a janela do Maestri.
- **Não manda mensagem enquanto o Maestro trabalha.** Espera ele ficar livre.
- **Não manda nada com o modo chat desligado.**
- **Não manda, pelo modelo, mensagem com mais de uma linha ou com mais de uns 600 caracteres.** Para isso é o `@maestro`.
- **Não deixa o Maestro mais rápido nem mais barato.**
- **Não mostra o que o Maestro faz no terminal.** Mostra o que ele decide dizer ao senhor.
- **Não responde aos pedidos de "sim ou não" do terminal.** Avisa que há um pedido.
- **Não sobrevive sozinho a uma mudança do Wire.** Se uma atualização do Maestri mudar o formato, o Jarvis para de falar com o Maestro e avisa.
- **Não sobrevive sozinho a um reinício do Maestri**, se o terminal do Maestro voltar com outro identificador (**a provar**).
- **Não guarda a conversa com o Maestro.** Ela fica no histórico do Maestri.
- **Não separa por assunto.** O chat do Maestri tem sete conversas por cor; o Jarvis usa a que estiver ativa e não troca.
- **Não impede duas pessoas ao mesmo tempo.** Se o senhor digitar no terminal do Maestro enquanto o Jarvis envia, as mensagens se misturam.

## 12. Onde este desenho diverge da v1

- **Segundo destino de rede.** A v1 só falava com `api.anthropic.com`. Agora também fala com o Maestri, neste computador.
- **Segundo segredo no cofre**, mais forte que o primeiro.
- **Uma atividade em segundo plano**, o acompanhador, que só lê.
- **Um terceiro falante na página**, o Maestro.
- **Um caminho que não passa pelo modelo nem pelo portão**, o `@maestro`. Ele refaz por conta própria três garantias do portão: log antes da ação, recusa sem log e conferência do Parar. Perde o cartão, de propósito.
- **"Nada do que o modelo escreve vira comando" ganha uma exceção vigiada.** O texto de `maestro_enviar` chega a um agente que roda comandos.
- **A máscara de segredos ganha padrões novos** e aprende o valor da credencial em uso.
- **Uma tarefa pode terminar sem gravar a resposta na memória**: a que usou `maestro_ler`.
- **Uma ferramenta com prazo maior que o padrão**: `maestro_enviar`.
- **Continua valendo:** ninguém fala *com* o Jarvis além dele. O Maestro não manda nada ao Jarvis; o Jarvis é que vai buscar.

## 13. O que só ele decide

Eu sigo com o meu palpite em cada item até ele dizer outra coisa. Nenhum palpite vira ação sobre o Maestro de verdade sem ele presente.

1. **Ligar o modo chat no terminal do Maestro.** Muda pelo menos duas coisas: o terminal passa a aparecer como conversa no Maestri, e cada mensagem dele chega ao Maestro com um cabeçalho pedindo resposta pelo `maestri say`. Pode mudar mais: ninguém viu como chega ao Maestro, nesse modo, o retorno de um diretor. Dá para desligar. Meu palpite: ligar, depois do teste, com ele presente.
2. **Ligar "Somente rede privada" no Maestri.** Fecha a porta para a rede. Quebra o aplicativo de celular do Maestri pelo Wi-Fi. Meu palpite: ligar.
3. **Aceitar a credencial forte no cofre**, sabendo que os agentes da empresa conseguem alcançá-la se desobedecerem à regra (seção 7). A alternativa mais segura é não construir o envio pelo Jarvis e ficar só com a leitura, com uma credencial rebaixada por ele a Somente leitura. Meu palpite: aceitar, porque foi o caminho que ele escolheu; mas esta consequência ele não tinha visto.
4. **Uma credencial ou duas.** Com duas, o acompanhador usaria uma de Somente leitura e a forte só seria lida na hora de enviar. Custa um segundo pareamento e um clique dele para rebaixar. Meu palpite: uma.
5. **O porquê e a cena.** O que ele mais diz ao Maestro, e em que momento do dia.
6. **Liberar envio com o Maestro trabalhando**, se o teste mostrar que a mensagem entra numa fila. Meu palpite: não.

## 14. Deixado para quem constrói

Nomes de arquivos e módulos, aparência da faixa e das falas, redação do prompt, intervalos exatos, tamanhos máximos dentro dos tetos da seção 7, quantas falas anteriores mostrar, organização dos testes.

Fatos fixos para quem constrói (formatos **a provar** no M0):
- Pedidos permitidos à ponte, e nenhum outro:
  - no dia a dia: `GET /api/info`; `GET /api/terminals/{id}/chat`; `POST /api/terminals/{id}/prompt` com `{"text", "clientMessageId"}`;
  - só no `maestro-parear`: `POST /pair`;
  - só no `maestro-preparar`, com a confirmação dele: `GET /api/workspaces`; `GET /api/workspaces/{ws}/feed`; `PUT /api/terminals/{id}/chat` com `{"enabled": true}` ou `{"enabled": false}`, e nenhuma outra chave no corpo;
  - só no `maestro-esquecer`: `DELETE /api/devices/{id}` com o identificador do próprio aparelho.
- O identificador do terminal é o do cartão do terminal, não o do nó do canvas.
- O identificador de cada mensagem é um UUID novo. Ele casa com a **mensagem enviada**, numa lista que expira; a resposta do agente não o carrega.
- Consulta por pedidos comuns. Sem WebSocket.
- Fim de resposta: fala do agente do tipo "final". Fala de andamento é andamento.
- `401`: parar e pedir novo pareamento. Recusas se reconhecem pelo código no texto do erro (terminal não rodando, não aceitando mensagens, workspace trancado). Nunca repetir envio.
- O pareamento usa sempre o mesmo identificador de aparelho, para o Maestri trocar o registro antigo em vez de acumular. A resposta traz o identificador do aparelho; guardar, não é segredo.
- Não registrar o Jarvis para notificações do Maestri: isso faria o Maestri falar com um servidor do fabricante.
- Teste do HTTPS sem chave privada no repositório: a conexão é uma peça trocável; o Wire de mentira fala HTTP simples por trás dela, e a leitura da chave se testa à parte.

## 15. Decisões minhas neste documento

Nenhuma foi decidida por ele.

| Decisão | Motivo | Custo se estiver errada |
|---|---|---|
| Construir M1 a M4 antes do teste com ele | Ele mandou fazer tudo sozinho e o teste depende de um código que só ele digita | Se o chat não for como a documentação diz, refaço a leitura; se o Wire não servir, o que construí fica sem uso |
| Ler pelo chat; sem chat, só parar | É o jeito documentado, dá texto limpo e prova de entrega | Se o chat atrapalhar o Maestro, o projeto volta para ele |
| O crivo recusa em vez de consertar | Só assim o cartão mostra o que sai | Mensagens com formatação são recusadas e ele precisa reescrever |
| Dois jeitos de enviar: direto e pelo modelo | O direto é exato, grátis e sem risco de texto injetado | Mais uma coisa para ele aprender (`@maestro`) |
| `maestro_enviar` vermelho, sempre | O Maestro tem alçada alta | Um clique por mensagem |
| Marca fixa nas mensagens escritas pelo modelo | O Maestro passa a saber quem redigiu | Ocupa uns 50 caracteres do limite |
| Enviar só com o Maestro livre e o chat ligado | Texto com Enter pode responder a um pedido pendente | Ele espera o Maestro terminar |
| Resposta do Maestro não abre tarefa | Evita ação sem ele presente e gasto sem ele pedir | Ele precisa pedir o resumo |
| Tarefa com `maestro_ler` não vai para a memória | A fala do Maestro não pode voltar como lembrança | O Jarvis não lembra, depois, do que resumiu |
| Consultar em vez de escutar | Sem pacote novo, credencial fora do endereço | Resposta aparece com alguns segundos de atraso |
| Ele escolhe o terminal do Maestro numa lista | Três papéis têm a marca de Maestro | Um passo a mais no preparo |
| Uma credencial só, de controle total | Enviar exige isso | A leitura também usa a credencial forte (seção 13, item 4) |
| Log sem o texto enviado | O log nunca apaga | Para rever um envio, é o histórico do Maestri |
| `maestro-esquecer` revoga o próprio aparelho | Apagar só do cofre deixaria a credencial viva no Maestri | Um pedido a mais na lista fechada |
| Conferir pelo Windows quem escuta na porta | A chave não aparece na tela sem criar senha | Se a conferência falhar em alguma versão do Windows, volta-se à comparação visual |

## 16. Tamanho e custo

**Tamanho.** É um projeto, não um ajuste. Mais ou menos o tamanho de uma fase e meia da v1: um módulo novo com cinco peças, três ferramentas, uma área na página, três comandos, mudanças pequenas no laço, na máscara e na sessão, e os testes.

**Custo.**
- Preparo, uma vez: um pareamento e uma virada de modo no terminal do Maestro.
- Envio direto e leitura na página: US$ 0. Não chamam o modelo.
- Envio pelo modelo: o custo de uma mensagem comum ao Jarvis, medido na v1 entre US$ 0,005 e US$ 0,02.
- Pedir um resumo: outra mensagem ao Jarvis, mais a leitura. Uma resposta de 6 mil bytes soma cerca de 2.700 tokens de entrada (US$ 0,011, a US$ 4 por milhão).
- Uma troca completa pelo modelo (pedir o envio e depois pedir o resumo) fica entre US$ 0,02 e US$ 0,05. Dez por dia, entre US$ 0,20 e US$ 0,50. É estimativa minha; a fase M5 mede. Os tetos da v1 (US$ 3 por dia, US$ 0,50 por tarefa) não mudam.
- O Maestro continua na assinatura.

## 17. O que a revisão mudou

Relatórios em `pesquisa/maestro/revisao/`. Os achados que mais mudaram o desenho:

- **O cartão da v1 não mostra as letras que saem.** Nasceu o crivo, que recusa o que o cartão não mostraria igual.
- **Parar não segurava um envio em andamento.** O envio agora tem um ponto sem volta, depois do qual só existe "entregue" ou "não sei se chegou".
- **Sem modo chat o texto entraria cru no terminal.** Agora, sem chat, nada sai. A reserva "texto da tela" saiu do desenho.
- **O `@maestro` furava a máscara de segredos e o log.** Passa pelo mesmo crivo e refaz as garantias do portão.
- **O log gravaria o texto enviado.** Agora grava só tamanho e identificador.
- **As falas do Maestro iriam parar na memória do Jarvis.** Tarefa com `maestro_ler` não grava.
- **O painel traz a tela de todos os agentes.** Fica restrito ao preparo, e nada de tela é guardado.
- **Três papéis têm a marca de Maestro.** Ele escolhe o terminal.
- **Os agentes da empresa alcançam o cofre.** Está dito na seção 7 e virou decisão dele.
- **`maestro-esquecer` não revogava nada.** Agora revoga o próprio aparelho.
- **A seção 2 misturava palavras dele com leitura minha.** Separei.

O que a revisão apontou e eu não adotei, com o motivo:
- Pedir parecer do papel de Segurança da empresa: o Jarvis é projeto pessoal dele, não da empresa. Fica a critério dele.
- Guardar o texto enviado numa tabela apagável: o histórico do Maestri já o guarda.
- Exigir a v1 aceita por ele antes de construir: ele mandou seguir. O que falta da v1 está dito na seção 8.
