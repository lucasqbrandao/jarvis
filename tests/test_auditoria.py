import json
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

from jarvis.auditoria import Auditoria, FalhaAuditoria

CHAVE_FALSA = "sk-" + "ant-api03-" + "AbCdEfGhIjKlMnOpQrStUvWx"


class TestAuditoria(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.pasta = Path(self._tmp.name)
        self.caminho = self.pasta / "auditoria.jsonl"
        self.agora_fixo = datetime(2026, 11, 20, 10, 30, 0)

    def _auditoria(self, agora=None):
        return Auditoria(self.caminho, agora or (lambda: self.agora_fixo))

    def test_duas_gravacoes_duas_linhas_com_quando(self):
        a = self._auditoria()
        a.registrar({"acao": "um"})
        a.registrar({"acao": "dois"})
        linhas = self.caminho.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(linhas), 2)
        for linha in linhas:
            self.assertEqual(json.loads(linha)["quando"], "2026-11-20 10:30:00")

    def test_so_acrescenta(self):
        a = self._auditoria()
        a.registrar({"acao": "um"})
        antes = self.caminho.read_bytes()
        a.registrar({"acao": "dois"})
        depois = self.caminho.read_bytes()
        self.assertTrue(depois.startswith(antes))
        self.assertGreater(len(depois), len(antes))

    def test_do_dia_filtra(self):
        dias = [datetime(2026, 11, 19, 9, 0, 0), datetime(2026, 11, 20, 8, 0, 0),
                datetime(2026, 11, 20, 9, 0, 0)]
        it = iter(dias)
        a = self._auditoria(lambda: next(it))
        a.registrar({"n": 1})
        a.registrar({"n": 2})
        a.registrar({"n": 3})
        eventos = a.do_dia(date(2026, 11, 20))
        self.assertEqual([e["n"] for e in eventos], [2, 3])

    def test_do_dia_sem_arquivo(self):
        self.assertEqual(self._auditoria().do_dia(date(2026, 11, 20)), [])

    def test_segredo_no_evento_e_mascarado_no_disco(self):
        a = self._auditoria()
        a.registrar({"frase": "usar " + CHAVE_FALSA})
        self.assertNotIn(CHAVE_FALSA, self.caminho.read_text(encoding="utf-8"))

    def test_falha_ao_gravar_levanta(self):
        arquivo = self.pasta / "arquivo.txt"
        arquivo.write_text("x", encoding="utf-8")
        a = Auditoria(arquivo / "filho" / "auditoria.jsonl", lambda: self.agora_fixo)
        with self.assertRaises(FalhaAuditoria):
            a.registrar({"acao": "x"})

    def test_cria_pasta_mae(self):
        a = Auditoria(self.pasta / "sub" / "auditoria.jsonl", lambda: self.agora_fixo)
        a.registrar({"acao": "x"})
        self.assertTrue((self.pasta / "sub" / "auditoria.jsonl").exists())

    def test_acentos_ficam_legiveis(self):
        a = self._auditoria()
        a.registrar({"acao": "ação"})
        texto = self.caminho.read_text(encoding="utf-8")
        self.assertIn("ação", texto)
        self.assertNotIn("\\u00e7", texto)

    def test_linha_quebrada_no_arquivo_nao_derruba_do_dia(self):
        a = self._auditoria()
        a.registrar({"n": 1})
        with open(self.caminho, "a", encoding="utf-8") as f:
            f.write("isto não é json\n")
        a.registrar({"n": 2})
        eventos = a.do_dia(date(2026, 11, 20))
        self.assertEqual([e["n"] for e in eventos], [1, 2])

    def test_separadores_de_linha_unicode_no_evento_nao_perdem_o_evento(self):
        a = self._auditoria()
        a.registrar({"titulo": "antes meio fim\u0085resto", "n": 1})
        a.registrar({"n": 2})
        eventos = a.do_dia(date(2026, 11, 20))
        self.assertEqual([e["n"] for e in eventos], [1, 2])
        self.assertEqual(eventos[0]["titulo"], "antes meio fim\u0085resto")

    def test_bytes_invalidos_no_arquivo_nao_derrubam_do_dia(self):
        a = self._auditoria()
        a.registrar({"n": 1})
        with open(self.caminho, "ab") as f:
            f.write(b'{"quando": "2026-11-20 10:30:00", "x": "\xff\xfe\xc3"}\n')
            f.write(b"\x80\x81 lixo\n")
        a.registrar({"n": 2})
        eventos = a.do_dia(date(2026, 11, 20))
        self.assertEqual([e["n"] for e in eventos if "n" in e], [1, 2])

    def test_evento_original_nao_e_alterado(self):
        a = self._auditoria()
        evento = {"acao": "x"}
        a.registrar(evento)
        self.assertEqual(evento, {"acao": "x"})
        self.assertNotIn("quando", evento)


if __name__ == "__main__":
    unittest.main()
