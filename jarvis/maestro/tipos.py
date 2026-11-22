"""Tipos do pacote maestro: o erro do Wire, a fala, o retrato da conversa e os estados."""
from __future__ import annotations

from dataclasses import dataclass

ESTADOS = ("livre", "trabalhando", "precisa", "parado", "sem_contato")


class ErroWire(Exception):
    """Falha ao falar com o Wire. `mensagem` é a frase para o dono; `codigo` é uma etiqueta fixa.

    Códigos: sem_contato, chave_trocada, outro_programa, credencial, protocolo, formato,
    nao_rodando, nao_aceita, trancado, espera, indisponivel, proibido, nao_achado, recusado.
    `status` é o código HTTP da resposta que virou este erro; `None` quando não houve resposta.
    """

    def __init__(self, codigo: str, mensagem: str, *, status: int | None = None) -> None:
        super().__init__(mensagem)
        self.codigo = codigo
        self.mensagem = mensagem
        self.status = status


@dataclass(frozen=True)
class Fala:
    id: str
    autor: str  # "voce" ou "maestro"
    tipo: str  # "mensagem", "andamento", "final" ou "divisor"
    texto: str
    marca: str | None


@dataclass(frozen=True)
class Retrato:
    chat_ligado: bool | None
    situacao: str
    falas: tuple[Fala, ...]
