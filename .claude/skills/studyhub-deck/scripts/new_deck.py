#!/usr/bin/env python3
"""Scaffold a Study Hub deck and register it in manifest.json.

    python3 .claude/skills/studyhub-deck/scripts/new_deck.py \
        --course psyc1010 --exam final \
        --title "PSYC1010 -- Introduction to Psychology" \
        --name "Cumulative Final"

Writes data/<course>__<exam>.json containing one worked example of every item type
and adds the course/exam to manifest.json. The app discovers decks only through the
manifest, so a deck file that is not registered there is invisible no matter how
well-formed it is -- doing both halves in one command is the point of this script.

Use --register-only when the deck file already exists and just needs wiring up.
"""

import argparse
import json
import re
import sys
from pathlib import Path

# Reused from the shipped decks so a new course looks native next to the old ones.
TOPIC_PALETTE = [
    "#E8B04B", "#8FCB6B", "#5BD4C4", "#C98BDB", "#EF6F6C", "#E88C7D", "#6FA8DC",
    "#7FB77E", "#D8A657", "#B39DDB", "#E57373", "#4DB6AC", "#F0A868",
]

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")


def skeleton(course, exam, name):
    """A minimal deck that already passes validation.

    Every placeholder is a real, gradeable item rather than empty scaffolding, so
    the deck can be opened in the app immediately and the author can see what each
    field turns into before replacing them.
    """
    category = "Example category"
    return {
        "meta": {"course": course, "exam": exam, "name": name, "examDate": ""},
        "TOPICS": [{"key": 1, "label": "1 - Example topic", "color": TOPIC_PALETTE[0]}],
        "PARTS": [{"key": "slides", "label": "Lecture"}],
        "CATEGORIES": [category],
        "CAT_COLOR": {category: TOPIC_PALETTE[0]},
        "CAT_TOPIC": {category: 1},
        "CARDS": [
            {
                "cat": category,
                "type": "keyterm",
                "part": "slides",
                "q": "The term for a placeholder example is ___.",
                "a": "example",
                "check": [["example", "placeholder"]],
                "topic": 1,
                "id": "ex1",
            },
            {
                "cat": category,
                "type": "fill",
                "part": "slides",
                "q": "A deck needs both ___ and ___ before the app will show it.",
                "a": "a data file; a manifest entry",
                "check": [["data file", "deck file"], ["manifest entry", "manifest"]],
                "topic": 1,
                "id": "ex2",
            },
            {
                "cat": category,
                "type": "short",
                "part": "slides",
                "q": "Explain what this placeholder card is for.",
                "a": "It shows the shape of a short-answer card: a model answer in 'a', "
                     "and a 'rubric' array of the points a student should self-check against.",
                "rubric": [
                    "Short-answer cards are self-scored, not auto-graded",
                    "'a' holds the model answer",
                    "'rubric' lists the points to check for",
                ],
                "topic": 1,
                "id": "ex3",
            },
        ],
        "QUIZ": [
            {
                "kind": "fill",
                "q": "Quiz items look like cards but carry no id and no part, only a ___.",
                "a": "topic",
                "check": [["topic", "topic key", "topic number"]],
                "topic": 1,
            }
        ],
        "EXAMS": {"pmt1": [], "pmt2": [], "pfinal": []},
        "QUIZ_TITLES": {
            "quiz": "Practice quiz",
            "pmt1": "Practice Midterm 1",
            "pmt2": "Practice Midterm 2",
            "pfinal": "Practice Final Exam",
        },
    }


def register(manifest_path, course, exam, title, name, data_rel, store, exam_date, force):
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    else:
        manifest = {"courses": []}
    manifest.setdefault("courses", [])

    entry = {
        "id": exam,
        "name": name,
        "data": data_rel,
        "store": store,
        "examDate": exam_date,
    }

    course_row = next((c for c in manifest["courses"] if c.get("id") == course), None)
    if course_row is None:
        manifest["courses"].append({"id": course, "name": title, "exams": [entry]})
        action = f"added course {course!r} with exam {exam!r}"
    else:
        course_row.setdefault("exams", [])
        existing = next((e for e in course_row["exams"] if e.get("id") == exam), None)
        if existing is not None:
            if not force:
                raise SystemExit(
                    f"manifest already lists {course}/{exam}; pass --force to overwrite that entry"
                )
            course_row["exams"][course_row["exams"].index(existing)] = entry
            action = f"replaced exam {exam!r} on existing course {course!r}"
        else:
            course_row["exams"].append(entry)
            action = f"added exam {exam!r} to existing course {course!r}"
        if title and course_row.get("name") != title:
            course_row["name"] = title

    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return action


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--course", required=True, help="course slug, e.g. psyc1010 (lowercase, no spaces)")
    ap.add_argument("--exam", default="final", help="exam slug, e.g. final or midterm1 (default: final)")
    ap.add_argument("--title", required=True, help="course name shown on the hub, e.g. 'PSYC1010 -- Intro to Psychology'")
    ap.add_argument("--name", default=None, help="exam name shown on the hub (default: 'Cumulative Final')")
    ap.add_argument("--exam-date", default="", help="ISO date of the exam, e.g. 2026-04-14 (default: empty)")
    ap.add_argument("--root", type=Path, default=Path.cwd(), help="repository root (default: cwd)")
    ap.add_argument("--register-only", action="store_true", help="only touch manifest.json; do not write a deck file")
    ap.add_argument("--force", action="store_true", help="overwrite an existing deck file or manifest entry")
    args = ap.parse_args()

    for label, value in (("course", args.course), ("exam", args.exam)):
        if not SLUG_RE.match(value):
            raise SystemExit(f"--{label} must be lowercase letters, digits, '-' or '_' (got {value!r})")

    name = args.name or "Cumulative Final"
    data_rel = f"data/{args.course}__{args.exam}.json"
    data_path = args.root / data_rel
    manifest_path = args.root / "manifest.json"
    store = f"study_{args.course}_{args.exam}_v1"

    if not args.register_only:
        if data_path.exists() and not args.force:
            raise SystemExit(f"{data_path} already exists; pass --force to overwrite it")
        data_path.parent.mkdir(parents=True, exist_ok=True)
        deck = skeleton(args.course, args.exam, name)
        data_path.write_text(json.dumps(deck, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote {data_path}")
    elif not data_path.exists():
        print(f"warning: {data_path} does not exist yet", file=sys.stderr)

    action = register(
        manifest_path, args.course, args.exam, args.title, name, data_rel, store, args.exam_date, args.force
    )
    print(f"manifest.json: {action}")
    print(f"progress will be stored under localStorage key {store!r}")
    print("\nNext: replace the placeholder content, then run")
    print(f"  python3 .claude/skills/studyhub-deck/scripts/validate_deck.py {data_rel}")


if __name__ == "__main__":
    main()
