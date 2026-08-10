"""Faithful Python port of Study Hub's answer grader.

Every function here mirrors the minified implementation in index.html. If the app's
grader ever changes, this file is what has to change with it -- the validator and any
authoring tool should reason about answers through this module rather than
re-deriving the rules, so there is exactly one place where the contract lives.

Mapping to the bundle's minified names, so the port stays auditable:
    op  -> strip_leading_article
    os  -> normalize
    sp  -> levenshtein
    E1  -> grade_blank
    Eu  -> aggregate
    dp  -> count_blanks
"""

import re
import unicodedata

BLANK = "___"

# A blank's verdict, worst to best. The app renders these as colours on the input.
VERDICT_BLANK = "blank"
VERDICT_WRONG = "wrong"
VERDICT_ALMOST = "almost"
VERDICT_CORRECT = "correct"

_ARTICLE_RE = re.compile(r"^(the|a|an)\s+", re.IGNORECASE)
_NON_ALNUM_RE = re.compile(r"[^a-z0-9]")


def strip_leading_article(text):
    """Drop a leading "the "/"a "/"an ", matching the app's /^(the|a|an)\\s+/i.

    The trailing whitespace requirement matters: it runs before punctuation is
    stripped, so "the cell" loses its article but "theory" keeps its letters.
    """
    return _ARTICLE_RE.sub("", text)


def normalize(value):
    """Reduce an answer to the form the app actually compares.

    Lowercase, strip accents, drop a leading article, then delete everything that
    is not a letter or digit. Spacing, hyphens and punctuation therefore carry no
    meaning at all -- "Charles Darwin", "charles-darwin" and "CharlesDarwin" are
    one and the same string by the time they are compared.
    """
    if value is None:
        return ""
    text = str(value).lower().strip()
    text = unicodedata.normalize("NFD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = strip_leading_article(text)
    return _NON_ALNUM_RE.sub("", text)


def levenshtein(a, b):
    """Standard edit distance, same dynamic-programming shape as the app's."""
    if not a:
        return len(b)
    if not b:
        return len(a)
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        current = [i]
        for j, cb in enumerate(b, start=1):
            current.append(
                min(
                    previous[j] + 1,
                    current[j - 1] + 1,
                    previous[j - 1] + (0 if ca == cb else 1),
                )
            )
        previous = current
    return previous[len(b)]


def is_fuzzy_eligible(accepted):
    """Whether an accepted answer can earn "almost" on a near miss.

    The app only fuzzy-matches answers that have no digit and are at least four
    normalized characters long. Both guards exist to stop short or numeric answers
    from accepting a genuinely different answer: with a 2-edit budget, "1500" would
    swallow "2500" and "DNA" would swallow "RNA".
    """
    return not re.search(r"\d", accepted) and len(accepted) >= 4


def grade_blank(typed, accepted_answers):
    """Grade one blank against its list of accepted answers."""
    candidate = normalize(typed)
    if not candidate:
        return VERDICT_BLANK
    for accepted in accepted_answers:
        if normalize(accepted) == candidate:
            return VERDICT_CORRECT
    for accepted in accepted_answers:
        norm = normalize(accepted)
        if is_fuzzy_eligible(norm) and 0 < levenshtein(candidate, norm) <= 2:
            return VERDICT_ALMOST
    return VERDICT_WRONG


def aggregate(verdicts):
    """Collapse per-blank verdicts into the verdict for the whole item.

    Note the asymmetry that makes empty input dangerous: an item that produces no
    verdicts at all scores "wrong", and a single blank or wrong drags the whole
    item down regardless of how many other blanks were right.
    """
    if not verdicts:
        return VERDICT_WRONG
    if all(v == VERDICT_CORRECT for v in verdicts):
        return VERDICT_CORRECT
    if any(v in (VERDICT_WRONG, VERDICT_BLANK) for v in verdicts):
        return VERDICT_WRONG
    return VERDICT_ALMOST


def count_blanks(question):
    """How many ___ placeholders a question has, i.e. how many inputs it renders."""
    return str(question or "").count(BLANK)


def simulate(item, typed_answers):
    """Replay how the app would render and grade an item.

    The app builds its input array from the *question* (one box per ___) but drives
    grading from the *check* array, reading answers positionally. Reproducing both
    halves here is what lets the validator catch items where those two disagree --
    a mismatch is invisible in the JSON but fatal in the browser.

    Returns (rendered_input_count, per_blank_verdicts, overall_verdict).
    """
    rendered = count_blanks(item.get("q"))
    boxes = [""] * rendered
    for i, answer in enumerate(typed_answers):
        if i < rendered:
            boxes[i] = answer
    verdicts = [
        grade_blank(boxes[i] if i < len(boxes) else "", group)
        for i, group in enumerate(item.get("check") or [])
    ]
    return rendered, verdicts, aggregate(verdicts)
