"""Explicit batch operations. Checkpoints advance only after a successful sync."""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pydantic import Field

from .adapters import index_name
from .adapters.common import env
from .config import Extraction, Splitting, Strict
from .errors import ConfigurationError, FeatureDisabled, IntegrationError, RagError
from .filters import combine

if TYPE_CHECKING:
    from .pipeline import Rag


class ManifestRecord(Strict):
    path: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    metadata: dict[str, Any] = Field(default_factory=dict)
    splitting: Splitting | None = None
    extraction: Extraction | None = None


def read_jsonl(path: Path, max_bytes: int, max_records: int) -> list[dict[str, Any]]:
    if path.stat().st_size > max_bytes:
        raise ConfigurationError("JSONL file exceeds configured byte limit")
    records = []
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            if not line.strip():
                continue
            value = json.loads(line)
            if not isinstance(value, dict):
                raise ConfigurationError("Each JSONL line must be an object")
            records.append(value)
            if len(records) > max_records:
                raise ConfigurationError("JSONL file exceeds configured record limit")
    if not records:
        raise ConfigurationError("JSONL file is empty")
    return records


def ingest_manifest(rag: Rag, path: Path, scope: dict[str, Any]) -> dict[str, Any]:
    cfg = rag.config.bulk_ingestion
    if not cfg.enabled:
        raise FeatureDisabled("Bulk ingestion is disabled")
    records = [
        ManifestRecord.model_validate(value)
        for value in read_jsonl(path, cfg.max_manifest_bytes, cfg.max_records)
    ]
    if len({record.document_id for record in records}) != len(records):
        raise ConfigurationError("Manifest document IDs must be unique")
    # Validate all access metadata before the first write or paid model request.
    for record in records:
        rag._metadata_policy(record.metadata, scope)
    results: list[dict[str, Any]] = []
    for record in records:
        try:
            result = rag.ingest(
                path.resolve().parent / record.path,
                document_id=record.document_id,
                metadata=record.metadata,
                scope=scope,
                splitting=record.splitting and record.splitting.model_dump(),
                extraction=record.extraction and record.extraction.model_dump(),
            )
            results.append({"status": "ok", **result})
        except (RagError, ValueError, OSError) as exc:
            if not cfg.continue_on_error:
                raise
            results.append({"status": "error", "source_key": record.document_id, "error": type(exc).__name__})
    return {
        "succeeded": sum(r["status"] == "ok" for r in results),
        "failed": sum(r["status"] == "error" for r in results),
        "records": results,
    }


def scalar(value: Any) -> Any:
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if type(value) not in (str, int, float, bool, type(None)):
        raise ConfigurationError("Database values must be JSON scalars or dates; cast values in the SELECT")
    # Reject NaN/Infinity as IDs, metadata, and checkpoints.
    json.dumps(value, allow_nan=False)
    return value


def texts(value: Any) -> Any:
    """A list from a database: an array, or a JSON array as text. Its items are checked with the metadata."""
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            value = None
    if not isinstance(value, list):
        raise ConfigurationError('A list column must hold an array, or a JSON array such as ["a","b"]')
    return value


def sync_database(rag: Rag, name: str, parameters: dict[str, Any], scope: dict[str, Any]) -> dict[str, Any]:
    cfg = rag.config.db_ingestion
    if not cfg.enabled:
        raise FeatureDisabled("Database ingestion is disabled")
    if name not in cfg.jobs:
        raise ConfigurationError("Unknown database ingestion job")
    job, fields = cfg.jobs[name], rag.config.metadata.fields
    combine(rag.config.metadata, scope)  # require trusted scope before queries
    tool = rag.config.live_data.tools[job.tool]
    # Scope, query, job definition and request parameters have separate checkpoints.
    job_signature = job.model_dump(exclude={"delete_missing"})
    source = rag.config.live_data.sources[tool.source]
    endpoint_hash = hashlib.sha256(env(source.connection_env).encode()).hexdigest()
    signature = [
        index_name(rag.config),
        name,
        job_signature,
        tool.model_dump(),
        source.model_dump(),
        endpoint_hash,
        rag.live.templates[job.tool],
        scope,
        parameters,
    ]
    key = hashlib.sha256(json.dumps(signature, sort_keys=True).encode()).hexdigest()
    with rag.tracking.exclusive(key):
        previous = rag.tracking.checkpoint(key)
        watermark = previous["cursor"] if previous else job.initial_watermark
        old_ids = set(previous["ids"]) if previous else set()
        args = dict(parameters)
        if job.mode == "incremental":
            if job.watermark_parameter in args:
                raise ConfigurationError("The checkpoint owns the watermark parameter")
            args[job.watermark_parameter] = watermark
        result = rag.query_tool(job.tool, args, scope=scope, _job=True)
        if result["truncated"]:
            raise IntegrationError(
                "Sync query was truncated; increase max_rows or narrow the query. Checkpoint retained"
            )
        records = []
        seen: set[str] = set()
        next_watermark = watermark
        for row in result["rows"]:
            required = {job.id_column, *job.text_columns, *job.metadata_columns.values()}
            required |= {x for x in (job.watermark_column, job.deleted_column) if x}
            if not required.issubset(row):
                raise ConfigurationError("Sync query is missing a configured column")
            primary_key = scalar(row[job.id_column])
            if primary_key is None or isinstance(primary_key, bool):
                raise ConfigurationError("Sync primary key must be a non-null string or number")
            document_id = f"db:{name}:{json.dumps(primary_key, ensure_ascii=False)}"
            if document_id in seen:
                raise ConfigurationError("Sync query must return one current row per primary key")
            seen.add(document_id)
            deleted = row[job.deleted_column] if job.deleted_column else False
            if type(deleted) not in (bool, int) or deleted not in (False, True, 0, 1):
                raise ConfigurationError("Sync tombstones must be boolean or 0/1")
            metadata = {
                **job.static_metadata,
                **{
                    field: texts(row[col]) if fields[field].type == "list" else scalar(row[col])
                    for field, col in job.metadata_columns.items()
                },
            }
            text = "\n".join(f"{col}: {scalar(row[col])}" for col in job.text_columns if row[col] is not None)
            if not deleted:
                rag._metadata_policy(metadata, scope)
                if not text.strip():
                    raise ConfigurationError("Sync row has no text")
            if job.mode == "incremental":
                cursor = scalar(row[job.watermark_column])
                if cursor is None or type(cursor) is not type(watermark) or isinstance(cursor, bool):
                    raise ConfigurationError("Watermark type must match the initial/checkpoint value")
                if cursor < watermark:
                    raise ConfigurationError("Sync query returned a watermark older than its checkpoint")
                next_watermark = max(next_watermark, cursor)
            records.append((document_id, text, metadata, bool(deleted)))
        upserted = deleted_count = 0
        current_ids = set(old_ids) if job.mode == "incremental" else set()
        for document_id, text, metadata, deleted in records:
            if deleted:
                rag.delete(document_id, scope=scope)
                current_ids.discard(document_id)
                deleted_count += 1
            else:
                rag.ingest_text(
                    text, document_id=document_id, source=f"db:{name}", metadata=metadata, scope=scope
                )
                current_ids.add(document_id)
                upserted += 1
        if job.mode == "snapshot" and job.delete_missing:
            for document_id in old_ids - seen:
                rag.delete(document_id, scope=scope)
                deleted_count += 1
        if job.mode == "snapshot" and not job.delete_missing:
            current_ids |= old_ids  # track retained documents for a later complete snapshot
        # Saved only here. Failed batches replay idempotently on next run.
        rag.tracking.save_checkpoint(key, {"cursor": next_watermark, "ids": sorted(current_ids)})
    return {
        "job": name,
        "mode": job.mode,
        "upserted": upserted,
        "deleted": deleted_count,
        "watermark": next_watermark,
        "checkpoint_committed": True,
    }
