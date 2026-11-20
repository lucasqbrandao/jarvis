"""Registro da v1: a tabela do desenho, a montagem das ferramentas e as regras do pacote."""
import dataclasses
import os
import re
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import jarvis.ferramentas as ferramentas_pacote
from jarvis.auditoria import Auditoria
from jarvis.banco import abrir
from jarvis.caminhos import RAIZ, Caminhos
from jarvis.config import Config
from jarvis.esquema import conferir_esquema
from jarvis.ferramentas import TABELA_V1, RegistroDivergente, conferir_registro, montar
from jarvis.ferramentas.energia import EstadoEnergia
from jarvis.mascara import mascarar
from jarvis.memoria import Memoria
from jarvis.portao import ArmazemSempre, Decisao, Portao
from jarvis.tipos import Ferramenta, Risco
from tests.win_falso import WinFalso

V, A, R = Risco.VERDE, Risco.AMARELO, Risco.VERMELHO

TABELA_DO_DESENHO = {
    "buscar_memoria": V, "lembrar_fato": A, "corrigir_fato": A, "exportar_memoria": A, "esquecer": R,
    "listar_janelas": V, "uso_do_sistema": V, "janela_em_foco": V, "listar_pasta": V,
    "abrir_app": A, "organizar_janelas": A, "energia": R,
}


def _ferramenta_extra(nome: str = "ferramenta_extra", risco: Risco = Risco.VERDE) -> Ferramenta:
    return Ferramenta(
        nome=nome, risco=risco, descricao="Ferramenta de teste que não deveria existir na v1.",
        esquema={"type": "object", "properties": {}, "additionalProperties": False},
        executar=lambda _a: {}, frase=lambda _a: "Fazer nada")


class BaseMontagem(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.raiz = self.base / "raiz"
        self.perfil = self.base / "perfil"
        for p in (self.raiz, self.perfil):
            p.mkdir()
        self.caminhos = Caminhos.de(self.raiz)
        self.caminhos.garantir()
        self.con, self.trava = abrir(self.caminhos.banco)
        self.addCleanup(self.con.close)
        self.memoria = Memoria(self.con, self.trava, mascarar)
        self.memoria.criar_esquema()
        self.sempre = ArmazemSempre(self.con, self.trava)
        self.sempre.criar_esquema()
        self.parado = threading.Event()
        self.win = WinFalso()
        self.estado_energia = EstadoEnergia(self.win.pasta_sistema(), self.parado,
                                            executar_comando=lambda _args: 0)
        self.portao = self.novo_portao()

    def novo_portao(self) -> Portao:
        return Portao(auditoria=Auditoria(self.caminhos.auditoria), sempre=self.sempre, parado=self.parado,
                      confirmar=lambda p: Decisao(p.id, False))

    def montar(self, config: Config | None = None, portao: Portao | None = None) -> list[str]:
        return montar(portao or self.portao, memoria=self.memoria, con=self.con, trava=self.trava,
                      caminhos=self.caminhos, config=config or Config(), win=self.win, parado=self.parado,
                      estado_energia=self.estado_energia, perfil=self.perfil)

    def pasta_com_exe(self, nome: str) -> tuple[Path, Path]:
        pasta = self.base / nome
        pasta.mkdir()
        exe = pasta / "programa.exe"
        exe.write_bytes(b"MZ")
        return pasta, exe


class TestRegistro(BaseMontagem):
    def test_registro_confere_com_a_tabela(self):
        avisos = self.montar()
        feitas = self.portao.ferramentas()
        self.assertEqual({f.nome: f.risco for f in feitas}, TABELA_V1)
        self.assertEqual(len(feitas), 12)
        self.assertEqual([f.nome for f in feitas], list(TABELA_V1))
        self.assertEqual(avisos, [])

    def test_tabela_e_a_do_desenho(self):
        self.assertEqual(TABELA_V1, TABELA_DO_DESENHO)
        self.assertEqual(list(TABELA_V1), list(TABELA_DO_DESENHO))

    def test_ferramenta_a_mais_reprova(self):
        self.montar()
        self.portao.registrar(_ferramenta_extra())
        with self.assertRaises(RegistroDivergente) as ctx:
            conferir_registro(self.portao)
        self.assertIn("ferramenta_extra", str(ctx.exception))

    def test_tabela_menor_reprova(self):
        menor = dict(list(TABELA_DO_DESENHO.items())[:-1])           # sem "energia"
        self.assertEqual(len(menor), 11)
        with mock.patch.object(ferramentas_pacote, "TABELA_V1", menor):
            with self.assertRaises(RegistroDivergente) as ctx:
                self.montar()
        self.assertIn("energia", str(ctx.exception))
        # montar não filtra pela tabela: as 12 foram registradas e uma sobrou
        self.assertEqual(len(self.portao.ferramentas()), 12)

    def test_tabela_maior_reprova(self):
        maior = dict(TABELA_DO_DESENHO, ferramenta_fantasma=V)
        with mock.patch.object(ferramentas_pacote, "TABELA_V1", maior):
            with self.assertRaises(RegistroDivergente) as ctx:
                self.montar()
        self.assertIn("ferramenta_fantasma", str(ctx.exception))

    def test_risco_trocado_reprova(self):
        self.montar()
        outro = self.novo_portao()
        for f in self.portao.ferramentas():
            outro.registrar(dataclasses.replace(f, risco=A) if f.nome == "energia" else f)
        with self.assertRaises(RegistroDivergente) as ctx:
            conferir_registro(outro)
        self.assertIn("energia", str(ctx.exception))

    def test_portao_certo_passa_na_conferencia(self):
        self.montar()
        conferir_registro(self.portao)               # não levanta

    def test_vermelhas_nao_tem_sempre(self):
        self.montar()
        vermelhas = [f for f in self.portao.ferramentas() if f.risco == R]
        self.assertEqual(sorted(f.nome for f in vermelhas), ["energia", "esquecer"])
        for f in vermelhas:
            self.assertIsNone(f.alvo, f.nome)

    def test_esquemas_e_descricoes(self):
        self.montar()
        for f in self.portao.ferramentas():
            conferir_esquema(f.esquema)
            self.assertGreaterEqual(len(f.descricao), 20, f.nome)
            self.assertRegex(f.nome, r"^[a-z_]{3,40}$")

    def test_config_ruim_vira_aviso(self):
        cmd = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "cmd.exe"
        config = Config(pastas_liberadas=("C:\\",), apps={"terminal": {"nome": "Terminal", "caminho": str(cmd)}})
        avisos = self.montar(config)
        self.assertEqual(len(avisos), 2, avisos)
        self.assertTrue(avisos[0].startswith("pasta não liberada: C:\\ — "), avisos[0])
        self.assertTrue(avisos[1].startswith("app não liberado: terminal — "), avisos[1])
        self.assertEqual(len(self.portao.ferramentas()), 12)

    def test_app_dentro_da_pasta_liberada_vira_aviso(self):
        pasta, exe = self.pasta_com_exe("livre")
        config = Config(pastas_liberadas=(str(pasta),), apps={"bloco": {"nome": "Bloco", "caminho": str(exe)}})
        avisos = self.montar(config)
        self.assertEqual(len(avisos), 1, avisos)
        self.assertTrue(avisos[0].startswith("app não liberado: bloco — "), avisos[0])
        abrir_app = next(f for f in self.portao.ferramentas() if f.nome == "abrir_app")
        self.assertIn("nenhum", abrir_app.descricao)         # o app ficou de fora
        self.assertEqual(len(self.portao.ferramentas()), 12)

    def test_app_e_pasta_validos_entram_sem_aviso(self):
        pasta = self.base / "livre"
        pasta.mkdir()
        _, exe = self.pasta_com_exe("programas")
        config = Config(pastas_liberadas=(str(pasta),), apps={"bloco": {"nome": "Bloco", "caminho": str(exe)}})
        avisos = self.montar(config)
        self.assertEqual(avisos, [])
        abrir_app = next(f for f in self.portao.ferramentas() if f.nome == "abrir_app")
        self.assertIn("bloco", abrir_app.descricao)

    def test_app_dentro_da_raiz_do_projeto_vira_aviso(self):
        exe = self.raiz / "programa.exe"
        exe.write_bytes(b"MZ")
        config = Config(apps={"bloco": {"nome": "Bloco", "caminho": str(exe)}})
        avisos = self.montar(config)
        self.assertEqual(len(avisos), 1, avisos)
        self.assertTrue(avisos[0].startswith("app não liberado: bloco — "), avisos[0])


def _arquivos_do_pacote():
    return sorted((RAIZ / "jarvis").rglob("*.py"))


def _relativo(p: Path) -> str:
    return p.relative_to(RAIZ).as_posix()


class TestRegrasDoPacote(unittest.TestCase):
    def test_nada_de_terminal_no_pacote(self):
        arquivos = _arquivos_do_pacote()
        self.assertTrue(arquivos)
        so_apps_e_pastas = {"jarvis/ferramentas/apps.py", "jarvis/ferramentas/pastas.py"}
        so_apps = {"jarvis/ferramentas/apps.py"}
        com_subprocess = {"jarvis/ferramentas/apps.py", "jarvis/ferramentas/energia.py", "jarvis/janela.py"}
        import_subprocess = re.compile(r"^\s*(import\s+subprocess\b|from\s+subprocess\s+import\b)", re.M)
        for p in arquivos:
            rel = _relativo(p)
            texto = p.read_text(encoding="utf-8")
            baixo = texto.lower()
            for proibido in ("shell=true", "os.system", "os.popen", "eval(", "exec("):
                self.assertNotIn(proibido, baixo, f"{rel} contém {proibido}")
            for termo in ("powershell", "pwsh"):
                if rel not in so_apps_e_pastas:
                    self.assertNotIn(termo, baixo, f"{rel} contém {termo}")
            for termo in ("cmd.exe", ".bat"):
                if rel not in so_apps:
                    self.assertNotIn(termo, baixo, f"{rel} contém {termo}")
            if rel not in com_subprocess:
                self.assertIsNone(import_subprocess.search(texto), f"{rel} importa subprocess")

    def test_so_o_adaptador_importa_o_pacote(self):
        padrao = re.compile(r"^\s*(import|from)\s+anthropic(\s|\.|$)", re.M)
        achados = [_relativo(p) for p in _arquivos_do_pacote()
                   if padrao.search(p.read_text(encoding="utf-8"))]
        self.assertEqual(achados, ["jarvis/cerebro/anthropic_adaptador.py"])


class TestNenhumaFerramentaPerigosa(BaseMontagem):
    def test_nenhuma_ferramenta_apaga_ou_grava_arquivo_do_usuario(self):
        self.montar()
        for f in self.portao.ferramentas():
            for palavra in ("apagar", "remover", "mover", "gravar", "escrever", "executar"):
                self.assertNotIn(palavra, f.nome)


if __name__ == "__main__":
    unittest.main()
