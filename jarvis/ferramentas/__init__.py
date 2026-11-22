"""Registro da v1: a tabela do desenho e a montagem das ferramentas no portão."""
from __future__ import annotations

from pathlib import Path

from jarvis.auditoria import Auditoria
from jarvis.ferramentas import apps, energia, janelas, maestro_ft, memoria_ft, organizar, pastas, sistema
from jarvis.maestro.servico import Maestro
from jarvis.mascara import mascarar
from jarvis.tipos import Risco

TABELA_V1: dict[str, Risco] = {
    "buscar_memoria": Risco.VERDE,
    "lembrar_fato": Risco.AMARELO,
    "corrigir_fato": Risco.AMARELO,
    "exportar_memoria": Risco.AMARELO,
    "esquecer": Risco.VERMELHO,
    "listar_janelas": Risco.VERDE,
    "uso_do_sistema": Risco.VERDE,
    "janela_em_foco": Risco.VERDE,
    "listar_pasta": Risco.VERDE,
    "abrir_app": Risco.AMARELO,
    "organizar_janelas": Risco.AMARELO,
    "energia": Risco.VERMELHO,
    "maestro_estado": Risco.VERDE,
    "maestro_ler": Risco.VERDE,
    "maestro_enviar": Risco.VERMELHO,
}


class RegistroDivergente(Exception):
    """As ferramentas registradas no portão não são as da tabela da v1."""


def conferir_registro(portao) -> None:
    """Compara nome e risco do que está no portão com TABELA_V1 (lida agora)."""
    tabela = TABELA_V1
    registradas = {f.nome: f.risco for f in portao.ferramentas()}
    problemas: list[str] = []
    for nome in registradas:
        if nome not in tabela:
            problemas.append(f"ferramenta fora da tabela da v1: {nome}")
    for nome in tabela:
        if nome not in registradas:
            problemas.append(f"ferramenta da tabela da v1 não registrada: {nome}")
    for nome, risco in registradas.items():
        if nome in tabela and tabela[nome] != risco:
            problemas.append(f"risco diferente da tabela em {nome}: registrada {risco.value}, "
                             f"tabela {tabela[nome].value}")
    if problemas:
        raise RegistroDivergente("O registro de ferramentas não confere com a tabela da v1: "
                                 + "; ".join(problemas))


def montar(portao, *, memoria, con, trava, caminhos, config, win, parado, estado_energia,
           perfil: Path, maestro: Maestro | None = None) -> list[str]:
    """Cria as ferramentas com as oito fábricas, registra todas e confere o registro.

    Sem `maestro`, as três ferramentas do Maestro entram ligadas a um Maestro desligado (sem preparo).

    Devolve os avisos, em português, do que a configuração pediu e foi recusado.
    """
    avisos: list[str] = []
    if maestro is None:
        maestro = Maestro(ajuste=None, ponte=None, auditoria=Auditoria(caminhos.auditoria), mascarar=mascarar)

    liberadas: list[Path] = []
    for texto in config.pastas_liberadas:
        try:
            liberadas.append(pastas.validar_pasta_liberada(texto, perfil=perfil, projeto=caminhos.raiz))
        except (ValueError, OSError) as erro:
            avisos.append(f"pasta não liberada: {texto} — {erro}")

    proibidas = [*liberadas, caminhos.raiz]
    liberados: dict[str, apps.AppLiberado] = {}
    for chave, app in config.apps.items():
        try:
            liberados[chave] = apps.validar_app(chave, app["nome"], app["caminho"], proibidas=proibidas)
        except (ValueError, OSError) as erro:
            avisos.append(f"app não liberado: {chave} — {erro}")

    feitas = [
        *memoria_ft.criar(memoria, con, trava, caminhos),
        *janelas.criar(win),
        *sistema.criar(win),
        *pastas.criar(liberadas, parado),
        *apps.criar(liberados, win, parado),
        *organizar.criar(win, parado),
        *energia.criar(win, estado_energia),
        *maestro_ft.criar(maestro, modo=lambda: portao.modo, simulacao=lambda: bool(portao.simulacao)),
    ]
    # primeiro as da tabela, na ordem dela; depois as outras. Nunca se filtra: o que sobra é visto na conferência.
    posicao = {nome: n for n, nome in enumerate(TABELA_V1)}
    da_tabela = sorted((f for f in feitas if f.nome in posicao), key=lambda f: posicao[f.nome])
    de_fora = [f for f in feitas if f.nome not in posicao]
    for ferramenta in [*da_tabela, *de_fora]:
        portao.registrar(ferramenta)

    conferir_registro(portao)
    return avisos
