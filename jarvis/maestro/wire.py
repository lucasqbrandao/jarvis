"""Ponte do Wire: o único código do Jarvis que conversa com o Maestri.

A lista de pedidos é fechada (restrições do plano). Nenhum outro caminho nem método sai daqui:
`GET /api/info`, `GET /api/terminals/{id}/chat`, `POST /api/terminals/{id}/prompt`, `POST /pair`,
`GET /api/workspaces`, `GET /api/workspaces/{ws}/feed`, `PUT /api/terminals/{id}/chat` e
`DELETE /api/devices/{id}`.

A conexão vem de fora (`conectar`), já conferida: em uso, `tls.conectar_fixado` (só 127.0.0.1 e
::1, com a chave do servidor fixada); nos testes, o Wire de mentira em HTTP simples. A credencial
é lida a cada pedido, registrada na máscara e só vai no cabeçalho `Authorization`. Um envio
nunca é repetido aqui: qualquer falha sobe como `ErroWire` e quem chamou decide.
"""
from __future__ import annotations

import http.client
import json
import re
import socket
import threading
from collections.abc import Callable

from jarvis import mascara
from jarvis.maestro import leitura
from jarvis.maestro.tipos import ErroWire, Retrato

NOME_NO_COFRE = "Jarvis/maestri-wire"
NOME_DO_APARELHO = "Jarvis"
ID_DO_APARELHO = "jarvis-ponte"
PROTOCOLO = 1

_IDENTIFICADOR = re.compile(r"[A-Za-z0-9_-]{4,128}")
_MARCA = re.compile(r"[A-Za-z0-9_-]{1,128}")
_CREDENCIAL = re.compile(r"[\x21-\x7e]{1,4096}")  # sem espaço, sem quebra de linha, só ASCII visível
_TETO_DA_RESPOSTA = 2 * 1024 * 1024
_TEMPO_DO_PAREAMENTO_S = 5.0
# A PROVAR NO M0: o status de sucesso dos pedidos de escrita (POST do prompt, PUT do chat, DELETE do aparelho).
# Todo 2xx conta como aceito: um envio aceito com 201, 202 ou 204 não pode virar "não enviado".
_ACEITOS_NA_ESCRITA = tuple(range(200, 300))

_CAMINHO_INFO = "/api/info"
_CAMINHO_WORKSPACES = "/api/workspaces"
_PREFIXO_WORKSPACE = "/api/workspaces/"
_SUFIXO_FEED = "/feed"
_PREFIXO_TERMINAL = "/api/terminals/"
_SUFIXO_CHAT = "/chat"
_SUFIXO_PROMPT = "/prompt"
_PREFIXO_APARELHO = "/api/devices/"
_CAMINHO_PAREAR = "/pair"


def _sem_contato() -> ErroWire:
    return ErroWire("sem_contato", "Não consegui falar com o Maestri (sem resposta ou tempo esgotado).")


def _formato(o_que: str) -> ErroWire:
    return ErroWire("formato", f"O Maestri respondeu num formato que o Jarvis não entende ({o_que}).")


def _identificador(valor: object) -> str:
    if not isinstance(valor, str) or not _IDENTIFICADOR.fullmatch(valor):
        raise ErroWire("formato", "O identificador pedido não tem o formato esperado. Nada foi enviado.")
    return valor


class _Vigia:
    """As conexões em curso de uma ponte, para `interromper()` cortá-las de outra linha de execução."""

    def __init__(self) -> None:
        self._trava = threading.Lock()
        self._em_curso: set[http.client.HTTPConnection] = set()
        self._interrompida = False

    def recusar_se_interrompida(self) -> None:
        with self._trava:
            if self._interrompida:
                raise _sem_contato()

    def entrar(self, conexao: http.client.HTTPConnection) -> None:
        with self._trava:
            if self._interrompida:
                raise _sem_contato()
            self._em_curso.add(conexao)

    def sair(self, conexao: http.client.HTTPConnection) -> None:
        with self._trava:
            self._em_curso.discard(conexao)

    def interromper(self) -> None:
        with self._trava:
            self._interrompida = True
            conexoes = list(self._em_curso)
        for conexao in conexoes:
            soquete = getattr(conexao, "sock", None)
            if soquete is None:
                continue
            # No Windows, desligar o soquete não acorda a leitura presa na outra linha; fechá-lo acorda. O
            # `close()` do Python não fecha enquanto a resposta do http.client segura o soquete, então o
            # descritor é solto do objeto (que não o fecha de novo) e fechado aqui. A outra linha recebe
            # `OSError` na hora. Os métodos da classe base não mexem no estado do TLS.
            try:
                socket.socket.shutdown(soquete, socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                descritor = socket.socket.detach(soquete)
            except OSError:
                continue  # já fechado pela outra linha
            if descritor >= 0:
                try:
                    socket.close(descritor)
                except OSError:
                    pass


def _pedir(conectar: Callable[[float], http.client.HTTPConnection], tempo_s: float, metodo: str,
           caminho: str, *, token: str | None = None, corpo: dict | None = None,
           aceitos: tuple[int, ...] = (200,), vigia: _Vigia | None = None) -> bytes:
    """Um pedido, uma conexão, nenhuma repetição. Devolve o corpo cru de uma resposta aceita."""
    cabecalhos = {"Accept": "application/json", "Connection": "close"}
    if token is not None:
        cabecalhos["Authorization"] = "Bearer " + token
    dados = None
    if corpo is not None:
        dados = json.dumps(corpo, ensure_ascii=False).encode("utf-8")
        cabecalhos["Content-Type"] = "application/json"
    conexao = None
    if vigia is not None:
        vigia.recusar_se_interrompida()
    try:
        conexao = conectar(tempo_s)  # ErroWire daqui (chave trocada, sem contato) passa como veio
        if vigia is not None:
            if getattr(conexao, "sock", None) is None:
                conexao.connect()  # o soquete existe antes de a vigia saber da conexão
            vigia.entrar(conexao)  # ErroWire se a ponte já foi interrompida: nada é mandado
        conexao.request(metodo, caminho, body=dados, headers=cabecalhos)
        resposta = conexao.getresponse()
        status = resposta.status
        bruto = resposta.read(_TETO_DA_RESPOSTA + 1)
    except (OSError, http.client.HTTPException):
        raise _sem_contato() from None
    finally:
        if conexao is not None:
            if vigia is not None:
                vigia.sair(conexao)
            conexao.close()
    if len(bruto) > _TETO_DA_RESPOSTA:
        raise _formato("resposta grande demais")
    if status not in aceitos:
        raise leitura.ler_erro(status, bruto)
    return bruto


def _json(bruto: bytes, o_que: str) -> object:
    try:
        return json.loads(bruto)
    except (ValueError, RecursionError):
        raise _formato(o_que) from None


class Ponte:
    def __init__(self, *, credencial: Callable[[], str | None],
                 conectar: Callable[[float], http.client.HTTPConnection],
                 registrar_segredo: Callable[[str], None] = mascara.registrar_segredo,
                 tempo_s: float = 5.0, tempo_envio_s: float = 30.0) -> None:
        self._credencial = credencial
        self._conectar = conectar
        self._registrar_segredo = registrar_segredo
        self._tempo_s = tempo_s
        self._tempo_envio_s = tempo_envio_s
        self._vigia = _Vigia()

    def interromper(self) -> None:
        """Para sempre: corta o pedido em curso (ele sobe como `sem_contato`) e recusa os seguintes sem
        abrir conexão. Não espera ninguém. É para o fim do Jarvis: a linha que esperava o Wire termina já,
        e não quando o prazo da ponte (até `tempo_envio_s`) estourar."""
        self._vigia.interromper()

    @property
    def tempo_s(self) -> float:
        return self._tempo_s

    @property
    def tempo_envio_s(self) -> float:
        return self._tempo_envio_s

    def _pedir(self, metodo: str, caminho: str, *, corpo: dict | None = None,
               tempo_s: float | None = None, aceitos: tuple[int, ...] = (200,)) -> bytes:
        token = self._credencial()
        if token is None:
            raise ErroWire("credencial", "O Jarvis não achou a credencial do Maestri no cofre. É preciso parear.")
        if not isinstance(token, str) or not _CREDENCIAL.fullmatch(token):
            raise ErroWire("credencial", "A credencial do Maestri guardada no cofre não tem o formato esperado.")
        self._registrar_segredo(token)
        prazo = self._tempo_s if tempo_s is None else tempo_s
        return _pedir(self._conectar, prazo, metodo, caminho, token=token, corpo=corpo, aceitos=aceitos,
                      vigia=self._vigia)

    def info(self) -> dict:
        return leitura.ler_info(_json(self._pedir("GET", _CAMINHO_INFO), "informações"))

    def exigir_compativel(self) -> None:
        info = self.info()
        if info["protocolo"] != PROTOCOLO:
            raise ErroWire("protocolo", "Esta versão do Maestri fala de um jeito que o Jarvis não conhece.")
        if not info["chat"]:
            raise ErroWire("protocolo", "Esta versão do Maestri não tem o modo chat que o Jarvis usa.")

    def conversa(self, terminal_id: str) -> Retrato:
        caminho = _PREFIXO_TERMINAL + _identificador(terminal_id) + _SUFIXO_CHAT
        return leitura.ler_retrato(_json(self._pedir("GET", caminho), "conversa"))

    def enviar(self, terminal_id: str, texto: str, marca: str) -> None:
        """Um `POST`, uma vez. Qualquer falha depois de começar sobe; nada é tentado de novo."""
        caminho = _PREFIXO_TERMINAL + _identificador(terminal_id) + _SUFIXO_PROMPT
        if not isinstance(texto, str):
            raise ErroWire("formato", "A mensagem para o Maestro não é texto. Nada foi enviado.")
        if not isinstance(marca, str) or not _MARCA.fullmatch(marca):
            raise ErroWire("formato", "A marca da mensagem não tem o formato esperado. Nada foi enviado.")
        self._pedir("POST", caminho, corpo={"text": texto, "clientMessageId": marca},
                    tempo_s=self._tempo_envio_s, aceitos=_ACEITOS_NA_ESCRITA)

    def conferir_credencial(self) -> None:
        """Um pedido que só passa com credencial válida (`GET /api/workspaces`; o `/api/info` é público).
        A resposta é jogada fora. Credencial recusada sobe como `ErroWire("credencial", ...)`."""
        self._pedir("GET", _CAMINHO_WORKSPACES)

    def terminais(self) -> list[dict]:
        lista = leitura.ler_workspaces(_json(self._pedir("GET", _CAMINHO_WORKSPACES), "áreas de trabalho"))
        terminais: list[dict] = []
        for workspace in lista:
            caminho = _PREFIXO_WORKSPACE + _identificador(workspace.get("id")) + _SUFIXO_FEED
            painel = _json(self._pedir("GET", caminho), "painel")
            terminais.extend(leitura.ler_terminais(workspace, painel))
        return terminais

    def mudar_chat(self, terminal_id: str, ligar: bool) -> None:
        caminho = _PREFIXO_TERMINAL + _identificador(terminal_id) + _SUFIXO_CHAT
        if not isinstance(ligar, bool):
            raise ValueError("ligar precisa ser True ou False")
        self._pedir("PUT", caminho, corpo={"enabled": ligar}, aceitos=_ACEITOS_NA_ESCRITA)

    def revogar(self, aparelho_id: str) -> None:
        caminho = _PREFIXO_APARELHO + _identificador(aparelho_id)
        self._pedir("DELETE", caminho, aceitos=_ACEITOS_NA_ESCRITA)


def parear(conectar: Callable[[float], http.client.HTTPConnection], *, codigo: str | None = None,
           senha: str | None = None) -> dict:
    """Pareia o Jarvis no Maestri. Sem `Authorization`: com ele, o Maestri trocaria o token de outro aparelho."""
    if (codigo is None) == (senha is None):
        raise ValueError("passe exatamente um: codigo ou senha")
    segredo = codigo if codigo is not None else senha
    if not isinstance(segredo, str) or not segredo:
        raise ValueError("o código ou a senha precisa ser um texto não vazio")
    if senha is not None:
        mascara.registrar_segredo(senha)
    corpo: dict = {"code": codigo} if codigo is not None else {"password": senha}
    corpo["deviceName"] = NOME_DO_APARELHO
    corpo["deviceIdentifier"] = ID_DO_APARELHO
    bruto = _pedir(conectar, _TEMPO_DO_PAREAMENTO_S, "POST", _CAMINHO_PAREAR, corpo=corpo)
    resultado = leitura.ler_pareamento(_json(bruto, "pareamento"))
    mascara.registrar_segredo(resultado["token"])
    return resultado
