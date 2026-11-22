"""O envio direto `@maestro`: sem modelo, sem cartão, com as garantias do portão refeitas à mão.

A sessão é a de verdade (`montar_sessao`), o cérebro é o `CerebroFalso` e o Maestro fala, pela ponte
de verdade, com o `WireDeMentira` numa porta sorteada de 127.0.0.1. Nada aqui toca o Maestri de verdade.
"""
from __future__ import annotations

import json
import threading
import time
import unittest

from jarvis import mascara
from jarvis.auditoria import Auditoria, FalhaAuditoria
from jarvis.caminhos import Caminhos
from jarvis.maestro.ajuste import Ajuste
from jarvis.maestro.servico import Maestro
from jarvis.maestro.wire import Ponte
from jarvis.sessao import Ocupado, Sessao
from tests.falso import resposta_ferramenta, resposta_texto
from tests.test_maestro_ferramentas import TERMINAL, _Base, _esperar
from tests.test_servidor import BaseServidor

LINHA_DO_ENVIO = "jarvis-maestro-envio"
OCUPADO = "Já há um envio ao Maestro em andamento."


def _linha_do_envio_viva() -> bool:
    return any(t.name == LINHA_DO_ENVIO and t.is_alive() for t in threading.enumerate())


class _AuditoriaVigiada(Auditoria):
    """Anota quantos POST o Wire já tinha recebido quando a intenção foi gravada; pode falhar de propósito."""

    def __init__(self, caminho, posts) -> None:
        super().__init__(caminho)
        self._posts = posts
        self.posts_na_intencao: list[int] = []
        self.falhar = False

    def registrar(self, evento: dict) -> None:
        if evento.get("fase") == "intencao":
            if self.falhar:
                raise FalhaAuditoria("disco cheio (de mentira)")
            self.posts_na_intencao.append(len(self._posts()))
        super().registrar(evento)


class _BaseDireto(_Base):
    def maestro_com(self, auditoria: Auditoria) -> Maestro:
        ponte = Ponte(credencial=lambda: self.wire.token, conectar=self.wire.conectar,
                      registrar_segredo=lambda valor: None, tempo_s=2.0, tempo_envio_s=2.0)
        return Maestro(ajuste=Ajuste(porta=self.wire.porta, terminal_id=TERMINAL, terminal_nome="Maestro"),
                       ponte=ponte, auditoria=auditoria, mascarar=mascara.mascarar,
                       dormir=lambda s: time.sleep(0.01))

    @staticmethod
    def _finais(eventos: list[dict]) -> list[dict]:
        return [e["dados"] for e in eventos
                if e["tipo"] == "maestro_envio" and e["dados"]["situacao"] != "enviando"]

    def direto(self, sessao: Sessao, texto: str, depois: int = 0) -> dict:
        """Manda `texto` pela sessão, espera o `maestro_envio` final e a linha do envio terminar."""
        ident = sessao.enviar(texto)
        self.assertTrue(ident.startswith("maestro-"), ident)
        eventos = self.ate(sessao, lambda ev: bool(self._finais(ev)), depois)
        self.assertTrue(_esperar(lambda: not _linha_do_envio_viva(), 5.0))
        return self._finais(eventos)[-1]

    def maestro_livre_de_novo(self) -> None:
        self.wire.responder(TERMINAL, "ok")          # a fala final deixa o Maestro livre outra vez


class TestPrefixo(_BaseDireto):
    def test_prefixo_vale_no_comeco(self):
        s = self.criar([resposta_texto("Não sei."), resposta_texto("Não sei.")], maestro=self.novo_maestro())
        cerebro = self.cerebros[-1]

        # No meio da frase, ou colado em outra palavra, não vale: vai ao cérebro, e não ao Wire.
        seq = 0
        for texto in ("@maestros oi", "fale com @maestro agora"):
            with self.subTest(texto=texto):
                ident = s.enviar(texto)
                self.assertFalse(ident.startswith("maestro-"), ident)
                seq = self.fim(s, seq)[-1]["seq"]
        self.assertEqual(len(cerebro.pedidos), 2)
        vistos = json.dumps([p["mensagens"] for p in cerebro.pedidos], ensure_ascii=False)
        self.assertIn("@maestros oi", vistos)
        self.assertIn("fale com @maestro agora", vistos)
        self.assertEqual(self.wire.pedidos, [])

        # Sozinho, recusa sem tocar em nada.
        with self.assertRaises(ValueError) as erro:
            s.enviar("@maestro")
        self.assertEqual(str(erro.exception), "Escreva a mensagem depois de @maestro.")
        self.assertEqual(self.wire.pedidos, [])

        # No começo, com espaço, dois-pontos ou quebra de linha, em qualquer caixa: o resto vai ao Wire.
        for texto in ("@maestro oi", "@Maestro: oi", "@MAESTRO\noi"):
            with self.subTest(texto=texto):
                antes = len(self.posts())
                final = self.direto(s, texto, s.eventos(0, 0)["seq"])
                self.assertEqual(final["situacao"], "entregue", final)
                self.assertEqual(len(self.posts()), antes + 1)
                self.assertEqual(self.posts()[-1]["corpo"]["text"], "oi")
                self.maestro_livre_de_novo()
        self.assertEqual(len(cerebro.pedidos), 2)          # nenhum dos diretos chamou o cérebro

    def test_quebra_de_linha_no_direto(self):
        s = self.criar([], maestro=self.novo_maestro())
        final = self.direto(s, "@maestro linha1\nlinha2")
        self.assertEqual(final["situacao"], "entregue", final)
        self.assertEqual([p["corpo"]["text"] for p in self.posts()], ["linha1\nlinha2"])


class TestDireto(_BaseDireto):
    def test_direto_nao_passa_pelo_modelo_nem_pela_memoria(self):
        s = self.criar([], maestro=self.novo_maestro())
        final = self.direto(s, "@maestro PALAVRA-RARA-5512")
        self.assertEqual(final["situacao"], "entregue", final)
        self.assertEqual(self.posts()[0]["corpo"]["text"], "PALAVRA-RARA-5512")
        self.assertEqual(self.cerebros[-1].pedidos, [])
        self.assertEqual(s._memoria.buscar("5512"), [])
        self.assertEqual(s._memoria.buscar("PALAVRA RARA"), [])
        self.assertEqual(s._historico, [])
        estado = s.estado()
        self.assertEqual(estado["gasto_sessao_usd"], 0)
        self.assertFalse(estado["ocupado"])
        tipos = {e["tipo"] for e in s.eventos(0, 0)["eventos"]}
        self.assertNotIn("tarefa_inicio", tipos)
        self.assertNotIn("custo", tipos)

    def test_direto_com_tarefa_em_curso(self):
        solta = threading.Event()
        s = self.criar([lambda _m: (solta.wait(5), resposta_texto("Feito."))[1]], maestro=self.novo_maestro())
        self.addCleanup(solta.set)                          # roda antes de encerrar a sessão
        tarefa = s.enviar("Uma tarefa demorada")
        self.assertTrue(_esperar(lambda: len(self.cerebros[-1].pedidos) == 1))
        self.assertTrue(s.estado()["ocupado"])

        final = self.direto(s, "@maestro oi")
        self.assertEqual(final["situacao"], "entregue", final)
        self.assertEqual(len(self.posts()), 1)
        self.assertTrue(s.estado()["ocupado"])              # a tarefa continua
        self.assertFalse(s._parado.is_set())

        solta.set()
        eventos = self.fim(s)
        fins = self.dados_de(eventos, "tarefa_fim")
        self.assertEqual([f["tarefa_id"] for f in fins], [tarefa])
        self.assertEqual(len(self.cerebros[-1].pedidos), 1)

    def test_direto_recusado_com_cartao_do_maestro_aberto(self):
        s = self.criar([resposta_ferramenta("maestro_enviar", {"texto": "Como está o projeto X?"}),
                        resposta_texto("Não mandei.")], maestro=self.novo_maestro())
        pedido, seq = self.pedir(s, "Pergunte ao Maestro como anda aquilo")
        with self.assertRaises(Ocupado) as erro:
            s.enviar("@maestro oi")
        self.assertEqual(str(erro.exception), OCUPADO)
        self.assertFalse(_linha_do_envio_viva())
        self.assertTrue(s.confirmar(pedido["id"], False))
        self.fim(s, seq)
        self.assertEqual(self.posts(), [])

    def test_direto_recusado_com_outro_direto_vivo(self):
        self.wire.atrasos = {"/prompt": 0.5}
        s = self.criar([], maestro=self.novo_maestro())
        s.enviar("@maestro primeira")
        self.assertTrue(_esperar(lambda: len(self.posts()) == 1))
        with self.assertRaises(Ocupado) as erro:
            s.enviar("@maestro segunda")
        self.assertEqual(str(erro.exception), OCUPADO)
        final = self._finais(self.ate(s, lambda ev: bool(self._finais(ev))))[-1]
        self.assertEqual(final["situacao"], "entregue", final)
        self.assertTrue(_esperar(lambda: not _linha_do_envio_viva()))
        self.assertEqual([p["corpo"]["text"] for p in self.posts()], ["primeira"])

    def test_direto_recusado_depois_de_encerrar(self):
        s = self.criar([], maestro=self.novo_maestro())
        s.encerrar()
        with self.assertRaises(Ocupado):
            s.enviar("@maestro oi")
        self.assertFalse(_linha_do_envio_viva())
        self.assertEqual(self.posts(), [])

    def test_direto_respeita_observar_e_simulacao(self):
        s = self.criar([], maestro=self.novo_maestro())
        s.definir_modo("observar")
        final = self.direto(s, "@maestro oi")
        self.assertEqual(final["situacao"], "recusado", final)
        self.assertIn("observar", final["motivo"])
        s.definir_modo("supervisionado")
        s.definir_simulacao(True)
        final = self.direto(s, "@maestro oi", s.eventos(0, 0)["seq"])
        self.assertEqual(final["situacao"], "simulado", final)
        self.assertEqual(self.posts(), [])
        self.assertEqual(self.wire.pedidos, [])

    def test_direto_grava_o_log_antes_e_sem_o_texto(self):
        caminho = Caminhos.de(self.raiz).auditoria
        auditoria = _AuditoriaVigiada(caminho, self.posts)
        s = self.criar([], maestro=self.maestro_com(auditoria))

        # Log que não grava: recusa, nada sai.
        auditoria.falhar = True
        final = self.direto(s, "@maestro PALAVRA-RARA-6631")
        self.assertEqual(final["situacao"], "recusado", final)
        self.assertIn("log", final["motivo"])
        self.assertEqual(self.posts(), [])

        # Log que grava: a intenção entra antes do POST, sem o texto.
        auditoria.falhar = False
        final = self.direto(s, "@maestro PALAVRA-RARA-6631", s.eventos(0, 0)["seq"])
        self.assertEqual(final["situacao"], "entregue", final)
        self.assertEqual(len(self.posts()), 1)
        self.assertEqual(auditoria.posts_na_intencao, [0])
        linhas = caminho.read_text(encoding="utf-8").splitlines()
        for linha in linhas:
            self.assertNotIn("6631", linha)
            self.assertNotIn("PALAVRA", linha)
        registros = [json.loads(l) for l in linhas]
        intencoes = [r for r in registros if r.get("fase") == "intencao"]
        self.assertEqual(len(intencoes), 1)
        self.assertEqual(intencoes[0]["ferramenta"], "maestro_direto")
        self.assertIn(f"{len('PALAVRA-RARA-6631')} caracteres", intencoes[0]["frase"])
        resultados = [r for r in registros if r.get("fase") == "resultado"]
        self.assertEqual([(r["id"], r["resultado"]) for r in resultados], [(intencoes[0]["id"], "entregue")])

    def test_parar_antes_do_envio_direto(self):
        self.wire.atrasos = {"/chat": 0.3}
        s = self.criar([], maestro=self.novo_maestro())
        ident = s.enviar("@maestro oi")
        self.assertTrue(ident.startswith("maestro-"), ident)
        self.assertTrue(_esperar(lambda: any(p["caminho"].endswith("/chat") for p in self.wire.pedidos)))
        s.parar()
        final = self._finais(self.ate(s, lambda ev: bool(self._finais(ev))))[-1]
        self.assertEqual(final["situacao"], "recusado", final)
        self.assertIn("Parado", final["motivo"])
        self.assertTrue(_esperar(lambda: not _linha_do_envio_viva()))
        self.assertEqual(self.posts(), [])

    def test_encerrar_espera_o_envio(self):
        self.wire.atrasos = {"/prompt": 0.5}
        s = self.criar([], maestro=self.novo_maestro())
        s.enviar("@maestro oi")
        self.assertTrue(_esperar(lambda: len(self.posts()) == 1))   # o POST saiu e o Wire ainda não respondeu
        s.encerrar()
        self.assertFalse(_linha_do_envio_viva())
        finais = self._finais(s.eventos(0, 0)["eventos"])
        self.assertEqual([f["situacao"] for f in finais], ["entregue"])
        self.assertEqual(len(self.posts()), 1)

    def test_encerrar_com_wire_lento_depois_do_post(self):
        # Restrição Global: a linha do envio morre em até 3 s depois de encerrar(). O POST já saiu e as
        # leituras da procura da entrega demoram mais que a ponte espera: o envio para de procurar e
        # termina em dúvida, sem esperar as dez voltas.
        ponte = Ponte(credencial=lambda: self.wire.token, conectar=self.wire.conectar,
                      registrar_segredo=lambda valor: None, tempo_s=1.0, tempo_envio_s=2.0)
        maestro = Maestro(ajuste=Ajuste(porta=self.wire.porta, terminal_id=TERMINAL, terminal_nome="Maestro"),
                          ponte=ponte, auditoria=Auditoria(Caminhos.de(self.raiz).auditoria),
                          mascarar=mascara.mascarar, dormir=lambda s: time.sleep(0.01))
        self.wire.atrasos = {"/prompt": 0.5}
        s = self.criar([], maestro=maestro)
        s.enviar("@maestro oi")
        self.assertTrue(_esperar(lambda: len(self.posts()) == 1))   # o POST saiu e o Wire ainda não respondeu
        self.wire.atrasos = {"/prompt": 0.5, "/chat": 3.5}          # daqui em diante toda leitura estoura
        s.encerrar()
        self.assertFalse(_linha_do_envio_viva())
        finais = self._finais(s.eventos(0, 0)["eventos"])
        self.assertEqual([f["situacao"] for f in finais], ["duvida"])
        self.assertEqual(len(self.posts()), 1)

    def _maestro_nos_padroes(self) -> Maestro:
        """A ponte com os prazos de produção (leitura 5 s, POST 30 s) e a pausa de verdade."""
        ponte = Ponte(credencial=lambda: self.wire.token, conectar=self.wire.conectar,
                      registrar_segredo=lambda valor: None)
        self.assertEqual((ponte.tempo_s, ponte.tempo_envio_s), (5.0, 30.0))
        return Maestro(ajuste=Ajuste(porta=self.wire.porta, terminal_id=TERMINAL, terminal_nome="Maestro"),
                       ponte=ponte, auditoria=Auditoria(Caminhos.de(self.raiz).auditoria),
                       mascarar=mascara.mascarar)

    def _encerrar_no_prazo(self, s: Sessao) -> None:
        inicio = time.monotonic()
        s.encerrar()
        self.assertLessEqual(time.monotonic() - inicio, 3.5)
        self.assertFalse(_linha_do_envio_viva())

    def test_encerrar_com_post_atrasado_nos_padroes(self):
        # Restrição Global: o POST está em voo (o Wire demora mais que os 3 s de espera) e a ponte espera
        # até 30 s. encerrar() corta o pedido: a linha morre antes de encerrar() voltar, e o envio dá dúvida.
        self.wire.atrasos = {"/prompt": 4.0}
        s = self.criar([], maestro=self._maestro_nos_padroes())
        s.enviar("@maestro oi")
        self.assertTrue(_esperar(lambda: len(self.posts()) == 1))   # o POST saiu e o Wire ainda não respondeu
        self._encerrar_no_prazo(s)
        finais = self._finais(s.eventos(0, 0)["eventos"])
        self.assertEqual([f["situacao"] for f in finais], ["duvida"])
        self.assertEqual(len(self.posts()), 1)

    def test_encerrar_com_leitura_lenta_na_procura_nos_padroes(self):
        # Restrição Global: o POST voltou e a leitura da procura da entrega está em curso, mais lenta que os
        # 3 s de espera, mas dentro dos 5 s da ponte. encerrar() corta a leitura e o envio dá dúvida.
        s = self.criar([], maestro=self._maestro_nos_padroes())
        s.enviar("@maestro oi")
        self.assertTrue(_esperar(lambda: len(self.posts()) == 1))
        self.wire.atrasos = {"/chat": 4.0}

        def leitura_depois_do_post() -> bool:
            caminhos = [p["caminho"] for p in self.wire.pedidos]
            depois = caminhos[caminhos.index(self.posts()[0]["caminho"]) + 1:]
            return any(c.endswith("/chat") for c in depois)

        self.assertTrue(_esperar(leitura_depois_do_post, 5.0))
        self._encerrar_no_prazo(s)
        finais = self._finais(s.eventos(0, 0)["eventos"])
        self.assertEqual([f["situacao"] for f in finais], ["duvida"])
        self.assertEqual(len(self.posts()), 1)


class TestRotaMaestro(BaseServidor):
    def test_rota_maestro(self):
        status, resposta, dados = self.get("/api/maestro")
        self.assertEqual(status, 200)
        self.assertEqual(resposta.getheader("Content-Type"), "application/json; charset=utf-8")
        corpo = self.json_de(dados)
        self.assertEqual(set(corpo), {"configurado", "estado", "detalhe", "falas"})
        self.assertEqual(corpo, self.sessao.retornos["maestro_visao"])
        self.assertEqual(self.sessao.chamadas, [("maestro_visao",)])

        status, _, _ = self.pedir("GET", "/api/maestro", self.H(**{"X-Jarvis-Token": None}))
        self.assertEqual(status, 401)
        self.assertEqual(self.sessao.chamadas, [("maestro_visao",)])
        status, _, _ = self.post("/api/maestro", {})
        self.assertEqual(status, 405)


if __name__ == "__main__":
    unittest.main()
