# Changelog

## 0.1.0 (unreleased)

- Reads `git diff` from a pipe or compares revisions itself, and writes one HTML page and a terminal summary.
- Folds moved functions and classes, renames, formatting, comments, lock files and generated files.
- Orders what is left: suspect lines, changed behaviour, users of changed definitions, the rest, tests.
- Planted-bug tests for every rule, and a seeded test that changes single words in folded lines.
