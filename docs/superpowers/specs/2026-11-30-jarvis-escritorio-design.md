# Escritório de Agentes dentro do Jarvis — desenho (rascunho)

Data: 2026-11-30 · Estado: **rascunho para o Senhor Lucas ler. Nada foi construído neste repositório.**
Substitui, se ele confirmar, o caminho de `2026-11-21-jarvis-maestro-design.md` ("Jarvis acima do Maestro").

Como ler as marcas deste texto:
- **dito**: palavras dele, copiadas.
- **escolhido**: ele escolheu num botão; o texto que ele viu está transcrito.
- **lido**: eu li neste repositório em 30/11.
- **proposta**: é minha. Ele pode rever qualquer uma.

## 1. O que ele disse

| O que ele disse | Quando |
|---|---|
| "Sobre o escritório de agentes que utilizará o RETRO-PUNK Vintage, quero que seja feito em perspectiva 2d assim como na foto" (a foto: um prédio subterrâneo visto em corte lateral, salas empilhadas em andares, pessoas dentro de cada sala) | 30/11 |
| "Quero refatorar todo o plano do escritorio de agentes. Quero abandonar o plano atual com agentes no maestri e começar do zero. Primeiro, que que o escritório seja uma funcionalidade do Jarvis. Sobre a aparencia do escritório, você utilizará three.js ou algo melhor" | 30/11 |

## 2. O que ele escolheu

Três perguntas, em 30/11, com o texto que ele viu:

1. **Onde está o código do Jarvis?** Escolhido: "Está no GitHub". É este repositório.
2. **Visual.** Escolhido: "Diorama 2.5D em three.js (Recomendado): Corte lateral como na sua referência, mas com salas de profundidade real, luz por sala, câmera que desliza e dá zoom. Os agentes entram como sprites animados dos seus GIFs. Mesmo motor do cérebro 3D do Jarvis."
   Não escolhidos: "2D puro em PixiJS" e "3D completo" (este exigiria modelos 3D do mascote, que não existem).
3. **Pele dentro do Jarvis.** Escolhido: "Vintage numa janela (Recomendado): O Jarvis continua Terminal; o escritório aparece como uma cena Vintage colorida dentro de uma moldura do terminal, como uma câmera olhando para o prédio. Aproveita o mascote e os carimbos."

Uma correção ao texto do item 2: eu escrevi "mesmo motor do cérebro 3D do Jarvis". **Lido**: este repositório não tem cérebro 3D nem three.js. `jarvis/cerebro/` é o adaptador do modelo, não uma visualização. A escolha dele continua valendo pelo resto do texto; essa frase não era um fato.

## 3. Minha leitura, que ele pode corrigir

- "Abandonar o plano atual com agentes no maestri": os agentes deixam de morar no Maestri. O Jarvis passa a ser a casa deles.
- "Começar do zero": o desenho de 21/11 não é ponto de partida. Ele não disse o que fazer com o código que já existe da ponte (seção 7, pergunta 1).
- "Funcionalidade do Jarvis": uma área da janela do Jarvis, servida pelo mesmo servidor local, sob as mesmas regras (portão, parar tudo, teto de gasto, só `127.0.0.1`).
- Ele não disse o que os agentes fazem, quantos são, nem se gastam crédito da API. Isso decide quase todo o desenho do lado de dentro (seção 7, perguntas 2 e 3).

## 4. Fatos deste repositório que condicionam o desenho (lido)

- **Sem etapa de build e sem framework.** A página é HTML, CSS e JavaScript puros em `jarvis/web/` (`index.html`, `app.js`, `app.css`).
- **O servidor só entrega três arquivos.** `_ESTATICOS` em `jarvis/servidor.py` lista `/`, `/app.js` e `/app.css`. Qualquer arquivo novo (three.js, imagens do mascote) precisa entrar nessa lista.
- **A política de segurança da página** é `default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'`. Nada vem da internet: three.js e as imagens têm de estar dentro do repositório.
- **Uma dependência só.** `requirements.in` tem apenas `anthropic`. O front não tem nenhuma.
- **Gasto.** `config.exemplo.json`: `teto_dia_usd` 3.0, `teto_tarefa_usd` 0.5, `max_pedidos_por_tarefa` 8, `prazo_tarefa_s` 300. O Jarvis faz uma tarefa por vez.
- **A ponte com o Maestri** está em `jarvis/maestro/` (9 arquivos), na ferramenta `jarvis/ferramentas/maestro_ft.py`, na rota `/api/maestro`, em trechos de `__main__.py`, `sessao.py`, `montagem.py`, `persona.py`, `caminhos.py` e da página, e em 8 arquivos de teste mais `tests/wire_falso.py`.
- Das notas de 21/11: "gastar dinheiro e API paga é decisão só do fundador" e "nenhum dado de cliente vai a IA nenhuma".

## 5. Proposta

### 5.1 O que ele vê

Uma área **ESCRITÓRIO** na janela do Jarvis. Dentro de uma moldura do terminal, o prédio em corte lateral: a superfície em cima, os andares para baixo, um elevador ligando tudo. Cada sala é um posto de trabalho. O agente da sala aparece dentro dela, com a pose dizendo o que acontece:

| Estado do agente | Pose | Sala |
|---|---|---|
| livre | repouso | acesa |
| trabalhando | pensativo, apresentando | acesa, com barra da tarefa |
| terminou | joinha, comemoração | acesa |
| precisa dele (confirmação pendente) | susto | acesa, piscando no contorno |
| parado ou suspenso | repouso | apagada, com carimbo |

Clicar numa sala abre a ficha do agente: o que está fazendo, o último resultado, quanto gastou hoje.

### 5.2 A cena (three.js)

- **three.js dentro do repositório**, num arquivo só, com a versão e o hash anotados. Sem CDN, por causa da política da página. É a primeira dependência do front (seção 7, pergunta 4).
- **Câmera ortográfica**, de frente. As salas são caixas abertas na face da frente, com profundidade real: parede do fundo, mobília em planos, uma luz por sala. A câmera desliza e dá zoom; não gira.
- **O mascote entra como sprite.** O three.js não toca WebP animado como textura, então cada pose vira uma folha de quadros (30 quadros de 360×640) e a cena troca o quadro pelo relógio. As nove poses já existem com fundo transparente no repositório do RETRO-PUNK.
- **Cores e tipografia** vêm dos tokens do tema Vintage do RETRO-PUNK, copiados para um arquivo CSS do Jarvis.
- **Movimento reduzido**: a cena fica parada, um quadro por agente, sem câmera animada.

### 5.3 A versão sem cena

Um `canvas` não é lido por leitor de tela nem percorrido por teclado. Por isso a mesma informação existe em HTML: uma lista de salas, cada uma um botão com nome, agente, estado e tarefa. Ela serve a três casos: teclado e leitor de tela (sempre), WebGL indisponível, e movimento reduzido se ele preferir. O protótipo em HTML e CSS que fiz no RETRO-PUNK (`OfficeCutaway`) é a referência dessa lista; ele está em React e terá de ser reescrito em JavaScript puro aqui.

### 5.4 O lado de dentro

- Um módulo novo, `jarvis/escritorio/`, com o estado do prédio: salas, agentes, tarefa de cada um.
- Uma rota de leitura, `GET /api/escritorio`, e as mudanças de estado pelo fluxo que já existe em `/api/eventos`.
- O que é um "agente" está em aberto (pergunta 2). Três caminhos:
  - **A. Papéis do próprio Jarvis, um por vez (recomendo começar aqui).** Cada agente é uma persona com um subconjunto das ferramentas, executada pelo laço que já existe. O Jarvis escolhe a quem passar a tarefa. Vale tudo o que já vale: portão, parar tudo, teto por tarefa e por dia. Não há trabalho em paralelo.
  - **B. Agentes em paralelo.** Vários laços ao mesmo tempo. Muda a regra "uma tarefa por vez", o parar tudo, a conta do gasto e a fila de confirmações. É um desenho à parte.
  - **C. Outros provedores.** Era o pedido dele de 21/11 ("diferentes modelos de diferentes provedores"). Quebra a regra da dependência única e pede uma chave por provedor no cofre. Fora deste desenho até ele pedir de novo.

### 5.5 Fases

| Fase | O que entrega | Gasta API? |
|---|---|---|
| E0 | A cena e a lista, com um prédio de demonstração, no modo `--cerebro-teste` | Não |
| E1 | O prédio mostra o que o Jarvis faz de verdade hoje, só leitura: a tarefa em curso aparece na sala de um agente | Não mais do que hoje |
| E2 | Delegação a papéis (caminho A) | Sim, dentro dos tetos |
| E3 | Destino da ponte com o Maestri (pergunta 1) | Não |

Cada fase passa pelo mesmo rito das anteriores: desenho, leitor independente, plano, testes com os falsos.

## 6. O que fica de fora

- O Jarvis adotar a pele Terminal do RETRO-PUNK na página inteira. Hoje ele tem o `app.css` próprio. É um trabalho separado (pergunta 5).
- Agentes agindo sozinhos sobre resultado de outros agentes sem passar pelo portão.
- Qualquer dado de cliente na conversa de qualquer agente.

## 7. Perguntas que decidem o desenho

1. **A ponte com o Maestri**: apagar o código e os testes, ou deixar desligada? Apagar tira a credencial de controle total do cofre e cerca de 9 módulos; não tem volta barata.
2. **O que são os agentes**: caminho A, B ou C da seção 5.4? E quais são os papéis (as salas)?
3. **Gasto**: ele autoriza agentes gastando crédito da API? Com os tetos de hoje ou outros?
4. **three.js no repositório**: aceita a primeira dependência do front, guardada em arquivo?
5. **Pele do Jarvis**: a página inteira passa para o RETRO-PUNK Terminal agora, ou só o escritório entra?
6. **Mascote**: hoje há um personagem só. Todos os agentes com o mesmo rosto, ou ele gera variações?

## 8. O que já existe fora deste repositório

- O design system RETRO-PUNK (repositório `retro-punk`, ainda só local na sessão de 30/11): tokens dos temas, componentes Vintage, o mascote em nove poses com fundo transparente.
- O protótipo `OfficeCutaway`: o prédio em corte feito em HTML e CSS, com salas, mobília, elevador e agentes. Serve de referência de leiaute, não de código para este repositório.
