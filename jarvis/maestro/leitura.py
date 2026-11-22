"""Leitura das respostas do Wire: JSON entra, tipos do projeto saem.

Toda suposição sobre o formato do Wire mora neste arquivo, e só nele. Cada nome de chave do
Wire leva ao lado o comentário `A PROVAR NO M0` (ainda não foi visto ao vivo). As funções são
puras e só falham com `ErroWire("formato", ...)`.
"""
from __future__ import annotations

import json
import re

from jarvis.maestro.tipos import ErroWire, Fala, Retrato

_TOKEN = re.compile(r"[0-9a-f]{64}")

_AUTORES = {"user": "voce", "agent": "maestro"}  # A PROVAR NO M0: role "user" e "agent"
_TIPOS = {  # A PROVAR NO M0: kind "message", "progress", "final", "divider"
    "message": "mensagem",
    "progress": "andamento",
    "final": "final",
    "divider": "divisor",
}

_FRASES_ERRO = {
    "credencial": "O Maestri não aceitou a credencial do Jarvis. É preciso parear de novo.",
    "trancado": "A área de trabalho está trancada no Maestri.",
    "proibido": "O Maestri não deixou o Jarvis fazer isso.",
    "nao_achado": "O Maestri não achou o que o Jarvis pediu.",
    "nao_rodando": "O Maestro não está rodando agora.",
    "nao_aceita": "O Maestro não está aceitando mensagens agora.",
    "espera": "O Maestri pediu para esperar um pouco.",
    "indisponivel": "O Maestri está com problema agora.",
    "recusado": "O Maestri recusou o pedido.",
}


def _erro_formato(o_que: str) -> ErroWire:
    return ErroWire("formato", f"O Maestri respondeu num formato que o Jarvis não entende ({o_que}).")


def _texto(valor: object) -> str | None:
    return valor if isinstance(valor, str) else None


def _id(valor: object) -> str | None:
    """Um identificador do Wire: texto, ou inteiro lido como texto (A PROVAR NO M0: o tipo dos ids)."""
    if isinstance(valor, int) and not isinstance(valor, bool):
        return str(valor)
    return _texto(valor)


def _marca(valor: object) -> str | None:
    """A marca de um envio, na forma em que o Jarvis a cria: UUID em minúsculas.

    Medido ao vivo em 22/11/2026 (Maestri 0.31.3): a marca vai em minúsculas e volta em MAIÚSCULAS. Quem
    compara marcas (o serviço, para saber se a mensagem chegou; a página, para não mostrar a mensagem duas
    vezes) recebe sempre esta forma.
    """
    texto = _texto(valor)
    return texto.lower() if texto is not None else None


def _lista(valor: object) -> list:
    return valor if isinstance(valor, list) else []


def _juntar_segmentos(segmentos: object) -> str:
    partes = []
    for segmento in _lista(segmentos):
        if isinstance(segmento, dict):
            texto = _texto(segmento.get("text"))  # A PROVAR NO M0: segments[].text
            if texto is not None:
                partes.append(texto)
    return "".join(partes)


def _inteiro(valor: object) -> int | None:
    return valor if isinstance(valor, int) and not isinstance(valor, bool) else None


def ler_retrato(dados: object) -> Retrato:
    if not isinstance(dados, dict):
        raise _erro_formato("conversa")
    enabled = dados.get("enabled")  # A PROVAR NO M0: enabled
    chat_ligado = enabled if isinstance(enabled, bool) else None
    status = dados.get("status")  # A PROVAR NO M0: status
    situacao = status if isinstance(status, str) else "desconhecido"

    marcas: dict[str, str] = {}
    for ligacao in _lista(dados.get("correlations")):  # A PROVAR NO M0: correlations
        if isinstance(ligacao, dict):
            entrada = _id(ligacao.get("entryId"))  # A PROVAR NO M0: entryId
            marca = _marca(ligacao.get("clientMessageId"))  # A PROVAR NO M0: clientMessageId
            if entrada is not None and marca is not None:
                marcas[entrada] = marca

    falas = []
    for entrada in _lista(dados.get("entries")):  # A PROVAR NO M0: entries
        if not isinstance(entrada, dict):
            continue
        id_ = _id(entrada.get("id"))  # A PROVAR NO M0: id
        papel = _texto(entrada.get("role"))  # A PROVAR NO M0: role
        autor = _AUTORES.get(papel) if papel is not None else None
        if not id_ or autor is None:
            continue
        especie = _texto(entrada.get("kind"))  # A PROVAR NO M0: kind
        tipo = _TIPOS.get(especie, "mensagem") if especie is not None else "mensagem"
        texto = _texto(entrada.get("text"))  # A PROVAR NO M0: text
        if texto is None:
            texto = _juntar_segmentos(entrada.get("segments"))  # A PROVAR NO M0: segments
        marca = _marca(entrada.get("clientMessageId"))  # medido ao vivo: vem na própria fala, em maiúsculas
        if marca is None:
            marca = marcas.get(id_)
        falas.append(Fala(id=id_, autor=autor, tipo=tipo, texto=texto, marca=marca))
    return Retrato(chat_ligado=chat_ligado, situacao=situacao, falas=tuple(falas))


def classificar(retrato: Retrato) -> str:
    situacao = retrato.situacao
    if situacao == "idle":  # A PROVAR NO M0: idle
        return "livre"
    if situacao == "working":  # A PROVAR NO M0: working
        return "trabalhando"
    if situacao == "needsAttention":  # A PROVAR NO M0: needsAttention
        # Sempre "precisa" até o M0 mostrar o que o sinal quer dizer (desenho §6: sinal duvidoso, recusa de
        # envio). A última fala do chat não prova nada: pode ser um final antigo, e o Maestro ter parado
        # depois num pedido de sim ou não que não nasceu do chat.
        return "precisa"
    # A PROVAR NO M0: interrupted, unavailable.notRunning, unavailable.unloaded
    if situacao == "interrupted" or situacao.startswith("unavailable"):
        return "parado"
    return "precisa"  # na dúvida não se envia


def situacao_conhecida(retrato: Retrato) -> bool:
    """Falso quando `classificar` caiu no "precisa" de reserva, por não reconhecer o `status`."""
    situacao = retrato.situacao
    return situacao in ("idle", "working", "needsAttention", "interrupted") or situacao.startswith("unavailable")


def ler_erro(status: int, corpo: bytes) -> ErroWire:
    codigo_wire = ""
    mensagem_wire = ""
    try:
        dados = json.loads(corpo)
    except (ValueError, TypeError):
        dados = None
    if isinstance(dados, dict):
        erro = dados.get("error")  # A PROVAR NO M0: error
        if isinstance(erro, dict):
            codigo_wire = _texto(erro.get("code")) or ""  # A PROVAR NO M0: error.code
            mensagem_wire = _texto(erro.get("message")) or ""  # A PROVAR NO M0: error.message
    junto = f"{codigo_wire} {mensagem_wire}"

    if status == 401:
        codigo = "credencial"
    elif status == 403:
        codigo = "trancado" if "locked" in junto.lower() else "proibido"
    elif status == 404:
        codigo = "nao_achado"
    elif status == 409 or "notRunning" in junto:  # A PROVAR NO M0: notRunning
        codigo = "nao_rodando"
    elif "notAcceptingMessages" in junto:  # A PROVAR NO M0: notAcceptingMessages
        codigo = "nao_aceita"
    elif status == 429:
        codigo = "espera"
    elif 500 <= status <= 599:
        codigo = "indisponivel"
    else:
        codigo = "recusado"
    return ErroWire(codigo, _FRASES_ERRO[codigo], status=status)


def ler_info(dados: object) -> dict:
    if not isinstance(dados, dict):
        raise _erro_formato("informações")
    capacidades = _lista(dados.get("capabilities"))  # A PROVAR NO M0: capabilities
    return {
        "protocolo": _inteiro(dados.get("protocolVersion")),  # A PROVAR NO M0: protocolVersion
        "chat": "terminalChat" in capacidades,  # A PROVAR NO M0: terminalChat
        "papel": _texto(dados.get("role")),  # A PROVAR NO M0: role
    }


def _cartao(item: object) -> dict | None:
    if not isinstance(item, dict):
        return None
    aninhado = item.get("terminal")  # A PROVAR NO M0: items[].terminal
    if isinstance(aninhado, dict):
        return aninhado
    if item.get("kind") == "terminal":  # A PROVAR NO M0: kind "terminal"
        return item
    return None


def ler_terminais(workspace: dict, painel: object) -> list[dict]:
    if not isinstance(workspace, dict) or not isinstance(painel, dict):
        raise _erro_formato("painel")
    terminais = []
    for item in _lista(painel.get("items")):  # A PROVAR NO M0: items
        cartao = _cartao(item)
        if cartao is None:
            continue
        id_ = _id(cartao.get("id"))  # A PROVAR NO M0: id
        if not id_:
            continue
        # Só estas chaves saem. Tela do terminal (preview, chatPreview) nunca é copiada.
        terminais.append({
            "id": id_,
            "nome": _texto(cartao.get("name")) or "",  # A PROVAR NO M0: name
            "andar": _texto(cartao.get("floorName")) or "",  # A PROVAR NO M0: floorName
            "agente": _texto(cartao.get("agentType")) or "",  # A PROVAR NO M0: agentType
            "maestro": cartao.get("isManager") is True,  # A PROVAR NO M0: isManager
            "rodando": cartao.get("isRunning") is True,  # A PROVAR NO M0: isRunning
            "chat": "chatPreview" in cartao,  # A PROVAR NO M0: chatPreview
            "workspace_id": _texto(workspace.get("id")) or "",
            "workspace_nome": _texto(workspace.get("name")) or "",
        })
    return terminais


def ler_workspaces(dados: object) -> list[dict]:
    if not isinstance(dados, dict):
        raise _erro_formato("áreas de trabalho")
    # Cada item segue como veio, com o `id` lido como texto; `ler_terminais` só lê dele `id` e `name`.
    return [{**ws, "id": _id(ws.get("id"))}  # A PROVAR NO M0: workspaces[].id
            for ws in _lista(dados.get("workspaces")) if isinstance(ws, dict)]  # A PROVAR NO M0: workspaces


def ler_pareamento(dados: object) -> dict:
    if not isinstance(dados, dict):
        raise _erro_formato("pareamento")
    token = dados.get("token")  # A PROVAR NO M0: token
    if not isinstance(token, str) or not _TOKEN.fullmatch(token):
        raise _erro_formato("credencial")
    return {
        "token": token,
        "aparelho_id": _texto(dados.get("deviceId")),  # A PROVAR NO M0: deviceId
        "papel": _texto(dados.get("role")),  # A PROVAR NO M0: role
        "protocolo": _inteiro(dados.get("protocolVersion")),  # A PROVAR NO M0: protocolVersion
    }
