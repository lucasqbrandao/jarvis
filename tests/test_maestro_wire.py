"""A ponte do Wire falando com o Wire de mentira (HTTP simples em 127.0.0.1, porta sorteada).

Nenhum teste aqui toca a porta do Maestri de verdade.
"""
from __future__ import annotations

import ast
import threading
import time
import unittest
from pathlib import Path

from jarvis.maestro import wire
from jarvis.maestro.tipos import ErroWire, Retrato
from jarvis.maestro.wire import Ponte, parear
from tests.wire_falso import WireDeMentira

ARQUIVO_DA_PONTE = Path(__file__).resolve().parent.parent / "jarvis" / "maestro" / "wire.py"
TERMINAL = "term-maestro-01"
TELA = "LINHA-DA-TELA-QUE-NAO-PODE-SAIR"
MARCA = "0b9f6c1e-5a7d-4e2b-9c3a-1f2e3d4c5b6a"  # o Maestri só aceita marca em forma de UUID


class _Base(unittest.TestCase):
    def setUp(self) -> None:
        self.wire = WireDeMentira()
        self.addCleanup(self.wire.fechar)
        self.wire.adicionar_terminal(TERMINAL, tela=TELA)
        self.registrados: list[str] = []
        self.ponte = self._ponte()

    def _ponte(self, **ajustes) -> Ponte:
        argumentos = dict(credencial=lambda: self.wire.token, conectar=self.wire.conectar,
                          registrar_segredo=self.registrados.append)
        argumentos.update(ajustes)
        return Ponte(**argumentos)

    def _erro(self, chamada, codigo: str | None = None) -> ErroWire:
        with self.assertRaises(ErroWire) as ctx:
            chamada()
        erro = ctx.exception
        if codigo is not None:
            self.assertEqual(erro.codigo, codigo)
        self.assertNotIn(self.wire.token, str(erro))
        self.assertNotIn(self.wire.token, repr(erro))
        self.assertNotIn(self.wire.token, erro.mensagem)
        return erro


class TestListaFechada(unittest.TestCase):
    def test_lista_fechada_de_pedidos(self):
        fonte = ARQUIVO_DA_PONTE.read_text(encoding="utf-8")
        arvore = ast.parse(fonte)
        constantes = [no.value for no in ast.walk(arvore)
                      if isinstance(no, ast.Constant) and isinstance(no.value, str)]
        permitidos = {"/pair", "/api/info", "/api/workspaces", "/api/workspaces/", "/feed",
                      "/api/terminals/", "/chat", "/prompt", "/api/devices/"}
        caminhos = {c for c in constantes if c.startswith("/")}
        self.assertTrue(caminhos)
        self.assertLessEqual(caminhos, permitidos)
        todos_os_metodos = {"GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS",
                            "CONNECT", "TRACE"}
        usados = {c for c in constantes if c in todos_os_metodos}
        self.assertEqual(usados, {"GET", "POST", "PUT", "DELETE"})
        baixo = fonte.lower()
        for proibido in ("focus", "kill", "restart", "approve", "reject", "stream", "settings",
                         "/seen", "routines", "notes", "0.0.0.0"):
            self.assertNotIn(proibido, baixo, proibido)

    def test_constantes(self):
        self.assertEqual(wire.NOME_NO_COFRE, "Jarvis/maestri-wire")
        self.assertEqual(wire.NOME_DO_APARELHO, "Jarvis")
        self.assertEqual(wire.ID_DO_APARELHO, "jarvis-ponte")
        self.assertEqual(wire.PROTOCOLO, 1)


class TestCredencial(_Base):
    def test_sem_credencial_nao_conecta(self):
        conexoes: list[float] = []

        def conectar(tempo: float):
            conexoes.append(tempo)
            return self.wire.conectar(tempo)

        ponte = self._ponte(credencial=lambda: None, conectar=conectar)
        self._erro(ponte.info, "credencial")
        self.assertEqual(conexoes, [])
        self.assertEqual(self.wire.pedidos, [])
        self.assertEqual(self.registrados, [])

    def test_credencial_vai_so_no_cabecalho_e_na_mascara(self):
        self.ponte.conversa(TERMINAL)
        self.assertEqual(len(self.wire.pedidos), 1)
        pedido = self.wire.pedidos[0]
        self.assertEqual(pedido["cabecalhos"]["authorization"], "Bearer " + self.wire.token)
        self.assertEqual(pedido["cabecalhos"]["accept"], "application/json")
        self.assertEqual(pedido["cabecalhos"]["connection"], "close")
        for registrado in self.wire.pedidos:
            self.assertNotIn(self.wire.token, registrado["caminho"])
        self.assertEqual(self.registrados, [self.wire.token])

    def test_credencial_lida_a_cada_pedido(self):
        lidas: list[int] = []

        def credencial():
            lidas.append(1)
            return self.wire.token

        ponte = self._ponte(credencial=credencial)
        ponte.info()
        ponte.conversa(TERMINAL)
        self.assertEqual(len(lidas), 2)
        self.assertEqual(self.registrados, [self.wire.token, self.wire.token])

    def test_credencial_com_quebra_de_linha_nao_conecta(self):
        ponte = self._ponte(credencial=lambda: self.wire.token + "\r\nX-Outro: 1")
        self._erro(ponte.info, "credencial")
        self.assertEqual(self.wire.pedidos, [])


class TestPedidos(_Base):
    def test_info(self):
        self.assertEqual(self.ponte.info(), {"protocolo": 1, "chat": True, "papel": "owner"})
        self.assertEqual([(p["metodo"], p["caminho"]) for p in self.wire.pedidos],
                         [("GET", "/api/info")])

    def test_conversa(self):
        self.wire.responder(TERMINAL, "pronto, senhor")
        retrato = self.ponte.conversa(TERMINAL)
        self.assertIsInstance(retrato, Retrato)
        self.assertIs(retrato.chat_ligado, True)
        self.assertEqual(retrato.situacao, "idle")
        self.assertEqual([f.texto for f in retrato.falas], ["pronto, senhor"])
        self.assertEqual(self.wire.pedidos[0]["caminho"], f"/api/terminals/{TERMINAL}/chat")
        self.assertEqual(self.wire.pedidos[0]["metodo"], "GET")

    def test_enviar_manda_um_post_exato(self):
        marca = MARCA
        self.assertIsNone(self.ponte.enviar(TERMINAL, "olá", marca))
        self.assertEqual(len(self.wire.pedidos), 1)
        pedido = self.wire.pedidos[0]
        self.assertEqual(pedido["metodo"], "POST")
        self.assertEqual(pedido["caminho"], f"/api/terminals/{TERMINAL}/prompt")
        self.assertEqual(pedido["corpo"], {"text": "olá", "clientMessageId": marca})
        retrato = self.ponte.conversa(TERMINAL)
        self.assertEqual(retrato.situacao, "working")
        # O Maestri devolve a marca em maiúsculas; a leitura a entrega como o Jarvis a mandou.
        self.assertEqual([(f.autor, f.texto, f.marca) for f in retrato.falas],
                         [("voce", "olá", marca)])

    def test_enviar_usa_o_prazo_de_envio(self):
        prazos: list[float] = []

        def conectar(tempo: float):
            prazos.append(tempo)
            return self.wire.conectar(tempo)

        ponte = self._ponte(conectar=conectar, tempo_s=4.0, tempo_envio_s=21.0)
        ponte.conversa(TERMINAL)
        ponte.enviar(TERMINAL, "oi", MARCA)
        self.assertEqual(prazos, [4.0, 21.0])

    def test_enviar_nao_repete_quando_o_wire_demora(self):
        self.wire.atrasos = {"/prompt": 1.5}
        ponte = self._ponte(tempo_envio_s=0.3)
        self._erro(lambda: ponte.enviar(TERMINAL, "olá", MARCA), "sem_contato")
        self.wire.fechar()  # espera o servidor terminar o pedido atrasado
        posts = [p for p in self.wire.pedidos if p["metodo"] == "POST"]
        self.assertEqual(len(posts), 1)
        self.assertEqual(len(self.wire.pedidos), 1)

    def test_enviar_nao_repete_quando_o_wire_recusa(self):
        self.wire.recusas = {"/prompt": (503, "notAcceptingMessages", "busy")}
        self._erro(lambda: self.ponte.enviar(TERMINAL, "olá", MARCA), "nao_aceita")
        self.assertEqual(len(self.wire.pedidos), 1)

    def _responde_ao_terminal_com(self, acao_alvo: str, status: int, corpo: bytes) -> None:
        original = self.wire._terminal

        def responder(metodo, terminal_id, acao, corpo_do_pedido):
            resposta = original(metodo, terminal_id, acao, corpo_do_pedido)
            return (status, corpo) if acao == acao_alvo else resposta

        self.wire._terminal = responder

    def test_enviar_aceita_todo_2xx(self):
        for status in (200, 201, 202, 204):
            with self.subTest(status=status):
                self._responde_ao_terminal_com("prompt", status, b"" if status == 204 else b"{}")
                self.assertIsNone(self.ponte.enviar(TERMINAL, "olá", MARCA))

    def test_mudar_chat_aceita_todo_2xx(self):
        for status in (200, 201, 202, 204):
            with self.subTest(status=status):
                self._responde_ao_terminal_com("chat", status, b"" if status == 204 else b"{}")
                self.assertIsNone(self.ponte.mudar_chat(TERMINAL, True))

    def test_erro_de_resposta_guarda_o_status(self):
        for status in (400, 404, 500):
            with self.subTest(status=status):
                self.wire.recusas = {"/prompt": (status, "x", "y")}
                self.assertEqual(self._erro(lambda: self.ponte.enviar(TERMINAL, "olá", MARCA)).status, status)
        self.wire.fechar()
        self.assertIsNone(self._erro(lambda: self._ponte(tempo_envio_s=0.2).enviar(TERMINAL, "olá", MARCA),
                                     "sem_contato").status)

    def test_recusas_viram_codigos(self):
        casos = [
            ((401, "unauthorized", "Missing or invalid token"), "credencial"),
            ((409, "notRunning", "Terminal is not running"), "nao_rodando"),
            ((403, "workspaceLocked", "Workspace is locked"), "trancado"),
            ((503, "notAcceptingMessages", "Not accepting messages"), "nao_aceita"),
        ]
        chamadas = [
            lambda: self.ponte.info(),
            lambda: self.ponte.conversa(TERMINAL),
            lambda: self.ponte.enviar(TERMINAL, "olá", MARCA),
            lambda: self.ponte.mudar_chat(TERMINAL, True),
        ]
        for recusa, codigo in casos:
            for numero, chamada in enumerate(chamadas):
                with self.subTest(codigo=codigo, chamada=numero):
                    self.wire.recusas = {"/": recusa}
                    self._erro(chamada, codigo)

    def test_resposta_que_nao_e_json(self):
        for trecho, chamada in (("/api/info", self.ponte.info),
                                ("/chat", lambda: self.ponte.conversa(TERMINAL)),
                                ("/api/workspaces", self.ponte.terminais)):
            with self.subTest(trecho=trecho):
                self.wire.cruas = {trecho: b"<html>nao sou json</html>"}
                self._erro(chamada, "formato")

    def test_resposta_grande_demais(self):
        self.wire.cruas = {"/api/info": b'"' + b"x" * (2 * 1024 * 1024) + b'"'}
        self._erro(self.ponte.info, "formato")

    def test_resposta_aninhada_demais(self):
        self.wire.cruas = {"/api/info": b"[" * 200_000}
        self._erro(self.ponte.info, "formato")

    def test_wire_fechado(self):
        self.wire.fechar()
        ponte = self._ponte(tempo_s=0.2, tempo_envio_s=0.2)
        self._erro(ponte.info, "sem_contato")
        self._erro(lambda: ponte.enviar(TERMINAL, "olá", MARCA), "sem_contato")

    def test_wire_que_demora_vira_sem_contato(self):
        self.wire.atrasos = {"/api/info": 0.5}
        self._erro(self._ponte(tempo_s=0.1).info, "sem_contato")

    def test_erro_de_conectar_passa_como_veio(self):
        trocada = ErroWire("chave_trocada", "A chave de segurança do Maestri mudou.")

        def conectar(_tempo: float):
            raise trocada

        ponte = self._ponte(conectar=conectar)
        with self.assertRaises(ErroWire) as ctx:
            ponte.info()
        self.assertIs(ctx.exception, trocada)

    def test_identificador_estranho(self):
        estranhos = ["../devices", "abc", "a" * 129, "term maestro", "term/../x", "", None, 5,
                     "term-maestro-01?x=1", "termé-01"]
        for estranho in estranhos:
            with self.subTest(identificador=estranho):
                self._erro(lambda: self.ponte.conversa(estranho), "formato")
                self._erro(lambda: self.ponte.enviar(estranho, "olá", MARCA), "formato")
                self._erro(lambda: self.ponte.mudar_chat(estranho, True), "formato")
                self._erro(lambda: self.ponte.revogar(estranho), "formato")
        self.assertEqual(self.wire.pedidos, [])
        self.assertEqual(self.registrados, [])

    def test_marca_estranha(self):
        for marca in ("", None, 5, "m 1", "m\n1", "x" * 129):
            with self.subTest(marca=marca):
                self._erro(lambda: self.ponte.enviar(TERMINAL, "olá", marca), "formato")
        self._erro(lambda: self.ponte.enviar(TERMINAL, None, MARCA), "formato")
        self.assertEqual(self.wire.pedidos, [])

    def test_terminais_sem_tela(self):
        terminais = self.ponte.terminais()
        self.assertNotIn(TELA, repr(terminais))
        self.assertEqual(len(terminais), 1)
        self.assertEqual(terminais[0]["id"], TERMINAL)
        self.assertIs(terminais[0]["chat"], True)
        self.assertEqual([(p["metodo"], p["caminho"]) for p in self.wire.pedidos],
                         [("GET", "/api/workspaces"), ("GET", "/api/workspaces/ws-empresa-01/feed")])

    def test_terminais_soma_todos_os_workspaces(self):
        self.wire.workspaces["ws-pessoal-02"] = "Pessoal"
        self.wire.adicionar_terminal("term-outro-02", nome="Operario", maestro=False,
                                     workspace="ws-pessoal-02", tela=TELA)
        terminais = self.ponte.terminais()
        self.assertEqual(sorted((t["id"], t["workspace_id"], t["workspace_nome"]) for t in terminais),
                         [("term-maestro-01", "ws-empresa-01", "Empresa"),
                          ("term-outro-02", "ws-pessoal-02", "Pessoal")])
        self.assertNotIn(TELA, repr(terminais))

    def test_terminais_com_workspace_de_identificador_estranho(self):
        self.wire.workspaces = {"../devices": "Torto"}
        self._erro(self.ponte.terminais, "formato")
        self.assertEqual([p["caminho"] for p in self.wire.pedidos], ["/api/workspaces"])

    def test_mudar_chat_corpo_exato(self):
        self.ponte.mudar_chat(TERMINAL, True)
        self.ponte.mudar_chat(TERMINAL, False)
        self.assertEqual([(p["metodo"], p["caminho"]) for p in self.wire.pedidos],
                         [("PUT", f"/api/terminals/{TERMINAL}/chat")] * 2)
        self.assertEqual([p["corpo"] for p in self.wire.pedidos],
                         [{"enabled": True}, {"enabled": False}])
        self.assertIs(self.ponte.conversa(TERMINAL).chat_ligado, False)

    def test_mudar_chat_so_aceita_booleano(self):
        for valor in (1, 0, "sim", None):
            with self.subTest(valor=valor):
                with self.assertRaises(ValueError):
                    self.ponte.mudar_chat(TERMINAL, valor)
        self.assertEqual(self.wire.pedidos, [])

    def test_revogar(self):
        self.assertIsNone(self.ponte.revogar("dev-jarvis-01"))
        self.assertEqual([(p["metodo"], p["caminho"], p["corpo"]) for p in self.wire.pedidos],
                         [("DELETE", "/api/devices/dev-jarvis-01", None)])

    def test_terminal_que_sumiu_vira_nao_achado(self):
        del self.wire.conversas[TERMINAL]
        self._erro(lambda: self.ponte.conversa(TERMINAL), "nao_achado")
        self._erro(lambda: self.ponte.enviar(TERMINAL, "olá", MARCA), "nao_achado")
        self.assertEqual([p["metodo"] for p in self.wire.pedidos], ["GET", "POST"])

    def test_conferir_credencial_usa_pedido_que_exige_credencial(self):
        self.assertIsNone(self.ponte.conferir_credencial())
        self.assertEqual([(p["metodo"], p["caminho"]) for p in self.wire.pedidos], [("GET", "/api/workspaces")])
        self._erro(self._ponte(credencial=lambda: "x" * 64).conferir_credencial, "credencial")

    def test_info_e_publico_no_wire_de_mentira(self):
        self.assertEqual(self._ponte(credencial=lambda: "x" * 64).info()["papel"], None)

    def test_exigir_compativel(self):
        self.assertIsNone(self.ponte.exigir_compativel())
        self.wire.protocolo = 2
        self._erro(self.ponte.exigir_compativel, "protocolo")
        self.wire.protocolo = 1
        self.wire.capacidades = []
        self._erro(self.ponte.exigir_compativel, "protocolo")


class TestParear(_Base):
    def test_parear_sem_authorization(self):
        resultado = parear(self.wire.conectar, codigo=self.wire.codigo_de_pareamento)
        self.assertEqual(resultado["token"], self.wire.token)
        self.assertEqual(resultado["aparelho_id"], self.wire.aparelho_id)
        self.assertEqual(len(self.wire.pedidos), 1)
        pedido = self.wire.pedidos[0]
        self.assertEqual((pedido["metodo"], pedido["caminho"]), ("POST", "/pair"))
        self.assertNotIn("authorization", pedido["cabecalhos"])
        self.assertEqual(pedido["cabecalhos"]["content-type"], "application/json")
        self.assertEqual(pedido["corpo"], {"code": self.wire.codigo_de_pareamento,
                                           "deviceName": "Jarvis",
                                           "deviceIdentifier": "jarvis-ponte"})

    def test_parear_por_senha(self):
        senha = "senha-de-pareamento-de-teste"
        with self.assertRaises(ErroWire):
            parear(self.wire.conectar, senha=senha)
        self.assertEqual(self.wire.pedidos[0]["corpo"],
                         {"password": senha, "deviceName": "Jarvis",
                          "deviceIdentifier": "jarvis-ponte"})

    def test_parear_codigo_errado(self):
        erro = self._erro(lambda: parear(self.wire.conectar, codigo="000000"))
        self.assertNotIn("000000", str(erro))

    def test_parear_exige_exatamente_um(self):
        with self.assertRaises(ValueError):
            parear(self.wire.conectar, codigo="481516", senha="outra-senha-qualquer")
        with self.assertRaises(ValueError):
            parear(self.wire.conectar)
        self.assertEqual(self.wire.pedidos, [])

    def test_parear_wire_fechado(self):
        self.wire.fechar()
        self._erro(lambda: parear(lambda _tempo: self.wire.conectar(0.2), codigo="481516"),
                   "sem_contato")


class TestSemVazamento(_Base):
    def test_nenhuma_mensagem_de_erro_traz_o_token(self):
        cenarios = [
            ("recusa", lambda: setattr(self.wire, "recusas",
                                       {"/": (401, "unauthorized", "token " + self.wire.token)})),
            ("crua", lambda: setattr(self.wire, "cruas", {"/": self.wire.token.encode()})),
            ("protocolo", lambda: setattr(self.wire, "protocolo", 2)),
        ]
        for nome, preparar in cenarios:
            with self.subTest(cenario=nome):
                self.wire.recusas, self.wire.cruas, self.wire.protocolo = {}, {}, 1
                preparar()
                for chamada in (self.ponte.info, self.ponte.exigir_compativel,
                                lambda: self.ponte.conversa(TERMINAL),
                                lambda: self.ponte.enviar(TERMINAL, "olá", MARCA),
                                self.ponte.terminais,
                                lambda: self.ponte.mudar_chat(TERMINAL, False),
                                lambda: self.ponte.revogar("dev-jarvis-01")):
                    try:
                        chamada()
                    except ErroWire as erro:
                        self.assertNotIn(self.wire.token, str(erro))
                        self.assertNotIn(self.wire.token, repr(erro))
        self.wire.fechar()
        for chamada in (self._ponte(tempo_s=0.2).info,
                        lambda: self._ponte(credencial=lambda: None).info()):
            self._erro(chamada)


class TestInterromper(_Base):
    """`interromper()` corta o pedido em curso e recusa os seguintes, sem esperar o prazo da ponte."""

    def _em_curso(self, chamada) -> tuple[list, threading.Thread]:
        saida: list = []

        def rodar() -> None:
            inicio = time.monotonic()
            try:
                chamada()
                saida.append(("voltou", time.monotonic() - inicio))
            except ErroWire as erro:
                saida.append((erro.codigo, time.monotonic() - inicio))

        linha = threading.Thread(target=rodar, name="teste-ponte-em-curso", daemon=True)
        linha.start()
        return saida, linha

    def _esperar_pedido(self, trecho: str) -> None:
        fim = time.monotonic() + 3.0
        while time.monotonic() < fim:
            if any(trecho in p["caminho"] for p in self.wire.pedidos):
                return
            time.sleep(0.01)
        self.fail(f"o Wire não recebeu {trecho}")

    def test_interromper_corta_a_leitura_em_curso(self):
        ponte = self._ponte(tempo_s=5.0, tempo_envio_s=30.0)
        self.wire.atrasos = {"/chat": 2.5}
        saida, linha = self._em_curso(lambda: ponte.conversa(TERMINAL))
        self._esperar_pedido("/chat")
        ponte.interromper()
        linha.join(1.0)
        self.assertFalse(linha.is_alive())
        self.assertEqual(saida[0][0], "sem_contato")
        self.assertLess(saida[0][1], 1.5)

    def test_interromper_corta_o_post_em_curso(self):
        ponte = self._ponte(tempo_s=5.0, tempo_envio_s=30.0)
        self.wire.atrasos = {"/prompt": 2.5}
        saida, linha = self._em_curso(lambda: ponte.enviar(TERMINAL, "oi", MARCA))
        self._esperar_pedido("/prompt")
        ponte.interromper()
        linha.join(1.0)
        self.assertFalse(linha.is_alive())
        self.assertEqual(saida[0][0], "sem_contato")
        self.assertEqual(len([p for p in self.wire.pedidos if p["metodo"] == "POST"]), 1)

    def test_depois_de_interromper_nada_sai(self):
        ponte = self._ponte()
        ponte.interromper()
        ponte.interromper()                                  # de novo não faz mal
        for chamada in (ponte.info, lambda: ponte.conversa(TERMINAL),
                        lambda: ponte.enviar(TERMINAL, "oi", MARCA)):
            self._erro(chamada, "sem_contato")
        self.assertEqual(self.wire.pedidos, [])


class TestLinhasDeExecucao(unittest.TestCase):
    def test_wire_de_mentira_nao_deixa_linha_viva(self):
        falso = WireDeMentira()
        falso.adicionar_terminal(TERMINAL)
        falso.atrasos = {"/chat": 0.2}
        Ponte(credencial=lambda: falso.token, conectar=falso.conectar,
              registrar_segredo=lambda _v: None).conversa(TERMINAL)
        falso.fechar()
        vivas = [t.name for t in threading.enumerate() if t.name.startswith("teste-wire")]
        self.assertEqual(vivas, [])


if __name__ == "__main__":
    unittest.main()
