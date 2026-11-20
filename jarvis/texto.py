"""Limpeza de texto vindo de fora."""
from __future__ import annotations

import re

_PERIGOSOS = re.compile(
    "[\u0000-\u001f\u007f-\u009f‎‏‪-‮⁦-⁩]"
)


def limpar_texto(s: str, limite: int | None = None) -> str:
    r = _PERIGOSOS.sub(" ", s)
    if limite is not None:
        r = r[:limite]
    return r
