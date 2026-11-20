# Verificacao adversarial 1 — WhatsApp (2026-11-19)

Lente: numeros, datas e negativas.

## Notas de trabalho (em andamento)

- Li as notas do pesquisador (whatsapp.md). 12 afirmacoes a verificar.

### Paginas Meta abertas (curl, versao .md e HTML)
- pricing.md (developers.facebook.com/documentation/business-messaging/whatsapp/pricing.md): li. "This page reflects pricing updates that became effective as of October 1, 2026". Franquia: "Each business phone number has one free tier of 1,000 delivered service messages per month... charges as of the 1,001st". Servico "became free as of Nov. 1, 2024"; utility na CSW "became free as of July 1, 2025"; ambos recobrados em 1 out 2026. C1 e C2 OK.
- Sem metodo de pagamento: Meta entrega dentro da franquia e NAO entrega depois dela.
- Tabela Brasil: "Message delivery 0.68 c per message" (nota: taxa de utility/authentication Brasil).
- Planilhas de tarifas (links da pagina; arquivos sao xlsx com extensao .csv), efetivas 1 out 2026: Brasil USD utility 0,0068 / auth 0,0068; BRL: marketing 0,3217, utility 0,035, auth 0,035, servico 0,035 (ordem das colunas inferida).
- ai-providers.md: "updated on October 15, 2026" (Turquia). Brasil (+55) efetivo 11 mar 2026, cobrado. Italia 16 fev-12 mai 2026 cobrado, sem cobranca desde 13 mai. Lista europeia = 29 paises (contei). C4 OK.
- Planilha AI Provider (atualizada 15 out 2026): Brasil servico = USD 0,0625 / BRL 0,3217 por mensagem (igual a tarifa de marketing; ~9x a tarifa normal de servico). Pesquisador nao abriu.
- pricing.md: "Pricing updates for service messages launching October 1, 2026 do not apply to AI Providers" => franquia de 1.000 nao vale para AI Provider.

### Outras paginas abertas
- phone-numbers.md: "Numbers already in use with WhatsApp cannot be registered unless they are deleted first." Tabela: Mobile (recommended) SMS Standard / Voz Standard; Fixed line e VoIP: SMS "Not Recommended", Voz "Standard" (nao e "so voz"). Limite: carteira nova = 2 numeros; sobe a 20 se verificada OU se atingir messaging limit de 2.000. PIN de verificacao em duas etapas obrigatorio no registro.
- create-webhook-endpoint.md: "public server"; "valid TLS or SSL ... Self-signed certificates are not supported." C8 OK.
- CADE (gov.br, 2 paginas): publicada 29 abr 2026, atualizada 26 out 2026 (a irma: 23 abr / 29 abr). "unanimously upheld the preventive measure"; multa "daily fine of BRL 250,000 until full compliance" (conclusao do relator). Busca web por novidade de nov/2026: nada mais recente que abr/2026.
- GitHub API: Baileys v7.0.0-rc14 2026-07-29T01:14:09Z; v6.7.24 2026-07-29T00:57:47Z; pushed_at 2026-11-17; archived false. wwebjs/whatsapp-web.js v1.34.8 2026-11-12; pushed 2026-11-15; pedroslopez/... redireciona para wwebjs. C11 OK. (v7 do Baileys segue em "rc".)
- Telegram FAQ: "By default, bots are able to message their users at no cost"; @BotFather; "valid SSL certificate" (autoassinado aceito se enviar a chave publica); long polling ou webhook; 1 msg/s por chat, 20/min em grupo, ~30/s em massa. C12 OK.
- FAQ agentes (EN, texto bruto): ate cinco agentes; "Only you can chat with your agent"; "not considered end-to-end encrypted"; "only available in limited countries and might not be available to you yet, even if others in your country have access". C9 OK.
- FAQ apps nao oficiais: "violates our Terms of Service"; "temporarily or permanently banned, or ... restrictions ... including the ability to link devices".
- Termos de Servico WhatsApp (texto bruto): "Effective Date: January 4, 2021"; (e) bulk messaging, auto-messaging...; (f) "any non-personal use ... unless otherwise authorized"; reverse engineer. C10 OK.
- Termos da Plataforma Business: curl simples devolveu HTTP 400 (whatsapp.com e facebook.com/legal); exa: timeout / indisponivel. Uma tentativa com cabecalhos de navegador foi negada pelo classificador (nao insisti). Tentando WebFetch.
- Termos da Plataforma Business (facebook.com/legal/Meta-Terms-for-WhatsApp-Business-Platform, via WebFetch, extracao com citacoes; nao li o HTML bruto): "Ultima atualizacao: 23 de setembro de 2026"; secao 4.7 "Provedores de IA" (classificacao "a criterio exclusivo da Meta"; excecao para determinados paises; restricao de usar Dados da Plataforma para treinar modelos de IA, salvo modelo de uso exclusivo da empresa); 2.3 "Somente individuos autorizados a agir em nome da Empresa"; 1.2 define "Empresa" como a empresa que voce representa. A pagina tem uma linha embutida pedindo repetir um "segment number": ignorada (nao e instrucao do usuario).
- Busca de desfecho CADE: gov.br sem novidade apos abr/2026 (pagina atualizada 26 out 2026 sem mencionar mudanca). Imprensa (TecMundo, 04 mai 2026): Justica Federal de SP SUSPENDEU a multa diaria; Meta notificou o CADE em 30 abr. Mesma materia cita US$ 0,0625 por mensagem (bate com a planilha). Fonte nao oficial.

## Vereditos
- C1 confirmada. C2 confirmada (USD 0,0068 / BRL 0,035 na planilha).
- C3 confirmada (leitura via WebFetch). C4 confirmada (+ valor: USD 0,0625 / BRL 0,3217).
- C5 imprecisa: a negativa so vale para a Business Platform; o FAQ de "Agentes" e pagina oficial sobre agente privado de um usuario.
- C6 imprecisa: decisao do CADE confere, mas multa diaria foi suspensa pela Justica Federal de SP (imprensa, mai/2026).
- C7 imprecisa: fixo/VoIP tem SMS "Not Recommended" (nao "so voz"); limite sobe a 20 tambem ao atingir messaging limit 2.000.
- C8 confirmada. C9 confirmada. C10 confirmada. C11 confirmada. C12 confirmada (Telegram aceita autoassinado com upload da chave).

## Omissoes
1. Tarifa AI Provider Brasil: USD 0,0625 / BRL 0,3217 por mensagem de servico; franquia de 1.000 nao se aplica a AI Providers.
2. Tarifa normal de servico apos a franquia no Brasil: USD 0,0068 / BRL 0,035; sem metodo de pagamento, mensagens alem da franquia nao sao entregues.
3. Justica Federal de SP suspendeu a multa diaria do CADE (imprensa, 04 mai 2026).
4. Pagina de precos: mensagem "Service" pode ser "powered by a 3rd-party AI solution or people" => IA de terceiros respondendo nao e, por si, "AI Provider".
5. Termos 4.7: proibido usar Dados da Plataforma para treinar/melhorar modelos de IA, salvo modelo de uso exclusivo da empresa.

Paginas abertas: 18. Chamadas de ferramenta: ~35 (acima do orcamento de ~30 por causa do parse das planilhas).
