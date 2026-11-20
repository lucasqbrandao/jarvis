"""Organizar janelas abertas: lado a lado, uma por monitor ou em tela cheia.

Todo retângulo sai de `calcular` e fica dentro da área de trabalho de um monitor. É isso
que garante que nenhuma janela, a do Jarvis inclusive, vai parar fora da tela.
"""
from __future__ import annotations

import threading

from jarvis.ferramentas.win32 import Monitor
from jarvis.texto import limpar_texto
from jarvis.tipos import Ferramenta, Risco

TOLERANCIA = 16                      # o Windows 10 e 11 têm bordas invisíveis: a janela fica um pouco diferente do pedido
_MAX_TITULO_FRASE = 60
_MAX_TITULO_SAIDA = 120
_ARRANJOS = ("lado_a_lado", "uma_por_monitor", "maximizar")

Retangulo = tuple[int, int, int, int]


def _escolher_monitor(monitores: list[Monitor], monitor: int | None) -> Monitor:
    if not monitores:
        raise ValueError("nenhum monitor foi encontrado")
    if monitor is None:
        return next((m for m in monitores if m.principal), min(monitores, key=lambda m: m.indice))
    achado = next((m for m in monitores if m.indice == monitor), None)
    if achado is None:
        raise ValueError(f"o monitor {monitor} não existe: há {len(monitores)}")
    return achado


def calcular(arranjo: str, monitores: list[Monitor], quantas: int, monitor: int | None) -> list[Retangulo]:
    """Os retângulos (x, y, largura, altura), um por janela, na ordem das janelas."""
    if arranjo not in _ARRANJOS:
        raise ValueError(f"arranjo desconhecido: {limpar_texto(str(arranjo), 30)}")
    if not isinstance(quantas, int) or quantas < 1:
        raise ValueError("é preciso ao menos uma janela")
    if arranjo == "uma_por_monitor":
        if not monitores:
            raise ValueError("nenhum monitor foi encontrado")
        if quantas > len(monitores):
            raise ValueError(f"{quantas} janelas não cabem em {len(monitores)} monitor(es), uma em cada")
        ordem = sorted(monitores, key=lambda m: m.indice)[:quantas]
        return [(m.x, m.y, m.largura, m.altura) for m in ordem]
    alvo = _escolher_monitor(monitores, monitor)
    if arranjo == "maximizar":
        if quantas != 1:
            raise ValueError("tela cheia é para uma janela só")
        return [(alvo.x, alvo.y, alvo.largura, alvo.altura)]
    if quantas != 2:
        raise ValueError("lado a lado é para exatamente duas janelas")
    metade = alvo.largura // 2
    return [(alvo.x, alvo.y, metade, alvo.altura),
            (alvo.x + metade, alvo.y, alvo.largura - metade, alvo.altura)]


def _por_extenso(arranjo: str, monitores: list[Monitor], monitor: int | None) -> str:
    if arranjo == "uma_por_monitor":
        return "uma por monitor"
    n = _escolher_monitor(monitores, monitor).indice
    return f"lado a lado no monitor {n}" if arranjo == "lado_a_lado" else f"tela cheia no monitor {n}"


def criar(win, parado: threading.Event) -> list[Ferramenta]:
    def janelas_pedidas(args: dict) -> list:
        ids = args.get("janelas")
        if not isinstance(ids, list) or not ids:
            raise ValueError("faltam as janelas")
        if len(set(ids)) != len(ids):
            raise ValueError("a mesma janela foi pedida duas vezes")
        existentes = {j.id: j for j in win.janelas()}
        achadas = []
        for id_ in ids:
            j = existentes.get(id_)
            if j is None:
                raise ValueError(f"janela não encontrada: {limpar_texto(str(id_), 30)}")
            achadas.append(j)
        return achadas

    def planejar(args: dict) -> tuple[list, list[Retangulo]]:
        achadas = janelas_pedidas(args)
        retangulos = calcular(args.get("arranjo"), win.monitores(), len(achadas), args.get("monitor"))
        return achadas, retangulos

    def frase(args: dict) -> str:
        achadas, _ = planejar(args)
        como = _por_extenso(args["arranjo"], win.monitores(), args.get("monitor"))
        itens = ", ".join(f'"{limpar_texto(j.titulo, _MAX_TITULO_FRASE)}" ({limpar_texto(j.app, 40)})'
                          for j in achadas)
        return f"Organizar janelas ({como}): {itens}"

    def alvo(args: dict) -> str:
        achadas = janelas_pedidas(args)
        if any(not j.app for j in achadas):
            raise ValueError("há janela de programa não identificado")      # sem alvo, não existe «sempre»
        apps = ",".join(sorted(j.app.lower() for j in achadas))
        return f"{args['arranjo']}|{args.get('monitor') or 0}|{apps}"

    def executar(args: dict) -> dict:
        achadas, retangulos = planejar(args)
        feitas: list[dict] = []
        for j, pedido in zip(achadas, retangulos):
            if parado.is_set():
                break
            win.restaurar(j.id)
            win.mover(j.id, *pedido)
            try:
                ficou: list[int] | None = list(win.retangulo(j.id))
            except OSError:
                ficou = None
            conferido = ficou is not None and all(abs(a - b) <= TOLERANCIA for a, b in zip(pedido, ficou))
            feitas.append({"titulo": limpar_texto(j.titulo, _MAX_TITULO_SAIDA), "pedido": list(pedido),
                           "ficou": ficou, "conferido": conferido})
        faltaram = [limpar_texto(j.titulo, _MAX_TITULO_SAIDA) for j in achadas[len(feitas):]]
        return {"janelas": feitas, "interrompido": bool(faltaram), "nao_movidas": faltaram}

    return [
        Ferramenta(
            nome="organizar_janelas",
            risco=Risco.AMARELO,
            descricao=("Arruma janelas abertas, escolhidas pelo id de listar_janelas: duas lado a lado em um "
                       "monitor, uma em cada monitor, ou uma em tela cheia. Diz se cada janela ficou onde foi pedido."),
            esquema={
                "type": "object",
                "properties": {
                    "arranjo": {"type": "string", "enum": list(_ARRANJOS),
                                "description": "lado_a_lado (duas janelas), uma_por_monitor ou maximizar (uma janela)."},
                    "janelas": {"type": "array", "minItems": 1, "maxItems": 4, "items": {"type": "integer"},
                                "description": "Os ids das janelas, como listar_janelas os mostra, na ordem desejada."},
                    "monitor": {"type": "integer", "minimum": 1, "maximum": 8,
                                "description": "O monitor de destino; sem ele, vale o principal."},
                },
                "required": ["arranjo", "janelas"],
                "additionalProperties": False,
            },
            executar=executar,
            frase=frase,
            alvo=alvo,
        ),
    ]
