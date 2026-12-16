---
name: session-handoff-notes
description: Close an agent session cleanly and carry rule changes everywhere. Use when the user says "wrap up", "write a handoff", "start a new session", "from now on", "change this rule" or "apply this everywhere", or when the context window is about 80 percent full.
---

# session-handoff-notes

Two things go wrong between sessions: the next one does not know where the work stands, and it follows a rule that was changed yesterday. Part A writes a handoff note that can be checked. Part B finds every place where an old rule is still written.

## Setup check (first run)

| Tool | Check | If it is missing |
|---|---|---|
| Python 3 | `python --version` | Install Python 3 |
| Both scripts | `python -B -X utf8 ~/.claude/skills/session-handoff-notes/scripts/selftest.py` ends with `SELFTEST OK` | Do not rely on the checks until it does |
| A log file | The project has a file with lines that start with a date | Ask the user whether to start `log.md` |
| Where rules are written | List prompts, scripts, workflow documents, skills and their installed copies, scheduled tasks, rule pages, memory notes | Ask the user before searching |

## Part A: close a session

Do this before a session ends, and do not wait for a full context window: at about 80 percent, write the note and suggest a new session.

1. **Write the note.**

   ```
   python -B -X utf8 ~/.claude/skills/session-handoff-notes/scripts/handoff.py new notes/HANDOFF_YYYY-MM-DD.md --root . --since 4
   ```

   Fill every section from what really happened in this session. Write `none` where there is nothing. Do not put private or financial details in the note.
2. **Decisions made for the user.** If the user handed the work over, each choice you made gets one line with `because`, so it can be reviewed.
3. **Pending actions.** Anything that costs money or credits, renders for a long time, uploads or publishes is listed under `Waiting for approval`. It is not run while closing. State whether background processes are still running.
4. **Check the note.** Fix what it reports and run it again. A stale file (H05) means the file changed after the note was written: read the change, then update the note.

   ```
   python -B -X utf8 ~/.claude/skills/session-handoff-notes/scripts/handoff.py check notes/HANDOFF_YYYY-MM-DD.md --root .
   ```

5. **Check the log.** Ask before writing: "Shall I record this in the project log and notes?" After a yes, add one line per piece of work, dated by the computer clock, never ahead of today. Then:

   ```
   python -B -X utf8 ~/.claude/skills/session-handoff-notes/scripts/handoff.py unlogged --root . --log log.md --work outputs
   ```

6. **Give the user the note's path.** The next session reads the project instructions, the log's last lines and the note before doing anything. When asked where things stand, it also looks at the dates in the work folders, not only at the log.

## Part B: change a rule everywhere

1. **Write the decision in one sentence,** with the user's words and the date (`[USER YYYY-MM-DD]`). If the scope is unclear (which project, which task), ask one question.
2. **Search for the old form** with several word and number variants (a time, a count, a key word) across every location from the setup check.

   ```
   python -B -X utf8 ~/.claude/skills/session-handoff-notes/scripts/find_old_rule.py <folder> <folder> --time 20:00 --term "evening report"
   python -B -X utf8 ~/.claude/skills/session-handoff-notes/scripts/find_old_rule.py <folder> --number 3 --unit round
   ```

   A number written as a bare constant may not stand next to its unit, so also run `--number` without `--unit` and read the result. Handoff notes record the past: add `--history "*HANDOFF*"`.
3. **Show the list:** file, line, old text, new text. Change only the places the user's words cover. Ask about anything beyond that scope (another project, an exception).
4. **Change:** back up first. For versioned files (prompt, workflow) open a new version instead of overwriting. Look before writing: another session may already have created a file with the same name. If the rule is measured by a check tool, update the tool and run its tests too.
5. **Record** the decision: a decision page with a meaningful name, the index, one log line. Historical records (older decision pages, logs) are not changed.
6. **Verify:** run the same search again. For any old line that remains, say why. List remote or published copies that are now behind; do not send anything by yourself. Files under `NOT SEARCHED` are mentioned to the user.

## Never

- Never write a log line, note or decision page without approval.
- Never fill the note with guesses. If you do not know whether something finished, it is `Not finished`.
- Never run a paid, publishing or destructive action as part of closing.
- Never edit history files to match a new rule.
