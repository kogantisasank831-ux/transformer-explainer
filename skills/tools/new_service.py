#!/usr/bin/env python3
"""Create a service with the standard layout (docs/SERVICE_LAYOUT.md).

    new_service.py order-service --dest services [--package order_service]
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from log_decision import new_decision  # noqa: E402

TEMPLATES = Path(__file__).resolve().parents[1] / "templates"
LAYOUT = TEMPLATES / "service"
SHARED = ("PROJECT_LOGIC.md", "WORK_PROGRESS.md")
TEXT_SUFFIXES = {".md", ".py", ".toml"}


def create_service(name: str, dest: Path, package: str | None = None, date: dt.date | None = None) -> Path:
    if not re.fullmatch(r"[a-z][a-z0-9-]*", name):
        raise ValueError("service name must be lowercase letters, digits and '-'")
    package = package or name.replace("-", "_")
    if not re.fullmatch(r"[a-z_][a-z0-9_]*", package):
        raise ValueError("package must be a valid Python identifier")
    root = dest / name
    if root.exists() and any(root.iterdir()):
        raise FileExistsError(f"{root} exists and is not empty")
    shutil.copytree(LAYOUT, root, dirs_exist_ok=True)
    (root / "src" / "__package__").rename(root / "src" / package)
    for shared in SHARED:
        shutil.copy(TEMPLATES / shared, root / shared)
    for path in root.rglob("*"):
        if path.is_file() and path.suffix in TEXT_SUFFIXES:
            path.write_text(path.read_text().replace("{{SERVICE}}", name).replace("{{PACKAGE}}", package))
    new_decision(root / "decisions", "Adopt the standard service layout", status="accepted", date=date)
    return root


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("name")
    parser.add_argument("--dest", type=Path, default=Path("."))
    parser.add_argument("--package")
    args = parser.parse_args(argv)
    try:
        root = create_service(args.name, args.dest, args.package)
    except (ValueError, FileExistsError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
