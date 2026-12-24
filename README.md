# skimmap

**Turn a big diff into one page that says what to read, what to glance at, and what to skip.** No AI, no network, no
dependencies.

![A 938-line diff becomes "Read 34, glance at 644, skip 260", and the first three stops are the three real bugs](docs/demo.gif)

```
git diff main | python -m skimmap
```

The demo is a made-up "tidy up" branch: utilities split into three files, a rename, new quotes, a lock file update, and
three bugs. The three bugs are the first three stops.

## Three piles

Every changed line lands in exactly one pile, and the three numbers in the headline always add up to the whole diff.

| Pile | What it is | How sure |
|---|---|---|
| **Read** | Everything else. Shown in full, in a useful order, the odd ones first. | |
| **Glance** | Changes that look mechanical: moved functions, renames, new quotes, indentation, lock files. One summary line stands for each group, and it is always on the page. | Likely, not proven |
| **Skip** | New layout and plain comments in Python, new layout in JSON. | Checked with a parser |

In the demo, 34 lines are to be read. 27 summaries stand for 644 lines. 260 lines can be skipped. An earlier version said
"Read 34 of 938 lines" for the same diff, because it also hid moves and renames. That was too much of a promise: whether
moved or renamed code still behaves the same cannot be proven from the text of a diff.

## Install

skimmap is not on PyPI yet. From a copy of this repository:

```
python -m pip install .
```

It needs Python 3.11 or newer and git. Run it inside the repository the diff belongs to.

```
python -m skimmap main..HEAD           # compare two commits
python -m skimmap main                 # your working copy against main
python -m skimmap main -- src/         # one folder
python -m skimmap main..HEAD --open    # open the page when it is ready
git diff --cached | python -m skimmap  # with an option of git diff: let git run, and pipe the result
```

You get a summary in the terminal and one file, `skimmap.html`. The page works offline and contains the changed code, so
treat it like the code itself. Pages from earlier runs may stay in the folder; they do not count as users of a name. On
Windows PowerShell, prefer `python -m skimmap main` over the pipe: older versions of PowerShell change the text that goes
through a pipe.

## What "skip" means

skimmap puts only the skipped lines into the old file, and takes only the skipped lines out of the new file. Both times
the file must keep the same tokens and the same syntax tree (Python), or the same data (JSON, including key order, repeated
keys and how numbers are written). If that fails, the lines are not skipped. So everything that changes the program or the
data is in the other two piles. Files that name another encoding than UTF-8, or do not parse, have no skip pile at all.

Python comments are skipped only if they read like a sentence, before and after. Tools read comments too (`# noqa`,
`#| eval: false`, `# type: ignore`), and nobody has a full list of them, so anything that is not a plain sentence goes to
one of the other piles, and so does everything else in the same block of comments, and new layout right next to it.

## What "glance" means

These groups passed some checks, but the checks compare text. Each summary opens to show what was compared, what was not,
and every line.

| Group | Languages | Goes to the top as **suspect** instead when, for example |
|---|---|---|
| Moved functions and classes | Python, JavaScript, TypeScript, Go | a line was edited on the way, a name it uses is defined differently in the new file, another file still imports it from the old place or sets a value it uses |
| Renames | Python, JavaScript, TypeScript, Go | the old name is still used somewhere, the new name existed before, the name is also a key, a field, a public method, or part of a string |
| Same syntax tree, other spelling | Python | the change also touches a comment that talks to a tool |
| Space at the ends of lines, `//` comments | JavaScript, TypeScript, Go, Java, C, C++ | (these simply stay in the read pile when in doubt) |
| Lock files | see below | a hash or an address changed although the version did not, and more |
| Generated files | any | the source file it names did not change, or the "do not edit" header is new |

### Lock files

`package-lock.json`, `npm-shrinkwrap.json`, `yarn.lock`, `pnpm-lock.yaml`, `Cargo.lock`, `uv.lock`, `poetry.lock`, `pdm.lock`,
`Pipfile.lock` and `go.sum` are read whole, old and new, and compared package by package. These are always shown as suspect:

- a hash that was changed, added or removed, or another address, while the version stayed the same
- a download host that no package used before, an address without encryption, or a local path that is new
- an address or file name that does not fit the name and version of the package
- a package without a hash in a file that has hashes, or a new script that runs on install (npm). Folders of the project,
  bundled packages (npm) and packages for other systems (new Yarn) have no hash of their own; the summary names them
- a package that takes the place of another one, and every change from one git commit to another
- a lock file that changed without its manifest, or that skimmap cannot read completely

Other lock files (Gemfile, composer, bun, ...) cannot be read, so they are suspect as a whole. skimmap never says whether a
package is good.

## Does it hide bugs?

That is the question that matters for a tool like this, so it is what the tests are about. Each planted bug is a change that
looks boring and is not: one flipped sign in a moved function, a moved function that now reads another constant, a hash
that changed for the same version. More than half got past an earlier version, in reviews by AI models that were told to
break skimmap. "Honest changes" are everyday edits that should not need full reading.

<!-- python tools/scoreboard.py -->
| Bugs that look like | Planted | Skipped | Shown in full | Only behind a summary | Honest changes | Lines you need not read in full |
|---|---:|---:|---:|---:|---:|---:|
| Moved code | 90 | 0 | 90 | 0 | 21 | 91% |
| Renames | 65 | 0 | 65 | 0 | 18 | 98% |
| Layout | 19 | 0 | 18 | 1 | 6 | 100% |
| Comments | 28 | 0 | 25 | 3 | 2 | 100% |
| Lock files | 15 | 0 | 15 | 0 | 1 | 75% |
| Generated files | 3 | 0 | 3 | 0 | 2 | 50% |
| **Total** | **220** | **0** | **216** | **4** | **50** | **92%** |

Four bugs stand behind a summary: three comments that talk to a tool, and a blank line inside such a comment. More than
100 further tests check lock files in every format above, honest ones and tampered ones.

Read the table for what it is. Every bug in it was known when the rules were last changed. For moves and renames it shows
that known tricks are caught, not that no trick is left. That is why those lines are to be glanced at and not skipped.

The skip pile gets a harder test. It takes skimmap's own source, makes hundreds of small edits in one diff, some harmless
and some not, and then compiles the files with and without the skipped lines. The compiled code must be the same, except
for line numbers.

If you find a change in behaviour in the skip pile, [it is the most useful issue you can open](CONTRIBUTING.md).

## What it can get wrong

- **A glance is a real task.** "`charge` moved to fees.py. It uses `LIMIT`" is a question to you: is that the same
  `LIMIT`, also while the program runs? skimmap looks for code that changes such values, but it cannot find all of it.
- **Names that are looked up while the program runs.** If code builds the string `"get_" + name`, or a framework finds
  functions by name, a rename can break it, and the summary will not tell you.
- **Skipped code can still look different to something that reads source text**: line numbers in error messages, a script
  that searches a file with a regular expression, `pydoc` printing the comment above a function.
- **"Same program" means same for the Python that runs skimmap.** Use a Python version close to the one your project uses.
- **It shows too much rather than too little.** New code is new code, and you have to read it. A diff of mostly new code
  will say something like "Read 1,150, glance at 30, skip 20", and that is the honest answer.
- **A very long line is not printed whole when only a part of it changed.** In minified code the changed words are marked, and
  the page says how many unchanged characters it left out. A long line that is new is printed whole.
- **A diff that was cut off can look complete.** If a pipe breaks in the middle of a change, skimmap refuses the diff. If it
  breaks exactly between two files or two blocks of lines, or inside the last line, nothing in the diff shows it.
- **Large diffs take time.** 50,000 changed lines of renames and new quotes took about 15 seconds on a desktop PC. After three
  seconds skimmap says that it is still working.
- **A piped diff has no commit in it.** To check the files outside the diff, skimmap uses your working copy if it matches the
  diff, or else `HEAD`. For an older commit, name the commits instead: `python -m skimmap abc123^!`. The page says which
  files it used.

## Compared with other tools

- [difftastic](https://github.com/Wilfred/difftastic) shows a better diff, based on syntax, for many more languages.
  skimmap is not a diff viewer; it sorts a diff.
- [SemanticDiff](https://semanticdiff.com) hides formatting and shows moves and renames, for more languages, in VS Code
  and on GitHub. skimmap also looks at how a moved function fits its new file, and writes a plain file.
- [plannotator](https://github.com/backnotprop/plannotator) and other AI reviewers sort a diff into chapters with a
  language model. They can explain intent. skimmap cannot, but it gives the same answer every time and shows its evidence.
- [diff-core](https://github.com/jamesaphoenix/diff-core) is the closest in spirit: it works without a model and ranks changes by flow.
  It is about where to start, skimmap is about how much attention each part needs.
- `git diff -w --color-moved` is already on your computer. It ignores spaces and colours moved lines.

## How it works

`git diff` is parsed into runs of removed and added lines. git also gives the old version of each file, and the new one is
rebuilt from the diff. Then the rules run one after another, each in its own small file, and may only claim lines that are
still unclaimed. The program stops with an error if the piles do not add up to the whole diff. See
[CONTRIBUTING.md](CONTRIBUTING.md) for the map of the code.

## License

MIT. Author: Minakus.
