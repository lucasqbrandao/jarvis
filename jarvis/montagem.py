"""Montagem: abre o banco, cria os esquemas, semeia a memória e entrega a sessão pronta."""
from __future__ import annotations

import threading
import time
from collections.abc import Callable
from pathlib import Path

from jarvis.auditoria import Auditoria
from jarvis.banco import abrir
from jarvis.caminhos import Caminhos
from jarvis.config import Config
from jarvis.ferramentas.energia import EstadoEnergia
from jarvis.ferramentas.win32 import Win
from jarvis.gasto import Gasto
from jarvis.maestro.servico import Maestro
from jarvis.mascara import mascarar
from jarvis.memoria import Memoria
from jarvis.portao import ArmazemSempre
from jarvis.sessao import Sessao

SEMENTE = {"nome_da_pessoa": "Senhor Lucas", "idioma": "português do Brasil",
           "trabalho": "Eu montei um empresa orquestrada por I.A's para desenvolver projetos"}
ORIGEM_DA_SEMENTE = "perfil do documento, 19/11/2026"


def montar_sessao(caminhos: Caminhos, config: Config, *, cerebro, cerebro_resumo, win=None,
                  perfil: Path | None = None, estado_energia=None, nome_do_cerebro: str = "anthropic",
                  relogio: Callable[[], float] = time.monotonic, executar_comando=None,
                  maestro: Maestro | None = None) -> Sessao:
    parado = threading.Event()
    caminhos.garantir()
    if win is None:
        win = Win()
        win.declarar_dpi()
    if perfil is None:
        perfil = Path.home()

    con, trava = abrir(caminhos.banco)
    try:
        memoria = Memoria(con, trava, mascarar)
        memoria.criar_esquema()
        gasto = Gasto(con, trava, teto_dia_usd=config.teto_dia_usd, teto_tarefa_usd=config.teto_tarefa_usd)
        gasto.criar_esquema()
        sempre = ArmazemSempre(con, trava)
        sempre.criar_esquema()
        memoria.semear(SEMENTE, ORIGEM_DA_SEMENTE)
        auditoria = Auditoria(caminhos.auditoria)
        if estado_energia is None:
            estado_energia = EstadoEnergia(win.pasta_sistema(), parado, executar_comando=executar_comando,
                                           relogio=relogio)
        return Sessao(config=config, caminhos=caminhos, cerebro=cerebro, cerebro_resumo=cerebro_resumo,
                      memoria=memoria, gasto=gasto, auditoria=auditoria, sempre=sempre, con=con, trava=trava,
                      win=win, perfil=perfil, parado=parado, estado_energia=estado_energia,
                      nome_do_cerebro=nome_do_cerebro, relogio=relogio, maestro=maestro)
    except BaseException:
        con.close()                                  # não deixa o banco aberto se a montagem falhar
        raise
