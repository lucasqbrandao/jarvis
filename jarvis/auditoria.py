"""Log de auditoria: arquivo só de acréscimo, uma linha JSON por evento, sem segredos."""
import json
import os
import threading
from datetime import date, datetime
from pathlib import Path
from typing import Callable

from jarvis.mascara import mascarar_objeto

_FORMATO = "%Y-%m-%d %H:%M:%S"


class FalhaAuditoria(Exception):
    pass


class Auditoria:
    def __init__(self, caminho: Path, agora: Callable[[], datetime] = datetime.now):
        self._caminho = Path(caminho)
        self._agora = agora
        self._trava = threading.Lock()

    def registrar(self, evento: dict) -> None:
        registro = dict(evento)
        registro["quando"] = self._agora().strftime(_FORMATO)
        linha = json.dumps(mascarar_objeto(registro), ensure_ascii=False) + "\n"
        with self._trava:
            try:
                self._caminho.parent.mkdir(parents=True, exist_ok=True)
                antes = self._caminho.stat().st_size if self._caminho.exists() else 0
                with open(self._caminho, "a", encoding="utf-8", newline="\n") as f:
                    f.write(linha)
                    f.flush()
                    os.fsync(f.fileno())
                depois = self._caminho.stat().st_size
            except (OSError, TypeError, ValueError) as erro:
                raise FalhaAuditoria(f"Não consegui gravar o registro de auditoria: {erro}") from erro
            if depois <= antes:
                raise FalhaAuditoria("O registro de auditoria não cresceu depois da gravação.")

    def do_dia(self, dia: date) -> list[dict]:
        prefixo = dia.strftime("%Y-%m-%d")
        eventos = []
        with self._trava:
            try:
                # newline="\n": só \n separa linhas (splitlines() também quebraria em U+2028, U+2029, U+0085).
                # errors="replace": bytes inválidos de uma gravação interrompida viram uma linha não-JSON, pulada abaixo.
                with open(self._caminho, "r", encoding="utf-8", errors="replace", newline="\n") as f:
                    linhas = [linha.rstrip("\n") for linha in f]
            except FileNotFoundError:
                return []
            except OSError as erro:
                raise FalhaAuditoria(f"Não consegui ler o registro de auditoria: {erro}") from erro
        for linha in linhas:
            try:
                evento = json.loads(linha)
            except ValueError:
                continue
            if isinstance(evento, dict) and str(evento.get("quando", "")).startswith(prefixo):
                eventos.append(evento)
        return eventos
