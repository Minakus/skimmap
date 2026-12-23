# Author: Minakus
"""Print the table in the README: where every planted bug ends up, and how much of an honest change needs reading.

    python tools/scoreboard.py
"""
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parents[1]), str(Path(__file__).parents[1] / "tests")]
from helpers import blank_repo, compare, folded, shown  # noqa: E402
from test_planted import BUGS, HONEST  # noqa: E402


KINDS = {"moved": "Moved code", "rename": "Renames", "format": "Layout", "comment": "Comments", "lock": "Lock files", "generated": "Generated files"}


def run(case):
    with tempfile.TemporaryDirectory() as folder:
        return compare(Path(folder), case[2], case[3])


def place(case, result):
    """Where a planted bug ends up: 0 skipped, 1 shown in full, 2 behind a summary."""
    if any(t in x for t in case[4] for x in folded(result)):
        return 0
    return 1 if all(any(t in x for x in shown(result)) for t in case[4]) else 2


def main():
    blank_repo()
    with ThreadPoolExecutor(6) as pool:
        bugs, honest = list(pool.map(run, BUGS)), list(pool.map(run, HONEST))
    print("| Bugs that look like | Planted | Skipped | Shown in full | Only behind a summary | Honest changes | Lines you need not read in full |"
          "\n|---|---:|---:|---:|---:|---:|---:|")
    sums = [0] * 7
    for kind, title in KINDS.items():
        places = [place(case, result) for case, result in zip(BUGS, bugs) if case[0] == kind]
        good = [r for case, r in zip(HONEST, honest) if case[0] == kind]
        total = sum(r["total"] for r in good)
        row = [len(places), *map(places.count, range(3)), len(good), total - sum(len(shown(r)) for r in good), total]
        sums = [a + b for a, b in zip(sums, row)]
        print(f"| {title} | " + " | ".join(map(str, row[:5])) + f" | {row[5] / row[6]:.0%} |")
    print("| **Total** | " + " | ".join(f"**{n}**" for n in sums[:5]) + f" | **{sums[5] / sums[6]:.0%}** |")
    print("\nOnly behind a summary:", *sorted(f"{c[0]}: {c[1]}" for c, r in zip(BUGS, bugs) if place(c, r) == 2), sep="\n  ", file=sys.stderr)


if __name__ == "__main__":
    main()
