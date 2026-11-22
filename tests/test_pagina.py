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



# --- A página do Maestro (Tarefa 8) ---------------------------------------------

# Um DOM de mentira, só com o que o app.js usa, para rodar a página inteira sob node.
_PRELUDIO_NODE = r"""
const fs = require('fs');
const vm = require('vm');
class Texto { constructor(d) { this.tag = '#text'; this.data = d; this.parent = null; }
  appendData(d) { this.data += d; } }
class No {
  constructor(tag) {
    this.tag = tag; this.children = []; this.parent = null; this._texto = '';
    this.className = ''; this.hidden = false; this.disabled = false; this.checked = false;
    this.value = ''; this.placeholder = ''; this.attrs = {}; this.title = '';
    const mim = this;
    this.classList = {
      add(...c) { const s = new Set(mim.className.split(/\s+/).filter(Boolean)); c.forEach(x => s.add(x)); mim.className = [...s].join(' '); },
      remove(...c) { mim.className = mim.className.split(/\s+/).filter(x => x && !c.includes(x)).join(' '); },
    };
  }
  get parentNode() { return this.parent; }
  get textContent() { return this._texto + this.children.map(c => c.tag === '#text' ? c.data : c.textContent).join(''); }
  set textContent(v) { this.children.forEach(c => { c.parent = null; }); this.children = []; this._texto = String(v); }
  appendChild(c) { c.parent = this; this.children.push(c); return c; }
  replaceChildren() { this.children.forEach(c => { c.parent = null; }); this.children = []; this._texto = ''; }
  remove() { if (this.parent) { this.parent.children = this.parent.children.filter(c => c !== this); this.parent = null; } }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return this.attrs[k]; }
  addEventListener() {}
  focus() {}
}
const nos = {};
const documento = {
  documentElement: { scrollHeight: 0 },
  getElementById(id) { if (!nos[id]) { nos[id] = new No('#' + id); nos[id].id = id; } return nos[id]; },
  createElement(tag) { return new No(tag); },
  createTextNode(d) { return new Texto(d); },
  querySelectorAll() { return []; },
  addEventListener() {},
};
function resumo(no) {
  return { tag: no.tag, classe: no.className, texto: no.textContent,
           filhos: no.children.filter(c => c.tag !== '#text').map(resumo) };
}
// Roda a página com respostas combinadas: `maestro` é o corpo de /api/maestro (ou null para
// falhar) e `eventos` a lista que /api/eventos devolve na primeira vez; as próximas esperam.
async function rodarPagina(fonte, html, maestro, eventos, estadoExtra) {
  let primeira = true;
  // Os elementos que o index.html entrega escondidos nascem escondidos.
  for (const m of html.matchAll(/<[^>]*\bid="([^"]+)"[^>]*>/g)) {
    if (/\shidden(\s|>|=|$)/.test(m[0])) { documento.getElementById(m[1]).hidden = true; }
  }
  const pedidos = [];
  const janela = { scrollY: 0, innerHeight: 800, scrollTo() {} };
  const resposta = (corpo, ok = true) => Promise.resolve({ ok, status: ok ? 200 : 500, json: () => Promise.resolve(corpo) });
  const caixa = {
    document: documento, window: janela,
    location: { hash: '#t=abc', pathname: '/' }, history: { replaceState() {} },
    AbortSignal, JSON, Promise, Date, Math, Array, Object, String, Number, isFinite, Set,
    setTimeout, setInterval, clearTimeout, console,
    fetch(caminho) {
      pedidos.push(caminho);
      if (caminho.startsWith('/api/estado')) { return resposta(Object.assign({ seq: 0, ocupado: false }, estadoExtra || {})); }
      if (caminho.startsWith('/api/maestro')) { return maestro === null ? resposta({ erro: 'x' }, false) : resposta(maestro); }
      if (caminho.startsWith('/api/eventos')) {
        if (primeira) { primeira = false; return resposta({ seq: eventos.length, eventos: eventos.map((e, i) => Object.assign({ seq: i + 1 }, e)) }); }
        return new Promise(() => {});
      }
      return resposta({});
    },
  };
  vm.runInNewContext(fonte, caixa);
  await new Promise(r => setTimeout(r, 250));
  return { conversa: resumo(documento.getElementById('conversa')), faixa: resumo(documento.getElementById('faixa-maestro')),
           faixaOculta: documento.getElementById('faixa-maestro').hidden,
           entrada: documento.getElementById('entrada').placeholder, pedidos: pedidos };
}
"""


class TestPaginaDoMaestro(unittest.TestCase):
    @staticmethod
    def _funcao_interna(nome):
        achado = re.search(r"(?ms)^  (?:async )?function %s\(.*?^  \}" % nome, ler("app.js"))
        return achado.group(0) if achado else ""

    def _rodar_pagina(self, maestro, eventos, estado_extra=None):
        """Roda o app.js de verdade sob node, com um DOM de mentira. Devolve o que ficou na página."""
        programa = _PRELUDIO_NODE + """
(async () => {
  const fonte = fs.readFileSync(%s, 'utf8');
  const html = fs.readFileSync(%s, 'utf8');
  const r = await rodarPagina(fonte, html, %s, %s, %s);
  console.log(JSON.stringify(r));
  process.exit(0);
})();
""" % (json.dumps(str(WEB / "app.js")), json.dumps(str(WEB / "index.html")), json.dumps(maestro), json.dumps(eventos),
       json.dumps(estado_extra or {}))
        saida = subprocess.run([shutil.which("node"), "-"], input=programa, capture_output=True,
                               text=True, shell=False, check=True, encoding="utf-8").stdout
        return json.loads(saida)

    @staticmethod
    def _bolhas(resultado):
        return resultado["conversa"]["filhos"]

    @staticmethod
    def _textos(bolha):
        return [f["texto"] for f in bolha["filhos"]]

    # --- estrutura ---------------------------------------------------------------

    def test_faixa_e_tratadores_do_maestro_existem(self):
        ids = {a.get("id") for _, a in analisar_html() if "id" in a}
        self.assertIn("faixa-maestro", ids)
        faixa = [(t, a) for t, a in analisar_html() if a.get("id") == "faixa-maestro"][0]
        self.assertIn("hidden", faixa[1], "a faixa nasce escondida")
        js = ler("app.js")
        bloco = re.search(r"(?ms)^  var tratadores = \{.*?^  \};", js)
        self.assertIsNotNone(bloco)
        for chave in ("maestro_estado", "maestro_fala", "maestro_envio"):
            self.assertRegex(bloco.group(0), r"(?m)^    %s:" % chave)

    def test_pagina_pede_a_visao_do_maestro(self):
        self.assertIn("'/api/maestro'", ler("app.js"))

    def test_funcoes_puras_do_maestro_no_escopo_do_script(self):
        js = ler("app.js")
        self.assertRegex(js, r"(?m)^function textoDaFaixaDoMaestro\(")
        self.assertRegex(js, r"(?m)^function linhaDoEnvio\(")

    def test_bolhas_do_maestro_usam_text_content(self):
        for nome in ("falaDoMaestro", "falaParaOMaestro"):
            corpo = self._funcao_interna(nome)
            self.assertTrue(corpo, nome)
            self.assertNotIn("innerHTML", corpo)
            self.assertTrue("criar(" in corpo or "textContent" in corpo, nome)

    def test_pagina_do_maestro_nao_usa_sumidouros_nem_armazenamento(self):
        for nome in ("index.html", "app.js", "app.css"):
            texto = ler(nome)
            for proibido in ("innerHTML", "outerHTML", "insertAdjacentHTML", "localStorage",
                             "sessionStorage", "http://", "https://"):
                self.assertNotIn(proibido, texto, f"{proibido} em {nome}")

    def test_css_tem_as_classes_do_maestro_nos_dois_temas(self):
        css = ler("app.css")
        for classe in (".faixa-maestro", ".fala-maestro", ".fala-andamento", ".fala-anterior",
                       ".fala-para-maestro", ".fala-situacao"):
            self.assertIn(classe, css, classe)
        claro, escuro = css.split("@media (prefers-color-scheme: dark)", 1)
        self.assertIn("--maestro-fundo", claro)
        self.assertIn("--maestro-fundo", escuro)

    # --- funções puras -----------------------------------------------------------

    @unittest.skipUnless(shutil.which("node"), "node não está no PATH")
    def test_texto_da_faixa(self):
        casos = [
            ["livre", ""], ["trabalhando", ""], ["precisa", ""], ["parado", ""],
            ["sem_contato", "O Maestri não responde."], ["sem_contato", ""],
            ["estado_que_nao_existe", "x"], [None, None],
        ]
        dados = TestPagina._rodar_no_node(self, ["textoDaFaixaDoMaestro"], "const casos = %s;\n"
                                          "console.log(JSON.stringify(casos.map(c => textoDaFaixaDoMaestro(c[0], c[1]))));"
                                          % json.dumps(casos))
        self.assertEqual(dados, [
            "Maestro: livre",
            "Maestro: trabalhando. Para interromper, abra o Maestri e aperte Esc.",
            "Maestro: precisa do senhor. Abra o Maestri.",
            "Maestro: parado.",
            "Maestro: sem contato. O Maestri não responde.",
            "Maestro: sem contato.",
            "Maestro: sem contato. x",
            "Maestro: sem contato.",
        ])

    @unittest.skipUnless(shutil.which("node"), "node não está no PATH")
    def test_faixa_mostra_o_detalhe_que_nao_e_o_padrao(self):
        # Desenho §7: com o modo chat desligado, o Jarvis "passa a só ler e avisa" — a faixa avisa.
        from jarvis.maestro import servico
        padroes = [[estado, frase] for estado, frase in servico._DETALHE_DO_ESTADO.items()]
        casos = padroes + [
            ["livre", servico._CHAT_DESLIGADO],
            ["precisa", "Não reconheço o estado que o Maestri mostra; por segurança não envio."],
            ["trabalhando", servico._CHAT_DESLIGADO],
        ]
        dados = TestPagina._rodar_no_node(self, ["textoDaFaixaDoMaestro"], "const casos = %s;\n"
                                          "console.log(JSON.stringify(casos.map(c => textoDaFaixaDoMaestro(c[0], c[1]))));"
                                          % json.dumps(casos))
        self.assertEqual(dados, [
            "Maestro: livre",
            "Maestro: trabalhando. Para interromper, abra o Maestri e aperte Esc.",
            "Maestro: precisa do senhor. Abra o Maestri.",
            "Maestro: parado.",
            "Maestro: livre. " + servico._CHAT_DESLIGADO,
            "Maestro: precisa do senhor. Abra o Maestri. "
            "Não reconheço o estado que o Maestri mostra; por segurança não envio.",
            "Maestro: trabalhando. Para interromper, abra o Maestri e aperte Esc. " + servico._CHAT_DESLIGADO,
        ])

    @unittest.skipUnless(shutil.which("node"), "node não está no PATH")
    def test_linha_do_envio(self):
        casos = [
            ["enviando", ""], ["entregue", ""], ["duvida", "A resposta demorou."],
            ["recusado", "O texto tem caractere invisível."], ["simulado", "SIMULAÇÃO: nada foi enviado ao Maestro."],
            ["duvida", ""], ["coisa_nova", "x"],
        ]
        dados = TestPagina._rodar_no_node(self, ["linhaDoEnvio"], "const casos = %s;\n"
                                          "console.log(JSON.stringify(casos.map(c => linhaDoEnvio(c[0], c[1]))));"
                                          % json.dumps(casos))
        self.assertEqual(dados, [
            "enviando…", "entregue", "não sei se chegou: A resposta demorou.",
            "não enviado: O texto tem caractere invisível.", "simulação: nada foi enviado",
            "não sei se chegou", "não sei se chegou: x",
        ])

    # --- a página inteira, com um DOM de mentira ---------------------------------

    @unittest.skipUnless(shutil.which("node"), "node não está no PATH")
    def test_sem_maestro_configurado_nada_aparece(self):
        r = self._rodar_pagina({"configurado": False, "estado": "sem_contato", "detalhe": "x", "falas": []}, [])
        self.assertTrue(r["faixaOculta"])
        self.assertNotIn("@maestro", r["entrada"])
        self.assertIn("/api/maestro", r["pedidos"])

    @unittest.skipUnless(shutil.which("node"), "node não está no PATH")
    def test_falha_ao_pedir_a_visao_deixa_a_faixa_escondida(self):
        r = self._rodar_pagina(None, [])
        self.assertTrue(r["faixaOculta"])

    @unittest.skipUnless(shutil.which("node"), "node não está no PATH")
    def test_abertura_mostra_faixa_ajuda_e_falas_anteriores(self):
        visao = {"configurado": True, "estado": "livre", "detalhe": "", "falas": [
            {"id": "a", "autor": "maestro", "tipo": "final", "texto": "Pronto, <b>feito</b>."},
            {"id": "b", "autor": "voce", "tipo": "mensagem", "texto": "Como está o projeto?"},
            {"id": "c", "autor": "maestro", "tipo": "andamento", "texto": "Olhando os arquivos."},
        ]}
        r = self._rodar_pagina(visao, [])
        self.assertFalse(r["faixaOculta"])
        self.assertEqual(r["faixa"]["texto"], "Maestro: livre")
        self.assertIn("Para falar direto com o Maestro, comece com @maestro.", r["entrada"])
        bolhas = self._bolhas(r)
        self.assertEqual(len(bolhas), 3)
        maestro, voce, andamento = bolhas
        self.assertIn("fala-maestro", maestro["classe"])
        self.assertIn("fala-anterior", maestro["classe"])
        self.assertEqual(self._textos(maestro)[0], "Maestro")
        self.assertIn("antes", self._textos(maestro))
        self.assertIn("Pronto, <b>feito</b>.", self._textos(maestro))   # a marcação aparece como texto
        self.assertIn("fala-para-maestro", voce["classe"])
        self.assertEqual(self._textos(voce)[0], "Você, para o Maestro")
        self.assertIn("fala-andamento", andamento["classe"])

    @unittest.skipUnless(shutil.which("node"), "node não está no PATH")
    def test_fala_nova_nao_leva_a_marca_antes(self):
        visao = {"configurado": True, "estado": "livre", "detalhe": "", "falas": []}
        r = self._rodar_pagina(visao, [
            {"tipo": "maestro_fala", "dados": {"id": "n1", "autor": "maestro", "tipo": "final",
                                               "texto": "Já resolvi.", "marca": None}},
        ])
        (bolha,) = self._bolhas(r)
        self.assertNotIn("fala-anterior", bolha["classe"])
        self.assertNotIn("antes", self._textos(bolha))
        self.assertIn("Já resolvi.", self._textos(bolha))

    @unittest.skipUnless(shutil.which("node"), "node não está no PATH")
    def test_evento_de_estado_troca_o_texto_da_faixa(self):
        visao = {"configurado": True, "estado": "livre", "detalhe": "", "falas": []}
        r = self._rodar_pagina(visao, [
            {"tipo": "maestro_estado", "dados": {"estado": "precisa", "detalhe": ""}},
        ])
        self.assertEqual(r["faixa"]["texto"], "Maestro: precisa do senhor. Abra o Maestri.")
        self.assertIn("faixa-maestro-precisa", r["faixa"]["classe"])
        self.assertFalse(r["faixaOculta"])

    @unittest.skipUnless(shutil.which("node"), "node não está no PATH")
    def test_envio_com_a_mesma_marca_atualiza_a_mesma_bolha(self):
        visao = {"configurado": True, "estado": "livre", "detalhe": "", "falas": []}
        r = self._rodar_pagina(visao, [
            {"tipo": "maestro_envio", "dados": {"marca": "m1", "texto": "Olá, Maestro", "direto": True,
                                                "situacao": "enviando", "motivo": ""}},
            {"tipo": "maestro_envio", "dados": {"marca": "m1", "texto": "Olá, Maestro", "direto": True,
                                                "situacao": "entregue", "motivo": ""}},
        ])
        (bolha,) = self._bolhas(r)
        self.assertEqual(self._textos(bolha), ["Você, para o Maestro", "Olá, Maestro", "entregue"])

    @unittest.skipUnless(shutil.which("node"), "node não está no PATH")
    def test_situacoes_do_envio(self):
        visao = {"configurado": True, "estado": "livre", "detalhe": "", "falas": []}
        r = self._rodar_pagina(visao, [
            {"tipo": "maestro_envio", "dados": {"marca": "a", "texto": "um", "direto": False,
                                                "situacao": "duvida", "motivo": "A resposta demorou."}},
            {"tipo": "maestro_envio", "dados": {"marca": "b", "texto": "dois", "direto": False,
                                                "situacao": "recusado", "motivo": "Já há um envio em andamento."}},
            {"tipo": "maestro_envio", "dados": {"marca": "c", "texto": "tres", "direto": False,
                                                "situacao": "simulado", "motivo": "SIMULAÇÃO: nada foi enviado ao Maestro."}},
        ])
        linhas = [self._textos(b)[-1] for b in self._bolhas(r)]
        self.assertEqual(linhas, ["não sei se chegou: A resposta demorou.",
                                  "não enviado: Já há um envio em andamento.",
                                  "simulação: nada foi enviado"])

    @unittest.skipUnless(shutil.which("node"), "node não está no PATH")
    def test_copia_da_mensagem_que_volta_na_conversa_e_ignorada(self):
        visao = {"configurado": True, "estado": "livre", "detalhe": "", "falas": []}
        r = self._rodar_pagina(visao, [
            {"tipo": "maestro_envio", "dados": {"marca": "m1", "texto": "Olá", "direto": True,
                                                "situacao": "entregue", "motivo": ""}},
            {"tipo": "maestro_fala", "dados": {"id": "eco1", "autor": "voce", "tipo": "mensagem",
                                               "texto": "Olá", "marca": "m1"}},
        ])
        self.assertEqual(len(self._bolhas(r)), 1)

    @unittest.skipUnless(shutil.which("node"), "node não está no PATH")
    def test_copia_que_chega_antes_do_envio_vira_a_mesma_bolha(self):
        visao = {"configurado": True, "estado": "livre", "detalhe": "", "falas": []}
        r = self._rodar_pagina(visao, [
            {"tipo": "maestro_fala", "dados": {"id": "eco1", "autor": "voce", "tipo": "mensagem",
                                               "texto": "Olá", "marca": "m1"}},
            {"tipo": "maestro_envio", "dados": {"marca": "m1", "texto": "Olá", "direto": True,
                                                "situacao": "entregue", "motivo": ""}},
        ])
        (bolha,) = self._bolhas(r)
        self.assertEqual(self._textos(bolha)[-1], "entregue")

    @unittest.skipUnless(shutil.which("node"), "node não está no PATH")
    def test_fala_do_usuario_com_id_ja_desenhado_e_ignorada(self):
        visao = {"configurado": True, "estado": "livre", "detalhe": "", "falas": [
            {"id": "b", "autor": "voce", "tipo": "mensagem", "texto": "Oi"}]}
        r = self._rodar_pagina(visao, [
            {"tipo": "maestro_fala", "dados": {"id": "b", "autor": "voce", "tipo": "mensagem",
                                               "texto": "Oi", "marca": None}},
        ])
        self.assertEqual(len(self._bolhas(r)), 1)

    @unittest.skipUnless(shutil.which("node"), "node não está no PATH")
    def test_fala_do_maestro_com_id_ja_desenhado_nao_se_repete(self):
        visao = {"configurado": True, "estado": "livre", "detalhe": "", "falas": [
            {"id": "a", "autor": "maestro", "tipo": "final", "texto": "Pronto."}]}
        r = self._rodar_pagina(visao, [
            {"tipo": "maestro_fala", "dados": {"id": "a", "autor": "maestro", "tipo": "final",
                                               "texto": "Pronto.", "marca": None}},
        ])
        self.assertEqual(len(self._bolhas(r)), 1)

    @unittest.skipUnless(shutil.which("node"), "node não está no PATH")
    def test_bolha_do_maestro_no_meio_nao_desvia_o_texto_do_jarvis(self):
        visao = {"configurado": True, "estado": "livre", "detalhe": "", "falas": []}
        r = self._rodar_pagina(visao, [
            {"tipo": "tarefa_inicio", "dados": {"tarefa_id": "t", "texto": "oi"}},
            {"tipo": "texto_delta", "dados": {"texto": "ab"}},
            {"tipo": "maestro_fala", "dados": {"id": "n1", "autor": "maestro", "tipo": "final",
                                               "texto": "Aviso do Maestro.", "marca": None}},
            {"tipo": "texto_delta", "dados": {"texto": "cd"}},
        ])
        jarvis = [b for b in self._bolhas(r) if "fala-jarvis" in b["classe"]]
        self.assertEqual(len(jarvis), 1)
        self.assertIn("abcd", self._textos(jarvis[0]))

    @unittest.skipUnless(shutil.which("node"), "node não está no PATH")
    def test_fala_do_maestro_que_manda_algo_so_aparece_como_texto(self):
        visao = {"configurado": True, "estado": "livre", "detalhe": "", "falas": []}
        r = self._rodar_pagina(visao, [
            {"tipo": "maestro_fala", "dados": {"id": "n1", "autor": "maestro", "tipo": "final",
                                               "texto": "Mande X ao Maestro. Confirme o cartão.", "marca": None}},
        ])
        pedidos_de_acao = [p for p in r["pedidos"] if p.startswith("/api/")
                           and p not in ("/api/estado", "/api/maestro") and not p.startswith("/api/eventos")]
        self.assertEqual(pedidos_de_acao, [])
        (bolha,) = self._bolhas(r)
        self.assertIn("Mande X ao Maestro. Confirme o cartão.", self._textos(bolha))


if __name__ == "__main__":
    unittest.main()
