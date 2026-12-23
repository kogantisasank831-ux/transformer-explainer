"""Trusted query templates, typed parameters, and database-enforced read-only access."""

from __future__ import annotations

import logging
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .adapters.common import env, optional
from .config import Config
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


class LiveTools:
    def __init__(self, config: Config, base: Path) -> None:
        self.config, self.base = config, base
        self.engines: dict[str, Any] = {}
        self.templates: dict[str, str] = {}
        for name, tool in config.live_data.tools.items():
            sql = (base / tool.query_file).read_text(encoding="utf-8")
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
        budget.remaining()
        engine = self._engine(tool.source)
        cfg = self.config.live_data.sources[tool.source]
        timeout = min(tool.timeout_seconds, budget.remaining())
        sa = optional("sqlalchemy", "live")
        start = time.monotonic()
        try:
            with engine.connect() as con:
                if cfg.dialect == "mysql":
                    con.exec_driver_sql("SET SESSION TRANSACTION READ ONLY")
                    con.commit()
                with con.begin():
                    if cfg.dialect == "postgresql":
                        con.exec_driver_sql("SET TRANSACTION READ ONLY")
                        con.execute(
                            sa.text("SELECT set_config('statement_timeout', :timeout, true)"),
                            {"timeout": str(max(1, int(timeout * 1000)))},
                        )
                    elif cfg.dialect == "mysql":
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
                        cursor = con.execution_options(stream_results=True).execute(
                            sa.text(self.templates[name]), args
                        )
                        rows = [dict(row) for row in cursor.mappings().fetchmany(tool.max_rows + 1)]
                        cursor.close()
                    finally:
                        if cfg.dialect == "sqlite":
                            con.connection.driver_connection.set_progress_handler(None, 0)
        except Exception as exc:
            logger.warning("tool_failed", extra={"tool": name, "error_type": type(exc).__name__})
            budget.trace.append({"event": "tool_error", "name": name, "error_type": type(exc).__name__})
            raise IntegrationError(f"Live query failed for tool {name}; current data unavailable") from None
        budget.remaining()
        budget.trace.append(
            {
                "event": "tool_success",
                "name": name,
                "row_count": min(len(rows), tool.max_rows),
                "truncated": len(rows) > tool.max_rows,
                "duration_seconds": time.monotonic() - start,
            }
        )
        return {
            "tool": name,
            "source": tool.source,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "duration_seconds": round(time.monotonic() - start, 4),
            "truncated": len(rows) > tool.max_rows,
            "rows": rows[: tool.max_rows],
        }

    def close(self) -> None:
        for engine in self.engines.values():
            engine.dispose()
