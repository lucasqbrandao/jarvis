# Conferência H:A2 — janela escondida só com closeToTray + bandeja

Veredito: CONFIRMADA (com duas ressalvas pequenas, abaixo).

## O que eu refiz (código primário, index.linhas.js)
1. observado — 5998-6000: `function FY(t,e,n=!1,r=!1){return e?"allow":t==="darwin"||n&&r?"hide":"quit"}` (nome real: resolveWindowCloseAction). Em Windows só devolve "hide" se closeToTray (n) E bandeja disponível (r). Senão "quit" (ou "allow" se já está saindo).
2. observado — 64837: `FY(process.platform,Wi,n.getPreferences().closeToTray,Sc?.isAvailable()??!1)`. Se "hide": `ln?.hide()`. Se "quit": preventDefault e `Pc()` (requestQuit).
3. observado — padrão desligado: 8616 `closeToTray:!1`; 8658 `closeToTray:Oe(t.closeToTray)??!1`.
4. observado — bandeja: 39877-39890 (`_Ce` / initTrayLifecycle) só cria a bandeja se `isEnabled()` (= closeToTray) for verdadeiro e a plataforma for win32/linux (8463 `supportsTray`); se desliga, destrói. `isAvailable` = `l!==null`. Criada em 64850 (`cn||(Sc=_Ce(...))`, ou seja, não no modo headless).
5. observado — Pc (64935-64950): `we.quit()` direto, a menos que confirmBeforeQuitting (padrão `!1`, 8616) esteja ligado; aí pergunta "Quit Maestri?".
6. observado — o que o quit faz: 64890 `before-quit` roda o desligamento: `d.terminateAllBegin()` (64908), depois `terminateAllFinish`, `no.dispose()` (no = remoteServer, 64819), e termina com `we.exit(...)`. Ou seja, Wire cai e terminais são encerrados. Também `window-all-closed` chama `Pc()` fora do macOS (64888).
7. observado — UI: "When off, closing quits Maestri and there is no tray icon." (renderer en-BQ6H4uO7.js) e em português "Quando desativado, fechar encerra o Maestri e não há ícone na bandeja."

## Ressalvas (não derrubam a afirmação)
- "Só fica escondida": existe um IPC `maestri:app:hideToTray` (preload/index.js:889; main 43160 e 64819 `hideToTray:()=>ln?.hide()`) que esconde a janela sem olhar closeToTray. Não achei nenhum chamador no código da janela (busca por `.hideToTray(` nos assets do renderer: vazio; em código minificado isso não prova ausência). Então, na prática, o caminho do botão fechar é o FY.
- "Terminais morrem": o encerramento tenta salvar o comando de retomada (resumeSessionsOnRelaunch, padrão ligado) para reabrir as sessões no próximo início. Os processos morrem; a sessão pode ser retomada depois. Há também localTmuxEnabled (padrão `!1`, 8626): não verifiquei se, ligado, algo sobrevive (keepsPersistentSessionAlive em 64895).

## O que isto muda no desenho
- Pré-requisito do plano "Maestri escondido": ligar "Fechar para a bandeja" nas preferências. Sem isso, fechar a janela mata o Wire.
- Jarvis deve checar que o Maestri está de pé (porta 7434) antes de enviar, e avisar o dono se estiver fora.
