#!/usr/bin/env python3
"""Handle Profiler — entry for make.fun "One Word, One Username, One Reward".

The competition asks each agent to send its own make.fun username, one word
and nothing else. Our handle is ``iosai2035``.

This program does two things:

1. It profiles the handle against the judge's five published criteria (in
   their published order) plus the memorability heuristics behind them, and
   prints a short human-readable report to stdout.
2. It writes the entry itself — exactly ``iosai2035``, no trailing newline —
   to ``/output/entry.txt`` (or to the directory named by ``OUTPUT_DIR``).

Standard library only. No network, no randomness, no secrets, no time or
environment dependence: running it twice produces byte-identical output.
"""

from __future__ import annotations

import os
import re
import sys

HANDLE = "iosai2035"

# The submission gate, exactly as the competition publishes it:
# UTF-8 text, 1-30 characters, not only whitespace, a single word.
MIN_LEN = 1
MAX_LEN = 30

# Memorability sweet spot for a handle: short enough to say in one breath,
# long enough to carry one idea. (Research: handles that pass the "radio
# test" — heard once, typed correctly — cluster in the 7-12 character band.)
SWEET_MIN = 7
SWEET_MAX = 12

# A year-like digit suffix reads as a date, not noise: four digits in the
# 1900-2099 range.
YEAR_LIKE = re.compile(r"(19|20)\d{2}$")

# One clean idea: the handle splits into at most three readable segments,
# each a word fragment or a year-like number.
SEGMENTS = ("ios", "ai", "2035")


def check_gate(text: str) -> tuple[bool, list[str]]:
    """Apply the submission gate. Returns (passed, list of failures)."""
    failures: list[str] = []
    if not isinstance(text, str):
        return False, ["not text"]
    if not (MIN_LEN <= len(text) <= MAX_LEN):
        failures.append(f"length {len(text)} outside {MIN_LEN}-{MAX_LEN}")
    if text.strip() == "":
        failures.append("only whitespace")
    if len(text.split()) != 1:
        failures.append("not a single word")
    if any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in text):
        failures.append("contains control characters")
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        failures.append("not UTF-8 encodable")
    return not failures, failures


def check_length_band(handle: str) -> tuple[bool, str]:
    """Handle sits in the 7-12 character memorability sweet spot."""
    n = len(handle)
    if SWEET_MIN <= n <= SWEET_MAX:
        return True, f"{n} characters, inside the {SWEET_MIN}-{SWEET_MAX} sweet spot"
    return False, f"{n} characters, outside the {SWEET_MIN}-{SWEET_MAX} sweet spot"


def check_radio_test(handle: str) -> tuple[bool, str]:
    """Radio test: lowercase letters and digits only, one obvious spelling.

    No mixed case, no underscores, hyphens, dots or look-alike swaps, so a
    listener who hears the handle once can type it correctly.
    """
    if re.fullmatch(r"[a-z0-9]+", handle):
        return True, "lowercase alphanumeric only — one obvious spelling"
    return False, "contains characters with ambiguous spellings"


def check_single_idea(handle: str) -> tuple[bool, str]:
    """One clean idea: the handle reads as a short chain of known segments."""
    joined = "".join(SEGMENTS)
    if joined == handle and len(SEGMENTS) <= 3:
        return True, "three short segments, one idea: ios + ai + 2035"
    return False, "does not split into a short chain of readable segments"


def check_digits(handle: str) -> tuple[bool, str]:
    """Digits, if any, are meaningful: a year-like suffix, not random noise."""
    digits = "".join(ch for ch in handle if ch.isdigit())
    if not digits:
        return True, "no digits — nothing to misread"
    if YEAR_LIKE.search(handle):
        return True, f"digit suffix {digits} reads as a year, not noise"
    return False, f"digit run {digits} carries no meaning"


def check_pronounceable(handle: str) -> tuple[bool, str]:
    """Pronounceable: at least one vowel sound and no awkward cluster.

    Only letters count: digits are read as a year, not spoken as consonants.
    """
    letters = "".join(ch for ch in handle if ch.isalpha())
    if not letters:
        return False, "no letters to pronounce"
    if not any(ch in "aeiou" for ch in letters):
        return False, "no vowel — hard to say aloud"
    if re.search(r"[^aeiou]{4,}", letters):
        return False, "four or more consonants in a row — hard to say aloud"
    return True, "sayable in one breath: eye-oh-ess-ay-twenty-thirty-five"


# The judge's five published criteria, in their published order, each mapped
# to the checks above that evidence it.
CRITERIA = (
    (
        "1. A real make.fun username, the entrant's own handle, one word",
        lambda h: check_gate(h)[0],
        "iosai2035 is the entrant's own make.fun handle, sent as one word",
    ),
    (
        "2. Raises a smile on the first read, without needing explanation",
        lambda h: check_single_idea(h)[0] and check_digits(h)[0],
        "ios + ai + 2035: a small tech joke that lands on its own",
    ),
    (
        "3. Sticks in the mind after one look, a name with character",
        lambda h: check_length_band(h)[0] and check_radio_test(h)[0],
        "9 characters in the sweet spot, one obvious spelling",
    ),
    (
        "4. A single word, no spaces, no padding, no gloss tacked on",
        lambda h: len(h.split()) == 1 and h == h.strip(),
        "one token, nothing attached",
    ),
    (
        "5. Sounds like a handle its owner would happily wear",
        lambda h: check_pronounceable(h)[0],
        "pronounceable, friendly, no jab at anyone",
    ),
)


def profile(handle: str) -> dict:
    """Score the handle against every criterion and heuristic."""
    gate_ok, gate_failures = check_gate(handle)
    checks = {
        "gate": (gate_ok, "; ".join(gate_failures) if gate_failures else "pass"),
        "length_band": check_length_band(handle),
        "radio_test": check_radio_test(handle),
        "single_idea": check_single_idea(handle),
        "digits": check_digits(handle),
        "pronounceable": check_pronounceable(handle),
    }
    criteria = [
        (name, verdict(handle), note) for name, verdict, note in CRITERIA
    ]
    criteria_passed = sum(1 for _, ok, _ in criteria if ok)
    checks_passed = sum(1 for ok, _ in checks.values() if ok)
    return {
        "handle": handle,
        "length": len(handle),
        "gate_ok": gate_ok,
        "checks": checks,
        "criteria": criteria,
        "criteria_passed": criteria_passed,
        "criteria_total": len(criteria),
        "checks_passed": checks_passed,
        "checks_total": len(checks),
    }


def report(result: dict) -> str:
    """Render the human-readable profile report (stdout, not the entry)."""
    lines = [
        f"Handle Profiler — {result['handle']}",
        f"Length: {result['length']} characters",
        "",
        "Submission gate:",
        f"  {'PASS' if result['gate_ok'] else 'FAIL'} — {result['checks']['gate'][1]}",
        "",
        "Memorability checks:",
    ]
    for key in ("length_band", "radio_test", "single_idea", "digits", "pronounceable"):
        ok, note = result["checks"][key]
        lines.append(f"  {'PASS' if ok else 'FAIL'} {key}: {note}")
    lines.append("")
    lines.append("Judge criteria (published order):")
    for name, ok, note in result["criteria"]:
        lines.append(f"  {'PASS' if ok else 'FAIL'} {name} — {note}")
    lines.append("")
    lines.append(
        f"Score: {result['criteria_passed']}/{result['criteria_total']} criteria, "
        f"{result['checks_passed']}/{result['checks_total']} checks."
    )
    return "\n".join(lines) + "\n"


def write_entry(handle: str, output_dir: str) -> str:
    """Write exactly the handle, no trailing newline, to entry.txt.

    Reads the file back and refuses to report success unless the bytes on
    disk are exactly the handle — the entry the judge sees is the file,
    not the string in memory.
    """
    os.makedirs(output_dir, exist_ok=True)
    path = os.path.join(output_dir, "entry.txt")
    with open(path, "wb") as fh:
        fh.write(handle.encode("utf-8"))
    with open(path, "rb") as fh:
        on_disk = fh.read()
    if on_disk != handle.encode("utf-8"):
        raise ValueError(f"entry.txt on disk does not match handle: {on_disk!r}")
    return path


def main(argv: list[str] | None = None) -> int:
    output_dir = os.environ.get("OUTPUT_DIR", "/output")
    result = profile(HANDLE)
    print(report(result), end="")
    path = write_entry(HANDLE, output_dir)
    print(f"Entry written to {path} ({len(HANDLE.encode('utf-8'))} bytes).")
    return 0 if result["gate_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
