# Contributing

## The most useful contribution: a bug skimmap hides

If skimmap folds a line that changes what a program does, that is the worst bug it can have. Add it as a case and open a
pull request, even without a fix:

1. Open `tests/planted_review.py` and add one entry to `BUGS`:

   ```python
   ("moved", "what is hidden", {"a.py": "before"}, {"a.py": "after"}, ["text that must stay visible"]),
   ```

   The first word is the rule it imitates. Files missing from the second dictionary stay as they are; `None` deletes one.
2. Run `python -m pytest tests/test_planted.py`. A failing test is a finding.

A rule that is made stricter may fold less. `HONEST` in `tests/planted_cases.py` holds the changes that must still fold.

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
| `model.py` | `fold()` and `suspect()`, the only two ways to change the state of a line |
| `classify.py` | The order of the rules, and the check that no line got lost |
| `neutral.py` | Python and JSON: same syntax tree |
| `braces.py` | Indentation, blank lines and comments in brace languages |
| `renames.py`, `pairing.py` | Find renames and fold them |
| `rename_rules.py`, `py_rename.py`, `py_uses.py`, `js_rename.py` | The reasons not to trust a rename |
| `moves.py`, `users.py` | Find moved functions, and ask who still counts on the old place |
| `pymoves.py`, `pyorigin.py`, `pyfacts.py` | Python: does the function mean the same in its new file? |
| `bracemoves.py`, `jsnames.py` | The same question for JavaScript, TypeScript and Go |
| `world.py` | Questions about the files outside the diff |
| `generated.py` | Lock files and generated files |
| `order.py` | Group visible lines into stops and sort them |
| `page.py`, `rows.py`, `page.html` | The page |

## Rules for rules

- If you are not sure, do not fold. Call `suspect()` with a reason a reviewer can act on, or leave the line alone.
- `reason` says why the lines are folded. `checks` lists what was verified, so that a reader could verify it by hand.
- A new rule needs planted bugs and at least one honest change that folds.

`python tools/make_demo.py some/empty/folder` builds the demo repository. `python tools/scoreboard.py` prints the table for
the README.
