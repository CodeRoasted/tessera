"""A repository that declares no template in `.rst` or `.adoc` and no `cite_roles` gets the bytes the build before gives,
and `tessr check` opens no file and starts no process that the build before does not. `BEFORE` is the last commit of
`main` under the first commit of this contract; both builds answer in the same clone, one after the other."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from support.appending import APPEND
from support.before import package_at
from support.formats import landed, registry, write
from support.world import (REPO, SRC, clone_under_test, fetch_origin_ledgers, path_first, removed, run_bounded,
                           write_sitecustomize)

BEFORE = "0e2b496949f6c3526d13a4901a1ba14c3b7680ed"
NOTES = registry("notes", "NOTE", None, path="docs/notes", candidates="all")
TEXT = "Text {n}\n=======\n\nSee NOTE-7, :note:`{n}`, :pep:`8` and `a note <../notes/gone-{n}.md>`_.\n"
MARKDOWN = {f"docs/notes/NOTE-{n}.md": f"# NOTE-{n} — Note {n}\n\n## Context\n\nAfter NOTE-{n % 50 + 1}.\n"
            for n in range(1, 51)}
UNNUMBERED = {f"docs/text/part-{chr(97 + n // 26)}{chr(97 + n % 26)}.rst": TEXT.format(n=n) for n in range(200)}
NUMBERED = {f"docs/text/{n:04}-part.rst": TEXT.format(n=n) for n in range(1, 201)}
INSIDE = {f"docs/notes/{n:04}-part.rst": TEXT.format(n=n) for n in range(1, 201)}

BRIEFS = """import json, sys
from pathlib import Path
from tessr.doors.client import Client
client = Client(Path(sys.argv[1]))
answers = {}
for address in json.loads(sys.stdin.buffer.read()):
    status, answer = client.request("POST", "/v1/brief", {"term": address, "tree": "worktree"})
    answers[address] = [status, answer]
print(json.dumps(answers, sort_keys=True))
"""
"""`tessr brief <id> --json` for each address read from standard input, in one process of the build on `PYTHONPATH`: the
command prints the engine's answer unchanged."""


@pytest.fixture(scope="module")
def before(tmp_path_factory) -> Path:
    return package_at(BEFORE, tmp_path_factory.mktemp("before"))


def answers(world, clone: Path, source: Path, entries: list[str], key: str) -> dict[str, object]:
    env = {"PYTHONPATH": str(source)}
    found: dict[str, object] = {}
    for argv in (("check", "--json"), ("status", "--json"), ("system", "graph"), ("mint", key, "New", "--plan")):
        result = world.tessr(clone, *argv, env=env)
        found[" ".join(argv)] = (result.code, result.out, result.err)
    done = run_bounded([sys.executable, "-c", BRIEFS, str(clone)], cwd=clone, env=world._recording({**world.env, **env}),
                       input=json.dumps(entries).encode("utf-8"), capture_output=True)
    assert done.returncode == 0, done.stderr.decode("utf-8")
    briefs = json.loads(done.stdout)
    assert len(briefs) == len(entries) and all(status == 200 for status, _ in briefs.values()), "a brief was refused"
    found.update({f"brief {address}": answer for address, (_, answer) in briefs.items()})
    return found


def differing(one: dict[str, object], other: dict[str, object]) -> list[str]:
    assert one.keys() == other.keys()
    return [command for command in one if one[command] != other[command]]


def entries_of(world, clone: Path, *keys: str) -> list[str]:
    return [entry["address"] for key in keys for entry in world.tessr(clone, "status", key, "--json").json()["entries"]
            if entry["state"] == "bound"]


@pytest.mark.reads_repository
@pytest.mark.parametrize("beside, changed", [(UNNUMBERED, []), (NUMBERED, []), (INSIDE, ["mint notes New --plan"])],
                         ids=["unnumbered", "numbered elsewhere", "numbered in the storage"])
def test_the_answers_are_those_of_the_build_before_but_for_the_mint_beside_numbered_files(world, before, beside, changed):
    # refs: AC-draft-198223-9
    _, clone = landed(world, NOTES, {**MARKDOWN, **beside})
    entries = entries_of(world, clone, "notes")
    assert len(entries) == 50
    old = answers(world, clone, before, entries, "notes")
    new = answers(world, clone, SRC, entries, "notes")
    assert differing(old, new) == changed
    if changed:
        assert "would mint NOTE-201" in new[changed[0]][1], new[changed[0]]


@pytest.mark.reads_repository
@pytest.mark.parametrize("beside, same", [(UNNUMBERED, True), (NUMBERED, False)], ids=["unnumbered", "numbered"])
def test_the_plan_of_init_changes_only_where_a_folder_of_numbered_files_is_offered(world, before, beside, same):
    # refs: AC-draft-198223-9
    repo = world.repo("undeclared")
    write(repo, {**MARKDOWN, **beside})
    world.commit_all(repo, "documents")
    old, new = (world.tessr(repo, "init", "--plan", env={"PYTHONPATH": str(source)}) for source in (before, SRC))
    assert (old.code, new.code) == (0, 0), old.err + new.err
    assert (old.out == new.out) is same, new.out
    if not same:
        assert "docs/text" in new.out and "docs/text" not in old.out, new.out
        assert 'file_name = "{n:04}-{title}.rst"' in new.out, new.out


@pytest.mark.reads_repository
def test_this_repository_gets_the_bytes_of_the_build_before(world, before, launcher_environment):
    # refs: AC-draft-198223-9
    """Every node and Citation of this repository through `tessr system graph`, and one brief per Registry: a sample,
    where the criterion says each Entry. 967 briefs, each of 4 s to 41 s at a load of 50 on 4 cores (2026-12-23), are no
    test of a suite; the fixture above asks for the brief of each of its Entries."""
    clone = world.root / "tessera"
    clone_under_test(clone)
    world.clones.append(clone)
    fetched = "refs/tessera/fetched/origin/"
    if world.git(REPO, "for-each-ref", fetched):
        served = world.root / "served.git"
        world.git(world.root, "init", "-q", "--bare", str(served))
        world.git(served, "fetch", "-q", str(clone), "+refs/remotes/origin/main:refs/heads/main")
        world.git(served, "fetch", "-q", str(REPO), f"+{fetched}*:refs/tessera/alloc/*")
        world.git(clone, "remote", "set-url", "origin", str(served))
        world.git(clone, "fetch", "-q", "origin", f"+refs/tessera/alloc/*:{fetched}*")
    else:
        fetch_origin_ledgers(clone, launcher_environment)
    keys = ("acceptance", "adr", "cases", "examples", "kb-guide", "rulings", "user-guide", "user-guide-depth", "lexicon")
    entries = [entries_of(world, clone, key)[0] for key in keys]
    old = answers(world, clone, before, entries, "adr")
    new = answers(world, clone, SRC, entries, "adr")
    assert differing(old, new) == []


WATCH = """
import os as _w_os, sys as _w_sys

def _w_heard(event, args, _log=_w_os.environ["TESSR_TEST_WATCH"]):
    if event == "open" and isinstance(args[0], (str, bytes)):
        _append(_log, "open " + _w_os.path.abspath(_w_os.fsdecode(args[0])) + "\\n")
    elif event == "subprocess.Popen":
        _append(_log, "run " + " ".join(str(word) for word in args[1]) + "\\n")

_w_busy = []

def _w_hook(event, args):
    if event in ("open", "subprocess.Popen") and not _w_busy and args[0] != _w_os.environ["TESSR_TEST_WATCH"]:
        _w_busy.append(1)
        try:
            _w_heard(event, args)
        finally:
            _w_busy.pop()

_w_sys.addaudithook(_w_hook)
"""


def watched(world, clone: Path, source: Path, name: str) -> set[str]:
    """What a cold `tessr check` and its engine open in the clone outside the engine's own folder, and each process
    they start, once each."""
    world.tessr(clone, "system", "engine", "stop")
    removed(clone / ".git/tessera/index")  # every build's: an engine that finds another's deletes it, file by file
    shim, log = world.root / f"watch-{name}", world.root / f"{name}.log"
    write_sitecustomize(shim, APPEND + WATCH)
    env = {"PYTHONPATH": path_first(shim, str(source)), "TESSR_TEST_WATCH": str(log)}
    assert world.tessr(clone, "check", "--json", env=env).code == 0
    world.tessr(clone, "system", "engine", "stop", env=env)
    runtime = str(clone / ".git/tessera")
    kept = set()
    for line in log.read_text("utf-8").splitlines():
        kind, _, what = line.partition(" ")
        if kind == "run" and "tessr.engine.engine" in what:
            continue  # the client starts one more engine when the first is slow to answer: the machine's load, no cost
        if kind == "run" or what.startswith(str(clone)) and not what.startswith(runtime):
            kept.add(line.replace(str(source), "<build>"))
    return kept


@pytest.mark.reads_repository
def test_check_opens_no_file_and_starts_no_process_that_the_build_before_does_not(world, before):
    # refs: AC-draft-198223-9
    _, clone = landed(world, NOTES, {**MARKDOWN, **NUMBERED})
    old, new = watched(world, clone, before, "old"), watched(world, clone, SRC, "new")
    assert any(line.startswith("run ") for line in old), "the watch heard no process"
    assert sorted(new - old) == []
