from __future__ import annotations

import hashlib
import importlib
import math
import os
import re
from collections import Counter
from dataclasses import asdict
from typing import Any

from ..errors import ConfigurationError, DependencyMissing
from ..types import Chunk, Hit


def optional(module: str, extra: str) -> Any:
    try:
        return importlib.import_module(module)
    except ImportError as exc:
        raise DependencyMissing(f"Install configurable-rag[{extra}] for this feature") from exc


def env(name: str | None) -> str:
    if not name or not os.environ.get(name):
        raise ConfigurationError(f"Required environment variable is not set: {name}")
    return os.environ[name]


def connect_args(url: Any, timeout: float) -> dict[str, Any]:
    # These replace the same names in the address, where options can choose a schema.
    chosen = url.query.get("options", "")
    return {
        "connect_timeout": max(1, int(timeout)),
        "options": f"{chosen} -c statement_timeout={int(timeout * 1000)}".strip(),
    }


def postgres_engine(name: str | None, timeout: float, purpose: str = "PostgreSQL is required") -> Any:
    sa = optional("sqlalchemy", "postgres")
    optional("psycopg", "postgres")
    if not name or not os.environ.get(name):
        raise ConfigurationError(f"{purpose}. Set {name} to a postgresql:// address")
    try:
        url = sa.engine.make_url(os.environ[name])
    except sa.exc.ArgumentError:
        raise ConfigurationError(f"{name} is not a valid postgresql:// address") from None
    if url.drivername not in ("postgres", "postgresql", "postgresql+psycopg"):
        raise ConfigurationError(f"{purpose}. {name} must be a postgresql:// address")
    return sa.create_engine(
        url.set(drivername="postgresql+psycopg"),
        pool_pre_ping=True,
        connect_args=connect_args(url, timeout),
    )


def tokens(text: str) -> list[str]:
    return re.findall(r"\w+", text.casefold(), flags=re.UNICODE)


def sparse(text: str) -> tuple[list[int], list[float]]:
    """Deterministic hashed lexical counts; deliberately NOT advertised as BM25."""
    counts: Counter[int] = Counter()
    for word in tokens(text):
        index = int.from_bytes(hashlib.blake2s(word.encode(), digest_size=4).digest(), "big")
        counts[index] += 1
    indices = sorted(counts)
    return indices, [1 + math.log(counts[i]) for i in indices]


def cosine(a: list[float] | tuple[float, ...], b: list[float] | tuple[float, ...]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    denom = math.sqrt(sum(x * x for x in a) * sum(x * x for x in b))
    return sum(x * y for x, y in zip(a, b, strict=True)) / denom if denom else 0.0


def rrf(lists: list[list[Hit]], limit: int) -> list[Hit]:
    scores: dict[str, float] = {}
    chunks: dict[str, Chunk] = {}
    for hits in lists:
        seen: set[str] = set()
        for rank, hit in enumerate(hits, 1):
            if hit.chunk.id in seen:
                continue
            seen.add(hit.chunk.id)
            scores[hit.chunk.id] = scores.get(hit.chunk.id, 0) + 1 / (60 + rank)
            chunks[hit.chunk.id] = hit.chunk
    return [
        Hit(chunks[key], scores[key], "rrf")
        for key in sorted(scores, key=lambda key: (-scores[key], key))[:limit]
    ]


def payload(chunk: Chunk) -> dict[str, Any]:
    result = asdict(chunk)
    result.pop("vector")
    return result


def from_payload(value: dict[str, Any]) -> Chunk:
    return Chunk(**value)
