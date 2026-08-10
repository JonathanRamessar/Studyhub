#!/usr/bin/env python3
"""Self-test for the deck validator and the grading port.

    python3 .claude/skills/studyhub-deck/scripts/selftest.py

Two things are being pinned down here. First, that the Python grader still agrees
with the app's JavaScript on the behaviours the authoring rules depend on -- if
someone edits index.html's grader, these are the assertions that should start
failing. Second, that every failure mode the validator claims to catch is actually
caught, so the "PASS" it prints on a real deck means something.
"""

import sys
from copy import deepcopy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from grading import aggregate, grade_blank, normalize, simulate  # noqa: E402
from new_deck import skeleton  # noqa: E402
from validate_deck import validate  # noqa: E402

failures = []


def check(label, actual, expected):
    if actual != expected:
        failures.append(f"{label}: expected {expected!r}, got {actual!r}")


def expect_error(label, mutate):
    """Assert that mutating a known-good deck produces at least one error."""
    deck = skeleton("test", "final", "Test")
    mutate(deck)
    rep = validate(deck)
    if rep.ok:
        failures.append(f"{label}: expected an error, deck validated clean")
    return rep


# --- the grader agrees with the app ------------------------------------------

check("normalize strips punctuation", normalize("Charles-Darwin!"), "charlesdarwin")
check("normalize strips spacing", normalize("  charles   darwin "), "charlesdarwin")
check("normalize strips accents", normalize("Québécois"), "quebecois")
check("normalize strips leading article", normalize("the cell"), "cell")
check("normalize keeps embedded article letters", normalize("theory"), "theory")

check("exact match", grade_blank("Charles Darwin", ["charles darwin"]), "correct")
check("punctuation is irrelevant", grade_blank("charles-darwin", ["Charles Darwin"]), "correct")
check("one typo is almost", grade_blank("darwn", ["darwin"]), "almost")
check("two typos is still almost", grade_blank("drwn", ["darwin"]), "almost")
check("three typos is wrong", grade_blank("drw", ["darwin"]), "wrong")
check("synonyms are never inferred", grade_blank("offspring", ["reproduce"]), "wrong")
check("empty input is blank", grade_blank("", ["darwin"]), "blank")
# Both guards on fuzzy matching matter: without them a 2-edit budget would let a
# near-miss answer count as almost-right when it is a different fact entirely.
check("digits disable fuzzy matching", grade_blank("2500", ["1500"]), "wrong")
check("short answers disable fuzzy matching", grade_blank("RNA", ["DNA"]), "wrong")

check("all correct aggregates correct", aggregate(["correct", "correct"]), "correct")
check("any blank aggregates wrong", aggregate(["correct", "blank"]), "wrong")
check("any wrong aggregates wrong", aggregate(["almost", "wrong"]), "wrong")
check("almost survives alone", aggregate(["correct", "almost"]), "almost")
check("no verdicts aggregates wrong", aggregate([]), "wrong")

# The three render/grade mismatches the validator exists to catch, proven against
# the simulation rather than asserted in prose.
_, _, overall = simulate({"q": "No blank here.", "check": [["darwin"]]}, ["Charles Darwin"])
check("a question with no blank cannot be answered", overall, "wrong")

_, _, overall = simulate({"q": "One ___ here.", "check": [["a"], ["b"]]}, ["a", "b"])
check("more check groups than blanks always scores wrong", overall, "wrong")

_, _, overall = simulate({"q": "Two ___ and ___.", "check": [["a"]]}, ["a", ""])
check("fewer check groups than blanks leaves a blank ungraded", overall, "correct")

_, _, overall = simulate({"q": "Two ___ and ___.", "check": [["a"], ["b"]]}, ["a", "b"])
check("matched blanks and groups grade correctly", overall, "correct")

# --- the validator catches what it claims to ---------------------------------

rep = validate(skeleton("test", "final", "Test"))
if not rep.ok:
    failures.append(f"scaffold should validate clean, got: {rep.errors}")
if rep.notes:
    failures.append(f"scaffold should have no cosmetic notes, got: {rep.notes}")


def _first_fill(deck):
    return next(c for c in deck["CARDS"] if c["type"] == "fill")


expect_error("question with no blank", lambda d: _first_fill(d).update(q="No blank at all."))
expect_error("check longer than blanks", lambda d: _first_fill(d).update(check=[["a"], ["b"], ["c"]]))
expect_error("check shorter than blanks", lambda d: _first_fill(d).update(check=[["a"]]))
expect_error("empty check group", lambda d: _first_fill(d).update(check=[[], ["b"]]))
expect_error(
    "accepted answer that normalizes to nothing",
    lambda d: _first_fill(d).update(check=[["!!!"], ["b"]]),
)
expect_error("duplicate card id", lambda d: d["CARDS"].append(deepcopy(d["CARDS"][0])))
expect_error("category not in CATEGORIES", lambda d: d["CARDS"][0].update(cat="Nope"))
expect_error("topic not in TOPICS", lambda d: d["CARDS"][0].update(topic=99))
expect_error("part not in PARTS", lambda d: d["CARDS"][0].update(part="nope"))
expect_error("card topic disagreeing with CAT_TOPIC", lambda d: d["CAT_TOPIC"].update({"Example category": 2}))
expect_error("category missing a colour", lambda d: d["CAT_COLOR"].clear())
expect_error("bad hex colour", lambda d: d["TOPICS"][0].update(color="red"))
expect_error("unknown card type", lambda d: d["CARDS"][0].update(type="trivia"))
expect_error("unknown quiz kind", lambda d: d["QUIZ"][0].update(kind="essay"))
expect_error("short answer containing a blank", lambda d: d["CARDS"][2].update(q="Explain ___."))
expect_error("short answer carrying a check array", lambda d: d["CARDS"][2].update(check=[["x"]]))
expect_error("short answer with an empty rubric", lambda d: d["CARDS"][2].update(rubric=[]))
expect_error("missing revealed answer", lambda d: d["CARDS"][0].update(a=""))
expect_error("missing top-level key", lambda d: d.pop("TOPICS"))

# --- report -------------------------------------------------------------------

if failures:
    print(f"FAILED ({len(failures)})")
    for line in failures:
        print(f"  - {line}")
    sys.exit(1)
print("all self-tests passed")
