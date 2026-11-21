"""Arquivo de ajuste do Maestro (`dados/maestro.json`): porta, chave do servidor e terminal escolhido.

Nunca guarda segredo. A credencial mora só no cofre do Windows. Um valor de texto com 64
hexadecimais seguidos tem cara de credencial e é recusado, na leitura e na gravação.
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from jarvis.caminhos import gravar_conferindo

_CARA_DE_CREDENCIAL = re.compile(r"[0-9A-Fa-f]{64}")


@dataclass(frozen=True)
class Ajuste:
    porta: int = 7434
    chave_hex: str = ""
    aparelho_id: str | None = None
    terminal_id: str | None = None
    terminal_nome: str | None = None


class AjusteInvalido(Exception):
    pass


_CHAVES = frozenset(campo.name for campo in fields(Ajuste))
_OPCIONAIS = ("aparelho_id", "terminal_id", "terminal_nome")


def _conferir(dados: object) -> Ajuste:
    if not isinstance(dados, dict):
        raise AjusteInvalido("O arquivo de ajuste do Maestro não é um objeto.")
    if set(dados) != _CHAVES:
        raise AjusteInvalido("O arquivo de ajuste do Maestro não tem as chaves esperadas.")
    porta = dados["porta"]
    if not isinstance(porta, int) or isinstance(porta, bool) or not 1 <= porta <= 65535:
        raise AjusteInvalido("A porta no ajuste do Maestro não é válida.")
    if not isinstance(dados["chave_hex"], str):
        raise AjusteInvalido("A chave do servidor no ajuste do Maestro não é texto.")
    for nome in _OPCIONAIS:
        if dados[nome] is not None and not isinstance(dados[nome], str):
            raise AjusteInvalido(f"O valor de {nome} no ajuste do Maestro não é texto.")
    for nome in ("chave_hex", *_OPCIONAIS):
        valor = dados[nome]
        if isinstance(valor, str) and _CARA_DE_CREDENCIAL.search(valor):
            raise AjusteInvalido("O ajuste do Maestro tem um valor com cara de credencial. Credencial não fica em arquivo.")
    return Ajuste(**dados)


def ler(caminho: Path) -> Ajuste | None:
    try:
        bruto = Path(caminho).read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError) as erro:
        raise AjusteInvalido("Não consegui ler o arquivo de ajuste do Maestro.") from erro
    try:
        dados = json.loads(bruto)
    except (ValueError, RecursionError) as erro:
        raise AjusteInvalido("O arquivo de ajuste do Maestro não é JSON válido.") from erro
    return _conferir(dados)


def gravar(caminho: Path, ajuste: Ajuste) -> None:
    dados = asdict(ajuste)
    _conferir(dados)
    conteudo = (json.dumps(dados, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    gravar_conferindo(Path(caminho), conteudo)


def apagar(caminho: Path) -> bool:
    try:
        Path(caminho).unlink()
    except FileNotFoundError:
        return False
    return True
