"""Entrada do Jarvis: `python -m jarvis <comando>`.

Comandos: iniciar (o padrão), guardar-chave, remover-chave, diga-oi e conferir.
A chave de API nunca é impressa, nem em caso de erro: ela só passa pela memória deste processo.
As funções recebem o cofre, a raiz do projeto, o `getpass` e o resto por parâmetro, com padrão, para os testes trocarem.
"""
from __future__ import annotations

import argparse
import dataclasses
import getpass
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
    for nome in ("guardar-chave", "remover-chave", "diga-oi", "conferir"):
        sub.add_parser(nome, add_help=False)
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

    try:
        sessao = montar_sessao(caminhos, config, cerebro=cerebro, cerebro_resumo=resumo, win=amb.win,
                               perfil=amb.perfil, nome_do_cerebro=nome, executar_comando=amb.executar_comando)
    except (RegistroDivergente, OSError, sqlite3.Error) as erro:
        _dizer(f"Não consegui montar o Jarvis: {erro}")
        return 1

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
        url = f"http://127.0.0.1:{servidor.server_address[1]}/#t={token}"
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
         executar_comando: Callable[[list[str]], int] | None = None) -> int:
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
    )
    try:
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
