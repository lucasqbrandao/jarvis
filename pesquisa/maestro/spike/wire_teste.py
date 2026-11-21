"""Sonda descartável do Maestri Wire (só leitura), para Windows.

Pergunta que ela responde: o Wire atende neste PC, com um pareamento
"Somente leitura", com a janela do Maestri aberta e com ela escondida na
bandeja? E um script consegue ver os workspaces e os terminais?

Subcomandos: estado, parear, listar, esquecer. Rode com --help.

Regras que este arquivo segue:
- Fala só com este computador: 127.0.0.1 primeiro, depois ::1.
- Nunca mostra, registra ou grava em disco o código, a senha ou o token.
  O token vai só para o Cofre do Windows (jarvis/cofre.py).
- Não envia prompt. A única chamada que muda algo no Maestri é POST /pair.

Fontes do protocolo:
- https://www.themaestri.app/en/docs/wire (lido em 2026-11-21).
- Código instalado, C:/Program Files/Maestri/resources/app.asar (0.31.3):
  parsePairRequest, handlePair, infoFor, rotas "/pair", "/api/info",
  "/api/workspaces", ".../feed". O código instalado manda quando discorda.
"""

from __future__ import annotations

import argparse
import base64
import getpass
import hashlib
import http.client
import json
import re
import socket
import ssl
import sys
import urllib.parse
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

_HEX_LONGO = re.compile(r"[0-9a-fA-F]{32,}")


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

    def __init__(self, endereco: str, porta: int, chave_hex: str):
        super().__init__(endereco, porta, timeout=TEMPO, context=_contexto_tls())
        self._esperada = _normalizar_hex(chave_hex)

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
    print("Atenção: ela só aparece lá se existir uma senha de pareamento manual. Sem senha, não há")
    print("o que comparar na tela: responda 's' só se o assistente já conferiu por outro caminho")
    print("que o programa que escuta nesta porta é o próprio Maestri.")
    print(f"(Para referência técnica: mesma chave em base64 = {imp['chave_base64']};")
    print(f" impressão do certificado inteiro = {imp['certificado_hex']}.)")


# ---------------------------------------------------------------- subcomandos

def cmd_estado(args) -> None:
    endereco, der = achar_servidor(args.porta)
    print("Sim: algo aceita conexão segura nesta porta.")
    mostrar_impressoes(endereco, args.porta, impressoes(der))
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
    resposta = input("A chave acima é IGUAL à que o Maestri mostra? (s/N) ").strip().lower()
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
    cofre.guardar(NOME_COFRE, token)
    token = None
    ARQUIVO_PINO.write_text(json.dumps({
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
        print("AGORA FAÇA ISTO NO MAESTRI (obrigatório para o teste):")
        print("  Configurações > aba Wire > Dispositivos.")
        print(f"  Ache '{nome}' e troque o acesso de 'Controle total' para 'Somente leitura'.")
        print("  O Maestri não deixa o script escolher isso sozinho.")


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
        raise Falha("Este dispositivo está com Controle total. Para o teste valer, troque para "
                    "'Somente leitura' em Configurações > Maestri Wire > aba Dispositivos "
                    "e rode 'listar' de novo.")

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
        itens = feed.get("items", []) if isinstance(feed, dict) else []
        terminais = [i for i in itens if isinstance(i, dict) and i.get("kind") == "terminal"]
        if not terminais:
            print("   Nenhum terminal neste workspace.")
        for t in terminais:
            rodando = "rodando" if t.get("isRunning") else "parado"
            andar = f", andar {t['floorName']}" if t.get("floorName") else ""
            print(f"   - {t.get('name', '?')}  | id {t.get('id', '?')}  | estado: {t.get('status', '?')} ({rodando})"
                  f"  | agente: {t.get('agentType', '?')}{andar}")
    token = None


def cmd_esquecer(args) -> None:
    removido = cofre.remover(NOME_COFRE)
    print("Token apagado do Cofre." if removido else "Não havia token no Cofre.")
    try:
        ARQUIVO_PINO.unlink()
        print(f"Arquivo {ARQUIVO_PINO.name} apagado.")
    except FileNotFoundError:
        print(f"Não havia arquivo {ARQUIVO_PINO.name}.")
    print("No Maestri, se quiser, revogue também o dispositivo "
          f"'{NOME_DISPOSITIVO}' em Configurações > Maestri Wire > aba Dispositivos.")


def main() -> int:
    p = argparse.ArgumentParser(
        description="Sonda do Maestri Wire, só leitura, só neste computador.")
    p.add_argument("--porta", type=int, default=7434, help="porta do Wire (padrão 7434)")
    sub = p.add_subparsers(dest="comando", required=True)
    sub.add_parser("estado", help="vê se a porta atende e mostra a chave de segurança")
    sub.add_parser("parear", help="pareia com código ou senha e guarda o token no Cofre")
    pl = sub.add_parser("listar", help="lista workspaces e terminais (só leitura)")
    pl.add_argument("--aceitar-controle-total", action="store_true",
                    help="lista mesmo se o dispositivo ainda estiver com Controle total")
    sub.add_parser("esquecer", help="apaga o token do Cofre e o arquivo da chave")
    args = p.parse_args()
    if not 1 <= args.porta <= 65535:
        print("A porta precisa estar entre 1 e 65535.")
        return 2
    acoes = {"estado": cmd_estado, "parear": cmd_parear,
             "listar": cmd_listar, "esquecer": cmd_esquecer}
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
    return 0


if __name__ == "__main__":
    sys.exit(main())
