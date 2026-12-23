# Changelog

## 0.1.0 (unreleased)

- Reads `git diff` from a pipe or compares revisions itself, and writes one HTML page and a terminal summary.
- Sorts every changed line into one of three piles: read, glance, skip.
- Skip: new layout and plain comments in Python, new layout in JSON, only after a parser found the file unchanged.
- Glance: moved functions, renames, other spelling of the same syntax tree, spaces and `//` comments in brace languages, lock
  files and generated files. One summary line per group, always visible. Before the first release these were hidden; reviews
  kept finding changes in behaviour among them, so they no longer are.
- Lock files are compared package by package in ten formats: version, hashes, address and host.
- Suspect lines come first: edited moves, doubtful renames, hidden characters, comments that talk to tools, odd lock entries.
