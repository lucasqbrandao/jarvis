"""Leitura do Windows por ctypes: janelas, monitores, memória, CPU, discos e processos.

Só leitura, com três exceções que mexem em janelas: `mover`, `restaurar` e
`trazer_para_frente`. Nenhuma chamada daqui lê a linha de comando de processo algum,
e o caminho do executável (`caminho_exe`) nunca deve ir para o modelo.
"""
from __future__ import annotations

import ctypes
import os
import time
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
_DWMWA_CLOAKED = 14
_GW_OWNER = 4
_DRIVE_FIXED = 3
_TH32CS_SNAPPROCESS = 0x2
_MONITORINFOF_PRIMARY = 0x1
_MONITOR_DEFAULTTONEAREST = 2
_SWP_NOZORDER = 0x0004
_SWP_NOACTIVATE = 0x0010
_SW_SHOWNOACTIVATE = 4
_SW_RESTORE = 9
_MB = 1024 * 1024
_GB = 1024 ** 3
_INVALIDO = ctypes.c_void_p(-1).value


@dataclass(frozen=True)
class Janela:
    id: int                  # o identificador da janela no Windows
    titulo: str
    app: str                 # nome do executável; "" se o Windows não deixar ler
    caminho_exe: str         # caminho completo; "" se o Windows não deixar ler. Nunca vai para o modelo
    pid: int
    minimizada: bool
    monitor: int             # 1 = principal
    x: int
    y: int
    largura: int
    altura: int


@dataclass(frozen=True)
class Monitor:
    indice: int              # 1 = principal; os outros da esquerda para a direita
    x: int
    y: int
    largura: int             # a área de trabalho, sem a barra de tarefas
    altura: int
    principal: bool


class _RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


class _MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", _RECT),
                ("rcWork", _RECT), ("dwFlags", wintypes.DWORD)]


class _MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD),
                ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


class _FILETIME(ctypes.Structure):
    _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]


class _PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long),
                ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)]


class _PROCESS_MEMORY_COUNTERS(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]


_ENUMWINDOWS = ctypes.WINFUNCTYPE(wintypes.BOOL, ctypes.c_void_p, ctypes.c_ssize_t)
_ENUMMONITORS = ctypes.WINFUNCTYPE(
    wintypes.BOOL, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(_RECT), ctypes.c_ssize_t
)

_api_cache: SimpleNamespace | None = None


def _api() -> SimpleNamespace:
    """Carrega as DLLs uma vez, com argtypes e restype de toda função usada."""
    global _api_cache
    if _api_cache is not None:
        return _api_cache
    u = ctypes.WinDLL("user32", use_last_error=True)
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    d = ctypes.WinDLL("dwmapi", use_last_error=True)
    vp = ctypes.c_void_p

    def decl(fn, argtypes, restype):
        fn.argtypes = argtypes
        fn.restype = restype
        return fn

    a = SimpleNamespace()
    a.EnumWindows = decl(u.EnumWindows, [_ENUMWINDOWS, ctypes.c_ssize_t], wintypes.BOOL)
    a.IsWindowVisible = decl(u.IsWindowVisible, [vp], wintypes.BOOL)
    a.GetWindowTextLengthW = decl(u.GetWindowTextLengthW, [vp], ctypes.c_int)
    a.GetWindowTextW = decl(u.GetWindowTextW, [vp, wintypes.LPWSTR, ctypes.c_int], ctypes.c_int)
    a.GetWindowThreadProcessId = decl(u.GetWindowThreadProcessId, [vp, ctypes.POINTER(wintypes.DWORD)], wintypes.DWORD)
    a.IsIconic = decl(u.IsIconic, [vp], wintypes.BOOL)
    a.IsZoomed = decl(u.IsZoomed, [vp], wintypes.BOOL)
    a.ShowWindow = decl(u.ShowWindow, [vp, ctypes.c_int], wintypes.BOOL)
    a.SetWindowPos = decl(
        u.SetWindowPos, [vp, vp, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT],
        wintypes.BOOL,
    )
    a.SetForegroundWindow = decl(u.SetForegroundWindow, [vp], wintypes.BOOL)
    a.GetWindowRect = decl(u.GetWindowRect, [vp, ctypes.POINTER(_RECT)], wintypes.BOOL)
    a.GetWindow = decl(u.GetWindow, [vp, wintypes.UINT], vp)
    a.GetForegroundWindow = decl(u.GetForegroundWindow, [], vp)
    a.EnumDisplayMonitors = decl(u.EnumDisplayMonitors, [vp, vp, _ENUMMONITORS, ctypes.c_ssize_t], wintypes.BOOL)
    a.GetMonitorInfoW = decl(u.GetMonitorInfoW, [vp, ctypes.POINTER(_MONITORINFO)], wintypes.BOOL)
    a.MonitorFromWindow = decl(u.MonitorFromWindow, [vp, wintypes.DWORD], vp)
    a.SetProcessDpiAwarenessContext = decl(u.SetProcessDpiAwarenessContext, [vp], wintypes.BOOL)
    a.DwmGetWindowAttribute = decl(
        d.DwmGetWindowAttribute, [vp, wintypes.DWORD, vp, wintypes.DWORD], ctypes.c_long
    )
    a.OpenProcess = decl(k.OpenProcess, [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD], vp)
    a.CloseHandle = decl(k.CloseHandle, [vp], wintypes.BOOL)
    a.QueryFullProcessImageNameW = decl(
        k.QueryFullProcessImageNameW, [vp, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)],
        wintypes.BOOL,
    )
    a.GlobalMemoryStatusEx = decl(k.GlobalMemoryStatusEx, [ctypes.POINTER(_MEMORYSTATUSEX)], wintypes.BOOL)
    a.GetSystemTimes = decl(
        k.GetSystemTimes, [ctypes.POINTER(_FILETIME)] * 3, wintypes.BOOL
    )
    a.GetLogicalDrives = decl(k.GetLogicalDrives, [], wintypes.DWORD)
    a.GetDriveTypeW = decl(k.GetDriveTypeW, [wintypes.LPCWSTR], wintypes.UINT)
    a.GetDiskFreeSpaceExW = decl(
        k.GetDiskFreeSpaceExW, [wintypes.LPCWSTR] + [ctypes.POINTER(ctypes.c_ulonglong)] * 3, wintypes.BOOL
    )
    a.CreateToolhelp32Snapshot = decl(k.CreateToolhelp32Snapshot, [wintypes.DWORD, wintypes.DWORD], vp)
    a.Process32FirstW = decl(k.Process32FirstW, [vp, ctypes.POINTER(_PROCESSENTRY32W)], wintypes.BOOL)
    a.Process32NextW = decl(k.Process32NextW, [vp, ctypes.POINTER(_PROCESSENTRY32W)], wintypes.BOOL)
    a.GetProcessTimes = decl(
        k.GetProcessTimes, [vp] + [ctypes.POINTER(_FILETIME)] * 4, wintypes.BOOL
    )
    a.K32GetProcessMemoryInfo = decl(
        k.K32GetProcessMemoryInfo, [vp, ctypes.POINTER(_PROCESS_MEMORY_COUNTERS), wintypes.DWORD], wintypes.BOOL
    )
    a.GetSystemDirectoryW = decl(k.GetSystemDirectoryW, [wintypes.LPWSTR, wintypes.UINT], wintypes.UINT)
    _api_cache = a
    return a


def _ft(f: _FILETIME) -> int:
    return (f.dwHighDateTime << 32) | f.dwLowDateTime


def _erro(mensagem: str) -> OSError:
    return OSError(mensagem + f" (código {ctypes.get_last_error()})")


class Win:
    """O Windows de verdade. Lê o estado e, só nas janelas, move, restaura e traz para a frente."""

    def __init__(self) -> None:
        self._a = _api()

    # ----- janelas -----------------------------------------------------

    def declarar_dpi(self) -> None:
        # Por monitor, versão 2 (-4). Falha se o processo já declarou: não é erro.
        self._a.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))

    def _titulo(self, hwnd: int) -> str:
        n = self._a.GetWindowTextLengthW(hwnd)
        if n <= 0:
            return ""
        buf = ctypes.create_unicode_buffer(n + 1)
        copiados = self._a.GetWindowTextW(hwnd, buf, n + 1)
        return buf.value if copiados > 0 else ""

    def _caminho_exe(self, pid: int) -> str:
        h = self._a.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not h:
            return ""
        try:
            buf = ctypes.create_unicode_buffer(1024)
            tam = wintypes.DWORD(len(buf))
            if not self._a.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(tam)):
                return ""
            return buf.value
        finally:
            self._a.CloseHandle(h)

    def _oculta_pelo_sistema(self, hwnd: int) -> bool:
        cloaked = wintypes.DWORD(0)
        r = self._a.DwmGetWindowAttribute(
            hwnd, _DWMWA_CLOAKED, ctypes.byref(cloaked), ctypes.sizeof(cloaked)
        )
        return r == 0 and cloaked.value != 0

    def _retangulo_bruto(self, hwnd: int) -> tuple[int, int, int, int] | None:
        r = _RECT()
        if not self._a.GetWindowRect(hwnd, ctypes.byref(r)):
            return None
        return r.left, r.top, r.right - r.left, r.bottom - r.top

    def _montar(self, hwnd: int, telas: list[tuple[int, Monitor]], exes: dict[int, str]) -> Janela | None:
        titulo = self._titulo(hwnd)
        if not titulo:
            return None
        ret = self._retangulo_bruto(hwnd)
        if ret is None:
            return None
        pid = wintypes.DWORD(0)
        self._a.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value not in exes:
            exes[pid.value] = self._caminho_exe(pid.value)
        caminho = exes[pid.value]
        hmon = self._a.MonitorFromWindow(hwnd, _MONITOR_DEFAULTTONEAREST)
        indice = next((m.indice for h, m in telas if h == hmon), 1)
        return Janela(
            id=int(hwnd), titulo=titulo, app=os.path.basename(caminho), caminho_exe=caminho,
            pid=int(pid.value), minimizada=bool(self._a.IsIconic(hwnd)), monitor=indice,
            x=ret[0], y=ret[1], largura=ret[2], altura=ret[3],
        )

    def janelas(self) -> list[Janela]:
        achadas: list[int] = []

        def cb(hwnd, _lparam):
            try:
                if hwnd and self._a.IsWindowVisible(hwnd):
                    achadas.append(int(hwnd))
            except Exception:  # uma exceção dentro do callback só poluiria a saída
                pass
            return True

        if not self._a.EnumWindows(_ENUMWINDOWS(cb), 0):
            raise _erro("Não foi possível listar as janelas")
        telas = self._monitores_com_handle()
        exes: dict[int, str] = {}
        saida: list[Janela] = []
        for hwnd in achadas:
            if self._a.GetWindow(hwnd, _GW_OWNER):
                continue
            if self._oculta_pelo_sistema(hwnd):
                continue
            j = self._montar(hwnd, telas, exes)
            if j is not None:
                saida.append(j)
        return saida

    def em_foco(self) -> Janela | None:
        hwnd = self._a.GetForegroundWindow()
        if not hwnd or not self._a.IsWindowVisible(hwnd):
            return None
        return self._montar(int(hwnd), self._monitores_com_handle(), {})

    def retangulo(self, id: int) -> tuple[int, int, int, int]:
        r = self._retangulo_bruto(id)
        if r is None:
            raise _erro("Não foi possível ler o retângulo da janela")
        return r

    def mover(self, id: int, x: int, y: int, largura: int, altura: int) -> None:
        """Muda posição e tamanho, sem trocar a ordem das janelas e sem ativar a janela."""
        ok = self._a.SetWindowPos(
            ctypes.c_void_p(id), None, x, y, largura, altura, _SWP_NOZORDER | _SWP_NOACTIVATE
        )
        if not ok:
            raise _erro("Não foi possível mover a janela")

    def restaurar(self, id: int) -> None:
        """Tira a janela do estado minimizada ou maximizada, sem ativá-la. Não faz nada nas demais."""
        hwnd = ctypes.c_void_p(id)
        if self._a.IsIconic(hwnd) or self._a.IsZoomed(hwnd):
            self._a.ShowWindow(hwnd, _SW_SHOWNOACTIVATE)

    def trazer_para_frente(self, id: int) -> None:
        """Pede ao Windows o foco para a janela. O Windows pode negar: quem chama confere com `em_foco`."""
        hwnd = ctypes.c_void_p(id)
        if self._a.IsIconic(hwnd):
            self._a.ShowWindow(hwnd, _SW_RESTORE)
        self._a.SetForegroundWindow(hwnd)

    # ----- monitores ---------------------------------------------------

    def _monitores_com_handle(self) -> list[tuple[int, Monitor]]:
        brutos: list[tuple[int, _MONITORINFO]] = []

        def cb(hmon, _hdc, _rect, _lparam):
            try:
                info = _MONITORINFO()
                info.cbSize = ctypes.sizeof(_MONITORINFO)
                if self._a.GetMonitorInfoW(hmon, ctypes.byref(info)):
                    brutos.append((int(hmon), info))
            except Exception:
                pass
            return True

        if not self._a.EnumDisplayMonitors(None, None, _ENUMMONITORS(cb), 0):
            raise _erro("Não foi possível listar os monitores")

        def chave(par):
            info = par[1]
            principal = bool(info.dwFlags & _MONITORINFOF_PRIMARY)
            return (not principal, info.rcMonitor.left, info.rcMonitor.top)

        saida = []
        for i, (hmon, info) in enumerate(sorted(brutos, key=chave), start=1):
            w = info.rcWork
            saida.append((hmon, Monitor(
                indice=i, x=w.left, y=w.top, largura=w.right - w.left, altura=w.bottom - w.top,
                principal=bool(info.dwFlags & _MONITORINFOF_PRIMARY),
            )))
        return saida

    def monitores(self) -> list[Monitor]:
        return [m for _, m in self._monitores_com_handle()]

    # ----- sistema -----------------------------------------------------

    def memoria(self) -> dict:
        s = _MEMORYSTATUSEX()
        s.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
        if not self._a.GlobalMemoryStatusEx(ctypes.byref(s)):
            raise _erro("Não foi possível ler a memória")
        total = int(s.ullTotalPhys)
        livre = int(s.ullAvailPhys)
        uso = round((total - livre) / total * 100, 1) if total else 0.0
        return {"total_mb": total // _MB, "livre_mb": livre // _MB, "uso_pct": uso}

    def _tempos_sistema(self) -> tuple[int, int, int]:
        ocioso, kernel, usuario = _FILETIME(), _FILETIME(), _FILETIME()
        if not self._a.GetSystemTimes(ctypes.byref(ocioso), ctypes.byref(kernel), ctypes.byref(usuario)):
            raise _erro("Não foi possível ler os tempos do sistema")
        return _ft(ocioso), _ft(kernel), _ft(usuario)

    def cpu_pct(self, intervalo_s: float = 0.5) -> float:
        o1, k1, u1 = self._tempos_sistema()
        time.sleep(intervalo_s)
        o2, k2, u2 = self._tempos_sistema()
        total = (k2 - k1) + (u2 - u1)   # o tempo de kernel já inclui o ocioso
        if total <= 0:
            return 0.0
        return round(min(100.0, max(0.0, (total - (o2 - o1)) / total * 100)), 1)

    def discos(self) -> list[dict]:
        mascara = self._a.GetLogicalDrives()
        saida = []
        for i in range(26):
            if not mascara & (1 << i):
                continue
            unidade = f"{chr(ord('A') + i)}:"
            raiz = unidade + "\\"
            if self._a.GetDriveTypeW(raiz) != _DRIVE_FIXED:
                continue
            livre_usuario, total, _livre_total = (ctypes.c_ulonglong(0) for _ in range(3))
            if not self._a.GetDiskFreeSpaceExW(
                raiz, ctypes.byref(livre_usuario), ctypes.byref(total), ctypes.byref(_livre_total)
            ):
                continue
            saida.append({
                "unidade": unidade,
                "total_gb": round(total.value / _GB, 1),
                "livre_gb": round(livre_usuario.value / _GB, 1),
            })
        return saida

    def _lista_processos(self) -> list[tuple[int, str]]:
        snap = self._a.CreateToolhelp32Snapshot(_TH32CS_SNAPPROCESS, 0)
        if snap is None or snap == _INVALIDO:
            raise _erro("Não foi possível listar os processos")
        try:
            e = _PROCESSENTRY32W()
            e.dwSize = ctypes.sizeof(_PROCESSENTRY32W)
            saida = []
            ok = self._a.Process32FirstW(snap, ctypes.byref(e))
            while ok:
                saida.append((int(e.th32ProcessID), e.szExeFile))
                ok = self._a.Process32NextW(snap, ctypes.byref(e))
            return saida
        finally:
            self._a.CloseHandle(snap)

    def _medir_processo(self, pid: int, com_memoria: bool) -> tuple[int, int, float | None] | None:
        """(criação, tempo de CPU em 100 ns, memória em MB) ou None se o Windows não deixa abrir."""
        h = self._a.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not h:
            return None
        try:
            criacao, saida, kernel, usuario = _FILETIME(), _FILETIME(), _FILETIME(), _FILETIME()
            if not self._a.GetProcessTimes(
                h, ctypes.byref(criacao), ctypes.byref(saida), ctypes.byref(kernel), ctypes.byref(usuario)
            ):
                return None
            mem = None
            if com_memoria:
                c = _PROCESS_MEMORY_COUNTERS()
                c.cb = ctypes.sizeof(_PROCESS_MEMORY_COUNTERS)
                if not self._a.K32GetProcessMemoryInfo(h, ctypes.byref(c), c.cb):
                    return None
                mem = c.WorkingSetSize / _MB
            return _ft(criacao), _ft(kernel) + _ft(usuario), mem
        finally:
            self._a.CloseHandle(h)

    def processos(self, intervalo_s: float = 0.5) -> list[dict]:
        procs = [(pid, nome) for pid, nome in self._lista_processos() if pid != 0]
        antes: dict[int, tuple[int, int]] = {}
        for pid, _ in procs:
            m = self._medir_processo(pid, False)
            if m is not None:
                antes[pid] = (m[0], m[1])
        t0 = time.monotonic()
        time.sleep(intervalo_s)
        decorrido = max(time.monotonic() - t0, 1e-3)
        nucleos = os.cpu_count() or 1
        saida = []
        for pid, nome in procs:
            if pid not in antes:
                continue
            m = self._medir_processo(pid, True)
            if m is None or m[0] != antes[pid][0]:   # sumiu, ou o pid foi reaproveitado
                continue
            gasto_s = max(0, m[1] - antes[pid][1]) / 1e7
            cpu = min(100.0, gasto_s / (decorrido * nucleos) * 100)
            saida.append({
                "nome": nome, "pid": pid, "cpu_pct": round(cpu, 1), "memoria_mb": round(m[2], 1),
            })
        return saida

    def pasta_sistema(self) -> Path:
        buf = ctypes.create_unicode_buffer(260)
        n = self._a.GetSystemDirectoryW(buf, len(buf))
        if n == 0 or n >= len(buf):
            raise _erro("Não foi possível ler a pasta do sistema")
        return Path(buf.value)
