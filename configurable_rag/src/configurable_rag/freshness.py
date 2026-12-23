"""Deterministic freshness and authority selection within scoped retrieval candidates."""

from datetime import datetime, timezone

from .config import Freshness
from .errors import IntegrationError
from .types import Hit


def select_fresh(hits: list[Hit], cfg: Freshness) -> list[Hit]:
    now = datetime.now(timezone.utc)
    valid = []
    for hit in hits:
        metadata = hit.chunk.metadata
        try:
            stamp = datetime.fromisoformat(str(metadata[cfg.timestamp_field]).replace("Z", "+00:00"))
            stamp = stamp.replace(tzinfo=timezone.utc) if stamp.tzinfo is None else stamp
            age = (now - stamp).total_seconds()
            if age < 0 or (cfg.max_age_days is not None and age > cfg.max_age_days * 86400):
                continue
            authority = cfg.authority_order.index(metadata[cfg.authority_field]) if cfg.authority_field else 0
            group = str(metadata[cfg.document_key_field]) if cfg.document_key_field else hit.chunk.document_id
            if not group:
                raise ValueError("Empty document key")
        except (KeyError, ValueError, TypeError) as exc:
            if cfg.missing == "error":
                raise IntegrationError("Missing or invalid freshness metadata") from exc
            continue
        valid.append((hit, group, (authority, -stamp.timestamp())))
    best = {}
    for _, group, priority in valid:
        best[group] = min(best.get(group, priority), priority)
    # Preserve relevance ranking, and all chunks tied to the selected authority/date.
    return [hit for hit, group, priority in valid if priority == best[group]]
