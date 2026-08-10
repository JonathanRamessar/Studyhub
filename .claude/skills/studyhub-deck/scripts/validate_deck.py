#!/usr/bin/env python3
"""Validate a Study Hub deck against what index.html will actually do with it.

Run this on every deck before shipping it:

    python3 .claude/skills/studyhub-deck/scripts/validate_deck.py data/mycourse__final.json

Exit code is 0 when there are no errors (warnings alone still pass), 1 otherwise.

The checks are grouped into three passes, in order of how expensive they are to
discover by hand:

  1. Shape       -- required keys, types, and the lookup tables lining up.
  2. References  -- every cat/topic/part on a card resolves to a declared one.
  3. Answerability -- the pass that earns this script its keep. It replays the
     app's real render-and-grade path over every item: if a student typed the
     canonical answer, would the app say "correct"? Anything that fails that is
     a question no one can ever get right, and nothing about the JSON looks
     wrong when you read it.
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from grading import (  # noqa: E402
    VERDICT_CORRECT,
    count_blanks,
    is_fuzzy_eligible,
    normalize,
    simulate,
)

TOP_LEVEL_KEYS = [
    "meta", "CARDS", "QUIZ", "EXAMS", "CATEGORIES",
    "CAT_COLOR", "TOPICS", "CAT_TOPIC", "PARTS", "QUIZ_TITLES",
]
CARD_TYPES = {"keyterm", "fill", "short"}
ITEM_KINDS = {"fill", "short"}
# The app reads exactly these three exam slots; anything else is silently dropped.
EXAM_SLOTS = ["pmt1", "pmt2", "pfinal"]
HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")


class Report:
    """Three levels, because they call for three different reactions.

    error -- the app will misbehave; fix before shipping.
    warn  -- probably not what you meant, worth a look.
    note  -- stylistic tidying only. These run into the hundreds on a real deck,
             so they are summarised as a count and only listed under --verbose.
             Burying two real errors under 400 cosmetic lines is how a validator
             stops being read at all.
    """

    def __init__(self):
        self.errors = []
        self.warnings = []
        self.notes = []

    def error(self, where, message):
        self.errors.append((where, message))

    def warn(self, where, message):
        self.warnings.append((where, message))

    def note(self, where, message):
        self.notes.append((where, message))

    @property
    def ok(self):
        return not self.errors


def _is_list_of_str(value):
    return isinstance(value, list) and all(isinstance(x, str) for x in value)


def check_shape(deck, rep):
    for key in TOP_LEVEL_KEYS:
        if key not in deck:
            rep.error("top-level", f"missing required key {key!r}")

    meta = deck.get("meta")
    if not isinstance(meta, dict):
        rep.error("meta", "must be an object")
    else:
        for field in ("course", "exam", "name"):
            if not meta.get(field):
                rep.error("meta", f"{field!r} must be a non-empty string")
        if "examDate" not in meta:
            rep.warn("meta", "no 'examDate' key; use \"\" when the date is unknown")

    topics = deck.get("TOPICS")
    if not isinstance(topics, list) or not topics:
        rep.error("TOPICS", "must be a non-empty array")
        topics = []
    seen = set()
    for i, topic in enumerate(topics):
        at = f"TOPICS[{i}]"
        if not isinstance(topic, dict):
            rep.error(at, "must be an object with key/label/color")
            continue
        if "key" not in topic:
            rep.error(at, "missing 'key'")
        elif topic["key"] in seen:
            rep.error(at, f"duplicate topic key {topic['key']!r}")
        else:
            seen.add(topic["key"])
        if not topic.get("label"):
            rep.error(at, "missing 'label'")
        if not HEX_COLOR.match(str(topic.get("color", ""))):
            rep.error(at, "'color' must be a #rrggbb hex string")

    parts = deck.get("PARTS")
    if not isinstance(parts, list) or not parts:
        rep.error("PARTS", "must be a non-empty array")
        parts = []
    seen = set()
    for i, part in enumerate(parts):
        at = f"PARTS[{i}]"
        if not isinstance(part, dict):
            rep.error(at, "must be an object with key/label")
            continue
        if "key" not in part:
            rep.error(at, "missing 'key'")
        elif part["key"] in seen:
            rep.error(at, f"duplicate part key {part['key']!r}")
        else:
            seen.add(part["key"])
        if not part.get("label"):
            rep.error(at, "missing 'label'")

    cats = deck.get("CATEGORIES")
    if not _is_list_of_str(cats) or not cats:
        rep.error("CATEGORIES", "must be a non-empty array of strings")
        cats = []
    if len(set(cats)) != len(cats):
        dupes = {c for c in cats if cats.count(c) > 1}
        rep.error("CATEGORIES", f"duplicate entries: {sorted(dupes)}")

    # Both maps are keyed by category name; the app looks up colours and topic
    # ownership by that string, so a missing key means an uncoloured, unfilterable
    # category rather than a crash -- easy to miss without a check.
    topic_keys = {t.get("key") for t in topics if isinstance(t, dict)}
    for name, table in (("CAT_COLOR", deck.get("CAT_COLOR")), ("CAT_TOPIC", deck.get("CAT_TOPIC"))):
        if not isinstance(table, dict):
            rep.error(name, "must be an object keyed by category name")
            continue
        for cat in cats:
            if cat not in table:
                rep.error(name, f"no entry for category {cat!r}")
        for extra in set(table) - set(cats):
            rep.warn(name, f"entry {extra!r} is not in CATEGORIES and will be ignored")
    if isinstance(deck.get("CAT_COLOR"), dict):
        for cat, colour in deck["CAT_COLOR"].items():
            if not HEX_COLOR.match(str(colour)):
                rep.error("CAT_COLOR", f"{cat!r}: {colour!r} is not a #rrggbb hex string")
    if isinstance(deck.get("CAT_TOPIC"), dict):
        for cat, topic in deck["CAT_TOPIC"].items():
            if cat in cats and topic not in topic_keys:
                rep.error("CAT_TOPIC", f"{cat!r} points at topic {topic!r}, which is not in TOPICS")

    exams = deck.get("EXAMS")
    if not isinstance(exams, dict):
        rep.error("EXAMS", "must be an object (use {} if there are no practice exams)")
    else:
        for slot in exams:
            if slot not in EXAM_SLOTS:
                rep.warn("EXAMS", f"slot {slot!r} is never read by the app; use one of {EXAM_SLOTS}")

    titles = deck.get("QUIZ_TITLES")
    if not isinstance(titles, dict):
        rep.error("QUIZ_TITLES", "must be an object")
    else:
        if not titles.get("quiz"):
            rep.warn("QUIZ_TITLES", "no 'quiz' title; the tab will fall back to \"Practice quiz\"")
        if isinstance(exams, dict):
            for slot, items in exams.items():
                if items and not titles.get(slot):
                    rep.warn("QUIZ_TITLES", f"no title for {slot!r}; the tab will be labelled {slot!r}")

    return topic_keys, seen, set(cats)


def check_cards(deck, topic_keys, part_keys, cats, rep):
    cards = deck.get("CARDS")
    if not isinstance(cards, list) or not cards:
        rep.error("CARDS", "must be a non-empty array")
        return

    cat_topic = deck.get("CAT_TOPIC") if isinstance(deck.get("CAT_TOPIC"), dict) else {}
    ids = {}
    for i, card in enumerate(cards):
        at = f"CARDS[{i}]"
        if not isinstance(card, dict):
            rep.error(at, "must be an object")
            continue
        label = card.get("id") or f"index {i}"
        at = f"CARDS[{i}] (id={label})"

        card_id = card.get("id")
        if not isinstance(card_id, str) or not card_id.strip():
            rep.error(at, "'id' must be a non-empty string")
        elif card_id in ids:
            # Progress is stored per id, so duplicates make two cards share one
            # scheduling record and overwrite each other's review history.
            rep.error(at, f"duplicate id, already used by CARDS[{ids[card_id]}]")
        else:
            ids[card_id] = i

        card_type = card.get("type")
        if card_type not in CARD_TYPES:
            rep.error(at, f"'type' must be one of {sorted(CARD_TYPES)}, got {card_type!r}")

        if card.get("cat") not in cats:
            rep.error(at, f"'cat' {card.get('cat')!r} is not listed in CATEGORIES")
        if card.get("topic") not in topic_keys:
            rep.error(at, f"'topic' {card.get('topic')!r} is not a key in TOPICS")
        if card.get("part") not in part_keys:
            rep.error(at, f"'part' {card.get('part')!r} is not a key in PARTS")

        # The topic filter reads card.topic while the category chips are grouped by
        # CAT_TOPIC. If they disagree, a card vanishes when its own category is on.
        owner = cat_topic.get(card.get("cat"))
        if owner is not None and card.get("topic") != owner:
            rep.error(
                at,
                f"topic {card.get('topic')!r} disagrees with CAT_TOPIC[{card.get('cat')!r}] = {owner!r}",
            )

        if not str(card.get("q") or "").strip():
            rep.error(at, "'q' must be a non-empty string")
        if not str(card.get("a") or "").strip():
            rep.error(at, "'a' must be a non-empty string (it is the revealed answer)")

        _check_answerable(at, card, card_type, rep, is_card=True)


def check_items(deck, rep):
    """QUIZ and EXAMS entries: same answer model as cards, leaner metadata."""
    groups = [("QUIZ", deck.get("QUIZ"))]
    exams = deck.get("EXAMS")
    if isinstance(exams, dict):
        groups.extend((f"EXAMS.{slot}", items) for slot, items in exams.items())

    for name, items in groups:
        if items is None:
            continue
        if not isinstance(items, list):
            rep.error(name, "must be an array")
            continue
        for i, item in enumerate(items):
            at = f"{name}[{i}]"
            if not isinstance(item, dict):
                rep.error(at, "must be an object")
                continue
            kind = item.get("kind")
            if kind not in ITEM_KINDS:
                rep.error(at, f"'kind' must be one of {sorted(ITEM_KINDS)}, got {kind!r}")
            if not str(item.get("q") or "").strip():
                rep.error(at, "'q' must be a non-empty string")
            if not str(item.get("a") or "").strip():
                rep.error(at, "'a' must be a non-empty string")
            if "id" in item:
                rep.warn(at, "'id' is unused here; only CARDS carry ids")
            _check_answerable(at, item, kind, rep, is_card=False)


def _check_answerable(at, item, kind, rep, is_card):
    """The core check: can a student actually score this item?"""
    question = str(item.get("q") or "")
    blanks = count_blanks(question)
    check = item.get("check")

    if kind == "short":
        # Short answers are self-scored against a rubric, so they carry no check
        # array and must not render inputs.
        if blanks:
            rep.error(at, f"short-answer items must not contain '___' (found {blanks})")
        if check:
            rep.error(at, "short-answer items must not have a 'check' array")
        rubric = item.get("rubric")
        if rubric is None:
            rep.warn(at, "no 'rubric'; the reveal panel has nothing to self-score against")
        elif not _is_list_of_str(rubric) or not rubric:
            rep.error(at, "'rubric' must be a non-empty array of strings")
        return

    if kind not in ITEM_KINDS and kind not in CARD_TYPES:
        return  # type/kind already reported

    if not isinstance(check, list) or not check:
        rep.error(at, "'check' must be a non-empty array of accepted-answer groups")
        return

    # This is the invariant that the whole format hangs on. The app renders one
    # input per '___' but grades by walking 'check' positionally, so the two counts
    # have to agree. They are declared in different places, which is exactly why
    # they drift.
    if blanks == 0:
        rep.error(
            at,
            "question has no '___' so the app renders no input box, yet 'check' expects "
            f"{len(check)} answer(s) -- this item is unanswerable and always scores wrong. "
            "Rewrite it as a sentence with a blank.",
        )
    elif len(check) > blanks:
        rep.error(
            at,
            f"{blanks} blank(s) but {len(check)} check group(s); the extra group(s) read an "
            "input that is never rendered, so the item always scores wrong",
        )
    elif len(check) < blanks:
        rep.error(
            at,
            f"{blanks} blank(s) but only {len(check)} check group(s); the trailing blank(s) "
            "are never graded, so a student can leave them empty and still score correct",
        )

    for gi, group in enumerate(check):
        gat = f"{at} check[{gi}]"
        if not _is_list_of_str(group) or not group:
            rep.error(gat, "must be a non-empty array of accepted-answer strings")
            continue
        norms = []
        for accepted in group:
            norm = normalize(accepted)
            if not norm:
                rep.error(gat, f"accepted answer {accepted!r} normalizes to empty and can never match")
                continue
            if norm in norms:
                # Spelling out "half-life", "half life" and "halflife" is the most
                # common redundancy in hand-written decks: punctuation and spacing
                # are stripped before comparison, so all three are one string.
                rep.note(gat, f"accepted answer {accepted!r} differs from another only in punctuation/spacing")
            norms.append(norm)
        # A key term genuinely has one name, so only nudge for synonyms where a
        # student is being asked to phrase an idea rather than name a thing.
        if kind == "fill" and len(group) == 1 and norms and is_fuzzy_eligible(norms[0]):
            rep.note(
                gat,
                "only one accepted phrasing; consider adding synonyms, since the grader "
                "matches near-spellings but never synonyms",
            )
        if norms and not any(is_fuzzy_eligible(n) for n in norms):
            rep.note(
                gat,
                "every accepted answer is numeric or under 4 characters, so typo tolerance "
                "is off for this blank and only an exact match counts",
            )

    # Round trip: type the first accepted answer into each blank and confirm the app
    # would say "correct". This catches anything the structural rules above missed.
    if blanks and len(check) == blanks:
        typed = [group[0] if _is_list_of_str(group) and group else "" for group in check]
        _, verdicts, overall = simulate(item, typed)
        if overall != VERDICT_CORRECT:
            failed = [i for i, v in enumerate(verdicts) if v != VERDICT_CORRECT]
            rep.error(
                at,
                f"round-trip failed: typing the canonical answers scores {overall!r} "
                f"(blank(s) {failed} did not match)",
            )


def validate(deck):
    rep = Report()
    topic_keys, part_keys, cats = check_shape(deck, rep)
    check_cards(deck, topic_keys, part_keys, cats, rep)
    check_items(deck, rep)
    return rep


def summarize(deck):
    cards = deck.get("CARDS") or []
    counts = {}
    for card in cards:
        if isinstance(card, dict):
            counts[card.get("type")] = counts.get(card.get("type"), 0) + 1
    parts = [f"{n} {t}" for t, n in sorted(counts.items())]
    exams = deck.get("EXAMS") or {}
    exam_bits = [f"{slot} {len(items)}" for slot, items in exams.items() if items]
    line = f"{len(cards)} cards ({', '.join(parts) or 'none'})"
    line += f", {len(deck.get('QUIZ') or [])} quiz"
    if exam_bits:
        line += f", exams: {', '.join(exam_bits)}"
    return line


def _signature(message):
    """Collapse a message to its shape so repeats of one mistake group together."""
    return re.sub(r"\d+", "#", message)


def _emit(kind, findings, limit):
    """Print findings, folding repeats of the same mistake into one block.

    A malformed generator can produce the same error hundreds of times; printing
    every line buries the two or three distinct problems that actually need fixing.
    """
    groups = {}
    for where, message in findings:
        groups.setdefault(_signature(message), []).append((where, message))
    for group in groups.values():
        for where, message in group[:limit]:
            print(f"  {kind}  {where}: {message}")
        if len(group) > limit:
            rest = ", ".join(w for w, _ in group[limit : limit + 8])
            more = "" if len(group) <= limit + 8 else ", ..."
            print(f"  {kind}  ... and {len(group) - limit} more like this: {rest}{more}")


def main():
    ap = argparse.ArgumentParser(description="Validate a Study Hub deck JSON file.")
    ap.add_argument("paths", nargs="+", type=Path, help="deck JSON file(s) to check")
    ap.add_argument("--quiet", action="store_true", help="only print errors, not warnings")
    ap.add_argument("--verbose", action="store_true", help="also list the cosmetic notes")
    ap.add_argument(
        "--limit",
        type=int,
        default=3,
        help="how many examples to show per repeated finding (default 3, 0 for all)",
    )
    args = ap.parse_args()
    limit = args.limit if args.limit > 0 else 10**9

    failed = False
    for path in args.paths:
        print(f"\n=== {path}")
        try:
            deck = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            print("  ERROR  file not found")
            failed = True
            continue
        except json.JSONDecodeError as exc:
            print(f"  ERROR  invalid JSON: {exc}")
            failed = True
            continue

        rep = validate(deck)
        print(f"  {summarize(deck)}")
        _emit("ERROR", rep.errors, limit)
        if not args.quiet:
            _emit("WARN ", rep.warnings, limit)
            if rep.notes:
                if args.verbose:
                    _emit("NOTE ", rep.notes, limit)
                else:
                    print(f"  NOTE   {len(rep.notes)} cosmetic note(s); re-run with --verbose to list them")

        tally = f"{len(rep.errors)} error(s), {len(rep.warnings)} warning(s), {len(rep.notes)} note(s)"
        if rep.ok:
            print(f"  PASS   {tally}")
        else:
            print(f"  FAIL   {tally}")
            failed = True

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
