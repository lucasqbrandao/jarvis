"""Windows de mentira para os testes das ferramentas que usam jarvis.ferramentas.win32.Win."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from jarvis.ferramentas.win32 import Janela, Monitor


class WinFalso:
    def __init__(self, janelas=(), monitores=None, foco=None, processos=(), memoria=None, discos=(), cpu=12.5):
        self.lista: list[Janela] = list(janelas)
        self.foco: Janela | None = foco
        self.telas: list[Monitor] = list(monitores) if monitores is not None else [Monitor(1, 0, 0, 1920, 1040, True)]
        self.chamadas: list[tuple] = []
        self.imoveis: set[int] = set()
        self.nega_foco: bool = False
        self._processos = [dict(p) for p in processos]
        self._memoria = dict(memoria) if memoria is not None else {"total_mb": 16384, "livre_mb": 8192, "uso_pct": 50.0}
        self._discos = [dict(d) for d in discos]
        self._cpu = cpu

    def declarar_dpi(self) -> None:
        pass

    def janelas(self) -> list[Janela]:
        return list(self.lista)

    def em_foco(self) -> Janela | None:
        return self.foco

    def monitores(self) -> list[Monitor]:
        return list(self.telas)

    def retangulo(self, id: int) -> tuple[int, int, int, int]:
        for j in self.lista:
            if j.id == id:
                return j.x, j.y, j.largura, j.altura
        raise OSError(f"janela {id} não existe")

    def memoria(self) -> dict:
        return dict(self._memoria)

    def cpu_pct(self, intervalo_s: float = 0.5) -> float:
        return self._cpu

    def discos(self) -> list[dict]:
        return [dict(d) for d in self._discos]

    def processos(self, intervalo_s: float = 0.5) -> list[dict]:
        return [dict(p) for p in self._processos]

    def pasta_sistema(self) -> Path:
        return Path(r"C:\Windows\System32")

    # os três que a Task 12 acrescenta a Win
    def mover(self, id: int, x: int, y: int, largura: int, altura: int) -> None:
        self.chamadas.append(("mover", id, x, y, largura, altura))
        if id in self.imoveis:
            return
        self.lista = [replace(j, x=x, y=y, largura=largura, altura=altura) if j.id == id else j for j in self.lista]
        if self.foco is not None and self.foco.id == id:
            self.foco = replace(self.foco, x=x, y=y, largura=largura, altura=altura)

    def restaurar(self, id: int) -> None:
        self.chamadas.append(("restaurar", id))
        self.lista = [replace(j, minimizada=False) if j.id == id else j for j in self.lista]
        if self.foco is not None and self.foco.id == id:
            self.foco = replace(self.foco, minimizada=False)

    def trazer_para_frente(self, id: int) -> None:
        self.chamadas.append(("trazer_para_frente", id))
        if self.nega_foco:
            return
        self.foco = next((j for j in self.lista if j.id == id), self.foco)
