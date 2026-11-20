"""Controle de gasto em dólares: preços, reservas e tetos por dia e por tarefa."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Callable

from jarvis.tipos import Uso


@dataclass(frozen=True)
class Preco:
    entrada: float
    saida: float
    cache_leitura: float
    cache_escrita: float   # US$ por milhão de tokens


PRECOS: dict[str, Preco] = {
    "claude-opus-5-5": Preco(4.00, 20.00, 0.20, 5.00),
    "claude-sonnet-5-5": Preco(2.00, 10.00, 0.10, 2.50),
    "claude-haiku-5-5": Preco(0.10, 0.50, 0.10, 0.125),
    "claude-fable-5-2": Preco(8.00, 40.00, 0.20, 10.00),
}
# Haiku 5.5 com mais de 100 mil tokens de entrada.
PRECO_HAIKU_PROMPT_GRANDE = Preco(0.50, 2.50, 0.50, 0.625)
MODELO_MAIS_CARO = "claude-fable-5-2"
TOKENS_FIXOS_DE_FOLGA = 2000
_LIMITE_PROMPT_GRANDE = 100000
_HAIKU = "claude-haiku-5-5"
_TOLERANCIA = 1e-9


def custo_usd(modelo: str, uso: Uso) -> tuple[float, bool]:
    estimado = modelo not in PRECOS
    p = PRECOS[MODELO_MAIS_CARO if estimado else modelo]
    if modelo == _HAIKU and uso.entrada + uso.cache_leitura + uso.cache_escrita > _LIMITE_PROMPT_GRANDE:
        p = PRECO_HAIKU_PROMPT_GRANDE
    total = (uso.entrada * p.entrada + uso.saida * p.saida
             + uso.cache_leitura * p.cache_leitura + uso.cache_escrita * p.cache_escrita)
    return round(total / 1e6, 6), estimado


def pior_caso_usd(modelo: str, bytes_pedido: int, max_tokens: int) -> float:
    p = PRECOS.get(modelo, PRECOS[MODELO_MAIS_CARO])
    entrada = bytes_pedido + TOKENS_FIXOS_DE_FOLGA
    if modelo == _HAIKU and entrada > _LIMITE_PROMPT_GRANDE:
        p = PRECO_HAIKU_PROMPT_GRANDE
    return round((entrada * p.cache_escrita + max_tokens * p.saida) / 1e6, 6)


class TetoAtingido(Exception):
    def __init__(self, qual: str, gasto: float, teto: float):
        super().__init__(f"Teto de gasto {'do dia' if qual == 'dia' else 'da tarefa'} atingido: "
                         f"US$ {gasto:.4f} de US$ {teto:.2f}.")
        self.qual = qual
        self.gasto = gasto
        self.teto = teto


@dataclass(frozen=True)
class Reserva:
    id: int
    tarefa_id: str
    usd: float


class Gasto:
    def __init__(self, con, trava, *, teto_dia_usd: float, teto_tarefa_usd: float,
                 hoje: Callable[[], date] = date.today):
        self._con = con
        self._trava = trava
        self._teto_dia = teto_dia_usd
        self._teto_tarefa = teto_tarefa_usd
        self._hoje = hoje

    def criar_esquema(self) -> None:
        with self._trava:
            self._con.execute(
                "CREATE TABLE IF NOT EXISTS gasto ("
                "id INTEGER PRIMARY KEY, dia TEXT NOT NULL, tarefa_id TEXT NOT NULL, "
                "modelo TEXT NOT NULL, entrada INTEGER, saida INTEGER, cache_leitura INTEGER, "
                "cache_escrita INTEGER, usd REAL NOT NULL, estimado INTEGER NOT NULL, "
                "pendente INTEGER NOT NULL DEFAULT 0, "
                "quando TEXT DEFAULT (datetime('now','localtime')))")
            # Reserva que sobrou de uma execução anterior conta como gasto estimado.
            self._con.execute("UPDATE gasto SET pendente=0 WHERE pendente=1")
            self._con.commit()

    def _dia(self) -> str:
        return self._hoje().isoformat()

    def _soma(self, onde: str, args: tuple) -> float:
        linha = self._con.execute(f"SELECT COALESCE(SUM(usd), 0) FROM gasto WHERE {onde}", args).fetchone()
        return round(float(linha[0]), 6)

    def do_dia(self) -> float:
        with self._trava:
            return self._soma("dia = ?", (self._dia(),))

    def da_tarefa(self, tarefa_id: str) -> float:
        with self._trava:
            return self._soma("tarefa_id = ?", (tarefa_id,))

    def reservar(self, tarefa_id: str, usd: float) -> Reserva:
        with self._trava:
            da_tarefa = self.da_tarefa(tarefa_id)
            if da_tarefa + usd > self._teto_tarefa + _TOLERANCIA:
                raise TetoAtingido("tarefa", da_tarefa, self._teto_tarefa)
            do_dia = self.do_dia()
            if do_dia + usd > self._teto_dia + _TOLERANCIA:
                raise TetoAtingido("dia", do_dia, self._teto_dia)
            cur = self._con.execute(
                "INSERT INTO gasto (dia, tarefa_id, modelo, usd, estimado, pendente) "
                "VALUES (?, ?, '(reserva)', ?, 1, 1)", (self._dia(), tarefa_id, usd))
            self._con.commit()
            return Reserva(cur.lastrowid, tarefa_id, usd)

    def liquidar(self, reserva: Reserva, modelo: str, uso: Uso | None) -> tuple[float, bool]:
        with self._trava:
            if uso is None:
                cur = self._con.execute(
                    "UPDATE gasto SET pendente=0 WHERE id=? AND pendente=1", (reserva.id,))
                resultado = (reserva.usd, True)
            else:
                usd, estimado = custo_usd(modelo, uso)
                cur = self._con.execute(
                    "UPDATE gasto SET pendente=0, modelo=?, entrada=?, saida=?, cache_leitura=?, "
                    "cache_escrita=?, usd=?, estimado=? WHERE id=? AND pendente=1",
                    (modelo, uso.entrada, uso.saida, uso.cache_leitura, uso.cache_escrita,
                     usd, int(estimado), reserva.id))
                resultado = (usd, estimado)
            if cur.rowcount != 1:
                self._con.rollback()
                raise ValueError("Reserva já liquidada ou cancelada.")
            self._con.commit()
            return resultado

    def cancelar(self, reserva: Reserva) -> None:
        with self._trava:
            cur = self._con.execute("DELETE FROM gasto WHERE id=? AND pendente=1", (reserva.id,))
            if cur.rowcount != 1:
                self._con.rollback()
                raise ValueError("Reserva já liquidada ou cancelada.")
            self._con.commit()
