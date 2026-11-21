# Conferência B:A3 — Maestri sem janela no Windows

Alegação: rodar o Maestri no Windows sem janela (bandeja, segundo plano, iniciar no login, headless) não é documentado.

Veredito: **confirmada** (prova de ausência, força média).

## O que procurei
Refiz as consultas direto no site do fabricante (WebFetch, 21/11/2026), pedindo citação literal dos termos:
tray, system tray, menu bar, background, minimize, start at login, launch at startup, open at login, headless, no GUI, service, daemon, keep running when closed, Windows.

Páginas: /en/windows, /en/docs (índice), /en/docs/environments, /en/docs/routines, /en/docs/troubleshooting, /en/changelog (inteiro, em duas partes: 0-100000 e 100000-128081).
Também uma busca web (WebSearch) por "Maestri themaestri.app Windows tray / start at login / background / headless".

## O que achei
1. /en/windows: único "background" é sobre Computer Use: "They work in other apps in the background". Nada de bandeja, login, headless. (observado)
2. /en/docs/environments: "Maestri does not install a daemon on the server." Sessão persistente "keeps an agent's process alive inside a tmux session instead of tying it to the terminal window". Isso é sobre o processo do agente, não sobre o app sem janela. Windows só aparece ligado a WSL. (observado)
3. /en/docs/routines: "run in the background while you focus on deeper work". Não diz se o app pode estar fechado ou minimizado. (observado; ambíguo)
4. /en/docs/troubleshooting: seções de Windows tratam de Smart App Control e Codex. Nenhuma de bandeja, login ou janela fechada. (observado)
5. Changelog inteiro: tray, menu bar, minimize, start/launch/open at login, keep running when closed = NONE. "headless" só em 0.60.0 (18/11/2026): Maestri Box, edição headless para Linux. (observado)
6. Índice /en/docs: nenhuma página com nome ligado a bandeja ou inicialização. (observado)
7. Busca web: nada do themaestri.app; só projetos homônimos ("Maestro") de terceiros. (observado)

## O que não achei
Qualquer documentação pública de modo bandeja, iniciar com o Windows, ou headless no Windows. Desenho: termos acima, nas 6 páginas citadas e changelog completo.

## Limites (Não sei)
- WebFetch resume a página com um modelo pequeno; ausência por resumo não é prova forte.
- Não abri todas as páginas de docs (ex.: canvas, shortcuts, workspaces, maestro, wire, ombro).
- Não verifiquei o app instalado (app.asar) — documentação ≠ comportamento. Pode existir função não documentada.
- A frase de rotinas "in the background" é ambígua.
