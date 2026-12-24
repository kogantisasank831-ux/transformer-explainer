"""Run history in a SQLite file. Schema: contracts/run_history.sql."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from agentic_jade.core.models import Decision, HyperParams, Point, Problem, RunRecord

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id            INTEGER PRIMARY KEY,
    created_at    TEXT    NOT NULL,
    problem       TEXT    NOT NULL,
    family        TEXT    NOT NULL,
    dim           INTEGER NOT NULL,
    day           TEXT    NOT NULL,
    best_fitness  REAL    NOT NULL,
    status        TEXT    NOT NULL,
    record        TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS runs_lookup ON runs (dim, problem, day);
"""


class SqliteHistory:
    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.executescript(SCHEMA)

    def runs(self, problem: Problem) -> list[RunRecord]:
        """The 50 best runs of the day, the 50 newest of other days, and the 50 newest of the family."""
        name = (problem.dim, problem.name)
        rows = self._select("dim = ? AND problem = ? AND day = ? ORDER BY best_fitness, id LIMIT 50",
                            (*name, problem.day))
        rows += self._select("dim = ? AND problem = ? AND day <> ? ORDER BY day DESC, id DESC LIMIT 50",
                             (*name, problem.day))
        if problem.family:
            rows += self._select("dim = ? AND problem <> ? AND family = ? ORDER BY day DESC, id DESC LIMIT 50",
                                 (*name, problem.family))
        return rows

    def runs_of_day(self, problem: Problem, day: str) -> list[RunRecord]:
        """The 50 best runs of this problem on one day."""
        return self._select("dim = ? AND problem = ? AND day = ? ORDER BY best_fitness, id LIMIT 50",
                            (problem.dim, problem.name, day))

    def run(self, run_id: int) -> RunRecord | None:
        found = self._select("id = ?", (run_id,))
        return found[0] if found else None

    def latest(self, limit: int = 20) -> list[RunRecord]:
        return self._select("1 ORDER BY id DESC LIMIT ?", (limit,))

    def _select(self, condition: str, values: tuple[object, ...]) -> list[RunRecord]:
        with self._connect() as db:
            rows = db.execute(f"SELECT id, created_at, record FROM runs WHERE {condition}", values)
            return [_load(*row) for row in rows]

    def save(self, record: RunRecord) -> int:
        data = asdict(record)
        del data["run_id"], data["created_at"]
        with self._connect() as db:
            cursor = db.execute(
                "INSERT INTO runs (created_at, problem, family, dim, day, best_fitness, status, record)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (datetime.now(UTC).isoformat(timespec="seconds"), record.problem, record.family, record.dim,
                 record.day, record.best_fitness, record.status, json.dumps(data)))
            return int(cursor.lastrowid or 0)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self._path, timeout=30)
        try:
            with db:
                yield db
        finally:
            db.close()


def _load(run_id: int, created_at: str, text: str) -> RunRecord:
    data = json.loads(text)
    data["params"] = HyperParams(**data["params"])
    data["population"] = [Point(**q) for q in data["population"]]
    data["progress"] = [(int(evals), best) for evals, best in data["progress"]]
    data["decisions"] = [Decision(**d) for d in data["decisions"]]
    return RunRecord(**data, created_at=created_at, run_id=run_id)
