"""Pastas liberadas: confinamento de caminhos e a ferramenta que lista uma pasta.

Todo caminho que vem de fora (do modelo ou da pessoa) é texto hostil. As checagens
de texto rodam primeiro e não tocam o disco; depois o caminho é resolvido de
verdade (junção, atalho e nome curto 8.3 viram o lugar real) e conferido contra as
pastas liberadas e contra a lista de lugares negados. A listagem confere ainda o
caminho final do identificador de diretório aberto, para pegar a troca de uma
pasta por uma junção entre a validação e o uso.
"""
from __future__ import annotations

import ctypes
import os
import re
import threading
from collections.abc import Sequence
from ctypes import wintypes
from datetime import datetime
from pathlib import Path

from jarvis.texto import limpar_texto
from jarvis.tipos import Ferramenta, Risco

NOMES_NEGADOS: frozenset[str] = frozenset({
    ".env", ".ssh", ".aws", ".azure", ".git-credentials", ".npmrc", ".pypirc",
    ".docker", ".gnupg", ".codex", ".claude", ".claude.json",
})

SEQUENCIAS_NEGADAS: tuple[tuple[str, ...], ...] = (
    (".config", "anthropic"),
    (".config", "git", "credentials"),
    ("appdata", "roaming", "gcloud"),
    ("appdata", "roaming", "claude"),
    ("appdata", "local", "claude"),
    ("appdata", "local", "claude-data"),
    ("appdata", "local", "anthropicclaude"),
    ("google", "chrome", "user data"),
    ("google", "chrome beta", "user data"),
    ("google", "chrome dev", "user data"),
    ("google", "chrome sxs", "user data"),
    ("chromium", "user data"),
    ("microsoft", "edge", "user data"),
    ("microsoft", "edge beta", "user data"),
    ("microsoft", "edge dev", "user data"),
    ("microsoft", "edge sxs", "user data"),
    ("bravesoftware",),
    ("mozilla", "firefox", "profiles"),
    ("opera software",),
    ("microsoft", "credentials"),
    ("microsoft", "protect"),
    ("microsoft", "vault"),
    ("powershell", "psreadline"),
)

MSG_LUGAR_NEGADO = "lugar negado pelas regras do Jarvis"

_MAX_NIVEIS = 4
_MAX_ENTRADAS = 20000
_A_CADA = 50                       # a cada quantas entradas olhar o sinal de parar
_JANELA = max(len(s) for s in SEQUENCIAS_NEGADAS) - 1

_UNIDADE = re.compile(r"[A-Za-z]:[\\/]")
_SEPARADORES = re.compile(r"[\\/]")
_PROIBIDOS_NO_NOME = set('<>"|?*')
_DISPOSITIVOS = frozenset(
    {"CON", "PRN", "AUX", "NUL"}
    | {f"COM{d}" for d in "123456789\u00b9\u00b2\u00b3"}
    | {f"LPT{d}" for d in "123456789\u00b9\u00b2\u00b3"}
)

_FILE_FLAG_BACKUP_SEMANTICS = 0x02000000
_FILE_SHARE_TUDO = 0x1 | 0x2 | 0x4          # leitura, escrita e remoção
_OPEN_EXISTING = 3
_FILE_READ_ATTRIBUTES = 0x80
_DRIVE_FIXED = 3
_INVALIDO = ctypes.c_void_p(-1).value

_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                             wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
_k32.CreateFileW.restype = wintypes.HANDLE
_k32.GetFinalPathNameByHandleW.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD]
_k32.GetFinalPathNameByHandleW.restype = wintypes.DWORD
_k32.CloseHandle.argtypes = [wintypes.HANDLE]
_k32.CloseHandle.restype = wintypes.BOOL
_k32.GetDriveTypeW.argtypes = [wintypes.LPCWSTR]
_k32.GetDriveTypeW.restype = wintypes.UINT


class CaminhoRecusado(ValueError):
    """O caminho não pode ser usado; a mensagem é segura para mostrar à pessoa."""


# ---------------------------------------------------------------- regras de nome

def nome_negado(nome: str) -> bool:
    n = nome.lower()
    return n in NOMES_NEGADOS or n.startswith(".env.")


def partes_negadas(partes: Sequence[str]) -> bool:
    """True se alguma parte é nome negado ou se há uma sequência negada nas partes."""
    baixas = [p.lower() for p in partes]
    if any(nome_negado(p) for p in baixas):
        return True
    for seq in SEQUENCIAS_NEGADAS:
        n = len(seq)
        for i in range(len(baixas) - n + 1):
            if tuple(baixas[i:i + n]) == seq:
                return True
    return False


# ---------------------------------------------------------------- texto e resolução

def _checar_texto(texto) -> None:
    """Passos 1 a 4: só olha o texto, não toca o disco."""
    if not isinstance(texto, str) or not texto:
        raise CaminhoRecusado("o caminho precisa ser um texto que não esteja vazio")
    if any(ord(c) < 0x20 for c in texto):
        raise CaminhoRecusado("o caminho tem caracteres de controle")
    if texto.startswith(("\\\\", "//")):
        raise CaminhoRecusado("caminhos de rede e de dispositivo não são aceitos")
    if not _UNIDADE.match(texto):
        raise CaminhoRecusado("o caminho precisa ser completo, começando pela unidade, como C:\\")
    if ":" in texto[2:]:
        raise CaminhoRecusado("o caminho tem dois-pontos fora da letra da unidade")
    if _PROIBIDOS_NO_NOME.intersection(texto):
        raise CaminhoRecusado("o caminho tem caracteres que o Windows não aceita em nomes")
    partes = [p for p in _SEPARADORES.split(texto) if p != ""]
    verificaveis = []
    for p in partes[1:]:                      # partes[0] é a unidade
        if p in (".", ".."):
            continue
        if p.endswith((".", " ")):
            raise CaminhoRecusado("nome com ponto ou espaço no fim não é aceito")
        if p.split(".", 1)[0].rstrip(" ").upper() in _DISPOSITIVOS:
            raise CaminhoRecusado("nome de dispositivo do Windows não é aceito")
        verificaveis.append(p)
    if partes_negadas([partes[0], *verificaveis]):
        raise CaminhoRecusado(MSG_LUGAR_NEGADO)


def _resolver_real(texto) -> Path:
    _checar_texto(texto)
    try:
        return Path(texto).resolve(strict=True)
    except (OSError, ValueError, RuntimeError):
        raise CaminhoRecusado("o caminho não existe ou não pôde ser lido") from None


def _partes_normalizadas(p: Path) -> tuple[str, ...]:
    return tuple(os.path.normcase(parte) for parte in p.parts)


def _dentro(filho: Path, base: Path) -> bool:
    """True se `filho` é `base` ou está dentro dela; unidades diferentes dão False."""
    f, b = _partes_normalizadas(filho), _partes_normalizadas(base)
    return len(f) >= len(b) and f[:len(b)] == b


def resolver_dentro(texto: str, liberadas: Sequence[Path]) -> Path:
    final = _resolver_real(texto)
    if not any(_dentro(final, base) for base in liberadas):
        raise CaminhoRecusado("o caminho está fora das pastas liberadas")
    if partes_negadas(final.parts):
        raise CaminhoRecusado(MSG_LUGAR_NEGADO)
    return final


# ---------------------------------------------------------------- identificador de diretório

def _abrir_identificador(pasta: Path) -> int:
    h = _k32.CreateFileW(str(pasta), _FILE_READ_ATTRIBUTES, _FILE_SHARE_TUDO, None,
                         _OPEN_EXISTING, _FILE_FLAG_BACKUP_SEMANTICS, None)
    if h is None or h == _INVALIDO:
        raise CaminhoRecusado("não foi possível abrir a pasta")
    return h


def _fechar_identificador(h: int) -> None:
    _k32.CloseHandle(h)


def _caminho_final_do_identificador(h: int) -> str:
    tamanho = 1024
    while True:
        buf = ctypes.create_unicode_buffer(tamanho)
        n = _k32.GetFinalPathNameByHandleW(h, buf, tamanho, 0)
        if n == 0:
            raise OSError(ctypes.get_last_error(), "GetFinalPathNameByHandleW falhou")
        if n < tamanho:
            texto = buf.value
            break
        tamanho = n + 1
    if texto.startswith("\\\\?\\UNC\\"):
        return texto                          # rede: nunca vai bater com uma pasta local
    if texto.startswith("\\\\?\\"):
        return texto[4:]
    return texto


def _conferir_identificador(h: int, final: Path) -> None:
    try:
        real = _caminho_final_do_identificador(h)
    except OSError:
        raise CaminhoRecusado("não foi possível conferir onde a pasta está") from None
    if os.path.normcase(real) != os.path.normcase(str(final)):
        raise CaminhoRecusado("a pasta mudou de lugar durante a leitura")


def _tipo_da_unidade(raiz: str) -> int:
    return int(_k32.GetDriveTypeW(raiz))


# ---------------------------------------------------------------- listar

def _checar_parado(parado: threading.Event | None) -> None:
    if parado is not None and parado.is_set():
        raise CaminhoRecusado("parado pela pessoa")


def _formatar_data(st_mtime: float) -> str:
    try:
        return datetime.fromtimestamp(st_mtime).strftime("%d/%m/%Y %H:%M")
    except (OSError, OverflowError, ValueError):
        return ""


def _ler_entradas(final: Path, parado: threading.Event | None) -> tuple[list[dict], int]:
    itens: list[dict] = []
    ocultos = 0
    janela = final.parts[-_JANELA:] if _JANELA else ()
    try:
        with os.scandir(final) as it:
            for n, entry in enumerate(it):
                if n % _A_CADA == 0:
                    _checar_parado(parado)
                nome = entry.name
                if partes_negadas((*janela, nome)):
                    ocultos += 1
                    continue
                try:
                    # a junção primeiro: para ela is_dir() e stat() dizem "pasta"
                    if entry.is_junction() or entry.is_symlink():
                        tipo = "atalho"
                    elif entry.is_dir(follow_symlinks=False):
                        tipo = "pasta"
                    else:
                        tipo = "arquivo"
                    st = entry.stat(follow_symlinks=False)
                except OSError:
                    continue                  # sumiu enquanto listava
                itens.append({
                    "nome": limpar_texto(nome, 255),
                    "tipo": tipo,
                    "tamanho": st.st_size if tipo == "arquivo" else None,
                    "modificado": _formatar_data(st.st_mtime),
                })
    except OSError:
        raise CaminhoRecusado("não foi possível ler a pasta") from None
    return itens, ocultos


def listar(texto: str, liberadas: Sequence[Path], *, limite: int = 200,
           parado: threading.Event | None = None) -> dict:
    _checar_parado(parado)
    final = resolver_dentro(texto, liberadas)
    if not final.is_dir():
        raise CaminhoRecusado("isso não é uma pasta")
    h = _abrir_identificador(final)
    try:
        _conferir_identificador(h, final)
        itens, ocultos = _ler_entradas(final, parado)
        itens.sort(key=lambda i: (i["nome"].lower(), i["nome"]))
        mostrados = itens[:max(0, limite)]
        _conferir_identificador(h, final)
        return {
            "pasta": str(final),
            "itens": mostrados,
            "total": len(itens),
            "cortados": len(itens) - len(mostrados),
            "ocultos": ocultos,
        }
    finally:
        _fechar_identificador(h)


# ---------------------------------------------------------------- liberar uma pasta

def _real(p: Path) -> Path:
    return Path(p).resolve()


def _conferir_conteudo(pasta: Path) -> None:
    """Passeio limitado: recusa a pasta que contém, até 4 níveis abaixo, um lugar negado."""
    total = 0
    pilha = [(pasta, pasta.parts[-_JANELA:] if _JANELA else (), 1)]
    try:
        while pilha:
            atual, janela, nivel = pilha.pop()
            with os.scandir(atual) as it:
                for entry in it:
                    total += 1
                    if total > _MAX_ENTRADAS:
                        raise CaminhoRecusado("pasta grande demais para conferir")
                    nome = entry.name
                    if partes_negadas((*janela, nome)):
                        raise CaminhoRecusado("a pasta contém um lugar negado pelas regras do Jarvis")
                    if nivel < _MAX_NIVEIS and not (entry.is_junction() or entry.is_symlink()) \
                            and entry.is_dir(follow_symlinks=False):
                        nova = (*janela, nome)[-_JANELA:] if _JANELA else ()
                        pilha.append((Path(entry.path), nova, nivel + 1))
    except OSError:
        raise CaminhoRecusado("não foi possível conferir o conteúdo da pasta") from None


def validar_pasta_liberada(texto: str, *, perfil: Path, projeto: Path) -> Path:
    final = _resolver_real(texto)
    if partes_negadas(final.parts):
        raise CaminhoRecusado(MSG_LUGAR_NEGADO)
    if final.parent == final:
        raise CaminhoRecusado("a raiz de um disco não pode ser liberada")
    if not final.is_dir():
        raise CaminhoRecusado("isso não é uma pasta")
    perfil_real, projeto_real = _real(perfil), _real(projeto)
    if _dentro(perfil_real, final):           # o próprio perfil ou qualquer pasta acima dele
        raise CaminhoRecusado("o perfil inteiro e as pastas acima dele não podem ser liberados")
    if _dentro(final, perfil_real / "AppData"):
        raise CaminhoRecusado("a pasta AppData e o que está dentro dela não podem ser liberados")
    if _dentro(projeto_real, final) or _dentro(final, projeto_real):
        raise CaminhoRecusado("a pasta do próprio Jarvis, as de cima e as de dentro não podem ser liberadas")
    if _tipo_da_unidade(final.anchor) != _DRIVE_FIXED:
        raise CaminhoRecusado("só discos fixos do computador podem ser liberados")
    _conferir_conteudo(final)
    return final


# ---------------------------------------------------------------- ferramenta

def criar(liberadas: Sequence[Path], parado: threading.Event) -> list[Ferramenta]:
    liberadas = tuple(liberadas)

    def executar(args: dict) -> dict:
        if not liberadas:
            raise CaminhoRecusado("nenhuma pasta foi liberada ainda")
        return listar(args.get("caminho"), liberadas, parado=parado)

    return [
        Ferramenta(
            nome="listar_pasta",
            risco=Risco.VERDE,
            descricao=("Lista os arquivos e as pastas de uma pasta que a pessoa liberou para o Jarvis, "
                       "com tipo, tamanho e data. Não abre nenhum arquivo."),
            esquema={
                "type": "object",
                "properties": {
                    "caminho": {
                        "type": "string", "minLength": 1, "maxLength": 400,
                        "description": "Caminho completo da pasta liberada a listar, como C:\\Users\\Nome\\Documentos.",
                    },
                },
                "required": ["caminho"],
                "additionalProperties": False,
            },
            executar=executar,
            frase=lambda a: "Listar os arquivos de " + limpar_texto(str(a.get("caminho", "")), 400),
        ),
    ]
