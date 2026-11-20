"""Testes da página (Task 15): leem os arquivos estáticos, sem navegador."""

import json
import re
import shutil
import subprocess
import unittest
from html.parser import HTMLParser
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent / "jarvis" / "web"

IDS = [
    "conversa", "entrada", "enviar", "parar", "faixa-simulacao", "confirmacao",
    "custo-dia", "custo-sessao", "painel-hoje", "painel-memoria",
    "lista-sempre", "sem-acesso",
]


def ler(nome):
    return (WEB / nome).read_text(encoding="utf-8")


class _Coletor(HTMLParser):
    """Junta as tags e atributos de index.html para os testes."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags = []  # (tag, {atributo: valor})

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, {k: (v or "") for k, v in attrs}))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)


def analisar_html():
    coletor = _Coletor()
    coletor.feed(ler("index.html"))
    coletor.close()
    return coletor.tags


class TestPagina(unittest.TestCase):
    def test_arquivos_existem(self):
        for nome in ("index.html", "app.js", "app.css"):
            caminho = WEB / nome
            self.assertTrue(caminho.is_file(), nome)
            self.assertGreater(caminho.stat().st_size, 0, nome)

    def test_html_sem_script_nem_estilo_embutido(self):
        tags = analisar_html()
        scripts = [a for t, a in tags if t == "script"]
        self.assertTrue(scripts, "a página precisa carregar o app.js")
        for atributos in scripts:
            self.assertEqual(atributos.get("src"), "/app.js")
        self.assertFalse([t for t, _ in tags if t == "style"], "tag <style>")
        for tag, atributos in tags:
            for nome in atributos:
                self.assertFalse(nome.lower().startswith("on"),
                                 f"atributo {nome} em <{tag}>")
                self.assertNotEqual(nome.lower(), "style",
                                    f"atributo style= em <{tag}>")

    def test_nada_vem_de_fora(self):
        for nome in ("index.html", "app.js", "app.css"):
            texto = ler(nome)
            for proibido in ("http://", "https://", "//cdn", "@import"):
                self.assertNotIn(proibido, texto, f"{proibido} em {nome}")
            for achado in re.finditer(r"url\(([^)]*)\)", texto):
                destino = achado.group(1).strip("\"' ")
                self.assertTrue(
                    destino.startswith(("data:", "#")) or destino == "",
                    f"url({destino}) em {nome}",
                )
            # nenhum src/href apontando para fora (começando por // ou esquema)
            for achado in re.finditer(r"""(?:src|href)\s*=\s*["']([^"']*)["']""",
                                      texto):
                destino = achado.group(1)
                self.assertTrue(
                    (destino.startswith("/") and not destino.startswith("//"))
                    or destino.startswith(("#", "data:")),
                    f"endereço {destino} em {nome}",
                )

    def test_pagina_nao_usa_sumidouros_de_html(self):
        js = ler("app.js")
        for proibido in ("innerHTML", "outerHTML", "insertAdjacentHTML",
                         "document.write", "eval(", "new Function",
                         "DOMParser", "srcdoc"):
            self.assertNotIn(proibido, js)

    def test_js_usa_text_content(self):
        self.assertIn("textContent", ler("app.js"))

    def test_token_sai_do_endereco(self):
        js = ler("app.js")
        for necessario in ("location.hash", "replaceState", "X-Jarvis-Token"):
            self.assertIn(necessario, js)
        self.assertIn("location.pathname", js)

    def test_token_nao_e_guardado(self):
        js = ler("app.js")
        for proibido in ("localStorage", "sessionStorage", "document.cookie",
                         "indexedDB"):
            self.assertNotIn(proibido, js)

    def test_ids_que_o_resto_usa(self):
        ids = {a.get("id") for _, a in analisar_html() if "id" in a}
        for esperado in IDS:
            self.assertIn(esperado, ids, f"falta id={esperado}")
        # e cada id aparece uma vez só
        lista = [a["id"] for _, a in analisar_html() if "id" in a]
        self.assertEqual(len(lista), len(set(lista)), "id repetido")

    def test_botao_parar_e_botao_de_verdade(self):
        tags = [t for t, a in analisar_html() if a.get("id") == "parar"]
        self.assertEqual(tags, ["button"])

    def test_atalho_de_teclado_da_parada(self):
        self.assertIn("Escape", ler("app.js"))

    def test_textos_em_portugues(self):
        tags = analisar_html()
        html_tag = [a for t, a in tags if t == "html"]
        self.assertEqual(html_tag[0].get("lang"), "pt-BR")
        html = ler("index.html")
        for palavra in ("Parar", "Confirmar", "Recusar"):
            self.assertIn(palavra, html)

    def test_espera_longa_com_recuo(self):
        js = ler("app.js")
        self.assertIn("/api/eventos?depois=", js)
        self.assertIn("setTimeout", js)

    def test_linha_de_ferramenta_mostra_a_frase(self):
        js = ler("app.js")
        self.assertRegex(js, r"\.frase\b")
        self.assertIn("ferramenta_fim", js)

    # --- testes adicionados -------------------------------------------------

    def test_pagina_declara_codificacao_e_largura(self):
        tags = analisar_html()
        metas = [a for t, a in tags if t == "meta"]
        self.assertTrue(any(a.get("charset", "").lower() == "utf-8"
                            for a in metas))
        self.assertTrue(any(a.get("name") == "viewport" for a in metas))

    def test_conversa_e_regiao_ao_vivo_educada(self):
        conversa = [a for _, a in analisar_html() if a.get("id") == "conversa"]
        self.assertEqual(conversa[0].get("aria-live"), "polite")

    def test_controles_tem_rotulo(self):
        tags = analisar_html()
        rotulados = {a["for"] for t, a in tags if t == "label" and "for" in a}
        entrada = [a for _, a in tags if a.get("id") == "entrada"][0]
        self.assertTrue(entrada.get("aria-label") or "entrada" in rotulados)

    def test_textos_fixos_do_contrato(self):
        html, js = ler("index.html"), ler("app.js")
        conjunto = html + js
        for frase in (
            "Abra o Jarvis pelo comando de iniciar: esta página precisa do "
            "código de acesso que ele gera.",
            "MODO SIMULAÇÃO — nada acontece de verdade",
            "CÉREBRO DE TESTE — as respostas não vêm do modelo de verdade",
            "O computador vai reiniciar ou desligar. Aperte Parar para cancelar.",
            "Sem contato com o Jarvis. Tentando de novo…",
            "Código de acesso inválido. Feche esta janela e abra o Jarvis de "
            "novo.",
            "O que você fez hoje?",
            "Reinício ou desligamento cancelado.",
            "Não consegui cancelar. Aperte Win+R e rode: shutdown /a",
            "Parado.",
        ):
            self.assertIn(frase, conjunto, frase)

    def test_rotas_do_contrato(self):
        js = ler("app.js")
        for rota in ("/api/estado", "/api/eventos?depois=", "/api/hoje",
                     "/api/memoria", "/api/mensagem", "/api/confirmar",
                     "/api/parar", "/api/simulacao", "/api/modo",
                     "/api/sempre/desfazer"):
            self.assertIn(rota, js, rota)
        self.assertIn("application/json", js)

    def test_tipos_de_evento_tratados(self):
        js = ler("app.js")
        for tipo in ("tarefa_inicio", "texto_delta", "texto_fim", "custo",
                     "ferramenta_inicio", "ferramenta_fim",
                     "confirmacao_pedida", "confirmacao_resolvida", "aviso",
                     "erro", "parado", "tarefa_fim", "estado"):
            self.assertIn(tipo, js, tipo)

    def test_css_tema_escuro_claro_e_largura_minima(self):
        css = ler("app.css")
        self.assertIn("prefers-color-scheme", css)
        self.assertIn("color-scheme", css)
        self.assertIn("360px", css)  # comentário/consulta de largura mínima

    def test_botao_parar_nao_rola_para_fora(self):
        css = ler("app.css")
        self.assertRegex(css, r"position:\s*(sticky|fixed)")

    # --- valores exatos do contrato ----------------------------------------

    def test_valores_exatos_do_contrato(self):
        js = ler("app.js")
        for texto in ("'R'", "'A'", "'V'", "aprovada", "recusada", "vencida",
                      "parada", "simulado", "a pessoa não confirmou",
                      "confirmação vencida", "modo observar",
                      "parado pela pessoa"):
            self.assertIn(texto, js, texto)
        # "cancel" sozinho aparece em "Reinício cancelado."; o que sai é o
        # casamento por trecho de palavra.
        for chute in ("negad", "expir", "|cancel", "cancel|", "recus|",
                      "risco === 'vermelho'", "pedido.risco || ''"):
            self.assertNotIn(chute, js, chute)
        self.assertNotIn("ferramentasRecusadas", js)
        self.assertNotIn("ferramentasSimuladas", js)

    def test_funcoes_puras_no_escopo_do_script(self):
        js = ler("app.js")
        self.assertRegex(js, r"(?m)^function palavraDoRisco\(")
        self.assertRegex(js, r"(?m)^function situacaoDaFerramenta\(")

    @unittest.skipUnless(shutil.which("node"), "node não está no PATH")
    def test_funcoes_puras_sob_node(self):
        js = ler("app.js")
        trechos = []
        for nome in ("palavraDoRisco", "situacaoDaFerramenta"):
            achado = re.search(r"(?ms)^function %s\(.*?^\}" % nome, js)
            self.assertIsNotNone(achado, nome)
            trechos.append(achado.group(0))
        programa = "\n".join(trechos) + """
const risco = {A: palavraDoRisco('A'), R: palavraDoRisco('R'),
               V: palavraDoRisco('V')};
const casos = [
  [true, 'simulado'], [true, 'ok'], [true, 'qualquer coisa'],
  [false, 'a pessoa não confirmou'], [false, 'confirmação vencida'],
  [false, 'modo observar: só leitura'], [false, 'parado pela pessoa'],
  [false, 'tarefa parado pela pessoa agora'], [false, 'simulado'],
  [false, 'falhou'], [false, ''], [true, 'modo observar'],
];
console.log(JSON.stringify({risco: risco,
  situacoes: casos.map(c => situacaoDaFerramenta(c[0], c[1]))}));
"""
        saida = subprocess.run([shutil.which("node"), "-e", programa],
                               capture_output=True, text=True, shell=False,
                               check=True, encoding="utf-8").stdout
        dados = json.loads(saida)
        self.assertEqual(dados["risco"],
                         {"A": "amarelo", "R": "vermelho", "V": "verde"})
        self.assertEqual(dados["situacoes"], [
            "simulado", "ok", "ok", "recusado", "recusado", "recusado",
            "parado", "parado", "erro", "erro", "erro", "ok"])

    # --- correções da onda final ---------------------------------------------

    def _rodar_no_node(self, nomes, programa):
        js = ler("app.js")
        trechos = []
        for nome in nomes:
            achado = re.search(r"(?ms)^function %s\(.*?^\}" % nome, js)
            self.assertIsNotNone(achado, nome)
            trechos.append(achado.group(0))
        saida = subprocess.run([shutil.which("node"), "-e", "\n".join(trechos) + "\n" + programa],
                               capture_output=True, text=True, shell=False,
                               check=True, encoding="utf-8").stdout
        return json.loads(saida)

    @staticmethod
    def _funcao_interna(nome):
        """O corpo de uma função de dentro do IIFE (indentada com dois espaços)."""
        achado = re.search(r"(?ms)^  (?:async )?function %s\(.*?^  \}" % nome, ler("app.js"))
        return achado.group(0) if achado else ""

    @unittest.skipUnless(shutil.which("node"), "node não está no PATH")
    def test_risco_desconhecido_cai_em_vermelho(self):
        dados = self._rodar_no_node(["palavraDoRisco"], """
console.log(JSON.stringify([palavraDoRisco('X'), palavraDoRisco(undefined), palavraDoRisco(''),
                            palavraDoRisco('A'), palavraDoRisco('V'), palavraDoRisco('R')]));
""")
        self.assertEqual(dados, ["vermelho", "vermelho", "vermelho", "amarelo", "verde", "vermelho"])

    @unittest.skipUnless(shutil.which("node"), "node não está no PATH")
    def test_pedido_de_parada_digitado(self):
        casos = {
            "Para tudo": True, "para": True, "PARE!": True, "Pare tudo.": True, "parar": True,
            "  para tudo  ": True, "Pára": True, "para tudo!!!": True, "para?": True, "pare  tudo": True,
            "para o carro": False, "parabéns": False, "não para": False, "": False, "pare de falar": False,
            "tudo": False, "para tudo e me diga": False,
        }
        dados = self._rodar_no_node(["ehPedidoDeParada"], "const casos = %s;\n"
                                    "console.log(JSON.stringify(casos.map(ehPedidoDeParada)));"
                                    % json.dumps(list(casos), ensure_ascii=False))
        self.assertEqual(dict(zip(casos, dados)), casos)

    def test_funcao_de_parada_no_escopo_do_script(self):
        self.assertRegex(ler("app.js"), r"(?m)^function ehPedidoDeParada\(")

    def test_enviar_mensagem_de_parada_chama_parar(self):
        corpo = self._funcao_interna("enviarMensagem")
        self.assertIn("ehPedidoDeParada(texto)", corpo)
        self.assertLess(corpo.index("ehPedidoDeParada(texto)"), corpo.index("/api/mensagem"))
        trecho = corpo[corpo.index("ehPedidoDeParada(texto)"):corpo.index("/api/mensagem")]
        self.assertIn("parar()", trecho)

    def test_cartao_novo_espera_antes_de_confirmar(self):
        js = ler("app.js")
        self.assertRegex(js, r"var ESPERA_CONFIRMAR_MS = 1000;")
        abrir = self._funcao_interna("abrirCartao")
        self.assertIn("cartao.confirmar.disabled = true;", abrir)
        self.assertIn("cartao.recusar.disabled = false;", abrir)          # recusar vale na hora
        espera = re.search(r"(?s)setTimeout\(function \(\) \{(.*?)\}, ESPERA_CONFIRMAR_MS\);", abrir)
        self.assertIsNotNone(espera, "Confirmar só é habilitado depois da espera")
        self.assertIn("cartaoAberto.id === ", espera.group(1))            # não habilita um cartão já trocado
        self.assertIn("cartao.confirmar.disabled = false;", espera.group(1))
        fora_da_espera = abrir.replace(espera.group(0), "")
        self.assertNotIn("cartao.confirmar.disabled = false;", fora_da_espera)
        responder = self._funcao_interna("responderCartao")
        self.assertRegex(responder, r"aprovado && Date\.now\(\) < cartaoAberto\.prontoEm")

    def test_resposta_nao_ok_ao_confirmar_devolve_os_botoes(self):
        responder = self._funcao_interna("responderCartao")
        ramo = re.search(r"(?s)if \(!r\.ok && r\.status !== 401\) \{(.*?)\n      \}", responder)
        self.assertIsNotNone(ramo)
        self.assertIn("linhaDeSistema('erro'", ramo.group(1))
        self.assertIn("cartao.recusar.disabled = false;", ramo.group(1))
        self.assertIn("cartao.confirmar.disabled = ", ramo.group(1))

    def test_parar_so_diz_cancelado_quando_o_servidor_confirma(self):
        js = ler("app.js")
        corpo = self._funcao_interna("parar")
        self.assertIn("reinicio_cancelado === true", corpo)
        self.assertIn("'Reinício ou desligamento cancelado.'", corpo)
        self.assertIn("'Não consegui cancelar. Aperte Win+R e rode: shutdown /a'", corpo)
        self.assertNotIn("'Reinício cancelado.'", js)

    def test_caixa_de_mensagem_aceita_o_que_o_servidor_aceita(self):
        entrada = [a for _, a in analisar_html() if a.get("id") == "entrada"][0]
        self.assertEqual(entrada.get("maxlength"), "4000")


if __name__ == "__main__":
    unittest.main()
