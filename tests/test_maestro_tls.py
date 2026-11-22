import hashlib
import http.client
import os
import re
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

from jarvis.maestro.escuta import EXE_DO_MAESTRI, conferir, quem_escuta
from jarvis.maestro.tipos import ErroWire
from jarvis.maestro.wire import Ponte
from jarvis.maestro.tls import (
    ENDERECOS,
    conectar_fixado,
    impressao,
    ler_chave_do_servidor,
    spki_do_certificado,
)

EXE = EXE_DO_MAESTRI


# ---- um codificador DER mínimo, só para montar certificados falsos ----

def _tlv(tag: int, conteudo: bytes) -> bytes:
    n = len(conteudo)
    if n < 0x80:
        tam = bytes([n])
    else:
        bruto = n.to_bytes((n.bit_length() + 7) // 8, "big")
        tam = bytes([0x80 | len(bruto)]) + bruto
    return bytes([tag]) + tam + conteudo


def _seq(*partes: bytes) -> bytes:
    return _tlv(0x30, b"".join(partes))


def _certificado_falso(spki: bytes, com_versao: bool = True) -> bytes:
    versao = _tlv(0xA0, _tlv(0x02, b"\x02")) if com_versao else b""
    serial = _tlv(0x02, b"\x01")
    algoritmo = _seq(_tlv(0x06, b"\x2a\x86\x48\x86\xf7\x0d\x01\x01\x0b"), _tlv(0x05, b""))
    nome = _seq(_tlv(0x31, _seq(_tlv(0x06, b"\x55\x04\x03"), _tlv(0x0C, b"teste"))))
    validade = _seq(_tlv(0x17, b"260101000000Z"), _tlv(0x17, b"270101000000Z"))
    tbs = _seq(versao, serial, algoritmo, nome, validade, nome, spki, _tlv(0xA3, _seq()))
    return _seq(tbs, algoritmo, _tlv(0x03, b"\x00assinatura"))


def _spki_conhecido() -> bytes:
    return _seq(_seq(_tlv(0x06, b"\x2a\x86\x48\xce\x3d\x02\x01")), _tlv(0x03, b"\x00" + bytes(range(1, 70))))


class TestSpki(unittest.TestCase):
    def test_spki_de_um_certificado_montado_a_mao(self):
        spki = _spki_conhecido()
        self.assertEqual(spki_do_certificado(_certificado_falso(spki)), spki)

    def test_spki_sem_o_campo_de_versao(self):
        spki = _spki_conhecido()
        self.assertEqual(spki_do_certificado(_certificado_falso(spki, com_versao=False)), spki)

    def test_spki_com_tamanho_em_forma_longa(self):
        spki = _seq(_tlv(0x03, b"\x00" + bytes(range(256)) * 2))
        self.assertGreater(len(spki), 0x7F)
        self.assertEqual(spki_do_certificado(_certificado_falso(spki)), spki)

    def test_spki_recusa_lixo(self):
        inteiro = _certificado_falso(_spki_conhecido())
        casos = {
            "vazio": b"",
            "tamanho maior que os bytes": b"\x30\x03abc",
            "truncado ao meio": inteiro[: len(inteiro) // 2],
            "truncado no fim": inteiro[:-1],
            "nao e sequencia": b"\x31\x00",
            "tamanho indefinido": b"\x30\x80" + inteiro[2:],
            "so o tbs vazio": _seq(_seq()),
        }
        for nome, der in casos.items():
            with self.subTest(nome):
                with self.assertRaises(ErroWire) as ctx:
                    spki_do_certificado(der)
                self.assertEqual(ctx.exception.codigo, "formato")

    def test_impressao_tem_o_formato_da_tela(self):
        texto = impressao(_certificado_falso(_spki_conhecido()))
        self.assertRegex(texto, r"^[0-9A-F]{2}(:[0-9A-F]{2}){31}$")
        esperado = hashlib.sha256(_spki_conhecido()).hexdigest().upper()
        self.assertEqual(texto.replace(":", ""), esperado)

    def test_certificados_do_sistema_nao_quebram(self):
        certificados = ssl.create_default_context().get_ca_certs(binary_form=True)
        if not certificados:
            self.skipTest("o sistema não entregou certificados raiz")
        for der in certificados:
            spki = spki_do_certificado(der)
            self.assertEqual(spki[0], 0x30)


class TestEnderecos(unittest.TestCase):
    def test_so_os_dois_enderecos_locais(self):
        self.assertEqual(ENDERECOS, ("127.0.0.1", "::1"))


class TestConferir(unittest.TestCase):
    def test_conferir_quem_escuta(self):
        casos = [
            ("ninguém", {}, False),
            ("outro programa", {7: "C:\\Outro\\x.exe"}, False),
            ("caminho desconhecido", {7: None}, False),
            ("dois processos", {7: EXE.upper(), 8: EXE}, False),
            ("o Maestri", {7: "C:\\Program Files\\Maestri\\Maestri.exe"}, True),
            ("a linha de comando do Maestri", {7: "C:\\Program Files\\Maestri\\resources\\cli\\maestri.exe"}, False),
        ]
        for nome, quem, esperado in casos:
            with self.subTest(nome):
                passou, texto = conferir(7434, quem=lambda _porta, q=quem: q)
                self.assertIs(passou, esperado)
                self.assertIsInstance(texto, str)
                self.assertTrue(texto.strip())

    def test_conferir_pergunta_pela_porta_pedida(self):
        vistas = []
        conferir(4321, quem=lambda porta: vistas.append(porta) or {})
        self.assertEqual(vistas, [4321])

    def test_conferir_aceita_o_caminho_esperado_trocado(self):
        passou, _ = conferir(1, quem=lambda _p: {3: "D:\\x\\a.exe"}, esperado="d:\\X\\A.EXE")
        self.assertTrue(passou)

    def test_conferir_nao_levanta_se_o_windows_nao_responde(self):
        def quem(_porta):
            raise ErroWire("sem_contato", "O Windows não respondeu.")

        passou, texto = conferir(7434, quem=quem)
        self.assertFalse(passou)
        self.assertIn("Windows", texto)


@unittest.skipUnless(sys.platform == "win32", "só vale no Windows")
class TestQuemEscutaDeVerdade(unittest.TestCase):
    def test_quem_escuta_enxerga_este_processo(self):
        servidor = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            servidor.bind(("127.0.0.1", 0))
            servidor.listen(1)
            porta = servidor.getsockname()[1]
            achados = quem_escuta(porta)
        finally:
            servidor.close()
        self.assertEqual(list(achados), [os.getpid()])
        self.assertTrue(achados[os.getpid()].lower().endswith("python.exe"))

    def test_porta_sem_ninguem_devolve_vazio(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind(("127.0.0.1", 0))
        porta = s.getsockname()[1]
        s.close()
        self.assertEqual(quem_escuta(porta), {})


def _porta_livre() -> int:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]
    finally:
        s.close()


class TestSemServidor(unittest.TestCase):
    def test_ler_chave_sem_servidor(self):
        with self.assertRaises(ErroWire) as ctx:
            ler_chave_do_servidor(_porta_livre(), 1.0)
        self.assertEqual(ctx.exception.codigo, "sem_contato")

    def test_conectar_sem_servidor(self):
        with self.assertRaises(ErroWire) as ctx:
            conectar_fixado(_porta_livre(), "00:" * 31 + "00", 1.0)
        self.assertEqual(ctx.exception.codigo, "sem_contato")

    def test_porta_fora_da_faixa(self):
        for porta in (0, -1, 65536):
            with self.subTest(porta):
                with self.assertRaises(ErroWire) as ctx:
                    ler_chave_do_servidor(porta, 1.0)
                self.assertEqual(ctx.exception.codigo, "sem_contato")

    def test_servidor_que_nao_fala_tls_vira_sem_contato(self):
        servidor = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        servidor.bind(("127.0.0.1", 0))
        servidor.listen(1)
        porta = servidor.getsockname()[1]

        def atender():
            try:
                conexao, _ = servidor.accept()
                conexao.sendall(b"HTTP/1.1 200 OK\r\n\r\n")
                conexao.close()
            except OSError:
                pass

        fio = threading.Thread(target=atender, daemon=True)
        fio.start()
        try:
            with self.assertRaises(ErroWire) as ctx:
                ler_chave_do_servidor(porta, 2.0)
            self.assertEqual(ctx.exception.codigo, "sem_contato")
        finally:
            servidor.close()
            fio.join(5)


def _achar_openssl() -> str | None:
    achado = shutil.which("openssl")
    if achado:
        return achado
    for caminho in ("C:/Program Files/Git/usr/bin/openssl.exe", "C:/Program Files/Git/mingw64/bin/openssl.exe"):
        if Path(caminho).exists():
            return caminho
    return None


class _ServidorTls:
    """Servidor HTTPS de mentira, em 127.0.0.1 numa porta sorteada, com certificado de teste."""

    def __init__(self, cert: str, chave: str) -> None:
        self.contexto = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.contexto.load_cert_chain(cert, chave)
        self.soquete = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.soquete.bind(("127.0.0.1", 0))
        self.soquete.listen(8)
        self.porta = self.soquete.getsockname()[1]
        self.recebido: list[bytes] = []
        self.atraso = 0.0                      # segundos entre receber o pedido e responder
        self._trava = threading.Lock()
        self._fio = threading.Thread(target=self._rodar, daemon=True)
        self._fio.start()

    def _rodar(self) -> None:
        while True:
            try:
                bruta, _ = self.soquete.accept()
            except OSError:
                return
            try:
                with self.contexto.wrap_socket(bruta, server_side=True) as segura:
                    segura.settimeout(2.0)
                    dados = segura.recv(4096)
                    with self._trava:
                        self.recebido.append(dados)
                    if dados:
                        time.sleep(self.atraso)
                        corpo = b'{"ok": true}'
                        segura.sendall(
                            b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
                            b"Connection: close\r\nContent-Length: " + str(len(corpo)).encode() + b"\r\n\r\n" + corpo
                        )
            except (OSError, ssl.SSLError):
                pass

    def parar(self) -> None:
        self.soquete.close()
        self._fio.join(5)


@unittest.skipUnless(_achar_openssl(), "sem openssl para montar o certificado de teste")
class TestComServidorTls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pasta = tempfile.TemporaryDirectory()
        base = Path(cls.pasta.name)
        cls.cert = str(base / "cert.pem")
        cls.chave = str(base / "chave.pem")
        openssl = _achar_openssl()
        subprocess.run(
            [openssl, "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes",
             "-keyout", cls.chave, "-out", cls.cert, "-subj", "/CN=maestri-de-teste", "-days", "2"],
            check=True, capture_output=True,
        )
        pem = Path(cls.cert).read_text(encoding="ascii")
        cls.der = ssl.PEM_cert_to_DER_cert(pem)
        # Impressão calculada por outro caminho (o próprio openssl), para conferir a extração do SPKI.
        publica = subprocess.run([openssl, "x509", "-in", cls.cert, "-pubkey", "-noout"],
                                 check=True, capture_output=True).stdout
        spki = subprocess.run([openssl, "pkey", "-pubin", "-outform", "DER"],
                              input=publica, check=True, capture_output=True).stdout
        cls.esperada = ":".join(f"{b:02X}" for b in hashlib.sha256(spki).digest())

    @classmethod
    def tearDownClass(cls):
        cls.pasta.cleanup()

    def setUp(self):
        self.servidor = _ServidorTls(self.cert, self.chave)
        self.addCleanup(self.servidor.parar)

    def test_spki_de_certificado_real_bate_com_o_openssl(self):
        self.assertEqual(impressao(self.der), self.esperada)

    def test_ler_chave_do_servidor(self):
        endereco, imp = ler_chave_do_servidor(self.servidor.porta, 5.0)
        self.assertEqual(endereco, "127.0.0.1")
        self.assertEqual(imp, self.esperada)

    def test_conectar_fixado_com_a_chave_certa_leva_o_pedido(self):
        con = conectar_fixado(self.servidor.porta, self.esperada, 5.0)
        self.assertIsInstance(con, http.client.HTTPConnection)
        try:
            con.request("GET", "/api/info", headers={"Connection": "close"})
            resposta = con.getresponse()
            corpo = resposta.read()
        finally:
            con.close()
        self.assertEqual(resposta.status, 200)
        self.assertEqual(corpo, b'{"ok": true}')

    def test_conectar_fixado_aceita_a_chave_em_minusculas_e_sem_dois_pontos(self):
        crua = self.esperada.replace(":", "").lower()
        con = conectar_fixado(self.servidor.porta, crua, 5.0)
        con.close()

    def test_chave_trocada_para_antes_de_enviar_qualquer_coisa(self):
        errada = ":".join(["00"] * 32)
        with self.assertRaises(ErroWire) as ctx:
            conectar_fixado(self.servidor.porta, errada, 5.0)
        self.assertEqual(ctx.exception.codigo, "chave_trocada")
        self.servidor.parar()
        with self.servidor._trava:
            self.assertTrue(all(dados == b"" for dados in self.servidor.recebido), self.servidor.recebido)

    def test_chave_vazia_nunca_bate(self):
        with self.assertRaises(ErroWire) as ctx:
            conectar_fixado(self.servidor.porta, "", 5.0)
        self.assertEqual(ctx.exception.codigo, "chave_trocada")

    def test_a_mensagem_de_chave_trocada_nao_mostra_as_chaves(self):
        errada = ":".join(["AB"] * 32)
        with self.assertRaises(ErroWire) as ctx:
            conectar_fixado(self.servidor.porta, errada, 5.0)
        texto = ctx.exception.mensagem.replace(":", "").upper()
        self.assertNotIn(self.esperada.replace(":", ""), texto)
        self.assertIsNone(re.search(r"[0-9A-F]{32,}", texto))

    def test_interromper_corta_o_pedido_em_curso_no_tls(self):
        # A conexão de produção é TLS: `Ponte.interromper()` também corta a espera da resposta nela, sem
        # esperar o prazo da ponte (aqui, 5 s, o padrão de leitura).
        self.servidor.atraso = 3.0
        ponte = Ponte(credencial=lambda: "credencial-de-teste",
                      conectar=lambda tempo: conectar_fixado(self.servidor.porta, self.esperada, tempo),
                      registrar_segredo=lambda valor: None)
        saida: list = []

        def pedir() -> None:
            try:
                ponte.info()
                saida.append("voltou")
            except ErroWire as erro:
                saida.append(erro.codigo)

        linha = threading.Thread(target=pedir, name="teste-tls-em-curso", daemon=True)
        linha.start()
        fim = time.monotonic() + 5.0
        while time.monotonic() < fim:
            with self.servidor._trava:
                if any(self.servidor.recebido):
                    break
            time.sleep(0.01)
        inicio = time.monotonic()
        ponte.interromper()
        linha.join(1.0)
        self.assertFalse(linha.is_alive())
        self.assertLess(time.monotonic() - inicio, 1.0)
        self.assertEqual(saida, ["sem_contato"])


if __name__ == "__main__":
    unittest.main()
