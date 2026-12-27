"""Query, add, import and edit notes in the local Anki collection.

sql only reads. The write commands (add, import, exec) run in one transaction and
print a change summary: counts, then one row per change marked + added, ~ changed or
- removed. --dry-run prints the same summary and rolls back; so does any error.

Quit Anki desktop first: an open profile gives "database is locked". Nothing here
syncs; Anki desktop syncs the collection to AnkiWeb when it next runs.
"""

import importlib.util
import os
import sys
from collections.abc import Generator
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Annotated

import typer
from anki.collection import AddNoteRequest, Collection
from platformdirs import user_data_dir

from anki_pipes import display, notes
from anki_pipes.db import changes, query, transaction
from anki_pipes.imports import import_file

PROFILE = os.environ.get("ANKI_PIPES_PROFILE", "User 1")
DEFAULT_COLLECTION = Path(user_data_dir("Anki2", appauthor=False)) / PROFILE / "collection.anki2"

app = typer.Typer(
    help=__doc__,
    no_args_is_help=True,
    add_completion=False,
    pretty_exceptions_enable=False,
    rich_markup_mode=None,  # help text is plain: JSON examples have brackets
)

DryRun = Annotated[
    bool, typer.Option("--dry-run", help="Print the change summary, then roll back.")
]
AsJson = Annotated[bool, typer.Option("--json", help="Machine-readable output.")]


class CommandError(Exception):
    pass


@app.callback()
def root(
    ctx: typer.Context,
    collection: Annotated[
        Path,
        typer.Option(
            envvar="ANKI_PIPES_COLLECTION",
            help="collection.anki2 to use. Default: the desktop profile named by "
            '$ANKI_PIPES_PROFILE ("User 1").',
        ),
    ] = DEFAULT_COLLECTION,
) -> None:
    ctx.obj = collection.expanduser()


@contextmanager
def session(ctx: typer.Context, *, dry_run: bool) -> Generator[Collection]:
    """Run the command in one transaction: committed, or with dry_run rolled back.
    Prints what the command changed. Errors roll everything back and propagate (typer
    exits 1 with the traceback)."""
    path: Path = ctx.obj
    if not path.exists():  # Collection() would create an empty one
        raise CommandError(f"no collection at {path}")
    with closing(Collection(str(path))) as col, transaction(col, commit=not dry_run):
        yield col
        header = "changes (dry run, rolled back):" if dry_run else "changes:"
        display.console.print(header, display.changes(changes(col)), sep="\n")


@app.command()
def sql(
    ctx: typer.Context,
    statement: Annotated[str, typer.Argument(help="One SQL statement.")],
    limit: Annotated[int, typer.Option(help="Rows to print; 0 for all.")] = 200,
    as_json: AsJson = False,
) -> None:
    """Run one read-only SQL statement on the collection.

    Text output is tab-separated with a header line; notes.flds shows its fields
    joined by " | ", blobs show as their size. Writes fail: edit with exec instead.

    \b
    Schema (collection version 18):
      notes      id, guid, mid (notetype id), flds (fields joined by char(31)),
                 sfld (sort field, usually the first), tags (" a b ": match '% a %')
      cards      id, nid, did (deck), ord, queue (-1 suspended, 0 new, 1/3 learning,
                 2 review), due, ivl, reps, lapses
      decks      id, name ("A::B"; a subtree is name = 'A' OR name LIKE 'A::%')
      notetypes  id, name;  fields, templates: ntid, ord, name
      revlog     id (review time, ms since epoch), cid, ease (1-4: again..easy)

    Text columns use Anki's unicase collation: WHERE sfld = 'word' COLLATE unicase.
    Due dates depend on Anki's scheduler; ask it from exec --dry-run instead.
    """
    columns, rows = query(statement, ctx.obj)
    shown = rows[:limit] if limit else rows
    typer.echo(display.query_result(columns, shown, as_json=as_json))
    if len(shown) < len(rows):
        typer.echo(f"... {len(rows) - len(shown)} more rows (raise --limit)", err=True)


@app.command()
def add(
    ctx: typer.Context,
    file: Annotated[
        str,
        typer.Argument(
            metavar="FILE",
            help="JSON list of {deck, notetype, fields, tags?, guid?}; - for stdin.",
        ),
    ],
    allow_duplicate: Annotated[
        bool, typer.Option("--allow-duplicate", help="Add despite a first-field match.")
    ] = False,
    dry_run: DryRun = False,
) -> None:
    """Add notes from a JSON list, showing each note first.

    \b
    [{"deck": "A::B", "notetype": "Basic",
      "fields": {"Front": "…", "Back": "…"},
      "tags": ["topic::x"], "guid": "optional"}]

    Validated strictly: exact types, no unknown keys, non-empty names, tags without
    spaces; errors name the position, e.g. 0.fields.Front. Field values are HTML,
    stored as given. Missing decks are created; unset fields stay empty. guid is any
    unique string (default: a random one).

    Adds nothing if any note has a problem: an empty first field or bad cloze, a GUID
    already in use, or a duplicate: another note of the same notetype, in any deck,
    whose first field matches ignoring HTML (but not case or spaces). Only the
    duplicate check can be skipped, with --allow-duplicate.
    """
    raw = sys.stdin.read() if file == "-" else Path(file).read_text()
    with session(ctx, dry_run=dry_run) as col:
        pending = [(spec, notes.build(col, spec)) for spec in notes.parse_specs(raw)]
        blocked = False
        for spec, note in pending:
            problems = notes.problems(col, note, allow_duplicate=allow_duplicate)
            display.console.print(display.note(spec, note, problems))
            blocked = blocked or bool(problems)
        if blocked:
            raise notes.NoteError("nothing added; fix the problems above")
        requests = []
        for spec, note in pending:
            did = col.decks.id(spec["deck"], create=True)
            assert did is not None
            requests.append(AddNoteRequest(note=note, deck_id=did))
        col.add_notes(requests)


@app.command("import")
def import_(
    ctx: typer.Context,
    file: Annotated[Path, typer.Argument(help=".apkg/.colpkg, .csv/.tsv/.txt, or .json")],
    deck: Annotated[
        str | None, typer.Option(help="Deck for CSV notes (overrides the file's #deck header).")
    ] = None,
    update_notetypes: Annotated[
        bool,
        typer.Option(
            "--update-notetypes",
            help="Let a package change notetypes (next Anki sync is then full).",
        ),
    ] = False,
    dry_run: DryRun = False,
) -> None:
    """Import a file with Anki's own importers.

    .apkg/.colpkg packages match existing notes by GUID and update them only if
    newer; scheduling and deck options aren't imported. .csv/.tsv/.txt files use
    Anki's #header lines and update the existing note of the same notetype with the
    same GUID (#guid column) or, without one, the same first field. .json is
    anki.foreign_data's format. Prints Anki's import log, then the change summary.

    Rollback covers the database only: media files in a package are written to the
    media folder even with --dry-run.
    """
    with session(ctx, dry_run=dry_run) as col:
        typer.echo(import_file(col, file, deck=deck, update_notetypes=update_notetypes))


@app.command("exec")
def exec_(
    ctx: typer.Context,
    script: Annotated[Path, typer.Argument(help="Python file defining run(col).")],
    dry_run: DryRun = False,
) -> None:
    """Run a script's run(col) for a one-off edit and print what changed.

    The script defines run(col: anki.collection.Collection); whatever it returns is
    printed. Keep scripts in the anki-pipes repo's scripts/ folder.

    Change the collection through Anki's API (col.find_notes, col.update_note,
    col.set_deck, col.decks.rename, col.tags.bulk_add, col.remove_notes, ...). col.db
    is fine for reading ids with SQL, but don't write with it: raw writes skip what
    Anki keeps consistent (sync tracking, sort and checksum columns, card generation).

    With --dry-run it also answers read-only questions that need Anki's search or
    scheduler, e.g. return col.find_cards("prop:due<=1") for cards due by
    tomorrow (prop:due=1 leaves out overdue ones).
    """
    spec = importlib.util.spec_from_file_location(script.stem, script)
    with session(ctx, dry_run=dry_run) as col:
        if spec is None or spec.loader is None:
            raise CommandError(f"can't load {script}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        run = getattr(module, "run", None)
        if not callable(run):
            raise CommandError(f"{script} must define run(col)")
        if (result := run(col)) is not None:
            typer.echo(result)


def main() -> None:
    app()
