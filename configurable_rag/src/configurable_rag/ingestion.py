"""The door for documents: how a file is sent, and what one call may choose for it.

Every call names the way it sends the file in `source.type`: path, base64, url or text. An HTTP upload is the
fifth way. See docs/INGESTION.md.
"""

from __future__ import annotations

import base64
import binascii
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated, Any, Iterator, Literal

from pydantic import Field, ValidationError

from .config import Chunking, Extraction, Ingestion, Splitting, Strict
from .errors import AccessDenied, ConfigurationError, DocumentError, IntegrationError
from .extraction import file_type

Name = Annotated[str, Field(min_length=1, max_length=255)]


class PathSource(Strict):
    """A file that the package can open itself."""

    type: Literal["path"]
    path: str = Field(min_length=1)


class Base64Source(Strict):
    """The file itself, as base64 text."""

    type: Literal["base64"]
    filename: Name  # its ending says what kind of file it is
    data: str = Field(min_length=1)


class UrlSource(Strict):
    """A link that the package downloads, such as a signed link from cloud storage."""

    type: Literal["url"]
    url: str = Field(min_length=1, max_length=8000)
    filename: Name | None = None  # needed when the link does not end in a file name


class TextSource(Strict):
    """Text that is already extracted. Markdown headings are understood."""

    type: Literal["text"]
    text: str = Field(min_length=1)


class BytesSource(Strict):
    """An uploaded file, or bytes in Python."""

    type: Literal["bytes"] = "bytes"
    filename: Name
    data: bytes


class IngestOptions(Strict):
    document_id: str | None = Field(None, min_length=1, max_length=1000)
    metadata: dict[str, Any] = Field(default_factory=dict)
    splitting: Splitting | None = None
    extraction: Extraction | None = None


class IngestRequest(IngestOptions):
    source: Annotated[PathSource | Base64Source | UrlSource | TextSource, Field(discriminator="type")]


class BytesRequest(IngestOptions):
    source: BytesSource


def explain(exc: ValidationError) -> str:
    """Which field is wrong, without repeating the value: it can be a whole file."""
    return "; ".join(
        f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']}" for error in exc.errors()
    )


def validated(model: Any, value: Any) -> Any:
    try:
        return model.model_validate(value)
    except ValidationError as exc:
        raise ConfigurationError(explain(exc)) from None


def chunking_for(cfg: Chunking, wanted: Splitting | None) -> Chunking:
    """The settings of the package, changed by what one call names."""
    if wanted is None:
        return cfg
    given = wanted.model_dump(exclude_none=True)
    method = given.pop("method", cfg.strategy)
    if "size" not in given and (method == "token") != (cfg.strategy == "token"):
        raise ConfigurationError(
            "splitting.size is needed: token counts in tokens, other methods in characters"
        )
    values = {**cfg.model_dump(), **given, "strategy": method}
    if "overlap" not in given:
        values["overlap"] = 0 if method == "semantic" else min(cfg.overlap, values["size"] // 4)
    return validated(Chunking, values)


@contextmanager
def opened(source: Any, cfg: Ingestion, budget: Any, folder: Path | None = None) -> Iterator[Path]:
    """A local file with the right name. `folder` limits which paths a caller may name."""
    if source.type == "path":
        yield _inside(source.path, folder)
        return
    if source.type == "url":
        name = source.filename or urllib.parse.unquote(urllib.parse.urlsplit(source.url).path)
    else:
        name = source.filename
    name = Path(name.replace("\\", "/")).name.replace("\0", "")
    if not Path(name).suffix:
        raise ConfigurationError("source.filename is needed, with an ending such as .pdf")
    kind = file_type(name, cfg)  # before anything is decoded or downloaded
    if source.type == "base64":
        data = _decode(source.data, cfg.max_file_bytes)
    elif source.type == "url":
        data = _download(source.url, cfg, budget)
    else:
        data = source.data
    if len(data) > cfg.max_file_bytes:
        raise DocumentError(f"File is larger than {cfg.max_file_bytes} bytes")
    with tempfile.TemporaryDirectory(prefix="rag-file-") as temporary:
        path = Path(temporary) / f"document.{kind}"
        path.write_bytes(data)
        yield path


def source_name(source: Any) -> str:
    """What answers show as the source. A link is left out: a signed one works like a password."""
    name = source.path if source.type == "path" else source.filename
    if name is None:
        name = urllib.parse.unquote(urllib.parse.urlsplit(source.url).path)
    return Path(name.replace("\\", "/")).name


def _inside(path: str, folder: Path | None) -> Path:
    if folder is None:
        return Path(path).resolve()
    root = folder.resolve()
    try:
        chosen = (root / path).resolve()  # follows links, so a link cannot lead out of the folder
    except (OSError, ValueError):
        raise AccessDenied("source.path is not a valid path") from None
    if not chosen.is_relative_to(root):
        raise AccessDenied("source.path must stay inside the documents folder of the server")
    return chosen


def _decode(text: str, limit: int) -> bytes:
    if text.startswith("data:"):
        text = text.partition(",")[2]
    if len(text) > limit * 1.4 + 100:  # base64 is a third longer, plus line breaks
        raise DocumentError(f"File is larger than {limit} bytes")
    try:
        return base64.b64decode("".join(text.split()), validate=True)
    except (binascii.Error, ValueError):
        raise DocumentError("source.data is not valid base64") from None


def _allowed(url: str, hosts: list[str]) -> None:
    try:
        parts = urllib.parse.urlsplit(url)
        fine = parts.scheme == "https" and parts.port in (None, 443) and not parts.username
    except ValueError:
        raise ConfigurationError("source.url is not a valid address") from None
    if not fine:
        raise ConfigurationError("source.url must be a plain https address")
    if (parts.hostname or "") not in {host.lower() for host in hosts}:
        raise AccessDenied(f"Files may not be downloaded from {parts.hostname}. Add it to RAG_DOWNLOAD_HOSTS")


def _download(url: str, cfg: Ingestion, budget: Any) -> bytes:
    """Only from the listed servers. Otherwise a caller could make this server read its own network."""

    class Redirects(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> Any:
            _allowed(newurl, cfg.download_hosts)
            return super().redirect_request(req, fp, code, msg, headers, newurl)

    _allowed(url, cfg.download_hosts)
    data = bytearray()
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "configurable-rag"})
        with urllib.request.build_opener(Redirects).open(
            request, timeout=min(30, budget.remaining())
        ) as reply:
            while block := reply.read(1 << 16):
                budget.remaining()
                data += block
                if len(data) > cfg.max_file_bytes:
                    raise DocumentError(f"File is larger than {cfg.max_file_bytes} bytes")
    except urllib.error.HTTPError as exc:
        raise DocumentError(f"The download failed with status {exc.code}") from None
    except (OSError, ValueError) as exc:
        raise IntegrationError("The download failed") from exc
    return bytes(data)
