"""Testes do validador de esquemas de ferramenta."""
from __future__ import annotations

import unittest

from jarvis.esquema import EsquemaNaoSuportado, conferir_esquema, validar

E = {
    "type": "object",
    "properties": {
        "app": {"type": "string", "maxLength": 30},
        "n": {"type": "integer", "minimum": 1, "maximum": 4},
        "modo": {"type": "string", "enum": ["a", "b"]},
        "ids": {"type": "array", "items": {"type": "integer"}, "maxItems": 4},
    },
    "required": ["app"],
    "additionalProperties": False,
}

VAZIO = {"type": "object", "properties": {}, "additionalProperties": False}


class TestValidar(unittest.TestCase):
    def test_valido(self):
        self.assertEqual(validar(E, {"app": "x", "n": 2, "modo": "a", "ids": [1, 2]}), [])

    def test_faltando_obrigatorio(self):
        erros = validar(E, {})
        self.assertEqual(len(erros), 1)
        self.assertIn("app", erros[0])

    def test_chave_sobrando(self):
        erros = validar(E, {"app": "x", "y": 1})
        self.assertEqual(len(erros), 1)
        self.assertIn("y", erros[0])

    def test_tipo_errado(self):
        casos = [
            {"app": 5},
            {"app": "x", "n": "2"},
            {"app": "x", "n": True},
            {"app": "x", "ids": "1"},
            "texto",
            ["app"],
            None,
        ]
        for valor in casos:
            with self.subTest(valor=valor):
                self.assertTrue(validar(E, valor))

    def test_bool_nao_e_number(self):
        esquema = {"type": "object", "properties": {"x": {"type": "number"}}, "additionalProperties": False}
        self.assertTrue(validar(esquema, {"x": False}))
        self.assertEqual(validar(esquema, {"x": 1.5}), [])
        self.assertEqual(validar(esquema, {"x": 2}), [])

    def test_boolean(self):
        esquema = {"type": "object", "properties": {"x": {"type": "boolean"}}, "additionalProperties": False}
        self.assertEqual(validar(esquema, {"x": True}), [])
        self.assertTrue(validar(esquema, {"x": 1}))

    def test_item_de_lista_com_tipo_errado(self):
        self.assertTrue(validar(E, {"app": "x", "ids": [1, "2"]}))

    def test_fora_da_faixa(self):
        casos = [
            {"app": "x", "n": 0},
            {"app": "x", "n": 5},
            {"app": "a" * 31},
            {"app": "x", "modo": "c"},
            {"app": "x", "ids": [1, 2, 3, 4, 5]},
        ]
        for valor in casos:
            with self.subTest(valor=valor):
                self.assertTrue(validar(E, valor))

    def test_no_limite_vale(self):
        self.assertEqual(validar(E, {"app": "a" * 30, "n": 4, "ids": [1, 2, 3, 4]}), [])
        self.assertEqual(validar(E, {"app": "x", "n": 1}), [])

    def test_min_length_e_min_items(self):
        esquema = {
            "type": "object",
            "properties": {
                "s": {"type": "string", "minLength": 2},
                "l": {"type": "array", "items": {"type": "string"}, "minItems": 1},
            },
            "additionalProperties": False,
        }
        self.assertTrue(validar(esquema, {"s": "a"}))
        self.assertTrue(validar(esquema, {"l": []}))
        self.assertEqual(validar(esquema, {"s": "ab", "l": ["x"]}), [])

    def test_erros_em_portugues(self):
        erros = validar(E, {"app": 5})
        self.assertEqual(len(erros), 1)
        self.assertIn("texto", erros[0])

    def test_esquema_vazio(self):
        self.assertEqual(validar(VAZIO, {}), [])
        self.assertTrue(validar(VAZIO, {"x": 1}))

    def test_objeto_aninhado(self):
        esquema = {
            "type": "object",
            "properties": {
                "o": {
                    "type": "object",
                    "properties": {"a": {"type": "integer"}},
                    "required": ["a"],
                    "additionalProperties": False,
                }
            },
            "additionalProperties": False,
        }
        self.assertEqual(validar(esquema, {"o": {"a": 1}}), [])
        self.assertTrue(validar(esquema, {"o": {}}))
        self.assertTrue(validar(esquema, {"o": {"a": 1, "b": 2}}))


class TestConferir(unittest.TestCase):
    def test_esquema_bom_passa(self):
        conferir_esquema(E)
        conferir_esquema(VAZIO)

    def test_esquema_com_palavra_nao_suportada(self):
        for palavra, valor in (("pattern", "x"), ("oneOf", []), ("$ref", "#/x")):
            esquema = {"type": "object", "properties": {}, "additionalProperties": False, palavra: valor}
            with self.subTest(palavra=palavra):
                with self.assertRaises(EsquemaNaoSuportado):
                    conferir_esquema(esquema)

    def test_palavra_nao_suportada_em_propriedade(self):
        esquema = {
            "type": "object",
            "properties": {"a": {"type": "string", "pattern": "x"}},
            "additionalProperties": False,
        }
        with self.assertRaises(EsquemaNaoSuportado):
            conferir_esquema(esquema)

    def test_palavra_nao_suportada_em_items(self):
        esquema = {
            "type": "object",
            "properties": {"a": {"type": "array", "items": {"type": "string", "format": "uri"}}},
            "additionalProperties": False,
        }
        with self.assertRaises(EsquemaNaoSuportado):
            conferir_esquema(esquema)

    def test_objeto_sem_additional_properties_false(self):
        with self.assertRaises(EsquemaNaoSuportado):
            conferir_esquema({"type": "object", "properties": {}})
        with self.assertRaises(EsquemaNaoSuportado):
            conferir_esquema({"type": "object", "properties": {}, "additionalProperties": True})

    def test_objeto_aninhado_sem_additional_properties_false(self):
        esquema = {
            "type": "object",
            "properties": {"o": {"type": "object", "properties": {}}},
            "additionalProperties": False,
        }
        with self.assertRaises(EsquemaNaoSuportado):
            conferir_esquema(esquema)

    def test_tipo_desconhecido(self):
        esquema = {"type": "object", "properties": {"a": {"type": "null"}}, "additionalProperties": False}
        with self.assertRaises(EsquemaNaoSuportado):
            conferir_esquema(esquema)

    def test_esquema_de_raiz_precisa_ser_objeto(self):
        with self.assertRaises(EsquemaNaoSuportado):
            conferir_esquema({"type": "string"})

    def test_excecao_e_value_error(self):
        self.assertTrue(issubclass(EsquemaNaoSuportado, ValueError))

    def test_valor_numerico_de_palavra_chave_precisa_ser_numero(self):
        casos = [("string", "maxLength", "30"), ("string", "minLength", True), ("integer", "minimum", "1"),
                 ("number", "maximum", None), ("array", "maxItems", False), ("array", "minItems", [1])]
        for tipo, palavra, valor in casos:
            with self.subTest(palavra=palavra, valor=valor):
                esquema = {"type": "object", "properties": {"a": {"type": tipo, palavra: valor}},
                           "additionalProperties": False}
                with self.assertRaises(EsquemaNaoSuportado):
                    conferir_esquema(esquema)

    def test_valor_numerico_de_palavra_chave_que_e_numero_passa(self):
        conferir_esquema({"type": "object", "additionalProperties": False, "properties": {
            "a": {"type": "string", "minLength": 0, "maxLength": 30},
            "n": {"type": "number", "minimum": 0.5, "maximum": 10},
            "l": {"type": "array", "minItems": 1, "maxItems": 4, "items": {"type": "integer"}}}})


if __name__ == "__main__":
    unittest.main()
