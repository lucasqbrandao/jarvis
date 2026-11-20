"""Cérebro de mentira para os testes: segue um roteiro e guarda o que lhe pediram."""
from __future__ import annotations

import copy
import threading
from typing import Callable

from jarvis.tipos import ChamadaFerramenta, ErroCerebro, Resposta, Uso


def resposta_texto(texto: str, *, modelo: str = "claude-opus-5-5", uso: Uso = Uso(100, 20, 0, 0)) -> Resposta:
    return Resposta(texto=texto, chamadas=(), motivo_parada="end_turn", modelo=modelo, uso=uso,
                    blocos=[{"type": "text", "text": texto}])


def resposta_ferramenta(nome: str, argumentos: dict, *, id: str = "tu_1", texto: str = "",
                        modelo: str = "claude-opus-5-5", uso: Uso = Uso(100, 20, 0, 0)) -> Resposta:
    blocos: list[dict] = []
    if texto:
        blocos.append({"type": "text", "text": texto})
    blocos.append({"type": "tool_use", "id": id, "name": nome, "input": argumentos})
    return Resposta(texto=texto, chamadas=(ChamadaFerramenta(id, nome, argumentos),),
                    motivo_parada="tool_use", modelo=modelo, uso=uso, blocos=blocos)


def _pedacos(texto: str) -> list[str]:
    """Parte o texto em pedaços pequenos: pelo menos dois, quando há dois caracteres ou mais."""
    if not texto:
        return []
    tamanho = max(1, min(8, (len(texto) + 1) // 2))
    return [texto[i:i + tamanho] for i in range(0, len(texto), tamanho)]


class CerebroFalso:
    """Cada item do roteiro é uma `Resposta`, uma exceção (levantada) ou uma função das mensagens."""

    def __init__(self, roteiro: list):
        self._roteiro = list(roteiro)
        self._proximo = 0
        self.pedidos: list[dict] = []

    def pensar(self, mensagens: list[dict], ferramentas: list[dict], *, sistema: str, modelo: str,
               max_tokens: int, esforco: str, ao_texto: Callable[[str], None],
               parado: threading.Event) -> Resposta:
        self.pedidos.append(copy.deepcopy({
            "mensagens": mensagens, "ferramentas": ferramentas, "sistema": sistema,
            "modelo": modelo, "max_tokens": max_tokens, "esforco": esforco,
        }))
        if self._proximo >= len(self._roteiro):
            raise AssertionError(
                f"roteiro esgotado: o cérebro de mentira tinha {len(self._roteiro)} item(ns) "
                f"e recebeu a chamada número {self._proximo + 1}")
        item = self._roteiro[self._proximo]
        self._proximo += 1
        if isinstance(item, BaseException):
            raise item
        resposta = item(copy.deepcopy(mensagens)) if callable(item) else item
        self._verificar_parado(parado)
        for pedaco in _pedacos(resposta.texto):
            self._verificar_parado(parado)
            ao_texto(pedaco)
        return resposta

    @staticmethod
    def _verificar_parado(parado: threading.Event) -> None:
        if parado.is_set():
            raise ErroCerebro("parado", "Parado pela pessoa.", tentar_de_novo=False, enviado=True)
