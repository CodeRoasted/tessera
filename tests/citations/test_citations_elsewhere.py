"""An id with no document is no Citation as the text of a link that places it elsewhere, and `check` counts it
(AC-draft-4ba790-5)."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.lazy import Remote
from support.lsp import Session, semantic_tokens
from support.urls import declaring, edited, errors, landed, located

ACME = "https://git.example/acme"
ISSUES = f"{ACME}/docs/issues/"
BASE = """\
schema = 15

[project]
name = "elsewhere"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"

[registries.plans]
prefix = "PLAN"
title = "Plans"
counter_start = 1

[registries.plans.storage]
kind = "directory"
path = "docs/plans"

[mcp]
clients = ["claude-code"]
"""
DECLARED = declaring(BASE, [f"{ACME}/docs/blob/main/{{path}}"], notes=[ISSUES + "{n}"], plans=[f"{ACME}/plans/{{n}}"])
ELSEWHERE = (
    "# Elsewhere\n\n"
    f"[NOTE-40]({ISSUES}40)\n\n[NOTE-41: a plan](https://other.example/notes/7)\n\n[NOTE-42]\n\n[NOTE-42]: {ISSUES}42\n\n"
    f"[NOTE-0043]({ISSUES}43)\n\n[NOTE-44.scope]({ISSUES}44)\n\n[![NOTE-45](https://img.example/b.svg)]({ISSUES}45)\n")
NAMED = [(3, 2, "NOTE-40", ISSUES + "40"), (5, 2, "NOTE-41", "https://other.example/notes/7"),
         (7, 2, "NOTE-42", ISSUES + "42"), (9, 2, "NOTE-42", ISSUES + "42"), (11, 2, "NOTE-0043", ISSUES + "43"),
         (13, 2, "NOTE-44.scope", ISSUES + "44"), (15, 4, "NOTE-45", ISSUES + "45")]
REFUSED = (
    "# Refused\n\n## Notes\n\n"
    f"[NOTE-50]({ISSUES}51)\n\n[NOTE-52]({ACME}/plans/52)\n\n[NOTE-53]({ACME}/docs/blob/main/README.md)\n\n"
    f"[NOTE-54](#notes)\n\nNOTE-55, see {ISSUES}55\n\n![NOTE-56](https://img.example/b.svg)\n\n"
    f"[NOTE-2]({ISSUES}2) and [NOTE-3]({ISSUES}3)\n")
UNKNOWN = [("E-CITE-UNKNOWN", f"refused.md:{line}") for line in (5, 7, 9, 11, 13, 15)]
LINE = ("named elsewhere: 7 ids in 1 file, each the text of a link that leads elsewhere (tessr check --json lists them)")


def ok(result):
    assert result.code == 0, result.out + result.err
    return result


def cloned(world) -> tuple[Path, Path]:
    """The criterion's remote and a clone of it, neither key declared yet: `NOTE-2` retired with its file removed,
    `NOTE-3` granted on a branch that is not merged, `PLAN` with no Entry; the two files are not there yet."""
    remote = world.seeded_remote(BASE, {"README.md": "# Readme\n"})
    clone = world.clone(remote, "clone")
    ok(world.tessr(clone, "setup", "converge"))
    for title in ("First", "Second"):
        ok(world.tessr(clone, "mint", "notes", title))
    world.commit_all(clone, "two notes")
    ok(world.tessr(clone, "retire", "--now", "NOTE-2", "--reason", "dropped"))
    (clone / "docs/notes/NOTE-2.md").unlink()
    world.commit_all(clone, "the second retired")
    world.git(clone, "push", "-q", "origin", "main")
    world.git(clone, "switch", "-q", "-c", "side")
    ok(world.tessr(clone, "mint", "notes", "Third"))
    world.commit_all(clone, "the third")
    world.git(clone, "push", "-q", "origin", "side")
    world.git(clone, "switch", "-q", "main")
    ok(world.tessr(clone, "system", "fetch"))
    return remote, clone


def held(world, clone: Path, **files: str) -> Path:
    for name, text in files.items():
        edited(clone, f"{name}.md", text)
    world.commit_all(clone, "files")
    world.git(clone, "push", "-q", "origin", "main")
    return clone


def named(result) -> list[tuple]:
    items = result.json().get("named_elsewhere", [])
    assert all(set(item) == {"path", "line", "column", "written", "destination"} for item in items), items
    assert all(item["path"] == "elsewhere.md" for item in items), items
    return [(item["line"], item["column"], item["written"], item["destination"]) for item in items]


def test_the_seven_ids_are_counted_and_every_other_id_is_refused_as_before(world):
    # refs: AC-draft-4ba790-5
    _, clone = cloned(world)
    held(world, clone, elsewhere=ELSEWHERE, refused=REFUSED)
    before = world.tessr(clone, "check", "--json")
    other = [error for error in errors(before) if error["location"].startswith("refused.md:17:")]
    assert len(other) == 2 and all(error["code"] != "E-CITE-UNKNOWN" for error in other), before.out
    assert len([error for error in errors(before) if error["location"].startswith("elsewhere.md")]) == 7, before.out
    landed(world, clone, DECLARED, remote="origin")
    result = world.tessr(clone, "check", "--json")
    assert (result.code, located(result)[:6]) == (1, UNKNOWN), result.out
    assert errors(result)[6:] == other, f"a retired id and a pending one keep their findings: {result.out}"
    assert named(result) == NAMED
    lines = world.tessr(clone, "check").out.splitlines()
    assert LINE in lines and lines.index(LINE) < next(
        at for at, line in enumerate(lines) if line.startswith("stamp: ")), lines


def test_an_id_named_elsewhere_is_no_citation_for_any_reader_and_starts_no_fetch(world):
    # refs: AC-draft-4ba790-5
    remote, clone = cloned(world)
    held(world, clone, elsewhere=ELSEWHERE)
    landed(world, clone, DECLARED, remote="origin")
    counting = Remote(world, remote)
    counting.counting(clone)
    result = world.tessr(clone, "check", "--json")
    assert (result.code, errors(result), result.json()["fetched"]) == (0, [], None), result.out
    assert counting.served() == 0, "an id named elsewhere started a fetch"
    graph = world.tessr(clone, "system", "graph", "--json").json()
    assert graph["citations"] == [], graph["citations"]
    edited(clone, "wrong.md", "# Wrong\n\nNOTE-60\n")
    world.git(clone, "add", "wrong.md")
    session = Session(world, clone)
    try:
        uri = session.open("elsewhere.md")
        assert semantic_tokens(session, "elsewhere.md") == []
        assert session.diagnostics(session.open("wrong.md")), "the control gives a diagnostic"
        told = [message for message in session.unread if message.get("params", {}).get("uri") == uri]
    finally:
        session.close()
    assert all(message["params"].get("diagnostics") == [] for message in told), told


def test_an_entry_s_graph_holds_no_item_for_an_id_named_elsewhere(world):
    # refs: AC-draft-4ba790-5
    """In an Entry's own document, where the graph would hold the item."""
    _, clone = cloned(world)
    path = "docs/notes/NOTE-1.md"
    edited(clone, path, (clone / path).read_text("utf-8") + f"\n[NOTE-40]({ISSUES}40) and [NOTE-1](https://x.example/1)\n")
    world.commit_all(clone, "an id elsewhere")
    landed(world, clone, DECLARED, remote="origin")
    graph = ok(world.tessr(clone, "system", "graph", "--json")).json()
    assert [item["span"] for item in graph["citations"] if item["kind"] == "address"] == ["NOTE-1"], graph["citations"]


def test_an_id_with_a_document_stays_a_citation_wherever_its_link_leads(world):
    # refs: AC-draft-4ba790-5
    _, clone = cloned(world)
    held(world, clone, cited="# Cited\n\n[NOTE-1](https://other.example/notes/1)\n", elsewhere=ELSEWHERE)
    landed(world, clone, DECLARED, remote="origin")
    assert "\n  cited.md:3 · not in a numbered document\n" in ok(world.tessr(clone, "brief", "NOTE-1")).out


def test_in_history_nothing_changes(world):
    # refs: AC-draft-4ba790-5
    _, clone = cloned(world)
    held(world, clone, elsewhere=ELSEWHERE)
    history = '\n[citations]\nhistory = ["elsewhere.md"]\n'
    landed(world, clone, BASE + history, remote="origin", message="history")
    before = world.tessr(clone, "check", "--json").json()["history"]
    landed(world, clone, DECLARED + history, remote="origin")
    result = ok(world.tessr(clone, "check", "--json"))
    assert result.json()["history"] == before and len(before) == 7, result.out
    assert "named elsewhere" not in world.tessr(clone, "check").out and named(result) == []


def test_without_the_registry_s_urls_the_seven_are_refused(world):
    # refs: AC-draft-4ba790-5
    _, clone = cloned(world)
    held(world, clone, elsewhere=ELSEWHERE)
    landed(world, clone, DECLARED, remote="origin")
    ok(world.tessr(clone, "check"))
    landed(world, clone, DECLARED.replace(f'urls = ["{ISSUES}{{n}}"]\n', ""), remote="origin", message="removed")
    result = world.tessr(clone, "check", "--json")
    assert located(result) == [("E-CITE-UNKNOWN", f"elsewhere.md:{line}") for line, *_ in NAMED], result.out
    assert "named elsewhere" not in world.tessr(clone, "check").out and named(result) == []


def test_once_adopted_the_id_is_a_citation(world):
    # refs: AC-draft-4ba790-5
    _, clone = cloned(world)
    held(world, clone, elsewhere=ELSEWHERE)
    landed(world, clone, DECLARED, remote="origin")
    edited(clone, "docs/notes/NOTE-40.md", "# NOTE-40 — Fortieth\n")
    world.commit_all(clone, "a document")
    world.git(clone, "push", "-q", "origin", "main")
    ok(world.tessr(clone, "adopt", "docs/notes"))
    assert "\n  elsewhere.md:3 · not in a numbered document\n" in ok(world.tessr(clone, "brief", "NOTE-40")).out
    assert named(ok(world.tessr(clone, "check", "--json"))) == NAMED[1:]


@pytest.mark.parametrize("line, refused", [
    (f"[NOTE-40 and NOTE-57]({ISSUES}40)", ["NOTE-57"]),
    (f"[a plan]({ISSUES}40) for NOTE-40", ["NOTE-40"]),
    (f"[NOTE-40]({ISSUES}40), then NOTE-40 again", ["NOTE-40"]),
    ("[NOTE-40](http://GIT.example/acme/docs/issues/0040/files)", []),
    ("[NOTE-40](mailto:notes@other.example)", ["NOTE-40"]),
    ("[NOTE-40](//other.example/40)", ["NOTE-40"]),
    ("[NOTE-40](README.md)", ["NOTE-40"]),
    ("[NOTE-40][gone]", ["NOTE-40"]),
    (f"[NOTE-40]({ACME}/docs/blob/0a1b2c3d/README.md)", []),
    (f"[PLAN-3]({ISSUES}3)", ["PLAN-3"]),
    (f"[PLAN-3]({ACME}/plans/3)", [])])
def test_what_places_an_id_elsewhere_and_what_does_not(world, line, refused):
    # refs: AC-draft-4ba790-5
    """The four conditions of ADR-draft-4ba790-1, 2.5, one id at a time: the link's text alone, the id's own number, the
    template of its own Registry, an `http` or `https` URL."""
    _, clone = cloned(world)
    held(world, clone, one=f"# One\n\n{line}\n")
    landed(world, clone, DECLARED, remote="origin")
    result = world.tessr(clone, "check", "--json")
    assert [(error["code"], error["found"]) for error in errors(result)] == [
        ("E-CITE-UNKNOWN", token) for token in refused], result.out


def test_an_id_of_a_registry_that_declares_no_urls_is_refused_whatever_another_declares(world):
    # refs: AC-draft-4ba790-5
    _, clone = cloned(world)
    held(world, clone, one="# One\n\n[PLAN-9](https://other.example/9) and [NOTE-41](https://other.example/41)\n")
    landed(world, clone, declaring(BASE, notes=[ISSUES + "{n}"]), remote="origin")
    result = world.tessr(clone, "check", "--json")
    assert [(error["code"], error["found"]) for error in errors(result)] == [("E-CITE-UNKNOWN", "PLAN-9")], result.out
