"""PostgreSQL adapter for TransitHub (optional).

Used when ``DATABASE_URL`` is set (e.g. a Supabase connection string). It exposes
the same small surface the app uses on SQLite connections:

    conn.execute(sql, params).fetchone() / .fetchall() / iteration
    conn.executescript(ddl)
    conn.close()

SQL is written with ``?`` placeholders; the adapter translates them to ``%s``
(outside string literals) and maps SQLite's ``BEGIN IMMEDIATE`` to ``BEGIN``.
Rows behave like dicts and also support ``row[0]`` positional access (a few
call sites use ``fetchone()[0]``).

Transactions: the connection runs with ``autocommit=True``; ``write_tx`` issues
an explicit ``BEGIN`` / ``COMMIT`` / ``ROLLBACK``. Concurrency safety for wallet
purchases/refunds comes from explicit ``SELECT ... FOR UPDATE`` row locks in
``passes.py`` (see ``lock_wallet`` / ``lock_pass`` in ``db.py``), plus the
unique constraints on ``passes.reference`` / ``pass_idempotency``.

Requires ``psycopg[binary]`` (see requirements.txt). Imported lazily so the
SQLite-only install still works without psycopg.
"""
from __future__ import annotations

from typing import Any, Iterable, Optional, Sequence

try:  # pragma: no cover - import guard
    import psycopg
    from psycopg.rows import dict_row
except Exception:  # pragma: no cover
    psycopg = None  # type: ignore[assignment]
    dict_row = None  # type: ignore[assignment]


class PgRow(dict):
    """dict row that also allows positional access: row[0] -> first column."""

    def __getitem__(self, key: Any) -> Any:
        if isinstance(key, int):
            return list(self.values())[key]
        return super().__getitem__(key)


def _row_factory(cursor):  # pragma: no cover - exercised via Postgres tests
    base = dict_row(cursor)

    def make_row(values):
        return PgRow(base(values))

    return make_row


def translate_sql(sql: str) -> str:
    """Convert ``?`` placeholders to ``%s`` outside single-quoted literals; map BEGIN IMMEDIATE."""
    out: list[str] = []
    in_string = False
    i = 0
    n = len(sql)
    while i < n:
        ch = sql[i]
        if ch == "'":
            out.append(ch)
            if in_string and i + 1 < n and sql[i + 1] == "'":
                out.append("'")
                i += 2
                continue
            in_string = not in_string
            i += 1
            continue
        if ch == "?" and not in_string:
            out.append("%s")
        else:
            out.append(ch)
        i += 1
    text = "".join(out)
    # SQLite's write lock hint has no Postgres equivalent; write_tx handles atomicity.
    return text.replace("BEGIN IMMEDIATE", "BEGIN")


class PgCursor:
    """Thin wrapper so call sites see fetchone()/fetchall()/iteration like sqlite3."""

    def __init__(self, cursor):
        self._cur = cursor

    def fetchone(self):
        row = self._cur.fetchone()
        return PgRow(row) if row is not None and not isinstance(row, PgRow) else row

    def fetchall(self):
        rows = self._cur.fetchall()
        return [PgRow(r) if not isinstance(r, PgRow) else r for r in rows]

    def __iter__(self):
        for r in self._cur:
            yield PgRow(r) if not isinstance(r, PgRow) else r

    @property
    def rowcount(self):
        return self._cur.rowcount

    @property
    def description(self):
        return self._cur.description


class PgConnection:
    """Mimics the small part of ``sqlite3.Connection`` the app relies on."""

    dialect = "postgres"

    def __init__(self, inner):
        self._conn = inner
        self._tx_depth = 0

    def execute(self, sql: str, params: Sequence[Any] | None = None) -> PgCursor:
        statement = translate_sql(sql)
        cur = self._conn.execute(statement, params if params is not None else None)
        return PgCursor(cur)

    def executescript(self, sql: str) -> None:
        """Run a multi-statement DDL script (schema.sql / SCHEMA_SQL)."""
        for raw in sql.split(";"):
            stmt = raw.strip()
            if not stmt or stmt.startswith("--"):
                # Keep simple: comments are not part of statements in our DDL.
                if stmt.startswith("--"):
                    lines = [ln for ln in stmt.splitlines() if not ln.strip().startswith("--")]
                    stmt = "\n".join(lines).strip()
                if not stmt:
                    continue
            self._conn.execute(stmt)

    def close(self) -> None:
        try:
            self._conn.close()
        except Exception:
            pass

    # Context-manager niceties (not required by the app, harmless).
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is not None:
            try:
                self._conn.execute("ROLLBACK")
            except Exception:
                pass
        return False


def connect_pg(dsn: str) -> PgConnection:
    if psycopg is None:  # pragma: no cover
        raise RuntimeError(
            "DATABASE_URL is set but psycopg is not installed. Run: pip install -r requirements.txt"
        )
    # Supabase transaction pooler does not support prepared statements; disabling the
    # automatic prepare threshold keeps the same code working on session, transaction
    # and direct connections. autocommit=True lets write_tx manage BEGIN/COMMIT itself.
    inner = psycopg.connect(dsn, autocommit=True, row_factory=_row_factory, prepare_threshold=None)
    return PgConnection(inner)


# Tables owned by TransitHub (used for TH_RESET; never touches other Supabase tables).
APP_TABLES = [
    "pass_idempotency",
    "transactions",
    "passes",
    "wallets",
    "walkups",
    "alerts",
    "boarding_log",
    "reports",
    "ads",
    "sessions",
    "trips",
    "route_stops",
    "routes",
    "drivers",
    "stops",
    "operators",
    "regions",
    "meta",
]


def drop_app_tables(conn: PgConnection) -> None:
    """Drop only TransitHub's tables (CASCADE handles FKs), leaving other schema objects alone."""
    existing = {
        r["tablename"]
        for r in conn.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public'").fetchall()
    }
    for table in APP_TABLES:
        if table in existing:
            conn.execute(f'DROP TABLE IF EXISTS "{table}" CASCADE')
