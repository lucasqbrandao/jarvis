"""Ferramenta de leitura do uso do sistema."""
from __future__ import annotations

from jarvis.texto import limpar_texto
from jarvis.tipos import Ferramenta, Risco

_TOPO = 5
_ESQUEMA_VAZIO = {"type": "object", "properties": {}, "additionalProperties": False}


def _resumo(p: dict) -> dict:
    return {
        "nome": limpar_texto(str(p["nome"]), 120), "pid": p["pid"],
        "cpu_pct": p["cpu_pct"], "memoria_mb": p["memoria_mb"],
    }


def criar(win) -> list[Ferramenta]:
    def uso(_args: dict) -> dict:
        procs = win.processos()
        return {
            "cpu_pct": win.cpu_pct(),
            "memoria": win.memoria(),
            "discos": win.discos(),
            "mais_cpu": [_resumo(p) for p in sorted(procs, key=lambda p: p["cpu_pct"], reverse=True)[:_TOPO]],
            "mais_memoria": [_resumo(p) for p in sorted(procs, key=lambda p: p["memoria_mb"], reverse=True)[:_TOPO]],
        }

    return [
        Ferramenta(
            nome="uso_do_sistema",
            risco=Risco.VERDE,
            descricao="Mede o uso de CPU, memória e disco e lista os cinco processos que mais gastam de cada.",
            esquema=dict(_ESQUEMA_VAZIO),
            executar=uso,
            frase=lambda _a: "Medir o uso de CPU, memória e disco",
            prazo_s=20.0,
        ),
    ]
