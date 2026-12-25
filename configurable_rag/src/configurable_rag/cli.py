from __future__ import annotations

import argparse
import json
import logging
import os
from dataclasses import asdict
from pathlib import Path
from typing import Any, get_args

import yaml

from .adapters import index_name
from .check import check as check_connections
from .check import extras
from .config import (
    Condition,
    Config,
    Group,
    OfficeMethod,
    PdfMethod,
    SplitMethod,
    load_config,
    locate,
)
from .errors import ConfigurationError, RagError
from .pipeline import Rag, ToolCall
from .settings import BY_NAME, SOURCES, load_env_file, render_env, render_files
from .setup_page import render_page


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        value: dict[str, Any] = {
            "level": record.levelname,
            "logger": record.name,
            "event": record.getMessage(),
        }
        for key in (
            "document_id",
            "chunk_count",
            "model_calls",
            "model_alias",
            "alias",
            "tool",
            "operation",
            "error_type",
            "status_code",
        ):
            if hasattr(record, key):
                value[key] = getattr(record, key)
        return json.dumps(value)


def json_file(path: str | None) -> dict[str, Any]:
    if path is None:
        return {}
    value = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("JSON file must contain an object")
    return value


def write_config(target: Path, base: Path) -> None:
    """Write config/ with the values that .env has now, so that an older .env can be split up."""
    found = load_env_file(base)
    target.mkdir(parents=True, exist_ok=True)
    for name, text in render_files({key: value for key, value in found.items() if value}).items():
        path = target / Path(name).name
        print(f"{'Kept' if path.exists() else 'Wrote'} {path}")
        if not path.exists():
            path.write_text(text, encoding="utf-8")
    moved = [name for name in found if name in BY_NAME and BY_NAME[name].kind != "secret"]
    if moved:
        print(f"Now delete these lines from .env, because it wins over the files: {', '.join(moved)}")


def readable_tables(base: Path, database: str | None) -> str:
    from .live import LiveTools

    load_env_file(base)
    sources = {
        name: {"dialect": dialect, "connection_env": f"{prefix}_URL"}
        for name, (prefix, dialect) in SOURCES.items()
        if os.environ.get(f"{prefix}_URL") and database in (None, name)
    }
    if not sources:
        raise ConfigurationError(
            "Fill in RAG_MARIADB_URL, RAG_MYSQL_URL or RAG_BUSINESS_POSTGRES_URL in .env"
        )
    live = LiveTools(Config.model_validate({"live_data": {"sources": sources}}), base)
    try:
        found = {"tables": {name: live.readable_tables(name) for name in sources}}
    finally:
        live.close()
    head = "# Copy into config/queries.yaml. Keep only what the AI may read, and say what it means.\n"
    return head + yaml.safe_dump(found, sort_keys=False, allow_unicode=True, width=1000)


def main() -> None:
    parser = argparse.ArgumentParser(description="Configurable RAG: only what you switch on runs")
    parser.add_argument(
        "--config", help="Folder with .env and config, or a rag.yaml file. Default: this folder"
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("validate")
    sub.add_parser("schema")
    sub.add_parser("env", help="Print a .env file with every secret")
    folder = sub.add_parser("config", help="Write the files of the folder config, with every setting")
    folder.add_argument("--output", default="config", help="Folder to create. Existing files are kept")
    setup = sub.add_parser("setup", help="Write the setup page, which creates the settings in the browser")
    setup.add_argument("--output", default="setup.html")
    sub.add_parser("extras", help="Print the pip extras that the settings need")
    check = sub.add_parser("check", help="Test every connection")
    check.add_argument(
        "--skip-models", action="store_true", help="Do not call AI models, which can cost money"
    )
    sub.add_parser("init")
    sub.add_parser("serve")
    chat = sub.add_parser("chat", help="A chat page for this computer, to try things out")
    chat.add_argument("--user", help="Ask as this person. The page cannot change it")
    chat.add_argument("--scope")
    chat.add_argument("--port", type=int)
    chat.add_argument("--no-browser", action="store_true", help="Only print the address")
    ingest = sub.add_parser("ingest", help="Add a document")
    sent = ingest.add_mutually_exclusive_group(required=True)
    sent.add_argument("path", nargs="?", help="A file on this computer")
    sent.add_argument("--url", help="A link to download from a server in RAG_DOWNLOAD_HOSTS")
    ingest.add_argument("--filename", help="With --url: the name, when the link does not end in one")
    ingest.add_argument("--split", choices=get_args(SplitMethod), help="How to split. Default: the settings")
    ingest.add_argument("--split-size", type=int)
    ingest.add_argument("--split-overlap", type=int)
    ingest.add_argument("--split-separator")
    methods = sorted({*get_args(PdfMethod), *get_args(OfficeMethod)})
    ingest.add_argument("--extract", choices=methods, help="How to read. Default: the settings")
    ingest.add_argument("--extract-prompt", help="What the model should do, for llm and vlm")
    ingest.add_argument("--metadata")
    ingest.add_argument("--scope")
    ingest.add_argument("--document-id")
    convert = sub.add_parser("convert", help="Turn files into Markdown for the context folder")
    convert.add_argument("paths", nargs="*", help="Default: every file in the context folder")
    convert.add_argument("--replace", action="store_true", help="Write again what exists, losing corrections")
    manifest = sub.add_parser("ingest-manifest")
    manifest.add_argument("path")
    manifest.add_argument("--scope")
    sync = sub.add_parser("sync-db")
    sync.add_argument("job")
    sync.add_argument("--parameters")
    sync.add_argument("--scope")
    evaluate = sub.add_parser("evaluate")
    evaluate.add_argument("dataset")
    evaluate.add_argument("--scope")
    metrics = sub.add_parser("metrics")
    metrics.add_argument("--scope")
    feedback = sub.add_parser("feedback")
    feedback.add_argument("input", help="JSON feedback file")
    feedback.add_argument("--scope")
    approve = sub.add_parser("approve-feedback")
    approve.add_argument("feedback_id")
    approve.add_argument("--scope")
    export = sub.add_parser("export-feedback")
    export.add_argument("output")
    export.add_argument("--scope")
    audit = sub.add_parser("audit", help="Recorded requests, newest first")
    audit.add_argument("--scope")
    audit.add_argument("--all-scopes", action="store_true", help="Operators only: ignore tenant and user")
    audit.add_argument("--request-id")
    audit.add_argument("--limit", type=int, default=50)
    history = sub.add_parser("history", help="Questions and answers of one chat")
    history.add_argument("session_id")
    history.add_argument("--scope")
    session = sub.add_parser("delete-session")
    session.add_argument("session_id")
    session.add_argument("--scope")
    delete = sub.add_parser("delete")
    delete.add_argument("document_id")
    delete.add_argument("--scope")
    guard = sub.add_parser("guard", help="Try the guardrails on a text")
    guard.add_argument("text")
    guard.add_argument("--as", dest="where", choices=("question", "documents", "answer"), default="question")
    tables = sub.add_parser(
        "tables", help="Print every table of the business databases, for config/queries.yaml"
    )
    tables.add_argument("database", nargs="?", choices=tuple(SOURCES))
    written = sub.add_parser("sql", help="Try the SQL that the AI writes for a question")
    written.add_argument("question")
    written.add_argument("--database")
    written.add_argument("--scope")
    routed = sub.add_parser("route", help="Try which question route the AI picks for a question")
    routed.add_argument("question")
    routed.add_argument("--user", help="Who is asking, when documents have lists of people")
    routed.add_argument("--scope")
    for name in ("retrieve", "ask"):
        command = sub.add_parser(name)
        command.add_argument("question")
        command.add_argument("--filters")
        command.add_argument("--user", help="Who is asking, when documents have lists of people")
        command.add_argument("--scope")
        if name == "ask":
            command.add_argument("--session-id")
            command.add_argument("--request-id", help="Your own id, to resume the question after a crash")
            command.add_argument("--tools", help="JSON file: {tools:[{name,parameters}]}")
    resume = sub.add_parser("resume", help="Continue a stopped or failed question")
    resume.add_argument("request_id")
    resume.add_argument("--scope")
    resume.add_argument("--user", help="Who is asking, when documents have lists of people")
    tool = sub.add_parser("tool")
    tool.add_argument("name")
    tool.add_argument("--parameters")
    tool.add_argument("--scope")
    args = parser.parse_args()
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logging.getLogger("configurable_rag").addHandler(handler)
    logging.getLogger("configurable_rag").setLevel(logging.INFO)
    try:
        if args.command == "schema":
            print(json.dumps(Config.model_json_schema(), indent=2))
            return
        if args.command == "env":
            print(render_env(), end="")
            return
        if args.command == "config":
            write_config(Path(args.output), locate(args.config)[0])
            return
        if args.command == "tables":  # before the settings are complete, because they need this list
            print(readable_tables(locate(args.config)[0], args.database), end="")
            return
        if args.command == "setup":
            Path(args.output).write_text(render_page(), encoding="utf-8")
            print(f"Open {args.output} in a browser")
            return
        cfg, base = load_config(args.config), locate(args.config)[0]
        if args.command == "extras":
            print(",".join(extras(cfg)))
            return
        if args.command == "check":
            logging.getLogger("configurable_rag").setLevel(logging.CRITICAL)  # the list says it better
            results = check_connections(cfg, base, models=not args.skip_models)
            for row in results:
                print(f"{'OK  ' if row['ok'] else 'FAIL'} {row['part']}: {row['message']}")
            failed = sum(not row["ok"] for row in results)
            print(f"{failed} of {len(results)} checks failed." if failed else "Ready. Next: rag init")
            parser.exit(1 if failed else 0)
        if args.command == "validate":
            # Validates structure only, deliberately no model calls or DB connections.
            print(
                json.dumps(
                    {
                        "valid": True,
                        "index_name": index_name(cfg) if cfg.storage.enabled else None,
                        "enabled": [
                            key
                            for key, value in cfg.model_dump().items()
                            if isinstance(value, dict) and value.get("enabled") is True
                        ],
                    }
                )
            )
            return
        if args.command == "serve":
            from .adapters.common import optional
            from .api import create_app

            optional("uvicorn", "api").run(create_app(args.config), host=cfg.api.host, port=cfg.api.port)
            return
        if args.command == "chat":
            from .chat_page import serve

            chosen = {**json_file(args.scope), **({cfg.access.user: args.user} if args.user else {})}
            serve(cfg, base, chosen, port=args.port, browser=not args.no_browser)
            return
        with Rag(cfg, base) as rag:
            scope = json_file(getattr(args, "scope", None))
            if getattr(args, "user", None):
                scope = {**scope, cfg.access.user: args.user}
            if args.command == "init":
                rag.initialize()
                output: Any = {
                    "initialized": True,
                    "index_name": index_name(cfg) if cfg.storage.enabled else None,
                }
            elif args.command == "ingest":
                if args.url:
                    source = {"type": "url", "url": args.url, "filename": args.filename}
                else:
                    source = {"type": "path", "path": args.path}
                request = {
                    "source": source,
                    "document_id": args.document_id,
                    "metadata": json_file(args.metadata),
                    "splitting": {
                        "method": args.split,
                        "size": args.split_size,
                        "overlap": args.split_overlap,
                        "separator": args.split_separator,
                    },
                    "extraction": {"method": args.extract, "prompt": args.extract_prompt},
                }
                output = rag.ingest_document(request, scope=scope)
            elif args.command == "convert":
                output = rag.convert_files(args.paths, replace=args.replace)
            elif args.command == "ingest-manifest":
                output = rag.ingest_manifest(args.path, scope=scope)
            elif args.command == "sync-db":
                output = rag.sync_database(args.job, parameters=json_file(args.parameters), scope=scope)
            elif args.command == "evaluate":
                output = rag.evaluate(args.dataset, scope=scope)
            elif args.command == "metrics":
                output = rag.metrics(scope=scope)
            elif args.command == "audit":
                output = rag.audit(
                    scope=scope, all_scopes=args.all_scopes, request_id=args.request_id, limit=args.limit
                )
            elif args.command == "history":
                output = {"turns": rag.history(args.session_id, scope=scope)}
            elif args.command == "feedback":
                output = {"feedback_id": rag.submit_feedback(json_file(args.input), scope=scope)}
            elif args.command == "approve-feedback":
                rag.approve_feedback(args.feedback_id, scope=scope)
                output = {"approved": True}
            elif args.command == "export-feedback":
                output = {"cases": rag.export_feedback(args.output, scope=scope)}
            elif args.command == "guard":
                output = rag.try_guardrails(args.text, args.where)
            elif args.command == "sql":
                output = rag.try_sql(args.question, args.database, scope=scope)
            elif args.command == "route":
                output = rag.try_route(args.question, scope=scope)
            elif args.command == "resume":
                output = asdict(rag.resume(args.request_id, scope=scope))
            elif args.command == "delete-session":
                rag.delete_session(args.session_id, scope=scope)
                output = {"deleted": True}
            elif args.command == "delete":
                rag.delete(args.document_id, scope=scope)
                output = {"deleted": True}
            elif args.command == "tool":
                output = rag.query_tool(args.name, json_file(args.parameters), scope=scope)
            else:
                raw = json_file(args.filters) if args.filters else None
                filters = (
                    (Group.model_validate(raw) if "conditions" in raw else Condition.model_validate(raw))
                    if raw
                    else None
                )
                if args.command == "retrieve":
                    output = [
                        asdict(hit) for hit in rag.retrieve(args.question, filters=filters, scope=scope)
                    ]
                else:
                    calls = (
                        [ToolCall.model_validate(x) for x in json_file(args.tools).get("tools", [])]
                        if args.tools
                        else None
                    )
                    output = asdict(
                        rag.ask(
                            args.question,
                            filters=filters,
                            scope=scope,
                            tool_calls=calls,
                            session_id=args.session_id,
                            request_id=args.request_id,
                        )
                    )
            print(json.dumps(output, indent=2, default=str))
            if args.command == "evaluate" and not output["passed"]:
                parser.exit(1)
    except (RagError, ValueError, OSError) as exc:
        parser.exit(2, f"{type(exc).__name__}: {exc}\n")


if __name__ == "__main__":
    main()
