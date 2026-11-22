"""Portão de risco: toda ação de ferramenta passa por aqui, na ordem fixada pelo desenho."""
from __future__ import annotations

import json
import re
import secrets
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

from jarvis.esquema import conferir_esquema, validar
from jarvis.texto import limpar_texto
from jarvis.tipos import Ferramenta, Risco

MODO_SUPERVISIONADO = "supervisionado"
MODO_OBSERVAR = "observar"

_PREFIXO_SIMULACAO = "[SIMULAÇÃO] "
_SAIDA_SIMULADA = "SIMULAÇÃO: nada foi feito de verdade"
_LIMITE_FRASE = 800
_LIMITE_MOTIVO = 300
_NOME_VALIDO = re.compile(r"^[a-z_]{3,40}$")

_MOTIVO_NAO_CONFIRMOU = "a pessoa não confirmou"
_MOTIVO_VENCIDA = "confirmação vencida"
_MOTIVO_PARADO = "parado pela pessoa"
_MOTIVO_OBSERVAR = "modo observar: só leitura"
_MOTIVO_SEM_LOG = "não foi possível gravar o log; ação cancelada"
_MOTIVO_PRAZO = "tempo esgotado"
_MOTIVO_FRASE_LONGA = "argumentos inválidos: a frase de confirmação ficaria longa demais"
_PROBLEMA_SEM_LOG = "o log de resultado falhou"
_PROBLEMA_SEM_SEMPRE = "a liberação «sempre» não foi gravada"
_PREFIXO_AVISO = "ação feita, mas "
_TEXTO_OCULTO = "[texto oculto]"


class _FraseLonga(Exception):
    """A frase limpa passou de _LIMITE_FRASE: o portão recusa em vez de cortar o que a pessoa leria."""


@dataclass(frozen=True)
class Pedido:
    id: str
    ferramenta: str
    risco: Risco
    frase: str
    permite_sempre: bool
    vence_em: float
    simulacao: bool


@dataclass(frozen=True)
class Decisao:
    pedido_id: str
    aprovado: bool
    sempre: bool = False


class ArmazemSempre:
    """Pares (ferramenta, alvo) que a pessoa liberou para sempre."""

    def __init__(self, con, trava):
        self._con = con
        self._trava = trava

    def criar_esquema(self) -> None:
        with self._trava:
            self._con.execute(
                "CREATE TABLE IF NOT EXISTS sempre ("
                "ferramenta TEXT NOT NULL, alvo TEXT NOT NULL, "
                "criado_em TEXT DEFAULT (datetime('now','localtime')), "
                "PRIMARY KEY (ferramenta, alvo))")
            self._con.commit()

    def tem(self, ferramenta: str, alvo: str) -> bool:
        with self._trava:
            linha = self._con.execute(
                "SELECT 1 FROM sempre WHERE ferramenta=? AND alvo=?", (ferramenta, alvo)).fetchone()
        return linha is not None

    def marcar(self, ferramenta: str, alvo: str) -> None:
        with self._trava:
            try:
                self._con.execute(
                    "INSERT OR IGNORE INTO sempre (ferramenta, alvo) VALUES (?, ?)", (ferramenta, alvo))
                self._con.commit()
            except Exception:
                self._con.rollback()
                raise
        if not self.tem(ferramenta, alvo):
            raise RuntimeError("A liberação «sempre» não foi gravada.")

    def desfazer(self, ferramenta: str, alvo: str) -> bool:
        with self._trava:
            try:
                cur = self._con.execute(
                    "DELETE FROM sempre WHERE ferramenta=? AND alvo=?", (ferramenta, alvo))
                self._con.commit()
            except Exception:
                self._con.rollback()
                raise
            return cur.rowcount > 0

    def listar(self) -> list[dict]:
        with self._trava:
            linhas = self._con.execute(
                "SELECT ferramenta, alvo, criado_em FROM sempre ORDER BY criado_em, ferramenta, alvo"
            ).fetchall()
        return [{"ferramenta": l["ferramenta"], "alvo": l["alvo"], "criado_em": l["criado_em"]}
                for l in linhas]


class Portao:
    modo: str
    simulacao: bool

    def __init__(self, *, auditoria, sempre: ArmazemSempre, parado: threading.Event,
                 confirmar: Callable[[Pedido], Decisao], modo: str = MODO_SUPERVISIONADO,
                 simulacao: bool = False, prazo_confirmacao_s: float = 120.0,
                 limite_sempre_por_tarefa: int = 5,
                 relogio: Callable[[], float] = time.monotonic,
                 mascarar: Callable[[str], str] = lambda s: s):
        if modo not in (MODO_SUPERVISIONADO, MODO_OBSERVAR):
            raise ValueError(f"Modo desconhecido: {modo!r}")
        self._auditoria = auditoria
        self._sempre = sempre
        self._parado = parado
        self._confirmar = confirmar
        self.modo = modo
        self.simulacao = simulacao
        self._prazo_confirmacao_s = prazo_confirmacao_s
        self._limite_sempre = limite_sempre_por_tarefa
        self._relogio = relogio
        self._mascarar = mascarar
        self._ferramentas: dict[str, Ferramenta] = {}
        self._contagem_sempre: dict[str, int] = {}
        self._trava = threading.Lock()

    # ----- registro -----

    def registrar(self, f: Ferramenta) -> None:
        if not isinstance(f, Ferramenta):
            raise ValueError("Só se registra uma Ferramenta.")
        if not isinstance(f.nome, str) or not _NOME_VALIDO.match(f.nome):
            raise ValueError(f"Nome de ferramenta inválido: {f.nome!r}")
        if not isinstance(f.risco, Risco):
            raise ValueError(f"Risco inválido na ferramenta {f.nome}.")
        conferir_esquema(f.esquema)
        with self._trava:
            if f.nome in self._ferramentas:
                raise ValueError(f"A ferramenta {f.nome} já está registrada.")
            self._ferramentas[f.nome] = f

    def ferramentas(self) -> list[Ferramenta]:
        with self._trava:
            return list(self._ferramentas.values())

    def descricoes_api(self) -> list[dict]:
        return [{"name": f.nome, "description": f.descricao, "input_schema": f.esquema}
                for f in self.ferramentas()]

    def nova_tarefa(self, tarefa_id: str) -> None:
        with self._trava:
            self._contagem_sempre[tarefa_id] = 0

    # ----- utilitários -----

    def _m(self, texto: str) -> str:
        try:
            return self._mascarar(texto)
        except Exception:
            return _TEXTO_OCULTO

    def _mascarar_tudo(self, valor):
        if isinstance(valor, str):
            return self._m(valor)
        if isinstance(valor, dict):
            return {self._mascarar_tudo(k): self._mascarar_tudo(v) for k, v in valor.items()}
        if isinstance(valor, (list, tuple)):
            return [self._mascarar_tudo(v) for v in valor]
        return valor

    def _gravar(self, evento: dict) -> bool:
        try:
            self._auditoria.registrar(self._mascarar_tudo(evento))
        except Exception:
            return False
        return True

    def _modo_barra(self, modo: str) -> bool:
        # Qualquer valor que não seja "supervisionado" vale como observar: na dúvida, só leitura.
        return modo != MODO_SUPERVISIONADO

    def _motivo_de_excecao(self, erro: Exception) -> str:
        return limpar_texto(self._m(f"{type(erro).__name__}: {erro}"), _LIMITE_MOTIVO)

    def _recusar(self, tarefa: str, nome: str, motivo: str, frase: str, motivo_log: str | None = None) -> dict:
        self._gravar({"fase": "recusa", "tarefa": tarefa, "ferramenta": nome,
                      "motivo": limpar_texto(self._m(motivo if motivo_log is None else motivo_log), _LIMITE_MOTIVO)})
        return {"ok": False, "motivo": self._m(motivo), "frase": frase}

    # ----- execução -----

    def rodar(self, nome: str, args: dict, *, tarefa_id: str) -> dict:
        try:
            return self._rodar(nome, args, tarefa_id)
        except Exception as erro:
            return {"ok": False, "motivo": f"erro interno: {self._motivo_de_excecao(erro)}", "frase": ""}

    def _rodar(self, nome, args, tarefa_id) -> dict:
        tarefa = limpar_texto(str(tarefa_id), 100)
        nome_limpo = limpar_texto(self._m(str(nome)), 100)

        # 1. A ferramenta existe?
        with self._trava:
            f = self._ferramentas.get(nome) if isinstance(nome, str) else None
        if f is None:
            return self._recusar(tarefa, nome_limpo, f"ferramenta desconhecida: {nome_limpo}", "")

        # 2. Parado?
        if self._parado.is_set():
            return self._recusar(tarefa, f.nome, _MOTIVO_PARADO, "")

        # 3. Cópias independentes dos argumentos.
        try:
            texto_args = json.dumps(args)
        except (TypeError, ValueError) as erro:
            return self._recusar(tarefa, f.nome, f"argumentos inválidos: {erro}", "")
        c_validar, c_frase, c_log, c_alvo, c_exec = (json.loads(texto_args) for _ in range(5))

        # 4. Validação contra o esquema.
        erros = validar(f.esquema, c_validar)
        if erros:
            return self._recusar(tarefa, f.nome, "argumentos inválidos: " + "; ".join(erros), "")

        # 5. Congela simulação e modo; monta a frase.
        simulacao = bool(self.simulacao)
        modo = self.modo
        simular = simulacao and f.risco != Risco.VERDE
        try:
            frase = self._limpar_frase(f.frase(c_frase))
            frase_log = self._limpar_frase(f.frase_log(c_log)) if f.frase_log is not None else None
        except _FraseLonga:
            return self._recusar(tarefa, f.nome, _MOTIVO_FRASE_LONGA, "")
        except Exception as erro:
            texto = str(erro) if isinstance(erro, ValueError) else f"{type(erro).__name__}: {erro}"
            # Com frase_log, o texto da exceção pode trazer o que ela deixa de fora: o log não o recebe.
            return self._recusar(tarefa, f.nome, "argumentos inválidos: " + limpar_texto(self._m(texto), _LIMITE_MOTIVO), "",
                                 motivo_log="argumentos inválidos" if f.frase_log is not None else None)
        if simular:
            frase = _PREFIXO_SIMULACAO + frase
        if frase_log is None:
            frase_log = frase

        # 6. Modo observar barra o que não é verde.
        if f.risco != Risco.VERDE and self._modo_barra(modo):
            return self._recusar(tarefa, f.nome, _MOTIVO_OBSERVAR, frase)

        # 7. Intenção: sem log, sem ação.
        id_ = secrets.token_urlsafe(16)
        if not self._gravar({"fase": "intencao", "id": id_, "tarefa": tarefa, "ferramenta": f.nome,
                             "risco": f.risco.value, "frase": frase_log, "simulacao": simular}):
            return {"ok": False, "motivo": _MOTIVO_SEM_LOG, "frase": frase}

        # 8. Precisa perguntar?
        alvo = None
        if f.risco == Risco.AMARELO and f.alvo is not None:
            try:
                alvo = str(f.alvo(c_alvo))
            except Exception:
                alvo = None
        liberado_por_sempre = False
        decisao_rotulo = "aprovada"
        sempre_pedido = False
        if f.risco == Risco.VERDE:
            perguntar = False
        else:
            perguntar = True
            if alvo is not None and self._liberado_por_sempre(f.nome, alvo, tarefa):
                perguntar = False
                liberado_por_sempre = True
                decisao_rotulo = "sempre"

        # 9. Pergunta.
        if perguntar:
            pedido = Pedido(id=id_, ferramenta=f.nome, risco=f.risco, frase=frase,
                            permite_sempre=f.risco == Risco.AMARELO and alvo is not None,
                            vence_em=self._relogio() + self._prazo_confirmacao_s, simulacao=simular)
            try:
                decisao = self._confirmar(pedido)
            except Exception:
                decisao = None
            motivo_recusa = None
            # A parada e o prazo vêm antes: quem derruba o cartão devolve aprovado False, e o log tem de
            # dizer o que de fato aconteceu.
            if self._parado.is_set():
                decisao_rotulo, motivo_recusa = "parada", _MOTIVO_PARADO
            elif self._relogio() > pedido.vence_em:
                decisao_rotulo, motivo_recusa = "vencida", _MOTIVO_VENCIDA
            elif (not isinstance(decisao, Decisao) or decisao.pedido_id != pedido.id
                    or decisao.aprovado is not True):
                decisao_rotulo, motivo_recusa = "recusada", _MOTIVO_NAO_CONFIRMOU
            elif f.risco != Risco.VERDE and self._modo_barra(self.modo):
                decisao_rotulo, motivo_recusa = "recusada", _MOTIVO_OBSERVAR
            else:
                sempre_pedido = decisao.sempre is True

            # 10. Decisão no log.
            gravou = self._gravar({"fase": "decisao", "id": id_, "ferramenta": f.nome,
                                   "decisao": decisao_rotulo})
            if motivo_recusa is not None:
                return {"ok": False, "motivo": motivo_recusa, "frase": frase}
            if not gravou:
                return {"ok": False, "motivo": _MOTIVO_SEM_LOG, "frase": frase}
        elif liberado_por_sempre:
            if not self._gravar({"fase": "decisao", "id": id_, "ferramenta": f.nome,
                                 "decisao": decisao_rotulo}):
                return {"ok": False, "motivo": _MOTIVO_SEM_LOG, "frase": frase}
            self._contar_sempre(tarefa)

        # 11. «Sempre» só marca em amarelo, com alvo, fora da simulação.
        sempre_nao_gravou = False
        if sempre_pedido and f.risco == Risco.AMARELO and alvo is not None and not simular:
            try:
                self._sempre.marcar(f.nome, alvo)
            except Exception:
                sempre_nao_gravou = True

        # 12. Simulação: o que não é verde não executa.
        if simular:
            tamanho = len(json.dumps(_SAIDA_SIMULADA, ensure_ascii=False))
            self._gravar({"fase": "resultado", "id": id_, "ferramenta": f.nome, "risco": f.risco.value,
                          "frase": frase_log, "resultado": "simulado", "tamanho": tamanho})
            return {"ok": True, "simulado": True, "saida": _SAIDA_SIMULADA, "frase": frase}

        # 13. Executa.
        ok, valor, valor_log = self._executar(f, c_exec)

        # 14. Resultado no log.
        if ok:
            saida = self._normalizar_saida(valor)
            tamanho = len(json.dumps(saida, ensure_ascii=False))
            resultado = "ok"
        else:
            saida = None
            tamanho = 0
            resultado = valor_log
        gravou = self._gravar({"fase": "resultado", "id": id_, "ferramenta": f.nome, "risco": f.risco.value,
                               "frase": frase_log, "resultado": resultado, "tamanho": tamanho})
        if not ok:
            falha = {"ok": False, "motivo": self._m(valor), "frase": frase}
            if sempre_nao_gravou:
                falha["aviso"] = _PROBLEMA_SEM_SEMPRE
            return falha
        retorno = {"ok": True, "saida": saida, "frase": frase}
        if f.vira_pagina:
            retorno["virar_pagina"] = True
            if f.aviso_pagina:
                retorno["aviso_pagina"] = f.aviso_pagina
        problemas = []
        if sempre_nao_gravou:
            problemas.append(_PROBLEMA_SEM_SEMPRE)
        if not gravou:
            problemas.append(_PROBLEMA_SEM_LOG)
        if problemas:
            retorno["aviso"] = _PREFIXO_AVISO + " e ".join(problemas)
        return retorno

    def _limpar_frase(self, frase) -> str:
        # Mascara antes de medir: um segredo cortado ao meio não casaria mais com a máscara.
        limpa = limpar_texto(self._m(str(frase)))
        if len(limpa) > _LIMITE_FRASE:
            raise _FraseLonga()
        return limpa

    def _liberado_por_sempre(self, ferramenta: str, alvo: str, tarefa: str) -> bool:
        with self._trava:
            if self._contagem_sempre.get(tarefa, 0) >= self._limite_sempre:
                return False
        try:
            return self._sempre.tem(ferramenta, alvo)
        except Exception:
            return False

    def _contar_sempre(self, tarefa: str) -> None:
        with self._trava:
            self._contagem_sempre[tarefa] = self._contagem_sempre.get(tarefa, 0) + 1

    def _normalizar_saida(self, saida):
        try:
            saida = json.loads(json.dumps(saida, ensure_ascii=False, default=str))
        except (TypeError, ValueError):
            saida = "(saída que não pôde ser convertida em texto)"
        return self._mascarar_tudo(saida)

    def _executar(self, f: Ferramenta, args: dict) -> tuple[bool, object, object]:
        """Devolve (True, saída, saída) ou (False, motivo, motivo para o log). Nunca levanta."""
        if self._parado.is_set():
            return False, _MOTIVO_PARADO, _MOTIVO_PARADO
        caixa: dict = {}
        fim = threading.Event()

        def corpo():
            try:
                caixa["saida"] = f.executar(args)
            except Exception as erro:
                caixa["erro"] = erro
            finally:
                fim.set()

        limite = time.monotonic() + f.prazo_s
        threading.Thread(target=corpo, name=f"jarvis-{f.nome}", daemon=True).start()
        while not fim.wait(0.05):
            # Com espera_no_parar, a própria ferramenta confere o Parar antes do ponto sem volta; depois
            # dele, dizer "parado" seria falso, então o portão espera o resultado real (ou o prazo).
            if self._parado.is_set() and not f.espera_no_parar:
                return False, _MOTIVO_PARADO, _MOTIVO_PARADO
            if time.monotonic() >= limite:
                return False, _MOTIVO_PRAZO, _MOTIVO_PRAZO
        if "erro" in caixa:
            motivo = self._motivo_de_excecao(caixa["erro"])
            if f.frase_log is not None:
                # O texto da exceção pode trazer o que a frase_log deixa de fora: o log só recebe o tipo.
                return False, motivo, f"falhou: {type(caixa['erro']).__name__}"
            return False, motivo, motivo
        if "saida" not in caixa:
            motivo = "a ferramenta terminou sem resultado"
            return False, motivo, motivo
        return True, caixa["saida"], caixa["saida"]
