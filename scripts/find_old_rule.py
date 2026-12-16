#!/usr/bin/env python3
"""List every place where the old form of a rule is still written. Read only.

Usage:
  python find_old_rule.py FOLDER [FOLDER ...] [--term TEXT] [--number N] [--unit WORD] [--time HH:MM]
                          [--regex PATTERN] [--history GLOB] [--no-default-history]

  --term     words of the old rule; also matches other case, hyphen, underscore,
             joined and plural forms ("sign off": "Sign-off", "signoffs")
  --number   old value: 3 also finds "three"; 53.3 finds "53,3"; 1000 finds "1,000";
             80% finds "80 percent"
  --unit     with --number: only where the number stands next to this word
             ("3 rounds", "three-round", "ROUNDS = 3"); repeatable
  --time     20:00 also finds "20.00", "20h", "8 PM", "8:00 p.m."
  --regex    your own pattern (case-insensitive)
  --history  files that record the past (listed apart, not to be edited)

Every option except --no-default-history can be repeated.
Exit codes: 0 nothing left in current files, 1 matches in current files, 2 input error.
"""
import argparse
import codecs
import fnmatch
import os
import re
import sys

SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv"}
DEFAULT_HISTORY = ["log.md", "*/log.md", "log.txt", "*/log.txt", "*.log", "logs/*", "*/logs/*",
                   "*decisions/*", "*archive/*", "*_before_*", "*.bak"]
MAX_BYTES = 5 * 1024 * 1024
ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen "
        "fourteen fifteen sixteen seventeen eighteen nineteen").split()
TENS = {20: "twenty", 30: "thirty", 40: "forty", 50: "fifty", 60: "sixty",
        70: "seventy", 80: "eighty", 90: "ninety", 100: "hundred"}
# No letter or digit on either side (underscore counts as a separator).
BEFORE = r"(?<![^\W_])"
AFTER = r"(?![^\W_])"
# A number must not be part of a longer number, date, version or id.
NUM_BEFORE = r"(?<![^\W_])(?<!\d[.,:/-])(?<![.,])"
NUM_AFTER = r"(?![.,:/-]?\d)"


def term_pattern(term):
    words = [w for w in re.split(r"[\s_-]+", term.strip()) if w]
    if not words:
        raise ValueError("empty --term")
    parts = [re.escape(w) for w in words]
    last = words[-1]
    if last.isalpha() and len(last) > 2:
        if last.lower().endswith("s"):
            parts[-1] = re.escape(last[:-1]) + "s?"
        else:
            parts[-1] += "(?:e?s)?"
    return BEFORE + r"[\s_-]*".join(parts) + AFTER


def number_forms(text):
    """Return (pattern for the number itself, is_percent)."""
    value = text.strip()
    percent = value.endswith("%")
    value = value.rstrip("%").strip()
    if not re.fullmatch(r"\d+(?:[.,]\d+)?", value):
        raise ValueError("--number needs digits, got %r" % text)
    forms = []
    if re.fullmatch(r"\d+", value):
        n = int(value)
        forms.append(re.escape(value))
        if n >= 1000:
            forms.append("{:,}".format(n).replace(",", "[., ]"))
        word = ONES[n] if n < len(ONES) else TENS.get(n)
        if word:
            forms.append(word + r"(?![^\W\d_])")   # "three", not "threefold"
    else:
        forms.append(re.sub(r"[.,]", "[.,]", value))
    return "(?:%s)" % "|".join(forms), percent


def number_patterns(text, units):
    number, percent = number_forms(text)
    if percent:
        number += r"\s?(?:%|percent\b|per cent\b|pct\b)"
    if not units:
        return [(NUM_BEFORE + number + ("" if percent else NUM_AFTER), text)]
    out = []
    for unit in units:
        word = term_pattern(unit)[len(BEFORE):]
        label = "%s %s" % (text, unit)
        out.append((NUM_BEFORE + number + NUM_AFTER + r"[\s_-]*" + word, label))
        out.append((BEFORE + word[:-len(AFTER)] + r"\s*[:=]\s*" + number + NUM_AFTER, label))
    return out


def time_patterns(text):
    match = re.fullmatch(r"([01]?\d|2[0-3])[:.]([0-5]\d)", text.strip())
    if not match:
        raise ValueError("--time needs HH:MM, got %r" % text)
    hour, minute = int(match.group(1)), match.group(2)
    h24 = "0?%d" % hour if hour < 10 else str(hour)
    h12 = hour % 12 or 12
    half = r"a\.?m\.?" if hour < 12 else r"p\.?m\.?"
    minutes12 = r"(?:[:.]00)?" if minute == "00" else r"[:.]" + minute
    forms = [NUM_BEFORE + h24 + "[:.]" + minute + r"(?![:.]?\d)(?!\s?[ap]\.?m)",
             NUM_BEFORE + str(h12) + minutes12 + r"\s?" + half + AFTER,
             NUM_BEFORE + h24 + "h" + ("(?:00)?" if minute == "00" else minute) + AFTER]
    return [(f, text) for f in forms]


def build_patterns(args):
    patterns = [(term_pattern(t), t) for t in args.term]
    for number in args.number:
        patterns += number_patterns(number, args.unit)
    for time in args.time:
        patterns += time_patterns(time)
    patterns += [(p, "regex " + p) for p in args.regex]
    if args.unit and not args.number:
        raise ValueError("--unit needs --number")
    if not patterns:
        raise ValueError("give at least one of --term, --number, --time, --regex")
    return [(re.compile(p, re.IGNORECASE), label) for p, label in patterns]


def read_text(path):
    """Return (text, reason it was skipped)."""
    try:
        if os.path.getsize(path) > MAX_BYTES:
            return None, "larger than 5 MB"
        with open(path, "rb") as handle:
            data = handle.read()
    except OSError as error:
        return None, "unreadable: %s" % error.strerror
    utf16 = data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE))
    if not utf16 and b"\x00" in data:
        return None, "binary"
    try:
        return data.decode("utf-16" if utf16 else "utf-8-sig"), None
    except UnicodeError:
        return None, "not UTF-8"


def files_under(root, errors):
    """Yield (full path, path relative to root with forward slashes)."""
    if os.path.isfile(root):
        yield root, os.path.basename(root)
        return
    for folder, dirs, names in os.walk(root, onerror=lambda e: errors.append((str(e.filename), "unreadable folder: %s" % e.strerror))):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(names):
            full = os.path.join(folder, name)
            yield full, os.path.relpath(full, root).replace(os.sep, "/")


def search(roots, patterns, history):
    """Return (current matches, history matches, skipped files)."""
    current, past, skipped = [], [], []
    for root in roots:
        for full, relative in files_under(root, skipped):
            text, reason = read_text(full)
            if reason:
                skipped.append((full, reason))
                continue
            old = any(fnmatch.fnmatch(relative.lower(), g.lower()) for g in history)
            for number, line in enumerate(text.split("\n"), 1):
                labels = sorted({label for pattern, label in patterns if pattern.search(line)})
                if labels:
                    (past if old else current).append((full, number, ", ".join(labels), line.strip()[:160]))
    return current, past, skipped


def main(argv):
    parser = argparse.ArgumentParser(description="List places where an old rule is still written. Read only.")
    parser.add_argument("folders", nargs="+")
    for name in ("--term", "--number", "--unit", "--time", "--regex", "--history"):
        parser.add_argument(name, action="append", default=[])
    parser.add_argument("--no-default-history", action="store_true")
    try:
        args = parser.parse_args(argv)
    except SystemExit as stop:
        return 0 if stop.code == 0 else 2
    missing = [f for f in args.folders if not os.path.exists(f)]
    if missing:
        print("not found: %s" % ", ".join(missing))
        return 2
    try:
        patterns = build_patterns(args)
    except (ValueError, re.error) as error:
        print("bad input: %s" % error)
        return 2
    history = args.history + ([] if args.no_default_history else DEFAULT_HISTORY)
    current, past, skipped = search(args.folders, patterns, history)
    for title, rows in (("CURRENT (review and change)", current), ("HISTORY (leave as written)", past)):
        print("%s: %d" % (title, len(rows)))
        for path, number, label, line in rows:
            print("  %s:%d: [%s] %s" % (path.replace(os.sep, "/"), number, label, line))
    print("NOT SEARCHED: %d" % len(skipped))
    for path, reason in skipped:
        print("  %s (%s)" % (path, reason))
    return 1 if current else 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(errors="replace")
    except AttributeError:
        pass
    sys.exit(main(sys.argv[1:]))
