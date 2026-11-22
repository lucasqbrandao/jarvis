"""As três ferramentas do Maestro e a ligação com o portão, o laço e a sessão.

A sessão é montada com `montar_sessao(..., maestro=Maestro(...))`, o cérebro é o `CerebroFalso` e o
Maestro fala, pela ponte de verdade, com o `WireDeMentira` (HTTP simples numa porta sorteada de
127.0.0.1). Nada aqui toca a porta do Maestri de verdade.
"""
from __future__ import annotations

import json
import tempfile
import threading
import time
import unittest
from pathlib import Path

from jarvis import mascara
from jarvis.auditoria import Auditoria
from jarvis.caminhos import Caminhos
from jarvis.config import Config
from jarvis.ferramentas import TABELA_V1, maestro_ft
from jarvis.maestro.ajuste import Ajuste
from jarvis.maestro.crivo import MARCA_MODELO
from jarvis.maestro.servico import _ESPERA_DA_ENTREGA_S, _FOLGA_DO_PRAZO_S, Maestro
from jarvis.maestro.wire import Ponte
from jarvis.montagem import montar_sessao
from jarvis.sessao import Sessao
from jarvis.tipos import ChamadaFerramenta, Ferramenta, Resposta, Uso
from tests.falso import CerebroFalso, resposta_ferramenta, resposta_texto
from tests.test_laco import SEM_ARGS, historico_antigo
from tests.test_laco import Base as BaseLaco
from tests.win_falso import WinFalso
from tests.wire_falso import WireDeMentira

TERMINAL = "term-maestro-01"
PREFIXO = "Enviar ao Maestro: "


class Relogio:
    """Relógio manual da sessão: só anda quando o teste manda."""

    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t


def _esperar(condicao, limite_s: float = 5.0) -> bool:
    fim = time.monotonic() + limite_s
    while time.monotonic() < fim:
        if condicao():
            return True
        time.sleep(0.01)
    return False


def _linhas_do_maestro() -> list[str]:
    return [t.name for t in threading.enumerate() if t.name.startswith("jarvis-maestro")]


class _Base(unittest.TestCase):
    def _sem_threads_do_jarvis(self) -> None:
        fim = time.monotonic() + 3
        vivas: list[str] = []
        while time.monotonic() < fim:
            vivas = [t.name for t in threading.enumerate() if t.name.startswith(("jarvis-", "teste-"))]
            if not vivas:
                return
            time.sleep(0.05)
        self.fail(f"threads ainda vivas depois do teste: {vivas}")

    def setUp(self) -> None:
        self.addCleanup(self._sem_threads_do_jarvis)        # o primeiro registrado roda por último
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.raiz = self.base / "raiz"
        self.perfil = self.base / "perfil"
        for p in (self.raiz, self.perfil):
            p.mkdir()
        self.relogio = Relogio()
        self.wire = WireDeMentira()
        self.addCleanup(self.wire.fechar)                   # roda depois de encerrar a sessão
        self.wire.adicionar_terminal(TERMINAL)
        self.cerebros: list[CerebroFalso] = []

    def novo_maestro(self, *, tempo_envio_s: float = 2.0) -> Maestro:
        ponte = Ponte(credencial=lambda: self.wire.token, conectar=self.wire.conectar,
                      registrar_segredo=lambda valor: None, tempo_s=2.0, tempo_envio_s=tempo_envio_s)
        return Maestro(ajuste=Ajuste(porta=self.wire.porta, terminal_id=TERMINAL, terminal_nome="Maestro"),
                       ponte=ponte, auditoria=Auditoria(Caminhos.de(self.raiz).auditoria),
                       mascarar=mascara.mascarar, dormir=lambda s: time.sleep(0.01))

    def criar(self, roteiro: list, *, maestro: Maestro | None, config: Config | None = None) -> Sessao:
        cerebro = CerebroFalso(roteiro)
        self.cerebros.append(cerebro)
        sessao = montar_sessao(
            Caminhos.de(self.raiz), config or Config(), cerebro=cerebro, cerebro_resumo=None,
            win=WinFalso(), perfil=self.perfil, nome_do_cerebro="falso", relogio=self.relogio,
            executar_comando=lambda _args: 0, maestro=maestro)
        self.addCleanup(sessao.encerrar)
        return sessao

    # ----- espera por eventos -----

    def ate(self, sessao: Sessao, predicado, depois: int = 0, limite_s: float = 10.0) -> list[dict]:
        coletados: list[dict] = []
        seq = depois
        fim = time.monotonic() + limite_s
        while time.monotonic() < fim:
            r = sessao.eventos(seq, 0.5)
            coletados += r["eventos"]
            seq = r["seq"]
            if predicado(coletados):
                return coletados
        self.fail("tempo esgotado; eventos vistos: " + ", ".join(e["tipo"] for e in coletados))

    def ate_tipo(self, sessao: Sessao, tipo: str, depois: int = 0) -> list[dict]:
        return self.ate(sessao, lambda ev: any(e["tipo"] == tipo for e in ev), depois)

    def fim(self, sessao: Sessao, depois: int = 0) -> list[dict]:
        """Espera o tarefa_fim e o evento estado que vem depois dele."""
        def pronto(ev):
            tipos = [e["tipo"] for e in ev]
            return "tarefa_fim" in tipos and "estado" in tipos[tipos.index("tarefa_fim"):]
        return self.ate(sessao, pronto, depois)

    def pedir(self, sessao: Sessao, texto: str) -> tuple[dict, int]:
        """Envia a mensagem, espera o cartão e deixa passar 1 s no relógio (a aprovação amadurece)."""
        sessao.enviar(texto)
        eventos = self.ate_tipo(sessao, "confirmacao_pedida")
        self.relogio.t += 1.0
        dados = next(e for e in eventos if e["tipo"] == "confirmacao_pedida")["dados"]
        return dados, eventos[-1]["seq"]

    @staticmethod
    def dados_de(eventos: list[dict], tipo: str) -> list[dict]:
        return [e["dados"] for e in eventos if e["tipo"] == tipo]

    def posts(self) -> list[dict]:
        return [p for p in self.wire.pedidos if p["metodo"] == "POST"]

    def resultados_ao_modelo(self, cerebro: CerebroFalso, pedido: int = 1) -> list[dict]:
        """Os tool_result que o cérebro recebeu no pedido número `pedido` (contando do zero)."""
        ultima = cerebro.pedidos[pedido]["mensagens"][-1]
        return [b for b in ultima["content"] if b.get("type") == "tool_result"]


class TestRegistro(_Base):
    def test_as_tres_existem_mesmo_sem_preparo(self):
        s = self.criar([], maestro=None)
        nomes = [f.nome for f in s.portao.ferramentas()]
        self.assertEqual(len(nomes), 15)
        self.assertEqual(nomes, list(TABELA_V1))
        self.assertEqual(nomes[-3:], ["maestro_estado", "maestro_ler", "maestro_enviar"])
        r = s.portao.rodar("maestro_estado", {}, tarefa_id="t1")
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["saida"]["estado"], "sem_contato")
        self.assertEqual(self.wire.pedidos, [])

    def test_sessao_expoe_o_maestro(self):
        maestro = self.novo_maestro()
        s = self.criar([], maestro=maestro)
        self.assertIs(s.maestro, maestro)
        self.assertEqual(s.maestro_visao(), maestro.visao())
        self.assertTrue(s.maestro_visao()["configurado"])

    def test_eventos_do_maestro_vao_para_a_sessao(self):
        s = self.criar([], maestro=self.novo_maestro())
        s.maestro.atualizar()
        estados = self.dados_de(self.ate_tipo(s, "maestro_estado"), "maestro_estado")
        self.assertEqual(estados[-1]["estado"], "livre")

    @staticmethod
    def _enviar_de(maestro: Maestro) -> Ferramenta:
        ferramentas = maestro_ft.criar(maestro, modo=lambda: "supervisionado", simulacao=lambda: False)
        return next(f for f in ferramentas if f.nome == "maestro_enviar")

    def test_prazo_do_envio_cobre_os_passos_do_envio(self):
        # Desenho §228: o prazo do portão é maior que a soma dos passos do envio. O último ponto de volta
        # cai até (40 - folga) s depois do início; o POST leva até tempo_envio_s; a procura da entrega leva
        # até a espera, mais uma pausa de 1 s e uma leitura (tempo_s) que começou antes do fim da espera.
        auditoria = Auditoria(Caminhos.de(self.raiz).auditoria)
        for tempo_s, tempo_envio_s in ((5.0, 30.0), (2.0, 2.0), (5.0, 60.0)):   # o padrão da Ponte vem primeiro
            with self.subTest(tempo_s=tempo_s, tempo_envio_s=tempo_envio_s):
                ponte = Ponte(credencial=lambda: self.wire.token, conectar=self.wire.conectar,
                              registrar_segredo=lambda valor: None, tempo_s=tempo_s, tempo_envio_s=tempo_envio_s)
                maestro = Maestro(ajuste=Ajuste(porta=self.wire.porta, terminal_id=TERMINAL, terminal_nome="Maestro"),
                                  ponte=ponte, auditoria=auditoria, mascarar=mascara.mascarar)
                soma = (40.0 - _FOLGA_DO_PRAZO_S) + tempo_envio_s + _ESPERA_DA_ENTREGA_S + 1.0 + tempo_s
                prazo = self._enviar_de(maestro).prazo_s
                self.assertGreater(prazo, soma)
                self.assertGreaterEqual(prazo, 45.0)
        sem_ponte = Maestro(ajuste=None, ponte=None, auditoria=auditoria, mascarar=mascara.mascarar)
        self.assertEqual(self._enviar_de(sem_ponte).prazo_s, 45.0)

    def test_enviar_nao_e_abandonado_pelo_parar(self):
        maestro = self.novo_maestro()
        self.assertIs(self._enviar_de(maestro).espera_no_parar, True)
        ferramentas = maestro_ft.criar(maestro, modo=lambda: "supervisionado", simulacao=lambda: False)
        self.assertEqual([f.nome for f in ferramentas if f.espera_no_parar], ["maestro_enviar"])


class TestSemPreparo(_Base):
    def test_enviar_sem_preparo_nao_abre_cartao(self):
        s = self.criar([resposta_ferramenta("maestro_enviar", {"texto": "Como está o projeto X?"}),
                        resposta_texto("Não está preparado.")], maestro=None)
        s.enviar("Pergunte ao Maestro como anda aquilo")
        eventos = self.fim(s)
        self.assertNotIn("confirmacao_pedida", [e["tipo"] for e in eventos])
        fim = self.dados_de(eventos, "ferramenta_fim")[-1]
        self.assertFalse(fim["ok"], fim)
        retorno = self.resultados_ao_modelo(self.cerebros[-1])[0]
        self.assertIs(retorno["is_error"], True)
        self.assertIn("não está preparado", retorno["content"])
        self.assertEqual(self.wire.pedidos, [])

    def test_ler_sem_preparo_nao_vira_a_pagina(self):
        s = self.criar([resposta_ferramenta("maestro_ler", {}), resposta_texto("Não está preparado.")],
                       maestro=None)
        s.enviar("O que o Maestro disse?")
        eventos = self.fim(s)
        retorno = self.resultados_ao_modelo(self.cerebros[-1])[0]
        self.assertIs(retorno["is_error"], True)
        self.assertIn("não está preparado", retorno["content"])
        avisos = [d["texto"] for d in self.dados_de(eventos, "aviso")]
        self.assertFalse(any("página nova" in a for a in avisos), avisos)
        self.assertNotEqual(s._historico, [])                           # a página não virou


class TestEnviar(_Base):
    def test_cartao_mostra_exatamente_o_que_sai(self):
        s = self.criar([resposta_ferramenta("maestro_enviar", {"texto": "Como está o projeto X?"}),
                        resposta_texto("Mandei.")], maestro=self.novo_maestro())
        pedido, seq = self.pedir(s, "Pergunte ao Maestro como anda aquilo")
        self.assertEqual(pedido["frase"], PREFIXO + MARCA_MODELO + "Como está o projeto X?")
        self.assertEqual(pedido["risco"], "R")
        self.assertEqual(self.posts(), [])                  # nada sai antes da confirmação
        self.assertTrue(s.confirmar(pedido["id"], True))
        eventos = self.fim(s, seq)
        self.assertEqual(len(self.posts()), 1)
        self.assertEqual(self.posts()[0]["corpo"]["text"], pedido["frase"][len(PREFIXO):])
        fim = self.dados_de(eventos, "ferramenta_fim")[-1]
        self.assertTrue(fim["ok"], fim)
        retorno = self.resultados_ao_modelo(self.cerebros[-1])[0]
        self.assertIs(retorno["is_error"], False)
        self.assertIn("entregue", retorno["content"])

    def test_texto_que_o_cartao_nao_mostraria_e_recusado_sem_cartao(self):
        s = self.criar([resposta_ferramenta("maestro_enviar", {"texto": "a​b"}, id="tu_1"),
                        resposta_ferramenta("maestro_enviar", {"texto": "linha1\nlinha2"}, id="tu_2"),
                        resposta_texto("Não consegui.")], maestro=self.novo_maestro())
        s.enviar("Mande isso ao Maestro")
        eventos = self.fim(s)
        self.assertNotIn("confirmacao_pedida", [e["tipo"] for e in eventos])
        fins = self.dados_de(eventos, "ferramenta_fim")
        self.assertEqual(len(fins), 2)
        for fim in fins:
            self.assertFalse(fim["ok"], fim)
        cerebro = self.cerebros[-1]
        for pedido in (1, 2):
            retorno = self.resultados_ao_modelo(cerebro, pedido)[0]
            self.assertIs(retorno["is_error"], True)
        self.assertEqual(self.posts(), [])
        self.assertEqual(self.wire.pedidos, [])

    def test_recusar_o_cartao_nao_envia(self):
        s = self.criar([resposta_ferramenta("maestro_enviar", {"texto": "Como está o projeto X?"}),
                        resposta_texto("Não mandei.")], maestro=self.novo_maestro())
        pedido, seq = self.pedir(s, "Pergunte ao Maestro como anda aquilo")
        self.assertTrue(s.confirmar(pedido["id"], False))
        eventos = self.fim(s, seq)
        self.assertFalse(self.dados_de(eventos, "ferramenta_fim")[-1]["ok"])
        self.assertEqual(self.posts(), [])

    def test_log_da_ferramenta_nao_tem_o_texto(self):
        s = self.criar([resposta_ferramenta("maestro_enviar", {"texto": "Como está o projeto X?"}),
                        resposta_texto("Mandei.")], maestro=self.novo_maestro())
        pedido, seq = self.pedir(s, "Pergunte ao Maestro como anda aquilo")
        self.assertTrue(s.confirmar(pedido["id"], True))
        self.fim(s, seq)
        self.assertEqual(len(self.posts()), 1)
        linhas = Caminhos.de(self.raiz).auditoria.read_text(encoding="utf-8").splitlines()
        self.assertTrue(linhas)
        for linha in linhas:
            self.assertNotIn("projeto X", linha)
        intencoes = [json.loads(l) for l in linhas
                     if json.loads(l).get("fase") == "intencao" and json.loads(l).get("ferramenta") == "maestro_enviar"]
        self.assertEqual(len(intencoes), 1)
        self.assertIn("caracteres", intencoes[0]["frase"])
        # O resultado do serviço leva a marca do envio, para achá-lo no histórico do Maestri.
        marca = self.posts()[0]["corpo"]["clientMessageId"]
        com_a_marca = [json.loads(l) for l in linhas if json.loads(l).get("id") == marca]
        self.assertEqual([(l["fase"], l["ferramenta"], l["resultado"]) for l in com_a_marca],
                         [("resultado", "maestro_enviar", "entregue")])

    def test_duvida_volta_como_erro_sem_convite_a_repetir(self):
        self.wire.atrasos = {"/prompt": 0.6}                 # a ponte desiste em 0,3 s, depois do POST
        s = self.criar([resposta_ferramenta("maestro_enviar", {"texto": "Como está o projeto X?"}),
                        resposta_texto("Não sei se chegou.")], maestro=self.novo_maestro(tempo_envio_s=0.3))
        pedido, seq = self.pedir(s, "Pergunte ao Maestro como anda aquilo")
        self.assertTrue(s.confirmar(pedido["id"], True))
        self.fim(s, seq)
        self.assertEqual(len(self.posts()), 1)
        retorno = self.resultados_ao_modelo(self.cerebros[-1])[0]
        self.assertIs(retorno["is_error"], True)
        self.assertIn("Não mande de novo", retorno["content"])

    def test_parar_durante_o_post_nao_vira_parado(self):
        # Review Focus 2 na ligação com o portão: o POST já saiu quando o dono aperta Parar.
        self.wire.atrasos = {"/prompt": 0.8}
        s = self.criar([resposta_ferramenta("maestro_enviar", {"texto": "Como está o projeto X?"}),
                        resposta_texto("não deveria chegar")], maestro=self.novo_maestro())
        pedido, seq = self.pedir(s, "Pergunte ao Maestro como anda aquilo")
        self.assertTrue(s.confirmar(pedido["id"], True))
        self.assertTrue(_esperar(lambda: len(self.posts()) == 1))   # o Wire recebeu e ainda não respondeu
        s.parar()
        eventos = self.fim(s, seq)
        self.assertEqual(len(self.posts()), 1)
        fim = [d for d in self.dados_de(eventos, "ferramenta_fim") if d["nome"] == "maestro_enviar"][-1]
        self.assertNotIn("parado", fim["resumo"].lower())
        self.assertTrue(fim["ok"], fim)                                # o Wire de mentira registra a fala
        self.assertEqual(len(self.cerebros[-1].pedidos), 1)            # depois do Parar o modelo não é chamado
        retornos = [b for m in s._historico if m["role"] == "user" and isinstance(m["content"], list)
                    for b in m["content"] if isinstance(b, dict) and b.get("type") == "tool_result"]
        self.assertEqual(len(retornos), 1)                             # o que o modelo lê na próxima tarefa
        self.assertIs(retornos[0]["is_error"], False)
        self.assertIn("entregue", retornos[0]["content"])
        self.assertNotIn("parado", retornos[0]["content"])

    def test_simulacao_nao_envia(self):
        s = self.criar([resposta_ferramenta("maestro_enviar", {"texto": "Como está o projeto X?"}),
                        resposta_texto("Simulei.")], maestro=self.novo_maestro(), config=Config(simulacao=True))
        pedido, seq = self.pedir(s, "Pergunte ao Maestro como anda aquilo")
        self.assertTrue(pedido["simulacao"])
        self.assertTrue(s.confirmar(pedido["id"], True))
        eventos = self.fim(s, seq)
        self.assertEqual(self.dados_de(eventos, "ferramenta_fim")[-1]["resumo"], "simulado")
        retorno = self.resultados_ao_modelo(self.cerebros[-1])[0]
        self.assertIn("SIMULAÇÃO: nada foi feito de verdade", retorno["content"])
        self.assertEqual(self.wire.pedidos, [])


class TestLer(_Base):
    def test_ler_nao_fica_na_memoria(self):
        self.wire.responder(TERMINAL, "O projeto anda bem. PALAVRA-RARA-7391")
        s = self.criar([resposta_ferramenta("maestro_ler", {}),
                        resposta_texto("O Maestro escreveu PALAVRA-RARA-7391.")], maestro=self.novo_maestro())
        s.enviar("Leia o Maestro, controle 5528")
        eventos = self.fim(s)
        retorno = self.resultados_ao_modelo(self.cerebros[-1])[0]
        self.assertIn("PALAVRA-RARA-7391", retorno["content"])        # o modelo leu a fala
        self.assertNotIn("aviso_pagina", retorno["content"])
        self.assertNotIn("página nova", retorno["content"])
        self.assertEqual(s._historico, [])
        self.assertTrue(s._memoria.buscar("5528"))                      # a busca acha o que foi gravado
        self.assertEqual(s._memoria.buscar("7391"), [])
        self.assertEqual(s._memoria.buscar("PALAVRA RARA"), [])
        avisos = [d["texto"] for d in self.dados_de(eventos, "aviso")]
        self.assertTrue(any("comecei uma página nova" in a for a in avisos), avisos)
        for aviso in avisos:
            self.assertNotIn("esqueci", aviso.lower())


    def test_ler_cabe_no_resultado_e_traz_a_fala_mais_nova(self):
        # O laço corta o resultado de uma ferramenta em 6.000 caracteres pelo fim: as falas mais velhas
        # não podem empurrar a resposta nova para fora.
        for i in range(11):
            self.wire.responder(TERMINAL, f"fala antiga {i:02d} " + "x" * 1400)
        self.wire.responder(TERMINAL, "RESPOSTA-NOVA-8812")
        s = self.criar([resposta_ferramenta("maestro_ler", {}), resposta_texto("Li.")], maestro=self.novo_maestro())
        s.enviar("O que o Maestro disse?")
        self.fim(s)
        conteudo = self.resultados_ao_modelo(self.cerebros[-1])[0]["content"]
        dados = json.loads(conteudo)                                     # chegou inteiro, sem corte
        falas = [f["texto"] for f in dados["saida"]["falas"]]
        self.assertEqual(falas[-1], "RESPOSTA-NOVA-8812")
        self.assertGreater(len(falas), 1)
        self.assertEqual(falas[:-1], sorted(falas[:-1]))                 # em ordem, da mais velha à mais nova
        self.assertTrue(falas[-2].startswith("fala antiga 10"))

    def test_ler_traz_a_fala_mais_nova_mesmo_enorme(self):
        self.wire.responder(TERMINAL, "fala antiga")
        self.wire.responder(TERMINAL, "\x01" * 5000)                     # cada um vira seis caracteres no JSON
        lido = self.novo_maestro().ler()
        self.assertEqual(len(lido["falas"]), 1)
        self.assertTrue(lido["falas"][0]["texto"])
        self.assertLessEqual(len(json.dumps(lido, ensure_ascii=False)), 5000)


class TestSessao(_Base):
    def test_parar_aumenta_a_geracao(self):
        s = self.criar([], maestro=self.novo_maestro())
        primeira = s.geracao_de_parada()
        s.parar()
        segunda = s.geracao_de_parada()
        self.assertGreater(segunda, primeira)
        s.parar()
        terceira = s.geracao_de_parada()
        self.assertGreater(terceira, segunda)
        s.maestro.enviar("oi", direto=True, modo="supervisionado", simulacao=False)
        self.assertEqual(s.geracao_de_parada(), terceira)

    def test_parar_da_sessao_chega_ao_envio(self):
        self.wire.atrasos = {"/chat": 0.3}
        s = self.criar([], maestro=self.novo_maestro())

        def apertar_parar() -> None:
            if _esperar(lambda: any(p["caminho"].endswith("/chat") for p in self.wire.pedidos)):
                s.parar()

        vigia = threading.Thread(target=apertar_parar, name="teste-parar")
        vigia.start()
        resultado = s.maestro.enviar("oi", direto=True, modo="supervisionado", simulacao=False)
        vigia.join(5)
        self.assertEqual(resultado["resultado"], "recusado")
        self.assertIn("Parado antes do envio", resultado["motivo"])
        self.assertEqual(self.posts(), [])

    def test_encerrar_nao_deixa_linha_do_maestro(self):
        s = self.criar([], maestro=self.novo_maestro())
        self.assertEqual(_linhas_do_maestro(), [])         # montar a sessão não cria linha de execução
        s.iniciar_maestro()
        self.assertIn("jarvis-maestro", _linhas_do_maestro())
        s.encerrar()
        self.assertTrue(_esperar(lambda: not _linhas_do_maestro(), 3.0), _linhas_do_maestro())


class TestAvisoDaPagina(BaseLaco):
    """`aviso_pagina` no portão e no laço, com ferramentas de teste."""

    def _virar(self, nome: str, aviso: str | None) -> Ferramenta:
        return self.ferramenta(nome, esquema=SEM_ARGS, executar=lambda a: {"lido": True},
                               frase=lambda a: "Virar", vira_pagina=True, aviso_pagina=aviso)

    def test_aviso_proprio_no_lugar_do_de_esquecer(self):
        ler = self._virar("ler_teste", "Li e comecei uma página nova.")
        laco = self.montar([resposta_ferramenta("ler_teste", {}), resposta_texto("feito")], ferramentas=[ler])
        historico = self.rodar(laco, "leia", historico_antigo())
        self.assertEqual(historico, [])
        self.assertEqual(self.eventos_de("aviso"), [{"texto": "Li e comecei uma página nova."}])
        bloco = self.cerebro.pedidos[1]["mensagens"][-1]["content"][0]
        self.assertNotIn("aviso_pagina", bloco["content"])
        self.assertNotIn("Li e comecei", bloco["content"])

    def test_portao_devolve_o_aviso_so_com_vira_pagina(self):
        self.montar([], ferramentas=[self._virar("ler_teste", "Aviso."),
                                     self.ferramenta("sem_virar", esquema=SEM_ARGS, aviso_pagina="Aviso.")])
        self.assertEqual(self.portao.rodar("ler_teste", {}, tarefa_id="t1")["aviso_pagina"], "Aviso.")
        self.assertNotIn("aviso_pagina", self.portao.rodar("sem_virar", {}, tarefa_id="t1"))

    def test_esquecer_na_mesma_tarefa_tem_a_vez(self):
        ler = self._virar("ler_teste", "Li e comecei uma página nova.")
        esquecer = self._virar("esquecer_teste", None)
        duas = Resposta(texto="", chamadas=(ChamadaFerramenta("tu_a", "ler_teste", {}),
                                            ChamadaFerramenta("tu_b", "esquecer_teste", {})),
                        motivo_parada="tool_use", modelo="claude-opus-5-5", uso=Uso(100, 20, 0, 0),
                        blocos=[{"type": "tool_use", "id": "tu_a", "name": "ler_teste", "input": {}},
                                {"type": "tool_use", "id": "tu_b", "name": "esquecer_teste", "input": {}}])
        laco = self.montar([duas, resposta_texto("feito")], ferramentas=[ler, esquecer])
        self.rodar(laco, "leia e esqueça")
        avisos = self.eventos_de("aviso")
        self.assertEqual(len(avisos), 1)
        self.assertIn("Esqueci", avisos[0]["texto"])


class TestEsperaNoParar(BaseLaco):
    """`espera_no_parar` no portão: o Parar não abandona a chamada; só o prazo abandona."""

    def _que_para_no_meio(self, nome: str, **kw) -> Ferramenta:
        def executar(_args):
            self.parado.set()                    # o dono aperta Parar com a ferramenta já rodando
            time.sleep(0.2)
            return {"resultado": "entregue"}
        return self.ferramenta(nome, esquema=SEM_ARGS, executar=executar, **kw)

    def test_espera_no_parar_devolve_o_resultado_real(self):
        self.montar([], ferramentas=[self._que_para_no_meio("envio_teste", espera_no_parar=True)])
        r = self.portao.rodar("envio_teste", {}, tarefa_id="t1")
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["saida"], {"resultado": "entregue"})

    def test_sem_o_campo_o_parar_abandona_como_antes(self):
        self.montar([], ferramentas=[self._que_para_no_meio("comum_teste")])
        r = self.portao.rodar("comum_teste", {}, tarefa_id="t1")
        self.assertFalse(r["ok"])
        self.assertEqual(r["motivo"], "parado pela pessoa")
        time.sleep(0.3)                          # a chamada abandonada termina antes do próximo teste

    def test_espera_no_parar_ainda_respeita_o_prazo(self):
        solta = threading.Event()
        self.addCleanup(solta.set)
        lenta = self.ferramenta("lenta_teste", esquema=SEM_ARGS, executar=lambda a: solta.wait(5) or {},
                                prazo_s=0.2, espera_no_parar=True)
        self.montar([], ferramentas=[lenta])
        r = self.portao.rodar("lenta_teste", {}, tarefa_id="t1")
        self.assertFalse(r["ok"])
        self.assertEqual(r["motivo"], "tempo esgotado")

    def test_parado_antes_de_comecar_nao_executa(self):
        chamou = []
        f = self.ferramenta("envio_teste", esquema=SEM_ARGS, executar=lambda a: chamou.append(1) or {},
                            espera_no_parar=True)
        self.montar([], ferramentas=[f])
        self.parado.set()
        r = self.portao.rodar("envio_teste", {}, tarefa_id="t1")
        self.assertFalse(r["ok"])
        self.assertEqual(r["motivo"], "parado pela pessoa")
        self.assertEqual(chamou, [])


if __name__ == "__main__":
    unittest.main()
