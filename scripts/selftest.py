#!/usr/bin/env python3
"""Selftest for handoff.py, then the selftest of find_old_rule.py.

Run: python -I -X utf8 scripts/selftest.py      Exit 0 = all cases passed.
Writes only to temporary folders.
"""
import contextlib
import datetime
import io
import os
import re
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import handoff              # noqa: E402
import make_demo_project    # noqa: E402

CASES = []

GOOD = """# Handoff: demo

Date: 2026-01-05 18:00

## Done
- one thing

## Not finished
none

## Open decisions
- none

## Waiting for approval
none

## Decisions made for the user
- picked CSV because the reader uses a spreadsheet

## Files
- `notes/a.txt` edited

## Last commands
- `python tool.py <input>`

## Models used
none

## Background processes
none

## Next step
Run the report.
"""


def case(name, ok):
    CASES.append((name, bool(ok)))


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = handoff.main(argv)
    return code, out.getvalue(), err.getvalue()


def write(root, relative, text, age=0):
    path = os.path.join(root, relative)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    if age:
        stamp = time.time() - age
        os.utime(path, (stamp, stamp))
    return path


def rules_for(note_text, file_age=3600):
    with tempfile.TemporaryDirectory() as root:
        write(root, "notes/a.txt", "a\n", age=file_age)
        note = write(root, "HANDOFF.md", note_text, age=1800)
        return {r for r, _ in handoff.check(note, root)}


def changed(old, new):
    assert old in GOOD, old
    return GOOD.replace(old, new, 1)


case("a good note has no findings", rules_for(GOOD) == set())
BROKEN = [
    ("H01", "missing section", changed("## Open decisions\n- none\n", "")),
    ("H02", "empty section", changed("## Not finished\nnone\n", "## Not finished\n\n")),
    ("H03", "placeholder", changed("- one thing", "- <what was finished>")),
    ("H03", "TODO word", changed("- one thing", "- TODO")),
    ("H04", "missing file", changed("`notes/a.txt`", "`notes/gone.txt`")),
    ("H04", "file without backticks", changed("`notes/a.txt`", "notes/a.txt")),
    ("H06", "two next steps", changed("Run the report.", "Run the report.\nThen send it.")),
    ("H07", "decision without reason", changed(" because the reader uses a spreadsheet", "")),
]
for rule_id, name, text in BROKEN:
    case("%s reports %s" % (rule_id, name), rule_id in rules_for(text))
case("H05 reports a file changed after the note", "H05" in rules_for(GOOD, file_age=60))
covered = {rule_id for rule_id, _, _ in BROKEN} | {"H05"}
case("every rule H01-H07 has a broken case", covered == {"H0%d" % n for n in range(1, 8)})
case("a heading inside a code fence is not a section",
     "H01" in rules_for(changed("## Open decisions\n- none\n", "```\n## Open decisions\n```\n")))

with tempfile.TemporaryDirectory() as root:
    write(root, "src/new.txt", "x\n")
    write(root, "src/old.txt", "x\n", age=7 * 3600)
    write(root, ".git/index", "x\n")
    note = os.path.join(root, "notes", "HANDOFF.md")
    code, _, _ = run(["new", note, "--root", root, "--since", "2"])
    with open(note, encoding="utf-8") as handle:
        text = handle.read()
    case("new writes a note with recent files only",
         code == 0 and "`src/new.txt`" in text and "old.txt" not in text and ".git" not in text)
    case("an untouched new note does not pass", run(["check", note, "--root", root])[0] == 1)
    case("new refuses to overwrite", run(["new", note, "--root", root])[0] == 2)
    good = write(root, "OK.md", GOOD.replace("`notes/a.txt`", "`src/old.txt`"))
    code, out, _ = run(["check", good, "--root", root])
    case("check exits 0 for a ready note", code == 0 and "ready" in out)
    case("check of a missing note exits 2", run(["check", os.path.join(root, "no.md")])[0] == 2)
    case("check with a missing root exits 2", run(["check", good, "--root", os.path.join(root, "no")])[0] == 2)

with tempfile.TemporaryDirectory() as root:
    today = datetime.date.today().isoformat()
    write(root, "outputs/report-a/draft.md", "x\n")
    for name, line, expected in (("old line", "- 2000-01-01 | report-a |", 1),
                                 ("similar folder name", "- %s | report-a-2 |" % today, 1),
                                 ("path in today's line", "- %s | outputs/report-a/draft.md" % today, 0),
                                 ("line without dash", "%s | report-a" % today, 0)):
        write(root, "log.md", line + "\n")
        case("unlogged: %s" % name, run(["unlogged", "--root", root])[0] == expected)
    write(root, "outputs/report-a/draft.md", "x\n", age=40 * 86400)
    write(root, "log.md", "# Log\n")
    case("unlogged: old work is left out", run(["unlogged", "--root", root])[0] == 0)
    case("unlogged: --days widens the window", run(["unlogged", "--root", root, "--days", "60"])[0] == 1)
    case("unlogged: missing log exits 2", run(["unlogged", "--root", root, "--log", "no.md"])[0] == 2)
    case("unlogged: missing work folder exits 2", run(["unlogged", "--root", root, "--work", "no"])[0] == 2)

with tempfile.TemporaryDirectory() as root:
    target = os.path.join(root, "demo")
    make_demo_project.build(target)
    found = {r for r, _ in handoff.check(os.path.join(target, "HANDOFF.md"), target)}
    case("demo note shows its planted mistakes", found == {"H02", "H03", "H04", "H05", "H07"})
    case("demo has unlogged work", run(["unlogged", "--root", target])[0] == 1)

other = subprocess.run([sys.executable, "-B", "-I", "-X", "utf8", os.path.join(HERE, "selftest_find_old_rule.py")],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
match = re.search(r"SELFTEST \w+ (\d+)/(\d+)", other.stdout)
other_passed, other_total = (int(match.group(1)), int(match.group(2))) if match else (0, 1)

passed = sum(ok for _, ok in CASES)
for name, ok in CASES:
    if not ok:
        print("FAIL: " + name)
if other.returncode or other_passed != other_total:
    print(other.stdout + other.stderr)
all_ok = passed == len(CASES) and other_passed == other_total and other.returncode == 0
print("handoff.py %d/%d, find_old_rule.py %d/%d" % (passed, len(CASES), other_passed, other_total))
print("SELFTEST %s %d/%d" % ("OK" if all_ok else "FAIL", passed + other_passed, len(CASES) + other_total))
sys.exit(0 if all_ok else 1)
