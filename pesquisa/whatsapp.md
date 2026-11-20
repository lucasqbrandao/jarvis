# WhatsApp como canal pessoal dono <-> assistente (pesquisa 2026-11-19)

## Achados

### Precos (WhatsApp Business Platform)
- A1. Cobranca por mensagem desde 1 jul 2025. Fonte: https://developers.facebook.com/docs/whatsapp/pricing (sem data explicita; cita mudancas de 1 out 2026 e politica AI Providers "updated as of May 12, 2026"). Frase: "Meta charges on a per-message basis".
- A2. Franquia gratuita: "Each business phone number has one free tier of 1,000 delivered service messages per month." Cobranca "as of the 1,001st service message per month". Mesma fonte. (Mudanca: servico era gratis ilimitado de 1 nov 2024 a 30 set 2026.)
- A3. Mensagens utility enviadas dentro da janela de atendimento (gratis desde 1 jul 2025) voltaram a ser cobradas desde 1 out 2026. Mesma fonte. Frase: "Utility messages sent in response to users (thus in an open customer service window), which became free as of July 1, 2025."
- A4. "Pricing updates for service messages launching October 1, 2026 do not apply to AI Providers" — mesma fonte. Indica tratamento proprio para "AI Providers" (verificar politica).
- A5. Brasil: utility e authentication ~0,68 centavo de USD por mensagem (nota de rodape na pagina de precos). Faturamento em BRL via Facebook Brasil desde jul 2026; migracao obrigatoria ate 30 jun 2027.
- A6. Janela de atendimento (CSW) de 24 h abre quando o usuario escreve; fora dela so templates.

### Politica de IA (AI Providers)
- B1. Termos da Plataforma WhatsApp Business (Meta), pagina atualizada em 23 set 2026, secao 4.7: Provedores de IA "estão estritamente proibidos de acessar ou usar a Plataforma do WhatsApp Business" quando a IA e "a funcionalidade principal (em vez de incidental ou auxiliar)"; excecao: "essas tecnologias possam ser disponibilizadas para empresas em determinados países". URL: https://www.facebook.com/legal/Meta-Terms-for-WhatsApp-Business-Platform (redirect de whatsapp.com/legal/business-solution-terms).
- B2. Termos: plataforma e para empresas; "Somente indivíduos autorizados a agir em nome da Empresa terão permissão para acessar e usar a Plataforma" (secao 2.3).
- B3. Pagina de desenvolvedor AI Providers (atualizada 15 out 2026): "Effective January 15, 2026" AI Providers so podem oferecer assistentes de IA de uso geral onde a Meta e legalmente obrigada. Definicao: "Providers and developers of artificial intelligence or machine learning technologies, such as large language models," ... "who provide certain services on WhatsApp Business Platform." URL: https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing/ai-providers
- B4. Brasil (+55), vigente desde 11 mar 2026: "AI Providers can send service messages to users in this market. Meta charges per the rates published below." Valores numericos so no CSV/PDF (nao abertos). Italia e 29 mercados europeus: cobrado ate 12 mai 2026, sem cobranca desde 13 mai 2026. Turquia: desde 15 out 2026, sem cobranca.
- B5. A mesma pagina diz que a politica "does NOT change how or what Meta charges all other businesses".
- B6. CADE (gov.br, publicada 23 abr 2026, atualizada 29 abr 2026; pagina irma publicada 29 abr e atualizada 26 out 2026): Tribunal manteve por unanimidade a medida preventiva e a multa diaria: "should remain subject to a daily fine of BRL 250,000 until full compliance"; restaurar concorrencia = chatbots operando "without additional charges for access to WhatsApp". URLs: https://www.gov.br/cade/en/matters/news/cade-upholds-daily-fine-against-meta-and-whatsapp-for-failure-to-comply-with-interim-measure e https://www.gov.br/cade/en/matters/news/cade-upholds-fine-against-meta-and-whatsapp
- B7. CONFLITO: Meta (15 out 2026) ainda cobra AI Providers no Brasil; CADE (abr/out 2026) diz que a cobranca descumpre a medida. Nenhuma pagina oficial encontrada confirma desfecho posterior.
- B8. Se um assistente pessoal de um unico usuario e "AI Provider": nenhuma pagina oficial trata o caso; a definicao mira "providers and developers" que oferecem servicos; a classificacao e a criterio da Meta. Para numero +55, mesmo se classificado, o uso e permitido (com tarifa AI Provider para mensagens de servico).

### Requisitos da Cloud API
- C1. Numero: "Numbers already in use with WhatsApp cannot be registered unless they are deleted first." Requisitos: "owned by you", codigo de pais e area, receber SMS ou voz. Movel = recomendado; fixo, 0800 e VoIP = SMS "Not Recommended", voz "Standard". Sem data. https://developers.facebook.com/documentation/business-messaging/whatsapp/business-phone-numbers/phone-numbers
- C2. Portfolio: carteira nova limitada a 2 numeros; sobe a 20 se verificada ou ao atingir limite de 2.000. Verificacao de empresa NAO aparece como requisito de registro. Nome de exibicao obrigatorio no registro (regras detalhadas em artigo da Central de Ajuda, nao aberto). Mesma fonte + https://developers.facebook.com/documentation/business-messaging/whatsapp/display-names
- C3. Inicio: conta Facebook ou conta Meta gerenciada, registro de desenvolvedor, app com caso de uso WhatsApp; "Select an existing business portfolio or create a new one." Numero de teste gerado automaticamente (limites nao informados na pagina). https://developers.facebook.com/documentation/business-messaging/whatsapp/get-started (sem data)
- C4. Webhook: "Your webhook endpoint server must have a valid TLS or SSL digital security certificate"; "Self-signed certificates are not supported."; em "public server". https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/create-webhook-endpoint (sem data). Para PC domestico => tunel/servidor publico.

### Recurso oficial "agentes de terceiros" na conta pessoal (achado novo)
- D1. Central de Ajuda (sem data, rodape 2026): "Só você pode conversar com seu agente"; ate cinco agentes por conta; conversas "não são consideradas criptografadas de ponta a ponta"; recurso "foi lançado somente em alguns países" (lista nao informada; Brasil nao confirmado). Link para "WhatsApp Agent Platform Developer Manual" (PDF, nao aberto) e Termos de agentes de terceiros. https://faq.whatsapp.com/1050934623978152
- D2. A pagina de apps nao oficiais diz que agentes conectados pelo recurso "Agentes" sao diferentes de apps nao oficiais. https://faq.whatsapp.com/1217634902127718/

### Bibliotecas nao oficiais e Termos
- E1. Baileys (WhiskeySockets): ultimo release v7.0.0-rc14 e v6.7.24 em 29 jul 2026; repo nao arquivado, ultimo push 17 nov 2026; MIT. https://api.github.com/repos/WhiskeySockets/Baileys/releases
- E2. whatsapp-web.js: repo agora em github.com/wwebjs/whatsapp-web.js; ultimo release v1.34.8 em 12 nov 2026. https://github.com/wwebjs/whatsapp-web.js/releases/tag/v1.34.8
- E3. Termos de Servico WhatsApp (data efetiva exibida 4 jan 2021): proibe "bulk messaging, auto-messaging, auto-dialing, and the like"; proibe "reverse engineer, alter, modify..."; WhatsApp pode desabilitar ou suspender a conta. https://www.whatsapp.com/legal/terms-of-service
- E4. Central de Ajuda "Sobre apps nao oficiais" (sem data, rodape 2026): usar ou conectar a conta a apps de terceiros sem aprovacao viola os Termos; conta pode ser banida temporaria ou permanentemente. https://faq.whatsapp.com/1217634902127718/
- E5. "Conversar comigo mesmo" (Message yourself): nao pesquisado em fonte oficial nesta rodada; so acessivel a automacao via cliente nao oficial (logo cai em E3/E4).

### Telegram
- F1. "By default, bots are able to message their users at no cost."; criacao via @BotFather; webhook exige "valid SSL certificate"; getUpdates (long polling) alternativo; limite ~1 msg/s por chat. https://core.telegram.org/bots/faq (sem data)

## Tabela de opcoes

| Rota | Custo mensal (dono escreve primeiro, ~30 resumos matinais) | Requisitos | Risco | Dono faz | Fonte / data |
|---|---|---|---|---|---|
| Cloud API oficial, numero dedicado | Respostas = servico: 1.000/mes gratis por numero; resumo como template utility ~US$0,0068 x 30 ~ US$0,20. Se Meta classificar como "AI Provider" no Brasil: tarifa propria de servico (valor so no CSV, nao lido) e franquia possivelmente nao aplicavel | conta Meta, portfolio, app, numero fora do app WhatsApp (movel recomendado), nome de exibicao, webhook publico com TLS valido (tunel) | Classificacao AI Provider a criterio da Meta; Termos sao para "Empresa"; disputa CADE x Meta sobre cobranca | criar conta Meta/app, comprar chip, verificar OTP, configurar tunel, cartao no Billing | developers.facebook.com pricing (sem data, cita out/2026); ai-providers (15 out 2026); termos (23 set 2026) |
| Recurso "Agentes de terceiros" na conta pessoal | Nao informado | disponivel "somente em alguns países" (Brasil nao confirmado); chave de API gerada no app | Conversas sem E2EE; termos proprios nao lidos | verificar se aparece em Configuracoes > Agentes | faq.whatsapp.com/1050934623978152 (sem data) |
| Baileys / whatsapp-web.js em numero dedicado | 0 (chip) | Node, sessao WhatsApp Web | Viola Termos; ban temporario/permanente documentado | aceitar risco de perder o numero | GitHub (jul/nov 2026); Termos (2021); FAQ (2026) |
| Idem no numero pessoal | 0 | idem | Ban do numero pessoal; proibido pela regra do plano | - | idem |
| Telegram Bot API | 0 | conta Telegram, @BotFather; long polling dispensa servidor publico | baixo | criar bot, guardar token | core.telegram.org/bots/faq (sem data) |

## Nao verificado
- Valor numerico da tarifa AI Provider no Brasil (CSV/PDF nao abertos) e da tarifa de mensagem de servico apos a franquia.
- Se a franquia de 1.000 servico vale para AI Providers.
- Se pessoa fisica sem CNPJ pode usar a plataforma (termos falam em "Empresa"; nenhuma regra explicita lida).
- Limites do numero de teste (destinatarios, prazo).
- Regras detalhadas de nome de exibicao.
- Desfecho do caso CADE apos out/2026; se a Meta deixou de cobrar no Brasil.
- Disponibilidade do recurso "Agentes" no Brasil, custo e manual de desenvolvedor.
- Coexistencia (app Business + Cloud API no mesmo numero).
- Comportamento do chat "Conversar comigo mesmo" como interface.

## Fontes
- https://developers.facebook.com/docs/whatsapp/pricing
- https://www.facebook.com/legal/Meta-Terms-for-WhatsApp-Business-Platform
- https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing/ai-providers (+ .md)
- https://www.gov.br/cade/en/matters/news/cade-upholds-fine-against-meta-and-whatsapp
- https://www.gov.br/cade/en/matters/news/cade-upholds-daily-fine-against-meta-and-whatsapp-for-failure-to-comply-with-interim-measure
- https://developers.facebook.com/documentation/business-messaging/whatsapp/business-phone-numbers/phone-numbers
- https://developers.facebook.com/documentation/business-messaging/whatsapp/display-names
- https://developers.facebook.com/documentation/business-messaging/whatsapp/get-started
- https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/overview
- https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/create-webhook-endpoint
- https://api.github.com/repos/WhiskeySockets/Baileys/releases e /repos/WhiskeySockets/Baileys
- https://api.github.com/repos/pedroslopez/whatsapp-web.js/releases
- https://www.whatsapp.com/legal/terms-of-service
- https://faq.whatsapp.com/1217634902127718/
- https://faq.whatsapp.com/1050934623978152
- https://core.telegram.org/bots/faq
- Observacao: a pagina de termos da Meta continha uma linha estranha pedindo para repetir um "segment number"; ignorada (nao e parte dos termos).
