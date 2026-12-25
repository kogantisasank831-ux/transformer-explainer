"""Document search in MariaDB 11.8 or later: full-text and vector search in one table."""

from __future__ import annotations

import os
import re
import sys
import time
from array import array
from typing import Any

from ..config import Config
from ..errors import ConfigurationError
from ..filters import sql_where
from ..types import Chunk, Hit
from .common import from_payload, optional, payload, rrf

EXACT_ROWS = 10_000
MINIMUM = (11, 8)
# Without NOPAD, 'a' equals 'a ', and with a _ci collation 'A' equals 'a': one tenant could read another's rows.
TEXT = "TEXT CHARACTER SET utf8mb4 COLLATE utf8mb4_nopad_bin"
NAME = "CHARACTER SET utf8mb4 COLLATE utf8mb4_nopad_bin NOT NULL"
LIST = "MEDIUM" + TEXT  # up to 1,000 names of 255 characters
END = "\x1f"
# Another writer was faster: deadlock, lock wait timeout, record changed since last read, or it added the same
# passages first. The next attempt sees and replaces them.
BUSY = {1213, 1205, 1020, 1062}


def mariadb_url(name: str | None) -> Any:
    sa = optional("sqlalchemy", "mysql")
    optional("pymysql", "mysql")
    if not name or not os.environ.get(name):
        raise ConfigurationError(f"MariaDB search needs an address. Set {name} to a mysql:// address")
    try:
        url = sa.engine.make_url(os.environ[name])
    except sa.exc.ArgumentError:
        raise ConfigurationError(f"{name} is not a valid mysql:// address") from None
    if url.get_backend_name() not in ("mysql", "mariadb") or not url.database:
        raise ConfigurationError(f"{name} must look like mysql://user:password@host:3306/database")
    return url.set(drivername="mysql+pymysql")


def pack(vector: list[float] | tuple[float, ...]) -> bytes:
    """MariaDB stores vectors as little-endian 32-bit floats."""
    values = array("f", vector)
    if sys.byteorder == "big":
        values.byteswap()
    return values.tobytes()


def stored(value: Any) -> Any:
    """A list as one text, with a mark around each item that no item can contain."""
    return END + "".join(f"{text}{END}" for text in value) if isinstance(value, list) else value


class MariaDBStore:
    def __init__(self, config: Config, name: str) -> None:
        sa = optional("sqlalchemy", "mysql")
        self.config, self.name, self.sa = config, name, sa
        self.url = mariadb_url(config.storage.connection_env)
        self.engine = self._connect(config.storage.timeout_seconds)
        # One typed column per document field, in an order that does not depend on the configuration file.
        self.fields = {field: f"f{n}" for n, field in enumerate(sorted(config.metadata.fields))}
        kinds = {"integer": sa.BigInteger, "number": sa.Double, "boolean": sa.Boolean}
        columns = [
            sa.Column("id", sa.String, primary_key=True),
            *(sa.Column(key, sa.Text) for key in ("document_id", "version", "parent_id", "text")),
            sa.Column("chunk_index", sa.Integer),
            sa.Column("payload", sa.JSON),
            *(
                sa.Column(column, kinds.get(config.metadata.fields[field].type, sa.Text))
                for field, column in self.fields.items()
            ),
        ]
        if config.embeddings.enabled:
            columns.append(sa.Column("embedding", sa.LargeBinary))
        self.table = sa.Table(name, sa.MetaData(), *columns)

    def _connect(self, timeout: float | None) -> Any:
        """Without a timeout, for building an index on an existing large collection."""
        arguments: dict[str, Any] = {
            "charset": "utf8mb4",
            "connect_timeout": max(1, int(self.config.storage.timeout_seconds)),
            # Strict mode refuses a value that does not fit; the default of an old server may cut it short.
            "init_command": "SET SESSION sql_mode = 'STRICT_ALL_TABLES,NO_ENGINE_SUBSTITUTION' "
            f"/*M! , max_statement_time = {timeout or 0} */",  # MySQL skips this and is refused later
        }
        if timeout:
            # The server ends a slow query first; this is for a server that stopped answering.
            arguments["read_timeout"] = int(timeout) + 5
        return self.sa.create_engine(
            self.url, pool_pre_ping=True, isolation_level="READ COMMITTED", connect_args=arguments
        )

    def _where(self, filters: Any) -> Any:
        def holds(field: str, value: str) -> Any:
            return self.sa.func.instr(self.table.c[self.fields[field]], f"{END}{value}{END}") > 0

        return sql_where(filters, self.config.metadata, lambda field: self.table.c[self.fields[field]], holds)

    @property
    def _indexed(self) -> bool:
        return self.config.embeddings.enabled and self.config.storage.vector_index == "hnsw"

    def initialize(self) -> None:
        self.ping()
        cfg = self.config
        kinds = {"integer": "BIGINT", "number": "DOUBLE", "boolean": "BOOLEAN", "list": LIST}
        types = {column: kinds.get(cfg.metadata.fields[field].type) for field, column in self.fields.items()}
        parts = [
            f"id VARCHAR(60) {NAME} PRIMARY KEY",  # a vector index accepts at most 256 bytes
            f"document_id VARCHAR(255) {NAME}",
            f"version VARCHAR(255) {NAME}",
            f"parent_id VARCHAR(255) {NAME}",
            "chunk_index INT NOT NULL",
            "text LONGTEXT CHARACTER SET utf8mb4 COLLATE utf8mb4_uca1400_ai_ci NOT NULL",
            "payload LONGTEXT CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL",
            *(f"{column} {kind or TEXT}" for column, kind in types.items()),
            f"KEY {self.name}_document (document_id)",
            f"FULLTEXT KEY {self.name}_words (text)",
        ]
        if cfg.embeddings.enabled:
            parts.append(f"embedding VECTOR({cfg.embeddings.dimensions}) NOT NULL")
        for field in cfg.metadata.scope_fields:
            column = self.fields[field]
            parts.append(f"KEY {self.name}_{column} ({column}{'' if types[column] else '(191)'})")
        engine = self._connect(None)
        try:
            with engine.begin() as con:
                # Words such as "it" and "who" can be the subject of a question.
                con.exec_driver_sql("SET SESSION innodb_ft_enable_stopword = OFF")
                con.exec_driver_sql(
                    f"CREATE TABLE IF NOT EXISTS {self.name} ({', '.join(parts)}) "
                    "ENGINE=InnoDB ROW_FORMAT=DYNAMIC"
                )
                if self._indexed:
                    con.exec_driver_sql(
                        f"CREATE VECTOR INDEX IF NOT EXISTS {self.name}_hnsw "
                        f"ON {self.name} (embedding) M=12 DISTANCE=cosine"
                    )
        finally:
            engine.dispose()

    def ping(self) -> str | None:
        with self.engine.connect() as con:
            info = con.dialect.server_version_info
            if not getattr(con.dialect, "is_mariadb", False):
                raise ConfigurationError("Document search needs MariaDB 11.8 or later; this server is MySQL")
            version = tuple(part for part in info if isinstance(part, int))
            if version[:2] < MINIMUM:
                raise ConfigurationError(
                    f"Document search needs MariaDB 11.8 or later; this server is {version[0]}.{version[1]}"
                )
            shortest, memory = con.exec_driver_sql(
                "SELECT @@innodb_ft_min_token_size, @@mhnsw_max_cache_size"
            ).one()
        notes = []
        if shortest > 1 and self.config.retrieval.strategy != "vector":
            notes.append(
                f"keyword search does not find words shorter than {shortest} letters, such as HR; to find them, "
                "start MariaDB with innodb_ft_min_token_size=1 before adding documents"
            )
        if self._indexed and memory < 100_000 * self._index_bytes:
            notes.append(
                f"above about {memory // self._index_bytes} passages, search by meaning compares every passage, "
                "which is slower; to use the fast index, start MariaDB with mhnsw_max_cache_size=1G"
            )
        return f"works, but {'. Also, '.join(notes)}" if notes else None

    def replace(self, document_id: str, chunks: list[Chunk], scope: Any) -> None:
        t = self.table
        rows = [
            {
                "id": c.id,
                "document_id": c.document_id,
                "version": c.version,
                "parent_id": c.parent_id,
                "chunk_index": c.chunk_index,
                "text": c.text,
                "payload": payload(c),
                **{column: stored(c.metadata.get(field)) for field, column in self.fields.items()},
                **({"embedding": pack(c.vector)} if self.config.embeddings.enabled else {}),
            }
            for c in chunks
        ]
        for attempt in range(4):
            try:
                with self.engine.begin() as con:
                    con.execute(t.delete().where(t.c.document_id == document_id, self._where(scope)))
                    if rows:
                        con.execute(t.insert(), rows)
                return
            except self.sa.exc.DBAPIError as exc:
                if attempt == 3 or not BUSY & set(getattr(exc.orig, "args", ())[:1]):
                    raise
                time.sleep(0.05 * 2**attempt)

    def delete(self, document_id: str, scope: Any) -> None:
        self.replace(document_id, [], scope)

    def search(self, query: str, vector: list[float], filters: Any, strategy: str, limit: int) -> list[Hit]:
        from sqlalchemy.dialects.mysql import match

        sa, t = self.sa, self.table
        policy = self._where(filters)
        lists: list[list[Hit]] = []
        with self.engine.connect() as con:
            if strategy in ("keyword", "hybrid"):
                # InnoDB fails on an operator without a word, as in "2 * 3", also in natural language mode.
                plain = re.sub(r"[-+<>()~*\"@]", " ", query)
                words = match(t.c.text, against=plain)  # any of the words; rare words count for more
                score = sa.type_coerce(words, sa.Float).label("score")
                rows = con.execute(
                    sa.select(t.c.payload, score)
                    .where(policy, words)
                    .order_by(score.desc(), t.c.id)
                    .limit(limit)
                )
                lists.append(
                    [Hit(from_payload(row.payload), float(row.score), "mariadb_fts") for row in rows]
                )
            if strategy in ("vector", "hybrid"):
                lists.append(self._nearest(con, vector, policy, limit))
        return rrf(lists, limit) if strategy == "hybrid" else lists[0]

    def _nearest(self, con: Any, vector: list[float], policy: Any, limit: int) -> list[Hit]:
        sa, t = self.sa, self.table
        distance = sa.func.VEC_DISTANCE_COSINE(t.c.embedding, pack(vector), type_=sa.Float)
        rows: list[Any] = []
        if not any(vector):  # no direction, so nothing is near it
            return []
        if self._indexed and self._many(con, policy) and self._fits(con):
            con.exec_driver_sql(f"SET SESSION mhnsw_ef_search = {min(2000, max(400, 4 * limit))}")
            rows = con.execute(
                sa.select(t.c.id, t.c.payload, distance.label("distance"))
                .where(policy)
                .order_by(distance)
                .limit(limit)
            ).all()
        if len(rows) < limit:
            # The index walk stops early when a filter leaves few matching rows. A short result may
            # therefore have missed some, so compare every permitted row instead.
            rows = con.execute(
                sa.select(t.c.id, t.c.payload, distance.label("distance"))
                .where(policy, distance.between(-1, 3))  # false for a vector of zeros
                .order_by(distance, t.c.id)  # the vector index cannot serve two sort keys
                .limit(limit)
            ).all()
        found = sorted(rows, key=lambda row: (row.distance, row.id))
        return [Hit(from_payload(row.payload), 1 - float(row.distance), "cosine") for row in found]

    def _many(self, con: Any, policy: Any) -> bool:
        """Comparing a small permitted set directly is both exact and faster than the index."""
        some = self.sa.select(self.table.c.id).where(policy).limit(EXACT_ROWS + 1).subquery()
        return con.execute(self.sa.select(self.sa.func.count()).select_from(some)).scalar() > EXACT_ROWS

    @property
    def _index_bytes(self) -> int:
        """Memory for one passage in the vector index: up to twice (2 * dimensions + 300) measured, and a margin."""
        return 3 * (2 * self.config.embeddings.dimensions + 300)

    def _fits(self, con: Any) -> bool:
        """When the index outgrows mhnsw_max_cache_size (16 MB by default) it silently misses close matches."""
        memory, rows = con.execute(
            self.sa.text(
                "SELECT @@mhnsw_max_cache_size, table_rows FROM information_schema.tables "
                "WHERE table_schema = DATABASE() AND table_name = :name"
            ),
            {"name": self.name},
        ).one()
        return memory >= (rows or 0) * self._index_bytes

    def exists(self, filters: Any) -> bool:
        with self.engine.connect() as con:
            found = con.execute(self.sa.select(self.table.c.id).where(self._where(filters)).limit(1))
            return found.first() is not None

    def fetch_document(
        self, document_id: str, version: str, filters: Any, limit: int, parent_id: str | None = None
    ) -> list[Chunk]:
        t = self.table
        statement = (
            self.sa.select(t.c.payload)
            .where(t.c.document_id == document_id, t.c.version == version, self._where(filters))
            .order_by(t.c.chunk_index)
            .limit(limit)
        )
        if parent_id is not None:
            statement = statement.where(t.c.parent_id == parent_id)
        with self.engine.connect() as con:
            return [from_payload(row.payload) for row in con.execute(statement)]

    def close(self) -> None:
        self.engine.dispose()
