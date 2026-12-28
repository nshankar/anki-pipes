import json
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest
from anki import import_export_pb2 as ie
from anki.collection import Collection, DeckIdLimit
from typer.testing import CliRunner, Result

from clanki.cli import app

runner = CliRunner()


def new_collection(path: Path) -> Path:
    path.parent.mkdir()
    Collection(str(path)).close()  # fresh collection with the stock notetypes
    return path


@pytest.fixture
def col_path(tmp_path: Path) -> Path:
    return new_collection(tmp_path / "profile" / "collection.anki2")


def run(col_path: Path, *args: str, input: str | None = None) -> Result:
    return runner.invoke(app, ["--collection", str(col_path), *args], input=input)


def note_count(col_path: Path, query: str = "") -> int:
    with closing(Collection(str(col_path))) as col:
        return len(col.find_notes(query))


def basic(front: str, **extra: Any) -> dict[str, Any]:
    return {
        "deck": "Test::Words",
        "notetype": "Basic",
        "fields": {"Front": front, "Back": "a meaning"},
        **extra,
    }


def add(col_path: Path, *specs: dict[str, Any], args: tuple[str, ...] = ()) -> Result:
    return run(col_path, "add", "-", *args, input=json.dumps(list(specs)))


def exec_(col_path: Path, tmp_path: Path, body: str, *args: str) -> Result:
    script = tmp_path / "script.py"
    script.write_text("def run(col):\n" + "".join(f"    {line}\n" for line in body.splitlines()))
    return run(col_path, "exec", str(script), *args)


def error(result: Result) -> str:
    assert result.exit_code == 1
    return str(result.exception)


def rows(result: Result) -> list[list[str]]:
    return [line.split() for line in result.stdout.splitlines()]


def test_add_then_sql(col_path: Path) -> None:
    result = add(col_path, basic("eschatology", tags=["src::test"]))
    assert result.exit_code == 0, result.output
    assert ["Front", "eschatology"] in rows(result)
    assert ["+", "deck", "Test::Words"] in rows(result)

    result = run(
        col_path,
        "sql",
        "SELECT d.name AS deck, n.flds, n.tags "
        "FROM notes n JOIN cards c ON c.nid = n.id JOIN decks d ON d.id = c.did",
    )
    assert result.stdout.splitlines() == [
        "deck\tflds\ttags",
        "Test::Words\teschatology | a meaning\t src::test ",
    ]
    match = run(col_path, "sql", "SELECT COUNT() AS n FROM decks WHERE name = 'Test::Words'")
    assert match.stdout == "n\n1\n"  # decks matches "A::B" spellings, not just prints them


def test_duplicate_refused_unless_allowed(col_path: Path) -> None:
    add(col_path, basic("eschatology"))
    result = add(col_path, basic("eschatology"))
    assert "nothing added" in error(result)
    assert "duplicate of note" in result.stdout
    assert add(col_path, basic("eschatology"), args=("--allow-duplicate",)).exit_code == 0
    assert note_count(col_path) == 2


def test_guid_reuse_refused(col_path: Path) -> None:
    assert add(col_path, basic("a", guid="test:a")).exit_code == 0
    result = add(col_path, basic("different", guid="test:a"))
    assert "nothing added" in error(result)
    assert "guid 'test:a' already used" in result.stdout


def test_invalid_notes_refused(col_path: Path) -> None:
    result = add(col_path, {"deck": "", "notetype": "Basic", "fields": {"Front": 1}})
    assert "0.deck" in error(result) and "0.fields.Front" in error(result)
    result = add(col_path, {"deck": "D", "notetype": "Basic", "fields": {"Nope": "x"}})
    assert "has no field(s) ['Nope']" in error(result)


def test_import_csv_deck_override(col_path: Path, tmp_path: Path) -> None:
    csv = tmp_path / "cards.csv"
    csv.write_text("#separator:comma\n#notetype:Basic\nfront,back\n")
    assert run(col_path, "import", str(csv), "--deck", "Elsewhere").exit_code == 0
    assert note_count(col_path, "deck:Elsewhere") == 1


def test_import_apkg_twice(col_path: Path, tmp_path: Path) -> None:
    src = new_collection(tmp_path / "src" / "collection.anki2")
    add(src, basic("packaged"))
    apkg = tmp_path / "deck.apkg"
    with closing(Collection(str(src))) as col:
        did = col.decks.id_for_name("Test::Words")
        assert did is not None
        col.export_anki_package(
            out_path=str(apkg),
            options=ie.ExportAnkiPackageOptions(with_scheduling=False, with_media=False),
            limit=DeckIdLimit(did),
        )

    assert "1 new" in run(col_path, "import", str(apkg)).stdout
    assert "no changes" in run(col_path, "import", str(apkg)).stdout  # matched by guid
    assert note_count(col_path, '"deck:Test::Words"') == 1


def test_exec_reports_changes(col_path: Path, tmp_path: Path) -> None:
    add(col_path, basic("a"), basic("b"))
    result = exec_(
        col_path,
        tmp_path,
        "a, b = (col.find_notes(f'front:{w}')[0] for w in 'ab')\n"
        "note = col.get_note(a)\n"
        "note['Back'] = 'changed'\n"
        "col.update_note(note)\n"
        "col.set_deck(col.find_cards(f'nid:{a}'), col.decks.id('Moved'))\n"
        "col.remove_notes([b])\n"
        "col.decks.rename(col.decks.by_name('Test::Words'), 'Renamed')\n"
        "return 'done'",
    )
    assert result.exit_code == 0, result.output
    assert "done" in result.stdout
    assert "notes: 0 added, 1 modified, 1 removed" in result.stdout
    assert ["~", "1", "card", "Test::Words", "→", "Moved"] in rows(result)
    assert ["+", "deck", "Moved"] in rows(result)
    assert ["~", "deck", "Test::Words", "→", "Renamed"] in rows(result)


def test_dry_runs_and_errors_roll_back(col_path: Path, tmp_path: Path) -> None:
    add_note = "col.add_note(col.new_note(col.models.by_name('Basic')), col.decks.id('New'))"
    result = exec_(col_path, tmp_path, add_note, "--dry-run")
    assert "changes (dry run, rolled back):\nnotes: 1 added" in result.stdout
    assert "boom" in error(exec_(col_path, tmp_path, f"{add_note}\nraise ValueError('boom')"))
    assert note_count(col_path) == 0
    decks = "SELECT COUNT() AS n FROM decks WHERE name = 'New'"
    assert run(col_path, "sql", decks).stdout == "n\n0\n"


def test_sql_handles_unicase_and_blobs(col_path: Path) -> None:
    result = run(col_path, "sql", "SELECT name, common FROM decks ORDER BY name COLLATE unicase")
    [row] = json.loads(run(col_path, "sql", "SELECT name, common FROM decks", "--json").stdout)
    assert result.stdout.splitlines()[1].startswith("Default\t<blob ")
    assert row["common"].startswith("<blob ")


def test_sql_is_read_only_and_leaves_no_files(col_path: Path) -> None:
    files = sorted(col_path.parent.iterdir())
    assert "readonly" in error(run(col_path, "sql", "DELETE FROM notes"))
    assert sorted(col_path.parent.iterdir()) == files


def test_missing_collection(tmp_path: Path) -> None:
    assert "no collection" in error(run(tmp_path / "nope.anki2", "sql", "SELECT 1"))
