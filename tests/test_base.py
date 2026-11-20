import dataclasses
import json
import tempfile
import threading
import unittest
from pathlib import Path

from jarvis.banco import abrir
from jarvis.caminhos import RAIZ, Caminhos, GravacaoNaoConferida, gravar_conferindo
from jarvis.config import Config, ConfigInvalida, carregar
from jarvis.texto import limpar_texto
from jarvis.tipos import ErroCerebro, Ferramenta, Resposta, Risco, Uso


class BaseTestCase(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.tmp = Path(self._td.name)

    def json_em(self, dados, nome="c.json"):
        p = self.tmp / nome
        p.write_text(json.dumps(dados), encoding="utf-8")
        return p


class TestGravacao(BaseTestCase):
    def test_gravar_conferindo_grava_e_rele(self):
        gravar_conferindo(self.tmp / "a.txt", "olá".encode())
        self.assertEqual((self.tmp / "a.txt").read_bytes(), "olá".encode())

    def test_gravar_conferindo_sem_pasta_falha_alto(self):
        with self.assertRaises((GravacaoNaoConferida, OSError)):
            gravar_conferindo(self.tmp / "nao_existe" / "a.txt", b"x")

    def test_caminhos_de(self):
        c = Caminhos.de(self.tmp)
        c.garantir()
        self.assertEqual(c.banco, self.tmp / "dados" / "jarvis.db")
        self.assertEqual(c.copias, self.tmp / "copias")
        self.assertEqual(c.auditoria, self.tmp / "dados" / "auditoria.jsonl")
        self.assertEqual(c.config, self.tmp / "dados" / "config.json")
        self.assertEqual(c.perfil_navegador, self.tmp / "dados" / "perfil-navegador")
        self.assertEqual(c.web, self.tmp / "jarvis" / "web")
        self.assertTrue(c.exportacoes.is_dir())
        self.assertTrue(c.copias.is_dir())


class TestConfig(BaseTestCase):
    def test_config_sem_arquivo_usa_padroes(self):
        c = carregar(self.tmp / "nao_ha.json")
        self.assertEqual((c.modelo, c.teto_dia_usd, c.teto_tarefa_usd, c.modo, c.simulacao),
                         ("claude-opus-5-5", 3.0, 0.5, "supervisionado", False))
        self.assertEqual((c.pastas_liberadas, c.apps, c.prazo_confirmacao_s, c.max_tokens),
                         ((), {}, 120, 8192))

    def test_config_exemplo_carrega(self):
        self.assertEqual(carregar(RAIZ / "config.exemplo.json"), Config())
        c = carregar(self.json_em({"max_tokens": 4096}))
        self.assertEqual(c.max_tokens, 4096)

    def test_virar_pagina_padrao_e_16000(self):
        self.assertEqual(Config().virar_pagina_bytes, 16000)
        exemplo = json.loads((RAIZ / "config.exemplo.json").read_text(encoding="utf-8"))
        self.assertEqual(exemplo["virar_pagina_bytes"], 16000)
        self.assertEqual(carregar(self.json_em({"virar_pagina_bytes": 8000})).virar_pagina_bytes, 8000)
        with self.assertRaises(ConfigInvalida):
            carregar(self.json_em({"virar_pagina_bytes": 7999}))

    def test_config_com_bom_carrega(self):
        p = self.tmp / "bom.json"
        p.write_bytes(b"\xef\xbb\xbf" + json.dumps({"max_tokens": 4096}).encode("utf-8"))
        self.assertEqual(carregar(p).max_tokens, 4096)

    def test_nome_de_app_com_quebra_de_linha_no_fim_e_recusado(self):
        with self.assertRaises(ConfigInvalida):
            carregar(self.json_em({"apps": {"nav\n": {"nome": "Navegador", "caminho": "C:\\x\\n.exe"}}}))

    def test_config_chave_desconhecida_e_recusada(self):
        with self.assertRaises(ConfigInvalida):
            carregar(self.json_em({"modelo": "claude-opus-5-5", "coisa": 1}))

    def test_config_com_nome_de_segredo_e_recusada(self):
        for nome in ("api_key", "senha", "meu_token"):
            with self.subTest(nome=nome):
                with self.assertRaises(ConfigInvalida) as ctx:
                    carregar(self.json_em({nome: "x"}))
                self.assertIn("segredo", str(ctx.exception))

    def test_config_valores_invalidos(self):
        casos = [
            {"modo": "livre"},
            {"teto_dia_usd": 0},
            {"teto_tarefa_usd": -1},
            {"teto_dia_usd": 51},
            {"teto_dia_usd": 1.0, "teto_tarefa_usd": 2.0},
            {"modelo": "gpt-x"},
            {"esforco": "max"},
            {"max_tokens": 100},
            {"porta": 70000},
            {"apps": {"nav": {"nome": "Navegador"}}},
            {"pastas_liberadas": "C:\\x"},
        ]
        for caso in casos:
            with self.subTest(caso=caso):
                with self.assertRaises(ConfigInvalida):
                    carregar(self.json_em(caso))

    def test_config_json_quebrado(self):
        p = self.tmp / "q.json"
        p.write_text("{", encoding="utf-8")
        with self.assertRaises(ConfigInvalida):
            carregar(p)
        p.write_text("[]", encoding="utf-8")
        with self.assertRaises(ConfigInvalida):
            carregar(p)

    def test_config_valida_aceita_apps_e_pastas(self):
        c = carregar(self.json_em({
            "apps": {"nav": {"nome": "Navegador", "caminho": "C:\\x\\n.exe"}},
            "pastas_liberadas": ["C:\\a"],
        }))
        self.assertEqual(c.pastas_liberadas, ("C:\\a",))
        self.assertEqual(c.apps["nav"]["nome"], "Navegador")


class TestBanco(BaseTestCase):
    def test_banco_abre_com_apagamento_seguro(self):
        con, trava = abrir(self.tmp / "t.db")
        self.addCleanup(con.close)
        self.assertEqual(con.execute("PRAGMA secure_delete").fetchone()[0], 1)
        self.assertEqual(con.execute("PRAGMA foreign_keys").fetchone()[0], 1)

    def test_banco_serve_a_outra_thread(self):
        con, trava = abrir(self.tmp / "t.db")
        self.addCleanup(con.close)
        con.execute("CREATE TABLE t (x INTEGER)")

        def escrever():
            with trava:
                con.execute("INSERT INTO t VALUES (7)")
                con.commit()

        th = threading.Thread(target=escrever)
        th.start()
        th.join()
        with trava:
            self.assertEqual(con.execute("SELECT x FROM t").fetchone()["x"], 7)


class TestTipos(unittest.TestCase):
    def _ferramenta(self):
        return Ferramenta("abrir_app", Risco.VERDE, "descrição longa o bastante", {},
                          lambda a: None, lambda a: "x")

    def test_ferramenta_e_resposta_sao_imutaveis(self):
        f = self._ferramenta()
        with self.assertRaises(dataclasses.FrozenInstanceError):
            f.nome = "outro"
        r = Resposta("t", (), "end_turn", "m", Uso(), [])
        with self.assertRaises(dataclasses.FrozenInstanceError):
            r.texto = "u"

    def test_ferramenta_padroes(self):
        f = self._ferramenta()
        self.assertIsNone(f.alvo)
        self.assertEqual(f.prazo_s, 15.0)
        self.assertIsNone(f.frase_log)
        self.assertFalse(f.vira_pagina)

    def test_erro_cerebro_guarda_os_campos(self):
        e = ErroCerebro("rede", "m", tentar_de_novo=True, enviado=False)
        self.assertEqual((e.tipo, e.mensagem, e.tentar_de_novo, e.enviado),
                         ("rede", "m", True, False))
        self.assertEqual(str(e), "m")


class TestTexto(unittest.TestCase):
    def test_limpar_texto(self):
        self.assertEqual(limpar_texto("a\x00b\nc\u202ed\u2066e\x7ff"), "a b c d e f")
        self.assertEqual(limpar_texto("<b>ação</b>"), "<b>ação</b>")
        self.assertEqual(limpar_texto("abcdef", 3), "abc")

    def test_limpar_texto_troca_separador_de_linha_e_de_paragrafo(self):
        self.assertEqual(limpar_texto("a\u2028b\u2029c"), "a b c")

    def test_texto_py_so_tem_ascii(self):
        fonte = (RAIZ / "jarvis" / "texto.py").read_text(encoding="utf-8")
        fora = sorted({f"U+{ord(c):04X}" for c in fonte if not c.isascii()})
        self.assertEqual(fora, [], "a classe de caracteres deve usar só escapes \\uXXXX")


class TestRepositorio(unittest.TestCase):
    def test_gitignore_e_gitattributes(self):
        linhas = (RAIZ / ".gitignore").read_text(encoding="utf-8").splitlines()
        for l in ("dados/", "copias/", ".env*", "__pycache__/", ".venv/"):
            self.assertIn(l, linhas)
        attr = (RAIZ / ".gitattributes").read_text(encoding="utf-8").splitlines()
        self.assertIn("* text=auto eol=lf", attr)


if __name__ == "__main__":
    unittest.main()
