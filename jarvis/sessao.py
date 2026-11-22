"""Sessão: a conversa de uma execução do Jarvis. Uma tarefa por vez, eventos para a tela e as confirmações.

Três travas, nunca aninhadas na ordem contrária: `_trava_tarefa` (quem está rodando), `_cc` (a confirmação
pendente) e `_cond_ev` (o buffer de eventos). Emitir um evento com `_cc` na mão é permitido; o inverso não.
A quarta, `_trava_direto` (o envio direto ao Maestro), pode pegar `_cc` por dentro; nada a pega com `_cc` na mão.
"""
from __future__ import annotations

import copy
import re
import secrets
import threading
import time
from collections import deque
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from jarvis.ferramentas import montar
from jarvis.laco import Evento, Laco
from jarvis.maestro.servico import Maestro
from jarvis.mascara import mascarar, mascarar_objeto
from jarvis.portao import MODO_OBSERVAR, MODO_SUPERVISIONADO, Decisao, Pedido, Portao

LIMITE_TEXTO = 4000
MAX_EVENTOS = 2000

_TOQUE_S = 0.1                 # de quanto em quanto a confirmação olha prazo e parada
_ESPERA_RESOLVER_S = 2.0       # quanto definir_modo/definir_simulacao esperam o pedido ser resolvido
_ESPERA_PARAR_S = 1.0
_ESPERA_THREAD_S = 5.0
_GRACA_THREAD_S = 1.0          # a tarefa já avisou que acabou; só falta a thread sair
_MATURACAO_S = 0.7             # aprovação antes disso é o segundo clique de um clique duplo, não uma decisão
_ESPERA_ENVIO_DIRETO_S = 3.0   # quanto encerrar() espera a linha do envio direto
_FOLGA_ENVIO_DIRETO_S = 2.0    # dessa espera, quanto passa antes de cortar o pedido ao Wire em curso
_MODOS = (MODO_SUPERVISIONADO, MODO_OBSERVAR)

# Envio direto: "@maestro" no começo, seguido de dois-pontos, espaço ou quebra de linha, em qualquer caixa.
# O fim do texto também casa, para "@maestro" sozinho ser recusado em vez de ir ao modelo.
_PREFIXO_DIRETO = re.compile(r"@maestro(?:[ \t]*:[ \t]*|[ \t]+|\n|\Z)", re.IGNORECASE)
_SEM_MENSAGEM_DIRETA = "Escreva a mensagem depois de @maestro."
_OCUPADO_MAESTRO = "Já há um envio ao Maestro em andamento."

_AVISO_CUSTO = "Não consegui somar o custo desta resposta ao gasto da sessão."
_AVISO_ESTADO = "Não consegui atualizar o estado da tela."
_AVISO_FIM = "Não consegui encerrar a tarefa direito."
_AVISO_CANCELAR = "Não consegui cancelar o reinício ou desligamento."


class Ocupado(Exception):
    """Já há uma tarefa em andamento."""


class _CerebroMascarado:
    """Último ponto antes do modelo: nenhum segredo sai na conversa, venha de onde vier.

    O histórico guarda os blocos do modelo como vieram (inclusive os argumentos de ferramenta); se o modelo
    repetir um segredo ali, ele não pode voltar à API no pedido seguinte. Só se mascara o que é texto,
    argumento de ferramenta e resultado de ferramenta. Os blocos `thinking` e `redacted_thinking` (e qualquer
    tipo desconhecido) voltam byte a byte: a API confere a `signature` e rejeita o pedido se ela mudar.
    """

    def __init__(self, cerebro):
        self._cerebro = cerebro

    def pensar(self, mensagens, *args, **kwargs):
        return self._cerebro.pensar([_mascarar_mensagem(m) for m in mensagens], *args, **kwargs)


def _mascarar_mensagem(mensagem: dict) -> dict:
    conteudo = mensagem.get("content")
    if isinstance(conteudo, str):
        novo = mascarar(conteudo)
    elif isinstance(conteudo, list):
        novo = [_mascarar_bloco(b) for b in conteudo]
    else:
        novo = copy.deepcopy(conteudo)
    return {**{k: copy.deepcopy(v) for k, v in mensagem.items() if k != "content"}, "content": novo}


def _mascarar_bloco(bloco):
    if not isinstance(bloco, dict):
        return copy.deepcopy(bloco)
    copia = copy.deepcopy(bloco)
    tipo = bloco.get("type")
    if tipo == "text" and isinstance(bloco.get("text"), str):
        copia["text"] = mascarar(bloco["text"])
    elif tipo == "tool_use" and "input" in bloco:
        copia["input"] = mascarar_objeto(bloco["input"])
    elif tipo == "tool_result" and "content" in bloco:
        conteudo = bloco["content"]
        if isinstance(conteudo, str):
            copia["content"] = mascarar(conteudo)
        elif isinstance(conteudo, list):
            copia["content"] = [_mascarar_bloco(b) for b in conteudo]
    return copia


class _Pendencia:
    def __init__(self, pedido: Pedido, dados: dict, emitido_em: float):
        self.pedido = pedido
        self.dados = dados
        self.emitido_em = emitido_em                # relógio da sessão quando o cartão foi emitido
        self.resposta: Decisao | None = None
        self.cancelada: str | None = None          # "recusada" ou "parada", posto por quem derrubou o pedido


class Sessao:
    portao: Portao
    avisos: list[str]

    def __init__(self, *, config, caminhos, cerebro, cerebro_resumo, memoria, gasto, auditoria, sempre,
                 con, trava, win, perfil: Path, parado: threading.Event, estado_energia,
                 nome_do_cerebro: str = "anthropic",
                 relogio: Callable[[], float] = time.monotonic,
                 agora: Callable[[], datetime] = datetime.now,
                 maestro: Maestro | None = None):
        self._config = config
        self._memoria = memoria
        self._gasto = gasto
        self._auditoria = auditoria
        self._sempre = sempre
        self._con = con
        self._trava = trava
        self._parado = parado
        self._energia = estado_energia
        self._nome_do_cerebro = nome_do_cerebro
        self._relogio = relogio
        self._agora = agora

        self._cond_ev = threading.Condition()
        self._eventos: deque[dict] = deque(maxlen=MAX_EVENTOS)
        self._seq = 0
        self._gasto_sessao = 0.0

        self._cc = threading.Condition()
        self._pendencia: _Pendencia | None = None
        # Muda a cada troca de modo ou simulação. A geração vista no início da ferramenta é conferida ao criar a
        # pendência: troca que caiu entre o portão montar o pedido e a pendência existir derruba o pedido.
        self._geracao = 0
        self._geracao_da_ferramenta = 0

        self._trava_tarefa = threading.Lock()
        self._tarefa_em_curso: str | None = None
        self._thread: threading.Thread | None = None
        self._historico: list[dict] = []
        self._encerrada = False
        self._trava_sempre = threading.Lock()
        # Cresce a cada parar() e nada a diminui: o envio ao Maestro confere se mudou antes do ponto sem volta.
        self._trava_paradas = threading.Lock()
        self._paradas = 0
        self._trava_direto = threading.Lock()
        self._thread_direto: threading.Thread | None = None

        if maestro is None:
            maestro = Maestro(ajuste=None, ponte=None, auditoria=auditoria, mascarar=mascarar)
        self._maestro = maestro

        self.portao = Portao(
            auditoria=auditoria, sempre=sempre, parado=parado, confirmar=self._aguardar_confirmacao,
            modo=config.modo, simulacao=config.simulacao, prazo_confirmacao_s=config.prazo_confirmacao_s,
            limite_sempre_por_tarefa=config.limite_sempre_por_tarefa, relogio=relogio, mascarar=mascarar)
        self.avisos = montar(self.portao, memoria=memoria, con=con, trava=trava, caminhos=caminhos,
                             config=config, win=win, parado=parado, estado_energia=estado_energia,
                             perfil=perfil, maestro=maestro)
        self._laco = Laco(cerebro=_CerebroMascarado(cerebro),
                          cerebro_resumo=None if cerebro_resumo is None else _CerebroMascarado(cerebro_resumo),
                          portao=self.portao, gasto=gasto,
                          memoria=memoria, config=config, parado=parado, emitir=self._emitir_do_laco,
                          mascarar=mascarar, agora=agora, relogio=relogio)
        self._sempre_visto = self._pares_sempre()
        maestro.ligar(emitir=self._emitir, paradas=self.geracao_de_parada)   # não cria linha de execução

    # ----- eventos -----

    def _emitir(self, tipo: str, dados: dict) -> int:
        custo_falhou = False
        with self._cond_ev:
            self._seq += 1
            seq = self._seq
            self._eventos.append({"seq": self._seq, "tipo": tipo, "dados": dados})
            if tipo == "custo":
                try:
                    self._gasto_sessao = round(self._gasto_sessao + float(dados.get("usd", 0.0)), 6)
                except (TypeError, ValueError):
                    custo_falhou = True
            self._cond_ev.notify_all()
        if custo_falhou:
            self._avisar(_AVISO_CUSTO)
        return seq

    def _avisar(self, texto: str) -> None:
        """Erro engolido vira um aviso curto na tela; o texto da exceção nunca vai junto."""
        try:
            self._emitir("aviso", {"texto": texto})
        except Exception:
            pass

    def _emitir_estado(self) -> None:
        self._emitir("estado", self.estado())

    def _emitir_do_laco(self, evento: Evento) -> None:
        if evento.tipo == "ferramenta_inicio":
            with self._cc:
                self._geracao_da_ferramenta = self._geracao
        self._emitir(evento.tipo, evento.dados)
        try:
            if evento.tipo == "ferramenta_fim":
                energia_agendada = evento.dados.get("nome") == "energia" and evento.dados.get("ok") is True
                if self._sempre_mudou() or energia_agendada:
                    self._emitir_estado()
            elif evento.tipo == "tarefa_fim":
                self._fim_da_tarefa(str(evento.dados.get("tarefa_id", "")))
        except Exception:
            self._avisar(_AVISO_ESTADO)        # o laço não pode cair por causa de um evento de estado

    def eventos(self, depois: int, espera_s: float = 25.0) -> dict:
        fim = time.monotonic() + max(0.0, espera_s)           # relógio de verdade: é espera de rede, não de prazo
        with self._cond_ev:
            while self._seq <= depois:
                resto = fim - time.monotonic()
                if resto <= 0:
                    break
                self._cond_ev.wait(resto)
            novos = [{"seq": e["seq"], "tipo": e["tipo"], "dados": e["dados"]}
                     for e in self._eventos if e["seq"] > depois]
            return {"eventos": novos, "seq": self._seq}

    # ----- tarefa -----

    def enviar(self, texto: str) -> str:
        if not isinstance(texto, str):
            raise ValueError("A mensagem precisa ser um texto.")
        texto = texto.strip()
        if not texto:
            raise ValueError("A mensagem está vazia.")
        if len(texto) > LIMITE_TEXTO:
            raise ValueError(f"A mensagem passa de {LIMITE_TEXTO} caracteres.")
        direto = _PREFIXO_DIRETO.match(texto)
        if direto is not None:
            return self._enviar_direto(texto[direto.end():])
        with self._trava_tarefa:
            if self._tarefa_em_curso is not None:
                raise Ocupado("Já há uma tarefa em andamento.")
            anterior = self._thread
        if anterior is not None and anterior.is_alive():
            anterior.join(_GRACA_THREAD_S)
            if anterior.is_alive():
                raise Ocupado("A tarefa anterior ainda não terminou de parar.")
        with self._trava_tarefa:
            if self._tarefa_em_curso is not None:
                raise Ocupado("Já há uma tarefa em andamento.")
            tarefa_id = secrets.token_hex(6)
            self._parado.clear()
            self._tarefa_em_curso = tarefa_id
            self._emitir("tarefa_inicio", {"tarefa_id": tarefa_id, "texto": mascarar(texto)})
            self._thread = threading.Thread(target=self._correr, args=(tarefa_id, texto),
                                            name="jarvis-tarefa", daemon=True)
            self._thread.start()
        return tarefa_id

    def _correr(self, tarefa_id: str, texto: str) -> None:
        try:
            self._laco.rodar_tarefa(tarefa_id, texto, self._historico)
        finally:
            try:
                self._fim_da_tarefa(tarefa_id)         # só age se o laço não chegou a avisar o fim
            except Exception:
                self._avisar(_AVISO_FIM)

    def _fim_da_tarefa(self, tarefa_id: str) -> None:
        with self._trava_tarefa:
            if self._tarefa_em_curso != tarefa_id:
                return
            self._tarefa_em_curso = None
        self._emitir_estado()

    # ----- confirmação -----

    def _aguardar_confirmacao(self, pedido: Pedido) -> Decisao:
        """Chamada pelo portão, na thread da tarefa. Espera a pessoa, o prazo ou a parada."""
        dados = {"id": pedido.id, "ferramenta": pedido.ferramenta, "risco": pedido.risco.value,
                 "frase": pedido.frase, "permite_sempre": pedido.permite_sempre,
                 "prazo_s": round(pedido.vence_em - self._relogio()), "simulacao": pedido.simulacao}
        pendencia = _Pendencia(pedido, dados, self._relogio())
        with self._cc:
            obsoleto = self._geracao != self._geracao_da_ferramenta
            if not obsoleto:
                self._pendencia = pendencia
        if obsoleto:
            return Decisao(pedido.id, False)     # o modo ou a simulação mudou depois de o pedido ser montado
        self._emitir("confirmacao_pedida", dados)
        with self._cc:
            while True:
                if pendencia.cancelada is not None:
                    resultado = pendencia.cancelada
                elif pendencia.resposta is not None:
                    resultado = "aprovada" if pendencia.resposta.aprovado else "recusada"
                elif self._parado.is_set():
                    resultado = "parada"
                elif self._relogio() > pedido.vence_em:
                    resultado = "vencida"
                else:
                    self._cc.wait(_TOQUE_S)
                    continue
                break
            self._emitir("confirmacao_resolvida", {"id": pedido.id, "resultado": resultado})
            self._pendencia = None
            self._cc.notify_all()
        aprovado = resultado == "aprovada"
        return Decisao(pedido.id, aprovado, bool(pendencia.resposta.sempre) if aprovado else False)

    def confirmar(self, pedido_id: str, aprovado: bool, sempre: bool = False) -> bool:
        with self._cc:
            p = self._pendencia
            if (p is None or p.pedido.id != pedido_id or p.resposta is not None or p.cancelada is not None
                    or self._parado.is_set() or self._relogio() > p.pedido.vence_em):
                return False
            if aprovado and self._relogio() - p.emitido_em < _MATURACAO_S:
                return False                       # recusa vale a qualquer momento; aprovação, só depois de 0,7 s
            p.resposta = Decisao(pedido_id, bool(aprovado), bool(sempre))
            self._cc.notify_all()
            return True

    def _derrubar_pendente(self, motivo: str, espera_s: float) -> None:
        """Resolve a confirmação pendente (se houver) como `motivo` e espera o portão tomar nota."""
        with self._cc:
            p = self._pendencia
            if p is None:
                return
            if p.cancelada is None:
                p.cancelada = motivo
            self._cc.notify_all()
            fim = time.monotonic() + espera_s
            while self._pendencia is p:
                resto = fim - time.monotonic()
                if resto <= 0:
                    break
                self._cc.wait(min(resto, _TOQUE_S))

    # ----- controles -----

    def parar(self) -> dict:
        with self._trava_paradas:
            self._paradas += 1
        self._parado.set()
        self._derrubar_pendente("parada", _ESPERA_PARAR_S)
        try:
            cancelou = bool(self._energia.cancelar())
        except Exception:
            cancelou = False
            self._avisar(_AVISO_CANCELAR)
        self._emitir_estado()
        return {"parado": True, "reinicio_cancelado": cancelou}

    def geracao_de_parada(self) -> int:
        with self._trava_paradas:
            return self._paradas

    def definir_simulacao(self, ligada: bool) -> None:
        self._derrubar_pendente("recusada", _ESPERA_RESOLVER_S)
        self.portao.simulacao = bool(ligada)
        self._nova_geracao()
        self._emitir_estado()

    def definir_modo(self, modo: str) -> None:
        if modo not in _MODOS:
            raise ValueError(f"Modo desconhecido: {modo!r}. Use supervisionado ou observar.")
        self._derrubar_pendente("recusada", _ESPERA_RESOLVER_S)
        self.portao.modo = modo
        self._nova_geracao()
        self._emitir_estado()

    def _nova_geracao(self) -> None:
        """Depois de o valor novo valer: pedido montado antes disso não vira cartão (nem fica aberto)."""
        with self._cc:
            self._geracao += 1
        self._derrubar_pendente("recusada", _ESPERA_RESOLVER_S)

    def desfazer_sempre(self, ferramenta: str, alvo: str) -> bool:
        desfeito = self._sempre.desfazer(ferramenta, alvo)
        if desfeito:
            self._sempre_mudou()
            self._emitir_estado()
        return desfeito

    def _pares_sempre(self) -> list[dict]:
        return [{"ferramenta": l["ferramenta"], "alvo": l["alvo"]} for l in self._sempre.listar()]

    def _sempre_mudou(self) -> bool:
        with self._trava_sempre:                    # a thread da tarefa e a da requisição podem chegar juntas
            atual = self._pares_sempre()
            if atual == self._sempre_visto:
                return False
            self._sempre_visto = atual
            return True

    # ----- leitura -----

    def estado(self) -> dict:
        with self._cond_ev:
            seq, gasto_sessao = self._seq, self._gasto_sessao
        with self._cc:
            p = self._pendencia
            pendente = None
            if p is not None and p.cancelada is None and not self._parado.is_set():
                pendente = dict(p.dados)
        return {
            "ocupado": self._tarefa_em_curso is not None,
            "modo": self.portao.modo,
            "simulacao": bool(self.portao.simulacao),
            "cerebro": self._nome_do_cerebro,
            "modelo": self._config.modelo,
            "gasto_dia_usd": self._gasto.do_dia(),
            "gasto_sessao_usd": gasto_sessao,
            "teto_dia_usd": float(self._config.teto_dia_usd),
            "teto_tarefa_usd": float(self._config.teto_tarefa_usd),
            "sempre": self._pares_sempre(),
            "pendente": pendente,
            "desligamento_em_s": self._energia.segundos_restantes(),
            "avisos": list(self.avisos),
            "seq": seq,
        }

    def hoje(self) -> dict:
        return {"acoes": self._auditoria.do_dia(self._agora().date())}

    def memoria_visao(self) -> dict:
        return {"fatos": self._memoria.fatos(), "contagens": self._memoria.contagens()}

    # ----- Maestro -----

    @property
    def maestro(self) -> Maestro:
        return self._maestro

    def iniciar_maestro(self) -> None:
        self._maestro.iniciar()

    def maestro_visao(self) -> dict:
        return self._maestro.visao()

    def _enviar_direto(self, texto: str) -> str:
        """`@maestro`: o texto vai ao Maestro como foi escrito, sem modelo, sem cartão e sem memória.

        Não passa pelo portão: o serviço refaz o que ele faria (log antes, recusa sem log, conferência do
        Parar pela geração). Não mexe na tarefa em curso, em `_parado` nem no histórico. O resultado chega
        à página pelos eventos `maestro_envio`.
        """
        if not texto:
            raise ValueError(_SEM_MENSAGEM_DIRETA)
        with self._trava_direto:
            if self._encerrada:
                raise Ocupado("O Jarvis está fechando. Nada foi enviado ao Maestro.")
            anterior = self._thread_direto
            if (anterior is not None and anterior.is_alive()) or self._cartao_do_maestro_aberto():
                raise Ocupado(_OCUPADO_MAESTRO)
            envio_id = "maestro-" + secrets.token_hex(6)
            modo, simulacao = self.portao.modo, bool(self.portao.simulacao)
            self._thread_direto = threading.Thread(
                target=self._maestro.enviar, args=(texto,),
                kwargs={"direto": True, "modo": modo, "simulacao": simulacao},   # enviar() nunca levanta
                name="jarvis-maestro-envio", daemon=True)
            self._thread_direto.start()
        return envio_id

    def _cartao_do_maestro_aberto(self) -> bool:
        with self._cc:
            p = self._pendencia
            return p is not None and p.cancelada is None and p.pedido.ferramenta == "maestro_enviar"

    # ----- fim -----

    def encerrar(self) -> None:
        if self._encerrada:
            return
        self._encerrada = True
        try:
            self.parar()
        finally:
            thread = self._thread
            if thread is not None:
                thread.join(_ESPERA_THREAD_S)
            with self._trava_direto:
                direto = self._thread_direto
            self._maestro.avisar_encerramento()     # um envio que já saiu para de procurar a entrega
            if direto is not None:
                # O parar() acima já segura um envio que não saiu. Um Wire rápido ainda deixa o envio
                # terminar em `entregue`; passada a folga, o pedido em curso é cortado e a linha morre já.
                direto.join(_FOLGA_ENVIO_DIRETO_S)
                if direto.is_alive():
                    self._maestro.interromper()
                    direto.join(_ESPERA_ENVIO_DIRETO_S - _FOLGA_ENVIO_DIRETO_S)
            try:
                self._maestro.encerrar()            # antes de fechar o banco
            finally:
                if thread is None or not thread.is_alive():
                    with self._trava:
                        self._con.close()           # sem isso o Windows não deixa apagar nem mover o banco
