# Jarvis como maestro da empresa: notas de desenho (rascunho)

Estas notas são o registro da conversa de desenho até as 17h de 21/11. **O desenho que vale é `2026-11-21-jarvis-maestro-design.md`.**

Três coisas escritas abaixo foram corrigidas depois, pelo estudo da tarde e pelas ordens dele:
1. "O POST só digita o texto. A resposta tem de ser lida no fluxo do terminal": existe o chat do Maestri, que entrega a resposta do agente como texto.
2. "ele pareia uma ferramenta só de leitura": todo aparelho nasce com controle total, e só ele rebaixa, na tela.
3. "Um teste pequeno e descartável do Wire, antes de qualquer desenho": a ordem mudou quando ele mandou fazer tudo sozinho.

## O que ele pediu, nas palavras dele (21/11/2026)

1. "Quero que o Jarvis vire o maestro da minha empresa, coordenando toda ela sem precisar do maestri. Quero que funcione sem o maestri com o Jarvis delegando tarefas para diferentes modelos de diferentes provedores"
2. Depois: "Sobre a substituição do maestri poderiamos rodar o maestri headless, mantendo como está e o jarvis substituiria apenas o papel de maestro"
3. Por volta das 17h, depois de eu pedir que ele pareasse o teste do Wire: "ja abri o maestri, faça todo o resto sozinho até eu voltar, e acione o remote control para esta sessão"
4. Às 19h08, em resposta à minha pergunta "Pode fazer agora comigo o teste do Wire (uns 10 minutos)?": "Faça sozinho tudo"

Ele ainda não disse por que quer isso. A pergunta ficou sem resposta.

## O que ele decidiu

Em 21/11/2026 eu mostrei dois caminhos e ele escolheu, com as palavras do botão: **"Jarvis acima do Maestro"**.

O texto que ele viu: "A. Jarvis acima do Maestro (recomendo). O Maestro continua no Maestri, escondido na bandeja, fazendo tudo o que faz hoje. O senhor fala só com o Jarvis, que repassa o pedido ao Maestro pelo Wire e traz a resposta. Ganha: nenhuma regra da empresa muda, o Maestro segue na assinatura, e a construção no Jarvis é pequena. Custa: o Jarvis guarda um segundo segredo no cofre, com controle total do Maestri. Depende do Wire, que é beta. Não sei se ele atende com a janela escondida."

O caminho que ele não escolheu: "B. Jarvis no lugar do Maestro", com um agente executor no Maestri. Descartado por mim, sem ele ver em detalhe: rodar o Jarvis dentro de um terminal do Maestri.

Tudo o que não está nesta seção é proposta minha ou fato do estudo, não decisão dele.

## Fatos do estudo (relatórios em `pesquisa/maestro/`)

Conferidos por um segundo agente ou por mim na fonte:

- O Maestri instalado é a versão 0.31.3 (build 165), instalada em 19/11 e ainda não aberta. A que rodava era a 0.30.10.
- `closeToTray` está ligado nas preferências dele: fechar a janela só a esconde e os agentes continuam. Sair do programa para os agentes.
- A edição sem tela de verdade (Maestri Box) é só para Linux. O pacote do Windows traz o código do modo `--headless`, escrito para Linux. Ninguém testou no Windows.
- O `maestri` da linha de comando recusa tudo fora de um terminal do Maestri (conferi rodando: "only available inside Maestri terminals").
- "Maestro Mode" é uma chave por terminal. Recrutar, dispensar, papéis, rotinas e workspaces só valem com ela; o app responde 403 a quem não tem.
- O Maestri Wire existe no pacote instalado: rotas `/api/terminals/<id>/prompt` e `/api/terminals/<id>/stream`, entre outras. `remoteCompanionEnabled` está ligado nas preferências dele. Mandar prompt exige pareamento "Full control"; "Read-only" não manda.

Segundo a documentação do fabricante, lida por um agente e **não conferida por mim**:

- Wire: porta 7434, só TLS, certificado autoassinado com fixação de chave. Pareamento por código de seis dígitos (5 minutos, uso único) ou senha; devolve um token de 64 caracteres; `Authorization: Bearer`. Dispositivo parado 30 dias pareia de novo.
- `POST /api/terminals/{id}/prompt` com JSON `text`; 409 se o terminal não está rodando. Os terminais aparecem em `GET /api/workspaces/{ws}/feed`.
- O POST só digita o texto. A resposta tem de ser lida no fluxo do terminal. `ask`, `recruit`, `check` e `dismiss` não existem como rotas do Wire.
- O Wire é beta e o fabricante avisa que pode mudar.

Do lado da empresa (relatório C) e do Jarvis (relatório D):

- A cadeira do Maestro é o preset "Empresa · Maestro", Claude Code com Maestro Mode. Os diretores respondem para esse nome.
- Pela alçada, gastar dinheiro e API paga é decisão só do fundador. Nenhum dado de cliente vai a IA nenhuma.
- O desenho do Jarvis v1 deixou de fora "outros agentes ou programas falando com o Jarvis". Ele faz uma tarefa por vez, com prazo de 300 segundos, e não lê arquivos.

## O que ainda não se sabe, e decide o desenho

1. O Wire atende no Windows com a janela do Maestri escondida na bandeja?
2. Como o Jarvis lê a resposta do Maestro: pelo fluxo do terminal (texto de tela, sujo) ou por outro canal (uma nota, um arquivo)?
3. O Jarvis consegue ficar preso a um terminal só (o do Maestro), mesmo com um token que alcança todos?
4. Quanto custa por dia, medido, o Jarvis repassando e resumindo.

## Próximo passo combinado

Um teste pequeno e descartável do Wire, antes de qualquer desenho:

1. Ele abre o Maestri (vai atualizar para a 0.31.3).
2. Em Settings, Wire, ele pareia uma ferramenta **só de leitura**. O código ou a senha ele digita no meu programa de teste, nunca no chat. O token vai para o cofre do Windows.
3. O programa lista os workspaces e os terminais, com a janela aberta e depois escondida.
4. Só se ele quiser, um segundo pareamento com controle total, para mandar uma frase a um terminal de teste.

Depois do teste: dizer o tamanho do trabalho, escrever o desenho completo, passar por um leitor independente e levar a ele para aprovar. Só então o plano.

## Riscos que já entram no desenho

- O token do Wire com controle total "pode rodar comandos neste computador" (frase do próprio Maestri). No Jarvis ele tem de ficar no cofre, e mandar mensagem ao Maestro tem de ser ação com cartão.
- O texto que volta do Maestro é dado, não ordem. Vale a mesma regra de conteúdo externo do Jarvis.
- O Wire pode escutar em todas as interfaces de rede. Conferir no teste.
