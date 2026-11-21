"""Quem escuta na porta do Wire: pergunta ao Windows e confere se é o Maestri instalado."""
from __future__ import annotations

import ctypes
import socket
import sys
from collections.abc import Callable
from ctypes import wintypes

from jarvis.maestro.tipos import ErroWire

EXE_DO_MAESTRI = "c:\\program files\\maestri\\maestri.exe"

_AF_INET, _AF_INET6 = 2, 23
_TABELA_DE_ESCUTA_COM_DONO = 3  # TCP_TABLE_OWNER_PID_LISTENER
_BUFFER_PEQUENO = 122  # ERROR_INSUFFICIENT_BUFFER
_CONSULTA_LIMITADA = 0x1000  # PROCESS_QUERY_LIMITED_INFORMATION


def _sem_resposta() -> ErroWire:
    return ErroWire("sem_contato", "O Jarvis não conseguiu perguntar ao Windows quem escuta na porta.")


if sys.platform == "win32":

    class _LinhaV4(ctypes.Structure):  # MIB_TCPROW_OWNER_PID
        _fields_ = [("estado", wintypes.DWORD), ("end_local", wintypes.DWORD),
                    ("porta_local", wintypes.DWORD), ("end_remoto", wintypes.DWORD),
                    ("porta_remota", wintypes.DWORD), ("pid", wintypes.DWORD)]

    class _LinhaV6(ctypes.Structure):  # MIB_TCP6ROW_OWNER_PID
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
    funcao(None, ctypes.byref(tamanho), False, familia, _TABELA_DE_ESCUTA_COM_DONO, 0)
    for _ in range(4):  # a tabela pode crescer entre a pergunta do tamanho e a leitura
        area = ctypes.create_string_buffer(max(tamanho.value, ctypes.sizeof(wintypes.DWORD)))
        erro = funcao(area, ctypes.byref(tamanho), False, familia, _TABELA_DE_ESCUTA_COM_DONO, 0)
        if erro == 0:
            quantas = wintypes.DWORD.from_buffer(area).value
            linhas = (tipo * quantas).from_buffer(area, ctypes.sizeof(wintypes.DWORD))
            # a porta vem em ordem de rede, nos 16 bits baixos
            return {int(linha.pid) for linha in linhas if socket.ntohs(linha.porta_local & 0xFFFF) == porta}
        if erro != _BUFFER_PEQUENO:
            break
    raise _sem_resposta()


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


def quem_escuta(porta: int) -> dict[int, str | None]:
    """Número do processo -> caminho completo do programa, de todo processo que escuta na porta (IPv4 e IPv6)."""
    if sys.platform != "win32":
        raise _sem_resposta()
    try:
        pids = _pids_que_escutam(_AF_INET, _LinhaV4, porta) | _pids_que_escutam(_AF_INET6, _LinhaV6, porta)
        return {pid: _caminho_do_processo(pid) for pid in sorted(pids)}
    except OSError:
        raise _sem_resposta() from None


def conferir(
    porta: int,
    *,
    quem: Callable[[int], dict[int, str | None]] = quem_escuta,
    esperado: str = EXE_DO_MAESTRI,
) -> tuple[bool, str]:
    """Verdadeiro só com exatamente um processo escutando e ele sendo o programa esperado."""
    try:
        processos = quem(porta)
    except ErroWire as erro:
        return False, erro.mensagem
    if not processos:
        return False, f"Ninguém escuta na porta {porta} deste computador."
    if len(processos) > 1:
        return False, f"Mais de um programa escuta na porta {porta}. O Jarvis não segue assim."
    (caminho,) = processos.values()
    if not caminho:
        return False, f"O Windows não disse qual programa escuta na porta {porta}."
    if caminho.lower() != esperado.lower():
        return False, f"Quem escuta na porta {porta} não é o Maestri instalado."
    return True, f"Quem escuta na porta {porta} é o Maestri instalado, e só ele."
