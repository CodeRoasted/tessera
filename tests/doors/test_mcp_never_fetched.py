"""What a read answers in a clone that never fetched its Ledgers and cannot reach its remote: a refusal that names the
fetch, never an empty list, which would say that no document exists.

The remote declares two directory registries, `doc` and `notes`, and a Global registry whose key, `aaa`, sorts before
theirs; `DOC-1` cites `DOC-2`. The clone is a plain `git clone`, whose remote is then set to a path that holds no
repository. The controls are the same clone once its Ledgers are fetched, a Registry that has no Ledger yet beside
one that has, and Local mode."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.mcp import Mcp
from support.unfetched import (FETCH, FILES, LEXICON, NAMES, REGISTRIES, cut_off, declared, names_that_lost_a_row,
                               never_fetched, or_start, published, refusals, then_brief, then_status)
from support.world import local_repo_with, write_lf

OF_AN_ADDRESS = [(tool, {"address": address}, "doc", then_brief(address))
                 for tool in ("cites", "citers") for address in ("DOC-1", "DOC-1.scope", "DOC-9")]
OF_A_REGISTRY = [
    ("list", {"registry": "doc"}, "doc", then_status("doc")),
    ("list", {"registry": "notes"}, "notes", then_status("notes")),
    ("find", {"registry": "doc"}, "doc", then_status("doc")),
    ("find", {"registry": "NOTE"}, "notes", then_status("notes")),
    ("find", {"registry": "doc", "words": "Harbour"}, "doc", then_status("doc")),
    ("find", {"registry": "notes", "plan": True}, "notes", then_status("notes")),
]
OF_EVERY_REGISTRY = [
    ("find", {"words": "Harbour"}, "doc", then_status("doc")),
    ("find", {"words": "nowhere"}, "doc", then_status("doc")),
    ("find", {"plan": True}, "doc", then_status("doc")),
]


@pytest.mark.parametrize("asked", [
    pytest.param([OF_AN_ADDRESS[0]], id="cites"),
    pytest.param([OF_AN_ADDRESS[3]], id="citers"),
    pytest.param(OF_AN_ADDRESS, id="every-address"),
    pytest.param(OF_A_REGISTRY[:2], id="list"),
    pytest.param(OF_A_REGISTRY[2:], id="find-in-one"),
    pytest.param(OF_EVERY_REGISTRY, id="find-in-every"),
])
def test_offline_no_read_answers_from_a_view_that_holds_no_ledger(world, asked):
    # refs: AC-560, ADR-22.2.5
    clone = never_fetched(world, published(world))
    cut_off(world, clone)
    door = Mcp(world, clone)
    assert refusals(door, asked) == {}
    assert door.close() == 0


def test_offline_a_find_in_every_registry_names_the_global_registry_last(world):
    # refs: ADR-22.2.5
    """The Global registry's key sorts first and its Ledger is missing too."""
    clone = never_fetched(world, published(world, REGISTRIES + NAMES, {**FILES, "docs/lexicon.md": LEXICON}))
    cut_off(world, clone)
    door = Mcp(world, clone)
    assert refusals(door, OF_EVERY_REGISTRY) == {}
    assert door.close() == 0


def test_a_remote_that_holds_no_ledger_yet_is_answered_from_the_files(world):
    # refs: AC-560, ADR-22.2.5
    """The remote answers, and its first convergence has not run: the door's fetch brings no Ledger, which answers."""
    clone = never_fetched(world, published(world, ledgers=False))
    door = Mcp(world, clone)
    assert door.data("brief", {"address": "DOC-1"})["node"]["address"] == "DOC-1"
    shown_whole(answers(door))
    assert door.data("check", {})["errors"] == []
    assert [item["address"] for item in door.data("hint", {"text": "see DOC-1"})["items"]] == ["DOC-1"]
    assert door.close() == 0
    assert world.git(clone, "for-each-ref", "refs/tessera/fetched") == "", "the premise: no Ledger came"


ON_THE_COMMAND_LINE = [
    pytest.param(["doc"], "doc", id="one"),
    pytest.param(["notes", "Tide"], "notes", id="one-by-a-word"),
    pytest.param(["doc", "--plan"], "doc", id="one-planned"),
    pytest.param(["--plan"], "doc", id="every-planned"),
    pytest.param(["--every-registry", "Harbour"], "doc", id="every-by-a-word"),
]


@pytest.mark.parametrize("argv, key", ON_THE_COMMAND_LINE)
def test_find_on_the_command_line_fetches_and_answers(world, argv, key):
    # refs: AC-560, ADR-22.2.5, ADR-36.2
    clone = never_fetched(world, published(world))
    shown = world.tessr(clone, "find", *argv)
    assert shown.code == 0 and "E-CHECK-LEDGER" not in shown.out + shown.err, shown.out + shown.err
    assert f"/{key}" in world.git(clone, "for-each-ref", "refs/tessera/fetched"), "find fetched nothing"


@pytest.mark.parametrize("argv, key", ON_THE_COMMAND_LINE)
def test_offline_find_on_the_command_line_is_refused(world, argv, key):
    # refs: AC-560, ADR-22.2.5, ADR-36.2
    """The refusal is the one `tessr brief` gives, exit status included, but for its `next:`."""
    clone = never_fetched(world, published(world))
    cut_off(world, clone)
    shown = world.tessr(clone, "find", *argv)
    coded = world.tessr(clone, "find", *argv, "--json")
    assert shown.err.startswith(f"tessr: error[E-CHECK-LEDGER]: refs/tessera/alloc/{key}: "), shown.out + shown.err
    assert shown.err.rstrip("\n").splitlines()[-1].strip() == f"next: {then_status(key)}" and shown.out == "", shown.err
    error = coded.json()["error"]
    assert (error["code"], error["location"], error["next"]) == (
        "E-CHECK-LEDGER", f"refs/tessera/alloc/{key}", then_status(key)), coded.out
    assert shown.code == coded.code == world.tessr(clone, "brief", "DOC-1").code


def test_offline_the_reads_that_need_no_ledger_and_the_refusals_of_brief_and_resolve_stay(world):
    # refs: AC-560, ADR-22.2.5, ADR-22.2.4
    clone = never_fetched(world, published(world))
    cut_off(world, clone)
    door = Mcp(world, clone)
    assert refusals(door, [("brief", {"address": "DOC-1"}, "doc", then_brief("DOC-1")),
                           ("brief", {"address": "NOTE-1", "short": True}, "notes", then_brief("NOTE-1")),
                           ("resolve", {"address": "DOC-1"}, "doc", f"{FETCH} && tessr resolve DOC-1")]) == {}
    kinds = door.data("kinds", {})
    assert [(row["registry"], row["counter"]) for row in kinds["registries"]] == [("doc", None), ("notes", None)]
    hint = door.data("hint", {"text": "see DOC-1"})
    assert (hint["items"], hint["partial"], hint["partial_reason"]) == ([], True, "unfetched"), hint
    checked = door.data("check", {})
    assert [(item["code"], item["location"], item["next"]) for item in checked["errors"]] == [
        ("E-CHECK-LEDGER", f"refs/tessera/alloc/{key}", FETCH) for key in ("doc", "notes")], checked
    assert checked["exit"] == 2, checked
    for tool in ("list", "find"):
        result = door.tool(tool, {"registry": "absent"})
        assert result.get("isError") is True and "E-CHECK-LEDGER" not in result["content"][0]["text"], result
    assert door.close() == 0
    status = world.tessr(clone, "status", "doc")
    assert status.code == 0 and "counter unknown (ledgers not fetched)" in status.out, status.out
    assert f"next: {FETCH} && tessr status doc" in status.out, status.out


OF_THE_NAMES = {
    "brief": ("brief", {"address": "Keel"}, "aaa", or_start(then_brief("Keel"))),
    "brief-by-number": ("brief", {"address": "WORD-2"}, "aaa", or_start(then_brief("WORD-2"))),
    "resolve": ("resolve", {"address": "WORD-2"}, "aaa", or_start(f"{FETCH} && tessr resolve WORD-2")),
    "cites": ("cites", {"address": "Keel"}, "aaa", or_start(then_brief("Keel"))),
    "citers": ("citers", {"address": "Keel"}, "aaa", or_start(then_brief("Keel"))),
    "citers-by-number": ("citers", {"address": "WORD-2"}, "aaa", or_start(then_brief("WORD-2"))),
    "list": ("list", {"registry": "aaa"}, "aaa", or_start(then_status("aaa"))),
    "find": ("find", {"registry": "aaa"}, "aaa", or_start(then_status("aaa"))),
    "find-by-prefix": ("find", {"registry": "WORD", "words": "Keel"}, "aaa", or_start(then_status("aaa"))),
}


@pytest.mark.parametrize("read", OF_THE_NAMES)
def test_offline_no_read_counts_the_number_of_a_name_from_the_rows_that_stand(world, read):
    # refs: AC-560, ADR-22.2.5
    clone = never_fetched(world, names_that_lost_a_row(world))
    cut_off(world, clone)
    door = Mcp(world, clone)
    assert refusals(door, [OF_THE_NAMES[read]]) == {}
    assert door.close() == 0


def test_a_brief_of_a_name_in_a_shell_gives_the_number_its_ledger_holds(world):
    # refs: AC-560, ADR-22.2.5
    """The remote answers, and `brief` fetches where a Ledger is missing, as it does for `DOC-1`."""
    remote = names_that_lost_a_row(world)
    clone = never_fetched(world, remote)
    named = world.tessr(clone, "brief", "Keel", "--json")
    assert named.code == 0 and named.json()["node"]["address"] == "WORD-2", named.out + named.err
    other = world.clone(remote, "other")
    assert world.tessr(other, "brief", "DOC-1", "--json").json()["node"]["address"] == "DOC-1"


def test_the_first_read_of_a_name_answers_its_number_when_the_remote_does(world):
    # refs: ADR-22.2.5
    clone = never_fetched(world, names_that_lost_a_row(world))
    door = Mcp(world, clone)
    assert door.data("brief", {"address": "Keel"})["node"]["address"] == "WORD-2"
    assert [item["address"] for item in door.data("find", {"registry": "aaa", "words": "Quill"})["hits"]] == ["WORD-3"]
    assert door.close() == 0


def just_declared(world, files: dict[str, str]) -> Path:
    """A clone that fetched its Ledgers, where `specs` was then declared and landed with `files`; it has no Ledger."""
    remote = published(world)
    clone = never_fetched(world, remote)
    config = clone / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8") + declared("specs", "SPEC"))
    for path, text in files.items():
        (clone / path).parent.mkdir(parents=True, exist_ok=True)
        write_lf(clone / path, text)
    world.commit_all(clone, "a registry more")
    world.git(clone, "push", "-q", "origin", "HEAD:main")
    assert world.tessr(clone, "system", "fetch").code == 0
    assert "refs/tessera/alloc/specs" not in world.remote_refs(remote), "the premise: no Ledger yet"
    return clone


DRAFT = "docs/specs/draft.md"
UNDECIDED = [
    ("brief", {"address": "SPEC-1"}), ("resolve", {"address": "SPEC-1"}), ("cites", {"address": "SPEC-1"}),
    ("citers", {"address": "SPEC-1"}), ("list", {"registry": "specs"}), ("find", {"registry": "specs"}),
    ("find", {"registry": "specs", "plan": True}), ("find", {"words": "Quay"}), ("find", {"plan": True}),
]


def test_a_registry_just_declared_over_an_unnumbered_file_is_refused_as_check_refuses_it(world):
    # refs: AC-560, ADR-22.2.5, ADR-8.2
    clone = just_declared(world, {DRAFT: "# A draft\n\nA text.\n"})
    door = Mcp(world, clone)
    [error] = door.data("check", {})["errors"]
    assert (error["code"], error["location"]) == ("E-CHECK-LEDGER", "refs/tessera/alloc/specs"), error
    assert DRAFT in error["next"], error
    assert refusals(door, [(*asked, "specs", error["next"]) for asked in UNDECIDED]) == {}
    shell = world.tessr(clone, "find", "specs", "--json").json()
    assert shell.get("error", {}).get("next") == error["next"], shell
    assert door.close() == 0


def test_beside_a_registry_just_declared_the_others_answer_and_so_does_it_once_its_folder_is_decided(world):
    # refs: AC-560, ADR-22.2.5
    clone = just_declared(world, {DRAFT: "# A draft\n\nA text.\n"})
    door = Mcp(world, clone)
    assert [hit["address"] for hit in door.data("find", {"registry": "doc", "words": "Quay"})["hits"]] == ["DOC-2"]
    assert [item["address"] for item in door.data("list", {"registry": "doc"})["entries"]] == ["DOC-1", "DOC-2"]
    (clone / DRAFT).unlink()
    assert door.data("list", {"registry": "specs"})["entries"] == []
    assert door.data("find", {"registry": "specs"})["hits"] == []
    assert [hit["address"] for hit in door.data("find", {"words": "Quay"})["hits"]] == ["DOC-2"]
    write_lf(clone / "docs/specs/SPEC-1.md", "# SPEC-1 — Berth\n\nA text.\n")
    assert [item["address"] for item in door.data("list", {"registry": "specs"})["entries"]] == ["SPEC-1"]
    assert door.close() == 0


def answers(door: Mcp) -> dict[str, list[str]]:
    """What the door's reads of a clone that holds the Ledgers name, by read."""
    return {
        "cites": [item["address"] for item in door.data("cites", {"address": "DOC-1"})["cites"]],
        "citers": [item["path"] for item in door.data("citers", {"address": "DOC-2"})["citers"]],
        "list": [item["address"] for item in door.data("list", {"registry": "doc"})["entries"]],
        "find": [hit["address"] for hit in door.data("find", {"registry": "notes"})["hits"]],
        "every": [hit["address"] for hit in door.data("find", {"words": "Quay"})["hits"]],
        "nothing": door.data("find", {"words": "nowhere"})["hits"],
        "plan": [row["registry"] for row in door.data("find", {"plan": True})["registries"]],
    }


def shown_whole(answer: dict[str, list[str]]) -> None:
    assert answer["cites"] == ["DOC-2"] and answer["list"] == ["DOC-1", "DOC-2"], answer
    assert answer["citers"] == ["docs/doc/DOC-1.md"], answer
    assert answer["find"][:1] == ["NOTE-1"] and answer["every"] == ["DOC-2"], answer
    assert answer["nothing"] == [] and answer["plan"] == ["doc", "notes"], answer


def test_a_clone_that_fetched_once_answers_offline(world):
    # refs: AC-560, ADR-22.2.5
    clone = never_fetched(world, published(world))
    assert world.tessr(clone, "system", "fetch").code == 0
    cut_off(world, clone)
    door = Mcp(world, clone)
    shown_whole(answers(door))
    found = world.tessr(clone, "find", "doc", "--json")
    assert found.code == 0 and found.json()["hits"], found.out + found.err
    assert door.close() == 0


def test_a_refused_door_answers_once_a_shell_has_fetched(world):
    # refs: AC-560, ADR-22.2.5
    clone = never_fetched(world, published(world))
    url = cut_off(world, clone)
    door = Mcp(world, clone)
    assert refusals(door, [OF_AN_ADDRESS[0], OF_AN_ADDRESS[3], *OF_A_REGISTRY, *OF_EVERY_REGISTRY]) == {}
    world.git(clone, "remote", "set-url", "origin", url)
    assert world.tessr(clone, "system", "fetch").code == 0
    shown_whole(answers(door))
    assert door.close() == 0


@pytest.mark.parametrize("first", ["cites", "citers", "list", "find", "every", "plan"])
def test_the_first_read_of_a_fresh_clone_answers_when_its_remote_does(world, first):
    # refs: AC-560, ADR-22.2.5
    """Whichever read comes first, the door fetches and answers it."""
    clone = never_fetched(world, published(world))
    door = Mcp(world, clone)
    tool, arguments, field = {
        "cites": ("cites", {"address": "DOC-1"}, "cites"), "citers": ("citers", {"address": "DOC-2"}, "citers"),
        "list": ("list", {"registry": "doc"}, "entries"), "find": ("find", {"registry": "doc"}, "hits"),
        "every": ("find", {"words": "Harbour"}, "hits"), "plan": ("find", {"plan": True}, "registries")}[first]
    assert door.data(tool, arguments)[field] != []
    assert door.close() == 0


def test_a_registry_with_no_ledger_yet_beside_one_that_has_answers_empty(world):
    # refs: ADR-22.2.5, ADR-8.2
    """The clone fetched its Ledgers, so an absent one is the Registry's own state: it holds no document."""
    remote = published(world)
    clone = never_fetched(world, remote)
    config = clone / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8") + declared("later", "LATE"))
    world.commit_all(clone, "a registry more")
    world.git(clone, "push", "-q", "origin", "HEAD:main")
    assert world.tessr(clone, "system", "fetch").code == 0
    assert "refs/tessera/alloc/later" not in world.remote_refs(remote), "the premise: no Ledger yet"
    door = Mcp(world, clone)
    assert door.data("list", {"registry": "later"})["entries"] == []
    assert door.data("find", {"registry": "later"})["hits"] == []
    assert [row["registry"] for row in door.data("find", {"plan": True})["registries"]] == ["doc", "later", "notes"]
    assert [hit["address"] for hit in door.data("find", {"words": "Quay"})["hits"]] == ["DOC-2"]
    assert door.close() == 0
    assert world.tessr(clone, "find", "later").code == 0


def test_local_mode_answers(world):
    # refs: ADR-22.2.5
    clone = local_repo_with(world, FILES, REGISTRIES)
    door = Mcp(world, clone)
    shown_whole(answers(door))
    assert door.close() == 0
    assert world.tessr(clone, "find", "doc").code == 0
