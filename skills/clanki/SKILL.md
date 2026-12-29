---
name: clanki
description: Query, add, import and edit notes in the user's local Anki collection with the clanki CLI, and write good flashcards. Use when the user suggests a flashcard ("vocabulary: eschatology", "make a card for…"), hands over a deck file (.apkg, .csv/.tsv, .json) to import, asks what's in their Anki collection, or wants a one-off change to existing cards.
---

# clanki

A CLI for the user's local Anki collection, and opinions on what makes a good card. Run `clanki` if
it's on the PATH. If it isn't installed, run it through the repo this skill lives in (the skill is
that repo's `skills/clanki/`, usually symlinked into the agent's skills folder; the repo is two
levels above the resolved skill folder):

```sh
uv run --project <repo> clanki --help
```

Below, `clanki` means whichever of the two works.

## API

Read `clanki COMMAND --help` before first using a command; it is the reference for arguments, input
formats and output.

- `sql STATEMENT`: one read-only query; `--help` lists the schema.
- `add FILE`: add notes from a JSON list.
- `import FILE`: import an `.apkg`, CSV or JSON file with Anki's importers.
- `exec SCRIPT`: run a Python script's `run(col)` against the collection.

## Rules

- Dry-run every write first (`--dry-run`), show the user the result, and run for real only after
  they confirm, on the same unchanged file. Write files rather than piping stdin, so the real run is
  exactly what was shown.
- Never write with SQL: not through `sql`, and not with `col.db` inside a script (reading with it is
  fine). Raw writes skip what Anki keeps consistent: sync tracking, sort and checksum columns, card
  generation. Change notes through Anki's API in an `exec` script.
- One-off edits are scripts in the repo's `scripts/` folder, named `YYYY-MM-DD-what-it-does.py`.
  After the real run succeeds, commit the script (`chore(scripts): …`) and ask before pushing; if
  the user declines or the run fails, don't commit it. Read-only `exec` scripts and `add` JSON files
  go in your scratchpad, not the repo.
- Ask before changing notetypes: a template edit changes every card of that type.
- Warn the user before a change that bumps the collection's schema time (`scm`): Anki's next sync
  is then a one-way full sync (`SELECT scm > ls FROM col` is 1 until it runs). That's adding,
  removing or reordering fields or card templates, changing the sort field, deleting a notetype or
  deck options preset, moving notes to another notetype, and `import --update-notetypes`. Editing a
  template's HTML or CSS, or renaming a template or notetype, syncs normally.
- Before dry-running a package with media, tell the user its media files will be written even though
  the dry run rolls back.

## Writing cards

- **Understand before memorizing.** The concept has to be clear before it goes on a card. Dig,
  expand and clarify with the user until it can be stated simply; don't turn text the user hasn't
  understood into cards.
- **Atomic cards.** Each card covers the smallest possible conceptual unit: one question, one short
  answer. If an answer has parts, make a card per part.
- **Avoid long sequences and big unordered sets.** Don't ask for a list. Card what each item is and
  how it relates to its neighbours ("what comes after X?", overlapping clozes: `A … … … E` for each
  middle item), or the idea that organizes the list, and only for short lists. An open-ended set
  ("examples of X") is a tag, with cards from example to tag and tag to example. A procedure gets a
  card per step transition ("after the pot simmers, …?"), steps cut down to keywords.
- **Simple wording.** Plain words, no padding. The front has just enough context for a single right
  answer; prefix the topic when the cue alone doesn't say it (`Latency: L1 cache reference?`).
- **No yes/no questions, no giveaways.** A binary question can be answered without knowing anything.
  A cue may make a card answerable ("herb") but not trivial ("rhymes with parrots").
- **Keep similar cards apart.** Cards that look alike get confused with each other. Before adding,
  query existing cards with similar fronts in the deck and word the new one so it can't be mistaken
  for them.
- **Redundancy is good.** Ask the same knowledge several ways:
  - both directions for terms, definitions and notation ("What is X?" and "What's the term for …?"),
    unless the term gives the answer away;
  - formal and informal statements, and the intuition behind them;
  - links between concepts, and both up and down a hierarchy ("kinds of X?", "X is a kind of?");
  - a "why" or "how" card next to a fact worth explaining;
  - for a concept, cards on what it's like, how it differs from its neighbours, its parts, its
    causes and effects, and why it matters;
  - a single card that combines facts is fine when smaller cards cover each one.
- **Save insights.** When the user works something out and it checks out, make it a card.
- **Small batches.** From a source, draft about 5–10 cards on what matters most; add more on later
  passes rather than carding every detail at once.
- **Check each card before the dry run.** It should be focused (one detail), precise (a vague
  question gets a vague answer), consistent (the same answer every time), tractable (almost always
  answerable) and effortful (it makes the user recall, not recognize).
- **Maintain cards.** A card passed for weeks and then failed repeatedly is badly written, not
  forgotten: rewrite it in place, so it keeps its review history, or split it (see the example
  below). Offer to delete cards the user no longer cares about. Put the year on facts that change,
  like figures or software versions.

Format:

- The back starts with the answer. Extra context goes after a blank line in small italics:
  `<br><br><small><i>…</i></small>`. Not on reversed cards: their back is the question on the
  reverse card, so context there gives the answer away.
- `Basic` by default; `Basic (and reversed card)` when both directions are worth asking, e.g. a word
  and its definition; `Cloze` when the fact only makes sense inside a sentence.
- Fields are HTML. `sfld` is Anki's plain-text copy of the sort field; read and edit the field
  itself.
- Plain text, minimal HTML. No stray formatting: stray spaces, `&nbsp;`, `<div>` or `<br>`.
- Vocabulary: the word alone on one side, a short definition in the user's own register on the
  other. Add an example sentence only when the definition alone is ambiguous.
- Guess the deck, or ask; the dry run shows it before anything is written.
- Tags on new cards are hierarchical: `topic::…` for the subject and `src::…` for where the card
  came from (e.g. `src::chat`). Leave existing notes' tags alone unless asked.

## Example cards

Quoted from the prior art below, as `front → back`. ✗ marks a card the source rewrites, followed by
its rewrite.

Atomic and precise (Matuschak, Wozniak):

- ✗ What do you need to make chicken stock?
- What type of chicken parts are used in stock? → Bones.
- ✗ Why do we use bones to make chicken stock? → They're full of gelatin, which produces a rich
  texture.
- How do bones produce a chicken stock's rich texture? → They're full of gelatin.
- ✗ What are the characteristics of the Dead Sea? → _(a paragraph)_
- Where is the Dead Sea located? → on the border between Israel and Jordan
- Why is the Dead Sea called Dead? → because only simple organisms can live in it

Too long, split into terms and definitions (Borretti):

- ✗ What are the different types of interneuron? → Local: form circuits with nearby neurons. Relay:
  have long axons and communicate across brain regions.
- What are the types of interneuron? → Local, relay.
- What are local interneurons? → Interneurons that form circuits with nearby neurons.
- What is the term for an interneuron that forms circuits with nearby neurons? → Local interneuron.

Lists and sequences (Matuschak, Wozniak):

- ✗ What are typical aromatics used in chicken stock? → onion, carrots, celery, garlic, and parsley.
- Chicken stock is made with chicken, water, and what other category of ingredients? → Aromatics.
- ✗ ??? (rhymes with parrots) → Carrots. _The cue gives it away; a category cue like "(herb)"
  doesn't:_
- Cloze, one card per item, same order every time: Typical chicken stock aromatics: onion, carrots,
  celery, garlic, ??? (herb) → Parsley.
- ✗ What is the sequence of letters in the alphabet? → abcdefghijklmnopqrstuvwxyz
- Fill out the missing letters of the alphabet A ... ... ... E → B, C, D

Procedures, one card per step transition (Matuschak):

- When making chicken stock, what should you do after the pot reaches a simmer? → Lower the
  temperature to a bare simmer.
- How long must chicken stock simmer? → 90m.

Open lists, from an example to the tag (Matuschak):

- When puréeing vegetables to make soup, how can I produce a richer flavor without adding fat? →
  Thin the purée with chicken stock instead of water.

Cues and wording (Matuschak, Wozniak):

- ✗ Does chicken stock typically make vegetable dishes taste like chicken? → No.
- How does chicken stock affect the flavor of vegetable dishes? → It makes them taste more
  "complete."
- ✗ What does GRE stand for in biochemistry? → glucocorticoid response element
- bioch: GRE → glucocorticoid response element
- ✗ derog: adj: shamelessly conscious of one's failings and asking in a begging way → cringing
- derog: adj: shamelessly humble and supplicant → cringing

Redundancy (Borretti, Matuschak):

- What is magma? → Liquid rock under the Earth's surface.
- What is the term for liquid rock under surface of the Earth? → Magma.
- Why does adding water lower the melting point of rock? → Because water molecules disrupt the bonds
  in the rock minerals.
- What kinds of cell make up the nervous system? → Neurons and glia.
- Astrocytes are a kind of… → Macroglia.
- Informally: what is a vector space? → A set whose elements can be added or scaled.
- Vector spaces: state: commutativity of addition → $u + v = v + u$
- How is stock different from soup broth? → Soup broth has a more complete flavor; stock isn't meant
  to stand on its own.
- What regex matches a digit? → `\d`
- What does `\d` match? → A digit 0-9.

Technical material (Quantum Country):

- The state of a qubit is a two-dimensional v___. → vector _(a first-letter cue)_
- What are three types of physical system which could potentially be used to store a qubit? →
  Examples include (other answers also fine): electron, photon, atom
- How many steps are involved in converting a classical circuit for a function $s$ into a clean
  computation of that function? → $3$
- Briefly, what are the three steps in a clean computation of a function $s$ for which we have a
  classical circuit? → Compute $s$, by converting classical gates to quantum; copy the answer using
  a CNOT; uncompute, by reversing the gates and inverting them.
- Why would a neutrino make a good quantum wire? → It interacts very weakly with other matter, and
  so the quantum state is very stable.
- Why would a neutrino make a bad qubit? → It interacts very weakly with other matter, and so it's
  hard to manipulate in a controlled fashion.
- How many computational basis states are there for a $5$-qubit system? For an $n$-qubit system? →
  $32$. $2^n$.
- Why is the quantum search algorithm unlikely to be much use in searching databases? → Because
  well-designed databases are often ordered using indices, and you can search an ordered database
  much faster than quantum search operates.
- Where does the "classical" in the term "classical bits" come from? → The term "classical physics"

## Command examples

Add a card the user suggests ("vocabulary: eschatology"), from a JSON file in your scratchpad:

```json
[
  {
    "deck": "<deck>",
    "notetype": "Basic (and reversed card)",
    "fields": { "Front": "eschatology", "Back": "the study of the end of the world" },
    "tags": ["topic::vocabulary", "src::chat"]
  }
]
```

```sh
clanki add notes.json --dry-run   # show the user, wait for confirmation
clanki add notes.json
```

Which decks were reviewed in the last 30 days:

```sh
clanki sql "SELECT d.name, COUNT() AS reviews FROM revlog r
  JOIN cards c ON c.id = r.cid JOIN decks d ON d.id = c.did
  WHERE r.id > (strftime('%s', 'now') - 30 * 86400) * 1000
  GROUP BY d.name ORDER BY reviews DESC"
```

Which cards are due by tomorrow, overdue ones included (needs Anki's scheduler, so a script, dry-run
only):

```python
def run(col):
    # prop:due=1 would leave out overdue cards
    return [col.get_card(cid).note().fields[0] for cid in col.find_cards("prop:due<=1")]
```

Rewrite a vague card in place and split off a second card, from the note id found with `sql`:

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

- Piotr Wozniak,
  [Twenty rules of formulating knowledge](https://super-memory.org/articles/20rules.htm): the
  minimum information principle, cloze deletion, avoiding sets and enumerations, interference,
  context cues.
- Andy Matuschak, [How to write good prompts](https://andymatuschak.org/prompts/): prompts that are
  focused, precise, consistent, tractable and effortful; lists, procedures and conceptual knowledge;
  revising prompts over time.
- Fernando Borretti,
  [Effective spaced repetition](https://borretti.me/article/effective-spaced-repetition/):
  understanding first, atomic and redundant cards, two-way questions, sequences, rewriting cards
  that fail late.
- Andy Matuschak and Michael Nielsen, [Quantum Country](https://quantum.country/): essays on quantum
  computing with cards embedded in the text.
