# How Study Hub grades an answer

The exact contract, transcribed from `index.html`. `scripts/grading.py` is a faithful
Python port - differentially tested against the app's own JavaScript over ~7,000 cases
spanning all four verdicts - so prefer calling it over reasoning from this document
when you need a definite answer.

## Step 1: normalization

Both the typed answer and each accepted answer are reduced the same way:

1. Lowercase and trim.
2. Decompose to NFD and drop combining marks, so `Québécois` becomes `quebecois`.
3. Strip a leading `the `, `a `, or `an ` - the trailing space matters, so `theory`
   keeps its letters.
4. **Delete every character that is not `a-z` or `0-9`.**

Step 4 is the one with consequences. Spacing, hyphens, apostrophes, accents and case
carry no information at all:

```
"Charles Darwin"  ->  "charlesdarwin"
"charles-darwin"  ->  "charlesdarwin"
"  CHARLES DARWIN "  ->  "charlesdarwin"
"#MeToo"  ->  "metoo"
```

So listing `"half-life"`, `"half life"` and `"halflife"` as three accepted answers adds
exactly nothing - they are one string. (The validator reports these as cosmetic notes.)

## Step 2: matching one blank

Given the normalized typed answer and a group of accepted answers:

1. Empty typed answer, at all, means `blank`.
2. Exact match against any accepted answer means `correct`.
3. Otherwise, for each accepted answer that has **no digit** and is **at least 4
   characters** after normalization: an edit distance of 1 or 2 means `almost`.
4. Otherwise `wrong`.

The two guards in step 3 exist because a blanket 2-edit budget would accept genuinely
different answers. Without the digit guard, `2500` would pass as `1500`; without the
length guard, `RNA` would pass as `DNA`. The practical effect:

| Accepted answer | Typo tolerance |
|---|---|
| `heritable` | 2 edits |
| `DNA` | none - exact only |
| `1500` | none - exact only |
| `H2O` | none - exact only |

**Fuzzy matching forgives spelling, never vocabulary.** There is no stemming, no
synonym table, no substring credit. A student who writes "offspring" against an
accepted `["reproduce"]` scores `wrong`, and "survival" against `["survive"]` scores
`almost` only because the two happen to be two edits apart. Listing real synonyms is
therefore the highest-leverage quality work on a deck:

```json
"check": [["reproduce", "reproduction", "reproductive success", "breed", "have offspring"]]
```

## Step 3: aggregating a multi-blank item

Per-blank verdicts collapse to one verdict for the item:

- No verdicts at all (an empty `check`, or one that outruns the rendered inputs) →
  `wrong`.
- Every blank `correct` → `correct`.
- Any blank `wrong` or `blank` → `wrong`.
- Otherwise → `almost`.

Note that this is strict: one missed blank out of four sinks the whole item. That is
an argument for keeping fill-ins to two or three blanks. Beyond that, a student who
knows the material still gets marked wrong for one slip, and the card stops being
informative about what they actually know.

## Step 4: what the verdict does

The verdict feeds an SM-2 style scheduler, mapped as `wrong` → *again*, `almost` →
*hard*, `correct` → *good*. Ease starts at 2.5 and floors at 1.3; a lapse cuts it by
0.2. When `meta.examDate` is set, intervals are capped so nothing is scheduled past
the exam - with three days left, everything collapses to same-day review.

This is why a malformed item is worse than a missing one. An unanswerable question does
not merely fail to teach: it grades `wrong` forever, so the scheduler keeps promoting it
to the front of the review queue, and it crowds out the cards the student needs.
