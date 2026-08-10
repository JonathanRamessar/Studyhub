# Writing cards worth studying

Schema-valid and worth studying are different bars. The validator enforces the first;
this file is about the second.

## Put the blank on the thing being recalled

The blank is the question. Everything else is context that should make the answer
unambiguous without giving it away.

```jsonc
// Weak - the blank falls on a word that is not the point
{ "q": "Darwin described evolution by natural ___.", "check": [["selection"]] }

// Better - the recalled item is the concept itself
{ "q": "The mechanism Darwin proposed for how populations adapt is ___.",
  "check": [["natural selection", "selection"]] }
```

A useful test: could a student who has never opened the textbook guess the blank from
sentence structure alone? If yes, the card measures grammar, not knowledge.

## Make the answer unique

A question with several defensible answers trains frustration.

```jsonc
// Ambiguous - hominin? primate? mammal? vertebrate?
{ "q": "Humans belong to the group ___.", "check": [["hominin"]] }

// Constrained to one answer
{ "q": "Within the primates, humans and their bipedal fossil relatives form the group ___.",
  "check": [["hominins", "hominin", "hominini"]] }
```

When you cannot narrow it, either accept every defensible answer in the `check` group
or make it a `short` card and let the rubric carry the nuance.

## Write the accepted-answer group from the student's side

You are not listing what is correct - you are listing what a student who *knows this*
might type. Grammatical number, the noun and verb forms, the abbreviation and the
expansion, and any synonym the course itself used:

```json
"check": [["natural selection", "selection", "darwinian selection"]]
"check": [["mitochondria", "mitochondrion", "mitochondrion (mitochondria)"]]
"check": [["MHC", "major histocompatibility complex"]]
```

Do **not** spend entries on punctuation or spacing variants - the grader already
ignores those. Do spend them on genuinely different words, which it never forgives.
See `grading.md`.

## Keep multi-blank items to two or three blanks

Grading is all-or-nothing: one missed blank marks the entire item wrong and pushes it
back into the review queue. Two or three blanks capture a relationship; five turn a
card into a trap where one slip erases four correct recalls.

```json
{ "q": "Fitness has two components: the ability to ___ and the ability to ___.",
  "a": "survive; reproduce.",
  "check": [["survive", "survival"], ["reproduce", "reproduction"]] }
```

Note the `a` field spells out both answers in order, separated by a semicolon. That is
what the student sees on reveal, so it has to read as a complete answer on its own.

## Short-answer rubrics are checkable claims

A `short` card is self-scored, so the rubric is doing all the work. Write each bullet
as something a student can hold their own answer against and mark yes or no. Bullets
that merely restate the model answer give them nothing to check.

```jsonc
// Weak - not checkable
"rubric": ["Explains framing well", "Mentions the three types"]

// Strong - each line is a yes/no
"rubric": [
  "Diagnostic = defines the problem and assigns blame",
  "Prognostic = proposes the solution or strategy",
  "Motivational = supplies the call to action and urgency"
]
```

Three to six bullets is the working range. Fewer and the student cannot tell a partial
answer from a complete one; more and they stop reading.

## How much to write

From the shipped decks: a 5-topic course carries ~715 cards (roughly 60% `keyterm`,
25% `fill`, 10% `short`) plus ~145 quiz items. A lighter 13-topic course carries ~100.
Neither number is a target - they reflect how much material each course actually has.

Useful anchors:

- **Every term the course defined explicitly** deserves a `keyterm` card. This is the
  bulk of the deck and the cheapest to write well.
- **Every relationship the course emphasized** - cause and effect, two-part
  distinctions, ordered processes - deserves a `fill` card.
- **Every question the course signposted as exam-style** deserves a `short` card.

Prefer coverage of what was actually taught over volume. Padding a thin lecture up to
some card count means inventing content, which is the one failure a student cannot
detect from inside the app.

## Reuse across CARDS, QUIZ and EXAMS

It is fine, and normal in the existing decks, for a quiz item to restate a card. They
serve different modes: cards drive spaced review, the quiz is a cumulative shuffle, and
exams simulate a paper. Keep the wording close so a student recognises the same fact,
but do copy the whole item - each collection is read independently and they do not
share `check` arrays.

## Before you finish

Run the validator, and read its warnings rather than just its exit code:

```bash
python3 .claude/skills/studyhub-deck/scripts/validate_deck.py data/<course>__<exam>.json
```

Then spot-check two or three items by hand. Reading a card as a student - blank in the
right place, answer unambiguous, synonyms covered - catches the quality problems that
no schema check can.
