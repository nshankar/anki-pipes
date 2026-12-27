"""Build and check notes using Anki's own Note type."""

from typing import Annotated, NotRequired, TypedDict

from anki.collection import Collection, SearchNode
from anki.notes import Note, NoteFieldsCheckResult
from pydantic import ConfigDict, Field, TypeAdapter, with_config

from anki_pipes.db import connection

Name = Annotated[str, Field(min_length=1)]
Tag = Annotated[str, Field(pattern=r"^\S+$")]  # Anki separates tags with spaces


@with_config(ConfigDict(strict=True, extra="forbid"))
class NoteSpec(TypedDict):
    """One note for `add`. Validated strictly: no coercion, no unknown keys."""

    deck: Name
    notetype: Name
    fields: dict[Name, str]
    tags: NotRequired[list[Tag]]
    guid: NotRequired[Name]


SPECS = TypeAdapter(list[NoteSpec])


CHECK_NAMES = {v: k.lower().replace("_", " ") for k, v in NoteFieldsCheckResult.items()}


class NoteError(Exception):
    pass


def build(col: Collection, spec: NoteSpec) -> Note:
    """A new, unsaved Note. Field names must exist on the notetype; unset fields stay empty."""
    nt = col.models.by_name(spec["notetype"])
    if nt is None:
        names = ", ".join(n.name for n in col.models.all_names_and_ids())
        raise NoteError(f"no notetype {spec['notetype']!r}; have: {names}")
    note = col.new_note(nt)
    if unknown := spec["fields"].keys() - set(note.keys()):
        raise NoteError(
            f"{spec['notetype']} has no field(s) {sorted(unknown)}; fields: {note.keys()}"
        )
    for name, value in spec["fields"].items():
        note[name] = value
    note.tags = spec.get("tags", [])
    if "guid" in spec:
        note.guid = spec["guid"]
    return note


def parse_specs(raw: str) -> list[NoteSpec]:
    """A JSON list of NoteSpecs; pydantic's ValidationError names each bad field."""
    return SPECS.validate_json(raw)


def problems(col: Collection, note: Note, *, allow_duplicate: bool = False) -> list[str]:
    """Reasons not to add this note: empty, cloze errors, duplicate first field, or GUID taken."""
    out = []
    check = note.fields_check()
    if check == NoteFieldsCheckResult.DUPLICATE and allow_duplicate:
        pass
    elif check != NoteFieldsCheckResult.NORMAL:
        msg = CHECK_NAMES[check]
        if check == NoteFieldsCheckResult.DUPLICATE:
            dupes = col.find_notes(
                col.build_search_string(
                    SearchNode(
                        dupe=SearchNode.Dupe(notetype_id=note.mid, first_field=note.fields[0])
                    )
                )
            )
            msg += " of note " + ", ".join(map(str, dupes))
        out.append(msg)
    if existing := connection(col).scalar("SELECT id FROM notes WHERE guid = ?", note.guid):
        out.append(f"guid {note.guid!r} already used by note {existing}")
    return out
