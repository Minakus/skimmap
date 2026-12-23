# Author: Minakus
"""Reasons why a renamed name may be more than a name.

Both functions return (where it is defined, first objection, is it used). They look at one version of one file.
"""
import ast
import posixpath
import re

from .braces import PIECE, known_lines
from .neutral import python_tree
from .pyfacts import DEFS, FUNCTIONS, PLAIN_BASES, odd_decorators, tail, words

DEFINES = r"\b(?:function\s*\*?|class|const|let|var|func)\s+{0}\b|(?<![.\w]){0}\s*:="
LOOKUPS = {"locals", "vars", "globals", "eval", "exec", "getattr", "setattr", "hasattr", "delattr"}


def _parents(tree):
    return {id(kid): node for node in ast.walk(tree) for kid in ast.iter_child_nodes(node)}


def _docstrings(tree):
    bodies = [x.body for x in ast.walk(tree) if isinstance(x, (ast.Module, *DEFS)) and x.body]
    return {id(b[0].value) for b in bodies if isinstance(b[0], ast.Expr) and isinstance(b[0].value, ast.Constant)}


def _stem_defines(files, side, module, name):
    """Does a file of this diff, reachable as `module`, define the name?"""
    for f in files:
        path = f[side] or ""
        if path.endswith(".py") and posixpath.basename(path[:-3].removesuffix("/__init__")) == module.split(".")[-1]:
            tree = python_tree(f[side + "_text"] or [])
            if tree and any(getattr(x, "name", None) == name or name in [getattr(t, "id", None) for t in getattr(x, "targets", [])]
                            for x in tree.body):
                return True
    return False


def python_objection(file, side, name, files, cache):
    key = (id(file), side)
    if key not in cache:
        tree = python_tree(file[side + "_text"])
        cache[key] = tree and (tree, _parents(tree), _docstrings(tree))
    if not cache[key]:
        return None, f"{file[side]} does not parse as Python", False
    tree, parents, docs = cache[key]
    where, used, why = None, False, None
    for x in ast.walk(tree):
        above = parents.get(id(x))
        spot = f"{file[side]}:{getattr(x, 'lineno', 1)}"
        if isinstance(x, DEFS) and x.name == name:
            where = where or spot
            why = why or _definition(x, above, name)
        elif isinstance(x, ast.arg) and x.arg == name:
            where = where or spot
            owner = parents.get(id(above))
            if odd_decorators(owner) or getattr(owner, "name", "").startswith("test"):
                why = why or f"it is a parameter that a framework may fill by name ({spot})"
        elif isinstance(x, ast.Name) and x.id == name:
            if isinstance(x.ctx, ast.Store):
                where = where or spot
                if isinstance(parents.get(id(above)), ast.ClassDef) or isinstance(above, ast.ClassDef):
                    why = why or f"it is a class field, which may be read by name ({spot})"
            else:
                used = True
                if tail(above) in LOOKUPS and isinstance(above, ast.Call):
                    why = why or f"it is passed to `{tail(above)}` ({spot})"
        elif isinstance(x, ast.keyword) and x.arg == name:
            why = why or f"it is a keyword argument, which may become data ({spot})"
        elif isinstance(x, ast.Attribute) and x.attr == name:
            used = True
            why = why or _attribute(x, file, side, name, files, parents, tree)
        elif isinstance(x, ast.alias) and name in (x.name.split(".") + [x.asname]):
            used = True
            if x.asname == name:
                where = where or spot
            elif not isinstance(above, ast.ImportFrom) or not _stem_defines(files, side, above.module or "", name):
                why = why or f"it is imported from code outside this diff ({spot})"
        elif isinstance(x, ast.ImportFrom) and name in (x.module or "").split("."):
            why = why or f"it is a module name ({spot})"
        elif isinstance(x, ast.Constant) and id(x) not in docs and isinstance(x.value, (str, bytes)):
            text = x.value if isinstance(x.value, str) else x.value.decode("latin-1")
            if name in text and name in words(text):
                why = why or f"it also appears inside a string ({spot})"
        elif isinstance(x, (ast.MatchAs, ast.MatchStar, ast.MatchMapping, ast.MatchClass)) if hasattr(ast, "MatchAs") else False:
            if name in (getattr(x, "name", None), getattr(x, "rest", None), *getattr(x, "kwd_attrs", ())):
                why = why or f"it is part of a match pattern ({spot})"
        if isinstance(x, ast.Name) and x.id in {"locals", "vars", "globals", "eval", "exec"}:
            why = why or f"{file[side]} looks names up with `{x.id}`"
    return where, why, used


def _definition(node, above, name):
    if odd_decorators(node):
        return f"its decorator `{odd_decorators(node)[0]}` may register it by name"
    bases = [tail(b) for b in getattr(node, "bases", ())]
    if isinstance(node, ast.ClassDef) and not (set(bases) <= PLAIN_BASES and not node.keywords):
        return f"its base class `{bases[0] if bases else '?'}` may use the class name"
    if isinstance(above, ast.ClassDef) and (above.bases or above.keywords):
        return f"`{above.name}` has a base class that may call this method by name"
    if isinstance(above, ast.ClassDef) and not isinstance(node, FUNCTIONS):
        return "it is a class inside a class"
    return None


def _attribute(node, file, side, name, files, parents, tree):
    """Only self.name in the class that defines it, or module.name from this diff, is safe."""
    spot = f"{file[side]}:{node.lineno}"
    base = getattr(node.value, "id", None)
    if base in ("self", "cls"):
        home = node
        while home is not None and not isinstance(home, ast.ClassDef):
            home = parents.get(id(home))
        if home is not None and any(isinstance(x, FUNCTIONS) and x.name == name for x in home.body):
            return None
        return f"it is an attribute, which may be read by name ({spot})"
    for x in ast.walk(tree):
        for alias in x.names if isinstance(x, (ast.Import, ast.ImportFrom)) else ():
            if base and (alias.asname or alias.name) == base and _stem_defines(files, side, alias.name, name):
                return None
    return f"it is used as an attribute of something else ({spot})"


def brace_objection(file, side, name, files, _):
    text, path = file[side + "_text"], file[side]
    word = r"(?<![\w$])" + re.escape(name) + r"(?![\w$])"
    where, uses = None, 0
    if known_lines(text) < len(text):
        return None, f"{path} has text that spans lines, so strings cannot be told from code", False
    for no, line in enumerate(text, 1):
        if name not in line:
            continue
        spot = f"{path}:{no}"
        for piece in PIECE.findall(line):
            if piece[:1] in "\"'`" and re.search(word, piece):
                return where, f"it also appears inside a string ({spot})", True
        code = PIECE.sub(" ", line)
        if re.match(r"\s*(import\b|export\s*(type\s*)?\{)", code):
            source = re.search(r"from\s*['\"](\.[^'\"]*)['\"]", line)
            here = posixpath.normpath(posixpath.join(posixpath.dirname(path), source[1])) if source else None
            if re.search(word, code) and not any(f[side] and posixpath.splitext(f[side])[0] in (here, posixpath.splitext(here or "")[0])
                                                 for f in files):
                return where, f"it is imported from or exported to code outside this diff ({spot})", True
            uses += 1
            continue
        if re.search(r"\.\s*" + word + "|" + word + r"\s*\??:(?!=)|\s" + word + r"=[{\"']", line):
            return where, f"it is used as a property or a key ({spot})", True
        if re.search(r"[{,]\s*" + word + r"\s*(?:[,}]|=(?!=))|^\s*" + word + r"\s*(?:=[^=].*)?,?\s*$"
                     r"|^\s*(?:(?:async|get|set|static)\s+|\*)*" + word + r"\s*\([^)]*\)\s*\{", code):
            return where, f"it may be a key in short form ({spot})", True
        if re.search(r"func\s+\([^)]*\)\s*" + word, code):
            return where, f"it is a method that an interface may ask for ({spot})", True
        uses += len(re.findall(word, code))
        if re.search(DEFINES.format(re.escape(name)), code):
            where = where or spot
            uses -= 1
    return where, None, uses > 0
