"""Servidor HTTP local do Jarvis: só 127.0.0.1, uma lista fechada de rotas, nada de arquivo por caminho de pedido.

Quem fala com ele é a página em `jarvis/web`. Toda resposta, inclusive as de erro que a própria biblioteca gera,
leva `CABECALHOS_SEGUROS`. Texto vindo do modelo ou da máquina só viaja como JSON, nunca como HTML.
"""
from __future__ import annotations

import hmac
import http.server
import json
import socket
import socketserver
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

from jarvis.sessao import Ocupado

CABECALHOS_SEGUROS: dict[str, str] = {
    "Content-Security-Policy": ("default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
                                "img-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"),
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
}
LIMITE_CORPO = 65536

_TIPO_JSON = "application/json; charset=utf-8"
_ESTATICOS = {                      # caminho -> (arquivo em pasta_web, tipo)
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/app.css": ("app.css", "text/css; charset=utf-8"),
}
_ROTAS_API = {                      # caminho -> (método, método do manipulador)
    "/api/estado": ("GET", "_rota_estado"),
    "/api/eventos": ("GET", "_rota_eventos"),
    "/api/hoje": ("GET", "_rota_hoje"),
    "/api/memoria": ("GET", "_rota_memoria"),
    "/api/maestro": ("GET", "_rota_maestro"),
    "/api/mensagem": ("POST", "_rota_mensagem"),
    "/api/confirmar": ("POST", "_rota_confirmar"),
    "/api/parar": ("POST", "_rota_parar"),
    "/api/simulacao": ("POST", "_rota_simulacao"),
    "/api/modo": ("POST", "_rota_modo"),
    "/api/sempre/desfazer": ("POST", "_rota_desfazer"),
}
_CAMPOS = {                         # corpo de cada rota POST: campo -> tipo exato
    "/api/mensagem": {"texto": str},
    "/api/confirmar": {"id": str, "aprovado": bool, "sempre": bool},
    "/api/parar": {},
    "/api/simulacao": {"ligada": bool},
    "/api/modo": {"modo": str},
    "/api/sempre/desfazer": {"ferramenta": str, "alvo": str},
}
_FRASES = {
    400: "pedido inválido",
    401: "acesso negado",
    403: "pedido recusado",
    404: "não encontrado",
    405: "método não aceito",
    408: "tempo esgotado",
    409: "ocupado",
    413: "corpo grande demais",
    414: "endereço grande demais",
    415: "tipo de conteúdo não aceito",
    431: "cabeçalhos grandes demais",
    500: "erro interno",
    501: "método desconhecido",
    505: "versão do protocolo não aceita",
}
_MAX_DIGITOS = 12
_ESPERA_CORPO_S = 1.0       # quanto esperar, antes de fechar, pelo corpo de um pedido que já foi recusado


class _Servidor(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False         # no Windows, SO_REUSEADDR deixa outro processo ocupar a mesma porta
    request_queue_size = 32

    def server_bind(self):
        exclusivo = getattr(socket, "SO_EXCLUSIVEADDRUSE", None)
        if exclusivo is not None:
            self.socket.setsockopt(socket.SOL_SOCKET, exclusivo, 1)
        socketserver.TCPServer.server_bind(self)      # sem getfqdn(): endereço fixo, nada a resolver
        self.server_name, self.server_port = "127.0.0.1", self.server_address[1]

    def handle_error(self, request, client_address):
        """Nada vai para o stderr: cliente que some no meio do pedido não é um problema do Jarvis."""


class _Manipulador(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "Jarvis"
    sys_version = ""
    timeout = 60

    _corpo_ok = False       # o corpo do pedido já foi lido por inteiro (ou não existe)? Senão a conexão fecha.
    _cabecalhos_lidos = False   # os cabeçalhos em `self.headers` são deste pedido (e não do anterior na conexão)?

    # ----- ajustes da biblioteca -----

    def version_string(self):
        return self.server_version

    def log_message(self, format, *args):
        pass

    def parse_request(self):
        self._corpo_ok = False
        self._cabecalhos_lidos = False
        if not super().parse_request():
            return False
        self._cabecalhos_lidos = True
        if self.request_version == "HTTP/0.9":
            self.send_error(400)
            return False
        return True

    def end_headers(self):
        for nome, valor in CABECALHOS_SEGUROS.items():
            self.send_header(nome, valor)
        super().end_headers()

    def send_error(self, code, message=None, explain=None):
        """Substitui a página HTML da biblioteca: JSON curto, cabeçalhos seguros e conexão fechada."""
        if self.request_version == "HTTP/0.9":         # linha de pedido quebrada: a biblioteca ainda não sabe a versão
            self.request_version = "HTTP/1.1"
        self.close_connection = True
        self._enviar_json(code, {"erro": _FRASES.get(code, "pedido inválido")})

    # ----- respostas -----

    def _enviar(self, codigo: int, corpo: bytes, tipo: str) -> None:
        corpo_por_ler = not self._corpo_ok
        if corpo_por_ler:
            self.close_connection = True                # o que sobrou no soquete não pode virar o próximo pedido
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        if self.close_connection:
            self.send_header("Connection", "close")
        self.end_headers()
        if getattr(self, "command", None) != "HEAD":
            self.wfile.write(corpo)
        if corpo_por_ler:
            self._descartar_corpo()

    def _descartar_corpo(self) -> None:
        """Depois de responder a um pedido recusado, lê e joga fora o corpo que ele declarou.

        O cliente manda o cabeçalho e o corpo em envios separados. Se o servidor fechar antes de o
        corpo chegar, o corpo bate num soquete fechado, o Windows derruba a conexão e o cliente
        perde a resposta que já tinha recebido (WinError 10053). Por isso a conexão só fecha depois
        de o corpo declarado chegar, com dois limites: o tamanho máximo de um corpo e `_ESPERA_CORPO_S`.
        Nada do que é lido aqui é interpretado.
        """
        if not self._cabecalhos_lidos:
            return
        tamanhos = self.headers.get_all("Content-Length", [])
        if self.headers.get_all("Transfer-Encoding") or len(tamanhos) != 1:
            return
        texto = tamanhos[0].strip()
        if not (texto.isascii() and texto.isdigit()) or len(texto) > _MAX_DIGITOS:
            return
        tamanho = int(texto)
        if not 0 < tamanho <= LIMITE_CORPO:
            return
        try:
            self.connection.settimeout(_ESPERA_CORPO_S)
            self.rfile.read(tamanho)
        except OSError:
            pass                                        # não chegou a tempo, ou o cliente já foi embora

    def _enviar_json(self, codigo: int, objeto) -> None:
        self._enviar(codigo, json.dumps(objeto, ensure_ascii=False).encode("utf-8"), _TIPO_JSON)

    def _erro(self, codigo: int) -> None:
        self._enviar_json(codigo, {"erro": _FRASES[codigo]})

    # ----- cabeçalhos -----

    def _um(self, nome: str) -> str | None:
        """O valor do cabeçalho, ou None se faltar ou vier repetido (repetido é ambíguo, logo recusado)."""
        valores = self.headers.get_all(nome, [])
        return valores[0] if len(valores) == 1 else None

    def _host_ok(self) -> bool:
        return self._um("Host") == f"127.0.0.1:{self.server.server_address[1]}"

    def _token_ok(self) -> bool:
        dado = self._um("X-Jarvis-Token")
        if dado is None:
            return False
        try:
            return hmac.compare_digest(dado.encode("latin-1"), self.server.token_bytes)
        except UnicodeEncodeError:
            return False

    def _origem_ok(self, obrigatoria: bool) -> bool:
        valores = self.headers.get_all("Origin", [])
        if not valores:
            return not obrigatoria
        return valores == [f"http://127.0.0.1:{self.server.server_address[1]}"]

    def _sec_fetch_ok(self) -> bool:
        valores = self.headers.get_all("Sec-Fetch-Site", [])
        return not valores or valores == ["same-origin"]

    def _pedido_sem_corpo(self) -> bool:
        return not self.headers.get_all("Transfer-Encoding") and all(
            v.strip() == "0" for v in self.headers.get_all("Content-Length", []))

    # ----- métodos -----

    def do_GET(self):
        self._atender_sem_vazar("GET")

    def do_POST(self):
        self._atender_sem_vazar("POST")

    def do_OPTIONS(self):
        self._erro(405)

    do_PUT = do_DELETE = do_PATCH = do_HEAD = do_OPTIONS

    # ----- despacho -----

    def _atender_sem_vazar(self, metodo: str) -> None:
        """Erro inesperado fora das rotas também vira 500 em JSON, sem o motivo e sem nada no stderr."""
        try:
            self._atender(metodo)
        except Exception:
            self.close_connection = True
            try:
                self._erro(500)
            except Exception:
                pass

    def _atender(self, metodo: str) -> None:
        if metodo == "GET":
            self._corpo_ok = self._pedido_sem_corpo()
        if not self._host_ok():
            return self._erro(403)
        caminho, _, consulta = self.path.partition("?")
        estatico = _ESTATICOS.get(caminho)
        rota = _ROTAS_API.get(caminho)
        if estatico is None and rota is None:
            return self._erro(404)
        if estatico is not None:
            if metodo != "GET":
                return self._erro(405)
            return self._enviar(200, self.server.estaticos[caminho], estatico[1])
        metodo_rota, nome = rota
        if metodo != metodo_rota:
            return self._erro(405)
        if not self._token_ok():
            return self._erro(401)
        if not self._origem_ok(obrigatoria=metodo == "POST") or not self._sec_fetch_ok():
            return self._erro(403)
        corpo = None
        if metodo == "POST":
            corpo = self._ler_corpo(_CAMPOS[caminho])
            if corpo is None:
                return
        try:
            codigo, objeto = getattr(self, nome)(consulta, corpo)
            dados = json.dumps(objeto, ensure_ascii=False).encode("utf-8")
        except Exception:                               # o motivo real não sai daqui: pode trazer segredo
            return self._erro(500)
        self._enviar(codigo, dados, _TIPO_JSON)

    def _ler_corpo(self, campos: dict) -> dict | None:
        """Lê e confere o corpo do POST. Se recusar, já respondeu e devolve None."""
        tipo = self._um("Content-Type")
        if tipo is None or tipo.split(";")[0].strip().lower() != "application/json":
            self._erro(415)
            return None
        tamanhos = self.headers.get_all("Content-Length", [])
        if self.headers.get_all("Transfer-Encoding") or len(tamanhos) != 1:
            self._erro(400)
            return None
        texto = tamanhos[0].strip()
        if not (texto.isascii() and texto.isdigit()):
            self._erro(400)
            return None
        if len(texto) > _MAX_DIGITOS or int(texto) > LIMITE_CORPO:
            self._erro(413)
            return None
        tamanho = int(texto)
        bruto = self.rfile.read(tamanho)
        if len(bruto) != tamanho:                       # o cliente fechou antes de mandar tudo
            self.close_connection = True
            return None
        self._corpo_ok = True
        try:
            corpo = json.loads(bruto.decode("utf-8"))
        except (UnicodeDecodeError, ValueError, RecursionError):
            self._erro(400)
            return None
        if (not isinstance(corpo, dict) or set(corpo) != set(campos)
                or any(type(corpo[c]) is not t for c, t in campos.items())):
            self._erro(400)
            return None
        return corpo

    # ----- rotas -----

    def _rota_estado(self, consulta, corpo):
        return 200, self.server.sessao.estado()

    def _rota_eventos(self, consulta, corpo):
        valores = parse_qs(consulta, keep_blank_values=True).get("depois", [])
        if len(valores) != 1 or not (valores[0].isascii() and valores[0].isdigit()) or len(valores[0]) > 15:
            return 400, {"erro": "depois inválido"}
        return 200, self.server.sessao.eventos(int(valores[0]), self.server.espera_eventos_s)

    def _rota_hoje(self, consulta, corpo):
        return 200, self.server.sessao.hoje()

    def _rota_memoria(self, consulta, corpo):
        return 200, self.server.sessao.memoria_visao()

    def _rota_maestro(self, consulta, corpo):
        return 200, self.server.sessao.maestro_visao()

    def _rota_mensagem(self, consulta, corpo):
        try:
            return 200, {"tarefa_id": self.server.sessao.enviar(corpo["texto"])}
        except Ocupado:
            return 409, {"erro": "ocupado"}
        except ValueError:
            return 400, {"erro": "mensagem inválida"}

    def _rota_confirmar(self, consulta, corpo):
        return 200, {"ok": bool(self.server.sessao.confirmar(corpo["id"], corpo["aprovado"], corpo["sempre"]))}

    def _rota_parar(self, consulta, corpo):
        return 200, self.server.sessao.parar()

    def _rota_simulacao(self, consulta, corpo):
        self.server.sessao.definir_simulacao(corpo["ligada"])
        return 200, {"ok": True}

    def _rota_modo(self, consulta, corpo):
        try:
            self.server.sessao.definir_modo(corpo["modo"])
        except ValueError:
            return 400, {"erro": "modo inválido"}
        return 200, {"ok": True}

    def _rota_desfazer(self, consulta, corpo):
        return 200, {"ok": bool(self.server.sessao.desfazer_sempre(corpo["ferramenta"], corpo["alvo"]))}


def criar_servidor(sessao, *, token: str, pasta_web: Path, porta: int = 0,
                   espera_eventos_s: float = 25.0) -> http.server.ThreadingHTTPServer:
    """Cria o servidor já ligado a 127.0.0.1 (a porta real está em `server_address[1]`); quem chama roda
    `serve_forever()`. Os três arquivos estáticos são lidos agora: nenhum pedido vira caminho de arquivo."""
    if not isinstance(token, str) or not token:
        raise ValueError("O servidor precisa de um código de acesso.")
    pasta_web = Path(pasta_web)
    estaticos = {caminho: (pasta_web / arquivo).read_bytes() for caminho, (arquivo, _) in _ESTATICOS.items()}
    servidor = _Servidor(("127.0.0.1", porta), _Manipulador)
    servidor.sessao = sessao
    servidor.token_bytes = token.encode("utf-8")
    servidor.estaticos = estaticos
    servidor.espera_eventos_s = espera_eventos_s
    return servidor
