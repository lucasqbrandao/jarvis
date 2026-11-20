# Controle do Windows 11 a partir de Python 3.12 local

Data da pesquisa: 2026-11-19. Canal de cada dado indicado (bruto = texto/JSON da propria fonte; resumo = sumario de modelo).

## Achados

### Pacotes (regra 5) - fonte: PyPI JSON (curl, bruto) + GitHub API/Atom (curl, bruto)

| Pacote | Repo | Ultima release (PyPI) | Roda em Win/Py3.12 | Licenca | Ultimo commit branch padrao | Mantenedores visiveis (feed de 20 commits) | Alerta |
|---|---|---|---|---|---|---|---|
| pywinauto | github.com/pywinauto/pywinauto | 0.6.9 em 2025-01-06 | wheel py2.py3-none-any | BSD-3 | 2026-11-08 | dariacher, junkmd, zemtsov-artem, vasily-v-ryabov (100+ commits/12m) | Estavel parada ha ~22 meses, MAS 1.0.0b1 (pre-release) em 2026-10-15; repo ativo |
| uiautomation | github.com/yinkaisheng/Python-UIAutomation-for-Windows | 2.0.29 em 2025-08-05 | wheel py3-none-any | Apache-2.0 | 2026-06-02 | 1 (yinkaisheng, 17/20) | SEM RELEASE HA ~15 MESES; mantenedor unico |
| comtypes | github.com/enthought/comtypes | 1.5.0 em 2026-11-09 | wheel py3-none-any, >=3.9 | MIT | 2026-11-19 | junkmd (20/20) | ativo |
| PyAutoGUI | github.com/asweigart/pyautogui | 0.9.54 em 2023-05-24 | so sdist (puro Python) | BSD | 2023-06-07 | 1 (asweigart) | PARADO: ~3,5 anos sem release |
| pynput | github.com/moses-palmer/pynput | 1.8.2 em 2026-05-12 | wheel py2.py3-none-any | LGPLv3 | 2026-05-12 | 1 (moses-palmer) | ativo, mantenedor unico |
| keyboard | github.com/boppreh/keyboard | 0.13.5 em 2020-03-23 | wheel py3-none-any | MIT | 2023-01-31 (pushed_at 2026-07 em outro ramo) | 1 | PARADO: ~6,7 anos sem release |
| mouse | github.com/boppreh/mouse | 0.7.1 em 2020-01-01 | wheel py2.py3 | MIT | - | - | ARQUIVADO (archived=true) |
| pycaw | github.com/AndreMiras/pycaw | 20260927 em 2026-09-26 | wheel py3-none-any, >=3.10 | MIT | 2026-11-06 | AndreMiras + dependabot | ativo |
| monitorcontrol | github.com/newAM/monitorcontrol | 4.2.0 em 2026-01-03 | wheel py3-none-any | MIT | 2026-10-23 | newAM + dependabot | ativo (release ha ~10,5 meses) |
| screen-brightness-control | github.com/Crozzers/screen_brightness_control | 0.27.2 em 2026-06-01 | py3-none-any | MIT | nao verificado | nao verificado | ativo |
| winotify | github.com/versa-syahptr/winotify | 1.1.0 em 2022-02-07 | py3-none-any | MIT | 2022-07-26 | 1 | PARADO: ~4,8 anos |
| Windows-Toasts | github.com/DatGuy1/Windows-Toasts | 1.3.1 em 2025-05-06 | py3-none-any, >=3.9 | Apache-2.0 (GitHub) | 2025-05-06 (pushed 2025-11) | DatGuy1 + dependabot | SEM RELEASE HA ~18 MESES |
| psutil | github.com/giampaolo/psutil | 7.2.2 em 2026-01-28 | wheel cp37-abi3-win_amd64 | BSD-3 | 2026-11-19 | giampaolo (20/20) | ativo (release ha ~10 meses) |
| pywin32 | github.com/mhammond/pywin32 | 312 em 2026-06-04 | wheel cp312-win_amd64 | PSF | nao verificado | nao verificado | ativo |
| pyvda | github.com/mrob95/py-VirtualDesktopAccessor | 0.6.0 em 2026-07-14 | py3-none-any | MIT | nao verificado (repo movido) | nao verificado | usa API nao documentada |
| mss | github.com/BoboTiG/python-mss | 10.2.0 em 2026-04-23 | py3-none-any | MIT | nao verificado | nao verificado | ativo |
| winrt-runtime (pywinrt) | github.com/pywinrt/pywinrt | 4.2.0 em 2026-11-17 | wheel cp312-win_amd64, >=3.11 | MIT | 2026-11-19 | nao verificado | ativo; winsdk (1.0.0b10, 2023) e o antecessor parado |
| PyWinCtl | github.com/Kalmat/PyWinCtl | 0.4.1 em 2024-09-23 | py3-none-any | BSD | pushed 2026-07 | nao verificado | SEM RELEASE HA ~26 MESES |

### Microsoft Learn (web_fetch_exa, bruto)

- SetForegroundWindow: restrito. So funciona se (todas) app desktop, sem LockSetForegroundWindow, sem menu ativo; e (alguma) timeout do foreground lock expirou, chamador e o processo em primeiro plano, foi iniciado por ele, nao ha janela em primeiro plano, chamador recebeu o ultimo evento de entrada, ou depuracao. "It is possible for a process to be denied the right ... even if it meets these conditions." Sem sucesso, o Windows pisca o botao da barra de tarefas. Rota suportada: o processo em primeiro plano chama AllowSetForegroundWindow(pid). Implicacao: o painel FastAPI (navegador em primeiro plano) nao concede isso; o assistente deve esperar falha e tratar (ex.: piscar / avisar), nao "forcar".
- SendInput: "This function is subject to UIPI. Applications are permitted to inject input only into applications that are at an equal or lesser integrity level." Falha por UIPI e silenciosa: "neither GetLastError nor the return value will indicate the failure was caused by UIPI blocking."
- UI Automation / UIPI (Security Considerations for Assistive Technologies): app sem uiAccess roda em medium IL e "cannot access elevated ("medium+" IL) process UI". uiAccess exige assinatura Authenticode, instalacao em local seguro (Program Files) e manifesto; mesmo com uiAccess, usuario nao-admin fica em medium+ e nao acessa UI elevada. Nada acessa UI no IL de sistema (desktop do UAC) exceto processo SYSTEM no desktop UAC. O prompt de UAC e a tela de logon rodam em IL mais alto justamente para impedir simulacao de entrada.
- LockWorkStation: so de processo no desktop interativo; retorno nao-zero significa so "iniciado"; nao ha funcao para saber se esta bloqueado; usar WTSRegisterSessionNotification.
- SetSuspendState(bHibernate=False...): exige privilegio SE_SHUTDOWN_NAME (habilitar via AdjustTokenPrivileges); bForce "has no effect".
- IVirtualDesktopManager: so 3 metodos - GetWindowDesktopId, IsWindowOnCurrentVirtualDesktop, MoveWindowToDesktop. Nao ha metodo documentado para criar, trocar, listar ou remover desktops; o texto diz que apps "should avoid automatically switching the user from one virtual desktop to another". (pyvda usa interfaces internas nao documentadas.)
- WmiMonitorBrightness (root\wmi): todas as propriedades Read-only (CurrentBrightness etc.). A pagina NAO diz "so laptop" (verificado no texto bruto). Ajuste via WMI e outra classe (WmiMonitorBrightnessMethods - nao aberta).
- SetMonitorBrightness (Dxva2, DDC/CI via MCCS sobre I2C): aviso oficial: "Many monitors don't fully implement that standard"; nao recomendado para monitores arbitrarios sem validacao fisica; ~50 ms por chamada. Esta e a rota zero-install para monitor externo (ctypes em dxva2.dll).
- Focus (Windows.UI.Shell.FocusSessionManager): ler IsFocusActive e evento IsFocusActiveChanged e permitido; TryStartFocusSession e DeactivateFocus sao Limited Access Feature (exigem token de desbloqueio aprovado pela Microsoft). Focus != Do Not Disturb: DND pode ser ligado independentemente. Pagina de classe: introduzido em 10.0.23504.0 (Insider), contrato UniversalApiContract v15.
- Radios (Windows.Devices.Radios.Radio): SetStateAsync liga/desliga Wi-Fi/Bluetooth "subject to user permission, hardware capabilities, and system policy"; RequestAccessAsync pode mostrar consentimento na primeira vez; enumerar e ler estado nao precisa de permissao. Capability listada: radios. Rota Python: pacotes winrt-* (pywinrt). Comportamento em app desktop nao empacotado: nao verificado.
- IAudioEndpointVolume (Core Audio): controla volume mestre do endpoint; a Microsoft avisa sobre efeitos disruptivos e que tipicamente o usuario controla pelo Sndvol.exe. pycaw empacota isso via comtypes.

- Desktops (winstation): mensagens de janela so entre processos no mesmo desktop; so o "input desktop" recebe entrada; Ctrl+Alt+Del e o dialogo UAC trocam para o desktop Winlogon, cujo descritor de seguranca so admite contas muito restritas (LocalSystem) - apps comuns nao acessam nem trocam de desktop enquanto ele esta ativo. Implicacao: com prompt UAC ou tela de bloqueio na frente, o assistente nao clica, nao digita, nao le UIA.
- SetProcessDpiAwarenessContext: Microsoft recomenda declarar no manifesto, nao por API; chamada falha com ERROR_ACCESS_DENIED se ja definido (manifesto ou chamada anterior); default = UNAWARE. Relevante para coordenadas em multiplos monitores (SetWindowPos/MoveWindow).
- EnumWindows: lista janelas top-level; desde Windows 8 so de apps desktop.
- GlobalMemoryStatusEx / GetSystemTimes: memoria e tempos de CPU (idle/kernel/user, kernel inclui idle) via kernel32, sem pacote.
- Captura de tela zero-install: GDI BitBlt em DC compativel (pagina "Capturing an Image").
- schtasks.exe: cria/consulta/executa tarefas; /SC aceita MINUTE..ONLOGON, ONIDLE, ONEVENT.
- Toasts de app desktop nao empacotado: "Without a valid shortcut installed in the Start screen or in All Programs, you cannot raise a toast notification from a desktop app." (atalho com System.AppUserModel.ID). O AUMID deve ser passado em cada CreateToastNotifier.

### Python / PowerShell (curl, bruto)
- os.startfile (docs 3.12): abre com o app associado, como duplo clique no Explorer; usa ShellExecute; retorna logo, sem esperar nem codigo de saida.
- shutil.disk_usage: total/used/free em bytes.
- Get-Clipboard (Microsoft.PowerShell.Management, PowerShell 5.1): "Gets the current Windows clipboard entry" (Set-Clipboard existe no mesmo modulo; nao aberto).

### Pacotes - detalhes adicionais (bruto)
- pywinauto 1.0.0b1 publicado no PyPI em 2026-10-15 (pre-release; pip so instala com --pre). Notas da release: "Windows default backend is "uia" now", Python 2.7 removido, backends wpf/qt5/qt6/atspi/ax em qualidade beta. Classificadores ate Python 3.14. Depende de comtypes, pywin32 e injectlib. Ultima estavel: 0.6.9 (2025-01-06). README: "this is a hobby project for all of us".
- uiautomation: README diz que o autor desenvolve "in my spare time and for my personal use" e recomenda rodar Python como administrador (senao pode falhar ao enumerar controles) - conflita com o desenho nao-admin; depende de comtypes>=1.2.1.
- pycaw depende de comtypes>=1.4.8 e psutil>=5.9.0.
- Windows-Toasts fixa winrt-*~=3.0 enquanto winrt-runtime atual e 4.2.0 (2026-11-17) - possivel conflito com outros pacotes winrt na mesma venv.
- winotify: README "No dependencies ... all you need is PowerShell" (gera toast via PowerShell).
- monitorcontrol: sem dependencias no Windows (MCCS sobre DDC/CI).
- screen-brightness-control: depende de wmi, pywin32 e pypiwin32 no Windows.
- pyvda: depende de comtypes; README: "The build is currently failing due to a lack of windows runners."
- mss: pura ctypes, sem dependencias de runtime.

## Tabela

| Funcao | Rota zero-install | Rota biblioteca | Limite / risco | Fonte |
|---|---|---|---|---|
| Listar janelas | ctypes EnumWindows + GetWindowText | pywinauto, uiautomation | so top-level de apps desktop | MS Learn EnumWindows |
| Janela em primeiro plano (ler) | ctypes GetForegroundWindow | idem | - | (pagina nao aberta) |
| Trazer janela para frente | ctypes SetForegroundWindow / AllowSetForegroundWindow (pelo processo em foco) | pywinauto set_focus (usa o mesmo mecanismo) | pode ser negado mesmo cumprindo condicoes; Windows pisca a barra | MS Learn SetForegroundWindow |
| Mover/redimensionar entre monitores | ctypes SetWindowPos/MoveWindow + DPI Per-Monitor v2 | pywinauto, PyWinCtl (sem release ha 26 meses) | DPI-awareness: preferir manifesto; python.exe nao controlado por nos | MS Learn SetProcessDpiAwarenessContext |
| Abrir arquivo com app padrao / lancar programa | os.startfile, subprocess, Start-Process | - | startfile nao espera nem da codigo de saida | docs.python.org os.startfile |
| Bloquear estacao | ctypes LockWorkStation | - | retorno so indica "iniciado" | MS Learn LockWorkStation |
| Suspender | ctypes powrprof SetSuspendState(False,...) | - | exige SE_SHUTDOWN_NAME; risco de perda de trabalho = vermelho | MS Learn SetSuspendState |
| CPU/memoria/disco/processos | GetSystemTimes, GlobalMemoryStatusEx, shutil.disk_usage; tasklist/Get-Process | psutil 7.2.2 (wheel abi3 win_amd64, BSD-3, ativo) | - | MS Learn; PyPI |
| Clicar/digitar por elemento | comtypes direto em UIAutomationCore | pywinauto (uia), uiautomation | UIPI: nao alcanca janelas elevadas; nada no desktop seguro | MS Learn uiauto-securityoverview |
| Entrada sintetica | ctypes SendInput | pynput (ativo), pyautogui (parado 2023), keyboard (parado 2020), mouse (arquivado) | falha silenciosa por UIPI | MS Learn SendInput |
| Volume mestre/mudo | comtypes + IAudioEndpointVolume | pycaw (ativo, 2026-09) | MS: efeito disruptivo; usuario controla via Sndvol | MS Learn IAudioEndpointVolume |
| Brilho monitor externo | ctypes dxva2 SetMonitorBrightness (DDC/CI) | monitorcontrol 4.2.0, screen-brightness-control 0.27.2 | MCCS mal implementado em muitos monitores; validar fisicamente | MS Learn SetMonitorBrightness |
| Brilho WMI | WmiMonitorBrightness (leitura) | - | propriedades read-only; set e outra classe | MS Learn WmiMonitorBrightness |
| Wi-Fi/Bluetooth | - (WinRT nao e acessivel por ctypes simples) | winrt-Windows.Devices.Radios (pywinrt) | consentimento do usuario, politica e hardware podem negar | MS Learn Radio.SetStateAsync |
| Focus / Nao perturbe | - | winrt-Windows.UI.Shell | ler: ok; iniciar/encerrar: Limited Access Feature (token Microsoft); DND != Focus | MS Learn FocusSessionManager |
| Desktops virtuais | comtypes IVirtualDesktopManager | pyvda (API interna, build falhando) | oficial: so consultar e mover janela; sem trocar/criar | MS Learn IVirtualDesktopManager |
| Notificacao toast | PowerShell + WinRT (winotify faz isso) | windows-toasts (sem release ha 18 meses), winotify (parado 2022) | app desktop precisa de atalho no Iniciar com AUMID | MS Learn enable-desktop-toast |
| Captura de tela | ctypes GDI BitBlt | mss 10.2.0 (ativo) | regra do projeto: so com consentimento | MS Learn Capturing an Image |
| Clipboard | Get-Clipboard/Set-Clipboard (PS 5.1), ctypes OpenClipboard | pyperclip 1.11.0 | dado sensivel | MS Learn Get-Clipboard |
| Agendamento | schtasks.exe | - | tarefas persistentes = configuracao permanente | MS Learn schtasks |

## Nao verificado
- Rota PowerShell 5.1 embutida para volume mestre (nao ha cmdlet conhecido; nao confirmado em fonte Microsoft).
- Se WmiMonitorBrightness funciona em monitores externos (a pagina nao diz "so laptop"; o consenso de foruns diz que so paineis integrados - nao confirmado em fonte primaria).
- API documentada para ligar/desligar modo escuro (so leitura via UISettings; troca via registro AppsUseLightTheme nao documentada como API) - paginas nao abertas.
- Se Radio.RequestAccessAsync/SetStateAsync funcionam em processo Python desktop nao empacotado (sem identidade de pacote).
- Que pyvda usa interfaces COM internas/nao documentadas (afirmacao comum, nao lida no README).
- Se python.exe 3.12 declara DPI awareness no manifesto.
- GetForegroundWindow, SetWindowPos, AllowSetForegroundWindow: paginas proprias nao abertas (citadas via pagina de SetForegroundWindow).
- Numero de mantenedores do pywin32, mss, screen-brightness-control, pyvda (API do GitHub limitou taxa).

## Fontes
- https://pypi.org/pypi/NOME/json (curl, bruto), 2026-11-19
- https://api.github.com/repos/OWNER/REPO (curl, bruto); https://github.com/OWNER/REPO/commits.atom e releases.atom (curl, bruto)
- https://github.com/pywinauto/pywinauto/releases/tag/1.0.0b1 (curl, bruto)
- MS Learn (web_fetch_exa, bruto): nf-winuser-setforegroundwindow; nf-winuser-sendinput; winauto/uiauto-securityoverview; nn-shobjidl_core-ivirtualdesktopmanager; wmicoreprov/wmimonitorbrightness; nf-highlevelmonitorconfigurationapi-setmonitorbrightness; nf-winuser-lockworkstation; nf-powrprof-setsuspendstate; windows-app-sdk/applifecycle/focus-session; windows.devices.radios.radio.setstateasync; radio.requestaccessasync; nn-endpointvolume-iaudioendpointvolume; winstation/desktops; user-account-control/how-it-works; nf-winuser-setprocessdpiawarenesscontext; nf-winuser-enumwindows; nf-sysinfoapi-globalmemorystatusex; nf-processthreadsapi-getsystemtimes; gdi/capturing-an-image; taskschd/schtasks; shell/enable-desktop-toast-with-appusermodelid
- MS Learn (web_search_exa, trecho de busca): uwp/api/windows.ui.shell.focussessionmanager (Limited Access Feature)
- docs.python.org/3.12/library/os.html e shutil.html (curl, bruto); learn.microsoft.com powershell get-clipboard 5.1 (curl, bruto)
- READMEs (bruto): pywinauto, Python-UIAutomation-for-Windows, winotify, Windows-Toasts, py-VirtualDesktopAccessor
