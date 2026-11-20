"""Adaptador do cérebro para o SDK oficial da Anthropic (pacote `anthropic`, versão fixada abaixo).

ESCRITO, NÃO EXECUTADO: o pacote não está instalado, então este arquivo foi escrito a partir da
fonte do SDK na tag v2.8.0 e só roda de verdade depois que o pacote for instalado. É o único
arquivo do projeto que importa `anthropic`, e o `import` fica dentro das funções.

Fonte conferida (arquivos da tag v2.8.0 de anthropics/anthropic-sdk-python):
- `Anthropic(api_key=, base_url=, timeout=, max_retries=)`: src/anthropic/_client.py:164-176.
- `client.messages.stream(**pedido)` devolve `MessageStreamManager`: resources/messages/messages.py:1282-1405.
- Gerenciador de contexto e fluxo: lib/streaming/_messages.py:34-196 (`__iter__` 73, `close` 88,
  `get_final_message` 96, texto em `content_block_delta`/`text_delta` 158-161).
- Mensagem final como dicionário: `.to_dict()`, usado pelo próprio SDK em lib/streaming/_messages.py:484.
- Erros: src/anthropic/_exceptions.py (`APIStatusError` 84-139, `APIConnectionError` 141,
  `APITimeoutError` 146).
"""
from __future__ import annotations

import contextlib
import os
import threading
from typing import Any, Callable, ContextManager, Iterator

from jarvis.cerebro.pedido import montar_pedido, normalizar_resposta
from jarvis.tipos import ErroCerebro, Resposta

URL_FIXA = "https://api.anthropic.com"
VERSAO_DO_PACOTE = "2.8.0"

# Além de todo nome que começa com ANTHROPIC_ ou OTEL_ (sem diferenciar maiúsculas). O proxy configurado
# no Windows não é variável de ambiente e continua valendo.
VARIAVEIS_RETIRADAS: tuple[str, ...] = (
    "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY",
    "SSL_CERT_FILE", "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE",
)

_PREFIXOS_RETIRADOS = ("ANTHROPIC_", "OTEL_")      # OTEL_*: o OpenTelemetry mandaria dados a outro destino
_trava_ambiente = threading.RLock()

_MENSAGENS = {
    "limite_gasto": "O limite de gasto definido no Console foi atingido. O Jarvis para até o limite ser renovado ou aumentado.",
    "rede": "Não consegui falar com a Anthropic (rede ou tempo esgotado).",
    "limite_uso": "A Anthropic recusou por limite de uso (muitos pedidos). Espere um pouco.",
    "credito": "O crédito da conta acabou ou há um problema de cobrança.",
    "autenticacao": "A chave de API foi recusada. Confira a chave no cofre (guardar-chave).",
    "sobrecarga": "O serviço da Anthropic está sobrecarregado ou com erro.",
}


def _deve_retirar(nome: str) -> bool:
    maiusculo = nome.upper()
    return maiusculo.startswith(_PREFIXOS_RETIRADOS) or maiusculo in VARIAVEIS_RETIRADAS


@contextlib.contextmanager
def _ambiente_sem_interferencia() -> Iterator[None]:
    with _trava_ambiente:
        retiradas = {nome: valor for nome, valor in os.environ.items() if _deve_retirar(nome)}
        try:
            for nome in retiradas:
                os.environ.pop(nome, None)
            yield
        finally:
            for nome, valor in retiradas.items():
                os.environ[nome] = valor


def ambiente_sem_interferencia() -> ContextManager[None]:
    """Tira do ambiente do processo, só enquanto o bloco roda, o que mudaria a chave, o endereço ou o proxy.

    O cliente da Anthropic lê `ANTHROPIC_CUSTOM_HEADERS` sempre (_client.py:250) e os proxies do
    ambiente ao montar o transporte (_base_client.py:1024). Na saída do bloco, inclusive em
    exceção, devolve tudo.
    """
    return _ambiente_sem_interferencia()


def traduzir_erro(*, status: int | None, tipo: str | None, codigo: str | None, mensagem: str,
                  conexao: bool, enviado: bool) -> ErroCerebro:
    """Traduz um erro da API em `ErroCerebro`. A primeira linha da tabela que casa decide.

    A mensagem do erro nunca inclui o texto que o servidor mandou; `mensagem` só serve para casar.
    """
    texto = (mensagem or "").lower()

    def erro(tipo_erro: str, de_novo: bool, frase: str) -> ErroCerebro:
        return ErroCerebro(tipo_erro, frase, tentar_de_novo=de_novo, enviado=enviado)

    if codigo == "enforced_spend_limit_reached":
        return erro("limite_gasto", False, _MENSAGENS["limite_gasto"])
    if conexao:
        return erro("rede", True, _MENSAGENS["rede"])
    if status == 429:
        return erro("limite_uso", False, _MENSAGENS["limite_uso"])
    if status == 402 or tipo == "billing_error":
        return erro("credito", False, _MENSAGENS["credito"])
    if status == 400 and ("spend limit" in texto or "usage limit" in texto):
        return erro("limite_gasto", False, _MENSAGENS["limite_gasto"])
    if status in (401, 403):
        return erro("autenticacao", False, _MENSAGENS["autenticacao"])
    if status is not None and status >= 500:
        return erro("sobrecarga", True, _MENSAGENS["sobrecarga"])
    return erro("pedido_invalido", False,
                f"A API recusou o pedido (erro {status if status is not None else 'desconhecido'}).")


def _parado(enviado: bool) -> ErroCerebro:
    return ErroCerebro("parado", "Parado pela pessoa.", tentar_de_novo=False, enviado=enviado)


def _de_rede_fora_do_sdk(erro: BaseException) -> bool:
    """Erros de transporte que o SDK deixa passar durante a leitura do fluxo (httpx, sockets)."""
    if isinstance(erro, (OSError, TimeoutError)):
        return True
    raiz = type(erro).__module__.split(".")[0]
    return raiz in ("httpx", "httpx2", "httpcore", "h11", "h2", "anyio")


def _traduzir_excecao(erro: Exception, anthropic: Any, enviado: bool) -> ErroCerebro | None:
    """Erro do SDK ou de transporte vira `ErroCerebro`; qualquer outra coisa devolve None."""
    if isinstance(erro, anthropic.APIStatusError):
        return traduzir_erro(status=erro.status_code, tipo=erro.type, codigo=erro.error_code,
                             mensagem=erro.api_message or "", conexao=False, enviado=enviado)
    if isinstance(erro, anthropic.APIConnectionError) or _de_rede_fora_do_sdk(erro):
        return traduzir_erro(status=None, tipo=None, codigo=None, mensagem="", conexao=True, enviado=enviado)
    if isinstance(erro, anthropic.AnthropicError):
        return traduzir_erro(status=getattr(erro, "status_code", None), tipo=None, codigo=None,
                             mensagem="", conexao=False, enviado=enviado)
    return None


class CerebroAnthropic:
    def __init__(self, chave: str, *, prazo_s: float = 120.0):
        self._chave = chave
        self._prazo_s = prazo_s
        self._anthropic: Any = None
        self._cliente: Any = None

    def __repr__(self) -> str:
        return "CerebroAnthropic(chave=<oculta>)"

    def _obter_cliente(self) -> tuple[Any, Any]:
        """Importa o pacote e cria o cliente, uma vez, com o ambiente limpo (_client.py:164-176)."""
        with ambiente_sem_interferencia():
            if self._cliente is None:
                try:
                    import anthropic
                except ImportError:
                    raise ErroCerebro("pacote_ausente", "O pacote da Anthropic não está instalado.",
                                      tentar_de_novo=False, enviado=False) from None
                falhou = False
                try:
                    # open_telemetry=False desliga os spans do cliente (_client.py:178-180).
                    self._cliente = anthropic.Anthropic(api_key=self._chave, base_url=URL_FIXA, max_retries=0,
                                                        timeout=self._prazo_s, open_telemetry=False)
                except Exception:
                    falhou = True
                if falhou:
                    # Levantado fora do `except`: a exceção do SDK não fica pendurada em __context__.
                    raise ErroCerebro("pedido_invalido", "Não consegui preparar o cliente da Anthropic.",
                                      tentar_de_novo=False, enviado=False)
                self._anthropic = anthropic
        return self._cliente, self._anthropic

    def pensar(self, mensagens: list[dict], ferramentas: list[dict], *, sistema: str, modelo: str,
               max_tokens: int, esforco: str, ao_texto: Callable[[str], None],
               parado: threading.Event) -> Resposta:
        if parado.is_set():
            raise _parado(enviado=False)
        cliente, anthropic = self._obter_cliente()
        pedido = montar_pedido(mensagens=mensagens, ferramentas=ferramentas, sistema=sistema,
                               modelo=modelo, max_tokens=max_tokens, esforco=esforco)
        enviado = False
        traduzido: ErroCerebro | None = None
        final: Any = None
        try:
            with cliente.messages.stream(**pedido) as fluxo:
                enviado = True
                for evento in fluxo:
                    if parado.is_set():
                        raise _parado(enviado=True)   # sair do `with` fecha o fluxo
                    if evento.type == "content_block_delta" and evento.delta.type == "text_delta":
                        ao_texto(evento.delta.text)
                final = fluxo.get_final_message()
        except ErroCerebro:
            raise
        except Exception as excecao:
            traduzido = _traduzir_excecao(excecao, anthropic, enviado)
            if traduzido is None:
                raise
        if traduzido is not None:
            # Levantado fora do `except`: o erro do SDK carrega a requisição (com o cabeçalho da
            # chave) e não pode ficar pendurado em __context__.
            raise traduzido
        return normalizar_resposta(final.to_dict())
