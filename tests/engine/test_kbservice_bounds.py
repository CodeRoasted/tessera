"""AC-333: under the smallest bounds a declaration allows, `max_results` 1 and `max_bytes` 4 096, set in the clone's
configuration at a second commit and in the trust file of a folder that holds that commit's export, each bounded
answer and each Truncation record over the import is the clone's, and so is each answer read on with `next_offset`."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from support import kbimport
from support.kbrepos import CONFIG, Sandbox, view_fixture

from test_kbservice_equality import ADDRESSES, NAMES, REGISTRIES, canonical, compared, widened

BOUNDS = "max_results = 1\nmax_bytes = 4096\n"
LISTS = {"cites": "cites", "cited_by": "cited_by"}
"""The lists of a brief a Truncation record names and the door reads on, each by its name in `list`."""
PAGES = 40
"""More pages than the longest list of the fixture has items: a chain of `next_offset` that passes it does not end."""


def first_calls() -> list[tuple[str, dict[str, Any]]]:
    out: list[tuple[str, dict[str, Any]]] = [("kinds", {})]
    out += [("list", {"registry": key}) for key in REGISTRIES]
    for address in ADDRESSES:
        out += [(tool, {"address": address}) for tool in ("resolve", "cites", "citers", "brief")]
    out += [("brief", {"address": name}) for name in NAMES]
    out += [("find", {"registry": key, "regex": "."}) for key in REGISTRIES]
    return out


def following(tool: str, arguments: dict[str, Any], answer: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """The calls that read on where `answer` was cut, one for each Truncation record that gives a `next_offset`."""
    out = []
    for record in (answer.get("bounds") or {}).get("truncated", []):
        if record.get("next_offset") is None:
            continue
        if tool != "brief":
            out.append((tool, {**arguments, "offset": record["next_offset"]}))
        elif record["field"] in LISTS:
            out.append((tool, {**arguments, "list": LISTS[record["field"]], "offset": record["next_offset"]}))
    return out


@pytest.fixture(scope="module")
def bounded(tmp_path_factory: pytest.TempPathFactory):
    """A function that sends calls to the door of the clone and to the door of the folder, both bounded: each call
    with its pair of answers. The clone is asked at the commit exported."""
    root = tmp_path_factory.mktemp("bounds")
    box = Sandbox(root / "box")
    folder = None
    try:
        clone = view_fixture(box)
        first = widened(box, clone)
        config = clone / CONFIG
        declared = config.read_text("utf-8")
        assert declared.count('clients = ["claude-code"]\n') == 1, declared
        box.write(config, declared.replace('clients = ["claude-code"]\n', 'clients = ["claude-code"]\n' + BOUNDS))
        commit = box.commit_all(clone, "the smallest bounds")
        box.push(clone)
        box.tessr(clone, "system", "fetch")
        assert commit != first
        file = kbimport.exported(box, clone, root / "out")
        publisher = kbimport.key(root / "keys")
        publisher.sign(kbimport.manifest_of(file))
        folder = kbimport.folder(root / "elsewhere" / "kb", [file],
                                 kbimport.trust({"upstream": publisher.line}, extra="[mcp]\n" + BOUNDS))
        at: Path = folder

        def ask(calls: list[tuple[str, dict[str, Any]]]) -> list[tuple[Any, Any, Any]]:
            treeless = ("cites", "citers", "kinds")
            here = [(tool, arguments if tool in treeless else {**arguments, "tree": commit})
                    for tool, arguments in calls]
            _, one = kbimport.session(box, clone, here)
            _, two = kbimport.session(box, at.parent, calls, "--kb", str(at))
            return list(zip(calls, one, two, strict=True))

        yield ask
    finally:
        if folder is not None:
            kbimport.stop(box, folder)
        box.stop()


def test_bounded_answers_and_each_page_read_on_are_the_clones_over_the_import(bounded):
    # refs: AC-333
    different, cut, read_on = [], set(), 0
    calls = first_calls()
    for page in range(PAGES):
        rest = []
        for (tool, arguments), clone, imported in bounded(calls):
            one, two = canonical(compared(clone.value)), canonical(compared(imported.value))
            if clone.refused != imported.refused or one != two:
                different.append(f"page {page}, {tool} {canonical(arguments)}\n  clone : {one}\n  import: {two}")
                continue
            if clone.refused:
                continue
            records = (clone.value.get("bounds") or {}).get("truncated", [])
            cut |= {(tool, record["field"]) for record in records}
            rest += following(tool, arguments, clone.value)
        read_on += len(rest)
        if different or not rest:
            break
        calls = rest
    else:
        pytest.fail(f"after {PAGES} pages a next_offset is still given: {calls[:3]}")
    assert not different, (f"{len(different)} bounded calls answer differently over the import, outside the stated "
                           "fields:\n" + "\n".join(different))
    assert {("cites", "cites"), ("citers", "citers"), ("list", "entries"), ("find", "hits"),
            ("brief", "cites"), ("brief", "cited_by")} <= cut, f"cut under one result an answer: {sorted(cut)}"
    assert read_on >= 20, f"{read_on} pages were read on with a next_offset"
