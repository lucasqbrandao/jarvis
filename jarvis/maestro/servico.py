"""O serviço do Maestro: estado, leitura da conversa por consultas e envio com ponto sem volta.

O resto do Jarvis fala só com o objeto `Maestro`. Ele usa da ponte apenas `exigir_compativel`,
`conversa` e `enviar`; o painel e a troca do modo chat ficam para os comandos de preparo.

Garantias do envio (restrições do plano):
- um envio por vez, e nunca repetido pelo programa;
- tudo o que pode dar errado é conferido antes do último ponto de volta (Parar e prazo);
- depois do `POST`, o resultado só pode ser `entregue` ou `duvida`;
- um envio em dúvida trava o próximo até uma leitura da conversa resolver;
- o log nunca recebe o texto enviado, só o tamanho.

O acompanhador é uma linha de execução `jarvis-maestro` que repete `_uma_volta()`. Falas do
Maestro são só texto: nada do que ele escreve vira envio nem confirmação.
"""
from __future__ import annotations

import json
import threading
import time
import uuid
from collections.abc import Callable

from jarvis.auditoria import FalhaAuditoria
from jarvis.maestro import crivo
from jarvis.maestro.ajuste import Ajuste
from jarvis.maestro.crivo import LIMITE_DIRETO, LIMITE_MODELO, MARCA_MODELO, Recusa
from jarvis.maestro.leitura import classificar, situacao_conhecida
from jarvis.maestro.tipos import ErroWire, Fala, Retrato
from jarvis.maestro.wire import Ponte

NAO_PREPARADO = "O Maestro não está preparado neste Jarvis."
_AINDA_NAO_OLHEI = "Ainda não consegui olhar o Maestro."
_NAO_SEI = "Não sei se a mensagem chegou. Não mande de novo antes de olhar a conversa."
_CHAT_DESLIGADO = "O modo chat do terminal do Maestro está desligado. Sem ele eu só leio."
_NAO_RECONHECO = "Não reconheço o estado que o Maestri mostra; por segurança não envio."
_ANTERIOR_NAO_APARECEU = ("A mensagem anterior não apareceu na conversa. Olhe no Maestri; se ela não chegou, "
                          "mande de novo.")

_DETALHE_DO_ESTADO = {
    "livre": "O Maestro está livre.",
    "trabalhando": "O Maestro está trabalhando.",
    "precisa": "O Maestro espera uma resposta sua no Maestri.",
    "parado": "O terminal do Maestro está parado.",
}
_RECUSA_DO_ESTADO = {
    "trabalhando": "O Maestro está trabalhando. Espere ele terminar.",
    "precisa": "O Maestro espera uma resposta sua no Maestri.",
    "parado": "O terminal do Maestro está parado.",
}
_FRASE_DO_ERRO = {
    "credencial": "O Maestri recusou a credencial. Rode maestro-parear de novo.",
    "chave_trocada": "A chave de segurança do Maestri mudou. Parei.",
    "protocolo": "O Maestri mudou de versão e eu não sei mais falar com ele.",
    "sem_contato": "O Maestri não atende. Ele está aberto?",
    "nao_achado": "O Maestri não acha mais o terminal do Maestro. Rode maestro-preparar e abra o Jarvis de novo.",
}

_CORTE_DA_FALA = 1500
# O laço corta o resultado de uma ferramenta em 6.000 caracteres de JSON; sobra folga para o resto.
_ORCAMENTO_DA_LEITURA = 4500
_ESPERA_DA_ENTREGA_S = 10.0
_PAUSA_DA_ENTREGA_S = 1.0
_VEZES_DA_ENTREGA = 10
_FOLGA_DO_PRAZO_S = 12.0
_RITMO_RAPIDO_S = 3.0
_RITMO_CALMO_S = 45.0
_TETO_DA_ESPERA_S = 60.0
_TETO_DA_ESPERA_DA_FINAL_S = 600.0  # depois de um envio, o ritmo rápido à espera da fala final dura no máximo isto
_PRAZO_DO_JOIN_S = 3.0

# Depois do POST, só estes casos provam que nada entrou: o Wire disse que não aceitou (os códigos que
# o corpo do erro dá), ou o pedido nem saiu (credencial ausente, chave trocada, outro programa na porta).
# Qualquer outra coisa (5xx, formato, resposta estranha, sem resposta) pode vir de um Wire que gravou.
_RECUSA_DO_WIRE = frozenset({"nao_rodando", "nao_aceita"})
_RECUSA_ANTES_DO_PEDIDO = frozenset({"credencial", "chave_trocada", "outro_programa"})


def _custo_em_json(valor: object) -> int:
    return len(json.dumps(valor, ensure_ascii=False))


def _cortar_para_caber(texto: str, limite: int) -> str:
    """O maior começo de `texto` que, em JSON (com as aspas), cabe em `limite` caracteres."""
    gasto = 2
    for posicao, letra in enumerate(texto):
        gasto += _custo_em_json(letra) - 2
        if gasto > limite:
            return texto[:posicao]
    return texto


def _nada_entrou(erro: ErroWire) -> bool:
    status = getattr(erro, "status", None)
    if status is not None:
        return 400 <= status <= 499 or erro.codigo in _RECUSA_DO_WIRE
    return erro.codigo in _RECUSA_ANTES_DO_PEDIDO


class Maestro:
    def __init__(self, *, ajuste: Ajuste | None, ponte: Ponte | None, auditoria,
                 mascarar: Callable[[str], str], relogio: Callable[[], float] = time.monotonic,
                 dormir: Callable[[float], None] = time.sleep,
                 novo_id: Callable[[], str] = lambda: str(uuid.uuid4()),
                 aviso_inicial: str = "") -> None:
        self._ajuste = ajuste
        self._ponte = ponte
        self._auditoria = auditoria
        self._mascarar = mascarar
        self._relogio = relogio
        self._dormir = dormir
        self._novo_id = novo_id
        self._aviso_inicial = aviso_inicial
        self._emitir: Callable[[str, dict], object] = lambda tipo, dados: None
        self._paradas: Callable[[], int] = lambda: 0

        # Estado visto. A trava (reentrante) cobre também a emissão, para os eventos saírem na
        # ordem em que o estado mudou. Nenhum pedido à ponte é feito com ela presa.
        self._trava = threading.RLock()
        self._estado = "sem_contato"
        self._detalhe = _AINDA_NAO_OLHEI if self.configurado else (aviso_inicial or NAO_PREPARADO)
        self._falas: tuple[Fala, ...] = ()
        self._vistas: set[str] = set()
        self._primeira_feita = False
        self._aguardando_final: frozenset[str] | None = None
        self._aguardando_desde = 0.0
        self._compativel_conferido = False  # só o acompanhador mexe
        self._ultima_espera = _RITMO_RAPIDO_S

        # Envio: trava que não espera, e o envio anterior em dúvida (só mexido com ela presa).
        self._trava_envio = threading.Lock()
        self._duvida: dict | None = None

        # Acompanhador.
        self._acordar = threading.Event()
        self._linha: threading.Thread | None = None
        self._encerrado = False

    # ----- ligação com a sessão -----

    def ligar(self, *, emitir: Callable[[str, dict], object], paradas: Callable[[], int]) -> None:
        self._emitir = emitir
        self._paradas = paradas

    @property
    def configurado(self) -> bool:
        return self._ponte is not None and self._ajuste is not None and bool(self._ajuste.terminal_id)

    # ----- estado e leitura -----

    def estado(self) -> dict:
        with self._trava:
            return {"estado": self._estado, "detalhe": self._detalhe}

    def atualizar(self) -> dict:
        if self.configurado:
            self._consultar()
        return self.estado()

    def ler(self, limite: int = 12) -> dict:
        """As últimas falas para o modelo. O laço corta o resultado de uma ferramenta pelo fim, então a
        lista é montada da mais nova para a mais velha até o orçamento, e a mais nova entra sempre."""
        if self.configurado:
            self._consultar()
        with self._trava:
            falas = self._falas[-limite:] if limite > 0 else ()
            escolhidas: list[dict] = []
            gasto = 0
            for fala in reversed(falas):
                item = {"autor": fala.autor, "tipo": fala.tipo,
                        "texto": self._mascarar(fala.texto)[:_CORTE_DA_FALA]}
                custo = _custo_em_json(item)
                if escolhidas and gasto + custo > _ORCAMENTO_DA_LEITURA:
                    break
                if not escolhidas and custo > _ORCAMENTO_DA_LEITURA:
                    moldura = custo - _custo_em_json(item["texto"])
                    item["texto"] = _cortar_para_caber(item["texto"], _ORCAMENTO_DA_LEITURA - moldura)
                    custo = _custo_em_json(item)
                escolhidas.append(item)
                gasto += custo
            escolhidas.reverse()
            return {"estado": self._estado, "detalhe": self._detalhe, "falas": escolhidas}

    def visao(self, limite: int = 20) -> dict:
        with self._trava:
            falas = self._falas[-limite:] if limite > 0 else ()
            return {
                "configurado": self.configurado,
                "estado": self._estado,
                "detalhe": self._detalhe,
                "falas": [{"id": f.id, "autor": f.autor, "tipo": f.tipo,
                           "texto": self._mascarar(f.texto)} for f in falas],
            }

    def _consultar(self) -> Retrato | None:
        """Lê a conversa agora. Erro vira estado `sem_contato`; devolve o retrato ou `None`."""
        try:
            retrato = self._ponte.conversa(self._ajuste.terminal_id)
        except ErroWire as erro:
            self._absorver_erro(erro)
            return None
        self._absorver(retrato)
        return retrato

    def _frase_do_erro(self, erro: ErroWire) -> str:
        return _FRASE_DO_ERRO.get(erro.codigo) or self._mascarar(erro.mensagem)

    def _mudar_estado(self, estado: str, detalhe: str) -> None:
        with self._trava:
            if (estado, detalhe) == (self._estado, self._detalhe):
                return
            self._estado, self._detalhe = estado, detalhe
            self._emitir("maestro_estado", {"estado": estado, "detalhe": detalhe})

    def _absorver_erro(self, erro: ErroWire) -> None:
        self._mudar_estado("sem_contato", self._frase_do_erro(erro))

    def _absorver(self, retrato: Retrato) -> None:
        estado = classificar(retrato)
        if retrato.chat_ligado is not True:
            detalhe = _CHAT_DESLIGADO
        elif not situacao_conhecida(retrato):
            detalhe = _NAO_RECONHECO
        else:
            detalhe = _DETALHE_DO_ESTADO[estado]
        with self._trava:
            self._falas = retrato.falas
            if not self._primeira_feita:
                # Primeira leitura boa: o que já existia é passado e não é emitido.
                self._vistas.update(f.id for f in retrato.falas)
                self._primeira_feita = True
            else:
                for fala in retrato.falas:
                    if fala.id in self._vistas:
                        continue
                    self._vistas.add(fala.id)
                    self._emitir("maestro_fala", {"id": fala.id, "autor": fala.autor, "tipo": fala.tipo,
                                                  "texto": self._mascarar(fala.texto), "marca": fala.marca})
            if self._aguardando_final is not None and any(
                    f.autor == "maestro" and f.tipo == "final" and f.id not in self._aguardando_final
                    for f in retrato.falas):
                self._aguardando_final = None
            self._mudar_estado(estado, detalhe)

    # ----- o texto -----

    def conferir_texto(self, texto: str, *, direto: bool) -> str:
        """O texto exato que sai. Levanta `Recusa` (um `ValueError`) com a frase para o dono."""
        if direto:
            return crivo.conferir(texto, multilinha=True, limite=LIMITE_DIRETO, mascarar=self._mascarar)
        if not isinstance(texto, str):
            raise Recusa("a mensagem está vazia")
        return crivo.conferir(MARCA_MODELO + texto, multilinha=False, limite=LIMITE_MODELO,
                              mascarar=self._mascarar)

    # ----- o envio -----

    def duracao_maxima_do_envio(self, prazo_s: float) -> float:
        """Quanto `enviar(..., prazo_s=prazo_s)` pode levar, no pior caso, com esta ponte.

        O último ponto de volta cai até `prazo_s - folga` depois do início (passado isso, recusa sem
        enviar); o POST leva até `tempo_envio_s`; a procura da entrega para na primeira volta que
        termina depois da espera, e essa volta é uma pausa mais uma leitura (`tempo_s`). Sem ponte,
        nada é pedido e a recusa é imediata.
        """
        ponte = self._ponte
        if ponte is None:
            return 0.0
        return ((prazo_s - _FOLGA_DO_PRAZO_S) + ponte.tempo_envio_s
                + _ESPERA_DA_ENTREGA_S + _PAUSA_DA_ENTREGA_S + ponte.tempo_s)

    def enviar(self, texto: str, *, direto: bool, modo: str, simulacao: bool, prazo_s: float = 40.0) -> dict:
        """Manda `texto` ao Maestro uma vez. Nunca levanta. `texto` vem sem a marca."""
        envio = {"marca": "", "mostrado": texto if isinstance(texto, str) else "", "direto": bool(direto),
                 "postou": False}
        try:
            return self._enviar(envio, texto, direto=bool(direto), modo=modo, simulacao=simulacao,
                                prazo_s=prazo_s)
        except Exception:
            if envio["postou"]:
                return self._fim(envio, "duvida", _NAO_SEI)
            return self._fim(envio, "recusado", "Algo deu errado antes do envio. Nada foi enviado.")

    def _fim(self, envio: dict, situacao: str, motivo: str) -> dict:
        try:
            with self._trava:
                self._emitir("maestro_envio", {"marca": envio["marca"], "texto": self._mascarar(envio["mostrado"]),
                                               "direto": envio["direto"], "situacao": situacao, "motivo": motivo})
        except Exception:
            pass  # um evento que falha não muda o que aconteceu com a mensagem
        return {"resultado": situacao, "motivo": motivo}

    def _enviar(self, envio: dict, texto: str, *, direto: bool, modo: str, simulacao: bool,
                prazo_s: float) -> dict:
        # 1. Geração do Parar e prazo, antes de tudo.
        geracao = self._paradas()
        limite = self._relogio() + prazo_s
        envio["marca"] = self._novo_id()

        # 2. O crivo.
        try:
            enviado = self.conferir_texto(texto, direto=direto)
        except Recusa as recusa:
            return self._fim(envio, "recusado", str(recusa))
        envio["mostrado"] = enviado

        # 3 e 4. Preparo e modo.
        if not self.configurado:
            return self._fim(envio, "recusado", self._aviso_inicial or NAO_PREPARADO)
        if modo == "observar":
            return self._fim(envio, "recusado", "No modo observar o Jarvis não envia nada.")

        # 5. Um envio por vez.
        if not self._trava_envio.acquire(blocking=False):
            return self._fim(envio, "recusado", "Já há um envio ao Maestro em andamento.")
        try:
            return self._enviar_com_a_vez(envio, enviado, geracao=geracao, limite=limite, direto=direto,
                                          simulacao=simulacao)
        finally:
            self._trava_envio.release()

    def _enviar_com_a_vez(self, envio: dict, enviado: str, *, geracao: int, limite: float, direto: bool,
                          simulacao: bool) -> dict:
        ponte = self._ponte
        terminal = self._ajuste.terminal_id
        marca = envio["marca"]

        # 6. Simulação: não toca na ponte.
        if simulacao:
            return self._fim(envio, "simulado", "SIMULAÇÃO: nada foi enviado ao Maestro.")

        # 7. Envio anterior em dúvida: só segue depois de uma leitura boa.
        if self._duvida is not None:
            try:
                retrato = ponte.conversa(terminal)
            except ErroWire as erro:
                self._absorver_erro(erro)
                return self._fim(envio, "recusado",
                                 "Ainda não sei se a mensagem anterior chegou. Não envio outra por cima.")
            self._absorver(retrato)
            antiga = self._duvida
            self._duvida = None
            if self._achou(retrato, antiga["marca"], antiga["texto"], antiga["ids_antes"]):
                self._fim({"marca": antiga["marca"], "mostrado": antiga["texto"], "direto": antiga["direto"]},
                          "entregue", "")
            else:
                # A leitura não resolveu a dúvida: este envio não sai, e o dono olha antes (desenho §6, passo 6).
                # O seguinte sai: a dúvida fica a cargo dele, que viu esta recusa.
                return self._fim(envio, "recusado", _ANTERIOR_NAO_APARECEU)

        # 8. O Maestri atende, fala a versão certa, o chat está ligado e o Maestro está livre.
        try:
            ponte.exigir_compativel()
            retrato = ponte.conversa(terminal)
        except ErroWire as erro:
            self._absorver_erro(erro)
            return self._fim(envio, "recusado", self._frase_do_erro(erro))
        self._absorver(retrato)
        if retrato.chat_ligado is not True:
            return self._fim(envio, "recusado", _CHAT_DESLIGADO)
        situacao = classificar(retrato)
        if not situacao_conhecida(retrato):
            return self._fim(envio, "recusado", _NAO_RECONHECO)
        if situacao != "livre":
            return self._fim(envio, "recusado", _RECUSA_DO_ESTADO.get(situacao, _RECUSA_DO_ESTADO["precisa"]))
        ids_antes = frozenset(f.id for f in retrato.falas)

        # 9. Intenção no log, sem o texto. Pelo modelo, o portão já gravou.
        if direto:
            try:
                self._auditoria.registrar({
                    "fase": "intencao", "id": marca,
                    "ferramenta": "maestro_direto" if direto else "maestro_enviar", "risco": "R",
                    "frase": f"mensagem ao Maestro, {len(enviado)} caracteres",
                })
            except FalhaAuditoria:
                return self._fim(envio, "recusado", "Não consegui gravar o log. Nada foi enviado.")

        resultado = self._ate_o_fim(envio, enviado, geracao=geracao, limite=limite, ids_antes=ids_antes)

        # 13. Resultado no log, nos dois jeitos: com a marca (o identificador que o Maestri guarda) e o tamanho
        # do que saiu. Pelo modelo, o portão só grava o tipo da exceção, que não separa recusa de dúvida.
        try:
            self._auditoria.registrar({"fase": "resultado", "id": marca,
                                       "ferramenta": "maestro_direto" if direto else "maestro_enviar",
                                       "frase": f"mensagem ao Maestro, {len(enviado)} caracteres",
                                       "resultado": resultado["resultado"]})
        except Exception:
            pass  # o que aconteceu com a mensagem não muda por causa do log
        return resultado

    def _ate_o_fim(self, envio: dict, enviado: str, *, geracao: int, limite: float,
                   ids_antes: frozenset[str]) -> dict:
        marca = envio["marca"]
        terminal = self._ajuste.terminal_id

        # 10. Último ponto de volta.
        if self._paradas() != geracao:
            return self._fim(envio, "recusado", "Parado antes do envio. Nada foi enviado.")
        if self._relogio() > limite - _FOLGA_DO_PRAZO_S:
            return self._fim(envio, "recusado", "Demorou demais para conferir o Maestro. Nada foi enviado.")

        # 11. O envio. Daqui em diante o resultado é só `entregue` ou `duvida`.
        self._fim(envio, "enviando", "")
        envio["postou"] = True
        try:
            self._ponte.enviar(terminal, enviado, marca)
        except ErroWire as erro:
            if _nada_entrou(erro):
                envio["postou"] = False  # o Wire recusou o pedido, ou ele nem saiu: nada entrou
                return self._fim(envio, "recusado", self._frase_do_erro(erro))
            self._marcar_duvida(envio, enviado, ids_antes)
            return self._fim(envio, "duvida", _NAO_SEI)
        except Exception:
            self._marcar_duvida(envio, enviado, ids_antes)
            return self._fim(envio, "duvida", _NAO_SEI)

        # 12. Procura a mensagem na conversa, sem mandar de novo. Depois do aviso de encerramento,
        # no máximo mais uma leitura: a linha do envio tem de morrer logo depois de `Sessao.encerrar()`.
        try:
            with self._trava:
                self._aguardando_final = ids_antes
                self._aguardando_desde = self._relogio()
            fim = self._relogio() + _ESPERA_DA_ENTREGA_S
            for _ in range(_VEZES_DA_ENTREGA):
                if not self._encerrado:
                    self._dormir(_PAUSA_DA_ENTREGA_S)
                try:
                    retrato = self._ponte.conversa(terminal)
                except ErroWire:
                    retrato = None
                if retrato is not None:
                    self._absorver(retrato)
                    if self._achou(retrato, marca, enviado, ids_antes):
                        return self._fim(envio, "entregue", "")
                if self._encerrado or self._relogio() >= fim:
                    break
        except Exception:
            pass  # o POST saiu: um defeito daqui em diante só pode virar dúvida
        self._marcar_duvida(envio, enviado, ids_antes)
        return self._fim(envio, "duvida", _NAO_SEI)

    def _marcar_duvida(self, envio: dict, enviado: str, ids_antes: frozenset[str]) -> None:
        self._duvida = {"marca": envio["marca"], "texto": enviado, "direto": envio["direto"],
                        "ids_antes": ids_antes}
        with self._trava:
            self._aguardando_final = ids_antes
            self._aguardando_desde = self._relogio()

    @staticmethod
    def _achou(retrato: Retrato, marca: str, texto: str, ids_antes: frozenset[str]) -> bool:
        """A marca aparece; ou, numa fala sem correlação, uma fala nova do usuário com o mesmo texto."""
        for fala in retrato.falas:
            if fala.marca == marca:
                return True
            if fala.marca is None and fala.autor == "voce" and fala.id not in ids_antes and fala.texto == texto:
                return True
        return False

    # ----- o acompanhador -----

    def _uma_volta(self) -> float:
        """Uma consulta à conversa. Devolve quantos segundos esperar até a próxima."""
        if not self.configurado:
            return _RITMO_CALMO_S
        if not self._compativel_conferido:
            # Desenho §7: ao abrir, confere a versão do protocolo e o chat de terminal, uma vez que dê certo.
            try:
                self._ponte.exigir_compativel()
            except ErroWire as erro:
                self._absorver_erro(erro)
                espera = min(_TETO_DA_ESPERA_S, 2 * self._ultima_espera)
                self._ultima_espera = espera
                return espera
            self._compativel_conferido = True
        if self._consultar() is None:
            espera = min(_TETO_DA_ESPERA_S, 2 * self._ultima_espera)
        else:
            with self._trava:
                if (self._aguardando_final is not None
                        and self._relogio() - self._aguardando_desde > _TETO_DA_ESPERA_DA_FINAL_S):
                    self._aguardando_final = None  # o Maestro não respondeu pelo chat: volta ao ritmo calmo
                depressa = self._estado == "trabalhando" or self._aguardando_final is not None
            espera = _RITMO_RAPIDO_S if depressa else _RITMO_CALMO_S
        self._ultima_espera = espera
        return espera

    def _laco(self) -> None:
        while not self._acordar.is_set():
            try:
                espera = self._uma_volta()
            except Exception:
                espera = _TETO_DA_ESPERA_S  # um defeito não derruba o acompanhador
            self._acordar.wait(espera)

    def iniciar(self) -> None:
        with self._trava:
            if self._encerrado or not self.configurado or self._linha is not None:
                return
            self._linha = threading.Thread(target=self._laco, name="jarvis-maestro", daemon=True)
            self._linha.start()

    def avisar_encerramento(self) -> None:
        """Avisa que o Jarvis está acabando, sem esperar ninguém: o acompanhador para e um envio que já
        fez o POST dá no máximo mais uma olhada na conversa e termina (em `entregue` ou `duvida`)."""
        with self._trava:
            self._encerrado = True
        self._acordar.set()

    def interromper(self) -> None:
        """Corta o pedido ao Wire em curso e recusa os próximos, sem esperar ninguém. Um envio que já fez
        o POST termina em `duvida`; um que não fez, em `recusado`. Só serve para o fim do Jarvis."""
        self.avisar_encerramento()
        try:
            if self._ponte is not None:
                self._ponte.interromper()
        except Exception:
            pass  # um defeito aqui não impede o resto do encerramento (as esperas e o banco)

    def encerrar(self) -> None:
        self.interromper()  # a leitura em curso do acompanhador não segura a linha até o prazo da ponte
        with self._trava:
            linha = self._linha
        if linha is not None and linha is not threading.current_thread():
            linha.join(timeout=_PRAZO_DO_JOIN_S)
