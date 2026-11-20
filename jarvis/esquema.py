"""Validador mínimo de esquemas de ferramenta (um subconjunto fechado de JSON Schema)."""
from __future__ import annotations

import math

PALAVRAS_SUPORTADAS = frozenset({
    "type", "properties", "required", "additionalProperties", "enum", "items",
    "minimum", "maximum", "maxLength", "minLength", "maxItems", "minItems", "description",
})
TIPOS_SUPORTADOS = frozenset({"object", "string", "integer", "number", "boolean", "array"})
_PALAVRAS_NUMERICAS = ("minimum", "maximum", "maxLength", "minLength", "maxItems", "minItems")

_NOME_DO_TIPO = {
    "object": "um objeto",
    "string": "um texto",
    "integer": "um número inteiro",
    "number": "um número",
    "boolean": "verdadeiro ou falso",
    "array": "uma lista",
}


class EsquemaNaoSuportado(ValueError):
    pass


def conferir_esquema(esquema: dict) -> None:
    """Levanta EsquemaNaoSuportado se o esquema usar algo fora da lista suportada."""
    if not isinstance(esquema, dict):
        raise EsquemaNaoSuportado("o esquema precisa ser um dicionário")
    if esquema.get("type") != "object":
        raise EsquemaNaoSuportado("o esquema de uma ferramenta precisa ser do tipo object")
    _conferir(esquema, "esquema")


def _conferir(no, caminho: str) -> None:
    if not isinstance(no, dict):
        raise EsquemaNaoSuportado(f"{caminho}: o esquema precisa ser um dicionário")
    fora = sorted(str(k) for k in no if k not in PALAVRAS_SUPORTADAS)
    if fora:
        raise EsquemaNaoSuportado(f"{caminho}: palavra-chave não suportada: {', '.join(fora)}")
    tipo = no.get("type")
    if tipo not in TIPOS_SUPORTADOS:
        raise EsquemaNaoSuportado(f"{caminho}: tipo não suportado: {tipo!r}")
    for palavra in _PALAVRAS_NUMERICAS:
        valor = no.get(palavra, 0)
        if isinstance(valor, bool) or not isinstance(valor, (int, float)):
            raise EsquemaNaoSuportado(f"{caminho}: {palavra} precisa ser um número")
    if tipo == "object":
        if no.get("additionalProperties") is not False:
            raise EsquemaNaoSuportado(f"{caminho}: todo objeto precisa de additionalProperties False")
        propriedades = no.get("properties", {})
        if not isinstance(propriedades, dict):
            raise EsquemaNaoSuportado(f"{caminho}: properties precisa ser um dicionário")
        for nome, filho in propriedades.items():
            _conferir(filho, f"{caminho}.{nome}")
        obrigatorios = no.get("required", [])
        if not isinstance(obrigatorios, list) or not all(isinstance(o, str) for o in obrigatorios):
            raise EsquemaNaoSuportado(f"{caminho}: required precisa ser uma lista de textos")
    elif tipo == "array" and "items" in no:
        _conferir(no["items"], f"{caminho}[]")
    if "enum" in no and not isinstance(no["enum"], list):
        raise EsquemaNaoSuportado(f"{caminho}: enum precisa ser uma lista")


def validar(esquema: dict, valor) -> list[str]:
    """Lista de erros em português; vazia quando o valor é válido."""
    erros: list[str] = []
    _validar(esquema, valor, "os argumentos", erros)
    return erros


def _tem_tipo(tipo: str, valor) -> bool:
    if tipo == "object":
        return isinstance(valor, dict)
    if tipo == "string":
        return isinstance(valor, str)
    if tipo == "boolean":
        return isinstance(valor, bool)
    if tipo == "array":
        return isinstance(valor, list)
    if isinstance(valor, bool):
        return False
    if tipo == "integer":
        return isinstance(valor, int)
    if tipo == "number":
        return isinstance(valor, (int, float)) and math.isfinite(valor)
    return False


def _igual(a, b) -> bool:
    return type(a) is type(b) and a == b


def _validar(esquema: dict, valor, nome: str, erros: list[str]) -> None:
    tipo = esquema.get("type")
    if tipo is not None and not _tem_tipo(tipo, valor):
        erros.append(f"{nome} precisa ser {_NOME_DO_TIPO.get(tipo, tipo)}")
        return
    if "enum" in esquema and not any(_igual(valor, opcao) for opcao in esquema["enum"]):
        opcoes = ", ".join(repr(o) for o in esquema["enum"])
        erros.append(f"{nome} precisa ser um destes valores: {opcoes}")
    if tipo == "object":
        _validar_objeto(esquema, valor, nome, erros)
    elif tipo == "array":
        _validar_lista(esquema, valor, nome, erros)
    elif tipo == "string":
        if "maxLength" in esquema and len(valor) > esquema["maxLength"]:
            erros.append(f"{nome} passa de {esquema['maxLength']} caracteres")
        if "minLength" in esquema and len(valor) < esquema["minLength"]:
            erros.append(f"{nome} tem menos de {esquema['minLength']} caracteres")
    elif tipo in ("integer", "number"):
        if "minimum" in esquema and valor < esquema["minimum"]:
            erros.append(f"{nome} precisa ser no mínimo {esquema['minimum']}")
        if "maximum" in esquema and valor > esquema["maximum"]:
            erros.append(f"{nome} precisa ser no máximo {esquema['maximum']}")


def _validar_objeto(esquema: dict, valor: dict, nome: str, erros: list[str]) -> None:
    propriedades = esquema.get("properties", {})
    for chave in esquema.get("required", []):
        if chave not in valor:
            erros.append(f"falta o argumento «{chave}»")
    for chave, item in valor.items():
        if chave not in propriedades:
            if esquema.get("additionalProperties") is False:
                erros.append(f"o argumento «{chave}» não existe")
            continue
        _validar(propriedades[chave], item, f"«{chave}»", erros)


def _validar_lista(esquema: dict, valor: list, nome: str, erros: list[str]) -> None:
    if "maxItems" in esquema and len(valor) > esquema["maxItems"]:
        erros.append(f"{nome} passa de {esquema['maxItems']} itens")
    if "minItems" in esquema and len(valor) < esquema["minItems"]:
        erros.append(f"{nome} tem menos de {esquema['minItems']} itens")
    itens = esquema.get("items")
    if itens is not None:
        for i, item in enumerate(valor):
            _validar(itens, item, f"item {i + 1} de {nome}", erros)
