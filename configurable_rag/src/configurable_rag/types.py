"""Immutable domain objects and narrow dependency interfaces."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol


@dataclass(frozen=True)
class TextPart:
    """Extracted text, with where it stood in the document."""

    text: str
    page: int | None = None
    section: str | None = None
    method: str = "text"
    parent_key: str = ""


@dataclass(frozen=True)
class Chunk:
    id: str
    document_id: str
    text: str
    source: str
    metadata: dict[str, Any] = field(default_factory=dict)
    page: int | None = None
    section: str | None = None
    extraction_method: str = "text"
    version: str = ""
    vector: tuple[float, ...] = ()
    parent_id: str = ""
    chunk_index: int = 0


@dataclass(frozen=True)
class Hit:
    chunk: Chunk
    score: float
    score_type: str
    rerank_score: float | None = None
    confidence_score: float | None = None
    confidence_method: str | None = None
    expanded_chunk_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class CallResult:
    text: str
    model: str
    usage: dict[str, Any] = field(default_factory=dict)
    cut_off: bool = False  # the model stopped at max_tokens, not at the end of its text


@dataclass(frozen=True)
class Assessment:
    support: float | None
    completeness: float | None
    reasons: tuple[str, ...] = ()
    status: str = "assessed"
    relevance: float | None = None  # only with the method relevance, which does not look at the sources


@dataclass(frozen=True)
class Answer:
    status: str
    answer: str
    sources: tuple[dict[str, Any], ...] = ()
    model: str | None = None
    assessment: Assessment | None = None
    trace: tuple[dict[str, Any], ...] = ()
    model_calls: int = 0
    structured_output: dict[str, Any] | None = None
    request_id: str | None = None
    original_sources: tuple[dict[str, Any], ...] = ()
    route: str | None = None  # the question route that was used
    basis: Literal["sources", "model_knowledge"] | None = None  # what an answer rests on
    cut_off: bool = False  # the answer reached max_tokens; stays False with cut_off_answers: ignore


class Store(Protocol):
    def initialize(self) -> None: ...
    def replace(self, document_id: str, chunks: list[Chunk], scope: Any) -> None: ...
    def delete(self, document_id: str, scope: Any) -> None: ...
    def search(
        self, query: str, vector: list[float], filters: Any, strategy: str, limit: int
    ) -> list[Hit]: ...
    def exists(self, filters: Any) -> bool: ...
    def fetch_document(
        self, document_id: str, version: str, filters: Any, limit: int, parent_id: str | None = None
    ) -> list[Chunk]: ...
    def close(self) -> None: ...


class Gateway(Protocol):
    def call(self, alias: str, messages: list[dict[str, Any]], budget: Any) -> CallResult: ...
    def call_structured(
        self, alias: str, messages: list[dict[str, Any]], budget: Any, schema: dict[str, Any]
    ) -> CallResult: ...
    def embed(self, alias: str, texts: list[str], budget: Any) -> list[list[float]]: ...
    def close(self) -> None: ...
