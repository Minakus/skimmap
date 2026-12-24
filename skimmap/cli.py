# Author: Minakus
"""Command line: read a diff, write the map, print a summary."""
import argparse
import os
import shlex
import stat
import sys
import webbrowser
from contextlib import contextmanager
from threading import Timer

from . import __version__, gitio
from .classify import classify, load
from .order import KINDS, make_stops
from .page import blind_note, write_page

PATIENCE = 3  # seconds of silence before a slow step says what it is doing
EPILOG = """examples:
  git diff main | python -m skimmap
  git diff --cached | python -m skimmap    options of git diff work through the pipe
  python -m skimmap main..HEAD
  python -m skimmap main -- src/        only one folder
"""


def build(data, revs=(), cwd=None):
    """Turn diff bytes into the full result: counts, folds and ordered stops."""
    files, top, tree = load(data, list(revs), cwd)
    result = classify(files, top, tree)
    result["stops"] = make_stops(files)
    result["blind"] = [f["new"] or f["old"] for f in files if f["runs"] and f["old_text"] is None and not f["opaque"]]
    result["tree"] = tree
    return result


def headline(result):
    count = result["count"]
    return f"Read {count['read'] + count['suspect']:,}, glance at {count['glance']:,}, skip {count['folded']:,}"


def summary(result):
    """Plain text for the terminal."""
    out = [headline(result), f"{result['total']:,} changed line{'s' * (result['total'] != 1)}", ""]
    for stop in result["stops"][:12]:
        path = stop["file"]["new"] or stop["file"]["old"]
        spot = f"{path}:{stop['no']}" if stop["no"] else path
        flag = "!" if stop["kind"] == 1 else " "
        out.append(f"{flag}{stop['number']:>3}  {spot}  ({len(stop['lines'])})\n      {stop['why']}")
    if len(result["stops"]) > 12:
        out.append(f"      and {len(result['stops']) - 12} more stops in the map")
    groups = {}
    for fold in result["folds"]:
        key = (fold["state"], fold["reason"])
        groups[key] = groups.get(key, 0) + len(fold["lines"])
    likely = [(reason, n) for (state, reason), n in groups.items() if state == "glance"]
    if likely:
        out += ["", "Glance: looks mechanical, not proven"] + [f"  {n:>5,}  {reason}" for reason, n in likely[:12]]
        out += [f"         and {len(likely) - 12} more in the map"] if len(likely) > 12 else []
    if result["count"]["folded"]:
        out += ["", "Skip: a parser proved these the same"]
        out += [f"  {n:>5,}  {reason}" for (state, reason), n in groups.items() if state == "folded"]
    if result["blind"]:
        out += ["", blind_note(result)]
    return "\n".join(out)


@contextmanager
def _announced(text):
    """Say on stderr what a step is doing if it takes long, so that nobody waits in front of an empty terminal."""
    timer = Timer(PATIENCE, lambda: print(f"skimmap: {text}", file=sys.stderr, flush=True))
    timer.daemon = True
    timer.start()
    try:
        yield
    finally:
        timer.cancel()


def _is_piped():
    """Is there a pipe or a file to read from? A terminal and /dev/null are neither."""
    return sys.stdin is not None and not stat.S_ISCHR(os.fstat(sys.stdin.fileno()).st_mode)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="skimmap", epilog=EPILOG, formatter_class=argparse.RawDescriptionHelpFormatter,
                                     description="Turn a big diff into one page: what to read, what to glance at, what to skip.")
    parser.add_argument("diff", nargs="*", metavar="REV", help="commits, branches or a range to compare, as for "
                        "git diff; leave out to read a diff from a pipe or, without a pipe, to see your uncommitted work")
    parser.add_argument("-o", "--output", default="skimmap.html", help="where to write the page (default: %(default)s)")
    parser.add_argument("--open", action="store_true", help="open the page in your browser")
    parser.add_argument("--version", action="version", version=f"skimmap {__version__}")
    argv = sys.argv[1:] if argv is None else argv
    cut = argv.index("--") if "--" in argv else len(argv)
    args, unknown = parser.parse_known_args(argv[:cut])
    if unknown:
        parser.error(f"unknown argument {unknown[0]}. If it belongs to git diff, let git run and pipe the result: "
                     f"git diff {shlex.join([*args.diff, *unknown])} | python -m skimmap")
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    try:
        piped = not args.diff and cut == len(argv) and _is_piped()
        if piped:
            with _announced("waiting for a diff from the pipe. To see your uncommitted work, stop this and run: python -m skimmap HEAD"):
                data = sys.stdin.buffer.read()
        else:
            data = gitio.diff([*(args.diff or ["HEAD"]), *argv[cut:]])
        with _announced(f"still sorting {data.count(10):,} lines of diff"):
            result = build(data, args.diff)
        if not result["stops"] and not result["total"]:
            print("Nothing to read: the diff is empty." + " To see your uncommitted work, run: python -m skimmap HEAD" * piped)
            return 0
        write_page(result, args.output, headline(result), KINDS)
    except (ValueError, OSError) as problem:
        print(f"skimmap: {problem}", file=sys.stderr)
        return 2
    print(summary(result))
    print(f"\nMap: {args.output}")
    if args.open:
        webbrowser.open("file://" + os.path.abspath(args.output).replace(os.sep, "/"))
    return 0
