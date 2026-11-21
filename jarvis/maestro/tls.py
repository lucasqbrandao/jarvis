"""Conexão segura com o Wire, com a chave do servidor fixada.

O Maestri usa certificado próprio, então a conferência normal de nome e de cadeia não serve.
O contexto desliga essas duas conferências de propósito e põe no lugar a comparação da
impressão (SHA-256) da chave pública do certificado com a que foi guardada no pareamento.
"""
from __future__ import annotations

import hashlib
import http.client
import re
import socket
import ssl

from jarvis.maestro.tipos import ErroWire

ENDERECOS = ("127.0.0.1", "::1")

_SO_HEX = re.compile(r"[^0-9a-f]")
_ELEMENTO_SEQUENCIA = 0x30
_VERSAO_EXPLICITA = 0xA0


def _formato() -> ErroWire:
    return ErroWire("formato", "O Maestri mandou um certificado num formato que o Jarvis não entende.")


def _der_ler(dados: bytes, pos: int) -> tuple[int, int, int, int]:
    """Lê um elemento DER. Devolve (etiqueta, início do conteúdo, fim, início do elemento)."""
    inicio = pos
    if pos + 2 > len(dados):
        raise _formato()
    etiqueta = dados[pos]
    tamanho = dados[pos + 1]
    pos += 2
    if tamanho & 0x80:
        quantos = tamanho & 0x7F
        if quantos == 0 or quantos > 4 or pos + quantos > len(dados):
            raise _formato()
        tamanho = int.from_bytes(dados[pos:pos + quantos], "big")
        pos += quantos
    fim = pos + tamanho
    if fim > len(dados):
        raise _formato()
    return etiqueta, pos, fim, inicio


def spki_do_certificado(der: bytes) -> bytes:
    """Extrai o SubjectPublicKeyInfo (DER) de um certificado X.509 (DER)."""
    etiqueta, conteudo, _, _ = _der_ler(der, 0)  # Certificate
    if etiqueta != _ELEMENTO_SEQUENCIA:
        raise _formato()
    etiqueta, inicio_tbs, fim_tbs, _ = _der_ler(der, conteudo)  # tbsCertificate
    if etiqueta != _ELEMENTO_SEQUENCIA:
        raise _formato()
    pos = inicio_tbs
    etiqueta, _, fim, _ = _der_ler(der, pos)
    if etiqueta == _VERSAO_EXPLICITA:  # [0] version, que é opcional
        pos = fim
    for _ in range(5):  # serialNumber, signature, issuer, validity, subject
        _, _, pos, _ = _der_ler(der, pos)
    etiqueta, _, fim, inicio = _der_ler(der, pos)  # subjectPublicKeyInfo
    if etiqueta != _ELEMENTO_SEQUENCIA or fim > fim_tbs:
        raise _formato()
    return der[inicio:fim]


def impressao(der: bytes) -> str:
    """SHA-256 do SPKI do certificado, em hexadecimal maiúsculo com dois-pontos (como a tela do Maestri)."""
    return ":".join(f"{b:02X}" for b in hashlib.sha256(spki_do_certificado(der)).digest())


def _so_hex(texto: str) -> str:
    return _SO_HEX.sub("", texto.lower())


def _contexto() -> ssl.SSLContext:
    contexto = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    contexto.check_hostname = False
    contexto.verify_mode = ssl.CERT_NONE
    contexto.minimum_version = ssl.TLSVersion.TLSv1_2
    return contexto


def _abrir(endereco: str, porta: int, tempo_s: float) -> ssl.SSLSocket:
    bruto = socket.create_connection((endereco, porta), timeout=tempo_s)
    try:
        return _contexto().wrap_socket(bruto, server_hostname=None)
    except BaseException:
        bruto.close()
        raise


def _porta_valida(porta: int) -> None:
    if not isinstance(porta, int) or isinstance(porta, bool) or not 1 <= porta <= 65535:
        raise ErroWire("sem_contato", "A porta do Maestri no arquivo de ajuste não vale.")


def _sem_contato(porta: int) -> ErroWire:
    return ErroWire(
        "sem_contato",
        f"Ninguém atendeu na porta {porta} deste computador. O Maestri está aberto, com o Wire ligado?",
    )


def _nao_fala_tls(endereco: str, porta: int) -> ErroWire:
    return ErroWire(
        "sem_contato",
        f"Algo atende em {endereco}, porta {porta}, mas a conexão segura não funcionou.",
    )


def ler_chave_do_servidor(porta: int, tempo_s: float = 5.0) -> tuple[str, str]:
    """Conecta sem nada fixado e devolve (endereço que atendeu, impressão da chave do servidor)."""
    _porta_valida(porta)
    for endereco in ENDERECOS:
        try:
            soquete = _abrir(endereco, porta, tempo_s)
        except ssl.SSLError:
            raise _nao_fala_tls(endereco, porta) from None
        except OSError:
            continue
        try:
            der = soquete.getpeercert(binary_form=True)
        finally:
            soquete.close()
        if not der:
            raise ErroWire("sem_contato", "O servidor não mostrou certificado nenhum.")
        return endereco, impressao(der)
    raise _sem_contato(porta)


class _ConexaoFixada(http.client.HTTPSConnection):
    """HTTPS que só segue se a chave pública do servidor for a esperada. Nada é enviado antes disso."""

    def __init__(self, endereco: str, porta: int, chave_hex: str, tempo_s: float) -> None:
        super().__init__(endereco, porta, timeout=tempo_s, context=_contexto())
        self._esperada = _so_hex(chave_hex)

    def connect(self) -> None:
        soquete = _abrir(self.host, self.port, self.timeout)
        try:
            der = soquete.getpeercert(binary_form=True)
            vista = _so_hex(impressao(der)) if der else ""
            if len(self._esperada) != 64 or vista != self._esperada:
                raise ErroWire(
                    "chave_trocada",
                    "A chave de segurança do Maestri mudou. O Jarvis parou sem enviar nada. "
                    "Se o senhor não trocou nada no Maestri, não continue.",
                )
        except BaseException:
            soquete.close()
            raise
        soquete.settimeout(self.timeout)
        self.sock = soquete


def conectar_fixado(porta: int, chave_hex: str, tempo_s: float) -> http.client.HTTPConnection:
    """Abre a conexão já conferida: tenta os dois endereços e devolve a primeira cuja chave bate."""
    _porta_valida(porta)
    for endereco in ENDERECOS:
        conexao = _ConexaoFixada(endereco, porta, chave_hex, tempo_s)
        try:
            conexao.connect()
        except ErroWire:
            conexao.close()
            raise
        except ssl.SSLError:
            conexao.close()
            raise _nao_fala_tls(endereco, porta) from None
        except OSError:
            conexao.close()
            continue
        return conexao
    raise _sem_contato(porta)
