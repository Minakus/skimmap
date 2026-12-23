# skimmap

**Turn a big diff into a one-page map of the lines that need your eyes.** No AI, no network, no dependencies.

![A 938-line diff becomes "Read 34 of 938 lines", and the first three stops are the three real bugs](docs/demo.gif)

```
git diff main | python -m skimmap
```

The demo is a made-up "tidy up" branch: utilities split into three files, a rename, new quotes, a lock file update, and
three bugs. skimmap folds 904 of its 938 lines, and the three bugs are the first three stops.

## Install

skimmap is not on PyPI yet. From a copy of this repository:

```
python -m pip install .
```

It needs Python 3.10 or newer and git. Run it inside the repository the diff belongs to.

```
python -m skimmap main..HEAD           # compare two commits
python -m skimmap main                 # your working copy against main
python -m skimmap main -- src/         # one folder
python -m skimmap main..HEAD --open    # open the page when it is ready
```

You get a summary in the terminal and one file, `skimmap.html`. The page works offline and contains the changed code, so
treat it like the code itself. On Windows PowerShell, prefer `python -m skimmap main` over the pipe: older versions of
PowerShell change the text that goes through a pipe.

## What gets folded

A line is folded only when skimmap can show why. One click on a fold gives the reason, the checks, and the lines.

| Fold | Languages | What has to be true |
|---|---|---|
| Moved code | Python, JavaScript, TypeScript, Go | A whole top-level function or class, removed once and added once. Every outside name it uses leads to the same definition in the new place. If a few lines were edited on the way, those lines are shown as **suspect**. |
| Renamed | Python, JavaScript, TypeScript, Go | Every `a` became `b`, `a` is gone from the whole repository, `b` did not exist before, and the definition is in the diff. Functions, classes and variables only: public methods, fields and keys stay visible, because other code may find them by name. |
| Formatting only | Python, JSON | The file with only the folded lines applied parses to the same tree. |
| Formatting only | JavaScript, TypeScript, Go, Java, C, C++ | Only the space at the start or end of a line differs, outside any string that spans lines. |
| Comments only | Python; `//` comments elsewhere | Nothing but comments differs, and none of them talks to a tool (`noqa`, `type:`, `eslint-disable`, `go:build`, ...). |
| Lock files | npm, yarn, pnpm, Poetry, uv, Cargo, Go, ... | The manifest is in the diff too, no new download host, no changed hash for an unchanged version. |
| Generated files | any | The "do not edit" header was there before, and the source file it names is in the diff. |

Everything else stays visible. When a rule is unsure, it does not fold. When something looks like a move or a rename but
fails a check, it goes to the top of the page as suspect, together with the check that failed.

The visible lines come in a simple order: suspect lines, then changed definitions, removed code and changed conditions,
then code that uses those definitions, then the rest, then tests and documentation. Each stop says why it is where it is.

## Does it hide bugs?

That is the only question that matters for a tool like this, so it is what the tests are about. Each planted bug is a
change that looks boring and is not: one flipped sign in a moved function, a moved function that now reads another
constant, a condition edited in the middle of a rename. 91 of them were written by an AI model told to break skimmap, in two
rounds; most of those got past an earlier version. "Honest changes" are everyday edits that must still fold.

<!-- python tools/scoreboard.py -->
| Imitates | Bugs planted | Bugs folded away | Honest changes | Their lines folded |
|---|---:|---:|---:|---:|
| Moved code | 75 | 0 | 21 | 91% |
| Renamed | 48 | 0 | 16 | 98% |
| Formatting only | 19 | 0 | 6 | 100% |
| Comments only | 19 | 0 | 2 | 100% |
| Lock files | 4 | 0 | 1 | 75% |
| Generated files | 2 | 0 | 1 | 50% |
| **Total** | **167** | **0** | **47** | **92%** |

A second test takes changes that fold completely, changes one random word in a folded line, and checks that the line comes
back into view: 40 tries for each of 11 changes, with a fixed seed.

Read these numbers for what they are. Every bug in the table was known when the rules were last changed. They show that
known tricks are caught, not that no trick is left. If you find one, [it is the most useful issue you can open](CONTRIBUTING.md).

Two safety nets do not depend on the rules being right. Folded lines are never dropped: all of them are listed at the end
of the page. And the program stops with an error if the visible and folded lines do not add up to the whole diff.

## What it can get wrong

- **Lock and generated files are folded by convention, not proof.** skimmap does not know whether a new package version is
  good, or whether someone edited a generated file by hand while its source changed too. The page labels these folds.
- **Names that are looked up while the program runs.** If code builds the string `"get_" + name`, or a framework finds
  functions by name, a rename can break it. skimmap refuses to fold the cases it knows (strings, decorators, keyword
  arguments, `getattr`, test names, class fields), but it cannot know every framework. A renamed class also has another
  `__name__`, which matters if files outside the diff log or store it.
- **Comments can lie.** A comment that no longer matches the code is still "comments only".
- **It judges lines, not design.** A perfect move can still be a bad idea.
- **Imports are not followed all the way.** A move can create a circular import. That fails loudly, but not in this page.
- **It shows too much rather than too little.** A new function is new code, and you have to read it. A diff of mostly new
  code will say something like "Read 1,150 of 1,200 lines", and that is the honest answer.
- **A piped diff has no commit in it.** To check the files outside the diff, skimmap uses your working copy if it matches the
  diff, or else `HEAD`. For an older commit, name the commits instead: `python -m skimmap abc123^!`. The page says which
  files it used.

## Compared with other tools

- [difftastic](https://github.com/Wilfred/difftastic) shows a better diff, based on syntax, for many more languages.
  skimmap is not a diff viewer; it tells you what to skip.
- [SemanticDiff](https://semanticdiff.com) hides formatting and shows moves and renames, for more languages, in VS Code
  and on GitHub. skimmap checks whether a moved function still means the same in its new file, and writes a plain file.
- [plannotator](https://github.com/backnotprop/plannotator) and other AI reviewers sort a diff into chapters with a
  language model. They can explain intent. skimmap cannot, but it gives the same answer every time and shows its evidence.
- [diff-core](https://github.com/jamesaphoenix/diff-core) is the closest in spirit: it works without a model and ranks changes by flow.
  It is about where to start, skimmap is about what you can leave out.
- `git diff -w --color-moved` is already on your computer. It ignores spaces and colours moved lines, but it does not tell
  you whether the move was safe.

## How it works

`git diff` is parsed into runs of removed and added lines. git also gives the old version of each file, and the new one is
rebuilt from the diff. Then the rules run one after another, each in its own small file, and may only claim lines that are
still unclaimed. See [CONTRIBUTING.md](CONTRIBUTING.md) for the map of the code.

## License

MIT. Author: Minakus.
