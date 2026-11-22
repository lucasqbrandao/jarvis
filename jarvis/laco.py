"""Laço do agente: uma tarefa = a mensagem da pessoa, os pedidos ao modelo e as ferramentas no meio."""
from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from jarvis.cerebro.pedido import bytes_do_pedido
from jarvis.gasto import TetoAtingido, pior_caso_usd
from jarvis.persona import SISTEMA, montar_contexto
from jarvis.tipos import ErroCerebro

SISTEMA_RESUMO = "Resuma em português, em até 12 linhas, o que foi pedido, decidido e feito nesta conversa. Só fatos."

_MAX_TOKENS_RESUMO = 4096
_ESFORCO_RESUMO = "low"
_MAX_LEMBRANCAS = 5
_TENTATIVAS_POR_PEDIDO = 3
_ESPERAS_S = (2, 6)
_LIMITE_RESULTADO = 6000
_CHAVES_SO_DO_LACO = ("frase", "virar_pagina", "aviso", "aviso_pagina")

_AVISO_SEM_RESUMO = "A conversa ficou longa; comecei uma página nova sem resumo."
_AVISO_SEM_RESPOSTA = "O modelo não respondeu nada desta vez."
_AVISO_ESQUECI = ("Esqueci o que o senhor pediu e comecei uma página nova, "
                  "para o assunto não voltar nesta conversa.")
_ERRO_RECUSA = "O modelo recusou este pedido. Nada foi executado."
_ERRO_CORTE = "A resposta foi cortada por tamanho. Nada foi executado."
_ERRO_PRAZO = "tempo da tarefa esgotado"
_ERRO_LIMITE = "limite de passos por tarefa atingido"
_NAO_EXECUTADO_PARADO = "não executado: parado pela pessoa"
_NAO_EXECUTADO_ERRO = "não executado: erro interno"

_TEXTO_CORTADO = "(resposta cortada por tamanho)"
_TEXTO_SEM_RESPOSTA = "(sem resposta)"
_TEXTO_INTERROMPIDA = "(resposta interrompida)"
_TEXTO_TAREFA_INTERROMPIDA = "(tarefa interrompida)"


@dataclass(frozen=True)
class Evento:
    tipo: str
    dados: dict


def _mensagem_assistente(texto: str) -> dict:
    return {"role": "assistant", "content": [{"type": "text", "text": texto}]}


def _usd(valor: float) -> str:
    return f"{valor:.2f}".replace(".", ",")


class _Estado:
    """O que o corpo da tarefa e o fecho dividem."""

    def __init__(self, tarefa_id: str, historico: list[dict], inicio_s: float):
        self.tarefa_id = tarefa_id
        self.historico = historico
        self.inicio = len(historico)
        self.inicio_s = inicio_s
        self.virar_pagina = False
        self.aviso_pagina: str | None = None   # o aviso ao virar a página; o de esquecer tem a vez
        self.retornos: list[dict] = []      # tool_result já montados da rodada de ferramentas em curso


class Laco:
    def __init__(self, *, cerebro, cerebro_resumo, portao, gasto, memoria, config,
                 parado: threading.Event, emitir: Callable[[Evento], None],
                 mascarar: Callable[[str], str] = lambda s: s,
                 agora: Callable[[], datetime] = datetime.now,
                 relogio: Callable[[], float] = time.monotonic,
                 dormir: Callable[[float], None] = time.sleep):
        self._cerebro = cerebro
        self._cerebro_resumo = cerebro_resumo
        self._portao = portao
        self._gasto = gasto
        self._memoria = memoria
        self._config = config
        self._parado = parado
        self._emitir = emitir
        self._mascarar = mascarar
        self._agora = agora
        self._relogio = relogio
        self._dormir = dormir

    # ----- entrada -----

    def rodar_tarefa(self, tarefa_id: str, texto: str, historico: list[dict]) -> None:
        estado = _Estado(tarefa_id, historico, self._relogio())
        try:
            self._corpo(tarefa_id, texto, estado)
        except Exception as erro:
            self._emitir_seguro("erro", {"texto": f"erro interno: {type(erro).__name__}"})
        finally:
            self._fechar(estado)

    def _evento(self, tipo: str, dados: dict) -> None:
        self._emitir(Evento(tipo, dados))

    def _emitir_seguro(self, tipo: str, dados: dict) -> None:
        try:
            self._evento(tipo, dados)
        except Exception:
            pass

    # ----- corpo -----

    def _corpo(self, tarefa_id: str, texto: str, estado: _Estado) -> None:
        historico = estado.historico
        resumo = self._virar_pagina_se_preciso(tarefa_id, historico)
        estado.inicio = len(historico)

        self._portao.nova_tarefa(tarefa_id)
        visto = self._mascarar(texto)
        lembrancas = self._memoria.buscar(visto, _MAX_LEMBRANCAS)      # antes de gravar a fala de agora
        self._memoria.registrar_fala("voce", visto)
        contexto = montar_contexto(
            self._agora(), self._memoria.fatos()[:self._config.max_fatos_no_contexto], lembrancas,
            resumo=None if resumo is None else self._mascarar(resumo))
        historico.append({"role": "user", "content": [{"type": "text", "text": contexto},
                                                      {"type": "text", "text": visto}]})

        for _ in range(self._config.max_pedidos_por_tarefa):
            if not self._um_pedido(tarefa_id, estado):
                return
        self._evento("erro", {"texto": _ERRO_LIMITE})

    # ----- página nova -----

    def _virar_pagina_se_preciso(self, tarefa_id: str, historico: list[dict]) -> str | None:
        if bytes_do_pedido(mensagens=historico, ferramentas=[], sistema="") <= self._config.virar_pagina_bytes:
            return None
        resumo = None
        if not self._parado.is_set() and self._cerebro_resumo is not None:
            resumo = self._resumir(tarefa_id, historico)
        if resumo is not None:
            self._memoria.gravar_resumo(0, 0, resumo)
        historico.clear()
        if resumo is None:
            self._evento("aviso", {"texto": _AVISO_SEM_RESUMO})
        return resumo

    def _conversa_em_texto(self, historico: list[dict]) -> str:
        linhas: list[str] = []
        for m in historico:
            quem = "Senhor Lucas" if m["role"] == "user" else "Jarvis"
            conteudo = m["content"]
            if isinstance(conteudo, str):
                textos = [conteudo]
            else:
                textos = [b.get("text", "") for b in conteudo if b.get("type") == "text"]
                if m["role"] == "user" and textos and conteudo[0].get("text", "").startswith("<contexto>"):
                    textos = textos[1:]                      # o bloco de contexto não entra no resumo
            for t in textos:
                if t.strip():
                    linhas.append(f"{quem}: {t}")
        return "\n".join(linhas)

    def _resumir(self, tarefa_id: str, historico: list[dict]) -> str | None:
        conversa = self._conversa_em_texto(historico)
        if not conversa.strip():
            return None
        mensagens = [{"role": "user", "content": [{"type": "text", "text": conversa}]}]
        modelo = self._config.modelo_resumo
        reserva_usd = pior_caso_usd(modelo, bytes_do_pedido(mensagens=mensagens, ferramentas=[],
                                                            sistema=SISTEMA_RESUMO), _MAX_TOKENS_RESUMO)
        try:
            reserva = self._gasto.reservar(tarefa_id, reserva_usd)
        except TetoAtingido:
            return None                                       # sem folga para resumir: página nova sem resumo
        try:
            resposta = self._cerebro_resumo.pensar(
                mensagens, [], sistema=SISTEMA_RESUMO, modelo=modelo, max_tokens=_MAX_TOKENS_RESUMO,
                esforco=_ESFORCO_RESUMO, ao_texto=lambda _pedaco: None, parado=self._parado)
        except ErroCerebro as erro:
            self._acertar_falha(reserva, modelo, erro.enviado)
            return None
        except Exception:
            self._acertar_falha(reserva, modelo, True)
            raise
        self._gasto.liquidar(reserva, resposta.modelo, resposta.uso)
        texto = (resposta.texto or "").strip()
        if resposta.motivo_parada != "end_turn" or not texto:
            return None
        return texto

    # ----- um pedido ao modelo -----

    def _um_pedido(self, tarefa_id: str, estado: _Estado) -> bool:
        """Devolve True quando a tarefa continua (houve ferramentas), False quando acabou."""
        historico = estado.historico
        cfg = self._config
        if self._parado.is_set():
            self._evento("parado", {})
            return False
        if self._relogio() - estado.inicio_s > cfg.prazo_tarefa_s:
            self._evento("erro", {"texto": _ERRO_PRAZO})
            return False

        ferramentas = self._portao.descricoes_api()
        reserva_usd = pior_caso_usd(
            cfg.modelo, bytes_do_pedido(mensagens=historico, ferramentas=ferramentas, sistema=SISTEMA),
            cfg.max_tokens)

        falhas = 0
        while True:
            try:
                reserva = self._gasto.reservar(tarefa_id, reserva_usd)
            except TetoAtingido as teto:
                self._evento("erro", {"texto": self._texto_do_teto(teto, reserva_usd)})
                return False
            try:
                resposta = self._cerebro.pensar(
                    list(historico), ferramentas, sistema=SISTEMA, modelo=cfg.modelo,
                    max_tokens=cfg.max_tokens, esforco=cfg.esforco,
                    ao_texto=lambda pedaco: self._evento("texto_delta", {"texto": pedaco}),
                    parado=self._parado)
            except ErroCerebro as erro:
                self._acertar_falha(reserva, cfg.modelo, erro.enviado)
                if erro.tipo == "parado":
                    self._evento("parado", {})
                    return False
                falhas += 1
                if erro.tentar_de_novo and falhas < _TENTATIVAS_POR_PEDIDO:
                    self._dormir(_ESPERAS_S[falhas - 1])
                    if self._parado.is_set():
                        self._evento("parado", {})
                        return False
                    continue
                self._evento("erro", {"texto": erro.mensagem})
                return False
            except Exception:
                self._acertar_falha(reserva, cfg.modelo, True)
                raise
            break

        usd, estimado = self._gasto.liquidar(reserva, resposta.modelo, resposta.uso)
        self._evento("custo", {"usd": usd, "estimado": estimado,
                               "tarefa_usd": self._gasto.da_tarefa(tarefa_id),
                               "dia_usd": self._gasto.do_dia(), "modelo": resposta.modelo})
        historico.append({"role": "assistant", "content": resposta.blocos})
        return self._tratar_resposta(tarefa_id, estado, resposta)

    def _acertar_falha(self, reserva, modelo: str, enviado: bool) -> None:
        """Pedido enviado e interrompido paga a reserva (estimada); pedido que não saiu devolve a reserva."""
        try:
            if enviado:
                self._gasto.liquidar(reserva, modelo, None)
            else:
                self._gasto.cancelar(reserva)
        except ValueError:
            pass

    def _texto_do_teto(self, teto: TetoAtingido, reserva_usd: float) -> str:
        if teto.qual == "dia":
            return (f"Parei: a reserva do próximo pedido (US$ {_usd(reserva_usd)}) não cabe no teto de gasto "
                    f"do dia (US$ {_usd(teto.teto)}). Gasto de hoje até aqui: US$ {_usd(teto.gasto)}.")
        return (f"Parei: a reserva do próximo pedido (US$ {_usd(reserva_usd)}) não cabe no teto de gasto "
                f"da tarefa (US$ {_usd(teto.teto)}). Gasto da tarefa até aqui: US$ {_usd(teto.gasto)}.")

    def _tratar_resposta(self, tarefa_id: str, estado: _Estado, resposta) -> bool:
        historico = estado.historico
        motivo = resposta.motivo_parada
        if motivo in ("end_turn", "stop_sequence"):
            tem_ferramenta = any(isinstance(b, dict) and b.get("type") == "tool_use" for b in resposta.blocos or [])
            if not (resposta.texto or "").strip() and not tem_ferramenta:
                # Mensagem do assistente sem conteúdo invalida todo pedido seguinte na API.
                historico[-1] = _mensagem_assistente(_TEXTO_SEM_RESPOSTA)
                self._evento("aviso", {"texto": _AVISO_SEM_RESPOSTA})
                return False
            if not estado.virar_pagina:
                # Depois de um esquecer, a resposta final pode citar o que foi apagado: não volta à memória.
                self._memoria.registrar_fala("assistente", self._mascarar(resposta.texto))
            self._evento("texto_fim", {"texto": resposta.texto})
            return False
        if motivo == "refusal":
            del historico[estado.inicio:]
            self._evento("erro", {"texto": _ERRO_RECUSA})
            return False
        if motivo == "max_tokens":
            historico[-1] = _mensagem_assistente(_TEXTO_CORTADO)
            self._evento("erro", {"texto": _ERRO_CORTE})
            return False
        if motivo == "tool_use" and resposta.chamadas:
            return self._rodar_ferramentas(tarefa_id, estado, resposta)
        historico[-1] = _mensagem_assistente(_TEXTO_INTERROMPIDA)
        self._evento("erro", {"texto": f"motivo de parada inesperado: {motivo}"})
        return False

    # ----- ferramentas -----

    def _rodar_ferramentas(self, tarefa_id: str, estado: _Estado, resposta) -> bool:
        retornos = estado.retornos
        retornos.clear()
        for chamada in resposta.chamadas:
            self._evento("ferramenta_inicio", {"id": chamada.id, "nome": chamada.nome})
            if self._parado.is_set():
                resultado = {"ok": False, "motivo": _NAO_EXECUTADO_PARADO, "frase": ""}
            else:
                resultado = self._portao.rodar(chamada.nome, chamada.argumentos, tarefa_id=tarefa_id)
            ok = bool(resultado.get("ok"))
            # guarda o retorno já montado ANTES de emitir qualquer evento: se algo levantar daqui em
            # diante, o fecho usa o resultado real de quem já rodou em vez de dizer que não rodou
            para_o_modelo = {k: v for k, v in resultado.items() if k not in _CHAVES_SO_DO_LACO}
            conteudo = json.dumps(para_o_modelo, ensure_ascii=False, default=str)[:_LIMITE_RESULTADO]
            retornos.append({"type": "tool_result", "tool_use_id": chamada.id, "content": conteudo,
                             "is_error": not ok})
            if resultado.get("virar_pagina"):
                estado.virar_pagina = True
                aviso = resultado.get("aviso_pagina")
                if not isinstance(aviso, str) or not aviso:
                    estado.aviso_pagina = _AVISO_ESQUECI
                elif estado.aviso_pagina is None:
                    estado.aviso_pagina = aviso
            if ok:
                resumo = "simulado" if resultado.get("simulado") else "ok"
            else:
                resumo = str(resultado.get("motivo", ""))
            self._evento("ferramenta_fim", {"id": chamada.id, "nome": chamada.nome, "ok": ok,
                                            "resumo": resumo, "frase": resultado.get("frase", "")})
            if resultado.get("aviso"):
                self._evento("aviso", {"texto": resultado["aviso"]})
        estado.historico.append({"role": "user", "content": list(retornos)})
        retornos.clear()
        if self._parado.is_set():
            self._evento("parado", {})
            return False
        return True

    # ----- fecho -----

    def _fechar(self, estado: _Estado) -> None:
        historico = estado.historico
        try:
            if historico and historico[-1]["role"] == "assistant" and isinstance(historico[-1]["content"], list):
                ids = [b["id"] for b in historico[-1]["content"] if b.get("type") == "tool_use"]
                if ids:
                    prontos = {r["tool_use_id"]: r for r in estado.retornos}   # quem já rodou fica com o resultado real
                    historico.append({"role": "user", "content": [
                        prontos.get(i) or {"type": "tool_result", "tool_use_id": i,
                                           "content": _NAO_EXECUTADO_ERRO, "is_error": True}
                        for i in ids]})
            if historico and historico[-1]["role"] == "user":
                historico.append(_mensagem_assistente(_TEXTO_TAREFA_INTERROMPIDA))
            if estado.virar_pagina:
                historico.clear()
                self._emitir_seguro("aviso", {"texto": estado.aviso_pagina or _AVISO_ESQUECI})
        finally:
            self._emitir_seguro("tarefa_fim", {"tarefa_id": estado.tarefa_id})
