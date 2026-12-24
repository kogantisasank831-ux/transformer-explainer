"""Simple readers for files that already contain text: no models, no large installs.

Headings become Markdown headings and tables become Markdown tables, so every splitting method works the same
on every file type.
"""

from __future__ import annotations

import csv
import io
import re
from pathlib import Path
from typing import Any, Iterable, Iterator

from .adapters.common import optional
from .errors import DocumentError
from .types import TextPart


def table(rows: Iterable[Iterable[Any]]) -> str:
    """A Markdown table. The first row is the header."""
    cells = [[re.sub(r"\s+", " ", str(c or "")).strip().replace("|", "\\|") for c in row] for row in rows]
    cells = [row for row in cells if any(row)]
    if not cells:
        return ""
    width = max(map(len, cells))
    lines = ["| " + " | ".join(row + [""] * (width - len(row))) + " |" for row in cells]
    return "\n".join([lines[0], "|" + " --- |" * width, *lines[1:]])


def records(rows: Iterable[Iterable[Any]]) -> str:
    """One paragraph for each row, with the column names, so a row still makes sense in a passage of its own."""
    lines = ([str("" if cell is None else cell).strip() for cell in row] for row in rows)
    filled = (line for line in lines if any(line))
    header = next(filled, [])
    names = [name or f"Column {number}" for number, name in enumerate(header, 1)]
    found = [
        "\n".join(
            f"{names[i] if i < len(names) else f'Column {i + 1}'}: {cell}"
            for i, cell in enumerate(row)
            if cell
        )
        for row in filled
    ]
    return "\n\n".join(found) or ", ".join(filter(None, header))


def decoded(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeError as exc:
        raise DocumentError("Text must be UTF-8") from exc


def read_text(path: Path) -> list[TextPart]:
    return [TextPart(decoded(path))]


def read_csv(path: Path) -> list[TextPart]:
    text = decoded(path)
    try:
        dialect: Any = csv.Sniffer().sniff(text[:10000], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    return [TextPart(records(csv.reader(io.StringIO(text, newline=""), dialect)), method="csv")]


def read_xlsx(path: Path) -> list[TextPart]:
    book = optional("openpyxl", "files").load_workbook(path, read_only=True, data_only=True)
    try:
        parts = []
        for sheet in book.worksheets:
            text = records(sheet.iter_rows(values_only=True))
            if text:
                parts.append(TextPart(f"# {sheet.title}\n\n{text}", section=sheet.title, method="openpyxl"))
        return parts
    finally:
        book.close()


def read_docx(path: Path) -> list[TextPart]:
    docx = optional("docx", "files")
    blocks = []
    for block in docx.Document(str(path)).iter_inner_content():
        if hasattr(block, "rows"):
            blocks.append(table([cell.text for cell in row.cells] for row in block.rows))
            continue
        text, style = block.text.strip(), (block.style.name or "") if block.style else ""
        level = re.fullmatch(r"Heading (\d)", style)
        if text and (level or style == "Title"):
            text = "#" * min(int(level[1]) if level else 1, 6) + " " + " ".join(text.split())
        elif text and style.startswith("List"):
            text = "- " + text
        blocks.append(text)
    return [TextPart("\n\n".join(filter(None, blocks)), method="python-docx")]


def read_pptx(path: Path) -> list[TextPart]:
    pptx = optional("pptx", "files")

    def texts(shapes: Any, title: Any) -> Iterator[str]:
        for shape in shapes:
            if hasattr(shape, "shapes"):
                yield from texts(shape.shapes, title)
            elif getattr(shape, "has_table", False):
                yield table([cell.text for cell in row.cells] for row in shape.table.rows)
            elif shape.has_text_frame and shape.text_frame.text.strip():
                text = shape.text_frame.text.strip()
                is_title = title is not None and shape.shape_id == title.shape_id
                yield "# " + " ".join(text.split()) if is_title else text

    parts = []
    for number, slide in enumerate(pptx.Presentation(str(path)).slides, 1):
        blocks = [text for text in texts(slide.shapes, slide.shapes.title) if text]
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame is not None:
            notes = slide.notes_slide.notes_text_frame.text.strip()
            blocks += [f"Notes: {notes}"] if notes else []
        if blocks:
            parts.append(TextPart("\n\n".join(blocks), page=number, method="python-pptx"))
    return parts


BLOCKS = "p div section article header footer main aside ul ol dl dt dd blockquote pre figure figcaption form"


def read_html(path: Path) -> list[TextPart]:
    soup = optional("bs4", "files").BeautifulSoup(path.read_bytes(), "lxml")
    for tag in soup(["script", "style", "noscript", "template", "head"]):
        tag.decompose()
    # Inner tables first, so that an outer table contains their text.
    for tag in reversed(soup("table")):
        rows = [[cell.get_text(" ") for cell in row(["td", "th"])] for row in tag("tr")]
        tag.replace_with(f"\n\n{table(rows)}\n\n")
    # Line breaks in the source mean nothing in HTML, except in <pre> and in the tables made above.
    for text in list(soup.find_all(string=True)):
        if not text.find_parent("pre") and not text.startswith("\n\n|"):
            text.replace_with(re.sub(r"\s+", " ", text))
    for tag in soup(re.compile(r"^h[1-6]$")):
        tag.replace_with(f"\n\n{'#' * int(tag.name[1])} {' '.join(tag.get_text(' ').split())}\n\n")
    for tag in soup("br"):
        tag.replace_with("\n")
    for tag in soup("li"):
        tag.insert(0, "\n- ")
    for tag in soup(BLOCKS.split()):
        tag.insert(0, "\n\n")
        tag.append("\n\n")
    text = re.sub(r"[ \t]*\n[ \t]*", "\n", soup.get_text())
    return [TextPart(re.sub(r"\n{3,}", "\n\n", text).strip(), method="html")]


READERS = {
    "txt": read_text,
    "md": read_text,
    "csv": read_csv,
    "xlsx": read_xlsx,
    "docx": read_docx,
    "pptx": read_pptx,
    "html": read_html,
}
