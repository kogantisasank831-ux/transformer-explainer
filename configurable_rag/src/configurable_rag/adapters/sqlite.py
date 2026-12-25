"""Dependency-free, persistent reference backend for small local corpora.

Chunks, term postings and vectors are stored separately, so a search reads the text of
only the chunks it returns. BM25 statistics cover only chunks that pass the caller's
filters: another tenant's documents never influence ranking.
"""

from __future__ import annotations

import heapq
import json
import math
import sqlite3
from array import array
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from ..errors import AccessDenied, ConfigurationError
from ..filters import matches
from ..types import Chunk, Hit
from .common import from_payload, payload, rrf, tokens

SCHEMA = (
    "CREATE TABLE IF NOT EXISTS rag_chunks (n INTEGER PRIMARY KEY, namespace TEXT NOT NULL, id TEXT NOT NULL, "
    "document_id TEXT NOT NULL, metadata TEXT NOT NULL, length INTEGER NOT NULL, payload TEXT NOT NULL, "
    "UNIQUE(namespace,id))",
    "CREATE INDEX IF NOT EXISTS rag_chunks_document ON rag_chunks(namespace,document_id)",
    # Covers candidate selection, so filtering never reads chunk text.
    "CREATE INDEX IF NOT EXISTS rag_chunks_scan ON rag_chunks(namespace,n,id,metadata,length)",
    "CREATE TABLE IF NOT EXISTS rag_terms (term TEXT NOT NULL, chunk INTEGER NOT NULL, tf INTEGER NOT NULL, "
    "PRIMARY KEY(term,chunk)) WITHOUT ROWID",
    "CREATE TABLE IF NOT EXISTS rag_vectors (chunk INTEGER PRIMARY KEY, vector BLOB NOT NULL)",
)


class SQLiteStore:
    def __init__(self, path: Path, namespace: str) -> None:
        self.path, self.namespace = path, namespace
        self._ready = False

    @contextmanager
    def _connect(self, *, write: bool = False) -> Iterator[sqlite3.Connection]:
        """One transaction per operation: readers get a consistent snapshot, connections always close."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        try:
            con.execute("PRAGMA busy_timeout=10000")
            if not self._ready:
                self._prepare(con)
            con.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            try:
                yield con
                con.execute("COMMIT")
            except BaseException:
                if con.in_transaction:
                    con.execute("ROLLBACK")
                raise
        finally:
            con.close()

    @staticmethod
    def _tables(con: sqlite3.Connection) -> set[str]:
        return {row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}

    def _prepare(self, con: sqlite3.Connection) -> None:
        tables = self._tables(con)
        if "chunks" in tables:
            self._migrate(con)
        elif "rag_chunks" not in tables:
            raise ConfigurationError("Search index is not initialized; run init first")
        self._ready = True

    def _migrate(self, con: sqlite3.Connection) -> None:
        """Move an index written by 0.4.0 or earlier, once, in a single transaction."""
        con.execute("BEGIN IMMEDIATE")
        try:
            if "chunks" in self._tables(con):  # another process may have finished first
                for statement in SCHEMA:
                    con.execute(statement)
                for namespace, raw in con.execute("SELECT namespace,payload FROM chunks"):
                    value = json.loads(raw)
                    value["vector"] = tuple(value.get("vector", ()))
                    self._insert(con, namespace, Chunk(**value))
                con.execute("DROP TABLE chunks")
            con.execute("COMMIT")
        except BaseException:
            con.execute("ROLLBACK")
            raise

    @staticmethod
    def _insert(con: sqlite3.Connection, namespace: str, chunk: Chunk) -> None:
        counts = Counter(tokens(chunk.text))
        n = con.execute(
            "INSERT INTO rag_chunks (namespace,id,document_id,metadata,length,payload) VALUES (?,?,?,?,?,?)",
            (
                namespace,
                chunk.id,
                chunk.document_id,
                json.dumps(chunk.metadata, sort_keys=True),
                sum(counts.values()),
                json.dumps(payload(chunk)),
            ),
        ).lastrowid
        con.executemany("INSERT INTO rag_terms VALUES (?,?,?)", [(t, n, tf) for t, tf in counts.items()])
        if chunk.vector:
            con.execute("INSERT INTO rag_vectors VALUES (?,?)", (n, array("d", chunk.vector).tobytes()))

    def ping(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        sqlite3.connect(self.path).close()

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        try:
            for statement in SCHEMA:
                con.execute(statement)
        finally:
            con.close()

    def replace(self, document_id: str, chunks: list[Chunk], scope: Any) -> None:
        if any(not matches(c.metadata, scope) for c in chunks):
            raise AccessDenied("Document metadata violates scope")
        with self._connect(write=True) as con:
            old = con.execute(
                "SELECT n,metadata,payload FROM rag_chunks WHERE namespace=? AND document_id=?",
                (self.namespace, document_id),
            ).fetchall()
            if any(not matches(json.loads(metadata), scope) for _, metadata, _ in old):
                raise AccessDenied("Cannot overwrite document outside trusted scope")
            ids = [(n,) for n, _, _ in old]
            # The stored text names its own postings, so no second postings index is needed.
            con.executemany(
                "DELETE FROM rag_terms WHERE term=? AND chunk=?",
                [(term, n) for n, _, raw in old for term in set(tokens(json.loads(raw)["text"]))],
            )
            con.executemany("DELETE FROM rag_vectors WHERE chunk=?", ids)
            con.executemany("DELETE FROM rag_chunks WHERE n=?", ids)
            for chunk in chunks:
                self._insert(con, self.namespace, chunk)

    def delete(self, document_id: str, scope: Any) -> None:
        self.replace(document_id, [], scope)

    def _candidates(self, con: sqlite3.Connection, filters: Any) -> dict[int, tuple[str, int]]:
        """Chunks the caller may see, as {row: (chunk id, token count)}."""
        decisions: dict[str, bool] = {}
        allowed = {}
        for n, identity, metadata, length in con.execute(
            "SELECT n,id,metadata,length FROM rag_chunks WHERE namespace=? ORDER BY n", (self.namespace,)
        ):
            if metadata not in decisions:
                decisions[metadata] = matches(json.loads(metadata), filters)
            if decisions[metadata]:
                allowed[n] = (identity, length)
        return allowed

    def _bm25(
        self, con: sqlite3.Connection, query: str, allowed: dict[int, tuple[str, int]]
    ) -> dict[int, float]:
        count = len(allowed)
        average = sum(length for _, length in allowed.values()) / max(count, 1)
        scores: dict[int, float] = {}
        for term in sorted(set(tokens(query))):
            found = [
                (n, tf)
                for n, tf in con.execute("SELECT chunk,tf FROM rag_terms WHERE term=?", (term,))
                if n in allowed
            ]
            idf = math.log(1 + (count - len(found) + 0.5) / (len(found) + 0.5))
            for n, tf in found:
                weight = tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * allowed[n][1] / average))
                scores[n] = scores.get(n, 0.0) + idf * weight
        return scores

    @staticmethod
    def _cosine(
        con: sqlite3.Connection, vector: list[float], allowed: dict[int, tuple[str, int]]
    ) -> dict[int, float]:
        query = array("d", vector)
        query_norm = math.sqrt(math.sumprod(query, query))
        scores = {}
        for n, blob in con.execute("SELECT chunk,vector FROM rag_vectors"):
            if n not in allowed:
                continue
            stored = array("d")
            stored.frombytes(blob)
            norm = query_norm * math.sqrt(math.sumprod(stored, stored))
            scores[n] = math.sumprod(query, stored) / norm if norm and len(stored) == len(query) else 0.0
        return scores

    def search(self, query: str, vector: list[float], filters: Any, strategy: str, limit: int) -> list[Hit]:
        with self._connect() as con:
            allowed = self._candidates(con, filters)
            rankings: list[tuple[str, list[tuple[int, float]]]] = []

            def rank(label: str, scores: dict[int, float]) -> None:
                best = heapq.nsmallest(
                    limit, scores.items(), key=lambda item: (-item[1], allowed[item[0]][0])
                )
                rankings.append((label, best))

            if strategy in ("keyword", "hybrid"):
                rank("bm25", self._bm25(con, query, allowed))
            if strategy in ("vector", "hybrid"):
                rank("cosine", self._cosine(con, vector, allowed))
            chunks = {
                n: from_payload(
                    json.loads(con.execute("SELECT payload FROM rag_chunks WHERE n=?", (n,)).fetchone()[0])
                )
                for n in {n for _, best in rankings for n, _ in best}
            }
        lists = [[Hit(chunks[n], score, label) for n, score in best] for label, best in rankings]
        return rrf(lists, limit) if strategy == "hybrid" else lists[0]

    def exists(self, filters: Any) -> bool:
        with self._connect() as con:
            rows = con.execute(
                "SELECT DISTINCT metadata FROM rag_chunks WHERE namespace=?", (self.namespace,)
            )
            return any(matches(json.loads(metadata), filters) for (metadata,) in rows)

    def fetch_document(
        self, document_id: str, version: str, filters: Any, limit: int, parent_id: str | None = None
    ) -> list[Chunk]:
        with self._connect() as con:
            rows = con.execute(
                "SELECT payload FROM rag_chunks WHERE namespace=? AND document_id=?",
                (self.namespace, document_id),
            ).fetchall()
        chunks = [from_payload(json.loads(row[0])) for row in rows]
        selected = [
            c
            for c in chunks
            if c.version == version
            and matches(c.metadata, filters)
            and (parent_id is None or c.parent_id == parent_id)
        ]
        return sorted(selected, key=lambda c: c.chunk_index)[:limit]

    def close(self) -> None:
        pass  # Connections are scoped to operations.
