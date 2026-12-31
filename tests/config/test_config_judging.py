"""What a change of the configuration stops judging (ADR-8.2): over every pair of small configurations and every small
tree, against a specification written apart from the code. Where nothing is told, nothing is judged less; and a part says
that the branch left judged the file, `judged_before`, only where it did."""

from __future__ import annotations

import copy
import itertools

import pytest

from tessr.config import wildmatch
from tessr.config.config import SCHEMA_VERSION, DesiredState, state_from
from tessr.foundation.wire import REGISTRIES_FILE

PATHS = ("a.md", "d/a.md", "d/R-1-x.md", "e/a.md", "e/R-1-x.md")
OPTIONS = {
    "exclude": ((), ("a.md",), ("d/**",), ("a.md", "e/**")), "history": ((), ("d/**",), ("a.md",)), "debt": ((), ("a.md",)),
    "path": ("d", "e"), "left": ((), ("a.md",)), "named": (False, True), "include": ((), ("a.md",)), "links": (True, False),
}
PARTS = 4


def document(choice: dict) -> dict:
    storage = {"kind": "directory", "path": choice["path"], "file_name": "{PREFIX}-{n}-{title}.md"}
    if choice["left"]:
        storage["exclude"] = list(choice["left"])
    if choice["named"]:
        storage["candidates"] = "named"
        if choice["include"]:
            storage["include"] = list(choice["include"])
    return {"schema": SCHEMA_VERSION, "project": {"name": "p", "default_branch": "main"}, "allocator": {"remote": ""},
            "citations": {name: list(choice[name]) for name in ("exclude", "history", "debt")},
            "registries": {"r": {"prefix": "R", "title": "R", "counter_start": 1, "check_links": choice["links"],
                                 "storage": storage}}}


def matches(patterns: tuple[str, ...], path: str) -> bool:
    return any(path == item or item.endswith("/**") and path.startswith(item[:-2]) for item in patterns)


def judged(choice: dict, path: str) -> tuple[int, int, int]:
    """The specification, by the words of the records on `exclude`, `history`, `debt` and storage: how much the Citations of
    the file at `path` are judged, whether its links are, and whether it is a document of the Registry."""
    citations = 0 if matches(choice["exclude"], path) else 1 if matches(choice["history"], path) else \
        2 if path in choice["debt"] else 3
    folder, _, name = path.rpartition("/")
    wanted = folder == choice["path"] and (not choice["named"] or name.startswith("R-") or name in choice["include"])
    return citations, int(citations > 1 and (choice["links"] or not wanted)), int(wanted and name not in choice["left"])


def falls(was: tuple[int, int, int], now: tuple[int, int, int]) -> bool:
    return any(after < before for before, after in zip(was, now))


def cited(state: DesiredState, path: str) -> int:
    if wildmatch.first(state.citation_exclude, path) is not None:
        return 0
    return 1 if state.in_history(path) else 2 if state.in_debt(path) else 3


def small_configurations() -> list[dict]:
    choices = [dict(zip(OPTIONS, values)) for values in itertools.product(*OPTIONS.values())]
    return [c for c in choices if (c["named"] or not c["include"])
            and sum(bool(c[name]) for name in ("exclude", "history", "debt", "left", "include")) <= 2]


@pytest.mark.parametrize("part", range(PARTS))
def test_a_change_that_judges_a_file_less_is_told_on_every_small_case(part):
    # refs: AC-draft-2b4b1f-1, ADR-8.2
    from tessr.config import judging

    made = [(choice, written := document(choice), state_from({REGISTRIES_FILE: copy.deepcopy(written)}, None, None),
             {path: judged(choice, path) for path in PATHS}) for choice in small_configurations()]
    assert len(made) == 232
    trees = [frozenset(some) for size in range(len(PATHS) + 1) for some in itertools.combinations(PATHS, size)]
    asked, silent, wrong = 0, 0, []
    for (was, old, before, high), (now, new, after, low) in itertools.product(made[part::PARTS], made):
        moved = was["path"] != now["path"]

        def origin(path: str) -> str:
            return was["path"] + path[1:] if moved and path.startswith(now["path"] + "/") else path

        def less(path: str, stood: frozenset[str]) -> bool:
            return falls(high[origin(path) if origin(path) in stood else path], low[path])

        def told(tree: frozenset[str], stood: frozenset[str]) -> tuple:
            return judging.judged_less(old, new, before, after, tuple(path for path in PATHS if path in tree),
                                       stood.__contains__, cited)

        for tree in trees if moved else (frozenset(), frozenset(PATHS)):
            stood = tree | {origin(path) for path in tree}
            parts, asked = told(tree, stood), asked + 1
            if bool(parts) < any(less(path, stood) for path in tree):
                wrong.append((was, now, sorted(tree), "a file is judged less, and nothing is told"))
            if any(part.judged_before for part in parts) != any(less(path, stood) for path in tree):
                wrong.append((was, now, sorted(tree), "judged_before"))
            if parts:
                continue
            silent += 1
            # A path where no file stands is judged as much too; where a storage lives is what the stamp says.
            if any(falls(high[path], low[path]) for path in PATHS if path not in tree and (not moved or path == "a.md")):
                wrong.append((was, now, sorted(tree), "a path is judged less, and nothing is told"))
        # One file stood, at its place or at the one that its storage left, and the change adds the others.
        everything = frozenset(PATHS)
        for stood in [frozenset(), *(frozenset({each}) for each in PATHS)]:
            parts, asked = told(everything, stood), asked + 1
            had = any(less(path, stood) for path in PATHS if path in stood or origin(path) in stood)
            if any(part.judged_before for part in parts) != had:
                wrong.append((was, now, sorted(stood), "judged_before, where the change adds the others"))
    print(f"{asked} questions, {silent} silent")
    assert not wrong, f"{len(wrong)} of {asked}\n" + "\n".join(map(str, wrong[:4]))
