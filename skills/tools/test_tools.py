import datetime as dt
import subprocess
import sys

import pytest

from log_decision import new_decision, set_status
from new_service import create_service

DAY = dt.date(2026, 12, 18)


def test_new_decisions_are_dated_numbered_and_logged(tmp_path):
    first, first_path = new_decision(tmp_path, "Use Postgres", date=DAY)
    second, second_path = new_decision(tmp_path, "Use Redis cache", status="accepted", date=DAY)
    assert (first, second) == ("D-20261218-01", "D-20261218-02")
    assert first_path.name == "2026-12-18-01-use-postgres.md"
    assert second_path.name == "2026-12-18-02-use-redis-cache.md"
    assert "- Status: accepted" in second_path.read_text()
    log = (tmp_path / "DECISION_LOG.md").read_text()
    assert "| 2026-12-18 | D-20261218-01 | Use Postgres | proposed | [2026-12-18-01-use-postgres.md]" in log


def test_superseding_marks_old_decision_in_log_and_record(tmp_path):
    old, old_path = new_decision(tmp_path, "Use SQLite", status="accepted", date=DAY)
    new, _ = new_decision(tmp_path, "Use Postgres", status="accepted", date=dt.date(2027, 1, 2), supersedes=old)
    log = (tmp_path / "DECISION_LOG.md").read_text()
    assert f"| {old} | Use SQLite | superseded by {new} |" in log
    assert f"- Status: superseded by {new}" in old_path.read_text()


def test_status_of_unknown_decision_fails(tmp_path):
    with pytest.raises(KeyError):
        set_status(tmp_path, "D-20000101-01", "accepted")


def test_title_with_pipe_is_rejected(tmp_path):
    with pytest.raises(ValueError):
        new_decision(tmp_path, "a | b", date=DAY)


def test_new_service_has_layout_and_passing_layering_test(tmp_path):
    root = create_service("order-service", tmp_path, date=DAY)
    for relative in (
        "CLAUDE.md", "PROJECT_LOGIC.md", "WORK_PROGRESS.md", "context/CONTEXT.md",
        "business_rules/README.md", "contracts/README.md", "decisions/DECISION_LOG.md",
        "src/order_service/core/__init__.py", "src/order_service/common/__init__.py",
        "src/order_service/adapters/__init__.py", "src/order_service/entrypoints/__init__.py",
        "tests/unit/test_layering.py", "ops/README.md",
    ):
        assert (root / relative).is_file(), relative
    assert "{{" not in (root / "CLAUDE.md").read_text()
    assert "Adopt the standard service layout | accepted" in (root / "decisions/DECISION_LOG.md").read_text()
    run = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"], cwd=root, capture_output=True, text=True)
    assert run.returncode == 0, run.stdout + run.stderr


def test_layering_test_catches_core_importing_adapters(tmp_path):
    root = create_service("billing", tmp_path, date=DAY)
    (root / "src/billing/core/invoice.py").write_text("from ..adapters import db\n")
    run = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"], cwd=root, capture_output=True, text=True)
    assert run.returncode != 0
    assert "core/invoice.py imports ['adapters']" in run.stdout


def test_new_service_refuses_non_empty_destination(tmp_path):
    (tmp_path / "svc").mkdir()
    (tmp_path / "svc" / "keep.txt").write_text("x")
    with pytest.raises(FileExistsError):
        create_service("svc", tmp_path)
