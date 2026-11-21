# B - O que o fabricante do Maestri publica

Data da consulta: 2026-11-21. Todas as páginas foram lidas com WebFetch (um modelo pequeno resume a página; as frases entre aspas abaixo são as que ele devolveu, não texto bruto). Páginas do fabricante sem data própria são marcadas "sem data" e valem para a data da consulta.

## O que procurei

- Confirmar qual é o produto e se as páginas são do mesmo Maestri instalado.
- Q1 modo sem janela. Q2 controle de fora dos terminais. Q3 Maestro Mode. Q4 licença e limites. Q5 roadmap e pedidos públicos.

## O que achei

### Identificação do produto (observado)

1. Arquivo local `C:/Program Files/Maestri/resources/app-update.yml:2`: `url: https://updates.maestri.dev/win/x64/`. Leitura direta.
2. `build-info.json`: build 165, `builtAt` 2026-11-18T23:22:21Z.
3. `https://updates.maestri.dev/win/x64/latest.yml` (do fabricante): versão 0.31.4, arquivo `Maestri-Setup-0.31.4-x64.exe`, data 2026-11-20. As notas de versão citam "Maestri Box", "Remote Desktops", "cross-computer agents" (ask, recruit, check), "Streaming Portals". São os mesmos conceitos do produto instalado.
4. Site do fabricante: `https://www.themaestri.app/` (Evercraft Labs, conforme `/en/terms`). O link de download usa `cdn.maestri.dev`, mesmo domínio-base do host de atualização. Isso liga os dois.
5. Homônimo/ruído: Product Hunt e Setapp descrevem o Maestri como app "nativo macOS", sem Electron. Isso é descrição antiga ou de Mac. O site atual lista Mac, Windows, Linux, Remote e Box. Atenção: o changelog usa numeração do Mac (0.60.0 em 18/11/2026) e o instalador Windows usa 0.31.4. Não sei explicar a diferença de numeração. Não usei Product Hunt e Setapp como prova de funcionalidades.

### Q1. Rodar sem a janela

6. Existe uma edição headless oficial, chamada **Maestri Box**. Fonte: `https://www.themaestri.app/en/box` e `/en/docs/maestri-box` (fabricante, sem data). Texto: "Maestri running on a Linux server, with no screen." Roda como serviço systemd (`maestri-box`). Os terminais e agentes seguem rodando com o seu computador desligado.
7. A Box é **só Linux**: Ubuntu 22.04/24.04 ou Debian 12, x86_64 ou arm64. Alpine e NixOS não são suportados. Memória: 1 GB, ou 2 GB se rodar Claude Code ou Codex. Fonte: `/en/docs/maestri-box`.
8. Na Box, os agentes rodam com as permissões da conta do sistema que a Box usa (nunca root). Os logins do Claude e do Codex são feitos em Settings > Agents > Accounts, abrindo um terminal na Box. Fonte: `/en/docs/maestri-box`.
9. Changelog (fabricante): 0.60.0, 18/11/2026, "Connect to Maestri Box, a self-hostable headless Linux edition". Ou seja, a Box tem 3 dias de vida na data da consulta.
10. **Windows como host sem janela: não documentado.** `/en/windows` não cita bandeja, segundo plano, iniciar com o Windows, nem headless. Diz só "Made to stay open all day, every day". `/en/docs/environments` diz que não trata de modo sem GUI. Diz que existe "Local (tmux)" e sessões persistentes, que mantêm agentes vivos depois que o Maestri fecha. Isso não é modo headless.
11. A doc do Wire diz que o host "can be a Mac or a Windows PC" e que o Wire é ligado por um interruptor em Settings > Wire. Não diz se a janela precisa ficar aberta (`/en/docs/wire`). Diz também que alguns recursos dependem da janela do host, como o cartão de aprovação e o agendador de rotinas. Isso é inferência fraca de que o host Windows precisa do app aberto.
12. Remote remoto: `/en/remote` diz que o app de celular precisa de "a Mac, Windows or Linux computer running Maestri with Maestri Wire turned on". Não diz o que acontece se o PC dormir.

### Q2. Controlar agentes de fora dos terminais

13. **Maestri Wire** é um protocolo HTTPS/WSS aberto a scripts de terceiros. Fonte: `/en/docs/wire` (fabricante, sem data; changelog 0.45.0, 26/08/2026: "launched in beta"). O texto diz que é "open to anything you build" e dá como exemplos um notificador, um botão de aprovar, um painel de status.
14. Detalhes do Wire (mesma página):
    - Porta 7434 padrão, só TLS, certificado autoassinado com fixação da chave pública. Sem CORS (para apps e scripts, não para navegador).
    - Pareamento: código de seis dígitos (vale 5 minutos, uso único) ou senha; devolve um token de dispositivo de 64 hex. `Authorization: Bearer`. Dispositivo parado por 30 dias precisa parear de novo.
    - Papéis: `owner` (tudo) e `guest` (só leitura).
    - Enviar prompt a um agente: `POST /api/terminals/{id}/prompt` com JSON `text`. Devolve 409 se o terminal não está rodando.
    - Listar terminais: não há endpoint próprio. Os terminais vêm no feed `GET /api/workspaces/{ws}/feed`. Existe `GET /api/workspaces` e `GET /api/agent-presets`.
    - Rotinas, andares (floors), notas, partituras, portais, contas de agente, backups: há rotas, em geral só para `owner`.
    - `ask`/`answer`, `recruit`, `check`, `dismiss` existem apenas no canal entre computadores (`WS /api/link`), não como rotas REST. Isso é observado na doc, mas é um canal pensado para um Maestri falar com outro.
    - Sem SDK, sem OpenAPI, sem repositório de exemplos citados. A página é o contrato. Está em beta e "shapes may change".
15. O token do Wire fica no seu lado como segredo. A doc recomenda parear integrações como somente leitura se não precisarem escrever (`/en/docs/wire`).
16. Rotinas agendadas existem: `/en/docs/routines` (criação em File > Routines, intervalo, agente-alvo, encadear prompts com `&&`). Changelog: 0.22 (24/04/2026) lançamento; 0.28 (28/05/2026) script de preparação e pular se agente ocupado; 0.30.2 (18/06/2026) agentes agendam as próprias rotinas com `maestri routine`; 0.57.1 (26/10/2026) rotinas acordam andares descarregados. A doc de Rotinas não diz se o app precisa estar aberto ou o PC acordado.
17. Controle por celular: Maestri Remote (iPhone/iPad em beta público, Android em beta fechado). Mostra status, aprova prompts, abre terminal ao vivo, tem Chat. Fonte: `/en/remote` e changelog 0.45.0 a 0.60.0.
18. A CLI `maestri` tem comandos documentados no changelog: `ask --batch`, `ask --raw`, `recruit`, `note`, `portal upload`, `preset`, `partitura`, `routine`, `notify`. Fonte: changelog (fabricante). **Mas a doc de Introdução não descreve a CLI nem o canal que ela usa** (`/en/docs/intro`: "not covered").
19. Webhook, esquema de URL (`maestri://`), API REST separada do Wire: não achei (ver abaixo).

### Q3. Maestro Mode

20. Fonte: `/en/docs/maestro` (fabricante, sem data) e changelog 0.25 (07/05/2026), 0.25.1, 0.28, 0.31 (07/07/2026), 0.34 (17/07/2026).
    - É uma opção por terminal: marcar "Maestro" na aba Details. O agente recebe a skill de gerente.
    - Um Maestro pode: recrutar (agente + papel, no seu andar, em outro andar ou outro workspace), conectar recrutas às notas, trocar o papel (o processo reinicia), dispensar, criar workspaces e andares (agentes comuns não podem), e notificar (`maestri notify`, qualquer agente).
    - Vê todos os presets de agente de Settings > Agents. Por padrão recruta cópias de si mesmo.
    - Pode ser fixado no preset para sempre abrir como Maestro (0.28).
    - Invocação: mencionar @Maestro no primeiro prompt do Prompt Composer.
    - A página não tem referência de comandos nem limites numéricos.
21. O Maestro do fabricante é um agente de IA dentro de um terminal. Ele é um papel que roda no terminal, não um serviço. Quem quiser trocar o Maestro por outro programa precisa falar o mesmo protocolo que a CLI usa, ou usar o Wire. (Inferido.)

### Q4. Licença e preço

22. Fonte: `/en#pricing`, `/en/windows`, `/en/box`, `/en/terms` (atualizado em 12/10/2026).
    - Free: US$ 0, 1 workspace, agentes ilimitados, todos os recursos.
    - Pro: US$ 18 pagamento único (a versão pt-br mostra R$ 95), workspaces ilimitados, até 2 dispositivos, teste de 7 dias.
    - Teams: até 100 assentos, um dispositivo por assento.
    - Box: começa com teste de 7 dias; Pro serve também para a Box, ativada com um dos assentos. A página de preços não traz preço próprio para a Box.
    - Número máximo de terminais: não documentado.
    - Termos: não há cláusula específica de automação. Permitem rodar ferramentas de terceiros (Claude Code, Codex, OpenCode) que você instala. Não falam de contas de usuário, só de chave de licença. Proíbem redistribuir ou sublicenciar a chave.
23. Nota do dono: a Box e o Remote exigem Pro? Não sei. A página da Box diz que a licença Pro vale também lá, mas não diz que o Free não possa usar.

### Q5. Roadmap, changelog e pedidos públicos (últimos ~6 meses)

24. Changelog (fabricante, `/en/changelog`, entradas de abril a 18/11/2026): Wire beta (26/08), Wire gerencia andares e rotinas (04/09), Remote Desktops e Streaming Portals (18/11), Box headless (18/11), Wire com pareamento simplificado (18/11). Ou seja, a direção do fabricante é exatamente remoto, headless e protocolo aberto.
25. Não há página de roadmap. Pedidos públicos: só achei comentários no Product Hunt de uma versão mais antiga (pedindo mais agentes de CLI, relatando travamentos). Nenhum pede API ou headless. O Discord do fabricante existe, mas não consegui abri-lo e não tentei.

## O que não achei

Método: sitemap manual a partir de `/en/docs` (lista completa dos títulos), mais as páginas abertas listadas abaixo. O WebFetch devolve resumos, então ausência no resumo é prova fraca.

- **Doc de Wire, parte final (caracteres 100000 a 149150)**: li uma consulta dirigida (prompts, ask, rotinas, andares, host, Windows). Não li o restante inteiro. Pode haver rotas que não vi.
- **Changelog, trecho entre os caracteres 100000 e 128081**: lido por consulta dirigida (só abril e antes). Nada sobre headless, API, Windows.
- **Webhook, esquema de URL, SDK, OpenAPI, daemon, iniciar no login, bandeja no Windows**: busquei esses termos em `/en/docs` (índice), `/en/windows`, `/en/docs/maestri-box`, `/en/docs/environments`, `/en/docs/terminals`, `/en/docs/troubleshooting`, `/en/docs/intro`, `/en/remote`, `/en/changelog`. Nenhum cita. Não abri `/en/docs/connections`, `/en/docs/partituras`, `/en/docs/portals`, `/en/docs/computer-use`, `/en/docs/chat`, `/en/docs/bands`, `/en/docs/floors`, `/en/learn`, `/en/refund`.
- **Como a CLI `maestri` conversa com o app (MAESTRI_PIPE)**: não está nas páginas abertas.
- **Host Windows sem janela**: nada. Não há prova de que não exista; só que o fabricante não documenta.
- **Pedidos públicos**: Product Hunt, Setapp, Slashdot via busca web (duas consultas genéricas de produto, sem nome de pessoa nem empresa). Discord, X e GitHub não consultados. Não achei repositório público do Maestri.
- **Blog**: a home diz que não tem link de blog.

## Não sei

- Se o Maestri para Windows continua rodando (e o Wire continua respondendo) com a janela minimizada, sem sessão do usuário, ou depois de fechar a janela. Isso decide se dá para "tirar a janela" no Windows. Só um teste local responde.
- Se a CLI `maestri` funciona dentro de um terminal da Box exatamente como no desktop (o changelog 0.60.0 sugere que sim, a doc da Box lista só `maestri-box`).
- Se o Free pode usar a Box e o Remote.
- Quanto a numeração Windows 0.31.x se relaciona com a Mac 0.60.x. O instalador 0.31.4 diz ter Box e Wire, mas não verifiquei no app instalado.
- Se o protocolo Wire é estável o bastante para depender dele (está em beta e o fabricante avisa que pode mudar).
- Se enviar prompt por `POST /api/terminals/{id}/prompt` gera a mesma coisa que `maestri ask` (resposta de volta). O que li sugere que não: o POST só digita o texto; a resposta teria que ser lida pelo fluxo do terminal.
