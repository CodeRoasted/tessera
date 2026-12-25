"""`tessr find` where the clone lacks Ledgers: what it fetches, when it does not, and that no refusal of it reads as an
empty answer.

The remote declares two directory registries, `adr` and `rulings`. `DEC-1` and `RULE-1`, granted and landed after the
declaration, hold the word `cache`. The clone is a plain `git clone`, so it holds no Ledger. Every git process that an
engine or a door starts writes its start to one trace, so a fetch is counted with the remote in reach or not."""

from __future__ import annotations

import json
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import pytest

from support import kbimport
from support.mcp import Mcp
from support.serving import serve_in_thread
from support.unfetched import BASE, CONFIG, cut_off, declared, land, ok, published, then_status
from support.world import local_repo_with, write_lf

REGISTRIES = BASE + declared("adr", "DEC") + declared("rulings", "RULE")
TEXTS = {"adr": ("docs/adr/DEC-1.md", "# DEC-1 — Harbour\n\nThe cache is warm.\n"),
         "rulings": ("docs/rulings/RULE-1.md", "# RULE-1 — Quay\n\nThe cache is cold.\n")}
FILES = dict(TEXTS.values())
NOTE = {"docs/notes/NOTE-1.md": "# NOTE-1 — Shore\n\nThe tide is out.\n"}
UNNUMBERED = {"docs/notes/draft.md": "# A draft\n\nThe tide is in.\n"}
PAUSE = 60.0
"""How long the engine starts no fetch after one that failed."""

QUERIES = {"one": ("adr", "cache"), "every": ("--every-registry", "cache"), "by-number": ("adr", "--n", "1"),
           "plan": ("--plan",)}
each_query = pytest.mark.parametrize("query", QUERIES.values(), ids=QUERIES)


class Traced:
    """The fetches started by the engines and doors of one world."""

    def __init__(self, world):
        self.log = world.root / "git-trace"
        world.env["GIT_TRACE2_EVENT"] = str(self.log)

    def fetches(self) -> int:
        """Processes the product started, not the children of git, whose session id names their parent."""
        lines = self.log.read_text("utf-8").splitlines() if self.log.exists() else []
        starts = [event for event in map(json.loads, lines) if event["event"] == "start" and "/" not in event["sid"]]
        return sum("fetch" in event["argv"] for event in starts)

    @contextmanager
    def count(self) -> Iterator[list[int]]:
        before = self.fetches()
        found: list[int] = []
        yield found
        found.append(self.fetches() - before)


def remote_of(world, more: str = "", files: dict[str, str] | None = None) -> Path:
    """The remote, with the registries of `more` declared last and `files` landed, no Ledger of theirs created."""
    remote = published(world, REGISTRIES, {})
    first = world.root / "first"
    for key, (path, text) in TEXTS.items():
        assert ok(world.tessr(first, "mint", key, "A title", "--json")).json()["path"] == path
        write_lf(first / path, text)
    land(world, first, "DEC-1 and RULE-1")
    if more:
        write_lf(first / CONFIG, (first / CONFIG).read_text("utf-8") + more)
        for path, text in (files or {}).items():
            (first / path).parent.mkdir(parents=True, exist_ok=True)
            write_lf(first / path, text)
        land(world, first, "a registry more")
    ok(world.tessr(first, "system", "engine", "stop"))
    return remote


def fresh(world, remote: Path, *held: str) -> tuple[Path, Traced]:
    """A plain clone of `remote`, into which git alone brought the Ledgers of `held`, and the trace of its fetches."""
    clone = world.clone(remote, "fresh")
    for key in held:
        world.git(clone, "fetch", "-q", "origin", f"refs/tessera/alloc/{key}:refs/tessera/fetched/origin/{key}")
    names = world.git(clone, "for-each-ref", "--format=%(refname)", "refs/tessera/").split()
    assert names == [f"refs/tessera/fetched/origin/{key}" for key in held], names
    return clone, Traced(world)


def restored(world, clone: Path, url: str) -> None:
    world.git(clone, "remote", "set-url", "origin", url)


def found(answer: dict) -> list:
    """What an answer of `find --json` holds: its hits, or under `--plan` each Registry with its count of entries."""
    if "hits" in answer:
        return [hit["address"] for hit in answer["hits"]]
    return [(row["registry"], row["entries"]) for row in answer["registries"]]


def whole(query: tuple[str, ...]) -> list:
    if query == QUERIES["plan"]:
        return [("adr", 1), ("rulings", 1)]
    return ["DEC-1", "RULE-1"] if query == QUERIES["every"] else ["DEC-1"]


def assert_refused(result, key: str = "adr", following: str | None = None) -> None:
    """Exit 2 with the one refusal, its `next:` naming the Registry, and nothing that reads as an answer."""
    assert (result.code, result.out) == (2, ""), result.out + result.err
    assert result.err.startswith(f"tessr: error[E-CHECK-LEDGER]: refs/tessera/alloc/{key}: "), result.err
    assert result.err.rstrip("\n").splitlines()[-1] == f"  next: {following or then_status(key)}", result.err


@each_query
def test_a_query_in_a_fresh_clone_fetches_once_and_the_next_fetches_nothing(world, query):
    # refs: AC-draft-32c1f8-9, ADR-22.2.5, ADR-36.2
    clone, traced = fresh(world, remote_of(world))
    with traced.count() as first:
        one = ok(world.tessr(clone, "find", *query, "--json")).json()
    with traced.count() as second:
        two = ok(world.tessr(clone, "find", *query, "--json")).json()
    assert (first, second) == ([1], [0])
    assert one == two and "fetched" not in one and sorted(found(one)) == whole(query), one


@each_query
def test_a_query_that_can_read_no_registry_is_refused_and_starts_no_fetch_in_the_pause(world, query):
    # refs: AC-draft-32c1f8-9, ADR-36.2, ADR-22.2.5, UGD-4.8.1
    clone, traced = fresh(world, remote_of(world))
    url = cut_off(world, clone)
    with traced.count() as tried:
        refused = world.tessr(clone, "find", *query)
    assert_refused(refused)
    restored(world, clone, url)
    with traced.count() as paused:
        again = world.tessr(clone, "find", *query)
        coded = world.tessr(clone, "find", *query, "--json")
    assert (tried, paused) == ([1], [0])
    assert (again.code, again.out, again.err) == (refused.code, refused.out, refused.err)
    assert coded.code == 2 and coded.json()["error"]["code"] == "E-CHECK-LEDGER", coded.out
    assert not {"hits", "stages", "total", "registries"} & set(coded.json()), coded.out
    ok(world.tessr(clone, "system", "fetch"))
    assert sorted(found(ok(world.tessr(clone, "find", *query, "--json")).json())) == whole(query)


@pytest.mark.parametrize("query, holds", [
    (("adr", "nowhere"), []), (("--every-registry", "nowhere"), []),
    (("adr", "cache", "--tree", "HEAD"), ["DEC-1"]),
    (("--every-registry", "cache", "--tree", "HEAD"), ["DEC-1", "RULE-1"])],
    ids=["one-no-match", "every-no-match", "one-at-head", "every-at-head"])
def test_offline_a_query_is_refused_whatever_it_would_find_and_in_a_commit_too(world, query, holds):
    # refs: AC-draft-32c1f8-9, ADR-22.2.5, UGD-4.8.1
    """The control is the same query once the Ledgers are fetched."""
    clone, _ = fresh(world, remote_of(world))
    url = cut_off(world, clone)
    assert_refused(world.tessr(clone, "find", *query))
    restored(world, clone, url)
    ok(world.tessr(clone, "system", "fetch"))
    assert sorted(found(ok(world.tessr(clone, "find", *query, "--json")).json())) == holds


def test_the_pause_after_a_failed_fetch_of_find_ends_after_60_s(world, monkeypatch):
    # refs: AC-draft-32c1f8-9, UGD-7.1.8.1
    """The engine runs in this process, on a clock the test moves."""
    clone, traced = fresh(world, remote_of(world))
    monkeypatch.setenv("GIT_TRACE2_EVENT", str(traced.log))
    now = [1000.0]
    serve_in_thread(world, monkeypatch, clone).engine.service.clock = lambda: now[0]
    url = cut_off(world, clone)
    with traced.count() as tried:
        assert_refused(world.tessr(clone, "find", "adr", "cache"))
    restored(world, clone, url)
    now[0] += PAUSE - 0.001
    with traced.count() as paused:
        assert_refused(world.tessr(clone, "find", "adr", "cache"))
    now[0] += 0.001
    with traced.count() as over:
        answer = ok(world.tessr(clone, "find", "adr", "cache", "--json")).json()
    assert (tried, paused, over) == ([1], [0], [1]) and found(answer) == ["DEC-1"], answer


def test_offline_a_query_that_needs_the_one_ledger_missing_is_refused_at_it_and_another_answers(world):
    # refs: AC-draft-32c1f8-9, ADR-22.2.5, UGD-4.8.1
    clone, _ = fresh(world, remote_of(world), "adr")
    cut_off(world, clone)
    for query in (("rulings", "cache"), QUERIES["every"], QUERIES["plan"]):
        assert_refused(world.tessr(clone, "find", *query), "rulings")
    assert found(ok(world.tessr(clone, "find", "adr", "cache", "--json")).json()) == ["DEC-1"]


def test_a_query_of_every_registry_fetches_for_the_one_ledger_it_lacks(world):
    # refs: ADR-22.2.5, ADR-36.2
    clone, traced = fresh(world, remote_of(world), "adr")
    with traced.count() as fetched:
        answer = ok(world.tessr(clone, "find", *QUERIES["every"], "--json")).json()
    assert fetched == [1] and sorted(found(answer)) == ["DEC-1", "RULE-1"], answer


@pytest.mark.parametrize("query", [("notes", "tide"), ("--every-registry", "tide")], ids=["one", "every"])
def test_a_registry_declared_before_its_first_ledger_is_searched_after_the_fetch(world, query):
    # refs: AC-560, ADR-22.2.5, UGD-7.1.19.6
    clone, traced = fresh(world, remote_of(world, declared("notes", "NOTE"), NOTE))
    with traced.count() as fetched:
        answer = ok(world.tessr(clone, "find", *query, "--json")).json()
    assert fetched == [1] and found(answer) == ["NOTE-1"], answer
    assert ok(world.tessr(clone, "brief", "NOTE-1", "--json")).json()["node"]["address"] == "NOTE-1"


def test_where_brief_is_refused_after_the_fetch_a_query_of_that_registry_is_refused_with_its_next(world):
    # refs: AC-560, ADR-22.2.5, UGD-7.1.19.6
    clone, _ = fresh(world, remote_of(world, declared("notes", "NOTE"), UNNUMBERED))
    shown = world.tessr(clone, "find", "notes", "tide")
    brief = world.tessr(clone, "brief", "NOTE-1")
    following = brief.err.rstrip("\n").splitlines()[-1].removeprefix("  next: ")
    assert "docs/notes/draft.md" in following, brief.err
    assert_refused(brief, "notes", following)
    assert_refused(shown, "notes", following)


@pytest.mark.parametrize("in_reach", [True, False], ids=["in-reach", "cut-off"])
def test_with_every_ledger_in_the_clone_no_query_fetches(world, in_reach):
    # refs: AC-draft-32c1f8-9, ADR-36.2
    """At an engine that never fetched, so remembers no fetch that answered."""
    clone, traced = fresh(world, remote_of(world), "adr", "rulings")
    if not in_reach:
        cut_off(world, clone)
    with traced.count() as fetched:
        for query in QUERIES.values():
            answer = ok(world.tessr(clone, "find", *query, "--json")).json()
            assert sorted(found(answer)) == whole(query), answer
    assert fetched == [0]


def test_the_door_s_find_offline_is_refused_and_starts_no_fetch_but_the_session_s(world):
    # refs: AC-560, ADR-22.2.5
    clone, traced = fresh(world, remote_of(world))
    cut_off(world, clone)
    with traced.count() as fetched:
        door = Mcp(world, clone)
        for arguments in ({"registry": "adr", "words": "cache"}, {"words": "cache"}, {"plan": True}):
            result = door.tool("find", arguments)
            assert result.get("isError") is True, result
            text = result["content"][0]["text"]
            assert text.startswith("tessr: error[E-CHECK-LEDGER]: refs/tessera/alloc/adr: "), text
            assert text.rstrip("\n").endswith(f"next: {then_status('adr')}"), text
        assert door.close() == 0
    assert fetched == [1]


def test_the_door_s_find_with_every_ledger_in_the_clone_fetches_nothing(world):
    # refs: ADR-22.2.5, UGD-6.3.1
    clone, traced = fresh(world, remote_of(world), "adr", "rulings")
    with traced.count() as fetched:
        door = Mcp(world, clone)
        answer = door.data("find", {"words": "cache"})
        assert door.close() == 0
    assert fetched == [0] and sorted(found(answer)) == ["DEC-1", "RULE-1"], answer
    assert ok(world.tessr(clone, "find", "--every-registry", "cache", "--json")).json() == answer


def test_in_local_mode_every_query_answers_and_none_fetches(world):
    # refs: AC-draft-32c1f8-9, UGD-7.1.8.1
    """Though its git configuration names a remote that holds the Ledger of `rulings`, which this clone lacks."""
    remote = remote_of(world)
    path, text = TEXTS["adr"]
    local = local_repo_with(world, {path: text}, BASE + declared("adr", "DEC"), adopt=("docs/adr",))
    world.git(local, "remote", "add", "origin", remote.as_posix())
    path, text = TEXTS["rulings"]
    (local / path).parent.mkdir()
    write_lf(local / path, text)
    write_lf(local / CONFIG, (local / CONFIG).read_text("utf-8") + declared("rulings", "RULE"))
    world.commit_all(local, "rulings, whose Ledger nobody started")
    assert "rulings" not in world.git(local, "for-each-ref", "refs/tessera/"), "the premise: no Ledger of it"
    ok(world.tessr(local, "system", "engine", "stop"))
    traced = Traced(world)
    with traced.count() as fetched:
        answers = {query: sorted(found(ok(world.tessr(local, "find", *query, "--json")).json()))
                   for query in (*QUERIES.values(), ("rulings", "cache"))}
    assert answers == {**{query: whole(query) for query in QUERIES.values()}, ("rulings", "cache"): ["RULE-1"]}
    assert fetched == [0]


def test_a_query_over_a_knowledge_base_file_fetches_nothing(world, tmp_path):
    # refs: ADR-36.2.10
    repo = local_repo_with(world, FILES, REGISTRIES, adopt=("docs/adr", "docs/rulings"))
    ok(world.tessr(repo, "system", "identity"))
    file = tmp_path / "all.kb.zip"
    write_lf(tmp_path / "views.toml", kbimport.EVERYTHING)
    ok(world.tessr(repo, "kb", "export", "all", "--policy", str(tmp_path / "views.toml"), "--out", str(file)))
    folder = kbimport.folder(tmp_path / "elsewhere" / "kb", [file], kbimport.trust(trusted=(file.name,)))
    traced = Traced(world)
    try:
        with traced.count() as fetched:
            shown = kbimport.cli(world, folder.parent, "find", *QUERIES["every"], "--json",
                                 env={"TESSR_KB_DIR": str(folder)})
    finally:
        kbimport.stop(world, folder)
    assert shown.returncode == 0, shown.stdout + shown.stderr
    assert fetched == [0] and sorted(found(json.loads(shown.stdout))) == ["DEC-1", "RULE-1"], shown.stdout
