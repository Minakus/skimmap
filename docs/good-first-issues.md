# Good first issues

Each of these fits in about an hour. Most need one new test case and a few lines of code.

1. **Read `composer.lock` or `Gemfile.lock`.** Write a reader in `lockread.py` that raises `ValueError` for anything it does not
   understand, and add the format to `tests/test_locks.py`. The tests there then run for it too.
2. **Recognise renamed Python modules.** When `old.py` becomes `new.py`, the lines `from old import x` and `from new import x`
   differ only by the module. Today they are shown in full. Start in `py_rename.py`, at "it is a module name".
3. **Recognise more tool comments.** Extend `TOOL` in `neutral.py`. It does not decide what is skipped, only what goes to the top.
4. **Group moves by file.** Twenty functions that move from `utils.py` to `money.py` give twenty summaries. One heading per pair of
   files would read better. Start in `page.py`.
5. **TOML layout.** `tomllib` can prove that a TOML file holds the same data, as `json_form` does for JSON in `neutral.py`. What about
   comments?
6. **A `--json` output.** Write counts, groups and stops in a stable format, so that a CI job can print the headline.
7. **Rust or C# indentation.** `known_lines` in `braces.py` must understand their string literals before the language can be added
   to `BRACES`.
8. **Version downgrades in lock files.** A package that goes from 1.2.0 to 1.1.0 deserves a word in the summary. Start in `_story` in
   `locks.py`.
