#!/usr/bin/env python3
"""Create a small made-up project to try both tools on.

It holds a handoff note with mistakes, a rule written in several places (the old send
time 20:00) and a work folder that never reached the log.

  python make_demo_project.py FOLDER     FOLDER must not exist yet or be empty
"""
import argparse
import os
import sys
import time

FILES = {
    "prompts/evening-report.md": "# Evening report\n\nSend the report at 20:00.\n",
    "scripts/send.py": "SEND_AT = '8 PM'\n",
    "docs/checklist.md": "- [ ] report is out by 20.00\n",
    "decisions/send-time.md": "# Send time\n\nWe chose 20:00.\n",
    "log.md": "# Log\n\n- 2026-01-05 | send time set to 20:00\n",
    "outputs/weekly-summary/draft.md": "# Draft\n\nNumbers collected, text not written.\n",
}

NOTE = """# Handoff: weekly summary

Date: 2026-01-05 18:00

## Done
- Collected the numbers for the weekly summary

## Not finished
- Text of the summary

## Open decisions
- Should the report go out on Fridays too?

## Waiting for approval
- Sending the test email (not sent)

## Decisions made for the user
- Kept the old subject line

## Files
- `outputs/weekly-summary/draft.md` numbers added
- `outputs/weekly-summary/chart.png` new chart

## Last commands
- `python scripts/send.py --dry-run`

## Models used
<which model did which part, or 'none'>

## Background processes

## Next step
Write the text of the summary.
"""


def write(root, relative, text):
    path = os.path.join(root, relative)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def build(root):
    for relative, text in FILES.items():
        write(root, relative, text)
    write(root, "HANDOFF.md", NOTE)
    # the draft was saved again after the note was written
    past = time.time() - 600
    os.utime(os.path.join(root, "HANDOFF.md"), (past, past))


def main():
    parser = argparse.ArgumentParser(description="Create a made-up demo project.")
    parser.add_argument("folder")
    folder = parser.parse_args().folder
    if os.path.exists(folder) and (not os.path.isdir(folder) or os.listdir(folder)):
        print("error: %s exists and is not an empty folder" % folder, file=sys.stderr)
        return 2
    build(folder)
    print("Demo project created: %s" % folder)
    return 0


if __name__ == "__main__":
    sys.exit(main())
