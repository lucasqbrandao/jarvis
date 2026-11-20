"""Cérebro de demonstração: responde por regras fixas, sem rede, sem chave e sem o pacote da Anthropic.

É o que `python -m jarvis iniciar --cerebro-teste` usa para a pessoa ver o Jarvis por inteiro (a janela, o portão,
a memória, a simulação) antes de ter uma chave. Não entende nada: só reconhece algumas frases pelo texto.
"""
from __future__ import annotations

import itertools
import re
import threading
import unicodedata
from collections.abc import Callable

from jarvis.tipos import ChamadaFerramenta, ErroCerebro, Resposta, Uso

MAX_CHAVE = 80
MAX_VALOR = 500                 # o limite do esquema de lembrar_fato
MAX_CONSULTA = 200
MAX_CAMINHO = 400
MAX_APP = 30
MAX_RESULTADO = 300

_PONTUACAO_FINAL = ".,;:!?¿¡ "
_ARTIGOS = ("o ", "a ", "os ", "as ")
_PALAVRA_USO = re.compile(r"\b(uso|cpu)\b")


def _minusculo(texto: str) -> str:
    """Minúsculas com o mesmo tamanho do texto de entrada, para os índices servirem aos dois."""
    return "".join(c.lower() if len(c.lower()) == 1 else c for c in texto)


def _sem_acento(texto: str) -> str:
    """Minúsculas e sem acento, com o mesmo tamanho do texto de entrada (os índices servem aos dois)."""
    saida = []
    for c in texto:
        minuscula = _minusculo(c)
        base = "".join(x for x in unicodedata.normalize("NFKD", minuscula) if not unicodedata.combining(x))
        saida.append(base if len(base) == 1 else minuscula)
    return "".join(saida)


def _como_chave(trecho: str) -> str:
    """Minúsculas, sem acento, espaços trocados por `_`, no máximo 80 caracteres."""
    return "_".join(_sem_acento(trecho).split())[:MAX_CHAVE]


def _sem_ponto_no_fim(texto: str) -> str:
    return texto.strip().rstrip(_PONTUACAO_FINAL).strip()


class CerebroDemonstracao:
    """Mesma assinatura de `pensar` dos outros cérebros. Uso zerado: não custa nada."""

    def __init__(self) -> None:
        self._numeros = itertools.count(1)

    def __repr__(self) -> str:
        return "CerebroDemonstracao()"

    # ----- entrada -----

    def pensar(self, mensagens: list[dict], ferramentas: list[dict], *, sistema: str, modelo: str,
               max_tokens: int, esforco: str, ao_texto: Callable[[str], None],
               parado: threading.Event) -> Resposta:
        self._conferir_parado(parado)
        resultado = self._resultado_de_ferramenta(mensagens)
        if resultado is not None:
            return self._texto(f"Cérebro de teste: a ferramenta respondeu: {resultado[:MAX_RESULTADO]}",
                               modelo, ao_texto, parado)
        texto = self._ultimo_texto_da_pessoa(mensagens)
        pedido = self._ferramenta_para(texto)
        if pedido is None:
            return self._texto(self._resposta_para(texto), modelo, ao_texto, parado)
        nome, argumentos = pedido
        chamada = ChamadaFerramenta(f"toolu_demo_{next(self._numeros)}", nome, argumentos)
        return Resposta(texto="", chamadas=(chamada,), motivo_parada="tool_use", modelo=modelo, uso=Uso(0, 0, 0, 0),
                        blocos=[{"type": "tool_use", "id": chamada.id, "name": nome, "input": dict(argumentos)}])

    # ----- leitura da conversa -----

    @staticmethod
    def _conferir_parado(parado: threading.Event) -> None:
        if parado.is_set():
            raise ErroCerebro("parado", "Parado pela pessoa.", tentar_de_novo=False, enviado=False)

    @staticmethod
    def _ultima_da_pessoa(mensagens: list[dict]) -> list | str:
        for m in reversed(mensagens):
            if m.get("role") == "user":
                return m.get("content") or ""
        return ""

    def _resultado_de_ferramenta(self, mensagens: list[dict]) -> str | None:
        """O conteúdo do resultado de ferramenta, quando a última mensagem é um; senão None."""
        if not mensagens or mensagens[-1].get("role") != "user":
            return None
        conteudo = mensagens[-1].get("content")
        if not isinstance(conteudo, list):
            return None
        for bloco in conteudo:
            if isinstance(bloco, dict) and bloco.get("type") == "tool_result":
                dado = bloco.get("content")
                if isinstance(dado, list):
                    dado = "".join(str(b.get("text", "")) for b in dado if isinstance(b, dict))
                return "" if dado is None else str(dado)
        return None

    def _ultimo_texto_da_pessoa(self, mensagens: list[dict]) -> str:
        """O segundo bloco de texto da última mensagem da pessoa (o primeiro é o contexto do programa)."""
        conteudo = self._ultima_da_pessoa(mensagens)
        if isinstance(conteudo, str):
            return conteudo
        textos = [str(b.get("text", "")) for b in conteudo if isinstance(b, dict) and b.get("type") == "text"]
        if not textos:
            return ""
        return textos[1] if len(textos) >= 2 else textos[0]

    # ----- regras, na ordem -----

    def _ferramenta_para(self, texto: str) -> tuple[str, dict] | None:
        baixo = _sem_acento(texto)
        regras = (self._lembrar, self._buscar, self._esquecer, self._janelas, self._foco, self._uso,
                  self._pasta, self._abrir, self._energia)
        for regra in regras:
            achado = regra(texto, baixo)
            if achado is not None:
                return achado
        return None

    def _resposta_para(self, texto: str) -> str:
        if "apaga a pasta" in _sem_acento(texto):
            return "Não tenho ferramenta para apagar pastas nem arquivos."
        return f'Cérebro de teste: recebi "{texto}".'

    @staticmethod
    def _depois_de(texto: str, baixo: str, marca: str) -> str | None:
        """O que vem depois de `marca` (achada sem diferenciar maiúsculas e acentos), como foi digitado."""
        i = baixo.find(marca)
        return None if i < 0 else texto[i + len(marca):]

    def _lembrar(self, texto: str, baixo: str):
        resto = self._depois_de(texto, baixo, "lembra que ")
        if resto is None:
            return None
        minusculo = _minusculo(resto)
        i, tamanho = minusculo.find(" é "), 3
        if i < 0:
            i = minusculo.find(" e ")
        if i < 0:
            return None
        chave = _como_chave(resto[:i])
        valor = resto[i + tamanho:].strip().rstrip(".").strip()[:MAX_VALOR]
        if not chave or not valor:
            return None
        return "lembrar_fato", {"chave": chave, "valor": valor}

    def _buscar(self, texto: str, baixo: str):
        resto = self._depois_de(baixo, baixo, "o que eu te disse sobre ")
        if resto is not None:
            return "buscar_memoria", {"consulta": " ".join(_sem_ponto_no_fim(resto).split())[:MAX_CONSULTA]}
        if "o que voce sabe" in baixo:
            return "buscar_memoria", {"consulta": ""}
        return None

    def _esquecer(self, texto: str, baixo: str):
        resto = self._depois_de(texto, baixo, "esquece ")
        if resto is None:
            return None
        chave = _como_chave(_sem_ponto_no_fim(resto))
        if not chave:
            return None
        return "esquecer", {"tipo": "fato", "chave": chave}

    def _janelas(self, texto: str, baixo: str):
        return ("listar_janelas", {}) if "janelas" in baixo else None

    def _foco(self, texto: str, baixo: str):
        return ("janela_em_foco", {}) if "em foco" in baixo else None

    def _uso(self, texto: str, baixo: str):
        if _PALAVRA_USO.search(baixo) or "memoria do computador" in baixo:
            return "uso_do_sistema", {}
        return None

    def _pasta(self, texto: str, baixo: str):
        resto = self._depois_de(texto, baixo, "lista a pasta ")
        if resto is None:
            return None
        caminho = resto.strip().strip('"')[:MAX_CAMINHO]
        return ("listar_pasta", {"caminho": caminho}) if caminho else None

    def _abrir(self, texto: str, baixo: str):
        resto = self._depois_de(baixo, baixo, "abre ")
        if resto is None:
            return None
        app = _sem_ponto_no_fim(resto)
        for artigo in _ARTIGOS:
            if app.startswith(artigo):
                app = app[len(artigo):]
                break
        app = "_".join(app.split())[:MAX_APP]
        return ("abrir_app", {"app": app}) if app else None

    def _energia(self, texto: str, baixo: str):
        if "reinicia" in baixo:
            return "energia", {"acao": "reiniciar"}
        if "desliga" in baixo:
            return "energia", {"acao": "desligar"}
        return None

    # ----- resposta em texto -----

    def _texto(self, texto: str, modelo: str, ao_texto: Callable[[str], None],
               parado: threading.Event) -> Resposta:
        tamanho = max(1, min(8, (len(texto) + 1) // 2))
        for i in range(0, len(texto), tamanho):
            self._conferir_parado(parado)
            ao_texto(texto[i:i + tamanho])
        return Resposta(texto=texto, chamadas=(), motivo_parada="end_turn", modelo=modelo, uso=Uso(0, 0, 0, 0),
                        blocos=[{"type": "text", "text": texto}])
