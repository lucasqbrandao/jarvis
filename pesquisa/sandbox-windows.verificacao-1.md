# Verificacao 1 — sandbox-windows (2026-11-19)

Lente: numeros, datas, negativas. Canal bruto = curl -s da pagina, lido localmente com grep.

## Andamento
- [x] Notas do pesquisador lidas.
- [x] Paginas baixadas (curl) para o scratchpad (pasta dl/, arquivos proprios desta rodada 19:00+; convertidas em texto em dl/v1/).
- API do GitHub: 403 rate limit (IP compartilhado). Status do repo lido pelo HTML de github.com e pelo feed commits/master.atom.

## Vereditos (preenchido conforme leio) — tudo canal bruto
- C1 confirmada. pathlib 3.12: resolve "resolving any symlinks"; ".." "this is the only method to do so"; strict=False "resolved as far as possible and any remainder is appended without checking whether it exists"; is_relative_to "string-based". A parte "so vale depois de resolve(strict=True)" e conclusao de desenho.
- C2 confirmada. os.path 3.12: "evaluated up to the first component that does not exist, is a symlink loop, or whose evaluation raises OSError"; "access denied"; "may still contain links or loops"; "Changed in version 3.12.11: The ALLOW_MISSING value". Local: 3.12.10, hasattr(os.path,'ALLOW_MISSING') = False.
  - Extra: python.org/downloads/release/python-31211: release 2025-06-03, security release SOURCE-ONLY; "Python 3.12.10 was the last full bugfix release of Python 3.12 with binary installers"; superseded por 3.12.16 (2026-10-25). Docs 3.13: ALLOW_MISSING desde 3.13.4.
- C3 confirmada. commonpath: ValueError "both absolute and relative pathnames, if paths are on different drives, or if paths is empty". commonprefix: "character at a time" / "not secure".
- C4 confirmada. file-path-formats (ms.date 2025-10-22, updated_at 2026-08-04): lista de normalizacao; "all trailing periods and spaces (U+0020) are removed"; "Unless the path starts exactly with \\?\ ... it is normalized".
- C5 confirmada. naming-a-file (ms.date 2024-08-28): lista de reservados com COM¹²³/LPT¹²³; "NUL.txt and NUL.tar.gz are both equivalent to NUL"; "C:tmp.txt"; 8.3 alias "may also create".
- C6 confirmada (com ressalvas). Local: O_NOFOLLOW ausente, supports_dir_fd vazio. GetFinalPathNameByHandleW (ms.date 2018-12-05): "A final path is the path that is returned when a path is fully resolved"; com VOLUME_NAME_DOS retorna com prefixo "\\?\"; em SMB pode falhar com ERROR_ACCESS_DENIED. CreateFileW: FILE_FLAG_OPEN_REPARSE_POINT -> "handle to the symbolic link" (vale para o arquivo aberto, nao para componentes intermediarios).
- C7 imprecisa. Pagina (ms.date 04/15/2026) e artigo de ajuda do OFFICE ("Applies To Excel/Word/PowerPoint..."), e diz "a disk, CD, or network location" — a palavra "removivel" nao esta no texto. NoRecycleFiles confirmado na CSP ADMX_WindowsExplorer (ms.date 2026-10-14), que e outra URL.
- C8 confirmada. SHFILEOPSTRUCTW (ms.date 2018-12-05): FOF_ALLOWUNDO ignorado sem caminho completo; FO_DELETE sem caminho completo nao vai para a Lixeira; FOF_WANTNUKEWARNING literal. Obs.: a pagina renderizada mostra literalmente `prefixed with "\?"` (barras perdidas na renderizacao).
- C9 confirmada. PyPI JSON: 2.2.0, wheel py3-none-any enviado 2026-11-12T00:35:18Z, license_expression BSD-3-Clause, requires_python >=3.8, 1 autor. modern.py: linha de flags identica ao trecho. legacy.py: FOF_ALLOWUNDO|FOF_NOCONFIRMATION|FOF_NOERRORUI|FOF_SILENT. Repo: HTML sem aviso de arquivado, commits em 2026-11-12 (feed atom). CHANGES.rst data 2.2.0 como 2026/11/11 (fuso). pywin32 so vem com o extra "nativelib" -> instalacao padrao usa legacy.py (SHFileOperation).
  - 2.2.0 corrige o advisory GHSA-fgv9-r74r-hqmx (falha de validacao de caminho, so Linux/XDG).
- C10 imprecisa. Trecho do AskDS (2012, Vista/7, arquivo) confirmado. Mas: os.replace/os.rename em volumes diferentes FALHAM ("may fail if src and dst are on different filesystems"); copia+exclusao e do shutil.move / MOVEFILE_COPY_ALLOWED. "Atomico" vem da doc do Python ("POSIX requirement"); a pagina MoveFileExW nao promete atomicidade.
- C11 confirmada. controlled-folders (ms.date 2026-07-02): "CFA is turned off by default"; lista Documents/Favorites/Music/Pictures/Videos + Public (Documents, Music, Pictures, Videos) + boot sectors; Desktop so na nota do OneDrive; frase dos script engines literal. Evento 1123 esta na pagina evaluate-controlled-folder-access (ms.date 2026-06-10).
- C12 confirmada. customize-controlled-folders (ms.date 2026-08-31): caminho real = Virus & threat protection > Manage settings > Manage controlled folder access > painel Ransomware protection > Allow an app... > + Add an allowed app > Recently blocked apps / Browse all apps (.exe ou .com). Add-MpPreference em PowerShell elevado. "takes effect only when the app or service starts" esta na pagina controlled-folders. App do Windows Security so tem On/Off (sem Audit).
- C13 imprecisa. subprocess 3.12: a frase sobre cwd/env vale so para a BUSCA do executavel ("when resolving or searching for the executable path with shell=False, cwd does not override ... env cannot override the PATH"); cwd e env continuam valendo para o processo filho. Resto confirmado (.bat/.cmd, metacaracteres, EncodedCommand base64 UTF-16LE).
- C14 confirmada. Chromium user_data_dir.md (lido em base64 decodificado); .ssh (MS Learn 2025-10-03); %UserProfile%\.aws; %USERPROFILE%\.azure (2026-09-01); %APPDATA%\gcloud\application_default_credentials.json; ~/.git-credentials "stored in plaintext"; ~/.npmrc _authToken.

## Revisao apos segunda rodada de leitura
- C11 passa a IMPRECISA: support.microsoft.com "Virus and Threat Protection in the Windows Security App" (Applies To Windows 11/10, ms.date 01/14/2026) diz: "By default, Controlled Folder Access protects common folders such as Documents, Pictures, Videos, Music, and Desktop". A pagina do Defender for Endpoint (2026-07-02) nao lista Desktop. Fontes oficiais divergem -> tratar Desktop como possivelmente protegido e conferir no PC: (Get-MpPreference).ControlledFolderAccessDefaultProtectedFolders (elevado, so com CFA ligado) ou lista no app.
- URLs do CFA citadas redirecionam (1 salto) para: controlled-folder-access-overview, controlled-folder-access-configure, controlled-folder-access-monitor.
- Busca por fonte oficial sobre "removivel/rede nao tem Lixeira": so achei respostas do Microsoft Q&A (comunidade), nao documentacao. C7 segue imprecisa.

## Omissoes (lidas em canal bruto)
1. Python 3.12.11+ e so codigo-fonte (sem instalador Windows); 3.12.10 foi o ultimo com instalador; 3.12.16 saiu em 2026-10-25; ALLOW_MISSING em 3.13 desde 3.13.4. https://www.python.org/downloads/release/python-31216/ ; https://docs.python.org/3.13/library/os.path.html
2. send2trash: requires_dist poe pywin32 so no extra "nativelib"; sem ele usa legacy.py (SHFileOperation + GetShortPathNameW). 2.2.0 tem 7 dias e corrige GHSA-fgv9-r74r-hqmx (Linux). https://pypi.org/pypi/Send2Trash/json
3. CreateProcessW: sem caminho, busca primeiro "The directory from which the application loaded" e "The current directory for the parent process", depois System32/Windows/PATH. https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw
4. CFA: app Windows Security so On/Off; Audit Mode (evento 1124) so por Set-MpPreference -EnableControlledFolderAccess AuditMode (elevado). https://learn.microsoft.com/en-us/defender-endpoint/controlled-folder-access-configure
5. Nomes reservados: docs 3.13 os.path.isreserved citam tambem CONIN$ e CONOUT$, dois-pontos, curingas, e avisam que as regras "change over time in various Windows releases". https://docs.python.org/3.13/library/os.path.html
   Extra: MoveFileExW — "When moving a directory, the destination must be on the same drive".

## Limites desta verificacao
- API do GitHub indisponivel (403 rate limit); status "nao arquivado" inferido do HTML do repo + feed de commits (2026-11-12).
- Nenhum teste de comportamento foi feito no PC (so leitura de atributos do Python local).
