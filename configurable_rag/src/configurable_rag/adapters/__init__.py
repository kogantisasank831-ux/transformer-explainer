"""Lazy adapter factory: unused backends are neither imported nor connected."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from ..config import Config
from ..errors import FeatureDisabled
from ..types import Store


def index_name(config: Config) -> str:
    # Never mix embedding spaces, including same dimension/different model.
    embedding = config.embeddings.model_dump() if config.embeddings.enabled else {"enabled": False}
    if config.embeddings.enabled and config.embeddings.provider == "litellm":
        model = config.models[config.embeddings.model]
        import os

        embedding["resolved_model"] = model.model or os.environ.get(model.model_env or "", "")
        embedding["endpoint"] = model.api_base or os.environ.get(model.api_base_env or "", "")
    signature = {"embedding": embedding, "fields": config.metadata.model_dump(), "schema_version": 2}
    digest = hashlib.sha256(json.dumps(signature, sort_keys=True).encode()).hexdigest()[:10]
    return f"{config.storage.namespace}_{digest}"


def create_store(config: Config, base: Path) -> Store:
    if not config.storage.enabled:
        raise FeatureDisabled("Storage is disabled")
    name = index_name(config)
    if config.storage.backend == "sqlite":
        from .sqlite import SQLiteStore

        return SQLiteStore(base / config.storage.path, name)
    if config.storage.backend == "qdrant":
        from .qdrant import QdrantStore

        return QdrantStore(config, name)
    if config.storage.backend == "elasticsearch":
        from .elasticsearch import ElasticsearchStore

        return ElasticsearchStore(config, name)
    if config.storage.backend == "mariadb":
        from .mariadb import MariaDBStore

        return MariaDBStore(config, name)
    from .postgres import PostgresStore

    return PostgresStore(config, name)
