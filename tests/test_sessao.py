"""Sessão: uma tarefa por vez, confirmações, eventos, parada e a montagem de tudo com cérebro e Windows de mentira."""
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path

from jarvis.caminhos import Caminhos
from jarvis.config import Config
from jarvis.ferramentas import TABELA_V1
from jarvis.laco import Evento
from jarvis.montagem import ORIGEM_DA_SEMENTE, SEMENTE, montar_sessao
from jarvis.sessao import Ocupado, Sessao, _CerebroMascarado
from tests.falso import CerebroFalso, resposta_ferramenta, resposta_texto
from tests.win_falso import WinFalso

CHAVE_FALSA = "sk-" + "ant-api03-" + "AbCdEfGhIjKlMnOpQrStUvWx"

CHAVES_DO_ESTADO = {
    "ocupado", "modo", "simulacao", "cerebro", "modelo", "gasto_dia_usd", "gasto_sessao_usd",
    "teto_dia_usd", "teto_tarefa_usd", "sempre", "pendente", "desligamento_em_s", "avisos", "seq",
}
LEMBRAR_CAFE = {"chave": "cafe", "valor": "sem açúcar"}


class Relogio:
    """Relógio manual: só anda quando o teste manda."""

    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t


class BaseSessao(unittest.TestCase):
    def _sem_threads_do_jarvis(self):
        fim = time.monotonic() + 3
        while time.monotonic() < fim:
            vivas = [t.name for t in threading.enumerate() if t.name.startswith(("jarvis-", "teste-"))]
            if not vivas:
                return
            time.sleep(0.05)
        self.fail(f"threads ainda vivas depois do teste: {vivas}")

    def setUp(self):
        self.addCleanup(self._sem_threads_do_jarvis)        # o primeiro registrado roda por último
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.raiz = self.base / "raiz"
        self.perfil = self.base / "perfil"
        for p in (self.raiz, self.perfil):
            p.mkdir()
        self.relogio = Relogio()
        self.comandos: list[list[str]] = []
        self.cerebros: list[CerebroFalso] = []

    def _executar_comando(self, args: list[str]) -> int:
        self.comandos.append(list(args))
        return 0

    def criar(self, roteiro: list, config: Config | None = None, raiz: Path | None = None) -> Sessao:
        cerebro = CerebroFalso(roteiro)
        self.cerebros.append(cerebro)
        sessao = montar_sessao(
            Caminhos.de(raiz or self.raiz), config or Config(), cerebro=cerebro, cerebro_resumo=None,
            win=WinFalso(), perfil=self.perfil, nome_do_cerebro="falso", relogio=self.relogio,
            executar_comando=self._executar_comando)
        self.addCleanup(sessao.encerrar)             # roda antes de apagar a pasta temporária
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

    @staticmethod
    def tipos(eventos: list[dict]) -> list[str]:
        return [e["tipo"] for e in eventos]

    @staticmethod
    def achar(eventos: list[dict], tipo: str) -> dict:
        return next(e for e in eventos if e["tipo"] == tipo)["dados"]

    def pedir(self, sessao: Sessao, texto: str = "Guarde que gosto de café",
              maduro: bool = True) -> tuple[dict, int]:
        """Envia a mensagem e espera a confirmação pedida. Devolve (dados do pedido, último seq).

        Com `maduro`, o relógio anda 1 s depois que o cartão aparece: aprovação que chega antes de 0,7 s
        não vale (é o segundo clique de um clique duplo), e a pessoa de verdade leva mais que isso para ler.
        """
        sessao.enviar(texto)
        eventos = self.ate_tipo(sessao, "confirmacao_pedida")
        if maduro:
            self.relogio.t += 1.0
        return self.achar(eventos, "confirmacao_pedida"), eventos[-1]["seq"]

    def fatos_de(self, sessao: Sessao, chave: str) -> list[dict]:
        return [f for f in sessao.memoria_visao()["fatos"] if f["chave"] == chave]


class TestEnvio(BaseSessao):
    def test_enviar_e_receber(self):
        s = self.criar([resposta_texto("Olá, senhor.")])
        tarefa_id = s.enviar("oi")
        self.assertIsInstance(tarefa_id, str)
        self.assertEqual(len(tarefa_id), 12)
        eventos = self.fim(s)
        compacto = []
        for tipo in self.tipos(eventos):
            if not (tipo == "texto_delta" and compacto and compacto[-1] == "texto_delta"):
                compacto.append(tipo)
        self.assertEqual(compacto, ["tarefa_inicio", "texto_delta", "custo", "texto_fim", "tarefa_fim", "estado"])
        self.assertEqual([e["seq"] for e in eventos], list(range(1, len(eventos) + 1)))
        self.assertEqual(eventos[0]["dados"], {"tarefa_id": tarefa_id, "texto": "oi"})
        self.assertEqual("".join(e["dados"]["texto"] for e in eventos if e["tipo"] == "texto_delta"),
                         "Olá, senhor.")
        self.assertEqual(self.achar(eventos, "texto_fim")["texto"], "Olá, senhor.")
        self.assertFalse(eventos[-1]["dados"]["ocupado"])

    def test_enviar_ocupado(self):
        s = self.criar([resposta_ferramenta("lembrar_fato", LEMBRAR_CAFE), resposta_texto("Recusado.")])
        pedido, seq = self.pedir(s)
        self.assertTrue(s.estado()["ocupado"])
        with self.assertRaises(Ocupado):
            s.enviar("outra coisa")
        self.assertTrue(s.confirmar(pedido["id"], False))
        self.fim(s, seq)
        self.assertFalse(s.estado()["ocupado"])

    def test_enviar_logo_apos_parar_com_tarefa_presa(self):
        entrou, solto = threading.Event(), threading.Event()
        self.addCleanup(solto.set)

        def preso(_mensagens):
            entrou.set()
            solto.wait(10)
            return resposta_texto("Tarde demais")

        s = self.criar([preso, resposta_texto("Nova resposta")])
        s.enviar("primeira")
        self.assertTrue(entrou.wait(5))
        self.assertEqual(s.parar(), {"parado": True, "reinicio_cancelado": False})
        with self.assertRaises(Ocupado):
            s.enviar("segunda")                       # a thread antiga ainda vive
        solto.set()
        antigos = self.fim(s)
        self.assertIn("parado", self.tipos(antigos))
        s.enviar("terceira")
        novos = self.fim(s, antigos[-1]["seq"])
        self.assertNotIn("parado", self.tipos(novos))
        self.assertEqual(self.achar(novos, "texto_fim")["texto"], "Nova resposta")

    def test_texto_vazio_ou_grande(self):
        s = self.criar([])
        for texto in ("", "   ", "a" * 4001):
            with self.subTest(tamanho=len(texto)):
                with self.assertRaises(ValueError):
                    s.enviar(texto)
        self.assertFalse(s.estado()["ocupado"])
        self.assertEqual(s.eventos(0, 0)["eventos"], [])

    def test_texto_de_4000_caracteres_vale(self):
        s = self.criar([resposta_texto("Ok.")])
        s.enviar("a" * 4000)
        self.fim(s)

    def test_depois_de_parar_aceita_nova_mensagem(self):
        s = self.criar([resposta_ferramenta("lembrar_fato", LEMBRAR_CAFE), resposta_texto("Nova.")])
        pedido, seq = self.pedir(s)
        s.parar()
        parada = self.fim(s, seq)
        self.assertIn("parado", self.tipos(parada))
        s.enviar("e agora?")
        novos = self.fim(s, parada[-1]["seq"])
        self.assertNotIn("parado", self.tipos(novos))
        self.assertEqual(self.achar(novos, "texto_fim")["texto"], "Nova.")


class TestConfirmacao(BaseSessao):
    def test_confirmacao_aprovada_executa_uma_vez(self):
        s = self.criar([resposta_ferramenta("lembrar_fato", LEMBRAR_CAFE), resposta_texto("Guardado.")])
        pedido, seq = self.pedir(s)
        self.assertEqual(pedido["ferramenta"], "lembrar_fato")
        self.assertEqual(pedido["risco"], "A")
        self.assertTrue(pedido["frase"].startswith("Guardar na memória: cafe"), pedido["frase"])
        self.assertTrue(pedido["permite_sempre"])
        self.assertEqual(pedido["prazo_s"], 120)
        self.assertFalse(pedido["simulacao"])
        self.assertEqual(s.estado()["pendente"], pedido)
        self.assertEqual(self.fatos_de(s, "cafe"), [])           # nada antes da confirmação
        self.assertTrue(s.confirmar(pedido["id"], True))
        eventos = self.fim(s, seq)
        self.assertEqual(self.achar(eventos, "confirmacao_resolvida"),
                         {"id": pedido["id"], "resultado": "aprovada"})
        fim_ferramenta = self.achar(eventos, "ferramenta_fim")
        self.assertEqual((fim_ferramenta["nome"], fim_ferramenta["ok"]), ("lembrar_fato", True))
        fatos = self.fatos_de(s, "cafe")
        self.assertEqual([f["valor"] for f in fatos], ["sem açúcar"])
        self.assertIsNone(s.estado()["pendente"])

    def test_mesma_confirmacao_nao_vale_duas_vezes(self):
        s = self.criar([resposta_ferramenta("lembrar_fato", LEMBRAR_CAFE), resposta_texto("Guardado.")])
        pedido, seq = self.pedir(s)
        self.assertTrue(s.confirmar(pedido["id"], True))
        self.assertFalse(s.confirmar(pedido["id"], True))
        self.fim(s, seq)
        self.assertFalse(s.confirmar(pedido["id"], True))
        self.assertEqual(len(self.fatos_de(s, "cafe")), 1)

    def test_aprovar_cedo_demais_nao_vale(self):
        s = self.criar([resposta_ferramenta("lembrar_fato", LEMBRAR_CAFE), resposta_texto("Guardado.")])
        inicio = self.relogio.t
        pedido, seq = self.pedir(s, maduro=False)
        self.relogio.t = inicio + 0.69
        self.assertFalse(s.confirmar(pedido["id"], True))         # segundo clique de um clique duplo
        self.assertEqual(s.estado()["pendente"], pedido)            # o pedido continua aberto
        self.assertEqual(self.fatos_de(s, "cafe"), [])
        self.relogio.t = inicio + 0.7
        self.assertTrue(s.confirmar(pedido["id"], True))
        eventos = self.fim(s, seq)
        self.assertEqual(self.achar(eventos, "confirmacao_resolvida")["resultado"], "aprovada")
        self.assertEqual(len(self.fatos_de(s, "cafe")), 1)

    def test_recusar_vale_na_hora(self):
        s = self.criar([resposta_ferramenta("lembrar_fato", LEMBRAR_CAFE), resposta_texto("Recusado.")])
        pedido, seq = self.pedir(s, maduro=False)
        self.assertTrue(s.confirmar(pedido["id"], False))
        eventos = self.fim(s, seq)
        self.assertEqual(self.achar(eventos, "confirmacao_resolvida")["resultado"], "recusada")
        self.assertEqual(self.fatos_de(s, "cafe"), [])

    def test_troca_antes_de_o_cartao_existir_recusa(self):
        trocas = {"simulacao": lambda s: s.definir_simulacao(True), "modo": lambda s: s.definir_modo("observar")}
        for nome, trocar in trocas.items():
            with self.subTest(troca=nome):
                raiz = self.base / f"raiz_janela_{nome}"
                raiz.mkdir()
                s = self.criar([resposta_ferramenta("lembrar_fato", LEMBRAR_CAFE), resposta_texto("Ok.")], raiz=raiz)
                original = s.portao._confirmar

                def no_meio(pedido, s=s, trocar=trocar, original=original):
                    trocar(s)                     # chega depois de o portão montar o pedido, antes da pendência
                    return original(pedido)

                s.portao._confirmar = no_meio
                s.enviar("guarde")
                vistos = self.ate(s, lambda ev: any(e["tipo"] in ("confirmacao_pedida", "tarefa_fim") for e in ev))
                self.assertNotIn("confirmacao_pedida", self.tipos(vistos))
                eventos = self.fim(s)
                self.assertNotIn("confirmacao_pedida", self.tipos(eventos))
                self.assertFalse(self.achar(eventos, "ferramenta_fim")["ok"])
                self.assertEqual(self.fatos_de(s, "cafe"), [])
                s.encerrar()

    def test_confirmacao_desconhecida(self):
        s = self.criar([resposta_ferramenta("lembrar_fato", LEMBRAR_CAFE), resposta_texto("Recusado.")])
        self.assertFalse(s.confirmar("nao-existe", True))        # sem nada pendente
        pedido, seq = self.pedir(s)
        self.assertFalse(s.confirmar("nao-existe", True))        # com outro pedido pendente
        self.assertEqual(s.estado()["pendente"]["id"], pedido["id"])
        self.assertTrue(s.confirmar(pedido["id"], False))
        self.fim(s, seq)
        self.assertEqual(self.fatos_de(s, "cafe"), [])

    def test_recusa_nao_executa(self):
        s = self.criar([resposta_ferramenta("lembrar_fato", LEMBRAR_CAFE), resposta_texto("Recusado.")])
        pedido, seq = self.pedir(s)
        self.assertTrue(s.confirmar(pedido["id"], False))
        eventos = self.fim(s, seq)
        self.assertEqual(self.achar(eventos, "confirmacao_resolvida")["resultado"], "recusada")
        self.assertFalse(self.achar(eventos, "ferramenta_fim")["ok"])
        self.assertEqual(self.fatos_de(s, "cafe"), [])

    def test_sem_resposta_vira_recusa(self):
        s = self.criar([resposta_ferramenta("lembrar_fato", LEMBRAR_CAFE), resposta_texto("Vencido.")],
                       config=Config(prazo_confirmacao_s=10))
        pedido, seq = self.pedir(s)
        self.assertEqual(pedido["prazo_s"], 10)
        self.relogio.t += 11
        eventos = self.fim(s, seq)
        self.assertEqual(self.achar(eventos, "confirmacao_resolvida"),
                         {"id": pedido["id"], "resultado": "vencida"})
        self.assertFalse(self.achar(eventos, "ferramenta_fim")["ok"])
        self.assertEqual(self.fatos_de(s, "cafe"), [])
        self.assertFalse(s.confirmar(pedido["id"], True))        # resposta atrasada
        self.assertEqual(self.fatos_de(s, "cafe"), [])

    def test_parar_derruba_confirmacao_pendente(self):
        s = self.criar([resposta_ferramenta("lembrar_fato", LEMBRAR_CAFE), resposta_texto("Nunca.")])
        pedido, seq = self.pedir(s)
        s.parar()
        self.assertIsNone(s.estado()["pendente"])
        eventos = self.fim(s, seq)
        self.assertEqual(self.achar(eventos, "confirmacao_resolvida"),
                         {"id": pedido["id"], "resultado": "parada"})
        self.assertIn("parado", self.tipos(eventos))
        self.assertFalse(self.achar(eventos, "ferramenta_fim")["ok"])
        self.assertEqual(self.fatos_de(s, "cafe"), [])
        self.assertIsNone(s.estado()["pendente"])
        self.assertFalse(s.confirmar(pedido["id"], True))

    def test_trocar_simulacao_com_pedido_pendente_recusa(self):
        for inicial in (False, True):
            with self.subTest(simulacao_inicial=inicial):
                raiz = self.base / f"raiz_sim_{inicial}"
                raiz.mkdir()
                s = self.criar([resposta_ferramenta("lembrar_fato", LEMBRAR_CAFE), resposta_texto("Ok.")],
                               config=Config(simulacao=inicial), raiz=raiz)
                pedido, seq = self.pedir(s)
                self.assertEqual(pedido["simulacao"], inicial)
                s.definir_simulacao(not inicial)
                eventos = self.fim(s, seq)
                self.assertEqual(self.achar(eventos, "confirmacao_resolvida"),
                                 {"id": pedido["id"], "resultado": "recusada"})
                self.assertFalse(self.achar(eventos, "ferramenta_fim")["ok"])
                self.assertEqual(self.fatos_de(s, "cafe"), [])
                self.assertEqual(s.estado()["simulacao"], not inicial)
                self.assertFalse(s.confirmar(pedido["id"], True))
                s.encerrar()

    def test_trocar_modo_com_pedido_pendente_recusa(self):
        s = self.criar([resposta_ferramenta("lembrar_fato", LEMBRAR_CAFE), resposta_texto("Ok.")])
        pedido, seq = self.pedir(s)
        s.definir_modo("observar")
        eventos = self.fim(s, seq)
        self.assertEqual(self.achar(eventos, "confirmacao_resolvida"),
                         {"id": pedido["id"], "resultado": "recusada"})
        self.assertFalse(self.achar(eventos, "ferramenta_fim")["ok"])
        self.assertEqual(self.fatos_de(s, "cafe"), [])
        self.assertEqual(s.estado()["modo"], "observar")

    def test_modo_invalido(self):
        s = self.criar([])
        with self.assertRaises(ValueError):
            s.definir_modo("livre")
        self.assertEqual(s.estado()["modo"], "supervisionado")
        self.assertEqual(s.eventos(0, 0)["eventos"], [])

    def test_modo_observar_barra_o_que_nao_e_leitura(self):
        s = self.criar([resposta_ferramenta("lembrar_fato", LEMBRAR_CAFE), resposta_texto("Barrado.")],
                       config=Config(modo="observar"))
        s.enviar("guarde")
        eventos = self.fim(s)
        self.assertNotIn("confirmacao_pedida", self.tipos(eventos))
        self.assertFalse(self.achar(eventos, "ferramenta_fim")["ok"])
        self.assertEqual(self.fatos_de(s, "cafe"), [])

    def test_sempre_e_desfazer(self):
        s = self.criar([resposta_ferramenta("lembrar_fato", LEMBRAR_CAFE), resposta_texto("Guardado.")])
        pedido, seq = self.pedir(s)
        self.assertTrue(s.confirmar(pedido["id"], True, sempre=True))
        eventos = self.fim(s, seq)
        esperado = [{"ferramenta": "lembrar_fato", "alvo": "cafe"}]
        self.assertEqual(s.estado()["sempre"], esperado)
        self.assertTrue(any(e["tipo"] == "estado" and e["dados"]["sempre"] == esperado for e in eventos))
        ultimo = eventos[-1]["seq"]
        self.assertTrue(s.desfazer_sempre("lembrar_fato", "cafe"))
        self.assertEqual(s.estado()["sempre"], [])
        depois = self.ate_tipo(s, "estado", ultimo)
        self.assertEqual(depois[-1]["dados"]["sempre"], [])
        self.assertFalse(s.desfazer_sempre("lembrar_fato", "cafe"))

    def test_simulacao_ligada_pela_sessao(self):
        s = self.criar([resposta_ferramenta("lembrar_fato", LEMBRAR_CAFE), resposta_texto("Simulado.")])
        s.definir_simulacao(True)
        ligado = self.ate_tipo(s, "estado")
        self.assertTrue(ligado[-1]["dados"]["simulacao"])
        self.assertTrue(s.estado()["simulacao"])
        pedido, seq = self.pedir(s)
        self.assertTrue(pedido["frase"].startswith("[SIMULAÇÃO] "), pedido["frase"])
        self.assertTrue(pedido["simulacao"])
        self.assertTrue(s.confirmar(pedido["id"], True))
        eventos = self.fim(s, seq)
        fim_ferramenta = self.achar(eventos, "ferramenta_fim")
        self.assertTrue(fim_ferramenta["ok"])
        self.assertEqual(fim_ferramenta["resumo"], "simulado")
        self.assertEqual(self.fatos_de(s, "cafe"), [])           # simulação não grava


class TestEnergia(BaseSessao):
    ROTEIRO = [resposta_ferramenta("energia", {"acao": "reiniciar"}), resposta_texto("Agendado.")]

    def agendar(self, s: Sessao) -> list[dict]:
        pedido, seq = self.pedir(s, "reinicie o computador")
        self.assertEqual(pedido["risco"], "R")
        self.assertFalse(pedido["permite_sempre"])
        self.assertTrue(s.confirmar(pedido["id"], True))
        eventos = self.fim(s, seq)
        self.assertTrue(any(c[1:2] == ["/r"] for c in self.comandos), self.comandos)
        return eventos

    def test_energia_confirmada_emite_estado_com_contagem(self):
        s = self.criar(list(self.ROTEIRO))
        eventos = self.agendar(s)
        tipos = self.tipos(eventos)
        i = next(n for n, e in enumerate(eventos) if e["tipo"] == "ferramenta_fim")
        self.assertTrue(eventos[i]["dados"]["ok"])
        self.assertEqual(tipos[i + 1], "estado")                 # logo depois do ferramenta_fim da energia
        restante = eventos[i + 1]["dados"]["desligamento_em_s"]
        self.assertTrue(1 <= restante <= 60, restante)
        self.assertEqual(s.estado()["desligamento_em_s"], restante)

    def test_parar_cancela_reinicio_agendado(self):
        s = self.criar(list(self.ROTEIRO))
        self.agendar(s)
        self.assertEqual(s.parar(), {"parado": True, "reinicio_cancelado": True})
        self.assertEqual(self.comandos[-1][1:], ["/a"])
        self.assertIsNone(s.estado()["desligamento_em_s"])
        self.assertEqual(s.parar(), {"parado": True, "reinicio_cancelado": False})

    def test_encerrar_cancela_reinicio_agendado(self):
        s = self.criar(list(self.ROTEIRO))
        self.agendar(s)
        s.encerrar()
        self.assertEqual(self.comandos[-1][1:], ["/a"])

    def test_parar_duas_vezes(self):
        s = self.criar([])
        self.assertEqual(s.parar(), {"parado": True, "reinicio_cancelado": False})
        self.assertEqual(s.parar(), {"parado": True, "reinicio_cancelado": False})
        self.assertEqual(self.comandos, [])


class TestEventos(BaseSessao):
    def test_eventos_espera_e_volta_vazio(self):
        s = self.criar([resposta_texto("Oi.")])
        s.enviar("oi")
        ultimo = self.fim(s)[-1]["seq"]
        inicio = time.monotonic()
        r = s.eventos(ultimo, espera_s=0.2)
        gasto = time.monotonic() - inicio
        self.assertEqual(r, {"eventos": [], "seq": ultimo})
        self.assertGreaterEqual(gasto, 0.15)
        self.assertLess(gasto, 1.5)

    def test_eventos_acorda_quando_chega(self):
        s = self.criar([])
        resultado: dict = {}

        def esperar():
            resultado["eventos"] = s.eventos(0, 5)
            resultado["fim"] = time.monotonic()

        thread = threading.Thread(target=esperar, name="teste-espera")
        thread.start()
        try:
            time.sleep(0.1)
            emitido = time.monotonic()
            s.definir_simulacao(True)
        finally:
            thread.join(5)
        self.assertFalse(thread.is_alive())
        self.assertEqual([e["tipo"] for e in resultado["eventos"]["eventos"]], ["estado"])
        self.assertLess(resultado["fim"] - emitido, 1.0)

    def test_buffer_de_eventos_tem_limite(self):
        s = self.criar([])
        for n in range(2500):
            s.definir_simulacao(n % 2 == 0)
        eventos = s.eventos(0, 0)["eventos"]
        self.assertEqual(len(eventos), 2000)
        self.assertEqual([e["seq"] for e in eventos], list(range(501, 2501)))
        self.assertEqual(s.eventos(0, 0)["seq"], 2500)

    def test_seq_so_devolve_o_que_e_novo(self):
        s = self.criar([])
        s.definir_simulacao(True)
        s.definir_simulacao(False)
        r = s.eventos(1, 0)
        self.assertEqual([e["seq"] for e in r["eventos"]], [2])
        self.assertEqual(r["seq"], 2)


class TestErrosEngolidos(BaseSessao):
    """Erro que a sessão engole para não derrubar a tarefa vira um aviso curto, sem o texto da exceção."""

    @staticmethod
    def avisos(eventos: list[dict]) -> list[str]:
        return [e["dados"]["texto"] for e in eventos if e["tipo"] == "aviso"]

    def test_falha_ao_atualizar_o_estado_vira_aviso(self):
        s = self.criar([resposta_ferramenta("lembrar_fato", LEMBRAR_CAFE), resposta_texto("Guardado.")])

        def quebra():
            raise RuntimeError("detalhe-interno")

        s._sempre_mudou = quebra
        pedido, seq = self.pedir(s)
        self.assertTrue(s.confirmar(pedido["id"], True))
        eventos = self.fim(s, seq)
        self.assertEqual(self.avisos(eventos), ["Não consegui atualizar o estado da tela."])
        self.assertNotIn("detalhe-interno", json.dumps(eventos, ensure_ascii=False))

    def test_falha_ao_cancelar_o_reinicio_vira_aviso(self):
        s = self.criar([])

        class EnergiaQuebrada:
            def cancelar(self):
                raise RuntimeError("detalhe-interno")

            def segundos_restantes(self):
                return None

        s._energia = EnergiaQuebrada()
        self.assertEqual(s.parar(), {"parado": True, "reinicio_cancelado": False})
        eventos = s.eventos(0, 0)["eventos"]
        self.assertEqual(self.avisos(eventos), ["Não consegui cancelar o reinício ou desligamento."])
        self.assertNotIn("detalhe-interno", json.dumps(eventos, ensure_ascii=False))

    def test_custo_que_nao_soma_vira_aviso(self):
        s = self.criar([])
        s._emitir_do_laco(Evento("custo", {"usd": "não é número"}))
        eventos = s.eventos(0, 0)["eventos"]
        self.assertEqual(self.tipos(eventos), ["custo", "aviso"])
        self.assertEqual(self.avisos(eventos), ["Não consegui somar o custo desta resposta ao gasto da sessão."])

    def test_falha_no_fim_da_thread_vira_aviso(self):
        s = self.criar([resposta_texto("Oi.")])
        original = s._fim_da_tarefa

        def quebra(_tarefa_id):
            raise RuntimeError("detalhe-interno")

        s._fim_da_tarefa = quebra
        s.enviar("oi")
        eventos = self.ate(s, lambda ev: len(self.avisos(ev)) >= 2)
        self.assertEqual(self.avisos(eventos), ["Não consegui atualizar o estado da tela.",
                                                "Não consegui encerrar a tarefa direito."])
        self.assertNotIn("detalhe-interno", json.dumps(eventos, ensure_ascii=False))
        s._thread.join(5)
        s._fim_da_tarefa = original
        original(s._tarefa_em_curso)


class TestEstado(BaseSessao):
    def test_estado(self):
        s = self.criar([])
        e = s.estado()
        self.assertEqual(set(e), CHAVES_DO_ESTADO)
        self.assertEqual(e["teto_dia_usd"], 3.0)
        self.assertEqual(e["teto_tarefa_usd"], 0.5)
        self.assertEqual(e["cerebro"], "falso")
        self.assertEqual(e["modelo"], "claude-opus-5-5")
        self.assertEqual(e["modo"], "supervisionado")
        self.assertIs(e["simulacao"], False)
        self.assertIs(e["ocupado"], False)
        self.assertEqual(e["gasto_dia_usd"], 0.0)
        self.assertEqual(e["gasto_sessao_usd"], 0.0)
        self.assertEqual(e["sempre"], [])
        self.assertIsNone(e["pendente"])
        self.assertIsNone(e["desligamento_em_s"])
        self.assertEqual(e["avisos"], [])
        self.assertEqual(e["seq"], 0)

    def test_gasto_da_sessao_soma(self):
        s = self.criar([resposta_texto("Um."), resposta_texto("Dois.")])
        s.enviar("primeira")
        seq = self.fim(s)[-1]["seq"]
        s.enviar("segunda")
        self.fim(s, seq)
        e = s.estado()
        self.assertEqual(e["gasto_sessao_usd"], 0.0016)
        self.assertEqual(e["gasto_dia_usd"], 0.0016)

    def test_avisos_da_montagem_vao_para_o_estado(self):
        s = self.criar([], config=Config(pastas_liberadas=("C:\\",)))
        self.assertEqual(len(s.avisos), 1)
        self.assertTrue(s.avisos[0].startswith("pasta não liberada: C:\\ — "), s.avisos[0])
        self.assertEqual(s.estado()["avisos"], s.avisos)
        self.assertEqual(len(s.portao.ferramentas()), 15)

    def test_sessao_expoe_o_portao(self):
        s = self.criar([])
        self.assertEqual([f.nome for f in s.portao.ferramentas()], list(TABELA_V1))

    def test_hoje_lista_as_acoes(self):
        s = self.criar([resposta_ferramenta("lembrar_fato", LEMBRAR_CAFE), resposta_texto("Guardado.")])
        self.assertEqual(s.hoje(), {"acoes": []})
        pedido, seq = self.pedir(s)
        s.confirmar(pedido["id"], True)
        self.fim(s, seq)
        acoes = s.hoje()["acoes"]
        resultado = [a for a in acoes if a.get("fase") == "resultado"]
        self.assertEqual(len(resultado), 1, acoes)
        self.assertEqual(resultado[0]["ferramenta"], "lembrar_fato")
        self.assertEqual(resultado[0]["frase"], "Guardar na memória: cafe")
        self.assertEqual([a["fase"] for a in acoes], ["intencao", "decisao", "resultado"])


class TestMemoria(BaseSessao):
    def test_memoria_visao_e_semente(self):
        s = self.criar([])
        visao = s.memoria_visao()
        self.assertEqual({f["chave"]: f["valor"] for f in visao["fatos"]}, SEMENTE)
        self.assertEqual({f["origem"] for f in visao["fatos"]}, {ORIGEM_DA_SEMENTE})
        self.assertEqual(visao["contagens"], {"fatos": 3, "falas": 0, "resumos": 0})
        s.encerrar()
        segunda = self.criar([])                                  # mesma pasta, mesmo banco
        self.assertEqual(segunda.memoria_visao()["contagens"]["fatos"], 3)

    def test_semente_exata(self):
        self.assertEqual(SEMENTE, {
            "nome_da_pessoa": "Senhor Lucas", "idioma": "português do Brasil",
            "trabalho": "Eu montei um empresa orquestrada por I.A's para desenvolver projetos"})
        self.assertEqual(ORIGEM_DA_SEMENTE, "perfil do documento, 19/11/2026")

    def test_fato_sobrevive_a_reiniciar(self):
        s = self.criar([resposta_ferramenta("lembrar_fato", LEMBRAR_CAFE), resposta_texto("Guardado.")])
        pedido, seq = self.pedir(s)
        s.confirmar(pedido["id"], True)
        self.fim(s, seq)
        s.encerrar()
        segunda = self.criar([])
        fatos = {f["chave"]: f["valor"] for f in segunda.memoria_visao()["fatos"]}
        self.assertEqual(fatos["cafe"], "sem açúcar")
        self.assertEqual(len(fatos), 4)

    def test_auditoria_de_verdade_mascara(self):
        guardar = {"chave": "segredo_x", "valor": "valor " + CHAVE_FALSA}
        s = self.criar([resposta_texto("Anotado."),
                        resposta_ferramenta("lembrar_fato", guardar), resposta_texto("Guardado.")])
        s.enviar("minha chave é " + CHAVE_FALSA)
        seq = self.fim(s)[-1]["seq"]
        s.enviar("guarde esse valor")
        vistos = self.ate_tipo(s, "confirmacao_pedida", seq)
        pedido = self.achar(vistos, "confirmacao_pedida")
        self.assertNotIn(CHAVE_FALSA, pedido["frase"])
        self.relogio.t += 1.0
        self.assertTrue(s.confirmar(pedido["id"], True))
        eventos = vistos + self.fim(s, vistos[-1]["seq"])
        fatos = {f["chave"]: f["valor"] for f in s.memoria_visao()["fatos"]}
        self.assertIn("segredo_x", fatos)
        self.assertNotIn(CHAVE_FALSA, fatos["segredo_x"])
        s.encerrar()
        self.assertNotIn(CHAVE_FALSA, json.dumps(eventos, ensure_ascii=False))
        for arquivo in (self.raiz / "dados" / "auditoria.jsonl", self.raiz / "dados" / "jarvis.db"):
            self.assertNotIn(CHAVE_FALSA.encode("utf-8"), arquivo.read_bytes(), arquivo.name)
        # nenhum pedido ao cérebro leva a chave, nem o terceiro, que devolve o bloco tool_use que o modelo
        # escreveu com a chave nos argumentos
        pedidos = self.cerebros[-1].pedidos
        self.assertEqual(len(pedidos), 3)
        for pedido_ao_cerebro in pedidos:
            self.assertNotIn(CHAVE_FALSA, json.dumps(pedido_ao_cerebro, ensure_ascii=False))


class MascaraSeletiva(unittest.TestCase):
    """O embrulho mascara só o que é texto, argumento ou resultado; blocos de raciocínio voltam intactos."""

    def _enviar(self, historico, ferramentas=None, sistema="sistema"):
        falso = CerebroFalso([resposta_texto("ok")])
        _CerebroMascarado(falso).pensar(
            historico, ferramentas or [], sistema=sistema, modelo="m", max_tokens=10, esforco="low",
            ao_texto=lambda t: None, parado=threading.Event())
        return falso.pedidos[0]

    def _historico(self):
        chave = "sk-" + "ant-api03-" + "AbCdEfGhIjKlMnOpQrStUvWx"
        return chave, [
            {"role": "user", "content": "minha chave " + chave},
            {"role": "assistant", "content": [
                {"type": "thinking", "thinking": "", "signature": "AAA" + chave + "ZZZ"},
                {"type": "redacted_thinking", "data": "BBB" + chave},
                {"type": "text", "text": "veja " + chave},
                {"type": "tool_use", "id": "tu_1", "name": "lembrar_fato",
                 "input": {"valor": chave, "lista": [chave]}},
                {"type": "coisa_nova", "x": chave},
            ]},
            {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": "tu_1", "content": "achei " + chave}]},
        ]

    def test_mascara_nao_toca_bloco_de_raciocinio(self):
        chave, historico = self._historico()
        blocos = self._enviar(historico)["mensagens"][1]["content"]
        self.assertEqual(blocos[0], {"type": "thinking", "thinking": "", "signature": "AAA" + chave + "ZZZ"})
        self.assertEqual(blocos[1], {"type": "redacted_thinking", "data": "BBB" + chave})

    def test_mascara_texto_e_argumentos_de_ferramenta(self):
        chave, historico = self._historico()
        enviado = self._enviar(historico)["mensagens"]
        self.assertNotIn(chave, enviado[0]["content"])
        blocos = enviado[1]["content"]
        self.assertNotIn(chave, blocos[2]["text"])
        self.assertNotIn(chave, json.dumps(blocos[3]["input"]))
        self.assertEqual((blocos[3]["id"], blocos[3]["name"]), ("tu_1", "lembrar_fato"))
        resultado = enviado[2]["content"][0]
        self.assertNotIn(chave, resultado["content"])
        self.assertEqual(resultado["tool_use_id"], "tu_1")

    def test_mascara_resultado_de_ferramenta_em_lista_de_blocos(self):
        chave, _ = self._historico()
        historico = [{"role": "user", "content": [{"type": "tool_result", "tool_use_id": "tu_1",
                                                   "content": [{"type": "text", "text": "x " + chave}]}]}]
        self.assertNotIn(chave, json.dumps(self._enviar(historico)["mensagens"]))

    def test_mascara_nao_altera_o_historico_de_quem_chama(self):
        chave, historico = self._historico()
        copia = json.loads(json.dumps(historico))
        self._enviar(historico)
        self.assertEqual(historico, copia)
        self.assertIn(chave, historico[0]["content"])
        self.assertIn(chave, historico[1]["content"][3]["input"]["valor"])

    def test_mascara_deixa_passar_bloco_desconhecido(self):
        chave, historico = self._historico()
        self.assertEqual(self._enviar(historico)["mensagens"][1]["content"][4], {"type": "coisa_nova", "x": chave})

    def test_ferramentas_e_sistema_passam_como_estao(self):
        chave, historico = self._historico()
        ferramentas = [{"name": "abc", "description": "usa " + chave}]
        pedido = self._enviar(historico, ferramentas, "sis " + chave)
        self.assertEqual(pedido["ferramentas"], ferramentas)
        self.assertEqual(pedido["sistema"], "sis " + chave)


if __name__ == "__main__":
    unittest.main()
