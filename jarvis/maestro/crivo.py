"""Crivo de saída: confere o texto que vai ao Maestro. Recusa, nunca conserta."""
from __future__ import annotations

import unicodedata
from typing import Callable

from jarvis.texto import limpar_texto

LIMITE_MODELO = 600
LIMITE_DIRETO = 3900
MARCA_MODELO = "[Escrito pelo Jarvis, confirmado pelo fundador] "

_CATEGORIAS_PROIBIDAS = frozenset({"Cc", "Cf", "Co", "Cn", "Cs", "Zl", "Zp"})

# Invisíveis de outras categorias (Mn, Lo, So) que o cartão não mostraria.
# Não se recusa todo Mn, para não barrar acento decomposto.
_INVISIVEIS_PROIBIDOS = frozenset(
    {0x034F, 0x115F, 0x1160, 0x17B4, 0x17B5, 0x180B, 0x180C, 0x180D, 0x180F, 0x3164, 0xFFA0, 0x2800,
     0x16FE4}
    | set(range(0xFE00, 0xFE0F + 1))
    | set(range(0xE0100, 0xE01EF + 1))
)


class Recusa(ValueError):
    """A mensagem é a frase para o dono."""


def _invisivel(texto: str, multilinha: bool) -> tuple[int, str] | None:
    for posicao, c in enumerate(texto):
        if c == "\n" and multilinha:
            continue
        if unicodedata.category(c) in _CATEGORIAS_PROIBIDAS or ord(c) in _INVISIVEIS_PROIBIDOS:
            return posicao, c
    return None


def conferir(texto: str, *, multilinha: bool, limite: int, mascarar: Callable[[str], str]) -> str:
    if not isinstance(texto, str) or not texto:
        raise Recusa("a mensagem está vazia")
    if texto[0].isspace() or texto[-1].isspace():
        raise Recusa("a mensagem começa ou termina com espaço")
    if len(texto) > limite:
        raise Recusa(f"a mensagem é grande demais: {len(texto)} caracteres, o limite é {limite}")
    achado = _invisivel(texto, multilinha)
    if achado is not None:
        posicao, c = achado
        if c == "\n":
            raise Recusa("pelo Jarvis a mensagem precisa ter uma linha só; para mais linhas use @maestro")
        raise Recusa(
            f"a mensagem tem um caractere invisível ou de controle (U+{ord(c):04X}), na posição {posicao}"
        )
    if mascarar(texto) != texto:
        raise Recusa("a mensagem parece conter um segredo; não envio segredos")
    if not multilinha and limpar_texto(texto) != texto:
        raise Recusa("a mensagem tem um caractere invisível ou de controle")
    return texto
