"""Sonda descartável do Maestri Wire, para Windows.

Perguntas que ela responde: o Wire atende neste PC com a janela do Maestri
aberta e com ela escondida na bandeja? Um script consegue ver os workspaces
e os terminais? E, num terminal DE TESTE, dá para mandar uma frase e ler a
resposta pelo chat?

Subcomandos: estado, parear, listar, chat-ler, chat-ligar, chat-desligar,
enviar-teste, esquecer. Rode com --help. O 'esquecer' tenta revogar este
aparelho no Maestri antes de apagar o token.

Regras que este arquivo segue:
- Fala só com este computador: 127.0.0.1 primeiro, depois ::1.
- Nunca mostra, registra ou grava em disco o código, a senha ou o token.
  O token vai só para o Cofre do Windows (jarvis/cofre.py).
- As únicas chamadas que mudam algo no Maestri: POST /pair e, SÓ num
  terminal chamado exatamente "Teste Jarvis" e que não seja Maestro,
  PUT .../chat (ligar ou desligar o modo chat) e POST .../prompt com uma
  frase fixa; e DELETE do PRÓPRIO aparelho, no 'esquecer'.
- Nunca toca no terminal do Maestro nem em outro terminal da empresa.

Fontes do protocolo:
- https://www.themaestri.app/en/docs/wire (lido em 2026-11-21).
- Código instalado, C:/Program Files/Maestri/resources/app.asar (0.31.3):
  parsePairRequest, handlePair, infoFor, rotas "/pair", "/api/info",
  "/api/workspaces", ".../feed". O código instalado manda quando discorda.
"""

from __future__ import annotations

import argparse
import base64
import ctypes
import getpass
import hashlib
import http.client
import json
import re
import socket
import ssl
import sys
import time
import urllib.parse
import uuid
from ctypes import wintypes
from pathlib import Path

sys.path.insert(0, "C:/Users/Pichau/projetos/Jarvis")
from jarvis import cofre  # noqa: E402

NOME_COFRE = "Jarvis/maestri-wire-leitura"
ARQUIVO_PINO = Path(__file__).with_name("wire_pino.json")
ENDERECOS = ("127.0.0.1", "::1")
TEMPO = 5.0
NOME_DISPOSITIVO = "Jarvis-sonda-leitura"
# Mesmo identificador em todo pareamento: o Maestri troca o registro antigo
# deste dispositivo pelo novo, em vez de acumular entradas (handlePair).
ID_DISPOSITIVO = "jarvis-wire-sonda"
MAX_CORPO = 8 * 1024 * 1024
# Segunda etapa (com o dono presente): só este terminal recebe algo.
NOME_TESTE = "Teste Jarvis"
FRASE_TESTE = "Teste do Jarvis. Responda só com a palavra: recebido"
ESPERA_RESPOSTA_S = 120
EXE_MAESTRI = "c:\\program files\\maestri\\maestri.exe"

_HEX_LONGO = re.compile(r"[0-9a-fA-F]{32,}")
_ID_TERMINAL = re.compile(r"[0-9A-Fa-f-]{8,64}")


class Falha(Exception):
    """Erro já explicado em português para o dono."""


# ---------------------------------------------------------------- utilidades

def mascarar(texto: str) -> str:
    """Corta em 200 caracteres e esconde sequências de 32+ hex."""
    return _HEX_LONGO.sub("[escondido]", texto)[:200]


def _der_ler(dados: bytes, pos: int) -> tuple[int, int, int, int]:
    """Lê um elemento DER. Devolve (tag, início do conteúdo, fim, início do elemento)."""
    inicio = pos
    tag = dados[pos]
    pos += 1
    tam = dados[pos]
    pos += 1
    if tam & 0x80:
        n = tam & 0x7F
        if n == 0 or n > 4:
            raise Falha("Certificado do servidor em formato inesperado.")
        tam = int.from_bytes(dados[pos:pos + n], "big")
        pos += n
    fim = pos + tam
    if fim > len(dados):
        raise Falha("Certificado do servidor em formato inesperado.")
    return tag, pos, fim, inicio


def spki_do_certificado(der: bytes) -> bytes:
    """Extrai o SubjectPublicKeyInfo (DER) de um certificado X.509 (DER)."""
    _, c0, _, _ = _der_ler(der, 0)          # Certificate
    _, t0, t1, _ = _der_ler(der, c0)        # tbsCertificate
    pos = t0
    tag, _, fim, _ = _der_ler(der, pos)
    if tag == 0xA0:                          # [0] version, opcional
        pos = fim
    # serialNumber, signature, issuer, validity, subject
    for _ in range(5):
        _, _, pos, _ = _der_ler(der, pos)
    tag, _, fim, ini = _der_ler(der, pos)    # subjectPublicKeyInfo
    if tag != 0x30 or fim > t1:
        raise Falha("Certificado do servidor em formato inesperado.")
    return der[ini:fim]


def impressoes(der: bytes) -> dict[str, str]:
    """Impressões digitais (SHA-256) do certificado e da chave pública."""
    spki = hashlib.sha256(spki_do_certificado(der)).digest()
    cert = hashlib.sha256(der).digest()
    return {
        "chave_hex": ":".join(f"{b:02X}" for b in spki),
        "chave_base64": base64.b64encode(spki).decode("ascii"),
        "certificado_hex": ":".join(f"{b:02X}" for b in cert),
    }


def _normalizar_hex(texto: str) -> str:
    return re.sub(r"[^0-9a-f]", "", texto.lower())


# ---------------------------------------------------------------- conexão TLS

def _contexto_tls() -> ssl.SSLContext:
    # O certificado é autoassinado, então a verificação normal não serve.
    # Desligamos ela e, no lugar, FIXAMOS (pinning) o SHA-256 do
    # SubjectPublicKeyInfo (DER) do certificado: a mesma coisa que o Maestri
    # mostra como "Chave de segurança" (32 bytes em hex com dois-pontos) e
    # põe no QR como serverKeyHash (base64). Fonte: docs/wire, parte de TLS.
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    return ctx


def abrir_tls(endereco: str, porta: int) -> ssl.SSLSocket:
    bruto = socket.create_connection((endereco, porta), timeout=TEMPO)
    try:
        return _contexto_tls().wrap_socket(bruto, server_hostname=None)
    except Exception:
        bruto.close()
        raise


def achar_servidor(porta: int) -> tuple[str, bytes]:
    """Tenta 127.0.0.1 e depois ::1. Devolve (endereço que atendeu, certificado DER)."""
    motivos = []
    for endereco in ENDERECOS:
        try:
            s = abrir_tls(endereco, porta)
        except (ConnectionRefusedError, socket.timeout, TimeoutError) as e:
            motivos.append(f"{endereco}: {type(e).__name__}")
            continue
        except ssl.SSLError as e:
            raise Falha(f"Algo atende em {endereco}:{porta}, mas a conexão segura falhou ({mascarar(str(e))}).")
        except OSError as e:
            motivos.append(f"{endereco}: {mascarar(str(e))}")
            continue
        try:
            der = s.getpeercert(binary_form=True)
        finally:
            s.close()
        if not der:
            raise Falha("O servidor não mandou certificado.")
        return endereco, der
    raise Falha(
        f"Nada aceitou conexão na porta {porta} deste computador "
        f"({'; '.join(motivos)}). O Maestri está aberto e com o Wire ligado?"
    )


class ConexaoFixada(http.client.HTTPSConnection):
    """HTTPS que só segue se a chave pública do servidor bate com a fixada."""

    def __init__(self, endereco: str, porta: int, chave_hex: str, tempo: float = TEMPO):
        super().__init__(endereco, porta, timeout=tempo, context=_contexto_tls())
        self._esperada = _normalizar_hex(chave_hex)
        self._tempo = tempo

    def connect(self) -> None:  # noqa: D401
        s = abrir_tls(self.host, self.port)
        der = s.getpeercert(binary_form=True) or b""
        vista = _normalizar_hex(impressoes(der)["chave_hex"]) if der else ""
        if vista != self._esperada:
            s.close()
            raise Falha(
                "A chave de segurança do servidor MUDOU. Parei sem enviar nada. "
                "Se você não trocou nada no Maestri, não continue. "
                "Se trocou, rode 'esquecer' e depois 'parear' de novo."
            )
        s.settimeout(self._tempo)
        self.sock = s


def requisitar(con: http.client.HTTPSConnection, metodo: str, caminho: str,
               token: str | None = None, corpo: dict | None = None) -> tuple[int, bytes]:
    cab = {"Accept": "application/json", "Connection": "close"}
    dados = None
    if token is not None:
        cab["Authorization"] = f"Bearer {token}"
    if corpo is not None:
        dados = json.dumps(corpo).encode("utf-8")
        cab["Content-Type"] = "application/json"
    try:
        con.request(metodo, caminho, body=dados, headers=cab)
        resp = con.getresponse()
        bruto = resp.read(MAX_CORPO + 1)
    except Falha:
        raise
    except (OSError, http.client.HTTPException) as e:
        raise Falha(f"A conversa com o servidor falhou em {metodo} {caminho}: {mascarar(str(e))}")
    finally:
        con.close()
    if len(bruto) > MAX_CORPO:
        raise Falha(f"Resposta grande demais em {caminho}.")
    return resp.status, bruto


def falha_http(caminho: str, status: int, bruto: bytes) -> Falha:
    texto = bruto.decode("utf-8", errors="replace")
    return Falha(f"O servidor respondeu {status} em {caminho}. Corpo (cortado): {mascarar(texto)}")


def ler_json(caminho: str, status: int, bruto: bytes):
    if status != 200:
        raise falha_http(caminho, status, bruto)
    try:
        return json.loads(bruto.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise Falha(f"Resposta de {caminho} não é JSON. Início: {mascarar(bruto.decode('utf-8', 'replace'))}")


# ---------------------------------------------------------------- pino

def ler_pino() -> dict:
    try:
        pino = json.loads(ARQUIVO_PINO.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise Falha("Ainda não há pareamento salvo. Rode 'parear' primeiro.")
    except (OSError, json.JSONDecodeError):
        raise Falha(f"O arquivo {ARQUIVO_PINO.name} está ilegível. Rode 'esquecer' e 'parear' de novo.")
    if not isinstance(pino, dict) or "chave_hex" not in pino:
        raise Falha(f"O arquivo {ARQUIVO_PINO.name} está incompleto. Rode 'esquecer' e 'parear' de novo.")
    return pino


def mostrar_impressoes(endereco: str, porta: int, imp: dict[str, str]) -> None:
    print(f"Quem atendeu: {endereco} (porta {porta}).")
    print("Chave de segurança do servidor (impressão digital SHA-256 da chave pública):")
    print(f"  {imp['chave_hex']}")
    print("Onde o Maestri mostra essa chave: Configurações > aba Wire > Manual > 'Chave de segurança'.")
    print("Ela só aparece lá se existir uma senha de pareamento manual. Sem senha, a prova de que")
    print("este servidor é o Maestri é a conferência pelo Windows, logo abaixo.")
    print(f"(Para referência técnica: mesma chave em base64 = {imp['chave_base64']};")
    print(f" impressão do certificado inteiro = {imp['certificado_hex']}.)")


# ---------------------------------------------------------------- quem escuta

_AF_INET, _AF_INET6 = 2, 23
_TABELA_DE_ESCUTA_COM_PID = 3          # TCP_TABLE_OWNER_PID_LISTENER
_ERRO_BUFFER_PEQUENO = 122             # ERROR_INSUFFICIENT_BUFFER
_CONSULTA_LIMITADA = 0x1000            # PROCESS_QUERY_LIMITED_INFORMATION


class _LinhaV4(ctypes.Structure):      # MIB_TCPROW_OWNER_PID
    _fields_ = [("estado", wintypes.DWORD), ("end_local", wintypes.DWORD),
                ("porta_local", wintypes.DWORD), ("end_remoto", wintypes.DWORD),
                ("porta_remota", wintypes.DWORD), ("pid", wintypes.DWORD)]


class _LinhaV6(ctypes.Structure):      # MIB_TCP6ROW_OWNER_PID
    _fields_ = [("end_local", ctypes.c_ubyte * 16), ("escopo_local", wintypes.DWORD),
                ("porta_local", wintypes.DWORD), ("end_remoto", ctypes.c_ubyte * 16),
                ("escopo_remoto", wintypes.DWORD), ("porta_remota", wintypes.DWORD),
                ("estado", wintypes.DWORD), ("pid", wintypes.DWORD)]


def _pids_que_escutam(familia: int, tipo, porta: int) -> set[int]:
    funcao = ctypes.WinDLL("iphlpapi").GetExtendedTcpTable
    funcao.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD), wintypes.BOOL,
                       wintypes.ULONG, ctypes.c_int, wintypes.ULONG]
    funcao.restype = wintypes.DWORD
    tamanho = wintypes.DWORD(0)
    funcao(None, ctypes.byref(tamanho), False, familia, _TABELA_DE_ESCUTA_COM_PID, 0)
    for _ in range(4):
        area = ctypes.create_string_buffer(max(tamanho.value, ctypes.sizeof(wintypes.DWORD)))
        erro = funcao(area, ctypes.byref(tamanho), False, familia, _TABELA_DE_ESCUTA_COM_PID, 0)
        if erro == 0:
            quantas = wintypes.DWORD.from_buffer(area).value
            linhas = (tipo * quantas).from_buffer(area, ctypes.sizeof(wintypes.DWORD))
            # a porta vem em ordem de rede nos 16 bits baixos
            return {int(l.pid) for l in linhas if socket.ntohs(l.porta_local & 0xFFFF) == porta}
        if erro != _ERRO_BUFFER_PEQUENO:
            break
    raise Falha("Não consegui perguntar ao Windows quem escuta nas portas.")


def _caminho_do_processo(pid: int) -> str | None:
    nucleo = ctypes.WinDLL("kernel32", use_last_error=True)
    nucleo.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    nucleo.OpenProcess.restype = wintypes.HANDLE
    nucleo.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD,
                                                  wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    nucleo.QueryFullProcessImageNameW.restype = wintypes.BOOL
    nucleo.CloseHandle.argtypes = [wintypes.HANDLE]
    nucleo.CloseHandle.restype = wintypes.BOOL
    alca = nucleo.OpenProcess(_CONSULTA_LIMITADA, False, pid)
    if not alca:
        return None
    try:
        area = ctypes.create_unicode_buffer(32768)
        tamanho = wintypes.DWORD(len(area))
        if not nucleo.QueryFullProcessImageNameW(alca, 0, area, ctypes.byref(tamanho)):
            return None
        return area.value
    finally:
        nucleo.CloseHandle(alca)


def conferir_quem_escuta(porta: int) -> bool:
    """Pergunta ao Windows quem escuta na porta. Passa só se for um programa, e ele for o Maestri."""
    pids = _pids_que_escutam(_AF_INET, _LinhaV4, porta) | _pids_que_escutam(_AF_INET6, _LinhaV6, porta)
    caminhos = {pid: _caminho_do_processo(pid) for pid in sorted(pids)}
    print(f"Conferência pelo Windows: {len(pids)} programa(s) escutando na porta {porta}.")
    for pid, caminho in caminhos.items():
        print(f"  PID {pid}: {caminho or 'caminho não informado pelo Windows'}")
    passou = len(pids) == 1 and all((c or "").lower() == EXE_MAESTRI for c in caminhos.values())
    print("  Resultado: PASSOU, é o Maestri instalado e só ele." if passou
          else "  Resultado: NÃO PASSOU. Não é só o Maestri instalado quem escuta nesta porta.")
    return passou


# ---------------------------------------------------------------- subcomandos

def cmd_estado(args) -> None:
    endereco, der = achar_servidor(args.porta)
    print("Sim: algo aceita conexão segura nesta porta.")
    mostrar_impressoes(endereco, args.porta, impressoes(der))
    try:
        conferir_quem_escuta(args.porta)
    except Falha as e:
        print(f"Conferência pelo Windows: não consegui fazer ({e}).")
    try:
        pino = ler_pino()
    except Falha:
        return
    if _normalizar_hex(pino["chave_hex"]) == _normalizar_hex(impressoes(der)["chave_hex"]):
        print("Bate com a chave guardada no pareamento anterior.")
    else:
        print("ATENÇÃO: NÃO bate com a chave guardada no pareamento anterior.")


def cmd_parear(args) -> None:
    endereco, der = achar_servidor(args.porta)
    imp = impressoes(der)
    mostrar_impressoes(endereco, args.porta, imp)
    try:
        antigo = ler_pino()
        if _normalizar_hex(antigo["chave_hex"]) != _normalizar_hex(imp["chave_hex"]):
            print("ATENÇÃO: esta chave é diferente da que foi guardada antes.")
    except Falha:
        pass
    if not conferir_quem_escuta(args.porta):
        raise Falha("A conferência pelo Windows não passou. Parei sem enviar nada.")
    print("Se o Maestri mostrar a 'Chave de segurança' na tela, compare com a de cima antes de seguir.")
    resposta = input("Continuar com o pareamento? (s/N) ").strip().lower()
    if resposta not in ("s", "sim"):
        print("Tudo bem. Parei sem enviar nada.")
        return

    print("Como você vai parear?")
    print("  1 = código de seis dígitos (Configurações > aba Wire > Pareamento; o código só existe")
    print("      com essa aba aberta na tela, vale 5 minutos e uma vez só)")
    print("  2 = senha (Configurações > aba Wire > Manual; precisa ter uma senha definida lá)")
    jeito = input("Digite 1 ou 2: ").strip()
    if jeito == "1":
        segredo = getpass.getpass("Código de seis dígitos (não aparece na tela): ").strip().replace(" ", "")
        if not re.fullmatch(r"\d{6}", segredo):
            raise Falha("O código precisa ter exatamente seis dígitos. Parei sem enviar nada.")
        corpo = {"code": segredo}
    elif jeito == "2":
        segredo = getpass.getpass("Senha do pareamento manual (não aparece na tela): ")
        if segredo == "":
            raise Falha("Senha vazia. Parei sem enviar nada.")
        corpo = {"password": segredo}
    else:
        print("Opção inválida. Parei sem enviar nada.")
        return
    # O protocolo NÃO deixa o cliente pedir o nível de acesso: o Maestri
    # 0.31.3 grava todo dispositivo novo como "owner" (Controle total)
    # (handlePair, role:"owner"). O nível só muda na aba Dispositivos.
    corpo["deviceName"] = NOME_DISPOSITIVO
    corpo["deviceIdentifier"] = ID_DISPOSITIVO

    # Sem cabeçalho Authorization de propósito: com ele, o Maestri trocaria o
    # token de um dispositivo já pareado em vez de criar este.
    status, bruto = requisitar(ConexaoFixada(endereco, args.porta, imp["chave_hex"]),
                               "POST", "/pair", corpo=corpo)
    corpo = segredo = None  # não guardar o segredo na memória além do necessário
    dados = ler_json("/pair", status, bruto)
    token = dados.get("token") if isinstance(dados, dict) else None
    if not isinstance(token, str) or not re.fullmatch(r"[0-9a-f]{64}", token):
        raise Falha("O pareamento respondeu 200, mas sem um token no formato esperado (64 hex). Nada foi guardado.")
    try:
        cofre.guardar(NOME_COFRE, token)
    except cofre.ErroCofre:
        print("O Maestri pareou, mas o Cofre do Windows recusou guardar o token.")
        print(f"REVOGUE o aparelho '{NOME_DISPOSITIVO}' em Configurações > aba Wire > Dispositivos.")
        raise
    finally:
        token = None
    ARQUIVO_PINO.write_text(json.dumps({
        "aparelho_id": dados.get("deviceId"),
        "chave_hex": imp["chave_hex"],
        "chave_base64": imp["chave_base64"],
        "porta": args.porta,
        "endereco": endereco,
        "nota": "Impressão digital pública do servidor. Não é segredo.",
    }, indent=2, ensure_ascii=False), encoding="utf-8")

    nome = dados.get("deviceName", NOME_DISPOSITIVO)
    papel = dados.get("role")
    print("Pareado.")
    print(f"  Nome deste dispositivo no Maestri: {nome}")
    print(f"  Versão do protocolo: {dados.get('protocolVersion', '?')}")
    print(f"  Token guardado no Cofre do Windows como '{NOME_COFRE}'. Ele não foi mostrado.")
    print(f"  Chave de segurança guardada em {ARQUIVO_PINO.name} (não é segredo).")
    if papel == "guest":
        print("  Nível de acesso: Somente leitura.")
    else:
        print(f"  Nível de acesso informado: {papel or 'não informado'}.")
        print("Este aparelho nasceu com Controle total: o Maestri não deixa o script escolher.")
        print("  Etapa 1 (só leitura): rode 'listar --aceitar-controle-total'.")
        print("  Etapa 2 (chat no terminal de teste): precisa do Controle total.")
        print("  Se for parar na etapa 1, troque o acesso para 'Somente leitura' em")
        print(f"  Configurações > aba Wire > Dispositivos > '{nome}'.")
        print("  Ao terminar tudo, rode 'esquecer': ele revoga este aparelho e apaga o token.")


def cmd_listar(args) -> None:
    pino = ler_pino()
    token = cofre.ler(NOME_COFRE)
    if token is None:
        raise Falha(f"Não achei o token no Cofre ('{NOME_COFRE}'). Rode 'parear'.")
    endereco, _ = achar_servidor(args.porta)

    def get(caminho: str):
        con = ConexaoFixada(endereco, args.porta, pino["chave_hex"])
        status, bruto = requisitar(con, "GET", caminho, token=token)
        if status == 401:
            raise Falha("O Maestri recusou o token (401). O dispositivo pode ter sido revogado "
                        "ou ficou 30 dias parado. Rode 'esquecer' e 'parear'.")
        return ler_json(caminho, status, bruto)

    print(f"Quem atendeu: {endereco} (porta {args.porta}). Chave de segurança conferida.")
    info = get("/api/info")
    papel = info.get("role")
    nomes_papel = {"guest": "Somente leitura", "owner": "Controle total"}
    print(f"Computador: {info.get('name', '?')}  | Maestri {info.get('version', '?')}"
          f"  | protocolo {info.get('protocolVersion', '?')}  | edição {info.get('edition', '?')}")
    print(f"Nível de acesso deste dispositivo: {nomes_papel.get(papel, papel or 'não informado')}")
    hosts = info.get("hosts")
    if hosts:
        print("Endereços que o Maestri anuncia (onde ele diz que pode ser alcançado): "
              + ", ".join(str(h) for h in hosts))
    else:
        print("O Maestri não informou endereços anunciados.")
    print("(O endereço exato em que o servidor escuta não é exposto pelo protocolo;"
          " o que se sabe é qual endereço local atendeu, acima.)")
    if papel == "owner" and not args.aceitar_controle_total:
        raise Falha("Este dispositivo está com Controle total. Ou troque para 'Somente leitura' em "
                    "Configurações > aba Wire > Dispositivos e rode 'listar' de novo, ou, se vai "
                    "seguir para a etapa do chat, rode 'listar --aceitar-controle-total'.")

    lista = get("/api/workspaces")
    workspaces = lista.get("workspaces", []) if isinstance(lista, dict) else []
    print(f"Workspaces: {len(workspaces)}")
    for ws in workspaces:
        wid = str(ws.get("id", ""))
        extra = []
        if ws.get("isLocked"):
            extra.append("bloqueado")
        if ws.get("isLoaded") is False:
            extra.append("não carregado")
        print(f"\n== {ws.get('name', '?')}  (id {wid})"
              f"  terminais: {ws.get('terminalCount', '?')}, rodando: {ws.get('runningTerminalCount', '?')}"
              + (f"  [{', '.join(extra)}]" if extra else ""))
        caminho = f"/api/workspaces/{urllib.parse.quote(wid, safe='')}/feed"
        try:
            feed = get(caminho)
        except Falha as e:
            print(f"   Não consegui ler os terminais: {e}")
            continue
        terminais = _cartoes(feed)
        if not terminais:
            print("   Nenhum terminal neste workspace.")
        for t in terminais:
            print("   - " + _linha_do_cartao(t))
    token = None


# ---------------------------------------------------------------- cartões de terminal

def _cartoes(feed) -> list[dict]:
    """Cartões de terminal de um retrato do feed: o item em si, ou item['terminal']."""
    itens = feed.get("items", []) if isinstance(feed, dict) else []
    cartoes = []
    for i in itens:
        if not isinstance(i, dict):
            continue
        if isinstance(i.get("terminal"), dict):
            cartoes.append(i["terminal"])
        elif i.get("kind") == "terminal":
            cartoes.append(i)
    return cartoes


def _linha_do_cartao(t: dict) -> str:
    rodando = "rodando" if t.get("isRunning") else "parado"
    marcas = []
    if t.get("isManager"):
        marcas.append("MAESTRO")
    if "chatPreview" in t:
        marcas.append("modo chat")
    if t.get("isActive"):
        marcas.append("trabalhando")
    if t.get("needsAttention"):
        marcas.append("pede atenção")
    if t.get("isUnloaded"):
        marcas.append("descarregado")
    andar = f", andar {t['floorName']}" if t.get("floorName") else ""
    return (f"{t.get('name', '?')}  | id {t.get('id', '?')}  | estado: {t.get('status', '?')} ({rodando})"
            f"  | agente: {t.get('agentType', '?')}{andar}"
            + (f"  [{', '.join(marcas)}]" if marcas else ""))


# ---------------------------------------------------------------- segunda etapa (terminal de teste)

def _sessao(args):
    """Devolve 'pedir': faz um pedido com o token do Cofre e a chave do servidor fixada."""
    pino = ler_pino()
    token = cofre.ler(NOME_COFRE)
    if token is None:
        raise Falha(f"Não achei o token no Cofre ('{NOME_COFRE}'). Rode 'parear'.")
    endereco, _ = achar_servidor(args.porta)

    def pedir(metodo: str, caminho: str, corpo: dict | None = None,
              tempo: float = TEMPO) -> tuple[int, bytes]:
        con = ConexaoFixada(endereco, args.porta, pino["chave_hex"], tempo)
        status, bruto = requisitar(con, metodo, caminho, token=token, corpo=corpo)
        if status == 401:
            raise Falha("O Maestri recusou o token (401). Rode 'esquecer' e 'parear'.")
        return status, bruto

    return pedir


def _achar_cartao(pedir, id_terminal: str) -> dict:
    """Procura o cartão do terminal em todos os workspaces. Só leitura."""
    status, bruto = pedir("GET", "/api/workspaces")
    lista = ler_json("/api/workspaces", status, bruto)
    for ws in (lista.get("workspaces", []) if isinstance(lista, dict) else []):
        caminho = f"/api/workspaces/{urllib.parse.quote(str(ws.get('id', '')), safe='')}/feed"
        status, bruto = pedir("GET", caminho)
        if status != 200:
            continue
        try:
            feed = json.loads(bruto.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        for t in _cartoes(feed):
            if str(t.get("id", "")).lower() == id_terminal.lower():
                return t
    raise Falha("Não achei nenhum terminal com esse id. Rode 'listar' e copie o id de novo.")


def _terminal_de_teste(pedir, id_terminal: str) -> dict:
    """Trava da segunda etapa: só o terminal de teste, nunca um Maestro."""
    if not _ID_TERMINAL.fullmatch(id_terminal or ""):
        raise Falha("O id do terminal tem formato estranho. Copie do comando 'listar'.")
    cartao = _achar_cartao(pedir, id_terminal)
    nome = str(cartao.get("name", ""))
    if nome != NOME_TESTE:
        raise Falha(f"O terminal se chama '{nome}'. Só aceito um terminal chamado exatamente "
                    f"'{NOME_TESTE}'. Parei sem enviar nada.")
    # Trava fechada: só segue se o Maestri DISSER que não é Maestro.
    if cartao.get("isManager") is not False:
        raise Falha(f"O Maestri não confirmou que '{nome}' NÃO é um Maestro. "
                    "Este programa nunca toca em Maestro. Parei.")
    return cartao


def _exigir_controle_total(pedir) -> None:
    status, bruto = pedir("GET", "/api/info")
    info = ler_json("/api/info", status, bruto)
    if not isinstance(info, dict) or info.get("role") != "owner":
        raise Falha("Este aparelho não está com Controle total, e esta etapa exige isso "
                    "(Configurações > aba Wire > Dispositivos). Parei sem mudar nada.")


def _caminho_chat(id_terminal: str) -> str:
    return f"/api/terminals/{urllib.parse.quote(id_terminal, safe='')}/chat"


def _entradas(dados) -> list[dict]:
    """Acha a lista de falas no retrato do chat, seja qual for o nome da chave."""
    achadas: list[list] = []

    def andar(no, fundo: int) -> None:
        if fundo > 4:
            return
        if isinstance(no, list):
            if no and all(isinstance(x, dict) for x in no) and any("role" in x for x in no):
                achadas.append(no)
                return
            for x in no:
                andar(x, fundo + 1)
        elif isinstance(no, dict):
            for v in no.values():
                andar(v, fundo + 1)

    andar(dados, 0)
    return max(achadas, key=len) if achadas else []


def _chave_da_fala(e: dict) -> str:
    return str(e.get("id") or json.dumps(e, sort_keys=True, ensure_ascii=False)[:300])


def _texto_da_fala(e: dict) -> str:
    if isinstance(e.get("text"), str):
        return e["text"]
    segmentos = e.get("segments") if isinstance(e.get("segments"), list) else []
    return " ".join(s["text"] for s in segmentos if isinstance(s, dict) and isinstance(s.get("text"), str))


def _mostrar_fala(e: dict) -> None:
    print(f"   [{e.get('role', '?')}/{e.get('kind', '?')}] {mascarar(_texto_da_fala(e).replace(chr(10), ' '))}")


def cmd_chat_ler(args) -> None:
    pedir = _sessao(args)
    cartao = _terminal_de_teste(pedir, args.terminal)
    print("Terminal de teste: " + _linha_do_cartao(cartao))
    status, bruto = pedir("GET", _caminho_chat(args.terminal))
    print(f"GET .../chat respondeu {status}, {len(bruto)} bytes.")
    if status != 200:
        print(f"   Corpo (cortado): {mascarar(bruto.decode('utf-8', 'replace'))}")
        return
    dados = ler_json("chat", status, bruto)
    if isinstance(dados, dict):
        print("   Chaves do retrato: " + ", ".join(sorted(str(k) for k in dados.keys())))
        if "status" in dados:
            print(f"   status: {mascarar(json.dumps(dados['status'], ensure_ascii=False))}")
    falas = _entradas(dados)
    print(f"   Falas no retrato: {len(falas)} (mostro as 5 últimas)")
    if falas:
        print("   Chaves de uma fala: " + ", ".join(sorted(str(k) for k in falas[-1].keys())))
    for e in falas[-5:]:
        _mostrar_fala(e)


def _mudar_chat(args, ligar: bool) -> None:
    pedir = _sessao(args)
    _exigir_controle_total(pedir)
    antes = _terminal_de_teste(pedir, args.terminal)
    print("Antes:  " + _linha_do_cartao(antes))
    verbo = "LIGAR" if ligar else "DESLIGAR"
    print(f"Vou {verbo} o modo chat no terminal '{NOME_TESTE}'. Isso muda a cara dele no Maestri.")
    print("Ninguém testou ainda se isso reinicia a sessão do agente nesse terminal. Por isso é um terminal de teste.")
    if input("Confirma? (s/N) ").strip().lower() not in ("s", "sim"):
        print("Tudo bem. Nada foi mudado.")
        return
    _terminal_de_teste(pedir, args.terminal)   # confere de novo: o terminal pode ter mudado na espera
    # Só {"enabled": ...}: se o corpo levar outra chave, o Maestri não troca o modo.
    status, bruto = pedir("PUT", _caminho_chat(args.terminal), {"enabled": ligar})
    if status != 200:
        print(f"O Maestri RECUSOU ({status}). Nada foi mudado. Corpo (cortado): "
              f"{mascarar(bruto.decode('utf-8', 'replace'))}")
        return
    print(f"PUT .../chat respondeu 200. Corpo (cortado): {mascarar(bruto.decode('utf-8', 'replace'))}")
    time.sleep(3)
    depois = _achar_cartao(pedir, args.terminal)
    print("Depois: " + _linha_do_cartao(depois))
    ligado = "chatPreview" in depois
    print(f"Pelo cartão do terminal, o modo chat parece {'LIGADO' if ligado else 'DESLIGADO'} agora"
          f" ({'como pedido' if ligado == ligar else 'DIFERENTE do pedido'}).")
    for chave in ("isRunning", "status", "lastActiveAt", "isLive"):
        print(f"   {chave}: {antes.get(chave)!r} -> {depois.get(chave)!r}")
    print("Se 'isRunning' ou 'status' mudaram, a troca de modo mexe na sessão do agente. Olhe também na janela.")


def cmd_chat_ligar(args) -> None:
    _mudar_chat(args, True)


def cmd_chat_desligar(args) -> None:
    _mudar_chat(args, False)


def cmd_enviar_teste(args) -> None:
    pedir = _sessao(args)
    _exigir_controle_total(pedir)
    cartao = _terminal_de_teste(pedir, args.terminal)
    print("Terminal de teste: " + _linha_do_cartao(cartao))
    if not cartao.get("isRunning"):
        raise Falha("O terminal de teste não está rodando. Abra-o no Maestri e tente de novo.")
    print(f"Vou mandar este texto ao terminal '{NOME_TESTE}' (no modo chat o Maestri põe um cabeçalho dele antes):")
    print(f"   {FRASE_TESTE}")
    if input("Confirma o envio? (s/N) ").strip().lower() not in ("s", "sim"):
        print("Tudo bem. Nada foi enviado.")
        return
    cartao = _terminal_de_teste(pedir, args.terminal)   # confere de novo: o terminal pode ter mudado na espera
    if not cartao.get("isRunning"):
        raise Falha("O terminal de teste parou enquanto eu esperava. Nada foi enviado.")

    vistas: set[str] = set()
    leitura_previa = False
    try:
        status, bruto = pedir("GET", _caminho_chat(args.terminal))
        if status == 200:
            vistas = {_chave_da_fala(e) for e in _entradas(json.loads(bruto.decode("utf-8")))}
            leitura_previa = True
    except (Falha, UnicodeDecodeError, json.JSONDecodeError):
        pass
    print(f"Antes do envio: leitura da conversa {'feita' if leitura_previa else 'FALHOU'}, "
          f"{len(vistas)} falas já existentes.")

    marca = str(uuid.uuid4())
    inicio = time.monotonic()
    caminho = f"/api/terminals/{urllib.parse.quote(args.terminal, safe='')}/prompt"
    try:
        status, bruto = pedir("POST", caminho, {"text": FRASE_TESTE, "clientMessageId": marca}, tempo=30.0)
    except Falha as e:
        print(f"O envio terminou em erro: {e}")
        print("NÃO SEI se a frase foi entregue. Olhe o terminal de teste no Maestri.")
        print("Não rode este comando de novo sem olhar: a frase pode chegar duas vezes.")
        status = None
    else:
        print(f"POST .../prompt respondeu {status}. Corpo (cortado): {mascarar(bruto.decode('utf-8', 'replace'))}")
        if status != 200:
            print("O envio foi recusado. Não tento de novo.")
            return

    marca_vista = False
    usuario_novo = False
    final = False
    estados: list = []
    try:
        while time.monotonic() - inicio < ESPERA_RESPOSTA_S and not final:
            time.sleep(2)
            agora = time.monotonic() - inicio
            try:
                st, bruto = pedir("GET", _caminho_chat(args.terminal))
            except Falha as e:
                print(f"   +{agora:.0f}s: a leitura falhou ({e}); tento de novo.")
                continue
            if st != 200:
                print(f"   +{agora:.0f}s: GET .../chat = {st}: {mascarar(bruto.decode('utf-8', 'replace'))}")
                continue
            texto = bruto.decode("utf-8", errors="replace")
            if not marca_vista and marca in texto:
                marca_vista = True
                print(f"   +{agora:.0f}s: a marca deste envio apareceu na conversa.")
            try:
                dados = json.loads(texto)
            except json.JSONDecodeError:
                continue
            estado = dados.get("status") if isinstance(dados, dict) else None
            if estado is not None and (not estados or estados[-1] != estado):
                estados.append(estado)
                print(f"   +{agora:.0f}s: estado da conversa = {mascarar(json.dumps(estado, ensure_ascii=False))}")
            falas = _entradas(dados)
            ultimo_usuario = max((i for i, e in enumerate(falas) if e.get("role") == "user"), default=-1)
            for i, e in enumerate(falas):
                chave = _chave_da_fala(e)
                if chave in vistas:
                    continue
                vistas.add(chave)
                _mostrar_fala(e)
                if e.get("role") == "user":
                    usuario_novo = True
                # Só conta como resposta a ESTE envio: fala nova do agente, do tipo final,
                # depois de uma fala nova do usuário (a nossa) e sem outra fala do usuário depois.
                if (leitura_previa and usuario_novo and i > ultimo_usuario
                        and e.get("role") == "agent" and e.get("kind") == "final"):
                    final = True
    finally:
        print()
        print(f"Resumo: POST={'erro, entrega incerta' if status is None else status}; "
              f"marca na conversa={'sim' if marca_vista else 'não vi'}; "
              f"nossa mensagem apareceu como fala do usuário={'sim' if usuario_novo else 'não vi'}; "
              f"resposta final a este envio={'sim' if final else 'não vi em ' + str(ESPERA_RESPOSTA_S) + ' s'}; "
              f"estados vistos={estados}")
        if not leitura_previa:
            print("Atenção: não li a conversa antes do envio, então não sei separar fala velha de fala nova.")
        if not final:
            print("Sem resposta final pelo chat: ou o modo chat está desligado neste terminal (rode 'chat-ligar'),")
            print("ou o agente respondeu só na tela do terminal. Olhe o terminal de teste no Maestri.")


def _lista_de_objetos(dados, chave_obrigatoria: str) -> list[dict]:
    """Acha, até 3 níveis, a primeira lista de objetos que têm a chave pedida."""
    def andar(no, fundo: int):
        if fundo > 3:
            return None
        if isinstance(no, list):
            if no and all(isinstance(x, dict) for x in no) and any(chave_obrigatoria in x for x in no):
                return no
            for x in no:
                achou = andar(x, fundo + 1)
                if achou is not None:
                    return achou
        elif isinstance(no, dict):
            for v in no.values():
                achou = andar(v, fundo + 1)
                if achou is not None:
                    return achou
        return None
    return andar(dados, 0) or []


def _presets(pedir) -> list[dict]:
    status, bruto = pedir("GET", "/api/agent-presets")
    # Visto ao vivo em 22/11 (Maestri 0.31.3): cada preset tem id, name, agentType, isManager, isDefault.
    return _lista_de_objetos(ler_json("/api/agent-presets", status, bruto), "isManager")


def cmd_presets(args) -> None:
    pedir = _sessao(args)
    achados = _presets(pedir)
    print(f"Presets de agente: {len(achados)}")
    for p in achados:
        print(f"   - {p.get('name', '?')}  | id {p.get('id', '?')}  | agente: {p.get('agentType', '?')}"
              f"  | maestro: {p.get('isManager')}  | padrão: {p.get('isDefault')}")


def cmd_criar_teste(args) -> None:
    pedir = _sessao(args)
    _exigir_controle_total(pedir)
    if not _ID_APARELHO.fullmatch(args.preset or ""):
        raise Falha("O id do preset tem formato estranho. Copie do comando 'presets'.")
    preset = next((p for p in _presets(pedir) if str(p.get("id", "")).lower() == args.preset.lower()), None)
    if preset is None:
        raise Falha("Não achei esse preset. Rode 'presets' e copie o id de novo.")
    if preset.get("isManager") is not False:
        raise Falha(f"O preset '{preset.get('name')}' não serve: o Maestri precisa dizer que ele NÃO é Maestro. Parei.")
    status, bruto = pedir("GET", "/api/workspaces")
    lista = ler_json("/api/workspaces", status, bruto)
    wss = [w for w in (lista.get("workspaces", []) if isinstance(lista, dict) else []) if isinstance(w, dict)]
    if len(wss) != 1:
        raise Falha(f"Esperava um workspace só e achei {len(wss)}. Parei sem criar nada.")
    ws = urllib.parse.quote(str(wss[0].get("id", "")), safe="")
    status, bruto = pedir("GET", f"/api/workspaces/{ws}/feed")
    for t in _cartoes(ler_json("feed", status, bruto)):
        if str(t.get("name", "")) == NOME_TESTE:
            print("Já existe um terminal de teste, não crio outro: " + _linha_do_cartao(t))
            return
    print(f"Vou CRIAR no workspace '{wss[0].get('name')}' um terminal chamado '{NOME_TESTE}',")
    print(f"com o preset '{preset.get('name')}' (sem modo Maestro). É mais um agente aberto.")
    if input("Confirma? (s/N) ").strip().lower() not in ("s", "sim"):
        print("Tudo bem. Nada foi criado.")
        return
    status, bruto = pedir("POST", f"/api/workspaces/{ws}/terminals",
                          {"presetId": str(preset["id"]), "name": NOME_TESTE, "maestroMode": False}, tempo=30.0)
    print(f"POST .../terminals respondeu {status}. Corpo (cortado): {mascarar(bruto.decode('utf-8', 'replace'))}")
    if status not in (200, 201):
        print("O Maestri não criou o terminal. Não tento de novo.")
        return
    time.sleep(5)
    status, bruto = pedir("GET", f"/api/workspaces/{ws}/feed")
    for t in _cartoes(ler_json("feed", status, bruto)):
        if str(t.get("name", "")) == NOME_TESTE:
            print("Criado: " + _linha_do_cartao(t))


def cmd_encerrar_teste(args) -> None:
    pedir = _sessao(args)
    _exigir_controle_total(pedir)
    cartao = _terminal_de_teste(pedir, args.terminal)
    print("Vou ENCERRAR o processo do terminal de teste: " + _linha_do_cartao(cartao))
    if input("Confirma? (s/N) ").strip().lower() not in ("s", "sim"):
        print("Tudo bem. Nada foi mudado.")
        return
    _terminal_de_teste(pedir, args.terminal)   # confere de novo: o terminal pode ter mudado na espera
    caminho = f"/api/terminals/{urllib.parse.quote(args.terminal, safe='')}/kill"
    status, bruto = pedir("POST", caminho, {})
    print(f"POST .../kill respondeu {status}. Corpo (cortado): {mascarar(bruto.decode('utf-8', 'replace'))}")
    time.sleep(3)
    print("Depois: " + _linha_do_cartao(_achar_cartao(pedir, args.terminal)))


_ID_APARELHO = re.compile(r"[A-Za-z0-9_-]{4,128}")


def cmd_esquecer(args) -> None:
    revogado = False
    token = None
    try:
        pino = ler_pino()
        token = cofre.ler(NOME_COFRE)
        aparelho = pino.get("aparelho_id")
        if token and isinstance(aparelho, str) and _ID_APARELHO.fullmatch(aparelho):
            endereco, _ = achar_servidor(args.porta)
            caminho = f"/api/devices/{urllib.parse.quote(aparelho, safe='')}"
            status, bruto = requisitar(ConexaoFixada(endereco, args.porta, pino["chave_hex"]),
                                       "DELETE", caminho, token=token)
            if status in (200, 204):
                depois, _ = requisitar(ConexaoFixada(endereco, args.porta, pino["chave_hex"]),
                                       "GET", "/api/workspaces", token=token)
                revogado = depois == 401
                print("Pedi ao Maestri para revogar este aparelho, e ele aceitou."
                      + (" Conferido: o token antigo já não vale." if revogado
                         else f" Mas o token antigo ainda respondeu {depois}: confira na aba Dispositivos."))
            else:
                print(f"O Maestri não revogou este aparelho ({status}): "
                      f"{mascarar(bruto.decode('utf-8', 'replace'))}")
        else:
            print("Sem token ou sem o identificador do aparelho: não dá para revogar pelo Wire.")
    except (Falha, cofre.ErroCofre) as e:
        print(f"Não consegui revogar pelo Wire: {e}")
    finally:
        token = None
    removido = cofre.remover(NOME_COFRE)
    print("Token apagado do Cofre." if removido else "Não havia token no Cofre.")
    try:
        ARQUIVO_PINO.unlink()
        print(f"Arquivo {ARQUIVO_PINO.name} apagado.")
    except FileNotFoundError:
        print(f"Não havia arquivo {ARQUIVO_PINO.name}.")
    if not revogado:
        print(f"REVOGUE à mão o aparelho '{NOME_DISPOSITIVO}': Configurações > aba Wire > Dispositivos.")


def main() -> int:
    global NOME_COFRE, ARQUIVO_PINO
    p = argparse.ArgumentParser(
        description="Sonda do Maestri Wire, só neste computador.")
    p.add_argument("--porta", type=int, default=7434, help="porta do Wire (padrão 7434)")
    p.add_argument("--do-jarvis", action="store_true",
                   help="usa o pareamento feito pelo 'python -m jarvis maestro-parear' (só para ler e testar)")
    sub = p.add_subparsers(dest="comando", required=True)
    sub.add_parser("estado", help="vê se a porta atende e mostra a chave de segurança")
    sub.add_parser("parear", help="pareia com código ou senha e guarda o token no Cofre")
    pl = sub.add_parser("listar", help="lista workspaces e terminais (só leitura)")
    pl.add_argument("--aceitar-controle-total", action="store_true",
                    help="lista mesmo se o dispositivo ainda estiver com Controle total")
    for nome, ajuda in (("chat-ler", "lê a conversa do terminal de teste (só leitura)"),
                        ("chat-ligar", "liga o modo chat no terminal de teste (pede confirmação)"),
                        ("chat-desligar", "desliga o modo chat no terminal de teste (pede confirmação)"),
                        ("enviar-teste", "manda UMA frase fixa ao terminal de teste e espera a resposta")):
        px = sub.add_parser(nome, help=ajuda)
        px.add_argument("--terminal", required=True,
                        help=f"id do terminal chamado '{NOME_TESTE}', copiado do 'listar'")
    sub.add_parser("presets", help="lista os presets de agente (só leitura)")
    pc = sub.add_parser("criar-teste", help=f"cria o terminal '{NOME_TESTE}' com um preset sem modo Maestro")
    pc.add_argument("--preset", required=True, help="id do preset, copiado do 'presets'")
    pe = sub.add_parser("encerrar-teste", help="encerra o processo do terminal de teste (pede confirmação)")
    pe.add_argument("--terminal", required=True, help=f"id do terminal chamado '{NOME_TESTE}'")
    sub.add_parser("esquecer", help="revoga este aparelho no Maestri e apaga o token e a chave guardada")
    args = p.parse_args()
    if not 1 <= args.porta <= 65535:
        print("A porta precisa estar entre 1 e 65535.")
        return 2
    if args.do_jarvis:
        if args.comando in ("parear", "esquecer"):
            print("Com --do-jarvis eu só leio e testo. Parear e esquecer são comandos do próprio Jarvis.")
            return 2
        NOME_COFRE = "Jarvis/maestri-wire"
        ARQUIVO_PINO = Path("C:/Users/Pichau/projetos/Jarvis/dados/maestro.json")
    acoes = {"estado": cmd_estado, "parear": cmd_parear, "listar": cmd_listar,
             "chat-ler": cmd_chat_ler, "chat-ligar": cmd_chat_ligar,
             "chat-desligar": cmd_chat_desligar,
             "enviar-teste": cmd_enviar_teste, "esquecer": cmd_esquecer,
             "presets": cmd_presets, "criar-teste": cmd_criar_teste,
             "encerrar-teste": cmd_encerrar_teste}
    try:
        acoes[args.comando](args)
    except Falha as e:
        print(f"Problema: {e}")
        return 1
    except cofre.ErroCofre as e:
        print(f"Problema no Cofre do Windows: {e}")
        return 1
    except KeyboardInterrupt:
        print("\nInterrompido. Nada mais foi enviado.")
        return 130
    except Exception as e:  # noqa: BLE001 - sem traceback: ele poderia mostrar dado sensível
        print(f"Problema inesperado ({type(e).__name__}): {mascarar(str(e))}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
