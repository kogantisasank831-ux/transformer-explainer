-- `record` holds the RunRecord of core/models.py as JSON, without id and time.
-- Values that are not finite are never stored.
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
