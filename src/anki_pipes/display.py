"""What the CLI prints: notes to add, change summaries and query results."""

import json
from collections import Counter
from typing import Any, Literal

from anki.notes import Note
from rich import box
from rich.console import Console, Group, RenderableType
from rich.table import Table
from rich.text import Text

from anki_pipes.db import Changes, Delta, Row
from anki_pipes.notes import NoteSpec

console = Console(highlight=False)


def note(spec: NoteSpec, note: Note, problems: list[str]) -> Table:
    """A note as `add` will save it. Values are Text so rich markup in fields is shown as is."""
    table = Table(show_header=False, box=box.SIMPLE)
    table.add_row("deck", Text(spec["deck"]), style="dim")
    table.add_row("notetype", Text(spec["notetype"]), style="dim", end_section=True)
    for name, value in note.items():
        table.add_row(name, Text(value))
    if note.tags:
        table.add_row("tags", Text(" ".join(note.tags)))
    for problem in problems:
        table.add_row(Text("PROBLEM", style="bold red"), Text(problem))
    return table


def kind(delta: Delta) -> Literal["added", "removed", "changed"]:
    match delta["before"], delta["after"]:
        case None, _:
            return "added"
        case _, None:
            return "removed"
        case _, _:
            return "changed"


SIGNS = {"added": Text("+", style="green"), "changed": Text("~", style="yellow"),
         "removed": Text("-", style="red")}  # fmt: skip


def changes(changes: Changes, *, limit: int = 20) -> RenderableType:
    """Counts, then one row per change: up to `limit` notes of each kind, card moves
    grouped by deck, and decks."""
    if not any(changes.values()):
        return Text("no changes")
    note_kinds = Counter(kind(n) for n in changes["notes"])
    card_kinds = Counter(kind(c) for c in changes["cards"])
    counts = Text(
        f"notes: {note_kinds['added']} added, {note_kinds['changed']} modified, "
        f"{note_kinds['removed']} removed; "
        f"cards: {card_kinds['added']} added, {card_kinds['removed']} removed"
    )
    rows = Table(show_header=False, box=None)
    for k in ("added", "changed", "removed"):
        shown = [n for n in changes["notes"] if kind(n) == k]
        for n in shown[:limit]:
            rows.add_row(SIGNS[k], f"note {n['id']}", Text(n["after"] or n["before"] or ""))
        if len(shown) > limit:
            rows.add_row(SIGNS[k], f"{len(shown) - limit} more notes")
    moves = Counter((c["before"], c["after"]) for c in changes["cards"] if kind(c) == "changed")
    for (old, new), n in sorted(moves.items()):
        rows.add_row(SIGNS["changed"], f"{n} card{'s' * (n != 1)}", Text(f"{old} → {new}"))
    for d in changes["decks"]:
        match d["before"], d["after"]:
            case (None, name) | (name, None):
                detail = name
            case old, new:
                detail = f"{old} → {new}"
        rows.add_row(SIGNS[kind(d)], "deck", Text(detail or ""))
    return Group(counts, rows)


def cell(value: Any, *, text: bool) -> Any:
    """Blobs as their size; in text output, Anki's field separator (\\x1f) as ' | '."""
    if isinstance(value, bytes):
        return f"<blob {len(value)} bytes>"
    if text and isinstance(value, str):
        return value.replace("\x1f", " | ")
    return value


def query_result(columns: list[str], rows: list[Row], *, as_json: bool) -> str:
    """Rows as a JSON list of objects, or tab-separated with a header line."""
    if as_json:
        records = [{c: cell(v, text=False) for c, v in zip(columns, r, strict=True)} for r in rows]
        return json.dumps(records, indent=2, ensure_ascii=False)
    lines = ["\t".join(columns)]
    lines += ["\t".join(str(cell(v, text=True)) for v in r) for r in rows]
    return "\n".join(lines)
