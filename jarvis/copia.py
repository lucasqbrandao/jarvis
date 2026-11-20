"""Cópia de segurança dos dados do Jarvis: banco, configuração e log de auditoria."""
from __future__ import annotations

import shutil
import sqlite3
import threading
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from jarvis.caminhos import Caminhos, GravacaoNaoConferida, gravar_conferindo

_FORMATO_CARIMBO = "%Y-%m-%d_%H%M%S"
_TABELAS_CONFERIDAS = ("fatos", "conversa")


def _contagens(con) -> dict[str, int]:
    return {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in _TABELAS_CONFERIDAS}


def _copiar_banco(con, trava: threading.RLock, destino: Path) -> None:
    """Copia o banco pela API de backup e confere a contagem de linhas. Tudo dentro da trava."""
    copia = sqlite3.connect(str(destino))
    try:
        with trava:
            con.backup(copia)
            esperado = _contagens(con)
        lido = _contagens(copia)
    finally:
        copia.close()
    if lido != esperado:
        raise GravacaoNaoConferida(
            f"a cópia do banco não confere com a origem: {lido} no lugar de {esperado}")


def _copiar_arquivo(origem: Path, destino: Path) -> None:
    """Lê a origem uma vez, grava conferindo o conteúdo e compara o tamanho."""
    conteudo = origem.read_bytes()
    gravar_conferindo(destino, conteudo)
    if destino.stat().st_size != len(conteudo):
        raise GravacaoNaoConferida(f"o tamanho de {destino.name} não confere com a origem")


def copiar_dados(con: sqlite3.Connection, trava: threading.RLock, caminhos: Caminhos,
                 agora: Callable[[], datetime] = datetime.now) -> dict:
    caminhos.copias.mkdir(parents=True, exist_ok=True)
    pasta = caminhos.copias / agora().strftime(_FORMATO_CARIMBO)
    pasta.mkdir()  # carimbo repetido: FileExistsError, e a cópia que já existe fica intacta
    try:
        arquivos = [caminhos.banco.name]
        _copiar_banco(con, trava, pasta / caminhos.banco.name)
        for origem in (caminhos.config, caminhos.auditoria):
            if origem.is_file():
                _copiar_arquivo(origem, pasta / origem.name)
                arquivos.append(origem.name)
    except BaseException:
        shutil.rmtree(pasta, ignore_errors=True)
        raise
    return {"pasta": str(pasta), "arquivos": arquivos, "conferido": True}
