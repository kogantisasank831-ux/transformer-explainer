"""A few files that go to the model whole, with every question: no search database, no splitting.

The package reads Markdown and text from one folder. `rag convert` turns other files into Markdown once, so that a
person can read and correct what the model will see.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .config import Config
from .errors import ConfigurationError, DocumentError
from .extraction import ALIASES, extract, file_type
from .models import Budget
from .readers import decoded

if TYPE_CHECKING:
    from .pipeline import Rag

READY = {".md", ".txt", ".markdown"}
CONVERTIBLE = {"pdf", "png", "jpg", "docx", "pptx", "xlsx", "html", "csv"}
# Texts that the AI guardrails have allowed in this process. Otherwise every question would pay for them again.
_allowed: set[str] = set()


def _files(folder: Path) -> list[Path]:
    if not folder.is_dir():
        return []
    found = (path for path in folder.rglob("*") if path.is_file())
    return sorted(
        path for path in found if not any(part.startswith(".") for part in path.relative_to(folder).parts)
    )


def _kind(path: Path) -> str:
    suffix = path.suffix.lower().lstrip(".")
    return ALIASES.get(suffix, suffix)


def unconverted(folder: Path) -> list[Path]:
    """Files that the model would not see, because no Markdown file with the same name stands next to them."""
    originals: dict[Path, Path] = {}
    for path in _files(folder):
        if _kind(path) in CONVERTIBLE:
            other = originals.setdefault(path.with_suffix(".md"), path)
            if other != path:  # one of them would be left out without anyone knowing
                raise ConfigurationError(f"{other.name} and {path.name} need different names")
    return [path for target, path in originals.items() if not target.is_file()]


def read(config: Config, base: Path) -> list[dict[str, str]]:
    """Every context file, or a clear error: the model must never miss a part without anyone knowing."""
    cfg, folder = config.context_files, base / config.context_files.folder
    if waiting := unconverted(folder):
        names = ", ".join(path.relative_to(folder).as_posix() for path in waiting)
        raise ConfigurationError(f"Run rag convert first. Not in Markdown yet: {names}")
    result = []
    for path in _files(folder):
        if path.suffix.lower() not in READY:
            continue
        name = path.relative_to(folder).as_posix()
        if path.stat().st_size > config.ingestion.max_file_bytes:
            raise ConfigurationError(f"The context file {name} is too large")
        try:
            text = decoded(path).strip()
        except DocumentError:
            raise ConfigurationError(f"The context file {name} must be UTF-8 text") from None
        if text:
            result.append({"source": name, "text": text})
    if not result:
        raise ConfigurationError(
            f"The folder {cfg.folder} has no context files. Add .md files or run rag convert"
        )
    size = sum(len(file["text"]) for file in result)
    if size > cfg.max_chars:
        raise ConfigurationError(
            f"The context files have {size} characters, more than the limit of {cfg.max_chars}. Shorten them, "
            "raise RAG_CONTEXT_MAX_CHARS if your model can read more, or use document search instead"
        )
    return result


def evidence(rag: Rag, budget: Budget) -> list[dict[str, Any]]:
    """The files as sources for one question, after the guardrails for documents."""
    entries = []
    for file in read(rag.config, rag.base):
        text = rag.rules.apply(file["text"], "documents")
        _check(rag, text, budget)
        entries.append(
            {
                "kind": "context_file",
                "text": text,
                "source": file["source"],
                "version": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                "truncated": False,
            }
        )
    return entries


def _check(rag: Rag, text: str, budget: Budget) -> None:
    rules = rag.config.guardrails.model_dump_json()
    models = rag.config.model_dump_json(include={"models"})
    key = hashlib.sha256(json.dumps([rules, models, text]).encode()).hexdigest()
    if key in _allowed:
        return
    # The size of the files is limited by itself; their checks must not use up the calls for the question.
    before, limit = budget.calls, budget.max_calls
    budget.max_calls = sys.maxsize
    try:
        rag._semantic_check(text, "document", budget)
    finally:
        budget.max_calls = limit + budget.calls - before
    _allowed.add(key)


def convert(
    rag: Rag, paths: list[str | Path] | None, budget: Budget, *, replace: bool = False
) -> dict[str, Any]:
    """Write Markdown files into the folder: for the files named, or for all in the folder that have none yet."""
    folder = (rag.base / rag.config.context_files.folder).resolve()
    chosen = [Path(path).resolve() for path in paths] if paths else unconverted(folder)
    targets: dict[Path, Path] = {}
    for path in chosen:
        inside = path.is_relative_to(folder)
        target = path.with_suffix(".md") if inside else folder / f"{path.stem}.md"
        if target in targets:
            raise ConfigurationError(f"{targets[target].name} and {path.name} need different names")
        if target == path:
            raise ConfigurationError(f"{path.name} is a context file already")
        if target.exists() and not replace:
            raise ConfigurationError(f"{target.name} exists. Use --replace to write it again")
        file_type(path.name, rag.config.ingestion)  # every name is checked before the first file is written
        targets[target] = path
    written = []
    for target, path in targets.items():
        parts = extract(path, rag.config.ingestion, gateway=rag.gateway, budget=budget, base=rag.base)
        text = "\n\n".join(part.text.strip() for part in parts) + "\n"
        target.parent.mkdir(parents=True, exist_ok=True)
        # Write next to the target first, so that a crash cannot leave half a file.
        temporary = target.with_name(f".{target.name}.part")
        temporary.write_text(text.encode("utf-8", "replace").decode("utf-8"), encoding="utf-8")
        temporary.replace(target)
        written.append(
            {
                "file": path.name,
                "markdown": target.relative_to(folder).as_posix(),
                "characters": len(text),
                "extraction": sorted({part.method for part in parts}),
            }
        )
    return {"folder": str(folder), "converted": written}


def state(config: Config, base: Path) -> str:
    """One line for `rag check`."""
    folder = base / config.context_files.folder
    if waiting := unconverted(folder):
        return f"to turn into Markdown: {len(waiting)}; run rag convert"
    if not any(path.suffix.lower() in READY for path in _files(folder)):
        return f"ready; put your files in {folder}, then run rag convert"
    files = read(config, base)
    size = sum(len(file["text"]) for file in files)
    return f"files: {len(files)}, with {size} of {config.context_files.max_chars} characters"
