"""SQLite access: read-only queries, and transactions on an open collection that can
report what they changed before committing or rolling back.

Our own connections (sqlite3) open the real database only through `immutable`.
`transaction` and `changes` work through Anki's connection.
"""

import sqlite3
from collections.abc import Callable, Generator
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Any, TypedDict

from anki.collection import Collection
from anki.dbproxy import DBProxy

type Row = tuple[Any, ...]


class DbError(Exception):
    pass


class Delta(TypedDict):
    """One row that differs: before is None if it was added, after is None if it was
    removed. Notes show their sort field, cards their deck, decks their name."""

    id: int
    before: str | None
    after: str | None


class Changes(TypedDict):
    notes: list[Delta]
    cards: list[Delta]
    decks: list[Delta]


def connection(col: Collection) -> DBProxy:
    """col.db, which anki types as Optional because it is None once the collection closes."""
    if col.db is None:
        raise DbError("collection is closed")
    return col.db


def unicase(a: str, b: str) -> int:
    """Stand-in for Anki's `unicase` collation (case-insensitive Unicode order),
    which some indexes and columns use; plain sqlite3 can't query them without it."""
    a, b = a.casefold(), b.casefold()
    return (a > b) - (a < b)


def deck_name(raw: str) -> str:
    """Anki stores deck names with \\x1f between levels ("A\\x1fB"); add, Anki's searches
    and everything we print spell them "A::B"."""
    return raw.replace("\x1f", "::")


def immutable_uri(path: Path) -> str:
    """SQLite URI that opens path read-only without locks or -wal/-shm files beside it;
    changes still in an unmerged write-ahead log aren't seen."""
    return f"{path.as_uri()}?mode=ro&immutable=1"


@contextmanager
def immutable(path: Path) -> Generator[sqlite3.Connection]:
    """Read-only connection to the collection database (see `immutable_uri`)."""
    if not path.exists():
        raise DbError(f"no collection at {path}")
    with closing(sqlite3.connect(immutable_uri(path), uri=True)) as conn:
        conn.create_collation("unicase", unicase)
        yield conn


def query(statement: str, path: Path) -> tuple[list[str], list[Row]]:
    """Run one read-only statement on the collection database and return (column
    names, rows)."""
    with immutable(path) as conn:
        # A temp view named decks shadows main.decks (SQLite looks in temp first), so
        # queries see and match deck names as "A::B" (see `deck_name`), and a copied name
        # can't silently create a new deck. main.decks still has the raw names.
        conn.create_function("deck_name", 1, deck_name, deterministic=True)
        columns = [row[1] for row in conn.execute("PRAGMA main.table_info(decks)")]
        names = ", ".join(
            'deck_name("name") AS "name"' if c == "name" else f'"{c}"' for c in columns
        )
        conn.execute(f"CREATE TEMP VIEW decks AS SELECT {names} FROM main.decks")
        cursor = conn.execute(statement)
        return [d[0] for d in cursor.description or []], cursor.fetchall()


NOTE_DELTAS = """
SELECT COALESCE(n.id, b.id), b.sfld, n.sfld
FROM notes n FULL JOIN before.notes b ON b.id = n.id
WHERE n.id IS NULL OR b.id IS NULL OR n.flds != b.flds OR n.tags != b.tags OR n.mid != b.mid
ORDER BY 1
"""

CARD_DELTAS = """
SELECT COALESCE(c.id, b.id), bd.name, cd.name
FROM cards c FULL JOIN before.cards b ON b.id = c.id
LEFT JOIN before.decks bd ON bd.id = b.did LEFT JOIN decks cd ON cd.id = c.did
WHERE c.id IS NULL OR b.id IS NULL OR c.did != b.did
ORDER BY 1
"""

DECK_DELTAS = """
SELECT COALESCE(d.id, b.id), b.name, d.name
FROM decks d FULL JOIN before.decks b ON b.id = d.id
WHERE d.id IS NULL OR b.id IS NULL OR d.name != b.name
ORDER BY 1
"""


@contextmanager
def transaction(col: Collection, *, commit: bool) -> Generator[None]:
    """Run the block in one transaction, committed if `commit` and rolled back otherwise
    or on any exception. Inside it `before` is the collection's file attached read-only:
    uncommitted changes live only in the write-ahead log, which an immutable open
    ignores, so it shows the database as it was when the block began. Rollback covers
    the database only, not files written to the media folder."""
    d = connection(col)
    d.execute("ATTACH ? AS before", immutable_uri(Path(col.path)))  # not allowed mid-transaction
    try:
        col._backend.db_begin()  # what col.db.transact uses; there's no public begin/commit
        try:
            yield
        except BaseException:
            col._backend.db_rollback()
            raise
        if commit:
            col._backend.db_commit()
        else:
            col._backend.db_rollback()
    finally:
        d.execute("DETACH before")


def changes(col: Collection) -> Changes:
    """Rows that differ between the open collection and `before`; call inside
    `transaction`."""
    d = connection(col)

    def deltas(statement: str, show: Callable[[Any], str]) -> list[Delta]:
        return [
            Delta(id=i, before=None if b is None else show(b), after=None if a is None else show(a))
            for i, b, a in d.all(statement)
        ]

    return Changes(
        notes=deltas(NOTE_DELTAS, str),
        cards=deltas(CARD_DELTAS, deck_name),
        decks=deltas(DECK_DELTAS, deck_name),
    )
