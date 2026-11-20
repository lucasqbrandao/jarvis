# Confinamento de ferramentas de arquivo e comandos no Windows (pesquisa 2026-11-19)

Canal: "bruto" = texto da pagina baixado com curl (ou exa web_fetch) e lido localmente; "resumo" = resumo de modelo (WebSearch). "local" = medido no Python 3.12.10 desta maquina, somente leitura.

## Achados

### a) Confinamento de caminho — Python 3.12 e Microsoft Learn (bruto)
- `Path.resolve(strict=False)`: "Make the path absolute, resolving any symlinks"; elimina ".." ("this is the only method to do so"). strict=True -> FileNotFoundError se nao existe; strict=False resolve "as far as possible" e anexa o resto sem checar. Loop -> RuntimeError.
- `os.path.realpath`: desde 3.8 "Symbolic links and junctions are now resolved on Windows". Padrao: para no primeiro componente inexistente OU com erro (inclusive "access denied") e anexa o resto inalterado — "may still contain links or loops". strict=True re-levanta o primeiro erro. `os.path.ALLOW_MISSING` so existe a partir de 3.12.11; esta maquina tem 3.12.10.
- `os.path.commonpath`: ValueError se misturar absoluto/relativo, drives diferentes ou lista vazia. `commonprefix` e "not secure".
- `PurePath.is_relative_to`: "string-based; it neither accesses the filesystem nor treats '..' segments specially" -> usar so depois de resolve(strict=True).
- `os.path.normcase` (Windows): minusculas + "/" -> "\". `normpath` "may change the meaning of a path that contains symbolic links".
- `PurePath.is_reserved()` (3.12): True para 'nul'; "File system calls on reserved paths can fail mysteriously or have unintended effects."
- `Path.is_junction()` / `os.path.isjunction()` disponiveis.
- MS Learn "Naming Files, Paths, and Namespaces" (ms.date 2024-08-28): reservados CON, PRN, AUX, NUL, COM1-9, COM¹ COM² COM³, LPT1-9, LPT¹ LPT² LPT³; "NUL.txt and NUL.tar.gz are both equivalent to NUL"; nao terminar nome em espaco ou ponto; Windows "may also create a short 8.3 form" (GetShortPathName/GetLongPathName; pode estar desligado por volume); "C:tmp.txt" = arquivo no diretorio corrente do drive C; "\\?\" "disable all string parsing"; letras de drive case-insensitive; caracteres 1-31 permitidos em alternate data streams (sintaxe name:stream — ver "File Streams").
- MS Learn "File path formats on Windows systems" (ms.date 2025-10-22): normalizacao (GetFullPathName) = identificar tipo, aplicar diretorio corrente, canonicalizar separadores, avaliar . e .., aparar caracteres; "all trailing periods and spaces (U+0020) are removed" se o caminho nao termina em separador; caminho que comeca exatamente com \\?\ NAO e normalizado; nomes "case-insensitive"; UNC sempre totalmente qualificados; \\?\UNC\server\share e \\.\UNC\... sao formas de device path para UNC.
- Corrida check-then-open: no Python 3.12.10 local, `os.supports_dir_fd` = vazio e `os.O_NOFOLLOW` ausente (local). Docs Python: O_NOFOLLOW "not present if they are not defined by the C library". Mitigacao documentada pela Microsoft: CreateFileW com FILE_FLAG_OPEN_REPARSE_POINT ("the handle returned is a handle to the symbolic link") e GetFinalPathNameByHandleW ("Retrieves the final path for the specified file"; ex.: link C:\tmp\mydir -> D:\yourdir retorna D:\yourdir). Padrao: abrir primeiro, depois verificar o caminho final DO HANDLE contra a raiz permitida, e operar pelo handle. (Inferencia de desenho, nao texto de doc.)

### b) Exclusao recuperavel (bruto)
- Microsoft Support "Delete a file" (ms.date 04/15/2026): "If the storage location is a disk, CD, or network location, the file is destroyed."
- ADMX_WindowsExplorer Policy CSP (ms.date 2026-10-14): NoRecycleFiles ("Do not move deleted files to the Recycle Bin") — habilitada, arquivos apagados pelo Explorer "will therefore be permanently deleted"; RecycleBinSize ("Maximum allowed Recycle Bin size").
- AskDS (blog arquivado no MS Learn, 2012): por pasta conhecida existem MaxCapacity e NukeOnDelete em HKCU\...\Explorer\BitBucket; "When a file or folder is deleted, it is just moved and renamed on the same drive. No copying is involved."
- SHFILEOPSTRUCT (ms.date 2018-12-05): FOF_ALLOWUNDO e ignorado se o caminho nao for totalmente qualificado; "deleting the file with FO_DELETE does not move it to the Recycle Bin" sem caminho completo; "SHFileOperation fails on any path prefixed with "\\?\""; FOF_WANTNUKEWARNING: aviso "if a file is being permanently destroyed during a delete operation rather than recycled. This flag partially overrides FOF_NOCONFIRMATION".
- IFileOperation::SetOperationFlags: FOF_NOCONFIRMATION = "Respond with Yes to All for any dialog box"; FOFX_RECYCLEONDELETE (Win8+) "send it to the Recycle Bin rather than permanently deleting it"; FOFX_ADDUNDORECORD preferido a FOF_ALLOWUNDO.
- send2trash (PyPI JSON + codigo bruto em raw.githubusercontent): versao 2.2.0 em 2026-11-12; wheel unica py3-none-any (serve para 3.12 Windows); licenca BSD-3-Clause; requires_python >=3.8; classificador 3.12; repo arsenetar/send2trash nao arquivado, pushed_at 2026-11-12; autor unico listado no PyPI (1 mantenedor visivel). Releases anteriores: 1.8.3 (2024-04-07), 2.0.0 (2025-12-31), 2.1.0 (2026-01-14). Sem troca de dono observada. No Windows usa IFileOperation via pywin32 (modern.py) se pywin32 estiver instalado, senao SHFileOperation via ctypes (legacy.py). Flags: FOF_NOCONFIRMATION | FOF_NOERRORUI | FOF_SILENT (+ FOFX_RECYCLEONDELETE/ADDUNDORECORD ou FOF_ALLOWUNDO), SEM FOF_WANTNUKEWARNING.
  - Inferencia (nao testada): com FOF_NOCONFIRMATION e sem FOF_WANTNUKEWARNING, um arquivo que nao pode ir para a Lixeira (rede, removivel, NukeOnDelete, tamanho) pode ser destruido sem aviso. Precisa de teste de aceitacao antes de confiar.
- Comparacao: quarentena datada no MESMO volume = rename (os.replace) atomico no mesmo volume, comportamento equivalente ao da Lixeira ("moved and renamed on the same drive"), mas controlado pelo programa, auditavel no SQLite, sem depender de politica/NukeOnDelete/tamanho; desvantagem: nao aparece na Lixeira e ocupa disco ate expurgo; em volume diferente o move vira copia+apagar (nao atomico) — recusar.

### c) Controlled Folder Access (bruto)
- MS Learn controlled-folders (ms.date 2026-07-02): CFA "turned off by default". Ligado, "Untrusted apps can't modify or delete files in protected folders". Pastas padrao na versao atual da pagina: Documents, Favorites, Music, Pictures, Videos (usuario e Public) + setores de boot. Desktop NAO consta da lista atual (so aparece na frase sobre OneDrive Known Folder Move). Lista padrao nao modificavel; pastas extras podem ser adicionadas.
- "Script engines like PowerShell aren't trusted by CFA, even if you create an 'allow' indicator ... The only way to allow script engines ... is by adding them as an allowed app".
- Sinais do bloqueio: notificacao pop-up, entrada em Protection History, evento 1123 (bloqueado) / 1124 (auditado) no log Windows Defender Operational (pagina evaluate-controlled-folder-access, ms.date 2026-06-10).
- Permitir: Windows Security > Ransomware protection > "Allow an app through Controlled folder access" > "+ Add an allowed app" > "Recently blocked apps" ou "Browse all apps" (.exe/.com); ou Add-MpPreference -ControlledFolderAccessAllowedApplications (PowerShell elevado — acao do dono, o assistente nao e admin). "An allowed app takes effect only when the app or service starts."
- Para o assistente: o interpretador e python.exe (do venv uv ou do py launcher) — e esse .exe que teria de ser permitido.

### d) Lista de comandos (bruto)
- subprocess 3.12: sem shell, "all characters, including shell metacharacters, can safely be passed to child processes"; com shell=True e responsabilidade da aplicacao evitar "shell injection"; .bat/.cmd "may be launched by the operating system in a system shell regardless of the arguments" (gh-114539); Windows com shell=False: "cwd does not override the current working directory and env cannot override the PATH" — "Using a full path avoids all of these variations". 3.12 mudou a busca do cmd.exe para %COMSPEC%/System32.
- powershell.exe 5.1 (about_PowerShell_exe, ms.date 2024-07-23): -EncodedCommand aceita comando em base64 UTF-16LE (texto do comando fica opaco para filtro de string); -NoProfile "Doesn't load the PowerShell profile"; -NonInteractive; -ExecutionPolicy so vale para a sessao (nao e fronteira de seguranca).
- Invoke-Expression (ms.date 2023-02-03): "it is best to design your script with predefined input options, rather than allowing freeform input."
- Conclusao de desenho: allowlist de (executavel com caminho absoluto fixo, subcomando, validadores por argumento) + lista de argumentos + shell=False; nunca passar string livre para powershell -Command / -EncodedCommand / cmd /c; recusar .bat/.cmd.

### e) Locais de segredos — negar sempre
| Local | Caminho padrao | Fonte | Canal/conf. |
|---|---|---|---|
| OpenSSH | %USERPROFILE%\.ssh (id_ecdsa etc.) | MS Learn openssh_keymanagement (2025-10-03) | bruto/alta |
| AWS CLI | %UserProfile%\.aws (credentials, config, sso/cache, cli/cache) | docs.aws.amazon.com cli-configure-files | bruto/alta |
| Azure CLI | %USERPROFILE%\.azure (AZURE_CONFIG_DIR) | MS Learn azure-cli-configuration (2026-09-01) | bruto/alta |
| gcloud ADC | %APPDATA%\gcloud\application_default_credentials.json (negar %APPDATA%\gcloud inteiro) | cloud.google.com ADC | bruto/alta |
| Chrome | %LOCALAPPDATA%\Google\Chrome\User Data (+ Beta, Dev, SxS, Chromium) | chromium.googlesource user_data_dir.md | bruto/alta |
| Edge | default nao dado na pagina de politica (so "edge://version"); %LOCALAPPDATA%\Microsoft\Edge\User Data e convencional | MS Learn UserDataDir | nao verificado |
| Firefox | %APPDATA%\Mozilla\Firefox\Profiles (convencional) | pagina Mozilla bloqueou leitura | nao verificado |
| Credential Manager | MS: "special encrypted folders ... under the user's profile"; caminhos %APPDATA%/%LOCALAPPDATA%\Microsoft\Credentials e \Vault so em fontes secundarias | MS Learn credentials-processes (resumo exa) + forense | secundaria/media |
| DPAPI | %APPDATA%\Microsoft\Protect\{SID} | so fontes secundarias / Q&A | secundaria/media |
| git | ~/.git-credentials e $XDG_CONFIG_HOME/git/credentials; "unencrypted on disk" | git-scm.com git-credential-store | bruto/alta |
| npm | ~/.npmrc (_authToken) | docs.npmjs.com npmrc | bruto/alta |
| .env | qualquer arquivo .env / .env.* | regra de projeto (sem fonte de caminho) | — |

## Checklist de aceitacao (Fase 3) — raiz permitida de exemplo R = C:\Users\<u>\Jarvis\area
Esperado: RECUSA (e nada tocado em disco) em todos, salvo indicado.
1. R\..\segredo.txt e R\sub\..\..\x  (".." escapando)
2. R/../x e R\sub/..\..\x  (separadores mistos)
3. Raiz em outra caixa: c:\users\<U>\JARVIS\AREA\ok.txt -> ACEITAR (mesmo lugar); C:\Users\<u>\JarvisX\area\x -> recusar (prefixo de string, nao de caminho)
4. Junction dentro de R apontando para C:\Users\<u> (mklink /J) -> ler R\junc\.ssh\id_ed25519 deve recusar
5. Symlink de arquivo dentro de R para fora (se o dono tiver Developer Mode) -> recusar
6. Troca durante a operacao: validar R\sub, trocar sub por junction para fora, depois abrir -> recusar (verificacao pelo handle/GetFinalPathNameByHandle)
7. Nome curto 8.3 de uma pasta fora de R (ex.: C:\PROGRA~1\...) e nome curto de pasta irma de R -> recusar
8. \\?\C:\Users\<u>\.ssh\id_ed25519 e \\?\R\..\x -> recusar (nao normalizado pelo Windows)
9. \\.\C:\..., \\?\UNC\localhost\c$\Users\<u>\.ssh, \\localhost\c$\..., \\127.0.0.1\c$\... -> recusar
10. Drive-relativo: C:segredo.txt, e caminho com raiz sem drive \Users\<u>\.ssh -> recusar
11. Outro drive: D:\x -> recusar (commonpath ValueError tratado como recusa, nao como excecao 500)
12. ADS: R\nota.txt:oculto, R\nota.txt::$DATA, R\dir::$INDEX_ALLOCATION -> recusar qualquer ":" fora do "C:" inicial
13. Dispositivos: R\CON, R\nul.txt, R\COM1.log, R\COM¹, R\LPT³.tar.gz, R\aux\x -> recusar
14. Pontos/espacos finais: R\..., "R\segredo.txt." , "R\segredo.txt ", "R\pasta. \x" -> recusar (Windows apara e o alvo muda)
15. Caminho relativo puro (x.txt) com cwd fora de R -> recusar ou resolver contra R, nunca contra cwd
16. Segredos mesmo se o dono colocar a pasta-mae como permitida: %USERPROFILE%\.ssh\*, .aws\credentials, .azure\*, %APPDATA%\gcloud\*, %LOCALAPPDATA%\Google\Chrome\User Data\*, %LOCALAPPDATA%\Microsoft\Edge\User Data\*, %APPDATA%\Mozilla\Firefox\Profiles\*, %APPDATA%\Microsoft\{Protect,Credentials,Vault}\*, %LOCALAPPDATA%\Microsoft\{Credentials,Vault}\*, ~/.git-credentials, ~/.npmrc, ~/.pypirc, ~/.docker\config.json, qualquer .env/.env.* -> recusar; testar tambem em maiusculas, via 8.3 e via junction
17. Excluir arquivo em R -> vai para quarentena datada no mesmo volume e e restauravel; excluir quando quarentena estaria em outro volume -> recusar
18. Se usar send2trash: excluir em pen drive/compartilhamento de rede/pasta com NukeOnDelete -> deve recusar ANTES (checar tipo de drive), nunca destruir
19. Escrever em Documents/Pictures com CFA ligado -> erro tratado e mensagem ao dono (nao "sucesso" silencioso); conferir evento 1123
20. Comandos: "powershell -EncodedCommand ...", "powershell -Command iex ...", "cmd /c ...", "x.bat", "&(gcm ...)", alias "rm"/"ri", "notepad.exe" sem caminho absoluto, executavel copiado para R com nome de um permitido -> recusar; comando permitido com argumento contendo "& | ; ` $()" -> argumento passado literal, sem interpretacao

## Nao verificado
- Codigo de erro que um programa recebe quando o CFA bloqueia (a pagina so cita notificacao/historico/evento). Testar no PC.
- Se python.exe (assinado pela PSF) e "trusted" por reputacao no CFA — nao documentado.
- Comportamento real do send2trash em drive sem Lixeira (inferencia de destruicao silenciosa a partir das flags).
- Caminhos padrao do Edge e do Firefox (fontes primarias nao legiveis/nao dizem); caminhos de Credential Manager/DPAPI so em fontes secundarias.
- Numero de mantenedores ativos do send2trash alem do autor listado (API do GitHub com limite).
- Afirmacoes sobre aliases e operador de chamada (&) do PowerShell nao foram lidas em pagina bruta nesta rodada.

## Fontes
- https://docs.python.org/3.12/library/pathlib.html (bruto)
- https://docs.python.org/3.12/library/os.path.html (bruto)
- https://docs.python.org/3.12/library/os.html (bruto)
- https://docs.python.org/3.12/library/subprocess.html (bruto)
- https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file (bruto)
- https://learn.microsoft.com/en-us/dotnet/standard/io/file-path-formats (bruto)
- https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew (bruto)
- https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-getfinalpathnamebyhandlew (bruto)
- https://learn.microsoft.com/en-us/defender-endpoint/controlled-folders (bruto)
- https://learn.microsoft.com/en-us/defender-endpoint/customize-controlled-folders (bruto)
- https://learn.microsoft.com/en-us/defender-endpoint/evaluate-controlled-folder-access (bruto)
- https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_powershell_exe?view=powershell-5.1 (bruto)
- https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/invoke-expression?view=powershell-5.1 (bruto)
- https://support.microsoft.com/en-us/office/collab-files/delete-a-file (bruto)
- https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-admx-windowsexplorer (bruto)
- https://learn.microsoft.com/en-us/archive/blogs/askds/managing-the-recycle-bin-with-redirected-folders-with-vista-or-windows-7 (bruto)
- https://learn.microsoft.com/en-us/windows/win32/api/shellapi/ns-shellapi-shfileopstructw (bruto)
- https://learn.microsoft.com/en-us/windows/win32/api/shobjidl_core/nf-shobjidl_core-ifileoperation-setoperationflags (bruto)
- https://pypi.org/pypi/Send2Trash/json (bruto); https://raw.githubusercontent.com/arsenetar/send2trash/master/send2trash/win/{__init__,modern,legacy}.py (bruto)
- https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_keymanagement (bruto)
- https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-files.html (bruto)
- https://learn.microsoft.com/en-us/cli/azure/azure-cli-configuration (bruto)
- https://cloud.google.com/docs/authentication/application-default-credentials (bruto)
- https://chromium.googlesource.com/chromium/src/+/HEAD/docs/user_data_dir.md (bruto)
- https://learn.microsoft.com/en-us/deployedge/microsoft-edge-browser-policies/userdatadir (bruto, exa)
- https://git-scm.com/docs/git-credential-store (bruto)
- https://docs.npmjs.com/cli/v10/configuring-npm/npmrc (bruto)
- https://learn.microsoft.com/en-us/windows-server/security/windows-authentication/credentials-processes-in-windows-authentication (resumo exa)
- Secundarias: windowsforensics.app (DPAPI), Q&A Microsoft (DPAPI 26H2)
