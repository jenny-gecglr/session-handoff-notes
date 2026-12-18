# session-handoff-notes

<img src="assets/banner.jpg" alt="session-handoff-notes" width="770">

**End a session with a checked handoff note, and find every place an old rule is still written.**

*Python CLI and Claude Code skill*

Two scripts: one writes and checks the note an agent session leaves for the next one, the other lists every file where a rule you just changed is still written, in any of its spellings. Neither changes your files: `new` creates one note and never overwrites.

A handoff note that looked finished, checked on the demo project:

```
H02 empty section (write 'none'): Background processes
H03 unfilled placeholder: <which model did which part, or 'none'>
H05 changed after the note was written: outputs/weekly-summary/draft.md
H04 listed file does not exist: outputs/weekly-summary/chart.png
H07 decision without a reason: - Kept the old subject line
RESULT: 5 problem(s)
```

The same project after "send the report earlier than 20:00" was decided:

```
CURRENT (review and change): 3
  demo-project/docs/checklist.md:1: [20:00] - [ ] report is out by 20.00
  demo-project/prompts/evening-report.md:3: [20:00] Send the report at 20:00.
  demo-project/scripts/send.py:1: [20:00] SEND_AT = '8 PM'
HISTORY (leave as written): 2
  demo-project/log.md:3: [20:00] - 2026-01-05 | send time set to 20:00
  demo-project/decisions/send-time.md:3: [20:00] We chose 20:00.
NOT SEARCHED: 0
```

**Needs:** Python 3. No third-party packages and no network access.

![License: MIT](https://img.shields.io/badge/License-MIT-green.svg) ![Claude Code skill](https://img.shields.io/badge/Claude%20Code-skill-582377.svg) ![Language: Python](https://img.shields.io/badge/language-Python-1F3026.svg)

## Try it on a demo project

The first command builds a small project with mistakes on purpose, the second checks its handoff note:

```bash
git clone https://github.com/jenny-gecglr/session-handoff-notes
cd session-handoff-notes
python -B -X utf8 scripts/make_demo_project.py demo-project
python -B -X utf8 scripts/handoff.py check demo-project/HANDOFF.md --root demo-project
```

```
Demo project created: demo-project
H02 empty section (write 'none'): Background processes
```

The other four problems shown above follow, and the check exits with code 1. Two more commands on the same project:

```bash
python -B -X utf8 scripts/find_old_rule.py demo-project --time 20:00
python -B -X utf8 scripts/handoff.py unlogged --root demo-project
```

The first prints the second block above. The second reports the work folder that has no log line. Both exit with code 1.

## Options

| Command or option | What it does |
|---|---|
| `handoff.py new NOTE --root DIR --since HOURS --title T` | Write an empty note, listing recently changed files. Never overwrites |
| `handoff.py check NOTE --root DIR` | Run H01 to H07. File paths are relative to `DIR` |
| `handoff.py unlogged --root DIR --log FILE --work DIR --days N` | Work folders whose newest `.md` or `.txt` file is newer than their last log line (defaults: `log.md`, `outputs`, 14) |
| `find_old_rule.py FOLDER...` | List where an old rule is still written. Read only |
| `--term TEXT` | Words, also matching case, hyphen, underscore, joined and plural forms |
| `--number N` | 3 also finds "three", 53.3 finds "53,3", 80% finds "80 percent" |
| `--unit WORD` | With `--number`: only next to this word |
| `--time HH:MM` | 20:00 also finds 20.00, 20h, 8 PM, 8:00 p.m. |
| `--regex PATTERN` | Your own pattern |
| `--history GLOB` | Files that record the past, listed apart (added to the defaults) |
| `--no-default-history` | Turn the default history patterns off |

Exit codes for all commands: 0 clean, 1 findings, 2 input error.

## Use it as a Claude Code skill

```
git clone https://github.com/jenny-gecglr/session-handoff-notes ~/.claude/skills/session-handoff-notes
```

Say "wrap up the session" or "from now on we send at 18:00". The skill runs the scripts and asks before it writes or changes anything.

## Why this exists

A new agent session knows only what was written down. A summary typed in a hurry names a file that does not exist, skips what is still waiting for approval, or describes a file that was changed afterwards. A rule changed in one place stays alive in a script, a checklist or a skill, often written another way: `20:00` in one file is `8 PM` in the next. Both are cheap to check with a script and expensive to find out later.

## How it works

Closing a session:

```mermaid
%%{init: {"theme":"base","themeVariables":{"fontFamily":"Georgia, serif","primaryColor":"#1F3026","primaryTextColor":"#C7B3A3","primaryBorderColor":"#8F8E66","lineColor":"#8F8E66","edgeLabelBackground":"#1F3026","tertiaryTextColor":"#C7B3A3"}}}%%
flowchart LR
    N["handoff.py new"]:::cTool --> F["Agent fills the sections"]:::cBase
    F --> C["handoff.py check"]:::cTool
    C -- "problems" --> F
    C -- "ready" --> A{"Record it in the log?"}:::cGate
    A --> U["handoff.py unlogged"]:::cTool
    U --> R["Next session reads note and log"]:::cOut
    classDef cBase fill:#1F3026,stroke:#8F8E66,color:#C7B3A3,stroke-width:1.5px
    classDef cGate fill:#582377,stroke:#A3787B,color:#E6D9CC,stroke-width:1.5px
    classDef cTool fill:#C7B3A3,stroke:#8F8E66,color:#1D0C15,stroke-width:1.5px
    classDef cOut fill:#77732C,stroke:#C7B3A3,color:#F2E8DD,stroke-width:1.5px
```

Changing a rule:

```mermaid
%%{init: {"theme":"base","themeVariables":{"fontFamily":"Georgia, serif","primaryColor":"#1F3026","primaryTextColor":"#C7B3A3","primaryBorderColor":"#8F8E66","lineColor":"#8F8E66","edgeLabelBackground":"#1F3026","tertiaryTextColor":"#C7B3A3"}}}%%
flowchart LR
    D["Decision in one sentence"]:::cBase --> S["find_old_rule.py"]:::cTool
    S --> L["Current list, history list, not searched"]:::cOut
    L --> A{"You approve the changes"}:::cGate
    A --> E["Back up, change, record"]:::cBase
    E --> S
    classDef cBase fill:#1F3026,stroke:#8F8E66,color:#C7B3A3,stroke-width:1.5px
    classDef cGate fill:#582377,stroke:#A3787B,color:#E6D9CC,stroke-width:1.5px
    classDef cTool fill:#C7B3A3,stroke:#8F8E66,color:#1D0C15,stroke-width:1.5px
    classDef cOut fill:#77732C,stroke:#C7B3A3,color:#F2E8DD,stroke-width:1.5px
```

The note checks:

| Rule | Reports |
|---|---|
| H01 | A section is missing |
| H02 | A section is empty (write `none` when there is nothing) |
| H03 | A `<placeholder>`, `TODO`, `TBD` or `FIXME` is left |
| H04 | A listed file does not exist, or its path is not in backticks |
| H05 | A listed file changed after the note was written |
| H06 | "Next step" is more than one line |
| H07 | A decision made for the user has no reason |

The sections are: Done, Not finished, Open decisions, Waiting for approval, Decisions made for the user, Files, Last commands, Models used, Background processes, Next step.

## What makes it different

- The handoff note is checked, not only written. A missing file or a later edit is reported.
- "Waiting for approval" is its own required section, so a paid or publishing step is not quietly picked up by the next session.
- The rule search starts from the old rule, not from a list of files someone remembers, and knows that one rule is written in several ways.
- History is shown but kept apart from what should change.

## How it compares

| Approach | Where it is stronger | Where this one differs |
|---|---|---|
| Built-in context compaction or session resume | Automatic, keeps far more detail of the conversation | A short file you can read, check and hand to another tool or person |
| A free-form "summarize the session" prompt | No setup, adapts to anything | Fixed sections and seven checks |
| `grep` or your editor's search | Faster, searches any file type, better for one exact string | Generates the other spellings of a number or time and separates history |
| Task trackers | Better for many people and long backlogs | Only the state one session leaves for the next |

## Requirements

| Tool | Needed for | How to get it |
|---|---|---|
| Python 3 | Both scripts | python.org or your package manager |
| Claude Code, or another agent that reads `SKILL.md` | Only to use it as a skill | Anthropic |

## Test it yourself

```
python -B -I -X utf8 scripts/selftest.py
```

Expected last lines:

```
handoff.py 28/28, find_old_rule.py 88/88
SELFTEST OK 116/116
```

## FAQ

**Does it change my files?**
`find_old_rule.py`, `check` and `unlogged` only read. `new` creates one note and refuses to overwrite.

**Which files count as history?**
By default `log.md`, `log.txt`, `*.log`, anything under `logs/`, `decisions/` or `archive/`, names containing `_before_`, and `.bak` files, matched against the path inside the folder you pass.

**H05 fires right after I cloned or checked out the project.**
It compares file times, and a checkout sets them again. Check notes in the working copy where they were written.

**The rule was reworded. Will the search find it?**
Only with a term that appears in the other wording. Pass more than one `--term`.

## Limitations

- Developed and run on Windows 11 with Python 3.12.
- Tested with the selftest and the generated demo project.
- `check` judges form. It cannot know whether "Done" is true.
- H05 relies on file modification times. Only listed files are compared, not folders.
- The rule search matches by line and by text: wrapped phrases, paraphrases and translations are missed.
- Number words are English, zero to nineteen, the tens and hundred. A time without minutes is found as `8 PM` or `20h`, not as a bare `20`.
- Only UTF-8 and UTF-16 (with a byte order mark) text up to 5 MB is searched. PDF and office files are not.
- `unlogged` compares days, not times.

## Related repositories

This skill is also part of the [second-brain-kit](https://github.com/jenny-gecglr/second-brain-kit) kit. It works on its own; the kit is not needed.

## License

MIT. See [LICENSE](LICENSE).
