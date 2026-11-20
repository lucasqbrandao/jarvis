"""Abertura do banco SQLite."""
from __future__ import annotations

import sqlite3
import threading
from pathlib import Path


def abrir(caminho: Path) -> tuple[sqlite3.Connection, threading.RLock]:
    con = sqlite3.connect(str(caminho), check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA secure_delete=ON")
    con.execute("PRAGMA foreign_keys=ON")
    return con, threading.RLock()
