import dataclasses
import unittest

from jarvis.maestro.leitura import (
    classificar,
    ler_erro,
    ler_info,
    ler_pareamento,
    ler_retrato,
    ler_terminais,
    ler_workspaces,
)
from jarvis.maestro.tipos import ESTADOS, ErroWire, Fala, Retrato


def _fala(autor, tipo, texto="x", id_="f"):
    return Fala(id=id_, autor=autor, tipo=tipo, texto=texto, marca=None)


def _retrato(situacao, *falas):
    return Retrato(chat_ligado=True, situacao=situacao, falas=tuple(falas))


class TestTipos(unittest.TestCase):
    def test_estados(self):
        self.assertEqual(ESTADOS, ("livre", "trabalhando", "precisa", "parado", "sem_contato"))

    def test_erro_wire_carrega_codigo_e_mensagem(self):
        e = ErroWire("espera", "calma")
        self.assertEqual((e.codigo, e.mensagem), ("espera", "calma"))
        self.assertIsInstance(e, Exception)

    def test_fala_e_retrato_sao_imutaveis(self):
        f = _fala("voce", "mensagem")
        with self.assertRaises(dataclasses.FrozenInstanceError):
            f.texto = "outro"
        r = _retrato("idle")
        with self.assertRaises(dataclasses.FrozenInstanceError):
            r.situacao = "outro"


class TestLeitura(unittest.TestCase):
    def test_retrato_completo(self):
        dados = {
            "enabled": True,
            "status": "idle",
            "entries": [
                {"id": "u1", "role": "user", "kind": "message", "text": "oi"},
                {"id": "a1", "role": "agent", "kind": "progress", "text": "vendo"},
                {"id": "a2", "role": "agent", "kind": "final", "segments": [{"text": "recebido"}]},
            ],
            "correlations": [{"entryId": "u1", "clientMessageId": "m-1"}],
        }
        r = ler_retrato(dados)
        self.assertIs(r.chat_ligado, True)
        self.assertEqual(r.situacao, "idle")
        self.assertEqual(len(r.falas), 3)
        self.assertEqual(r.falas[0].autor, "voce")
        self.assertEqual(r.falas[0].marca, "m-1")
        self.assertEqual(r.falas[1].autor, "maestro")
        self.assertEqual(r.falas[1].tipo, "andamento")
        self.assertEqual(r.falas[2].tipo, "final")
        self.assertEqual(r.falas[2].texto, "recebido")

    def test_retrato_torto_nao_quebra(self):
        self.assertEqual(ler_retrato({}), Retrato(None, "desconhecido", ()))
        for torto in ([], "x", None, 3):
            with self.assertRaises(ErroWire) as ctx:
                ler_retrato(torto)
            self.assertEqual(ctx.exception.codigo, "formato")
        r = ler_retrato({"entries": [{"role": "user", "text": "sem id"}]})
        self.assertEqual(r.falas, ())

    def test_retrato_ignora_falas_tortas_sem_levantar(self):
        r = ler_retrato({
            "enabled": "sim",
            "status": 7,
            "entries": [
                "texto solto",
                None,
                {"id": "a", "role": "robo", "text": "papel desconhecido"},
                {"id": 5.5, "role": "user", "text": "id que nao e texto nem inteiro"},
                {"id": ["x"], "role": "user", "text": "id que e lista"},
                {"id": "ok", "role": "user", "kind": "coisaNova", "text": 12},
            ],
            "correlations": ["lixo", {"entryId": "ok"}, {"entryId": "ok", "clientMessageId": 4}],
        })
        self.assertIsNone(r.chat_ligado)
        self.assertEqual(r.situacao, "desconhecido")
        self.assertEqual([f.id for f in r.falas], ["ok"])
        self.assertEqual(r.falas[0].tipo, "mensagem")
        self.assertEqual(r.falas[0].texto, "")
        self.assertIsNone(r.falas[0].marca)

    def test_retrato_role_e_kind_que_nao_sao_texto_nao_levantam(self):
        r = ler_retrato({"entries": [
            {"id": "a", "role": ["x"], "text": "papel em lista"},
            {"id": "b", "role": {"a": 1}, "text": "papel em objeto"},
            {"id": "c", "role": "agent", "kind": {"a": 1}, "text": "tipo em objeto"},
            {"id": "d", "role": "user", "kind": ["final"], "text": "tipo em lista"},
        ]})
        self.assertEqual([f.id for f in r.falas], ["c", "d"])
        self.assertEqual([f.tipo for f in r.falas], ["mensagem", "mensagem"])
        self.assertEqual([f.autor for f in r.falas], ["maestro", "voce"])

    def test_retrato_entries_e_correlations_que_nao_sao_listas(self):
        r = ler_retrato({"entries": "x", "correlations": {"a": 1}})
        self.assertEqual(r.falas, ())

    def test_tipos_de_fala(self):
        r = ler_retrato({"entries": [
            {"id": "1", "role": "agent", "kind": "message", "text": "a"},
            {"id": "2", "role": "agent", "kind": "progress", "text": "b"},
            {"id": "3", "role": "agent", "kind": "final", "text": "c"},
            {"id": "4", "role": "agent", "kind": "divider", "text": "d"},
            {"id": "5", "role": "agent", "kind": "outra", "text": "e"},
            {"id": "6", "role": "agent", "text": "f"},
        ]})
        self.assertEqual(
            [f.tipo for f in r.falas],
            ["mensagem", "andamento", "final", "divisor", "mensagem", "mensagem"],
        )

    def test_marca_vem_da_propria_fala(self):
        r = ler_retrato({"entries": [
            {"id": "u1", "role": "user", "text": "a", "clientMessageId": "m-9"},
        ]})
        self.assertEqual(r.falas[0].marca, "m-9")

    def test_marca_em_maiusculas_volta_em_minusculas(self):
        # Medido ao vivo em 22/11/2026 (Maestri 0.31.3): a marca foi em minúsculas e voltou em MAIÚSCULAS, na
        # própria fala. Quem compara (o serviço, a página) recebe a marca na forma em que o Jarvis a criou.
        r = ler_retrato({"entries": [
            {"id": "11B743DF-F850-48C4-A60C-F4E7DA6998FB", "role": "user", "kind": "message", "text": "a",
             "clientMessageId": "F5CBA42F-26E0-4A15-A02B-0D96FEDA4CC2"},
        ]})
        self.assertEqual(r.falas[0].marca, "f5cba42f-26e0-4a15-a02b-0d96feda4cc2")

    def test_id_inteiro_vira_texto(self):
        # A PROVAR NO M0: o tipo do id. Um id numérico não pode descartar a fala inteira.
        r = ler_retrato({"entries": [{"id": 7, "role": "user", "text": "a"},
                                     {"id": True, "role": "agent", "text": "b"}],
                         "correlations": [{"entryId": 7, "clientMessageId": "m-7"}]})
        self.assertEqual([(f.id, f.marca) for f in r.falas], [("7", "m-7")])
        ws = ler_workspaces({"workspaces": [{"id": 1001, "name": "Empresa"}]})
        self.assertEqual(ws[0]["id"], "1001")
        terminais = ler_terminais(ws[0], {"items": [{"terminal": {"id": 123456, "name": "Maestro"}}]})
        self.assertEqual((terminais[0]["id"], terminais[0]["workspace_id"]), ("123456", "1001"))

    def test_texto_junta_segmentos(self):
        r = ler_retrato({"entries": [
            {"id": "a", "role": "agent", "kind": "final",
             "segments": [{"text": "um "}, {"text": "dois"}, {"outro": 1}, "x"]},
        ]})
        self.assertEqual(r.falas[0].texto, "um dois")

    def test_text_tem_prioridade_sobre_segments(self):
        r = ler_retrato({"entries": [
            {"id": "a", "role": "agent", "text": "direto", "segments": [{"text": "outro"}]},
        ]})
        self.assertEqual(r.falas[0].texto, "direto")

    def test_classificar(self):
        casos = [
            (_retrato("idle"), "livre"),
            (_retrato("working"), "trabalhando"),
            # needsAttention nunca vira "livre" antes de o M0 provar o sinal (desenho §6 e §8): a última fala
            # do chat pode ser um final antigo, com o Maestro parado depois num pedido de sim ou não.
            (_retrato("needsAttention", _fala("voce", "mensagem"), _fala("maestro", "final")), "precisa"),
            (_retrato("needsAttention", _fala("maestro", "final"), _fala("maestro", "divisor")), "precisa"),
            (_retrato("needsAttention", _fala("maestro", "andamento")), "precisa"),
            (_retrato("needsAttention", _fala("voce", "mensagem")), "precisa"),
            (_retrato("needsAttention", _fala("maestro", "final"), _fala("voce", "mensagem")), "precisa"),
            (_retrato("needsAttention"), "precisa"),
            (_retrato("interrupted"), "parado"),
            (_retrato("unavailable.notRunning"), "parado"),
            (_retrato("unavailable.unloaded"), "parado"),
            (_retrato("unavailable"), "parado"),
            (_retrato("algoNovo"), "precisa"),
            (_retrato("desconhecido"), "precisa"),
        ]
        for retrato, esperado in casos:
            with self.subTest(situacao=retrato.situacao, falas=len(retrato.falas)):
                got = classificar(retrato)
                self.assertEqual(got, esperado)
                self.assertIn(got, ESTADOS)
                self.assertNotEqual(got, "sem_contato")

    def test_erros(self):
        casos = [
            (401, b"{}", "credencial"),
            (409, b"{}", "nao_rodando"),
            (403, b'{"error":{"code":"forbidden","message":"Workspace locked"}}', "trancado"),
            (403, b'{"error":{"code":"forbidden","message":"nope"}}', "proibido"),
            (404, b"{}", "nao_achado"),
            (400, b'{"error":{"code":"notAcceptingMessages","message":"x"}}', "nao_aceita"),
            (400, b'{"error":{"code":"x","message":"terminal notRunning"}}', "nao_rodando"),
            (400, b'{"error":{"code":"notRunning","message":"x"}}', "nao_rodando"),
            (429, b"{}", "espera"),
            (500, b"{}", "indisponivel"),
            (503, b"lixo", "indisponivel"),
            (599, b"", "indisponivel"),
            (400, b'{"error":{"code":"bad","message":"x"}}', "recusado"),
            (422, b"\xff\xfe", "recusado"),
        ]
        for status, corpo, codigo in casos:
            with self.subTest(status=status, corpo=corpo):
                e = ler_erro(status, corpo)
                self.assertIsInstance(e, ErroWire)
                self.assertEqual(e.codigo, codigo)
                self.assertTrue(e.mensagem)

    def test_erro_nunca_repete_o_corpo_cru(self):
        corpos = [
            b"lixo-do-corpo-cru",
            b'{"error":{"code":"forbidden","message":"MENSAGEM-CRUA locked"}}',
            b'{"error":{"code":"CODIGO-CRU","message":"MENSAGEM-CRUA"}}',
        ]
        for status in (400, 401, 403, 404, 409, 429, 503):
            for corpo in corpos:
                with self.subTest(status=status, corpo=corpo):
                    msg = ler_erro(status, corpo).mensagem
                    self.assertNotIn("CRU", msg)
                    self.assertNotIn("lixo", msg)

    def test_terminais_sem_tela(self):
        ws = {"id": "w1", "name": "Empresa"}
        painel = {"items": [
            {"terminal": {
                "id": "t1", "name": "Maestro", "floorName": "Andar 1", "agentType": "claude",
                "isManager": True, "isRunning": True,
                "preview": ["LINHA-DA-TELA-SECRETA"],
                "chatPreview": {"entries": [{"text": "CONVERSA-DE-OUTRO"}]},
            }},
            {"kind": "terminal", "id": "t2", "name": "Operario", "floorName": "Andar 2",
             "agentType": "codex", "isManager": False, "isRunning": False,
             "preview": ["LINHA-DA-TELA-SECRETA"]},
            {"kind": "nota", "id": "n1", "name": "Nota"},
            "lixo",
        ]}
        itens = ler_terminais(ws, painel)
        self.assertEqual(len(itens), 2)
        texto = repr(itens)
        self.assertNotIn("LINHA-DA-TELA", texto)
        self.assertNotIn("CONVERSA-DE-OUTRO", texto)
        chaves = {"id", "nome", "andar", "agente", "maestro", "rodando", "chat",
                  "workspace_id", "workspace_nome"}
        for item in itens:
            self.assertEqual(set(item), chaves)
        self.assertEqual(itens[0], {
            "id": "t1", "nome": "Maestro", "andar": "Andar 1", "agente": "claude",
            "maestro": True, "rodando": True, "chat": True,
            "workspace_id": "w1", "workspace_nome": "Empresa",
        })
        self.assertIs(itens[1]["chat"], False)
        self.assertIs(itens[1]["maestro"], False)
        self.assertIs(itens[1]["rodando"], False)

    def test_terminais_torto_nao_quebra(self):
        ws = {"id": "w1", "name": "E"}
        self.assertEqual(ler_terminais(ws, {}), [])
        self.assertEqual(ler_terminais(ws, {"items": "x"}), [])
        for torto in ([], "x", None):
            with self.assertRaises(ErroWire) as ctx:
                ler_terminais(ws, torto)
            self.assertEqual(ctx.exception.codigo, "formato")
        # cartao sem id e ignorado
        self.assertEqual(ler_terminais(ws, {"items": [{"terminal": {"name": "sem id"}}]}), [])

    def test_workspaces(self):
        dados = {"workspaces": [{"id": "w1", "name": "Empresa", "isLocked": False},
                                "lixo", {"id": "w2"}]}
        self.assertEqual(ler_workspaces(dados), [{"id": "w1", "name": "Empresa", "isLocked": False},
                                                 {"id": "w2"}])
        self.assertEqual(ler_workspaces({}), [])
        self.assertEqual(ler_workspaces({"workspaces": "x"}), [])
        for torto in ([], "x", None):
            with self.assertRaises(ErroWire) as ctx:
                ler_workspaces(torto)
            self.assertEqual(ctx.exception.codigo, "formato")

    def test_pareamento_exige_token_de_64_hex(self):
        bom = "a1" * 32
        r = ler_pareamento({"token": bom, "deviceId": "d-1", "role": "owner", "protocolVersion": 1})
        self.assertEqual(r, {"token": bom, "aparelho_id": "d-1", "papel": "owner", "protocolo": 1})
        ruins = ["abc", "A1" * 32, "a1" * 33, "g1" * 32, "", None, 5]
        for token in ruins:
            with self.subTest(token=token):
                with self.assertRaises(ErroWire) as ctx:
                    ler_pareamento({"token": token, "deviceId": "d"})
                self.assertEqual(ctx.exception.codigo, "formato")
        for torto in ([], "x", None):
            with self.assertRaises(ErroWire):
                ler_pareamento(torto)

    def test_pareamento_erro_nao_vaza_o_token(self):
        with self.assertRaises(ErroWire) as ctx:
            ler_pareamento({"token": "SEGREDO-CURTO"})
        self.assertNotIn("SEGREDO", ctx.exception.mensagem)

    def test_info(self):
        r = ler_info({"protocolVersion": 1, "capabilities": ["terminalChat"], "role": "owner"})
        self.assertEqual(r, {"protocolo": 1, "chat": True, "papel": "owner"})
        r = ler_info({"protocolVersion": 1, "role": "owner"})
        self.assertEqual(r, {"protocolo": 1, "chat": False, "papel": "owner"})
        self.assertEqual(ler_info({}), {"protocolo": None, "chat": False, "papel": None})
        r = ler_info({"protocolVersion": "1", "capabilities": "terminalChat", "role": 3})
        self.assertEqual(r, {"protocolo": None, "chat": False, "papel": None})
        for torto in ([], "x", None):
            with self.assertRaises(ErroWire) as ctx:
                ler_info(torto)
            self.assertEqual(ctx.exception.codigo, "formato")


if __name__ == "__main__":
    unittest.main()
