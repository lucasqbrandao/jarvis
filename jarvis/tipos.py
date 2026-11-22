"""Tipos compartilhados do Jarvis."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable


class Risco(str, Enum):
    VERDE = "V"
    AMARELO = "A"
    VERMELHO = "R"


@dataclass(frozen=True)
class Ferramenta:
    nome: str
    risco: Risco
    descricao: str
    esquema: dict
    executar: Callable[[dict], Any]
    frase: Callable[[dict], str]
    alvo: Callable[[dict], str] | None = None
    prazo_s: float = 15.0
    frase_log: Callable[[dict], str] | None = None
    vira_pagina: bool = False
    aviso_pagina: str | None = None     # com vira_pagina, o aviso ao virar a página no lugar do de esquecer
    espera_no_parar: bool = False       # o Parar não abandona a chamada em curso, só o prazo (ela confere o Parar)


@dataclass(frozen=True)
class Uso:
    entrada: int = 0
    saida: int = 0
    cache_leitura: int = 0
    cache_escrita: int = 0


@dataclass(frozen=True)
class ChamadaFerramenta:
    id: str
    nome: str
    argumentos: dict


@dataclass(frozen=True)
class Resposta:
    texto: str
    chamadas: tuple[ChamadaFerramenta, ...]
    motivo_parada: str
    modelo: str
    uso: Uso
    blocos: list[dict]


class ErroCerebro(Exception):
    def __init__(self, tipo: str, mensagem: str, *, tentar_de_novo: bool, enviado: bool):
        super().__init__(mensagem)
        self.tipo = tipo
        self.mensagem = mensagem
        self.tentar_de_novo = tentar_de_novo
        self.enviado = enviado
