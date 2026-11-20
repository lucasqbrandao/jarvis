"""Memória do Jarvis: fatos, conversa pesquisável e resumos, num SQLite."""
from __future__ import annotations

import json
import sqlite3
import threading
import unicodedata
from collections.abc import Callable
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from jarvis.caminhos import gravar_conferindo

_FORMATO_DATA_HORA = "%Y-%m-%d %H:%M:%S"
_FORMATO_DATA = "%Y-%m-%d"
_MAX_TERMOS = 8
_TAMANHO_MINIMO_VALOR = 3
_TAMANHO_AMOSTRA = 10
_CORTE_AMOSTRA = 120
_LOTE = 500

_ESQUEMA = """
CREATE TABLE IF NOT EXISTS fatos (
  id INTEGER PRIMARY KEY, chave TEXT NOT NULL UNIQUE, valor TEXT NOT NULL, origem TEXT,
  criado_em TEXT DEFAULT (datetime('now','localtime')), atualizado_em TEXT DEFAULT (datetime('now','localtime')));
CREATE TABLE IF NOT EXISTS conversa (
  id INTEGER PRIMARY KEY, quando TEXT DEFAULT (datetime('now','localtime')),
  quem TEXT CHECK (quem IN ('voce','assistente')), texto TEXT NOT NULL);
CREATE VIRTUAL TABLE IF NOT EXISTS conversa_fts USING fts5(
  texto, content='conversa', content_rowid='id', tokenize='unicode61 remove_diacritics 2');
CREATE TRIGGER IF NOT EXISTS conversa_ai AFTER INSERT ON conversa BEGIN
  INSERT INTO conversa_fts(rowid, texto) VALUES (new.id, new.texto); END;
CREATE TRIGGER IF NOT EXISTS conversa_ad AFTER DELETE ON conversa BEGIN
  INSERT INTO conversa_fts(conversa_fts, rowid, texto) VALUES ('delete', old.id, old.texto); END;
CREATE TABLE IF NOT EXISTS fatos_historico (
  id INTEGER PRIMARY KEY, chave TEXT NOT NULL, valor_antigo TEXT NOT NULL,
  trocado_em TEXT DEFAULT (datetime('now','localtime')));
CREATE TABLE IF NOT EXISTS resumos (
  id INTEGER PRIMARY KEY, criado_em TEXT DEFAULT (datetime('now','localtime')),
  de_id INTEGER, ate_id INTEGER, texto TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS semente (
  id INTEGER PRIMARY KEY CHECK (id = 1), feita_em TEXT NOT NULL);
"""


class ChaveJaExiste(Exception):
    def __init__(self, chave: str, valor_atual: str):
        super().__init__(f"Já existe uma lembrança com a chave «{chave}».")
        self.chave = chave
        self.valor_atual = valor_atual


class ChaveNaoExiste(Exception):
    def __init__(self, chave: str):
        super().__init__(f"Não existe lembrança com a chave «{chave}».")
        self.chave = chave


class AlvoInvalido(ValueError):
    pass


def _normalizar(texto: str) -> str:
    """Minúsculas e sem acento, para comparar texto."""
    sem_acento = unicodedata.normalize("NFKD", texto.casefold())
    return "".join(c for c in sem_acento if not unicodedata.combining(c))


def _data_valida(valor: object) -> str:
    if not isinstance(valor, str):
        raise AlvoInvalido("A data precisa estar no formato AAAA-MM-DD.")
    try:
        datetime.strptime(valor, _FORMATO_DATA)
    except ValueError as e:
        raise AlvoInvalido(f"A data «{valor}» não está no formato AAAA-MM-DD.") from e
    if len(valor) != 10:
        raise AlvoInvalido(f"A data «{valor}» não está no formato AAAA-MM-DD.")
    return valor


def _validar_alvo(alvo: object) -> dict:
    if not isinstance(alvo, dict):
        raise AlvoInvalido("O alvo de esquecer precisa ser um dicionário.")
    tipo = alvo.get("tipo")
    if tipo == "fato":
        chave = alvo.get("chave")
        if not isinstance(chave, str) or not chave.strip():
            raise AlvoInvalido("Para esquecer um fato, diga a chave dele.")
        return {"tipo": "fato", "chave": chave}
    if tipo == "fala":
        i = alvo.get("id")
        if not isinstance(i, int) or isinstance(i, bool):
            raise AlvoInvalido("Para esquecer uma fala, diga o número dela.")
        return {"tipo": "fala", "id": i}
    if tipo == "periodo":
        de = _data_valida(alvo.get("de"))
        ate = _data_valida(alvo.get("ate"))
        if de > ate:
            raise AlvoInvalido("A data inicial vem depois da data final.")
        return {"tipo": "periodo", "de": de, "ate": ate}
    if tipo == "tudo":
        return {"tipo": "tudo"}
    raise AlvoInvalido("Tipo de alvo desconhecido: use fato, fala, periodo ou tudo.")


class Memoria:
    def __init__(
        self,
        con: sqlite3.Connection,
        trava: threading.RLock,
        mascarar: Callable[[str], str] = lambda s: s,
        agora: Callable[[], datetime] = datetime.now,
    ):
        self._con = con
        self._trava = trava
        self._mascarar = mascarar
        self._agora = agora

    # ----- infraestrutura -----

    def _agora_texto(self) -> str:
        return self._agora().strftime(_FORMATO_DATA_HORA)

    @contextmanager
    def _escrita(self):
        with self._trava:
            try:
                yield self._con
                self._con.commit()
            except BaseException:
                self._con.rollback()
                raise

    # ----- esquema -----

    def criar_esquema(self) -> None:
        with self._trava:
            self._con.executescript(_ESQUEMA)
            self._con.execute(
                "INSERT INTO conversa_fts(conversa_fts, rank) VALUES('secure-delete', 1)"
            )
            self._con.commit()

    # ----- fatos -----

    def semear(self, fatos: dict[str, str], origem: str) -> int:
        """Semeia uma vez na vida do banco: a marca fica, e um apagamento posterior não traz a semente de volta."""
        with self._escrita() as con:
            if con.execute("SELECT 1 FROM semente WHERE id=1").fetchone() is not None:
                return 0
            agora = self._agora_texto()
            con.execute("INSERT INTO semente (id, feita_em) VALUES (1, ?)", (agora,))
            if con.execute("SELECT COUNT(*) FROM fatos").fetchone()[0] != 0:
                return 0
            for chave, valor in fatos.items():
                con.execute(
                    "INSERT INTO fatos (chave, valor, origem, criado_em, atualizado_em) VALUES (?,?,?,?,?)",
                    (chave, self._mascarar(valor), origem, agora, agora),
                )
            return len(fatos)

    def lembrar(self, chave: str, valor: str, origem: str) -> dict:
        valor = self._mascarar(valor)
        with self._escrita() as con:
            atual = con.execute("SELECT valor FROM fatos WHERE chave=?", (chave,)).fetchone()
            if atual is not None:
                raise ChaveJaExiste(chave, atual["valor"])
            agora = self._agora_texto()
            con.execute(
                "INSERT INTO fatos (chave, valor, origem, criado_em, atualizado_em) VALUES (?,?,?,?,?)",
                (chave, valor, origem, agora, agora),
            )
        return {"chave": chave, "valor": valor}

    def corrigir(self, chave: str, valor: str, origem: str) -> dict:
        valor = self._mascarar(valor)
        with self._escrita() as con:
            atual = con.execute("SELECT valor FROM fatos WHERE chave=?", (chave,)).fetchone()
            if atual is None:
                raise ChaveNaoExiste(chave)
            antes = atual["valor"]
            agora = self._agora_texto()
            con.execute(
                "INSERT INTO fatos_historico (chave, valor_antigo, trocado_em) VALUES (?,?,?)",
                (chave, antes, agora),
            )
            con.execute(
                "UPDATE fatos SET valor=?, origem=?, atualizado_em=? WHERE chave=?",
                (valor, origem, agora, chave),
            )
        return {"chave": chave, "antes": antes, "depois": valor}

    def fato(self, chave: str) -> dict | None:
        with self._trava:
            linha = self._con.execute(
                "SELECT chave, valor, origem, atualizado_em FROM fatos WHERE chave=?", (chave,)
            ).fetchone()
        return dict(linha) if linha is not None else None

    def fatos(self) -> list[dict]:
        with self._trava:
            linhas = self._con.execute(
                "SELECT chave, valor, origem, atualizado_em FROM fatos ORDER BY chave"
            ).fetchall()
        return [dict(l) for l in linhas]

    # ----- conversa -----

    def registrar_fala(self, quem: str, texto: str, quando: str | None = None) -> int:
        if quem not in ("voce", "assistente"):
            raise ValueError("«quem» precisa ser «voce» ou «assistente».")
        texto = self._mascarar(texto)
        with self._escrita() as con:
            cur = con.execute(
                "INSERT INTO conversa (quando, quem, texto) VALUES (?,?,?)",
                (quando if quando is not None else self._agora_texto(), quem, texto),
            )
            return int(cur.lastrowid)

    def buscar(self, consulta: str, limite: int = 5) -> list[dict]:
        limpo = "".join(c for c in consulta if c.isalnum() or c.isspace())
        termos = [t for t in limpo.split() if len(t) >= 2][:_MAX_TERMOS]
        if not termos:
            return []
        expressao = " OR ".join(f'"{t}"' for t in termos)
        with self._trava:
            linhas = self._con.execute(
                "SELECT c.id, c.quando, c.quem, snippet(conversa_fts,0,'[',']','…',8) "
                "FROM conversa_fts JOIN conversa c ON c.id = conversa_fts.rowid "
                "WHERE conversa_fts MATCH ? ORDER BY rank LIMIT ?",
                (expressao, limite),
            ).fetchall()
        return [
            {"id": l[0], "quando": l[1], "quem": l[2], "trecho": l[3]} for l in linhas
        ]

    # ----- esquecer -----

    def _selecionar(self, alvo: dict) -> dict:
        """O que o alvo atinge, sem apagar nada. Chamar com a trava."""
        con = self._con
        fatos: list[dict] = []
        chaves_historico: list[str] = []
        resumos: list[int] = []
        tipo = alvo["tipo"]
        if tipo == "fato":
            chave = alvo["chave"]
            atual = con.execute("SELECT chave, valor FROM fatos WHERE chave=?", (chave,)).fetchone()
            valores = []
            if atual is not None:
                fatos = [{"chave": atual["chave"], "valor": atual["valor"]}]
                valores.append(atual["valor"])
            antigos = con.execute(
                "SELECT valor_antigo FROM fatos_historico WHERE chave=?", (chave,)
            ).fetchall()
            if antigos:
                chaves_historico = [chave]
                valores.extend(a["valor_antigo"] for a in antigos)
            agulhas = {_normalizar(v).strip() for v in valores}
            agulhas = {a for a in agulhas if len(a) >= _TAMANHO_MINIMO_VALOR}
            falas = []
            if agulhas:
                for l in con.execute("SELECT id, quando, quem, texto FROM conversa ORDER BY id"):
                    texto = _normalizar(l["texto"])
                    if any(a in texto for a in agulhas):
                        falas.append(l)
                resumos = [r["id"] for r in con.execute("SELECT id, texto FROM resumos ORDER BY id")
                           if any(a in _normalizar(r["texto"]) for a in agulhas)]
        elif tipo == "fala":
            falas = con.execute(
                "SELECT id, quando, quem, texto FROM conversa WHERE id=?", (alvo["id"],)
            ).fetchall()
        elif tipo == "periodo":
            inicio = alvo["de"] + " 00:00:00"
            fim = alvo["ate"] + " 23:59:59"
            falas = con.execute(
                "SELECT id, quando, quem, texto FROM conversa WHERE quando >= ? AND quando <= ? ORDER BY id",
                (inicio, fim),
            ).fetchall()
            resumos = [
                r["id"]
                for r in con.execute(
                    "SELECT id FROM resumos WHERE criado_em >= ? AND criado_em <= ?", (inicio, fim)
                )
            ]
        else:  # tudo
            fatos = [
                {"chave": f["chave"], "valor": f["valor"]}
                for f in con.execute("SELECT chave, valor FROM fatos ORDER BY chave")
            ]
            falas = con.execute("SELECT id, quando, quem, texto FROM conversa ORDER BY id").fetchall()
            resumos = [r["id"] for r in con.execute("SELECT id FROM resumos")]
        return {
            "fatos": fatos,
            "chaves_historico": chaves_historico,
            "falas": falas,
            "resumos": resumos,
        }

    @staticmethod
    def _forma(sel: dict) -> dict:
        return {
            "fatos": sel["fatos"],
            "falas": len(sel["falas"]),
            "amostra": [
                {
                    "id": f["id"],
                    "quando": f["quando"],
                    "quem": f["quem"],
                    "texto": f["texto"][:_CORTE_AMOSTRA],
                }
                for f in sel["falas"][:_TAMANHO_AMOSTRA]
            ],
            "resumos": len(sel["resumos"]),
        }

    def previa_esquecer(self, alvo: dict) -> dict:
        alvo = _validar_alvo(alvo)
        with self._trava:
            return self._forma(self._selecionar(alvo))

    def esquecer(self, alvo: dict) -> dict:
        alvo = _validar_alvo(alvo)
        with self._escrita() as con:
            sel = self._selecionar(alvo)
            ids_falas = [f["id"] for f in sel["falas"]]
            for i in range(0, len(ids_falas), _LOTE):
                lote = ids_falas[i : i + _LOTE]
                con.execute(
                    f"DELETE FROM conversa WHERE id IN ({','.join('?' * len(lote))})", lote
                )
            for i in range(0, len(sel["resumos"]), _LOTE):
                lote = sel["resumos"][i : i + _LOTE]
                con.execute(
                    f"DELETE FROM resumos WHERE id IN ({','.join('?' * len(lote))})", lote
                )
            if alvo["tipo"] == "fato":
                con.execute("DELETE FROM fatos WHERE chave=?", (alvo["chave"],))
                con.execute("DELETE FROM fatos_historico WHERE chave=?", (alvo["chave"],))
            elif alvo["tipo"] == "tudo":
                con.execute("DELETE FROM fatos")
                con.execute("DELETE FROM fatos_historico")
            return self._forma(sel)

    # ----- exportar, resumos, contagens -----

    def exportar(self, pasta: Path) -> Path:
        with self._trava:
            def tabela(sql: str) -> list[dict]:
                return [dict(l) for l in self._con.execute(sql)]

            conteudo = {
                "exportado_em": self._agora_texto(),
                "fatos": tabela("SELECT * FROM fatos ORDER BY id"),
                "fatos_historico": tabela("SELECT * FROM fatos_historico ORDER BY id"),
                "conversa": tabela("SELECT * FROM conversa ORDER BY id"),
                "resumos": tabela("SELECT * FROM resumos ORDER BY id"),
            }
            nome = f"memoria-{self._agora().strftime('%Y%m%d-%H%M%S')}.json"
        destino = Path(pasta) / nome
        gravar_conferindo(
            destino, json.dumps(conteudo, ensure_ascii=False, indent=2).encode("utf-8")
        )
        return destino

    def gravar_resumo(self, de_id: int, ate_id: int, texto: str) -> int:
        texto = self._mascarar(texto)
        with self._escrita() as con:
            cur = con.execute(
                "INSERT INTO resumos (criado_em, de_id, ate_id, texto) VALUES (?,?,?,?)",
                (self._agora_texto(), de_id, ate_id, texto),
            )
            return int(cur.lastrowid)

    def contagens(self) -> dict:
        with self._trava:
            c = self._con
            return {
                "fatos": c.execute("SELECT COUNT(*) FROM fatos").fetchone()[0],
                "falas": c.execute("SELECT COUNT(*) FROM conversa").fetchone()[0],
                "resumos": c.execute("SELECT COUNT(*) FROM resumos").fetchone()[0],
            }
