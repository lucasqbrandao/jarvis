"""Testes do laço do agente."""
from __future__ import annotations

import dataclasses
import json
import tempfile
import threading
import unittest
from datetime import date, datetime
from pathlib import Path

from jarvis import banco
from jarvis.cerebro.pedido import bytes_do_pedido
from jarvis.config import Config
from jarvis.gasto import Gasto, custo_usd, pior_caso_usd
from jarvis.laco import Evento, Laco
from jarvis.mascara import MARCA, mascarar
from jarvis.memoria import Memoria
from jarvis.persona import SISTEMA
from jarvis.portao import ArmazemSempre, Decisao, Portao
from jarvis.tipos import ChamadaFerramenta, ErroCerebro, Ferramenta, Resposta, Risco, Uso
from tests.falso import CerebroFalso, resposta_ferramenta, resposta_texto

CHAVE_FALSA = "sk-" + "ant-api03-" + "AbCdEfGhIjKlMnOpQrStUvWx"
AGORA = datetime(2026, 11, 20, 10, 30)
HOJE = date(2026, 11, 20)

ESQUEMA_X = {"type": "object", "properties": {"x": {"type": "integer"}}, "required": ["x"],
             "additionalProperties": False}
ESQUEMA_APP = {"type": "object", "properties": {"app": {"type": "string", "minLength": 1, "maxLength": 30}},
               "required": ["app"], "additionalProperties": False}
SEM_ARGS = {"type": "object", "properties": {}, "additionalProperties": False}

FALHA_REDE = "Sem conexão com a internet."


def erro_rede(mensagem=FALHA_REDE, *, tentar_de_novo=True, enviado=False, tipo="rede") -> ErroCerebro:
    return ErroCerebro(tipo, mensagem, tentar_de_novo=tentar_de_novo, enviado=enviado)


def assert_mensagens_validas(tc: unittest.TestCase, mensagens: list[dict], *, termina_em_assistente: bool) -> None:
    """Papéis alternando a partir de `user`; todo `tool_use` com o `tool_result` na mensagem seguinte."""
    esperado = "user"
    for i, m in enumerate(mensagens):
        tc.assertEqual(m["role"], esperado, f"papel errado na mensagem {i}")
        esperado = "assistant" if esperado == "user" else "user"
    for i, m in enumerate(mensagens):
        if m["role"] != "assistant" or not isinstance(m["content"], list):
            continue
        ids = sorted(b["id"] for b in m["content"] if b.get("type") == "tool_use")
        if not ids:
            continue
        tc.assertLess(i + 1, len(mensagens), "tool_use sem a mensagem de retorno")
        seguinte = mensagens[i + 1]
        tc.assertEqual(seguinte["role"], "user")
        retornos = sorted(b["tool_use_id"] for b in seguinte["content"] if b.get("type") == "tool_result")
        tc.assertEqual(ids, retornos, f"tool_result não confere com tool_use na mensagem {i}")
    if termina_em_assistente and mensagens:
        tc.assertEqual(mensagens[-1]["role"], "assistant", "a última mensagem deveria ser do assistente")


def assert_historico_valido(tc: unittest.TestCase, historico: list[dict]) -> None:
    assert_mensagens_validas(tc, historico, termina_em_assistente=True)


class AuditoriaLista:
    def __init__(self, falha_na_fase: str | None = None):
        self.linhas: list[dict] = []
        self.falha_na_fase = falha_na_fase

    def registrar(self, evento: dict) -> None:
        if self.falha_na_fase is not None and evento.get("fase") == self.falha_na_fase:
            raise OSError("disco cheio")
        self.linhas.append(json.loads(json.dumps(evento)))


class RelogioManual:
    def __init__(self, t: float = 1000.0):
        self.t = t

    def __call__(self) -> float:
        return self.t


class Base(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.con, self.trava = banco.abrir(Path(self._dir.name) / "jarvis.db")
        self.addCleanup(self.con.close)
        self.memoria = Memoria(self.con, self.trava, agora=lambda: AGORA)
        self.memoria.criar_esquema()
        self.sempre = ArmazemSempre(self.con, self.trava)
        self.sempre.criar_esquema()
        self.parado = threading.Event()
        self.eventos: list[Evento] = []
        self.esperas: list[float] = []
        self.chamadas: list[tuple[str, dict]] = []
        self.pedidos_de_confirmacao: list = []
        self.responder_confirmacao = lambda pedido: Decisao(pedido.id, True)
        self.explodir_em: str | None = None
        self.relogio = RelogioManual()
        self.dormir = self.esperas.append
        self.auditoria = AuditoriaLista()

    # ----- montagem -----

    def confirmar(self, pedido):
        self.pedidos_de_confirmacao.append(pedido)
        return self.responder_confirmacao(pedido)

    def emitir(self, evento: Evento) -> None:
        if self.explodir_em is not None and evento.tipo == self.explodir_em:
            raise RuntimeError("falha de mentira ao emitir")
        self.eventos.append(evento)

    def novo_gasto(self, teto_dia=3.0, teto_tarefa=0.5) -> Gasto:
        g = Gasto(self.con, self.trava, teto_dia_usd=teto_dia, teto_tarefa_usd=teto_tarefa, hoje=lambda: HOJE)
        g.criar_esquema()
        return g

    def ferramenta(self, nome, risco=Risco.VERDE, executar=None, frase=None, esquema=ESQUEMA_X,
                   alvo=None, **kw) -> Ferramenta:
        def executar_padrao(args):
            self.chamadas.append((nome, args))
            return {"eco": args.get("x")}

        return Ferramenta(
            nome=nome, risco=risco, descricao="Ferramenta de teste para o laço do agente.",
            esquema=esquema, executar=executar or executar_padrao,
            frase=frase or (lambda a: f"Repetir {a.get('x')}"), alvo=alvo, **kw)

    def montar(self, roteiro, *, config=None, gasto=None, ferramentas=None, resumo=None, mascarar_texto=None,
               auditoria=None, relogio=None) -> Laco:
        self.config = config or Config()
        self.cerebro = CerebroFalso(roteiro)
        self.cerebro_resumo = resumo
        self.gasto = gasto or self.novo_gasto()
        self.portao = Portao(auditoria=auditoria or self.auditoria, sempre=self.sempre, parado=self.parado,
                             confirmar=self.confirmar)
        for f in (self.ferramenta("eco"),) if ferramentas is None else ferramentas:
            self.portao.registrar(f)
        kw = {} if mascarar_texto is None else {"mascarar": mascarar_texto}
        return Laco(cerebro=self.cerebro, cerebro_resumo=resumo, portao=self.portao, gasto=self.gasto,
                    memoria=self.memoria, config=self.config, parado=self.parado, emitir=self.emitir,
                    agora=lambda: AGORA, relogio=relogio or self.relogio, dormir=self.dormir, **kw)

    def rodar(self, laco: Laco, texto="oi", historico=None, tarefa_id="t1") -> list[dict]:
        historico = [] if historico is None else historico
        laco.rodar_tarefa(tarefa_id, texto, historico)
        self.assertEqual(self.tipos()[-1], "tarefa_fim")
        self.assertEqual(self.tipos().count("tarefa_fim"), 1)
        return historico

    # ----- leitura -----

    def tipos(self) -> list[str]:
        return [e.tipo for e in self.eventos]

    def eventos_de(self, tipo: str) -> list[dict]:
        return [e.dados for e in self.eventos if e.tipo == tipo]

    def conversa(self) -> list[tuple]:
        return [tuple(l) for l in self.con.execute("SELECT quem, texto FROM conversa ORDER BY id")]


def historico_antigo() -> list[dict]:
    return [{"role": "user", "content": [{"type": "text", "text": "<contexto>\nantigo\n</contexto>"},
                                         {"type": "text", "text": "pergunta antiga"}]},
            {"role": "assistant", "content": [{"type": "text", "text": "resposta antiga"}]}]


def historico_grande(pares: int = 4, tamanho: int = 3000) -> list[dict]:
    h: list[dict] = []
    for i in range(pares):
        h.append({"role": "user", "content": [{"type": "text", "text": "<contexto>\nHOJE: x\n</contexto>"},
                                              {"type": "text", "text": f"pergunta {i} " + "a" * tamanho}]})
        h.append({"role": "assistant", "content": [{"type": "text", "text": f"resposta {i} " + "b" * tamanho}]})
    return h


def duas_chamadas(id_a="tu_a", x_a=1, id_b="tu_b", x_b=2, nome="eco"):
    blocos = [{"type": "tool_use", "id": id_a, "name": nome, "input": {"x": x_a}},
              {"type": "tool_use", "id": id_b, "name": nome, "input": {"x": x_b}}]
    return Resposta(texto="", chamadas=(ChamadaFerramenta(id_a, nome, {"x": x_a}),
                                        ChamadaFerramenta(id_b, nome, {"x": x_b})),
                    motivo_parada="tool_use", modelo="claude-opus-5-5", uso=Uso(100, 20, 0, 0), blocos=blocos)


def com_motivo(resposta, motivo):
    return dataclasses.replace(resposta, motivo_parada=motivo)


class TestResposta(Base):
    def test_resposta_simples(self):
        laco = self.montar([resposta_texto("Bom dia, senhor.")])
        historico = self.rodar(laco)
        tipos = self.tipos()
        deltas = [t for t in tipos if t == "texto_delta"]
        self.assertGreaterEqual(len(deltas), 1)
        self.assertEqual(tipos[:len(deltas)], deltas)
        self.assertEqual(tipos[len(deltas):], ["custo", "texto_fim", "tarefa_fim"])
        self.assertEqual("".join(d["texto"] for d in self.eventos_de("texto_delta")), "Bom dia, senhor.")
        self.assertEqual(self.eventos_de("texto_fim"), [{"texto": "Bom dia, senhor."}])
        self.assertEqual(self.eventos_de("tarefa_fim"), [{"tarefa_id": "t1"}])
        self.assertEqual([m["role"] for m in historico], ["user", "assistant"])
        self.assertEqual(self.conversa(), [("voce", "oi"), ("assistente", "Bom dia, senhor.")])
        custo = self.eventos_de("custo")[0]
        self.assertEqual(custo["usd"], 0.0008)
        self.assertEqual(custo["dia_usd"], 0.0008)
        self.assertEqual(custo["tarefa_usd"], 0.0008)
        self.assertFalse(custo["estimado"])
        self.assertEqual(custo["modelo"], "claude-opus-5-5")
        assert_historico_valido(self, historico)

    def test_pedido_ao_cerebro_usa_a_config_e_o_sistema(self):
        laco = self.montar([resposta_texto("ok")], config=Config(esforco="high", max_tokens=2048))
        historico = self.rodar(laco)
        pedido = self.cerebro.pedidos[0]
        self.assertEqual(pedido["sistema"], SISTEMA)
        self.assertEqual(pedido["modelo"], "claude-opus-5-5")
        self.assertEqual(pedido["esforco"], "high")
        self.assertEqual(pedido["max_tokens"], 2048)
        self.assertEqual([f["name"] for f in pedido["ferramentas"]], ["eco"])
        assert_historico_valido(self, historico)

    def test_mensagem_do_usuario_leva_o_contexto(self):
        laco = self.montar([resposta_texto("ok")])
        historico = self.rodar(laco, "oi")
        conteudo = historico[0]["content"]
        self.assertEqual(len(conteudo), 2)
        self.assertEqual(conteudo[0]["type"], "text")
        self.assertTrue(conteudo[0]["text"].startswith("<contexto>"))
        self.assertIn("HOJE: 20/11/2026 10:30 (sexta-feira)", conteudo[0]["text"])
        self.assertEqual(conteudo[1], {"type": "text", "text": "oi"})
        assert_historico_valido(self, historico)

    def test_contexto_usa_fatos_e_limite(self):
        for chave in ("a_chave", "b_chave", "c_chave"):
            self.memoria.lembrar(chave, f"valor {chave}", "teste")
        laco = self.montar([resposta_texto("ok")], config=Config(max_fatos_no_contexto=2))
        historico = self.rodar(laco)
        contexto = historico[0]["content"][0]["text"]
        self.assertIn("- a_chave: valor a_chave", contexto)
        self.assertIn("- b_chave: valor b_chave", contexto)
        self.assertNotIn("c_chave", contexto)
        assert_historico_valido(self, historico)

    def test_a_fala_atual_nao_volta_como_lembranca(self):
        self.memoria.registrar_fala("voce", "gosto de pão de queijo")
        laco = self.montar([resposta_texto("ok")])
        historico = self.rodar(laco, "pão de queijo quentinho")
        contexto = historico[0]["content"][0]["text"]
        self.assertIn("você disse: \"gosto [de]", contexto)
        self.assertNotIn("quentinho", contexto)
        self.assertEqual(self.conversa()[1], ("voce", "pão de queijo quentinho"))
        assert_historico_valido(self, historico)

    def test_texto_do_usuario_e_mascarado_antes_do_modelo(self):
        laco = self.montar([resposta_texto("ok")], mascarar_texto=mascarar)
        historico = self.rodar(laco, "minha chave é " + CHAVE_FALSA)
        pedidos = json.dumps(self.cerebro.pedidos, ensure_ascii=False)
        self.assertNotIn(CHAVE_FALSA, pedidos)
        self.assertIn(MARCA, pedidos)
        self.assertNotIn(CHAVE_FALSA, json.dumps(historico, ensure_ascii=False))
        self.assertNotIn(CHAVE_FALSA, json.dumps(self.conversa(), ensure_ascii=False))
        assert_historico_valido(self, historico)

    def test_blocos_voltam_sem_alteracao(self):
        blocos = [{"type": "thinking", "thinking": "hum", "signature": "assinatura"},
                  {"type": "text", "text": "olá"}]
        resposta = dataclasses.replace(resposta_texto("olá"), blocos=blocos)
        laco = self.montar([resposta])
        historico = self.rodar(laco)
        self.assertEqual(historico[1], {"role": "assistant", "content": blocos})
        assert_historico_valido(self, historico)

    def test_custo_usa_o_modelo_que_respondeu(self):
        laco = self.montar([resposta_texto("oi", modelo="claude-fable-5-2")])
        historico = self.rodar(laco)
        custo = self.eventos_de("custo")[0]
        self.assertEqual(custo["modelo"], "claude-fable-5-2")
        self.assertEqual(custo["usd"], custo_usd("claude-fable-5-2", Uso(100, 20, 0, 0))[0])
        self.assertEqual(custo["usd"], 0.0016)
        assert_historico_valido(self, historico)

    def test_modelo_desconhecido_vira_custo_estimado(self):
        laco = self.montar([resposta_texto("oi", modelo="modelo-novo")])
        historico = self.rodar(laco)
        self.assertTrue(self.eventos_de("custo")[0]["estimado"])
        assert_historico_valido(self, historico)

    def test_historico_anterior_segue_intacto(self):
        antigo = historico_antigo()
        copia = json.loads(json.dumps(antigo))
        laco = self.montar([resposta_texto("ok")])
        historico = self.rodar(laco, "outra", antigo)
        self.assertEqual(historico[:2], copia)
        self.assertEqual(len(historico), 4)
        assert_historico_valido(self, historico)


class TestFerramentas(Base):
    def test_ferramenta_verde_e_segunda_chamada(self):
        laco = self.montar([resposta_ferramenta("eco", {"x": 1}), resposta_texto("pronto")])
        historico = self.rodar(laco)
        self.assertEqual(len(self.cerebro.pedidos), 2)
        ultima = self.cerebro.pedidos[1]["mensagens"][-1]
        self.assertEqual(ultima["role"], "user")
        self.assertEqual(len(ultima["content"]), 1)
        bloco = ultima["content"][0]
        self.assertEqual(set(bloco), {"type", "tool_use_id", "content", "is_error"})
        self.assertEqual(bloco["type"], "tool_result")
        self.assertEqual(bloco["tool_use_id"], "tu_1")
        self.assertIs(bloco["is_error"], False)
        conteudo = json.loads(bloco["content"])
        self.assertEqual(conteudo, {"ok": True, "saida": {"eco": 1}})
        self.assertNotIn("frase", conteudo)
        self.assertEqual(self.chamadas, [("eco", {"x": 1})])
        self.assertEqual([m["role"] for m in historico], ["user", "assistant", "user", "assistant"])
        assert_historico_valido(self, historico)

    def test_ferramenta_fim_traz_a_frase(self):
        laco = self.montar([resposta_ferramenta("eco", {"x": 7}), resposta_texto("pronto")])
        historico = self.rodar(laco)
        self.assertEqual(self.eventos_de("ferramenta_inicio"), [{"id": "tu_1", "nome": "eco"}])
        self.assertEqual(self.eventos_de("ferramenta_fim"),
                         [{"id": "tu_1", "nome": "eco", "ok": True, "resumo": "ok", "frase": "Repetir 7"}])
        tipos = self.tipos()
        self.assertLess(tipos.index("ferramenta_inicio"), tipos.index("ferramenta_fim"))
        assert_historico_valido(self, historico)

    def test_duas_ferramentas_um_so_retorno(self):
        laco = self.montar([duas_chamadas(), resposta_texto("pronto")])
        historico = self.rodar(laco)
        self.assertEqual(len(self.cerebro.pedidos), 2)
        mensagens = self.cerebro.pedidos[1]["mensagens"]
        self.assertEqual([m["role"] for m in mensagens], ["user", "assistant", "user"])
        retornos = mensagens[-1]["content"]
        self.assertEqual([b["tool_use_id"] for b in retornos], ["tu_a", "tu_b"])
        self.assertEqual([json.loads(b["content"])["saida"] for b in retornos], [{"eco": 1}, {"eco": 2}])
        self.assertEqual([(e.tipo, e.dados["id"]) for e in self.eventos if e.tipo.startswith("ferramenta_")],
                         [("ferramenta_inicio", "tu_a"), ("ferramenta_fim", "tu_a"),
                          ("ferramenta_inicio", "tu_b"), ("ferramenta_fim", "tu_b")])
        assert_historico_valido(self, historico)

    def test_recusa_da_pessoa_volta_como_erro(self):
        self.responder_confirmacao = lambda pedido: Decisao(pedido.id, False)
        amarela = self.ferramenta("abrir_app", Risco.AMARELO, esquema=ESQUEMA_APP,
                                  frase=lambda a: f"Abrir {a['app']}", alvo=lambda a: a["app"])
        laco = self.montar([resposta_ferramenta("abrir_app", {"app": "notepad"}), resposta_texto("entendido")],
                           ferramentas=[amarela])
        historico = self.rodar(laco)
        self.assertEqual(self.chamadas, [])
        self.assertEqual(len(self.pedidos_de_confirmacao), 1)
        bloco = self.cerebro.pedidos[1]["mensagens"][-1]["content"][0]
        self.assertIs(bloco["is_error"], True)
        self.assertIn("a pessoa não confirmou", bloco["content"])
        fim = self.eventos_de("ferramenta_fim")[0]
        self.assertFalse(fim["ok"])
        self.assertEqual(fim["resumo"], "a pessoa não confirmou")
        self.assertEqual(fim["frase"], "Abrir notepad")
        assert_historico_valido(self, historico)

    def test_erro_de_ferramenta_volta_como_dado(self):
        laco = self.montar([resposta_ferramenta("nao_existe", {}), resposta_texto("não consegui")])
        historico = self.rodar(laco)
        self.assertEqual(len(self.cerebro.pedidos), 2)
        bloco = self.cerebro.pedidos[1]["mensagens"][-1]["content"][0]
        self.assertIs(bloco["is_error"], True)
        self.assertIn("ferramenta desconhecida", bloco["content"])
        self.assertNotIn("erro", self.tipos())
        assert_historico_valido(self, historico)

    def test_aviso_do_portao_vira_evento(self):
        laco = self.montar([resposta_ferramenta("eco", {"x": 1}), resposta_texto("pronto")],
                           auditoria=AuditoriaLista(falha_na_fase="resultado"))
        historico = self.rodar(laco)
        self.assertEqual(self.eventos_de("aviso"), [{"texto": "ação feita, mas o log de resultado falhou"}])
        bloco = self.cerebro.pedidos[1]["mensagens"][-1]["content"][0]
        self.assertIs(bloco["is_error"], False)
        self.assertNotIn("aviso", json.loads(bloco["content"]))
        assert_historico_valido(self, historico)

    def test_resultado_grande_e_cortado(self):
        grande = self.ferramenta("eco", executar=lambda a: "z" * 20000)
        laco = self.montar([resposta_ferramenta("eco", {"x": 1}), resposta_texto("pronto")], ferramentas=[grande])
        historico = self.rodar(laco)
        bloco = self.cerebro.pedidos[1]["mensagens"][-1]["content"][0]
        self.assertEqual(len(bloco["content"]), 6000)
        assert_historico_valido(self, historico)

    def test_simulado_aparece_como_resumo(self):
        amarela = self.ferramenta("abrir_app", Risco.AMARELO, esquema=ESQUEMA_APP,
                                  frase=lambda a: f"Abrir {a['app']}", alvo=lambda a: a["app"])
        laco = self.montar([resposta_ferramenta("abrir_app", {"app": "notepad"}), resposta_texto("feito")],
                           ferramentas=[amarela])
        self.portao.simulacao = True
        historico = self.rodar(laco)
        self.assertEqual(self.chamadas, [])
        fim = self.eventos_de("ferramenta_fim")[0]
        self.assertTrue(fim["ok"])
        self.assertEqual(fim["resumo"], "simulado")
        self.assertTrue(fim["frase"].startswith("[SIMULAÇÃO]"))
        assert_historico_valido(self, historico)

    def test_parada_entre_ferramentas(self):
        liga = self.ferramenta("liga_parado", executar=lambda a: self.parado.set() or "parei", esquema=SEM_ARGS)
        blocos = [{"type": "tool_use", "id": "tu_a", "name": "liga_parado", "input": {}},
                  {"type": "tool_use", "id": "tu_b", "name": "eco", "input": {"x": 2}}]
        resposta = dataclasses.replace(
            duas_chamadas(), blocos=blocos,
            chamadas=(ChamadaFerramenta("tu_a", "liga_parado", {}), ChamadaFerramenta("tu_b", "eco", {"x": 2})))
        laco = self.montar([resposta], ferramentas=[liga, self.ferramenta("eco")])
        historico = self.rodar(laco)
        self.assertEqual(self.chamadas, [])
        self.assertEqual(len(self.cerebro.pedidos), 1)
        self.assertEqual([m["role"] for m in historico], ["user", "assistant", "user", "assistant"])
        retornos = historico[2]["content"]
        self.assertEqual([b["tool_use_id"] for b in retornos], ["tu_a", "tu_b"])
        self.assertIs(retornos[0]["is_error"], False)
        self.assertIs(retornos[1]["is_error"], True)
        self.assertIn("não executado: parado pela pessoa", retornos[1]["content"])
        self.assertIn("parado", self.tipos())
        self.assertEqual(self.tipos()[-2:], ["parado", "tarefa_fim"])
        assert_historico_valido(self, historico)


class TestParadaDoModelo(Base):
    def test_recusa_do_modelo_nao_executa_nada(self):
        resposta = com_motivo(resposta_ferramenta("eco", {"x": 1}), "refusal")
        laco = self.montar([resposta])
        historico = self.rodar(laco, "faça algo", historico_antigo())
        self.assertEqual(self.chamadas, [])
        self.assertEqual(self.eventos_de("erro"), [{"texto": "O modelo recusou este pedido. Nada foi executado."}])
        self.assertEqual(historico, historico_antigo())
        self.assertNotIn("ferramenta_inicio", self.tipos())
        assert_historico_valido(self, historico)

    def test_corte_por_tamanho_nao_executa_nada(self):
        resposta = com_motivo(resposta_ferramenta("eco", {"x": 1}, texto="vou fazer"), "max_tokens")
        laco = self.montar([resposta])
        historico = self.rodar(laco)
        self.assertEqual(self.chamadas, [])
        self.assertEqual(self.eventos_de("erro"),
                         [{"texto": "A resposta foi cortada por tamanho. Nada foi executado."}])
        self.assertEqual(historico[-1], {"role": "assistant",
                                         "content": [{"type": "text", "text": "(resposta cortada por tamanho)"}]})
        self.assertEqual(len(historico), 2)
        assert_historico_valido(self, historico)

    def test_motivo_inesperado(self):
        for motivo in ("pause_turn", "model_context_window_exceeded"):
            with self.subTest(motivo):
                self.eventos.clear()
                self.chamadas.clear()
                laco = self.montar([com_motivo(resposta_ferramenta("eco", {"x": 1}), motivo)])
                historico = self.rodar(laco, tarefa_id=f"t_{motivo}")
                self.assertEqual(self.chamadas, [])
                self.assertEqual(self.eventos_de("erro"), [{"texto": f"motivo de parada inesperado: {motivo}"}])
                self.assertEqual(historico[-1], {"role": "assistant",
                                                 "content": [{"type": "text", "text": "(resposta interrompida)"}]})
                assert_historico_valido(self, historico)

    def test_stop_sequence_termina_como_end_turn(self):
        laco = self.montar([com_motivo(resposta_texto("fim"), "stop_sequence")])
        historico = self.rodar(laco)
        self.assertEqual(self.eventos_de("texto_fim"), [{"texto": "fim"}])
        assert_historico_valido(self, historico)

    def test_resposta_vazia_nao_deixa_mensagem_sem_conteudo(self):
        vazia = Resposta(texto="", chamadas=(), motivo_parada="end_turn", modelo="claude-opus-5-5",
                         uso=Uso(100, 0, 0, 0), blocos=[])
        laco = self.montar([vazia, resposta_texto("agora sim")])
        historico = self.rodar(laco)
        self.assertEqual(historico[-1], {"role": "assistant",
                                         "content": [{"type": "text", "text": "(sem resposta)"}]})
        self.assertEqual(self.eventos_de("aviso"), [{"texto": "O modelo não respondeu nada desta vez."}])
        self.assertEqual(self.eventos_de("texto_fim"), [])
        self.assertEqual(self.conversa(), [("voce", "oi")])
        assert_historico_valido(self, historico)
        self.eventos.clear()
        self.rodar(laco, "de novo", historico)
        for m in self.cerebro.pedidos[1]["mensagens"]:
            self.assertTrue(m["content"], m)

    def test_resposta_so_com_espacos_conta_como_vazia(self):
        laco = self.montar([resposta_texto("   ")])
        historico = self.rodar(laco)
        self.assertEqual(historico[-1]["content"], [{"type": "text", "text": "(sem resposta)"}])
        self.assertEqual(self.eventos_de("aviso"), [{"texto": "O modelo não respondeu nada desta vez."}])
        self.assertEqual(self.conversa(), [("voce", "oi")])

    def test_tool_use_sem_chamadas_nao_deixa_o_historico_invalido(self):
        resposta = dataclasses.replace(resposta_texto("x"), motivo_parada="tool_use")
        laco = self.montar([resposta])
        historico = self.rodar(laco)
        self.assertEqual(self.eventos_de("erro"), [{"texto": "motivo de parada inesperado: tool_use"}])
        self.assertEqual(len(self.cerebro.pedidos), 1)
        assert_historico_valido(self, historico)


class TestTetos(Base):
    def test_teto_barra_antes_do_pedido(self):
        laco = self.montar([resposta_texto("não deveria chegar")], gasto=self.novo_gasto(teto_tarefa=0.0001))
        historico = self.rodar(laco)
        self.assertEqual(self.cerebro.pedidos, [])
        texto = self.eventos_de("erro")[0]["texto"]
        self.assertIn("teto", texto)
        self.assertIn("da tarefa", texto)
        self.assertEqual(self.gasto.do_dia(), 0.0)
        assert_historico_valido(self, historico)

    def reserva_do_primeiro_pedido(self, historico) -> str:
        """A reserva que o laço tentou fazer, com vírgula decimal, como a frase do teto a mostra."""
        usd = pior_caso_usd(self.config.modelo, bytes_do_pedido(
            mensagens=historico[:1], ferramentas=self.portao.descricoes_api(), sistema=SISTEMA),
            self.config.max_tokens)
        return f"{usd:.2f}".replace(".", ",")

    def test_teto_do_dia_diz_os_valores(self):
        gasto = self.novo_gasto(teto_dia=3.0, teto_tarefa=3.0)
        gasto.reservar("outra", 2.95)
        laco = self.montar([resposta_texto("não deveria chegar")], gasto=gasto)
        historico = self.rodar(laco)
        self.assertEqual(self.cerebro.pedidos, [])
        reserva = self.reserva_do_primeiro_pedido(historico)
        self.assertEqual(self.eventos_de("erro"), [
            {"texto": f"Parei: a reserva do próximo pedido (US$ {reserva}) não cabe no teto de gasto do dia "
                      f"(US$ 3,00). Gasto de hoje até aqui: US$ 2,95."}])
        assert_historico_valido(self, historico)

    def test_teto_da_tarefa_diz_os_valores(self):
        gasto = self.novo_gasto(teto_dia=3.0, teto_tarefa=0.5)
        gasto.reservar("t1", 0.4)
        laco = self.montar([resposta_texto("não deveria chegar")], gasto=gasto)
        historico = self.rodar(laco)
        self.assertEqual(self.cerebro.pedidos, [])
        reserva = self.reserva_do_primeiro_pedido(historico)
        self.assertNotEqual(reserva, "0,00")
        self.assertEqual(self.eventos_de("erro"), [
            {"texto": f"Parei: a reserva do próximo pedido (US$ {reserva}) não cabe no teto de gasto da tarefa "
                      f"(US$ 0,50). Gasto da tarefa até aqui: US$ 0,40."}])
        assert_historico_valido(self, historico)

    def test_limite_de_pedidos_por_tarefa(self):
        laco = self.montar([resposta_ferramenta("eco", {"x": 1})] * 3, config=Config(max_pedidos_por_tarefa=3))
        historico = self.rodar(laco)
        self.assertEqual(len(self.cerebro.pedidos), 3)
        self.assertEqual(len(self.chamadas), 3)
        self.assertEqual(self.eventos_de("erro"), [{"texto": "limite de passos por tarefa atingido"}])
        assert_historico_valido(self, historico)

    def test_prazo_total_da_tarefa(self):
        def pedir_e_passar_o_tempo(mensagens):
            self.relogio.t += 301
            return resposta_ferramenta("eco", {"x": 1})

        laco = self.montar([pedir_e_passar_o_tempo, resposta_texto("não deveria chegar")],
                           config=Config(prazo_tarefa_s=300))
        historico = self.rodar(laco)
        self.assertEqual(len(self.cerebro.pedidos), 1)
        self.assertEqual(self.eventos_de("erro"), [{"texto": "tempo da tarefa esgotado"}])
        assert_historico_valido(self, historico)


class TestErrosDoCerebro(Base):
    def test_tres_erros_de_rede_param(self):
        laco = self.montar([erro_rede(), erro_rede(), erro_rede()])
        historico = self.rodar(laco)
        self.assertEqual(len(self.cerebro.pedidos), 3)
        self.assertEqual(self.esperas, [2, 6])
        self.assertEqual(self.eventos_de("erro"), [{"texto": FALHA_REDE}])
        self.assertEqual(self.gasto.do_dia(), 0.0)
        assert_historico_valido(self, historico)

    def test_dois_erros_e_depois_resposta(self):
        laco = self.montar([erro_rede(), erro_rede(), resposta_texto("voltei")])
        historico = self.rodar(laco)
        self.assertEqual(self.esperas, [2, 6])
        self.assertIn("texto_fim", self.tipos())
        self.assertNotIn("erro", self.tipos())
        self.assertEqual(self.gasto.do_dia(), custo_usd("claude-opus-5-5", Uso(100, 20, 0, 0))[0])
        assert_historico_valido(self, historico)

    def test_nova_tentativa_reserva_de_novo(self):
        config = Config(max_tokens=1024, teto_tarefa_usd=0.06)
        laco = self.montar([erro_rede(), resposta_texto("voltei")], config=config,
                           gasto=self.novo_gasto(teto_dia=3.0, teto_tarefa=0.06))
        historico = self.rodar(laco)
        primeiro = self.cerebro.pedidos[0]
        pior = pior_caso_usd(config.modelo, bytes_do_pedido(
            mensagens=primeiro["mensagens"], ferramentas=primeiro["ferramentas"], sistema=SISTEMA), 1024)
        self.assertLess(pior, 0.06)
        self.assertGreater(2 * pior, 0.06)            # o teto só cabe uma reserva por vez
        self.assertEqual(len(self.cerebro.pedidos), 2)
        self.assertIn("texto_fim", self.tipos())
        self.assertNotIn("erro", self.tipos())
        assert_historico_valido(self, historico)

    def test_erro_de_limite_nao_tenta_de_novo(self):
        m = "O limite de gasto da conta na Anthropic foi atingido."
        laco = self.montar([erro_rede(m, tentar_de_novo=False, tipo="limite_gasto")])
        historico = self.rodar(laco)
        self.assertEqual(len(self.cerebro.pedidos), 1)
        self.assertEqual(self.eventos_de("erro"), [{"texto": m}])
        self.assertEqual(self.esperas, [])
        assert_historico_valido(self, historico)

    def test_pedido_enviado_e_interrompido_cobra_a_reserva(self):
        laco = self.montar([erro_rede(tentar_de_novo=False, enviado=True)])
        historico = self.rodar(laco)
        pedido = self.cerebro.pedidos[0]
        reserva = pior_caso_usd(self.config.modelo, bytes_do_pedido(
            mensagens=pedido["mensagens"], ferramentas=pedido["ferramentas"], sistema=SISTEMA),
            self.config.max_tokens)
        self.assertGreater(reserva, 0)
        self.assertEqual(self.gasto.do_dia(), reserva)
        assert_historico_valido(self, historico)

    def test_pedido_nao_enviado_nao_cobra(self):
        laco = self.montar([erro_rede(tentar_de_novo=False, enviado=False)])
        historico = self.rodar(laco)
        self.assertEqual(self.gasto.do_dia(), 0.0)
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM gasto").fetchone()[0], 0)
        assert_historico_valido(self, historico)

    def test_erro_inesperado_do_cerebro_cobra_a_reserva_e_deixa_o_historico_valido(self):
        laco = self.montar([ValueError("segredo-nao-deve-aparecer")])
        historico = self.rodar(laco)
        self.assertEqual(self.eventos_de("erro"), [{"texto": "erro interno: ValueError"}])
        self.assertNotIn("segredo-nao-deve-aparecer", json.dumps([e.dados for e in self.eventos]))
        self.assertGreater(self.gasto.do_dia(), 0.0)
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM gasto WHERE pendente=1").fetchone()[0], 0)
        assert_historico_valido(self, historico)


class TestParado(Base):
    def test_parado_antes_de_comecar(self):
        self.parado.set()
        laco = self.montar([resposta_texto("não deveria chegar")])
        historico = self.rodar(laco)
        self.assertEqual(self.cerebro.pedidos, [])
        self.assertEqual(self.tipos(), ["parado", "tarefa_fim"])
        assert_historico_valido(self, historico)

    def test_parado_durante_a_espera_nao_tenta_de_novo(self):
        def dormir_e_parar(segundos):
            self.esperas.append(segundos)
            self.parado.set()

        self.dormir = dormir_e_parar
        laco = self.montar([erro_rede(), resposta_texto("não deveria chegar")])
        historico = self.rodar(laco)
        self.assertEqual(len(self.cerebro.pedidos), 1)
        self.assertEqual(self.esperas, [2])
        self.assertIn("parado", self.tipos())
        self.assertNotIn("erro", self.tipos())
        assert_historico_valido(self, historico)

    def test_erro_parado_do_cerebro_vira_evento_parado(self):
        laco = self.montar([erro_rede("Parado pela pessoa.", tentar_de_novo=False, enviado=True, tipo="parado")])
        historico = self.rodar(laco)
        self.assertEqual(self.tipos().count("parado"), 1)
        self.assertNotIn("erro", self.tipos())
        assert_historico_valido(self, historico)

    def test_parado_antes_de_comecar_so_registra_a_fala_da_pessoa(self):
        self.parado.set()
        laco = self.montar([resposta_texto("x")])
        historico = self.rodar(laco, "oi")
        self.assertEqual(self.conversa(), [("voce", "oi")])
        assert_historico_valido(self, historico)


class TestErroInterno(Base):
    def test_erro_interno_deixa_o_historico_valido(self):
        self.explodir_em = "ferramenta_fim"
        laco = self.montar([resposta_ferramenta("eco", {"x": 1}),
                            resposta_texto("segunda tarefa ok")])
        historico: list[dict] = []
        self.rodar(laco, "primeira", historico)         # não levanta
        self.assertEqual(self.tipos()[-1], "tarefa_fim")
        self.assertEqual(self.eventos_de("erro"), [{"texto": "erro interno: RuntimeError"}])
        assert_historico_valido(self, historico)
        # a ferramenta rodou de verdade antes da falha: o retorno dela é o real, não "não executado"
        retorno = historico[-2]["content"][0]
        self.assertEqual((retorno["tool_use_id"], retorno["is_error"]), ("tu_1", False))
        self.assertNotIn("não executado", retorno["content"])

        self.explodir_em = None
        self.eventos.clear()
        self.rodar(laco, "segunda", historico)
        assert_mensagens_validas(self, self.cerebro.pedidos[-1]["mensagens"], termina_em_assistente=False)
        self.assertEqual(self.cerebro.pedidos[-1]["mensagens"][-1]["role"], "user")
        self.assertEqual(self.eventos_de("texto_fim"), [{"texto": "segunda tarefa ok"}])
        assert_historico_valido(self, historico)

    def test_erro_interno_guarda_o_resultado_de_quem_ja_rodou(self):
        # a 1ª ferramenta roda; emitir levanta em ferramenta_fim; a 2ª nunca chega a rodar
        self.explodir_em = "ferramenta_fim"
        laco = self.montar([duas_chamadas()])
        historico: list[dict] = []
        self.rodar(laco, "oi", historico)               # não levanta
        self.assertEqual(self.chamadas, [("eco", {"x": 1})])
        assert_historico_valido(self, historico)
        retornos = historico[-2]["content"]
        self.assertEqual([r["tool_use_id"] for r in retornos], ["tu_a", "tu_b"])
        feito, faltou = retornos
        self.assertIs(feito["is_error"], False)
        self.assertEqual(json.loads(feito["content"])["saida"], {"eco": 1})
        self.assertNotIn("não executado", feito["content"])
        self.assertIs(faltou["is_error"], True)
        self.assertEqual(faltou["content"], "não executado: erro interno")

    def test_erro_ao_emitir_o_proprio_erro_nao_levanta(self):
        self.explodir_em = "erro"
        laco = self.montar([erro_rede(tentar_de_novo=False)])
        historico: list[dict] = []
        laco.rodar_tarefa("t1", "oi", historico)        # emitir levanta ao receber "erro": ainda assim não levanta
        self.assertEqual(self.tipos()[-1], "tarefa_fim")
        assert_historico_valido(self, historico)

    def test_erro_ao_emitir_tarefa_fim_nao_levanta(self):
        self.explodir_em = "tarefa_fim"
        laco = self.montar([resposta_texto("ok")])
        historico: list[dict] = []
        laco.rodar_tarefa("t1", "oi", historico)
        assert_historico_valido(self, historico)

    def test_memoria_quebrada_deixa_o_historico_valido(self):
        laco = self.montar([resposta_texto("ok")])
        self.con.execute("DROP TABLE conversa_fts")      # a busca de lembranças vai falhar
        historico = self.rodar(laco)
        self.assertEqual(self.eventos_de("erro")[0]["texto"][:13], "erro interno:")
        self.assertEqual(self.cerebro.pedidos, [])
        assert_historico_valido(self, historico)


class TestVirarPagina(Base):
    def config_pequena(self) -> Config:
        return Config(virar_pagina_bytes=8000)

    def test_virar_a_pagina(self):
        resumo = CerebroFalso([resposta_texto("Falamos de perguntas e respostas.", modelo="claude-haiku-5-5")])
        laco = self.montar([resposta_texto("de nada")], config=self.config_pequena(), resumo=resumo)
        historico = historico_grande()
        self.rodar(laco, "olá de novo", historico)
        self.assertEqual(len(resumo.pedidos), 1)
        pedido = resumo.pedidos[0]
        self.assertEqual(pedido["modelo"], self.config.modelo_resumo)
        self.assertEqual(pedido["esforco"], "low")
        self.assertEqual(pedido["max_tokens"], 4096)
        self.assertEqual(pedido["ferramentas"], [])
        self.assertTrue(pedido["sistema"].startswith("Resuma em português, em até 12 linhas"))
        enviado = json.dumps(pedido["mensagens"], ensure_ascii=False)
        self.assertIn("pergunta 0", enviado)
        self.assertIn("resposta 3", enviado)
        self.assertNotIn("<contexto>", enviado)
        self.assertEqual([m["role"] for m in pedido["mensagens"]], ["user"])
        # o histórico passa a ter só a tarefa nova
        self.assertEqual([m["role"] for m in historico], ["user", "assistant"])
        self.assertEqual(historico[0]["content"][1]["text"], "olá de novo")
        contexto = historico[0]["content"][0]["text"]
        self.assertIn("RESUMO DA CONVERSA ATÉ AQUI: Falamos de perguntas e respostas.", contexto)
        self.assertEqual(len(self.cerebro.pedidos[0]["mensagens"]), 1)
        self.assertEqual(self.memoria.contagens()["resumos"], 1)
        self.assertEqual(self.con.execute("SELECT texto FROM resumos").fetchone()[0],
                         "Falamos de perguntas e respostas.")
        self.assertNotIn("aviso", self.tipos())
        # o resumo entrou na conta
        self.assertGreater(self.gasto.do_dia(), self.eventos_de("custo")[0]["usd"])
        assert_historico_valido(self, historico)

    def test_historico_pequeno_nao_vira_a_pagina(self):
        resumo = CerebroFalso([])
        laco = self.montar([resposta_texto("ok")], config=self.config_pequena(), resumo=resumo)
        historico = self.rodar(laco, "oi", historico_antigo())
        self.assertEqual(resumo.pedidos, [])
        self.assertEqual(len(historico), 4)
        assert_historico_valido(self, historico)

    def test_virar_a_pagina_sem_resumo(self):
        resumo = CerebroFalso([erro_rede("sem rede", tentar_de_novo=False)])
        laco = self.montar([resposta_texto("ok")], config=self.config_pequena(), resumo=resumo)
        historico = self.rodar(laco, "olá de novo", historico_grande())
        self.assertEqual(len(resumo.pedidos), 1)
        self.assertEqual([m["role"] for m in historico], ["user", "assistant"])
        self.assertEqual(self.eventos_de("aviso"),
                         [{"texto": "A conversa ficou longa; comecei uma página nova sem resumo."}])
        self.assertNotIn("RESUMO DA CONVERSA", historico[0]["content"][0]["text"])
        self.assertEqual(self.memoria.contagens()["resumos"], 0)
        self.assertEqual(self.gasto.do_dia(), self.eventos_de("custo")[0]["usd"])
        assert_historico_valido(self, historico)

    def test_virar_a_pagina_sem_cerebro_de_resumo(self):
        laco = self.montar([resposta_texto("ok")], config=self.config_pequena(), resumo=None)
        historico = self.rodar(laco, "olá de novo", historico_grande())
        self.assertEqual(len(historico), 2)
        self.assertEqual(len(self.eventos_de("aviso")), 1)
        self.assertEqual(self.memoria.contagens()["resumos"], 0)
        assert_historico_valido(self, historico)

    def test_virar_a_pagina_resumo_cortado(self):
        casos = {
            "cortado": com_motivo(resposta_texto("meio resumo", modelo="claude-haiku-5-5"), "max_tokens"),
            "vazio": resposta_texto("   \n ", modelo="claude-haiku-5-5"),
        }
        for nome, resposta in casos.items():
            with self.subTest(nome):
                self.eventos.clear()
                resumo = CerebroFalso([resposta])
                laco = self.montar([resposta_texto("ok")], config=self.config_pequena(), resumo=resumo)
                historico = self.rodar(laco, "olá de novo", historico_grande(), tarefa_id=f"t_{nome}")
                self.assertEqual(len(resumo.pedidos), 1)
                self.assertEqual(len(historico), 2)
                self.assertEqual(self.eventos_de("aviso"),
                                 [{"texto": "A conversa ficou longa; comecei uma página nova sem resumo."}])
                self.assertEqual(self.memoria.contagens()["resumos"], 0)
                assert_historico_valido(self, historico)

    def test_parado_nao_pede_resumo(self):
        self.parado.set()
        resumo = CerebroFalso([resposta_texto("não deveria chegar")])
        laco = self.montar([resposta_texto("não deveria chegar")], config=self.config_pequena(), resumo=resumo)
        historico = self.rodar(laco, "olá de novo", historico_grande())
        self.assertEqual(resumo.pedidos, [])
        self.assertEqual(self.cerebro.pedidos, [])
        self.assertEqual(self.memoria.contagens()["resumos"], 0)
        assert_historico_valido(self, historico)

    def test_teto_no_resumo_vira_pagina_sem_resumo(self):
        resumo = CerebroFalso([resposta_texto("não deveria chegar")])
        laco = self.montar([resposta_texto("não deveria chegar")], config=self.config_pequena(), resumo=resumo,
                           gasto=self.novo_gasto(teto_tarefa=0.0001))
        historico = self.rodar(laco, "olá de novo", historico_grande())
        self.assertEqual(resumo.pedidos, [])
        self.assertEqual(len(self.eventos_de("aviso")), 1)
        self.assertEqual(len(self.eventos_de("erro")), 1)
        assert_historico_valido(self, historico)

    def test_esquecer_vira_a_pagina(self):
        esquecer = self.ferramenta("esquecer_teste", esquema=SEM_ARGS, executar=lambda a: {"esquecido": True},
                                   frase=lambda a: "Esquecer", vira_pagina=True)
        laco = self.montar([resposta_ferramenta("esquecer_teste", {}), resposta_texto("feito")],
                           ferramentas=[esquecer])
        historico = self.rodar(laco, "esqueça isso", historico_antigo())
        self.assertEqual(historico, [])
        self.assertEqual(self.eventos_de("aviso"), [{"texto": (
            "Esqueci o que o senhor pediu e comecei uma página nova, "
            "para o assunto não voltar nesta conversa.")}])
        self.assertEqual(self.tipos()[-2:], ["aviso", "tarefa_fim"])
        bloco = self.cerebro.pedidos[1]["mensagens"][-1]["content"][0]
        self.assertNotIn("virar_pagina", bloco["content"])
        self.assertIs(bloco["is_error"], False)
        assert_historico_valido(self, historico)

    def test_fala_final_depois_de_esquecer_nao_volta_a_memoria(self):
        esquecer = self.ferramenta("esquecer_teste", esquema=SEM_ARGS, executar=lambda a: {"esquecido": True},
                                   frase=lambda a: "Esquecer", vira_pagina=True)
        final = "Esqueci que seu café favorito era expresso duplo."
        laco = self.montar([resposta_ferramenta("esquecer_teste", {}), resposta_texto(final)],
                           ferramentas=[esquecer])
        self.rodar(laco, "esquece meu café")
        self.assertEqual(self.eventos_de("texto_fim"), [{"texto": final}])       # a pessoa ainda lê a resposta
        self.assertEqual(self.conversa(), [("voce", "esquece meu café")])
        self.assertEqual(self.memoria.buscar("expresso"), [])

    def test_ferramenta_que_falha_nao_vira_a_pagina(self):
        def falha(args):
            raise OSError("não deu")

        esquecer = self.ferramenta("esquecer_teste", esquema=SEM_ARGS, executar=falha,
                                   frase=lambda a: "Esquecer", vira_pagina=True)
        laco = self.montar([resposta_ferramenta("esquecer_teste", {}), resposta_texto("não consegui")],
                           ferramentas=[esquecer])
        historico = self.rodar(laco)
        self.assertEqual(len(historico), 4)
        self.assertEqual(self.eventos_de("aviso"), [])
        assert_historico_valido(self, historico)


class TestTarefaFim(Base):
    def test_tarefa_fim_sempre(self):
        cenarios = {
            "texto": [resposta_texto("ok")],
            "ferramenta": [resposta_ferramenta("eco", {"x": 1}), resposta_texto("ok")],
            "recusa": [com_motivo(resposta_ferramenta("eco", {"x": 1}), "refusal")],
            "cortado": [com_motivo(resposta_ferramenta("eco", {"x": 1}), "max_tokens")],
            "inesperado": [com_motivo(resposta_texto("x"), "pause_turn")],
            "rede": [erro_rede(), erro_rede(), erro_rede()],
            "limite": [erro_rede(tentar_de_novo=False)],
            "excecao": [RuntimeError("boom")],
        }
        for nome, roteiro in cenarios.items():
            with self.subTest(nome):
                self.eventos.clear()
                laco = self.montar(roteiro)
                historico = self.rodar(laco, tarefa_id=f"t_{nome}")
                self.assertEqual(self.eventos_de("tarefa_fim"), [{"tarefa_id": f"t_{nome}"}])
                assert_historico_valido(self, historico)


if __name__ == "__main__":
    unittest.main()
