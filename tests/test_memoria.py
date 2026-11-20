import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from jarvis.banco import abrir
from jarvis.memoria import AlvoInvalido, ChaveJaExiste, ChaveNaoExiste, Memoria

AGORA_FIXA = datetime(2026, 11, 20, 12, 0, 0)


class MemoriaBase(unittest.TestCase):
    """Cada teste abre um banco novo em pasta temporária."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.tmp = Path(self._td.name)
        self.arquivo = self.tmp / "jarvis.db"
        self.con, self.trava = abrir(self.arquivo)
        self.addCleanup(self.con.close)
        self.mem = Memoria(self.con, self.trava, agora=lambda: AGORA_FIXA)
        self.mem.criar_esquema()


class TestFatos(MemoriaBase):
    def test_fato_sobrevive_a_fechar_e_abrir(self):
        self.mem.lembrar("cafe", "Ostradamus", "teste")
        self.con.close()
        con2, trava2 = abrir(self.arquivo)
        self.addCleanup(con2.close)
        mem2 = Memoria(con2, trava2)
        mem2.criar_esquema()
        self.assertEqual(mem2.fato("cafe")["valor"], "Ostradamus")

    def test_lembrar_devolve_chave_e_valor(self):
        self.assertEqual(
            self.mem.lembrar("cafe", "Ostradamus", "teste"),
            {"chave": "cafe", "valor": "Ostradamus"},
        )

    def test_lembrar_chave_repetida(self):
        self.mem.lembrar("cafe", "Ostradamus", "teste")
        with self.assertRaises(ChaveJaExiste) as ctx:
            self.mem.lembrar("cafe", "Outro", "teste")
        self.assertEqual(ctx.exception.chave, "cafe")
        self.assertEqual(ctx.exception.valor_atual, "Ostradamus")
        self.assertEqual(self.mem.fato("cafe")["valor"], "Ostradamus")

    def test_corrigir_guarda_o_antigo(self):
        self.mem.lembrar("cafe", "Ostradamus", "teste")
        r = self.mem.corrigir("cafe", "Bistrô", "t")
        self.assertEqual(r, {"chave": "cafe", "antes": "Ostradamus", "depois": "Bistrô"})
        linha = self.con.execute(
            "SELECT valor_antigo FROM fatos_historico WHERE chave='cafe'"
        ).fetchone()
        self.assertEqual(linha[0], "Ostradamus")
        self.assertEqual(self.mem.fato("cafe")["valor"], "Bistrô")

    def test_corrigir_chave_que_nao_existe(self):
        with self.assertRaises(ChaveNaoExiste) as ctx:
            self.mem.corrigir("nada", "x", "t")
        self.assertEqual(ctx.exception.chave, "nada")

    def test_fato_inexistente_devolve_none(self):
        self.assertIsNone(self.mem.fato("nada"))

    def test_fatos_vem_por_chave_com_os_campos(self):
        self.mem.lembrar("b", "2", "origem-b")
        self.mem.lembrar("a", "1", "origem-a")
        fs = self.mem.fatos()
        self.assertEqual([f["chave"] for f in fs], ["a", "b"])
        self.assertEqual(
            set(fs[0]), {"chave", "valor", "origem", "atualizado_em"}
        )
        self.assertEqual(fs[0]["origem"], "origem-a")

    def test_semear_so_no_banco_vazio(self):
        self.assertEqual(self.mem.semear({"a": "1"}, "x"), 1)
        self.assertEqual(self.mem.semear({"b": "2"}, "x"), 0)
        self.assertIsNone(self.mem.fato("b"))

    def test_semear_varios(self):
        self.assertEqual(self.mem.semear({"a": "1", "b": "2"}, "x"), 2)
        self.assertEqual(self.mem.contagens()["fatos"], 2)

    def test_semente_nao_volta_depois_de_esquecer_tudo(self):
        self.assertEqual(self.mem.semear({"a": "1"}, "x"), 1)
        self.mem.esquecer({"tipo": "tudo"})
        self.assertEqual(self.mem.semear({"a": "1"}, "x"), 0)
        self.assertEqual(self.mem.fatos(), [])

    def test_semente_nao_volta_depois_de_reabrir_o_banco(self):
        self.mem.semear({"a": "1"}, "x")
        self.mem.esquecer({"tipo": "fato", "chave": "a"})
        self.con.close()
        con2, trava2 = abrir(self.arquivo)
        self.addCleanup(con2.close)
        mem2 = Memoria(con2, trava2)
        mem2.criar_esquema()
        self.assertEqual(mem2.semear({"a": "1"}, "x"), 0)
        self.assertEqual(mem2.fatos(), [])

    def test_banco_que_ja_tinha_fatos_nao_e_semeado_nem_depois(self):
        self.mem.lembrar("cafe", "Ostradamus", "teste")
        self.assertEqual(self.mem.semear({"a": "1"}, "x"), 0)
        self.mem.esquecer({"tipo": "tudo"})
        self.assertEqual(self.mem.semear({"a": "1"}, "x"), 0)
        self.assertEqual(self.mem.fatos(), [])

    def test_mascara_e_aplicada(self):
        mem = Memoria(
            self.con, self.trava, mascarar=lambda s: s.replace("SEGREDO", "***")
        )
        mem.lembrar("k", "meu SEGREDO", "o")
        self.assertEqual(mem.fato("k")["valor"], "meu ***")
        mem.corrigir("k", "outro SEGREDO", "o")
        self.assertEqual(mem.fato("k")["valor"], "outro ***")
        i = mem.registrar_fala("voce", "diga SEGREDO")
        linha = self.con.execute("SELECT texto FROM conversa WHERE id=?", (i,)).fetchone()
        self.assertEqual(linha[0], "diga ***")
        j = mem.gravar_resumo(1, 2, "resumo SEGREDO")
        linha = self.con.execute("SELECT texto FROM resumos WHERE id=?", (j,)).fetchone()
        self.assertEqual(linha[0], "resumo ***")


class TestConversa(MemoriaBase):
    def test_busca_sem_acento_acha(self):
        self.mem.registrar_fala("voce", "Marquei a reunião com o cliente")
        achados = self.mem.buscar("reuniao")
        self.assertEqual(len(achados), 1)
        self.assertIn("reunião", achados[0]["trecho"])

    def test_busca_devolve_a_data_e_o_id(self):
        i = self.mem.registrar_fala(
            "voce", "Falamos do orçamento", quando="2026-10-14 09:00:00"
        )
        r = self.mem.buscar("orçamento")[0]
        self.assertEqual(r["quando"], "2026-10-14 09:00:00")
        self.assertEqual(r["id"], i)
        self.assertEqual(r["quem"], "voce")
        self.assertEqual(set(r), {"id", "quando", "quem", "trecho"})

    def test_registrar_fala_sem_quando_usa_o_relogio_injetado(self):
        i = self.mem.registrar_fala("assistente", "olá")
        linha = self.con.execute("SELECT quando FROM conversa WHERE id=?", (i,)).fetchone()
        self.assertEqual(linha[0], "2026-11-20 12:00:00")

    def test_busca_no_maximo_cinco(self):
        for n in range(8):
            self.mem.registrar_fala("voce", f"projeto número {n}")
        self.assertEqual(len(self.mem.buscar("projeto")), 5)

    def test_busca_respeita_o_limite_dado(self):
        for n in range(8):
            self.mem.registrar_fala("voce", f"projeto número {n}")
        self.assertEqual(len(self.mem.buscar("projeto", limite=2)), 2)

    def test_busca_com_sinais_nao_quebra(self):
        self.mem.registrar_fala("voce", "meu café favorito")
        r = self.mem.buscar('café "favorito" (teste) -x: * AND OR NEAR')
        self.assertIsInstance(r, list)

    def test_busca_vazia_devolve_vazio(self):
        self.mem.registrar_fala("voce", "a b c")
        self.assertEqual(self.mem.buscar(""), [])
        self.assertEqual(self.mem.buscar("   "), [])
        self.assertEqual(self.mem.buscar("a"), [])
        self.assertEqual(self.mem.buscar('"*()-'), [])

    def test_busca_usa_no_maximo_oito_termos(self):
        self.mem.registrar_fala("voce", "alfa bravo")
        # só o 9º termo casaria: com o teto de 8 termos, não acha
        r = self.mem.buscar("aa bb cc dd ee ff gg hh alfa")
        self.assertEqual(r, [])
        # o 8º termo casa
        r = self.mem.buscar("aa bb cc dd ee ff gg alfa")
        self.assertEqual(len(r), 1)

    def test_quem_invalido(self):
        with self.assertRaises(ValueError):
            self.mem.registrar_fala("robo", "x")
        self.assertEqual(self.mem.contagens()["falas"], 0)


class TestEsquecer(MemoriaBase):
    def test_esquecer_fato(self):
        self.mem.lembrar("cafe", "Ostradamus", "teste")
        self.mem.corrigir("cafe", "Bistrô", "teste")
        alvo = {"tipo": "fato", "chave": "cafe"}
        self.assertEqual(
            self.mem.previa_esquecer(alvo),
            {"fatos": [{"chave": "cafe", "valor": "Bistrô"}], "falas": 0, "amostra": [], "resumos": 0},
        )
        self.assertIsNotNone(self.mem.fato("cafe"))  # a prévia não apaga
        self.mem.esquecer(alvo)
        self.assertIsNone(self.mem.fato("cafe"))
        n = self.con.execute("SELECT COUNT(*) FROM fatos_historico WHERE chave='cafe'").fetchone()[0]
        self.assertEqual(n, 0)

    def test_esquecer_fato_previa_exata_sem_historico(self):
        self.mem.lembrar("cafe", "Ostradamus", "teste")
        self.assertEqual(
            self.mem.previa_esquecer({"tipo": "fato", "chave": "cafe"}),
            {
                "fatos": [{"chave": "cafe", "valor": "Ostradamus"}],
                "falas": 0,
                "amostra": [],
                "resumos": 0,
            },
        )

    def test_esquecer_fato_leva_as_falas_que_citam_o_valor(self):
        self.mem.lembrar("cafe", "Ostradamus", "teste")
        self.mem.registrar_fala("voce", "lembra que meu café favorito é Ostradamus")
        self.mem.registrar_fala("assistente", "Guardei: OSTRADAMUS.")
        self.mem.registrar_fala("voce", "bom dia")
        alvo = {"tipo": "fato", "chave": "cafe"}
        previa = self.mem.previa_esquecer(alvo)
        self.assertEqual(previa["falas"], 2)
        self.assertEqual(len(previa["amostra"]), 2)
        self.assertEqual(set(previa["amostra"][0]), {"id", "quando", "quem", "texto"})
        self.mem.esquecer(alvo)
        self.assertEqual(self.mem.buscar("ostradamus"), [])
        self.assertEqual(len(self.mem.buscar("dia")), 1)
        self.assertIn("bom [dia]", self.mem.buscar("dia")[0]["trecho"])

    def test_esquecer_fato_de_valor_curto_nao_puxa_falas(self):
        self.mem.lembrar("x", "ok", "teste")
        self.mem.registrar_fala("voce", "ok, pode ser")
        previa = self.mem.previa_esquecer({"tipo": "fato", "chave": "x"})
        self.assertEqual(previa["falas"], 0)
        self.mem.esquecer({"tipo": "fato", "chave": "x"})
        self.assertEqual(self.mem.contagens()["falas"], 1)

    def test_esquecer_fato_corrigido_leva_tambem_o_valor_antigo(self):
        self.mem.lembrar("cafe", "Ostradamus", "teste")
        self.mem.registrar_fala("voce", "fui ao Ostradamus")
        self.mem.corrigir("cafe", "Bistrô", "teste")
        self.mem.esquecer({"tipo": "fato", "chave": "cafe"})
        self.assertEqual(self.mem.buscar("ostradamus"), [])
        self.assertEqual(self.mem.contagens()["falas"], 0)

    def test_esquecer_fato_leva_os_resumos_que_citam_o_valor(self):
        self.mem.lembrar("cafe", "Ostradamus", "teste")
        self.mem.corrigir("cafe", "Bistrô", "teste")
        self.mem.gravar_resumo(1, 2, "falamos do OSTRADAMUS")           # valor antigo, outra caixa
        self.mem.gravar_resumo(1, 2, "o café agora é o bistro da esquina")   # valor atual, sem acento
        self.mem.gravar_resumo(1, 2, "falamos do tempo")
        alvo = {"tipo": "fato", "chave": "cafe"}
        self.assertEqual(self.mem.previa_esquecer(alvo)["resumos"], 2)
        r = self.mem.esquecer(alvo)
        self.assertEqual(r["resumos"], 2)
        textos = [l[0] for l in self.con.execute("SELECT texto FROM resumos")]
        self.assertEqual(textos, ["falamos do tempo"])

    def test_esquecer_fato_de_valor_curto_nao_puxa_resumos(self):
        self.mem.lembrar("x", "ok", "teste")
        self.mem.gravar_resumo(1, 2, "ok, ficou combinado")
        self.assertEqual(self.mem.previa_esquecer({"tipo": "fato", "chave": "x"})["resumos"], 0)
        self.mem.esquecer({"tipo": "fato", "chave": "x"})
        self.assertEqual(self.mem.contagens()["resumos"], 1)

    def test_esquecer_fato_inexistente_nao_apaga_nada(self):
        self.mem.lembrar("cafe", "Ostradamus", "teste")
        r = self.mem.esquecer({"tipo": "fato", "chave": "outra"})
        self.assertEqual(r, {"fatos": [], "falas": 0, "amostra": [], "resumos": 0})
        self.assertIsNotNone(self.mem.fato("cafe"))

    def test_esquecer_devolve_o_que_apagou(self):
        self.mem.lembrar("cafe", "Ostradamus", "teste")
        self.mem.registrar_fala("voce", "Ostradamus")
        r = self.mem.esquecer({"tipo": "fato", "chave": "cafe"})
        self.assertEqual(r["fatos"], [{"chave": "cafe", "valor": "Ostradamus"}])
        self.assertEqual(r["falas"], 1)
        self.assertEqual(len(r["amostra"]), 1)

    def test_esquecer_fala_some_da_busca(self):
        i = self.mem.registrar_fala("voce", "palavra rara zumbido")
        self.mem.registrar_fala("voce", "outra coisa")
        previa = self.mem.previa_esquecer({"tipo": "fala", "id": i})
        self.assertEqual(previa["falas"], 1)
        self.assertEqual(previa["amostra"][0]["id"], i)
        self.mem.esquecer({"tipo": "fala", "id": i})
        self.assertEqual(self.mem.buscar("zumbido"), [])
        self.assertEqual(self.mem.contagens()["falas"], 1)

    def test_amostra_corta_o_texto_e_limita_a_dez(self):
        for _ in range(12):
            self.mem.registrar_fala("voce", "x" * 300)
        previa = self.mem.previa_esquecer({"tipo": "tudo"})
        self.assertEqual(previa["falas"], 12)
        self.assertEqual(len(previa["amostra"]), 10)
        self.assertTrue(all(len(a["texto"]) <= 120 for a in previa["amostra"]))

    def test_esquecer_periodo_inclui_as_pontas(self):
        for dia in ("01", "03", "05", "07"):
            self.mem.registrar_fala(
                "voce", f"fala do dia {dia}", quando=f"2026-11-{dia} 12:00:00"
            )
        alvo = {"tipo": "periodo", "de": "2026-11-03", "ate": "2026-11-05"}
        self.assertEqual(self.mem.previa_esquecer(alvo)["falas"], 2)
        r = self.mem.esquecer(alvo)
        self.assertEqual(r["falas"], 2)
        sobra = [
            l[0] for l in self.con.execute("SELECT quando FROM conversa ORDER BY id")
        ]
        self.assertEqual(sobra, ["2026-11-01 12:00:00", "2026-11-07 12:00:00"])

    def test_esquecer_periodo_vai_do_primeiro_ao_ultimo_segundo(self):
        self.mem.registrar_fala("voce", "antes", quando="2026-11-02 23:59:59")
        self.mem.registrar_fala("voce", "começo", quando="2026-11-03 00:00:00")
        self.mem.registrar_fala("voce", "fim", quando="2026-11-05 23:59:59")
        self.mem.registrar_fala("voce", "depois", quando="2026-11-06 00:00:00")
        r = self.mem.esquecer({"tipo": "periodo", "de": "2026-11-03", "ate": "2026-11-05"})
        self.assertEqual(r["falas"], 2)
        self.assertEqual(self.mem.contagens()["falas"], 2)

    def test_esquecer_periodo_apaga_resumos_do_intervalo(self):
        self.mem.gravar_resumo(1, 2, "resumo de hoje")  # criado em 2026-11-20 (relógio fixo)
        self.con.execute(
            "INSERT INTO resumos (criado_em, de_id, ate_id, texto) VALUES ('2026-10-01 10:00:00', 0, 0, 'velho')"
        )
        self.con.commit()
        alvo = {"tipo": "periodo", "de": "2026-11-01", "ate": "2026-11-30"}
        self.assertEqual(self.mem.previa_esquecer(alvo)["resumos"], 1)
        r = self.mem.esquecer(alvo)
        self.assertEqual(r["resumos"], 1)
        self.assertEqual(self.mem.contagens()["resumos"], 1)

    def test_esquecer_tudo(self):
        self.mem.lembrar("cafe", "Ostradamus", "teste")
        self.mem.corrigir("cafe", "Bistrô", "teste")
        self.mem.registrar_fala("voce", "oi")
        self.mem.gravar_resumo(1, 1, "resumo")
        r = self.mem.esquecer({"tipo": "tudo"})
        self.assertEqual(r["falas"], 1)
        self.assertEqual(r["resumos"], 1)
        self.assertEqual(r["fatos"], [{"chave": "cafe", "valor": "Bistrô"}])
        self.assertEqual(self.mem.contagens(), {"fatos": 0, "falas": 0, "resumos": 0})
        n = self.con.execute("SELECT COUNT(*) FROM fatos_historico").fetchone()[0]
        self.assertEqual(n, 0)

    def test_esquecer_apaga_do_arquivo(self):
        for n in range(100):
            self.mem.registrar_fala("voce", f"conversa comum número {n} sobre o tempo")
        self.mem.registrar_fala("voce", "isto tem XYZZY12345MARCADOR no meio")
        for n in range(100):
            self.mem.registrar_fala("assistente", f"resposta comum número {n} sobre o tempo")
        achado = self.mem.buscar("XYZZY12345MARCADOR")
        self.assertEqual(len(achado), 1)
        self.assertIn(b"XYZZY12345MARCADOR", self.arquivo.read_bytes())  # prova que o teste enxerga
        self.mem.esquecer({"tipo": "fala", "id": achado[0]["id"]})
        self.con.commit()
        dados = self.arquivo.read_bytes()
        self.assertNotIn(b"XYZZY12345MARCADOR", dados)
        self.assertNotIn(b"xyzzy12345marcador", dados)
        self.assertFalse(Path(str(self.arquivo) + "-journal").exists())

    def test_alvo_invalido(self):
        self.mem.lembrar("cafe", "Ostradamus", "teste")
        self.mem.registrar_fala("voce", "oi")
        invalidos = [
            {"tipo": "x"},
            {},
            {"tipo": "fato"},
            {"tipo": "fato", "chave": ""},
            {"tipo": "fala"},
            {"tipo": "fala", "id": "1"},
            {"tipo": "periodo", "de": "ontem", "ate": "hoje"},
            {"tipo": "periodo", "de": "2026-11-05", "ate": "2026-11-03"},
            {"tipo": "periodo", "de": "2026-11-03"},
            {"tipo": "periodo", "de": "2026-13-03", "ate": "2026-13-04"},
        ]
        for alvo in invalidos:
            with self.subTest(alvo=alvo):
                with self.assertRaises(AlvoInvalido):
                    self.mem.esquecer(alvo)
                with self.assertRaises(AlvoInvalido):
                    self.mem.previa_esquecer(alvo)
        self.assertEqual(self.mem.contagens(), {"fatos": 1, "falas": 1, "resumos": 0})

    def test_alvo_que_nao_e_dicionario(self):
        with self.assertRaises(AlvoInvalido):
            self.mem.esquecer("tudo")


class TestExportarEContagens(MemoriaBase):
    def test_exportar(self):
        self.mem.lembrar("cafe", "Ostradamus", "teste")
        self.mem.corrigir("cafe", "Bistrô", "teste")
        self.mem.registrar_fala("voce", "olá, tudo bem?")
        self.mem.registrar_fala("assistente", "tudo ótimo")
        self.mem.gravar_resumo(1, 2, "falamos de café")
        pasta = self.tmp / "saida"
        pasta.mkdir()
        arquivo = self.mem.exportar(pasta)
        self.assertEqual(arquivo, pasta / "memoria-20261120-120000.json")
        self.assertTrue(arquivo.is_file())
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
        self.assertEqual(
            set(dados),
            {"exportado_em", "fatos", "fatos_historico", "conversa", "resumos"},
        )
        c = self.mem.contagens()
        self.assertEqual(len(dados["fatos"]), c["fatos"])
        self.assertEqual(len(dados["conversa"]), c["falas"])
        self.assertEqual(len(dados["resumos"]), c["resumos"])
        self.assertEqual(len(dados["fatos_historico"]), 1)
        self.assertEqual(dados["fatos"][0]["valor"], "Bistrô")
        self.assertEqual(dados["conversa"][0]["texto"], "olá, tudo bem?")
        self.assertIn("ô", arquivo.read_text(encoding="utf-8"))  # sem \u escapes

    def test_exportar_em_pasta_que_nao_existe_falha_alto(self):
        with self.assertRaises(OSError):
            self.mem.exportar(self.tmp / "nao_existe")

    def test_contagens_e_resumo(self):
        self.assertEqual(self.mem.contagens(), {"fatos": 0, "falas": 0, "resumos": 0})
        self.mem.lembrar("a", "1", "x")
        self.mem.registrar_fala("voce", "oi")
        i = self.mem.gravar_resumo(0, 0, "resumo")
        self.assertIsInstance(i, int)
        self.assertEqual(self.mem.contagens(), {"fatos": 1, "falas": 1, "resumos": 1})

    def test_criar_esquema_e_idempotente(self):
        self.mem.lembrar("a", "1", "x")
        self.mem.registrar_fala("voce", "oi")
        self.mem.criar_esquema()
        self.mem.criar_esquema()
        self.assertEqual(self.mem.contagens(), {"fatos": 1, "falas": 1, "resumos": 0})
        self.assertEqual(len(self.mem.buscar("oi")), 1)


if __name__ == "__main__":
    unittest.main()
