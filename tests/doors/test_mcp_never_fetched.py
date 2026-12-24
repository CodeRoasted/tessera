"""What a read answers in a clone that never fetched its Ledgers and cannot reach its remote: a refusal that names the
fetch, never an empty list, which would say that no document exists.

The remote declares two directory registries, `doc` and `notes`, and a Global registry whose key, `aaa`, sorts before
theirs; `DOC-1` cites `DOC-2`. The clone is a plain `git clone`, whose remote is then set to a path that holds no
repository. The controls are the same clone once its Ledgers are fetched, a Registry that has no Ledger yet beside
one that has, and Local mode."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from support.mcp import CLIENT, Mcp
from support.world import local_repo_with, write_lf
from tessr.config.config import SCHEMA_VERSION

FETCH = "tessr system fetch"


def declared(key: str, prefix: str) -> str:
    return (f'\n[registries.{key}]\nprefix = "{prefix}"\ntitle = "{key.title()}"\ncounter_start = 1\n\n'
            f'[registries.{key}.storage]\nkind = "directory"\npath = "docs/{key}"\n')


BASE = f'schema = {SCHEMA_VERSION}\n\n[project]\nname = "unread"\n\n[mcp]\nclients = ["{CLIENT}"]\n'
NAMES = ('\n[global]\nkey = "aaa"\nprefix = "WORD"\ntitle = "Names"\nfiles = ["docs/lexicon.md"]\n\n[global.rows]\n'
         'on = "table"\ncolumn = "Name"\naliases = "Aliases"\n')
REGISTRIES = BASE + declared("notes", "NOTE") + declared("doc", "DOC")
FILES = {"docs/doc/DOC-1.md": "# DOC-1 — Harbour\n\n## Scope\n\nIt follows DOC-2.\n",
         "docs/doc/DOC-2.md": "# DOC-2 — Quay\n\nA text.\n",
         "docs/notes/NOTE-1.md": "# NOTE-1 — Tide\n\nA text.\n"}
LEXICON = "# Names\n\n| Id | Name | Aliases | Meaning |\n|---|---|---|---|\n"


def published(world, registries: str = REGISTRIES, files: dict[str, str] = FILES, ledgers: bool = True) -> Path:
    """The remote: `files` under `registries`, and, with `ledgers`, a Ledger for each Registry, which a first clone
    converged."""
    remote = world.seeded_remote(registries, files)
    world.git(remote, "symbolic-ref", "HEAD", "refs/heads/main")
    if ledgers:
        first = world.clone(remote, "first")
        converged = world.tessr(first, "setup", "converge", "--json")
        assert converged.code == 0, converged.out + converged.err
        assert world.tessr(first, "system", "engine", "stop").code == 0
    assert bool(world.remote_refs(remote, "refs/tessera/alloc/")) == ledgers
    return remote


def cut_off(world, clone: Path) -> str:
    """`clone`'s remote set to a path that holds no repository; the path it had."""
    url = world.git(clone, "remote", "get-url", "origin")
    world.git(clone, "remote", "set-url", "origin", str(world.root / "missing.git"))
    return url


def never_fetched(world, remote: Path) -> Path:
    clone = world.clone(remote, "widget")
    assert world.git(clone, "for-each-ref", "refs/tessera/") == "", "the premise: the clone holds no Ledger"
    return clone


def refusals(door: Mcp, asked: list[tuple[str, dict, str, str]]) -> dict[str, str]:
    """Each read of `asked` (tool, arguments, the Registry whose Ledger it needs, its `next:`) that is not refused
    `E-CHECK-LEDGER` at that Ledger with that `next:`, and what the door said instead."""
    wrong = {}
    for tool, arguments, key, following in asked:
        result = door.tool(tool, arguments)
        text = result["content"][0]["text"]
        lines = text.rstrip("\n").splitlines()
        if not (result.get("isError") is True and lines[-1].strip() == f"next: {following}"
                and text.startswith(f"tessr: error[E-CHECK-LEDGER]: refs/tessera/alloc/{key}: ")):
            wrong[f"{tool} {json.dumps(arguments)}"] = text
    return wrong


def then_brief(argument: str) -> str:
    return f"{FETCH} && tessr brief {argument}"


OF_AN_ADDRESS = [(tool, {"address": address}, "doc", then_brief(address))
                 for tool in ("cites", "citers") for address in ("DOC-1", "DOC-1.scope", "DOC-9")]
OF_A_REGISTRY = [
    ("list", {"registry": "doc"}, "doc", FETCH),
    ("list", {"registry": "notes"}, "notes", FETCH),
    ("find", {"registry": "doc"}, "doc", FETCH),
    ("find", {"registry": "NOTE"}, "notes", FETCH),
    ("find", {"registry": "doc", "words": "Harbour"}, "doc", FETCH),
    ("find", {"registry": "notes", "plan": True}, "notes", FETCH),
]
OF_EVERY_REGISTRY = [
    ("find", {"words": "Harbour"}, "doc", FETCH),
    ("find", {"words": "nowhere"}, "doc", FETCH),
    ("find", {"plan": True}, "doc", FETCH),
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


def test_a_remote_that_holds_no_ledger_yet_gives_the_same_refusals(world):
    # refs: ADR-22.2.5
    """The remote answers, and its first convergence has not run: a fetch by hand changes no answer."""
    clone = never_fetched(world, published(world, ledgers=False))
    door = Mcp(world, clone)
    asked = [OF_AN_ADDRESS[0], OF_AN_ADDRESS[3], *OF_A_REGISTRY, *OF_EVERY_REGISTRY]
    assert refusals(door, asked) == {}
    assert world.tessr(clone, "system", "fetch").code == 0
    assert refusals(door, asked) == {}
    assert door.close() == 0


ON_THE_COMMAND_LINE = [
    pytest.param(["doc"], "doc", id="one"),
    pytest.param(["notes", "Tide"], "notes", id="one-by-a-word"),
    pytest.param(["doc", "--plan"], "doc", id="one-planned"),
    pytest.param(["--plan"], "doc", id="every-planned"),
    pytest.param(["--every-registry", "Harbour"], "doc", id="every-by-a-word"),
]


@pytest.mark.parametrize("reachable", [True, False], ids=["online", "offline"])
@pytest.mark.parametrize("argv, key", ON_THE_COMMAND_LINE)
def test_find_on_the_command_line_is_refused_and_fetches_nothing(world, argv, key, reachable):
    # refs: AC-560, ADR-22.2.5, ADR-36.2
    """The refusal is the one `tessr brief` gives, exit status included, but for its `next:`. A remote that answers
    changes nothing, since `find` never fetches."""
    clone = never_fetched(world, published(world))
    if not reachable:
        cut_off(world, clone)
    shown = world.tessr(clone, "find", *argv)
    coded = world.tessr(clone, "find", *argv, "--json")
    assert world.git(clone, "for-each-ref", "refs/tessera/fetched") == "", "find fetched"
    assert shown.err.startswith(f"tessr: error[E-CHECK-LEDGER]: refs/tessera/alloc/{key}: "), shown.out + shown.err
    assert shown.err.rstrip("\n").splitlines()[-1].strip() == f"next: {FETCH}" and shown.out == "", shown.err
    error = coded.json()["error"]
    assert (error["code"], error["location"], error["next"]) == (
        "E-CHECK-LEDGER", f"refs/tessera/alloc/{key}", FETCH), coded.out
    if not reachable:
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
