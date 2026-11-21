# Conferência da afirmação A:A6 (Maestro Mode)

Veredito: **confirmada**, com duas ressalvas pequenas.

## O que procurei
- No app.asar: os textos "Promotes this terminal", "This terminal is not the Maestro", "isManager", "notManagerMode", e frases como "only one maestro".
- Em C:/Users/Pichau/.maestri/preferences.json: os campos maestroMode, isActive e name dos presets.
- Recortes salvos em pesquisa/maestro/_trabalho/a6.*.txt.

## O que achei
1. (observado) A chave existe por terminal e se chama isManager. No canvas, a função setMaestro grava `patch:{isManager:t}` no terminal. Fonte: app.asar, trecho `function oHe(e,t,n,r){...{maestroMode:t}...patch:{isManager:t}...}i(oHe,"setMaestro")`.
2. (observado) Ela nasce do preset. Ao criar terminal: `isManager:r.maestroMode` e `isManager:m.maestroMode??y?.maestroMode??!1`. Fonte: app.asar (grep `isManager:[^,}]{0,80}`).
3. (observado) Os quatro poderes estão no texto da tela: "Recruit agents", "Manage roles", "Schedule routines", "Provision workspaces" ("Create new workspaces and floors"). Fonte: app.asar, objeto maestroInfo.
4. (observado) A trava é do app, não do agente. Em managerWorkspace: `return V.isManager?{workspace:H,terminalId:V.id}:{status:403,body:"This terminal is not the Maestro..."}`. No orquestrador: `if(!re.terminal.isManager)return ze({code:"notManagerMode"})`, e `case"notManagerMode":...return 403`. A mesma frase aparece como constante nos módulos de papéis/presets e de rotinas. Fonte: app.asar (a6.403.txt).
5. (observado) Exceção: `maestri floor status` não exige Maestro. Fonte: texto da skill de workspace dentro do app.asar.
6. (observado) Quatro presets têm maestroMode true. Só três estão ativos (isActive true): "Empresa · Maestro" (preferences.json:66-68), "Empresa · Diretor" (:78-80) e "Empresa · Tech lead" (:90-92). O quarto, "Empresa · Antigravity diretor", está inativo (:174-176).

## Ressalvas
- (inferido) A forma `m.maestroMode??y?.maestroMode` sugere que o pedido de criação (por exemplo um recruit) também pode ligar a chave, além do preset e do canvas. Não confirmei o que é `m`.
- (inferido) "Pode haver mais de um Maestro": nenhuma trava de unicidade foi vista. Mas isso é ausência de achado, não prova.

## O que não achei
- Busca por `only one maestro|one maestro|single maestro|another maestro|already the maestro` (sem diferenciar maiúsculas) no app.asar: vazia. O arquivo é minificado e grande; vazio não prova ausência.

## Não sei
- Se o app limita, em tempo de execução, quantos Maestros ficam ligados ao mesmo tempo num workspace.
