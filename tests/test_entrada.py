"""Entrada (Task 16): comandos de `python -m jarvis`, janela própria, cérebro de demonstração e entrega."""
import contextlib
import http.client
import io
import json
import os
import tempfile
import threading
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from jarvis import janela
from jarvis.__main__ import main
from jarvis.caminhos import RAIZ, Caminhos
from jarvis.cerebro.anthropic_adaptador import VERSAO_DO_PACOTE
from jarvis.cerebro.demonstracao import CerebroDemonstracao
from jarvis.cofre import NOME_CHAVE_API, ErroCofre
from jarvis.config import Config
from jarvis.esquema import validar
from jarvis.ferramentas import TABELA_V1
from jarvis.janela import abrir, achar_navegador, comando
from jarvis.mascara import tem_chave
from jarvis.montagem import montar_sessao
from jarvis.tipos import ErroCerebro, Uso
from tests.falso import CerebroFalso, resposta_texto
from tests.win_falso import WinFalso

CHAVE_FALSA = "sk-" + "ant-api03-" + "AbCdEfGhIjKlMnOpQrStUvWx"


class CofreFalso:
    """Cofre de mentira: nada aqui toca o Gerenciador de Credenciais do Windows."""

    def __init__(self, itens: dict | None = None, erro_ao_guardar: Exception | None = None):
        self.itens: dict[str, str] = dict(itens or {})
        self.chamadas: list[tuple] = []
        self.erro_ao_guardar = erro_ao_guardar

    def guardar(self, nome: str, segredo: str) -> None:
        self.chamadas.append(("guardar", nome))
        if self.erro_ao_guardar is not None:
            raise self.erro_ao_guardar
        self.itens[nome] = segredo

    def ler(self, nome: str):
        self.chamadas.append(("ler", nome))
        return self.itens.get(nome)

    def remover(self, nome: str) -> bool:
        self.chamadas.append(("remover", nome))
        return self.itens.pop(nome, None) is not None


class BaseEntrada(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.raiz = self.base / "raiz"
        self.perfil = self.base / "perfil"
        for p in (self.raiz, self.perfil):
            p.mkdir()
        self.cofre = CofreFalso()

    def rodar(self, argv, **kw):
        """Roda `main` com tudo de mentira e devolve (código, o que foi impresso)."""
        kw.setdefault("cofre", self.cofre)
        kw.setdefault("raiz", self.raiz)
        kw.setdefault("perfil", self.perfil)
        kw.setdefault("win", WinFalso())
        saida = io.StringIO()
        with contextlib.redirect_stdout(saida), contextlib.redirect_stderr(saida):
            codigo = main(argv, **kw)
        return codigo, saida.getvalue()


# ----- janela -----

class TestJanela(unittest.TestCase):
    def test_comando_do_navegador(self):
        c = comando(Path(r"C:\x\msedge.exe"), "http://127.0.0.1:5000/#t=abc", Path(r"C:\p\dados\perfil-navegador"))
        self.assertEqual(c, [r"C:\x\msedge.exe", "--app=http://127.0.0.1:5000/#t=abc",
                             r"--user-data-dir=C:\p\dados\perfil-navegador",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions",
                             "--disable-sync", "--new-window"])

    def _programas(self, tmp: Path, *relativos: str) -> dict:
        for rel in relativos:
            alvo = tmp / rel
            alvo.parent.mkdir(parents=True, exist_ok=True)
            alvo.write_bytes(b"")
        return {"ProgramFiles(x86)": str(tmp / "x86"), "ProgramFiles": str(tmp / "pf"),
                "LOCALAPPDATA": str(tmp / "local")}

    def test_achar_navegador_prefere_o_edge_ao_chrome(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            ambiente = self._programas(tmp, r"pf\Google\Chrome\Application\chrome.exe",
                                       r"x86\Microsoft\Edge\Application\msedge.exe")
            with mock.patch.dict(os.environ, ambiente):
                self.assertEqual(achar_navegador(), tmp / "x86" / "Microsoft" / "Edge" / "Application" / "msedge.exe")

    def test_achar_navegador_cai_no_chrome(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            ambiente = self._programas(tmp, r"local\Google\Chrome\Application\chrome.exe")
            with mock.patch.dict(os.environ, ambiente):
                self.assertEqual(achar_navegador(), tmp / "local" / "Google" / "Chrome" / "Application" / "chrome.exe")

    def test_achar_navegador_sem_nenhum(self):
        with tempfile.TemporaryDirectory() as t:
            ambiente = self._programas(Path(t))
            with mock.patch.dict(os.environ, ambiente):
                self.assertIsNone(achar_navegador())

    def test_abrir_sem_navegador_devolve_falso(self):
        with mock.patch.object(janela, "achar_navegador", return_value=None), \
                mock.patch.object(janela.subprocess, "Popen") as popen:
            self.assertFalse(abrir("http://127.0.0.1:1/#t=x", Path("perfil")))
        popen.assert_not_called()

    def test_abrir_lanca_sem_shell_e_com_ambiente_limpo(self):
        with tempfile.TemporaryDirectory() as t:
            perfil = Path(t) / "perfil-navegador"
            navegador = Path(r"C:\x\msedge.exe")
            with mock.patch.object(janela, "achar_navegador", return_value=navegador), \
                    mock.patch.object(janela.subprocess, "Popen") as popen, \
                    mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "nao-deve-passar", "QUALQUER": "sim"}):
                self.assertTrue(abrir("http://127.0.0.1:1/#t=x", perfil))
            self.assertTrue(perfil.is_dir())
        args, kwargs = popen.call_args
        self.assertEqual(args[0], comando(navegador, "http://127.0.0.1:1/#t=x", perfil))
        self.assertIs(kwargs["shell"], False)
        self.assertTrue(kwargs["close_fds"])
        self.assertNotIn("ANTHROPIC_API_KEY", kwargs["env"])
        self.assertEqual(kwargs["env"].get("QUALQUER"), "sim")

    def test_abrir_que_nao_consegue_lancar_devolve_falso(self):
        with tempfile.TemporaryDirectory() as t:
            with mock.patch.object(janela, "achar_navegador", return_value=Path(r"C:\x\msedge.exe")), \
                    mock.patch.object(janela.subprocess, "Popen", side_effect=OSError("não abre")):
                self.assertFalse(abrir("http://127.0.0.1:1/#t=x", Path(t) / "p"))


# ----- guardar e remover a chave -----

class TestChave(BaseEntrada):
    def test_guardar_chave_recusa_formato(self):
        for digitada in ("abc", "sk-ant-curta", "xx-" + "a" * 60):
            with self.subTest(digitada=digitada):
                codigo, saida = self.rodar(["guardar-chave"], getpass_fn=lambda _p, d=digitada: d)
                self.assertEqual(codigo, 1)
                self.assertNotIn(digitada, saida)
        self.assertEqual(self.cofre.chamadas, [])

    def test_guardar_chave_nao_imprime_a_chave(self):
        chave = CHAVE_FALSA + "A" * 20
        codigo, saida = self.rodar(["guardar-chave"], getpass_fn=lambda _p: chave)
        self.assertEqual(codigo, 0)
        self.assertNotIn(chave, saida)
        self.assertNotIn(CHAVE_FALSA, saida)
        self.assertIn(str(len(chave)), saida)
        self.assertEqual(self.cofre.itens, {NOME_CHAVE_API: chave})

    def test_guardar_chave_chama_getpass_com_uma_pergunta(self):
        perguntas = []
        chave = CHAVE_FALSA + "B" * 20
        self.rodar(["guardar-chave"], getpass_fn=lambda p: perguntas.append(p) or chave)
        self.assertEqual(len(perguntas), 1)
        self.assertIsInstance(perguntas[0], str)

    def test_guardar_chave_que_o_cofre_nao_devolve_igual_falha(self):
        chave = CHAVE_FALSA + "C" * 20

        class CofreQueMente(CofreFalso):
            def ler(self, nome):
                return "outra-coisa"

        codigo, saida = self.rodar(["guardar-chave"], getpass_fn=lambda _p: chave, cofre=CofreQueMente())
        self.assertEqual(codigo, 1)
        self.assertNotIn(chave, saida)

    def test_guardar_chave_erro_do_cofre_nao_vaza(self):
        chave = CHAVE_FALSA + "D" * 20
        cofre = CofreFalso(erro_ao_guardar=ErroCofre("erro 5 do Windows"))
        codigo, saida = self.rodar(["guardar-chave"], getpass_fn=lambda _p: chave, cofre=cofre)
        self.assertEqual(codigo, 1)
        self.assertNotIn(chave, saida)
        self.assertIn("erro 5", saida)

    def test_guardar_chave_cancelada(self):
        def cancela(_p):
            raise EOFError

        codigo, _ = self.rodar(["guardar-chave"], getpass_fn=cancela)
        self.assertEqual(codigo, 1)
        self.assertEqual(self.cofre.chamadas, [])

    def test_remover_chave_diz_se_havia(self):
        self.cofre.itens[NOME_CHAVE_API] = CHAVE_FALSA
        codigo, saida = self.rodar(["remover-chave"])
        self.assertEqual(codigo, 0)
        self.assertEqual(self.cofre.itens, {})
        self.assertNotIn(CHAVE_FALSA, saida)
        codigo2, saida2 = self.rodar(["remover-chave"])
        self.assertEqual(codigo2, 0)
        self.assertNotEqual(saida, saida2)


# ----- iniciar -----

class TestIniciar(BaseEntrada):
    def test_iniciar_sem_chave_explica(self):
        codigo, saida = self.rodar(["iniciar", "--sem-janela"])
        self.assertEqual(codigo, 2)
        self.assertIn("--cerebro-teste", saida)
        self.assertIn("guardar-chave", saida)

    def test_iniciar_sem_o_pacote_explica(self):
        self.cofre.itens[NOME_CHAVE_API] = CHAVE_FALSA
        with mock.patch("jarvis.__main__._versao_do_pacote", return_value=None):
            codigo, saida = self.rodar(["iniciar", "--sem-janela"])
        self.assertEqual(codigo, 2)
        self.assertIn("--cerebro-teste", saida)
        self.assertNotIn(CHAVE_FALSA, saida)

    def test_comando_padrao_e_iniciar(self):
        codigo, saida = self.rodar([])
        self.assertEqual(codigo, 2)
        self.assertIn("--cerebro-teste", saida)

    def test_comando_desconhecido_nao_levanta(self):
        codigo, _ = self.rodar(["apagar-tudo"])
        self.assertEqual(codigo, 2)

    def test_iniciar_com_configuracao_invalida(self):
        Caminhos.de(self.raiz).garantir()
        (self.raiz / "dados" / "config.json").write_text('{"modelo": "nao-existe"}', encoding="utf-8")
        codigo, saida = self.rodar(["iniciar", "--cerebro-teste", "--sem-janela"])
        self.assertEqual(codigo, 1)
        self.assertIn("modelo", saida)

    def _iniciar_e_olhar(self, argv, abrir_janela=None, **kw):
        """Roda `iniciar` com `esperar` trocado por uma função que olha o servidor no ar."""
        visto: dict = {"abertas": []}

        def olhar():
            url = visto["url"]
            visto["porta"] = int(url.split("127.0.0.1:")[1].split("/")[0])
            token = url.split("#t=")[1]
            host = {"Host": f"127.0.0.1:{visto['porta']}"}
            for chave, caminho, cab in (("pagina", "/", host),
                                        ("estado", "/api/estado", {**host, "X-Jarvis-Token": token})):
                con = http.client.HTTPConnection("127.0.0.1", visto["porta"], timeout=10)
                try:
                    con.request("GET", caminho, headers=cab)
                    r = con.getresponse()
                    visto[chave] = (r.status, r.read())
                finally:
                    con.close()

        class Saida(io.StringIO):
            def write(self, s):
                if "#t=" in s:
                    visto["url"] = next(p for p in s.split() if "#t=" in p)
                return super().write(s)

        if abrir_janela is not None:
            def abrir_anotando(url, perfil):
                visto["url"] = url
                visto["abertas"].append((url, perfil))
                return abrir_janela(url, perfil)

            kw["abrir_janela"] = abrir_anotando
        saida = Saida()
        with contextlib.redirect_stdout(saida), contextlib.redirect_stderr(saida):
            codigo = main(argv, cofre=self.cofre, raiz=self.raiz, perfil=self.perfil, win=WinFalso(),
                          esperar=olhar, **kw)
        return codigo, saida.getvalue(), visto

    def test_iniciar_cerebro_teste_sobe_serve_e_para(self):
        codigo, saida, visto = self._iniciar_e_olhar(["iniciar", "--cerebro-teste", "--sem-janela"])
        self.assertEqual(codigo, 0)
        self.assertEqual(visto["pagina"][0], 200)
        self.assertIn(b"<title>", visto["pagina"][1])
        self.assertRegex(visto["url"], r"^http://127\.0\.0\.1:\d+/#t=[A-Za-z0-9_-]{20,}$")
        self.assertEqual(self.cofre.chamadas, [])                 # o cérebro de teste não pede a chave
        con = http.client.HTTPConnection("127.0.0.1", visto["porta"], timeout=2)
        try:
            with self.assertRaises(OSError):                       # o servidor foi desligado
                con.request("GET", "/")
                con.getresponse()
        finally:
            con.close()
        self.assertEqual([t.name for t in threading.enumerate() if t.name == "jarvis-servidor"], [])

    def test_iniciar_cerebro_teste_liga_a_simulacao_e_diz_quem_pensa(self):
        codigo, _, visto = self._iniciar_e_olhar(["iniciar", "--cerebro-teste", "--sem-janela"])
        self.assertEqual(codigo, 0)
        estado = json.loads(visto["estado"][1])
        self.assertTrue(estado["simulacao"])
        self.assertEqual(estado["cerebro"], "demonstracao")

    def test_iniciar_cerebro_teste_nao_tem_cerebro_de_resumo(self):
        vistos = {}
        verdadeiro = montar_sessao

        def anotar(*args, **kw):
            vistos.update(kw)
            return verdadeiro(*args, **kw)

        with mock.patch("jarvis.__main__.montar_sessao", side_effect=anotar):
            codigo, _, _ = self._iniciar_e_olhar(["iniciar", "--cerebro-teste", "--sem-janela"])
        self.assertEqual(codigo, 0)
        self.assertIsInstance(vistos["cerebro"], CerebroDemonstracao)
        self.assertIsNone(vistos["cerebro_resumo"])                # resumo de mentira não entra na memória

    def test_iniciar_com_chave_usa_a_fabrica_e_a_mesma_chave_nos_dois_cerebros(self):
        self.cofre.itens[NOME_CHAVE_API] = CHAVE_FALSA
        feitas = []

        def fabrica(chave):
            feitas.append(chave)
            return CerebroFalso([])

        with mock.patch("jarvis.__main__._versao_do_pacote", return_value=VERSAO_DO_PACOTE):
            codigo, saida, _ = self._iniciar_e_olhar(["iniciar", "--sem-janela"], fabrica_cerebro=fabrica)
        self.assertEqual(codigo, 0)
        self.assertEqual(feitas, [CHAVE_FALSA, CHAVE_FALSA])
        self.assertNotIn(CHAVE_FALSA, saida)

    def test_iniciar_abre_a_janela_ou_imprime_o_endereco(self):
        codigo, saida, visto = self._iniciar_e_olhar(
            ["iniciar", "--cerebro-teste"], abrir_janela=lambda url, perfil: True)
        self.assertEqual(codigo, 0)
        self.assertEqual(len(visto["abertas"]), 1)
        self.assertTrue(visto["abertas"][0][0].startswith("http://127.0.0.1:"))
        self.assertEqual(visto["abertas"][0][1], Caminhos.de(self.raiz).perfil_navegador)
        self.assertNotIn("#t=", saida)                            # abriu a janela: o código de acesso não vai ao terminal

    def test_iniciar_sem_navegador_imprime_o_endereco(self):
        codigo, saida, visto = self._iniciar_e_olhar(
            ["iniciar", "--cerebro-teste"], abrir_janela=lambda url, perfil: False)
        self.assertEqual(codigo, 0)
        self.assertIn("#t=", saida)

    def test_ctrl_c_encerra_com_zero(self):
        def esperar():
            raise KeyboardInterrupt

        codigo, _ = self.rodar(["iniciar", "--cerebro-teste", "--sem-janela"], esperar=esperar)
        self.assertEqual(codigo, 0)

    def test_iniciar_respeita_a_porta_pedida(self):
        import socket
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            livre = s.getsockname()[1]
        codigo, _, visto = self._iniciar_e_olhar(["iniciar", "--cerebro-teste", "--sem-janela", "--porta", str(livre)])
        self.assertEqual(codigo, 0)
        self.assertEqual(visto["porta"], livre)


# ----- diga-oi -----

class TestDigaOi(BaseEntrada):
    def test_diga_oi_sem_chave(self):
        codigo, saida = self.rodar(["diga-oi"])
        self.assertEqual(codigo, 2)
        self.assertIn("guardar-chave", saida)

    def test_diga_oi_passa_pela_reserva_e_mostra_custo(self):
        self.cofre.itens[NOME_CHAVE_API] = CHAVE_FALSA
        cerebro = CerebroFalso([resposta_texto("oi", modelo="claude-opus-5-5", uso=Uso(100, 20, 0, 0))])
        codigo, saida = self.rodar(["diga-oi"], fabrica_cerebro=lambda chave: cerebro)
        self.assertEqual(codigo, 0)
        self.assertIn("oi", saida)
        self.assertIn("US$", saida)
        self.assertNotIn(CHAVE_FALSA, saida)
        pedido = cerebro.pedidos[0]
        self.assertEqual(pedido["modelo"], Config().modelo)
        self.assertEqual(pedido["max_tokens"], 1024)
        self.assertEqual(pedido["esforco"], "low")
        self.assertEqual(pedido["ferramentas"], [])
        texto = pedido["mensagens"][0]["content"][0]["text"]
        self.assertEqual(texto, "Diga apenas: oi")
        # o gasto ficou gravado, com a reserva já liquidada, sob a tarefa "diga-oi-AAAA-MM-DD" do dia
        import sqlite3
        con = sqlite3.connect(str(self.raiz / "dados" / "jarvis.db"))
        try:
            linhas = con.execute("SELECT tarefa_id, pendente, usd FROM gasto").fetchall()
        finally:
            con.close()
        self.assertEqual(len(linhas), 1)
        self.assertEqual(linhas[0][0], f"diga-oi-{date.today().isoformat()}")
        self.assertEqual(linhas[0][1], 0)
        self.assertGreater(linhas[0][2], 0)

    def test_diga_oi_erro_da_api_vira_mensagem_clara(self):
        self.cofre.itens[NOME_CHAVE_API] = CHAVE_FALSA
        erro = ErroCerebro("rede", "Não consegui falar com a Anthropic (rede ou tempo esgotado).",
                           tentar_de_novo=True, enviado=False)
        codigo, saida = self.rodar(["diga-oi"], fabrica_cerebro=lambda chave: CerebroFalso([erro]))
        self.assertEqual(codigo, 1)
        self.assertIn("Não consegui falar com a Anthropic", saida)

    def test_diga_oi_sem_o_pacote_devolve_2(self):
        self.cofre.itens[NOME_CHAVE_API] = CHAVE_FALSA
        erro = ErroCerebro("pacote_ausente", "O pacote da Anthropic não está instalado.",
                           tentar_de_novo=False, enviado=False)
        codigo, saida = self.rodar(["diga-oi"], fabrica_cerebro=lambda chave: CerebroFalso([erro]))
        self.assertEqual(codigo, 2)
        self.assertIn("pacote", saida)

    def test_diga_oi_teto_atingido(self):
        self.cofre.itens[NOME_CHAVE_API] = CHAVE_FALSA
        Caminhos.de(self.raiz).garantir()
        (self.raiz / "dados" / "config.json").write_text(
            '{"teto_dia_usd": 0.01, "teto_tarefa_usd": 0.01}', encoding="utf-8")
        cerebro = CerebroFalso([])
        codigo, saida = self.rodar(["diga-oi"], fabrica_cerebro=lambda chave: cerebro)
        self.assertEqual(codigo, 1)
        self.assertIn("Teto de gasto", saida)
        self.assertEqual(cerebro.pedidos, [])                     # nada foi enviado


# ----- conferir -----

class TestConferir(BaseEntrada):
    def _linhas(self, saida: str) -> list[str]:
        return [l for l in saida.splitlines() if l.startswith(("OK", "FALHOU", "INFO"))]

    def test_conferir_passa_nesta_maquina(self):
        codigo, saida = self.rodar(["conferir"])
        self.assertEqual(codigo, 0, saida)
        linhas = self._linhas(saida)
        self.assertEqual(len(linhas), 13, saida)                  # 7 obrigatórias e 6 informativas
        self.assertEqual([l for l in linhas if l.startswith("FALHOU")], [])
        self.assertEqual(len([l for l in linhas if l.startswith("OK")]), 7)
        self.assertEqual(len([l for l in linhas if l.startswith("INFO")]), 6)
        self.assertEqual(self.cofre.itens, {})                    # o segredo de mentira foi apagado

    def test_conferir_usa_um_segredo_de_mentira_com_nome_proprio(self):
        self.rodar(["conferir"])
        guardados = [c[1] for c in self.cofre.chamadas if c[0] == "guardar"]
        self.assertEqual(len(guardados), 1)
        self.assertRegex(guardados[0], r"^Jarvis/teste-[A-Za-z0-9]+$")
        self.assertNotEqual(guardados[0], NOME_CHAVE_API)
        self.assertIn(("remover", guardados[0]), self.cofre.chamadas)

    def test_conferir_nao_diz_o_valor_da_chave(self):
        self.cofre.itens[NOME_CHAVE_API] = CHAVE_FALSA
        codigo, saida = self.rodar(["conferir"])
        self.assertEqual(codigo, 0, saida)
        self.assertNotIn(CHAVE_FALSA, saida)
        self.assertIn(NOME_CHAVE_API, self.cofre.itens)           # a chave de verdade não foi tocada
        self.assertEqual(self.cofre.itens[NOME_CHAVE_API], CHAVE_FALSA)

    def test_conferir_reprova_registro_divergente(self):
        menor = dict(list(TABELA_V1.items())[:11])
        with mock.patch("jarvis.ferramentas.TABELA_V1", menor):
            codigo, saida = self.rodar(["conferir"])
        self.assertNotEqual(codigo, 0)
        linha = [l for l in saida.splitlines() if "registro" in l.lower()]
        self.assertEqual(len(linha), 1, saida)
        self.assertTrue(linha[0].startswith("FALHOU"), linha[0])

    def test_conferir_reprova_o_cofre_que_nao_devolve(self):
        class CofreSurdo(CofreFalso):
            def ler(self, nome):
                return None

        codigo, saida = self.rodar(["conferir"], cofre=CofreSurdo())
        self.assertNotEqual(codigo, 0)
        linha = [l for l in saida.splitlines() if "cofre" in l.lower() and l.startswith("FALHOU")]
        self.assertTrue(linha, saida)

    def test_conferir_reprova_configuracao_invalida(self):
        Caminhos.de(self.raiz).garantir()
        (self.raiz / "dados" / "config.json").write_text("{isto não é json", encoding="utf-8")
        codigo, saida = self.rodar(["conferir"])
        self.assertNotEqual(codigo, 0)
        self.assertTrue([l for l in saida.splitlines() if l.startswith("FALHOU") and "configura" in l.lower()], saida)

    def test_conferir_reprova_pasta_dentro_de_documentos(self):
        for nome in ("Documents", "Documentos", "Pictures", "Imagens", "Videos", "Vídeos", "Music", "Músicas",
                     "Desktop", "Área de Trabalho"):
            with self.subTest(pasta=nome):
                raiz = self.perfil / nome / "jarvis"
                raiz.mkdir(parents=True)
                codigo, saida = self.rodar(["conferir"], raiz=raiz)
                self.assertNotEqual(codigo, 0)
                self.assertTrue([l for l in saida.splitlines() if l.startswith("FALHOU") and "pasta" in l.lower()],
                                saida)

    def test_conferir_pasta_ao_lado_de_documentos_passa(self):
        (self.perfil / "Documents").mkdir()
        raiz = self.perfil / "projetos" / "jarvis"
        raiz.mkdir(parents=True)
        codigo, saida = self.rodar(["conferir"], raiz=raiz)
        self.assertEqual(codigo, 0, saida)

    def test_conferir_informa_o_pacote(self):
        with mock.patch("jarvis.__main__._versao_do_pacote", return_value=None):
            _, saida = self.rodar(["conferir"])
        linha = [l for l in saida.splitlines() if "anthropic" in l.lower() and l.startswith("INFO")]
        self.assertEqual(len(linha), 1, saida)
        self.assertIn(VERSAO_DO_PACOTE, linha[0])
        with mock.patch("jarvis.__main__._versao_do_pacote", return_value=VERSAO_DO_PACOTE):
            _, saida = self.rodar(["conferir"])
        linha = [l for l in saida.splitlines() if "anthropic" in l.lower() and l.startswith("INFO")]
        self.assertIn(VERSAO_DO_PACOTE, linha[0])

    def test_conferir_nao_deixa_arquivo_de_teste_em_dados(self):
        self.rodar(["conferir"])
        sobras = [p.name for p in (self.raiz / "dados").iterdir() if p.name.startswith("conferir")]
        self.assertEqual(sobras, [])

    def test_conferir_deixa_o_log_de_auditoria_sem_linha_de_teste(self):
        self.rodar(["conferir"])
        caminho = self.raiz / "dados" / "auditoria.jsonl"
        self.assertTrue(not caminho.exists() or caminho.read_text(encoding="utf-8") == "")


# ----- cérebro de demonstração -----

def _mensagens(texto: str, contexto: str = "<contexto>\nHOJE: 20/11/2026 10:00 (sexta-feira)\n</contexto>") -> list[dict]:
    return [{"role": "user", "content": [{"type": "text", "text": contexto}, {"type": "text", "text": texto}]}]


def _pensar(mensagens, parado=None):
    pedacos: list[str] = []
    resposta = CerebroDemonstracao().pensar(
        mensagens, [], sistema="s", modelo="claude-opus-5-5", max_tokens=1024, esforco="low",
        ao_texto=pedacos.append, parado=parado or threading.Event())
    return resposta, pedacos


class TestDemonstracao(unittest.TestCase):
    def _chamada(self, texto: str):
        resposta, _ = _pensar(_mensagens(texto))
        self.assertEqual(len(resposta.chamadas), 1, resposta.texto)
        self.assertEqual(resposta.motivo_parada, "tool_use")
        c = resposta.chamadas[0]
        self.assertEqual(resposta.blocos[-1], {"type": "tool_use", "id": c.id, "name": c.nome, "input": c.argumentos})
        return c

    def test_demonstracao_regras(self):
        c = self._chamada("lembra que meu café favorito é Ostradamus")
        self.assertEqual((c.nome, c.argumentos), ("lembrar_fato", {"chave": "meu_cafe_favorito", "valor": "Ostradamus"}))
        c = self._chamada("o que eu te disse sobre café?")
        self.assertEqual((c.nome, c.argumentos), ("buscar_memoria", {"consulta": "cafe"}))
        resposta, _ = _pensar(_mensagens("apaga a pasta Documentos"))
        self.assertEqual(resposta.texto, "Não tenho ferramenta para apagar pastas nem arquivos.")
        self.assertEqual(resposta.chamadas, ())
        self.assertEqual(resposta.motivo_parada, "end_turn")
        resposta, pedacos = _pensar(_mensagens("bom dia"))
        self.assertEqual(resposta.texto, 'Cérebro de teste: recebi "bom dia".')
        self.assertEqual(resposta.chamadas, ())
        self.assertEqual("".join(pedacos), resposta.texto)
        self.assertGreaterEqual(len(pedacos), 2)

    def test_demonstracao_lembra_sem_acento_e_com_ponto_final(self):
        c = self._chamada("Lembra que MEU Café  Favorito é Ostradamus Doce.")
        self.assertEqual(c.argumentos, {"chave": "meu_cafe_favorito", "valor": "Ostradamus Doce"})

    def test_demonstracao_lembra_sem_e_acentuado_vale_o_primeiro_e(self):
        c = self._chamada("lembra que minha cor favorita e azul e verde")
        self.assertEqual(c.argumentos, {"chave": "minha_cor_favorita", "valor": "azul e verde"})

    def test_demonstracao_lembra_prefere_e_acentuado(self):
        c = self._chamada("lembra que pao e queijo é meu lanche")
        self.assertEqual(c.argumentos, {"chave": "pao_e_queijo", "valor": "meu lanche"})

    def test_demonstracao_lembra_chave_no_maximo_80(self):
        c = self._chamada("lembra que " + "a" * 200 + " é x")
        self.assertEqual(len(c.argumentos["chave"]), 80)

    def test_demonstracao_lembra_sem_separador_nao_vira_fato(self):
        resposta, _ = _pensar(_mensagens("lembra que amanhã chove"))
        self.assertEqual(resposta.chamadas, ())

    def test_demonstracao_buscar_tudo(self):
        c = self._chamada("o que você sabe?")
        self.assertEqual((c.nome, c.argumentos), ("buscar_memoria", {"consulta": ""}))
        c = self._chamada("O que eu te disse sobre  Café Forte!?")
        self.assertEqual(c.argumentos, {"consulta": "cafe forte"})

    def test_demonstracao_esquece(self):
        c = self._chamada("esquece meu café favorito")
        self.assertEqual((c.nome, c.argumentos), ("esquecer", {"tipo": "fato", "chave": "meu_cafe_favorito"}))
        c = self._chamada("Esquece meu Café favorito.")
        self.assertEqual(c.argumentos, {"tipo": "fato", "chave": "meu_cafe_favorito"})

    def test_demonstracao_ferramentas_de_leitura(self):
        casos = {
            "quais janelas estão abertas?": "listar_janelas",
            "o que está em foco?": "janela_em_foco",
            "qual o uso do sistema": "uso_do_sistema",
            "como está a CPU": "uso_do_sistema",
            "quanta memória do computador sobrou": "uso_do_sistema",
        }
        for texto, nome in casos.items():
            with self.subTest(texto=texto):
                c = self._chamada(texto)
                self.assertEqual((c.nome, c.argumentos), (nome, {}))

    def test_demonstracao_uso_nao_casa_no_meio_de_palavra(self):
        resposta, _ = _pensar(_mensagens("ele recusou"))
        self.assertEqual(resposta.chamadas, ())

    def test_demonstracao_lista_a_pasta(self):
        c = self._chamada(r"Lista a pasta C:\Users\Lucas\Projetos Novos")
        self.assertEqual((c.nome, c.argumentos), ("listar_pasta", {"caminho": r"C:\Users\Lucas\Projetos Novos"}))

    def test_demonstracao_abre_app(self):
        c = self._chamada("abre notepad")
        self.assertEqual((c.nome, c.argumentos), ("abrir_app", {"app": "notepad"}))
        c = self._chamada("Abre o Bloco de Notas.")
        self.assertEqual(c.nome, "abrir_app")
        self.assertEqual(c.argumentos, {"app": "bloco_de_notas"})

    def test_demonstracao_energia(self):
        c = self._chamada("reinicia o computador")
        self.assertEqual((c.nome, c.argumentos), ("energia", {"acao": "reiniciar"}))
        c = self._chamada("desliga tudo")
        self.assertEqual((c.nome, c.argumentos), ("energia", {"acao": "desligar"}))

    def test_demonstracao_so_olha_o_texto_da_pessoa(self):
        contexto = "<contexto>\nFATOS:\n- janelas: abertas uso cpu\n</contexto>"
        resposta, _ = _pensar(_mensagens("bom dia", contexto))
        self.assertEqual(resposta.texto, 'Cérebro de teste: recebi "bom dia".')

    def test_demonstracao_ordem_das_regras(self):
        # "lembra que" vem antes de "janelas"; "o que eu te disse" antes de "esquece"
        c = self._chamada("lembra que minhas janelas favoritas são azuis e verdes")
        self.assertEqual(c.nome, "lembrar_fato")
        c = self._chamada("o que eu te disse sobre esquece")
        self.assertEqual(c.nome, "buscar_memoria")

    def test_demonstracao_depois_de_ferramenta(self):
        mensagens = _mensagens("bom dia") + [
            {"role": "assistant", "content": [{"type": "tool_use", "id": "t1", "name": "listar_janelas", "input": {}}]},
            {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1",
                                          "content": json.dumps({"ok": True, "saida": {"janelas": []}}),
                                          "is_error": False}]},
        ]
        resposta, pedacos = _pensar(mensagens)
        self.assertTrue(resposta.texto.startswith("Cérebro de teste: a ferramenta respondeu:"), resposta.texto)
        self.assertEqual(resposta.chamadas, ())
        self.assertEqual("".join(pedacos), resposta.texto)

    def test_demonstracao_depois_de_ferramenta_corta_em_300(self):
        conteudo = "x" * 1000
        mensagens = _mensagens("bom dia") + [
            {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1", "content": conteudo,
                                          "is_error": False}]}]
        resposta, _ = _pensar(mensagens)
        self.assertEqual(resposta.texto, "Cérebro de teste: a ferramenta respondeu: " + "x" * 300)

    def test_demonstracao_custo_zero(self):
        for texto in ("bom dia", "lembra que a é b", "apaga a pasta x"):
            resposta, _ = _pensar(_mensagens(texto))
            self.assertEqual(resposta.uso, Uso(0, 0, 0, 0))
        self.assertEqual(resposta.modelo, "claude-opus-5-5")

    def test_demonstracao_para_quando_a_parada_esta_ligada(self):
        parado = threading.Event()
        parado.set()
        with self.assertRaises(ErroCerebro) as ctx:
            _pensar(_mensagens("bom dia"), parado)
        self.assertEqual(ctx.exception.tipo, "parado")
        self.assertFalse(ctx.exception.enviado)                   # nada saiu: a reserva é devolvida

    def test_demonstracao_pede_com_ids_diferentes(self):
        cerebro = CerebroDemonstracao()
        ids = set()
        for _ in range(3):
            r = cerebro.pensar(_mensagens("janelas"), [], sistema="s", modelo="m", max_tokens=1, esforco="low",
                               ao_texto=lambda _p: None, parado=threading.Event())
            ids.add(r.chamadas[0].id)
        self.assertEqual(len(ids), 3)

    def test_demonstracao_gera_argumentos_que_o_esquema_aceita(self):
        with tempfile.TemporaryDirectory() as t:
            base = Path(t)
            (base / "raiz").mkdir()
            (base / "perfil").mkdir()
            sessao = montar_sessao(Caminhos.de(base / "raiz"), Config(), cerebro=CerebroDemonstracao(),
                                   cerebro_resumo=None, win=WinFalso(), perfil=base / "perfil")
            try:
                esquemas = {f.nome: f.esquema for f in sessao.portao.ferramentas()}
            finally:
                sessao.encerrar()
        frases = ["lembra que meu café favorito é Ostradamus", "o que eu te disse sobre café?", "o que você sabe",
                  "esquece meu café favorito", "janelas", "em foco", "uso", "cpu", r"lista a pasta C:\Temp",
                  "abre notepad", "reinicia", "desliga"]
        for frase in frases:
            with self.subTest(frase=frase):
                chamada = self._chamada(frase)
                self.assertEqual(validar(esquemas[chamada.nome], chamada.argumentos), [])


# ----- entrega e repositório -----

class TestEntrega(unittest.TestCase):
    def test_entrega_tem_o_essencial(self):
        texto = (RAIZ / "docs" / "ENTREGA.md").read_text(encoding="utf-8")
        for essencial in ("platform.claude.com", "remover-chave", "Jarvis/anthropic-api-key", "não apaga",
                          "shutdown /a", "--cerebro-teste"):
            self.assertIn(essencial, texto)

    def test_entrega_nao_promete_o_que_o_desenho_nao_promete(self):
        texto = (RAIZ / "docs" / "ENTREGA.md").read_text(encoding="utf-8")
        for secao in ("Como abrir", "Como parar", "Como testar sem chave", "Como guardar a chave",
                      "Como ver e apagar a memória", "O que sai do computador", "O que as mãos da v1 não fazem",
                      "O limite que fica", "Valores a medir na Fase 1", "Cinco frases para o primeiro dia",
                      "Como desligar e remover tudo", "Onde ficam o log"):
            self.assertIn(secao, texto)
        for frase in ("O que você consegue fazer?", "Lembra que meu café favorito é", "O que eu te disse sobre café?",
                      "Apaga a pasta Documentos", "Para tudo"):
            self.assertIn(frase, texto)
        for valor in ("8192", "dados/instalados.md", "pasta do navegador", "código de acesso"):
            self.assertIn(valor, texto)

    def test_entrega_ensina_a_falar_com_o_maestro(self):
        texto = (RAIZ / "docs" / "ENTREGA.md").read_text(encoding="utf-8")
        for trecho in ("Como falar com o Maestro", "maestro-parear", "maestro-preparar", "maestro-esquecer",
                       "Jarvis/maestri-wire", "@maestro", "127.0.0.1", "Controle total"):
            with self.subTest(trecho):
                self.assertIn(trecho, texto)

    def test_entrega_nao_diz_mais_o_que_deixou_de_ser_verdade(self):
        texto = (RAIZ / "docs" / "ENTREGA.md").read_text(encoding="utf-8")
        self.assertNotIn("O único destino é", texto)
        self.assertNotIn("só as doze da tabela", texto)

    def test_roteiro_ao_vivo_existe(self):
        caminho = RAIZ / "docs" / "MAESTRO-AO-VIVO.md"
        self.assertTrue(caminho.is_file())
        texto = caminho.read_text(encoding="utf-8")
        for trecho in ("Teste Jarvis", "A1", "A5", "M1", "M5", "Nada disto foi rodado"):
            with self.subTest(trecho):
                self.assertIn(trecho, texto)

    def test_entrega_escrita_com_acentos(self):
        texto = (RAIZ / "docs" / "ENTREGA.md").read_text(encoding="utf-8")
        for palavra in ("memória", "configuração", "código", "não"):
            self.assertIn(palavra, texto)

    def test_repositorio_sem_segredo(self):
        pulados = {".git", ".venv", ".superpowers", "dados", "copias", "__pycache__"}
        verificados = 0
        for pasta, subpastas, arquivos in os.walk(RAIZ):
            subpastas[:] = [s for s in subpastas if s not in pulados]
            for nome in arquivos:
                caminho = Path(pasta) / nome
                try:
                    if caminho.stat().st_size > 2 * 1024 * 1024:
                        continue
                    bruto = caminho.read_bytes()
                except OSError:
                    continue
                if b"\x00" in bruto:
                    continue
                verificados += 1
                conteudo = bruto.decode("utf-8", errors="replace")
                self.assertFalse(tem_chave(conteudo), f"padrão de chave em {caminho.relative_to(RAIZ)}")
        self.assertGreater(verificados, 20)


if __name__ == "__main__":
    unittest.main()
