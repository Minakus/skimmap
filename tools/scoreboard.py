# Author: Minakus
"""Print the table in the README: how many planted bugs each rule let through, and what it still folds.

    python tools/scoreboard.py
"""
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parents[1]), str(Path(__file__).parents[1] / "tests")]
from helpers import blank_repo, compare, visible  # noqa: E402
from planted_cases import HONEST  # noqa: E402
from test_planted import BUGS  # noqa: E402

from skimmap.model import RULES  # noqa: E402


def run(case):
    with tempfile.TemporaryDirectory() as folder:
        result = compare(Path(folder), case[2], case[3])
    return result, visible(result)


def main():
    blank_repo()
    with ThreadPoolExecutor(6) as pool:
        bugs, honest = list(pool.map(run, BUGS)), list(pool.map(run, HONEST))
    print("| Imitates | Bugs planted | Bugs folded away | Honest changes | Their lines folded |\n|---|---:|---:|---:|---:|")
    sums = [0, 0, 0, 0, 0]
    for rule in RULES:
        shown = [all(any(t in x for x in seen) for t in case[4]) for case, (_, seen) in zip(BUGS, bugs) if case[0] == rule]
        good = [r for case, (r, _) in zip(HONEST, honest) if case[0] == rule]
        row = [len(shown), shown.count(False), len(good), sum(r["count"]["folded"] for r in good), sum(r["total"] for r in good)]
        sums = [a + b for a, b in zip(sums, row)]
        print(f"| {RULES[rule]} | {row[0]} | {row[1]} | {row[2]} | {row[3] / row[4]:.0%} |")
    print(f"| **Total** | **{sums[0]}** | **{sums[1]}** | **{sums[2]}** | **{sums[3] / sums[4]:.0%}** |")


if __name__ == "__main__":
    main()
