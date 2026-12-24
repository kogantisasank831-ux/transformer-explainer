"""Split extracted text into passages, with the method that the settings or the call name."""

from __future__ import annotations

import re
from typing import Any

from .adapters.common import cosine, optional
from .config import Chunking
from .errors import ConfigurationError
from .types import TextPart


def recursive_split(text: str, size: int, overlap: int) -> list[str]:
    """Character-bounded splitting preferring paragraph/sentence/word boundaries."""
    result: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            minimum = start + max(size // 2, overlap + 1)
            for separator in ("\n\n", "\n", ". ", " "):
                split = text.rfind(separator, minimum, end)
                if split >= minimum:
                    end = split + len(separator)
                    break
        piece = text[start:end].strip()
        if piece:
            result.append(piece)
        if end == len(text):
            break
        start = max(start + 1, end - overlap)
    return result


HEADING = re.compile(r"#{1,6}\s+")
FENCE = re.compile(r" {0,3}(```|~~~)")


def split_sections(text: str) -> list[str]:
    """Split at Markdown headings, ignoring # comments inside closed code fences."""
    lines = text.splitlines(keepends=True)
    fences = [(i, match[1]) for i, line in enumerate(lines) if (match := FENCE.match(line))]
    code: set[int] = set()
    opened: tuple[int, str] | None = None
    for index, marker in fences:
        if opened is None:
            opened = (index, marker)
        elif marker == opened[1]:
            code.update(range(opened[0], index + 1))
            opened = None
    sections = [""]
    for index, line in enumerate(lines):
        if index not in code and HEADING.match(line):
            sections.append("")
        sections[-1] += line
    return sections


SENTENCE = re.compile(r".+?(?:[.!?]+[\"')\]]*\s+|[。！？]+\s*|\n\s*\n|\Z)", re.DOTALL)
PARAGRAPH = re.compile(r".+?(?:\n\s*\n|\Z)", re.DOTALL)


def pack(units: list[str], size: int, overlap: int) -> list[str]:
    """Put whole sentences or paragraphs together up to `size`. The overlap repeats whole ones too."""
    result: list[str] = []
    current: list[str] = []
    fresh = False  # whether current holds more than the repeated end of the passage before
    for unit in units:
        if len(unit.strip()) > size:
            if fresh:
                result.append("".join(current))
            result.extend(recursive_split(unit, size, overlap))
            current, fresh = [], False
            continue
        room = size - len(unit.rstrip())
        if fresh and sum(map(len, current)) > room:
            result.append("".join(current))
            fresh = False
            while current and sum(map(len, current)) > min(overlap, room):
                current.pop(0)
        current.append(unit)
        fresh = True
    if fresh:
        result.append("".join(current))
    return [text.strip() for text in result if text.strip()]


def split_text(text: str, cfg: Chunking) -> list[str]:
    """The methods that need nothing but the text itself."""
    size, overlap = cfg.size, cfg.overlap
    if cfg.strategy == "none":
        return [text.strip()]
    if cfg.strategy == "fixed":
        # Stop once a window reaches the end; another would only repeat the overlap.
        starts = range(0, max(1, len(text) - overlap), size - overlap)
        return [text[start : start + size].strip() for start in starts]
    if cfg.strategy in ("sentence", "paragraph"):
        pattern = SENTENCE if cfg.strategy == "sentence" else PARAGRAPH
        return pack(pattern.findall(text), size, overlap)
    if cfg.strategy == "separator":
        return [t for piece in text.split(cfg.separator or "") for t in recursive_split(piece, size, overlap)]
    return recursive_split(text, size, overlap)  # recursive, and page: every part is one page


def chunk_parts(
    parts: list[TextPart], cfg: Chunking, embedder: Any = None, budget: Any = None
) -> list[TextPart]:
    result: list[TextPart] = []
    tokenizer: Any = None
    if cfg.strategy == "none" and len(parts) > 1:
        method = ", ".join(dict.fromkeys(part.method for part in parts))
        parts = [TextPart("\n\n".join(part.text for part in parts), method=method)]
    if cfg.strategy == "token":
        sdk = optional("transformers", "tokenizers")
        tokenizer = sdk.AutoTokenizer.from_pretrained(cfg.tokenizer, trust_remote_code=False)
    for part_index, part in enumerate(parts):
        if cfg.strategy == "token":
            ids = tokenizer.encode(part.text, add_special_tokens=False)
            pieces = [
                tokenizer.decode(ids[start : start + cfg.size], skip_special_tokens=True)
                # Stop once a window reaches the end; another would only repeat the overlap.
                for start in range(0, max(1, len(ids) - cfg.overlap), cfg.size - cfg.overlap)
            ]
            result.extend(TextPart(t, part.page, part.section, part.method) for t in pieces if t.strip())
        elif cfg.strategy == "heading":
            heading: str | None = part.section
            for section_index, section in enumerate(split_sections(part.text)):
                if not section.strip():
                    continue
                if HEADING.match(section):
                    heading = section.splitlines()[0].lstrip("# ")
                result.extend(
                    TextPart(t, part.page, heading, part.method, f"{part_index}:{section_index}")
                    for t in recursive_split(section, cfg.size, cfg.overlap)
                )
        elif cfg.strategy == "semantic":
            if embedder is None:
                raise ConfigurationError("Splitting by meaning needs RAG_EMBEDDING_ENABLED")
            units = [
                u
                for paragraph in re.split(r"\n\s*\n", part.text)
                for u in recursive_split(paragraph, cfg.size, 0)
                if u.strip()
            ]
            if not units:
                continue
            vectors = embedder.encode(units, budget)
            current = units[0]
            groups: list[str] = []
            for i in range(1, len(units)):
                if (
                    cosine(vectors[i - 1], vectors[i]) < cfg.semantic_threshold
                    or len(current) + len(units[i]) + 2 > cfg.size
                ):
                    groups.append(current)
                    current = units[i]
                else:
                    current += "\n\n" + units[i]
            groups.append(current)
            result.extend(TextPart(t, part.page, part.section, part.method) for t in groups)
        else:
            result.extend(
                TextPart(t, part.page, part.section, part.method) for t in split_text(part.text, cfg) if t
            )
    return result
