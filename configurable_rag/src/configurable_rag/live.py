"""Trusted query templates, typed parameters, and database-enforced read-only access."""

from __future__ import annotations

import logging
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .adapters.common import env, optional
from .config import WRITE_SQL, Config
from .errors import AccessDenied, ConfigurationError, IntegrationError
from .filters import typed
from .models import Budget

logger = logging.getLogger(__name__)


def validate_query(sql: str) -> None:
    # Conservative template subset. Not a SQL security sandbox; DB grants are required.
    if not re.match(r"^\s*SELECT\b", sql, flags=re.I):
        raise ConfigurationError("Live templates must start with SELECT")
    if any(marker in sql for marker in (";", "--", "/*", "*/")):
        raise ConfigurationError("Live templates cannot contain semicolons or comments")
    if re.search(r"\b(INTO|FOR\s+UPDATE|LOCK|OUTFILE|DUMPFILE)\b", sql, flags=re.I):
        raise ConfigurationError("Unsupported live query clause")


class QueryError(IntegrationError):
    """The database refused or stopped a query."""

    def __init__(self, exc: Exception) -> None:
        self.kind = type(exc).__name__
        super().__init__(" ".join(str(getattr(exc, "orig", None) or exc).split())[:500])


class LiveTools:
    def __init__(self, config: Config, base: Path) -> None:
        self.config, self.base = config, base
        self.engines: dict[str, Any] = {}
        self.templates: dict[str, str] = {}
        for name, tool in config.live_data.tools.items():
            sql = tool.sql or (base / str(tool.query_file)).read_text(encoding="utf-8")
            validate_query(sql)
            # Same rule as SQLAlchemy text(): a literal colon is written as \: in the template.
            binds = set(re.findall(r"(?<![:\w\\]):(\w+)(?!:)", sql))
            if binds != set(tool.parameters):
                raise ConfigurationError(f"SQL bind parameters differ from declared parameters: {name}")
            self.templates[name] = sql

    def _engine(self, source: str) -> Any:
        if source not in self.engines:
            sa = optional("sqlalchemy", "live")
            cfg = self.config.live_data.sources[source]
            url = sa.engine.make_url(env(cfg.connection_env))
            if url.get_backend_name() != cfg.dialect:
                raise ConfigurationError("Live source URL does not match declared dialect")
            kwargs: dict[str, Any] = {"pool_pre_ping": True}
            if cfg.dialect == "postgresql":
                optional("psycopg", "postgres")
                url = url.set(drivername="postgresql+psycopg")
                kwargs["connect_args"] = {"connect_timeout": 5}
            elif cfg.dialect == "mysql":
                optional("pymysql", "mysql")
                url = url.set(drivername="mysql+pymysql")
                kwargs["connect_args"] = {"connect_timeout": 5, "read_timeout": 65}
            self.engines[source] = sa.create_engine(url, **kwargs)
        return self.engines[source]

    def execute(
        self, name: str, parameters: dict[str, Any], scope: dict[str, Any], budget: Budget
    ) -> dict[str, Any]:
        tool = self.config.live_data.tools.get(name)
        if tool is None:
            raise AccessDenied("Unknown or unapproved database tool")
        request_keys = {key for key, rule in tool.parameters.items() if rule.source == "request"}
        if set(parameters) != request_keys:
            raise ConfigurationError("Tool request parameters do not match declared schema")
        args = {}
        for key, rule in tool.parameters.items():
            source = scope if rule.source == "scope" else parameters
            if key not in source:
                raise AccessDenied(f"Missing trusted tool parameter: {key}")
            args[key] = typed(source[key], rule.type)
        return self._fetch(
            name, tool.source, self.templates[name], args, tool.max_rows, tool.timeout_seconds, budget
        )

    def execute_written(
        self, database: str, sql: str, scope: dict[str, Any], budget: Budget
    ) -> dict[str, Any]:
        """Run SQL that the AI wrote. It is checked here again: this is the only way to the database."""
        from .written_sql import secure, tables_of

        cfg, tables = self.config.live_data.written, tables_of(self.config, database)
        dialect = self.config.live_data.sources[database].dialect
        text, values = secure(sql, tables, dialect, scope, cfg.max_rows)
        result = self._fetch(WRITE_SQL, database, text, values, cfg.max_rows, cfg.timeout_seconds, budget)
        return {**result, "sql": sql}

    def explain(self, database: str, sql: str, values: dict[str, Any], budget: Budget) -> None:
        """Let the database check a written query without returning its rows."""
        from .written_sql import Failed

        sqlite = self.config.live_data.sources[database].dialect == "sqlite"
        timeout = self.config.live_data.written.timeout_seconds
        try:
            self._run(database, f"EXPLAIN {'QUERY PLAN ' if sqlite else ''}{sql}", values, 1, timeout, budget)
        except QueryError as exc:
            raise Failed(f"The database refused the query: {exc}") from None

    def kind(self, database: str) -> str:
        """The product and version, because MySQL and MariaDB differ."""
        dialect = self._connected(database).dialect
        version = ".".join(str(part) for part in (dialect.server_version_info or ())[:2])
        name = "MariaDB" if getattr(dialect, "is_mariadb", False) else dialect.name
        return f"{name} {version}".strip()

    def readable_tables(self, database: str) -> dict[str, Any]:
        """Every table with its columns, as a start for the list of readable tables."""
        sa = optional("sqlalchemy", "live")
        look = sa.inspect(self._connected(database))
        found = {}
        for name in sorted([*look.get_table_names(), *look.get_view_names()]):
            columns = {column["name"]: column.get("comment") or "" for column in look.get_columns(name)}
            found[name] = {"description": "", "columns": columns}
        return found

    def _connected(self, source: str) -> Any:
        engine = self._engine(source)
        try:
            with engine.connect():
                return engine
        except Exception as exc:
            logger.warning("database_unavailable", extra={"error_type": type(exc).__name__})
            raise IntegrationError(f"The database {source} is unavailable") from exc

    def _run(
        self, source: str, sql: str, args: dict[str, Any], max_rows: int, limit: float, budget: Budget
    ) -> list[dict[str, Any]]:
        """Read at most one row more than max_rows, in a read-only transaction with a time limit."""
        timeout = min(limit, budget.remaining())
        sa = optional("sqlalchemy", "live")
        engine, start = self._connected(source), time.monotonic()
        dialect = self.config.live_data.sources[source].dialect
        try:
            with engine.connect() as con:
                if dialect == "mysql":
                    con.exec_driver_sql("SET SESSION TRANSACTION READ ONLY")
                    con.commit()
                with con.begin():
                    if dialect == "postgresql":
                        con.exec_driver_sql("SET TRANSACTION READ ONLY")
                        con.execute(
                            sa.text("SELECT set_config('statement_timeout', :timeout, true)"),
                            {"timeout": str(max(1, int(timeout * 1000)))},
                        )
                    elif dialect == "mysql":
                        if getattr(engine.dialect, "is_mariadb", False):
                            con.exec_driver_sql(f"SET SESSION max_statement_time={timeout:.3f}")
                        else:
                            con.exec_driver_sql(
                                f"SET SESSION max_execution_time={max(1, int(timeout * 1000))}"
                            )
                    else:
                        con.exec_driver_sql("PRAGMA query_only=ON")
                        raw = con.connection.driver_connection
                        raw.set_progress_handler(lambda: int(time.monotonic() - start > timeout), 1000)
                    try:
                        # PostgreSQL cannot stream an EXPLAIN.
                        stream = not sql.startswith("EXPLAIN")
                        cursor = con.execution_options(stream_results=stream).execute(sa.text(sql), args)
                        rows = [dict(row) for row in cursor.mappings().fetchmany(max_rows + 1)]
                        cursor.close()
                    finally:
                        if dialect == "sqlite":
                            con.connection.driver_connection.set_progress_handler(None, 0)
        except Exception as exc:
            raise QueryError(exc) from exc
        budget.remaining()
        return rows

    def _fetch(
        self,
        name: str,
        source: str,
        sql: str,
        args: dict[str, Any],
        max_rows: int,
        limit: float,
        budget: Budget,
    ) -> dict[str, Any]:
        start = time.monotonic()
        try:
            rows = self._run(source, sql, args, max_rows, limit, budget)
        except IntegrationError as exc:
            kind = exc.kind if isinstance(exc, QueryError) else type(exc.__cause__ or exc).__name__
            logger.warning("tool_failed", extra={"tool": name, "error_type": kind})
            budget.trace.append({"event": "tool_error", "name": name, "error_type": kind})
            raise IntegrationError(f"Live query failed for tool {name}; current data unavailable") from None
        duration, truncated = time.monotonic() - start, len(rows) > max_rows
        budget.trace.append(
            {
                "event": "tool_success",
                "name": name,
                "row_count": min(len(rows), max_rows),
                "truncated": truncated,
                "duration_seconds": duration,
            }
        )
        return {
            "tool": name,
            "source": source,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "duration_seconds": round(duration, 4),
            "truncated": truncated,
            "rows": rows[:max_rows],
        }

    def close(self) -> None:
        for engine in self.engines.values():
            engine.dispose()
