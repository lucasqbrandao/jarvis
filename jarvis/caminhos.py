"""Caminhos do Jarvis e gravação conferida."""
from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

RAIZ: Path = Path(__file__).resolve().parent.parent


class GravacaoNaoConferida(Exception):
    pass


@dataclass(frozen=True)
class Caminhos:
    raiz: Path
    dados: Path
    banco: Path
    auditoria: Path
    config: Path
    exportacoes: Path
    copias: Path
    perfil_navegador: Path
    web: Path
    maestro: Path

    @staticmethod
    def de(raiz: Path) -> "Caminhos":
        raiz = Path(raiz)
        dados = raiz / "dados"
        return Caminhos(
            raiz=raiz,
            dados=dados,
            banco=dados / "jarvis.db",
            auditoria=dados / "auditoria.jsonl",
            config=dados / "config.json",
            exportacoes=dados / "exportacoes",
            copias=raiz / "copias",
            perfil_navegador=dados / "perfil-navegador",
            web=raiz / "jarvis" / "web",
            maestro=dados / "maestro.json",
        )

    def garantir(self) -> None:
        for p in (self.dados, self.exportacoes, self.copias):
            p.mkdir(parents=True, exist_ok=True)


def gravar_conferindo(destino: Path, conteudo: bytes) -> None:
    destino = Path(destino)
    fd, tmp = tempfile.mkstemp(dir=destino.parent, prefix=destino.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(conteudo)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, destino)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    try:
        lido = destino.read_bytes()
    except OSError as e:
        raise GravacaoNaoConferida(f"não foi possível reler {destino}") from e
    if lido != conteudo:
        raise GravacaoNaoConferida(f"o conteúdo gravado em {destino} não confere")
