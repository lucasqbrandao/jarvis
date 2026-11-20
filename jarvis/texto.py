"""Limpeza de texto vindo de fora."""
from __future__ import annotations

import re

_PERIGOSOS = re.compile(
    "[\u0000-\u001f\u007f-\u009f\u200e\u200f\u2028\u2029\u202a-\u202e\u2066-\u2069]"
)


def limpar_texto(s: str, limite: int | None = None) -> str:
    r = _PERIGOSOS.sub(" ", s)
    if limite is not None:
        r = r[:limite]
    return r
