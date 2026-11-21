"""O adaptador com o pacote `anthropic` de verdade, falando com um servidor de mentira em 127.0.0.1.

Só roda onde o pacote está instalado (o `.venv` do projeto); sem ele, a classe inteira é pulada.
Não usa a internet nem chave de verdade: só aqui o endereço fixo é trocado por um servidor local,
da biblioteca padrão, que responde no formato da API (eventos SSE em pedaços).

O que estes testes guardam, e o módulo de mentira de `test_cerebro.py` não consegue guardar:
o que a versão instalada do SDK põe no fio, o que ela devolve em `to_dict()` (esses blocos voltam
ao modelo no turno seguinte) e que exceção ela levanta em cada falha.
"""
from __future__ import annotations

import http.server
import importlib.util
import json
import socket
import struct
import threading
import time
import unittest
from unittest.mock import patch

import jarvis.cerebro.anthropic_adaptador as adaptador
from jarvis.cerebro.anthropic_adaptador import CerebroAnthropic
from jarvis.cerebro.pedido import montar_pedido
from jarvis.tipos import ChamadaFerramenta, ErroCerebro, Uso

TEM_O_PACOTE = importlib.util.find_spec("anthropic") is not None

CHAVE_FALSA = "sk-" + "ant-api03-" + "TesteLocalNaoEChaveDeVerdade0123456789"
SERVIDOR = "texto-do-servidor-123"

MSG_REDE = "Não consegui falar com a Anthropic (rede ou tempo esgotado)."
MSG_INTERROMPIDA = "A resposta da Anthropic foi interrompida antes do fim."
MSG_ERRO_NO_MEIO = "A API interrompeu a resposta com um erro."
MSG_SOBRECARGA = "O serviço da Anthropic está sobrecarregado ou com erro."
MSG_LIMITE_USO = "A Anthropic recusou por limite de uso (muitos pedidos). Espere um pouco."
MSG_LIMITE_GASTO = ("O limite de gasto definido no Console foi atingido. "
                    "O Jarvis para até o limite ser renovado ou aumentado.")
MSG_CREDITO = "O crédito da conta acabou ou há um problema de cobrança."
MSG_AUTENTICACAO = "A chave de API foi recusada. Confira a chave no cofre (guardar-chave)."

FERRAMENTAS = [{"name": "listar_janelas", "description": "Lista as janelas abertas.",
                "input_schema": {"type": "object", "properties": {"filtro": {"type": "string"}},
                                 "additionalProperties": False}}]
PARAMS = dict(sistema="Você é o Jarvis.", modelo="claude-opus-5-5", max_tokens=8192, esforco="medium")
OI = [{"role": "user", "content": [{"type": "text", "text": "oi"}]}]


# --- eventos no formato da API ---------------------------------------------------------------

def _inicio() -> dict:
    return {"type": "message_start", "message": {
        "id": "msg_teste_1", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
        "content": [], "stop_reason": None, "stop_sequence": None,
        "usage": {"input_tokens": 120, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 4000,
                  "output_tokens": 1}}}


def _eventos_com_ferramenta() -> list[dict]:
    return [
        _inicio(),
        {"type": "content_block_start", "index": 0, "content_block": {"type": "redacted_thinking", "data": "OPACO=="}},
        {"type": "content_block_stop", "index": 0},
        {"type": "content_block_start", "index": 1,
         "content_block": {"type": "thinking", "thinking": "", "signature": ""}},
        {"type": "content_block_delta", "index": 1,
         "delta": {"type": "thinking_delta", "thinking": "Preciso ver as janelas."}},
        {"type": "content_block_delta", "index": 1, "delta": {"type": "signature_delta", "signature": "ASSINATURA=="}},
        {"type": "content_block_stop", "index": 1},
        {"type": "content_block_start", "index": 2, "content_block": {"type": "text", "text": ""}},
        {"type": "content_block_delta", "index": 2, "delta": {"type": "text_delta", "text": "Vou "}},
        {"type": "content_block_delta", "index": 2, "delta": {"type": "text_delta", "text": "olhar, senhor."}},
        {"type": "content_block_stop", "index": 2},
        {"type": "content_block_start", "index": 3,
         "content_block": {"type": "tool_use", "id": "toolu_teste_9", "name": "listar_janelas", "input": {}}},
        {"type": "content_block_delta", "index": 3, "delta": {"type": "input_json_delta", "partial_json": "{\"filtro\": "}},
        {"type": "content_block_delta", "index": 3, "delta": {"type": "input_json_delta", "partial_json": "\"edge\"}"}},
        {"type": "content_block_stop", "index": 3},
        {"type": "message_delta", "delta": {"stop_reason": "tool_use", "stop_sequence": None},
         "usage": {"output_tokens": 30}},
        {"type": "message_stop"},
    ]


def _eventos_so_texto() -> list[dict]:
    return [
        _inicio(),
        {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
        {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "Há uma janela do Edge."}},
        {"type": "content_block_stop", "index": 0},
        {"type": "message_delta", "delta": {"stop_reason": "end_turn", "stop_sequence": None},
         "usage": {"output_tokens": 12}},
        {"type": "message_stop"},
    ]


def _evento_de_erro(tipo: str) -> dict:
    return {"type": "error", "error": {"type": tipo, "message": SERVIDOR}}


BLOCOS_ESPERADOS = [
    {"type": "redacted_thinking", "data": "OPACO=="},
    {"type": "thinking", "thinking": "Preciso ver as janelas.", "signature": "ASSINATURA=="},
    {"type": "text", "text": "Vou olhar, senhor."},
    {"type": "tool_use", "id": "toolu_teste_9", "name": "listar_janelas", "input": {"filtro": "edge"}},
]


# --- respostas do servidor de mentira ----------------------------------------------------------
# Toda resposta avisa `connection: close` e fecha: o cliente abre conexão nova a cada pedido e
# nunca reaproveita uma que o servidor já largou.

def _fluxo(eventos: list[dict], *, fim: str = "limpo", pausa_s: float = 0.0):
    """Eventos SSE em `transfer-encoding: chunked`. `fim`: "limpo", "cortado" (sem o pedaço final) ou "rst"."""
    def responder(h) -> None:
        h.send_response(200)
        h.send_header("content-type", "text/event-stream")
        h.send_header("transfer-encoding", "chunked")
        h.send_header("connection", "close")
        h.send_header("request-id", "req_teste")
        h.end_headers()
        for evento in eventos:
            dados = f"event: {evento['type']}\ndata: {json.dumps(evento)}\n\n".encode("utf-8")
            h.wfile.write(f"{len(dados):x}\r\n".encode("ascii") + dados + b"\r\n")
            h.wfile.flush()
            if pausa_s:
                time.sleep(pausa_s)
        if fim == "limpo":
            h.wfile.write(b"0\r\n\r\n")
            h.wfile.flush()
        elif fim == "rst":
            h.connection.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("hh", 1, 0))
    return responder


def _erro(status: int, tipo: str, *, codigo: str | None = None):
    def responder(h) -> None:
        erro: dict = {"type": tipo, "message": SERVIDOR}
        if codigo is not None:
            erro["details"] = {"error_code": codigo}
        dados = json.dumps({"type": "error", "error": erro}).encode("utf-8")
        h.send_response(status)
        h.send_header("content-type", "application/json")
        h.send_header("content-length", str(len(dados)))
        h.send_header("connection", "close")
        h.send_header("request-id", "req_teste_erro")
        h.end_headers()
        h.wfile.write(dados)
    return responder


def _calado(segundos: float):
    def responder(h) -> None:
        time.sleep(segundos)
    return responder


class _ApiDeMentira:
    def __init__(self) -> None:
        self.plano: list = []
        self.pedidos: list[dict] = []
        dono = self

        class Tratador(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *_argumentos) -> None:
                pass

            def _registrar(self) -> None:
                tamanho = int(self.headers.get("content-length") or 0)
                corpo = self.rfile.read(tamanho)
                dono.pedidos.append({"metodo": self.command, "caminho": self.path,
                                     "cabecalhos": {k.lower(): v for k, v in self.headers.items()},
                                     "corpo": json.loads(corpo) if corpo else None})

            def do_POST(self) -> None:
                self._registrar()
                self.close_connection = True
                try:
                    dono.plano.pop(0)(self)
                except OSError:
                    pass                               # o cliente desistiu (parou, prazo): é o esperado

            def do_GET(self) -> None:
                self._registrar()
                self.close_connection = True
                self.send_response(404)
                self.send_header("content-length", "0")
                self.end_headers()

        self._http = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Tratador)
        self._http.daemon_threads = True
        self.porta = self._http.server_address[1]
        self._fio = threading.Thread(target=self._http.serve_forever, daemon=True)
        self._fio.start()

    def fechar(self) -> None:
        self._http.shutdown()
        self._http.server_close()
        self._fio.join(timeout=5)


@unittest.skipUnless(TEM_O_PACOTE, "o pacote anthropic não está instalado neste Python")
class TestAdaptadorComOPacoteDeVerdade(unittest.TestCase):
    def setUp(self) -> None:
        self.api = _ApiDeMentira()
        self.addCleanup(self.api.fechar)
        endereco = patch.object(adaptador, "URL_FIXA", f"http://127.0.0.1:{self.api.porta}")
        endereco.start()
        self.addCleanup(endereco.stop)
        self.cerebros: list[CerebroAnthropic] = []
        self.addCleanup(self._fechar_clientes)

    def _fechar_clientes(self) -> None:
        for cerebro in self.cerebros:
            if cerebro._cliente is not None:
                cerebro._cliente.close()

    def _cerebro(self, prazo_s: float = 5.0) -> CerebroAnthropic:
        cerebro = CerebroAnthropic(CHAVE_FALSA, prazo_s=prazo_s)
        self.cerebros.append(cerebro)
        return cerebro

    def _pensar(self, cerebro, mensagens=None, *, ao_texto=None, parado=None):
        return cerebro.pensar(list(mensagens if mensagens is not None else OI), FERRAMENTAS,
                              ao_texto=ao_texto or (lambda _pedaco: None),
                              parado=parado or threading.Event(), **PARAMS)

    def _erro_de(self, resposta, *, prazo_s: float = 5.0, **argumentos) -> ErroCerebro:
        self.api.plano.append(resposta)
        with self.assertRaises(ErroCerebro) as ctx:
            self._pensar(self._cerebro(prazo_s), **argumentos)
        erro = ctx.exception
        self.assertNotIn(CHAVE_FALSA, repr(erro))
        self.assertNotIn(CHAVE_FALSA, erro.mensagem)
        self.assertNotIn(SERVIDOR, erro.mensagem)
        self.assertIsNone(erro.__cause__)
        self.assertIsNone(erro.__context__)
        return erro

    # ----- o caminho que dá certo -----

    def test_dois_turnos_com_ferramenta(self):
        cerebro = self._cerebro()
        historico = [{"role": "user", "content": [{"type": "text", "text": "<contexto>agora</contexto>"},
                                                   {"type": "text", "text": "quais janelas estão abertas?"}]}]
        self.api.plano.append(_fluxo(_eventos_com_ferramenta()))
        pedacos: list[str] = []
        r1 = self._pensar(cerebro, historico, ao_texto=pedacos.append)

        self.assertEqual(pedacos, ["Vou ", "olhar, senhor."])
        self.assertEqual((r1.texto, r1.motivo_parada, r1.modelo), ("Vou olhar, senhor.", "tool_use", "claude-opus-5-5"))
        self.assertEqual(r1.chamadas, (ChamadaFerramenta("toolu_teste_9", "listar_janelas", {"filtro": "edge"}),))
        self.assertEqual(r1.uso, Uso(120, 30, 4000, 0))
        # Nenhuma chave a mais: estes blocos voltam ao modelo como estão.
        self.assertEqual(r1.blocos, BLOCOS_ESPERADOS)

        pedido = self.api.pedidos[0]
        self.assertEqual((pedido["metodo"], pedido["caminho"]), ("POST", "/v1/messages"))
        esperado = montar_pedido(mensagens=historico, ferramentas=FERRAMENTAS, **PARAMS)
        self.assertEqual(pedido["corpo"], {**esperado, "stream": True})
        # A chave vai num cabeçalho de autenticação, uma vez, e em mais lugar nenhum.
        com_a_chave = [nome for nome, valor in pedido["cabecalhos"].items() if CHAVE_FALSA in valor]
        self.assertEqual(len(com_a_chave), 1)
        self.assertIn(com_a_chave[0], ("authorization", "x-api-key"))
        self.assertNotIn(CHAVE_FALSA, json.dumps(pedido["corpo"]))
        self.assertIn("anthropic-version", pedido["cabecalhos"])

        # Turno 2: o histórico como o laço monta.
        historico.append({"role": "assistant", "content": r1.blocos})
        historico.append({"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": r1.chamadas[0].id,
             "content": "{\"ok\": true, \"janelas\": [\"Edge\"]}", "is_error": False}]})
        self.api.plano.append(_fluxo(_eventos_so_texto()))
        r2 = self._pensar(cerebro, historico)

        self.assertEqual((r2.texto, r2.motivo_parada), ("Há uma janela do Edge.", "end_turn"))
        self.assertEqual(r2.blocos, [{"type": "text", "text": "Há uma janela do Edge."}])
        self.assertEqual(r2.uso, Uso(120, 12, 4000, 0))
        self.assertEqual(self.api.pedidos[1]["corpo"]["messages"], historico)
        self.assertEqual({(p["metodo"], p["caminho"]) for p in self.api.pedidos}, {("POST", "/v1/messages")})

    # ----- erros antes de a resposta começar -----

    def test_erros_de_status(self):
        casos = [
            (_erro(401, "authentication_error"), "autenticacao", False, MSG_AUTENTICACAO),
            (_erro(403, "permission_error"), "autenticacao", False, MSG_AUTENTICACAO),
            (_erro(429, "rate_limit_error"), "limite_uso", False, MSG_LIMITE_USO),
            (_erro(400, "invalid_request_error", codigo="enforced_spend_limit_reached"),
             "limite_gasto", False, MSG_LIMITE_GASTO),
            (_erro(402, "billing_error"), "credito", False, MSG_CREDITO),
            (_erro(400, "invalid_request_error"), "pedido_invalido", False, "A API recusou o pedido (erro 400)."),
            (_erro(404, "not_found_error"), "pedido_invalido", False, "A API recusou o pedido (erro 404)."),
            (_erro(500, "api_error"), "sobrecarga", True, MSG_SOBRECARGA),
            (_erro(529, "overloaded_error"), "sobrecarga", True, MSG_SOBRECARGA),
        ]
        for resposta, tipo, de_novo, mensagem in casos:
            with self.subTest(tipo=tipo, mensagem=mensagem):
                erro = self._erro_de(resposta)
                self.assertEqual((erro.tipo, erro.tentar_de_novo, erro.enviado), (tipo, de_novo, False))
                self.assertEqual(erro.mensagem, mensagem)

    # ----- erros no meio da resposta -----

    def test_erro_dentro_do_fluxo_e_decidido_pelo_tipo(self):
        casos = [
            ("overloaded_error", "sobrecarga", True, MSG_SOBRECARGA),
            ("api_error", "sobrecarga", True, MSG_SOBRECARGA),
            ("rate_limit_error", "limite_uso", False, MSG_LIMITE_USO),
            ("invalid_request_error", "pedido_invalido", False, MSG_ERRO_NO_MEIO),
        ]
        for tipo_da_api, tipo, de_novo, mensagem in casos:
            with self.subTest(tipo_da_api=tipo_da_api):
                eventos = _eventos_com_ferramenta()[:9] + [_evento_de_erro(tipo_da_api)]
                erro = self._erro_de(_fluxo(eventos))
                self.assertEqual((erro.tipo, erro.tentar_de_novo, erro.enviado), (tipo, de_novo, True))
                self.assertEqual(erro.mensagem, mensagem)

    def test_resposta_que_acaba_sem_message_stop_vira_erro_de_rede(self):
        pedacos: list[str] = []
        erro = self._erro_de(_fluxo(_eventos_com_ferramenta()[:9]), ao_texto=pedacos.append)
        self.assertEqual((erro.tipo, erro.tentar_de_novo, erro.enviado), ("rede", True, True))
        self.assertEqual(erro.mensagem, MSG_INTERROMPIDA)
        self.assertEqual(pedacos, ["Vou "])

    def test_resposta_vazia_vira_erro_de_rede(self):
        for eventos in ([], [_inicio()]):
            with self.subTest(eventos=len(eventos)):
                erro = self._erro_de(_fluxo(eventos))
                self.assertEqual((erro.tipo, erro.tentar_de_novo, erro.enviado), ("rede", True, True))
                self.assertEqual(erro.mensagem, MSG_INTERROMPIDA)

    def test_conexao_que_cai_no_meio_vira_erro_de_rede(self):
        for fim in ("cortado", "rst"):
            with self.subTest(fim=fim):
                erro = self._erro_de(_fluxo(_eventos_com_ferramenta()[:9], fim=fim))
                self.assertEqual((erro.tipo, erro.tentar_de_novo, erro.enviado), ("rede", True, True))
                self.assertIn(erro.mensagem, (MSG_REDE, MSG_INTERROMPIDA))

    def test_servidor_que_nao_responde_estoura_o_prazo(self):
        antes = time.monotonic()
        erro = self._erro_de(_calado(2.5), prazo_s=0.5)
        self.assertLess(time.monotonic() - antes, 2.0)
        self.assertEqual((erro.tipo, erro.tentar_de_novo, erro.enviado), ("rede", True, False))
        self.assertEqual(erro.mensagem, MSG_REDE)

    def test_parar_no_meio_da_resposta(self):
        parado = threading.Event()
        pedacos: list[str] = []

        def ao_texto(pedaco: str) -> None:
            pedacos.append(pedaco)
            parado.set()

        erro = self._erro_de(_fluxo(_eventos_com_ferramenta(), pausa_s=0.05), ao_texto=ao_texto, parado=parado)
        self.assertEqual((erro.tipo, erro.tentar_de_novo, erro.enviado), ("parado", False, True))
        self.assertEqual(pedacos, ["Vou "])


if __name__ == "__main__":
    unittest.main()
