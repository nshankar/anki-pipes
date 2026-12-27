"""Import files with Anki's own importers, chosen by file extension."""

from pathlib import Path

from anki import import_export_pb2 as ie
from anki.collection import Collection, ImportLogWithChanges

UpdateCondition = ie.ImportAnkiPackageUpdateCondition

LOG_FIELDS = (
    "new",
    "updated",
    "duplicate",
    "conflicting",
    "first_field_match",
    "missing_notetype",
    "missing_deck",
    "empty_first_field",
)


class ImportFailed(Exception):
    pass


def import_file(
    col: Collection,
    path: Path,
    *,
    deck: str | None = None,
    update_notetypes: bool = False,
) -> str:
    """Import .apkg/.colpkg, .csv/.tsv/.txt (Anki file headers) or .json (anki.foreign_data).

    deck overrides the deck for CSV files only; packages carry their own decks.
    update_notetypes lets a package change existing notetypes; Anki's next sync is then full.
    """
    match suffix := path.suffix.lower():
        case ".apkg" | ".colpkg":
            if deck:
                raise ImportFailed("--deck only applies to CSV; move package cards afterwards")
            options = ie.ImportAnkiPackageOptions(
                update_notes=UpdateCondition.IMPORT_ANKI_PACKAGE_UPDATE_CONDITION_IF_NEWER,
                update_notetypes=(
                    UpdateCondition.IMPORT_ANKI_PACKAGE_UPDATE_CONDITION_IF_NEWER
                    if update_notetypes
                    else UpdateCondition.IMPORT_ANKI_PACKAGE_UPDATE_CONDITION_NEVER
                ),
                with_scheduling=False,
                with_deck_configs=False,
            )
            result = col.import_anki_package(
                ie.ImportAnkiPackageRequest(package_path=str(path), options=options)
            )
        case ".csv" | ".tsv" | ".txt":
            metadata = col.get_csv_metadata(str(path), None)
            if deck:
                did = col.decks.id(deck, create=True)
                assert did is not None
                metadata.deck_id = did
            result = col.import_csv(ie.ImportCsvRequest(path=str(path), metadata=metadata))
        case ".json":
            result = col.import_json_file(str(path))
        case _:
            raise ImportFailed(f"don't know how to import {suffix or 'files without an extension'}")
    return summarize(result)


def summarize(result: ImportLogWithChanges) -> str:
    counts = [(name, len(getattr(result.log, name))) for name in LOG_FIELDS]
    return (
        ", ".join(f"{n} {name.replace('_', ' ')}" for name, n in counts if n) or "nothing imported"
    )
