import unittest

from jarvis.mascara import (
    MARCA,
    esquecer_segredos,
    mascarar,
    mascarar_objeto,
    registrar_segredo,
    tem_chave,
)

CHAVE_FALSA = "sk-" + "ant-api03-" + "AbCdEfGhIjKlMnOpQrStUvWx"

# (texto completo, trecho secreto que não pode sobrar)
CASOS_DE_FORNECEDOR = [
    ("minha chave é " + CHAVE_FALSA, CHAVE_FALSA),
    ("sk-" + "proj-AbCdEfGhIjKlMnOpQrStUvWxYz123456", "AbCdEfGhIjKlMnOpQrStUvWxYz123456"),
    ("AKIA" + "IOSFODNN7EXAMPLE", "IOSFODNN7EXAMPLE"),
    ("ghp_" + "AbCdEfGhIjKlMnOpQrStUvWxYz0123456789", "AbCdEfGhIjKlMnOpQrStUvWxYz0123456789"),
    ("github_pat_" + "11ABCDEFG0AbCdEfGhIjKlMnOpQrStUvWxYz", "11ABCDEFG0AbCdEfGhIjKlMnOpQrStUvWxYz"),
    ("xoxb-" + "123456789012-AbCdEfGhIjKl", "123456789012-AbCdEfGhIjKl"),
    ("AIza" + "SyA-AbCdEfGhIjKlMnOpQrStUvWxYz0123456", "SyA-AbCdEfGhIjKlMnOpQrStUvWxYz0123456"),
    (
        "eyJ" + "hbGciOiJIUzI1NiJ9" + ".eyJzdWIiOiIxMjM0NTY3ODkwIn0" + ".SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV",
        "SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV",
    ),
    (
        "-----BEGIN RSA PRIVATE " + "KEY-----\nMIIEow\n-----END RSA PRIVATE " + "KEY-----",
        "MIIEow",
    ),
]
CASOS_DE_ROTULO = [
    ("senha: hunter2abc", "hunter2abc", "senha: "),
    ("password=hunter2abc", "hunter2abc", "password="),
    ("token = abcdef123456", "abcdef123456", "token = "),
    ("api_key: abcdef123456", "abcdef123456", "api_key: "),
]


class TestMascara(unittest.TestCase):
    def test_cada_padrao_de_fornecedor_e_mascarado(self):
        for caso, segredo in CASOS_DE_FORNECEDOR:
            with self.subTest(caso=caso[:12]):
                saida = mascarar(caso)
                self.assertIn(MARCA, saida)
                self.assertNotIn(segredo, saida)
                self.assertTrue(tem_chave(caso))

    def test_resto_do_texto_fica_igual(self):
        saida = mascarar("minha chave é " + CHAVE_FALSA + " e pronto")
        self.assertEqual(saida, "minha chave é " + MARCA + " e pronto")

    def test_cada_rotulo_e_mascarado(self):
        for caso, valor, prefixo in CASOS_DE_ROTULO:
            with self.subTest(caso=caso):
                saida = mascarar(caso)
                self.assertNotIn(valor, saida)
                self.assertEqual(saida, prefixo + MARCA)
                self.assertFalse(tem_chave(caso))

    def test_texto_comum_nao_muda(self):
        texto = "o café custa 12 reais e a reunião é às 15h"
        self.assertEqual(mascarar(texto), texto)
        self.assertFalse(tem_chave(texto))

    def test_palavra_senha_sem_valor_nao_muda(self):
        texto = "esqueci a senha do portão"
        self.assertEqual(mascarar(texto), texto)

    def test_e_idempotente(self):
        for caso in [c[0] for c in CASOS_DE_FORNECEDOR] + [c[0] for c in CASOS_DE_ROTULO]:
            with self.subTest(caso=caso[:12]):
                uma_vez = mascarar(caso)
                self.assertEqual(mascarar(uma_vez), uma_vez)

    def test_mascarar_objeto(self):
        original = {"a": [CHAVE_FALSA, 1], "b": {"c": "ok"}}
        copia_do_original = {"a": [CHAVE_FALSA, 1], "b": {"c": "ok"}}
        saida = mascarar_objeto(original)
        self.assertEqual(saida, {"a": [MARCA, 1], "b": {"c": "ok"}})
        self.assertEqual(original, copia_do_original)

    def test_rotulo_com_prefixo_de_variavel_de_ambiente(self):
        casos = [
            ("ANTHROPIC_API_KEY=abcdefgh1234", "ANTHROPIC_API_KEY=" + MARCA),
            ("MY_PASSWORD=hunter2abc", "MY_PASSWORD=" + MARCA),
        ]
        for caso, esperado in casos:
            with self.subTest(caso=caso):
                saida = mascarar(caso)
                self.assertEqual(saida, esperado)
                self.assertEqual(mascarar(saida), saida)

    def test_palavra_que_apenas_termina_em_rotulo_colada_nao_muda(self):
        self.assertEqual(mascarar("mypassword=hunter2abc"), "mypassword=hunter2abc")

    def test_mascarar_objeto_valor_de_chave_rotulada(self):
        original = {"senha": "hunter2abc", "token": "abcdef123456", "ANTHROPIC_API_KEY": "abcdefgh1234",
                    "aninhado": {"api_key": "abcdef123456", "nome": "ok"}, "lista": [{"password": "hunter2abc"}]}
        copia_do_original = {"senha": "hunter2abc", "token": "abcdef123456", "ANTHROPIC_API_KEY": "abcdefgh1234",
                             "aninhado": {"api_key": "abcdef123456", "nome": "ok"},
                             "lista": [{"password": "hunter2abc"}]}
        saida = mascarar_objeto(original)
        self.assertEqual(saida, {"senha": MARCA, "token": MARCA, "ANTHROPIC_API_KEY": MARCA,
                                 "aninhado": {"api_key": MARCA, "nome": "ok"}, "lista": [{"password": MARCA}]})
        self.assertEqual(original, copia_do_original)
        self.assertEqual(mascarar_objeto(saida), saida)

    def test_mascarar_objeto_chave_rotulada_com_valor_curto_ou_nao_texto_nao_muda(self):
        original = {"senha": "abc", "token": 123456789, "segredo": None}
        self.assertEqual(mascarar_objeto(original), original)

    def test_mascarar_objeto_tupla_e_chave_de_dict(self):
        saida = mascarar_objeto(("x", CHAVE_FALSA))
        self.assertEqual(saida, ("x", MARCA))
        self.assertIsInstance(saida, tuple)


class TestCredencialDoWire(unittest.TestCase):
    def test_bearer_e_mascarado(self):
        saida = mascarar("Authorization: Bearer " + "ab12" * 16)
        self.assertNotIn("ab12ab12", saida)
        self.assertIn(MARCA, saida)
        self.assertEqual(mascarar(saida), saida)

    def test_64_hex_soltos_sao_mascarados(self):
        saida = mascarar("erro com " + "0f" * 32 + " no meio")
        self.assertNotIn("0f0f0f0f", saida)
        self.assertIn(MARCA, saida)

    def test_impressao_digital_com_dois_pontos_nao_e_mascarada(self):
        impressao = ":".join(["FB:B4:1D"] * 8)
        self.assertEqual(mascarar(impressao), impressao)

    def test_valor_registrado_e_mascarado(self):
        self.addCleanup(esquecer_segredos)
        registrar_segredo("valor-secreto-123")
        self.assertEqual(mascarar("x valor-secreto-123 y"), f"x {MARCA} y")
        self.assertNotIn("valor-secreto-123", str(mascarar_objeto({"a": ["valor-secreto-123"]})))

    def test_esquecer_segredos_desfaz_o_registro(self):
        registrar_segredo("valor-secreto-123")
        esquecer_segredos()
        self.assertEqual(mascarar("x valor-secreto-123 y"), "x valor-secreto-123 y")

    def test_valor_curto_nao_e_registrado(self):
        self.addCleanup(esquecer_segredos)
        registrar_segredo("abc")
        self.assertEqual(mascarar("abc"), "abc")

    def test_registro_entre_linhas_de_execucao(self):
        self.addCleanup(esquecer_segredos)
        import threading

        def registrar(i):
            registrar_segredo(f"valor-da-linha-{i:04d}")

        linhas = [threading.Thread(target=registrar, args=(i,)) for i in range(20)]
        for t in linhas:
            t.start()
        for t in linhas:
            t.join()
        for i in range(20):
            self.assertEqual(mascarar(f"v valor-da-linha-{i:04d}"), f"v {MARCA}")


if __name__ == "__main__":
    unittest.main()
