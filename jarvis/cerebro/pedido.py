"""Pedido ao modelo e leitura da resposta, sem depender do pacote da Anthropic."""
from __future__ import annotations

import json

from jarvis.tipos import ChamadaFerramenta, Resposta, Uso


def montar_pedido(*, mensagens: list[dict], ferramentas: list[dict], sistema: str, modelo: str,
                  max_tokens: int, esforco: str) -> dict:
    """Devolve os argumentos de `client.messages.stream(**pedido)`.

    Não altera `mensagens` nem `ferramentas`. Não usa temperatura, `tool_choice`, `budget_tokens`,
    `betas` nem `fallbacks` (a reserva automática de recusa fica fora da v1).
    """
    pedido: dict = {
        "model": modelo,
        "max_tokens": max_tokens,
        "system": [{"type": "text", "text": sistema, "cache_control": {"type": "ephemeral"}}],
        "messages": list(mensagens),
        "thinking": {"type": "adaptive"},
        "output_config": {"effort": esforco},
    }
    if ferramentas:
        pedido["tools"] = list(ferramentas)
    return pedido


def bytes_do_pedido(*, mensagens: list[dict], ferramentas: list[dict], sistema: str) -> int:
    """Tamanho em bytes (UTF-8) do que o pedido carrega: sistema, ferramentas e mensagens."""
    corpo = {"system": sistema, "tools": ferramentas, "messages": mensagens}
    return len(json.dumps(corpo, ensure_ascii=False).encode("utf-8"))


def normalizar_resposta(mensagem: dict) -> Resposta:
    """Converte a mensagem final da API (dicionário simples) em `Resposta`.

    `blocos` guarda o conteúdo inteiro, inclusive blocos de raciocínio, para ser devolvido ao
    modelo sem alteração no turno seguinte.
    """
    blocos = list(mensagem.get("content") or [])
    textos: list[str] = []
    chamadas: list[ChamadaFerramenta] = []
    for bloco in blocos:
        tipo = bloco.get("type")
        if tipo == "text":
            textos.append(bloco.get("text") or "")
        elif tipo == "tool_use":
            chamadas.append(ChamadaFerramenta(bloco["id"], bloco["name"], dict(bloco.get("input") or {})))
    uso_bruto = mensagem.get("usage") or {}
    uso = Uso(
        entrada=uso_bruto.get("input_tokens") or 0,
        saida=uso_bruto.get("output_tokens") or 0,
        cache_leitura=uso_bruto.get("cache_read_input_tokens") or 0,
        cache_escrita=uso_bruto.get("cache_creation_input_tokens") or 0,
    )
    return Resposta(
        texto="".join(textos),
        chamadas=tuple(chamadas),
        motivo_parada=mensagem.get("stop_reason") or "",
        modelo=mensagem.get("model") or "",
        uso=uso,
        blocos=blocos,
    )
