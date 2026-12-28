"""A file of the judged tree that a reader fails on, met where a read or a command meets it seldom: by git's hooks,
while another refusal is made, by an act on the names file itself, by the Prompt hint, by a draft of the configuration,
by requests at once. And what is no failure of the file: a lack of memory, an error of the system."""

from __future__ import annotations

import json
import threading
from collections import Counter

import pytest

from support.drafted import drafted_fixture
from support.lacking import forgotten
from support.mcp import engine_post
from support.oddfiles import (FAILING_READER, FILES, HEADINGS, NODES, NOTES, PARSER, ROWS, TWO, UNREADABLE, citers, committed,
                              failing_reader, held, item, judged, left_out, odd_repo, put)
from support.restore import LEXICON, land
from support.rewritten import CITING, forked
from support.rewritten import NOTES as WORK
from support.view import ok
from support.world import ONE_START_SHIM, WAIT_SECONDS, write_lf, write_sitecustomize

INTERNAL = "E-ENGINE-INTERNAL"
BAD, JOBS = "bad.md", "docs/jobs.md"


def named(text: str, path: str) -> bool:
    return left_out(path) in text.splitlines()


@pytest.mark.parametrize("operation", [("rebase", "main"), ("merge", "--squash", "topic"),
                                       ("merge", "--no-ff", "--no-edit", "topic")], ids=["rebase", "squash", "merge"])
def test_a_hook_after_a_rewrite_names_the_file_it_did_not_read(world, operation):
    # refs: AC-654, ADR-40.2.5, AC-640
    fails = failing_reader(world)
    fails.unlink()
    here, _ = forked(world, CITING + f"\n{UNREADABLE}\n")
    forgotten(world, here.repo)
    write_lf(fails, "RuntimeError")
    if operation[0] == "merge":
        here.must("switch", "-q", "main")
    done = here.git(*operation)
    if "--no-ff" in operation:
        said = done.stdout + done.stderr
        assert named(said, WORK) or f"error[{INTERNAL}]: {WORK}:1:1" in said, said[-600:]
        return
    assert done.returncode == 0 and named(done.stdout + done.stderr, WORK), (done.stdout + done.stderr)[-600:]


@pytest.mark.parametrize("path", [JOBS, TWO], ids=["a-file-registry", "an-entry"])
def test_a_term_that_names_nothing_keeps_its_own_refusal(world, path):
    # refs: AC-654, ADR-40.2.5
    failing_reader(world)
    repo = odd_repo(world)
    committed(world, repo, {path: FILES[path] + f"\n{UNREADABLE}\n"})
    refused = world.tessr(repo, "brief", "Harbour")
    assert refused.code == 1 and "error[E-BRIEF-TERM]" in refused.err, refused.err[:400]
    assert named(refused.err, path), refused.err[:600]


def test_an_entry_of_a_file_registry_that_fails_is_refused_at_the_file(world):
    # refs: AC-654, ADR-40.2.5
    failing_reader(world, readers=(ROWS,))
    repo = odd_repo(world)
    committed(world, repo, {JOBS: FILES[JOBS] + f"\n{UNREADABLE}\n"})
    for command in ("resolve", "brief"):
        refused = world.tessr(repo, command, "JOB-1", "--json")
        assert (refused.code, refused.error()["code"], refused.error()["location"]) == (2, INTERNAL, f"{JOBS}:1:1"), \
            (command, refused.out[-600:])


@pytest.mark.parametrize("argv", [("mint", "lexicon", "Post"), ("retire", "--name", "Door"),
                                  ("retire", "--name", "Door", "--now"), ("adopt", LEXICON),
                                  ("adopt", f"{LEXICON}#Gate"), ("fix", "name", "Door", "Gate")], ids=" ".join)
def test_an_act_on_a_name_is_refused_at_the_names_file_that_fails(world, argv):
    # refs: AC-654, ADR-40.2.5
    fails = failing_reader(world)
    fails.unlink()
    remote, repo = drafted_fixture(world)
    write_lf(repo / LEXICON, (repo / LEXICON).read_text("utf-8") + f"\n{UNREADABLE}\n")
    land(world, repo, "a names file that fails")
    forgotten(world, repo)
    write_lf(fails, "RuntimeError")
    before = held(world, repo, remote)
    refused = world.tessr(repo, *argv, "--json")
    error = refused.error()
    error = error[0] if isinstance(error, list) else error
    assert (refused.code, error["code"], error["location"]) == (2, INTERNAL, f"{LEXICON}:1:1"), refused.out[-600:]
    assert held(world, repo, remote) == before, "the refused command wrote"


@pytest.mark.parametrize("reader", [ROWS, HEADINGS], ids=["the-rows", "the-headings"])
def test_the_hint_goes_on_without_a_file_registry_that_fails(world, reader):
    # refs: AC-654, ADR-40.2.5
    failing_reader(world, readers=(reader,))
    repo = odd_repo(world)
    committed(world, repo, {JOBS: FILES[JOBS] + f"\n{UNREADABLE}\n"})
    told = world.tessr(repo, "system", "hint", "What does DEC-1 say of the harbour?")
    assert told.code == 0 and "DEC-1" in told.out, (told.out + told.err)[-600:]
    assert named(told.err, JOBS), told.err[-600:]


def test_a_draft_of_the_configuration_is_refused_at_the_file_that_fails(world):
    # refs: AC-654, ADR-40.2.5
    failing_reader(world)
    repo = odd_repo(world)
    committed(world, repo, {TWO: FILES[TWO] + f"\n{UNREADABLE}\n"})
    told = world.tessr(repo, "setup", "detect")
    assert told.code == 2 and f"error[{INTERNAL}]: {TWO}:1:1" in told.err, (told.code, (told.out + told.err)[-600:])


def test_an_adoption_and_a_convergence_read_no_other_file_and_go_on(world):
    # refs: AC-654, ADR-40.2.5
    fails = failing_reader(world)
    fails.unlink()
    repo = odd_repo(world)
    committed(world, repo, {BAD: f"See DEC-1. {UNREADABLE}\n", "docs/notes/NOTE-5.md": "# NOTE-5 — Five\n\nText.\n"})
    forgotten(world, repo)
    write_lf(fails, "RuntimeError")
    ok(world.tessr(repo, "adopt", "docs/notes"), "adopt")
    ok(world.tessr(repo, "setup", "converge"), "converge")


ASKED = (("/v1/citers", {"address": "DEC-1"}), ("/v1/list", {"registry": "adr"}), ("/v1/locate", {"address": "DEC-2"}),
         ("/v1/registry", {"registry": "adr"}))


@pytest.mark.parametrize("reader", [PARSER, NODES], ids=["the-parser", "the-nodes"])
def test_requests_at_once_each_name_the_file(world, reader):
    # refs: AC-654, ADR-40.2.5
    """Each round's text is new, and the reader slow to fail, so that requests of several kinds meet the failure
    together."""
    failing_reader(world, readers=(reader,), after=0.2)
    repo = odd_repo(world)
    committed(world, repo, {NOTES: "See DEC-1 and DEC-2.\n"})
    said = []

    def ask(path: str, body: dict) -> None:
        for _ in range(3):
            answer = json.loads(engine_post(world, repo, "POST", path, body, door=False)[1])
            said.append((path, "error" in answer or item(TWO) in answer.get("unread_files", [])))

    for turn in range(6):
        put(world, repo, {TWO: FILES[TWO] + f"\nSee DEC-1. {UNREADABLE} {turn}\n"})
        if turn == 0:
            world.tessr(repo, "status")
        asking = [threading.Thread(target=ask, args=asked) for asked in ASKED * 2]
        for one in asking:
            one.start()
        for one in asking:
            one.join(120)
    assert len(said) == 6 * 8 * 3 and all(told for _, told in said), Counter(said)


@pytest.mark.parametrize("error", ["MemoryError", "OSError", "BlockingIOError"])
def test_a_lack_of_memory_and_an_error_of_the_system_are_never_the_files(world, error):
    # refs: ADR-40.2.5
    fails = failing_reader(world, error)
    repo = odd_repo(world)
    committed(world, repo, {BAD: f"See DEC-1. {UNREADABLE}\n"})
    code, findings = judged(world, repo)
    assert code == 2 and not [place for _, place in findings if place.startswith(BAD)], findings
    refused = world.tessr(repo, "brief", "DEC-1")
    assert refused.code == 2, refused.err[:400]
    assert "notice[unread]" not in refused.err and f"{BAD}:1:1" not in refused.err, refused.err[:400]
    fails.unlink()
    assert judged(world, repo) == (0, []) and citers(world, repo, "DEC-1") == [f"{BAD}:1"]


def test_the_plan_of_an_export_names_the_file_and_the_export_is_refused(world):
    # refs: AC-654, ADR-40.2.5
    fails = failing_reader(world)
    fails.unlink()
    repo = odd_repo(world)
    committed(world, repo, {BAD: f"See DEC-1. {UNREADABLE}\n", "views.toml": (
        'schema = 1\n\n[views.public]\ninclude = ["*"]\nrepository = "https://example.com/x"\n')})
    ok(world.tessr(repo, "system", "identity"), "identity")
    forgotten(world, repo)
    write_lf(fails, "RuntimeError")
    planned = ok(world.tessr(repo, "kb", "export", "public", "--plan"), "the plan")
    assert named(planned.err, BAD), planned.err[-600:]
    refused = world.tessr(repo, "kb", "export", "public", "--out", "public.kb.zip")
    assert refused.code != 0 and not (repo / "public.kb.zip").exists(), refused.err[-600:]


SLOW_TO_DELETE = """
import shutil as _shutil, time as _time
def _slow(path, *args, _was=_shutil.rmtree, **more):
    _was(path, *args, **more)
    if "tessera" in str(path) and "index" in str(path):
        _time.sleep(0.3)
_shutil.rmtree = _slow
"""
"""A `sitecustomize` that holds a deletion of the Derived index at its end, when another request writes in it again."""


def test_requests_at_once_that_meet_the_index_deleted_answer_as_one_alone(world):
    # refs: AC-654, ADR-40.2.5, ADR-29.2.5
    """A file that fails has the index deleted once an engine; each engine of a round starts with none. Each command starts
    one engine and waits for the one that serves: 16 that each start another every 2 s hold a small machine for longer
    than a client waits, this test's and those that run beside it."""
    failing_reader(world, after=0.2)
    write_sitecustomize(world.root / "failing-reader",
                        FAILING_READER + SLOW_TO_DELETE + ONE_START_SHIM.format(seconds=float(WAIT_SECONDS)))
    repo = odd_repo(world)
    put(world, repo, {BAD: f"{UNREADABLE} DEC-1\n", NOTES: "See DEC-1 and DEC-99.\n"})
    asked = [("check", "--json"), ("brief", "DEC-1", "--json"), ("system", "graph"), ("check", "--tree", "staged", "--json")]
    alone = [world.tessr(repo, *argv) for argv in asked]
    for turn in range(3):
        forgotten(world, repo)
        said: list = [None] * 16

        def ask(at: int) -> None:
            said[at] = world.tessr(repo, *asked[at % len(asked)])

        asking = [threading.Thread(target=ask, args=(at,)) for at in range(len(said))]
        for one in asking:
            one.start()
        for one in asking:
            one.join(120)
        wrong = [f"tessr {' '.join(asked[at % len(asked)])}: {(got.err or got.out)[-400:] if got else 'no answer'}"
                 for at, got in enumerate(said) if got is None or got.code != alone[at % len(asked)].code]
        assert not wrong, f"round {turn}: {len(wrong)} of {len(said)}\n" + "\n".join(wrong[:3])
