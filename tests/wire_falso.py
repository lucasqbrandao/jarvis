"""Wire de mentira: um servidor HTTP simples em 127.0.0.1, porta sorteada, que imita o Maestri.

Fala HTTP sem TLS de propósito: a conexão é uma peça trocável da ponte (o desenho, seção 14), e a
chave do servidor se testa à parte, em `test_maestro_tls.py`. Nada aqui toca a porta do Maestri
de verdade. Toda resposta avisa `connection: close` e fecha, como a ponte espera.

As formas das respostas seguem `jarvis/maestro/leitura.py`. O que já foi medido ao vivo (Maestri 0.31.3,
22/11/2026) está dito no lugar: a marca volta na própria fala e em MAIÚSCULAS, o retrato não tem
`correlations`, e o `PUT` do chat devolve o retrato. Este servidor não pode ser mais bonzinho nem mais
exigente que o Maestri de verdade: um teste verde aqui tem de valer lá.
"""
from __future__ import annotations

import http.client
import http.server
import json
import re
import secrets
import threading
import time

WORKSPACE_PADRAO = "ws-empresa-01"
# Lido no código do Maestri 0.31.3 (readPromptRequest): marca que não tem forma de UUID invalida o corpo.
_UUID = re.compile(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}")


class _Servidor(http.server.ThreadingHTTPServer):
    # Linhas de pedido não-daemon: `server_close` espera cada uma terminar, e nenhuma fica viva
    # depois de `fechar()`.
    daemon_threads = False
    block_on_close = True


class WireDeMentira:
    def __init__(self) -> None:
        self.pedidos: list[dict] = []
        self.token = secrets.token_hex(32)
        self.papel = "owner"
        self.protocolo = 1
        self.capacidades: list[str] = ["terminalChat"]
        self.terminais: dict[str, dict] = {}
        self.conversas: dict[str, dict] = {}
        self.atrasos: dict[str, float] = {}
        self.recusas: dict[str, tuple[int, str, str]] = {}
        self.codigo_de_pareamento = "481516"
        self.aparelho_id = "dev-jarvis-01"
        # Além do que o brief pede: os workspaces (id -> nome), em que workspace fica cada
        # terminal, e respostas cruas (trecho do caminho -> bytes devolvidos com status 200).
        self.workspaces: dict[str, str] = {WORKSPACE_PADRAO: "Empresa"}
        self.onde: dict[str, str] = {}
        self.cruas: dict[str, bytes] = {}
        self._trava = threading.Lock()
        self._contador = 0
        self._fechado = False
        dono = self

        class Tratador(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *_argumentos) -> None:
                pass

            def handle(self) -> None:
                threading.current_thread().name = "teste-wire-pedido"
                try:
                    super().handle()
                except OSError:
                    pass  # o cliente desistiu (prazo): é o esperado

            def _atender(self) -> None:
                self.close_connection = True
                tamanho = int(self.headers.get("content-length") or 0)
                bruto = self.rfile.read(tamanho) if tamanho else b""
                try:
                    corpo = json.loads(bruto) if bruto else None
                except ValueError:
                    corpo = bruto
                with dono._trava:
                    dono.pedidos.append({
                        "metodo": self.command,
                        "caminho": self.path,
                        "cabecalhos": {k.lower(): v for k, v in self.headers.items()},
                        "corpo": corpo,
                    })
                for trecho, segundos in list(dono.atrasos.items()):
                    if trecho in self.path:
                        time.sleep(segundos)
                status, resposta = dono._responder(self.command, self.path,
                                                   self.headers.get("authorization"), corpo)
                self.send_response(status)
                if resposta is not None:
                    self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(resposta or b"")))
                self.send_header("connection", "close")
                self.end_headers()
                if resposta:
                    self.wfile.write(resposta)
                self.wfile.flush()

            do_GET = do_POST = do_PUT = do_DELETE = _atender

        self._http = _Servidor(("127.0.0.1", 0), Tratador)
        self.porta = self._http.server_address[1]
        self._fio = threading.Thread(target=self._http.serve_forever, kwargs={"poll_interval": 0.05},
                                     name="teste-wire", daemon=True)
        self._fio.start()

    # ----- preparo do cenário -----

    def adicionar_terminal(self, terminal_id: str, *, nome: str = "Maestro", chat: bool = True,
                           maestro: bool = True, workspace: str = WORKSPACE_PADRAO,
                           tela: str = "linha da tela") -> None:
        cartao = {
            "id": terminal_id, "name": nome, "floorName": "Andar 1", "agentType": "claude",
            "isManager": maestro, "isRunning": True, "status": "idle", "preview": [tela],
        }
        if chat:
            cartao["chatPreview"] = {"entries": [{"text": tela}], "isWorking": False}
        self.terminais[terminal_id] = cartao
        self.onde[terminal_id] = workspace
        self.conversas[terminal_id] = {"enabled": chat, "status": "idle", "entries": []}

    def responder(self, terminal_id: str, texto: str, tipo: str = "final") -> None:
        with self._trava:
            conversa = self.conversas[terminal_id]
            conversa["entries"].append({"id": self._novo_id(), "role": "agent", "kind": tipo,
                                        "text": texto})
            if tipo == "final":
                conversa["status"] = "idle"

    def conectar(self, tempo: float) -> http.client.HTTPConnection:
        return http.client.HTTPConnection("127.0.0.1", self.porta, timeout=tempo)

    def fechar(self) -> None:
        if self._fechado:
            return
        self._fechado = True
        self._http.shutdown()
        self._http.server_close()  # espera os pedidos em andamento terminarem
        self._fio.join(timeout=5)

    # ----- por dentro -----

    def _novo_id(self) -> str:
        self._contador += 1
        return f"entrada-{self._contador}"

    @staticmethod
    def _json(dados) -> bytes:
        return json.dumps(dados).encode("utf-8")

    def _erro(self, status: int, codigo: str, mensagem: str) -> tuple[int, bytes]:
        return status, self._json({"error": {"code": codigo, "message": mensagem}})

    def _responder(self, metodo: str, caminho: str, autorizacao: str | None,
                   corpo) -> tuple[int, bytes | None]:
        for trecho, (status, codigo, mensagem) in list(self.recusas.items()):
            if trecho in caminho:
                return self._erro(status, codigo, mensagem)
        for trecho, bruto in list(self.cruas.items()):
            if trecho in caminho:
                return 200, bruto
        if caminho == "/pair" and metodo == "POST":
            return self._parear(corpo)
        if metodo == "GET" and caminho == "/api/info":
            # Público, como no Maestri (desenho §4, medido): sem credencial válida, só falta o papel.
            dados = {"protocolVersion": self.protocolo, "capabilities": list(self.capacidades),
                     "name": "PC-DE-TESTE"}
            if autorizacao == "Bearer " + self.token:
                dados["role"] = self.papel
            return 200, self._json(dados)
        if autorizacao != "Bearer " + self.token:
            return self._erro(401, "unauthorized", "Missing or invalid token")
        partes = caminho.split("/")[1:]
        with self._trava:
            if metodo == "GET" and caminho == "/api/workspaces":
                return 200, self._json({"workspaces": [{"id": i, "name": n}
                                                       for i, n in self.workspaces.items()]})
            if metodo == "GET" and len(partes) == 4 and partes[:2] == ["api", "workspaces"] \
                    and partes[3] == "feed" and partes[2] in self.workspaces:
                ws = partes[2]
                itens = [{"kind": "terminal", "terminal": cartao}
                         for tid, cartao in self.terminais.items() if self.onde.get(tid) == ws]
                return 200, self._json({"workspace": {"id": ws, "name": self.workspaces[ws]},
                                        "items": itens})
            if len(partes) == 4 and partes[:2] == ["api", "terminals"]:
                return self._terminal(metodo, partes[2], partes[3], corpo)
            if metodo == "DELETE" and len(partes) == 3 and partes[:2] == ["api", "devices"]:
                return 204, None
        return self._erro(404, "notFound", "Not found")

    def _terminal(self, metodo: str, terminal_id: str, acao: str, corpo) -> tuple[int, bytes | None]:
        conversa = self.conversas.get(terminal_id)
        if conversa is None:
            return self._erro(404, "terminalNotFound", "Terminal not found")
        if acao == "chat" and metodo == "GET":
            return 200, self._json(conversa)
        if acao == "chat" and metodo == "PUT":
            if not isinstance(corpo, dict) or not isinstance(corpo.get("enabled"), bool):
                return self._erro(400, "badRequest", "Bad request")
            conversa["enabled"] = corpo["enabled"]
            cartao = self.terminais[terminal_id]
            if corpo["enabled"]:
                cartao.setdefault("chatPreview", {"entries": [], "isWorking": False})
            else:
                cartao.pop("chatPreview", None)
            return 200, self._json(conversa)  # medido ao vivo: o PUT devolve o retrato
        if acao == "prompt" and metodo == "POST":
            if not isinstance(corpo, dict) or not isinstance(corpo.get("text"), str):
                return self._erro(400, "badRequest", "Bad request")
            marca = corpo.get("clientMessageId")
            if marca is not None and not (isinstance(marca, str) and _UUID.fullmatch(marca)):
                return self._erro(400, "badRequest", "Bad request")
            if conversa["enabled"]:
                fala = {"id": self._novo_id(), "role": "user", "kind": "message", "text": corpo["text"]}
                if marca is not None:
                    # Medido ao vivo: o Jarvis mandou a marca em minúsculas e ela voltou na própria fala,
                    # em MAIÚSCULAS. (No Maestri ela some da fala quando a janela de correlação passa.)
                    fala["clientMessageId"] = marca.upper()
                conversa["entries"].append(fala)
                conversa["status"] = "working"
            return 200, self._json({"ok": True})
        return self._erro(404, "notFound", "Not found")

    def _parear(self, corpo) -> tuple[int, bytes]:
        if not isinstance(corpo, dict) or corpo.get("code") != self.codigo_de_pareamento:
            return self._erro(401, "invalidCode", "Invalid pairing code")
        return 200, self._json({"token": self.token, "deviceId": self.aparelho_id,
                                "deviceName": corpo.get("deviceName"),
                                "protocolVersion": self.protocolo, "role": self.papel})
