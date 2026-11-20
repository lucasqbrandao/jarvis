"""Testes das ações: abrir app, organizar janelas e energia.

Nenhum teste aqui chama o lançador de verdade nem o shutdown.exe de verdade: o lançador e
o executor de comando são de mentira e só anotam o que receberam.
"""
from __future__ import annotations

import inspect
import os
import re
import tempfile
import threading
import unittest
import uuid
from dataclasses import replace
from pathlib import Path
from unittest import mock

from jarvis import banco
from jarvis.ambiente import ambiente_limpo, ambiente_minimo
from jarvis.esquema import PALAVRAS_SUPORTADAS, conferir_esquema
from jarvis.ferramentas import apps, energia, organizar
from jarvis.ferramentas.apps import AppInvalido, AppLiberado, EXECUTAVEIS_PROIBIDOS, validar_app
from jarvis.ferramentas.energia import EstadoEnergia
from jarvis.ferramentas.organizar import calcular
from jarvis.ferramentas.win32 import Janela, Monitor, Win
from jarvis.portao import ArmazemSempre, Decisao, Portao
from jarvis.tipos import Risco
from tests.win_falso import WinFalso

M1 = Monitor(1, 0, 0, 1920, 1040, True)
M2 = Monitor(2, 1920, 0, 2560, 1400, False)
PASTA_SISTEMA = Path(r"C:\Windows\System32")
SHUTDOWN = str(PASTA_SISTEMA / "shutdown.exe")
MENSAGEM_ENERGIA = "Jarvis: pedido confirmado na janela do Jarvis"


def jan(id=1, titulo="Janela", app="x.exe", caminho_exe="", pid=1, minimizada=False, monitor=1,
        x=100, y=100, largura=800, altura=600) -> Janela:
    return Janela(id=id, titulo=titulo, app=app, caminho_exe=caminho_exe, pid=pid, minimizada=minimizada,
                  monitor=monitor, x=x, y=y, largura=largura, altura=altura)


def achar(ferramentas, nome):
    return next(f for f in ferramentas if f.nome == nome)


class Executor:
    """Executor de comando de mentira: anota a lista de argumentos e devolve o código combinado."""

    def __init__(self, codigos=None, ao_rodar=None):
        self.chamadas: list[list[str]] = []
        self.codigos = codigos or {}          # sufixo de ação ("/a", "/r", "/s") -> código
        self.ao_rodar = ao_rodar

    def __call__(self, args: list[str]) -> int:
        self.chamadas.append(list(args))
        if self.ao_rodar is not None:
            self.ao_rodar(args)
        return self.codigos.get(args[1], 0)


class Relogio:
    def __init__(self, t: float = 100.0):
        self.t = t

    def __call__(self) -> float:
        return self.t


class AuditoriaMemoria:
    def __init__(self):
        self.linhas: list[dict] = []

    def registrar(self, evento: dict) -> None:
        self.linhas.append(dict(evento))


class ComPortao(unittest.TestCase):
    """Monta um Portao de verdade, com banco temporário e um confirmador roteirizado."""

    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.con, self.trava = banco.abrir(Path(self._dir.name) / "jarvis.db")
        self.addCleanup(self.con.close)
        self.sempre = ArmazemSempre(self.con, self.trava)
        self.sempre.criar_esquema()
        self.parado = threading.Event()
        self.pedidos = []
        self.aprovar = True

    def _confirmar(self, pedido):
        self.pedidos.append(pedido)
        return Decisao(pedido.id, self.aprovar)

    def portao(self, simulacao: bool = False) -> Portao:
        return Portao(auditoria=AuditoriaMemoria(), sempre=self.sempre, parado=self.parado,
                      confirmar=self._confirmar, simulacao=simulacao)


# ----------------------------------------------------------------------------- abrir_app

class WinQueSurge(WinFalso):
    """Depois de `na_consulta` chamadas a janelas(), uma janela nova aparece, como se o programa abrisse."""

    def __init__(self, nova: Janela | None, na_consulta: int, **kw):
        super().__init__(**kw)
        self.nova = nova
        self.na_consulta = na_consulta
        self.consultas = 0

    def janelas(self):
        self.consultas += 1
        if self.nova is not None and self.consultas >= self.na_consulta and self.nova not in self.lista:
            self.lista.append(self.nova)
        return super().janelas()


class TestAbrirApp(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.pasta = Path(self._dir.name)
        self.parado = threading.Event()
        self.lancados: list[Path] = []
        self.pausas: list[float] = []

    def exe(self, nome="bloco.exe", sub=None) -> Path:
        pasta = self.pasta / sub if sub else self.pasta
        pasta.mkdir(parents=True, exist_ok=True)
        p = pasta / nome
        p.write_bytes(b"MZ")
        return p

    def lancar(self, pid=77):
        def f(caminho: Path) -> int:
            self.lancados.append(caminho)
            return pid
        return f

    def ferramenta(self, win, apps_liberados=None, pid=77, esperar_s=1.0):
        if apps_liberados is None:
            exe = self.exe()
            apps_liberados = {"bloco": AppLiberado("bloco", "Bloco", exe.resolve())}
        return achar(apps.criar(apps_liberados, win, self.parado, lancar=self.lancar(pid),
                                esperar_s=esperar_s, dormir=self.pausas.append), "abrir_app")

    # --- validar_app

    def test_validar_app(self):
        exe = self.exe()
        ok = validar_app("bloco", "Bloco", str(exe))
        self.assertEqual(ok, AppLiberado("bloco", "Bloco", exe.resolve()))
        self.assertIsInstance(ok.caminho, Path)

        recusados = {
            "caminho relativo": ("bloco", "Bloco", "bloco.exe"),
            "unidade sem barra": ("bloco", "Bloco", "C:bloco.exe"),
            "arquivo que não existe": ("bloco", "Bloco", str(self.pasta / "nao_existe.exe")),
            "caminho de rede": ("bloco", "Bloco", r"\\servidor\pasta\bloco.exe"),
            "caminho de dispositivo": ("bloco", "Bloco", r"\\?\C:\bloco.exe"),
            "chave com espaço e maiúscula": ("Bloco de Notas", "Bloco", str(exe)),
            "chave vazia": ("", "Bloco", str(exe)),
            "chave com 31 caracteres": ("a" * 31, "Bloco", str(exe)),
            "nome vazio": ("bloco", "", str(exe)),
            "nome com 41 caracteres": ("bloco", "n" * 41, str(exe)),
            "nome com caractere de controle": ("bloco", "Blo\nco", str(exe)),
            "caminho que não é texto": ("bloco", "Bloco", exe),
        }
        for rotulo, (chave, nome, caminho) in recusados.items():
            with self.subTest(rotulo):
                with self.assertRaises(AppInvalido):
                    validar_app(chave, nome, caminho)

        for ext in (".bat", ".cmd", ".ps1", ".lnk", ".com", ".msi", ".vbs"):
            with self.subTest(ext):
                with self.assertRaises(AppInvalido):
                    validar_app("x", "X", str(self.exe("x" + ext)))

        faltando = {"cmd.exe", "powershell.exe", "pwsh.exe", "wscript.exe", "cscript.exe", "mshta.exe",
                    "rundll32.exe", "regsvr32.exe", "msiexec.exe", "wsl.exe", "bash.exe", "sh.exe",
                    "conhost.exe", "wt.exe", "python.exe", "pythonw.exe", "py.exe", "node.exe",
                    "explorer.exe"} - EXECUTAVEIS_PROIBIDOS
        self.assertEqual(faltando, set())
        self.assertTrue(all(n == n.lower() for n in EXECUTAVEIS_PROIBIDOS))
        for nome in sorted(EXECUTAVEIS_PROIBIDOS):
            with self.subTest(nome):
                with self.assertRaises(AppInvalido):
                    validar_app("x", "X", str(self.exe(nome.upper(), sub="caixa_alta")))
                with self.assertRaises(AppInvalido):
                    validar_app("x", "X", str(self.exe(nome, sub="caixa_baixa")))

        with self.assertRaises(AppInvalido):
            validar_app("x", "X", str(self.exe("x.exe", sub=".ssh")))

    def test_validar_app_dentro_de_pasta_proibida(self):
        proibida = self.pasta / "liberada"
        dentro = self.exe("copia.exe", sub="liberada")
        mais_fundo = self.exe("copia.exe", sub="liberada/a/b")
        fora = self.exe("legitimo.exe", sub="liberada2")       # mesmo prefixo de texto, outra pasta
        for caminho in (dentro, mais_fundo):
            with self.subTest(caminho=caminho):
                with self.assertRaises(AppInvalido):
                    validar_app("x", "X", str(caminho), proibidas=[proibida])
        self.assertEqual(validar_app("x", "X", str(fora), proibidas=[proibida]).caminho, fora.resolve())
        # sem a lista de proibidas o mesmo executável passa
        self.assertEqual(validar_app("x", "X", str(dentro)).caminho, dentro.resolve())

    # --- frase, alvo, lista

    def test_app_fora_da_lista(self):
        liberados = {
            "bloco": AppLiberado("bloco", "Bloco", Path(r"C:\tmp\bloco.exe")),
            "calc": AppLiberado("calc", "Calc", Path(r"C:\tmp\calc.exe")),
        }
        f = self.ferramenta(WinFalso(), liberados)
        with self.assertRaises(ValueError) as c:
            f.frase({"app": "x"})
        self.assertEqual(str(c.exception), "app não está na lista: x. Liberados: bloco, calc")
        with self.assertRaises(ValueError):
            f.executar({"app": "x"})
        self.assertEqual(self.lancados, [])

        vazio = self.ferramenta(WinFalso(), {})
        with self.assertRaises(ValueError) as c:
            vazio.frase({"app": "x"})
        self.assertEqual(str(c.exception), "nenhum app foi liberado ainda")

    def test_abrir_frase_e_alvo(self):
        liberados = {"bloco": AppLiberado("bloco", "Bloco", Path(r"C:\tmp\bloco.exe"))}
        f = self.ferramenta(WinFalso(), liberados)
        self.assertEqual(f.frase({"app": "bloco"}), 'Abrir o app "Bloco" (C:\\tmp\\bloco.exe) e trazê-lo para a frente')
        self.assertEqual(f.alvo({"app": "bloco"}), "bloco")
        self.assertEqual(f.risco, Risco.AMARELO)

    # --- executar

    def test_abrir_lanca_espera_a_janela_e_relata_o_foco_de_verdade(self):
        exe = self.exe()
        outra = jan(id=5, titulo="Outra", app="outra.exe", pid=5)
        nova = jan(id=9, titulo="Sem título - Bloco", app="bloco.exe", caminho_exe=str(exe), pid=77)
        win = WinQueSurge(nova, 2, janelas=[outra], foco=outra)
        win.nega_foco = True
        f = self.ferramenta(win, {"bloco": AppLiberado("bloco", "Bloco", exe.resolve())})
        saida = f.executar({"app": "bloco"})
        self.assertEqual(saida, {
            "abriu": True, "ja_estava_aberto": False, "janela": "Sem título - Bloco",
            "foco_conseguido": False, "em_foco_agora": {"titulo": "Outra", "app": "outra.exe"},
        })
        self.assertEqual(self.lancados, [exe.resolve()])
        self.assertIn(("trazer_para_frente", 9), win.chamadas)

    def test_abrir_com_foco_conseguido(self):
        exe = self.exe()
        nova = jan(id=9, titulo="Bloco", app="bloco.exe", caminho_exe=str(exe), pid=77)
        win = WinQueSurge(nova, 2, janelas=[jan(id=5, titulo="Outra", app="outra.exe", pid=5)])
        f = self.ferramenta(win, {"bloco": AppLiberado("bloco", "Bloco", exe.resolve())})
        saida = f.executar({"app": "bloco"})
        self.assertTrue(saida["foco_conseguido"])
        self.assertEqual(saida["em_foco_agora"], {"titulo": "Bloco", "app": "bloco.exe"})

    def test_abrir_espera_a_janela_de_0_25_em_0_25(self):
        exe = self.exe()
        nova = jan(id=9, titulo="Bloco", app="bloco.exe", caminho_exe=str(exe), pid=77)
        win = WinQueSurge(nova, 4)
        f = self.ferramenta(win, {"bloco": AppLiberado("bloco", "Bloco", exe.resolve())}, esperar_s=5.0)
        saida = f.executar({"app": "bloco"})
        self.assertEqual(saida["janela"], "Bloco")
        self.assertEqual(self.pausas, [0.25, 0.25, 0.3])    # duas esperas pela janela, uma pelo foco

    def test_abrir_quando_ja_esta_aberto_nao_lanca_de_novo(self):
        exe = self.exe("Bloco.EXE")
        aberta = jan(id=3, titulo="Notas", app="bloco.exe", caminho_exe=str(exe).upper(), pid=40)
        win = WinFalso(janelas=[aberta])
        f = self.ferramenta(win, {"bloco": AppLiberado("bloco", "Bloco", exe.resolve())})
        saida = f.executar({"app": "bloco"})
        self.assertEqual(self.lancados, [])
        self.assertTrue(saida["ja_estava_aberto"])
        self.assertEqual(saida["janela"], "Notas")
        self.assertTrue(saida["foco_conseguido"])
        self.assertIn(("trazer_para_frente", 3), win.chamadas)

    def test_abrir_sem_janela_no_prazo(self):
        outra = jan(id=5, titulo="Outra", app="outra.exe", pid=5)
        win = WinQueSurge(None, 1, janelas=[outra], foco=outra)
        f = self.ferramenta(win, esperar_s=1.0)
        saida = f.executar({"app": "bloco"})
        self.assertEqual(saida, {
            "abriu": True, "ja_estava_aberto": False, "janela": None, "foco_conseguido": False,
            "em_foco_agora": {"titulo": "Outra", "app": "outra.exe"},
        })
        self.assertEqual(len(self.lancados), 1)
        self.assertEqual(win.consultas, 1 + 4)               # a conferência inicial e 4 tentativas de 0,25 s
        self.assertEqual(self.pausas, [0.25] * 3)
        self.assertFalse([c for c in win.chamadas if c[0] == "trazer_para_frente"])

    def test_abrir_parado_nao_lanca(self):
        win = WinFalso()
        f = self.ferramenta(win)
        self.parado.set()
        with self.assertRaises(RuntimeError) as c:
            f.executar({"app": "bloco"})
        self.assertEqual(str(c.exception), "parado pela pessoa")
        self.assertEqual(self.lancados, [])

    def test_abrir_parado_depois_de_lancar_nao_traz_para_a_frente(self):
        exe = self.exe()
        nova = jan(id=9, titulo="Bloco", app="bloco.exe", caminho_exe=str(exe), pid=77)
        win = WinQueSurge(nova, 2)

        def lancar_e_parar(caminho):
            self.lancados.append(caminho)
            self.parado.set()
            return 77

        f = achar(apps.criar({"bloco": AppLiberado("bloco", "Bloco", exe.resolve())}, win, self.parado,
                             lancar=lancar_e_parar, esperar_s=1.0, dormir=self.pausas.append), "abrir_app")
        with self.assertRaises(RuntimeError) as c:
            f.executar({"app": "bloco"})
        self.assertEqual(str(c.exception), "parado pela pessoa")
        self.assertFalse([c for c in win.chamadas if c[0] == "trazer_para_frente"])

    def test_lancador_real_e_seguro(self):
        for modulo in (apps, energia):
            texto = Path(modulo.__file__).read_text(encoding="utf-8")
            with self.subTest(modulo=modulo.__name__):
                self.assertIn("shell=False", texto)
                self.assertNotIn("shell=True", texto)

    def test_esquemas_e_descricoes(self):
        win = WinFalso()
        parado = threading.Event()
        liberados = {"bloco": AppLiberado("bloco", "Bloco", Path(r"C:\tmp\bloco.exe"))}
        ferramentas = [
            *apps.criar(liberados, win, parado, lancar=self.lancar(), dormir=self.pausas.append),
            *organizar.criar(win, parado),
            *energia.criar(win, EstadoEnergia(PASTA_SISTEMA, parado, executar_comando=Executor())),
        ]
        self.assertEqual([f.nome for f in ferramentas], ["abrir_app", "organizar_janelas", "energia"])
        self.assertEqual([f.risco for f in ferramentas], [Risco.AMARELO, Risco.AMARELO, Risco.VERMELHO])

        def palavras(no):
            achadas = set(no)
            for filho in no.get("properties", {}).values():
                achadas |= palavras(filho)
            if isinstance(no.get("items"), dict):
                achadas |= palavras(no["items"])
            return achadas

        for f in ferramentas:
            with self.subTest(f.nome):
                self.assertRegex(f.nome, r"^[a-z_]{3,40}$")
                self.assertEqual(f.esquema["type"], "object")
                self.assertIs(f.esquema["additionalProperties"], False)
                self.assertLessEqual(palavras(f.esquema), PALAVRAS_SUPORTADAS)
                conferir_esquema(f.esquema)
                self.assertGreaterEqual(len(f.descricao), 20)
                self.assertEqual(f.esquema["required"], {
                    "abrir_app": ["app"], "organizar_janelas": ["arranjo", "janelas"], "energia": ["acao"],
                }[f.nome])
        abrir, org, ene = ferramentas
        self.assertEqual(abrir.esquema["properties"]["app"]["minLength"], 1)
        self.assertEqual(abrir.esquema["properties"]["app"]["maxLength"], 30)
        props = org.esquema["properties"]
        self.assertEqual(props["arranjo"]["enum"], ["lado_a_lado", "uma_por_monitor", "maximizar"])
        self.assertEqual((props["janelas"]["minItems"], props["janelas"]["maxItems"]), (1, 4))
        self.assertEqual(props["janelas"]["items"]["type"], "integer")
        self.assertEqual((props["monitor"]["minimum"], props["monitor"]["maximum"]), (1, 8))
        self.assertEqual(ene.esquema["properties"]["acao"]["enum"], ["reiniciar", "desligar"])


# ----------------------------------------------------------------------------- organizar_janelas

class WinDeslocado(WinFalso):
    """`mover` sempre erra por `delta` pontos em cada número, como as bordas invisíveis do Windows."""

    def __init__(self, delta, **kw):
        super().__init__(**kw)
        self.delta = delta

    def mover(self, id, x, y, largura, altura):
        d = self.delta
        super().mover(id, x + d, y + d, largura + d, altura + d)


class WinQuePara(WinFalso):
    """Liga `parado` depois do primeiro `mover`."""

    def __init__(self, parado, **kw):
        super().__init__(**kw)
        self._parado = parado

    def mover(self, id, x, y, largura, altura):
        super().mover(id, x, y, largura, altura)
        self._parado.set()


class TestOrganizar(unittest.TestCase):
    def setUp(self):
        self.parado = threading.Event()

    def ferramenta(self, win):
        return achar(organizar.criar(win, self.parado), "organizar_janelas")

    def duas(self, **kw):
        return WinFalso(janelas=[
            jan(id=1, titulo="Relatório", app="winword.exe", x=300, y=200, largura=700, altura=500),
            jan(id=2, titulo="Planilha", app="excel.exe", x=400, y=300, largura=700, altura=500),
        ], **kw)

    def test_calcular_lado_a_lado(self):
        self.assertEqual(calcular("lado_a_lado", [M1, M2], 2, None), [(0, 0, 960, 1040), (960, 0, 960, 1040)])

    def test_calcular_lado_a_lado_no_segundo(self):
        self.assertEqual(calcular("lado_a_lado", [M1, M2], 2, 2), [(1920, 0, 1280, 1400), (3200, 0, 1280, 1400)])

    def test_calcular_uma_por_monitor(self):
        self.assertEqual(calcular("uma_por_monitor", [M1, M2], 2, None), [(0, 0, 1920, 1040), (1920, 0, 2560, 1400)])

    def test_calcular_maximizar(self):
        self.assertEqual(calcular("maximizar", [M1, M2], 1, 2), [(1920, 0, 2560, 1400)])

    def test_calcular_largura_impar_nao_perde_ponto(self):
        impar = Monitor(1, 10, 20, 1001, 700, True)
        e, d = calcular("lado_a_lado", [impar], 2, None)
        self.assertEqual(e, (10, 20, 500, 700))
        self.assertEqual(d, (510, 20, 501, 700))

    def test_calcular_nunca_sai_da_area_de_trabalho(self):
        for arranjo, quantas, monitor in (("lado_a_lado", 2, None), ("lado_a_lado", 2, 2),
                                          ("uma_por_monitor", 2, None), ("maximizar", 1, 1),
                                          ("maximizar", 1, 2)):
            for x, y, l, a in calcular(arranjo, [M1, M2], quantas, monitor):
                with self.subTest(arranjo=arranjo, monitor=monitor, retangulo=(x, y, l, a)):
                    self.assertTrue(any(m.x <= x and m.y <= y and x + l <= m.x + m.largura
                                        and y + a <= m.y + m.altura for m in (M1, M2)))

    def test_calcular_erros(self):
        casos = {
            "lado a lado com 1": ("lado_a_lado", [M1, M2], 1, None),
            "lado a lado com 3": ("lado_a_lado", [M1, M2], 3, None),
            "uma por monitor com 3 e 2 monitores": ("uma_por_monitor", [M1, M2], 3, None),
            "maximizar com 2": ("maximizar", [M1, M2], 2, None),
            "monitor 3 de 2": ("maximizar", [M1, M2], 1, 3),
            "monitor 3 de 2 lado a lado": ("lado_a_lado", [M1, M2], 2, 3),
            "arranjo desconhecido": ("x", [M1, M2], 1, None),
            "nenhum monitor": ("maximizar", [], 1, None),
            "nenhuma janela": ("maximizar", [M1], 0, None),
        }
        for rotulo, args in casos.items():
            with self.subTest(rotulo):
                with self.assertRaises(ValueError):
                    calcular(*args)

    def test_organizar_frase_usa_os_titulos_de_agora(self):
        win = self.duas(monitores=[M1, M2])
        f = self.ferramenta(win)
        args = {"arranjo": "lado_a_lado", "janelas": [1, 2]}
        self.assertEqual(
            f.frase(args),
            'Organizar janelas (lado a lado no monitor 1): "Relatório" (winword.exe), "Planilha" (excel.exe)')
        self.assertEqual(
            f.frase({"arranjo": "uma_por_monitor", "janelas": [2, 1]}),
            'Organizar janelas (uma por monitor): "Planilha" (excel.exe), "Relatório" (winword.exe)')
        self.assertEqual(
            f.frase({"arranjo": "maximizar", "janelas": [1], "monitor": 1}),
            'Organizar janelas (tela cheia no monitor 1): "Relatório" (winword.exe)')
        # a frase lê os títulos na hora de perguntar, não os de quando a ferramenta foi criada
        win.lista[0] = replace(win.lista[0], titulo="Relatório final")
        self.assertIn('"Relatório final" (winword.exe)', f.frase(args))

    def test_organizar_frase_limpa_e_corta_o_titulo(self):
        win = WinFalso(janelas=[jan(id=1, titulo="ab\ncd" + "z" * 100, app="x.exe")])
        frase = self.ferramenta(win).frase({"arranjo": "maximizar", "janelas": [1]})
        self.assertNotIn("\n", frase)
        self.assertIn('"ab cd' + "z" * 55 + '"', frase)

    def test_organizar_alvo(self):
        win = WinFalso(janelas=[jan(id=1, titulo="A", app="winword.exe"), jan(id=2, titulo="B", app="EXCEL.EXE")])
        f = self.ferramenta(win)
        self.assertEqual(f.alvo({"arranjo": "lado_a_lado", "janelas": [1, 2]}), "lado_a_lado|0|excel.exe,winword.exe")
        self.assertEqual(f.alvo({"arranjo": "maximizar", "janelas": [2], "monitor": 1}), "maximizar|1|excel.exe")

    def test_organizar_alvo_sem_nome_de_app_nao_vira_sempre(self):
        win = WinFalso(janelas=[jan(id=1, titulo="A", app="")])
        with self.assertRaises(ValueError):
            self.ferramenta(win).alvo({"arranjo": "maximizar", "janelas": [1]})

    def test_organizar_janela_que_nao_existe(self):
        f = self.ferramenta(self.duas())
        with self.assertRaises(ValueError) as c:
            f.frase({"arranjo": "lado_a_lado", "janelas": [1, 999]})
        self.assertIn("janela não encontrada: 999", str(c.exception))
        with self.assertRaises(ValueError):
            f.executar({"arranjo": "lado_a_lado", "janelas": [1, 999]})

    def test_organizar_recusa_arranjo_impossivel_e_janela_repetida(self):
        f = self.ferramenta(self.duas())
        for args in ({"arranjo": "lado_a_lado", "janelas": [1]},
                     {"arranjo": "maximizar", "janelas": [1, 2]},
                     {"arranjo": "maximizar", "janelas": [1], "monitor": 2},
                     {"arranjo": "lado_a_lado", "janelas": [1, 1]}):
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    f.frase(args)

    def test_organizar_restaura_move_e_confere(self):
        win = self.duas()
        saida = self.ferramenta(win).executar({"arranjo": "lado_a_lado", "janelas": [1, 2]})
        self.assertEqual(win.chamadas, [
            ("restaurar", 1), ("mover", 1, 0, 0, 960, 1040),
            ("restaurar", 2), ("mover", 2, 960, 0, 960, 1040),
        ])
        self.assertEqual(saida["janelas"][0], {
            "titulo": "Relatório", "pedido": [0, 0, 960, 1040], "ficou": [0, 0, 960, 1040], "conferido": True})
        self.assertEqual(saida["janelas"][1]["pedido"], [960, 0, 960, 1040])
        self.assertTrue(all(j["conferido"] for j in saida["janelas"]))
        self.assertFalse(saida["interrompido"])

    def test_organizar_maximizar_usa_o_retangulo_nao_o_estado_maximizada(self):
        win = self.duas(monitores=[M1, M2])
        self.ferramenta(win).executar({"arranjo": "maximizar", "janelas": [1], "monitor": 2})
        self.assertEqual(win.chamadas, [("restaurar", 1), ("mover", 1, 1920, 0, 2560, 1400)])

    def test_organizar_relata_a_que_nao_se_moveu(self):
        win = self.duas()
        win.imoveis.add(1)
        saida = self.ferramenta(win).executar({"arranjo": "lado_a_lado", "janelas": [1, 2]})
        self.assertFalse(saida["janelas"][0]["conferido"])
        self.assertEqual(saida["janelas"][0]["ficou"], [300, 200, 700, 500])
        self.assertTrue(saida["janelas"][1]["conferido"])

    def test_organizar_tolerancia(self):
        for delta, esperado in ((16, True), (17, False)):
            with self.subTest(delta=delta):
                win = WinDeslocado(delta, janelas=[jan(id=1, titulo="A", app="a.exe")])
                saida = self.ferramenta(win).executar({"arranjo": "maximizar", "janelas": [1]})
                self.assertEqual(saida["janelas"][0]["conferido"], esperado)
                self.assertEqual(saida["janelas"][0]["ficou"], [delta, delta, 1920 + delta, 1040 + delta])

    def test_organizar_parado_no_meio(self):
        win = WinQuePara(self.parado, janelas=[
            jan(id=1, titulo="Relatório", app="winword.exe"), jan(id=2, titulo="Planilha", app="excel.exe")])
        saida = self.ferramenta(win).executar({"arranjo": "lado_a_lado", "janelas": [1, 2]})
        self.assertEqual([c for c in win.chamadas if c[0] == "mover"], [("mover", 1, 0, 0, 960, 1040)])
        self.assertNotIn(("restaurar", 2), win.chamadas)
        self.assertEqual([j["titulo"] for j in saida["janelas"]], ["Relatório"])
        self.assertTrue(saida["interrompido"])
        self.assertEqual(saida["nao_movidas"], ["Planilha"])

    def test_organizar_parado_antes_nao_mexe_em_nada(self):
        win = self.duas()
        self.parado.set()
        saida = self.ferramenta(win).executar({"arranjo": "lado_a_lado", "janelas": [1, 2]})
        self.assertEqual(win.chamadas, [])
        self.assertEqual(saida["janelas"], [])
        self.assertTrue(saida["interrompido"])

    def test_organizar_janela_que_sumiu_na_leitura_nao_derruba(self):
        class WinSemRetangulo(WinFalso):
            def retangulo(self, id):
                raise OSError("sumiu")

        win = WinSemRetangulo(janelas=[jan(id=1, titulo="A", app="a.exe")])
        saida = self.ferramenta(win).executar({"arranjo": "maximizar", "janelas": [1]})
        self.assertEqual(saida["janelas"][0]["ficou"], None)
        self.assertFalse(saida["janelas"][0]["conferido"])

    def test_organizar_e_amarela_com_alvo(self):
        self.assertEqual(self.ferramenta(self.duas()).risco, Risco.AMARELO)


# ----------------------------------------------------------------------------- energia

class TestEnergia(ComPortao):
    def estado(self, executor=None, relogio=None):
        self.executor = executor or Executor()
        self.relogio = relogio or Relogio()
        return EstadoEnergia(PASTA_SISTEMA, self.parado, executar_comando=self.executor, relogio=self.relogio)

    def ferramenta(self, estado, win=None):
        return achar(energia.criar(win or WinFalso(), estado), "energia")

    def test_energia_comando_exato(self):
        for acao, chave in (("reiniciar", "/r"), ("desligar", "/s")):
            with self.subTest(acao):
                estado = self.estado()
                self.ferramenta(estado).executar({"acao": acao})
                self.assertEqual(self.executor.chamadas, [[SHUTDOWN, chave, "/t", "60", "/c", MENSAGEM_ENERGIA]])

    def test_energia_frase_lista_os_programas(self):
        win = WinFalso(janelas=[jan(id=1, app="excel.exe"), jan(id=2, app="winword.exe"), jan(id=3, app="excel.exe")])
        f = self.ferramenta(self.estado(), win)
        frase = f.frase({"acao": "reiniciar"})
        self.assertTrue(frase.startswith("REINICIAR o computador em 60 segundos."))
        self.assertIn("O Windows vai fechar estes programas, e trabalho não salvo se perde:", frase)
        self.assertTrue(frase.endswith("se perde: excel.exe, winword.exe"))
        self.assertIn("60 segundos", frase)
        self.assertTrue(f.frase({"acao": "desligar"}).startswith("DESLIGAR "))
        self.assertEqual(f.risco, Risco.VERMELHO)
        self.assertIsNone(f.alvo)

    def test_energia_frase_com_muitos_programas_cabe_no_cartao(self):
        # o portão recusa frase acima de 800: a lista é limitada a 15 nomes e diz quantos ficaram de fora
        janelas = [jan(id=i, app=f"programa-numero-{i:03d}.exe") for i in range(1, 61)] + [jan(id=99, app="")]
        frase = self.ferramenta(self.estado(), WinFalso(janelas=janelas)).frase({"acao": "desligar"})
        self.assertLessEqual(len(frase), 800)
        self.assertIn("se perde: programa-numero-001.exe, ", frase)
        self.assertIn("programa-numero-015.exe", frase)
        self.assertNotIn("programa-numero-016.exe", frase)
        self.assertTrue(frase.endswith(", mais 45 programas, outros programas não identificados"), frase[-80:])

    def test_energia_frase_um_programa_a_mais_no_singular(self):
        janelas = [jan(id=i, app=f"p{i:02d}.exe") for i in range(1, 17)]
        frase = self.ferramenta(self.estado(), WinFalso(janelas=janelas)).frase({"acao": "reiniciar"})
        self.assertTrue(frase.endswith("p15.exe, mais 1 programa"), frase[-40:])

    def test_energia_frase_abrevia_nome_comprido(self):
        janelas = [jan(id=i, app=chr(96 + i) * 200 + ".exe") for i in range(1, 16)]
        frase = self.ferramenta(self.estado(), WinFalso(janelas=janelas)).frase({"acao": "reiniciar"})
        self.assertLessEqual(len(frase), 800)
        self.assertIn("a" * 28 + "…, ", frase)
        self.assertNotIn("a" * 29, frase)

    def test_energia_frase_sem_janela_aberta(self):
        f = self.ferramenta(self.estado(), WinFalso())
        self.assertTrue(f.frase({"acao": "desligar"}).endswith("nenhum programa com janela aberta"))

    def test_energia_frase_com_janela_de_programa_nao_identificado(self):
        f = self.ferramenta(self.estado(), WinFalso(janelas=[jan(id=1, app="")]))
        frase = f.frase({"acao": "reiniciar"})
        self.assertNotIn("nenhum programa com janela aberta", frase)
        self.assertIn("não identificados", frase)

    def test_energia_agenda_e_cancela(self):
        estado = self.estado()
        saida = self.ferramenta(estado).executar({"acao": "reiniciar"})
        self.assertEqual(saida, {"agendado": True, "segundos": 60, "como_cancelar": "aperte Parar na janela do Jarvis"})
        self.assertEqual(estado.segundos_restantes(), 60)
        self.relogio.t += 25
        restantes = estado.segundos_restantes()
        self.assertTrue(1 <= restantes <= 60)
        self.assertEqual(restantes, 35)
        self.executor.chamadas.clear()
        self.assertTrue(estado.cancelar())
        self.assertEqual(self.executor.chamadas, [[SHUTDOWN, "/a"]])
        self.assertIsNone(estado.agendado_ate)
        self.assertIsNone(estado.segundos_restantes())

    def test_segundos_restantes_depois_do_prazo(self):
        estado = self.estado()
        estado.agendar("desligar")
        self.relogio.t += 61
        self.assertIsNone(estado.segundos_restantes())

    def test_cancelar_sem_nada_agendado(self):
        estado = self.estado()
        self.assertFalse(estado.cancelar())
        self.assertEqual(self.executor.chamadas, [])

    def test_cancelar_que_falha_devolve_false(self):
        estado = self.estado(Executor(codigos={"/a": 1}))
        estado.agendar("reiniciar")
        antes = estado.agendado_ate
        self.assertFalse(estado.cancelar())
        self.assertEqual(estado.agendado_ate, antes)
        self.assertIsNotNone(estado.agendado_ate)

    def test_energia_comando_que_falha(self):
        estado = self.estado(Executor(codigos={"/r": 5}))
        with self.assertRaises(RuntimeError) as c:
            self.ferramenta(estado).executar({"acao": "reiniciar"})
        self.assertIn("5", str(c.exception))
        self.assertEqual(str(c.exception), "o Windows recusou o agendamento (código 5)")
        self.assertIsNone(estado.agendado_ate)
        self.assertIsNone(estado.segundos_restantes())

    def test_energia_executor_que_levanta_tenta_cancelar_e_nada_fica_agendado(self):
        def explode(args):
            self.chamadas.append(list(args))
            if args[1] != "/a":
                raise TimeoutError("demorou")
            return 0

        self.chamadas = []
        estado = EstadoEnergia(PASTA_SISTEMA, self.parado, executar_comando=explode, relogio=Relogio())
        with self.assertRaises(RuntimeError):
            estado.agendar("reiniciar")
        self.assertEqual([c[1] for c in self.chamadas], ["/r", "/a"])
        self.assertIsNone(estado.agendado_ate)

    def test_agendar_com_parado_nao_roda(self):
        estado = self.estado()
        self.parado.set()
        with self.assertRaises(RuntimeError) as c:
            estado.agendar("reiniciar")
        self.assertEqual(str(c.exception), "parado pela pessoa")
        self.assertEqual(self.executor.chamadas, [])
        self.assertIsNone(estado.agendado_ate)

    def test_agendar_acao_desconhecida(self):
        estado = self.estado()
        with self.assertRaises(ValueError):
            estado.agendar("hibernar")
        self.assertEqual(self.executor.chamadas, [])

    def test_parada_durante_o_agendamento_cancela(self):
        executor = Executor(ao_rodar=lambda args: self.parado.set() if args[1] == "/r" else None)
        estado = self.estado(executor)
        with self.assertRaises(RuntimeError) as c:
            estado.agendar("reiniciar")
        self.assertEqual(str(c.exception), "parado pela pessoa")
        self.assertEqual([x[1] for x in executor.chamadas], ["/r", "/a"])
        self.assertEqual(executor.chamadas[1], [SHUTDOWN, "/a"])
        self.assertIsNone(estado.agendado_ate)

    def test_parada_durante_o_agendamento_com_cancelamento_que_falha_nao_esconde(self):
        executor = Executor(codigos={"/a": 1}, ao_rodar=lambda args: self.parado.set() if args[1] == "/r" else None)
        estado = self.estado(executor)
        with self.assertRaises(RuntimeError) as c:
            estado.agendar("reiniciar")
        self.assertIn("parado pela pessoa", str(c.exception))
        self.assertIn("1", str(c.exception))
        self.assertIsNotNone(estado.agendado_ate)       # algo pode continuar agendado: o estado não finge o contrário

    def test_agendar_e_cancelar_usam_a_mesma_trava(self):
        entrou = threading.Event()
        solto = threading.Event()
        resultados = []

        def devagar(args):
            if args[1] == "/r":
                entrou.set()
                solto.wait(5)
            return 0

        estado = self.estado(Executor(ao_rodar=devagar))
        t = threading.Thread(target=lambda: estado.agendar("reiniciar"))
        t.start()
        self.assertTrue(entrou.wait(5))
        c = threading.Thread(target=lambda: resultados.append(estado.cancelar()))
        c.start()
        c.join(0.3)
        self.assertTrue(c.is_alive())                    # o cancelar espera o agendar terminar
        solto.set()
        t.join(5)
        c.join(5)
        self.assertEqual(resultados, [True])
        self.assertEqual([x[1] for x in self.executor.chamadas], ["/r", "/a"])

    def test_energia_recusada_nao_roda_comando(self):
        estado = self.estado()
        portao = self.portao()
        portao.registrar(self.ferramenta(estado))
        self.aprovar = False
        r = portao.rodar("energia", {"acao": "reiniciar"}, tarefa_id="t1")
        self.assertFalse(r["ok"])
        self.assertEqual(self.executor.chamadas, [])
        self.assertIsNone(estado.agendado_ate)

    def test_energia_sempre_pergunta_sem_opcao_sempre(self):
        estado = self.estado()
        portao = self.portao()
        portao.registrar(self.ferramenta(estado))
        r = portao.rodar("energia", {"acao": "reiniciar"}, tarefa_id="t1")
        self.assertTrue(r["ok"], r)
        self.assertEqual(len(self.pedidos), 1)
        self.assertFalse(self.pedidos[0].permite_sempre)
        self.assertIn("REINICIAR", self.pedidos[0].frase)
        self.assertEqual(self.pedidos[0].risco, Risco.VERMELHO)
        self.assertEqual(r["saida"]["segundos"], 60)
        self.assertEqual(len(self.executor.chamadas), 1)
        # de novo: continua perguntando
        portao.rodar("energia", {"acao": "reiniciar"}, tarefa_id="t1")
        self.assertEqual(len(self.pedidos), 2)

    def test_energia_em_simulacao_nao_roda_comando(self):
        estado = self.estado()
        portao = self.portao(simulacao=True)
        portao.registrar(self.ferramenta(estado))
        r = portao.rodar("energia", {"acao": "desligar"}, tarefa_id="t1")
        self.assertTrue(r["ok"])
        self.assertTrue(r["simulado"])
        self.assertEqual(self.executor.chamadas, [])
        self.assertIsNone(estado.agendado_ate)

    def test_energia_e_as_outras_registram_no_portao(self):
        portao = self.portao()
        win = WinFalso()
        liberados = {"bloco": AppLiberado("bloco", "Bloco", Path(r"C:\tmp\bloco.exe"))}
        for f in (*apps.criar(liberados, win, self.parado, lancar=lambda c: 1, dormir=lambda s: None),
                  *organizar.criar(win, self.parado), *energia.criar(win, self.estado())):
            portao.registrar(f)
        self.assertEqual(sorted(d["name"] for d in portao.descricoes_api()),
                         ["abrir_app", "energia", "organizar_janelas"])


# ----------------------------------------------------------------------------- ambiente

class TestAmbiente(unittest.TestCase):
    def test_ambiente_limpo_tira_segredos(self):
        falsos = {
            "ANTHROPIC_API_KEY": "x", "GH_TOKEN": "x", "MINHA_SENHA": "x", "client_secret": "x",
            "DB_PASSWORD": "x", "PGPASSWD": "x", "AWS_CREDENTIALS": "x", "HTTP_AUTH": "x",
            "PATH": r"C:\um;C:\dois", "TEMA": "escuro",
        }
        with mock.patch.dict(os.environ, falsos):
            limpo = ambiente_limpo()
        self.assertEqual(limpo["PATH"], r"C:\um;C:\dois")
        self.assertEqual(limpo["TEMA"], "escuro")
        for nome in ("ANTHROPIC_API_KEY", "GH_TOKEN", "MINHA_SENHA", "client_secret", "DB_PASSWORD",
                     "PGPASSWD", "AWS_CREDENTIALS", "HTTP_AUTH"):
            self.assertNotIn(nome, limpo)
        self.assertFalse([k for k in limpo if re.search(r"(?i)(key|token|secret|senha|password|passwd|credential|anthropic|auth)", k)])

    def test_ambiente_limpo_e_uma_copia(self):
        limpo = ambiente_limpo()
        limpo["COISA_DO_TESTE"] = "x"
        self.assertNotIn("COISA_DO_TESTE", os.environ)

    def test_ambiente_minimo(self):
        env = ambiente_minimo(PASTA_SISTEMA)
        self.assertEqual(set(env), {"SystemRoot", "windir", "PATH"})
        self.assertEqual(env["PATH"], str(PASTA_SISTEMA))
        self.assertEqual(env["SystemRoot"], str(PASTA_SISTEMA.parent))
        self.assertEqual(env["windir"], str(PASTA_SISTEMA.parent))


# ----------------------------------------------------------------------------- Win real

class TestWinReal(unittest.TestCase):
    """Só o que não mexe em janela nenhuma: assinaturas e um identificador que não existe."""

    @classmethod
    def setUpClass(cls):
        cls.win = Win()

    def test_assinaturas(self):
        self.assertEqual(list(inspect.signature(Win.mover).parameters), ["self", "id", "x", "y", "largura", "altura"])
        self.assertEqual(list(inspect.signature(Win.restaurar).parameters), ["self", "id"])
        self.assertEqual(list(inspect.signature(Win.trazer_para_frente).parameters), ["self", "id"])

    def test_identificador_invalido_nao_mexe_em_nada(self):
        with self.assertRaises(OSError):
            self.win.mover(0, 0, 0, 100, 100)
        self.win.restaurar(0)
        self.win.trazer_para_frente(0)


@unittest.skipUnless(os.environ.get("JARVIS_TESTES_SISTEMA") == "1", "teste de sistema")
class TestSistema(unittest.TestCase):
    def test_mover_uma_janela_propria(self):
        import tkinter

        win = Win()
        win.declarar_dpi()
        titulo = f"Jarvis teste de janela própria {uuid.uuid4().hex}"
        raiz = tkinter.Tk()
        try:
            raiz.title(titulo)
            raiz.geometry("300x200+200+200")
            raiz.update()
            minha = next(j for j in win.janelas() if j.titulo == titulo)
            principal = next(m for m in win.monitores() if m.principal)
            pedido = calcular("lado_a_lado", [principal], 2, None)[0]
            win.mover(minha.id, *pedido)
            raiz.update()
            ficou = win.retangulo(minha.id)
            for pedido_n, ficou_n in zip(pedido, ficou):
                self.assertLessEqual(abs(pedido_n - ficou_n), 16)
        finally:
            raiz.destroy()


if __name__ == "__main__":
    unittest.main()
