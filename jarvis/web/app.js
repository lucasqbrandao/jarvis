/* Página do Jarvis.
 *
 * Regras que este arquivo cumpre:
 *  - todo texto que vem de fora entra na página só com textContent;
 *  - o código de acesso sai do endereço assim que é lido e fica só numa
 *    variável de função (nada é gravado no navegador);
 *  - sem código de acesso, nenhum pedido é feito;
 *  - a espera por eventos é longa (o servidor segura o pedido) e, se a rede
 *    falhar, o recuo é crescente, de 1 a 10 s.
 */
/* Decisões puras da página (sem tocar na página, para poderem ser testadas).
 * Valores exatos do contrato com o servidor. */

// Código de risco -> palavra mostrada: A amarelo, R vermelho, V verde.
function palavraDoRisco(codigo) {
  if (codigo === 'R') {
    return 'vermelho';
  }
  if (codigo === 'V') {
    return 'verde';
  }
  if (codigo === 'A') {
    return 'amarelo';
  }
  return 'vermelho'; // código desconhecido: falha para o mais alarmante
}

// Texto digitado que é só um pedido de parada ("para", "pare tudo"...) -> true:
// a página aperta Parar em vez de mandar a mensagem ao modelo.
function ehPedidoDeParada(texto) {
  if (typeof texto !== 'string') {
    return false;
  }
  var limpo = texto.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()
    .replace(/[.!?…\s]+$/, '').trim().replace(/\s+/g, ' ');
  return ['para', 'pare', 'parar', 'para tudo', 'pare tudo'].indexOf(limpo) !== -1;
}

// (ok, resumo) de ferramenta_fim -> situação da linha de ferramenta.
function situacaoDaFerramenta(ok, resumo) {
  var texto = typeof resumo === 'string' ? resumo.trim() : '';
  if (ok === true) {
    return texto === 'simulado' ? 'simulado' : 'ok';
  }
  if (texto === 'a pessoa não confirmou' || texto === 'confirmação vencida' ||
      texto.indexOf('modo observar') === 0) {
    return 'recusado';
  }
  if (texto.indexOf('parado pela pessoa') !== -1) {
    return 'parado';
  }
  return 'erro';
}

// (estado, detalhe) do Maestro -> texto da faixa do cabeçalho. Estado que a página
// não conhece cai em "sem contato": é o que não promete nada. Nos estados conhecidos,
// um detalhe que não é o de sempre (modo chat desligado, estado que o Jarvis não
// reconhece) vai junto: o dono vê o aviso sem precisar tentar um envio.
function textoDaFaixaDoMaestro(estado, detalhe) {
  var textos = {
    livre: 'Maestro: livre',
    trabalhando: 'Maestro: trabalhando. Para interromper, abra o Maestri e aperte Esc.',
    precisa: 'Maestro: precisa do senhor. Abra o Maestri.',
    parado: 'Maestro: parado.'
  };
  // Os detalhes de sempre de cada estado: os mesmos de _DETALHE_DO_ESTADO em jarvis/maestro/servico.py.
  var padroes = {
    livre: 'O Maestro está livre.',
    trabalhando: 'O Maestro está trabalhando.',
    precisa: 'O Maestro espera uma resposta sua no Maestri.',
    parado: 'O terminal do Maestro está parado.'
  };
  var resto = typeof detalhe === 'string' ? detalhe.trim() : '';
  if (typeof estado === 'string' && Object.prototype.hasOwnProperty.call(textos, estado)) {
    var base = textos[estado];
    if (!resto || resto === padroes[estado]) {
      return base;
    }
    return (base.charAt(base.length - 1) === '.' ? base : base + '.') + ' ' + resto;
  }
  return resto ? 'Maestro: sem contato. ' + resto : 'Maestro: sem contato.';
}

// (situação, motivo) de um envio ao Maestro -> a linha de situação da bolha.
// Situação desconhecida cai em "não sei se chegou": não afirma que nada saiu.
function linhaDoEnvio(situacao, motivo) {
  var resto = typeof motivo === 'string' ? motivo.trim() : '';
  var com = function (prefixo) { return resto ? prefixo + ': ' + resto : prefixo; };
  if (situacao === 'enviando') {
    return 'enviando…';
  }
  if (situacao === 'entregue') {
    return 'entregue';
  }
  if (situacao === 'simulado') {
    return 'simulação: nada foi enviado';
  }
  if (situacao === 'recusado') {
    return com('não enviado');
  }
  return com('não sei se chegou');
}

(function () {
  'use strict';

  var ESPERA_MIN_MS = 1000;
  var ESPERA_MAX_MS = 10000;
  var TEMPO_PEDIDO_MS = 15000;
  var TEMPO_EVENTOS_MS = 40000;
  var ESPERA_CONFIRMAR_MS = 1000;   // o cartão novo nasce com Confirmar desligado por este tempo

  // ---------------------------------------------------------------------
  // Código de acesso e pedidos
  // ---------------------------------------------------------------------

  function extrairToken() {
    var achado = /^#t=([^&]+)/.exec(location.hash);
    var token = '';
    if (achado) {
      try {
        token = decodeURIComponent(achado[1]);
      } catch (erro) {
        token = achado[1];
      }
    }
    // O código não fica no endereço (histórico, favoritos, cabeçalho Referer).
    history.replaceState(null, '', location.pathname);
    if (!/^[\x21-\x7e]+$/.test(token)) {
      return '';
    }
    return token;
  }

  function criarApi(token) {
    function pedir(caminho, corpo, limiteMs) {
      var opcoes = {
        headers: { 'X-Jarvis-Token': token },
        cache: 'no-store',
        signal: AbortSignal.timeout(limiteMs || TEMPO_PEDIDO_MS)
      };
      if (corpo !== undefined) {
        opcoes.method = 'POST';
        opcoes.headers['Content-Type'] = 'application/json';
        opcoes.body = JSON.stringify(corpo);
      }
      return fetch(caminho, opcoes).then(function (resposta) {
        return resposta.json().then(
          function (dados) { return dados; },
          function () { return null; }
        ).then(function (dados) {
          if (resposta.status === 401) {
            acessoInvalido();
          }
          return { ok: resposta.ok, status: resposta.status, dados: dados };
        });
      });
    }
    return { temToken: token !== '', pedir: pedir };
  }

  var api = criarApi(extrairToken());

  // ---------------------------------------------------------------------
  // Elementos
  // ---------------------------------------------------------------------

  function porId(id) {
    return document.getElementById(id);
  }

  var elApp = porId('app');
  var elSemAcesso = porId('sem-acesso');
  var elConversa = porId('conversa');
  var elConversaVazia = porId('conversa-vazia');
  var elEntrada = porId('entrada');
  var elEnviar = porId('enviar');
  var elParar = porId('parar');
  var elFormulario = porId('formulario');
  var elSituacao = porId('situacao');
  var elFaixaConexao = porId('faixa-conexao');
  var elFaixaSimulacao = porId('faixa-simulacao');
  var elFaixaCerebro = porId('faixa-cerebro');
  var elFaixaMaestro = porId('faixa-maestro');
  var elFaixaDesligamento = porId('faixa-desligamento');
  var elDesligamentoContagem = porId('desligamento-contagem');
  var elCustoDia = porId('custo-dia');
  var elCustoSessao = porId('custo-sessao');
  var elModelo = porId('modelo');
  var elAvisos = porId('avisos');
  var elAlternaSimulacao = porId('alterna-simulacao');
  var elSeletorModo = porId('seletor-modo');
  var elListaSempre = porId('lista-sempre');
  var elSempreVazio = porId('sempre-vazio');
  var elConfirmacao = porId('confirmacao');

  var cartao = {
    risco: porId('confirmacao-risco'),
    simulacao: porId('confirmacao-simulacao'),
    frase: porId('confirmacao-frase'),
    prazo: porId('confirmacao-prazo'),
    sempreRotulo: porId('confirmacao-sempre-rotulo'),
    sempre: porId('confirmacao-sempre'),
    confirmar: porId('confirmar'),
    recusar: porId('recusar')
  };

  var paineis = {
    hoje: { botao: porId('abrir-hoje'), painel: porId('painel-hoje'), carregar: carregarHoje },
    memoria: { botao: porId('abrir-memoria'), painel: porId('painel-memoria'), carregar: carregarMemoria },
    sempre: { botao: porId('abrir-sempre'), painel: porId('painel-sempre'), carregar: function () { return atualizarEstado(); } }
  };

  function criar(tag, classe, texto) {
    var no = document.createElement(tag);
    if (classe) {
      no.className = classe;
    }
    if (texto !== undefined && texto !== null) {
      no.textContent = String(texto);
    }
    return no;
  }

  function dormir(ms) {
    return new Promise(function (resolver) { setTimeout(resolver, ms); });
  }

  function usd(valor, casas) {
    var n = Number(valor);
    if (!isFinite(n)) {
      return '—';
    }
    return 'US$ ' + n.toFixed(casas).replace('.', ',');
  }

  function formatarQuando(valor) {
    var data = new Date(valor);
    if (valor === undefined || valor === null || isNaN(data.getTime())) {
      return valor === undefined || valor === null ? '' : String(valor);
    }
    return data.toLocaleString('pt-BR', {
      day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit'
    });
  }

  function textoDoErro(dados, padrao) {
    if (dados && typeof dados.erro === 'string' && dados.erro) {
      return dados.erro;
    }
    return padrao;
  }

  // ---------------------------------------------------------------------
  // Estado da página
  // ---------------------------------------------------------------------

  var estado = null;
  var seq = 0;
  var sessaoUsd = 0;
  var semAutorizacao = false;
  var redeCaida = false;

  var cartaoAberto = null;      // {id, permiteSempre, prazoFim, seqAbertura, ferramenta, simulacao}
  var desligamentoFim = null;   // milissegundos (Date.now) em que o computador age
  var linhasFerramenta = {};    // id da chamada -> elementos da linha
  var falaAtual = null;         // {no} onde texto_delta é acrescentado
  var ultimaFala = null;        // elemento da última fala do Jarvis (para o custo)
  var enviando = false;
  var avisosVistos = {};

  var maestroLigado = false;                      // o Maestro está preparado (a faixa aparece)
  var placeholderBase = elEntrada.placeholder;    // a ajuda da caixa antes de falar do @maestro
  var falasDesenhadas = Object.create(null);      // id da fala -> true (ids vêm de fora: sem protótipo)
  var bolhasParaOMaestro = Object.create(null);   // marca do envio -> {raiz, linha}

  // ---------------------------------------------------------------------
  // Conversa
  // ---------------------------------------------------------------------

  function pertoDoFim() {
    var raiz = document.documentElement;
    return raiz.scrollHeight - (window.scrollY + window.innerHeight) < 160;
  }

  function rolarAoFim() {
    window.scrollTo(0, document.documentElement.scrollHeight);
  }

  function mudar(acao) {
    var perto = pertoDoFim();
    acao();
    if (perto) {
      rolarAoFim();
    }
  }

  function acrescentar(no) {
    mudar(function () {
      if (elConversaVazia && elConversaVazia.parentNode) {
        elConversaVazia.remove();
      }
      elConversa.appendChild(no);
    });
  }

  function falaDoUsuario(texto) {
    var raiz = criar('div', 'fala fala-usuario');
    raiz.appendChild(criar('span', 'autor', 'Você'));
    raiz.appendChild(criar('p', 'fala-texto', texto));
    acrescentar(raiz);
  }

  function novaFalaDoJarvis() {
    var raiz = criar('div', 'fala fala-jarvis');
    raiz.appendChild(criar('span', 'autor', 'Jarvis'));
    var corpo = criar('p', 'fala-texto', '');
    var no = document.createTextNode('');
    corpo.appendChild(no);
    raiz.appendChild(corpo);
    acrescentar(raiz);
    ultimaFala = raiz;
    falaAtual = { raiz: raiz, corpo: corpo, no: no };
    return falaAtual;
  }

  function linhaDeSistema(tipo, texto) {
    var rotulos = { aviso: 'Aviso', erro: 'Erro', parado: '' };
    var raiz = criar('div', 'sistema sistema-' + tipo);
    if (rotulos[tipo]) {
      raiz.appendChild(criar('span', 'sistema-rotulo', rotulos[tipo] + ':'));
    }
    raiz.appendChild(criar('span', 'sistema-texto', texto));
    acrescentar(raiz);
  }

  var ultimosAvisosUnicos = {};
  function linhaUnica(tipo, texto) {
    var agora = Date.now();
    if (ultimosAvisosUnicos[texto] && agora - ultimosAvisosUnicos[texto] < 3000) {
      return;
    }
    ultimosAvisosUnicos[texto] = agora;
    linhaDeSistema(tipo, texto);
  }

  function mostrarCusto(dados) {
    var rotulo = (dados.estimado ? '≈ ' : '') + usd(dados.usd, 4);
    var no = criar('span', 'custo numero', rotulo);
    if (dados.modelo) {
      no.title = String(dados.modelo);
    }
    mudar(function () {
      if (ultimaFala) {
        ultimaFala.appendChild(no);
      } else {
        var solto = criar('div', 'fala fala-jarvis');
        solto.appendChild(no);
        if (elConversaVazia && elConversaVazia.parentNode) {
          elConversaVazia.remove();
        }
        elConversa.appendChild(solto);
      }
    });
    if (dados.dia_usd !== undefined && dados.dia_usd !== null) {
      mostrarCustoDia(dados.dia_usd);
    }
    var parcela = Number(dados.usd);
    if (isFinite(parcela)) {
      sessaoUsd += parcela;
      mostrarCustoSessao(sessaoUsd);
    }
  }

  function mostrarCustoDia(valor) {
    var texto = 'Hoje: ' + usd(valor, 2);
    if (estado && estado.teto_dia_usd !== undefined && estado.teto_dia_usd !== null) {
      texto += ' de ' + usd(estado.teto_dia_usd, 2);
    }
    elCustoDia.textContent = texto;
  }

  function mostrarCustoSessao(valor) {
    elCustoSessao.textContent = 'Sessão: ' + usd(valor, 2);
  }

  // ---------------------------------------------------------------------
  // Maestro: faixa de estado e bolhas
  //
  // Tudo o que vem do Maestro (ou vai a ele) entra como texto, nunca como
  // marcação, e nenhuma bolha daqui mexe em falaAtual nem em ultimaFala: o que
  // o Jarvis está escrevendo continua indo para a bolha dele.
  // ---------------------------------------------------------------------

  var SUFIXOS_DA_FAIXA = {
    livre: 'livre', trabalhando: 'trabalhando', precisa: 'precisa',
    parado: 'parado', sem_contato: 'sem-contato'
  };

  function ligarMaestro() {
    if (maestroLigado) {
      return;
    }
    maestroLigado = true;
    elFaixaMaestro.hidden = false;
    elEntrada.placeholder = (placeholderBase + ' Para falar direto com o Maestro, comece com @maestro.').trim();
  }

  function mostrarFaixaDoMaestro(situacao, detalhe) {
    Object.keys(SUFIXOS_DA_FAIXA).forEach(function (nome) {
      elFaixaMaestro.classList.remove('faixa-maestro-' + SUFIXOS_DA_FAIXA[nome]);
    });
    var conhecido = Object.prototype.hasOwnProperty.call(SUFIXOS_DA_FAIXA, situacao);
    elFaixaMaestro.classList.add('faixa-maestro-' + SUFIXOS_DA_FAIXA[conhecido ? situacao : 'sem_contato']);
    elFaixaMaestro.textContent = textoDaFaixaDoMaestro(situacao, detalhe);
  }

  // Fala do Maestro. `anterior` marca a que já existia quando a página abriu.
  function falaDoMaestro(fala, anterior) {
    var andamento = fala.tipo === 'andamento';
    var raiz = criar('div', 'fala fala-maestro' + (andamento ? ' fala-andamento' : '') +
      (anterior ? ' fala-anterior' : ''));
    raiz.appendChild(criar('span', 'autor', 'Maestro'));
    if (anterior) {
      raiz.appendChild(criar('span', 'marca-antes', 'antes'));
    }
    raiz.appendChild(criar('p', 'fala-texto', fala.texto));
    acrescentar(raiz);
    return raiz;
  }

  // Põe (ou troca) a linha de situação de uma bolha "para o Maestro".
  function situacaoNaBolha(bolha, envio) {
    if (!envio.situacao) {
      return;
    }
    if (!bolha.linha) {
      bolha.linha = criar('p', 'fala-situacao', '');
      bolha.raiz.appendChild(bolha.linha);
    }
    var conhecida = ['enviando', 'entregue', 'duvida', 'recusado', 'simulado'].indexOf(envio.situacao) !== -1;
    bolha.linha.className = 'fala-situacao fala-situacao-' + (conhecida ? envio.situacao : 'duvida');
    bolha.linha.textContent = linhaDoEnvio(envio.situacao, envio.motivo);
  }

  // Mensagem que a pessoa (ou o Jarvis, por ela) manda ao Maestro. Com `marca`,
  // a bolha fica registrada para o próximo aviso do mesmo envio trocar a situação.
  function falaParaOMaestro(envio) {
    var raiz = criar('div', 'fala fala-usuario fala-para-maestro' + (envio.anterior ? ' fala-anterior' : ''));
    raiz.appendChild(criar('span', 'autor', 'Você, para o Maestro'));
    if (envio.anterior) {
      raiz.appendChild(criar('span', 'marca-antes', 'antes'));
    }
    raiz.appendChild(criar('p', 'fala-texto', envio.texto));
    var bolha = { raiz: raiz, linha: null };
    situacaoNaBolha(bolha, envio);
    if (typeof envio.marca === 'string' && envio.marca) {
      bolhasParaOMaestro[envio.marca] = bolha;
    }
    acrescentar(raiz);
    return bolha;
  }

  // maestro_envio: a mesma marca atualiza a bolha que já existe.
  function mostrarEnvioAoMaestro(dados) {
    var existente = typeof dados.marca === 'string' && dados.marca ? bolhasParaOMaestro[dados.marca] : undefined;
    if (existente) {
      mudar(function () { situacaoNaBolha(existente, dados); });
      return;
    }
    falaParaOMaestro(dados);
  }

  // Fala vinda da conversa do Maestro (visão da abertura ou evento maestro_fala).
  function desenharFalaDoMaestro(fala, anterior) {
    if (!fala || typeof fala !== 'object') {
      return;
    }
    var id = fala.id === undefined || fala.id === null ? '' : String(fala.id);
    if (id && falasDesenhadas[id]) {
      return;
    }
    if (id) {
      falasDesenhadas[id] = true;
    }
    if (fala.tipo === 'divisor') {
      return;
    }
    if (fala.autor === 'voce') {
      // A cópia da mensagem que a página já mostrou não se desenha de novo.
      if (typeof fala.marca === 'string' && fala.marca && bolhasParaOMaestro[fala.marca]) {
        return;
      }
      falaParaOMaestro({ marca: fala.marca, texto: fala.texto, anterior: anterior });
      return;
    }
    falaDoMaestro(fala, anterior);
  }

  // Na abertura: a faixa e as últimas falas, marcadas como anteriores.
  function carregarMaestro() {
    return api.pedir('/api/maestro').then(function (r) {
      if (!r.ok || !r.dados || r.dados.configurado !== true) {
        return;
      }
      ligarMaestro();
      mostrarFaixaDoMaestro(r.dados.estado, r.dados.detalhe);
      var falas = Array.isArray(r.dados.falas) ? r.dados.falas : [];
      falas.forEach(function (fala) { desenharFalaDoMaestro(fala, true); });
    }).catch(function () {
      // sem a visão, a faixa continua escondida; os eventos podem acender depois
    });
  }

  // ---------------------------------------------------------------------
  // Linhas de ferramenta
  // ---------------------------------------------------------------------

  var SITUACOES = ['rodando', 'ok', 'simulado', 'recusado', 'parado', 'erro'];

  function definirSituacao(linha, situacao) {
    SITUACOES.forEach(function (nome) {
      linha.situacao.classList.remove('situacao-' + nome);
    });
    linha.situacao.classList.add('situacao-' + situacao);
    linha.situacao.textContent = situacao;
  }

  function criarLinhaDeFerramenta(id, nome) {
    var raiz = criar('div', 'ferramenta');
    var situacao = criar('span', 'situacao', '');
    var texto = criar('span', 'ferramenta-texto', nome || '');
    var detalhe = criar('span', 'ferramenta-detalhe', '');
    raiz.appendChild(situacao);
    raiz.appendChild(texto);
    raiz.appendChild(detalhe);
    var linha = { raiz: raiz, situacao: situacao, texto: texto, detalhe: detalhe };
    definirSituacao(linha, 'rodando');
    linhasFerramenta[id] = linha;
    falaAtual = null;
    acrescentar(raiz);
    return linha;
  }

  function terminarFerramenta(dados) {
    var linha = linhasFerramenta[dados.id];
    if (!linha) {
      linha = criarLinhaDeFerramenta(dados.id, dados.nome);
    }
    var frase = typeof dados.frase === 'string' ? dados.frase.trim() : '';
    var resumo = typeof dados.resumo === 'string' ? dados.resumo.trim() : '';
    mudar(function () {
      linha.texto.textContent = frase || dados.nome || '';
      linha.detalhe.textContent = resumo && resumo !== frase ? resumo : '';
      var situacao = situacaoDaFerramenta(dados.ok, dados.resumo);
      definirSituacao(linha, situacao);
    });
  }

  // ---------------------------------------------------------------------
  // Confirmação
  // ---------------------------------------------------------------------

  function abrirCartao(pedido, seqAbertura) {
    if (!pedido || pedido.id === undefined || pedido.id === null) {
      return;
    }
    var palavra = palavraDoRisco(pedido.risco);
    var vermelho = palavra === 'vermelho';
    cartaoAberto = {
      id: pedido.id,
      permiteSempre: !!pedido.permite_sempre,
      prazoFim: Date.now() + (Number(pedido.prazo_s) || 0) * 1000,
      temPrazo: Number(pedido.prazo_s) > 0,
      seqAbertura: seqAbertura,
      prontoEm: Date.now() + ESPERA_CONFIRMAR_MS,
      respondendo: false
    };
    elConfirmacao.classList.remove('risco-amarelo', 'risco-vermelho');
    elConfirmacao.classList.add(vermelho ? 'risco-vermelho' : 'risco-amarelo');
    cartao.risco.textContent = palavra.toUpperCase();
    cartao.simulacao.hidden = !pedido.simulacao;
    cartao.frase.textContent = pedido.frase || pedido.ferramenta || '';
    cartao.sempre.checked = false;
    cartao.sempreRotulo.hidden = !pedido.permite_sempre;
    // O segundo clique de um clique duplo no cartão anterior não pode confirmar este.
    cartao.confirmar.disabled = true;
    cartao.recusar.disabled = false;
    var idAberto = pedido.id;
    setTimeout(function () {
      if (cartaoAberto && cartaoAberto.id === idAberto && !cartaoAberto.respondendo) {
        cartao.confirmar.disabled = false;
      }
    }, ESPERA_CONFIRMAR_MS);
    elConfirmacao.hidden = false;
    atualizarPrazo();
    cartao.recusar.focus();
    if (pertoDoFim()) {
      rolarAoFim();
    }
  }

  function fecharCartao() {
    cartaoAberto = null;
    elConfirmacao.hidden = true;
    cartao.prazo.textContent = '';
  }

  function atualizarPrazo() {
    if (!cartaoAberto) {
      return;
    }
    if (!cartaoAberto.temPrazo) {
      cartao.prazo.textContent = '';
      return;
    }
    var restante = Math.max(0, Math.ceil((cartaoAberto.prazoFim - Date.now()) / 1000));
    cartao.prazo.textContent = restante > 0
      ? 'Vence em ' + restante + ' s. Sem resposta, a ação é recusada.'
      : 'Prazo esgotado.';
  }

  function responderCartao(aprovado) {
    if (!cartaoAberto || semAutorizacao) {
      return;
    }
    if (aprovado && Date.now() < cartaoAberto.prontoEm) {
      return; // cedo demais: o clique era para o cartão anterior
    }
    var aberto = cartaoAberto;
    var corpo = {
      id: aberto.id,
      aprovado: aprovado,
      sempre: aprovado && aberto.permiteSempre && cartao.sempre.checked
    };
    aberto.respondendo = true;
    cartao.confirmar.disabled = true;
    cartao.recusar.disabled = true;
    api.pedir('/api/confirmar', corpo).then(function (r) {
      if (!r.ok && r.status !== 401) {
        linhaDeSistema('erro', textoDoErro(r.dados, 'Não consegui enviar a resposta da confirmação.'));
        if (cartaoAberto === aberto) {
          aberto.respondendo = false;
          cartao.recusar.disabled = false;
          cartao.confirmar.disabled = Date.now() < aberto.prontoEm;
        }
      }
      return atualizarEstado();
    }).catch(function () {
      linhaDeSistema('erro', 'Sem contato com o Jarvis. A resposta da confirmação não chegou.');
      if (cartaoAberto === aberto) {
        aberto.respondendo = false;
        cartao.confirmar.disabled = Date.now() < aberto.prontoEm;
        cartao.recusar.disabled = false;
      }
    });
  }

  // ---------------------------------------------------------------------
  // Estado
  // ---------------------------------------------------------------------

  function aplicarEstado(novo) {
    if (!novo || typeof novo !== 'object') {
      return;
    }
    estado = novo;

    elFaixaSimulacao.hidden = !novo.simulacao;
    elAlternaSimulacao.checked = !!novo.simulacao;
    elFaixaCerebro.hidden = !novo.cerebro || novo.cerebro === 'anthropic';
    if (novo.modo === 'supervisionado' || novo.modo === 'observar') {
      elSeletorModo.value = novo.modo;
    }
    elModelo.textContent = novo.modelo ? 'Modelo: ' + novo.modelo : '';

    if (novo.gasto_dia_usd !== undefined && novo.gasto_dia_usd !== null) {
      mostrarCustoDia(novo.gasto_dia_usd);
    }
    if (novo.gasto_sessao_usd !== undefined && novo.gasto_sessao_usd !== null) {
      sessaoUsd = Number(novo.gasto_sessao_usd) || 0;
      mostrarCustoSessao(sessaoUsd);
    }

    if (typeof novo.desligamento_em_s === 'number') {
      desligamentoFim = Date.now() + novo.desligamento_em_s * 1000;
      elFaixaDesligamento.hidden = false;
      atualizarDesligamento();
    } else {
      desligamentoFim = null;
      elFaixaDesligamento.hidden = true;
    }

    mostrarAvisos(novo.avisos);
    desenharSempre(novo.sempre);

    if (novo.pendente) {
      if (!cartaoAberto || cartaoAberto.id !== novo.pendente.id) {
        abrirCartao(novo.pendente, typeof novo.seq === 'number' ? novo.seq : seq);
      }
    } else if (cartaoAberto && typeof novo.seq === 'number' && novo.seq >= cartaoAberto.seqAbertura) {
      fecharCartao();
    }

    var ocupado = !!novo.ocupado;
    elSituacao.textContent = ocupado ? 'O Jarvis está trabalhando…' : '';
    atualizarEnvio();
  }

  function atualizarEnvio() {
    var ocupado = !!(estado && estado.ocupado);
    elEnviar.disabled = semAutorizacao || enviando || ocupado;
  }

  function atualizarEstado() {
    return api.pedir('/api/estado').then(function (r) {
      if (r.ok && r.dados) {
        aplicarEstado(r.dados);
      }
      return r;
    });
  }

  function mostrarAvisos(lista) {
    elAvisos.replaceChildren();
    var itens = Array.isArray(lista) ? lista : [];
    itens.forEach(function (texto) {
      elAvisos.appendChild(criar('li', 'aviso-topo', texto));
    });
    elAvisos.hidden = itens.length === 0;
  }

  function desenharSempre(lista) {
    var itens = Array.isArray(lista) ? lista : [];
    elListaSempre.replaceChildren();
    itens.forEach(function (item) {
      var linha = criar('li', 'item-sempre');
      var texto = criar('span', 'item-sempre-texto', '');
      texto.appendChild(criar('strong', null, item.ferramenta));
      texto.appendChild(document.createTextNode(' — ' + String(item.alvo)));
      var botao = criar('button', 'botao-sutil', 'desfazer');
      botao.type = 'button';
      botao.setAttribute('aria-label', 'Desfazer o “sempre” de ' + item.ferramenta + ' em ' + item.alvo);
      botao.addEventListener('click', function () { desfazerSempre(item, botao); });
      linha.appendChild(texto);
      linha.appendChild(botao);
      elListaSempre.appendChild(linha);
    });
    elSempreVazio.hidden = itens.length > 0;
  }

  function desfazerSempre(item, botao) {
    botao.disabled = true;
    api.pedir('/api/sempre/desfazer', { ferramenta: item.ferramenta, alvo: item.alvo }).then(function (r) {
      if (!r.ok && r.status !== 401) {
        linhaDeSistema('erro', textoDoErro(r.dados, 'Não consegui desfazer essa permissão.'));
      }
      return atualizarEstado();
    }).catch(function () {
      botao.disabled = false;
      linhaDeSistema('erro', 'Sem contato com o Jarvis. A permissão continua como estava.');
    });
  }

  function atualizarDesligamento() {
    if (desligamentoFim === null) {
      return;
    }
    var restante = Math.max(0, Math.ceil((desligamentoFim - Date.now()) / 1000));
    elDesligamentoContagem.textContent = 'Faltam ' + restante + ' s.';
  }

  // ---------------------------------------------------------------------
  // Conexão e acesso
  // ---------------------------------------------------------------------

  function mostrarRede(caiu) {
    if (semAutorizacao) {
      return;
    }
    redeCaida = caiu;
    elFaixaConexao.hidden = !caiu;
    elFaixaConexao.textContent = caiu ? 'Sem contato com o Jarvis. Tentando de novo…' : '';
  }

  function acessoInvalido() {
    semAutorizacao = true;
    elFaixaConexao.hidden = false;
    elFaixaConexao.textContent = 'Código de acesso inválido. Feche esta janela e abra o Jarvis de novo.';
    atualizarEnvio();
  }

  function semAcesso() {
    elApp.hidden = true;
    elSemAcesso.hidden = false;
  }

  // ---------------------------------------------------------------------
  // Eventos
  // ---------------------------------------------------------------------

  var tratadores = {
    tarefa_inicio: function (dados) {
      falaAtual = null;
      ultimaFala = null;
      falaDoUsuario(dados.texto);
    },
    texto_delta: function (dados) {
      var fala = falaAtual || novaFalaDoJarvis();
      elConversa.setAttribute('aria-busy', 'true');
      mudar(function () { fala.no.appendData(String(dados.texto || '')); });
    },
    texto_fim: function (dados) {
      var texto = typeof dados.texto === 'string' ? dados.texto : '';
      var fala = falaAtual;
      if (!fala && texto) {
        fala = novaFalaDoJarvis();
      }
      if (fala && texto) {
        mudar(function () { fala.no.data = texto; });
      }
      falaAtual = null;
      elConversa.setAttribute('aria-busy', 'false');
    },
    custo: mostrarCusto,
    ferramenta_inicio: function (dados) {
      criarLinhaDeFerramenta(dados.id, dados.nome);
    },
    ferramenta_fim: terminarFerramenta,
    confirmacao_pedida: function (dados) {
      abrirCartao(dados, seq);
    },
    confirmacao_resolvida: function (dados) {
      // resultado: 'aprovada', 'recusada', 'vencida' ou 'parada'. O cartão
      // fecha em todos; só a que venceu merece um aviso, porque a pessoa não
      // decidiu nada.
      if (dados.resultado === 'vencida') {
        linhaUnica('aviso', 'A confirmação venceu. A ação não foi feita.');
      }
      if (cartaoAberto && cartaoAberto.id === dados.id) {
        fecharCartao();
      }
    },
    aviso: function (dados) {
      linhaDeSistema('aviso', dados.texto);
    },
    erro: function (dados) {
      linhaDeSistema('erro', dados.texto);
    },
    parado: function () {
      falaAtual = null;
      elConversa.setAttribute('aria-busy', 'false');
      linhaUnica('parado', 'Parado.');
      atualizarEstado().catch(function () {});
    },
    tarefa_fim: function () {
      falaAtual = null;
      elConversa.setAttribute('aria-busy', 'false');
      atualizarEstado().catch(function () {});
    },
    estado: function (dados) {
      aplicarEstado(dados);
    },
    maestro_estado: function (dados) {
      ligarMaestro();
      mostrarFaixaDoMaestro(dados.estado, dados.detalhe);
    },
    maestro_fala: function (dados) {
      desenharFalaDoMaestro(dados, false);
    },
    maestro_envio: function (dados) {
      mostrarEnvioAoMaestro(dados);
    }
  };

  function tratarEvento(evento) {
    var tratador = tratadores[evento.tipo];
    if (!tratador) {
      return;
    }
    try {
      tratador(evento.dados || {});
    } catch (erro) {
      linhaDeSistema('erro', 'Não consegui mostrar um evento do Jarvis.');
    }
  }

  function proximaEspera(atual) {
    return Math.min(atual * 2, ESPERA_MAX_MS);
  }

  async function sincronizarInicio() {
    var espera = ESPERA_MIN_MS;
    for (;;) {
      if (semAutorizacao) {
        return false;
      }
      try {
        var r = await atualizarEstado();
        if (r.status === 401) {
          return false;
        }
        if (r.ok && r.dados) {
          seq = typeof r.dados.seq === 'number' ? r.dados.seq : 0;
          mostrarRede(false);
          return true;
        }
      } catch (erro) {
        // cai para a espera abaixo
      }
      mostrarRede(true);
      await dormir(espera);
      espera = proximaEspera(espera);
    }
  }

  async function laco() {
    var espera = ESPERA_MIN_MS;
    for (;;) {
      if (semAutorizacao) {
        return;
      }
      var inicio = Date.now();
      var r = null;
      try {
        r = await api.pedir('/api/eventos?depois=' + seq, undefined, TEMPO_EVENTOS_MS);
      } catch (erro) {
        r = null;
      }
      if (r && r.status === 401) {
        return;
      }
      if (!r || !r.ok || !r.dados || !Array.isArray(r.dados.eventos)) {
        mostrarRede(true);
        await dormir(espera);
        espera = proximaEspera(espera);
        continue;
      }
      espera = ESPERA_MIN_MS;
      if (redeCaida) {
        mostrarRede(false);
        atualizarEstado().catch(function () {});
      }
      if (typeof r.dados.seq === 'number' && r.dados.seq < seq) {
        // O servidor recomeçou a contagem: volta a alinhar pelo estado.
        var ok = await sincronizarInicio();
        if (!ok) {
          return;
        }
        continue;
      }
      r.dados.eventos.forEach(function (evento) {
        if (typeof evento.seq === 'number') {
          if (evento.seq <= seq) {
            return;
          }
          seq = evento.seq;
        }
        tratarEvento(evento);
      });
      if (typeof r.dados.seq === 'number' && r.dados.seq > seq) {
        seq = r.dados.seq;
      }
      if (r.dados.eventos.length === 0 && Date.now() - inicio < 300) {
        await dormir(500);
      }
    }
  }

  // ---------------------------------------------------------------------
  // Ações da pessoa
  // ---------------------------------------------------------------------

  async function enviarMensagem() {
    var texto = elEntrada.value.trim();
    if (!texto || semAutorizacao || enviando) {
      return;
    }
    if (ehPedidoDeParada(texto)) {
      // "Para tudo" digitado vale o botão Parar: não espera a tarefa em andamento acabar.
      elEntrada.value = '';
      parar();
      elEntrada.focus();
      return;
    }
    enviando = true;
    atualizarEnvio();
    try {
      var r = await api.pedir('/api/mensagem', { texto: texto });
      if (r.status === 409) {
        linhaDeSistema('aviso', 'O Jarvis está ocupado com outra tarefa. Espere terminar ou aperte Parar.');
      } else if (r.ok) {
        elEntrada.value = '';
      } else if (r.status !== 401) {
        linhaDeSistema('erro', textoDoErro(r.dados, 'Não consegui enviar a mensagem.'));
      }
    } catch (erro) {
      linhaDeSistema('erro', 'Sem contato com o Jarvis. A mensagem não foi enviada.');
    } finally {
      enviando = false;
      atualizarEnvio();
    }
    elEntrada.focus();
  }

  async function parar() {
    if (semAutorizacao) {
      return;
    }
    var haviaReinicio = desligamentoFim !== null;
    try {
      var r = await api.pedir('/api/parar', {});
      if (r.ok) {
        linhaUnica('parado', 'Parado.');
        if (r.dados && r.dados.reinicio_cancelado === true) {
          linhaUnica('parado', 'Reinício ou desligamento cancelado.');
        } else if (haviaReinicio) {
          linhaDeSistema('erro', 'Não consegui cancelar. Aperte Win+R e rode: shutdown /a');
        }
      } else if (r.status !== 401) {
        linhaDeSistema('erro', textoDoErro(r.dados, 'Não consegui parar. Aperte Parar de novo.'));
      }
    } catch (erro) {
      linhaDeSistema('erro', 'Sem contato com o Jarvis. O pedido de parada não chegou. Aperte Parar de novo.');
    }
    atualizarEstado().catch(function () {});
  }

  function mudarSimulacao() {
    var ligada = elAlternaSimulacao.checked;
    api.pedir('/api/simulacao', { ligada: ligada }).then(function (r) {
      if (!r.ok && r.status !== 401) {
        linhaDeSistema('erro', textoDoErro(r.dados, 'Não consegui mudar o modo simulação.'));
      }
      return atualizarEstado();
    }).catch(function () {
      elAlternaSimulacao.checked = !ligada;
      linhaDeSistema('erro', 'Sem contato com o Jarvis. O modo simulação não mudou.');
    });
  }

  function mudarModo() {
    var modo = elSeletorModo.value;
    api.pedir('/api/modo', { modo: modo }).then(function (r) {
      if (!r.ok && r.status !== 401) {
        linhaDeSistema('erro', textoDoErro(r.dados, 'Não consegui mudar o modo.'));
      }
      return atualizarEstado();
    }).catch(function () {
      if (estado && estado.modo) {
        elSeletorModo.value = estado.modo;
      }
      linhaDeSistema('erro', 'Sem contato com o Jarvis. O modo não mudou.');
    });
  }

  // ---------------------------------------------------------------------
  // Painéis
  // ---------------------------------------------------------------------

  function limparFilhos(no) {
    no.replaceChildren();
  }

  function carregarHoje() {
    var estadoEl = porId('hoje-estado');
    var lista = porId('hoje-lista');
    estadoEl.textContent = 'Carregando…';
    return api.pedir('/api/hoje').then(function (r) {
      limparFilhos(lista);
      if (!r.ok || !r.dados || !Array.isArray(r.dados.acoes)) {
        estadoEl.textContent = 'Não consegui carregar o que foi feito hoje.';
        return;
      }
      estadoEl.textContent = r.dados.acoes.length ? '' : 'Nada registrado hoje.';
      r.dados.acoes.forEach(function (acao) {
        var item = criar('li', 'item-painel');
        var topo = criar('p', 'item-titulo', '');
        topo.appendChild(criar('span', 'item-hora numero', formatarQuando(acao.quando)));
        topo.appendChild(document.createTextNode(' ' + String(acao.frase || acao.ferramenta || '')));
        item.appendChild(topo);
        var partes = [];
        if (acao.fase) { partes.push(String(acao.fase)); }
        if (acao.risco) { partes.push('risco ' + palavraDoRisco(acao.risco)); }
        if (acao.resultado) { partes.push('resultado: ' + String(acao.resultado)); }
        if (acao.decisao) { partes.push('decisão: ' + String(acao.decisao)); }
        if (acao.motivo) { partes.push('motivo: ' + String(acao.motivo)); }
        if (partes.length) {
          item.appendChild(criar('p', 'item-detalhe', partes.join(' · ')));
        }
        lista.appendChild(item);
      });
    }).catch(function () {
      limparFilhos(lista);
      estadoEl.textContent = 'Sem contato com o Jarvis. Tente abrir de novo.';
    });
  }

  function carregarMemoria() {
    var estadoEl = porId('memoria-estado');
    var contagens = porId('memoria-contagens');
    var lista = porId('memoria-lista');
    estadoEl.textContent = 'Carregando…';
    return api.pedir('/api/memoria').then(function (r) {
      limparFilhos(lista);
      contagens.textContent = '';
      if (!r.ok || !r.dados || !Array.isArray(r.dados.fatos)) {
        estadoEl.textContent = 'Não consegui carregar a memória.';
        return;
      }
      estadoEl.textContent = r.dados.fatos.length ? '' : 'Nenhum fato guardado.';
      var c = r.dados.contagens || {};
      contagens.textContent = 'Fatos: ' + (c.fatos || 0) + ' · Falas: ' + (c.falas || 0) + ' · Resumos: ' + (c.resumos || 0);
      r.dados.fatos.forEach(function (fato) {
        var item = criar('li', 'item-painel');
        item.appendChild(criar('p', 'item-titulo', fato.chave));
        item.appendChild(criar('p', 'item-valor', fato.valor));
        var meta = [];
        if (fato.origem) { meta.push('origem: ' + String(fato.origem)); }
        if (fato.atualizado_em) { meta.push('atualizado em ' + formatarQuando(fato.atualizado_em)); }
        if (meta.length) {
          item.appendChild(criar('p', 'item-detalhe', meta.join(' · ')));
        }
        lista.appendChild(item);
      });
    }).catch(function () {
      limparFilhos(lista);
      estadoEl.textContent = 'Sem contato com o Jarvis. Tente abrir de novo.';
    });
  }

  function fecharPainel(nome) {
    var p = paineis[nome];
    p.painel.hidden = true;
    p.botao.setAttribute('aria-expanded', 'false');
  }

  function alternarPainel(nome) {
    var p = paineis[nome];
    var abrir = p.painel.hidden;
    Object.keys(paineis).forEach(fecharPainel);
    if (abrir) {
      p.painel.hidden = false;
      p.botao.setAttribute('aria-expanded', 'true');
      var carga = p.carregar();
      if (carga && typeof carga.catch === 'function') {
        carga.catch(function () {});
      }
    } else {
      p.botao.focus();
    }
  }

  // ---------------------------------------------------------------------
  // Ligações e partida
  // ---------------------------------------------------------------------

  var tiques = 0;
  function tique() {
    atualizarPrazo();
    atualizarDesligamento();
    tiques += 1;
    if (desligamentoFim !== null && tiques % 5 === 0) {
      atualizarEstado().catch(function () {});
    }
  }

  function ligarControles() {
    elFormulario.addEventListener('submit', function (ev) {
      ev.preventDefault();
      enviarMensagem();
    });
    elEntrada.addEventListener('keydown', function (ev) {
      if (ev.key === 'Enter' && !ev.shiftKey && !ev.isComposing) {
        ev.preventDefault();
        enviarMensagem();
      }
    });
    elParar.addEventListener('click', parar);
    document.addEventListener('keydown', function (ev) {
      if (ev.key === 'Escape' && !ev.repeat) {
        ev.preventDefault();
        parar();
      }
    });
    cartao.confirmar.addEventListener('click', function () { responderCartao(true); });
    cartao.recusar.addEventListener('click', function () { responderCartao(false); });
    elAlternaSimulacao.addEventListener('change', mudarSimulacao);
    elSeletorModo.addEventListener('change', mudarModo);
    Object.keys(paineis).forEach(function (nome) {
      paineis[nome].botao.addEventListener('click', function () { alternarPainel(nome); });
    });
    Array.prototype.forEach.call(document.querySelectorAll('[data-fechar]'), function (botao) {
      botao.addEventListener('click', function () {
        var nome = botao.getAttribute('data-fechar');
        fecharPainel(nome);
        paineis[nome].botao.focus();
      });
    });
    setInterval(tique, 1000);
  }

  async function iniciar() {
    if (!api.temToken) {
      semAcesso();
      return;
    }
    ligarControles();
    var pronto = await sincronizarInicio();
    if (pronto) {
      await carregarMaestro();
      laco();
    }
  }

  iniciar();
})();
