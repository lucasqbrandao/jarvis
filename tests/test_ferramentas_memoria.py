"""Testes das ferramentas de memória e da cópia de segurança, cada ferramenta por um Portão de verdade."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import tempfile
import threading
import unittest
from datetime import datetime
from pathlib import Path

from jarvis import banco
from jarvis.caminhos import Caminhos, GravacaoNaoConferida
from jarvis.copia import copiar_dados
from jarvis.esquema import PALAVRAS_SUPORTADAS
from jarvis.ferramentas import memoria_ft
from jarvis.memoria import Memoria
from jarvis.portao import ArmazemSempre, Decisao, Portao
from jarvis.tipos import Risco

AGORA = datetime(2026, 11, 20, 10, 0, 0)
VAZIO = {"type": "object", "properties": {}, "additionalProperties": False}


class AuditoriaFalsa:
    def __init__(self):
        self.linhas: list[dict] = []

    def registrar(self, evento: dict) -> None:
        self.linhas.append(json.loads(json.dumps(evento)))

    def texto(self) -> str:
        return json.dumps(self.linhas, ensure_ascii=False)


class Confirmador:
    """`confirmar` roteirizado: guarda os pedidos e responde com `resposta(pedido)`."""

    def __init__(self):
        self.pedidos = []
        self.resposta = lambda p: Decisao(p.id, True)

    def __call__(self, pedido):
        self.pedidos.append(pedido)
        return self.resposta(pedido)


def _sha(caminho: Path) -> str:
    return hashlib.sha256(caminho.read_bytes()).hexdigest()


def _contar_fatos(caminho_banco: Path) -> int:
    con = sqlite3.connect(str(caminho_banco))
    try:
        return con.execute("SELECT COUNT(*) FROM fatos").fetchone()[0]
    finally:
        con.close()


class Base(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.caminhos = Caminhos.de(Path(self._dir.name))
        self.caminhos.garantir()
        self.con, self.trava = banco.abrir(self.caminhos.banco)
        self.addCleanup(self.con.close)
        self.memoria = Memoria(self.con, self.trava, agora=lambda: AGORA)
        self.memoria.criar_esquema()
        self.sempre = ArmazemSempre(self.con, self.trava)
        self.sempre.criar_esquema()
        self.auditoria = AuditoriaFalsa()
        self.confirmar = Confirmador()
        self.portao = Portao(auditoria=self.auditoria, sempre=self.sempre,
                             parado=threading.Event(), confirmar=self.confirmar)
        self.ferramentas = memoria_ft.criar(self.memoria, self.con, self.trava, self.caminhos)
        for f in self.ferramentas:
            self.portao.registrar(f)

    def rodar(self, nome, args):
        return self.portao.rodar(nome, args, tarefa_id="t1")

    def recusar_tudo(self):
        self.confirmar.resposta = lambda p: Decisao(p.id, False)

    def fala(self, texto, quando="2026-10-14 09:30:00", quem="voce"):
        return self.memoria.registrar_fala(quem, texto, quando)


class TestFerramentas(Base):
    def test_sao_cinco_com_os_riscos_da_tabela(self):
        self.assertEqual(
            [(f.nome, f.risco.value) for f in self.ferramentas],
            [("buscar_memoria", "V"), ("lembrar_fato", "A"), ("corrigir_fato", "A"),
             ("exportar_memoria", "A"), ("esquecer", "R")])

    def test_esquemas_e_descricoes(self):
        def conferir(no, caminho):
            self.assertLessEqual(set(no), PALAVRAS_SUPORTADAS, caminho)
            if no["type"] == "object":
                self.assertIs(no["additionalProperties"], False, caminho)
                for nome, filho in no["properties"].items():
                    conferir(filho, f"{caminho}.{nome}")

        for f in self.ferramentas:
            self.assertRegex(f.nome, r"^[a-z_]{3,40}$")
            self.assertGreaterEqual(len(f.descricao), 20, f.nome)
            self.assertEqual(f.esquema["type"], "object")
            conferir(f.esquema, f.nome)
            self.assertTrue(set(f.esquema.get("required", [])) <= set(f.esquema["properties"]))
        por_nome = {f.nome: f for f in self.ferramentas}
        self.assertEqual(por_nome["exportar_memoria"].esquema, VAZIO)
        consulta = por_nome["buscar_memoria"].esquema["properties"]["consulta"]
        self.assertEqual((consulta["type"], consulta["minLength"], consulta["maxLength"]),
                         ("string", 0, 200))
        self.assertEqual(por_nome["buscar_memoria"].esquema["required"], ["consulta"])
        for nome in ("lembrar_fato", "corrigir_fato"):
            esquema = por_nome[nome].esquema
            self.assertEqual(esquema["properties"]["chave"]["minLength"], 1)
            self.assertEqual(esquema["properties"]["chave"]["maxLength"], 80)
            self.assertEqual(esquema["properties"]["valor"]["minLength"], 1)
            self.assertEqual(esquema["properties"]["valor"]["maxLength"], 500)
            self.assertEqual(sorted(esquema["required"]), ["chave", "valor"])
        esq = por_nome["esquecer"].esquema
        self.assertEqual(esq["properties"]["tipo"]["enum"], ["fato", "fala", "periodo", "tudo"])
        self.assertEqual(esq["required"], ["tipo"])
        self.assertEqual(esq["properties"]["id"]["type"], "integer")
        for campo in ("de", "ate"):
            self.assertEqual(esq["properties"][campo]["minLength"], 10)
            self.assertEqual(esq["properties"][campo]["maxLength"], 10)
        self.assertTrue(por_nome["esquecer"].vira_pagina)
        self.assertFalse(por_nome["lembrar_fato"].vira_pagina)


class TestLembrarECorrigir(Base):
    def test_lembrar_pede_confirmacao_com_o_valor(self):
        r = self.rodar("lembrar_fato", {"chave": "cafe", "valor": "Ostradamus"})
        self.assertTrue(r["ok"], r)
        self.assertEqual(self.confirmar.pedidos[0].frase, 'Guardar na memória: cafe = "Ostradamus"')
        self.assertEqual(self.memoria.fato("cafe")["valor"], "Ostradamus")
        self.assertEqual(r["saida"], {"chave": "cafe", "valor": "Ostradamus"})

    def test_lembrar_recusado_nao_grava(self):
        self.recusar_tudo()
        r = self.rodar("lembrar_fato", {"chave": "cafe", "valor": "Ostradamus"})
        self.assertFalse(r["ok"])
        self.assertIsNone(self.memoria.fato("cafe"))

    def test_lembrar_repetido_orienta(self):
        self.memoria.lembrar("cafe", "Ostradamus", "teste")
        r = self.rodar("lembrar_fato", {"chave": "cafe", "valor": "Outro"})
        self.assertFalse(r["ok"])
        self.assertIn('já existe: cafe = "Ostradamus"', r["motivo"])
        self.assertIn("Use corrigir_fato.", r["motivo"])
        self.assertEqual(self.memoria.fato("cafe")["valor"], "Ostradamus")

    def test_sempre_do_lembrar_vale_so_para_a_chave(self):
        self.confirmar.resposta = lambda p: Decisao(p.id, True, sempre=True)
        self.assertTrue(self.rodar("lembrar_fato", {"chave": "a", "valor": "1"})["ok"])
        self.assertEqual(len(self.confirmar.pedidos), 1)
        self.assertTrue(self.confirmar.pedidos[0].permite_sempre)
        self.assertTrue(self.sempre.tem("lembrar_fato", "a"))
        self.confirmar.resposta = lambda p: Decisao(p.id, True)
        self.assertTrue(self.rodar("lembrar_fato", {"chave": "b", "valor": "2"})["ok"])
        self.assertEqual(len(self.confirmar.pedidos), 2)
        self.assertTrue(self.rodar("corrigir_fato", {"chave": "a", "valor": "3"})["ok"])
        self.assertEqual(len(self.confirmar.pedidos), 3)
        self.assertFalse(self.sempre.tem("corrigir_fato", "a"))
        self.assertFalse(self.sempre.tem("lembrar_fato", "b"))

    def test_valor_do_fato_nao_vai_para_o_log(self):
        self.assertTrue(self.rodar("lembrar_fato", {"chave": "cafe", "valor": "Ostradamus"})["ok"])
        self.assertNotIn("Ostradamus", self.auditoria.texto())
        self.assertIn("Guardar na memória: cafe", self.auditoria.texto())

    def test_valor_corrigido_nao_vai_para_o_log(self):
        self.memoria.lembrar("cafe", "Ostradamus", "teste")
        self.assertTrue(self.rodar("corrigir_fato", {"chave": "cafe", "valor": "Bistrô"})["ok"])
        self.assertNotIn("Ostradamus", self.auditoria.texto())
        self.assertNotIn("Bistrô", self.auditoria.texto())
        self.assertIn("Corrigir na memória: cafe", self.auditoria.texto())

    def test_lembrar_repetido_nao_poe_o_valor_no_log(self):
        self.memoria.lembrar("cafe", "Ostradamus", "teste")
        r = self.rodar("lembrar_fato", {"chave": "cafe", "valor": "Outro-valor-novo"})
        self.assertFalse(r["ok"])
        self.assertIn("Ostradamus", r["motivo"])  # o modelo precisa ver o valor atual
        self.assertNotIn("Ostradamus", self.auditoria.texto())
        self.assertNotIn("Outro-valor-novo", self.auditoria.texto())

    def test_lembrar_recusado_nao_poe_o_valor_no_log(self):
        self.recusar_tudo()
        self.assertFalse(self.rodar("lembrar_fato", {"chave": "cafe", "valor": "Ostradamus"})["ok"])
        self.assertNotIn("Ostradamus", self.auditoria.texto())

    def test_corrigir_recusado_nao_poe_o_valor_no_log(self):
        self.memoria.lembrar("cafe", "Ostradamus", "teste")
        self.recusar_tudo()
        self.assertFalse(self.rodar("corrigir_fato", {"chave": "cafe", "valor": "Bistrô"})["ok"])
        self.assertNotIn("Ostradamus", self.auditoria.texto())
        self.assertNotIn("Bistrô", self.auditoria.texto())

    def test_corrigir_chave_ausente_nao_poe_o_valor_no_log(self):
        self.assertFalse(self.rodar("corrigir_fato", {"chave": "cafe", "valor": "Bistrô"})["ok"])
        self.assertNotIn("Bistrô", self.auditoria.texto())

    def test_corrigir_mostra_antes_e_depois(self):
        self.memoria.lembrar("cafe", "Ostradamus", "teste")
        r = self.rodar("corrigir_fato", {"chave": "cafe", "valor": "Bistrô"})
        self.assertTrue(r["ok"], r)
        self.assertEqual(self.confirmar.pedidos[0].frase,
                         'Corrigir na memória: cafe — de "Ostradamus" para "Bistrô"')
        self.assertEqual(self.memoria.fato("cafe")["valor"], "Bistrô")
        self.assertEqual(r["saida"], {"chave": "cafe", "antes": "Ostradamus", "depois": "Bistrô"})

    def test_corrigir_abrevia_so_o_valor_antigo(self):
        antigo, novo = "a" * 300, "b" * 500
        self.memoria.lembrar("cafe", antigo, "teste")
        r = self.rodar("corrigir_fato", {"chave": "cafe", "valor": novo})
        self.assertTrue(r["ok"], r)
        self.assertEqual(self.confirmar.pedidos[0].frase,
                         f'Corrigir na memória: cafe — de "{"a" * 120}…" para "{novo}"')
        self.assertEqual(self.memoria.fato("cafe")["valor"], novo)

    def test_corrigir_valor_antigo_de_120_nao_abrevia(self):
        self.memoria.lembrar("cafe", "a" * 120, "teste")
        self.rodar("corrigir_fato", {"chave": "cafe", "valor": "Bistrô"})
        self.assertEqual(self.confirmar.pedidos[0].frase,
                         f'Corrigir na memória: cafe — de "{"a" * 120}" para "Bistrô"')

    def test_corrigir_no_pior_caso_cabe_inteiro_no_cartao(self):
        chave = "k" * 80
        self.memoria.lembrar(chave, "a" * 500, "teste")
        r = self.rodar("corrigir_fato", {"chave": chave, "valor": "b" * 500})
        self.assertTrue(r["ok"], r)
        self.assertTrue(self.confirmar.pedidos[0].frase.endswith(f'para "{"b" * 500}"'))

    def test_lembrar_nunca_abrevia_o_valor(self):
        chave, valor = "k" * 80, "v" * 500
        r = self.rodar("lembrar_fato", {"chave": chave, "valor": valor})
        self.assertTrue(r["ok"], r)
        self.assertEqual(self.confirmar.pedidos[0].frase, f'Guardar na memória: {chave} = "{valor}"')

    def test_corrigir_chave_ausente(self):
        r = self.rodar("corrigir_fato", {"chave": "cafe", "valor": "Bistrô"})
        self.assertEqual(self.confirmar.pedidos[0].frase,
                         "Corrigir na memória: cafe (não existe hoje)")
        self.assertFalse(r["ok"])
        self.assertIn("não existe: cafe. Use lembrar_fato.", r["motivo"])
        self.assertIsNone(self.memoria.fato("cafe"))

    def test_corrigir_recusado_nao_muda(self):
        self.memoria.lembrar("cafe", "Ostradamus", "teste")
        self.recusar_tudo()
        self.assertFalse(self.rodar("corrigir_fato", {"chave": "cafe", "valor": "Bistrô"})["ok"])
        self.assertEqual(self.memoria.fato("cafe")["valor"], "Ostradamus")


class TestBuscar(Base):
    def test_buscar_cita_a_data_e_o_id(self):
        i = self.fala("Marquei o dentista para sexta", quando="2026-10-14 09:30:00")
        r = self.rodar("buscar_memoria", {"consulta": "dentista"})
        self.assertTrue(r["ok"], r)
        self.assertEqual(self.confirmar.pedidos, [])
        trecho = r["saida"]["trechos"][0]
        self.assertEqual(trecho["quando"], "14/10/2026")
        self.assertEqual(trecho["id"], i)
        self.assertEqual(trecho["quem"], "voce")
        self.assertIn("dentista", trecho["trecho"])
        self.assertEqual(r["saida"]["contagens"], {"fatos": 0, "falas": 1, "resumos": 0})
        self.assertEqual(r["frase"], 'Buscar na memória por "dentista"')

    def test_buscar_sem_consulta_mostra_tudo(self):
        self.memoria.lembrar("cafe", "Ostradamus", "teste")
        self.memoria.lembrar("cidade", "Curitiba", "teste")
        r = self.rodar("buscar_memoria", {"consulta": ""})
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["frase"], "Mostrar tudo o que sei")
        self.assertEqual([f["chave"] for f in r["saida"]["fatos"]], ["cafe", "cidade"])
        self.assertEqual(r["saida"]["trechos"], [])

    def test_buscar_filtra_fatos_sem_acento_nem_maiuscula(self):
        self.memoria.lembrar("café", "Ostradamus", "teste")
        self.memoria.lembrar("cidade", "Curitiba", "teste")
        por_chave = self.rodar("buscar_memoria", {"consulta": "CAFE"})["saida"]["fatos"]
        self.assertEqual([f["chave"] for f in por_chave], ["café"])
        por_valor = self.rodar("buscar_memoria", {"consulta": "curitiba"})["saida"]["fatos"]
        self.assertEqual([f["chave"] for f in por_valor], ["cidade"])
        nenhum = self.rodar("buscar_memoria", {"consulta": "zzzz"})["saida"]
        self.assertEqual((nenhum["fatos"], nenhum["trechos"]), ([], []))

    def test_buscar_qualquer_termo_basta(self):
        self.memoria.lembrar("cafe", "Ostradamus", "teste")
        self.memoria.lembrar("cidade", "Curitiba", "teste")
        saida = self.rodar("buscar_memoria", {"consulta": "curitiba padaria"})["saida"]
        self.assertEqual([f["chave"] for f in saida["fatos"]], ["cidade"])


class TestEsquecer(Base):
    def test_esquecer_sempre_pergunta_e_mostra_o_que_apaga(self):
        self.memoria.lembrar("cafe", "Ostradamus", "teste")
        self.confirmar.resposta = lambda p: Decisao(p.id, True, sempre=True)
        r = self.rodar("esquecer", {"tipo": "fato", "chave": "cafe"})
        self.assertTrue(r["ok"], r)
        pedido = self.confirmar.pedidos[0]
        self.assertEqual(pedido.frase, 'APAGAR da memória, sem volta: o fato cafe = "Ostradamus"')
        self.assertIs(pedido.permite_sempre, False)
        self.assertEqual(pedido.risco, Risco.VERMELHO)
        self.assertEqual(self.sempre.listar(), [])
        self.memoria.lembrar("cafe", "Ostradamus", "teste")
        self.rodar("esquecer", {"tipo": "fato", "chave": "cafe"})
        self.assertEqual(len(self.confirmar.pedidos), 2)

    def test_esquecer_aprovado_some_da_busca(self):
        self.fala("lembra que meu café favorito é Ostradamus")
        self.assertTrue(self.rodar("lembrar_fato", {"chave": "cafe", "valor": "Ostradamus"})["ok"])
        antes = json.dumps(self.rodar("buscar_memoria", {"consulta": "ostradamus"})["saida"],
                           ensure_ascii=False)
        self.assertIn("Ostradamus", antes)
        r = self.rodar("esquecer", {"tipo": "fato", "chave": "cafe"})
        self.assertTrue(r["ok"], r)
        self.assertTrue(self.confirmar.pedidos[-1].frase.endswith("e 1 falas que citam esse valor"))
        for consulta in ("cafe", "ostradamus"):
            saida = self.rodar("buscar_memoria", {"consulta": consulta})["saida"]
            self.assertNotIn("ostradamus", json.dumps(saida, ensure_ascii=False).lower())
        self.assertIsNone(self.memoria.fato("cafe"))

    def test_esquecer_recusado_continua_la(self):
        self.memoria.lembrar("cafe", "Ostradamus", "teste")
        self.fala("meu café é Ostradamus")
        self.recusar_tudo()
        r = self.rodar("esquecer", {"tipo": "fato", "chave": "cafe"})
        self.assertFalse(r["ok"])
        self.assertEqual(self.memoria.fato("cafe")["valor"], "Ostradamus")
        self.assertEqual(self.memoria.contagens(), {"fatos": 1, "falas": 1, "resumos": 0})

    def test_esquecer_fato_sem_falas_nao_cita_falas(self):
        self.memoria.lembrar("cafe", "Ostradamus", "teste")
        self.rodar("esquecer", {"tipo": "fato", "chave": "cafe"})
        self.assertEqual(self.confirmar.pedidos[0].frase,
                         'APAGAR da memória, sem volta: o fato cafe = "Ostradamus"')

    def test_esquecer_abrevia_o_valor_guardado(self):
        self.memoria.lembrar("cafe", "c" * 300, "teste")
        r = self.rodar("esquecer", {"tipo": "fato", "chave": "cafe"})
        self.assertTrue(r["ok"], r)
        self.assertEqual(self.confirmar.pedidos[0].frase,
                         f'APAGAR da memória, sem volta: o fato cafe = "{"c" * 120}…"')

    def test_esquecer_fato_cita_os_resumos(self):
        self.memoria.lembrar("cafe", "Ostradamus", "teste")
        self.fala("fui ao Ostradamus")
        self.memoria.gravar_resumo(1, 2, "ele gosta do Ostradamus")
        self.memoria.gravar_resumo(1, 2, "OSTRADAMUS de novo")
        self.memoria.gravar_resumo(1, 2, "falamos do tempo")
        r = self.rodar("esquecer", {"tipo": "fato", "chave": "cafe"})
        self.assertTrue(r["ok"], r)
        self.assertEqual(self.confirmar.pedidos[0].frase,
                         'APAGAR da memória, sem volta: o fato cafe = "Ostradamus" '
                         'e 1 falas que citam esse valor e 2 resumos')
        self.assertIn("Apagar da memória (fato): 1 fatos, 1 falas, 2 resumos", self.auditoria.texto())
        self.assertEqual(r["saida"], {"fatos": 1, "falas": 1, "resumos": 2})
        self.assertEqual(self.memoria.contagens()["resumos"], 1)

    def test_esquecer_fato_com_resumo_e_sem_fala(self):
        self.memoria.lembrar("cafe", "Ostradamus", "teste")
        self.memoria.gravar_resumo(1, 2, "ele gosta do Ostradamus")
        self.rodar("esquecer", {"tipo": "fato", "chave": "cafe"})
        self.assertEqual(self.confirmar.pedidos[0].frase,
                         'APAGAR da memória, sem volta: o fato cafe = "Ostradamus" e 1 resumos')

    def test_esquecer_fala_mostra_data_e_texto(self):
        i = self.fala("Marquei o dentista para sexta", quando="2026-10-14 09:30:00")
        r = self.rodar("esquecer", {"tipo": "fala", "id": i})
        self.assertTrue(r["ok"], r)
        self.assertEqual(self.confirmar.pedidos[0].frase,
                         'APAGAR da memória, sem volta: a fala de 14/10/2026: '
                         '"Marquei o dentista para sexta"')
        self.assertEqual(self.memoria.contagens()["falas"], 0)

    def test_esquecer_fala_corta_o_texto_em_120(self):
        i = self.fala("x" * 300)
        self.rodar("esquecer", {"tipo": "fala", "id": i})
        self.assertIn('"' + "x" * 120 + '"', self.confirmar.pedidos[0].frase)
        self.assertNotIn("x" * 121, self.confirmar.pedidos[0].frase)

    def test_esquecer_tudo_conta(self):
        self.memoria.lembrar("cafe", "Ostradamus", "teste")
        self.memoria.lembrar("cidade", "Curitiba", "teste")
        for t in ("a", "b", "c"):
            self.fala(f"fala {t}")
        r = self.rodar("esquecer", {"tipo": "tudo"})
        self.assertTrue(r["ok"], r)
        self.assertEqual(self.confirmar.pedidos[0].frase,
                         "APAGAR TODA a memória, sem volta: 2 fatos, 3 falas e 0 resumos")
        self.assertEqual(r["saida"], {"fatos": 2, "falas": 3, "resumos": 0})
        self.assertEqual(self.memoria.contagens(), {"fatos": 0, "falas": 0, "resumos": 0})

    def test_esquecer_periodo_mostra_as_primeiras(self):
        for dia, texto in ((1, "t1"), (2, "t2"), (3, "t3"), (4, "t4")):
            self.fala(texto, quando=f"2026-10-0{dia} 10:00:00")
        self.fala("fora", quando="2026-12-01 10:00:00")
        self.memoria.gravar_resumo(1, 4, "resumo")  # criado em AGORA, 2026-11-20
        r = self.rodar("esquecer", {"tipo": "periodo", "de": "2026-10-01", "ate": "2026-11-30"})
        self.assertTrue(r["ok"], r)
        self.assertEqual(
            self.confirmar.pedidos[0].frase,
            'APAGAR da memória, sem volta: 4 falas e 1 resumos entre 01/10/2026 e 30/11/2026. '
            'As primeiras: "t1"; "t2"; "t3"')
        self.assertEqual(r["saida"], {"fatos": 0, "falas": 4, "resumos": 1})
        self.assertEqual(self.memoria.contagens(), {"fatos": 0, "falas": 1, "resumos": 0})

    def test_esquecer_periodo_invertido_e_argumento_invalido(self):
        self.fala("t1")
        r = self.rodar("esquecer", {"tipo": "periodo", "de": "2026-11-30", "ate": "2026-10-01"})
        self.assertFalse(r["ok"])
        self.assertTrue(r["motivo"].startswith("argumentos inválidos"), r["motivo"])
        self.assertEqual(self.confirmar.pedidos, [])

    def test_esquecer_nao_poe_texto_da_fala_no_log(self):
        i = self.fala("isto é texto-unico-777 para sumir")
        r = self.rodar("esquecer", {"tipo": "fala", "id": i})
        self.assertTrue(r["ok"], r)
        self.assertNotIn("texto-unico-777", self.auditoria.texto())
        self.assertIn("Apagar da memória (fala): 0 fatos, 1 falas, 0 resumos", self.auditoria.texto())

    def test_esquecer_devolve_so_contagens(self):
        self.memoria.lembrar("cafe", "Ostradamus", "teste")
        r = self.rodar("esquecer", {"tipo": "fato", "chave": "cafe"})
        self.assertEqual(r["saida"], {"fatos": 1, "falas": 0, "resumos": 0})

    def test_esquecer_pede_pagina_nova(self):
        self.memoria.lembrar("cafe", "Ostradamus", "teste")
        r = self.rodar("esquecer", {"tipo": "fato", "chave": "cafe"})
        self.assertIs(r["virar_pagina"], True)

    def test_esquecer_sem_alvo_e_argumento_invalido(self):
        self.memoria.lembrar("cafe", "Ostradamus", "teste")
        r = self.rodar("esquecer", {"tipo": "fato"})
        self.assertFalse(r["ok"])
        self.assertTrue(r["motivo"].startswith("argumentos inválidos"), r["motivo"])
        self.assertEqual(self.confirmar.pedidos, [])
        self.assertEqual(self.memoria.contagens()["fatos"], 1)

    def test_esquecer_nada_a_apagar(self):
        casos = [
            {"tipo": "fato", "chave": "nao-existe"},
            {"tipo": "fala", "id": 999},
            {"tipo": "periodo", "de": "2020-01-01", "ate": "2020-01-31"},
            {"tipo": "tudo"},
        ]
        for args in casos:
            with self.subTest(args=args):
                r = self.rodar("esquecer", args)
                self.assertFalse(r["ok"])
                self.assertTrue(r["motivo"].startswith("argumentos inválidos"), r["motivo"])
        self.assertEqual(self.confirmar.pedidos, [])


class TestExportarECopia(Base):
    def _preparar_arquivos(self):
        self.caminhos.config.write_text('{"modo": "x"}', encoding="utf-8")
        self.caminhos.auditoria.write_text('{"fase": "intencao"}\n', encoding="utf-8")

    def test_exportar_grava_e_copia(self):
        self._preparar_arquivos()
        self.memoria.lembrar("cafe", "Ostradamus", "teste")
        self.memoria.lembrar("cidade", "Curitiba", "teste")
        self.fala("uma fala")
        r = self.rodar("exportar_memoria", {})
        self.assertTrue(r["ok"], r)
        self.assertEqual(self.confirmar.pedidos[0].frase,
                         "Exportar a memória para dados/exportacoes e copiar o banco, a configuração "
                         "e o log de auditoria para copias/, dentro do projeto")
        exportacoes = list(self.caminhos.exportacoes.glob("memoria-*.json"))
        self.assertEqual(len(exportacoes), 1)
        self.assertEqual(r["saida"]["exportacao"], exportacoes[0].name)
        conteudo = json.loads(exportacoes[0].read_text(encoding="utf-8"))
        self.assertEqual(len(conteudo["fatos"]), 2)
        pasta = self.caminhos.copias / r["saida"]["copia"]
        self.assertTrue((pasta / "jarvis.db").is_file())
        self.assertEqual(_contar_fatos(pasta / "jarvis.db"), 2)
        self.assertRegex(r["saida"]["copia"], r"^\d{4}-\d{2}-\d{2}_\d{6}$")
        self.assertEqual(r["saida"]["contagens"], {"fatos": 2, "falas": 1, "resumos": 0})

    def test_exportar_e_amarelo_sem_sempre(self):
        self.confirmar.resposta = lambda p: Decisao(p.id, True, sempre=True)
        self.assertTrue(self.rodar("exportar_memoria", {})["ok"])
        self.assertIs(self.confirmar.pedidos[0].permite_sempre, False)
        self.assertEqual(self.sempre.listar(), [])
        self.rodar("exportar_memoria", {})
        self.assertEqual(len(self.confirmar.pedidos), 2)              # a segunda exportação pergunta de novo

    def test_exportar_recusado_nao_grava(self):
        self.recusar_tudo()
        self.assertFalse(self.rodar("exportar_memoria", {})["ok"])
        self.assertEqual(list(self.caminhos.exportacoes.iterdir()), [])
        self.assertEqual(list(self.caminhos.copias.iterdir()), [])

    def test_copia_copia_os_tres_arquivos(self):
        self._preparar_arquivos()
        self.memoria.lembrar("cafe", "Ostradamus", "teste")
        r = copiar_dados(self.con, self.trava, self.caminhos, agora=lambda: AGORA)
        pasta = Path(r["pasta"])
        self.assertEqual(pasta, self.caminhos.copias / "2026-11-20_100000")
        self.assertIs(r["conferido"], True)
        self.assertEqual(sorted(r["arquivos"]), ["auditoria.jsonl", "config.json", "jarvis.db"])
        self.assertEqual((pasta / "config.json").read_bytes(), self.caminhos.config.read_bytes())
        self.assertEqual((pasta / "auditoria.jsonl").read_bytes(),
                         self.caminhos.auditoria.read_bytes())

    def test_copia_so_leva_o_que_existe(self):
        r = copiar_dados(self.con, self.trava, self.caminhos, agora=lambda: AGORA)
        self.assertEqual(r["arquivos"], ["jarvis.db"])
        self.assertEqual([p.name for p in Path(r["pasta"]).iterdir()], ["jarvis.db"])

    def test_copia_nao_inclui_copias_nem_perfil(self):
        self._preparar_arquivos()
        perfil = self.caminhos.perfil_navegador
        perfil.mkdir(parents=True)
        (perfil / "Cookies").write_text("segredo", encoding="utf-8")
        self.caminhos.exportacoes.joinpath("memoria-antiga.json").write_text("{}", encoding="utf-8")
        copiar_dados(self.con, self.trava, self.caminhos,
                     agora=lambda: datetime(2026, 11, 19, 8, 0, 0))
        r = copiar_dados(self.con, self.trava, self.caminhos, agora=lambda: AGORA)
        self.assertEqual({p.name for p in Path(r["pasta"]).iterdir()},
                         {"jarvis.db", "config.json", "auditoria.jsonl"})
        self.assertEqual(len(list(self.caminhos.copias.iterdir())), 2)

    def test_copia_com_carimbo_repetido_falha(self):
        self.memoria.lembrar("cafe", "Ostradamus", "teste")
        primeira = copiar_dados(self.con, self.trava, self.caminhos, agora=lambda: AGORA)
        pasta = Path(primeira["pasta"])
        antes = (_sha(pasta / "jarvis.db"), sorted(p.name for p in pasta.iterdir()))
        self.memoria.lembrar("cidade", "Curitiba", "teste")
        with self.assertRaises(FileExistsError):
            copiar_dados(self.con, self.trava, self.caminhos, agora=lambda: AGORA)
        self.assertEqual((_sha(pasta / "jarvis.db"), sorted(p.name for p in pasta.iterdir())), antes)
        self.assertEqual(_contar_fatos(pasta / "jarvis.db"), 1)

    def test_copia_que_nao_confere_levanta_e_nao_deixa_pasta(self):
        memoria = self.memoria
        memoria.lembrar("cafe", "Ostradamus", "teste")

        class ConCorrompe:
            """Faz a cópia do banco sair com um fato a menos."""

            def __init__(self, real):
                self._real = real

            def execute(self, *a, **k):
                return self._real.execute(*a, **k)

            def backup(self, destino):
                self._real.backup(destino)
                destino.execute("DELETE FROM fatos")
                destino.commit()

        with self.assertRaises(GravacaoNaoConferida):
            copiar_dados(ConCorrompe(self.con), self.trava, self.caminhos, agora=lambda: AGORA)
        self.assertEqual(list(self.caminhos.copias.iterdir()), [])
        self.assertEqual(memoria.contagens()["fatos"], 1)


class TestSemRastros(unittest.TestCase):
    def test_codigo_novo_nao_usa_o_que_o_pacote_proibe(self):
        raiz = Path(__file__).resolve().parent.parent / "jarvis"
        for arquivo in (raiz / "copia.py", raiz / "ferramentas" / "memoria_ft.py"):
            texto = arquivo.read_text(encoding="utf-8")
            for proibido in ("subprocess", "shell=True", "os.system", "os.popen", "eval(", "exec("):
                self.assertNotIn(proibido, texto, f"{arquivo.name}: {proibido}")


if __name__ == "__main__":
    unittest.main()
