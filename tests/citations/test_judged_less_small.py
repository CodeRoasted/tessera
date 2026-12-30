"""The claim of the notice, on every pair of small configurations and every small tree, against a specification written apart:
where nothing is told, each file is judged as much as before, and so is each path where no file stands yet."""

from __future__ import annotations

import copy
import itertools
import time
import tomllib

from tessr.config import judging
from tessr.config.config import state_from
from tessr.foundation.wire import REGISTRIES_FILE

PATHS = ("a.md", "d/a.md", "d/R-1-x.md", "e/a.md", "e/R-1-x.md")
OPTIONS = {
    "exclude": ((), ("a.md",), ("d/**",), ("a.md", "e/**")), "history": ((), ("d/**",), ("a.md",)), "debt": ((), ("a.md",)),
    "path": ("d", "e"), "left": ((), ("a.md",)), "named": (False, True), "include": ((), ("a.md",)), "links": (True, False),
}


def document(choice: dict) -> dict:
    storage = {"kind": "directory", "path": choice["path"], "file_name": "{PREFIX}-{n}-{title}.md"}
    if choice["left"]:
        storage["exclude"] = list(choice["left"])
    if choice["named"]:
        storage["candidates"] = "named"
        if choice["include"]:
            storage["include"] = list(choice["include"])
    return {"schema": 15, "project": {"name": "p", "default_branch": "main"}, "allocator": {"remote": ""},
            "citations": {name: list(choice[name]) for name in ("exclude", "history", "debt")},
            "registries": {"r": {"prefix": "R", "title": "R", "counter_start": 1, "check_links": choice["links"],
                                 "storage": storage}}}


def matches(patterns, path: str) -> bool:
    return any(path == item or item.endswith("/**") and path.startswith(item[:-2]) for item in patterns)


def judged(choice: dict, path: str) -> dict[str, int]:
    """The specification, written apart: by the words of the records on exclude, history and debt, and on storage."""
    citations = 0 if matches(choice["exclude"], path) else 1 if matches(choice["history"], path) else \
        2 if path in choice["debt"] else 3
    folder, _, name = path.rpartition("/")
    here = folder == choice["path"]
    wanted = here and (not choice["named"] or name.startswith("R-") or name in choice["include"])
    return {"citations": citations, "links": int(citations > 1 and (choice["links"] or not wanted)),
            "document": int(wanted and name not in choice["left"])}


def cited(state, path: str) -> int:
    from tessr.config import wildmatch
    if wildmatch.first(state.citation_exclude, path) is not None:
        return 0
    return 1 if state.in_history(path) else 2 if state.in_debt(path) else 3


def test_silent_only_where_nothing_is_judged_less():
    choices = [dict(zip(OPTIONS, values)) for values in itertools.product(*OPTIONS.values())]
    choices = [c for c in choices if c["named"] or not c["include"]]
    choices = [c for c in choices if sum(bool(c[n]) for n in ("exclude", "history", "debt", "left", "include")) <= 2]
    made = [(c, d := document(c), state_from({REGISTRIES_FILE: copy.deepcopy(d)}, None, None)) for c in choices]
    trees = [tuple(t) for n in range(len(PATHS) + 1) for t in itertools.combinations(PATHS, n)]
    asked, silent, wrong, started = 0, 0, [], time.time()
    for (was, wdoc, before), (now, ndoc, after) in itertools.product(made, made):
        moved = was["path"] != now["path"]
        for tree in trees if moved else ((), PATHS):
            origins = [path for path in PATHS if path in tree]
            old_files = set(tree) | ({was["path"] + path[1:] for path in tree if path.startswith(now["path"] + "/")} if moved else set())
            told = judging.judged_less(wdoc, ndoc, before, after, tree, old_files.__contains__, cited)
            asked += 1
            if told:
                continue
            silent += 1
            for path in PATHS:
                origin = path
                if moved and path in tree and path.startswith(now["path"] + "/"):
                    origin = was["path"] + path[1:]
                if moved and path not in tree and path != "a.md":
                    continue  # where a registry lives is what the stamp says
                a, b = judged(was, origin), judged(now, path)
                if any(b[arm] < a[arm] for arm in a):
                    wrong.append((was, now, tree, path, a, b))
    print(len(choices), "configurations", asked, "asked", silent, "silent", len(wrong), "wrong", round(time.time() - started, 1), "s")
    assert not wrong, "\n".join(map(str, wrong[:4]))
