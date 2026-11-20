"""Cérebro: a interface que o laço do Jarvis usa para pensar.

Quem implementa: `CerebroAnthropic` (jarvis/cerebro/anthropic_adaptador.py) e, nos testes,
`CerebroFalso` (tests/falso.py).
"""
from __future__ import annotations

import threading
from typing import Callable, Protocol

from jarvis.tipos import Resposta


class Cerebro(Protocol):
    def pensar(self, mensagens: list[dict], ferramentas: list[dict], *, sistema: str, modelo: str,
               max_tokens: int, esforco: str, ao_texto: Callable[[str], None],
               parado: threading.Event) -> Resposta:
        """Manda a conversa ao modelo e devolve a resposta inteira.

        `ao_texto` recebe cada pedaço de texto assim que chega; `parado` ligado interrompe a
        chamada com `ErroCerebro` de tipo "parado".
        """
        ...
