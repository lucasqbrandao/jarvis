"""Os comandos de preparo do Maestro (`maestro-parear`, `maestro-preparar`, `maestro-esquecer`) e o arranque.

O cofre é o `CofreFalso`, quem escuta na porta é uma função de mentira e a conexão vai ao
`WireDeMentira` (HTTP simples numa porta sorteada de 127.0.0.1). Nada aqui toca o Maestri de verdade,
nem o cofre do Windows.
"""
from __future__ import annotations

import contextlib
import io
import threading
import time
import unittest
from unittest import mock

from jarvis.__main__ import main
from jarvis.caminhos import Caminhos
from jarvis.maestro import ajuste as ajuste_mod
from jarvis.maestro.ajuste import Ajuste
from jarvis.maestro.escuta import EXE_DO_MAESTRI
from jarvis.maestro.wire import NOME_NO_COFRE
from jarvis.montagem import montar_sessao
from tests.test_entrada import BaseEntrada
from tests.win_falso import WinFalso
from tests.wire_falso import WireDeMentira

IMPRESSAO = ":".join(["A7"] * 32)
TERMINAL_1 = "term-dev-01"
TERMINAL_2 = "term-maestro-02"
TELA = "TELA-SECRETA-DO-TERMINAL"


def _quem_maestri(_porta: int) -> dict:
    return {4242: EXE_DO_MAESTRI}


def _quem_outro(_porta: int) -> dict:
    return {4242: "c:\\program files\\outro\\outro.exe"}


class _WireQueRevoga(WireDeMentira):
    """Depois do `DELETE` do aparelho, a credencial deixa de valer (como deve ser no Maestri)."""

    def _responder(self, metodo, caminho, autorizacao, corpo):
        resposta = super()._responder(metodo, caminho, autorizacao, corpo)
        if metodo == "DELETE" and resposta[0] == 204:
            self.token = "revogado-" + self.token
        return resposta


class _Base(BaseEntrada):
    wire_classe = WireDeMentira

    def _sem_threads(self):
        fim = time.monotonic() + 3
        while time.monotonic() < fim:
            vivas = [t.name for t in threading.enumerate() if t.name.startswith(("jarvis-", "teste-"))]
            if not vivas:
                return
            time.sleep(0.05)
        self.fail(f"threads ainda vivas depois do teste: {vivas}")

    def setUp(self):
        self.addCleanup(self._sem_threads)
        super().setUp()
        self.wire = self.wire_classe()
        self.addCleanup(self.wire.fechar)
        self.caminhos = Caminhos.de(self.raiz)
        self.respostas: list[str] = []
        self.perguntas: list[str] = []
        self.codigo_digitado = self.wire.codigo_de_pareamento

    def perguntar(self, pergunta: str) -> str:
        self.perguntas.append(pergunta)
        if not self.respostas:
            raise EOFError
        return self.respostas.pop(0)

    def rodar_maestro(self, argv, **kw):
        kw.setdefault("perguntar", self.perguntar)
        kw.setdefault("quem_escuta", _quem_maestri)
        kw.setdefault("ler_chave", lambda porta, tempo_s=5.0: ("127.0.0.1", IMPRESSAO))
        kw.setdefault("conectar_wire", lambda porta, chave, t: self.wire.conectar(t))
        kw.setdefault("getpass_fn", lambda _p: self.codigo_digitado)
        return self.rodar(argv, **kw)

    def pareado(self, *, terminal_id: str | None = None, terminal_nome: str | None = None) -> None:
        self.cofre.itens[NOME_NO_COFRE] = self.wire.token
        self.caminhos.garantir()
        ajuste_mod.gravar(self.caminhos.maestro, Ajuste(
            porta=self.wire.porta, chave_hex=IMPRESSAO, aparelho_id=self.wire.aparelho_id,
            terminal_id=terminal_id, terminal_nome=terminal_nome))

    def ajuste(self) -> Ajuste | None:
        return ajuste_mod.ler(self.caminhos.maestro)

    def metodos(self) -> list[tuple[str, str]]:
        return [(p["metodo"], p["caminho"]) for p in self.wire.pedidos]


# ----- maestro-parear -----

class TestParear(_Base):
    def test_parear_guarda_no_cofre_e_no_ajuste(self):
        codigo, saida = self.rodar_maestro(["maestro-parear"])
        self.assertEqual(codigo, 0, saida)
        self.assertEqual(self.cofre.itens.get(NOME_NO_COFRE), self.wire.token)
        self.assertTrue(self.caminhos.maestro.exists())
        bruto = self.caminhos.maestro.read_text(encoding="utf-8")
        self.assertNotIn(self.wire.token, bruto)
        self.assertEqual(self.ajuste(), Ajuste(porta=7434, chave_hex=IMPRESSAO, aparelho_id=self.wire.aparelho_id))
        self.assertNotIn(self.wire.codigo_de_pareamento, saida)
        self.assertNotIn(self.wire.token, saida)
        self.assertIn(IMPRESSAO, saida)
        self.assertIn("Controle total", saida)
        self.assertIn("Dispositivos", saida)
        self.assertIn("maestro-preparar", saida)
        self.assertEqual(self.metodos(), [("POST", "/pair")])
        self.assertNotIn("authorization", self.wire.pedidos[0]["cabecalhos"])

    def test_parear_usa_a_porta_e_a_chave_lida(self):
        vistos = []

        def conectar(porta, chave, t):
            vistos.append((porta, chave))
            return self.wire.conectar(t)

        codigo, saida = self.rodar_maestro(["maestro-parear"], conectar_wire=conectar)
        self.assertEqual(codigo, 0, saida)
        self.assertEqual(vistos, [(7434, IMPRESSAO)])

    def test_parear_recusa_outro_programa_na_porta(self):
        lidas = []
        codigo, saida = self.rodar_maestro(["maestro-parear"], quem_escuta=_quem_outro,
                                           ler_chave=lambda porta, tempo_s=5.0: lidas.append(porta))
        self.assertEqual(codigo, 1)
        self.assertIn("não é o Maestri", saida)
        self.assertEqual(self.wire.pedidos, [])
        self.assertEqual(lidas, [])
        self.assertNotIn(NOME_NO_COFRE, self.cofre.itens)
        self.assertFalse(self.caminhos.maestro.exists())

    def test_parear_recusa_codigo_malfeito(self):
        for digitado in ("", "12345", "1234567", "12a456", " 12 345", "١٢٣٤٥٦"):
            with self.subTest(digitado=digitado):
                self.codigo_digitado = digitado
                codigo, saida = self.rodar_maestro(["maestro-parear"])
                self.assertEqual(codigo, 1)
                if digitado.strip():
                    self.assertNotIn(digitado.strip(), saida)
        self.assertEqual(self.wire.pedidos, [])
        self.assertNotIn(NOME_NO_COFRE, self.cofre.itens)
        self.assertFalse(self.caminhos.maestro.exists())

    def test_parear_pergunta_o_codigo_sem_eco(self):
        perguntas = []
        self.rodar_maestro(["maestro-parear"], getpass_fn=lambda p: perguntas.append(p) or self.codigo_digitado)
        self.assertEqual(perguntas, ["Código de pareamento do Maestri (6 dígitos; nada aparece na tela): "])
        self.assertEqual(self.perguntas, [])

    def test_parear_codigo_errado(self):
        self.codigo_digitado = "999999"
        codigo, saida = self.rodar_maestro(["maestro-parear"])
        self.assertEqual(codigo, 1)
        self.assertNotIn("999999", saida)
        self.assertIn("código", saida.lower())
        self.assertEqual(self.metodos(), [("POST", "/pair")])
        self.assertNotIn(NOME_NO_COFRE, self.cofre.itens)
        self.assertFalse(self.caminhos.maestro.exists())
        self.assertNotIn("Guardei", saida)                   # nada foi guardado: a tela não pode dizer que foi

    def test_parear_muitas_tentativas(self):
        self.wire.recusas["/pair"] = (429, "tooManyRequests", "Slow down")
        codigo, saida = self.rodar_maestro(["maestro-parear"])
        self.assertEqual(codigo, 1)
        self.assertIn("Muitas tentativas. Espere um pouco e tente de novo.", saida)

    def test_parear_com_pareamento_existente(self):
        self.cofre.itens[NOME_NO_COFRE] = "credencial-antiga-de-mentira"
        codigo, saida = self.rodar_maestro(["maestro-parear"])
        self.assertEqual(codigo, 1)
        self.assertIn("Já existe um pareamento. Rode maestro-esquecer antes.", saida)
        self.assertEqual(self.wire.pedidos, [])
        self.assertEqual(self.cofre.itens[NOME_NO_COFRE], "credencial-antiga-de-mentira")

    def test_parear_com_cofre_que_falha_ensina_a_revogar(self):
        class CofreQueMente(type(self.cofre)):
            def ler(self, nome):
                super().ler(nome)
                return None if nome == NOME_NO_COFRE and not self.itens else "outra-coisa"

        cofre = CofreQueMente()
        codigo, saida = self.rodar_maestro(["maestro-parear"], cofre=cofre)
        self.assertEqual(codigo, 1)
        self.assertIn("Dispositivos", saida)
        self.assertNotIn(self.wire.token, saida)
        self.assertFalse(self.caminhos.maestro.exists())


# ----- maestro-preparar -----

class _BasePreparar(_Base):
    def setUp(self):
        super().setUp()
        self.wire.adicionar_terminal(TERMINAL_1, nome="Dev Back", maestro=False, tela=TELA)
        self.wire.adicionar_terminal(TERMINAL_2, nome="Maestro da Empresa", tela=TELA)


class TestPreparar(_BasePreparar):
    def test_preparar_ele_escolhe_e_confirma_pelo_nome(self):
        self.pareado()
        self.respostas = ["s", "2", "Maestro da Empresa"]
        codigo, saida = self.rodar_maestro(["maestro-preparar"])
        self.assertEqual(codigo, 0, saida)
        aj = self.ajuste()
        self.assertEqual(aj.terminal_id, TERMINAL_2)
        self.assertEqual(aj.terminal_nome, "Maestro da Empresa")
        self.assertEqual(aj.aparelho_id, self.wire.aparelho_id)
        self.assertIn("1. Dev Back", saida)
        self.assertIn("2. Maestro da Empresa", saida)
        self.assertIn("[modo Maestro]", saida)
        self.assertIn("[rodando]", saida)
        self.assertIn("[chat]", saida)
        self.assertIn("Isso pode acordar terminais parados. Continuo? (s/N)", self.perguntas[0])
        self.assertNotIn(self.wire.token, saida)
        self.assertEqual([m for m, _ in self.metodos() if m not in ("GET",)], [])

    def test_preparar_nao_continua_sem_sim(self):
        self.pareado()
        self.respostas = ["n"]
        codigo, _ = self.rodar_maestro(["maestro-preparar"])
        self.assertNotEqual(codigo, 0)
        self.assertNotIn(("GET", "/api/workspaces"), self.metodos())
        self.assertIsNone(self.ajuste().terminal_id)

    def test_preparar_nome_diferente_nao_grava(self):
        self.pareado()
        self.respostas = ["s", "2", "Dev Back"]
        codigo, saida = self.rodar_maestro(["maestro-preparar"])
        self.assertEqual(codigo, 1)
        self.assertIn("Os nomes não batem. Nada foi mudado.", saida)
        self.assertIsNone(self.ajuste().terminal_id)

    def test_preparar_numero_fora_da_lista_nao_grava(self):
        self.pareado()
        for numero in ("0", "3", "dois", ""):
            with self.subTest(numero=numero):
                self.respostas = ["s", numero, "Maestro da Empresa"]
                codigo, _ = self.rodar_maestro(["maestro-preparar"])
                self.assertEqual(codigo, 1)
                self.assertIsNone(self.ajuste().terminal_id)

    def test_preparar_sem_pareamento(self):
        codigo, saida = self.rodar_maestro(["maestro-preparar"])
        self.assertEqual(codigo, 1)
        self.assertIn("maestro-parear", saida)
        self.assertEqual(self.wire.pedidos, [])

    def test_preparar_com_outro_programa_na_porta(self):
        self.pareado()
        self.respostas = ["s", "2", "Maestro da Empresa"]
        codigo, saida = self.rodar_maestro(["maestro-preparar"], quem_escuta=_quem_outro)
        self.assertEqual(codigo, 1)
        self.assertIn("não é o Maestri", saida)
        self.assertEqual(self.wire.pedidos, [])

    def test_preparar_com_maestri_de_outra_versao(self):
        self.pareado()
        self.wire.protocolo = 2
        self.respostas = ["s", "2", "Maestro da Empresa"]
        codigo, saida = self.rodar_maestro(["maestro-preparar"])
        self.assertEqual(codigo, 1)
        self.assertEqual(self.metodos(), [("GET", "/api/info")])
        self.assertEqual(self.perguntas, [])

    def test_preparar_liga_o_chat_so_com_sim(self):
        self.wire.adicionar_terminal(TERMINAL_2, nome="Maestro da Empresa", chat=False, tela=TELA)
        self.pareado()
        self.respostas = ["s", "2", "Maestro da Empresa", "n"]
        codigo, saida = self.rodar_maestro(["maestro-preparar"])
        self.assertEqual(codigo, 0, saida)
        self.assertEqual([p for p in self.wire.pedidos if p["metodo"] == "PUT"], [])
        self.assertIn("Ligar o modo chat neste terminal agora?", self.perguntas[-1])

        self.respostas = ["s", "2", "Maestro da Empresa", "s"]
        codigo, saida = self.rodar_maestro(["maestro-preparar"])
        self.assertEqual(codigo, 0, saida)
        puts = [p for p in self.wire.pedidos if p["metodo"] == "PUT"]
        self.assertEqual(len(puts), 1)
        self.assertEqual(puts[0]["caminho"], f"/api/terminals/{TERMINAL_2}/chat")
        self.assertEqual(puts[0]["corpo"], {"enabled": True})
        self.assertTrue(self.wire.conversas[TERMINAL_2]["enabled"])
        self.assertIn("ligado", saida.lower())

    def test_preparar_com_chat_ligado_nao_pergunta(self):
        self.pareado()
        self.respostas = ["s", "2", "Maestro da Empresa"]
        self.rodar_maestro(["maestro-preparar"])
        self.assertEqual(len(self.perguntas), 3)
        self.assertEqual([p for p in self.wire.pedidos if p["metodo"] == "PUT"], [])

    def test_preparar_nao_guarda_tela(self):
        self.pareado()
        self.respostas = ["s", "2", "Maestro da Empresa"]
        codigo, saida = self.rodar_maestro(["maestro-preparar"])
        self.assertEqual(codigo, 0, saida)
        self.assertNotIn(TELA, saida)
        arquivos = [p for p in self.caminhos.dados.rglob("*") if p.is_file()]
        self.assertTrue(arquivos)
        for arquivo in arquivos:
            self.assertNotIn(TELA.encode("utf-8"), arquivo.read_bytes(), arquivo)

    def test_desligar_chat_no_terminal_gravado(self):
        self.pareado(terminal_id=TERMINAL_2, terminal_nome="Maestro da Empresa")
        self.respostas = ["s"]
        codigo, saida = self.rodar_maestro(["maestro-preparar", "--desligar-chat"])
        self.assertEqual(codigo, 0, saida)
        self.assertNotIn(("GET", "/api/workspaces"), self.metodos())
        puts = [p for p in self.wire.pedidos if p["metodo"] == "PUT"]
        self.assertEqual(len(puts), 1)
        self.assertEqual(puts[0]["caminho"], f"/api/terminals/{TERMINAL_2}/chat")
        self.assertEqual(puts[0]["corpo"], {"enabled": False})
        self.assertFalse(self.wire.conversas[TERMINAL_2]["enabled"])
        self.assertEqual(len(self.perguntas), 1)

    def test_desligar_chat_sem_sim_nao_muda(self):
        self.pareado(terminal_id=TERMINAL_2, terminal_nome="Maestro da Empresa")
        self.respostas = ["n"]
        self.rodar_maestro(["maestro-preparar", "--desligar-chat"])
        self.assertEqual([p for p in self.wire.pedidos if p["metodo"] == "PUT"], [])
        self.assertTrue(self.wire.conversas[TERMINAL_2]["enabled"])

    def test_desligar_chat_sem_terminal_escolhido(self):
        self.pareado()
        self.respostas = ["s"]
        codigo, saida = self.rodar_maestro(["maestro-preparar", "--desligar-chat"])
        self.assertEqual(codigo, 1)
        self.assertIn("maestro-preparar", saida)
        self.assertEqual([p for p in self.wire.pedidos if p["metodo"] == "PUT"], [])


# ----- maestro-esquecer -----

class TestEsquecer(_Base):
    wire_classe = _WireQueRevoga

    def test_esquecer_revoga_e_limpa(self):
        self.pareado(terminal_id=TERMINAL_2, terminal_nome="Maestro")
        codigo, saida = self.rodar_maestro(["maestro-esquecer"])
        self.assertEqual(codigo, 0, saida)
        deletes = [c for m, c in self.metodos() if m == "DELETE"]
        self.assertEqual(deletes, [f"/api/devices/{self.wire.aparelho_id}"])
        self.assertNotIn(NOME_NO_COFRE, self.cofre.itens)
        self.assertFalse(self.caminhos.maestro.exists())
        self.assertNotIn(self.wire.token, saida)
        self.assertNotIn("Dispositivos", saida)              # a revogação foi confirmada: nada a fazer à mão
        # A conferência usa um pedido que exige credencial (o /api/info do Maestri é público).
        self.assertEqual(self.metodos()[-1], ("GET", "/api/workspaces"))

    def test_esquecer_sem_revogacao_confirmada_ensina(self):
        self.wire.recusas["/api/devices/"] = (404, "notFound", "Not found")
        self.pareado()
        codigo, saida = self.rodar_maestro(["maestro-esquecer"])
        self.assertEqual(codigo, 0, saida)
        self.assertIn("Dispositivos", saida)
        self.assertNotIn(NOME_NO_COFRE, self.cofre.itens)
        self.assertFalse(self.caminhos.maestro.exists())

    def test_esquecer_sem_wire_limpa_e_ensina(self):
        self.pareado()
        self.wire.fechar()
        codigo, saida = self.rodar_maestro(["maestro-esquecer"])
        self.assertEqual(codigo, 0, saida)
        self.assertNotIn(NOME_NO_COFRE, self.cofre.itens)
        self.assertFalse(self.caminhos.maestro.exists())
        self.assertIn("Dispositivos", saida)

    def test_esquecer_com_outro_programa_na_porta_nao_manda_a_credencial(self):
        self.pareado()
        codigo, saida = self.rodar_maestro(["maestro-esquecer"], quem_escuta=_quem_outro)
        self.assertEqual(codigo, 0, saida)
        self.assertEqual(self.wire.pedidos, [])
        self.assertNotIn(NOME_NO_COFRE, self.cofre.itens)
        self.assertFalse(self.caminhos.maestro.exists())
        self.assertIn("Dispositivos", saida)

    def test_esquecer_sem_nada(self):
        codigo, saida = self.rodar_maestro(["maestro-esquecer"])
        self.assertEqual(codigo, 0, saida)
        self.assertEqual(self.wire.pedidos, [])

    def test_esquecer_com_ajuste_invalido_apaga_o_arquivo(self):
        self.cofre.itens[NOME_NO_COFRE] = self.wire.token
        self.caminhos.garantir()
        self.caminhos.maestro.write_text("isto não é json", encoding="utf-8")
        codigo, saida = self.rodar_maestro(["maestro-esquecer"])
        self.assertEqual(codigo, 0, saida)
        self.assertEqual(self.wire.pedidos, [])
        self.assertNotIn(NOME_NO_COFRE, self.cofre.itens)
        self.assertFalse(self.caminhos.maestro.exists())
        self.assertIn("Dispositivos", saida)


class TestEsquecerSemRevogar(_Base):
    wire_classe = WireDeMentira                             # o DELETE responde 204, mas o token segue valendo

    def test_esquecer_com_credencial_que_ainda_vale_ensina(self):
        self.pareado(terminal_id=TERMINAL_2, terminal_nome="Maestro")
        codigo, saida = self.rodar_maestro(["maestro-esquecer"])
        self.assertEqual(codigo, 0, saida)
        self.assertIn("Dispositivos", saida)
        self.assertNotIn(NOME_NO_COFRE, self.cofre.itens)
        self.assertFalse(self.caminhos.maestro.exists())


# ----- conferir e ajuda -----

class TestConferirEAjuda(_Base):
    def _info(self, saida: str, titulo: str) -> list[str]:
        return [l for l in saida.splitlines() if l.startswith("INFO") and titulo in l]

    def test_conferir_tem_as_linhas_do_maestro(self):
        codigo, saida = self.rodar_maestro(["conferir"])
        self.assertEqual(codigo, 0, saida)
        self.assertEqual(len(self._info(saida, "Maestro: credencial no cofre")), 1, saida)
        self.assertEqual(len(self._info(saida, "Maestro: terminal escolhido")), 1, saida)
        self.assertEqual(self.wire.pedidos, [])

    def test_conferir_sem_ajuste_nao_le_o_cofre_do_maestro(self):
        # restrição global: sem dados/maestro.json, nada lê o cofre (o `conferir` está nomeado nela)
        self.cofre.itens[NOME_NO_COFRE] = self.wire.token
        codigo, saida = self.rodar_maestro(["conferir"])
        self.assertEqual(codigo, 0, saida)
        self.assertNotIn(("ler", NOME_NO_COFRE), self.cofre.chamadas)
        linha = self._info(saida, "Maestro: credencial no cofre")
        self.assertEqual(len(linha), 1, saida)
        self.assertIn("não (sem dados/maestro.json; pareie com maestro-parear)", linha[0])
        self.assertNotIn(self.wire.token, saida)

    def test_conferir_com_pareamento_diz_o_terminal_sem_rede(self):
        self.pareado(terminal_id=TERMINAL_2, terminal_nome="Maestro da Empresa")
        codigo, saida = self.rodar_maestro(["conferir"])
        self.assertEqual(codigo, 0, saida)
        self.assertIn("sim", self._info(saida, "Maestro: credencial no cofre")[0])
        self.assertIn("Maestro da Empresa", self._info(saida, "Maestro: terminal escolhido")[0])
        self.assertNotIn(self.wire.token, saida)
        self.assertEqual(self.wire.pedidos, [])

    def test_ajuda_mostra_os_comandos_do_maestro(self):
        codigo, saida = self.rodar(["--ajuda"])
        self.assertEqual(codigo, 0)
        for comando in ("maestro-parear", "maestro-preparar", "--desligar-chat", "maestro-esquecer"):
            self.assertIn(comando, saida)


# ----- arranque -----

class TestArranque(_Base):
    def iniciar(self, olhar=None, **kw):
        """Roda `iniciar --cerebro-teste --sem-janela`; `olhar(sessao)` roda no lugar de esperar o Ctrl+C."""
        visto: dict = {}
        verdadeiro = montar_sessao

        def montar(*args, **kwargs):
            visto["sessao"] = verdadeiro(*args, **kwargs)
            return visto["sessao"]

        def esperar():
            if olhar is not None:
                olhar(visto["sessao"])

        kw.setdefault("perguntar", self.perguntar)
        kw.setdefault("quem_escuta", _quem_maestri)
        kw.setdefault("ler_chave", lambda porta, tempo_s=5.0: ("127.0.0.1", IMPRESSAO))
        kw.setdefault("conectar_wire", lambda porta, chave, t: self.wire.conectar(t))
        saida = io.StringIO()
        with mock.patch("jarvis.__main__.montar_sessao", side_effect=montar), \
                contextlib.redirect_stdout(saida), contextlib.redirect_stderr(saida):
            codigo = main(["iniciar", "--cerebro-teste", "--sem-janela"], cofre=self.cofre, raiz=self.raiz,
                          perfil=self.perfil, win=WinFalso(), esperar=esperar, **kw)
        return codigo, saida.getvalue(), visto

    def test_iniciar_sem_ajuste_nao_le_o_cofre(self):
        consultas = []
        codigo, saida, _ = self.iniciar(quem_escuta=lambda porta: consultas.append(porta) or {})
        self.assertEqual(codigo, 0, saida)
        self.assertEqual(self.cofre.chamadas, [])
        self.assertEqual(consultas, [])
        self.assertEqual(self.wire.pedidos, [])

    def test_iniciar_com_ajuste_liga_o_acompanhador(self):
        self.wire.adicionar_terminal(TERMINAL_2, nome="Maestro")
        self.pareado(terminal_id=TERMINAL_2, terminal_nome="Maestro")
        vistos: dict = {}

        def olhar(sessao):
            vistos["linhas"] = [t.name for t in threading.enumerate() if t.name == "jarvis-maestro"]
            fim = time.monotonic() + 5
            while time.monotonic() < fim and sessao.maestro_visao()["estado"] == "sem_contato":
                time.sleep(0.02)
            vistos["visao"] = sessao.maestro_visao()

        codigo, saida, _ = self.iniciar(olhar)
        self.assertEqual(codigo, 0, saida)
        self.assertEqual(vistos["linhas"], ["jarvis-maestro"])
        self.assertTrue(vistos["visao"]["configurado"])
        self.assertEqual(vistos["visao"]["estado"], "livre")
        self.assertIn(("GET", f"/api/terminals/{TERMINAL_2}/chat"), self.metodos())
        self.assertEqual({p["cabecalhos"].get("authorization") for p in self.wire.pedidos},
                         {"Bearer " + self.wire.token})
        fim = time.monotonic() + 3
        while time.monotonic() < fim and any(t.name == "jarvis-maestro" for t in threading.enumerate()):
            time.sleep(0.02)
        self.assertEqual([t.name for t in threading.enumerate() if t.name == "jarvis-maestro"], [])

    def test_iniciar_com_outro_programa_na_porta(self):
        self.wire.adicionar_terminal(TERMINAL_2, nome="Maestro")
        self.pareado(terminal_id=TERMINAL_2, terminal_nome="Maestro")
        vistos: dict = {}

        def olhar(sessao):
            fim = time.monotonic() + 5
            while time.monotonic() < fim and "não é o Maestri" not in sessao.maestro_visao()["detalhe"]:
                time.sleep(0.02)
            vistos["visao"] = sessao.maestro_visao()
            vistos["linhas"] = [t.name for t in threading.enumerate() if t.name == "jarvis-maestro"]

        codigo, saida, _ = self.iniciar(olhar, quem_escuta=_quem_outro)
        self.assertEqual(codigo, 0, saida)
        # A faixa aparece e diz o motivo; nada vai ao outro programa (desenho §6, "a faixa diz qual").
        self.assertTrue(vistos["visao"]["configurado"])
        self.assertEqual(vistos["visao"]["estado"], "sem_contato")
        self.assertIn("não é o Maestri", vistos["visao"]["detalhe"])
        self.assertEqual(vistos["linhas"], ["jarvis-maestro"])
        self.assertEqual(self.wire.pedidos, [])

    def test_iniciar_antes_do_maestri_se_recupera_quando_ele_abre(self):
        self.wire.adicionar_terminal(TERMINAL_2, nome="Maestro")
        self.pareado(terminal_id=TERMINAL_2, terminal_nome="Maestro")
        quem = {"agora": lambda _porta: {}}             # o Maestri ainda não abriu
        vistos: dict = {}

        def olhar(sessao):
            fim = time.monotonic() + 5
            while time.monotonic() < fim and "Ninguém escuta" not in sessao.maestro_visao()["detalhe"]:
                time.sleep(0.02)
            vistos["antes"] = sessao.maestro_visao()
            vistos["pedidos_antes"] = list(self.wire.pedidos)
            quem["agora"] = _quem_maestri                # o dono abre o Maestri; o Jarvis segue aberto
            vistos["depois"] = sessao.maestro.atualizar()

        codigo, saida, _ = self.iniciar(olhar, quem_escuta=lambda porta: quem["agora"](porta))
        self.assertEqual(codigo, 0, saida)
        self.assertTrue(vistos["antes"]["configurado"])
        self.assertEqual(vistos["antes"]["estado"], "sem_contato")
        self.assertIn("Ninguém escuta", vistos["antes"]["detalhe"])
        self.assertEqual(vistos["pedidos_antes"], [])
        self.assertEqual(vistos["depois"]["estado"], "livre")

    def test_iniciar_com_ajuste_invalido_abre_sem_maestro(self):
        self.cofre.itens[NOME_NO_COFRE] = self.wire.token
        self.caminhos.garantir()
        self.caminhos.maestro.write_text("{}", encoding="utf-8")
        vistos: dict = {}

        def olhar(sessao):
            vistos["visao"] = sessao.maestro_visao()
            vistos["avisos"] = list(sessao.avisos)

        codigo, saida, _ = self.iniciar(olhar)
        self.assertEqual(codigo, 0, saida)
        self.assertFalse(vistos["visao"]["configurado"])
        self.assertTrue(any("Maestro" in a for a in vistos["avisos"]), vistos["avisos"])
        self.assertIn("Aviso:", saida)
        self.assertEqual(self.cofre.chamadas, [])
        self.assertEqual(self.wire.pedidos, [])


if __name__ == "__main__":
    unittest.main()
