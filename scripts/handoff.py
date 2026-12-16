#!/usr/bin/env python3
"""Write and check the handoff note one agent session leaves for the next.

  python handoff.py new NOTE [--root DIR] [--since HOURS]
  python handoff.py check NOTE [--root DIR]
  python handoff.py unlogged [--root DIR] [--log FILE] [--work DIR] [--days 14]

new       write an empty note; --since lists files changed in the last HOURS
check     read the note and report what would mislead the next session
unlogged  work folders that are newer than the last log line that names them

Exit codes: 0 clean, 1 findings, 2 input error.
"""
import argparse
import datetime
import os
import re
import sys
import time

SECTIONS = ["Done", "Not finished", "Open decisions", "Waiting for approval",
            "Decisions made for the user", "Files", "Last commands", "Models used",
            "Background processes", "Next step"]
HINTS = {
    "Done": "what was finished, one line each",
    "Not finished": "what was started and is not complete",
    "Open decisions": "questions with no answer yet",
    "Waiting for approval": "paid, published or irreversible actions that were NOT run",
    "Decisions made for the user": "one line each, with 'because'",
    "Files": "one path in backticks per line, then what changed",
    "Last commands": "commands the next session may need again",
    "Models used": "which model did which part",
    "Background processes": "anything still running, and its state",
    "Next step": "one single line",
}
SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv"}
STALE_TOLERANCE = 2.0   # seconds
NONE_LINE = re.compile(r"^(?:[-*]\s*)?none\.?$", re.I)


class InputError(Exception):
    pass


def template(title, files):
    lines = ["# Handoff: %s" % title, "",
             "Date: %s" % datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), ""]
    for name in SECTIONS:
        lines.append("## %s" % name)
        if name == "Files" and files:
            lines += ["- `%s` <what changed>" % f for f in files]
        else:
            lines.append("<%s, or 'none'>" % HINTS[name])
        lines.append("")
    return "\n".join(lines)


def recent_files(root, hours):
    limit = time.time() - hours * 3600
    found = []
    for folder, dirs, names in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
        for name in sorted(names):
            path = os.path.join(folder, name)
            try:
                if not name.startswith(".") and os.path.getmtime(path) >= limit:
                    found.append(os.path.relpath(path, root).replace(os.sep, "/"))
            except OSError:
                continue
    return found


def parse(text):
    """{section title: [content lines]}; lines inside code fences are kept as content."""
    sections, current, fenced = {}, None, False
    for line in text.split("\n"):
        stripped = line.strip()
        if stripped.startswith("```"):
            fenced = not fenced
        heading = None if fenced else re.match(r"##\s+(.+?)\s*#*$", stripped)
        if heading:
            name = heading.group(1).strip().lower()
            current = next((s for s in SECTIONS if s.lower() == name), None)
            if current:
                sections.setdefault(current, [])
        elif current and stripped:
            sections[current].append(stripped)
    return sections


def placeholders(text):
    """Unfilled template text. Code spans and fences are left alone."""
    text = re.sub(r"(?ms)^\s*```.*?^\s*```", "", text)
    text = re.sub(r"`[^`\n]*`", "", text)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    return re.findall(r"<(?!https?:|mailto:)[^<>\n]{2,100}>|\bTODO\b|\bTBD\b|\bFIXME\b", text)


def check(note, root):
    """[(rule id, message)]"""
    if not os.path.isfile(note):
        raise InputError("no such note: %s" % note)
    if not os.path.isdir(root):
        raise InputError("not a folder: %s" % root)
    try:
        with open(note, encoding="utf-8-sig") as handle:
            text = handle.read().replace("\r\n", "\n")
    except (OSError, UnicodeError) as error:
        raise InputError("cannot read %s: %s" % (note, error))
    sections = parse(text)
    out = []
    for name in SECTIONS:
        if name not in sections:
            out.append(("H01", "missing section: %s" % name))
        elif not sections[name]:
            out.append(("H02", "empty section (write 'none'): %s" % name))
    for found in placeholders(text):
        out.append(("H03", "unfilled placeholder: %s" % found))
    written = os.path.getmtime(note)
    for line in sections.get("Files", []):
        if NONE_LINE.match(line):
            continue
        match = re.search(r"`([^`\n]+)`", line)
        if not match:
            out.append(("H04", "file line without a path in backticks: %s" % line[:80]))
            continue
        path = match.group(1)
        full = path if os.path.isabs(path) else os.path.join(root, path)
        if not os.path.exists(full):
            out.append(("H04", "listed file does not exist: %s" % path))
        elif os.path.isfile(full) and os.path.getmtime(full) > written + STALE_TOLERANCE:
            out.append(("H05", "changed after the note was written: %s" % path))
    step = sections.get("Next step", [])
    if len(step) > 1:
        out.append(("H06", "next step must be one line, found %d" % len(step)))
    for line in sections.get("Decisions made for the user", []):
        if line.startswith(("-", "*")) and not NONE_LINE.match(line) \
                and not re.search(r"\bbecause\b|\breason:", line, re.I):
            out.append(("H07", "decision without a reason: %s" % line[:80]))
    return out


def unlogged(root, log, work_dirs, days):
    """[(folder, newest file day, last logged day or None, newest file)]"""
    log_path = log if os.path.isabs(log) else os.path.join(root, log)
    if not os.path.isfile(log_path):
        raise InputError("no log file: %s (use --log)" % log_path)
    if not any(os.path.isdir(os.path.join(root, w)) for w in work_dirs):
        raise InputError("none of the work folders exists: %s (use --work)" % ", ".join(work_dirs))
    with open(log_path, encoding="utf-8-sig", errors="replace") as handle:
        lines = handle.read().splitlines()
    oldest = datetime.date.today() - datetime.timedelta(days=days)
    missing = []
    for work in work_dirs:
        base = os.path.join(root, work)
        if not os.path.isdir(base):
            continue
        for name in sorted(os.listdir(base)):
            folder = os.path.join(base, name)
            if not os.path.isdir(folder) or name.startswith(("_", ".")):
                continue
            newest = None
            for current, dirs, names in os.walk(folder):
                dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
                for file_name in names:
                    if file_name.lower().endswith((".md", ".txt")):
                        path = os.path.join(current, file_name)
                        stamp = os.path.getmtime(path)
                        if newest is None or stamp > newest[0]:
                            newest = (stamp, path)
            if not newest:
                continue
            day = datetime.date.fromtimestamp(newest[0])
            if day < oldest:
                continue
            wanted = re.compile(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])", re.I)
            logged = [m.group(1) for line in lines
                      for m in [re.match(r"(?:-\s*)?(\d{4}-\d{2}-\d{2})", line)]
                      if m and wanted.search(line)]
            last = max(logged) if logged else None
            if last is None or last < day.isoformat():
                missing.append(("%s/%s" % (work.strip("/\\"), name), day.isoformat(), last,
                                os.path.relpath(newest[1], root).replace(os.sep, "/")))
    return missing


def main(argv):
    parser = argparse.ArgumentParser(prog="handoff.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("new", help="write an empty handoff note")
    p.add_argument("note")
    p.add_argument("--root", default=".", help="project folder (default: current)")
    p.add_argument("--since", type=float, metavar="HOURS", help="list files changed in the last HOURS")
    p.add_argument("--title", default="project", help="title of the note")
    p = sub.add_parser("check", help="check a handoff note")
    p.add_argument("note")
    p.add_argument("--root", default=".", help="folder the file paths are relative to")
    p = sub.add_parser("unlogged", help="find work that was never logged")
    p.add_argument("--root", default=".")
    p.add_argument("--log", default="log.md", help="log file (default log.md)")
    p.add_argument("--work", action="append", default=[], help="work folder (default outputs), repeatable")
    p.add_argument("--days", type=int, default=14)
    try:
        args = parser.parse_args(argv)
    except SystemExit as stop:
        return 0 if stop.code == 0 else 2
    try:
        if args.command == "new":
            if os.path.exists(args.note):
                raise InputError("%s already exists; choose a new name, do not overwrite a handoff" % args.note)
            if not os.path.isdir(args.root):
                raise InputError("not a folder: %s" % args.root)
            files = recent_files(args.root, args.since) if args.since else []
            os.makedirs(os.path.dirname(os.path.abspath(args.note)), exist_ok=True)
            with open(args.note, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(template(args.title, files))
            print("Written: %s (%d file(s) listed). Fill it in, then run check." % (args.note, len(files)))
            return 0
        if args.command == "check":
            findings = check(args.note, args.root)
            for rule_id, message in findings:
                print("%s %s" % (rule_id, message))
            print("RESULT: %s" % ("handoff note is ready" if not findings else "%d problem(s)" % len(findings)))
            return 1 if findings else 0
        missing = unlogged(args.root, args.log, args.work or ["outputs"], args.days)
        for folder, day, last, newest in missing:
            print("MISSING  %s | newest file %s | last log %s | %s" % (folder, day, last or "never", newest))
        print("RESULT: %d folder(s) with work that the log does not mention" % len(missing))
        return 1 if missing else 0
    except InputError as error:
        print("error: %s" % error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    sys.exit(main(sys.argv[1:]))
