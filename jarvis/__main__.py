"""Entrada do Jarvis: `python -m jarvis <comando>`.

Comandos: iniciar (o padrão), guardar-chave, remover-chave, diga-oi, conferir e os três de preparo do
Maestro (maestro-parear, maestro-preparar e maestro-esquecer).
A chave de API nunca é impressa, nem em caso de erro: ela só passa pela memória deste processo. O mesmo
vale para o código de pareamento do Maestri e a credencial do Wire.
As funções recebem o cofre, a raiz do projeto, o `getpass` e o resto por parâmetro, com padrão, para os testes trocarem.
"""
from __future__ import annotations

import argparse
import dataclasses
import getpass
import http.client
import re
import secrets
import sqlite3
import sys
import threading
import time
from collections.abc import Callable
from datetime import date, datetime
from importlib import metadata
from pathlib import Path

from jarvis import cofre as _cofre_do_windows
from jarvis import janela
from jarvis.auditoria import Auditoria, FalhaAuditoria
from jarvis.banco import abrir as abrir_banco
from jarvis.caminhos import RAIZ, Caminhos, GravacaoNaoConferida, gravar_conferindo
from jarvis.cerebro.anthropic_adaptador import VERSAO_DO_PACOTE, CerebroAnthropic
from jarvis.cerebro.demonstracao import CerebroDemonstracao
from jarvis.cerebro.pedido import bytes_do_pedido
from jarvis.cofre import NOME_CHAVE_API, ErroCofre
from jarvis.config import Config, ConfigInvalida, carregar
from jarvis.ferramentas import RegistroDivergente, conferir_registro
from jarvis.gasto import Gasto, TetoAtingido, pior_caso_usd
from jarvis.maestro import ajuste as ajuste_maestro
from jarvis.maestro import escuta, tls
from jarvis.maestro.ajuste import Ajuste, AjusteInvalido
from jarvis.maestro.servico import Maestro
from jarvis.maestro.tipos import ErroWire
from jarvis.maestro.wire import NOME_NO_COFRE, Ponte, parear
from jarvis.mascara import mascarar
from jarvis.montagem import montar_sessao
from jarvis.servidor import criar_servidor
from jarvis.texto import limpar_texto
from jarvis.tipos import ErroCerebro

PREFIXO_DA_CHAVE = "sk-ant-"
MIN_CARACTERES_DA_CHAVE = 40
MAX_TOKENS_DIGA_OI = 1024
ESFORCO_DIGA_OI = "low"
TAREFA_DIGA_OI = "diga-oi"                              # a tarefa leva a data: o teto da tarefa vale por dia
PEDIDO_DIGA_OI = "Diga apenas: oi"
SISTEMA_DIGA_OI = "Você é o Jarvis, assistente pessoal. Responda em português do Brasil."

_PASTA_WEB = Path(__file__).resolve().parent / "web"
_PASTAS_PROTEGIDAS = ("Documents", "Documentos", "Pictures", "Imagens", "Videos", "Vídeos", "Music", "Músicas",
                      "Desktop", "Área de Trabalho")

AJUDA = """Jarvis, o assistente pessoal.

Uso: python -m jarvis [comando]

Comandos:
  iniciar        abre o Jarvis (é o padrão). Opções:
                   --cerebro-teste  usa o cérebro de teste: sem chave, sem pacote, sem rede
                   --sem-janela     só mostra o endereço, não abre a janela
                   --porta N        usa a porta N (o padrão é uma porta livre)
  guardar-chave  guarda a chave de API no cofre do Windows (nada aparece na tela)
  remover-chave  apaga a chave do cofre do Windows
  diga-oi        faz uma chamada de verdade ao modelo, para conferir a chave e o pacote
  conferir       confere se este computador está pronto para o Jarvis
  maestro-parear    pareia o Jarvis com o Maestri (o código de 6 dígitos não aparece na tela)
  maestro-preparar  escolhe o terminal do Maestro e, se o senhor quiser, liga o modo chat. Opção:
                      --desligar-chat  desliga o modo chat no terminal já escolhido
  maestro-esquecer  revoga o aparelho "Jarvis" no Maestri e apaga a credencial e o ajuste
"""

_DICA_DO_TESTE = ("Para ver o Jarvis funcionando sem chave e sem o pacote, rode:\n"
                  "  python -m jarvis iniciar --cerebro-teste")


class _Sair(Exception):
    """Fim do comando, com o código de saída já decidido (a mensagem já foi impressa)."""

    def __init__(self, codigo: int):
        super().__init__(codigo)
        self.codigo = codigo


@dataclasses.dataclass
class _Ambiente:
    cofre: object
    raiz: Path
    getpass_fn: Callable[[str], str]
    win: object
    perfil: Path
    fabrica_cerebro: Callable[[str], object]
    esperar: Callable[[], None]
    abrir_janela: Callable[[str, Path], bool]
    executar_comando: Callable[[list[str]], int] | None
    perguntar: Callable[[str], str] = input
    quem_escuta: Callable[[int], dict] = escuta.quem_escuta
    ler_chave: Callable[..., tuple[str, str]] = tls.ler_chave_do_servidor
    conectar_wire: Callable[[int, str, float], http.client.HTTPConnection] = tls.conectar_fixado


def _dizer(texto: str = "") -> None:
    print(texto)


def _versao_do_pacote() -> str | None:
    """A versão instalada do pacote `anthropic`, ou None. Lê só os metadados: não importa o pacote."""
    try:
        return metadata.version("anthropic")
    except metadata.PackageNotFoundError:
        return None


def _esperar_ate_ctrl_c() -> None:
    try:
        while True:
            time.sleep(0.2)
    except KeyboardInterrupt:
        pass


class _Analisador(argparse.ArgumentParser):
    def error(self, message: str):                       # a mensagem do argparse é em inglês: não vai à pessoa
        self.exit(2, "Não entendi o que foi digitado. Para ver os comandos: python -m jarvis --ajuda\n")


def _analisador() -> argparse.ArgumentParser:
    p = _Analisador(prog="python -m jarvis", add_help=False)
    sub = p.add_subparsers(dest="comando", parser_class=_Analisador)
    ini = sub.add_parser("iniciar", add_help=False)
    ini.add_argument("--cerebro-teste", action="store_true")
    ini.add_argument("--sem-janela", action="store_true")
    ini.add_argument("--porta", type=int, default=None)
    for nome in ("guardar-chave", "remover-chave", "diga-oi", "conferir", "maestro-parear", "maestro-esquecer"):
        sub.add_parser(nome, add_help=False)
    preparar = sub.add_parser("maestro-preparar", add_help=False)
    preparar.add_argument("--desligar-chat", action="store_true")
    return p


# ----- configuração e chave -----

def _carregar_config(caminhos: Caminhos) -> Config:
    try:
        return carregar(caminhos.config)
    except ConfigInvalida as erro:
        _dizer(f"A configuração não está certa: {erro}")
        raise _Sair(1) from None


def _exigir_chave(amb: _Ambiente) -> str:
    try:
        chave = amb.cofre.ler(NOME_CHAVE_API)
    except (ErroCofre, ValueError) as erro:
        _dizer(f"Não consegui ler o cofre do Windows: {erro}")
        raise _Sair(1) from None
    if not chave:
        _dizer("Falta a chave de API da Anthropic no cofre do Windows.")
        _dizer("Para guardá-la, rode: python -m jarvis guardar-chave")
        _dizer(_DICA_DO_TESTE)
        raise _Sair(2)
    return chave


# ----- iniciar -----

def _iniciar(args: argparse.Namespace, amb: _Ambiente) -> int:
    caminhos = Caminhos.de(amb.raiz)
    config = _carregar_config(caminhos)
    if args.porta is not None and not 0 <= args.porta <= 65535:
        _dizer("A porta precisa estar entre 0 e 65535.")
        return 2
    if args.cerebro_teste:
        cerebro, resumo, nome = CerebroDemonstracao(), None, "demonstracao"     # sem resumo de mentira na memória
        config = dataclasses.replace(config, simulacao=True)
    else:
        chave = _exigir_chave(amb)
        if _versao_do_pacote() is None:
            _dizer(f"Falta o pacote da Anthropic (versão {VERSAO_DO_PACOTE}), que ainda não foi instalado.")
            _dizer(_DICA_DO_TESTE)
            return 2
        cerebro, resumo, nome = amb.fabrica_cerebro(chave), amb.fabrica_cerebro(chave), "anthropic"
        del chave

    maestro, aviso_do_maestro = _maestro_do_arranque(caminhos, amb)
    try:
        sessao = montar_sessao(caminhos, config, cerebro=cerebro, cerebro_resumo=resumo, win=amb.win,
                               perfil=amb.perfil, nome_do_cerebro=nome, executar_comando=amb.executar_comando,
                               maestro=maestro)
    except (RegistroDivergente, OSError, sqlite3.Error) as erro:
        _dizer(f"Não consegui montar o Jarvis: {erro}")
        return 1
    if aviso_do_maestro:
        sessao.avisos.append(aviso_do_maestro)

    token = secrets.token_urlsafe(32)
    porta = args.porta if args.porta is not None else config.porta
    try:
        servidor = criar_servidor(sessao, token=token, pasta_web=_PASTA_WEB, porta=porta)
    except OSError as erro:
        sessao.encerrar()
        _dizer(f"Não consegui abrir a porta {porta}: {erro}")
        return 1
    fio = threading.Thread(target=servidor.serve_forever, kwargs={"poll_interval": 0.1},
                           name="jarvis-servidor", daemon=True)
    fio.start()
    try:
        sessao.iniciar_maestro()                           # sem Maestro preparado, não cria linha nenhuma
        url =f"http://127.0.0.1:{servidor.server_address[1]}/#t={token}"
        if args.cerebro_teste:
            _dizer("Modo de teste: o Jarvis responde por regras fixas, não usa a rede nem a chave, e a simulação "
                   "está ligada (nada de verdade acontece nas ações amarelas e vermelhas).")
        for aviso in sessao.avisos:
            _dizer(f"Aviso: {aviso}")
        if args.sem_janela:
            _dizer("Jarvis pronto. Abra este endereço no navegador:")
            _dizer(url)
        elif amb.abrir_janela(url, caminhos.perfil_navegador):
            _dizer("A janela do Jarvis foi aberta.")
        else:
            _dizer("Não achei o Edge nem o Chrome para abrir a janela. Abra este endereço no navegador:")
            _dizer(url)
        _dizer("Para fechar o Jarvis, aperte Ctrl+C aqui.")
        amb.esperar()
    except KeyboardInterrupt:
        pass
    finally:
        try:
            sessao.encerrar()                              # também cancela um reinício agendado
        finally:
            servidor.shutdown()
            servidor.server_close()
            fio.join(5)
    _dizer("Jarvis encerrado.")
    return 0


# ----- chave -----

def _guardar_chave(amb: _Ambiente) -> int:
    try:
        digitada = amb.getpass_fn("Cole a chave de API e aperte Enter (nada aparece na tela): ")
    except (EOFError, KeyboardInterrupt):
        _dizer("Cancelado. Nada foi guardado.")
        return 1
    chave = digitada.strip()
    del digitada
    if not chave.startswith(PREFIXO_DA_CHAVE) or len(chave) < MIN_CARACTERES_DA_CHAVE:
        _dizer(f"Isso não parece uma chave de API da Anthropic: ela começa com {PREFIXO_DA_CHAVE} e tem pelo menos "
               f"{MIN_CARACTERES_DA_CHAVE} caracteres. Nada foi guardado.")
        return 1
    try:
        amb.cofre.guardar(NOME_CHAVE_API, chave)
        lida = amb.cofre.ler(NOME_CHAVE_API)
    except (ErroCofre, ValueError) as erro:
        _dizer(f"Não consegui guardar a chave no cofre do Windows: {erro}")
        return 1
    if lida != chave:
        _dizer("O cofre do Windows devolveu outra coisa ao reler a chave. Rode guardar-chave de novo.")
        return 1
    _dizer(f"Chave guardada no cofre do Windows ({len(chave)} caracteres) e conferida. "
           "Nada foi escrito em arquivo.")
    return 0


def _remover_chave(amb: _Ambiente) -> int:
    try:
        havia = amb.cofre.remover(NOME_CHAVE_API)
    except (ErroCofre, ValueError) as erro:
        _dizer(f"Não consegui apagar do cofre do Windows: {erro}")
        return 1
    if havia:
        _dizer("A chave foi apagada do cofre do Windows.")
        _dizer("Para ela deixar de valer de vez, revogue-a também em platform.claude.com, nas chaves de API.")
    else:
        _dizer("Não havia chave no cofre do Windows.")
    return 0


# ----- Maestro -----

_CODIGO_DE_PAREAMENTO = re.compile(r"[0-9]{6}")       # \d aceitaria dígitos de outras escritas
_NUMERO_NA_LISTA = re.compile(r"[0-9]{1,4}")
_PERGUNTA_DO_CODIGO = "Código de pareamento do Maestri (6 dígitos; nada aparece na tela): "
_PERGUNTA_DA_LISTA = ("Vou pedir ao Maestri a lista de terminais. Isso pode acordar terminais parados. "
                      "Continuo? (s/N) ")
_PERGUNTA_DO_CHAT = ("Ligar o modo chat neste terminal agora? Isso muda como o Maestro recebe e responde as suas "
                     "mensagens. (s/N) ")
_COMO_REVOGAR = 'Para revogar à mão: no Maestri, Configurações > aba Wire > Dispositivos > Revogar "Jarvis".'
_PEDE_PAREAR = "O Jarvis ainda não foi pareado com o Maestri. Rode antes: python -m jarvis maestro-parear"
_CORTE_DO_NOME = 80


def _mostravel(texto: object) -> str:
    """Texto vindo do Maestri, pronto para a tela: sem segredo e sem caractere de controle ou de direção."""
    return limpar_texto(mascarar(texto if isinstance(texto, str) else ""), _CORTE_DO_NOME).strip()


def _credencial_do_cofre(amb: _Ambiente) -> Callable[[], str | None]:
    """A leitura da credencial que a ponte faz a cada pedido. Erro do cofre vira `ErroWire`, não outra exceção."""
    def ler() -> str | None:
        try:
            return amb.cofre.ler(NOME_NO_COFRE)
        except (ErroCofre, ValueError):
            raise ErroWire("credencial", "Não consegui ler a credencial do Maestri no cofre do Windows.") from None
    return ler


def _ponte(amb: _Ambiente, aj: Ajuste) -> Ponte:
    return Ponte(credencial=_credencial_do_cofre(amb),
                 conectar=lambda tempo_s: amb.conectar_wire(aj.porta, aj.chave_hex, tempo_s))


def _ponte_do_arranque(amb: _Ambiente, aj: Ajuste) -> Ponte:
    """A ponte do dia a dia. Até a conferência de quem escuta na porta passar uma vez, cada conexão a refaz
    antes de abrir o soquete; enquanto falha, nada é aberto e o pedido sobe como `outro_programa`, com a frase
    do motivo (a faixa diz qual). Assim o Jarvis aberto antes do Maestri se recupera quando ele abre."""
    aprovada = threading.Event()

    def conectar(tempo_s: float) -> http.client.HTTPConnection:
        if not aprovada.is_set():
            ok, frase = escuta.conferir(aj.porta, quem=amb.quem_escuta)
            if not ok:
                raise ErroWire("outro_programa", frase)
            aprovada.set()
        return amb.conectar_wire(aj.porta, aj.chave_hex, tempo_s)

    return Ponte(credencial=_credencial_do_cofre(amb), conectar=conectar)


def _maestro_do_arranque(caminhos: Caminhos, amb: _Ambiente) -> tuple[Maestro | None, str]:
    """O Maestro que a sessão recebe e um aviso para a sessão. Sem dados/maestro.json: nada (nem cofre nem rede)."""
    try:
        aj = ajuste_maestro.ler(caminhos.maestro)
    except AjusteInvalido as erro:
        maestro = Maestro(ajuste=None, ponte=None, auditoria=Auditoria(caminhos.auditoria), mascarar=mascarar,
                          aviso_inicial=str(erro))
        return maestro, f"O Maestro ficou desligado. {erro}"
    if aj is None:
        return None, ""
    maestro = Maestro(ajuste=aj, ponte=_ponte_do_arranque(amb, aj), auditoria=Auditoria(caminhos.auditoria),
                      mascarar=mascarar)
    return maestro, ""


def _ler_credencial_do_maestro(amb: _Ambiente) -> str | None:
    try:
        return amb.cofre.ler(NOME_NO_COFRE)
    except (ErroCofre, ValueError) as erro:
        _dizer(f"Não consegui ler o cofre do Windows: {erro}")
        raise _Sair(1) from None


def _conferir_quem_escuta(amb: _Ambiente, porta: int) -> None:
    ok, frase = escuta.conferir(porta, quem=amb.quem_escuta)
    if not ok:
        _dizer(frase)
        _dizer("Nada foi enviado ao Maestri.")
        raise _Sair(1)


def _sim(amb: _Ambiente, pergunta: str) -> bool:
    try:
        resposta = amb.perguntar(pergunta)
    except (EOFError, KeyboardInterrupt):
        return False
    return isinstance(resposta, str) and resposta.strip().lower() in ("s", "sim")


def _frase_do_pareamento(erro: ErroWire) -> str:
    if erro.codigo == "espera":
        return "Muitas tentativas. Espere um pouco e tente de novo."
    if erro.codigo == "credencial":
        return "O Maestri não aceitou o código. Confira o código na tela do Maestri e rode maestro-parear de novo."
    return erro.mensagem


def _maestro_parear(amb: _Ambiente) -> int:
    caminhos = Caminhos.de(amb.raiz)
    if _ler_credencial_do_maestro(amb):
        _dizer("Já existe um pareamento. Rode maestro-esquecer antes.")
        return 1
    try:
        anterior = ajuste_maestro.ler(caminhos.maestro)
    except AjusteInvalido:
        anterior = None                                    # o arquivo é regravado inteiro no fim
    porta = anterior.porta if anterior is not None else Ajuste().porta

    _conferir_quem_escuta(amb, porta)
    try:
        _endereco, impressao = amb.ler_chave(porta)
    except ErroWire as erro:
        _dizer(erro.mensagem)
        return 1
    _dizer(f"Impressão digital da chave do Maestri: {impressao}")
    _dizer("Se o pareamento der certo, eu guardo esta chave. Se ela mudar um dia, eu paro e aviso.")

    try:
        digitado = amb.getpass_fn(_PERGUNTA_DO_CODIGO)
    except (EOFError, KeyboardInterrupt):
        _dizer("Cancelado. Nada foi enviado.")
        return 1
    codigo = digitado.strip() if isinstance(digitado, str) else ""
    del digitado
    if not _CODIGO_DE_PAREAMENTO.fullmatch(codigo):
        _dizer("O código de pareamento tem exatamente 6 dígitos. Nada foi enviado.")
        return 1
    try:
        resultado = parear(lambda tempo_s: amb.conectar_wire(porta, impressao, tempo_s), codigo=codigo)
    except ErroWire as erro:
        _dizer(_frase_do_pareamento(erro))
        return 1
    finally:
        del codigo
    token = resultado["token"]

    try:
        amb.cofre.guardar(NOME_NO_COFRE, token)
        lida, falha = amb.cofre.ler(NOME_NO_COFRE), ""
    except (ErroCofre, ValueError) as erro:
        lida, falha = None, f": {erro}"
    if lida != token:
        _dizer(f"Não consegui guardar a credencial do Maestri no cofre do Windows{falha}.")
        _apagar_credencial_sem_aviso(amb)
        _dizer('O aparelho "Jarvis" já foi criado no Maestri e precisa ser revogado lá.')
        _dizer(_COMO_REVOGAR)
        return 1

    try:
        caminhos.garantir()
        ajuste_maestro.gravar(caminhos.maestro, Ajuste(porta=porta, chave_hex=impressao,
                                                       aparelho_id=resultado["aparelho_id"]))
    except (OSError, GravacaoNaoConferida, AjusteInvalido) as erro:
        _dizer(f"Não consegui gravar o arquivo de ajuste do Maestro: {erro}")
        _apagar_credencial_sem_aviso(amb)
        _dizer('O aparelho "Jarvis" já foi criado no Maestri e precisa ser revogado lá.')
        _dizer(_COMO_REVOGAR)
        return 1

    _dizer('Pareado. O aparelho "Jarvis" nasceu no Maestri com Controle total.')
    _dizer("Para revogar: no Maestri, Configurações > aba Wire > Dispositivos.")
    _dizer("Próximo passo: python -m jarvis maestro-preparar")
    return 0


def _apagar_credencial_sem_aviso(amb: _Ambiente) -> None:
    try:
        amb.cofre.remover(NOME_NO_COFRE)
    except (ErroCofre, ValueError):
        pass


def _exigir_pareamento(amb: _Ambiente, caminhos: Caminhos) -> tuple[Ajuste, Ponte]:
    """Credencial e ajuste presentes, o Maestri na porta e falando a versão certa; senão, `_Sair(1)`."""
    if not _ler_credencial_do_maestro(amb):
        _dizer(_PEDE_PAREAR)
        raise _Sair(1)
    try:
        aj = ajuste_maestro.ler(caminhos.maestro)
    except AjusteInvalido as erro:
        _dizer(f"{erro} Rode maestro-esquecer e depois maestro-parear.")
        raise _Sair(1) from None
    if aj is None:
        _dizer(_PEDE_PAREAR)
        raise _Sair(1)
    _conferir_quem_escuta(amb, aj.porta)
    ponte = _ponte(amb, aj)
    try:
        ponte.exigir_compativel()
    except ErroWire as erro:
        _dizer(erro.mensagem)
        raise _Sair(1) from None
    return aj, ponte


def _mudar_chat(ponte: Ponte, terminal_id: str, ligar: bool) -> int:
    palavra = "ligado" if ligar else "desligado"
    try:
        ponte.mudar_chat(terminal_id, ligar)
        retrato = ponte.conversa(terminal_id)
    except ErroWire as erro:
        _dizer(erro.mensagem)
        return 1
    if retrato.chat_ligado is ligar:
        _dizer(f"O modo chat está {palavra} neste terminal.")
        return 0
    _dizer(f"Pedi a mudança, mas o Maestri não mostra o modo chat {palavra}. Confira na tela do Maestri.")
    return 1


def _maestro_preparar(args: argparse.Namespace, amb: _Ambiente) -> int:
    caminhos = Caminhos.de(amb.raiz)
    aj, ponte = _exigir_pareamento(amb, caminhos)
    if args.desligar_chat:
        if not aj.terminal_id:
            _dizer("Nenhum terminal foi escolhido ainda. Rode antes: python -m jarvis maestro-preparar")
            return 1
        nome = _mostravel(aj.terminal_nome) or aj.terminal_id
        if not _sim(amb, f"Desligar o modo chat no terminal {nome}? Sem ele o Jarvis não manda mensagens ao "
                         "Maestro. (s/N) "):
            _dizer("Nada foi mudado.")
            return 1
        return _mudar_chat(ponte, aj.terminal_id, False)

    if not _sim(amb, _PERGUNTA_DA_LISTA):
        _dizer("Nada foi pedido ao Maestri.")
        return 1
    try:
        terminais = ponte.terminais()
    except ErroWire as erro:
        _dizer(erro.mensagem)
        return 1
    if not terminais:
        _dizer("O Maestri não mostrou nenhum terminal. Nada foi mudado.")
        return 1
    for numero, cartao in enumerate(terminais, 1):
        partes = [_mostravel(cartao["nome"]) or "(sem nome)"]
        partes += [p for p in (_mostravel(cartao["andar"]), _mostravel(cartao["agente"])) if p]
        marcas = [marca for marca, tem in (("[modo Maestro]", cartao["maestro"]), ("[rodando]", cartao["rodando"]),
                                           ("[chat]", cartao["chat"])) if tem]
        _dizer(f"{numero}. {' — '.join(partes)}" + (f"  {' '.join(marcas)}" if marcas else ""))

    try:
        escolha = amb.perguntar("Número do terminal do Maestro: ")
        escolha = escolha.strip() if isinstance(escolha, str) else ""
        if not _NUMERO_NA_LISTA.fullmatch(escolha) or not 1 <= int(escolha) <= len(terminais):
            _dizer("Esse número não está na lista. Nada foi mudado.")
            return 1
        cartao = terminais[int(escolha) - 1]
        nome = amb.perguntar("Para confirmar, digite o nome desse terminal, igual: ")
    except (EOFError, KeyboardInterrupt):
        _dizer("Cancelado. Nada foi mudado.")
        return 1
    if not cartao["nome"] or not isinstance(nome, str) or nome.strip() != cartao["nome"]:
        _dizer("Os nomes não batem. Nada foi mudado.")
        return 1

    try:
        ajuste_maestro.gravar(caminhos.maestro, dataclasses.replace(aj, terminal_id=cartao["id"],
                                                                    terminal_nome=cartao["nome"]))
    except (OSError, GravacaoNaoConferida, AjusteInvalido) as erro:
        _dizer(f"Não consegui gravar o arquivo de ajuste do Maestro: {erro}")
        return 1
    _dizer(f"Terminal do Maestro guardado: {_mostravel(cartao['nome'])}.")

    if not cartao["chat"]:
        if _sim(amb, _PERGUNTA_DO_CHAT):
            if _mudar_chat(ponte, cartao["id"], True) != 0:
                return 1
        else:
            _dizer("O modo chat continua desligado. Sem ele o Jarvis só lê. Para ligar depois, rode maestro-preparar.")
    _dizer("Pronto. Abra o Jarvis com: python -m jarvis")
    return 0


def _revogar(amb: _Ambiente, aj: Ajuste) -> bool:
    """Pede ao Maestri para revogar o próprio aparelho e confere: um pedido que exige credencial tem de dar
    `credencial` (o `/api/info` do Maestri responde sem credencial e não serve para conferir)."""
    ok, frase = escuta.conferir(aj.porta, quem=amb.quem_escuta)
    if not ok:
        _dizer(frase)                                      # a credencial não vai a outro programa
        return False
    ponte = _ponte(amb, aj)
    try:
        ponte.revogar(aj.aparelho_id)
    except ErroWire as erro:
        _dizer(erro.mensagem)
        return False
    try:
        ponte.conferir_credencial()
    except ErroWire as erro:
        return erro.codigo == "credencial"
    return False


def _maestro_esquecer(amb: _Ambiente) -> int:
    caminhos = Caminhos.de(amb.raiz)
    try:
        credencial, havia = amb.cofre.ler(NOME_NO_COFRE), False
    except (ErroCofre, ValueError) as erro:
        _dizer(f"Não consegui ler o cofre do Windows: {erro}")
        credencial, havia = None, True
    try:
        aj = ajuste_maestro.ler(caminhos.maestro)
    except AjusteInvalido:
        aj, havia = None, True
    havia = havia or bool(credencial) or aj is not None

    revogado = bool(credencial) and aj is not None and bool(aj.aparelho_id) and _revogar(amb, aj)
    del credencial

    ficou = False
    try:
        amb.cofre.remover(NOME_NO_COFRE)
    except (ErroCofre, ValueError) as erro:
        _dizer(f"Não consegui apagar a credencial do Maestri do cofre do Windows: {erro}")
        ficou = True
    try:
        ajuste_maestro.apagar(caminhos.maestro)
    except OSError as erro:
        _dizer(f"Não consegui apagar o arquivo de ajuste do Maestro: {erro}")
        ficou = True

    if not havia:
        _dizer("Não havia pareamento com o Maestri neste computador.")
        return 1 if ficou else 0
    if revogado:
        _dizer('O Maestri revogou o aparelho "Jarvis".')
    else:
        _dizer('Não consegui confirmar que o Maestri revogou o aparelho "Jarvis".')
        _dizer(_COMO_REVOGAR)
    if ficou:
        return 1
    _dizer("A credencial e o arquivo de ajuste do Maestro foram apagados deste computador.")
    return 0


# ----- diga-oi -----

def _diga_oi(amb: _Ambiente) -> int:
    caminhos = Caminhos.de(amb.raiz)
    config = _carregar_config(caminhos)
    chave = _exigir_chave(amb)
    cerebro = amb.fabrica_cerebro(chave)
    del chave
    caminhos.garantir()
    con, trava = abrir_banco(caminhos.banco)
    try:
        gasto = Gasto(con, trava, teto_dia_usd=config.teto_dia_usd, teto_tarefa_usd=config.teto_tarefa_usd)
        gasto.criar_esquema()
        mensagens = [{"role": "user", "content": [{"type": "text", "text": PEDIDO_DIGA_OI}]}]
        reserva_usd = pior_caso_usd(
            config.modelo, bytes_do_pedido(mensagens=mensagens, ferramentas=[], sistema=SISTEMA_DIGA_OI),
            MAX_TOKENS_DIGA_OI)
        try:
            reserva = gasto.reservar(f"{TAREFA_DIGA_OI}-{date.today().isoformat()}", reserva_usd)
        except TetoAtingido as teto:
            _dizer(str(teto))
            return 1
        try:
            resposta = cerebro.pensar(
                mensagens, [], sistema=SISTEMA_DIGA_OI, modelo=config.modelo, max_tokens=MAX_TOKENS_DIGA_OI,
                esforco=ESFORCO_DIGA_OI, ao_texto=lambda _pedaco: None, parado=threading.Event())
        except ErroCerebro as erro:
            _acertar_reserva(gasto, reserva, config.modelo, enviado=erro.enviado)
            _dizer(erro.mensagem)
            return 2 if erro.tipo == "pacote_ausente" else 1
        except Exception as erro:
            _acertar_reserva(gasto, reserva, config.modelo, enviado=True)
            _dizer(f"Erro inesperado ({type(erro).__name__}). Nada foi mostrado para não vazar a chave.")
            return 1
        usd, estimado = gasto.liquidar(reserva, resposta.modelo, resposta.uso)
        texto = limpar_texto(mascarar(resposta.texto or ""), 500).strip() or "(sem texto)"
        _dizer(f"Resposta: {texto}")
        uso = resposta.uso
        _dizer(f"Custo: US$ {usd:.6f}{' (estimado)' if estimado else ''} — {uso.entrada} tokens de entrada, "
               f"{uso.saida} de saída, {uso.cache_leitura} lidos do cache, {uso.cache_escrita} gravados no cache.")
        return 0
    finally:
        con.close()


def _acertar_reserva(gasto: Gasto, reserva, modelo: str, *, enviado: bool) -> None:
    """Pedido enviado e interrompido paga a reserva (estimada); pedido que não saiu devolve a reserva."""
    try:
        if enviado:
            gasto.liquidar(reserva, modelo, None)
        else:
            gasto.cancelar(reserva)
    except ValueError:
        pass


# ----- conferir -----

def _pasta_protegida(raiz: Path, perfil: Path) -> str | None:
    """O nome da pasta protegida do perfil (Documentos, Imagens, ...) que contém a raiz, ou None."""
    def resolvida(p: Path) -> Path:
        try:
            return Path(p).resolve()
        except OSError:
            return Path(p).absolute()

    alvo = resolvida(raiz)
    base = resolvida(perfil)
    bases = [base]
    try:
        bases += [p for p in base.glob("OneDrive*") if p.is_dir()]
    except OSError:
        pass
    for pasta in bases:
        for nome in _PASTAS_PROTEGIDAS:
            if alvo.is_relative_to(pasta / nome):
                return nome
    return None


def _conferir(amb: _Ambiente) -> int:
    caminhos = Caminhos.de(amb.raiz)
    marca = secrets.token_hex(6)
    obrigatorias: list[tuple[str, bool, str]] = []
    informativas: list[tuple[str, str]] = []

    def obrigatoria(titulo: str, ok: bool, detalhe: str) -> None:
        obrigatorias.append((titulo, ok, detalhe))

    # versão do Python
    v = sys.version_info
    obrigatoria("Versão do Python", v >= (3, 13), f"{v.major}.{v.minor}.{v.micro} (a v1 pede 3.13 ou mais nova)")

    # configuração (lida antes, porque a montagem abaixo usa)
    try:
        config = carregar(caminhos.config)
        config_ok, config_texto = True, ("carregada de dados/config.json" if caminhos.config.exists()
                                         else "sem dados/config.json: valem os valores padrão")
    except ConfigInvalida as erro:
        config, config_ok, config_texto = Config(), False, str(erro)

    # gravar e reler um arquivo em dados/
    arquivo = caminhos.dados / f"conferir-{marca}.tmp"
    try:
        caminhos.garantir()
        conteudo = f"conferência {marca}".encode("utf-8")
        gravar_conferindo(arquivo, conteudo)
        ok = arquivo.read_bytes() == conteudo
        obrigatoria("Gravar e reler um arquivo em dados/", ok,
                    "gravou, releu e o conteúdo confere" if ok else "o conteúdo lido é diferente do gravado")
    except (OSError, GravacaoNaoConferida) as erro:
        obrigatoria("Gravar e reler um arquivo em dados/", False, str(erro))
    finally:
        arquivo.unlink(missing_ok=True)

    # log de auditoria (num arquivo de teste ao lado do verdadeiro: o log de verdade só acrescenta e não é sujado)
    log = caminhos.dados / f"conferir-{marca}.jsonl"
    try:
        Auditoria(log).registrar({"fase": "conferir", "id": marca})
        achou = any(e.get("id") == marca for e in Auditoria(log).do_dia(datetime.now().date()))
        obrigatoria("Log de auditoria", achou,
                    "aceitou uma linha e a releu" if achou else "a linha gravada não foi encontrada ao reler")
    except (OSError, FalhaAuditoria) as erro:
        obrigatoria("Log de auditoria", False, str(erro))
    finally:
        log.unlink(missing_ok=True)

    # cofre: ida e volta de um segredo de mentira
    nome_teste = f"Jarvis/teste-{secrets.token_hex(8)}"
    segredo_teste = "segredo-de-mentira-" + secrets.token_hex(8)
    guardou = False
    try:
        amb.cofre.guardar(nome_teste, segredo_teste)
        guardou = True
        lido = amb.cofre.ler(nome_teste)
        ok_cofre, detalhe_cofre = lido == segredo_teste, "guardou, leu e apagou um segredo de mentira"
        if not ok_cofre:
            detalhe_cofre = "o cofre não devolveu o segredo de mentira igual ao que recebeu"
    except (ErroCofre, ValueError) as erro:
        ok_cofre, detalhe_cofre = False, str(erro)
    if guardou:
        try:
            amb.cofre.remover(nome_teste)
        except (ErroCofre, ValueError) as erro:
            ok_cofre, detalhe_cofre = False, f"não consegui apagar {nome_teste}: {erro}"
    obrigatoria("Cofre do Windows (ida e volta)", ok_cofre, detalhe_cofre)

    # registro de ferramentas contra a tabela da v1, numa sessão montada com o cérebro de demonstração
    avisos: list[str] = []
    try:
        sessao = montar_sessao(caminhos, config, cerebro=CerebroDemonstracao(), cerebro_resumo=None, win=amb.win,
                               perfil=amb.perfil, nome_do_cerebro="demonstracao",
                               executar_comando=amb.executar_comando)
        try:
            conferir_registro(sessao.portao)
            avisos = list(sessao.avisos)
            obrigatoria("Registro de ferramentas", True,
                        f"as {len(sessao.portao.ferramentas())} ferramentas conferem com a tabela da v1")
        finally:
            sessao.encerrar()
    except RegistroDivergente as erro:
        obrigatoria("Registro de ferramentas", False, str(erro))
    except (OSError, sqlite3.Error) as erro:
        obrigatoria("Registro de ferramentas", False, f"não consegui montar a sessão: {erro}")

    obrigatoria("Configuração", config_ok, config_texto)

    protegida = _pasta_protegida(amb.raiz, amb.perfil)
    obrigatoria("Pasta do projeto fora de Documentos, Imagens, Vídeos, Músicas e Área de Trabalho", protegida is None,
                str(caminhos.raiz) if protegida is None else f"está dentro de {protegida}: mude o projeto de lugar")

    # informativas
    try:
        com_chave = bool(amb.cofre.ler(NOME_CHAVE_API))
        informativas.append(("Chave de API no cofre", "sim" if com_chave else "não (guarde com guardar-chave)"))
    except (ErroCofre, ValueError) as erro:
        informativas.append(("Chave de API no cofre", f"não deu para saber: {erro}"))
    versao = _versao_do_pacote()
    if versao is None:
        informativas.append(("Pacote anthropic", f"não instalado (a v1 usa a versão {VERSAO_DO_PACOTE})"))
    elif versao == VERSAO_DO_PACOTE:
        informativas.append(("Pacote anthropic", f"instalado, versão {versao}"))
    else:
        informativas.append(("Pacote anthropic", f"instalado, versão {versao}; a v1 foi escrita para a {VERSAO_DO_PACOTE}"))
    navegador = janela.achar_navegador()
    informativas.append(("Navegador para a janela", navegador.name if navegador else
                         "não achei o Edge nem o Chrome (o Jarvis vai mostrar o endereço para você abrir)"))
    # Maestro: só o cofre e o arquivo de ajuste; nada vai à rede. Sem dados/maestro.json, nem o cofre é lido.
    sem_arquivo = False
    try:
        aj = ajuste_maestro.ler(caminhos.maestro)
        if aj is None:
            sem_arquivo = True
            terminal = "nenhum (sem dados/maestro.json)"
        elif not aj.terminal_id:
            terminal = "nenhum ainda (escolha com maestro-preparar)"
        else:
            terminal = _mostravel(aj.terminal_nome) or aj.terminal_id
    except AjusteInvalido as erro:
        terminal = f"o arquivo de ajuste não está certo: {erro}"
    if sem_arquivo:
        informativas.append(("Maestro: credencial no cofre",
                             "não (sem dados/maestro.json; pareie com maestro-parear)"))
    else:
        try:
            com_credencial = bool(amb.cofre.ler(NOME_NO_COFRE))
            informativas.append(("Maestro: credencial no cofre",
                                 "sim" if com_credencial else "não (pareie com maestro-parear)"))
        except (ErroCofre, ValueError) as erro:
            informativas.append(("Maestro: credencial no cofre", f"não deu para saber: {erro}"))
    informativas.append(("Maestro: terminal escolhido", terminal))
    informativas.append(("Avisos da sessão", "; ".join(avisos) if avisos else "nenhum"))

    for titulo, ok, detalhe in obrigatorias:
        _dizer(f"{'OK' if ok else 'FALHOU':<7}{titulo}: {detalhe}")
    for titulo, detalhe in informativas:
        _dizer(f"{'INFO':<7}{titulo}: {detalhe}")
    passou = all(ok for _, ok, _ in obrigatorias)
    _dizer("Todas as conferências obrigatórias passaram." if passou
           else "Alguma conferência obrigatória falhou: veja as linhas marcadas.")
    return 0 if passou else 1


# ----- entrada -----

def main(argv: list[str] | None = None, *, cofre=None, raiz: Path | None = None,
         getpass_fn: Callable[[str], str] | None = None, win=None, perfil: Path | None = None,
         fabrica_cerebro: Callable[[str], object] | None = None, esperar: Callable[[], None] | None = None,
         abrir_janela: Callable[[str, Path], bool] | None = None,
         executar_comando: Callable[[list[str]], int] | None = None,
         perguntar: Callable[[str], str] | None = None,
         quem_escuta: Callable[[int], dict] | None = None,
         ler_chave: Callable[..., tuple[str, str]] | None = None,
         conectar_wire: Callable[[int, str, float], http.client.HTTPConnection] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if any(a in ("-h", "--help", "--ajuda") for a in argv):
        _dizer(AJUDA)
        return 0
    if not argv or argv[0].startswith("-"):
        argv = ["iniciar", *argv]                           # iniciar é o comando padrão
    try:
        args = _analisador().parse_args(argv)
    except SystemExit as saida:
        return saida.code if isinstance(saida.code, int) else 2
    amb = _Ambiente(
        cofre=_cofre_do_windows if cofre is None else cofre,
        raiz=RAIZ if raiz is None else Path(raiz),
        getpass_fn=getpass.getpass if getpass_fn is None else getpass_fn,
        win=win,
        perfil=Path.home() if perfil is None else Path(perfil),
        fabrica_cerebro=CerebroAnthropic if fabrica_cerebro is None else fabrica_cerebro,
        esperar=_esperar_ate_ctrl_c if esperar is None else esperar,
        abrir_janela=janela.abrir if abrir_janela is None else abrir_janela,
        executar_comando=executar_comando,
        perguntar=input if perguntar is None else perguntar,
        quem_escuta=escuta.quem_escuta if quem_escuta is None else quem_escuta,
        ler_chave=tls.ler_chave_do_servidor if ler_chave is None else ler_chave,
        conectar_wire=tls.conectar_fixado if conectar_wire is None else conectar_wire,
    )
    try:
        if args.comando == "maestro-parear":
            return _maestro_parear(amb)
        if args.comando == "maestro-preparar":
            return _maestro_preparar(args, amb)
        if args.comando == "maestro-esquecer":
            return _maestro_esquecer(amb)
        if args.comando == "guardar-chave":
            return _guardar_chave(amb)
        if args.comando == "remover-chave":
            return _remover_chave(amb)
        if args.comando == "diga-oi":
            return _diga_oi(amb)
        if args.comando == "conferir":
            return _conferir(amb)
        return _iniciar(args, amb)
    except _Sair as sair:
        return sair.codigo


def _cli() -> int:
    for fluxo in (sys.stdout, sys.stderr):                  # acento que o terminal não sabe mostrar não derruba o programa
        reconfigurar = getattr(fluxo, "reconfigure", None)
        if reconfigurar is not None:
            reconfigurar(errors="replace")
    return main()


if __name__ == "__main__":
    sys.exit(_cli())
