"""Documents from the call to the search result, with real files made here."""

from __future__ import annotations

import base64
import io
import json
import zipfile
from pathlib import Path
from typing import Any

import pytest

from configurable_rag import Config, Rag
from configurable_rag import ingestion as door
from configurable_rag.config import Chunking, Extraction, Ingestion, Splitting
from configurable_rag.errors import AccessDenied, ConfigurationError, DocumentError, IntegrationError
from configurable_rag.extraction import extract
from configurable_rag.models import Budget
from configurable_rag.splitting import chunk_parts
from configurable_rag.types import CallResult, TextPart

ALL_TYPES = ["txt", "md", "pdf", "docx", "pptx", "html", "csv", "xlsx", "png", "jpg"]
RATES = [["City", "Hotel limit"], ["Lisbon", "145 euros"], ["Oslo", "210 euros"]]


# Files


def picture(lines: list[str]) -> Any:
    from PIL import Image, ImageDraw, ImageFont

    image = Image.new("RGB", (1100, 120 + 90 * len(lines)), "white")
    for number, line in enumerate(lines):
        ImageDraw.Draw(image).text((60, 60 + 90 * number), line, "black", ImageFont.load_default(40))
    return image


def pdf(path: Path, scanned: str | None = None) -> Path:
    """Page 1 is text, page 2 has a table, and an optional page 3 is a picture of text."""
    canvas = pytest.importorskip("reportlab.pdfgen.canvas").Canvas(str(path))
    canvas.drawString(72, 760, "Travel policy: receipts are due within thirty days of the trip.")
    canvas.showPage()
    canvas.drawString(72, 760, "Hotel limits are listed for each city in the table below.")
    for row, cells in enumerate(RATES):
        for column, cell in enumerate(cells):
            canvas.rect(72 + 150 * column, 700 - 20 * row, 150, 20)
            canvas.drawString(76 + 150 * column, 706 - 20 * row, cell)
    canvas.drawString(72, 600, "Ask the travel desk for any other city before you book.")
    canvas.showPage()
    if scanned:
        from reportlab.lib.utils import ImageReader

        canvas.drawImage(ImageReader(picture([scanned])), 40, 500, 500, 95)
        canvas.showPage()
    canvas.save()
    return path


def docx(path: Path) -> Path:
    document = pytest.importorskip("docx").Document()
    document.add_heading("Travel policy", 1)
    document.add_paragraph("Receipts are due within thirty days.")
    document.add_heading("Hotels", 2)
    table = document.add_table(rows=0, cols=2)
    for row in RATES:
        for cell, text in zip(table.add_row().cells, row):
            cell.text = text
    document.add_paragraph("Ask the travel desk", style="List Bullet")
    document.save(str(path))
    return path


def pptx(path: Path) -> Path:
    slides = pytest.importorskip("pptx").Presentation()
    for title, body in (("Travel", "Receipts within thirty days"), ("Hotels", "Lisbon 145 euros")):
        slide = slides.slides.add_slide(slides.slide_layouts[1])
        slide.shapes.title.text, slide.placeholders[1].text = title, body
    slide.notes_slide.notes_text_frame.text = "Mention Oslo"
    slides.save(str(path))
    return path


def xlsx(path: Path) -> Path:
    book = pytest.importorskip("openpyxl").Workbook()
    book.active.title = "Rates"
    for row in RATES:
        book.active.append(row)
    book.save(path)
    return path


# Splitting


def split(text: str, **settings: Any) -> list[str]:
    return [part.text for part in chunk_parts([TextPart(text)], Chunking(**settings))]


def test_fixed_windows_repeat_exactly_the_overlap() -> None:
    text = "".join(chr(97 + number % 26) for number in range(100))
    found = split(text, strategy="fixed", size=40, overlap=10)
    assert found == [text[0:40], text[30:70], text[60:100]]


def test_sentences_and_paragraphs_stay_whole() -> None:
    text = "One is here. Two is here! Three is here? Four is here."
    assert split(text, strategy="sentence", size=26, overlap=0) == [
        "One is here. Two is here!",
        "Three is here?",
        "Four is here.",
    ]
    # The overlap repeats a whole sentence, never a part of one.
    assert split(text, strategy="sentence", size=30, overlap=15) == [
        "One is here. Two is here!",
        "Two is here! Three is here?",
        "Three is here? Four is here.",
    ]
    paragraphs = "First one.\nSame one.\n\nSecond one.\n\n\nThird one."
    assert split(paragraphs, strategy="paragraph", size=20, overlap=0) == [
        "First one.\nSame one.",
        "Second one.",
        "Third one.",
    ]
    assert len(split(paragraphs, strategy="paragraph", size=200, overlap=0)) == 1


@pytest.mark.parametrize("method", ["recursive", "fixed", "sentence", "paragraph", "heading", "page"])
@pytest.mark.parametrize("size,overlap", [(16, 0), (16, 15), (60, 20), (500, 100)])
def test_nothing_is_lost_and_nothing_is_too_long(method: str, size: int, overlap: int) -> None:
    words = [f"w{number}" for number in range(300)]
    ends = {3: ".", 7: "!\n", 11: "\n\n", 29: "\n\n# "}
    text = " ".join(w + next((e for n, e in ends.items() if i % n == n - 1), "") for i, w in enumerate(words))
    found = split(text, strategy=method, size=size, overlap=overlap)
    assert all(0 < len(piece) <= size for piece in found)
    if method != "fixed" or overlap >= 5:  # equal windows without overlap may cut a word in two
        seen = set(" ".join(found).replace(".", " ").replace("!", " ").split())
        assert set(words) <= seen


def test_separator_heading_page_and_whole() -> None:
    assert split("a one\n---\nb two\n---\n", strategy="separator", separator="---") == ["a one", "b two"]
    assert split("# A\nx\n## B\ny", strategy="heading") == ["# A\nx", "## B\ny"]
    assert Chunking(strategy="structure").strategy == "heading"  # the name before 0.7
    pages = [TextPart("first page", page=1), TextPart("second page", page=2)]
    assert [p.page for p in chunk_parts(pages, Chunking(strategy="page"))] == [1, 2]
    whole = chunk_parts(pages, Chunking(strategy="none", size=16, overlap=0))
    assert [p.text for p in whole] == ["first page\n\nsecond page"]


def test_one_call_changes_only_what_it_names() -> None:
    base = Chunking(size=1000, overlap=100)
    assert door.chunking_for(base, None) is base
    changed = door.chunking_for(base, Splitting(method="paragraph", size=200))
    assert (changed.strategy, changed.size, changed.overlap) == ("paragraph", 200, 50)
    assert door.chunking_for(base, Splitting(method="semantic")).overlap == 0
    for wrong, message in (
        (Splitting(size=100, overlap=100), "less than size"),
        (Splitting(method="separator"), "separator"),
        (Splitting(method="token"), "splitting.size is needed"),
        (Splitting(method="token", size=300), "tokenizer"),
    ):
        with pytest.raises(ConfigurationError, match=message):
            door.chunking_for(base, wrong)


# Extraction


def read(path: Path, wanted: str | None = None, gateway: Any = None, **settings: Any) -> list[TextPart]:
    config = Config.model_validate({"ingestion": {"file_types": ALL_TYPES, **settings}})
    return extract(
        path,
        config.ingestion,
        gateway=gateway,
        budget=Budget.for_ingestion(config),
        wanted=Extraction(method=wanted) if wanted else None,
    )


@pytest.mark.parametrize("method", ["pypdf", "pdfplumber", "pdfium"])
def test_pdf_libraries_keep_text_and_pages(method: str, tmp_path: Path) -> None:
    parts = read(pdf(tmp_path / "a.pdf"), pdf_method=method)
    assert [(part.page, part.method) for part in parts] == [(1, method), (2, method)]
    assert "within thirty days" in parts[0].text and "145 euros" in parts[1].text


def test_pdfplumber_writes_tables_in_reading_order(tmp_path: Path) -> None:
    text = read(pdf(tmp_path / "a.pdf"), "pdfplumber")[1].text
    assert "| City | Hotel limit |\n| --- | --- |\n| Lisbon | 145 euros |" in text
    assert text.index("listed for each city") < text.index("| City") < text.index("Ask the travel desk")
    assert text.count("Lisbon") == 1


@pytest.mark.parametrize("method", ["ocr", "tesseract"])
def test_ocr_reads_only_the_scanned_page(method: str, tmp_path: Path) -> None:
    pytest.importorskip("rapidocr" if method == "ocr" else "pytesseract")
    if method == "tesseract":
        import shutil

        if not shutil.which("tesseract"):
            pytest.skip("Tesseract is not installed")
    path = pdf(tmp_path / "a.pdf", scanned="Taxi rides need approval by your manager")
    with_check = {"enabled": True, "stages": ["pypdf", method], "on_low_quality": "keep"}
    parts = read(path, page_routing=with_check)
    assert [part.method for part in parts] == ["pypdf", "pypdf", method]
    assert "need approval by your manager" in parts[2].text
    picture(["Taxi rides need approval", "Ask first"]).save(tmp_path / "b.jpeg")
    found = read(tmp_path / "b.jpeg", image_method=method)[0]
    assert "need approval" in found.text and "Ask first" in found.text and found.method == method


class Reader:
    def __init__(self, fail: bool = False) -> None:
        self.asked: list[str] = []
        self.fail = fail

    def call(self, alias: str, messages: Any, budget: Any) -> CallResult:
        budget.consume(alias, "completion")
        text, image = messages[0]["content"]
        assert image["image_url"]["url"].startswith("data:image/png;base64,")
        self.asked.append(text["text"])
        if self.fail and len(self.asked) == 2:
            raise IntegrationError("model down")
        return CallResult(f"Invoice {len(self.asked)}, total 40 euros", alias)


VISION = {"vision_model": "vision", "per_call_methods": ["llm"]}


def test_ai_extraction_uses_the_prompt_and_is_not_stopped_by_the_question_limit(tmp_path: Path) -> None:
    gateway = Reader()
    config = Config.model_validate(
        {
            "models": {"vision": {"model": "openai/v"}},
            "limits": {"max_total_model_calls": 1},
            "ingestion": {"file_types": ALL_TYPES, **VISION},
        }
    )
    wanted = Extraction(method="llm", prompt="Only the invoice number and total")
    budget = Budget.for_ingestion(config)
    parts = extract(
        pdf(tmp_path / "a.pdf", "x"), config.ingestion, gateway=gateway, budget=budget, wanted=wanted
    )
    assert [part.text for part in parts] == [f"Invoice {n}, total 40 euros" for n in (1, 2, 3)]
    assert set(gateway.asked) == {"Only the invoice number and total"}
    picture(["x"]).save(tmp_path / "b.png")
    assert read(tmp_path / "b.png", "llm", gateway, **VISION)[0].method == "llm"


def test_a_page_that_fails_is_never_left_out_silently(tmp_path: Path) -> None:
    with pytest.raises(IntegrationError, match="model down"):
        read(pdf(tmp_path / "a.pdf"), "llm", Reader(fail=True), **VISION)


def test_office_and_web_files(tmp_path: Path) -> None:
    word = read(docx(tmp_path / "a.docx"))[0].text
    assert word.startswith("# Travel policy\n\nReceipts") and "## Hotels\n\n| City | Hotel limit |" in word
    assert "- Ask the travel desk" in word
    slides = read(pptx(tmp_path / "a.pptx"))
    assert [part.page for part in slides] == [1, 2]
    assert slides[1].text == "# Hotels\n\nLisbon 145 euros\n\nNotes: Mention Oslo"
    sheet = read(xlsx(tmp_path / "a.xlsx"))[0]
    assert sheet.section == "Rates" and "City: Oslo\nHotel limit: 210 euros" in sheet.text
    (tmp_path / "a.csv").write_text("City;Hotel limit\nLisbon;145 euros\nOslo;\n", encoding="utf-8-sig")
    assert read(tmp_path / "a.csv")[0].text == "City: Lisbon\nHotel limit: 145 euros\n\nCity: Oslo"
    (tmp_path / "a.htm").write_text(
        "<head><title>no</title></head><h1>Travel\n policy</h1><p>Receipts within\n<b>thirty</b> days.<br>Next"
        "</p><script>no()</script><ul><li>One<li>Two</ul><table><tr><th>City<th>Limit<tr><td>Oslo<td>210</table>"
    )
    page = read(tmp_path / "a.htm")[0].text
    assert page.startswith("# Travel policy\n\nReceipts within thirty days.\nNext")
    assert "- One" in page and "| City | Limit |\n| --- | --- |\n| Oslo | 210 |" in page and "no" not in page


def test_files_that_cannot_be_read_say_why(tmp_path: Path) -> None:
    from pypdf import PdfReader, PdfWriter

    good = pdf(tmp_path / "a.pdf")
    for name, password in (("open.pdf", ""), ("locked.pdf", "secret")):
        writer = PdfWriter(PdfReader(good))
        writer.encrypt(password, "owner")
        writer.write(tmp_path / name)
    assert "thirty" in read(tmp_path / "open.pdf")[0].text  # only printing is restricted
    (tmp_path / "wrong.pdf").write_bytes(b"not a pdf")
    (tmp_path / "wrong.docx").write_bytes(b"not a docx")
    with zipfile.ZipFile(tmp_path / "bomb.xlsx", "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("a", b"0" * 3_000_000)
    picture(["scan"]).save(tmp_path / "scan.pdf")
    for name, message in (
        ("locked.pdf", "password"),
        ("wrong.pdf", "cannot be read as pdf"),
        ("wrong.docx", "damaged"),
        ("bomb.xlsx", "unpacked"),
        ("scan.pdf", "a scan needs the method ocr"),
        ("missing.pdf", "not found"),
    ):
        with pytest.raises(DocumentError, match=message):
            read(tmp_path / name, max_file_bytes=200_000)


def test_a_call_cannot_start_an_expensive_method_by_itself(tmp_path: Path) -> None:
    path = pdf(tmp_path / "a.pdf")
    with pytest.raises(ConfigurationError, match="RAG_PER_CALL_METHODS"):
        read(path, "llm")
    with pytest.raises(ConfigurationError, match="cannot read csv files"):
        (tmp_path / "a.csv").write_text("a,b")
        read(tmp_path / "a.csv", "ocr")
    with pytest.raises(ValueError, match="pdf_method"):
        Ingestion.model_validate({"pdf_mode": "native"})


# Sending


@pytest.fixture
def rag(tmp_path: Path) -> Any:
    config = {
        "storage": {"enabled": True, "path": "corpus.db"},
        "ingestion": {"enabled": True, "file_types": ALL_TYPES, "download_hosts": ["files.example.com"]},
        "retrieval": {"enabled": True},
    }
    with Rag(Config.model_validate(config), tmp_path) as made:
        made.initialize()
        yield made


def send(rag: Rag, source: dict[str, Any], **more: Any) -> dict[str, Any]:
    return rag.ingest_document({"source": source, **more})


def test_every_way_to_send_gives_the_same_document(rag: Rag, tmp_path: Path, monkeypatch: Any) -> None:
    data = docx(tmp_path / "policy.docx").read_bytes()
    encoded = base64.b64encode(data).decode()

    class Reply(io.BytesIO):
        pass

    class Opener:
        def open(self, request: Any, timeout: float) -> Reply:
            assert request.full_url == "https://files.example.com/x/policy.docx?signature=s3cret"
            return Reply(data)

    monkeypatch.setattr(door.urllib.request, "build_opener", lambda *handlers: Opener())
    link = "https://files.example.com/x/policy.docx?signature=s3cret"
    results = [
        rag.ingest(tmp_path / "policy.docx"),
        send(rag, {"type": "path", "path": str(tmp_path / "policy.docx")}),
        send(rag, {"type": "base64", "filename": "policy.docx", "data": encoded}),
        send(rag, {"type": "base64", "filename": "C:\\x\\policy.docx", "data": f"data:x;base64,{encoded}\n"}),
        send(rag, {"type": "url", "url": link}),
        send(rag, {"type": "bytes", "filename": "policy.docx", "data": data}),
    ]
    assert all(result["source_key"] == "policy.docx" for result in results)
    assert len({result["version"] for result in results}) == 1
    hits = rag.retrieve("hotels lisbon")
    assert hits and {hit.chunk.source for hit in hits} == {"policy.docx"}
    log = rag.audit(all_scopes=True)
    assert {row["detail"]["sent_as"] for row in log if row["operation"] == "ingest"} == {
        "path",
        "base64",
        "url",
        "bytes",
    }
    assert "s3cret" not in json.dumps(log, default=str)


def test_splitting_is_chosen_for_each_document(rag: Rag) -> None:
    text = "# Travel\nReceipts within thirty days.\n\nHotels need approval.\n\n# Leave\nTwenty days."
    counts = {}
    for method in ("none", "heading", "paragraph"):
        result = send(
            rag,
            {"type": "text", "text": text},
            document_id=method,
            splitting={"method": method, "size": 40, "overlap": 0},
        )
        counts[method] = result["chunks"]
        assert result["splitting"] == method and result["extraction"] == ["text"]
    assert counts == {"none": 1, "heading": 3, "paragraph": 3}
    with pytest.raises(ConfigurationError, match="RAG_EMBEDDING_ENABLED"):
        send(rag, {"type": "text", "text": text}, document_id="x", splitting={"method": "semantic"})


@pytest.mark.parametrize(
    "request_,error,message",
    [
        ({"source": {"path": "a.txt"}}, ConfigurationError, "type"),
        ({"source": {"type": "ftp", "path": "a.txt"}}, ConfigurationError, "type"),
        ({"source": {"type": "base64", "data": "YQ=="}}, ConfigurationError, "filename"),
        ({"source": {"type": "base64", "filename": "a", "data": "YQ=="}}, ConfigurationError, "ending"),
        ({"source": {"type": "base64", "filename": "a.exe", "data": "YQ=="}}, ConfigurationError, "exe"),
        ({"source": {"type": "base64", "filename": "a.txt", "data": "Sorry?"}}, DocumentError, "base64"),
        ({"source": {"type": "url", "url": "http://files.example.com/a.txt"}}, ConfigurationError, "https"),
        ({"source": {"type": "url", "url": "https://169.254.169.254/a.txt"}}, AccessDenied, "DOWNLOAD_HOSTS"),
        (
            {"source": {"type": "url", "url": "https://files.example.com@evil.example/a.txt"}},
            ConfigurationError,
            "plain",
        ),
        ({"source": {"type": "url", "url": "https://files.example.com/"}}, ConfigurationError, "filename"),
        ({"source": {"type": "text", "text": "x"}}, ConfigurationError, "document_id"),
    ],
)
def test_requests_that_are_refused(rag: Rag, request_: Any, error: Any, message: str) -> None:
    with pytest.raises(error, match=message):
        rag.ingest_document(request_)


def test_redirects_stay_on_the_listed_servers() -> None:
    with pytest.raises(AccessDenied):
        door._allowed("https://internal/a.txt", ["files.example.com"])
    door._allowed("https://FILES.example.com/a.txt", ["Files.Example.com"])


# HTTP


@pytest.fixture
def client(tmp_path: Path, monkeypatch: Any) -> Any:
    testclient = pytest.importorskip("fastapi.testclient")
    from configurable_rag.api import create_app

    monkeypatch.setenv("KEY", "k")
    (tmp_path / "documents").mkdir()
    (tmp_path / "secret.txt").write_text("outside")
    (tmp_path / "documents/link.txt").symlink_to(tmp_path / "secret.txt")
    (tmp_path / "documents/in.txt").write_text("Parking is free for guests.")
    (tmp_path / "rag.yaml").write_text(
        json.dumps(
            {
                "config_version": 1,
                "storage": {"enabled": True, "path": "corpus.db"},
                "ingestion": {"enabled": True, "file_types": ALL_TYPES, "max_file_bytes": 200_000},
                "retrieval": {"enabled": True},
                "api": {"enabled": True, "api_key_env": "KEY", "documents": {"enabled": True}},
            }
        )
    )
    with Rag.from_yaml(tmp_path / "rag.yaml") as rag:
        rag.initialize()
    with testclient.TestClient(create_app(tmp_path / "rag.yaml")) as made:
        made.headers["Authorization"] = "Bearer k"
        yield made


def test_api_takes_files_in_every_way(client: Any, tmp_path: Path) -> None:
    encoded = base64.b64encode(pdf(tmp_path / "a.pdf").read_bytes()).decode()
    sent = {
        "source": {"type": "base64", "filename": "travel.pdf", "data": encoded},
        "document_id": "guides/travel",
        "extraction": {"method": "pdfplumber"},
        "splitting": {"method": "page"},
    }
    reply = client.post("/documents", json=sent)
    assert reply.status_code == 200, reply.text
    assert reply.json()["chunks"] == 2 and reply.json()["extraction"] == ["pdfplumber"]
    assert client.post("/documents", json={"source": {"type": "path", "path": "in.txt"}}).status_code == 200
    reply = client.post(
        "/documents/upload",
        files={"file": ("rates.xlsx", xlsx(tmp_path / "r.xlsx").read_bytes())},
        data={
            "options": json.dumps({"document_id": "rates", "splitting": {"method": "paragraph", "size": 60}})
        },
    )
    assert reply.status_code == 200 and reply.json()["source_key"] == "rates", reply.text
    for question, source in (("thirty days", "travel.pdf"), ("parking", "in.txt"), ("oslo", "rates.xlsx")):
        found = client.post("/retrieve", json={"question": question}).json()
        assert source in {hit["chunk"]["source"] for hit in found}, question
    assert client.delete("/documents/guides/travel").json() == {"deleted": True}
    assert client.post("/retrieve", json={"question": "thirty"}).json() == []


def test_api_refuses_what_it_should(client: Any, tmp_path: Path) -> None:
    def status(source: Any, **more: Any) -> int:
        return client.post("/documents", json={"source": source, **more}).status_code

    for path in ("../secret.txt", "link.txt", str(tmp_path / "secret.txt")):
        assert status({"type": "path", "path": path}) == 403, path
    assert status({"type": "path", "path": "nothing.txt"}) == 422
    assert status({"path": "in.txt"}) == 422  # it must say how the file is sent
    assert status({"type": "base64", "filename": "a.pdf", "data": "YQ=="}) == 422
    assert status({"type": "text", "text": "a"}, document_id="a", splitting={"method": "magic"}) == 422
    reply = client.post("/documents", json={"source": {"type": "base64", "data": "SECRETFILE"}})
    assert reply.status_code == 422 and "SECRETFILE" not in reply.text
    assert client.post("/documents/upload", data={"file": "text"}).status_code == 422
    assert (
        client.post("/documents/upload", files={"file": ("a.txt", b"a")}, data={"options": "{"}).status_code
        == 422
    )


def test_api_does_not_read_large_or_unauthorized_bodies(client: Any) -> None:
    big = b"x" * 2_000_000
    assert client.post("/documents", content=big).status_code == 413
    assert client.post("/documents", content=iter([big[:900_000]] * 3)).status_code == 413
    assert client.post("/documents", content=big, headers={"Authorization": "Bearer no"}).status_code == 401


def test_api_without_the_switch_has_no_document_routes(client: Any, tmp_path: Path) -> None:
    from fastapi.testclient import TestClient

    from configurable_rag.api import create_app

    text = (tmp_path / "rag.yaml").read_text().replace(', "documents": {"enabled": true}', "")
    (tmp_path / "rag.yaml").write_text(text)
    with TestClient(create_app(tmp_path / "rag.yaml")) as other:
        assert other.post("/documents", json={}, headers={"Authorization": "Bearer k"}).status_code == 404


# How much text a PDF page needs


def test_tokens_are_counted_about_as_a_model_does() -> None:
    from configurable_rag.extraction import estimate_tokens

    assert estimate_tokens("") == estimate_tokens(" \n") == 0
    assert 8 <= estimate_tokens("Receipts must be sent within thirty days.") <= 11
    assert estimate_tokens("領収書は三十日以内") == 9


def stamped(path: Path) -> Path:
    """A scan on which the scanner program printed a stamp as real text."""
    from reportlab.pdfgen import canvas

    sheet = canvas.Canvas(str(path))
    sheet.drawString(60, 800, "Company confidential, scanned on 24 December 2026, page 1")
    sheet.save()
    return path


def test_the_user_decides_how_much_text_a_page_needs(tmp_path: Path) -> None:
    path = stamped(tmp_path / "a.pdf")
    check = {"enabled": True, "stages": ["pypdf", "llm"], "on_low_quality": "keep"}

    class Page(Reader):
        def call(self, alias: str, messages: Any, budget: Any) -> CallResult:
            self.asked.append(alias)
            return CallResult("The whole scanned page, with every line of the contract. " * 5, alias)

    def method(**settings: Any) -> str:
        return read(path, None, Page(), page_routing=check, **VISION, **settings)[0].method

    assert method() == "pypdf"  # the older limit of 40 characters takes the stamp for the page
    assert method(min_page_tokens=25) == "llm"
    assert method(min_page_tokens=5) == "pypdf"
    # The choice of the user also wins over the older limits.
    strict = {**check, "min_chars": 500}
    assert read(path, None, Page(), page_routing=strict, min_page_tokens=5, **VISION)[0].method == "pypdf"
    fallback = {"pdf_fallback": "llm", **VISION}
    assert read(path, None, Page(), min_page_tokens=25, **fallback)[0].method == "llm"


def test_a_short_page_keeps_its_better_reading(tmp_path: Path) -> None:
    path = stamped(tmp_path / "a.pdf")
    check = {"enabled": True, "stages": ["pypdf", "llm"], "on_low_quality": "keep"}

    class Worse(Reader):
        def call(self, alias: str, messages: Any, budget: Any) -> CallResult:
            return CallResult("Company", alias)

    [part] = read(path, None, Worse(), page_routing=check, min_page_tokens=25, **VISION)
    assert part.method == "pypdf" and "confidential" in part.text

    class Down(Reader):
        def call(self, alias: str, messages: Any, budget: Any) -> CallResult:
            raise IntegrationError("model down")

    with pytest.raises(IntegrationError, match="model down"):  # not only the stamp without a word
        read(path, None, Down(), page_routing=check, min_page_tokens=25, **VISION)
