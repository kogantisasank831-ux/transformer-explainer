"""Dependency-free, persistent reference backend for small local corpora."""

from __future__ import annotations

import json
import math
import sqlite3
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from typing import Any

from ..errors import AccessDenied
from ..filters import matches
from ..types import Chunk, Hit
from .common import cosine, rrf, tokens


class SQLiteStore:
    def __init__(self, path: Path, namespace: str) -> None:
        self.path, self.namespace = path, namespace

    def _connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path, timeout=10)
        connection.execute("PRAGMA busy_timeout=10000")
        return connection

    def initialize(self) -> None:
        with self._connect() as con:
            con.execute(
                "CREATE TABLE IF NOT EXISTS chunks (namespace TEXT, id TEXT, document_id TEXT, "
                "payload TEXT NOT NULL, PRIMARY KEY(namespace,id))"
            )

    def replace(self, document_id: str, chunks: list[Chunk], scope: Any) -> None:
        if any(not matches(c.metadata, scope) for c in chunks):
            raise AccessDenied("Document metadata violates scope")
        with self._connect() as con:
            old = con.execute(
                "SELECT payload FROM chunks WHERE namespace=? AND document_id=?",
                (self.namespace, document_id),
            ).fetchall()
            if any(not matches(json.loads(row[0])["metadata"], scope) for row in old):
                raise AccessDenied("Cannot overwrite document outside trusted scope")
            con.execute(
                "DELETE FROM chunks WHERE namespace=? AND document_id=?", (self.namespace, document_id)
            )
            con.executemany(
                "INSERT INTO chunks VALUES (?,?,?,?)",
                [(self.namespace, c.id, document_id, json.dumps(asdict(c))) for c in chunks],
            )

    def delete(self, document_id: str, scope: Any) -> None:
        self.replace(document_id, [], scope)

    def search(self, query: str, vector: list[float], filters: Any, strategy: str, limit: int) -> list[Hit]:
        with self._connect() as con:
            rows = con.execute("SELECT payload FROM chunks WHERE namespace=?", (self.namespace,)).fetchall()
        chunks: list[Chunk] = []
        for row in rows:
            value = json.loads(row[0])
            value["vector"] = tuple(value["vector"])
            if matches(value["metadata"], filters):
                chunks.append(Chunk(**value))
        lists: list[list[Hit]] = []
        if strategy in ("keyword", "hybrid"):
            docs = [Counter(tokens(c.text)) for c in chunks]
            count = len(docs)
            avgdl = sum(sum(d.values()) for d in docs) / max(count, 1)
            query_terms = set(tokens(query))
            df = {term: sum(term in doc for doc in docs) for term in query_terms}
            hits: list[Hit] = []
            for chunk, doc in zip(chunks, docs, strict=True):
                score = 0.0
                for term in query_terms:
                    tf = doc[term]
                    if tf:
                        idf = math.log(1 + (count - df[term] + 0.5) / (df[term] + 0.5))
                        score += idf * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * sum(doc.values()) / avgdl))
                if score > 0:
                    hits.append(Hit(chunk, score, "bm25"))
            lists.append(sorted(hits, key=lambda h: (-h.score, h.chunk.id))[:limit])
        if strategy in ("vector", "hybrid"):
            hits = [Hit(c, cosine(vector, c.vector), "cosine") for c in chunks if c.vector]
            lists.append(sorted(hits, key=lambda h: (-h.score, h.chunk.id))[:limit])
        return rrf(lists, limit) if strategy == "hybrid" else lists[0]

    def fetch_document(
        self, document_id: str, version: str, filters: Any, limit: int, parent_id: str | None = None
    ) -> list[Chunk]:
        with self._connect() as con:
            rows = con.execute(
                "SELECT payload FROM chunks WHERE namespace=? AND document_id=?",
                (self.namespace, document_id),
            ).fetchall()
        chunks = []
        for row in rows:
            value = json.loads(row[0])
            if (
                value["version"] == version
                and matches(value["metadata"], filters)
                and (parent_id is None or value.get("parent_id") == parent_id)
            ):
                value["vector"] = tuple(value["vector"])
                chunks.append(Chunk(**value))
        return sorted(chunks, key=lambda c: c.chunk_index)[:limit]

    def close(self) -> None:
        pass  # Connections are scoped to operations.
