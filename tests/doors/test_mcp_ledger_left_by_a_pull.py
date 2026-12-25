"""What each read answers in a clone that fetched its Ledgers, then took by `git pull` a Registry whose Ledger the pull
left behind: a refusal that names the fetch, or the answer that the Ledger gives; never one counted from the files.

A colleague declares `specs` and the Global registry `aaa`, converges, lands `SPEC-1` after the declaration, mints
`SPEC-2` and does not land it, and binds `Vault`, then `Keel`, whose number is 2; the row of `Vault` then leaves the
file. The controls are clones that can answer: one that `tessr init` set up, one that fetched after the pull, and one
whose new Registry landed with the only number it states."""

from __future__ import annotations

import shlex
from pathlib import Path

import pytest

from support.check import shim
from support.mcp import Mcp
from support.unfetched import (CONFIG, FETCH, cut_off, declared, land, never_fetched, ok, or_start, published, pulled,
                               refusals, then_brief, then_status)
from support.world import run_bounded, write_lf

RENAME = "git remote rename"
NOTICE = ("tessr: notice[ledger]: specs: this clone holds no ledger of specs, though SPEC-1 landed after its declaration: "
          "this answer reads the files alone, where a retired entry reads as bound")
NOTICE_NEXT = "next: fetch the ledgers: tessr system fetch; if this notice stays: tessr explain E-ALLOC-ABSENT"
READS = {
    "brief": ("brief", {"address": "SPEC-1"}, "specs", then_brief("SPEC-1")),
    "brief-granted-and-not-landed": ("brief", {"address": "SPEC-2"}, "specs", then_brief("SPEC-2")),
    "brief-a-name": ("brief", {"address": "Keel"}, "aaa", or_start(then_brief("Keel"))),
    "resolve": ("resolve", {"address": "SPEC-2"}, "specs", f"{FETCH} && tessr resolve SPEC-2"),
    "cites": ("cites", {"address": "SPEC-1"}, "specs", then_brief("SPEC-1")),
    "citers": ("citers", {"address": "SPEC-2"}, "specs", then_brief("SPEC-2")),
    "list": ("list", {"registry": "specs"}, "specs", then_status("specs")),
    "list-the-names": ("list", {"registry": "aaa"}, "aaa", or_start(then_status("aaa"))),
    "find-in-one": ("find", {"registry": "specs", "words": "Berth"}, "specs", then_status("specs")),
    "find-by-words": ("find", {"words": "Quay"}, "specs", then_status("specs")),
    "find-the-plan": ("find", {"plan": True}, "specs", then_status("specs")),
}
TOLD = {
    "brief": "SPEC-1", "brief-granted-and-not-landed": "E-RESOLVE-PENDING", "brief-a-name": "WORD-2", "resolve": "pending",
    "list-the-names": "WORD-2",
}
"""What the answer of a read holds once its Ledger is there."""


LEFT = pytest.mark.parametrize("how", ["never-set-up", "hooks-alone"])


def sh(world, tmp_path: Path, repo: Path, line: str):
    return run_bounded(["sh", "-c", line], cwd=repo, env={**world.env, **shim(tmp_path)}, capture_output=True,
                       encoding="utf-8")


def text_of(door: Mcp, read: str) -> str:
    tool, arguments, _, _ = READS[read]
    return door.tool(tool, arguments)["content"][0]["text"]


def told(door: Mcp, read: str) -> str | None:
    """What is wrong with the answer the door gives to `read` as the Ledger would, None when nothing is."""
    said = text_of(door, read)
    return said if "E-CHECK-LEDGER" in said or TOLD.get(read, "") not in said else None


@LEFT
def test_offline_every_read_that_needs_the_ledger_left_behind_is_refused_and_the_others_answer(world, tmp_path, how):
    # refs: AC-560, ADR-22.2.5
    clone = pulled(world, tmp_path, how)
    cut_off(world, clone)
    door = Mcp(world, clone)
    assert refusals(door, list(READS.values())) == {}
    assert door.data("brief", {"address": "DOC-1"})["node"]["address"] == "DOC-1"
    assert [item["address"] for item in door.data("list", {"registry": "doc"})["entries"]] == ["DOC-1", "DOC-2"]
    assert [hit["address"] for hit in door.data("find", {"registry": "doc", "words": "Quay"})["hits"]] == ["DOC-2"]
    assert door.close() == 0


@pytest.mark.parametrize("read", READS)
def test_with_the_remote_there_a_read_is_right_or_its_next_run_once_makes_it_right(world, tmp_path, read):
    # refs: AC-560, ADR-22.2.5
    """Whether the door fetches by itself is not asked; that its refusal leads out in one step is."""
    clone = pulled(world, tmp_path)
    door = Mcp(world, clone)
    if told(door, read) is not None:
        assert refusals(door, [READS[read]]) == {}
        way_out = READS[read][3].removeprefix("with a network: ").partition(";")[0]
        ran = sh(world, tmp_path, clone, way_out)
        pending = read in ("brief-granted-and-not-landed", "resolve", "citers")
        assert ran.returncode == 0 or pending and "E-RESOLVE-PENDING" in ran.stderr, ran.stdout + ran.stderr
        assert told(door, read) is None, "the refusal's next: leads back to it"
    assert door.close() == 0


@LEFT
def test_in_a_shell_a_read_fetches_what_the_pull_left(world, tmp_path, how):
    # refs: AC-560, ADR-22.2.5
    clone = pulled(world, tmp_path, how)
    pending = world.tessr(clone, "brief", "SPEC-2")
    assert pending.code != 0 and "error[E-RESOLVE-PENDING]" in pending.err, pending.out + pending.err
    assert ok(world.tessr(clone, "brief", "Keel", "--json")).json()["node"]["address"] == "WORD-2"


@pytest.mark.parametrize("read, held", [(("brief", "Keel"), "WORD-2"), (("resolve", "SPEC-1"), "SPEC-1"),
                                        (("brief", "WORD-2"), "Keel")])
def test_the_first_read_in_a_shell_is_right(world, tmp_path, read, held):
    # refs: AC-560, ADR-22.2.5
    said = ok(world.tessr(pulled(world, tmp_path), *read, "--json")).out
    assert held in said, said


def test_find_in_a_shell_fetches_what_the_pull_left(world, tmp_path):
    # refs: AC-560, ADR-22.2.5, ADR-36.2
    assert "SPEC-1" in ok(world.tessr(pulled(world, tmp_path), "find", "specs")).out


def test_offline_find_in_a_shell_is_refused_and_its_next_answers(world, tmp_path):
    # refs: AC-560, ADR-22.2.5, ADR-36.2
    clone = pulled(world, tmp_path)
    url = cut_off(world, clone)
    said = world.tessr(clone, "find", "specs", "--json")
    assert said.code != 0, f"a list read from the files alone: {said.out}"
    refused = said.json()["error"]
    assert (refused["code"], refused["next"]) == ("E-CHECK-LEDGER", then_status("specs")), refused
    world.git(clone, "remote", "set-url", "origin", url)
    ran = sh(world, tmp_path, clone, refused["next"])
    assert ran.returncode == 0 and "SPEC-1" in ran.stdout, ran.stdout + ran.stderr
    assert "SPEC-1" in ok(world.tessr(clone, "find", "specs")).out


@LEFT
def test_status_says_what_this_clone_lacks_and_its_next_ends_it(world, tmp_path, how):
    # refs: AC-460, ADR-2.2
    clone = pulled(world, tmp_path, how)
    said = ok(world.tessr(clone, "status"))
    lines = [line.strip() for line in (said.out + said.err).splitlines()]
    assert NOTICE in lines and lines[lines.index(NOTICE) + 1] == NOTICE_NEXT, said.out + said.err
    assert "origin holds no ledger" not in said.out + said.err
    ok(world.tessr(clone, *shlex.split(FETCH)[1:]))
    after = ok(world.tessr(clone, "status"))
    assert "notice[ledger]" not in after.out + after.err, after.out + after.err
    assert "missing" not in ok(world.tessr(clone, "status", "--json")).json()


@LEFT
@pytest.mark.parametrize("reachable", [True, False], ids=["online", "offline"])
def test_with_a_number_not_landed_cited_nobody_is_told_to_rename_the_remote(world, tmp_path, how, reachable):
    # refs: AC-560, AC-460, ADR-2.2
    clone = pulled(world, tmp_path, how, cited=True)
    url = None if reachable else cut_off(world, clone)
    door = Mcp(world, clone)
    said = {read: text_of(door, read) for read in READS}
    said["check, by the door"] = door.tool("check", {})["content"][0]["text"]
    status = world.tessr(clone, "status")
    said["status"] = status.out + status.err
    checked = world.tessr(clone, "check")
    said["check"] = checked.out + checked.err
    assert {name for name, text in said.items() if RENAME in text} == set(), said
    if url is not None:
        assert status.out.splitlines()[-1] == f"next: {FETCH} && tessr check", status.out + status.err
        assert "error[E-CHECK-LEDGER]" in checked.err and f"next: {FETCH} && tessr check" in checked.err, checked.err
        world.git(clone, "remote", "set-url", "origin", url)
    ran = sh(world, tmp_path, clone, f"{FETCH} && tessr check")
    assert "E-CHECK-LEDGER" not in ran.stdout + ran.stderr and RENAME not in ran.stdout + ran.stderr, ran.stderr
    again = world.tessr(clone, "status")
    assert "E-CHECK-LEDGER" not in again.out + again.err and FETCH not in again.out + again.err, again.out + again.err
    assert door.close() == 0


@pytest.mark.parametrize("how", ["set-up", "never-set-up", "hooks-alone"])
def test_offline_a_clone_that_holds_the_ledgers_answers(world, tmp_path, how):
    # refs: AC-560, ADR-22.2.5
    """The clone that `tessr init` set up takes the Ledgers with its pull; the others fetched after theirs."""
    clone = pulled(world, tmp_path, how)
    if how != "set-up":
        ok(world.tessr(clone, "system", "fetch"))
    cut_off(world, clone)
    door = Mcp(world, clone)
    assert {read: wrong for read in READS if (wrong := told(door, read)) is not None} == {}
    assert door.close() == 0
    status = ok(world.tessr(clone, "status"))
    assert "notice[ledger]" not in status.out + status.err, status.out + status.err


def test_offline_a_registry_that_landed_with_its_one_number_answers(world):
    # refs: AC-560, ADR-22.2.5, ADR-8.2
    """No number landed after the declaration: nothing shows that a Ledger exists, and none does."""
    remote = published(world)
    clone = never_fetched(world, remote)
    ok(world.tessr(clone, "system", "fetch"))
    colleague = world.root / "first"
    config = colleague / CONFIG
    write_lf(config, config.read_text("utf-8") + declared("specs", "SPEC"))
    (colleague / "docs/specs").mkdir(parents=True)
    write_lf(colleague / "docs/specs/SPEC-1.md", "# SPEC-1 — Berth\n\nA text.\n")
    land(world, colleague, "a registry and its document")
    world.git(clone, "pull", "-q")
    cut_off(world, clone)
    door = Mcp(world, clone)
    assert door.data("brief", {"address": "SPEC-1"})["node"]["address"] == "SPEC-1"
    assert [item["address"] for item in door.data("list", {"registry": "specs"})["entries"]] == ["SPEC-1"]
    assert [hit["address"] for hit in door.data("find", {"words": "Quay"})["hits"]] == ["DOC-2"]
    assert door.close() == 0
    status = ok(world.tessr(clone, "status"))
    assert "notice[ledger]" not in status.out + status.err, status.out + status.err


# -- the two reads that answer: `hint` and `kinds` ----------------------------------------------------------------------

PROMPT = "What do Keel and DOC-1 say?"


def rows_of(door: Mcp) -> dict[str, tuple[int | None, str | None]]:
    return {row["registry"]: (row["counter"], row["highest"]) for row in door.data("kinds", {})["registries"]}


def hinted(door: Mcp) -> tuple[str | None, set[str]]:
    said = door.data("hint", {"text": PROMPT})
    return said.get("partial_reason"), {item["address"] for item in said["items"]}


@LEFT
@pytest.mark.parametrize("first", ["hint", "kinds"])
def test_hint_and_kinds_say_what_a_pull_left_and_answer_once_it_is_fetched(world, tmp_path, how, first):
    # refs: AC-560, ADR-22.2.4, ADR-22.2.5
    clone = pulled(world, tmp_path, how)
    url = cut_off(world, clone)
    door = Mcp(world, clone)
    said = {}
    for tool in sorted(("hint", "kinds"), key=lambda name: name != first):
        said[tool] = hinted(door) if tool == "hint" else rows_of(door)
    assert said["hint"] == ("unfetched", {"DOC-1"})
    assert said["kinds"] == {"doc": (2, "DOC-2"), "notes": (1, "NOTE-1"), "specs": (None, None), "aaa": (None, None)}
    world.git(clone, "remote", "set-url", "origin", url)
    ok(world.tessr(clone, "system", "fetch"))
    reason, named = hinted(door)
    assert reason != "unfetched" and named == {"WORD-2", "DOC-1"}
    assert rows_of(door) == {"doc": (2, "DOC-2"), "notes": (1, "NOTE-1"), "specs": (2, "SPEC-2"), "aaa": (2, "WORD-2")}
    assert door.close() == 0


def test_hint_and_kinds_of_a_clone_that_took_the_ledgers_with_its_pull_answer(world, tmp_path):
    # refs: AC-560, ADR-22.2.4, ADR-22.2.5
    clone = pulled(world, tmp_path, "set-up")
    cut_off(world, clone)
    door = Mcp(world, clone)
    reason, named = hinted(door)
    assert reason != "unfetched" and named == {"WORD-2", "DOC-1"}
    assert rows_of(door) == {"doc": (2, "DOC-2"), "notes": (1, "NOTE-1"), "specs": (2, "SPEC-2"), "aaa": (2, "WORD-2")}
    assert door.close() == 0
