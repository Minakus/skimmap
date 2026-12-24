# Changelog

## 0.1.0 (unreleased)

- Reads `git diff` from a pipe or compares revisions itself, and writes one HTML page and a terminal summary.
- Sorts every changed line into one of three piles: read, glance, skip.
- Skip: new layout and plain comments in Python, new layout in JSON, only after a parser found the file unchanged.
- Glance: moved functions, renames, other spelling of the same syntax tree, spaces and `//` comments in brace languages, lock
  files and generated files. One summary line per group, always visible. Before the first release these were hidden; reviews
  kept finding changes in behaviour among them, so they no longer are.
- Lock files are compared package by package in ten formats: version, hashes, address and host.
- An answer does not depend on earlier runs: pages that skimmap wrote do not count as users of a name.
- Files that only got a new name or a new mode are looked at like every other file, so moves and renames next to them stay checked.
- Refuses a diff that ends in half a header. Says when it waits for a pipe or needs longer, when git or the repository is
  missing, and what to type for options of `git diff`.
- Marks the changed words in lines of any length, and shortens the unchanged parts of very long ones.
- Keys on the page act on the stop that has the focus, also at the end of the page.
- Suspect lines come first: edited moves, doubtful renames, hidden characters, comments that talk to tools, odd lock entries.
