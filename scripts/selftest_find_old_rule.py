#!/usr/bin/env python3
"""Selftest for find_old_rule.py.

Run: python -I -X utf8 scripts/selftest_find_old_rule.py   (selftest.py runs it too)
Exit 0 = all cases passed, 1 = failed.
All examples are made up. Writes only to a temporary folder.
"""
import contextlib
import importlib.util
import io
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("find_old_rule", str(HERE / "find_old_rule.py"))
F = importlib.util.module_from_spec(spec)
spec.loader.exec_module(F)

CASES = []


def case(name, ok):
    CASES.append((name, bool(ok)))


def hit(patterns, line):
    return any(re.search(p, line, re.IGNORECASE) for p, _ in patterns)


def variants(name, patterns, yes, no):
    for line in yes:
        case("%s finds %r" % (name, line), hit(patterns, line))
    for line in no:
        case("%s ignores %r" % (name, line), not hit(patterns, line))


variants("term", [(F.term_pattern("sign off"), "t")],
         ["needs sign off", "Sign-Off first", "the signoff", "two sign_offs", "SIGN OFF."],
         ["signed offer", "design office", "resign off"])
variants("plural term", [(F.term_pattern("reviews"), "t")], ["one review", "two reviews"], ["preview"])
variants("number", F.number_patterns("3", []),
         ["at most 3.", "Three tries", "limit: 3", "(3)", "3, then stop"],
         ["30 tries", "13", "v3", "R03", "3.5 hours", "1.3", "2026-03-3", "12:3", "threefold"])
variants("number with unit", F.number_patterns("3", ["round"]),
         ["3 rounds", "three-round limit", "MAX_ROUNDS = 3", "round: three", "3round"],
         ["3 files", "13 rounds", "rounds = 30", "3 roundabouts", "surround: 3"])
variants("decimal", F.number_patterns("53.3", []), ["53.3 s", "53,3 s"], ["53.35", "153.3", "53"])
variants("thousands", F.number_patterns("1000", []), ["1000 words", "1,000 words", "1.000", "1 000"], ["10000", "21,000"])
variants("percent", F.number_patterns("80%", []), ["80%", "80 %", "80 percent", "80 per cent", "80 pct"], ["80 files", "180%"])
variants("time", F.time_patterns("20:00"),
         ["at 20:00.", "20.00", "8 PM", "8pm", "8:00 p.m.", "20h", "20h00"],
         ["8:00 AM", "18:00", "20:30", "2000", "120:00", "20:00:15", "8 pmx"])
variants("morning time", F.time_patterns("09:30"), ["9:30", "09:30", "9:30 am", "9h30"], ["9:30 pm", "19:30", "9:00"])


def run(argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        code = F.main(argv)
    return code, out.getvalue()


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp) / "project"
    files = {
        "prompt.md": "Title\nSend the report at 20:00.\n",
        "tool.py": "SEND_AT = '8 PM'\n",
        "decisions/send-time.md": "We chose 20:00.\n",
        "log.md": "20:00 set\n",
        "tool_before_time_2026-01-01.py": "SEND_AT = '20:00'\n",
        ".git/config": "20:00\n",
    }
    for name, content in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    (root / "image.bin").write_bytes(b"\x00\x01 20:00")
    (root / "old.txt").write_bytes("20:00 café".encode("latin-1"))
    (root / "wide.txt").write_bytes("at 20:00".encode("utf-16"))
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}

    current, past, skipped = F.search([str(root)], F.build_patterns(
        type("A", (), {"term": [], "number": [], "unit": [], "time": ["20:00"], "regex": []})), F.DEFAULT_HISTORY)
    names = sorted((Path(p).relative_to(root).as_posix(), n) for p, n, _, _ in current)
    case("current matches with line numbers", names == [("prompt.md", 2), ("tool.py", 1), ("wide.txt", 1)])
    case("history kept apart", sorted(Path(p).name for p, _, _, _ in past)
         == ["log.md", "send-time.md", "tool_before_time_2026-01-01.py"])
    case("skipped files are reported", sorted(Path(p).name for p, _ in skipped) == ["image.bin", "old.txt"])
    case("tool changes nothing", before == {p: p.read_bytes() for p in root.rglob("*") if p.is_file()})

    code, text = run([str(root), "--time", "20:00"])
    case("exit 1 with current matches", code == 1 and "prompt.md:2:" in text)
    code, text = run([str(root), "--term", "no such rule"])
    case("exit 0 when nothing is left", code == 0 and "CURRENT (review and change): 0" in text)
    code, _ = run([str(root / "decisions"), str(root / "log.md"), "--time", "20:00", "--history", "*.md"])
    case("exit 0 when only history matches", code == 0)
    code, text = run([str(root / "prompt.md"), "--regex", r"report\s+at"])
    case("single file and regex", code == 1 and "prompt.md:2:" in text)
    case("exit 2 without a search", run([str(root)])[0] == 2)
    case("exit 2 for unit without number", run([str(root), "--term", "x", "--unit", "day"])[0] == 2)
    case("exit 2 for bad time", run([str(root), "--time", "25:00"])[0] == 2)
    case("exit 2 for bad number", run([str(root), "--number", "three"])[0] == 2)
    case("exit 2 for bad regex", run([str(root), "--regex", "("])[0] == 2)
    case("exit 2 for missing folder", run([str(root / "none"), "--term", "x"])[0] == 2)

passed = sum(ok for _, ok in CASES)
for name, ok in CASES:
    if not ok:
        print("FAIL: " + name)
print("SELFTEST %s %d/%d" % ("OK" if passed == len(CASES) else "FAIL", passed, len(CASES)))
sys.exit(0 if passed == len(CASES) else 1)
