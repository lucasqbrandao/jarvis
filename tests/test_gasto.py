"""Testes do controle de gasto."""
from __future__ import annotations

import tempfile
import unittest
from datetime import date
from pathlib import Path

from jarvis import banco
from jarvis.gasto import Gasto, TetoAtingido, custo_usd, pior_caso_usd
from jarvis.tipos import Uso


class TestCusto(unittest.TestCase):
    def test_custo_opus(self):
        self.assertEqual(custo_usd("claude-opus-5-5", Uso(1000, 500, 4000, 0)), (0.0148, False))

    def test_custo_com_escrita_de_cache(self):
        self.assertEqual(custo_usd("claude-sonnet-5-5", Uso(0, 0, 0, 2000)), (0.005, False))

    def test_modelo_desconhecido_cobra_o_mais_caro_e_marca(self):
        self.assertEqual(custo_usd("modelo-x", Uso(1000, 1000, 0, 0)), (0.048, True))

    def test_haiku_com_prompt_grande(self):
        self.assertEqual(custo_usd("claude-haiku-5-5", Uso(100000, 1000, 0, 0)), (0.0105, False))
        self.assertEqual(custo_usd("claude-haiku-5-5", Uso(60000, 1000, 50000, 0)), (0.0575, False))

    def test_pior_caso(self):
        self.assertEqual(pior_caso_usd("claude-opus-5-5", 10000, 8192), 0.22384)

    def test_pior_caso_haiku_grande(self):
        self.assertEqual(pior_caso_usd("claude-haiku-5-5", 200000, 4096), 0.13649)


class TestGasto(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.caminho = Path(self._dir.name) / "jarvis.db"
        self.dia = date(2026, 11, 20)
        self._cons = []

    def novo(self, teto_dia=3.0, teto_tarefa=0.50, hoje=None):
        con, trava = banco.abrir(self.caminho)
        self.addCleanup(self._fechar, con)
        self._cons.append(con)
        g = Gasto(con, trava, teto_dia_usd=teto_dia, teto_tarefa_usd=teto_tarefa,
                  hoje=hoje or (lambda: self.dia))
        g.criar_esquema()
        return g, con

    @staticmethod
    def _fechar(con):
        try:
            con.close()
        except Exception:
            pass

    def test_teto_da_tarefa(self):
        g, _ = self.novo()
        r = g.reservar("t1", 0.30)
        g.liquidar(r, "claude-opus-5-5", Uso(1000, 500, 4000, 0))
        with self.assertRaises(TetoAtingido) as c:
            g.reservar("t1", 0.49)
        self.assertEqual(c.exception.qual, "tarefa")
        g.reservar("t1", 0.48)

    def test_reserva_pendente_conta(self):
        g, _ = self.novo()
        g.reservar("t1", 0.30)
        with self.assertRaises(TetoAtingido) as c:
            g.reservar("t1", 0.30)
        self.assertEqual(c.exception.qual, "tarefa")
        self.assertEqual(g.do_dia(), 0.30)

    def test_cancelar_devolve(self):
        g, _ = self.novo()
        r = g.reservar("t1", 0.30)
        g.cancelar(r)
        r2 = g.reservar("t1", 0.30)
        g.cancelar(r2)
        self.assertEqual(g.do_dia(), 0.0)

    def test_teto_do_dia_sobrevive_a_reabrir(self):
        g, con = self.novo(teto_tarefa=5.0)
        r = g.reservar("t1", 2.90)
        g.liquidar(r, "claude-opus-5-5", None)
        con.close()
        g2, _ = self.novo(teto_tarefa=5.0)
        with self.assertRaises(TetoAtingido) as c:
            g2.reservar("t2", 0.20)
        self.assertEqual(c.exception.qual, "dia")

    def test_reserva_sobrevive_a_reabrir(self):
        g, con = self.novo()
        g.reservar("t1", 0.30)
        con.close()
        g2, _ = self.novo()
        self.assertEqual(g2.do_dia(), 0.30)
        with self.assertRaises(TetoAtingido):
            g2.reservar("t1", 0.30)

    def test_reserva_orfa_vira_gasto_estimado(self):
        g, con = self.novo()
        g.reservar("t1", 0.30)
        con.close()
        _, con2 = self.novo()
        linha = con2.execute("SELECT pendente, estimado FROM gasto").fetchone()
        self.assertEqual((linha["pendente"], linha["estimado"]), (0, 1))

    def test_liquidar_sem_uso_cobra_a_reserva(self):
        g, _ = self.novo()
        r = g.reservar("t1", 0.30)
        self.assertEqual(g.liquidar(r, "claude-opus-5-5", None), (r.usd, True))
        self.assertEqual(g.do_dia(), r.usd)

    def test_virada_do_dia(self):
        dias = [date(2026, 11, 20)]
        g, _ = self.novo(hoje=lambda: dias[0])
        r = g.reservar("t1", 0.30)
        g.liquidar(r, "claude-opus-5-5", None)
        self.assertEqual(g.do_dia(), 0.30)
        dias[0] = date(2026, 11, 21)
        self.assertEqual(g.do_dia(), 0.0)

    def test_da_tarefa_soma_so_a_tarefa(self):
        g, _ = self.novo()
        g.liquidar(g.reservar("t1", 0.10), "claude-opus-5-5", None)
        g.liquidar(g.reservar("t2", 0.20), "claude-opus-5-5", None)
        g.reservar("t1", 0.05)
        self.assertEqual(g.da_tarefa("t1"), 0.15)
        self.assertEqual(g.da_tarefa("t2"), 0.20)
        self.assertEqual(g.da_tarefa("t3"), 0.0)

    def test_liquidar_ou_cancelar_duas_vezes_e_erro(self):
        g, _ = self.novo()
        r = g.reservar("t1", 0.10)
        g.liquidar(r, "claude-opus-5-5", None)
        with self.assertRaises(ValueError):
            g.liquidar(r, "claude-opus-5-5", None)
        with self.assertRaises(ValueError):
            g.cancelar(r)
        r2 = g.reservar("t1", 0.10)
        g.cancelar(r2)
        with self.assertRaises(ValueError):
            g.cancelar(r2)
        with self.assertRaises(ValueError):
            g.liquidar(r2, "claude-opus-5-5", None)

    def test_liquidar_com_uso_grava_o_custo_real(self):
        g, _ = self.novo()
        r = g.reservar("t1", 0.30)
        self.assertEqual(g.liquidar(r, "claude-opus-5-5", Uso(1000, 500, 4000, 0)), (0.0148, False))
        self.assertEqual(g.do_dia(), 0.0148)


if __name__ == "__main__":
    unittest.main()
