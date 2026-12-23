# Author: Minakus
"""Lock files of Yarn, pnpm and Go."""
import re

from .lockentry import package, sri


def _target(descriptor):
    """The package that `alias@npm:name@range`, `name@npm:range` or `name@range` asks for."""
    name, _, wanted = re.fullmatch(r"(@?[^@]+)(@?)(.*)", descriptor.strip().strip('"')).groups()
    alias = re.fullmatch(r"npm:(@?[^@]+)@.*", wanted)
    return alias[1] if alias else name


def yarn(text):
    found, item = [], None
    for line in text.split("\n"):
        line = line.rstrip()
        if not line or line.startswith("#"):
            continue
        field = re.fullmatch(r'  "?([\w-]+)"?:? (.+)', line)
        if not line.startswith(" ") and line.endswith(":"):
            names = {_target(d) for d in line[:-1].replace('"', "").split(", ")}
            if len(names) != 1:
                raise ValueError("one entry stands for packages with different names")
            item = {"name": names.pop()}
            found.append(item)
        elif field and item is not None:
            if field[1] in item:
                raise ValueError("a field appears twice in one package")
            item[field[1]] = field[2].strip('"')
        elif not re.fullmatch(r"    \S.*|  \w+:", line) or re.match(r'\s*"?(resolved|integrity|checksum|resolution|version)"?:? \S*(://|sha\d+-)', line):
            raise ValueError("a line does not have the usual form")
    out = []
    for item in found:
        name, version, where = item["name"], item.get("version", ""), item.get("resolution", "")
        usual = where in ("", f"{name}@npm:{version}") or re.fullmatch(
            re.escape(f"{name}@patch:{name}@npm%3A{version}#") + r"(optional!|~)?builtin<compat/\w+>(::version=\S+&hash=\w+)?", where)
        home = item.get("resolved", "")
        out.append(package(name, name, version, [home, None if usual else where],
                           [*sri(item.get("integrity")), (item.get("checksum", ""),), (home.partition("#")[2],)],
                           local=where.endswith("@workspace:" + where.rpartition(":")[2]) or "conditions" in item))
    return [p for p in out if p["name"] != "__metadata"], {}


def pnpm(text):
    """Only the `packages:` part names downloads. Each entry must have one `resolution: {...}` line in the usual form."""
    found, inside, key, seen = [], False, None, True
    pair = r"\w+: (?:'[^']*'|[^\s,'\"{}\[\]]+)"
    for line in [*text.split("\n"), "end:"]:
        line = line.rstrip()
        entry = inside and re.fullmatch(r"  (?:'([^']+)'|([^\s'\"]\S*)):", line)
        if line and not line.startswith(" ") and not re.fullmatch(r"\w+:.*", line):
            raise ValueError("a line does not have the usual form")
        if entry or line and not line.startswith(" "):
            if not seen:
                raise ValueError(f"the package {key} has no download")
            inside = inside and bool(entry) or line == "packages:"
            key, seen = (entry[1] or entry[2], False) if entry else (None, True)
        elif inside and line.startswith("    resolution: "):
            if seen or not re.fullmatch(rf"    resolution: \{{{pair}(?:, {pair})*\}}", line):
                raise ValueError("a download is described in an unusual way")
            seen = True
            flow = {k: v.strip("'") for k, v in re.findall(r"(\w+): ('[^']*'|[^,}]+)", line[line.index("{"):])}
            slashed = re.fullmatch(r"/(@[^/@]+/[^/@]+|[^/@]+)/([^_(]+).*", key)
            name, version = slashed.groups() if slashed else re.fullmatch(r"/?(@?[^@]+)@([^_(]+).*", key).groups()
            found.append(package(name, name, version, [flow.get("tarball"), flow.get("repo"), flow.get("directory"), version if ":" in version else None],
                                 [*sri(flow.get("integrity")), (flow.get("commit", ""),)]))
        elif inside and line and not re.match(r"    (?:[a-zA-Z]+:|  )", line):
            raise ValueError("a line does not have the usual form")
    return found, {}


def go(text):
    found = []
    for line in filter(str.strip, text.split("\n")):
        got = re.fullmatch(r"(\S+) (v[^\s/]+)(/go\.mod)? (h1:\S+)", line.strip())
        if not got:
            raise ValueError("a line does not have the usual form")
        found.append(package(got[1] + (got[3] or ""), got[1], got[2], (), [(got[4],)]))
    return found, {}
