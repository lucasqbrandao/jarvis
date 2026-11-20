"""Abrir um app da lista liberada pela pessoa e trazê-lo para a frente.

A ferramenta só recebe a chave de um app já liberado: nunca um caminho, nunca um
argumento de linha de comando. O executável é validado quando a pessoa o libera
(`validar_app`) e o lançador usa sempre o caminho absoluto, em lista, sem shell.
"""
from __future__ import annotations

import os
import re
import subprocess
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from jarvis.ambiente import ambiente_limpo
from jarvis.ferramentas.pastas import partes_negadas
from jarvis.texto import limpar_texto
from jarvis.tipos import Ferramenta, Risco

EXECUTAVEIS_PROIBIDOS: frozenset[str] = frozenset({
    "cmd.exe", "powershell.exe", "pwsh.exe", "wscript.exe", "cscript.exe", "mshta.exe",
    "rundll32.exe", "regsvr32.exe", "msiexec.exe", "wsl.exe", "bash.exe", "sh.exe",
    "conhost.exe", "wt.exe", "python.exe", "pythonw.exe", "py.exe", "node.exe", "explorer.exe",
})

_CHAVE = re.compile(r"^[a-z0-9_]{1,30}$")
_UNIDADE = re.compile(r"[A-Za-z]:[\\/]")
_INTERVALO_S = 0.25
_ESPERA_FOCO_S = 0.3
_MAX_TEXTO = 120
_MOTIVO_PARADO = "parado pela pessoa"


class AppInvalido(ValueError):
    """O app não pode ser liberado; a mensagem é segura para mostrar à pessoa."""


@dataclass(frozen=True)
class AppLiberado:
    chave: str
    nome: str
    caminho: Path


def _dentro(filho: Path, base: Path) -> bool:
    f = tuple(os.path.normcase(p) for p in filho.parts)
    b = tuple(os.path.normcase(p) for p in base.parts)
    return len(f) >= len(b) and f[:len(b)] == b


def validar_app(chave: str, nome: str, caminho: str, *, proibidas: Sequence[Path] = ()) -> AppLiberado:
    if not isinstance(chave, str) or not _CHAVE.match(chave):
        raise AppInvalido("a chave do app usa só letras minúsculas, números e _, de 1 a 30 caracteres")
    if not isinstance(nome, str) or not 1 <= len(nome) <= 40 or limpar_texto(nome) != nome:
        raise AppInvalido("o nome do app tem de 1 a 40 caracteres e nenhum caractere de controle")
    if not isinstance(caminho, str) or not caminho:
        raise AppInvalido("o caminho do app precisa ser um texto que não esteja vazio")
    if any(ord(c) < 0x20 for c in caminho):
        raise AppInvalido("o caminho do app tem caracteres de controle")
    if caminho.startswith(("\\\\", "//")):
        raise AppInvalido("caminhos de rede e de dispositivo não são aceitos")
    if not _UNIDADE.match(caminho):
        raise AppInvalido("o caminho do app precisa ser completo, começando pela unidade, como C:\\")
    if ":" in caminho[2:]:
        raise AppInvalido("o caminho do app tem dois-pontos fora da letra da unidade")
    try:
        final = Path(caminho).resolve(strict=True)
    except (OSError, ValueError, RuntimeError):
        raise AppInvalido("o arquivo do app não existe ou não pôde ser lido") from None
    if str(final).startswith("\\\\"):
        raise AppInvalido("caminhos de rede e de dispositivo não são aceitos")
    if not final.is_file():
        raise AppInvalido("o caminho do app não é um arquivo")
    if final.suffix.lower() != ".exe":
        raise AppInvalido("só arquivos .exe podem ser liberados")
    if final.name.lower() in EXECUTAVEIS_PROIBIDOS:
        raise AppInvalido(f"{final.name} é um executável que o Jarvis não abre")
    if partes_negadas(final.parts):
        raise AppInvalido("lugar negado pelas regras do Jarvis")
    for pasta in proibidas:
        if _dentro(final, Path(pasta).resolve()):
            raise AppInvalido("o executável está dentro de uma pasta que o Jarvis pode escrever")
    return AppLiberado(chave=chave, nome=nome, caminho=final)


def _lancar_de_verdade(caminho: Path) -> int:
    """Inicia o executável, solto do Jarvis, sem shell e sem argumentos. Devolve o pid."""
    processo = subprocess.Popen(
        [str(caminho)], shell=False, cwd=str(caminho.parent), env=ambiente_limpo(), close_fds=True,
        creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
    )
    return processo.pid


def _igual(a: str, b: str) -> bool:
    return bool(a) and os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))


def criar(apps: dict[str, AppLiberado], win, parado: threading.Event, *,
          lancar: Callable[[Path], int] | None = None, esperar_s: float = 5.0,
          dormir: Callable[[float], None] = time.sleep) -> list[Ferramenta]:
    lancar = lancar or _lancar_de_verdade
    liberados = dict(apps)

    def conferir_parado() -> None:
        if parado.is_set():
            raise RuntimeError(_MOTIVO_PARADO)

    def achar(args: dict) -> AppLiberado:
        if not liberados:
            raise ValueError("nenhum app foi liberado ainda")
        pedido = args.get("app")
        texto = pedido if isinstance(pedido, str) else ""
        app = liberados.get(texto.strip().lower())
        if app is None:
            lista = ", ".join(sorted(liberados))
            raise ValueError(f"app não está na lista: {limpar_texto(texto, 30)}. Liberados: {lista}")
        return app

    def frase(args: dict) -> str:
        app = achar(args)
        return (f'Abrir o app "{limpar_texto(app.nome, 40)}" ({limpar_texto(str(app.caminho), 260)}) '
                "e trazê-lo para a frente")

    def alvo(args: dict) -> str:
        return achar(args).chave

    def foco_agora() -> dict | None:
        j = win.em_foco()
        if j is None:
            return None
        return {"titulo": limpar_texto(j.titulo, _MAX_TEXTO), "app": limpar_texto(j.app, _MAX_TEXTO)}

    def resultado(ja_aberto: bool, janela, foco_ok: bool) -> dict:
        return {
            "abriu": True, "ja_estava_aberto": ja_aberto,
            "janela": None if janela is None else limpar_texto(janela.titulo, _MAX_TEXTO),
            "foco_conseguido": foco_ok, "em_foco_agora": foco_agora(),
        }

    def trazer(janela, ja_aberto: bool) -> dict:
        conferir_parado()
        win.trazer_para_frente(janela.id)
        dormir(_ESPERA_FOCO_S)
        em_foco = win.em_foco()
        return resultado(ja_aberto, janela, em_foco is not None and em_foco.id == janela.id)

    def executar(args: dict) -> dict:
        conferir_parado()
        app = achar(args)
        for j in win.janelas():
            if _igual(j.caminho_exe, str(app.caminho)):
                return trazer(j, True)
        conferir_parado()
        pid = lancar(app.caminho)
        tentativas = max(1, int(esperar_s / _INTERVALO_S))
        for n in range(tentativas):
            conferir_parado()
            achada = next((j for j in win.janelas() if j.pid == pid), None)
            if achada is not None:
                return trazer(achada, False)
            if n < tentativas - 1:
                dormir(_INTERVALO_S)
        return resultado(False, None, False)

    return [
        Ferramenta(
            nome="abrir_app",
            risco=Risco.AMARELO,
            descricao=("Abre um dos aplicativos que a pessoa liberou para o Jarvis e o traz para a frente, "
                       "sem passar argumento nenhum. Se o app já estiver aberto, só o traz para a frente. "
                       "Apps liberados: " + (", ".join(sorted(liberados)) or "nenhum") + "."),
            esquema={
                "type": "object",
                "properties": {
                    "app": {"type": "string", "minLength": 1, "maxLength": 30,
                            "description": "A chave de um app liberado, como bloco."},
                },
                "required": ["app"],
                "additionalProperties": False,
            },
            executar=executar,
            frase=frase,
            alvo=alvo,
            prazo_s=esperar_s + 10.0,
        ),
    ]
