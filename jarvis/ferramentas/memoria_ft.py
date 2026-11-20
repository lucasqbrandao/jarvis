"""Ferramentas da memória do Jarvis: buscar, lembrar, corrigir, exportar e esquecer."""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime
from pathlib import Path

from jarvis.caminhos import Caminhos
from jarvis.copia import copiar_dados
from jarvis.memoria import ChaveJaExiste, ChaveNaoExiste, Memoria
from jarvis.tipos import Ferramenta, Risco

_ORIGEM = "conversa"
_MIN_TERMO = 2
_AMOSTRA_NA_FRASE = 3
_ABREVIAR_GUARDADO = 120

_VAZIO = {"type": "object", "properties": {}, "additionalProperties": False}
_CHAVE = {"type": "string", "minLength": 1, "maxLength": 80,
          "description": "Nome curto do fato, por exemplo cafe_favorito."}
_VALOR = {"type": "string", "minLength": 1, "maxLength": 500,
          "description": "O que deve ficar guardado sobre essa chave."}
_ESQUEMA_FATO = {
    "type": "object",
    "properties": {"chave": _CHAVE, "valor": _VALOR},
    "required": ["chave", "valor"],
    "additionalProperties": False,
}
_ESQUEMA_BUSCA = {
    "type": "object",
    "properties": {"consulta": {
        "type": "string", "minLength": 0, "maxLength": 200,
        "description": "Palavras a procurar; vazio mostra tudo o que está guardado."}},
    "required": ["consulta"],
    "additionalProperties": False,
}
_ESQUEMA_ESQUECER = {
    "type": "object",
    "properties": {
        "tipo": {"type": "string", "enum": ["fato", "fala", "periodo", "tudo"],
                 "description": "O que apagar: um fato, uma fala, um período ou tudo."},
        "chave": {"type": "string", "minLength": 1, "maxLength": 80,
                  "description": "Chave do fato, quando o tipo é fato."},
        "id": {"type": "integer", "description": "Número da fala, quando o tipo é fala."},
        "de": {"type": "string", "minLength": 10, "maxLength": 10,
               "description": "Data inicial AAAA-MM-DD, quando o tipo é periodo."},
        "ate": {"type": "string", "minLength": 10, "maxLength": 10,
                "description": "Data final AAAA-MM-DD, quando o tipo é periodo."},
    },
    "required": ["tipo"],
    "additionalProperties": False,
}


def _normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto.casefold())
    return "".join(c for c in sem_acento if not unicodedata.combining(c))


def _termos(consulta: str) -> list[str]:
    limpo = "".join(c if (c.isalnum() or c.isspace()) else " " for c in _normalizar(consulta))
    return [t for t in limpo.split() if len(t) >= _MIN_TERMO]


def _abreviar(valor: str) -> str:
    """O valor já guardado, na frase do cartão: até 120 caracteres, com "…" quando corta."""
    return valor if len(valor) <= _ABREVIAR_GUARDADO else valor[:_ABREVIAR_GUARDADO] + "…"


def _data_br(texto: str) -> str:
    """'2026-10-14 09:30:00' (ou só a data) vira '14/10/2026'."""
    try:
        return datetime.strptime(texto[:10], "%Y-%m-%d").strftime("%d/%m/%Y")
    except ValueError:
        return texto


def criar(memoria: Memoria, con, trava, caminhos: Caminhos) -> list[Ferramenta]:
    # ----- buscar -----

    def frase_buscar(a: dict) -> str:
        consulta = a["consulta"].strip()
        if not consulta:
            return "Mostrar tudo o que sei"
        return f'Buscar na memória por "{consulta}"'

    def buscar(a: dict) -> dict:
        consulta = a["consulta"].strip()
        fatos = memoria.fatos()
        trechos: list[dict] = []
        if consulta:
            termos = _termos(consulta)
            fatos = [f for f in fatos
                     if any(t in _normalizar(f["chave"] + " " + f["valor"]) for t in termos)]
            trechos = [
                {"id": t["id"], "quando": _data_br(t["quando"]), "quem": t["quem"],
                 "trecho": t["trecho"]}
                for t in memoria.buscar(consulta)
            ]
        return {"fatos": fatos, "trechos": trechos, "contagens": memoria.contagens()}

    # ----- lembrar e corrigir -----

    def lembrar(a: dict) -> dict:
        try:
            return memoria.lembrar(a["chave"], a["valor"], _ORIGEM)
        except ChaveJaExiste as e:
            raise ValueError(
                f'já existe: {e.chave} = "{e.valor_atual}". Use corrigir_fato.') from e

    def corrigir(a: dict) -> dict:
        try:
            return memoria.corrigir(a["chave"], a["valor"], _ORIGEM)
        except ChaveNaoExiste as e:
            raise ValueError(f"não existe: {e.chave}. Use lembrar_fato.") from e

    def frase_corrigir(a: dict) -> str:
        atual = memoria.fato(a["chave"])
        if atual is None:
            return f"Corrigir na memória: {a['chave']} (não existe hoje)"
        return f'Corrigir na memória: {a["chave"]} — de "{_abreviar(atual["valor"])}" para "{a["valor"]}"'

    # ----- exportar -----

    def exportar(_a: dict) -> dict:
        caminhos.exportacoes.mkdir(parents=True, exist_ok=True)
        arquivo = memoria.exportar(caminhos.exportacoes)
        copia = copiar_dados(con, trava, caminhos)
        return {"exportacao": arquivo.name, "copia": Path(copia["pasta"]).name,
                "contagens": memoria.contagens()}

    # ----- esquecer -----

    def alvo_de(a: dict) -> dict:
        tipo = a["tipo"]
        if tipo == "fato":
            return {"tipo": tipo, "chave": a.get("chave")}
        if tipo == "fala":
            return {"tipo": tipo, "id": a.get("id")}
        if tipo == "periodo":
            return {"tipo": tipo, "de": a.get("de"), "ate": a.get("ate")}
        return {"tipo": tipo}

    def previa(a: dict) -> tuple[dict, dict]:
        """(alvo, prévia); levanta ValueError se o alvo é inválido ou não há o que apagar."""
        alvo = alvo_de(a)
        p = memoria.previa_esquecer(alvo)  # AlvoInvalido é ValueError
        if not p["fatos"] and not p["falas"] and not p["resumos"]:
            raise ValueError("não há nada para apagar com esse alvo")
        if alvo["tipo"] == "fato" and not p["fatos"]:
            raise ValueError(f"não existe o fato {alvo['chave']}")
        return alvo, p

    def frase_esquecer(a: dict) -> str:
        alvo, p = previa(a)
        inicio = "APAGAR da memória, sem volta: "
        tipo = alvo["tipo"]
        if tipo == "fato":
            f = p["fatos"][0]
            frase = f'{inicio}o fato {f["chave"]} = "{_abreviar(f["valor"])}"'
            if p["falas"]:
                frase += f" e {p['falas']} falas que citam esse valor"
            if p["resumos"]:
                frase += f" e {p['resumos']} resumos"
            return frase
        if tipo == "fala":
            fala = p["amostra"][0]
            return f'{inicio}a fala de {_data_br(fala["quando"])}: "{fala["texto"]}"'
        if tipo == "periodo":
            frase = (f"{inicio}{p['falas']} falas e {p['resumos']} resumos entre "
                     f"{_data_br(alvo['de'])} e {_data_br(alvo['ate'])}")
            primeiras = "; ".join(f'"{f["texto"]}"' for f in p["amostra"][:_AMOSTRA_NA_FRASE])
            if primeiras:
                frase += f". As primeiras: {primeiras}"
            return frase
        return (f"APAGAR TODA a memória, sem volta: {len(p['fatos'])} fatos, "
                f"{p['falas']} falas e {p['resumos']} resumos")

    def frase_log_esquecer(a: dict) -> str:
        alvo, p = previa(a)
        return (f"Apagar da memória ({alvo['tipo']}): {len(p['fatos'])} fatos, "
                f"{p['falas']} falas, {p['resumos']} resumos")

    def esquecer(a: dict) -> dict:
        r = memoria.esquecer(alvo_de(a))
        return {"fatos": len(r["fatos"]), "falas": r["falas"], "resumos": r["resumos"]}

    return [
        Ferramenta(
            nome="buscar_memoria",
            risco=Risco.VERDE,
            descricao="Procura na memória os fatos guardados e as falas antigas da conversa "
                      "que citam as palavras da consulta; consulta vazia mostra tudo.",
            esquema=_ESQUEMA_BUSCA,
            executar=buscar,
            frase=frase_buscar,
        ),
        Ferramenta(
            nome="lembrar_fato",
            risco=Risco.AMARELO,
            descricao="Guarda na memória um fato novo sobre a pessoa, com uma chave e um valor; "
                      "se a chave já existe, use corrigir_fato.",
            esquema=_ESQUEMA_FATO,
            executar=lembrar,
            frase=lambda a: f'Guardar na memória: {a["chave"]} = "{a["valor"]}"',
            alvo=lambda a: a["chave"],
            frase_log=lambda a: f"Guardar na memória: {a['chave']}",
        ),
        Ferramenta(
            nome="corrigir_fato",
            risco=Risco.AMARELO,
            descricao="Troca o valor de um fato que já está na memória, guardando o valor "
                      "antigo no histórico; se a chave não existe, use lembrar_fato.",
            esquema=_ESQUEMA_FATO,
            executar=corrigir,
            frase=frase_corrigir,
            alvo=lambda a: a["chave"],
            frase_log=lambda a: f"Corrigir na memória: {a['chave']}",
        ),
        Ferramenta(
            nome="exportar_memoria",
            risco=Risco.AMARELO,
            descricao="Exporta toda a memória para um arquivo e faz uma cópia de segurança do "
                      "banco, da configuração e do log de auditoria, dentro do projeto.",
            esquema=dict(_VAZIO),
            executar=exportar,
            frase=lambda _a: ("Exportar a memória para dados/exportacoes e copiar o banco, a "
                              "configuração e o log de auditoria para copias/, dentro do projeto"),
            alvo=None,                # sem «sempre»: cada exportação é uma cópia nova de tudo
            prazo_s=60.0,
        ),
        Ferramenta(
            nome="esquecer",
            risco=Risco.VERMELHO,
            descricao="Apaga da memória, sem volta, um fato, uma fala, um período ou tudo; "
                      "a pessoa sempre confirma vendo exatamente o que será apagado.",
            esquema=_ESQUEMA_ESQUECER,
            executar=esquecer,
            frase=frase_esquecer,
            frase_log=frase_log_esquecer,
            vira_pagina=True,
        ),
    ]
