---
name: studyhub-deck
description: >-
  Build, extend, and repair Study Hub course decks - the data/<course>__<exam>.json
  files that drive the flashcard, quiz, and practice-exam modes in index.html. Use
  this whenever the user wants to turn lecture notes, slides, a textbook chapter, a
  syllabus, or a past paper into study material; add a new course or exam to the app;
  add, edit, or reorganize cards, quiz questions, or practice exams; fix answers the
  app marks wrong when they should be right; or check whether a deck is well-formed.
  Trigger it even when the user only says "add a course", "make me flashcards from
  this", "turn my notes into a quiz", or names a data/*.json file, without mentioning
  Study Hub by name.
---

# Study Hub decks

Study Hub is a single-file React PWA (`index.html`) that reads course data at runtime.
All the content lives in JSON, so building study material means writing a deck file -
never touching the app, which ships as a minified bundle with no source in the repo.

A deck reaches a student only if **both** halves are in place:

1. `data/<course>__<exam>.json` - the deck itself.
2. An entry in `manifest.json` - the hub reads this to list courses. A perfectly
   valid deck that nobody registered simply does not appear.

`scripts/new_deck.py` does both at once, which is why it is the recommended start.

## Workflow

**1. Read the source material before designing anything.** Cards have to be derived
from what the student was actually taught. Inventing plausible-sounding course content
is the main way this task goes wrong: it produces a deck that drills facts the exam
will not ask about, and the student cannot tell until it is too late. If the material
is thin or missing, say so and ask for it rather than filling the gap from general
knowledge.

**2. Design the three axes the app filters on** - topics, categories, parts. Get this
right early; renaming a category later means touching every card that uses it. See
"Modelling topics, categories and parts" below.

**3. Scaffold, or open the existing deck.**

```bash
python3 .claude/skills/studyhub-deck/scripts/new_deck.py \
    --course psyc1010 --exam final \
    --title "PSYC1010 - Introduction to Psychology" \
    --name "Cumulative Final"
```

This writes the deck with one worked example of every item type and registers it. Use
`--register-only` if the deck file already exists, `--force` to overwrite.

**4. Write the items.** Read `references/authoring.md` before writing the first card -
it covers phrasing, how many cards a topic warrants, and worked before/after examples.

**5. Validate. This is not optional**, because the failure mode here is silent:

```bash
python3 .claude/skills/studyhub-deck/scripts/validate_deck.py data/psyc1010__final.json
```

Fix every error, then re-run until it passes. Warnings are worth a look; the cosmetic
notes (`--verbose` to list) can be ignored.

**6. Tell the user what you built** - how many cards of each type, which topics, and
anything you deliberately left out.

## The one rule that silently breaks decks

**A question needs exactly one `check` group per `___` blank.**

The app builds its input boxes by splitting the question on `___`, but it grades by
walking the `check` array positionally. Those two counts are declared in different
places and nothing reconciles them, so when they drift the deck still looks fine in
the JSON and still loads without error - it just misbehaves:

| Situation | What the student experiences |
|---|---|
| More `check` groups than blanks | A group reads an input that was never rendered, scores `blank`, and drags the item to **wrong no matter what they type** |
| Fewer `check` groups than blanks | The trailing boxes are never graded - leave them empty, still scores correct |
| **No `___` at all, but a `check` array** | No input box renders at all. The item is **unanswerable and always wrong** |

That last row is the trap. A question phrased as a bare prompt reads perfectly:

```json
{ "kind": "fill",
  "q": "The naturalist who first described evolution by natural selection.",
  "check": [["charles darwin", "darwin"]] }
```

It is unanswerable. Fill-in items must be **sentences with a gap**, not prompts:

```json
{ "kind": "fill",
  "q": "The naturalist who first described evolution by natural selection was ___.",
  "check": [["charles darwin", "darwin"]] }
```

This is not hypothetical - it is the single most common defect in this repo's existing
decks. The validator round-trips every item (types the canonical answer, checks the app
would say "correct"), which is what catches all three rows above.

## How the grader compares answers

Before comparing, the app reduces both sides to lowercase, strips accents, drops a
leading "the"/"a"/"an", and **deletes every character that is not a letter or digit**.
Then it takes an exact match as `correct`, or an edit distance of 1-2 as `almost`.

Four consequences shape how you write `check` arrays:

- **Never list punctuation or spacing variants.** `"half-life"`, `"half life"` and
  `"halflife"` are one and the same string by the time they are compared. Listing all
  three adds nothing.
- **Always list synonyms.** Near-*spellings* are forgiven; different *words* never are.
  A student who writes "offspring" where you accepted only "reproduce" gets it wrong.
  This is the highest-value thing you can do for a deck's quality.
- **Numeric answers get no typo tolerance at all**, by design - otherwise a 2-edit
  budget would let "2500" pass as "1500". Expect exact matches for numbers.
- **Answers under four characters get no tolerance either**, for the same reason:
  "RNA" must not be accepted for "DNA".

The full contract, including the aggregation rules for multi-blank items, is in
`references/grading.md`. `scripts/grading.py` is a faithful Python port of the app's
grader (differentially tested against the real JavaScript over 7,000 cases), so use it
rather than re-deriving the rules if you need to reason about an answer.

## Choosing the item type

- **`keyterm`** - recall of a single named thing. Cheap to write, cheap to review, and
  the bulk of a good deck. One blank, at the end.
- **`fill`** - a relationship or mechanism rather than a name, often with two or three
  blanks in one sentence ("Fitness has two components: the ability to ___ and the
  ability to ___."). Use when the point is how ideas connect.
- **`short`** - open questions the app cannot grade. These carry **no `check` and no
  `___`**; instead they need a model answer in `a` and a `rubric` array of the points
  the student should self-check against. Rubric bullets are what make these useful, so
  write them as checkable claims, not a restatement of the answer.

`QUIZ` and `EXAMS` items use `kind` instead of `type`, and carry no `id`, `cat`, or
`part` - see `references/schema.md`.

## Modelling topics, categories and parts

These are three independent filters, and they answer different questions:

- **`TOPICS`** - the big divisions of the course, usually lecture blocks or exam units.
  Five to thirteen is the established range. Each needs a distinct colour; the palette
  in `new_deck.py` matches the existing decks.
- **`CATEGORIES`** - fine-grained themes within a topic. Each category belongs to
  exactly one topic via `CAT_TOPIC`, and **every card's `topic` must equal its
  category's topic**. When they disagree a card disappears from the UI while its own
  category filter is switched on, which reads as data loss rather than a filter bug.
- **`PARTS`** - where the material came from (`"Pt 1"`, `"Lecture"`, `"Reading"`).
  Keys may be numbers or strings; they only have to match what the cards use.

## Ids and student progress

Progress - review scheduling, streaks, what is marked known - is keyed by card `id` in
the browser's local storage, under the `store` name from `manifest.json`. So **ids are
permanent**. Editing a card's wording keeps its history; changing its id throws that
history away and reintroduces the card as unseen. When revising a deck, add and edit
in place, and only renumber if the user accepts losing their progress.

## Reference files

- `references/schema.md` - every field, its type, and the constraints between them.
  Read when adding an unfamiliar field or debugging a validator error.
- `references/authoring.md` - how to write questions worth studying, with worked
  before/after examples and guidance on deck size.
- `references/grading.md` - the exact matching contract, for tuning `check` arrays.

## Scripts

- `scripts/new_deck.py` - scaffold a deck and register it in the manifest.
- `scripts/validate_deck.py` - validate a deck; exits non-zero on errors.
- `scripts/grading.py` - Python port of the app's grader.
- `scripts/selftest.py` - checks the port still matches the app and that the validator
  catches each failure mode. Run it after editing anything in `scripts/`, and if
  `index.html`'s grader ever changes, this is what should fail first.
