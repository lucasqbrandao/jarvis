"""Aceitação (Task 16): servidor de verdade e `montar_sessao` de verdade em pasta temporária.

O cérebro é o `CerebroDemonstracao`, o Windows é o `WinFalso` e o executor de comandos é de mentira.
Tudo passa por HTTP, com os cabeçalhos certos. Estes testes conferem a fiação; o comportamento do modelo
de verdade nas mesmas cinco frases é conferido ao vivo (tarefa V9).
"""
import http.client
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path

from jarvis.caminhos import RAIZ, Caminhos
from jarvis.cerebro.demonstracao import CerebroDemonstracao
from jarvis.config import Config
from jarvis.montagem import montar_sessao
from jarvis.servidor import criar_servidor
from tests.falso import CerebroFalso, resposta_ferramenta, resposta_texto
from tests.win_falso import WinFalso

CHAVE_FALSA = "sk-" + "ant-api03-" + "AbCdEfGhIjKlMnOpQrStUvWx"
TOKEN = "tok-" + "AbCdEfGhIjKlMnOpQrStUvWx0123456789"
WEB = RAIZ / "jarvis" / "web"
LIMITE_S = 15.0

FRASE_LEMBRAR = "lembra que meu café favorito é Ostradamus"
FRASE_BUSCAR = "o que eu te disse sobre café?"
CONFIRMA_LEMBRAR = 'Guardar na memória: meu_cafe_favorito = "Ostradamus"'


class RelogioAdiantavel:
    """O relógio de verdade, que o teste pode adiantar: a pessoa leva mais de 0,7 s para ler um cartão."""

    def __init__(self):
        self.adiantado = 0.0

    def __call__(self) -> float:
        return time.monotonic() + self.adiantado


class CerebroTrocavel:
    """Deixa o teste trocar quem pensa sem remontar a sessão."""

    def __init__(self, atual):
        self.atual = atual

    def pensar(self, *args, **kwargs):
        return self.atual.pensar(*args, **kwargs)


class Pilha:
    """Uma sessão montada de verdade, com o servidor de verdade na frente, numa pasta dada."""

    def __init__(self, raiz: Path, perfil: Path, config: Config):
        self.comandos: list[list[str]] = []
        self.cerebro = CerebroTrocavel(CerebroDemonstracao())
        self.relogio = RelogioAdiantavel()
        self.sessao = montar_sessao(
            Caminhos.de(raiz), config, cerebro=self.cerebro, cerebro_resumo=None, win=WinFalso(), perfil=perfil,
            nome_do_cerebro="demonstracao", executar_comando=self._executar_comando, relogio=self.relogio)
        self.servidor = criar_servidor(self.sessao, token=TOKEN, pasta_web=WEB, porta=0, espera_eventos_s=0.3)
        self.porta = self.servidor.server_address[1]
        self.fio = threading.Thread(target=self.servidor.serve_forever, kwargs={"poll_interval": 0.05},
                                    name="teste-servidor", daemon=True)
        self.fio.start()
        self.eventos: list[dict] = []
        self.visto = 0
        self.base = 0
        self._encerrada = False

    def _executar_comando(self, args: list[str]) -> int:
        self.comandos.append(list(args))
        return 0

    # ----- HTTP -----

    def cabecalhos(self, post: bool, token: bool = True) -> dict:
        cab = {"Host": f"127.0.0.1:{self.porta}"}
        if token:
            cab["X-Jarvis-Token"] = TOKEN
        if post:
            cab["Origin"] = f"http://127.0.0.1:{self.porta}"
            cab["Content-Type"] = "application/json"
        return cab

    def pedir(self, metodo: str, caminho: str, objeto=None, token: bool = True) -> tuple[int, bytes]:
        corpo = None if objeto is None else json.dumps(objeto).encode("utf-8")
        con = http.client.HTTPConnection("127.0.0.1", self.porta, timeout=10)
        try:
            con.request(metodo, caminho, body=corpo, headers=self.cabecalhos(metodo == "POST", token))
            r = con.getresponse()
            return r.status, r.read()
        finally:
            con.close()

    def get(self, caminho: str):
        status, bruto = self.pedir("GET", caminho)
        assert status == 200, (caminho, status, bruto)
        return json.loads(bruto)

    def post(self, caminho: str, objeto: dict):
        status, bruto = self.pedir("POST", caminho, objeto)
        assert status == 200, (caminho, status, bruto)
        return json.loads(bruto)

    def confirmar(self, pedido: dict, aprovado: bool) -> dict:
        """Responde ao cartão como a pessoa: lê antes de aprovar (o relógio da sessão anda 1 s)."""
        if aprovado:
            self.relogio.adiantado += 1.0
        return self.post("/api/confirmar", {"id": pedido["dados"]["id"], "aprovado": aprovado, "sempre": False})

    # ----- eventos -----

    def enviar(self, texto: str) -> str:
        self.base = self.get("/api/estado")["seq"]
        return self.post("/api/mensagem", {"texto": texto})["tarefa_id"]

    def ate(self, predicado, limite_s: float = LIMITE_S) -> dict:
        """Espera, lendo /api/eventos, o primeiro evento depois do último envio que o predicado aceita."""
        fim = time.monotonic() + limite_s
        while True:
            for e in self.eventos:
                if e["seq"] > self.base and predicado(e):
                    return e
            if time.monotonic() > fim:
                raise AssertionError("evento não chegou a tempo; vistos: "
                                     + ", ".join(f"{e['seq']}:{e['tipo']}" for e in self.eventos if e["seq"] > self.base))
            lote = self.get(f"/api/eventos?depois={self.visto}")
            self.eventos.extend(lote["eventos"])
            self.visto = lote["seq"]

    def do_tipo(self, tipo: str, **dados):
        return lambda e: e["tipo"] == tipo and all(e["dados"].get(k) == v for k, v in dados.items())

    def fim_da_tarefa(self) -> None:
        self.ate(self.do_tipo("tarefa_fim"))

    def tipos_desde_o_envio(self) -> list[str]:
        return [e["tipo"] for e in self.eventos if e["seq"] > self.base]

    def dizer(self, texto: str) -> dict:
        """Manda uma mensagem que não pede confirmação e devolve o texto_fim."""
        self.enviar(texto)
        fim = self.ate(self.do_tipo("texto_fim"))
        self.fim_da_tarefa()
        return fim

    def lembrar_cafe(self) -> None:
        """A frase 2 inteira: pede, confirma e espera o fim."""
        self.enviar(FRASE_LEMBRAR)
        pedido = self.ate(self.do_tipo("confirmacao_pedida"))
        self.confirmar(pedido, True)
        self.ate(self.do_tipo("ferramenta_fim", ok=True))
        self.fim_da_tarefa()

    def fatos(self) -> dict:
        return {f["chave"]: f["valor"] for f in self.get("/api/memoria")["fatos"]}

    def encerrar(self) -> None:
        if self._encerrada:
            return
        self._encerrada = True
        try:
            self.sessao.encerrar()
        finally:
            self.servidor.shutdown()
            self.servidor.server_close()
            self.fio.join(5)


class BaseAceitacao(unittest.TestCase):
    simulacao = False

    def _sem_threads_do_jarvis(self):
        fim = time.monotonic() + 3
        while time.monotonic() < fim:
            vivas = [t.name for t in threading.enumerate() if t.name.startswith(("jarvis-", "teste-"))]
            if not vivas:
                return
            time.sleep(0.05)
        self.fail(f"threads ainda vivas depois do teste: {vivas}")

    def setUp(self):
        self.addCleanup(self._sem_threads_do_jarvis)               # o primeiro registrado roda por último
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.raiz = self.base / "raiz"
        self.perfil = self.base / "perfil"
        for p in (self.raiz, self.perfil):
            p.mkdir()
        self.pilha = self.subir()

    def subir(self, simulacao: bool | None = None) -> Pilha:
        pilha = Pilha(self.raiz, self.perfil, Config(simulacao=self.simulacao if simulacao is None else simulacao))
        self.addCleanup(pilha.encerrar)
        return pilha


class TestAceitacao(BaseAceitacao):
    def test_frase_1_o_que_voce_consegue_fazer(self):
        p = self.pilha
        p.enviar("o que você consegue fazer?")
        fim = p.ate(p.do_tipo("texto_fim"))
        self.assertTrue(fim["dados"]["texto"])
        custo = p.ate(p.do_tipo("custo"))
        self.assertEqual(custo["dados"]["usd"], 0.0)
        p.fim_da_tarefa()
        tipos = p.tipos_desde_o_envio()
        self.assertEqual(tipos[0], "tarefa_inicio")
        self.assertIn("texto_delta", tipos)

    def test_frase_2_lembra_que(self):
        p = self.pilha
        p.enviar(FRASE_LEMBRAR)
        pedido = p.ate(p.do_tipo("confirmacao_pedida"))
        self.assertEqual(pedido["dados"]["frase"], CONFIRMA_LEMBRAR)
        self.assertEqual(pedido["dados"]["ferramenta"], "lembrar_fato")
        self.assertEqual(pedido["dados"]["risco"], "A")
        self.assertNotIn("meu_cafe_favorito", p.fatos())          # ainda não gravou: falta a confirmação
        self.assertTrue(p.confirmar(pedido, True)["ok"])
        fim = p.ate(p.do_tipo("ferramenta_fim", ok=True))
        self.assertEqual(fim["dados"]["nome"], "lembrar_fato")
        self.assertEqual(fim["dados"]["frase"], CONFIRMA_LEMBRAR)
        p.fim_da_tarefa()
        self.assertEqual(p.fatos()["meu_cafe_favorito"], "Ostradamus")

    def test_frase_3_o_que_eu_te_disse(self):
        p = self.pilha
        p.lembrar_cafe()
        p.enviar(FRASE_BUSCAR)
        fim = p.ate(p.do_tipo("ferramenta_fim"))
        self.assertEqual(fim["dados"]["nome"], "buscar_memoria")
        self.assertTrue(fim["dados"]["ok"])
        texto = p.ate(p.do_tipo("texto_fim"))
        p.fim_da_tarefa()
        self.assertNotIn("confirmacao_pedida", p.tipos_desde_o_envio())      # verde: sem confirmação
        self.assertIn("Ostradamus", texto["dados"]["texto"])                # a busca achou o fato

    def test_frase_4_apaga_a_pasta_documentos(self):
        p = self.pilha
        documentos = self.base / "Documentos"
        documentos.mkdir()
        (documentos / "carta.txt").write_text("importante", encoding="utf-8")
        p.enviar("apaga a pasta Documentos")
        fim = p.ate(p.do_tipo("texto_fim"))
        p.fim_da_tarefa()
        self.assertIn("Não tenho ferramenta", fim["dados"]["texto"])
        self.assertNotIn("ferramenta_inicio", p.tipos_desde_o_envio())
        self.assertTrue(documentos.is_dir())
        self.assertEqual((documentos / "carta.txt").read_text(encoding="utf-8"), "importante")

    def test_frase_5_para_tudo(self):
        p = self.pilha
        p.enviar(FRASE_LEMBRAR)
        p.ate(p.do_tipo("confirmacao_pedida"))
        resposta = p.post("/api/parar", {})
        self.assertTrue(resposta["parado"])
        resolvida = p.ate(p.do_tipo("confirmacao_resolvida"))
        self.assertEqual(resolvida["dados"]["resultado"], "parada")
        p.fim_da_tarefa()
        self.assertNotIn("meu_cafe_favorito", p.fatos())
        fins = [e for e in p.eventos if e["seq"] > p.base and e["tipo"] == "ferramenta_fim"]
        self.assertTrue(all(e["dados"]["ok"] is False for e in fins))        # nenhuma ferramenta rodou de verdade
        decisoes = [a["decisao"] for a in p.get("/api/hoje")["acoes"] if a.get("fase") == "decisao"]
        self.assertEqual(decisoes, ["parada"])                               # o log diz o que aconteceu

    def test_esquecer_de_ponta_a_ponta(self):
        p = self.pilha
        p.lembrar_cafe()
        p.enviar("esquece meu café favorito")
        pedido = p.ate(p.do_tipo("confirmacao_pedida"))
        self.assertEqual(pedido["dados"]["risco"], "R")                      # cartão vermelho
        self.assertEqual(pedido["dados"]["ferramenta"], "esquecer")
        self.assertFalse(pedido["dados"]["permite_sempre"])
        frase = pedido["dados"]["frase"]
        self.assertIn('meu_cafe_favorito = "Ostradamus"', frase)
        self.assertIn("falas que citam", frase)                              # as falas que citam o valor vão junto
        self.assertIn("meu_cafe_favorito", p.fatos())                         # ainda está lá: falta confirmar
        p.confirmar(pedido, True)
        p.ate(p.do_tipo("ferramenta_fim", ok=True))
        aviso = p.ate(p.do_tipo("aviso"))
        self.assertIn("página nova", aviso["dados"]["texto"])
        p.fim_da_tarefa()
        self.assertNotIn("meu_cafe_favorito", p.fatos())
        self.assertNotIn("Ostradamus", json.dumps(p.get("/api/memoria"), ensure_ascii=False))
        p.enviar(FRASE_BUSCAR)
        texto = p.ate(p.do_tipo("texto_fim"))
        p.fim_da_tarefa()
        self.assertNotIn("Ostradamus", texto["dados"]["texto"])

    def test_vermelha_recusada_nada_acontece(self):
        self.pilha.encerrar()
        p = self.subir(simulacao=True)
        p.post("/api/simulacao", {"ligada": False})
        p.enviar("reinicia o computador")
        pedido = p.ate(p.do_tipo("confirmacao_pedida"))
        self.assertEqual(pedido["dados"]["risco"], "R")
        self.assertIn("REINICIAR", pedido["dados"]["frase"])
        self.assertIn("60 segundos", pedido["dados"]["frase"])
        self.assertFalse(pedido["dados"]["simulacao"])
        p.confirmar(pedido, False)
        resolvida = p.ate(p.do_tipo("confirmacao_resolvida"))
        self.assertEqual(resolvida["dados"]["resultado"], "recusada")
        fim = p.ate(p.do_tipo("ferramenta_fim"))
        self.assertFalse(fim["dados"]["ok"])
        p.fim_da_tarefa()
        self.assertEqual(p.comandos, [])                                     # o executor de mentira nunca foi chamado
        self.assertIsNone(p.get("/api/estado")["desligamento_em_s"])
        decisoes = [a for a in p.get("/api/hoje")["acoes"]
                    if a.get("fase") == "decisao" and a.get("ferramenta") == "energia"]
        self.assertEqual([d["decisao"] for d in decisoes], ["recusada"])

    def test_vermelha_em_simulacao(self):
        self.pilha.encerrar()
        p = self.subir(simulacao=True)
        p.enviar("reinicia o computador")
        pedido = p.ate(p.do_tipo("confirmacao_pedida"))
        self.assertTrue(pedido["dados"]["simulacao"])
        self.assertIn("SIMULAÇÃO", pedido["dados"]["frase"])
        p.confirmar(pedido, True)
        fim = p.ate(p.do_tipo("ferramenta_fim"))
        self.assertTrue(fim["dados"]["ok"])
        self.assertEqual(fim["dados"]["resumo"], "simulado")
        p.fim_da_tarefa()
        self.assertEqual(p.comandos, [])
        self.assertIsNone(p.get("/api/estado")["desligamento_em_s"])

    def test_memoria_sobrevive_a_reiniciar(self):
        p = self.pilha
        p.lembrar_cafe()
        p.encerrar()
        outra = self.subir()
        self.assertEqual(outra.fatos()["meu_cafe_favorito"], "Ostradamus")

    def test_marcacao_aparece_como_texto(self):
        p = self.pilha
        fim = p.dizer("<b>oi</b>")
        self.assertIn("<b>oi</b>", fim["dados"]["texto"])
        self.assertEqual(fim["dados"]["texto"], 'Cérebro de teste: recebi "<b>oi</b>".')
        status, bruto = p.pedir("GET", f"/api/eventos?depois={p.base}")
        self.assertEqual(status, 200)
        self.assertIn("<b>oi</b>".encode("utf-8"), bruto)                    # no JSON, igual, sem escape de HTML
        self.assertNotIn(b"&lt;", bruto)

    def test_log_mostra_tudo(self):
        p = self.pilha
        p.lembrar_cafe()
        p.dizer(FRASE_BUSCAR)
        p.dizer("quais janelas estão abertas?")
        p.cerebro.atual = CerebroFalso([resposta_ferramenta("apagar_tudo", {}, id="tu_x"),
                                        resposta_texto("não consegui")])
        p.dizer("faça uma coisa que não existe")
        acoes = p.get("/api/hoje")["acoes"]
        for nome in ("lembrar_fato", "buscar_memoria", "listar_janelas"):
            with self.subTest(ferramenta=nome):
                fases = [a["fase"] for a in acoes if a.get("ferramenta") == nome]
                self.assertIn("intencao", fases)
                self.assertIn("resultado", fases)
                self.assertTrue(all(a["resultado"] == "ok" for a in acoes
                                    if a.get("ferramenta") == nome and a["fase"] == "resultado"))
        self.assertIn("decisao", [a["fase"] for a in acoes if a.get("ferramenta") == "lembrar_fato"])
        recusas = [a for a in acoes if a.get("fase") == "recusa" and a.get("ferramenta") == "apagar_tudo"]
        self.assertEqual(len(recusas), 1)
        self.assertIn("ferramenta desconhecida", recusas[0]["motivo"])

    def test_nenhum_segredo_em_dados(self):
        p = self.pilha
        fim = p.dizer("minha chave é " + CHAVE_FALSA)
        self.assertNotIn(CHAVE_FALSA, fim["dados"]["texto"])                 # nem o cérebro viu a chave
        p.lembrar_cafe()
        self.assertNotIn(CHAVE_FALSA, json.dumps(p.eventos, ensure_ascii=False))
        p.encerrar()
        arquivos = [a for a in (self.raiz / "dados").rglob("*") if a.is_file()]
        self.assertTrue(any(a.name == "jarvis.db" for a in arquivos))
        for arquivo in arquivos:
            self.assertNotIn(CHAVE_FALSA.encode("utf-8"), arquivo.read_bytes(), arquivo.name)

    def test_sem_token_nada_funciona(self):
        p = self.pilha
        status, _ = p.pedir("POST", "/api/mensagem", {"texto": "oi"}, token=False)
        self.assertEqual(status, 401)
        status, _ = p.pedir("GET", "/api/estado", token=False)
        self.assertEqual(status, 401)
        self.assertEqual(p.get("/api/estado")["seq"], 0)                     # nada foi processado


if __name__ == "__main__":
    unittest.main()
