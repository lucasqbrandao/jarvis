"""Cofre do Windows: guarda segredos no Gerenciador de Credenciais.

Só mexe em credenciais cujo nome começa com "Jarvis/". Não há função de
listar: o módulo não consegue enxergar nem ler credencial de outro programa.
Nada aqui escreve o segredo em arquivo, saída ou mensagem de erro.
"""

from __future__ import annotations

import ctypes
import re
from ctypes import wintypes

NOME_CHAVE_API = "Jarvis/anthropic-api-key"

_PADRAO_NOME = re.compile(r"Jarvis/[A-Za-z0-9._-]{1,80}")
_USUARIO = "Jarvis"

_CRED_TYPE_GENERIC = 1
_CRED_PERSIST_LOCAL_MACHINE = 2
_ERROR_NOT_FOUND = 1168


class ErroCofre(Exception):
    """Falha do cofre. A mensagem traz só o código de erro do Windows."""


class _CREDENTIALW(ctypes.Structure):
    _fields_ = [
        ("Flags", wintypes.DWORD),
        ("Type", wintypes.DWORD),
        ("TargetName", wintypes.LPWSTR),
        ("Comment", wintypes.LPWSTR),
        ("LastWritten", wintypes.FILETIME),
        ("CredentialBlobSize", wintypes.DWORD),
        ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
        ("Persist", wintypes.DWORD),
        ("AttributeCount", wintypes.DWORD),
        ("Attributes", ctypes.c_void_p),
        ("TargetAlias", wintypes.LPWSTR),
        ("UserName", wintypes.LPWSTR),
    ]


_PCREDENTIALW = ctypes.POINTER(_CREDENTIALW)

_advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)

_CredWriteW = _advapi32.CredWriteW
_CredWriteW.argtypes = [_PCREDENTIALW, wintypes.DWORD]
_CredWriteW.restype = wintypes.BOOL

_CredReadW = _advapi32.CredReadW
_CredReadW.argtypes = [
    wintypes.LPCWSTR,
    wintypes.DWORD,
    wintypes.DWORD,
    ctypes.POINTER(_PCREDENTIALW),
]
_CredReadW.restype = wintypes.BOOL

_CredDeleteW = _advapi32.CredDeleteW
_CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
_CredDeleteW.restype = wintypes.BOOL

_CredFree = _advapi32.CredFree
_CredFree.argtypes = [ctypes.c_void_p]
_CredFree.restype = None


def _validar_nome(nome: str) -> None:
    if not isinstance(nome, str) or _PADRAO_NOME.fullmatch(nome) is None:
        raise ValueError("nome de credencial inválido: use Jarvis/ seguido de 1 a 80 caracteres A-Z a-z 0-9 . _ -")


def _erro_windows() -> ErroCofre:
    return ErroCofre(f"erro {ctypes.get_last_error()} do Windows")


def guardar(nome: str, segredo: str) -> None:
    """Grava (ou substitui) o segredo sob o nome dado."""
    _validar_nome(nome)
    if not isinstance(segredo, str) or segredo == "":
        raise ValueError("o segredo não pode ser vazio")
    try:
        dados = segredo.encode("utf-16-le")
    except UnicodeEncodeError:
        raise ValueError("o segredo contém caracteres que não podem ser gravados") from None
    bloco = (ctypes.c_ubyte * len(dados)).from_buffer_copy(dados)
    cred = _CREDENTIALW()
    cred.Type = _CRED_TYPE_GENERIC
    cred.TargetName = nome
    cred.CredentialBlobSize = len(dados)
    cred.CredentialBlob = ctypes.cast(bloco, ctypes.POINTER(ctypes.c_ubyte))
    cred.Persist = _CRED_PERSIST_LOCAL_MACHINE
    cred.UserName = _USUARIO
    if not _CredWriteW(ctypes.byref(cred), 0):
        raise _erro_windows()


def ler(nome: str) -> str | None:
    """Devolve o segredo, ou None se a credencial não existe."""
    _validar_nome(nome)
    ponteiro = _PCREDENTIALW()
    if not _CredReadW(nome, _CRED_TYPE_GENERIC, 0, ctypes.byref(ponteiro)):
        codigo = ctypes.get_last_error()
        if codigo == _ERROR_NOT_FOUND:
            return None
        raise ErroCofre(f"erro {codigo} do Windows")
    try:
        cred = ponteiro.contents
        tamanho = cred.CredentialBlobSize
        dados = ctypes.string_at(cred.CredentialBlob, tamanho) if tamanho else b""
    finally:
        _CredFree(ponteiro)
    try:
        return dados.decode("utf-16-le")
    except UnicodeDecodeError:
        raise ErroCofre("conteúdo da credencial ilegível") from None


def remover(nome: str) -> bool:
    """Apaga a credencial. False se ela não existia."""
    _validar_nome(nome)
    if _CredDeleteW(nome, _CRED_TYPE_GENERIC, 0):
        return True
    codigo = ctypes.get_last_error()
    if codigo == _ERROR_NOT_FOUND:
        return False
    raise ErroCofre(f"erro {codigo} do Windows")
