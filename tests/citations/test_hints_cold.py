"""AC-559 (ADR-22.2.4): a Prompt hint that is not the whole answer says so, and why.

The fixture is a remote whose directory Registry `doc` holds `DOC-1` "Notes", `DOC-2` "Brief of a commit" and `DOC-3`,
more than 256 KiB of filler, and whose Global registry `lexicon`, prefix `LEX`, declares `Ledger`, `LEX-1`; every number
is granted on the remote's Ledgers. A fresh clone of it holds no Ledger and no token-set record. Its prompt's whole
answer is `DOC-1` (address), `LEX-1` (name), `DOC-2` (title).

Each answer is read through `tessr system hint --json`, whose engine is the clone's; the hook door's rendering of the
answers read here is `tests/doors/test_hint.py`'s."""

from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

from support.hint import unhurried_hint
from support.world import WAIT_SECONDS, index_root, write_lf
from tessr.config.config import SCHEMA_VERSION

REGISTRIES = f"schema = {SCHEMA_VERSION}\n" + """\

[project]
name = "cold"

[registries.doc]
prefix = "DOC"
title = "Documents"
counter_start = 1

[registries.doc.storage]
kind = "directory"
path = "docs/doc"

[global]
key = "lexicon"
files = ["docs/lexicon.md"]
prefix = "LEX"
title = "Lexicon"

[global.rows]
on = "table"
column = "Term"
"""
FILLER_BYTES = 300 * 1024
"""DOC-3's filler: past the 256 KiB a prompt tokenises, so a clone with no token-set record waits for the build."""
PROMPT = "see DOC-1 and the ledger, and show me the brief of a commit"
TITLE_ONLY = "show me the brief of a commit"
SPANS = "see DOC-1, LEX-1 and CR-5"
"""A prompt writing an Address of the Global registry and a span of a prefix no Registry declares."""
WHOLE = [("DOC-1", "address"), ("LEX-1", "name"), ("DOC-2", "title")]
CLASSES = ["address", "name", "title", "near", "unresolved"]
HEADER = ("tessr system hint: declared addresses this prompt names. Pointers, not answers: tessr brief <address or "
          "name> shows where each is written; read those lines before you answer.")
UNFETCHED_LINE = ("- partial: this clone lacks ledgers, so no address of their registries is read here: tessr system "
                  "fetch")


def cold_remote(world) -> Path:
    """The fixture's remote: its main branch holds the configuration and the documents, and its Ledgers grant DOC-1 to
    DOC-3 and bind `Ledger` to LEX-1, converged from a clone whose engine is then stopped."""
    pad = FILLER_BYTES
    files = {"docs/doc/DOC-1.md": "# DOC-1 — Notes\n\nA note.\n",
             "docs/doc/DOC-2.md": "# DOC-2 — Brief of a commit\n\nWhat a commit holds.\n",
             "docs/doc/DOC-3.md": "# DOC-3 — Filler\n\n" + ("filler " * pad)[:pad] + "\n",
             "docs/lexicon.md": "# Lexicon\n\n| Term | Meaning |\n|---|---|\n| Ledger | A history. |\n"}
    remote = world.seeded_remote(REGISTRIES, files)
    world.git(remote, "symbolic-ref", "HEAD", "refs/heads/main")
    first = world.clone(remote, "first")
    converged = world.tessr(first, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    granted = sorted(world.remote_refs(remote, "refs/tessera/alloc/"))
    assert granted == ["refs/tessera/alloc/doc", "refs/tessera/alloc/lexicon"], granted
    assert world.tessr(first, "system", "engine", "stop").code == 0
    return remote


def asked(world, clone: Path, prompt: str = PROMPT) -> dict:
    result = world.tessr(clone, "system", "hint", "--json", prompt)
    assert result.code == 0, f"tessr system hint --json {prompt!r}: exit {result.code}\n{result.out}{result.err}"
    return result.json()


def items(answer: dict) -> list[tuple[str, str]]:
    return [(item["address"], item["class"]) for item in answer["items"]]


def whole(world, clone: Path, prompt: str = PROMPT) -> dict:
    """The answer once the background build is complete: asked again until it is no longer partial, for `WAIT_SECONDS`
    at most."""
    deadline = time.monotonic() + WAIT_SECONDS
    answer = asked(world, clone, prompt)
    while answer["partial"] and time.monotonic() < deadline:
        time.sleep(0.05)
        answer = asked(world, clone, prompt)
    assert answer["partial"] is False, f"still partial {WAIT_SECONDS:.0f} s after the build began: {answer}"
    return answer


def assert_part_of(partial: dict, complete: dict, case: str) -> None:
    """Every item of `partial` is an item of `complete`, the whole answer at the same tree, with the same fields, in
    the same order (ADR-22.2.4: a subsequence)."""
    remaining = iter(complete["items"])
    for item in partial["items"]:
        assert any(item == other for other in remaining), (
            f"{case}: the partial item {item} is no item of the whole answer after the ones before it\n"
            f"partial: {partial['items']}\nwhole: {complete['items']}")


def emptied(world, clone: Path) -> None:
    """`clone`'s engine stopped and its Derived index deleted: the next request starts an engine with no record."""
    assert world.tessr(clone, "system", "engine", "stop").code == 0
    shutil.rmtree(index_root(clone).parent)


def test_ac559_ledgers_never_fetched_then_still_reading_then_whole(world):
    """In a fresh clone, before any fetch of its ledgers: `unfetched`, every class missing, no item, its note the
    header and the fixed line naming the fetch. After `tessr system fetch`, the first prompt finds no token-set record:
    `reading`, the title class and those after it missing, its items `DOC-1` and `LEX-1`, part of the whole answer
    the background build then gives."""
    clone = world.clone(cold_remote(world), "fresh")
    never = asked(world, clone)
    assert (never["partial"], never["partial_reason"], never["missing"], never["items"]) == (
        True, "unfetched", CLASSES, []), never
    text = world.tessr(clone, "system", "hint", PROMPT)
    assert (text.code, text.out) == (0, f"{HEADER}\n{UNFETCHED_LINE}\n"), text
    hooked = world.tessr(clone, "system", "hint", "--hook", "claude-code", env=unhurried_hint(world),
                         stdin=json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": PROMPT}).encode("utf-8"))
    assert (hooked.code, hooked.err) == (0, ""), hooked
    assert json.loads(hooked.out) == {
        "systemMessage": "tessr: partial, ledgers never fetched",
        "hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
                               "additionalContext": f"{HEADER}\n{UNFETCHED_LINE}"}}, hooked.out
    fetched = world.tessr(clone, "system", "fetch")
    assert fetched.code == 0, fetched.out + fetched.err
    reading = asked(world, clone)
    assert (reading["partial"], reading["partial_reason"], reading["missing"]) == (
        True, "reading", ["title", "near", "unresolved"]), reading
    assert items(reading) == [("DOC-1", "address"), ("LEX-1", "name")], reading
    complete = whole(world, clone)
    assert items(complete) == WHOLE, complete
    assert_part_of(reading, complete, "still reading")


def test_ac559_a_title_alone_while_still_reading_answers_no_item(world):
    """With the ledgers fetched and no token-set record, "show me the brief of a commit" alone answers no item,
    `reading`; the whole answer, once built, is `DOC-2`."""
    clone = world.clone(cold_remote(world), "titles")
    world.git(clone, "fetch", "-q", "origin", "+refs/tessera/alloc/*:refs/tessera/fetched/origin/*")
    reading = asked(world, clone, TITLE_ONLY)
    assert (reading["partial"], reading["partial_reason"], reading["missing"], reading["items"]) == (
        True, "reading", ["title", "near", "unresolved"], []), reading
    assert items(whole(world, clone, TITLE_ONLY)) == [("DOC-2", "title")]


def names_never_started(world, name: str) -> Path:
    """A clone that fetched its ledgers, the remote holding none of the Global registry, and whose engine then ended: a
    new one, which remembers no fetch that answered, meets no record of the tree."""
    remote = cold_remote(world)
    world.git(remote, "update-ref", "-d", "refs/tessera/alloc/lexicon")
    clone = world.clone(remote, name)
    answered(world, clone)
    assert world.git(clone, "for-each-ref", "--format=%(refname)", "refs/tessera/fetched/").split() == [
        "refs/tessera/fetched/origin/doc"], "the premise: the remote answered without the names' Ledger"
    emptied(world, clone)
    return clone


def answered(world, clone: Path) -> None:
    """A fetch that `clone`'s running engine makes, and that answers."""
    fetched = world.tessr(clone, "system", "fetch")
    assert fetched.code == 0, fetched.out + fetched.err


def test_ac559_the_global_registrys_creation_is_read_off_the_prompts_path(world):
    """Ledgers fetched, the Global registry's Ledger absent here and on the remote: the first answer of a new engine is
    `unfetched`, its one item `DOC-1`. Once a fetch of that engine has answered, with no record of the tree in the
    Derived index, the next is `reading`, the name class and those after it missing, its one item `DOC-1`; the background
    build reads the creation, then the title table, and the whole answer follows. An engine started again on the index
    that build wrote answers whole once its own fetch has answered."""
    clone = names_never_started(world, "creation")
    new = asked(world, clone)
    assert (new["partial"], new["partial_reason"], items(new)) == (True, "unfetched", [("DOC-1", "address")]), new
    emptied(world, clone)
    answered(world, clone)
    first = asked(world, clone)
    assert (first["partial"], first["partial_reason"], first["missing"]) == (
        True, "reading", ["name", "title", "near", "unresolved"]), first
    assert items(first) == [("DOC-1", "address")], first
    complete = whole(world, clone)
    assert items(complete) == WHOLE, complete
    assert_part_of(first, complete, "the creation not read")
    assert world.tessr(clone, "system", "engine", "stop").code == 0
    answered(world, clone)
    again = asked(world, clone)
    assert again == complete, f"an engine started on the build's records did not answer whole at once: {again}"
    lexicon = clone / "docs/lexicon.md"
    write_lf(lexicon, lexicon.read_text("utf-8") + "| Holder | Who holds a number. |\n")
    edited = asked(world, clone, "the holder of DOC-1")
    assert (edited["partial_reason"], items(edited)) == ("reading", [("DOC-1", "address")]), (
        f"a tree whose declaring file changed was answered from the creation of the tree before it: {edited}")
    assert items(whole(world, clone, "the holder of DOC-1")) == [("DOC-1", "address"), ("LEX-2", "name")]
    emptied(world, clone)
    answered(world, clone)
    written = asked(world, clone, SPANS)
    assert (written["partial_reason"], written["missing"], items(written)) == (
        "reading", ["name", "title", "near", "unresolved"], [("DOC-1", "address")]), (
        f"with the creation not read, an Address of the Global registry or an unresolved span was named: {written}")
    assert_part_of(written, whole(world, clone, SPANS), "the creation not read, the Global registry's Address written")


def test_ac559_a_text_that_is_not_utf8_has_the_whole_answer_in_a_clone_never_fetched():
    """A prompt that is not UTF-8 has no item whatever the tables (`hints.judged_text`): its answer is whole even in a
    clone that never fetched its ledgers, so the hook stays silent for it (AC-203)."""
    from tessr.citations import hints

    assert hints.unfetched("DOC-1 \ud800") == {"items": [], "not_shown": 0, "partial": False,
                                               "partial_reason": None, "missing": []}
    assert hints.unfetched("DOC-1")["partial_reason"] == "unfetched"


def test_ac559_a_whole_answer_is_silent_about_itself(world):
    """The whole answer's `"partial"` is false, its reason null, its `"missing"` empty, and its note holds no line
    starting `- partial:`; a prompt that names nothing, in a whole answer, prints nothing."""
    clone = world.clone(cold_remote(world), "whole")
    world.git(clone, "fetch", "-q", "origin", "+refs/tessera/alloc/*:refs/tessera/fetched/origin/*")
    complete = whole(world, clone)
    assert (complete["partial"], complete["partial_reason"], complete["missing"]) == (False, None, []), complete
    text = world.tessr(clone, "system", "hint", PROMPT)
    assert text.code == 0 and "- partial:" not in text.out and text.out.startswith(HEADER), text
    nothing = world.tessr(clone, "system", "hint", "what about the weather today")
    assert (nothing.code, nothing.out) == (0, ""), nothing
    hooked = world.tessr(clone, "system", "hint", "--hook", "claude-code", env=unhurried_hint(world),
                         stdin=json.dumps({"hook_event_name": "UserPromptSubmit",
                                           "prompt": "what about the weather today"}).encode("utf-8"))
    assert (hooked.code, hooked.out, hooked.err) == (0, "", ""), hooked


def test_ac559_the_creation_pauses_before_each_file_it_scans(world, monkeypatch):
    """The Global registry's creation is read in the one background build, with its pauses: before each file its
    citation scan and its name scan read, the build waits while a hint is answered (`Service._after_prompts`). In
    process, on a `Service` whose index is empty, so both scans read each of the 4 markdown documents: every pause
    made before the creation is kept is the creation's, at least 2 per document."""
    from tessr.engine.service import Service

    clone = names_never_started(world, "paused")
    service = Service(clone)
    service.fetch(plan_only=False)
    service.rebuild_index()
    paused: list[int] = []
    original = Service._after_prompts

    def counted(self) -> None:
        paused.append(len(self._hint_creations))
        original(self)

    monkeypatch.setattr(Service, "_after_prompts", counted)
    first = service.hint(PROMPT, "worktree")
    assert (first["partial_reason"], first["missing"][0]) == ("reading", "name"), first
    deadline = time.monotonic() + WAIT_SECONDS
    while service._hint_building:
        assert time.monotonic() < deadline, f"the build did not end within {WAIT_SECONDS:.0f} s"
        time.sleep(0.05)
    assert (len(service._hint_creations), len(service._hint_tables)) == (1, 1), (
        "the one build did not keep both the creation and, after it, the title table: "
        f"{len(service._hint_creations)} creations, {len(service._hint_tables)} tables")
    while service.hint(PROMPT, "worktree")["partial"]:
        assert time.monotonic() < deadline, f"the build did not end within {WAIT_SECONDS:.0f} s"
        time.sleep(0.05)
    documents = [path for path in world.git(clone, "ls-files").splitlines() if path.endswith(".md")]
    assert len(documents) == 4, documents
    assert paused.count(0) >= 2 * len(documents), (
        f"the creation paused {paused.count(0)} times, fewer than twice per document: {documents}")
