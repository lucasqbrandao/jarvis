"""Configuração do Jarvis: leitura e validação."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field, fields
from pathlib import Path


class ConfigInvalida(Exception):
    pass


MODELOS_ACEITOS = ("claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5", "claude-fable-5-2")
_ESFORCOS = ("low", "medium", "high")
_MODOS = ("supervisionado", "observar")
_NOME_SEGREDO = re.compile(r"(?i)(key|chave|senha|password|passwd|secret|segredo|token|credential)")
_CHAVE_APP = re.compile(r"^[a-z0-9_]{1,30}$")


@dataclass(frozen=True)
class Config:
    modelo: str = "claude-opus-5-5"
    modelo_resumo: str = "claude-haiku-5-5"
    esforco: str = "medium"
    max_tokens: int = 8192
    teto_dia_usd: float = 3.0
    teto_tarefa_usd: float = 0.5
    modo: str = "supervisionado"
    simulacao: bool = False
    pastas_liberadas: tuple[str, ...] = ()
    apps: dict[str, dict] = field(default_factory=dict)
    prazo_confirmacao_s: int = 120
    limite_sempre_por_tarefa: int = 5
    max_pedidos_por_tarefa: int = 8
    prazo_tarefa_s: int = 300
    virar_pagina_bytes: int = 16000
    max_fatos_no_contexto: int = 40
    porta: int = 0


def _numero(nome, v):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ConfigInvalida(f"{nome} deve ser um número")
    return v


def _inteiro(nome, v, minimo, maximo):
    if isinstance(v, bool) or not isinstance(v, int):
        raise ConfigInvalida(f"{nome} deve ser um número inteiro")
    if not minimo <= v <= maximo:
        raise ConfigInvalida(f"{nome} deve estar entre {minimo} e {maximo}")
    return v


def _escolha(nome, v, aceitos):
    if not isinstance(v, str) or v not in aceitos:
        raise ConfigInvalida(f"{nome} deve ser um destes: {', '.join(aceitos)}")
    return v


def carregar(caminho: Path) -> Config:
    caminho = Path(caminho)
    if not caminho.exists():
        return Config()
    try:
        bruto = json.loads(caminho.read_text(encoding="utf-8-sig"))
    except (ValueError, OSError) as e:
        raise ConfigInvalida(f"não foi possível ler a configuração: {e}") from e
    if not isinstance(bruto, dict):
        raise ConfigInvalida("a configuração deve ser um objeto JSON")

    campos = {f.name for f in fields(Config)}
    for nome in bruto:
        if nome not in campos:
            if _NOME_SEGREDO.search(nome):
                raise ConfigInvalida(f"segredo não entra na configuração: {nome}")
            raise ConfigInvalida(f"chave desconhecida: {nome}")

    v = dict(bruto)
    padrao = Config()
    for nome in ("modelo", "modelo_resumo"):
        if nome in v:
            _escolha(nome, v[nome], MODELOS_ACEITOS)
    if "esforco" in v:
        _escolha("esforco", v["esforco"], _ESFORCOS)
    if "modo" in v:
        _escolha("modo", v["modo"], _MODOS)
    if "simulacao" in v and not isinstance(v["simulacao"], bool):
        raise ConfigInvalida("simulacao deve ser verdadeiro ou falso")

    for nome, mn, mx in (
        ("max_tokens", 1024, 64000), ("porta", 0, 65535),
        ("prazo_confirmacao_s", 10, 600), ("limite_sempre_por_tarefa", 1, 50),
        ("max_pedidos_por_tarefa", 1, 30), ("prazo_tarefa_s", 30, 3600),
        ("virar_pagina_bytes", 8000, 400000), ("max_fatos_no_contexto", 0, 200),
    ):
        if nome in v:
            _inteiro(nome, v[nome], mn, mx)

    dia = _numero("teto_dia_usd", v.get("teto_dia_usd", padrao.teto_dia_usd))
    tarefa = _numero("teto_tarefa_usd", v.get("teto_tarefa_usd", padrao.teto_tarefa_usd))
    if not 0 < tarefa <= dia <= 50:
        raise ConfigInvalida("é preciso 0 < teto_tarefa_usd <= teto_dia_usd <= 50")
    if "teto_dia_usd" in v:
        v["teto_dia_usd"] = float(dia)
    if "teto_tarefa_usd" in v:
        v["teto_tarefa_usd"] = float(tarefa)

    if "pastas_liberadas" in v:
        p = v["pastas_liberadas"]
        if not isinstance(p, list) or not all(isinstance(x, str) for x in p):
            raise ConfigInvalida("pastas_liberadas deve ser uma lista de textos")
        v["pastas_liberadas"] = tuple(p)

    if "apps" in v:
        apps = v["apps"]
        if not isinstance(apps, dict):
            raise ConfigInvalida("apps deve ser um objeto")
        for chave, app in apps.items():
            if not _CHAVE_APP.fullmatch(chave):
                raise ConfigInvalida(f"nome de app inválido: {chave}")
            if (not isinstance(app, dict) or set(app) != {"nome", "caminho"}
                    or not isinstance(app["nome"], str) or not isinstance(app["caminho"], str)):
                raise ConfigInvalida(f"o app {chave} deve ter só nome e caminho, em texto")

    return Config(**v)
