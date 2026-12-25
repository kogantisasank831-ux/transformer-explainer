from __future__ import annotations

from typing import Any

from ..config import Config
from ..filters import elastic_filter
from ..types import Chunk, Hit
from .common import env, from_payload, optional, payload, rrf


class ElasticsearchStore:
    def __init__(self, config: Config, name: str) -> None:
        sdk = optional("elasticsearch", "elasticsearch")
        self.config, self.name = config, name
        self.client = sdk.Elasticsearch(
            env(config.storage.connection_env),
            api_key=env(config.storage.api_key_env) if config.storage.api_key_env else None,
            request_timeout=config.storage.timeout_seconds,
            max_retries=0,
        )

    def ping(self) -> None:
        self.client.info()

    def initialize(self) -> None:
        if self.client.indices.exists(index=self.name):
            return
        fields = {
            name: {
                "type": {
                    "string": "keyword",
                    "list": "keyword",
                    "integer": "long",
                    "number": "double",
                    "boolean": "boolean",
                    "date": "date",
                }[rule.type]
            }
            for name, rule in self.config.metadata.fields.items()
        }
        props: dict[str, Any] = {
            "text": {"type": "text"},
            "document_id": {"type": "keyword"},
            "id": {"type": "keyword"},
            "metadata": {"type": "object", "dynamic": "strict", "properties": fields},
            "source": {"type": "keyword", "index": False},
            "page": {"type": "integer"},
            "section": {"type": "keyword", "index": False},
            "version": {"type": "keyword"},
            "extraction_method": {"type": "keyword"},
        }
        props["parent_id"] = {"type": "keyword"}
        props["chunk_index"] = {"type": "integer"}
        if self.config.embeddings.enabled:
            props["vector"] = {
                "type": "dense_vector",
                "dims": self.config.embeddings.dimensions,
                "index": True,
                "similarity": "cosine",
            }
        self.client.indices.create(index=self.name, mappings={"dynamic": "strict", "properties": props})

    def _document_query(self, document_id: str, scope: Any) -> dict[str, Any]:
        return {"bool": {"filter": [{"term": {"document_id": document_id}}, elastic_filter(scope)]}}

    def delete(self, document_id: str, scope: Any) -> None:
        self.client.delete_by_query(
            index=self.name, query=self._document_query(document_id, scope), refresh=True
        )

    def replace(self, document_id: str, chunks: list[Chunk], scope: Any) -> None:
        operations: list[dict[str, Any]] = []
        for chunk in chunks:
            value = payload(chunk)
            if chunk.vector:
                value["vector"] = list(chunk.vector)
            operations.extend([{"index": {"_index": self.name, "_id": chunk.id}}, value])
        # Elasticsearch rejects oversized request bodies (100 MB by default): send bounded batches.
        for start in range(0, len(operations), 500):
            response = self.client.bulk(operations=operations[start : start + 500], refresh="wait_for")
            if response["errors"]:
                from ..errors import IntegrationError

                raise IntegrationError("Elasticsearch bulk ingestion failed; stale version retained")
        query = self._document_query(document_id, scope)
        if chunks:
            query["bool"]["must_not"] = [{"ids": {"values": [c.id for c in chunks]}}]
        self.client.delete_by_query(index=self.name, query=query, refresh=True)

    def search(self, query: str, vector: list[float], filters: Any, strategy: str, limit: int) -> list[Hit]:
        lists: list[list[Hit]] = []
        condition = elastic_filter(filters)
        if strategy in ("keyword", "hybrid"):
            response = self.client.search(
                index=self.name,
                size=limit,
                source_excludes=["vector"],
                query={"bool": {"must": [{"match": {"text": query}}], "filter": [condition]}},
            )
            lists.append(
                [
                    Hit(from_payload(h["_source"]), float(h["_score"]), "bm25")
                    for h in response["hits"]["hits"]
                ]
            )
        if strategy in ("vector", "hybrid"):
            response = self.client.search(
                index=self.name,
                size=limit,
                source_excludes=["vector"],
                knn={
                    "field": "vector",
                    "query_vector": vector,
                    "k": limit,
                    "num_candidates": min(10000, max(100, limit * 5)),
                    "filter": condition,
                },
            )
            lists.append(
                [
                    Hit(from_payload(h["_source"]), float(h["_score"]), "elastic_cosine_transformed")
                    for h in response["hits"]["hits"]
                ]
            )
        return rrf(lists, limit) if strategy == "hybrid" else lists[0]

    def exists(self, filters: Any) -> bool:
        found = self.client.search(
            index=self.name, size=1, source=False, query={"bool": {"filter": [elastic_filter(filters)]}}
        )
        return bool(found["hits"]["hits"])

    def fetch_document(
        self, document_id: str, version: str, filters: Any, limit: int, parent_id: str | None = None
    ) -> list[Chunk]:
        response = self.client.search(
            index=self.name,
            size=limit,
            source_excludes=["vector"],
            query={
                "bool": {
                    "filter": [
                        {"term": {"document_id": document_id}},
                        {"term": {"version": version}},
                        elastic_filter(filters),
                    ]
                    + ([{"term": {"parent_id": parent_id}}] if parent_id is not None else [])
                }
            },
            sort=[{"chunk_index": "asc"}],
        )
        return [from_payload(hit["_source"]) for hit in response["hits"]["hits"]]

    def close(self) -> None:
        self.client.close()
