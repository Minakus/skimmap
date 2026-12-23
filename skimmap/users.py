# Author: Minakus
"""Who still counts on the old place of a moved function?

Two questions about every other file: does it take the function from the old file, and does it replace
something in the old file (`utils.LIMIT = 0`, `patch("utils.LIMIT")`) that the function used to read there?
"""
import ast
import posixpath
import re
from functools import lru_cache

from .jsnames import SCRIPT, imported, read_imports, sure_names
from .neutral import python_tree
from .pyfacts import bindings
from .world import FOUND_BY_NAME, has, is_doc, others, stem, words

PICKLES = {"pickle", "cloudpickle", "dill", "shelve", "joblib"}
PYTHON = (".py", ".pyi")
SELF = {"globals", "exec", "eval", "vars", "modules", "__dict__"}  # a file that can change its own names


def _last(module):
    return (module or "").rpartition(".")[2]


@lru_cache(maxsize=256)
def _python_index(tree):
    """What `_python_takes` needs to know about a file: its imports, its attributes, and the words in its strings."""
    imports, attributes, strings = [], {}, set()
    for x in ast.walk(tree):
        if isinstance(x, ast.ImportFrom):
            imports.append((_last(x.module), {a.name for a in x.names}, {a.asname or a.name: a.name for a in x.names}))
        elif isinstance(x, ast.Import):
            imports.append((None, set(), {a.asname: _last(a.name) for a in x.names if a.asname}))
        elif isinstance(x, ast.Attribute):
            attributes.setdefault(x.attr, set()).add(getattr(x.value, "id", None))
        elif isinstance(x, ast.Constant) and isinstance(x.value, str) and "\n" not in x.value:
            strings |= words(x.value)
    return imports, attributes, strings


def _python_takes(tree, text, name, word, package):
    """`word` is the old module's own name; `package` is True when the old file is an __init__.py."""
    imports, attributes, strings = _python_index(tree)
    if any((module == word or package and module == "") and {name, "*"} & names for module, names, _ in imports):
        return True
    elsewhere = {local for _, _, taken in imports for local, wanted in taken.items() if wanted != word}
    return has(text, word) and (name in strings or bool(attributes.get(name, set()) - elsewhere))


def _script_takes(path, text, name, word, package):
    for found in read_imports(tuple(text.split("\n")))[0]:
        place = found[2].rstrip("/").rpartition("/")[2].split(".")[0]
        old = place == word or package and place in ("", "index")
        if old and any(wanted in (name, "*", "default") for _, (_, _, wanted) in imported(path, found)):
            return True
    if re.search(rf"export\s*\*.*from\s*['\"][^'\"]*(?:{re.escape(word)}[^/'\"]*|\.|/)['\"]", text):
        return True
    return has(text, word) and bool(re.search(rf"[.'\"`]{re.escape(name)}(?![\w$])", text)) \
        or name not in sure_names(path, text.split("\n")) and has(text, name) and has(text, word)


def takes(path, text, name, old_path):
    """Could this file get `name` from the old file?"""
    package = stem(old_path) is None
    word = stem(old_path) or posixpath.basename(posixpath.dirname(old_path)) or "."
    if not has(text, name) and "*" not in text:
        return False
    tree = python_tree(text.split("\n")) if path.endswith(PYTHON) else None
    if tree:
        return _python_takes(tree, text, name, word, package)
    if posixpath.splitext(path)[1] in SCRIPT:
        return _script_takes(path, text, name, word, package)
    return has(text, name) and (package or has(text, word))


def pokes(path, text, held, old_path):
    """Could this file replace `held` in the old file while the program runs?"""
    word = stem(old_path) or posixpath.basename(posixpath.dirname(old_path))
    if not has(text, held) or word and not has(text, word):
        return False
    tree = python_tree(text.split("\n")) if path.endswith(PYTHON) else None
    if tree is None:
        return bool(re.search(rf"[.'\"`]{re.escape(held)}(?![\w$])", text))
    return any(isinstance(x, ast.Attribute) and x.attr == held and not isinstance(x.ctx, ast.Load)
               or isinstance(x, ast.keyword) and x.arg == held
               or isinstance(x, ast.Constant) and isinstance(x.value, str) and (x.value == held or x.value.endswith("." + held))
               for x in ast.walk(tree))


def questions(name, old_path, held):
    """Every word `missed` will need to look up outside the diff, asked in one go."""
    word = stem(old_path) or posixpath.basename(posixpath.dirname(old_path))
    return {name, *held, *PICKLES} | ({word} if word else set())


def missed(name, used, is_class, old_file, new_file, files, outside, world):
    """Return why the move may be felt somewhere else, or None."""
    if not world["known"]:
        return "the rest of the repository could not be checked"
    old_path = old_file["old"]
    if old_path.endswith(".go"):
        return None  # one package, wherever the file is
    if not (name + (stem(old_path) or "")).isascii():
        return "its name has letters outside plain ASCII, so other files cannot be searched for it"
    if FOUND_BY_NAME.match(name) and not (old_path.endswith(".py") and name.startswith("test")):  # tests have their own check
        return "a framework may look for this name in the old file"
    near = others(files, old_file)
    self_edit = SELF & words("\n".join(old_file["old_text"] + new_file["new_text"]))
    if used and self_edit:
        return f"one of the two files uses `{sorted(self_edit)[0]}`, which can change names while the program runs"
    if is_class:
        store = [p for p, t in others(files) if p.endswith(PYTHON) and (PICKLES | {"__module__"}) & words(t)]
        store += sorted(p for x in PICKLES for p in outside.get(x, ()) if p.endswith(PYTHON))
        if store:
            return f"{store[0]} may store objects together with the module name of their class"
    left = old_file["new_text"] or []
    tree = python_tree(left) if old_path.endswith(".py") else None
    there = bindings(tree) if tree else sure_names(old_path, left)
    word = stem(old_path) or posixpath.basename(posixpath.dirname(old_path))
    if name not in there:
        far = sorted(outside.get(name, set()) | outside.get(word, set()))
        for path, text in near + [(p, world["look"](p)) for p in far]:
            if takes(path, text, name, old_path):
                return f"{path} may still take `{name}` from {old_path}"
    word = stem(new_file["new"])
    for path, text in others(files, new_file) + [(p, world["look"](p)) for p in sorted(outside.get(name, set()) & outside.get(word, set()))]:
        if re.search(rf"\b{re.escape(word or '')}\s+import\s*\(?\s*\*", text) and has(text, name):
            return f"{path} imports everything from {new_file['new']} and also knows a `{name}`"
    for held in sorted(used):
        for home, skip in ((old_path, old_file), (new_file["new"], new_file)):
            word = stem(home) or posixpath.basename(posixpath.dirname(home))
            far = [(p, world["look"](p)) for p in sorted(outside.get(held, set()) & outside.get(word or held, set()))]
            for path, text in others(files, skip) + far:
                if pokes(path, text, held, home):
                    return f"{path} may set `{held}` in {home} while the program runs"
    return None
