"""Testes do portão de risco."""
from __future__ import annotations

import json
import tempfile
import threading
import time
import unittest
from pathlib import Path

from jarvis import banco
from jarvis.esquema import EsquemaNaoSuportado
from jarvis.mascara import mascarar
from jarvis.portao import ArmazemSempre, Decisao, Pedido, Portao
from jarvis.tipos import Ferramenta, Risco

CHAVE_FALSA = "sk-" + "ant-api03-" + "AbCdEfGhIjKlMnOpQrStUvWx"
FRASE_LONGA = "argumentos inválidos: a frase de confirmação ficaria longa demais"

ESQUEMA_APP = {
    "type": "object",
    "properties": {"app": {"type": "string", "minLength": 1, "maxLength": 30}},
    "required": ["app"],
    "additionalProperties": False,
}
SEM_ARGS = {"type": "object", "properties": {}, "additionalProperties": False}
_PADRAO = object()

MOTIVO_NAO_CONFIRMOU = "a pessoa não confirmou"
MOTIVO_LOG = "não foi possível gravar o log; ação cancelada"
MOTIVO_OBSERVAR = "modo observar: só leitura"


class AuditoriaFalsa:
    """Uma lista de eventos; levanta a partir da n-ésima gravação ou quando `falha_se` diz que sim."""

    def __init__(self, falha_a_partir_de: int | None = None, falha_se=None):
        self.linhas: list[dict] = []
        self.tentativas = 0
        self.falha_a_partir_de = falha_a_partir_de
        self.falha_se = falha_se

    def registrar(self, evento: dict) -> None:
        self.tentativas += 1
        if self.falha_a_partir_de is not None and self.tentativas >= self.falha_a_partir_de:
            raise OSError("disco cheio")
        if self.falha_se is not None and self.falha_se(evento):
            raise OSError("disco cheio")
        self.linhas.append(json.loads(json.dumps(evento)))

    def fases(self) -> list[str]:
        return [linha["fase"] for linha in self.linhas]

    def da_fase(self, fase: str) -> list[dict]:
        return [linha for linha in self.linhas if linha["fase"] == fase]

    def texto(self) -> str:
        return json.dumps(self.linhas, ensure_ascii=False)


class RelogioManual:
    def __init__(self, t: float = 1000.0):
        self.t = t

    def __call__(self) -> float:
        return self.t


class Confirmador:
    """`confirmar` roteirizado: guarda os pedidos e responde com `resposta(pedido)`."""

    def __init__(self, resposta=None):
        self.pedidos: list[Pedido] = []
        self.resposta = resposta or (lambda p: Decisao(p.id, True))

    def __call__(self, pedido: Pedido) -> Decisao:
        self.pedidos.append(pedido)
        return self.resposta(pedido)


class Base(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.caminho = Path(self._dir.name) / "jarvis.db"
        self.con, self.trava = banco.abrir(self.caminho)
        self.addCleanup(self.con.close)
        self.sempre = ArmazemSempre(self.con, self.trava)
        self.sempre.criar_esquema()
        self.auditoria = AuditoriaFalsa()
        self.parado = threading.Event()
        self.relogio = RelogioManual()
        self.confirmar = Confirmador()
        self.chamadas: list[dict] = []

    def portao(self, **kw) -> Portao:
        args = dict(auditoria=self.auditoria, sempre=self.sempre, parado=self.parado,
                    confirmar=self.confirmar, relogio=self.relogio)
        args.update(kw)
        return Portao(**args)

    def ferr(self, nome="abrir_app", risco=Risco.AMARELO, executar=None, frase=None, alvo=_PADRAO,
             esquema=None, **kw) -> Ferramenta:
        def executar_padrao(args):
            self.chamadas.append(args)
            return {"aberto": args.get("app")}

        if alvo is _PADRAO:
            alvo = (lambda a: a["app"]) if risco != Risco.VERDE else None
        return Ferramenta(
            nome=nome, risco=risco, descricao="Ferramenta de teste para o portão de risco.",
            esquema=esquema if esquema is not None else ESQUEMA_APP,
            executar=executar or executar_padrao,
            frase=frase or (lambda a: f"Abrir {a['app']}"),
            alvo=alvo, **kw)

    def com(self, f: Ferramenta, **kw) -> Portao:
        p = self.portao(**kw)
        p.registrar(f)
        p.nova_tarefa("t1")
        return p

    def rodar(self, p: Portao, nome="abrir_app", args=None, tarefa="t1") -> dict:
        return p.rodar(nome, {"app": "notepad"} if args is None else args, tarefa_id=tarefa)


class TestVerde(Base):
    def test_verde_roda_sem_perguntar_e_registra(self):
        p = self.com(self.ferr(risco=Risco.VERDE))
        r = self.rodar(p)
        self.assertTrue(r["ok"])
        self.assertEqual(r["saida"], {"aberto": "notepad"})
        self.assertEqual(self.confirmar.pedidos, [])
        self.assertEqual(self.auditoria.fases(), ["intencao", "resultado"])
        self.assertEqual(self.auditoria.linhas[1]["resultado"], "ok")
        self.assertEqual(self.auditoria.linhas[0]["risco"], "V")
        self.assertEqual(self.auditoria.linhas[0]["tarefa"], "t1")
        self.assertEqual(self.auditoria.linhas[0]["ferramenta"], "abrir_app")
        self.assertEqual(self.auditoria.linhas[0]["id"], self.auditoria.linhas[1]["id"])

    def test_simulacao_nao_barra_verde(self):
        p = self.com(self.ferr(risco=Risco.VERDE), simulacao=True)
        r = self.rodar(p)
        self.assertTrue(r["ok"])
        self.assertNotIn("simulado", r)
        self.assertEqual(r["saida"], {"aberto": "notepad"})
        self.assertEqual(len(self.chamadas), 1)
        self.assertFalse(r["frase"].startswith("[SIMULAÇÃO]"))

    def test_modo_observar_deixa_verde_rodar(self):
        p = self.com(self.ferr(risco=Risco.VERDE), modo="observar")
        self.assertTrue(self.rodar(p)["ok"])
        self.assertEqual(len(self.chamadas), 1)


class TestAmarelo(Base):
    def test_amarelo_pergunta_com_a_frase_dos_argumentos(self):
        f = self.ferr()
        p = self.com(f)
        self.rodar(p)
        self.assertEqual(len(self.confirmar.pedidos), 1)
        pedido = self.confirmar.pedidos[0]
        self.assertEqual(pedido.frase, f.frase({"app": "notepad"}))
        self.assertEqual(pedido.risco, Risco.AMARELO)
        self.assertEqual(pedido.ferramenta, "abrir_app")
        self.assertTrue(pedido.permite_sempre)
        self.assertFalse(pedido.simulacao)
        self.assertTrue(pedido.id)
        self.assertEqual(pedido.vence_em, self.relogio.t + 120.0)

    def test_amarelo_sem_alvo_nao_permite_sempre(self):
        p = self.com(self.ferr(alvo=None))
        self.rodar(p)
        self.assertFalse(self.confirmar.pedidos[0].permite_sempre)

    def test_amarelo_aprovado_executa_e_registra(self):
        p = self.com(self.ferr())
        r = self.rodar(p)
        self.assertTrue(r["ok"])
        self.assertEqual(len(self.chamadas), 1)
        self.assertEqual(self.auditoria.fases(), ["intencao", "decisao", "resultado"])
        self.assertEqual(self.auditoria.da_fase("decisao")[0]["decisao"], "aprovada")
        self.assertEqual(self.auditoria.da_fase("resultado")[0]["resultado"], "ok")

    def test_amarelo_recusado_nao_executa(self):
        self.confirmar.resposta = lambda p: Decisao(p.id, False)
        p = self.com(self.ferr())
        r = self.rodar(p)
        self.assertFalse(r["ok"])
        self.assertEqual(r["motivo"], MOTIVO_NAO_CONFIRMOU)
        self.assertEqual(self.chamadas, [])
        self.assertEqual(self.auditoria.da_fase("decisao")[0]["decisao"], "recusada")
        self.assertEqual(self.auditoria.da_fase("resultado"), [])

    def test_retorno_traz_a_frase(self):
        p = self.com(self.ferr())
        r = self.rodar(p)
        self.assertEqual(r["frase"], self.confirmar.pedidos[0].frase)
        self.assertEqual(r["frase"], "Abrir notepad")

        self.confirmar.resposta = lambda ped: Decisao(ped.id, False)
        r = self.rodar(p)
        self.assertEqual(r["frase"], self.confirmar.pedidos[-1].frase)

        p.simulacao = True
        self.confirmar.resposta = lambda ped: Decisao(ped.id, True)
        r = self.rodar(p)
        self.assertEqual(r["frase"], self.confirmar.pedidos[-1].frase)
        self.assertTrue(r["frase"].startswith("[SIMULAÇÃO] "))


class TestSempre(Base):
    def test_sempre_vale_para_o_mesmo_alvo(self):
        self.confirmar.resposta = lambda p: Decisao(p.id, True, sempre=True)
        p = self.com(self.ferr())
        self.assertTrue(self.rodar(p, args={"app": "notepad"})["ok"])
        self.assertEqual(len(self.confirmar.pedidos), 1)
        self.assertTrue(self.sempre.tem("abrir_app", "notepad"))

        self.assertTrue(self.rodar(p, args={"app": "notepad"})["ok"])
        self.assertEqual(len(self.confirmar.pedidos), 1)
        self.assertEqual(self.auditoria.da_fase("decisao")[-1]["decisao"], "sempre")
        self.assertEqual(len(self.chamadas), 2)

        self.assertTrue(self.rodar(p, args={"app": "calc"})["ok"])
        self.assertEqual(len(self.confirmar.pedidos), 2)
        self.assertEqual(self.confirmar.pedidos[-1].frase, "Abrir calc")

    def test_limite_de_sempre_por_tarefa(self):
        self.sempre.marcar("abrir_app", "notepad")
        p = self.com(self.ferr(), limite_sempre_por_tarefa=2)
        self.rodar(p)
        self.rodar(p)
        self.assertEqual(self.confirmar.pedidos, [])
        self.rodar(p)
        self.assertEqual(len(self.confirmar.pedidos), 1)

        p.nova_tarefa("t1")
        self.rodar(p)
        self.assertEqual(len(self.confirmar.pedidos), 1)
        self.rodar(p)
        self.assertEqual(len(self.confirmar.pedidos), 1)
        self.rodar(p)
        self.assertEqual(len(self.confirmar.pedidos), 2)

    def test_limite_de_sempre_e_por_tarefa(self):
        self.sempre.marcar("abrir_app", "notepad")
        p = self.com(self.ferr(), limite_sempre_por_tarefa=1)
        p.nova_tarefa("t2")
        self.rodar(p, tarefa="t1")
        self.rodar(p, tarefa="t2")
        self.assertEqual(self.confirmar.pedidos, [])
        self.rodar(p, tarefa="t1")
        self.assertEqual(len(self.confirmar.pedidos), 1)

    def test_vermelho_sempre_pergunta(self):
        self.sempre.marcar("abrir_app", "notepad")
        p = self.com(self.ferr(risco=Risco.VERMELHO))
        self.assertTrue(self.rodar(p)["ok"])
        self.assertEqual(len(self.confirmar.pedidos), 1)
        self.assertFalse(self.confirmar.pedidos[0].permite_sempre)
        self.assertEqual(self.confirmar.pedidos[0].risco, Risco.VERMELHO)

    def test_vermelho_ignora_sempre_na_decisao(self):
        self.confirmar.resposta = lambda p: Decisao(p.id, True, sempre=True)
        p = self.com(self.ferr(risco=Risco.VERMELHO))
        self.assertTrue(self.rodar(p)["ok"])
        self.assertEqual(len(self.chamadas), 1)
        self.assertFalse(self.sempre.tem("abrir_app", "notepad"))
        self.assertEqual(self.sempre.listar(), [])

    def test_sempre_sem_alvo_nao_marca(self):
        self.confirmar.resposta = lambda p: Decisao(p.id, True, sempre=True)
        p = self.com(self.ferr(alvo=None))
        self.assertTrue(self.rodar(p)["ok"])
        self.assertEqual(self.sempre.listar(), [])

    def test_recusa_com_sempre_nao_marca(self):
        self.confirmar.resposta = lambda p: Decisao(p.id, False, sempre=True)
        p = self.com(self.ferr())
        self.assertFalse(self.rodar(p)["ok"])
        self.assertEqual(self.sempre.listar(), [])

    def test_simulacao_nao_marca_sempre(self):
        self.confirmar.resposta = lambda p: Decisao(p.id, True, sempre=True)
        p = self.com(self.ferr(), simulacao=True)
        self.rodar(p)
        self.assertEqual(self.sempre.listar(), [])

    def test_sempre_que_nao_grava_avisa(self):
        class ArmazemQueFalha:
            def tem(self, ferramenta, alvo):
                return False

            def marcar(self, ferramenta, alvo):
                raise RuntimeError("A liberação «sempre» não foi gravada.")

        self.confirmar.resposta = lambda p: Decisao(p.id, True, sempre=True)
        p = self.com(self.ferr(), sempre=ArmazemQueFalha())
        r = self.rodar(p)
        self.assertTrue(r["ok"])
        self.assertEqual(r["saida"], {"aberto": "notepad"})
        self.assertEqual(len(self.chamadas), 1)
        self.assertEqual(r["aviso"], "ação feita, mas a liberação «sempre» não foi gravada")
        # sem «sempre» gravado, a próxima chamada pergunta de novo
        self.rodar(p)
        self.assertEqual(len(self.confirmar.pedidos), 2)

    def test_sempre_gravado_nao_traz_aviso(self):
        self.confirmar.resposta = lambda p: Decisao(p.id, True, sempre=True)
        p = self.com(self.ferr())
        r = self.rodar(p)
        self.assertNotIn("aviso", r)

    def test_sempre_que_nao_grava_e_log_de_resultado_que_falha_somam_avisos(self):
        class ArmazemQueFalha:
            def tem(self, ferramenta, alvo):
                return False

            def marcar(self, ferramenta, alvo):
                raise RuntimeError("falhou")

        self.auditoria.falha_se = lambda e: e["fase"] == "resultado"
        self.confirmar.resposta = lambda p: Decisao(p.id, True, sempre=True)
        p = self.com(self.ferr(), sempre=ArmazemQueFalha())
        r = self.rodar(p)
        self.assertTrue(r["ok"])
        self.assertIn("«sempre»", r["aviso"])
        self.assertIn("log de resultado", r["aviso"])


class TestConfirmacao(Base):
    def test_confirmacao_vencida_nao_executa(self):
        def resposta(p):
            self.relogio.t = p.vence_em + 1
            return Decisao(p.id, True)

        self.confirmar.resposta = resposta
        p = self.com(self.ferr())
        r = self.rodar(p)
        self.assertFalse(r["ok"])
        self.assertEqual(r["motivo"], "confirmação vencida")
        self.assertEqual(self.chamadas, [])
        self.assertEqual(self.auditoria.da_fase("decisao")[0]["decisao"], "vencida")

    def test_confirmacao_vencida_que_volta_sem_aprovar(self):
        # é o que a sessão devolve quando o prazo acaba: aprovado False
        def resposta(p):
            self.relogio.t = p.vence_em + 1
            return Decisao(p.id, False)

        self.confirmar.resposta = resposta
        p = self.com(self.ferr())
        r = self.rodar(p)
        self.assertFalse(r["ok"])
        self.assertEqual(r["motivo"], "confirmação vencida")
        self.assertEqual(self.auditoria.da_fase("decisao")[0]["decisao"], "vencida")

    def test_aprovado_so_vale_se_for_true(self):
        for valor in ("false", 1, "sim"):
            with self.subTest(aprovado=valor):
                self.auditoria.linhas.clear()
                self.confirmar.resposta = lambda p, v=valor: Decisao(p.id, v)
                p = self.com(self.ferr())
                r = self.rodar(p)
                self.assertFalse(r["ok"])
                self.assertEqual(r["motivo"], MOTIVO_NAO_CONFIRMOU)
                self.assertEqual(self.auditoria.da_fase("decisao")[0]["decisao"], "recusada")
        self.assertEqual(self.chamadas, [])

    def test_sempre_so_vale_se_for_true(self):
        self.confirmar.resposta = lambda p: Decisao(p.id, True, sempre="false")
        p = self.com(self.ferr())
        self.assertTrue(self.rodar(p)["ok"])
        self.assertEqual(self.sempre.listar(), [])

    def test_confirmacao_no_ultimo_instante_vale(self):
        def resposta(p):
            self.relogio.t = p.vence_em
            return Decisao(p.id, True)

        self.confirmar.resposta = resposta
        p = self.com(self.ferr())
        self.assertTrue(self.rodar(p)["ok"])

    def test_prazo_de_confirmacao_vem_do_construtor(self):
        p = self.com(self.ferr(), prazo_confirmacao_s=30.0)
        self.rodar(p)
        self.assertEqual(self.confirmar.pedidos[0].vence_em, self.relogio.t + 30.0)

    def test_decisao_de_outro_pedido_nao_vale(self):
        self.confirmar.resposta = lambda p: Decisao("outro", True)
        p = self.com(self.ferr())
        r = self.rodar(p)
        self.assertFalse(r["ok"])
        self.assertEqual(self.chamadas, [])
        self.assertEqual(self.auditoria.da_fase("decisao")[0]["decisao"], "recusada")

    def test_cada_pedido_tem_id_novo(self):
        p = self.com(self.ferr())
        self.rodar(p)
        self.rodar(p)
        self.assertNotEqual(self.confirmar.pedidos[0].id, self.confirmar.pedidos[1].id)

    def test_confirmar_que_levanta_vale_recusa(self):
        def resposta(p):
            raise RuntimeError("cartão quebrou")

        self.confirmar.resposta = resposta
        p = self.com(self.ferr())
        r = self.rodar(p)
        self.assertFalse(r["ok"])
        self.assertEqual(r["motivo"], MOTIVO_NAO_CONFIRMOU)
        self.assertEqual(self.chamadas, [])
        self.assertEqual(self.auditoria.da_fase("decisao")[0]["decisao"], "recusada")

    def test_troca_de_simulacao_com_pedido_aberto(self):
        p = self.com(self.ferr(), simulacao=True)

        def resposta(ped):
            p.simulacao = False
            return Decisao(ped.id, True)

        self.confirmar.resposta = resposta
        r = self.rodar(p)
        self.assertEqual(self.chamadas, [])
        self.assertTrue(r["ok"])
        self.assertTrue(r["simulado"])

    def test_troca_para_observar_com_pedido_aberto(self):
        p = self.com(self.ferr())

        def resposta(ped):
            p.modo = "observar"
            return Decisao(ped.id, True)

        self.confirmar.resposta = resposta
        r = self.rodar(p)
        self.assertFalse(r["ok"])
        self.assertEqual(r["motivo"], MOTIVO_OBSERVAR)
        self.assertEqual(self.chamadas, [])


class TestParada(Base):
    def test_parado_antes(self):
        p = self.com(self.ferr())
        self.parado.set()
        r = self.rodar(p)
        self.assertFalse(r["ok"])
        self.assertEqual(r["motivo"], "parado pela pessoa")
        self.assertEqual(self.confirmar.pedidos, [])
        self.assertEqual(self.chamadas, [])

    def test_parado_durante_a_confirmacao(self):
        def resposta(ped):
            self.parado.set()
            return Decisao(ped.id, True)

        self.confirmar.resposta = resposta
        p = self.com(self.ferr())
        r = self.rodar(p)
        self.assertFalse(r["ok"])
        self.assertEqual(r["motivo"], "parado pela pessoa")
        self.assertEqual(self.chamadas, [])
        self.assertEqual(self.auditoria.da_fase("decisao")[0]["decisao"], "parada")

    def test_parado_durante_a_confirmacao_que_volta_sem_aprovar(self):
        # é o que a sessão devolve quando o Parar derruba o cartão: aprovado False
        def resposta(ped):
            self.parado.set()
            return Decisao(ped.id, False)

        self.confirmar.resposta = resposta
        p = self.com(self.ferr())
        r = self.rodar(p)
        self.assertFalse(r["ok"])
        self.assertEqual(r["motivo"], "parado pela pessoa")
        self.assertEqual(self.auditoria.da_fase("decisao")[0]["decisao"], "parada")

    def test_parada_vale_mais_que_o_prazo_vencido(self):
        def resposta(ped):
            self.parado.set()
            self.relogio.t = ped.vence_em + 1
            return Decisao(ped.id, False)

        self.confirmar.resposta = resposta
        p = self.com(self.ferr())
        r = self.rodar(p)
        self.assertEqual(r["motivo"], "parado pela pessoa")
        self.assertEqual(self.auditoria.da_fase("decisao")[0]["decisao"], "parada")

    def test_parada_durante_a_execucao(self):
        solta = threading.Event()
        self.addCleanup(solta.set)

        def executar(args):
            solta.wait(10)
            return {}

        p = self.com(self.ferr(risco=Risco.VERDE, executar=executar, prazo_s=30.0))
        timer = threading.Timer(0.1, self.parado.set)
        self.addCleanup(timer.join)
        self.addCleanup(timer.cancel)
        timer.start()
        t0 = time.monotonic()
        r = self.rodar(p)
        self.assertLess(time.monotonic() - t0, 1.0)
        self.assertFalse(r["ok"])
        self.assertEqual(r["motivo"], "parado pela pessoa")
        self.assertEqual(self.auditoria.da_fase("resultado")[0]["resultado"], "parado pela pessoa")


class TestLog(Base):
    def test_sem_log_nao_ha_acao(self):
        self.auditoria.falha_a_partir_de = 1
        p = self.com(self.ferr())
        r = self.rodar(p)
        self.assertFalse(r["ok"])
        self.assertEqual(r["motivo"], MOTIVO_LOG)
        self.assertEqual(self.confirmar.pedidos, [])
        self.assertEqual(self.chamadas, [])

    def test_falha_no_log_de_decisao_cancela(self):
        self.auditoria.falha_a_partir_de = 2
        p = self.com(self.ferr())
        r = self.rodar(p)
        self.assertFalse(r["ok"])
        self.assertEqual(r["motivo"], MOTIVO_LOG)
        self.assertEqual(self.chamadas, [])
        self.assertEqual(len(self.confirmar.pedidos), 1)

    def test_falha_no_log_de_decisao_nao_marca_sempre(self):
        self.auditoria.falha_se = lambda e: e["fase"] == "decisao"
        self.confirmar.resposta = lambda p: Decisao(p.id, True, sempre=True)
        p = self.com(self.ferr())
        self.assertFalse(self.rodar(p)["ok"])
        self.assertEqual(self.sempre.listar(), [])

    def test_falha_no_log_de_resultado_avisa(self):
        self.auditoria.falha_se = lambda e: e["fase"] == "resultado"
        p = self.com(self.ferr(risco=Risco.VERDE))
        r = self.rodar(p)
        self.assertTrue(r["ok"])
        self.assertEqual(r["saida"], {"aberto": "notepad"})
        self.assertEqual(r["aviso"], "ação feita, mas o log de resultado falhou")
        self.assertEqual(len(self.chamadas), 1)

    def test_sem_aviso_quando_o_log_funciona(self):
        p = self.com(self.ferr(risco=Risco.VERDE))
        self.assertNotIn("aviso", self.rodar(p))

    def test_recusas_entram_no_log(self):
        p = self.com(self.ferr(), modo="supervisionado")
        self.rodar(p, nome="nao_existe", args={})
        self.rodar(p, args={"app": 5})
        self.parado.set()
        self.rodar(p)
        self.parado.clear()
        p.modo = "observar"
        self.rodar(p)
        self.assertEqual(self.auditoria.fases(), ["recusa"] * 4)
        motivos = [linha["motivo"] for linha in self.auditoria.linhas]
        self.assertEqual(motivos[0], "ferramenta desconhecida: nao_existe")
        self.assertTrue(motivos[1].startswith("argumentos inválidos"))
        self.assertEqual(motivos[2], "parado pela pessoa")
        self.assertEqual(motivos[3], MOTIVO_OBSERVAR)
        for linha in self.auditoria.linhas:
            self.assertEqual(linha["tarefa"], "t1")
        self.assertEqual(self.auditoria.linhas[0]["ferramenta"], "nao_existe")
        self.assertEqual(self.auditoria.linhas[1]["ferramenta"], "abrir_app")

    def test_recusa_com_log_quebrado_continua_recusa(self):
        self.auditoria.falha_a_partir_de = 1
        p = self.com(self.ferr())
        r = self.rodar(p, nome="nao_existe", args={})
        self.assertFalse(r["ok"])
        self.assertEqual(r["motivo"], "ferramenta desconhecida: nao_existe")
        r = self.rodar(p, args={"app": 5})
        self.assertFalse(r["ok"])
        self.assertTrue(r["motivo"].startswith("argumentos inválidos"))

    def test_frase_log_vai_para_o_log(self):
        f = self.ferr(frase=lambda a: "apagar 'texto secreto'", frase_log=lambda a: "apagar 1 fala")
        p = self.com(f)
        r = self.rodar(p)
        self.assertTrue(r["ok"])
        self.assertEqual(self.confirmar.pedidos[0].frase, "apagar 'texto secreto'")
        self.assertEqual(self.auditoria.da_fase("intencao")[0]["frase"], "apagar 1 fala")
        self.assertEqual(self.auditoria.da_fase("resultado")[0]["frase"], "apagar 1 fala")
        self.assertNotIn("texto secreto", self.auditoria.texto())

    def test_saida_nao_entra_no_log(self):
        f = self.ferr(risco=Risco.VERDE, executar=lambda a: "conteudo-secreto-123")
        p = self.com(f)
        r = self.rodar(p)
        self.assertEqual(r["saida"], "conteudo-secreto-123")
        self.assertNotIn("conteudo-secreto-123", self.auditoria.texto())
        linha = self.auditoria.da_fase("resultado")[0]
        self.assertEqual(linha["tamanho"], len(json.dumps("conteudo-secreto-123", ensure_ascii=False)))

    def test_log_e_mascarado(self):
        mascarar = lambda s: s.replace("XSEGREDO", "***")
        f = self.ferr(frase=lambda a: "Abrir XSEGREDO")
        p = self.com(f, mascarar=mascarar)
        r = self.rodar(p)
        self.assertEqual(r["frase"], "Abrir ***")
        self.assertEqual(self.confirmar.pedidos[0].frase, "Abrir ***")
        self.assertNotIn("XSEGREDO", self.auditoria.texto())

    def test_campos_da_linha_de_intencao(self):
        p = self.com(self.ferr(), simulacao=True)
        self.rodar(p)
        linha = self.auditoria.da_fase("intencao")[0]
        self.assertEqual(set(linha), {"fase", "id", "tarefa", "ferramenta", "risco", "frase", "simulacao"})
        self.assertEqual(linha["risco"], "A")
        self.assertIs(linha["simulacao"], True)
        self.assertEqual(linha["id"], self.confirmar.pedidos[0].id)
        decisao = self.auditoria.da_fase("decisao")[0]
        self.assertEqual(set(decisao), {"fase", "id", "ferramenta", "decisao"})

    def test_campos_da_linha_de_resultado(self):
        p = self.com(self.ferr())
        self.rodar(p)
        linha = self.auditoria.da_fase("resultado")[0]
        self.assertEqual(set(linha), {"fase", "id", "ferramenta", "risco", "frase", "resultado", "tamanho"})


class TestSimulacao(Base):
    def test_simulacao_pergunta_e_nao_executa(self):
        p = self.com(self.ferr(), simulacao=True)
        r = self.rodar(p)
        pedido = self.confirmar.pedidos[0]
        self.assertTrue(pedido.frase.startswith("[SIMULAÇÃO] "))
        self.assertTrue(pedido.simulacao)
        self.assertEqual(self.chamadas, [])
        self.assertTrue(r["ok"])
        self.assertTrue(r["simulado"])
        self.assertEqual(r["saida"], "SIMULAÇÃO: nada foi feito de verdade")
        self.assertEqual(self.auditoria.da_fase("resultado")[0]["resultado"], "simulado")

    def test_simulacao_recusada_continua_recusa(self):
        self.confirmar.resposta = lambda p: Decisao(p.id, False)
        p = self.com(self.ferr(), simulacao=True)
        r = self.rodar(p)
        self.assertFalse(r["ok"])
        self.assertNotIn("simulado", r)

    def test_vira_pagina(self):
        f = self.ferr(vira_pagina=True)
        p = self.com(f)
        r = self.rodar(p)
        self.assertIs(r["virar_pagina"], True)

        p.simulacao = True
        r = self.rodar(p)
        self.assertNotIn("virar_pagina", r)
        p.simulacao = False

        self.confirmar.resposta = lambda ped: Decisao(ped.id, False)
        r = self.rodar(p)
        self.assertNotIn("virar_pagina", r)

        r = self.rodar(p, args={"app": 5})
        self.assertNotIn("virar_pagina", r)

    def test_nao_vira_pagina_quando_a_ferramenta_nao_pede(self):
        p = self.com(self.ferr())
        self.assertNotIn("virar_pagina", self.rodar(p))

    def test_vira_pagina_nao_vale_se_a_execucao_falha(self):
        def executar(a):
            raise RuntimeError("falhou")

        p = self.com(self.ferr(vira_pagina=True, executar=executar))
        self.assertNotIn("virar_pagina", self.rodar(p))


class TestModoObservar(Base):
    def test_modo_observar(self):
        p = self.com(self.ferr(nome="ler_algo", risco=Risco.VERDE), modo="observar")
        p.registrar(self.ferr(nome="abrir_app"))
        p.registrar(self.ferr(nome="desligar_pc", risco=Risco.VERMELHO))
        for nome in ("abrir_app", "desligar_pc"):
            r = self.rodar(p, nome=nome)
            self.assertFalse(r["ok"])
            self.assertEqual(r["motivo"], MOTIVO_OBSERVAR)
            self.assertEqual(r["frase"], "Abrir notepad")
        self.assertEqual(self.confirmar.pedidos, [])
        self.assertEqual(self.chamadas, [])
        self.assertTrue(self.rodar(p, nome="ler_algo")["ok"])
        self.assertEqual(len(self.chamadas), 1)
        self.assertEqual(self.auditoria.fases().count("recusa"), 2)

    def test_modo_observar_nao_grava_intencao(self):
        p = self.com(self.ferr(), modo="observar")
        self.rodar(p)
        self.assertEqual(self.auditoria.fases(), ["recusa"])

    def test_modo_invalido_no_construtor(self):
        with self.assertRaises(ValueError):
            self.portao(modo="solto")

    def test_modo_desconhecido_em_execucao_nao_libera(self):
        p = self.com(self.ferr())
        p.modo = "solto"
        r = self.rodar(p)
        self.assertFalse(r["ok"])
        self.assertEqual(self.chamadas, [])


class TestArgumentos(Base):
    def test_argumentos_invalidos_nao_perguntam(self):
        p = self.com(self.ferr())
        r = self.rodar(p, args={"app": 5})
        self.assertFalse(r["ok"])
        self.assertTrue(r["motivo"].startswith("argumentos inválidos"))
        self.assertEqual(self.confirmar.pedidos, [])
        self.assertEqual(self.chamadas, [])
        self.assertEqual(self.auditoria.fases(), ["recusa"])

    def test_argumentos_que_nao_sao_json(self):
        p = self.com(self.ferr())
        r = self.rodar(p, args={"app": object()})
        self.assertFalse(r["ok"])
        self.assertTrue(r["motivo"].startswith("argumentos inválidos"))

    def test_frase_que_levanta_vira_argumento_invalido(self):
        def frase(a):
            raise ValueError("app não está na lista")

        p = self.com(self.ferr(frase=frase))
        r = self.rodar(p)
        self.assertFalse(r["ok"])
        self.assertEqual(r["motivo"], "argumentos inválidos: app não está na lista")
        self.assertEqual(r["frase"], "")
        self.assertEqual(self.confirmar.pedidos, [])
        self.assertEqual(self.auditoria.fases(), ["recusa"])

    def test_ferramenta_desconhecida(self):
        p = self.com(self.ferr())
        r = p.rodar("nao_existe", {}, tarefa_id="t1")
        self.assertFalse(r["ok"])
        self.assertEqual(r["motivo"], "ferramenta desconhecida: nao_existe")
        self.assertEqual(r["frase"], "")

    def test_frase_e_execucao_usam_os_mesmos_argumentos(self):
        def frase(a):
            a["app"] = "mudou"
            a["extra"] = 1
            return "Abrir o que foi pedido"

        p = self.com(self.ferr(frase=frase))
        r = self.rodar(p, args={"app": "notepad"})
        self.assertTrue(r["ok"])
        self.assertEqual(self.chamadas, [{"app": "notepad"}])

    def test_executar_nao_altera_os_argumentos_de_quem_chamou(self):
        def executar(a):
            a["app"] = "mudou"
            return {}

        p = self.com(self.ferr(risco=Risco.VERDE, executar=executar))
        args = {"app": "notepad"}
        p.rodar("abrir_app", args, tarefa_id="t1")
        self.assertEqual(args, {"app": "notepad"})

    def test_frase_sem_controle_nem_direcao(self):
        esquema = {"type": "object", "properties": {"x": {"type": "string"}}, "required": ["x"],
                   "additionalProperties": False}
        f = self.ferr(esquema=esquema, alvo=None, frase=lambda a: 'Guardar: x = "a\nb\u202ec"')
        p = self.com(f)
        self.rodar(p, args={"x": "1"})
        frase = self.confirmar.pedidos[0].frase
        self.assertNotIn("\n", frase)
        self.assertNotIn("\u202e", frase)
        self.assertLessEqual(len(frase), 800)
        self.assertEqual(frase, 'Guardar: x = "a b c"')

    def test_frase_de_800_passa_inteira(self):
        f = self.ferr(frase=lambda a: "z" * 800)
        p = self.com(f)
        self.assertTrue(self.rodar(p)["ok"])
        self.assertEqual(self.confirmar.pedidos[0].frase, "z" * 800)

    def test_frase_comprida_e_recusada_sem_cortar(self):
        f = self.ferr(frase=lambda a: "z" * 801)
        p = self.com(f)
        r = self.rodar(p)
        self.assertFalse(r["ok"])
        self.assertEqual(r["motivo"], FRASE_LONGA)
        self.assertEqual(r["frase"], "")
        self.assertEqual(self.confirmar.pedidos, [])
        self.assertEqual(self.chamadas, [])
        self.assertEqual(self.auditoria.fases(), ["recusa"])
        self.assertEqual(self.auditoria.linhas[0]["motivo"], FRASE_LONGA)

    def test_frase_comprida_com_frase_log_tambem_e_recusada(self):
        f = self.ferr(frase=lambda a: "z" * 801, frase_log=lambda a: "Abrir algo")
        p = self.com(f)
        r = self.rodar(p)
        self.assertEqual(r["motivo"], FRASE_LONGA)
        self.assertEqual(self.auditoria.da_fase("recusa")[0]["motivo"], FRASE_LONGA)
        self.assertEqual(self.confirmar.pedidos, [])

    def test_frase_comprida_em_simulacao_leva_prefixo(self):
        f = self.ferr(frase=lambda a: "z" * 800)
        p = self.com(f, simulacao=True)
        self.rodar(p)
        frase = self.confirmar.pedidos[0].frase
        self.assertTrue(frase.startswith("[SIMULAÇÃO] z"))
        self.assertEqual(len(frase), 800 + len("[SIMULAÇÃO] "))

    def test_frase_e_medida_depois_da_mascara(self):
        mascarar = lambda s: s.replace("S" * 500, "***")
        f = self.ferr(frase=lambda a: "a" * 400 + "S" * 500)
        p = self.com(f, mascarar=mascarar)
        self.assertTrue(self.rodar(p)["ok"])
        self.assertEqual(self.confirmar.pedidos[0].frase, "a" * 400 + "***")

    def test_motivo_de_recusa_no_log_e_cortado_em_300(self):
        p = self.com(self.ferr())
        nome = "x" * 1000
        r = self.rodar(p, args={"app": "notepad", nome: 1})
        self.assertFalse(r["ok"])
        self.assertIn(nome, r["motivo"])                             # o retorno não é cortado
        linha = self.auditoria.da_fase("recusa")[0]["motivo"]
        self.assertEqual(len(linha), 300)
        self.assertTrue(r["motivo"].startswith(linha))


class TestExecucao(Base):
    def test_erro_em_executar_vira_dado(self):
        def executar(a):
            raise RuntimeError("falhou")

        p = self.com(self.ferr(executar=executar))
        r = self.rodar(p)
        self.assertFalse(r["ok"])
        self.assertEqual(r["motivo"], "RuntimeError: falhou")
        self.assertEqual(r["frase"], "Abrir notepad")
        self.assertEqual(self.auditoria.da_fase("resultado")[0]["resultado"], "RuntimeError: falhou")

    def test_falha_de_ferramenta_com_frase_log_nao_leva_o_texto_ao_log(self):
        def executar(a):
            raise ValueError("valor-secreto-9")

        def frase_que_levanta(a):
            raise ValueError("valor-secreto-9")

        # 1. executar levanta, com frase_log: o retorno traz o motivo inteiro, o log só o tipo.
        p = self.com(self.ferr(executar=executar, frase_log=lambda a: "Guardar algo"))
        r = self.rodar(p)
        self.assertFalse(r["ok"])
        self.assertEqual(r["motivo"], "ValueError: valor-secreto-9")
        self.assertNotIn("valor-secreto-9", self.auditoria.texto())
        self.assertEqual(self.auditoria.da_fase("resultado")[0]["resultado"], "falhou: ValueError")

        # 2. frase levanta, com frase_log: o retorno traz o motivo inteiro, a recusa no log não.
        self.auditoria.linhas.clear()
        p = self.com(self.ferr(frase=frase_que_levanta, frase_log=lambda a: "Guardar algo"))
        r = self.rodar(p)
        self.assertFalse(r["ok"])
        self.assertIn("valor-secreto-9", r["motivo"])
        self.assertNotIn("valor-secreto-9", self.auditoria.texto())
        self.assertEqual(self.auditoria.da_fase("recusa")[0]["motivo"], "argumentos inválidos")

        # 3. sem frase_log, o motivo inteiro continua indo ao log.
        self.auditoria.linhas.clear()
        p = self.com(self.ferr(executar=executar))
        self.rodar(p)
        self.assertEqual(self.auditoria.da_fase("resultado")[0]["resultado"], "ValueError: valor-secreto-9")
        self.auditoria.linhas.clear()
        p = self.com(self.ferr(frase=frase_que_levanta))
        self.rodar(p)
        self.assertIn("valor-secreto-9", self.auditoria.da_fase("recusa")[0]["motivo"])

    def test_prazo_da_ferramenta(self):
        solta = threading.Event()
        self.addCleanup(solta.set)

        def executar(a):
            solta.wait(5)
            return {}

        p = self.com(self.ferr(risco=Risco.VERDE, executar=executar, prazo_s=0.2))
        t0 = time.monotonic()
        r = self.rodar(p)
        self.assertLess(time.monotonic() - t0, 2.0)
        self.assertFalse(r["ok"])
        self.assertEqual(r["motivo"], "tempo esgotado")

    def test_retorno_e_mascarado(self):
        mascarar = lambda s: s.replace("XSEGREDO", "***")
        p = self.com(self.ferr(risco=Risco.VERDE, executar=lambda a: {"t": "XSEGREDO", "l": ["XSEGREDO 1"]}),
                     mascarar=mascarar)
        r = self.rodar(p)
        self.assertEqual(r["saida"], {"t": "***", "l": ["*** 1"]})

    def test_motivo_longo_e_mascarado_antes_do_corte(self):
        def executar(a):
            raise RuntimeError("a" * 270 + CHAVE_FALSA)

        p = self.com(self.ferr(risco=Risco.VERDE, executar=executar), mascarar=mascarar)
        r = self.rodar(p)
        self.assertFalse(r["ok"])
        self.assertNotIn("sk-ant-", r["motivo"])
        self.assertNotIn("sk-ant-", self.auditoria.texto())

    def test_motivo_de_erro_e_mascarado(self):
        def executar(a):
            raise RuntimeError("chave XSEGREDO")

        mascarar = lambda s: s.replace("XSEGREDO", "***")
        p = self.com(self.ferr(risco=Risco.VERDE, executar=executar), mascarar=mascarar)
        r = self.rodar(p)
        self.assertEqual(r["motivo"], "RuntimeError: chave ***")
        self.assertNotIn("XSEGREDO", self.auditoria.texto())

    def test_rodar_nunca_levanta(self):
        def frase(a):
            raise KeyError("x")

        p = self.com(self.ferr(frase=frase))
        r = self.rodar(p)
        self.assertFalse(r["ok"])
        self.assertIsInstance(r["motivo"], str)

    def test_saida_nao_json_vira_texto(self):
        p = self.com(self.ferr(risco=Risco.VERDE, executar=lambda a: {"p": Path("x")}))
        r = self.rodar(p)
        self.assertTrue(r["ok"])
        self.assertEqual(r["saida"], {"p": "x"})


class TestRegistro(Base):
    def test_registro_recusa_repetido_e_esquema_ruim(self):
        p = self.portao()
        p.registrar(self.ferr())
        with self.assertRaises(ValueError):
            p.registrar(self.ferr())
        with self.assertRaises(EsquemaNaoSuportado):
            p.registrar(self.ferr(nome="outra_coisa", esquema={"type": "object", "properties": {}}))
        with self.assertRaises(ValueError):
            p.registrar(self.ferr(nome="Abrir App"))
        self.assertEqual([f.nome for f in p.ferramentas()], ["abrir_app"])

    def test_nome_fora_do_padrao(self):
        p = self.portao()
        for nome in ("ab", "a" * 41, "abrir-app", "abrir1app", ""):
            with self.subTest(nome=nome):
                with self.assertRaises(ValueError):
                    p.registrar(self.ferr(nome=nome))

    def test_descricoes_api(self):
        p = self.portao()
        a = self.ferr(nome="primeira")
        b = self.ferr(nome="segunda", risco=Risco.VERDE, esquema=SEM_ARGS)
        p.registrar(a)
        p.registrar(b)
        self.assertEqual(p.descricoes_api(), [
            {"name": a.nome, "description": a.descricao, "input_schema": a.esquema},
            {"name": b.nome, "description": b.descricao, "input_schema": b.esquema},
        ])
        self.assertEqual(p.ferramentas(), [a, b])


class TestArmazemSempre(Base):
    def test_armazem_sempre(self):
        self.assertFalse(self.sempre.tem("abrir_app", "notepad"))
        self.sempre.marcar("abrir_app", "notepad")
        self.sempre.marcar("abrir_app", "notepad")
        self.sempre.marcar("abrir_app", "calc")
        self.assertTrue(self.sempre.tem("abrir_app", "notepad"))
        self.assertFalse(self.sempre.tem("abrir_app", "paint"))
        self.assertFalse(self.sempre.tem("outra", "notepad"))
        lista = self.sempre.listar()
        self.assertEqual(len(lista), 2)
        self.assertEqual({(l["ferramenta"], l["alvo"]) for l in lista},
                         {("abrir_app", "notepad"), ("abrir_app", "calc")})
        self.assertTrue(all(set(l) == {"ferramenta", "alvo", "criado_em"} and l["criado_em"] for l in lista))

        self.con.close()
        con2, trava2 = banco.abrir(self.caminho)
        self.addCleanup(con2.close)
        novo = ArmazemSempre(con2, trava2)
        novo.criar_esquema()
        self.assertTrue(novo.tem("abrir_app", "notepad"))
        self.assertEqual(len(novo.listar()), 2)

        self.assertTrue(novo.desfazer("abrir_app", "notepad"))
        self.assertFalse(novo.desfazer("abrir_app", "notepad"))
        self.assertFalse(novo.tem("abrir_app", "notepad"))
        self.assertEqual([l["alvo"] for l in novo.listar()], ["calc"])

    def test_criar_esquema_duas_vezes(self):
        self.sempre.marcar("abrir_app", "notepad")
        self.sempre.criar_esquema()
        self.assertTrue(self.sempre.tem("abrir_app", "notepad"))


if __name__ == "__main__":
    unittest.main()
