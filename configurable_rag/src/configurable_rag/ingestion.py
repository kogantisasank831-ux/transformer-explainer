"""Extraction and chunking with source provenance and explicit heavy opt-ins."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .adapters.common import cosine, optional
from .config import Chunking, Ingestion
from .errors import ConfigurationError, IntegrationError


@dataclass(frozen=True)
class TextPart:
    text: str
    page: int | None = None
    section: str | None = None
    method: str = "text"
    parent_key: str = ""


def extract(
    path: Path, cfg: Ingestion, *, gateway: Any = None, budget: Any = None, base: Path | None = None
) -> list[TextPart]:
    suffix = path.suffix.lower().lstrip(".")
    if suffix not in cfg.file_types:
        raise ConfigurationError("File extension is not enabled")
    if not path.is_file() or path.stat().st_size > cfg.max_file_bytes:
        raise ConfigurationError("File missing or exceeds ingestion size limit")
    if suffix == "pdf" and (
        cfg.page_routing.enabled or cfg.pdf_mode == "remote" or cfg.pdf_fallback == "remote"
    ):
        from .pdf_extraction import extract_pages

        return extract_pages(path, cfg, gateway, budget, base or path.parent)
    if suffix in ("txt", "md") and cfg.extractor != "docling":
        try:
            with path.open("rb") as stream:
                data = stream.read(cfg.max_file_bytes + 1)
            if len(data) > cfg.max_file_bytes:
                raise ConfigurationError("File exceeds ingestion size limit")
            text = data.decode("utf-8", errors="strict")
        except UnicodeError as exc:
            raise ConfigurationError("Text must be UTF-8") from exc
        if not text.strip():
            raise IntegrationError("Document is empty")
        return [TextPart(text)]
    if cfg.extractor == "text":
        raise ConfigurationError("text extractor supports only txt/md")
    if suffix in ("png", "jpg") and cfg.pdf_mode not in ("ocr", "vlm"):
        raise ConfigurationError("Image files require explicit pdf_mode: ocr or vlm")
    prompt = (
        ((base or path.parent) / cfg.extraction_prompt_file).read_text(encoding="utf-8")
        if cfg.extraction_prompt_file
        else None
    )
    result = _docling(path, cfg, cfg.pdf_mode, prompt)
    if (
        suffix == "pdf"
        and cfg.pdf_fallback
        and sum(len(p.text.strip()) for p in result) < cfg.min_extracted_chars
    ):
        result = _docling(path, cfg, cfg.pdf_fallback, prompt)
    if not any(p.text.strip() for p in result):
        raise IntegrationError("No text extracted; enable OCR/VLM explicitly if needed")
    return result


def _docling(path: Path, cfg: Ingestion, mode: str, prompt: str | None = None) -> list[TextPart]:
    optional("docling", "documents")
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions, RapidOcrOptions
    from docling.document_converter import DocumentConverter, ImageFormatOption, PdfFormatOption

    if mode == "vlm":
        optional("transformers", "vision")
        from docling.datamodel import vlm_model_specs
        from docling.datamodel.pipeline_options import VlmPipelineOptions
        from docling.pipeline.vlm_pipeline import VlmPipeline

        model = (
            vlm_model_specs.SMOLDOCLING_TRANSFORMERS
            if cfg.vlm_model == "smoldocling"
            else vlm_model_specs.GRANITEDOCLING_TRANSFORMERS
        )
        if prompt:
            model = model.model_copy(update={"prompt": prompt})
        option = PdfFormatOption(
            pipeline_cls=VlmPipeline, pipeline_options=VlmPipelineOptions(vlm_options=model)
        )
    else:
        opts = PdfPipelineOptions(do_ocr=mode == "ocr")
        if mode == "ocr":
            optional("rapidocr", "ocr")
            opts.ocr_options = RapidOcrOptions(force_full_page_ocr=True)
        option = PdfFormatOption(pipeline_options=opts)
    image_option = ImageFormatOption(
        pipeline_cls=option.pipeline_cls, pipeline_options=option.pipeline_options
    )
    converter = DocumentConverter(format_options={InputFormat.PDF: option, InputFormat.IMAGE: image_option})
    result = converter.convert(path, max_num_pages=cfg.max_pages, max_file_size=cfg.max_file_bytes)
    if str(result.status.value) != "success":
        raise IntegrationError("Document conversion was incomplete; nothing indexed")
    doc = result.document
    if doc.pages:
        return [
            TextPart(doc.export_to_markdown(page_no=n), page=int(n), method=f"docling_{mode}")
            for n in sorted(doc.pages)
        ]
    return [TextPart(doc.export_to_markdown(), method="docling")]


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


def chunk_parts(
    parts: list[TextPart], cfg: Chunking, embedder: Any = None, budget: Any = None
) -> list[TextPart]:
    result: list[TextPart] = []
    tokenizer: Any = None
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
        elif cfg.strategy == "structure":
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
                raise ConfigurationError("Semantic chunking needs an embedder")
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
                TextPart(t, part.page, part.section, part.method)
                for t in recursive_split(part.text, cfg.size, cfg.overlap)
            )
    return result
