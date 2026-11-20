"""Testes do Win de verdade: só leitura, roda sempre."""
from __future__ import annotations

import unittest

from jarvis.ferramentas.win32 import Janela, Monitor, Win


class TestWin32(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.win = Win()

    def test_monitores(self):
        telas = self.win.monitores()
        self.assertGreaterEqual(len(telas), 1)
        for t in telas:
            self.assertIsInstance(t, Monitor)
            self.assertGreater(t.largura, 0)
            self.assertGreater(t.altura, 0)
        principais = [t for t in telas if t.principal]
        self.assertEqual(len(principais), 1)
        self.assertEqual(principais[0].indice, 1)
        self.assertEqual(sorted(t.indice for t in telas), list(range(1, len(telas) + 1)))

    def test_janelas(self):
        lista = self.win.janelas()
        self.assertIsInstance(lista, list)
        for j in lista:
            self.assertIsInstance(j, Janela)
            self.assertIsInstance(j.id, int)
            self.assertGreater(j.id, 0)
            self.assertTrue(j.titulo)

    def test_em_foco(self):
        j = self.win.em_foco()
        self.assertTrue(j is None or isinstance(j, Janela))

    def test_memoria(self):
        m = self.win.memoria()
        self.assertGreater(m["total_mb"], 1000)
        self.assertGreaterEqual(m["uso_pct"], 0)
        self.assertLessEqual(m["uso_pct"], 100)
        self.assertLessEqual(m["livre_mb"], m["total_mb"])

    def test_cpu(self):
        v = self.win.cpu_pct(0.2)
        self.assertGreaterEqual(v, 0.0)
        self.assertLessEqual(v, 100.0)

    def test_discos(self):
        discos = self.win.discos()
        unidades = {d["unidade"]: d for d in discos}
        self.assertIn("C:", unidades)
        self.assertGreater(unidades["C:"]["total_gb"], 0)
        for d in discos:
            self.assertEqual(set(d), {"unidade", "total_gb", "livre_gb"})

    def test_processos(self):
        procs = self.win.processos(0.2)
        self.assertGreaterEqual(len(procs), 5)
        for p in procs:
            self.assertEqual(set(p), {"nome", "pid", "cpu_pct", "memoria_mb"})
            self.assertIsInstance(p["nome"], str)
            self.assertIsInstance(p["pid"], int)
            self.assertGreaterEqual(p["cpu_pct"], 0)
            self.assertGreaterEqual(p["memoria_mb"], 0)

    def test_pasta_sistema(self):
        p = self.win.pasta_sistema()
        self.assertTrue(str(p).lower().endswith("system32"))
        self.assertTrue(p.exists())

    def test_retangulo_da_janela_em_foco(self):
        j = self.win.em_foco()
        if j is not None:
            x, y, largura, altura = self.win.retangulo(j.id)
            self.assertGreaterEqual(largura, 0)
            self.assertGreaterEqual(altura, 0)

    def test_declarar_dpi_nao_levanta(self):
        self.win.declarar_dpi()
        self.win.declarar_dpi()


if __name__ == "__main__":
    unittest.main()
