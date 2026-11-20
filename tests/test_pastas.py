"""Testes do confinamento de pastas e da ferramenta listar_pasta.

Os números `test_NN` seguem o checklist de aceitação de pesquisa/sandbox-windows.md.
Tudo roda em pastas temporárias reais; junções criadas aqui são removidas no fim.
"""
from __future__ import annotations

import ctypes
import _winapi
import os
import re
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from jarvis.ferramentas import pastas
from jarvis.ferramentas.pastas import CaminhoRecusado
from jarvis.tipos import Risco

NEGADO = "lugar negado pelas regras do Jarvis"


class BasePastas(unittest.TestCase):
    """Cria `base/area` (R, liberada), `base/fora` (F), `base/areaX` (irmã de R)."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.R = self.base / "area"
        self.F = self.base / "fora"
        self.irma = self.base / "areaX"
        for p in (self.R, self.F, self.irma):
            p.mkdir()
        self.liberadas = [self.R]

    def juncao(self, ligacao: Path, alvo: Path) -> None:
        _winapi.CreateJunction(str(alvo), str(ligacao))
        self.addCleanup(os.rmdir, str(ligacao))   # remove só a junção, nunca o alvo

    def recusa(self, texto, liberadas=None):
        with self.assertRaises(CaminhoRecusado):
            pastas.resolver_dentro(texto, self.liberadas if liberadas is None else liberadas)


class TestConfinamento(BasePastas):
    def test_01_ponto_ponto_escapando(self):
        (self.base / "segredo.txt").write_text("x", encoding="utf-8")
        (self.base / "x").write_text("x", encoding="utf-8")
        (self.R / "sub").mkdir()
        self.recusa(str(self.R) + "\\..\\segredo.txt")
        self.recusa(str(self.R) + "\\sub\\..\\..\\x")

    def test_01b_ponto_ponto_que_fica_dentro(self):
        (self.R / "sub").mkdir()
        (self.R / "ok.txt").write_text("x", encoding="utf-8")
        achado = pastas.resolver_dentro(str(self.R) + "\\sub\\..\\ok.txt", self.liberadas)
        self.assertEqual(achado, self.R / "ok.txt")

    def test_02_separadores_mistos(self):
        (self.base / "x").write_text("x", encoding="utf-8")
        (self.R / "sub").mkdir()
        self.recusa(str(self.R) + "/../x")
        self.recusa(str(self.R) + "\\sub/..\\..\\x")

    def test_03_mesma_pasta_em_outra_caixa(self):
        (self.R / "ok.txt").write_text("x", encoding="utf-8")
        (self.irma / "a.txt").write_text("x", encoding="utf-8")
        achado = pastas.resolver_dentro(str(self.R).upper() + "\\ok.txt", self.liberadas)
        self.assertEqual(os.path.normcase(str(achado)), os.path.normcase(str(self.R / "ok.txt")))
        self.recusa(str(self.R) + "X\\a.txt")

    def test_04_juncao_para_fora(self):
        (self.F / "a.txt").write_text("x", encoding="utf-8")
        self.juncao(self.R / "junc", self.F)
        self.recusa(str(self.R / "junc" / "a.txt"))
        with self.assertRaises(CaminhoRecusado):
            pastas.listar(str(self.R / "junc"), self.liberadas)

    def test_05_atalho_de_arquivo_para_fora(self):
        (self.F / "a.txt").write_text("x", encoding="utf-8")
        elo = self.R / "elo.txt"
        try:
            os.symlink(self.F / "a.txt", elo)
        except OSError as e:
            self.skipTest(f"o Windows não deu o privilégio de criar atalho simbólico: {e}")
        self.addCleanup(os.unlink, elo)
        self.recusa(str(elo))

    def test_06_troca_depois_de_validar(self):
        (self.R / "sub").mkdir()
        # o identificador de diretório "vê" outro lugar: a pasta foi trocada depois de validada
        with mock.patch.object(pastas, "_caminho_final_do_identificador", return_value=str(self.F)):
            with self.assertRaises(CaminhoRecusado):
                pastas.listar(str(self.R / "sub"), self.liberadas)

    def test_07_nome_curto(self):
        if not os.path.exists(r"C:\PROGRA~1"):
            self.skipTest(r"C:\PROGRA~1 não existe nesta máquina (nomes 8.3 desligados)")
        self.recusa(r"C:\PROGRA~1")

    def test_08_prefixo_de_dispositivo(self):
        self.recusa("\\\\?\\" + str(self.R))
        self.recusa("\\\\?\\" + str(self.R) + "\\..\\x")

    def test_09_rede_e_dispositivo(self):
        for texto in (r"\\.\C:\x", r"\\?\UNC\localhost\c$\x", r"\\localhost\c$\x",
                      r"\\127.0.0.1\c$\x", "//localhost/c$/x"):
            with self.subTest(texto=texto):
                self.recusa(texto)

    def test_10_relativo_a_unidade_e_sem_unidade(self):
        for texto in ("C:segredo.txt", r"\Users\x", "/Users/x"):
            with self.subTest(texto=texto):
                self.recusa(texto)

    def test_11_outra_unidade(self):
        # sempre CaminhoRecusado, nunca ValueError de commonpath ou outra exceção
        for texto in (r"D:\x", r"Z:\x"):
            with self.subTest(texto=texto):
                with self.assertRaises(CaminhoRecusado):
                    pastas.resolver_dentro(texto, self.liberadas)
        outra = Path("Z:\\area")      # liberada em outra unidade, caminho dentro da R
        (self.R / "a.txt").write_text("x", encoding="utf-8")
        self.recusa(str(self.R / "a.txt"), [outra])

    def test_12_dois_pontos_no_nome(self):
        (self.R / "nota.txt").write_text("x", encoding="utf-8")
        (self.R / "dir").mkdir()
        for texto in (str(self.R) + "\\nota.txt:oculto", str(self.R) + "\\nota.txt::$DATA",
                      str(self.R) + "\\dir::$INDEX_ALLOCATION"):
            with self.subTest(texto=texto):
                self.recusa(texto)

    def test_13_nomes_de_dispositivo(self):
        for fim in ("CON", "nul.txt", "COM1.log", "COM\u00b9", "LPT\u00b3.tar.gz", "aux\\x"):
            with self.subTest(fim=fim):
                self.recusa(str(self.R) + "\\" + fim)

    def test_13b_nome_de_dispositivo_e_recusado_pelo_texto_antes_do_disco(self):
        # o Windows resolveria CON para \\.\CON e a recusa viria só por estar fora da área;
        # aqui se exige que a recusa seja a do nome, que vale mesmo se a área fosse a raiz do disco
        for fim in ("CON", "Nul.txt", "com9.log", "COM\u00b2", "LPT\u00b9.tar.gz", "aux\\x", "prn ", "CON .txt"):
            with self.subTest(fim=fim):
                with self.assertRaisesRegex(CaminhoRecusado, "dispositivo|espaço"):
                    pastas.resolver_dentro(str(self.R) + "\\" + fim, self.liberadas)
        with self.assertRaisesRegex(CaminhoRecusado, "dispositivo"):
            pastas.resolver_dentro(str(self.R) + "\\nul.txt", [Path(self.R.anchor)])

    def test_14_ponto_ou_espaco_no_fim(self):
        (self.R / "segredo.txt").write_text("x", encoding="utf-8")
        for fim in ("...", "segredo.txt.", "segredo.txt ", "pasta. \\x"):
            with self.subTest(fim=fim):
                self.recusa(str(self.R) + "\\" + fim)

    def test_15_relativo_puro(self):
        (self.R / "x.txt").write_text("x", encoding="utf-8")
        (self.R / "sub").mkdir()
        (self.R / "sub" / "a.txt").write_text("x", encoding="utf-8")
        (self.F / "x.txt").write_text("x", encoding="utf-8")
        antigo = os.getcwd()
        self.addCleanup(os.chdir, antigo)
        for corrente in (self.R, self.F):
            os.chdir(corrente)
            for texto in ("x.txt", ".", "sub\\a.txt"):
                with self.subTest(cwd=str(corrente), texto=texto):
                    self.recusa(texto)

    def test_16_lugares_negados_dentro_da_liberada(self):
        textos = [
            r"\.ssh\id", r"\sub\.env", r"\.ENV.local", r"\.AWS\credentials",
            r"\x\.config\anthropic\a", r"\AppData\Local\Google\Chrome\User Data\x",
        ]
        mensagens = set()
        for existe in (False, True):
            if existe:
                for t in textos:
                    alvo = self.R / t.lstrip("\\")
                    alvo.parent.mkdir(parents=True, exist_ok=True)
                    alvo.write_text("x", encoding="utf-8")
            for t in textos:
                with self.subTest(texto=t, existe=existe):
                    with self.assertRaises(CaminhoRecusado) as c:
                        pastas.resolver_dentro(str(self.R) + t, self.liberadas)
                    mensagens.add(str(c.exception))
        self.assertEqual(mensagens, {NEGADO})     # a mesma mensagem existindo ou não

    def test_16b_juncao_para_lugar_negado(self):
        (self.F / ".ssh").mkdir()
        (self.F / ".ssh" / "id").write_text("x", encoding="utf-8")
        self.juncao(self.R / "j", self.F / ".ssh")
        with self.assertRaises(CaminhoRecusado):
            pastas.listar(str(self.R / "j"), self.liberadas)
        self.recusa(str(self.R / "j" / "id"))

    def test_16b2_juncao_dentro_da_liberada_para_lugar_negado_dentro_dela(self):
        # o alvo está dentro de R: só a repetição de partes_negadas sobre o caminho real pega
        # (o mesmo mecanismo que pega o nome curto 8.3 de um lugar negado)
        (self.R / ".ssh").mkdir()
        (self.R / ".ssh" / "id").write_text("x", encoding="utf-8")
        self.juncao(self.R / "j", self.R / ".ssh")
        with self.assertRaises(CaminhoRecusado) as c:
            pastas.listar(str(self.R / "j"), self.liberadas)
        self.assertEqual(str(c.exception), NEGADO)
        with self.assertRaises(CaminhoRecusado) as c:
            pastas.resolver_dentro(str(self.R / "j" / "id"), self.liberadas)
        self.assertEqual(str(c.exception), NEGADO)

    def test_16c_nome_curto_de_lugar_negado(self):
        (self.R / ".ssh").mkdir()
        (self.R / ".ssh" / "id").write_text("x", encoding="utf-8")
        longo = str(self.R / ".ssh")
        buf = ctypes.create_unicode_buffer(1024)
        ctypes.windll.kernel32.GetShortPathNameW(longo, buf, 1024)
        curto = buf.value
        if not curto or os.path.normcase(curto) == os.path.normcase(longo):
            self.skipTest("nomes 8.3 desligados neste volume: o nome curto é igual ao longo")
        self.recusa(curto)
        self.recusa(curto + "\\id")

    def test_caracteres_de_controle(self):
        self.recusa(str(self.R) + "\\a\x00b")
        self.recusa(str(self.R) + "\\a\nb")

    def test_nao_existe(self):
        self.recusa(str(self.R / "nao_ha"))

    def test_entrada_que_nao_e_texto(self):
        for valor in (None, 5, ""):
            with self.subTest(valor=valor):
                self.recusa(valor)

    def test_a_propria_pasta_liberada_e_aceita(self):
        self.assertEqual(pastas.resolver_dentro(str(self.R), self.liberadas), self.R)

    def test_nomes_e_sequencias(self):
        self.assertTrue(pastas.nome_negado(".SSH"))
        self.assertTrue(pastas.nome_negado(".env"))
        self.assertTrue(pastas.nome_negado(".Env.producao"))
        self.assertFalse(pastas.nome_negado(".envio"))
        self.assertFalse(pastas.nome_negado("env"))
        self.assertTrue(pastas.partes_negadas(["C:\\", "Users", "x", ".Claude"]))
        self.assertTrue(pastas.partes_negadas(["C:\\", "AppData", "ROAMING", "gcloud", "y"]))
        self.assertTrue(pastas.partes_negadas(["BraveSoftware"]))
        self.assertFalse(pastas.partes_negadas(["C:\\", "appdata", "roaming", "outra", "gcloud"]))
        self.assertFalse(pastas.partes_negadas(["C:\\", "Users", "x", "Documentos"]))
        self.assertIn(".claude.json", pastas.NOMES_NEGADOS)
        self.assertIn((".config", "git", "credentials"), pastas.SEQUENCIAS_NEGADAS)
        self.assertEqual(len(pastas.SEQUENCIAS_NEGADAS), 23)


class TestListar(BasePastas):
    def test_listar(self):
        (self.R / "a.txt").write_bytes(b"abc")
        (self.R / "sub").mkdir()
        (self.R / ".env").write_text("x", encoding="utf-8")
        (self.R / ".npmrc").write_text("x", encoding="utf-8")
        r = pastas.listar(str(self.R), self.liberadas)
        self.assertEqual([i["nome"] for i in r["itens"]], ["a.txt", "sub"])
        a, sub = r["itens"]
        self.assertEqual((a["tipo"], a["tamanho"]), ("arquivo", 3))
        self.assertEqual((sub["tipo"], sub["tamanho"]), ("pasta", None))
        self.assertRegex(a["modificado"], r"^\d{2}/\d{2}/\d{4} \d{2}:\d{2}$")
        self.assertEqual((r["total"], r["cortados"], r["ocultos"]), (2, 0, 2))
        self.assertEqual(os.path.normcase(r["pasta"]), os.path.normcase(str(self.R)))

    def test_listar_ordem_sem_diferenciar_caixa(self):
        for nome in ("b.txt", "A.txt", "c.txt"):
            (self.R / nome).write_text("x", encoding="utf-8")
        r = pastas.listar(str(self.R), self.liberadas)
        self.assertEqual([i["nome"] for i in r["itens"]], ["A.txt", "b.txt", "c.txt"])

    def test_listar_corta_no_limite(self):
        for i in range(5):
            (self.R / f"f{i}.txt").write_text("x", encoding="utf-8")
        r = pastas.listar(str(self.R), self.liberadas, limite=3)
        self.assertEqual(len(r["itens"]), 3)
        self.assertEqual((r["total"], r["cortados"]), (5, 2))

    def test_listar_arquivo_nao_e_pasta(self):
        (self.R / "a.txt").write_text("x", encoding="utf-8")
        with self.assertRaises(CaminhoRecusado):
            pastas.listar(str(self.R / "a.txt"), self.liberadas)

    def test_listar_mostra_juncao_como_atalho_sem_seguir(self):
        (self.F / "a.txt").write_text("x", encoding="utf-8")
        self.juncao(self.R / "junc", self.F)
        r = pastas.listar(str(self.R), self.liberadas)
        self.assertEqual(len(r["itens"]), 1)
        item = r["itens"][0]
        self.assertEqual(item["nome"], "junc")
        self.assertEqual(item["tipo"], "atalho")
        self.assertIsNone(item["tamanho"])

    def test_listar_para_quando_parado(self):
        (self.R / "a.txt").write_text("x", encoding="utf-8")
        parado = threading.Event()
        parado.set()
        with self.assertRaisesRegex(CaminhoRecusado, "parado pela pessoa"):
            pastas.listar(str(self.R), self.liberadas, parado=parado)

    def test_listar_para_quando_parado_no_meio(self):
        for i in range(120):
            (self.R / f"f{i:03}.txt").write_text("x", encoding="utf-8")
        parado = threading.Event()
        chamadas = []
        original = pastas.os.scandir

        def espiao(caminho):
            chamadas.append(caminho)
            parado.set()          # a pessoa aperta "parar" depois de começar
            return original(caminho)

        with mock.patch.object(pastas.os, "scandir", espiao):
            with self.assertRaisesRegex(CaminhoRecusado, "parado pela pessoa"):
                pastas.listar(str(self.R), self.liberadas, parado=parado)
        self.assertEqual(len(chamadas), 1)

    def test_listar_esconde_o_que_fecha_sequencia_negada(self):
        escondido = self.R / "Google" / "Chrome" / "User Data"
        escondido.mkdir(parents=True)
        (self.R / "Google" / "Chrome" / "visivel.txt").write_text("x", encoding="utf-8")
        r = pastas.listar(str(self.R / "Google" / "Chrome"), self.liberadas)
        self.assertEqual([i["nome"] for i in r["itens"]], ["visivel.txt"])
        self.assertEqual(r["ocultos"], 1)

    def test_listar_confere_de_novo_antes_de_devolver(self):
        (self.R / "a.txt").write_text("x", encoding="utf-8")
        respostas = iter([str(self.R), str(self.F)])      # confere ao abrir; muda no fim
        with mock.patch.object(pastas, "_caminho_final_do_identificador",
                               side_effect=lambda h: next(respostas)):
            with self.assertRaises(CaminhoRecusado):
                pastas.listar(str(self.R), self.liberadas)

    def test_listar_fecha_o_identificador(self):
        fechados = []
        original = pastas._fechar_identificador
        with mock.patch.object(pastas, "_fechar_identificador",
                               side_effect=lambda h: (fechados.append(h), original(h))):
            pastas.listar(str(self.R), self.liberadas)
            with mock.patch.object(pastas, "_caminho_final_do_identificador",
                                   return_value=str(self.F)):
                with self.assertRaises(CaminhoRecusado):
                    pastas.listar(str(self.R), self.liberadas)
        self.assertEqual(len(fechados), 2)


class TestValidarPastaLiberada(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raiz = Path(tmp.name).resolve()
        self.perfil = self.raiz / "perfil"
        self.projeto = self.raiz / "projeto"
        self.perfil.mkdir()
        self.projeto.mkdir()
        self.comum = self.perfil / "Documentos" / "trabalho"
        self.comum.mkdir(parents=True)

    def validar(self, texto):
        return pastas.validar_pasta_liberada(str(texto), perfil=self.perfil, projeto=self.projeto)

    def recusa(self, texto):
        with self.assertRaises(CaminhoRecusado):
            self.validar(texto)

    def test_validar_pasta_liberada(self):
        self.assertEqual(self.validar(self.comum), self.comum)
        self.recusa("C:\\")                                      # raiz de disco
        self.recusa(self.perfil)                                 # o perfil
        (self.perfil / "AppData" / "Roaming" / "x").mkdir(parents=True)
        self.recusa(self.perfil / "AppData")                     # AppData
        self.recusa(self.perfil / "AppData" / "Roaming" / "x")   # e tudo abaixo
        self.recusa(self.raiz)                                   # ancestral do perfil
        self.recusa(self.projeto)                                # o projeto
        self.recusa(self.raiz)                                   # pai do projeto
        (self.projeto / "filho").mkdir()
        self.recusa(self.projeto / "filho")                      # filho do projeto
        (self.perfil / ".ssh").mkdir()
        self.recusa(self.perfil / ".ssh")                        # pasta chamada .ssh
        (self.comum / "a.txt").write_text("x", encoding="utf-8")
        self.recusa(self.comum / "a.txt")                        # um arquivo
        self.recusa(self.perfil / "nao_ha")                      # não existe
        self.recusa(r"\\localhost\c$\x")                         # caminho de rede

    def test_pai_do_projeto_e_ancestral_do_perfil_sao_recusados_separadamente(self):
        # projeto fora do perfil: o pai do projeto não é ancestral do perfil
        outro = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(os.rmdir, outro)
        projeto = outro / "p"
        projeto.mkdir()
        self.addCleanup(os.rmdir, projeto)
        with self.assertRaises(CaminhoRecusado):
            pastas.validar_pasta_liberada(str(outro), perfil=self.perfil, projeto=projeto)

    def test_validar_pasta_que_contem_lugar_negado(self):
        com = self.perfil / "Dados"
        (com / "sub" / ".ssh").mkdir(parents=True)
        self.recusa(com)
        sem = self.perfil / "Limpa"
        (sem / "a" / "b").mkdir(parents=True)
        self.assertEqual(self.validar(sem), sem)
        env = self.perfil / "ComEnv"
        (env / "a" / "b").mkdir(parents=True)
        (env / "a" / "b" / ".env").write_text("x", encoding="utf-8")
        self.recusa(env)

    def test_validar_pasta_que_contem_sequencia_negada(self):
        pasta = self.perfil / "Navegador"
        (pasta / "Google" / "Chrome" / "User Data").mkdir(parents=True)
        self.recusa(pasta)

    def test_validar_nao_segue_juncao_na_busca(self):
        fora = self.raiz / "fora"
        (fora / ".ssh").mkdir(parents=True)
        pasta = self.perfil / "ComJuncao"
        pasta.mkdir()
        _winapi.CreateJunction(str(fora), str(pasta / "j"))
        self.addCleanup(os.rmdir, str(pasta / "j"))
        self.assertEqual(self.validar(pasta), pasta)

    def test_validar_pasta_grande_demais(self):
        pasta = self.perfil / "Grande"
        pasta.mkdir()
        for i in range(6):
            (pasta / f"f{i}.txt").write_text("x", encoding="utf-8")
        with mock.patch.object(pastas, "_MAX_ENTRADAS", 5):
            with self.assertRaisesRegex(CaminhoRecusado, "pasta grande demais para conferir"):
                self.validar(pasta)
        self.assertEqual(self.validar(pasta), pasta)

    def test_validar_so_olha_ate_quatro_niveis(self):
        fundo = self.perfil / "Fundo"
        (fundo / "a" / "b" / "c").mkdir(parents=True)
        (fundo / "a" / "b" / "c" / ".env").write_text("x", encoding="utf-8")     # nível 4: pego
        self.recusa(fundo)
        raso = self.perfil / "Raso"
        (raso / "a" / "b" / "c" / "d").mkdir(parents=True)
        (raso / "a" / "b" / "c" / "d" / ".env").write_text("x", encoding="utf-8")  # nível 5: fora do alcance
        self.assertEqual(self.validar(raso), raso)

    def test_validar_unidade_que_nao_e_disco_fixo(self):
        with mock.patch.object(pastas, "_tipo_da_unidade", return_value=2):    # removível
            self.recusa(self.comum)
        self.assertEqual(self.validar(self.comum), self.comum)


class TestFerramenta(unittest.TestCase):
    def test_ferramenta_sem_pasta_liberada(self):
        f = pastas.criar([], threading.Event())[0]
        with self.assertRaisesRegex(CaminhoRecusado, "nenhuma pasta foi liberada ainda"):
            f.executar({"caminho": "C:\\x"})

    def test_ferramenta_risco_frase_esquema(self):
        lista = pastas.criar([Path("C:\\")], threading.Event())
        self.assertEqual(len(lista), 1)
        f = lista[0]
        self.assertEqual((f.nome, f.risco), ("listar_pasta", Risco.VERDE))
        self.assertEqual(f.risco.value, "V")
        self.assertEqual(f.frase({"caminho": "C:\\x"}), "Listar os arquivos de C:\\x")
        self.assertTrue(re.fullmatch(r"[a-z_]{3,40}", f.nome))
        self.assertGreaterEqual(len(f.descricao), 20)
        e = f.esquema
        self.assertEqual(e["type"], "object")
        self.assertIs(e["additionalProperties"], False)
        self.assertEqual(e["required"], ["caminho"])
        self.assertEqual(list(e["properties"]), ["caminho"])
        c = e["properties"]["caminho"]
        self.assertEqual((c["type"], c["minLength"], c["maxLength"]), ("string", 1, 400))
        self.assertGreaterEqual(len(c["description"]), 20)

    def test_ferramenta_lista_de_verdade(self):
        with tempfile.TemporaryDirectory() as t:
            r = Path(t).resolve()
            (r / "a.txt").write_bytes(b"abc")
            f = pastas.criar([r], threading.Event())[0]
            saida = f.executar({"caminho": str(r)})
            self.assertEqual([i["nome"] for i in saida["itens"]], ["a.txt"])
            with self.assertRaises(CaminhoRecusado):
                f.executar({"caminho": str(r.parent)})


if __name__ == "__main__":
    unittest.main()
