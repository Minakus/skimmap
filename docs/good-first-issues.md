# Good first issues

Each of these fits in about an hour. Most need one new entry in `tests/planted_cases.py` and a few lines of code.

1. **Fold renamed Python modules.** When `old.py` becomes `new.py`, the lines `from old import x` and `from new import x`
   differ only by the module. Today they stay visible. Start in `rename_facts.py`, at "it is a module name".
2. **Know more lock files.** Add `packages.lock.json`, `gradle.lockfile`, `flake.lock` or `deno.lock` with their manifests to
   `LOCKS` in `generated.py`, and plant a changed download host for each.
3. **Recognise more tool comments.** Collect instructions that linters and scanners read, and extend `TOOL` in `neutral.py`
   and `braces.py`. Every addition is one line and one planted bug.
4. **`#` comments in shell, YAML and TOML.** Decide when a line that starts with `#` is surely a comment (what about block text?), and
   fold comment-only changes there.
5. **Methods that move within their class.** `python_blocks` in `pymoves.py` only looks at top-level definitions. List the
   checks a method needs first, then plant the bugs.
6. **A `--json` output.** Write counts, folds and stops in a stable format, so that a CI job can print "Read 40 of 1,200".
7. **Rust or C# indentation.** `known_lines` in `braces.py` must understand their string literals before the language can be added
   to `BRACES`.
8. **Name the package in lock file stops.** A changed host or hash is shown as a bare line. Add the package name to the reason.
