# Contributing

## The most useful contribution: a bug that skimmap tells you to skip

If a line in the skip pile changes what a program does, that is the worst bug skimmap can have. A wrong summary in the glance
pile, or a lock file that hides tampering, comes right after it. Add it as a case and open a pull request, even without a fix:

1. Open `tests/planted_audit.py` and add one entry to `BUGS`:

   ```python
   ("moved", "what is hidden", {"a.py": "before"}, {"a.py": "after"}, ["text that must not be skipped"]),
   ```

   The first word is what the change looks like: `moved`, `rename`, `format`, `comment`, `lock` or `generated`. Files missing
   from the second dictionary stay as they are; `None` deletes one.
2. Run `python -m pytest tests/test_planted.py`. A failing test is a finding.

`HONEST` in `tests/planted_cases.py` and `tests/honest_review.py` holds the changes that should not need full reading.

## Set up

```
python -m pip install -e ".[test]"
python -m pytest
```

skimmap itself uses only the standard library, and it should stay that way.

## Where things are

| File | Job |
|---|---|
| `gitio.py`, `parse.py` | Talk to git, turn the diff into files, runs and lines |
| `model.py` | The four states of a line, and the only functions that set them: `fold`, `glance`, `suspect` |
| `classify.py` | The order of the rules, and the check that no line got lost |
| `neutral.py`, `pyfold.py` | The proof behind the skip pile. Nothing else may call `fold` |
| `braces.py` | Indentation, blank lines and `//` comments in brace languages |
| `renames.py`, `pairing.py` | Find renames |
| `rename_rules.py`, `py_rename.py`, `py_uses.py`, `js_rename.py` | Reasons to doubt a rename |
| `moves.py`, `users.py` | Find moved functions, and ask who still counts on the old place |
| `pymoves.py`, `pyorigin.py`, `pyfacts.py` | Python: does the function read the same names in its new file? |
| `bracemoves.py`, `jsnames.py` | The same question for JavaScript, TypeScript and Go |
| `lockread.py`, `locks.py`, `generated.py` | Read lock files, compare them package by package |
| `world.py` | Questions about the files outside the diff |
| `order.py` | Group the lines to read into stops and sort them |
| `page.py`, `rows.py`, `page.html` | The page |

## Rules for rules

- Only a proof may fold. If a rule compares text, it calls `glance()`. If it is not sure, it calls `suspect()` with a reason
  a reviewer can act on, or leaves the line alone.
- `reason` is the summary people see. `checks` says what was compared and what was not. Both must be literally true.
- A new rule needs planted bugs and at least one honest change.

`python tools/make_demo.py some/empty/folder` builds the demo repository. `python tools/scoreboard.py` prints the table for
the README.
