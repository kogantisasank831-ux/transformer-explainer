#!/usr/bin/env python3
"""Create dated decision records and keep decisions/DECISION_LOG.md in step.

    log_decision.py new    --dir decisions --title "Use Postgres" [--status accepted] [--date YYYY-MM-DD] [--supersedes D-...]
    log_decision.py status --dir decisions D-20261218-01 superseded [--by D-20270102-01]
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "DECISION.md"
LOG_NAME = "DECISION_LOG.md"
LOG_HEADER = (
    "# Decision log\n\n"
    "Append-only, oldest first. Change a status with `log_decision.py status`; never delete a row.\n\n"
    "| Date | ID | Title | Status | File |\n"
    "|---|---|---|---|---|\n"
)
STATUSES = ("proposed", "accepted", "rejected", "superseded")


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    if len(slug) > 60:
        slug = slug[:61].rsplit("-", 1)[0]  # cut on a word boundary
    return slug or "decision"


def _log_path(directory: Path) -> Path:
    path = directory / LOG_NAME
    if not path.exists():
        directory.mkdir(parents=True, exist_ok=True)
        path.write_text(LOG_HEADER)
    return path


def new_decision(
    directory: Path,
    title: str,
    *,
    status: str = "proposed",
    date: dt.date | None = None,
    supersedes: str | None = None,
) -> tuple[str, Path]:
    if status not in STATUSES:
        raise ValueError(f"status must be one of {STATUSES}")
    if "|" in title or "\n" in title:
        raise ValueError("title must be one line without '|'")
    date = date or dt.date.today()
    log = _log_path(directory)
    prefix = date.isoformat()
    sequence = 1 + len(list(directory.glob(f"{prefix}-[0-9][0-9]-*.md")))
    decision_id = f"D-{date:%Y%m%d}-{sequence:02d}"
    path = directory / f"{prefix}-{sequence:02d}-{slugify(title)}.md"
    text = (
        TEMPLATE.read_text()
        .replace("{{ID}}", decision_id)
        .replace("{{TITLE}}", title)
        .replace("{{DATE}}", prefix)
        .replace("{{STATUS}}", status)
        .replace("{{SUPERSEDES}}", supersedes or "none")
    )
    path.write_text(text)
    with log.open("a") as handle:
        handle.write(f"| {prefix} | {decision_id} | {title} | {status} | [{path.name}]({path.name}) |\n")
    if supersedes:
        set_status(directory, supersedes, "superseded", by=decision_id)
    return decision_id, path


def set_status(directory: Path, decision_id: str, status: str, *, by: str | None = None) -> None:
    if status not in STATUSES:
        raise ValueError(f"status must be one of {STATUSES}")
    label = f"{status} by {by}" if by else status
    log = _log_path(directory)
    lines = log.read_text().splitlines(keepends=True)
    found = None
    for index, line in enumerate(lines):
        cells = line.split("|")
        if len(cells) >= 7 and cells[2].strip() == decision_id:
            cells[4] = f" {label} "
            lines[index] = "|".join(cells)
            found = re.search(r"\]\(([^)]+)\)", cells[5])
            break
    else:
        raise KeyError(f"{decision_id} not found in {log}")
    log.write_text("".join(lines))
    if found:
        record = directory / found.group(1)
        if record.exists():
            record.write_text(
                re.sub(r"(?m)^- Status: .*$", f"- Status: {label} ({dt.date.today().isoformat()})", record.read_text(), count=1)
            )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("new")
    create.add_argument("--dir", type=Path, default=Path("decisions"))
    create.add_argument("--title", required=True)
    create.add_argument("--status", default="proposed", choices=STATUSES)
    create.add_argument("--date", type=dt.date.fromisoformat)
    create.add_argument("--supersedes")
    update = sub.add_parser("status")
    update.add_argument("--dir", type=Path, default=Path("decisions"))
    update.add_argument("id")
    update.add_argument("status", choices=STATUSES)
    update.add_argument("--by")
    args = parser.parse_args(argv)
    try:
        if args.command == "new":
            decision_id, path = new_decision(
                args.dir, args.title, status=args.status, date=args.date, supersedes=args.supersedes
            )
            print(f"{decision_id} {path}")
        else:
            set_status(args.dir, args.id, args.status, by=args.by)
            print(f"{args.id} {args.status}")
    except (KeyError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
