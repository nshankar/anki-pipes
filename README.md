# anki-pipes

A skill and CLI that lets an agent read and edit a local Anki collection: add cards,
import decks, and make one-off fixes like renaming a deck or retagging notes. It wraps
Anki's own Python package and can directly make read queries to the underlying DB.

## How it's used

Ask the agent in plain words ("vocabulary: eschatology", "import this .apkg",
"retag these notes"). The [`anki-pipes` skill](skills/anki-pipes/SKILL.md) tells
the agent how to use the CLI and how to write good cards. The agent shows a dry run first, with the notes it would add or the
list of changes, and writes only after confirmation. Make sure the Anki desktop
app is closed while editing.

## Why the CLI?

- Access the DB via Anki's official API to keep state consistent
- Enable dry runs and enforce safe practices like:
  - Transactional writes with rollbacks (rollbacks don't cover media)
  - Immutable access on read operations
- Manage one-off edits sustainably with `anki-pipes exec` and `scripts/`

## Setup

- Pin the `anki` Python package to the version of the installed Anki app, and
  upgrade them together.
- Link [skills/anki-pipes](skills/anki-pipes/) into the agent's skills folder.
- To run it by hand from any directory:

  ```sh
  uv run --project path/to/anki-pipes anki-pipes --help
  ```

Development: see [AGENTS.md](AGENTS.md).
