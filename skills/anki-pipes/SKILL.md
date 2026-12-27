---
name: anki-pipes
description: Query, add, import and edit notes in the user's local Anki collection with the anki-pipes CLI, and write good flashcards. Use when the user suggests a flashcard ("vocabulary: eschatology", "make a card for…"), hands over a deck file (.apkg, .csv/.tsv, .json) to import, asks what's in their Anki collection, or wants a one-off change to existing cards.
---

# anki-pipes

A CLI for the user's local Anki collection, and opinions on what makes a good
card. It isn't installed; run it through the repo this skill lives in (the skill
is that repo's `skills/anki-pipes/`, usually symlinked into the agent's skills
folder; the repo is two levels above the resolved skill folder):

```sh
uv run --project <repo> anki-pipes --help
```

Below, `anki-pipes` is short for that.

## API

Read `anki-pipes COMMAND --help` before first using a command; it is the
reference for arguments, input formats and output.

- `sql STATEMENT`: one read-only query; `--help` lists the schema.
- `add FILE`: add notes from a JSON list.
- `import FILE`: import an `.apkg`, CSV or JSON file with Anki's importers.
- `exec SCRIPT`: run a Python script's `run(col)` against the collection.

## Rules

- Dry-run every write first (`--dry-run`), show the user the result, and run for
  real only after they confirm, on the same unchanged file. Write files rather
  than piping stdin, so the real run is exactly what was shown.
- Never write with SQL: not through `sql`, and not with `col.db` inside a script.
  Change notes through Anki's API in an `exec` script.
- One-off edits are scripts in the repo's `scripts/` folder, named
  `YYYY-MM-DD-what-it-does.py`. After the real run succeeds, commit the script
  (`chore(scripts): …`) and ask before pushing; if the user declines or the run
  fails, don't commit it. Read-only `exec` scripts and `add` JSON files go in
  your scratchpad, not the repo.
- Ask before changing notetypes (fields, templates, `--update-notetypes`): Anki's
  next sync becomes a one-way full sync.
- Before dry-running a package with media, tell the user its media files will be
  written even though the dry run rolls back.

## Writing cards

- **Understand before memorizing.** The concept has to be clear before it goes
  on a card. Dig, expand and clarify with the user until it can be stated
  simply; don't turn text the user hasn't understood into cards.
- **Atomic cards.** Each card covers the smallest possible conceptual unit: one
  question, one short answer. If an answer has parts, make a card per part.
- **Avoid long sequences and big unordered sets.** Don't ask for a list. Card
  what each item is and how it relates to its neighbours ("what comes after X?",
  overlapping clozes: `A … … … E` for each middle item), or the idea that
  organizes the list, and only for short lists. An open-ended set ("examples of
  X") is a tag, with cards from example to tag and tag to example. A procedure
  gets a card per step transition ("after the pot simmers, …?"), steps cut down
  to keywords.
- **Simple wording.** Plain words, no padding. The front has just enough context
  for a single right answer; prefix the topic when the cue alone doesn't say it
  (`Latency: L1 cache reference?`).
- **No yes/no questions, no giveaways.** A binary question can be answered
  without knowing anything. A cue may make a card answerable ("herb") but not
  trivial ("rhymes with parrots").
- **Keep similar cards apart.** Cards that look alike get confused with each
  other. Before adding, query existing cards with similar fronts in the deck and
  word the new one so it can't be mistaken for them.
- **Redundancy is good.** Ask the same knowledge several ways:
  - both directions for terms, definitions and notation ("What is X?" and
    "What's the term for …?"), unless the term gives the answer away;
  - formal and informal statements, and the intuition behind them;
  - links between concepts, and both up and down a hierarchy ("kinds of X?",
    "X is a kind of?");
  - a "why" or "how" card next to a fact worth explaining;
  - for a concept, cards on what it's like, how it differs from its neighbours,
    its parts, its causes and effects, and why it matters;
  - a single card that combines facts is fine when smaller cards cover each one.
- **Save insights.** When the user works something out and it checks out, make
  it a card.
- **Small batches.** From a source, draft about 5–10 cards on what matters most;
  add more on later passes rather than carding every detail at once.
- **Check each card before the dry run.** It should be focused (one detail),
  precise (a vague question gets a vague answer), consistent (the same answer
  every time), tractable (almost always answerable) and effortful (it makes the
  user recall, not recognize).
- **Maintain cards.** A card passed for weeks and then failed repeatedly is
  badly written, not forgotten: rewrite it in place, so it keeps its review
  history, or split it (see the example below). Offer to delete cards the user
  no longer cares about. Put the year on facts that change, like figures or
  software versions.

Format:

- The back starts with the answer. Extra context goes after a blank line in
  small italics: `<br><br><small><i>…</i></small>`. Not on reversed cards: their
  back is the question on the reverse card, so context there gives the answer
  away.
- `Basic` by default; `Basic (and reversed card)` when both directions are worth
  asking, e.g. a word and its definition; `Cloze` when the fact only makes sense
  inside a sentence.
- Fields are HTML. `sfld` is Anki's plain-text copy for sorting and the
  duplicate check; read and edit the field itself.
- Plain text, minimal HTML. No stray formatting: stray spaces, `&nbsp;`, `<div>`
  or `<br>`.
- Vocabulary: the word alone on one side, a short definition in the user's own
  register on the other. Add an example sentence only when the definition alone
  is ambiguous.
- Guess the deck, or ask; the dry run shows it before anything is written.
- Tags on new cards are hierarchical: `topic::…` for the subject and `src::…`
  for where the card came from (e.g. `src::chat`). Leave existing notes' tags
  alone unless asked.

## Examples

Add a card the user suggests ("vocabulary: eschatology"), from a JSON file in
your scratchpad:

```json
[{"deck": "<deck>", "notetype": "Basic (and reversed card)",
  "fields": {"Front": "eschatology", "Back": "the study of the end of the world"},
  "tags": ["topic::vocabulary", "src::chat"]}]
```

```sh
anki-pipes add notes.json --dry-run   # show the user, wait for confirmation
anki-pipes add notes.json
```

Which decks were reviewed in the last 30 days:

```sh
anki-pipes sql "SELECT d.name, COUNT() AS reviews FROM revlog r
  JOIN cards c ON c.id = r.cid JOIN decks d ON d.id = c.did
  WHERE r.id > (strftime('%s', 'now') - 30 * 86400) * 1000
  GROUP BY d.name ORDER BY reviews DESC"
```

Which cards are due by tomorrow, overdue ones included (needs Anki's scheduler,
so a script, dry-run only):

```python
def run(col):
    return [col.get_card(cid).note().fields[0] for cid in col.find_cards("prop:due<=1")]
```

Rewrite a vague card in place and split off a second card, from the note id
found with `sql`:

```python
NID = 1696566439979


def run(col):
    note = col.get_note(NID)
    note["Front"] = "Encoder-decoder attention: where do its keys and values come from?"
    note["Back"] = "the encoder's output"
    col.update_note(note)  # in place: the card keeps its review history
    split = col.new_note(note.note_type())
    split["Front"] = "Encoder-decoder attention: where do its queries come from?"
    split["Back"] = "the decoder's previous layer"
    split.tags = note.tags
    col.add_note(split, col.get_card(note.card_ids()[0]).did)  # same deck
    return [note["Front"], split["Front"]]
```

Tag every note in a deck, saved as `scripts/2026-12-27-tag-vocabulary.py`:

```python
def run(col):
    nids = col.find_notes('"deck:Some::Deck"')
    col.tags.bulk_add(nids, "topic::vocabulary")
    return f"tagged {len(nids)} notes"
```

## Prior art

The card rules above draw on:

- Piotr Wozniak, [Twenty rules of formulating knowledge](https://super-memory.org/articles/20rules.htm):
  the minimum information principle, cloze deletion, avoiding sets and
  enumerations, interference, context cues.
- Andy Matuschak, [How to write good prompts](https://andymatuschak.org/prompts/):
  prompts that are focused, precise, consistent, tractable and effortful;
  lists, procedures and conceptual knowledge; revising prompts over time.
- Fernando Borretti, [Effective spaced repetition](https://borretti.me/article/effective-spaced-repetition/):
  understanding first, atomic and redundant cards, two-way questions,
  sequences, rewriting cards that fail late.
