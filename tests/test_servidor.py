"""Testes do servidor HTTP (Task 14): sobe o servidor numa porta livre com uma sessão de mentira."""

import contextlib
import http.client
import io
import json
import socket
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from jarvis import servidor
from jarvis.servidor import CABECALHOS_SEGUROS, LIMITE_CORPO, criar_servidor
from jarvis.sessao import Ocupado

TOKEN = "tok-" + "AbCdEfGhIjKlMnOpQrStUvWx0123456789"
HTML = "<!doctype html><title>Jarvis</title>"
JS = "console.log('jarvis');"
CSS = "body{margin:0}"


class SessaoFalsa:
    """Anota as chamadas; `erros` diz qual método levanta qual exceção; `retornos` o que cada um devolve."""

    def __init__(self):
        self.chamadas = []
        self.erros = {}
        self.retornos = {
            "enviar": "t1",
            "eventos": {"eventos": [], "seq": 0},
            "confirmar": True,
            "parar": {"parado": True, "reinicio_cancelado": False},
            "estado": {"modo": "supervisionado"},
            "desfazer_sempre": True,
            "hoje": {"agenda": []},
            "memoria_visao": {"fatos": []},
            "maestro_visao": {"configurado": False, "estado": "sem_contato",
                              "detalhe": "O Maestro não está preparado neste Jarvis.", "falas": []},
        }
        self.em_espera = threading.Event()
        self.liberar = threading.Event()
        self.espera_eventos = False

    def _chamar(self, nome, *args):
        self.chamadas.append((nome, *args))
        if nome in self.erros:
            raise self.erros[nome]
        return self.retornos.get(nome)

    def enviar(self, texto):
        return self._chamar("enviar", texto)

    def eventos(self, depois, espera_s):
        if self.espera_eventos:
            self.em_espera.set()
            self.liberar.wait(2.0)
        return self._chamar("eventos", depois, espera_s)

    def confirmar(self, pedido_id, aprovado, sempre):
        return self._chamar("confirmar", pedido_id, aprovado, sempre)

    def parar(self):
        return self._chamar("parar")

    def estado(self):
        return self._chamar("estado")

    def definir_simulacao(self, ligada):
        return self._chamar("definir_simulacao", ligada)

    def definir_modo(self, modo):
        return self._chamar("definir_modo", modo)

    def desfazer_sempre(self, ferramenta, alvo):
        return self._chamar("desfazer_sempre", ferramenta, alvo)

    def hoje(self):
        return self._chamar("hoje")

    def memoria_visao(self):
        return self._chamar("memoria_visao")

    def maestro_visao(self):
        return self._chamar("maestro_visao")


class BaseServidor(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        web = Path(self._tmp.name)
        (web / "index.html").write_text(HTML, encoding="utf-8")
        (web / "app.js").write_text(JS, encoding="utf-8")
        (web / "app.css").write_text(CSS, encoding="utf-8")
        self.sessao = SessaoFalsa()
        self.servidor = criar_servidor(self.sessao, token=TOKEN, pasta_web=web, porta=0, espera_eventos_s=0.2)
        self.porta = self.servidor.server_address[1]
        self.fio = threading.Thread(target=self.servidor.serve_forever, kwargs={"poll_interval": 0.05},
                                    daemon=True)
        self.fio.start()
        self.addCleanup(self._desligar)

    def _desligar(self):
        self.servidor.shutdown()
        self.servidor.server_close()
        self.fio.join(5)

    # ----- ajudantes -----

    def H(self, post=False, **extra):
        cab = {"Host": f"127.0.0.1:{self.porta}", "X-Jarvis-Token": TOKEN}
        if post:
            cab["Origin"] = f"http://127.0.0.1:{self.porta}"
            cab["Content-Type"] = "application/json"
        cab.update(extra)
        return {k: v for k, v in cab.items() if v is not None}

    def pedir(self, metodo, caminho, cabecalhos=None, corpo=None):
        """Um pedido por `http.client`; devolve (status, cabeçalhos, corpo em bytes)."""
        conexao = http.client.HTTPConnection("127.0.0.1", self.porta, timeout=10)
        try:
            conexao.request(metodo, caminho, body=corpo, headers=cabecalhos or {})
            resposta = conexao.getresponse()
            dados = resposta.read()
            return resposta.status, resposta, dados
        finally:
            conexao.close()

    def get(self, caminho, **extra):
        return self.pedir("GET", caminho, self.H(**extra))

    def post(self, caminho, objeto, **extra):
        corpo = objeto if isinstance(objeto, bytes) else json.dumps(objeto).encode("utf-8")
        return self.pedir("POST", caminho, self.H(post=True, **extra), corpo)

    def cru(self, dados: bytes, ler_ate_fechar=True):
        """Fala por soquete cru; devolve tudo o que o servidor mandou até fechar a conexão."""
        with socket.create_connection(("127.0.0.1", self.porta), timeout=5) as s:
            s.sendall(dados)
            partes = []
            try:
                while True:
                    parte = s.recv(65536)
                    if not parte:
                        break
                    partes.append(parte)
                    if not ler_ate_fechar:
                        break
            except (TimeoutError, ConnectionResetError):
                pass
            return b"".join(partes)

    def checar_cabecalhos(self, resposta, contexto=""):
        for nome, valor in CABECALHOS_SEGUROS.items():
            self.assertEqual(resposta.getheader(nome), valor, f"{nome} {contexto}")
        for nome, _ in resposta.getheaders():
            self.assertFalse(nome.lower().startswith("access-control-"), f"{nome} {contexto}")
        self.assertNotIn("Python", resposta.getheader("Server") or "", contexto)

    def json_de(self, dados):
        return json.loads(dados.decode("utf-8"))


class TestServidorBasico(BaseServidor):
    def test_so_escuta_em_127_0_0_1(self):
        self.assertEqual(self.servidor.server_address[0], "127.0.0.1")

    def test_constantes(self):
        self.assertEqual(LIMITE_CORPO, 65536)
        self.assertEqual(CABECALHOS_SEGUROS["X-Frame-Options"], "DENY")
        self.assertEqual(
            CABECALHOS_SEGUROS["Content-Security-Policy"],
            "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; "
            "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        self.assertEqual(len(CABECALHOS_SEGUROS), 7)

    def test_estaticos(self):
        casos = [("/", "text/html; charset=utf-8", HTML), ("/app.js", "text/javascript; charset=utf-8", JS),
                 ("/app.css", "text/css; charset=utf-8", CSS)]
        for caminho, tipo, texto in casos:
            with self.subTest(caminho=caminho):
                status, resposta, dados = self.pedir("GET", caminho, {})   # sem token e sem Origin
                self.assertEqual(status, 200)
                self.assertEqual(resposta.getheader("Content-Type"), tipo)
                self.assertEqual(dados.decode("utf-8"), texto)
        self.assertEqual(self.sessao.chamadas, [])

    def test_cabecalhos_em_toda_resposta(self):
        self.sessao.erros["enviar"] = Ocupado("ocupado")
        pedidos = {
            200: lambda: self.get("/api/estado"),
            400: lambda: self.post("/api/mensagem", {}),
            401: lambda: self.pedir("GET", "/api/estado", {}),
            403: lambda: self.get("/api/estado", Host="evil.example"),
            404: lambda: self.get("/x"),
            405: lambda: self.pedir("PUT", "/", self.H()),
            409: lambda: self.post("/api/mensagem", {"texto": "oi"}),
            413: lambda: self.pedir("POST", "/api/mensagem", self.H(post=True, **{"Content-Length": "65537"})),
            415: lambda: self.post("/api/mensagem", {"texto": "oi"}, **{"Content-Type": "text/plain"}),
        }
        for esperado, fazer in pedidos.items():
            with self.subTest(status=esperado):
                status, resposta, _ = fazer()
                self.assertEqual(status, esperado)
                self.checar_cabecalhos(resposta, f"em {esperado}")

    def test_metodo_estranho_e_linha_quebrada(self):
        host = f"Host: 127.0.0.1:{self.porta}\r\n".encode()
        pedidos = [b"TRACE / HTTP/1.1\r\n" + host + b"\r\n", b"FOO / HTTP/1.1\r\n" + host + b"\r\n",
                   b"ISTO-NAO-E-UM-PEDIDO\r\n\r\n", b"GET /\r\n\r\n", b"GET / HTTP/9.9\r\n" + host + b"\r\n"]
        for bruto in pedidos:
            with self.subTest(pedido=bruto[:20]):
                resposta = self.cru(bruto)
                cabeca, _, corpo = resposta.partition(b"\r\n\r\n")
                self.assertTrue(cabeca.startswith(b"HTTP/1.1 "), resposta)
                linhas = cabeca.decode("latin-1").split("\r\n")[1:]
                presentes = {}
                for linha in linhas:
                    nome, _, valor = linha.partition(":")
                    presentes[nome.strip().lower()] = valor.strip()
                for nome, valor in CABECALHOS_SEGUROS.items():
                    self.assertEqual(presentes.get(nome.lower()), valor, nome)
                self.assertEqual(presentes.get("content-type"), "application/json; charset=utf-8")
                self.assertNotIn("Python", presentes.get("server", ""))
                self.assertIn("erro", json.loads(corpo.decode("utf-8")))
                self.assertNotIn(b"<html", corpo.lower())
        self.assertEqual(self.sessao.chamadas, [])

    def test_sem_host_e_403(self):
        resposta = self.cru(b"GET / HTTP/1.1\r\nConnection: close\r\n\r\n")
        self.assertTrue(resposta.startswith(b"HTTP/1.1 403 "), resposta)

    def test_host_repetido_e_403(self):
        host = f"Host: 127.0.0.1:{self.porta}\r\n".encode()
        resposta = self.cru(b"GET / HTTP/1.1\r\n" + host + host + b"Connection: close\r\n\r\n")
        self.assertTrue(resposta.startswith(b"HTTP/1.1 403 "), resposta)


class TestServidorAcesso(BaseServidor):
    def test_api_sem_token(self):
        status, _, _ = self.pedir("GET", "/api/estado", self.H(**{"X-Jarvis-Token": None}))
        self.assertEqual(status, 401)
        self.assertEqual(self.sessao.chamadas, [])

    def test_api_token_errado(self):
        for errado in (TOKEN + "x", TOKEN[:-1], "outro", ""):
            with self.subTest(token=errado):
                status, _, _ = self.get("/api/estado", **{"X-Jarvis-Token": errado})
                self.assertEqual(status, 401)
        self.assertEqual(self.sessao.chamadas, [])

    def test_token_na_url_nao_vale(self):
        status, _, _ = self.pedir("GET", f"/api/estado?token={TOKEN}", self.H(**{"X-Jarvis-Token": None}))
        self.assertEqual(status, 401)
        self.assertEqual(self.sessao.chamadas, [])

    def test_token_repetido_nao_vale(self):
        host = f"Host: 127.0.0.1:{self.porta}\r\n".encode()
        tok = f"X-Jarvis-Token: {TOKEN}\r\n".encode()
        resposta = self.cru(b"GET /api/estado HTTP/1.1\r\n" + host + tok + tok + b"Connection: close\r\n\r\n")
        self.assertTrue(resposta.startswith(b"HTTP/1.1 401 "), resposta)
        self.assertEqual(self.sessao.chamadas, [])

    def test_host_errado(self):
        hosts = ["evil.example", f"localhost:{self.porta}", "127.0.0.1:1", "127.0.0.1", f"[::1]:{self.porta}"]
        for host in hosts:
            for caminho in ("/", "/app.js", "/app.css", "/api/estado", "/x"):
                with self.subTest(host=host, caminho=caminho):
                    status, resposta, _ = self.get(caminho, Host=host)
                    self.assertEqual(status, 403)
                    self.checar_cabecalhos(resposta)
        self.assertEqual(self.sessao.chamadas, [])

    def test_origem_errada(self):
        for origem in ("http://evil.example", "null", f"http://localhost:{self.porta}",
                       f"https://127.0.0.1:{self.porta}", f"http://127.0.0.1:{self.porta}/", ""):
            with self.subTest(origem=origem):
                status, _, _ = self.get("/api/estado", Origin=origem)
                self.assertEqual(status, 403)
                status, _, _ = self.post("/api/parar", {}, Origin=origem)
                self.assertEqual(status, 403)
        self.assertEqual(self.sessao.chamadas, [])

    def test_origem_certa_passa_no_get(self):
        status, _, _ = self.get("/api/estado", Origin=f"http://127.0.0.1:{self.porta}")
        self.assertEqual(status, 200)

    def test_post_sem_origem(self):
        status, _, _ = self.post("/api/parar", {}, Origin=None)
        self.assertEqual(status, 403)
        self.assertEqual(self.sessao.chamadas, [])

    def test_sec_fetch_site_de_fora(self):
        for valor in ("cross-site", "same-site", "none"):
            with self.subTest(valor=valor):
                status, _, _ = self.get("/api/estado", **{"Sec-Fetch-Site": valor})
                self.assertEqual(status, 403)
                status, _, _ = self.post("/api/parar", {}, **{"Sec-Fetch-Site": valor})
                self.assertEqual(status, 403)
        self.assertEqual(self.sessao.chamadas, [])
        status, _, _ = self.get("/api/estado", **{"Sec-Fetch-Site": "same-origin"})
        self.assertEqual(status, 200)
        status, _, _ = self.post("/api/parar", {}, **{"Sec-Fetch-Site": "same-origin"})
        self.assertEqual(status, 200)

    def test_ordem_host_antes_de_token(self):
        # Host errado vence token errado; caminho desconhecido vence token ausente.
        status, _, _ = self.get("/api/estado", Host="evil.example", **{"X-Jarvis-Token": "errado"})
        self.assertEqual(status, 403)
        status, _, _ = self.pedir("GET", "/api/x", self.H(**{"X-Jarvis-Token": None}))
        self.assertEqual(status, 404)

    def test_comparacao_do_token_em_tempo_constante(self):
        texto = Path(servidor.__file__).read_text(encoding="utf-8")
        self.assertIn("hmac.compare_digest", texto)

    def test_token_vazio_e_recusado_na_criacao(self):
        with tempfile.TemporaryDirectory() as pasta:
            for nome in ("index.html", "app.js", "app.css"):
                (Path(pasta) / nome).write_text("x", encoding="utf-8")
            with self.assertRaises(ValueError):
                criar_servidor(self.sessao, token="", pasta_web=Path(pasta))


class TestServidorCorpo(BaseServidor):
    def test_post_sem_json(self):
        for tipo in ("text/plain", "application/x-www-form-urlencoded", "multipart/form-data", "application/jsonx",
                     None):
            with self.subTest(tipo=tipo):
                status, _, _ = self.post("/api/mensagem", {"texto": "oi"}, **{"Content-Type": tipo})
                self.assertEqual(status, 415)
        self.assertEqual(self.sessao.chamadas, [])

    def test_json_com_charset_e_aceito(self):
        status, _, _ = self.post("/api/parar", {}, **{"Content-Type": "application/json; charset=utf-8"})
        self.assertEqual(status, 200)

    def test_corpo_grande(self):
        status, resposta, _ = self.pedir("POST", "/api/mensagem",
                                         self.H(post=True, **{"Content-Length": str(LIMITE_CORPO + 1)}))
        self.assertEqual(status, 413)
        self.assertEqual(resposta.getheader("Connection"), "close")
        self.assertEqual(self.sessao.chamadas, [])

    def test_corpo_no_limite_chega_ao_json(self):
        status, _, dados = self.post("/api/mensagem", b" " * LIMITE_CORPO)
        self.assertEqual(status, 400)
        self.assertIn("erro", self.json_de(dados))

    def test_erro_antes_do_corpo_fecha_a_conexao(self):
        embutido = (f"GET /api/estado HTTP/1.1\r\nHost: 127.0.0.1:{self.porta}\r\n"
                    f"X-Jarvis-Token: {TOKEN}\r\n\r\n").encode()
        corpo = embutido + b" " * (1000 - len(embutido))
        pedido = (f"POST /api/mensagem HTTP/1.1\r\nHost: 127.0.0.1:{self.porta}\r\n"
                  f"Origin: http://127.0.0.1:{self.porta}\r\nContent-Type: application/json\r\n"
                  f"Content-Length: {len(corpo)}\r\n\r\n").encode() + corpo
        resposta = self.cru(pedido)
        cabeca = resposta.partition(b"\r\n\r\n")[0].decode("latin-1")
        self.assertTrue(cabeca.startswith("HTTP/1.1 401 "), resposta)
        self.assertIn("connection: close", cabeca.lower())
        self.assertEqual(resposta.count(b"HTTP/1.1 "), 1, "o corpo do pedido virou um segundo pedido")
        self.assertEqual(self.sessao.chamadas, [])

    def test_erro_antes_do_corpo_pela_mesma_conexao(self):
        conexao = http.client.HTTPConnection("127.0.0.1", self.porta, timeout=5)
        self.addCleanup(conexao.close)
        corpo = b"x" * 1000
        conexao.request("POST", "/api/mensagem", body=corpo, headers=self.H(post=True, **{"X-Jarvis-Token": "errado"}))
        resposta = conexao.getresponse()
        resposta.read()
        self.assertEqual(resposta.status, 401)
        self.assertEqual(resposta.getheader("Connection"), "close")

    def test_erro_depois_do_corpo_mantem_a_conexao(self):
        conexao = http.client.HTTPConnection("127.0.0.1", self.porta, timeout=5)
        self.addCleanup(conexao.close)
        for _ in range(2):
            conexao.request("POST", "/api/mensagem", body=b"{", headers=self.H(post=True))
            resposta = conexao.getresponse()
            resposta.read()
            self.assertEqual(resposta.status, 400)
            self.assertNotEqual((resposta.getheader("Connection") or "").lower(), "close")

    def test_corpo_invalido(self):
        casos = [
            ("/api/mensagem", b"{"),
            ("/api/mensagem", b"[1]"),
            ("/api/mensagem", b'"texto"'),
            ("/api/mensagem", b"\xff\xfe"),
            ("/api/mensagem", b""),
            ("/api/mensagem", {}),
            ("/api/mensagem", {"texto": 5}),
            ("/api/confirmar", {"id": "p1", "aprovado": "sim", "sempre": False}),
            ("/api/confirmar", {"id": "p1", "aprovado": True}),
            ("/api/confirmar", {"aprovado": True, "sempre": False}),
            ("/api/confirmar", {"id": 1, "aprovado": True, "sempre": False}),
            ("/api/simulacao", {"ligada": 1}),
            ("/api/simulacao", {}),
            ("/api/modo", {"modo": 3}),
            ("/api/sempre/desfazer", {"ferramenta": "x"}),
            ("/api/sempre/desfazer", {"ferramenta": "x", "alvo": None}),
            ("/api/parar", b"[]"),
        ]
        for caminho, corpo in casos:
            with self.subTest(caminho=caminho, corpo=corpo):
                status, _, dados = self.post(caminho, corpo)
                self.assertEqual(status, 400)
                self.assertIn("erro", self.json_de(dados))
        self.assertEqual(self.sessao.chamadas, [])

    def test_content_length_ausente_ou_ruim(self):
        base = (f"POST /api/parar HTTP/1.1\r\nHost: 127.0.0.1:{self.porta}\r\nX-Jarvis-Token: {TOKEN}\r\n"
                f"Origin: http://127.0.0.1:{self.porta}\r\nContent-Type: application/json\r\n").encode()
        for extra in (b"", b"Content-Length: abc\r\n", b"Content-Length: -1\r\n", b"Content-Length: 1\r\n"
                      b"Content-Length: 2\r\n", b"Transfer-Encoding: chunked\r\n"):
            with self.subTest(extra=extra):
                resposta = self.cru(base + extra + b"\r\n{}")
                self.assertTrue(resposta.startswith(b"HTTP/1.1 400 "), resposta)
        self.assertEqual(self.sessao.chamadas, [])

    def test_metodos_nao_aceitos(self):
        for metodo in ("OPTIONS", "PUT", "DELETE", "PATCH", "HEAD"):
            for caminho in ("/", "/api/estado"):
                with self.subTest(metodo=metodo, caminho=caminho):
                    status, resposta, dados = self.pedir(metodo, caminho, self.H(post=True))
                    self.assertEqual(status, 405)
                    self.checar_cabecalhos(resposta, metodo)
                    if metodo == "HEAD":
                        self.assertEqual(dados, b"")
                    else:
                        self.assertIn("erro", self.json_de(dados))
        self.assertEqual(self.sessao.chamadas, [])

    def test_metodo_errado_numa_rota_conhecida(self):
        status, _, _ = self.get("/api/mensagem")
        self.assertEqual(status, 405)
        status, _, _ = self.post("/api/estado", {})
        self.assertEqual(status, 405)
        status, _, _ = self.post("/", {})
        self.assertEqual(status, 405)
        self.assertEqual(self.sessao.chamadas, [])

    def test_recusa_espera_o_corpo_que_ainda_esta_a_caminho(self):
        # O `http.client` manda o cabeçalho e o corpo em dois envios. O servidor recusa só pelo
        # cabeçalho; se fechar antes de o corpo chegar, o corpo bate num soquete fechado, o Windows
        # derruba a conexão e o cliente perde a resposta que já tinha recebido (WinError 10053).
        # Aqui o corpo vai de propósito 0,3 s depois: sem a correção, o envio ou a leitura falha.
        corpo = b'{"texto": "' + b"x" * 2000 + b'"}'
        casos = [
            ("404", f"POST /x HTTP/1.1\r\nHost: 127.0.0.1:{self.porta}\r\n"),
            ("405", f"POST / HTTP/1.1\r\nHost: 127.0.0.1:{self.porta}\r\n"),
            ("403", "POST /api/mensagem HTTP/1.1\r\nHost: outro.exemplo\r\n"),
            ("401", f"POST /api/mensagem HTTP/1.1\r\nHost: 127.0.0.1:{self.porta}\r\n"),
            ("415", f"POST /api/mensagem HTTP/1.1\r\nHost: 127.0.0.1:{self.porta}\r\nX-Jarvis-Token: {TOKEN}\r\n"
                    f"Origin: http://127.0.0.1:{self.porta}\r\nContent-Type: text/plain\r\n"),
        ]
        for status, cabecalho in casos:
            with self.subTest(status=status):
                pedido = (cabecalho + f"Content-Length: {len(corpo)}\r\n\r\n").encode("ascii")
                with socket.create_connection(("127.0.0.1", self.porta), timeout=5) as s:
                    s.sendall(pedido)
                    time.sleep(0.3)
                    s.sendall(corpo)                    # ConnectionError aqui ou na leitura é o defeito
                    partes = []
                    while True:
                        parte = s.recv(65536)
                        if not parte:
                            break
                        partes.append(parte)
                resposta = b"".join(partes)
                self.assertTrue(resposta.startswith(f"HTTP/1.1 {status} ".encode("ascii")), resposta[:80])
                self.assertIn(b'"erro"', resposta)
        self.assertEqual(self.sessao.chamadas, [])

    def test_recusa_nao_espera_por_corpo_que_nao_chega(self):
        # Quem declara um corpo e não manda não segura o servidor: a resposta sai na hora e a
        # conexão fecha em pouco mais de um segundo.
        pedido = (f"POST /x HTTP/1.1\r\nHost: 127.0.0.1:{self.porta}\r\nContent-Length: 5000\r\n\r\n").encode("ascii")
        antes = time.monotonic()
        with socket.create_connection(("127.0.0.1", self.porta), timeout=10) as s:
            s.sendall(pedido)
            primeiro = s.recv(65536)
            chegou_em = time.monotonic() - antes
            try:
                while s.recv(65536):
                    pass
            except ConnectionError:
                pass                                    # aqui a derrubada é aceitável: o cliente mentiu o tamanho
        fechou_em = time.monotonic() - antes
        self.assertTrue(primeiro.startswith(b"HTTP/1.1 404 "), primeiro[:80])
        self.assertLess(chegou_em, 0.5)
        self.assertLess(fechou_em, 3.0)

    def test_caminho_desconhecido(self):
        for caminho in ("/x", "/api/x", "/app.js/", "/../jarvis/config.py", "/%2e%2e/dados/config.json",
                        "/dados/jarvis.db", "/index.html", "//x", "/api", "/api/"):
            with self.subTest(caminho=caminho):
                status, resposta, dados = self.get(caminho)
                self.assertEqual(status, 404)
                self.assertIn("erro", self.json_de(dados))
                self.checar_cabecalhos(resposta)
                status, _, _ = self.post(caminho, {})
                self.assertEqual(status, 404)
        self.assertEqual(self.sessao.chamadas, [])


class TestServidorRotas(BaseServidor):
    def test_rotas_de_leitura(self):
        casos = [("/api/estado", "estado"), ("/api/hoje", "hoje"), ("/api/memoria", "memoria_visao")]
        for caminho, nome in casos:
            with self.subTest(caminho=caminho):
                status, resposta, dados = self.get(caminho)
                self.assertEqual(status, 200)
                self.assertEqual(resposta.getheader("Content-Type"), "application/json; charset=utf-8")
                self.assertEqual(self.json_de(dados), self.sessao.retornos[nome])
        self.assertEqual([c[0] for c in self.sessao.chamadas], ["estado", "hoje", "memoria_visao"])

    def test_mensagem(self):
        status, _, dados = self.post("/api/mensagem", {"texto": "oi"})
        self.assertEqual(status, 200)
        self.assertEqual(self.json_de(dados), {"tarefa_id": "t1"})
        self.assertEqual(self.sessao.chamadas, [("enviar", "oi")])

    def test_mensagem_ocupado(self):
        self.sessao.erros["enviar"] = Ocupado("Já há uma tarefa em andamento.")
        status, _, dados = self.post("/api/mensagem", {"texto": "oi"})
        self.assertEqual(status, 409)
        self.assertEqual(self.json_de(dados), {"erro": "ocupado"})

    def test_mensagem_vazia(self):
        self.sessao.erros["enviar"] = ValueError("A mensagem está vazia.")
        status, _, dados = self.post("/api/mensagem", {"texto": ""})
        self.assertEqual(status, 400)
        self.assertIn("erro", self.json_de(dados))

    def test_confirmar(self):
        status, _, dados = self.post("/api/confirmar", {"id": "p1", "aprovado": True, "sempre": False})
        self.assertEqual(status, 200)
        self.assertEqual(self.json_de(dados), {"ok": True})
        self.assertEqual(self.sessao.chamadas, [("confirmar", "p1", True, False)])
        self.sessao.retornos["confirmar"] = False
        status, _, dados = self.post("/api/confirmar", {"id": "p2", "aprovado": False, "sempre": False})
        self.assertEqual(self.json_de(dados), {"ok": False})

    def test_parar(self):
        status, _, dados = self.post("/api/parar", {})
        self.assertEqual(status, 200)
        self.assertEqual(self.json_de(dados), {"parado": True, "reinicio_cancelado": False})
        self.assertEqual(self.sessao.chamadas, [("parar",)])

    def test_simulacao_modo_e_desfazer(self):
        status, _, dados = self.post("/api/simulacao", {"ligada": True})
        self.assertEqual((status, self.json_de(dados)), (200, {"ok": True}))
        status, _, dados = self.post("/api/modo", {"modo": "observar"})
        self.assertEqual((status, self.json_de(dados)), (200, {"ok": True}))
        status, _, dados = self.post("/api/sempre/desfazer", {"ferramenta": "abrir_app", "alvo": "notepad"})
        self.assertEqual((status, self.json_de(dados)), (200, {"ok": True}))
        self.assertEqual(self.sessao.chamadas, [("definir_simulacao", True), ("definir_modo", "observar"),
                                                ("desfazer_sempre", "abrir_app", "notepad")])
        self.sessao.erros["definir_modo"] = ValueError("modo desconhecido")
        status, _, dados = self.post("/api/modo", {"modo": "voar"})
        self.assertEqual(status, 400)
        self.assertIn("erro", self.json_de(dados))
        self.sessao.retornos["desfazer_sempre"] = False
        status, _, dados = self.post("/api/sempre/desfazer", {"ferramenta": "a", "alvo": "b"})
        self.assertEqual(self.json_de(dados), {"ok": False})

    def test_eventos_passa_o_depois(self):
        status, _, _ = self.get("/api/eventos?depois=7")
        self.assertEqual(status, 200)
        self.assertEqual(self.sessao.chamadas, [("eventos", 7, 0.2)])
        self.sessao.chamadas.clear()
        for caminho in ("/api/eventos?depois=abc", "/api/eventos?depois=-1", "/api/eventos",
                        "/api/eventos?depois=", "/api/eventos?depois=1&depois=2", "/api/eventos?depois=1.5",
                        "/api/eventos?depois=" + "9" * 40):
            with self.subTest(caminho=caminho):
                status, _, dados = self.get(caminho)
                self.assertEqual(status, 400)
                self.assertIn("erro", self.json_de(dados))
        self.assertEqual(self.sessao.chamadas, [])

    def test_texto_com_marcacao_viaja_como_json(self):
        texto = "<img src=x onerror=alert(1)> ação"
        self.sessao.retornos["eventos"] = {"eventos": [{"seq": 1, "tipo": "fala", "dados": {"texto": texto}}],
                                           "seq": 1}
        status, resposta, dados = self.get("/api/eventos?depois=0")
        self.assertEqual(status, 200)
        self.assertEqual(resposta.getheader("Content-Type"), "application/json; charset=utf-8")
        self.assertEqual(self.json_de(dados)["eventos"][0]["dados"]["texto"], texto)

    def test_espera_longa_nao_trava_outros_pedidos(self):
        self.sessao.espera_eventos = True
        resultado = {}

        def esperar():
            resultado["status"] = self.get("/api/eventos?depois=0")[0]

        fio = threading.Thread(target=esperar)
        fio.start()
        try:
            self.assertTrue(self.sessao.em_espera.wait(5))
            antes = time.monotonic()
            status, _, _ = self.post("/api/parar", {})
            gasto = time.monotonic() - antes
            self.assertEqual(status, 200)
            self.assertLess(gasto, 0.5)
        finally:
            self.sessao.liberar.set()
            fio.join(5)
        self.assertEqual(resultado.get("status"), 200)

    def test_erro_interno_nao_vaza(self):
        self.sessao.erros["estado"] = RuntimeError("segredo-interno")
        status, resposta, dados = self.get("/api/estado")
        self.assertEqual(status, 500)
        self.assertEqual(self.json_de(dados), {"erro": "erro interno"})
        self.assertNotIn(b"segredo-interno", dados)
        self.checar_cabecalhos(resposta)
        self.sessao.erros["parar"] = RuntimeError("segredo-interno")
        status, _, dados = self.post("/api/parar", {})
        self.assertEqual((status, self.json_de(dados)), (500, {"erro": "erro interno"}))

    def test_erro_fora_das_rotas_e_500_json_sem_stderr(self):
        saida = io.StringIO()
        with contextlib.redirect_stderr(saida):
            with mock.patch.object(servidor._Manipulador, "_host_ok", side_effect=RuntimeError("segredo-interno")):
                status, resposta, dados = self.get("/api/estado")
        self.assertEqual(status, 500)
        self.assertEqual(self.json_de(dados), {"erro": "erro interno"})
        self.assertNotIn(b"segredo-interno", dados)
        self.checar_cabecalhos(resposta)
        self.assertEqual(saida.getvalue(), "")

    def test_resposta_que_nao_vira_json_e_erro_interno(self):
        self.sessao.retornos["estado"] = {"x": object()}
        status, _, dados = self.get("/api/estado")
        self.assertEqual((status, self.json_de(dados)), (500, {"erro": "erro interno"}))

    def test_sem_log_de_pedidos(self):
        saida = io.StringIO()
        with contextlib.redirect_stderr(saida):
            self.get("/api/estado")
            self.get("/x")
            self.post("/api/mensagem", {})
            self.cru(b"ISTO-NAO-E-UM-PEDIDO\r\n\r\n")
            self.cru(b"FOO / HTTP/1.1\r\n\r\n")
            self.get("/api/estado", Host="evil.example")
        self.assertEqual(saida.getvalue(), "")

    def test_cliente_que_some_nao_escreve_nada(self):
        self.sessao.espera_eventos = True
        saida = io.StringIO()
        with contextlib.redirect_stderr(saida):
            with socket.create_connection(("127.0.0.1", self.porta), timeout=5) as s:
                s.sendall((f"GET /api/eventos?depois=0 HTTP/1.1\r\nHost: 127.0.0.1:{self.porta}\r\n"
                           f"X-Jarvis-Token: {TOKEN}\r\n\r\n").encode())
                self.assertTrue(self.sessao.em_espera.wait(5))
            self.sessao.liberar.set()
            time.sleep(0.3)
        self.assertEqual(saida.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
