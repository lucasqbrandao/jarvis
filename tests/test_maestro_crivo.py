import unittest

import jarvis.mascara
from jarvis.maestro.crivo import (
    LIMITE_DIRETO,
    LIMITE_MODELO,
    MARCA_MODELO,
    Recusa,
    conferir,
)

m = jarvis.mascara.mascarar

TEXTOS_ACEITOS = [
    "Como está o projeto X? Responda em duas linhas.",
    "ação, coração, pão — e 100%",
]


def _conferir(texto, multilinha=False, limite=600):
    return conferir(texto, multilinha=multilinha, limite=limite, mascarar=m)


class TestCrivo(unittest.TestCase):
    def test_constantes(self):
        self.assertEqual(LIMITE_MODELO, 600)
        self.assertEqual(LIMITE_DIRETO, 3900)
        self.assertEqual(MARCA_MODELO, "[Escrito pelo Jarvis, confirmado pelo fundador] ")
        self.assertTrue(issubclass(Recusa, ValueError))

    def test_aceita_texto_comum(self):
        for texto in TEXTOS_ACEITOS:
            with self.subTest(texto=texto):
                self.assertEqual(_conferir(texto), texto)

    def test_recusa_vazio_e_bordas(self):
        for texto in ["", " a", "a ", "a\n"]:
            with self.subTest(texto=texto):
                with self.assertRaises(Recusa):
                    _conferir(texto)

    def test_recusa_o_que_nao_e_texto(self):
        for valor in [None, 123, b"abc", ["a"]]:
            with self.subTest(valor=valor):
                with self.assertRaises(Recusa) as ctx:
                    _conferir(valor)
                self.assertEqual(str(ctx.exception), "a mensagem está vazia")

    def test_frases_das_regras_de_borda(self):
        with self.assertRaises(Recusa) as ctx:
            _conferir("")
        self.assertEqual(str(ctx.exception), "a mensagem está vazia")
        with self.assertRaises(Recusa) as ctx:
            _conferir(" a")
        self.assertEqual(str(ctx.exception), "a mensagem começa ou termina com espaço")

    def test_limite(self):
        _conferir("a" * 600)
        with self.assertRaises(Recusa) as ctx:
            _conferir("a" * 601)
        frase = str(ctx.exception)
        self.assertIn("601", frase)
        self.assertIn("600", frase)

    def test_uma_linha_pelo_modelo(self):
        with self.assertRaises(Recusa) as ctx:
            _conferir("a\nb", multilinha=False)
        self.assertIn("@maestro", str(ctx.exception))
        self.assertEqual(_conferir("a\nb", multilinha=True), "a\nb")

    def test_recusa_controle_e_invisiveis(self):
        casos = [
            "a\rb", "a\tb", "a\x1bb", "a b", "a​b",
            "a\U000E0041b", "a‮b", "a﻿b", "a⁦b",
        ]
        # Invisíveis fora das categorias Cc/Cf/Co/Cn/Cs/Zl/Zp (Mn, Lo, So).
        invisiveis = [0x034F, 0x115F, 0x1160, 0x17B4, 0x17B5, 0x180B, 0x180C, 0x180D,
                      0x180F, 0x3164, 0xFFA0, 0x2800, 0x16FE4]
        invisiveis += list(range(0xFE00, 0xFE0F + 1))
        invisiveis += list(range(0xE0100, 0xE01EF + 1))
        casos += ["a" + chr(cp) + "b" for cp in invisiveis]
        for texto in casos:
            for multilinha in (False, True):
                with self.subTest(texto=texto, multilinha=multilinha):
                    with self.assertRaises(Recusa) as ctx:
                        _conferir(texto, multilinha=multilinha)
                    self.assertIn("U+", str(ctx.exception))

    def test_frase_do_invisivel_traz_codigo_e_posicao(self):
        with self.assertRaises(Recusa) as ctx:
            _conferir("ab​c")
        self.assertEqual(
            str(ctx.exception),
            "a mensagem tem um caractere invisível ou de controle (U+200B), na posição 2",
        )
        with self.assertRaises(Recusa) as ctx:
            _conferir("Ok\U000E0100")
        self.assertEqual(
            str(ctx.exception),
            "a mensagem tem um caractere invisível ou de controle (U+E0100), na posição 2",
        )

    def test_acento_decomposto_continua_aceito(self):
        texto = "café pronto"
        self.assertIs(_conferir(texto, multilinha=True, limite=LIMITE_DIRETO), texto)

    def test_recusa_cara_de_segredo(self):
        casos = ["token: " + "abcdef123456", "chave " + "s" + "k-ant-" + "x" * 40]
        for texto in casos:
            with self.subTest(texto=texto[:12]):
                with self.assertRaises(Recusa) as ctx:
                    _conferir(texto)
                self.assertIn("segredo", str(ctx.exception))

    def test_nunca_conserta(self):
        for texto in TEXTOS_ACEITOS + ["a" * 600]:
            with self.subTest(texto=texto[:12]):
                self.assertIs(_conferir(texto), texto)
        multi = "linha um\nlinha dois"
        self.assertIs(_conferir(multi, multilinha=True, limite=LIMITE_DIRETO), multi)


if __name__ == "__main__":
    unittest.main()
