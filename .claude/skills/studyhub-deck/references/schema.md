# Deck schema reference

Every constraint below is enforced by `scripts/validate_deck.py`, and every one was
read off the app's behaviour in `index.html` rather than assumed.

- [Top level](#top-level)
- [meta](#meta)
- [TOPICS](#topics)
- [PARTS](#parts)
- [CATEGORIES, CAT_COLOR, CAT_TOPIC](#categories-cat_color-cat_topic)
- [CARDS](#cards)
- [QUIZ](#quiz)
- [EXAMS](#exams)
- [QUIZ_TITLES](#quiz_titles)
- [manifest.json](#manifestjson)
- [Worked example](#worked-example)

## Top level

All ten keys are required. The app destructures them on load, so a missing key is not
a graceful degradation - it is a blank or broken screen.

| Key | Type | Purpose |
|---|---|---|
| `meta` | object | Course/exam identity |
| `CARDS` | array | The study deck proper |
| `QUIZ` | array | Practice-quiz items |
| `EXAMS` | object | Practice exams, keyed by slot |
| `CATEGORIES` | array of string | Fine-grained themes |
| `CAT_COLOR` | object | Category name to hex colour |
| `CAT_TOPIC` | object | Category name to topic key |
| `TOPICS` | array | Course divisions |
| `PARTS` | array | Source of the material |
| `QUIZ_TITLES` | object | Tab labels for quiz and exam modes |

## meta

```json
{ "course": "bio1300", "exam": "final", "name": "Cumulative Final", "examDate": "" }
```

`course` and `exam` should match the filename (`data/<course>__<exam>.json`) and the
manifest ids. `examDate` is an ISO date or `""`; when set, the app compresses review
intervals as the date approaches, so an accurate date measurably changes scheduling.

Known app quirk, so you do not go hunting for a data bug that is not there: the heading
*inside* the study view is hardcoded in `index.html` to `"BIO1300 - Cumulative Final"` /
`"Cumulative Final - All Topics"` and ignores `meta` entirely. Every course displays
BIO1300's title there. The breadcrumb above it does read the manifest and shows the
right course, so the deck is not at fault - fixing it means patching the minified
bundle, which is outside what a deck can do. Fill `meta` in correctly regardless; it is
the identity the file is keyed by.

## TOPICS

```json
[{ "key": 1, "label": "1 - Evolution", "color": "#E8B04B" }]
```

`key` may be a number or string but must be unique; cards reference it via `topic`.
`color` must be `#rrggbb`. Labels conventionally lead with the topic number.

## PARTS

```json
[{ "key": 1, "label": "Pt 1" }, { "key": "slides", "label": "Lecture" }]
```

Mixed number and string keys in one deck are fine - `bio1300` uses `1`-`7` plus
`"slides"`. Cards reference these via `part`.

## CATEGORIES, CAT_COLOR, CAT_TOPIC

```json
"CATEGORIES": ["Darwin & Selection"],
"CAT_COLOR":  { "Darwin & Selection": "#E8B04B" },
"CAT_TOPIC":  { "Darwin & Selection": 1 }
```

Both maps must have an entry for **every** category. `CAT_COLOR` tints the card's dot;
`CAT_TOPIC` decides which topic a category is filed under.

The constraint that bites: **a card's `topic` must equal `CAT_TOPIC[card.cat]`.** The
topic filter reads the card's own field while the category chips are grouped by the
map, so a disagreement makes the card unreachable through the UI even though it is
present in the file.

## CARDS

```json
{
  "cat": "Darwin & Selection",
  "type": "keyterm",
  "part": 1,
  "q": "The naturalist who first described natural selection was ___.",
  "a": "Charles Darwin",
  "check": [["charles darwin", "darwin"]],
  "topic": 1,
  "id": "t1c0"
}
```

| Field | Required | Notes |
|---|---|---|
| `id` | yes | Unique in the deck, and **permanent** - progress is keyed by it |
| `type` | yes | `keyterm`, `fill`, or `short` |
| `cat` | yes | Must appear in `CATEGORIES` |
| `topic` | yes | Must be a `TOPICS` key, and match `CAT_TOPIC[cat]` |
| `part` | yes | Must be a `PARTS` key |
| `q` | yes | Contains `___` per blank; `short` cards contain none |
| `a` | yes | Revealed answer. For `short`, the full model answer |
| `check` | non-`short` | One accepted-answer group per blank |
| `rubric` | `short` | Array of self-check points |

Conventional id scheme: `t<topic>c<n>` (`t1c0`), with `t<topic>saq<letter>` for short
answers. Any unique string works; consistency just makes the file easier to scan.

## QUIZ

Same answer model as cards, less metadata:

```json
{ "kind": "fill", "q": "Fitness means ___.", "a": "reproductive success",
  "check": [["reproductive success"]], "topic": 1 }
```

Uses `kind` (not `type`), carries `topic`, and has **no `id`, `cat`, or `part`**. The
practice quiz is deliberately cumulative - the app does not apply topic/part filters to
it - so write these to span the whole course.

## EXAMS

An object with up to three slots: `pmt1`, `pmt2`, `pfinal`. **Other keys are silently
ignored** - the app reads exactly these three. Empty arrays are fine; a slot only
becomes a tab when it has items.

```json
"EXAMS": { "pmt1": [...], "pmt2": [], "pfinal": [...] }
```

Items look like `QUIZ` items but carry no `topic` either - just `kind`, `q`, `a`, and
`check` or `rubric`. Numbering questions in the text (`"1) ..."`) matches the existing
decks and helps students map onto a real paper.

## QUIZ_TITLES

```json
{ "quiz": "Practice quiz", "pmt1": "Practice Midterm 1",
  "pmt2": "Practice Midterm 2", "pfinal": "Practice Final Exam" }
```

Tab labels. A missing entry falls back to the raw slot key, which looks unfinished.

## manifest.json

The deck is invisible until listed here:

```json
{ "courses": [
    { "id": "bio1300",
      "name": "BIO1300 - The Human Animal",
      "exams": [
        { "id": "final", "name": "Cumulative Final",
          "data": "data/bio1300__final.json",
          "store": "study_bio1300_final_v1", "examDate": "" }
      ] } ] }
```

`store` is the local-storage key holding that exam's progress. Changing it orphans
everything the student has done, so treat it as permanent once shipped. Convention for
new decks is `study_<course>_<exam>_v1`; `bio1300` predates that and uses
`bio1300_final_v1`, which is why the value is explicit in the manifest rather than
derived.

## Worked example

`scripts/new_deck.py` emits a complete, validating deck with one of every item type.
Generating one into a scratch directory is the fastest way to see the whole shape:

```bash
python3 .claude/skills/studyhub-deck/scripts/new_deck.py \
    --root /tmp/scratch --course demo --title "Demo" --exam final
```
