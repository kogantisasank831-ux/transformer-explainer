# Adding documents

You need this page only for document search. With SQL alone or a few files, leave `RAG_SEARCH_ENABLED` off; see
[SOURCES.md](SOURCES.md).

Every document goes through the same steps: receive the file, read its text, check it with the guardrails, split it
into passages, save the passages. You choose how to **send**, **read** and **split**: in `config/ingestion.yaml` or the setup page for
all documents, or in a single call for one document.

## Sending

Each call says in `source.type` how it sends the file. Nothing is guessed.

| `source.type` | Fields | Use it when |
|---|---|---|
| `path` | `path` | The file is on the computer that runs the package |
| `base64` | `filename`, `data` | The file travels inside a JSON request |
| `url` | `url`, `filename` if the link does not end in one | The file is behind a link, such as a signed link from S3, Azure or Google Cloud |
| `text` | `text` (and `document_id`) | You already have the text |

The HTTP API also takes a form upload, and Python takes `bytes` with `filename` and `data`.

### Python

```python
from configurable_rag import Rag

with Rag.from_yaml(".") as rag:          # the folder with .env
    rag.ingest("handbook.pdf")           # short form for a path

    rag.ingest_document({
        "source": {"type": "base64", "filename": "handbook.pdf", "data": encoded},
        "document_id": "handbook",
        "extraction": {"method": "pdfplumber"},
        "splitting": {"method": "paragraph", "size": 1000, "overlap": 200},
    })
```

When a path comes from someone else, pass `folder=Path("documents")`: only files inside that folder can be read then.

### HTTP API

Switch on `RAG_API_ENABLED` and `RAG_API_DOCUMENTS_ENABLED`.

```bash
curl http://127.0.0.1:8000/documents \
  -H "Authorization: Bearer $RAG_API_KEY" -H "Content-Type: application/json" \
  -d '{"source": {"type": "path", "path": "handbook.pdf"}, "splitting": {"method": "heading"}}'

curl http://127.0.0.1:8000/documents/upload \
  -H "Authorization: Bearer $RAG_API_KEY" \
  -F file=@handbook.pdf \
  -F 'options={"document_id": "handbook", "extraction": {"method": "ocr"}}'

curl -X DELETE http://127.0.0.1:8000/documents/handbook -H "Authorization: Bearer $RAG_API_KEY"
```

The reply gives the document id, the version, the number of passages, and the methods that were used. A request waits
until the document is saved, so allow a long timeout for scans. Status 422 means that the request or the file is
wrong, 403 that a path or server is not allowed, 413 that the file is too large.

- A `path` must be inside `RAG_API_DOCUMENTS_FOLDER` (default `documents`) on the server.
- A `url` must be https and its server must be listed in `RAG_DOWNLOAD_HOSTS`. The list is empty at first. Without it,
  a caller could make your server read addresses inside your network.
- Files may have up to 20 MB, `max_file_bytes` under `ingestion` in `rag.yaml`. The API keeps a whole upload in memory.
- Every caller has the same key and `RAG_API_SCOPE`. With lists of people, questions also need the header `X-RAG-User`;
  see [ACCESS.md](ACCESS.md).

### Command line

```bash
rag ingest handbook.pdf --split paragraph --split-size 1000 --split-overlap 200 --extract pdfplumber
rag ingest --url "https://files.example.com/handbook.pdf"
```

Each line of a manifest for `rag ingest-manifest` can have `splitting` and `extraction` too.

## Reading

`RAG_FILE_TYPES` lists the types to accept. `extraction.method` in a call replaces the setting for that file.

| Files | Setting | Methods |
|---|---|---|
| pdf | `RAG_PDF_METHOD` | `pypdf`, `pdfplumber`, `pdfium`, `docling`, `ocr`, `tesseract`, `vlm`, `llm` |
| png, jpg | `RAG_IMAGE_METHOD` | `ocr`, `tesseract`, `vlm`, `llm` |
| docx, pptx, xlsx, html, csv | `RAG_OFFICE_METHOD` | `simple`, `docling` |
| txt, md | | always read as they are, in UTF-8 |

| Method | What it does | Needs |
|---|---|---|
| `pypdf` | Text that is in the PDF. The default | |
| `pdfplumber` | The same, and keeps tables as tables. Slower | |
| `pdfium` | The same as pypdf, and the fastest | |
| `simple` | python-docx, python-pptx, openpyxl, BeautifulSoup. Keeps headings and tables. A row of a sheet or CSV becomes a paragraph with its column names | |
| `ocr` | Reads scans and pictures with RapidOCR, on your computer. Its models are part of the installation | About 300 MB |
| `tesseract` | Another OCR program, with more than 100 languages | Tesseract installed, `RAG_TESSERACT_LANGUAGES` |
| `docling` | Understands page layout and complex tables | A large installation; downloads models from Hugging Face |
| `vlm` | A small vision model on your computer, through Docling | The same, and preferably a graphics card |
| `llm` | Your AI model looks at each page or picture and writes what the prompt asks for | `RAG_VISION_MODEL` that accepts pictures; one paid call for each page |

`RAG_EXTRACTION_PROMPT`, or `extraction.prompt` in a call, tells `llm` and `vlm` what to write. The default copies the
page. Another prompt can take out facts, for example: "Return only the invoice number, date and total."

**Mixed PDFs.** With `RAG_PDF_PAGE_CHECK_ENABLED`, each page is read with `RAG_PDF_METHOD` first, and pages without usable
text again with `RAG_PDF_PAGE_CHECK_METHOD`, such as `ocr`. Text pages then stay fast and free.

You decide how much text is enough with `RAG_PDF_PAGE_MIN_TOKENS`. We recommend 25 tokens, which is about 100 letters:

| Value | Effect |
|---|---|
| 5 to 10 | Only almost empty pages go to OCR. A scan with a stamp or page number on it can be missed |
| **25** | The default. Also catches scans with a header, stamp or page number |
| 50 to 100 | For long stamps or headers. More short pages are read twice, which takes time, and money with `llm` |

A page is also read again when most of its characters are not letters or digits. A page that is really short, such as a
title page, keeps the better of its two readings. The count is an estimate that works for every model: one token for four
English letters, and one for each character of other scripts. The `trace` of the result shows the count of every page.

**What a call may ask for.** The four small methods are always allowed. The others cost money, time or disk space, so
a call can use them only if a setting already does, or if `RAG_PER_CALL_METHODS` lists them. That setting also makes
`start.py` install them.

## Who may see a document

With `RAG_ACCESS_ENABLED`, each call lists the people in `metadata`, and can add a record number such as an RFQ id. See
[ACCESS.md](ACCESS.md).

## Splitting

| `RAG_SPLIT_METHOD` | Result | Good for |
|---|---|---|
| `recursive` | Breaks at a paragraph, line, sentence or word near the size. The default | Most text |
| `fixed` | Windows of equal length that overlap | Text without structure |
| `sentence` | Whole sentences, together up to the size | Questions about details |
| `paragraph` | Whole paragraphs, together up to the size | Letters, policies, tables read row by row |
| `heading` | Each section by itself; long ones are split again | Manuals, Word, HTML, Markdown |
| `page` | Each page or slide by itself; long ones are split again | Slides, forms |
| `separator` | At your own mark, `RAG_SPLIT_SEPARATOR` | Exports with a fixed mark |
| `token` | Windows counted in tokens; needs `RAG_SPLIT_TOKENIZER` | Models with a strict token limit |
| `semantic` | Where the meaning changes; needs embeddings | Long text without headings |
| `none` | The whole document in one passage | Short documents |

`RAG_SPLIT_SIZE` (1200) is the longest passage and `RAG_SPLIT_OVERLAP` (120) is how much the next one repeats, both in
characters; for `token` in tokens. `sentence` and `paragraph` repeat only whole ones that fit in the overlap, so raise it
for long paragraphs. `semantic` and `none` have no overlap.

In a call, `splitting` takes `method`, `size`, `overlap` and `separator`. What you leave out comes from the settings; an
overlap that does not suit a smaller size is reduced.

`heading` needs headings in the text. Word, HTML, Markdown, PowerPoint, `docling` and `llm` have them. `pypdf`,
`pdfplumber`, `pdfium` and OCR return plain text, so a PDF read with them is split by size instead.

Passages never cross a page, except with `none`. Changing a setting affects documents that are added from then on; add
a document again under the same id to replace its passages.

## Limits

A PDF may have 200 pages and one document may take 15 minutes (`max_pages` under `ingestion` and
`ingestion_deadline_seconds` under `limits` in `rag.yaml`). Pages are read one after another, so a long scan with `llm`
can reach that time. If reading fails, nothing is saved and the earlier version stays.
