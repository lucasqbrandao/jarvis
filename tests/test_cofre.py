"""Testes do cofre do Windows (Gerenciador de Credenciais)."""

import os
import unittest
import uuid
from pathlib import Path

from jarvis.cofre import NOME_CHAVE_API, ErroCofre, guardar, ler, remover

ARQUIVO_COFRE = Path(__file__).resolve().parent.parent / "jarvis" / "cofre.py"


class TestCofre(unittest.TestCase):
    def test_nome_fora_do_prefixo_e_recusado(self):
        with self.assertRaises(ValueError):
            guardar("outra-coisa", "x")
        with self.assertRaises(ValueError):
            ler("outra-coisa")
        with self.assertRaises(ValueError):
            remover("git:https://x")
        for nome in ("", "Jarvis/"):
            with self.subTest(nome=nome):
                with self.assertRaises(ValueError):
                    guardar(nome, "x")
                with self.assertRaises(ValueError):
                    ler(nome)
                with self.assertRaises(ValueError):
                    remover(nome)

    def test_nome_com_caracteres_ou_tamanho_invalidos_e_recusado(self):
        invalidos = (
            "Jarvis/com espaco",
            "Jarvis/a/b",
            "Jarvis/ção",
            "jarvis/minusculo",
            "Jarvis/" + "a" * 81,
            "Jarvis/nome\n",
            " Jarvis/nome",
        )
        for nome in invalidos:
            with self.subTest(nome=nome):
                with self.assertRaises(ValueError):
                    ler(nome)

    def test_nome_da_chave_api_e_valido(self):
        self.assertEqual(NOME_CHAVE_API, "Jarvis/anthropic-api-key")

    def test_nome_nao_texto_e_recusado(self):
        with self.assertRaises(ValueError):
            ler(None)  # type: ignore[arg-type]

    def test_segredo_vazio_e_recusado(self):
        with self.assertRaises(ValueError):
            guardar("Jarvis/teste", "")

    def test_segredo_que_nao_e_texto_e_recusado(self):
        with self.assertRaises(ValueError):
            guardar("Jarvis/teste", None)  # type: ignore[arg-type]

    def test_erro_cofre_e_excecao(self):
        self.assertTrue(issubclass(ErroCofre, Exception))

    def test_modulo_nao_enumera_o_cofre(self):
        texto = ARQUIVO_COFRE.read_text(encoding="utf-8")
        self.assertNotIn("CredEnumerate", texto)

    def test_modulo_nao_imprime(self):
        texto = ARQUIVO_COFRE.read_text(encoding="utf-8")
        self.assertNotIn("print(", texto)
        self.assertNotIn("logging", texto)

    @unittest.skipUnless(os.environ.get("JARVIS_TESTES_SISTEMA") == "1", "teste de sistema")
    def test_ida_e_volta_com_segredo_de_mentira(self):
        nome = f"Jarvis/teste-{uuid.uuid4().hex}"
        segredo = "segredo-de-mentira-ção-" + uuid.uuid4().hex
        try:
            guardar(nome, segredo)
            self.assertEqual(ler(nome), segredo)
            guardar(nome, segredo + "2")
            self.assertEqual(ler(nome), segredo + "2")  # regravar substitui
        finally:
            self.assertTrue(remover(nome))
        self.assertIsNone(ler(nome))
        self.assertFalse(remover(nome))


if __name__ == "__main__":
    unittest.main()
