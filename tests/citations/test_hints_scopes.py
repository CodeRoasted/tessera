"""The Prompt hint reads an id in this clone first, then in the fetched store of each declared scope, and names no id
whose prefix neither declares (ADR-22.2.7).

One clone in local mode: `dec`, prefix `DEC`, grants `DEC-1` to `DEC-5`, `DEC-4` removed and `DEC-5` released; `prul`,
prefix `PRUL`, grants `PRUL-1` to `PRUL-3`."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from support.hint_messages import (configuration, declare_scope, entries, fetch_scopes, given, note_of, printed,
                                   recorded, recording, scope_store)
from support.kbimport import EVERYTHING, trust
from support.kbrepos import foreign
from support.view import ok
from support.world import local_repo_with, write_lf

TITLES = {1: "One", 2: "Two", 3: "Three", 4: "Four"}
NEAR = '- PRUL-3 "Third rule" (did you mean, for "RUL-3")'
PUB_THREE, ALT_THREE, PUB_NINE, PUB_NINETY = (
    foreign("pub", "RUL-3"), foreign("alt", "RUL-3"), foreign("pub", "DEC-9"), foreign("pub", "RUL-90"))
"""Addresses in the test's own scopes, built so this file cites none of them."""
THIRD = f'- {PUB_THREE} "Third"'
OTHER_TOOLS = ["/tmp/claude-1000/x", "UTF-8", "SHA-256", "layer-3", "PR-375", "CR-5"]
PADDED_THREE = foreign("pub", "RUL-003")
PUB = {("rul", "RUL"): {1: "First", 2: "Second", 3: "Third"},
       ("dec", "DEC"): {1: "Pub one", 4: "Pub four", 5: "Pub five", 9: "Pub nine"}}


def clone(world) -> Path:
    repo = world.repo("repo")
    for rel, text in {**entries("dec", "DEC", TITLES),
                      **entries("prul", "PRUL", {1: "First rule", 2: "Second rule", 3: "Third rule", 4: "Fourth rule"})}.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, text)
    world.commit_all(repo, "decisions")
    (repo / "docs/dec/DEC-4.md").unlink()
    world.commit_all(repo, "remove DEC-4")
    # A named file that holds no number of its own is granted DEC-5, and the reset below finds no DEC-5 and releases it.
    world.write_config(repo, configuration("scopes", ("dec", "DEC"), ("prul", "PRUL")).replace(
        'path = "docs/dec"\n', 'path = "docs/dec"\nfile_name = "{PREFIX}-{n}.md"\n'), remote="")
    world.commit_all(repo, "declare the registries")
    ok(world.tessr(repo, "setup", "converge"), "converge")
    ok(world.tessr(repo, "adopt", "docs/prul"), "adopt PRUL")
    write_lf(repo / "docs/dec/notes-x.md", "# Notes x\n\nUnnumbered.\n")
    world.commit_all(repo, "an unnumbered document")
    ok(world.tessr(repo, "adopt", "docs/dec"), "adopt DEC")
    plan = ok(world.tessr(repo, "ledger", "reset", "dec", "--plan", "--json"), "plan").json()
    assert [row["id"] for row in plan["released"]] == ["DEC-5"], plan
    ok(world.tessr(repo, "ledger", "reset", "dec", "--confirm", "dec", "--digest", plan["digest"]), "release DEC-5")
    return repo


def scoped(world, *, alt: dict[int, str] | None = None, policy: str | None = None) -> Path:
    """`clone`, with `pub` declared and fetched, its `RUL` read under the cite policy `policy` when one is given, and
    `alt` too when it is given what its `RUL` grants."""
    repo = clone(world)
    declare_scope(world, repo, "pub", scope_store(world, "pub", PUB if policy is None else {
        (*declared, f'cite_policy = "{policy}"') if declared[0] == "rul" else declared: titles
        for declared, titles in PUB.items()}))
    if alt is not None:
        declare_scope(world, repo, "alt", scope_store(world, "alt", {("rul", "RUL"): alt}))
    fetch_scopes(world, repo)
    return repo


def items(world, repo: Path, text: str) -> list[dict]:
    return ok(world.tessr(repo, "system", "hint", "--json", "-", stdin=text.encode("utf-8")), text).json()["items"]


# -- a prefix nothing declares -------------------------------------------------------------------------------------

@pytest.mark.parametrize("with_scope", [False, True], ids=["no scope", "a scope"])
def test_an_id_of_another_tool_gives_no_output_and_changes_no_answer(world, with_scope):
    # refs: AC-draft-dfc1fc-5
    repo = scoped(world) if with_scope else clone(world)
    texts = [f"see {span}" for span in OTHER_TOOLS] + ["see " + ", ".join(OTHER_TOOLS)]
    assert {text: (printed(world, repo, text), items(world, repo, text)) for text in texts} == \
        dict.fromkeys(texts, ("", []))
    alone = printed(world, repo, "see DEC-1")
    assert note_of(alone).split("\n")[1:] == ['- DEC-1 "One"'], alone
    assert {text: printed(world, repo, f"{text} and DEC-1") for text in texts} == dict.fromkeys(texts, alone)


def test_an_undeclared_prefix_one_letter_away_gives_a_near_item_or_nothing(world):
    # refs: AC-draft-dfc1fc-5
    repo = clone(world)
    assert given(world, repo, "see RUL-3") == [NEAR]
    assert printed(world, repo, "see RUL-90") == ""
    assert given(world, repo, "see RUL-4") == ['- PRUL-4 "Fourth rule" (did you mean, for "RUL-4")']


# -- one scope -----------------------------------------------------------------------------------------------------

def test_a_bare_id_one_scope_holds_gives_the_scopes_document(world):
    # refs: AC-draft-dfc1fc-5
    repo = scoped(world)
    assert [given(world, repo, text) for text in ("see RUL-3", f"see {PUB_THREE}", "see DEC-9")] == [
        [THIRD], [THIRD], [f'- {PUB_NINE} "Pub nine"']]
    [item] = items(world, repo, "see RUL-3")
    assert (item["address"], item["class"], item["span"], item["title"]) == (PUB_THREE, "address", "RUL-3", "Third")


def test_a_number_granted_here_once_is_never_looked_up_in_a_scope(world):
    # refs: AC-draft-dfc1fc-5
    """Green control: a build that looks in the scope for a removed or a released number fails here."""
    repo = scoped(world)
    assert given(world, repo, "see DEC-1") == ['- DEC-1 "One"']
    [removed] = given(world, repo, "see DEC-4")
    assert removed.startswith("- not resolved here: DEC-4 (removed by "), removed
    assert given(world, repo, "see DEC-5") == ["- not resolved here: DEC-5 (released)"]
    for text in ("see DEC-1", "see DEC-4", "see DEC-5"):
        assert "pub::" not in printed(world, repo, text), text


def test_an_id_no_scope_holds_is_named_with_the_scope_that_declares_its_prefix(world):
    # refs: AC-draft-dfc1fc-5
    repo = scoped(world)
    assert [given(world, repo, text) for text in ("see RUL-90", f"see {PUB_NINETY}")] == [
        ["- not resolved here: RUL-90 (not in the scope pub)"], [f"- not resolved here: {PUB_NINETY} (not in the scope pub)"]]
    assert [item["class"] for item in items(world, repo, "see RUL-90")] == ["unresolved"]
    # `PRUL-4` is one letter away, and offered where no Scope declares `RUL`.
    assert given(world, repo, "see RUL-4") == ["- not resolved here: RUL-4 (not in the scope pub)"]


def test_the_notice_names_an_id_no_scope_holds_as_any_other(world):
    # refs: AC-draft-dfc1fc-5
    repo = scoped(world)
    said = {span: json.loads(printed(world, repo, f"see {span}")).get("systemMessage") for span in ("RUL-90", PUB_NINETY)}
    assert said == {span: f"tessr: not resolved: {span}" for span in said}


@pytest.mark.parametrize("policy", ["relaxed", "strict"])
def test_leading_zeros_never_hide_a_scopes_document_whatever_its_cite_policy(world, policy):
    # refs: AC-draft-dfc1fc-5
    repo = scoped(world, policy=policy)
    whole = printed(world, repo, "see RUL-3")
    assert note_of(whole).split("\n")[1:] == [THIRD], whole
    assert {span: printed(world, repo, f"see {span}") for span in ("RUL-003", PADDED_THREE)} == {
        "RUL-003": whole, PADDED_THREE: whole}
    [item] = items(world, repo, "see RUL-003")
    assert (item["address"], item["class"], item["span"]) == (PUB_THREE, "address", "RUL-003")


def test_leading_zeros_are_no_number_of_their_own_for_a_prefix_declared_here(world):
    # refs: AC-draft-dfc1fc-5
    """`DEC-009` was never granted here and `pub` holds `DEC-9`; `DEC-001` is the clone's own `DEC-1`."""
    repo = scoped(world)
    assert [given(world, repo, text) for text in ("see DEC-009", "see DEC-001")] == [
        [f'- {PUB_NINE} "Pub nine"'], ['- DEC-1 "One"']]


def test_a_scopes_prefix_in_another_case_prints_nothing(world):
    # refs: AC-draft-dfc1fc-5
    """`PRUL-3`, offered for `rul-3` with no scope declared, would be another document than the one meant."""
    repo = scoped(world)
    assert (printed(world, repo, "see rul-3"), items(world, repo, "see rul-3")) == ("", [])
    assert "pub::" not in printed(world, repo, "see dec-9")


def test_an_id_neither_holds_of_a_prefix_declared_here_reads_as_with_no_scope(world):
    # refs: AC-draft-dfc1fc-5
    """Green control: a build that names the scope for a prefix this clone declares fails here."""
    repo = clone(world)
    alone = printed(world, repo, "see DEC-90")
    assert note_of(alone).split("\n")[1:] == ["- not resolved here: DEC-90 (never granted in dec, counter 5)"], alone
    declare_scope(world, repo, "pub", scope_store(world, "pub", PUB))
    fetch_scopes(world, repo)
    assert printed(world, repo, "see DEC-90") == alone


# -- two scopes ----------------------------------------------------------------------------------------------------

def test_a_second_scope_that_does_not_hold_the_id_changes_only_what_is_said_of_an_id_none_holds(world):
    # refs: AC-draft-dfc1fc-5
    repo = scoped(world, alt={1: "One"})
    assert [given(world, repo, text) for text in ("see RUL-3", "see RUL-90")] == [
        [THIRD], ["- not resolved here: RUL-90 (not in the scopes alt, pub)"]]


def test_an_id_two_scopes_hold_gives_one_ambiguous_item_with_both(world):
    # refs: AC-draft-dfc1fc-5
    repo = scoped(world, alt={1: "One", 2: "Two", 3: "Alt third"})
    [item] = items(world, repo, "see RUL-3")
    assert (item["class"], item.get("candidates")) == ("ambiguous", [ALT_THREE, PUB_THREE]), item
    assert given(world, repo, "see RUL-3") == [f"- RUL-3, one of {ALT_THREE}, {PUB_THREE}"]


# -- a scope never fetched -----------------------------------------------------------------------------------------

def test_a_scope_never_fetched_is_not_read_and_nothing_reaches_the_network(world):
    # refs: AC-draft-dfc1fc-5
    """Green control: a build that fetches the scope to answer fails here. The engine starts under the recorder, so what
    it runs and connects to is recorded too."""
    repo = clone(world)
    declare_scope(world, repo, "pub", scope_store(world, "pub", PUB))
    ok(world.tessr(repo, "system", "engine", "stop"), "stop the engine")
    env, log = recording(world, "network")
    assert note_of(printed(world, repo, "see RUL-3", env=env)).split("\n")[1:] == [NEAR]
    assert printed(world, repo, f"see {PUB_NINETY}", env=env) == ""
    seen = recorded(log)
    connected = {said["args"][0] for said in seen if said["event"] == "socket.connect"}
    processes = [said["args"][1] for said in seen if said["event"] == "subprocess.Popen"]
    assert any("tessr.engine.engine" in str(said["argv"]) for said in seen), "the engine's process was not recorded"
    assert connected and all("127.0.0.1" in place for place in connected), connected
    reaching = [text for text in processes if any(f"'{word}'" in text for word in ("fetch", "ls-remote", "clone", "pull"))]
    assert reaching == [], reaching


# -- over an import ------------------------------------------------------------------------------------------------

def test_a_bare_id_over_an_import_is_answered_as_in_a_clone_that_fetched_no_scope(world):
    # refs: AC-333
    """The import never gives a near item, so the clone's are set aside, as AC-333 says. The same clone, its scope
    fetched, answers otherwise."""
    text = "see RUL-3, RUL-90 and DEC-2"
    repo = local_repo_with(world, {**entries("dec", "DEC", TITLES), **entries("prul", "PRUL", {3: "Third rule"})},
                           registries=configuration("scopes", ("dec", "DEC"), ("prul", "PRUL")),
                           adopt=("docs/dec", "docs/prul"))
    declare_scope(world, repo, "pub", scope_store(world, "pub", PUB))

    def answer(cwd: Path, env: dict[str, str]) -> list[tuple[str, str]]:
        out = ok(world.tessr(cwd, "system", "hint", "--json", "-", stdin=text.encode("utf-8"), env=env), text)
        return [(item["address"], item["class"]) for item in out.json()["items"] if item["class"] != "near"]

    unfetched = answer(repo, {})
    folder = world.root / "elsewhere" / "kb"
    folder.mkdir(parents=True)
    ok(world.tessr(repo, "system", "identity"), "give the repository its fingerprint")
    write_lf(world.root / "views.toml", EVERYTHING)
    ok(world.tessr(repo, "kb", "export", "all", "--policy", str(world.root / "views.toml"), "--out",
                   str(folder / "all.kb.zip")), "export")
    write_lf(folder / "trust.toml", trust(trusted=("all.kb.zip",)))
    away = {"TESSR_KB_DIR": str(folder)}
    try:
        imported = answer(folder.parent, away)
    finally:
        world.tessr(folder.parent, "system", "engine", "stop", env=away)
    assert unfetched == imported == [("DEC-2", "address")], (unfetched, imported)
    fetch_scopes(world, repo)
    assert answer(repo, {}) == [(PUB_THREE, "address"), ("DEC-2", "address"), ("RUL-90", "unresolved")]
