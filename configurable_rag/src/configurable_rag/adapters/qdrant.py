from __future__ import annotations

from typing import Any

from ..config import Config
from ..filters import qdrant_filter
from ..types import Chunk, Hit
from .common import env, from_payload, optional, payload, rrf, sparse


class QdrantStore:
    def __init__(self, config: Config, name: str) -> None:
        sdk = optional("qdrant_client", "qdrant")
        self.m = sdk.models
        self.config, self.name = config, name
        self.client = sdk.QdrantClient(
            url=env(config.storage.connection_env),
            api_key=env(config.storage.api_key_env) if config.storage.api_key_env else None,
            timeout=config.storage.timeout_seconds,
        )

    def _payload(self, chunk: Chunk) -> dict[str, Any]:
        value = payload(chunk)
        for name, rule in self.config.metadata.fields.items():
            if rule.type == "date" and name in value["metadata"]:
                value["metadata"][name] += "T00:00:00Z"
        return value

    def _chunk(self, value: dict[str, Any]) -> Chunk:
        value = {**value, "metadata": dict(value["metadata"])}
        for name, rule in self.config.metadata.fields.items():
            if rule.type == "date" and name in value["metadata"]:
                value["metadata"][name] = value["metadata"][name][:10]
        return from_payload(value)

    def ping(self) -> None:
        self.client.get_collections()

    def initialize(self) -> None:
        # Without IDF, words such as "how" and "the" outweigh the words that identify a document.
        lexical = {"lexical": self.m.SparseVectorParams(modifier=self.m.Modifier.IDF)}
        if not self.client.collection_exists(self.name):
            vectors = (
                {
                    "dense": self.m.VectorParams(
                        size=self.config.embeddings.dimensions, distance=self.m.Distance.COSINE
                    )
                }
                if self.config.embeddings.enabled
                else {}
            )
            self.client.create_collection(
                self.name,
                vectors_config=vectors,
                sparse_vectors_config=lexical,
            )
        else:
            current = (self.client.get_collection(self.name).config.params.sparse_vectors or {}).get(
                "lexical"
            )
            if current is not None and current.modifier != self.m.Modifier.IDF:
                self.client.update_collection(self.name, sparse_vectors_config=lexical)
        # Index creation is idempotent, so init also upgrades existing collections.
        for name in ("document_id", "version", "parent_id"):
            self.client.create_payload_index(self.name, name, "keyword")
        for name, rule in self.config.metadata.fields.items():
            kind = {
                "string": "keyword",
                "list": "keyword",
                "integer": "integer",
                "number": "float",
                "boolean": "bool",
                "date": "datetime",
            }[rule.type]
            # Dates also need exact matching; datetime indexes support range query parsing.
            self.client.create_payload_index(self.name, f"metadata.{name}", kind)

    def delete(self, document_id: str, scope: Any) -> None:
        terms: list[Any] = [
            self.m.FieldCondition(key="document_id", match=self.m.MatchValue(value=document_id))
        ]
        policy = qdrant_filter(scope, self.config.metadata)
        if policy:
            terms.append(policy)
        self.client.delete(
            self.name, points_selector=self.m.FilterSelector(filter=self.m.Filter(must=terms)), wait=True
        )

    def replace(self, document_id: str, chunks: list[Chunk], scope: Any) -> None:
        # IDs are content-versioned and scope-derived by the pipeline. Re-ingestion is idempotent.
        points = []
        for chunk in chunks:
            indices, values = sparse(chunk.text)
            vector: dict[str, Any] = {"lexical": self.m.SparseVector(indices=indices, values=values)}
            if chunk.vector:
                vector["dense"] = list(chunk.vector)
            points.append(self.m.PointStruct(id=chunk.id, vector=vector, payload=self._payload(chunk)))
        # New version becomes searchable before stale chunks are removed (eventual replacement).
        for start in range(0, len(points), 128):
            self.client.upsert(self.name, points=points[start : start + 128], wait=True)
        terms: list[Any] = [
            self.m.FieldCondition(key="document_id", match=self.m.MatchValue(value=document_id))
        ]
        policy = qdrant_filter(scope, self.config.metadata)
        if policy:
            terms.append(policy)
        exclude = [self.m.HasIdCondition(has_id=[c.id for c in chunks])] if chunks else []
        self.client.delete(
            self.name,
            points_selector=self.m.FilterSelector(filter=self.m.Filter(must=terms, must_not=exclude)),
            wait=True,
        )

    def search(self, query: str, vector: list[float], filters: Any, strategy: str, limit: int) -> list[Hit]:
        common = {
            "collection_name": self.name,
            "query_filter": qdrant_filter(filters, self.config.metadata),
            "limit": limit,
            "with_payload": True,
        }
        lists: list[list[Hit]] = []
        if strategy in ("keyword", "hybrid"):
            indices, values = sparse(query)
            points = (
                self.client.query_points(
                    query=self.m.SparseVector(indices=indices, values=values), using="lexical", **common
                ).points
                if indices
                else []
            )
            lists.append([Hit(self._chunk(p.payload), float(p.score), "lexical_dot") for p in points])
        if strategy in ("vector", "hybrid"):
            points = self.client.query_points(query=vector, using="dense", **common).points
            lists.append([Hit(self._chunk(p.payload), float(p.score), "cosine") for p in points])
        return rrf(lists, limit) if strategy == "hybrid" else lists[0]

    def exists(self, filters: Any) -> bool:
        records, _ = self.client.scroll(
            self.name,
            scroll_filter=qdrant_filter(filters, self.config.metadata),
            limit=1,
            with_payload=False,
            with_vectors=False,
        )
        return bool(records)

    def fetch_document(
        self, document_id: str, version: str, filters: Any, limit: int, parent_id: str | None = None
    ) -> list[Chunk]:
        terms = [
            self.m.FieldCondition(key="document_id", match=self.m.MatchValue(value=document_id)),
            self.m.FieldCondition(key="version", match=self.m.MatchValue(value=version)),
        ]
        if parent_id is not None:
            terms.append(self.m.FieldCondition(key="parent_id", match=self.m.MatchValue(value=parent_id)))
        policy = qdrant_filter(filters, self.config.metadata)
        if policy:
            terms.append(policy)
        # Scroll is not chunk-order sorted. Expansion rejects oversized documents rather than returning a partial parent.
        records, _ = self.client.scroll(
            self.name,
            scroll_filter=self.m.Filter(must=terms),
            limit=limit,
            with_payload=True,
            with_vectors=False,
        )
        return sorted([self._chunk(record.payload) for record in records], key=lambda c: c.chunk_index)

    def close(self) -> None:
        self.client.close()
