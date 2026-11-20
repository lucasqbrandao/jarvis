"""Janela própria do Jarvis: o navegador do computador em modo de aplicativo, com perfil separado e sem extensões.

O navegador é achado pelo caminho completo, nunca procurado no PATH, e lançado com lista de argumentos, sem shell.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from jarvis.ambiente import ambiente_limpo

_VARIAVEIS_DE_PROGRAMAS = ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")
_NAVEGADORES = (                     # em ordem: o Edge vem com o Windows, o Chrome é a alternativa
    Path("Microsoft") / "Edge" / "Application" / "msedge.exe",
    Path("Google") / "Chrome" / "Application" / "chrome.exe",
)


def achar_navegador() -> Path | None:
    bases = [Path(valor) for nome in _VARIAVEIS_DE_PROGRAMAS if (valor := os.environ.get(nome))]
    for relativo in _NAVEGADORES:
        for base in bases:
            candidato = base / relativo
            if candidato.is_file():
                return candidato
    return None


def comando(navegador: Path, url: str, perfil: Path) -> list[str]:
    return [str(navegador), f"--app={url}", f"--user-data-dir={perfil}",
            "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--disable-sync",
            "--new-window"]


def abrir(url: str, perfil: Path) -> bool:
    """Abre a janela do Jarvis. False se não achou navegador ou se ele não pôde ser lançado."""
    navegador = achar_navegador()
    if navegador is None:
        return False
    perfil = Path(perfil)
    try:
        perfil.mkdir(parents=True, exist_ok=True)
        subprocess.Popen(comando(navegador, url, perfil), shell=False, env=ambiente_limpo(), close_fds=True)
    except OSError:
        return False
    return True
