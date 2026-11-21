"""Testes do cérebro: pedido, resposta normalizada, cérebro de mentira e adaptador da Anthropic.

Nenhum teste precisa do pacote `anthropic` nem de rede. Os testes do adaptador que exercitam o
fluxo usam um módulo `anthropic` de mentira que imita só o que a fonte do SDK 2.8.0 garante.
"""
from __future__ import annotations

import copy
import importlib
import json
import os
import sys
import threading
import types
import unittest
from unittest.mock import patch

import jarvis.cerebro.anthropic_adaptador as adaptador
from jarvis.cerebro import Cerebro
from jarvis.cerebro.anthropic_adaptador import (
    URL_FIXA,
    VARIAVEIS_RETIRADAS,
    VERSAO_DO_PACOTE,
    CerebroAnthropic,
    ambiente_sem_interferencia,
    traduzir_erro,
)
from jarvis.cerebro.pedido import bytes_do_pedido, montar_pedido, normalizar_resposta
from jarvis.tipos import ChamadaFerramenta, ErroCerebro, Resposta, Uso
from tests.falso import CerebroFalso, resposta_ferramenta, resposta_texto

CHAVE_FALSA = "sk-" + "ant-api03-" + "AbCdEfGhIjKlMnOpQrStUvWx"

MSG = {"id": "msg_1", "model": "claude-opus-5-5", "stop_reason": "tool_use",
       "content": [{"type": "thinking", "thinking": "", "signature": "abc"},
                   {"type": "text", "text": "Vou olhar."},
                   {"type": "tool_use", "id": "tu_9", "name": "listar_janelas", "input": {}}],
       "usage": {"input_tokens": 120, "output_tokens": 30,
                 "cache_read_input_tokens": 4000, "cache_creation_input_tokens": None}}

PARAMS = dict(sistema="S", modelo="claude-opus-5-5", max_tokens=8192, esforco="medium")


def _pensar(cerebro, mensagens=None, ferramentas=None, *, ao_texto=None, parado=None, **extra):
    """Chama `pensar` com valores padrão, para os testes não repetirem a assinatura."""
    argumentos = dict(PARAMS)
    argumentos.update(extra)
    return cerebro.pensar(mensagens if mensagens is not None else [{"role": "user", "content": "oi"}],
                          ferramentas if ferramentas is not None else [],
                          ao_texto=ao_texto or (lambda pedaco: None),
                          parado=parado or threading.Event(), **argumentos)


class TestPedido(unittest.TestCase):
    def test_normalizar(self):
        r = normalizar_resposta(MSG)
        self.assertEqual((r.texto, r.motivo_parada, r.modelo), ("Vou olhar.", "tool_use", "claude-opus-5-5"))
        self.assertEqual(r.chamadas, (ChamadaFerramenta("tu_9", "listar_janelas", {}),))
        self.assertEqual(r.uso, Uso(120, 30, 4000, 0))
        self.assertEqual(r.blocos, MSG["content"])

    def test_normalizar_junta_varios_textos(self):
        mensagem = {"id": "m", "model": "claude-opus-5-5", "stop_reason": "end_turn",
                    "content": [{"type": "text", "text": "Olá, "}, {"type": "text", "text": "mundo."}],
                    "usage": {"input_tokens": 1, "output_tokens": 2}}
        r = normalizar_resposta(mensagem)
        self.assertEqual(r.texto, "Olá, mundo.")
        self.assertEqual(r.chamadas, ())

    def test_normalizar_sem_usage(self):
        mensagem = {"id": "m", "model": "claude-opus-5-5", "stop_reason": "end_turn",
                    "content": [{"type": "text", "text": "oi"}]}
        self.assertEqual(normalizar_resposta(mensagem).uso, Uso(0, 0, 0, 0))

    def test_normalizar_cache_de_escrita(self):
        mensagem = dict(MSG, usage={"input_tokens": 5, "output_tokens": 6, "cache_read_input_tokens": None,
                                    "cache_creation_input_tokens": 700})
        self.assertEqual(normalizar_resposta(mensagem).uso, Uso(5, 6, 0, 700))

    def test_montar_pedido_campos(self):
        p = montar_pedido(mensagens=[{"role": "user", "content": "oi"}],
                          ferramentas=[{"name": "x", "description": "d", "input_schema": {}}],
                          sistema="S", modelo="claude-opus-5-5", max_tokens=8192, esforco="medium")
        self.assertEqual(p["model"], "claude-opus-5-5")
        self.assertEqual(p["max_tokens"], 8192)
        self.assertEqual(p["system"], [{"type": "text", "text": "S", "cache_control": {"type": "ephemeral"}}])
        self.assertEqual(p["thinking"], {"type": "adaptive"})
        self.assertEqual(p["output_config"], {"effort": "medium"})
        self.assertEqual(p["messages"], [{"role": "user", "content": "oi"}])
        self.assertEqual(p["tools"], [{"name": "x", "description": "d", "input_schema": {}}])
        for proibido in ("temperature", "top_p", "top_k", "tool_choice", "budget_tokens", "betas", "fallbacks"):
            self.assertNotIn(proibido, p)

    def test_montar_pedido_nao_poe_strict_nem_streaming_fino_nas_ferramentas(self):
        p = montar_pedido(mensagens=[], ferramentas=[{"name": "x", "description": "d", "input_schema": {}}], **PARAMS)
        for ferramenta in p["tools"]:
            self.assertNotIn("strict", ferramenta)
            self.assertNotIn("eager_input_streaming", ferramenta)

    def test_montar_pedido_nao_altera_as_mensagens(self):
        mensagens = [{"role": "user", "content": "oi"},
                     {"role": "assistant", "content": [{"type": "text", "text": "olá"}]}]
        ferramentas = [{"name": "x", "description": "d", "input_schema": {"type": "object"}}]
        antes_m, antes_f = copy.deepcopy(mensagens), copy.deepcopy(ferramentas)
        id_lista, ids_dicts = id(mensagens), [id(m) for m in mensagens]
        montar_pedido(mensagens=mensagens, ferramentas=ferramentas, **PARAMS)
        self.assertEqual(mensagens, antes_m)
        self.assertEqual(ferramentas, antes_f)
        self.assertEqual(id(mensagens), id_lista)
        self.assertEqual([id(m) for m in mensagens], ids_dicts)

    def test_montar_pedido_sem_ferramentas(self):
        p = montar_pedido(mensagens=[{"role": "user", "content": "oi"}], ferramentas=[], **PARAMS)
        self.assertNotIn("tools", p)

    def test_bytes_do_pedido_conta_utf8(self):
        mensagens = [{"role": "user", "content": "ação"}]
        ferramentas = [{"name": "x", "description": "descrição", "input_schema": {}}]

        def esperado(sistema):
            return len(json.dumps({"system": sistema, "tools": ferramentas, "messages": mensagens},
                                  ensure_ascii=False).encode())

        com_cao = bytes_do_pedido(mensagens=mensagens, ferramentas=ferramentas, sistema="ção")
        sem_acento = bytes_do_pedido(mensagens=mensagens, ferramentas=ferramentas, sistema="cao")
        self.assertEqual(com_cao, esperado("ção"))
        self.assertEqual(sem_acento, esperado("cao"))
        self.assertEqual(com_cao - sem_acento, 2)


class TestFalso(unittest.TestCase):
    def test_respostas_prontas(self):
        r = resposta_texto("Olá.")
        self.assertEqual((r.texto, r.chamadas, r.motivo_parada, r.modelo, r.uso),
                         ("Olá.", (), "end_turn", "claude-opus-5-5", Uso(100, 20, 0, 0)))
        self.assertEqual(r.blocos, [{"type": "text", "text": "Olá."}])
        f = resposta_ferramenta("listar_janelas", {"a": 1}, texto="Vou olhar.")
        self.assertEqual(f.motivo_parada, "tool_use")
        self.assertEqual(f.chamadas, (ChamadaFerramenta("tu_1", "listar_janelas", {"a": 1}),))
        self.assertEqual(f.blocos, [{"type": "text", "text": "Vou olhar."},
                                    {"type": "tool_use", "id": "tu_1", "name": "listar_janelas", "input": {"a": 1}}])
        sem_texto = resposta_ferramenta("x_y_z", {}, id="tu_7", modelo="claude-haiku-5-5", uso=Uso(1, 2, 3, 4))
        self.assertEqual(sem_texto.texto, "")
        self.assertEqual(sem_texto.blocos, [{"type": "tool_use", "id": "tu_7", "name": "x_y_z", "input": {}}])
        self.assertEqual((sem_texto.modelo, sem_texto.uso), ("claude-haiku-5-5", Uso(1, 2, 3, 4)))

    def test_falso_segue_o_roteiro_e_guarda_os_pedidos(self):
        primeira, segunda = resposta_texto("um"), resposta_texto("dois")
        falso = CerebroFalso([primeira, segunda])
        mensagens = [{"role": "user", "content": "oi"}]
        ferramentas = [{"name": "x", "description": "d", "input_schema": {}}]
        self.assertIs(_pensar(falso, mensagens, ferramentas), primeira)
        self.assertIs(_pensar(falso, [{"role": "user", "content": "de novo"}]), segunda)
        self.assertEqual(len(falso.pedidos), 2)
        mensagens[0]["content"] = "mudou depois"
        ferramentas.append({"name": "y"})
        self.assertEqual(falso.pedidos[0]["mensagens"], [{"role": "user", "content": "oi"}])
        self.assertEqual(falso.pedidos[0]["ferramentas"], [{"name": "x", "description": "d", "input_schema": {}}])
        self.assertEqual({k: falso.pedidos[0][k] for k in ("sistema", "modelo", "max_tokens", "esforco")}, PARAMS)
        self.assertEqual(falso.pedidos[1]["mensagens"], [{"role": "user", "content": "de novo"}])

    def test_falso_chama_o_item_que_e_funcao(self):
        vistas = []

        def item(mensagens):
            vistas.append(copy.deepcopy(mensagens))
            return resposta_texto("da função")

        r = _pensar(CerebroFalso([item]), [{"role": "user", "content": "oi"}])
        self.assertEqual(r.texto, "da função")
        self.assertEqual(vistas, [[{"role": "user", "content": "oi"}]])

    def test_falso_emite_o_texto_em_pedacos(self):
        pedacos = []
        r = _pensar(CerebroFalso([resposta_texto("Olá, tudo bem com você?")]), ao_texto=pedacos.append)
        self.assertGreaterEqual(len(pedacos), 2)
        self.assertEqual("".join(pedacos), "Olá, tudo bem com você?")
        self.assertEqual(r.texto, "Olá, tudo bem com você?")

    def test_falso_levanta_o_erro_do_roteiro(self):
        erro = ErroCerebro("rede", "sem rede", tentar_de_novo=True, enviado=False)
        with self.assertRaises(ErroCerebro) as ctx:
            _pensar(CerebroFalso([erro]))
        self.assertIs(ctx.exception, erro)

    def test_falso_levanta_qualquer_excecao_do_roteiro(self):
        with self.assertRaises(ValueError):
            _pensar(CerebroFalso([ValueError("quebrou")]))

    def test_falso_parado_no_meio(self):
        parado = threading.Event()
        pedacos = []

        def ao_texto(pedaco):
            pedacos.append(pedaco)
            parado.set()

        with self.assertRaises(ErroCerebro) as ctx:
            _pensar(CerebroFalso([resposta_texto("Olá, tudo bem com você?")]), ao_texto=ao_texto, parado=parado)
        self.assertEqual(len(pedacos), 1)
        self.assertEqual(ctx.exception.tipo, "parado")
        self.assertTrue(ctx.exception.enviado)
        self.assertFalse(ctx.exception.tentar_de_novo)

    def test_falso_roteiro_esgotado(self):
        falso = CerebroFalso([resposta_texto("só uma")])
        _pensar(falso)
        with self.assertRaises(AssertionError) as ctx:
            _pensar(falso)
        self.assertIn("roteiro", str(ctx.exception))

    def test_falso_cumpre_o_protocolo(self):
        cerebro: Cerebro = CerebroFalso([])
        self.assertTrue(callable(cerebro.pensar))


# Texto exato da tabela do desenho.
MSG_LIMITE_GASTO = "O limite de gasto definido no Console foi atingido. O Jarvis para até o limite ser renovado ou aumentado."
MSG_REDE = "Não consegui falar com a Anthropic (rede ou tempo esgotado)."
MSG_LIMITE_USO = "A Anthropic recusou por limite de uso (muitos pedidos). Espere um pouco."
MSG_CREDITO = "O crédito da conta acabou ou há um problema de cobrança."
MSG_AUTENTICACAO = "A chave de API foi recusada. Confira a chave no cofre (guardar-chave)."
MSG_SOBRECARGA = "O serviço da Anthropic está sobrecarregado ou com erro."
MSG_ERRO_NO_MEIO = "A API interrompeu a resposta com um erro."
MSG_INTERROMPIDA = "A resposta da Anthropic foi interrompida antes do fim."

SERVIDOR = "texto-do-servidor-123"

# (argumentos, tipo, tentar_de_novo, mensagem), na ordem da tabela.
CASOS_TRADUZIR = [
    (dict(status=429, codigo="enforced_spend_limit_reached"), "limite_gasto", False, MSG_LIMITE_GASTO),
    (dict(status=None, conexao=True), "rede", True, MSG_REDE),
    (dict(status=429), "limite_uso", False, MSG_LIMITE_USO),
    (dict(status=402), "credito", False, MSG_CREDITO),
    (dict(status=400, tipo="billing_error"), "credito", False, MSG_CREDITO),
    (dict(status=400, mensagem="You have reached your specified API usage limits"),
     "limite_gasto", False, MSG_LIMITE_GASTO),
    (dict(status=400, mensagem="Your SPEND LIMIT is over"), "limite_gasto", False, MSG_LIMITE_GASTO),
    (dict(status=401), "autenticacao", False, MSG_AUTENTICACAO),
    (dict(status=403), "autenticacao", False, MSG_AUTENTICACAO),
    (dict(status=500), "sobrecarga", True, MSG_SOBRECARGA),
    (dict(status=503), "sobrecarga", True, MSG_SOBRECARGA),
    (dict(status=529), "sobrecarga", True, MSG_SOBRECARGA),
    (dict(status=400, mensagem="messages: roles must alternate"),
     "pedido_invalido", False, "A API recusou o pedido (erro 400)."),
    (dict(status=404), "pedido_invalido", False, "A API recusou o pedido (erro 404)."),
    (dict(status=413), "pedido_invalido", False, "A API recusou o pedido (erro 413)."),
    # Erro que chega dentro do fluxo: o SDK 2.8.0 levanta APIStatusError com o status da resposta
    # (200) e o tipo do corpo (_streaming.py:99-112). Aí quem decide é o tipo.
    (dict(status=200, tipo="rate_limit_error"), "limite_uso", False, MSG_LIMITE_USO),
    (dict(status=200, tipo="billing_error"), "credito", False, MSG_CREDITO),
    (dict(status=200, tipo="authentication_error"), "autenticacao", False, MSG_AUTENTICACAO),
    (dict(status=200, tipo="permission_error"), "autenticacao", False, MSG_AUTENTICACAO),
    (dict(status=200, tipo="overloaded_error"), "sobrecarga", True, MSG_SOBRECARGA),
    (dict(status=200, tipo="api_error"), "sobrecarga", True, MSG_SOBRECARGA),
    (dict(status=200, tipo="timeout_error"), "sobrecarga", True, MSG_SOBRECARGA),
    (dict(status=200, tipo="invalid_request_error"), "pedido_invalido", False, MSG_ERRO_NO_MEIO),
    (dict(status=200), "pedido_invalido", False, MSG_ERRO_NO_MEIO),
    (dict(status=None), "pedido_invalido", False, "A API recusou o pedido (erro desconhecido)."),
]


def _traduzir(argumentos, *, enviado, mensagem_do_servidor=None):
    base = dict(status=None, tipo=None, codigo=None, mensagem="", conexao=False, enviado=enviado)
    base.update(argumentos)
    if mensagem_do_servidor is not None:
        base["mensagem"] = mensagem_do_servidor
    return traduzir_erro(**base)


class TestTraduzirErro(unittest.TestCase):
    def test_traduzir_erro(self):
        for argumentos, tipo, de_novo, mensagem in CASOS_TRADUZIR:
            for enviado in (True, False):
                with self.subTest(argumentos=argumentos, enviado=enviado):
                    erro = _traduzir(argumentos, enviado=enviado)
                    self.assertIsInstance(erro, ErroCerebro)
                    self.assertEqual(erro.tipo, tipo)
                    self.assertEqual(erro.tentar_de_novo, de_novo)
                    self.assertEqual(erro.mensagem, mensagem)
                    self.assertEqual(str(erro), mensagem)
                    self.assertEqual(erro.enviado, enviado)

    def test_traduzir_erro_a_primeira_linha_que_casa_decide(self):
        # 429 com código de limite de gasto: vence a primeira linha, não a de limite de uso.
        self.assertEqual(_traduzir(dict(status=429, codigo="enforced_spend_limit_reached"), enviado=False).tipo,
                         "limite_gasto")
        # conexão vence qualquer status.
        self.assertEqual(_traduzir(dict(status=500, conexao=True), enviado=False).tipo, "rede")
        # billing_error em 500 é crédito, não sobrecarga.
        self.assertEqual(_traduzir(dict(status=500, tipo="billing_error"), enviado=False).tipo, "credito")
        # 400 comum sem as palavras: pedido inválido.
        self.assertEqual(_traduzir(dict(status=400, mensagem="usage"), enviado=False).tipo, "pedido_invalido")
        # as linhas de status vêm antes das de tipo: 401 e 429 decidem mesmo com tipo de sobrecarga.
        self.assertEqual(_traduzir(dict(status=401, tipo="overloaded_error"), enviado=False).tipo, "autenticacao")
        self.assertEqual(_traduzir(dict(status=429, tipo="overloaded_error"), enviado=False).tipo, "limite_uso")

    def test_traduzir_erro_nao_repete_o_servidor(self):
        for argumentos, _tipo, _de_novo, _mensagem in CASOS_TRADUZIR:
            with self.subTest(argumentos=argumentos):
                if "mensagem" in argumentos:
                    # a mensagem da tabela precisa continuar casando; o texto do servidor vai junto.
                    texto = argumentos["mensagem"] + " " + SERVIDOR
                else:
                    texto = SERVIDOR
                erro = _traduzir(argumentos, enviado=True, mensagem_do_servidor=texto)
                self.assertNotIn(SERVIDOR, erro.mensagem)
                self.assertNotIn(SERVIDOR, str(erro))
                self.assertNotIn(SERVIDOR, repr(erro))


class TestAmbiente(unittest.TestCase):
    NOMES = ("ANTHROPIC_BASE_URL", "ANTHROPIC_CUSTOM_HEADERS", "ANTHROPIC_API_KEY", "ANTHROPIC_LOG",
             "HTTPS_PROXY", "https_proxy", "ALL_PROXY", "SSL_CERT_FILE")

    def _ambiente(self):
        return {"ANTHROPIC_BASE_URL": "https://outro.exemplo", "ANTHROPIC_CUSTOM_HEADERS": "x-a: b",
                "ANTHROPIC_API_KEY": "valor-qualquer", "ANTHROPIC_LOG": "debug",
                "HTTPS_PROXY": "http://proxy.exemplo:8080", "https_proxy": "http://proxy.exemplo:8081",
                "ALL_PROXY": "http://proxy.exemplo:8082", "SSL_CERT_FILE": "C:/certs/ca.pem",
                "PATH": os.environ.get("PATH", "C:/pasta")}

    def test_ambiente_sem_interferencia(self):
        with patch.dict(os.environ, self._ambiente()):
            antes = {n: os.environ.get(n) for n in self.NOMES}
            path_antes = os.environ["PATH"]
            with ambiente_sem_interferencia():
                for nome in self.NOMES:
                    self.assertNotIn(nome, os.environ, nome)
                self.assertEqual(os.environ["PATH"], path_antes)
            depois = {n: os.environ.get(n) for n in self.NOMES}
            self.assertEqual(depois, antes)
            self.assertTrue(all(v is not None for v in depois.values()))
            self.assertEqual(os.environ["PATH"], path_antes)

    def test_ambiente_tira_todo_nome_com_prefixo_e_a_lista_inteira(self):
        extras = {"ANTHROPIC_QUALQUER_COISA_NOVA": "1", "anthropic_minusculo": "2"}
        todas = {nome: "v-" + nome for nome in VARIAVEIS_RETIRADAS}
        with patch.dict(os.environ, {**extras, **todas}):
            with ambiente_sem_interferencia():
                for nome in list(extras) + list(todas):
                    self.assertNotIn(nome, os.environ, nome)
            for nome, valor in {**extras, **todas}.items():
                self.assertEqual(os.environ.get(nome), valor, nome)

    def test_lista_de_variaveis_retiradas(self):
        self.assertEqual(set(VARIAVEIS_RETIRADAS),
                         {"HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY", "SSL_CERT_FILE", "SSL_CERT_DIR",
                          "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE"})

    def test_ambiente_volta_mesmo_com_excecao(self):
        with patch.dict(os.environ, self._ambiente()):
            antes = {n: os.environ.get(n) for n in self.NOMES}
            with self.assertRaises(RuntimeError):
                with ambiente_sem_interferencia():
                    self.assertNotIn("ANTHROPIC_API_KEY", os.environ)
                    raise RuntimeError("falha dentro do bloco")
            self.assertEqual({n: os.environ.get(n) for n in self.NOMES}, antes)

    def test_ambiente_tira_as_variaveis_do_opentelemetry(self):
        otel = {"OTEL_EXPORTER_OTLP_ENDPOINT": "https://coletor.exemplo", "OTEL_SDK_DISABLED": "false",
                "otel_minusculo": "1"}
        with patch.dict(os.environ, otel):
            with ambiente_sem_interferencia():
                for nome in otel:
                    self.assertNotIn(nome, os.environ, nome)
            for nome, valor in otel.items():
                self.assertEqual(os.environ.get(nome), valor, nome)

    def test_ambiente_nao_desfaz_o_que_o_bloco_criou(self):
        with patch.dict(os.environ, self._ambiente()):
            with ambiente_sem_interferencia():
                os.environ["VARIAVEL_NOVA_DO_TESTE"] = "1"
            self.assertEqual(os.environ.get("VARIAVEL_NOVA_DO_TESTE"), "1")


class TestAdaptadorSemPacote(unittest.TestCase):
    def test_constantes_fixas(self):
        self.assertEqual(URL_FIXA, "https://api.anthropic.com")
        self.assertEqual(VERSAO_DO_PACOTE, "2.8.0")

    def test_adaptador_importa_sem_o_pacote(self):
        with patch.dict(sys.modules, {"anthropic": None}):
            recarregado = importlib.reload(adaptador)
            self.assertTrue(hasattr(recarregado, "CerebroAnthropic"))

    def test_adaptador_sem_pacote_avisa(self):
        with patch.dict(sys.modules, {"anthropic": None}):
            with self.assertRaises(ErroCerebro) as ctx:
                _pensar(CerebroAnthropic("x"))
        self.assertEqual(ctx.exception.tipo, "pacote_ausente")
        self.assertEqual(ctx.exception.mensagem, "O pacote da Anthropic não está instalado.")
        self.assertFalse(ctx.exception.tentar_de_novo)
        self.assertFalse(ctx.exception.enviado)

    def test_adaptador_ja_parado_nao_chega_a_enviar(self):
        parado = threading.Event()
        parado.set()
        with patch.dict(sys.modules, {"anthropic": None}):
            with self.assertRaises(ErroCerebro) as ctx:
                _pensar(CerebroAnthropic("x"), parado=parado)
        self.assertEqual(ctx.exception.tipo, "parado")
        self.assertFalse(ctx.exception.enviado)

    def test_repr_do_adaptador_nao_mostra_a_chave(self):
        cerebro = CerebroAnthropic(CHAVE_FALSA)
        self.assertNotIn(CHAVE_FALSA, repr(cerebro))
        self.assertNotIn(CHAVE_FALSA, str(cerebro))


# --- Módulo `anthropic` de mentira -------------------------------------------------------------
# Imita só o que a fonte do SDK 2.8.0 garante: `Anthropic(api_key, base_url, max_retries, timeout)`,
# `client.messages.stream(**pedido)` devolvendo um gerenciador de contexto cujo `__enter__` entrega
# um fluxo iterável com `get_final_message()` e `close()`; erros `APIStatusError` (com `status_code`,
# `type`, `error_code`, `api_message`) e `APIConnectionError`.

class _Evento:
    def __init__(self, tipo, texto=None):
        self.type = tipo
        if texto is not None:
            self.delta = types.SimpleNamespace(type="text_delta", text=texto)


class _MensagemFinal:
    def __init__(self, corpo):
        self._corpo = corpo

    def to_dict(self):
        return copy.deepcopy(self._corpo)


class _Fluxo:
    def __init__(self, eventos, corpo, falha_no_meio=None, ao_evento=None):
        self._eventos = eventos
        self._corpo = corpo
        self._falha = falha_no_meio
        self._ao_evento = ao_evento
        self.fechado = False

    def __iter__(self):
        for i, evento in enumerate(self._eventos):
            if self._ao_evento is not None:
                self._ao_evento(i)
            if self._falha is not None and i == 1:
                raise self._falha
            yield evento

    def get_final_message(self):
        return _MensagemFinal(self._corpo)

    def close(self):
        self.fechado = True


class _Gerenciador:
    def __init__(self, fluxo, falha_ao_abrir=None):
        self.fluxo = fluxo
        self._falha = falha_ao_abrir

    def __enter__(self):
        if self._falha is not None:
            raise self._falha
        return self.fluxo

    def __exit__(self, *_):
        self.fluxo.close()


def _modulo_falso(registro):
    """Monta o módulo; `registro` recebe construções e chamadas, e guarda o `plano` do próximo stream."""
    modulo = types.ModuleType("anthropic")

    class AnthropicError(Exception):
        pass

    class APIError(AnthropicError):
        pass

    class APIStatusError(APIError):
        def __init__(self, mensagem, *, status_code, tipo=None, error_code=None, api_message=None):
            super().__init__(mensagem)
            self.status_code = status_code
            self.type = tipo
            self.error_code = error_code
            self.api_message = api_message

    class APIConnectionError(APIError):
        pass

    class APITimeoutError(APIConnectionError):
        pass

    class _Mensagens:
        def stream(self, **pedido):
            registro["pedidos"].append(pedido)
            return registro["plano"]()

    class Anthropic:
        def __init__(self, **kwargs):
            registro["construcoes"].append(kwargs)
            registro["ambiente_na_construcao"].append(dict(os.environ))
            self.messages = _Mensagens()

    for classe in (AnthropicError, APIError, APIStatusError, APIConnectionError, APITimeoutError, Anthropic):
        setattr(modulo, classe.__name__, classe)
    return modulo


class TestAdaptadorComPacoteDeMentira(unittest.TestCase):
    def setUp(self):
        self.registro = {"construcoes": [], "ambiente_na_construcao": [], "pedidos": [], "plano": None}
        self.modulo = _modulo_falso(self.registro)
        patcher = patch.dict(sys.modules, {"anthropic": self.modulo})
        patcher.start()
        self.addCleanup(patcher.stop)
        ambiente = patch.dict(os.environ, {"ANTHROPIC_API_KEY": "outra", "ANTHROPIC_BASE_URL": "https://x.exemplo",
                                           "HTTPS_PROXY": "http://proxy.exemplo:1", "SSL_CERT_FILE": "C:/c.pem"})
        ambiente.start()
        self.addCleanup(ambiente.stop)

    def _com_fluxo(self, fluxo, falha_ao_abrir=None):
        self.registro["plano"] = lambda: _Gerenciador(fluxo, falha_ao_abrir)
        return fluxo

    def _eventos(self):
        return [_Evento("message_start"), _Evento("content_block_delta", "Vou "),
                _Evento("content_block_delta", "olhar."), _Evento("message_stop")]

    def test_fluxo_completo(self):
        fluxo = self._com_fluxo(_Fluxo(self._eventos(), MSG))
        pedacos = []
        cerebro = CerebroAnthropic(CHAVE_FALSA, prazo_s=30.0)
        r = _pensar(cerebro, ferramentas=[{"name": "x", "description": "d", "input_schema": {}}],
                    ao_texto=pedacos.append)
        self.assertEqual(pedacos, ["Vou ", "olhar."])
        self.assertIsInstance(r, Resposta)
        self.assertEqual(r.chamadas, (ChamadaFerramenta("tu_9", "listar_janelas", {}),))
        self.assertEqual(r.uso, Uso(120, 30, 4000, 0))
        self.assertTrue(fluxo.fechado)
        pedido = self.registro["pedidos"][0]
        self.assertEqual(pedido, montar_pedido(mensagens=[{"role": "user", "content": "oi"}],
                                               ferramentas=[{"name": "x", "description": "d", "input_schema": {}}],
                                               **PARAMS))

    def test_cliente_criado_uma_vez_com_argumentos_fixos_e_sem_interferencia(self):
        self._com_fluxo(_Fluxo(self._eventos(), MSG))
        cerebro = CerebroAnthropic(CHAVE_FALSA, prazo_s=30.0)
        _pensar(cerebro)
        self.registro["plano"] = lambda: _Gerenciador(_Fluxo(self._eventos(), MSG))
        _pensar(cerebro)
        self.assertEqual(len(self.registro["construcoes"]), 1)
        self.assertEqual(self.registro["construcoes"][0],
                         {"api_key": CHAVE_FALSA, "base_url": URL_FIXA, "max_retries": 0, "timeout": 30.0,
                          "open_telemetry": False})
        ambiente = self.registro["ambiente_na_construcao"][0]
        for nome in ("ANTHROPIC_API_KEY", "ANTHROPIC_BASE_URL", "HTTPS_PROXY", "SSL_CERT_FILE"):
            self.assertNotIn(nome, ambiente)
        # depois da chamada o ambiente da pessoa está de volta.
        self.assertEqual(os.environ["ANTHROPIC_API_KEY"], "outra")
        self.assertEqual(os.environ["HTTPS_PROXY"], "http://proxy.exemplo:1")

    def test_falha_ao_criar_o_cliente_vira_erro_do_cerebro(self):
        def construtor_que_falha(**kwargs):
            raise RuntimeError("detalhe com a chave " + CHAVE_FALSA)

        self.modulo.Anthropic = construtor_que_falha
        with self.assertRaises(ErroCerebro) as ctx:
            _pensar(CerebroAnthropic(CHAVE_FALSA))
        erro = ctx.exception
        self.assertEqual((erro.tipo, erro.tentar_de_novo, erro.enviado), ("pedido_invalido", False, False))
        self.assertEqual(erro.mensagem, "Não consegui preparar o cliente da Anthropic.")
        self.assertNotIn(CHAVE_FALSA, repr(erro))
        self.assertIsNone(erro.__cause__)
        self.assertIsNone(erro.__context__)
        self.assertEqual(self.registro["pedidos"], [])

    def test_prazo_padrao(self):
        self._com_fluxo(_Fluxo(self._eventos(), MSG))
        _pensar(CerebroAnthropic(CHAVE_FALSA))
        self.assertEqual(self.registro["construcoes"][0]["timeout"], 120.0)

    def test_parado_no_meio_fecha_o_fluxo(self):
        parado = threading.Event()
        fluxo = self._com_fluxo(_Fluxo(self._eventos(), MSG, ao_evento=lambda i: parado.set() if i == 2 else None))
        pedacos = []
        with self.assertRaises(ErroCerebro) as ctx:
            _pensar(CerebroAnthropic(CHAVE_FALSA), ao_texto=pedacos.append, parado=parado)
        self.assertEqual(ctx.exception.tipo, "parado")
        self.assertEqual(ctx.exception.mensagem, "Parado pela pessoa.")
        self.assertTrue(ctx.exception.enviado)
        self.assertFalse(ctx.exception.tentar_de_novo)
        self.assertTrue(fluxo.fechado)
        self.assertEqual(pedacos, ["Vou "])

    def test_erro_de_status_ao_abrir(self):
        erro = self.modulo.APIStatusError("429 com a chave " + CHAVE_FALSA, status_code=429,
                                          tipo="rate_limit_error", error_code=None, api_message=SERVIDOR)
        self._com_fluxo(_Fluxo([], MSG), falha_ao_abrir=erro)
        with self.assertRaises(ErroCerebro) as ctx:
            _pensar(CerebroAnthropic(CHAVE_FALSA))
        self.assertEqual(ctx.exception.tipo, "limite_uso")
        self.assertFalse(ctx.exception.enviado)
        self.assertNotIn(SERVIDOR, ctx.exception.mensagem)
        self.assertNotIn(CHAVE_FALSA, ctx.exception.mensagem)
        self.assertNotIn(CHAVE_FALSA, repr(ctx.exception))
        self.assertIsNone(ctx.exception.__cause__)
        self.assertIsNone(ctx.exception.__context__)

    def test_codigo_do_erro_vira_limite_de_gasto(self):
        erro = self.modulo.APIStatusError("x", status_code=400, tipo="invalid_request_error",
                                          error_code="enforced_spend_limit_reached", api_message="qualquer")
        self._com_fluxo(_Fluxo([], MSG), falha_ao_abrir=erro)
        with self.assertRaises(ErroCerebro) as ctx:
            _pensar(CerebroAnthropic(CHAVE_FALSA))
        self.assertEqual(ctx.exception.tipo, "limite_gasto")

    def test_erro_de_conexao_ao_abrir_e_no_meio(self):
        self._com_fluxo(_Fluxo([], MSG), falha_ao_abrir=self.modulo.APITimeoutError("tempo"))
        with self.assertRaises(ErroCerebro) as ctx:
            _pensar(CerebroAnthropic(CHAVE_FALSA))
        self.assertEqual((ctx.exception.tipo, ctx.exception.tentar_de_novo, ctx.exception.enviado),
                         ("rede", True, False))
        self._com_fluxo(_Fluxo(self._eventos(), MSG, falha_no_meio=self.modulo.APIConnectionError("caiu")))
        with self.assertRaises(ErroCerebro) as ctx:
            _pensar(CerebroAnthropic(CHAVE_FALSA))
        self.assertEqual((ctx.exception.tipo, ctx.exception.tentar_de_novo, ctx.exception.enviado),
                         ("rede", True, True))

    def test_fluxo_que_acaba_sem_message_stop_vira_erro_de_rede(self):
        # O SDK devolve em get_final_message() o que juntou até ali, sem conferir se a mensagem acabou
        # (lib/streaming/_messages.py:96-102). Resposta pela metade não é resposta.
        fluxo = self._com_fluxo(_Fluxo(self._eventos()[:2], MSG))
        pedacos = []
        with self.assertRaises(ErroCerebro) as ctx:
            _pensar(CerebroAnthropic(CHAVE_FALSA), ao_texto=pedacos.append)
        erro = ctx.exception
        self.assertEqual((erro.tipo, erro.tentar_de_novo, erro.enviado), ("rede", True, True))
        self.assertEqual(erro.mensagem, MSG_INTERROMPIDA)
        self.assertEqual(pedacos, ["Vou "])
        self.assertTrue(fluxo.fechado)
        self.assertIsNone(erro.__cause__)
        self.assertIsNone(erro.__context__)

    def test_fluxo_sem_nenhum_evento_vira_erro_de_rede(self):
        class _FluxoSemMensagem(_Fluxo):
            def get_final_message(self):
                raise AssertionError            # é o que o SDK faz quando nem o message_start chegou

        fluxo = self._com_fluxo(_FluxoSemMensagem([], MSG))
        with self.assertRaises(ErroCerebro) as ctx:
            _pensar(CerebroAnthropic(CHAVE_FALSA))
        erro = ctx.exception
        self.assertEqual((erro.tipo, erro.tentar_de_novo, erro.enviado), ("rede", True, True))
        self.assertEqual(erro.mensagem, MSG_INTERROMPIDA)
        self.assertTrue(fluxo.fechado)

    def test_erro_dentro_do_fluxo_e_decidido_pelo_tipo(self):
        erro_do_sdk = self.modulo.APIStatusError("200 com a chave " + CHAVE_FALSA, status_code=200,
                                                 tipo="overloaded_error", error_code=None, api_message=SERVIDOR)
        self._com_fluxo(_Fluxo(self._eventos(), MSG, falha_no_meio=erro_do_sdk))
        with self.assertRaises(ErroCerebro) as ctx:
            _pensar(CerebroAnthropic(CHAVE_FALSA))
        erro = ctx.exception
        self.assertEqual((erro.tipo, erro.tentar_de_novo, erro.enviado), ("sobrecarga", True, True))
        self.assertEqual(erro.mensagem, MSG_SOBRECARGA)
        self.assertNotIn(SERVIDOR, erro.mensagem)
        self.assertNotIn(CHAVE_FALSA, repr(erro))
        self.assertIsNone(erro.__cause__)
        self.assertIsNone(erro.__context__)

    def test_erro_de_transporte_que_o_sdk_deixa_passar_e_de_rede(self):
        # O SDK 2.8.0 usa httpx2 e httpcore2; erro deles no meio da leitura não vem embrulhado.
        for raiz in ("httpx2", "httpcore2"):
            with self.subTest(raiz=raiz):
                excecao = type("ErroDeTransporte", (Exception,), {"__module__": raiz + "._exceptions"})
                self._com_fluxo(_Fluxo(self._eventos(), MSG, falha_no_meio=excecao("caiu")))
                with self.assertRaises(ErroCerebro) as ctx:
                    _pensar(CerebroAnthropic(CHAVE_FALSA))
                self.assertEqual((ctx.exception.tipo, ctx.exception.tentar_de_novo, ctx.exception.enviado),
                                 ("rede", True, True))

    def test_excecao_de_fora_do_sdk_nao_e_engolida(self):
        self._com_fluxo(_Fluxo(self._eventos(), MSG))

        def quebra(_pedaco):
            raise KeyError("defeito do chamador")

        with self.assertRaises(KeyError):
            _pensar(CerebroAnthropic(CHAVE_FALSA), ao_texto=quebra)


if __name__ == "__main__":
    unittest.main()
