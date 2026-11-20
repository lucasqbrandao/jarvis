"""Reiniciar ou desligar o computador, sempre agendado com 60 segundos para dar tempo de cancelar.

O comando é o shutdown.exe da pasta do sistema, com caminho absoluto e ambiente mínimo,
nunca procurado no PATH. Quem agenda é o único que sabe se há algo agendado: `EstadoEnergia`.
"""
from __future__ import annotations

import math
import subprocess
import threading
import time
from collections.abc import Callable
from pathlib import Path

from jarvis.ambiente import ambiente_minimo
from jarvis.tipos import Ferramenta, Risco

ESPERA_S = 60
_MENSAGEM = "Jarvis: pedido confirmado na janela do Jarvis"
_CHAVE = {"reiniciar": "/r", "desligar": "/s"}
_VERBO = {"reiniciar": "REINICIAR", "desligar": "DESLIGAR"}
_MOTIVO_PARADO = "parado pela pessoa"
_COMO_CANCELAR = "aperte Parar na janela do Jarvis"


class EstadoEnergia:
    agendado_ate: float | None            # a única fonte de verdade de segundos_restantes e cancelar

    def __init__(self, pasta_sistema: Path, parado: threading.Event, *,
                 executar_comando: Callable[[list[str]], int] | None = None,
                 relogio: Callable[[], float] = time.monotonic):
        self._pasta = Path(pasta_sistema)
        self._shutdown = str(self._pasta / "shutdown.exe")
        self._parado = parado
        self._executar = executar_comando or self._executar_de_verdade
        self._relogio = relogio
        self._trava = threading.Lock()
        self.agendado_ate = None

    def _executar_de_verdade(self, args: list[str]) -> int:
        return subprocess.run(
            args, shell=False, env=ambiente_minimo(self._pasta), timeout=10, capture_output=True,
        ).returncode

    def _cancelar_sem_levantar(self) -> int | None:
        """Roda /a; devolve o código, ou None se o comando nem rodou."""
        try:
            return self._executar([self._shutdown, "/a"])
        except Exception:
            return None

    def agendar(self, acao: str) -> None:
        if acao not in _CHAVE:
            raise ValueError(f"ação desconhecida: {acao!r}")
        with self._trava:
            if self._parado.is_set():
                raise RuntimeError(_MOTIVO_PARADO)
            comando = [self._shutdown, _CHAVE[acao], "/t", str(ESPERA_S), "/c", _MENSAGEM]
            try:
                codigo = self._executar(comando)
            except Exception as erro:
                self._cancelar_sem_levantar()      # não dá para saber se o Windows chegou a agendar
                raise RuntimeError(f"não foi possível rodar o shutdown.exe ({type(erro).__name__})") from None
            if codigo != 0:
                raise RuntimeError(f"o Windows recusou o agendamento (código {codigo})")
            if self._parado.is_set():
                cancelou = self._cancelar_sem_levantar()
                if cancelou != 0:
                    self.agendado_ate = self._relogio() + ESPERA_S      # pode continuar agendado: não finge o contrário
                    detalhe = "o comando não rodou" if cancelou is None else f"código {cancelou}"
                    raise RuntimeError(
                        f"{_MOTIVO_PARADO}, mas o cancelamento do agendamento não foi confirmado ({detalhe})")
                raise RuntimeError(_MOTIVO_PARADO)
            self.agendado_ate = self._relogio() + ESPERA_S

    def segundos_restantes(self) -> int | None:
        with self._trava:
            ate = self.agendado_ate
        if ate is None:
            return None
        resto = ate - self._relogio()
        if resto <= 0:
            return None
        return max(1, math.ceil(resto))

    def cancelar(self) -> bool:
        with self._trava:
            if self.agendado_ate is None:
                return False
            if self._cancelar_sem_levantar() != 0:
                return False
            self.agendado_ate = None
            return True


_MAX_PROGRAMAS = 15     # nomes na frase do cartão: o portão recusa frase acima de 800 caracteres
_MAX_NOME = 28


def criar(win, estado: EstadoEnergia) -> list[Ferramenta]:
    def programas() -> str:
        janelas = win.janelas()
        nomes = sorted({j.app.lower() for j in janelas if j.app})
        itens = [n if len(n) <= _MAX_NOME else n[:_MAX_NOME] + "…" for n in nomes[:_MAX_PROGRAMAS]]
        resto = len(nomes) - len(itens)
        if resto > 0:
            itens.append(f"mais {resto} programa" + ("" if resto == 1 else "s"))
        if any(not j.app for j in janelas):
            itens.append("outros programas não identificados")
        return ", ".join(itens) if itens else "nenhum programa com janela aberta"

    def frase(args: dict) -> str:
        verbo = _VERBO[args["acao"]]
        return (f"{verbo} o computador em {ESPERA_S} segundos. O Windows vai fechar estes programas, "
                f"e trabalho não salvo se perde: {programas()}")

    def executar(args: dict) -> dict:
        estado.agendar(args["acao"])
        return {"agendado": True, "segundos": ESPERA_S, "como_cancelar": _COMO_CANCELAR}

    return [
        Ferramenta(
            nome="energia",
            risco=Risco.VERMELHO,
            descricao=("Reinicia ou desliga o computador, sempre agendado com 60 segundos de espera. "
                       "Programas abertos são fechados e trabalho não salvo se perde. "
                       "Só use quando a pessoa pediu isso."),
            esquema={
                "type": "object",
                "properties": {
                    "acao": {"type": "string", "enum": ["reiniciar", "desligar"],
                             "description": "reiniciar ou desligar o computador."},
                },
                "required": ["acao"],
                "additionalProperties": False,
            },
            executar=executar,
            frase=frase,
            prazo_s=30.0,
        ),
    ]
