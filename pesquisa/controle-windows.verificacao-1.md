# Verificacao 1 - controle-windows (lente: numeros, datas, negativas)

Data: 2026-11-19. Todos os dados abaixo vieram de canal bruto (curl em JSON/HTML/atom/raw, ou web_fetch_exa com o texto da pagina).

## Lote 1 - PyPI JSON (curl, bruto)
- pywinauto: info.version 0.6.9 (2025-01-06); 1.0.0b1 em 2026-10-15T16:32 (wheel py2.py3-none-any, nao "py3"; lic "BSD 3-clause"; classificadores 3.7..3.14; deps comtypes, pywin32 e injectlib).
- injectlib 0.0.3 (2026-10-10, BSD-3-Clause): "A set of Python modules to inject DLLs into applications" - dependencia NOVA do 1.0.0b1.
- uiautomation 2.0.29 em 2025-08-05; lic "Apache 2.0"; dep comtypes>=1.2.1 (~15,5 meses sem release).
- comtypes 1.5.0 em 2026-11-09; license_expression MIT; py3-none-any; >=3.9.
- PyAutoGUI 0.9.54 em 2023-05-24 (so sdist). keyboard 0.13.5 em 2020-03-23. mouse 0.7.1 em 2020-01-01. pynput 1.8.2 em 2026-05-12, LGPLv3 (depende de six).
- pycaw 20260927 (2026-09-26): requires comtypes>=1.4.8, psutil>=5.9.0. pyvda 0.6.0: requires comtypes.
- monitorcontrol 4.2.0 em 2026-01-03; MIT; unica dep pyudev com sys_platform != win32.
- psutil 7.2.2 em 2026-01-28; BSD-3-Clause; psutil-7.2.2-cp37-abi3-win_amd64.whl existe.
- winrt-runtime 4.2.0 em 2026-11-17 (>=3.11, cp312 win_amd64).
- winrt-Windows.Devices.Radios: versao atual "4!10.0.28000.2957" (2026-10-31) - esquema com epoch; requer winrt-runtime>=4.0.0,<5.
- Windows-Toasts 1.3.1 em 2025-05-06 (~18,5 meses); fixa winrt-*~=3.0. winotify 1.1.0 em 2022-02-07.

## Lote 2 - GitHub (API anonima esgotada; usados commits.atom, HTML e raw)
- boppreh/mouse: "This repository was archived by the owner on Feb 13, 2026. It is now read-only."
- boppreh/keyboard: nao arquivado; ultimo commit 2023-01-31; README: "This project is currently unmaintained."
- asweigart/pyautogui: ultimo commit 2023-06-07.
- moses-palmer/pynput: ultimo commit 2026-05-12 ("Release 1.8.2"), 20/20 do mesmo autor.
- yinkaisheng/Python-UIAutomation-for-Windows: ultimo commit 2026-06-02; 17/20 do autor. README: "you should run Python as **administrator**. Otherwise uiautomation may fail to enumerate controls or get controls' information on Windows 7 or higher."
- pywinauto: ultimo commit 2026-11-08; feed de 20: junkmd 19, Blues-berry 1. Pagina de commits 15-21/out/2026 (35): dariacher 18, vasily-v-ryabov 11, junkmd 5, airelil 1. zemtsov-artem NAO aparece nessas amostras (so nos agradecimentos da release). Notas da 1.0.0b1 (releases.atom): "Windows default backend is "uia" now. Python 2.7 support is dropped."
- pywinauto/windows/uia_defines.py: comtypes.client.GetModule('UIAutomationCore.dll').
- giampaolo/psutil: commit 2026-11-19 "Doc: improve and trim down 8.0.0 migration doc"; changelog psutil.io: "8.0.0 - unreleased ... introduces breaking API changes" (ordem de campos de cpu_times, enums, Windows < 10 removido, Process.info deprecado).

## Lote 3 - MS Learn (web_fetch_exa, bruto)
- SetForegroundWindow: confere. Nuance: AllowSetForegroundWindow pode ser chamado por "a process that can set the foreground window"; o proprio chamador se qualifica se "received the last input event" ou foi iniciado pelo processo em primeiro plano.
- SendInput: UIPI e falha silenciosa conferem.
- uiauto-securityoverview: confere; Program Files e exemplo de "secure location"; nada acessa IL de sistema.
- Desktops: UAC e Ctrl+Alt+Del -> desktop Winlogon; LocalSystem. "Tela de bloqueio" nao esta nessa pagina, mas Winlogon States diz: no workstation-locked state "a secure desktop is displayed". UAC how-it-works: prompts no secure desktop "by default" (configuravel).
- SetMonitorBrightness: aviso MCCS confere; ~50 ms.
- focus-session: confere literalmente (LAF; DND independente). Classe: introduzida em 10.0.23504.0.
- IVirtualDesktopManager: 3 metodos; texto confere.
- Radio.SetStateAsync / RequestAccessAsync: conferem; capability listada "cellularDeviceControl radios"; "may prompt the user the first time".
- GetSystemTimes / GlobalMemoryStatusEx: existem em Kernel32, conferem.
- Toast: pagina legada (ms.date 2018-05-31) confere a frase do atalho. MAS docs atuais (raw windows-dev-docs, app-notifications-console.md, ms.date 04/08/2026): "For unpackaged apps, Register() automatically sets up the COM server registration ... You don't need to configure COM activation or an AUMID manually." (Windows App SDK AppNotificationManager). A antiga pagina send-local-toast-other-apps hoje da 404 no Learn.
- Administrator protection (Windows 11): "now available with KB5120998. The feature is off by default"; conta admin oculta e isolada, "No auto-elevations".

## Vereditos
C1 confirmada | C2 confirmada | C3 confirmada | C4 confirmada (com ressalva) | C5 imprecisa (wheel py2.py3; 4 autores nao reproduzido exatamente; dep injectlib) | C6 confirmada | C7 confirmada | C8 confirmada | C9 confirmada | C10 confirmada | C11 confirmada | C12 confirmada | C13 imprecisa (requisito de atalho vem de pagina de 2018; rota atual dispensa) | C14 confirmada (psutil 8.0.0 a caminho)

## Nao verificado
- Flag "prerelease" da release 1.0.0b1 no GitHub e contagem de autores em 12 meses (API com limite esgotado).
- Definicao de IAudioEndpointVolume no pycaw (arquivo nao localizado); apoiado so pela dependencia comtypes.
- Comportamento de Radio.SetStateAsync em processo Python nao empacotado (nenhuma pagina oficial trata).
