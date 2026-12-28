# clanki: developer notes

## Docs

Each fact lives in one place; elsewhere, link to it instead of restating it.

- README: what clanki is, why it exists, and how to set it up, for people.
- SKILL.md: when to use clanki, how to use it safely, and how to write good cards, for agents using
  it.
- `--help` (command docstrings and option help): what each command accepts, does and prints.
- AGENTS.md: rules for changing clanki that the code doesn't make obvious.

## Rules

- Opinionated about cards, generic about content: how to write cards lives in
  `skills/clanki/SKILL.md`; no code or docs name a card source or a deck.
- Use Anki's own types and importers instead of parallel models.
- Writes always go through Anki's API, inside `cli.session`, to keep the collection consistent.
  Reads can use the CLI's own SQLite connections, which open the database immutable.
- Add one-off edits as `exec` scripts, not new subcommands.
- Let errors propagate. Only raise our own where Anki's would be misleading or silent.

## Code style

- Type every function. No `from __future__ import annotations`.
- `TypedDict`s, not dataclasses. Validate external input with pydantic `TypeAdapter`s over them, and
  trust the result rather than re-checking it.
- SQL keywords in caps; values as bound parameters.
- `anki` is pinned to the version of the installed Anki app; bump them together.
- Import `anki.collection` before other `anki` submodules (`anki` has circular imports).

## Checks

```sh
uv run ruff format . && uv run ruff check . && uv run ty check && uv run pytest -q
```

Tests never touch the real profile.

## Git

Conventional Commits (`feat:`, `fix:`, `docs:` …). Ask before pushing.
