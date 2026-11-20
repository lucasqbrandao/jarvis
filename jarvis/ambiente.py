"""Ambiente de variáveis para os processos que o Jarvis inicia."""
from __future__ import annotations

import os
import re
from pathlib import Path

_NOME_SECRETO = re.compile(r"(?i)(key|token|secret|senha|password|passwd|credential|anthropic|auth)")


def ambiente_limpo() -> dict[str, str]:
    """O ambiente atual sem as variáveis cujo nome parece guardar um segredo."""
    return {nome: valor for nome, valor in os.environ.items() if not _NOME_SECRETO.search(nome)}


def ambiente_minimo(pasta_sistema: Path) -> dict[str, str]:
    """Só o que um utilitário do próprio Windows precisa: nada herdado do Jarvis."""
    pasta = Path(pasta_sistema)
    windows = str(pasta.parent)
    return {"SystemRoot": windows, "windir": windows, "PATH": str(pasta)}
