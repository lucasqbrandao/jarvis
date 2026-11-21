"""Prova, sem rede, das travas e do laco de leitura da segunda etapa da sonda."""
import builtins
import io
import json
import sys
from contextlib import redirect_stdout

sys.path.insert(0, "C:/Users/Pichau/projetos/Jarvis/pesquisa/maestro/spike")
import wire_teste as w  # noqa: E402

ID = "11111111-2222-3333-4444-555555555555"
falhas = []


def confere(rotulo, condicao):
    print(f"{'OK    ' if condicao else 'ERRADO'} {rotulo}")
    if not condicao:
        falhas.append(rotulo)


def pedir_de_cartao(cartao):
    def pedir(metodo, caminho, corpo=None, tempo=5.0):
        if caminho == "/api/workspaces":
            return 200, json.dumps({"workspaces": [{"id": "ws1"}]}).encode()
        return 200, json.dumps({"items": [{"kind": "terminal", "terminal": cartao}]}).encode()
    return pedir


# ---- travas
casos = [
    ("nome certo, nao maestro", {"id": ID, "name": "Teste Jarvis", "isManager": False}, True),
    ("maestro com nome de teste", {"id": ID, "name": "Teste Jarvis", "isManager": True}, False),
    ("sem o campo isManager", {"id": ID, "name": "Teste Jarvis"}, False),
    ("isManager nulo", {"id": ID, "name": "Teste Jarvis", "isManager": None}, False),
    ("nome do Maestro", {"id": ID, "name": "Empresa · Maestro", "isManager": True}, False),
    ("nome parecido", {"id": ID, "name": "Teste Jarvis 2", "isManager": False}, False),
    ("nome com espaco no fim", {"id": ID, "name": "Teste Jarvis ", "isManager": False}, False),
    ("nome em outra caixa", {"id": ID, "name": "teste jarvis", "isManager": False}, False),
]
for rotulo, cartao, esperado in casos:
    try:
        w._terminal_de_teste(pedir_de_cartao(cartao), ID)
        aceitou = True
    except w.Falha:
        aceitou = False
    confere(f"trava [{rotulo}] aceitou={aceitou}", aceitou == esperado)
try:
    w._terminal_de_teste(pedir_de_cartao(casos[0][1]), "../../api/devices")
    confere("trava [id estranho]", False)
except w.Falha:
    confere("trava [id estranho] recusou", True)


# ---- Wire de mentira para enviar-teste
class Mundo:
    def __init__(self, papel="owner", chat_ligado=True, nome="Teste Jarvis", post_falha=False, troca_nome_depois=False):
        self.papel = papel
        self.chat_ligado = chat_ligado
        self.nome = nome
        self.post_falha = post_falha
        self.troca_nome_depois = troca_nome_depois
        self.posts = []
        self.puts = []
        self.leituras_de_feed = 0
        self.falas = [{"id": "velha", "role": "agent", "kind": "final", "text": "resposta antiga"}]
        self.passo = 0
        self.marca = None

    def pedir(self, metodo, caminho, corpo=None, tempo=5.0):
        if caminho == "/api/info":
            return 200, json.dumps({"role": self.papel}).encode()
        if caminho == "/api/workspaces":
            return 200, json.dumps({"workspaces": [{"id": "ws1"}]}).encode()
        if caminho.endswith("/feed"):
            self.leituras_de_feed += 1
            nome = self.nome
            if self.troca_nome_depois and self.leituras_de_feed >= 2:
                nome = "Empresa · Maestro"
            cartao = {"id": ID, "name": nome, "isManager": False, "isRunning": True, "status": "running"}
            if self.chat_ligado:
                cartao["chatPreview"] = {}
            return 200, json.dumps({"items": [{"kind": "terminal", "terminal": cartao}]}).encode()
        if caminho.endswith("/prompt") and metodo == "POST":
            self.posts.append(corpo)
            self.marca = corpo["clientMessageId"]
            if self.post_falha:
                raise w.Falha("tempo esgotado")
            return 200, b'{"ok":true}'
        if caminho.endswith("/chat") and metodo == "PUT":
            self.puts.append(corpo)
            self.chat_ligado = bool(corpo.get("enabled"))
            return 200, b'{"ok":true}'
        if caminho.endswith("/chat") and metodo == "GET":
            if self.marca and self.chat_ligado:
                self.passo += 1
                if self.passo == 1:
                    self.falas.append({"id": "u1", "role": "user", "kind": "message", "text": w.FRASE_TESTE,
                                       "clientMessageId": self.marca})
                elif self.passo == 2:
                    self.falas.append({"id": "a1", "role": "agent", "kind": "progress", "text": "pensando"})
                elif self.passo == 3:
                    self.falas.append({"id": "a2", "role": "agent", "kind": "final", "text": "recebido"})
            return 200, json.dumps({"status": "idle", "entries": self.falas}).encode()
        return 404, b'{"error":{"code":"notFound"}}'


class Relogio:
    def __init__(self):
        self.t = 0.0

    def monotonic(self):
        return self.t

    def sleep(self, s):
        self.t += s


class Args:
    terminal = ID
    porta = 7434


def rodar(comando, mundo, resposta="s"):
    relogio = Relogio()
    w._sessao = lambda args: mundo.pedir
    w.time.monotonic = relogio.monotonic
    w.time.sleep = relogio.sleep
    builtins_input = builtins.input
    builtins.input = lambda _="": resposta
    saida = io.StringIO()
    erro = None
    try:
        with redirect_stdout(saida):
            comando(Args())
    except w.Falha as e:
        erro = str(e)
    finally:
        builtins.input = builtins_input
    return saida.getvalue(), erro


m = Mundo()
texto, erro = rodar(w.cmd_enviar_teste, m)
confere("envio feliz: um POST so", len(m.posts) == 1)
confere("envio feliz: frase fixa", m.posts and m.posts[0]["text"] == w.FRASE_TESTE)
confere("envio feliz: resumo diz final sim", "resposta final a este envio=sim" in texto)
confere("envio feliz: resposta antiga nao contou antes da nova", "marca na conversa=sim" in texto and erro is None)

m = Mundo(chat_ligado=False)
texto, erro = rodar(w.cmd_enviar_teste, m)
confere("chat desligado: um POST so", len(m.posts) == 1)
confere("chat desligado: final velho NAO conta", "resposta final a este envio=não vi" in texto)

m = Mundo(papel="guest")
texto, erro = rodar(w.cmd_enviar_teste, m)
confere("so leitura: nenhum POST", len(m.posts) == 0 and erro is not None)

m = Mundo()
texto, erro = rodar(w.cmd_enviar_teste, m, resposta="n")
confere("resposta n: nenhum POST", len(m.posts) == 0 and "Nada foi enviado" in texto)

m = Mundo(troca_nome_depois=True)
texto, erro = rodar(w.cmd_enviar_teste, m)
confere("nome trocado durante a espera: nenhum POST", len(m.posts) == 0 and erro is not None)

m = Mundo(post_falha=True)
texto, erro = rodar(w.cmd_enviar_teste, m)
confere("POST com erro: um POST so e aviso de duvida", len(m.posts) == 1 and "NÃO SEI se a frase foi entregue" in texto)
confere("POST com erro: resumo impresso", "Resumo:" in texto)

m = Mundo(chat_ligado=False)
texto, erro = rodar(w.cmd_chat_ligar, m)
confere("chat-ligar: PUT com corpo exato", m.puts == [{"enabled": True}])
m = Mundo(chat_ligado=True)
texto, erro = rodar(w.cmd_chat_desligar, m)
confere("chat-desligar: PUT com corpo exato", m.puts == [{"enabled": False}])
m = Mundo(papel="guest")
texto, erro = rodar(w.cmd_chat_ligar, m)
confere("chat-ligar so leitura: nenhum PUT", m.puts == [] and erro is not None)

print("VEREDITO:", "TUDO OK" if not falhas else f"FALHAS: {falhas}")
sys.exit(0 if not falhas else 1)
