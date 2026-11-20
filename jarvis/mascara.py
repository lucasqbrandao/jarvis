"""Máscara de segredos: troca chaves de fornecedores e valores rotulados por MARCA."""
import re

MARCA = "[SEGREDO MASCARADO]"

_PADROES_DE_FORNECEDOR = [
    re.compile(r"sk-ant-[A-Za-z0-9_\-]{10,}"),
    re.compile(r"sk-[A-Za-z0-9_\-]{20,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{30,}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9\-]{10,}"),
    re.compile(r"AIza[0-9A-Za-z_\-]{35,}"),
    re.compile(r"eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.DOTALL),
]

_PALAVRA_DE_ROTULO = r"(senha|password|passwd|token|api[_-]?key|secret|segredo)"

# (?<![A-Za-z0-9]) em vez de \b: o sublinhado de ANTHROPIC_API_KEY não é palavra separadora para \b.
_ROTULO = re.compile(
    r"(?i)(?<![A-Za-z0-9])" + _PALAVRA_DE_ROTULO + r"(\s*[:=]\s*)"
    r"(?!\[SEGREDO MASCARADO\])\S{6,}"
)

# Chave de dict que é um rótulo (senha, ANTHROPIC_API_KEY, ...).
_CHAVE_ROTULADA = re.compile(r"(?i)(?<![A-Za-z0-9])" + _PALAVRA_DE_ROTULO + r"(?![A-Za-z0-9])")


def mascarar(texto: str) -> str:
    for padrao in _PADROES_DE_FORNECEDOR:
        texto = padrao.sub(MARCA, texto)
    return _ROTULO.sub(lambda m: m.group(1) + m.group(2) + MARCA, texto)


def mascarar_objeto(obj):
    if isinstance(obj, str):
        return mascarar(obj)
    if isinstance(obj, dict):
        saida = {}
        for k, v in obj.items():
            chave = mascarar(k) if isinstance(k, str) else k
            if isinstance(k, str) and isinstance(v, str) and len(v) >= 6 and _CHAVE_ROTULADA.search(k):
                saida[chave] = MARCA
            else:
                saida[chave] = mascarar_objeto(v)
        return saida
    if isinstance(obj, list):
        return [mascarar_objeto(v) for v in obj]
    if isinstance(obj, tuple):
        return tuple(mascarar_objeto(v) for v in obj)
    return obj


def tem_chave(texto: str) -> bool:
    return any(p.search(texto) for p in _PADROES_DE_FORNECEDOR)
