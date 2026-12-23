"""AC-338 (ADR-5.2): a directory Registry's first adoption records each number its folder's first-parent history
stated and no longer states as a removed row, `op` line `remove <n> <commit>`; `check` judges a declaring commit's
absent Ledger by the same function, so a Citation of such a number is `E-CITE-REMOVED`, listed in a record, never
`E-CHECK-LEDGER`. The history read is two git processes, kept in the Derived index under the commit it reads from,
and refused in a clone whose history is cut."""

from __future__ import annotations

import re
from pathlib import Path

from support.check import stamp_block
from support.world import run_bounded, write_lf
from tessr.foundation.gitio import Git

REGISTRIES = """\
schema = 15

[project]
name = "removed"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""
RECORD = """
[citations]
history = ["audit/**"]
"""
NOTES = """
[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
CITED_FROM = """
[registries.notes.shape]
cited_from = ["notes"]
"""
FETCH = ("+refs/tessera/alloc/*:refs/tessera/fetched/origin/*",
         "+refs/tessera/floor/*:refs/tessera/fetched-floor/origin/*")
NOTE = "# NOTE-{n} — Note {n}\n\nBody of note {n}.\n"
HOOK = "# The hook keeps NOTE-108's rule.\nRULE = 1\n"
PROJECTED = "absent, judged as its initialisation: counter 108, adopted NOTE-1, NOTE-2, removed NOTE-13, NOTE-108"


class History:
    """AC-338's fixture: the remote, a clone `clone` whose last fetch brought the ledgers and the floors, and the
    commits of the default branch's first-parent history the criterion numbers, by number."""

    def __init__(self, remote: Path, clone: Path, commits: dict[int, str]):
        self.remote, self.clone, self.commits = remote, clone, commits


def history(world, readme: str = "Start with NOTE-2.\n", baseline: bool = False) -> History:
    """The remote's default branch: the configuration declaring `dec` (its Ledger on the remote), then commit 1 adds
    NOTE-1, NOTE-2 and NOTE-13; 2 deletes NOTE-13; 3 adds NOTE-108; 4 deletes it; 5 adds the audit citing NOTE-13 and
    NOTE-108, the hook citing NOTE-108 and `readme`; 6 lists `audit/**` in `citations.history` (with `baseline`, also
    an identity baseline at commit 4). In the clone, a branch `side`, never merged, adds and deletes NOTE-200."""
    remote = world.seeded_remote(REGISTRIES, {"docs/dec/DEC-1.md": "# DEC-1 — First\n\nBody.\n"})
    seeded = world.clone(remote, "seeded")
    assert world.tessr(seeded, "setup", "converge").code == 0
    world.tessr(seeded, "system", "engine", "stop")
    commits: dict[int, str] = {}

    def commit(number: int, write: dict[str, str], delete: tuple[str, ...] = ()) -> None:
        for rel, text in write.items():
            (seeded / rel).parent.mkdir(parents=True, exist_ok=True)
            write_lf(seeded / rel, text)
        for rel in delete:
            world.git(seeded, "rm", "-q", rel)
        commits[number] = world.commit_all(seeded, f"commit {number}")

    commit(1, {f"docs/notes/NOTE-{n}.md": NOTE.format(n=n) for n in (1, 2, 13)})
    commit(2, {}, ("docs/notes/NOTE-13.md",))
    commit(3, {"docs/notes/NOTE-108.md": NOTE.format(n=108)})
    commit(4, {}, ("docs/notes/NOTE-108.md",))
    commit(5, {"audit/2026-08.md": "# August\n\nDrained NOTE-13.\nDrained NOTE-108.\n", "hooks/check.py": HOOK,
               "README.md": readme})
    identity = f'\n[identity]\nbaseline = "{commits[4]}"\n' if baseline else ""
    world.write_config(seeded, REGISTRIES + RECORD + identity)
    commits[6] = world.commit_all(seeded, "commit 6")
    world.git(seeded, "push", "-q", "origin", "main")
    clone = world.clone(remote, "clone")
    world.git(clone, "fetch", "-q", "origin", *FETCH)
    world.git(clone, "checkout", "-q", "-b", "side")
    write_lf(clone / "docs/notes/NOTE-200.md", NOTE.format(n=200))
    world.commit_all(clone, "side adds NOTE-200")
    world.git(clone, "rm", "-q", "docs/notes/NOTE-200.md")
    world.commit_all(clone, "side deletes NOTE-200")
    world.git(clone, "checkout", "-q", "main")
    return History(remote, clone, commits)


def declare(world, repo: Path, extra: str = "") -> None:
    world.write_config(repo, REGISTRIES + RECORD + NOTES + extra)
    world.git(repo, "add", "-A")


def line_of(repo: Path, rel: str, token: str) -> tuple[int, int]:
    """The 1-based line and column of the first `token` in `rel`."""
    for number, text in enumerate((repo / rel).read_text("utf-8").split("\n"), start=1):
        if token in text:
            return number, text.index(token) + 1
    raise AssertionError(f"{token} is not in {rel}")


def removed_line(entry_id: str, commit: str, at: str, path: str) -> list[str]:
    """`E-CITE-REMOVED` of a durable Registry's removed number, as AC-338 prints it, and its `next:`."""
    short = commit[:12]
    return [f"tessr: error[E-CITE-REMOVED]: {at}: {entry_id} was removed from registry notes by commit {short}; "
            f"expected an id that resolves, found {entry_id} removed by {short}.",
            f"  next: cite what {entry_id} produced, remove the citation, or, if {path} records history, list "
            "it in citations.history"]


def test_ac338_the_declaring_commit_is_judged_with_the_numbers_its_history_removed(world):
    fixture = history(world)
    clone, commits = fixture.clone, fixture.commits
    declare(world, clone)
    judged = world.tessr(clone, "check", "--verbose", "--tree", "staged")
    assert judged.code == 1, judged.out + judged.err
    assert stamp_block(judged.out).ledgers["notes"] == PROJECTED, judged.out
    line, column = line_of(clone, "hooks/check.py", "NOTE-108")
    errors = [text for text in judged.err.splitlines() if text.startswith(("tessr: error", "  next:"))]
    assert errors == removed_line("NOTE-108", commits[4], f"hooks/check.py:{line}:{column}", "hooks/check.py"), \
        judged.err
    record = [text for text in judged.out.splitlines() if text.startswith("history")]
    assert len(record) == 1 and "2 citations" in record[0], judged.out
    payload = world.tessr(clone, "check", "--tree", "staged", "--json").json()
    listed = sorted((item["address"], item["code"]) for item in payload["history"]
                    if item["path"] == "audit/2026-08.md")
    assert listed == [("NOTE-108", "E-CITE-REMOVED"), ("NOTE-13", "E-CITE-REMOVED")], payload["history"]
    projected = payload["projected"]["notes"]
    assert (projected["counter"], projected["adopted"], projected["removed"]) == (
        108, ["NOTE-1", "NOTE-2"], ["NOTE-13", "NOTE-108"]), projected


def test_ac338_a_number_only_a_branch_never_merged_stated_is_decided_unknown_by_the_declaration(world):
    """RUL-175: the commit declares `notes`, so no Ledger of it exists anywhere and its projection decides `NOTE-200`,
    which only a branch never merged stated: `E-CITE-UNKNOWN`, exit 1, never `E-CHECK-LEDGER`."""
    fixture = history(world, readme="Start with NOTE-2, not NOTE-200.\n")
    declare(world, fixture.clone)
    judged = world.tessr(fixture.clone, "check", "--tree", "staged", "--json")
    assert judged.code == 1, judged.out + judged.err
    errors = judged.json()["errors"]
    assert [(error["code"], error["found"]) for error in errors if error["location"].startswith("README.md")] == [
        ("E-CITE-UNKNOWN", "NOTE-200")], errors


def test_ac338_convergence_writes_the_projected_commit_and_the_removed_numbers_stay_taken(world):
    fixture = history(world)
    clone, commits = fixture.clone, fixture.commits
    declare(world, clone)
    projected = world.tessr(clone, "check", "--tree", "staged", "--json").json()["projected"]["notes"]["commit"]
    world.git(clone, "commit", "-q", "-m", "declare notes")
    world.git(clone, "push", "-q", "origin", "main")

    shallow = world.root / "shallow"
    world.git(world.root, "clone", "-q", "--depth", "1", f"file://{fixture.remote}", str(shallow))
    world.git(shallow, "fetch", "-q", "origin", *FETCH)
    refused = world.tessr(shallow, "check", "--json")
    assert refused.code == 2 and [error["code"] for error in refused.json()["errors"]] == ["E-CHECK-SHALLOW"], \
        refused.out + refused.err
    resolved = world.tessr(shallow, "resolve", "NOTE-1")
    assert resolved.code == 2 and "E-RESOLVE-SHALLOW" in resolved.err, resolved.out + resolved.err
    converged = world.tessr(shallow, "setup", "converge")
    assert converged.code == 2 and "E-RESOLVE-SHALLOW" in converged.err, converged.out + converged.err
    assert "refs/tessera/alloc/notes" not in world.remote_refs(fixture.remote)
    world.tessr(shallow, "system", "engine", "stop")

    other = world.clone(fixture.remote, "other")
    for repo in (clone, other):
        assert world.tessr(repo, "setup", "converge", "--plan").code == 0
    planned = world.tessr(other, "setup", "converge", "--plan", "--json").json()["actions"]
    assert [action["commit"] for action in planned if action["action"] == "init-ledger"] == [projected], planned
    assert world.tessr(clone, "setup", "converge").code == 0
    ledger = world.remote_refs(fixture.remote)["refs/tessera/alloc/notes"]
    assert ledger == projected
    blob = {n: world.git(clone, "rev-parse", f"{commits[c]}:docs/notes/NOTE-{n}.md") for n, c in ((13, 1), (108, 3))}
    entries = world.ledger_file(clone, ledger, "entries").splitlines()
    assert entries[2:] == [f"13\tremoved\tNOTE-13.md\t{blob[13]}", f"108\tremoved\tNOTE-108.md\t{blob[108]}"], entries
    assert world.ledger_file(clone, ledger, "op") == f"adopt 1 2\nremove 13 {commits[2]}\nremove 108 {commits[4]}\n"
    granted = [line.split("\t") for line in world.ledger_file(clone, ledger, "granted").splitlines()]
    assert [number for number, _ in granted] == ["1", "2", "13", "108"] and len({day for _, day in granted}) == 1, \
        granted
    assert world.ledger_file(clone, ledger, "counter") == "108\n"
    assert world.ledger_file(clone, ledger, "adopted") is None, "the initial Ledger commit records no adoption commit"
    assert world.tessr(other, "setup", "converge").code == 0
    world.git(other, "fetch", "-q", "origin", *FETCH)
    assert world.git(other, "rev-parse", "refs/tessera/fetched/origin/notes") == projected

    minted = world.tessr(clone, "mint", "notes", "Next", "--json")
    assert minted.code == 0 and minted.json()["id"] == "NOTE-109", minted.out + minted.err
    write_lf(clone / "docs/notes/NOTE-13.md", NOTE.format(n=13))
    adopted = world.tessr(clone, "adopt", "docs/notes/NOTE-13.md")
    assert adopted.code == 1 and "E-ADOPT-NUMBER-TAKEN" in adopted.err, adopted.out + adopted.err
    (clone / "docs/notes/NOTE-13.md").unlink()
    world.tessr(clone, "system", "engine", "stop")
    trace = world.root / "resolve-trace"
    resolved = world.tessr(clone, "resolve", "NOTE-13", env={"GIT_TRACE": str(trace)})
    assert resolved.code == 1 and "E-RESOLVE-REMOVED" in resolved.err, resolved.out + resolved.err
    assert f"by commit {commits[2][:12]}" in resolved.err, resolved.err
    walked = [line for line in trace.read_text("utf-8").splitlines() if re.search(r"\bgit log\b", line)]
    assert walked == [], f"the removing commit is read from the Ledger, never walked: {walked}"
    brief = world.tessr(clone, "brief", "NOTE-13")
    assert brief.code == 0, brief.out + brief.err
    assert f"== last text, commit {commits[1][:12]} (removed by {commits[2][:12]}) ==" in brief.out, brief.out
    assert re.search(r"^node: NOTE-13 · .* · removed$", brief.out, re.MULTILINE), brief.out
    assert f"git show {commits[4][:12]}^:docs/notes/NOTE-108.md" in world.tessr(clone, "resolve", "NOTE-108").err
    node = world.tessr(clone, "brief", "NOTE-13", "--json").json()["node"]
    assert (node["removed_by"], node["text_from"]) == (commits[2], commits[1]), "--json names the commits by their 40"

    world.tessr(clone, "system", "engine", "stop")
    world.tessr(other, "system", "engine", "stop")


def test_ac338_a_removed_number_resolves_only_where_a_declared_cite_from_policy_admits_it(world):
    fixture = history(world)
    clone = fixture.clone
    declare(world, clone)
    world.git(clone, "commit", "-q", "-m", "declare notes")
    world.git(clone, "push", "-q", "origin", "main")
    assert world.tessr(clone, "setup", "converge").code == 0
    write_lf(clone / "docs/notes/NOTE-1.md", "# NOTE-1 — Note 1\n\nFolded from NOTE-13.\n")
    unadmitted = world.tessr(clone, "check", "--json")
    found = [(error["code"], error["location"]) for error in unadmitted.json()["errors"]]
    line, column = line_of(clone, "docs/notes/NOTE-1.md", "NOTE-13")
    assert ("E-CITE-REMOVED", f"docs/notes/NOTE-1.md:{line}:{column}") in found, unadmitted.out
    world.write_config(clone, REGISTRIES + RECORD + NOTES + CITED_FROM)
    admitted = world.tessr(clone, "check", "--json")
    assert not [error for error in admitted.json()["errors"] if error["location"].startswith("docs/notes/NOTE-1.md")], \
        admitted.out
    world.tessr(clone, "system", "engine", "stop")


def test_ac338_a_file_deleted_after_the_ledger_exists_is_unbound_never_removed(world):
    fixture = history(world)
    clone = fixture.clone
    declare(world, clone)
    world.git(clone, "commit", "-q", "-m", "declare notes")
    world.git(clone, "push", "-q", "origin", "main")
    assert world.tessr(clone, "setup", "converge").code == 0
    world.git(clone, "rm", "-q", "docs/notes/NOTE-2.md")
    judged = world.tessr(clone, "check", "--tree", "staged", "--json")
    found = [(error["code"], error["location"]) for error in judged.json()["errors"] if "NOTE-2 " in error["message"]]
    assert found == [("E-ENTRY-UNBOUND", "docs/notes/NOTE-2.md")], judged.out
    world.tessr(clone, "system", "engine", "stop")


def test_ac338_an_identity_baseline_after_commit_4_changes_no_row(world):
    """The identity baseline bounds where a Citation's meaning is read, never the history read: declared at commit 4,
    the projection still records NOTE-13 and NOTE-108 removed."""
    fixture = history(world, baseline=True)
    declare(world, fixture.clone, f'\n[identity]\nbaseline = "{fixture.commits[4]}"\n')
    judged = world.tessr(fixture.clone, "check", "--verbose", "--tree", "staged")
    assert stamp_block(judged.out).ledgers["notes"] == PROJECTED, judged.out + judged.err
    projected = world.tessr(fixture.clone, "check", "--tree", "staged", "--json").json()["projected"]["notes"]
    assert (projected["counter"], projected["adopted"], projected["removed"]) == (
        108, ["NOTE-1", "NOTE-2"], ["NOTE-13", "NOTE-108"]), projected
    world.tessr(fixture.clone, "system", "engine", "stop")


def test_ac338_a_second_check_at_the_same_default_branch_commit_starts_no_git_log(world, tmp_path):
    """Each run starts its own engine, which inherits its trace: the second reads the history read the first kept in
    the Derived index."""
    fixture = history(world)
    declare(world, fixture.clone)
    logs = []
    for run in (1, 2):
        world.tessr(fixture.clone, "system", "engine", "stop")
        trace = tmp_path / f"trace-{run}"
        judged = world.tessr(fixture.clone, "check", "--tree", "staged", env={"GIT_TRACE": str(trace)})
        assert judged.code == 1, judged.out + judged.err
        logs.append([line for line in trace.read_text("utf-8").splitlines() if re.search(r"\bgit log\b", line)])
    assert len([line for line in logs[0] if "--diff-filter=AD" in line]) == 1, logs[0]
    assert logs[1] == [], logs[1]
    world.tessr(fixture.clone, "system", "engine", "stop")

def landed(world, fixture: History) -> None:
    """The declaration of `notes` committed in the clone and pushed: the default branch declares it, its Ledger
    absent."""
    declare(world, fixture.clone)
    world.git(fixture.clone, "commit", "-q", "-m", "declare notes")
    world.git(fixture.clone, "push", "-q", "origin", "main")


def spawned_by(monkeypatch) -> list[tuple[str, ...]]:
    """Every git process started from now on, by its arguments, the `git rev-parse` that says where an object store
    lies (ADR-29.2.5) aside, at most one for each."""
    spawned: list[tuple[str, ...]] = []
    located: list[str] = []
    real = Git.popen

    def popen(self, args, *rest):
        if "--show-object-format" not in args:
            spawned.append(tuple(args))
        else:
            located.append(str(self.worktree))
            assert len(set(located)) == len(located), f"asked twice where a store lies: {located}"
        return real(self, args, *rest)

    monkeypatch.setattr(Git, "popen", popen)
    return spawned


def touching(count: int, parent: str) -> bytes:
    """A `git fast-import` stream of `count` commits on `refs/heads/main` after `parent`, each rewriting
    `docs/notes/NOTE-1.md`."""
    out = []
    for number in range(count):
        text = NOTE.format(n=1) + f"Edit {number}.\n"
        message = f"edit {number}\n"
        out.append(f"commit refs/heads/main\ncommitter Fixture <fixture@invalid> {1700000000 + number} +0000\n"
                   f"data {len(message)}\n{message}" + (f"from {parent}\n" if number == 0 else "")
                   + f"M 100644 inline docs/notes/NOTE-1.md\ndata {len(text.encode())}\n{text}\n")
    return "".join(out).encode("utf-8")


def test_ac338_the_history_read_starts_two_git_processes_whatever_the_history_length(world, monkeypatch, tmp_path):
    from tessr.engine.service import Service
    from tessr.registries.converge import stated_history
    from tessr.registries.index import DerivedIndex

    fixture = history(world)
    landed(world, fixture)
    clone = fixture.clone
    registry = Service(clone).desired().registries["notes"]
    git = Git(clone)
    short = fixture.commits[6]
    run_bounded(["git", "fast-import", "--quiet"], cwd=clone, env=world.env, check=True,
                input=touching(1000, world.git(clone, "rev-parse", "HEAD")), capture_output=True)
    long = world.git(clone, "rev-parse", "main")
    assert int(world.git(clone, "rev-list", "--count", "--first-parent", long, "--", "docs/notes")) >= 1004
    expected = {13: (fixture.commits[2], "docs/notes/NOTE-13.md"), 108: (fixture.commits[4], "docs/notes/NOTE-108.md")}
    index = DerivedIndex(tmp_path / "index", through=(git,))
    for base in (short, long):
        spawned = spawned_by(monkeypatch)
        read = stated_history(git, index, registry, base)
        assert [next(arg for arg in args if not arg.startswith("-")) for args in spawned] == ["log", "cat-file"], \
            spawned
        assert {number: found[:2] for number, found in read["removed"].items()} == expected, read
        assert read["present"] == {1: "docs/notes/NOTE-1.md", 2: "docs/notes/NOTE-2.md"}, read
        spawned.clear()
        assert stated_history(git, index, registry, base) == read
        assert spawned == [], f"a read at the same base kept in the index started {spawned}"
        monkeypatch.undo()
    world.tessr(clone, "system", "engine", "stop")


def test_ac338_a_file_registry_records_no_removed_row(world):
    fixture = history(world)
    clone = fixture.clone
    write_lf(clone / "docs/chores.md", "# Chores\n\n## CHORE-1 — Water\n\nWeekly.\n\n## CHORE-2 — Feed\n\nDaily.\n")
    world.commit_all(clone, "two chores")
    write_lf(clone / "docs/chores.md", "# Chores\n\n## CHORE-1 — Water\n\nWeekly.\n")
    world.commit_all(clone, "CHORE-2 deleted")
    world.git(clone, "push", "-q", "origin", "main")
    world.write_config(clone, REGISTRIES + RECORD + CHORES)
    world.git(clone, "add", "-A")
    judged = world.tessr(clone, "check", "--tree", "staged", "--json")
    projected = judged.json()["projected"]["chores"]
    assert (judged.code, projected["counter"], projected["adopted"], "removed" in projected) == (
        0, 1, ["CHORE-1"], False), judged.out
    world.tessr(clone, "system", "engine", "stop")


CHORES = """
[registries.chores]
prefix = "CHORE"
title = "Chores"
counter_start = 1

[registries.chores.storage]
kind = "file"
path = "docs/chores.md"

[registries.chores.rows]
on = "heading"
level = 2
"""


def test_ac134_a_number_the_history_removed_is_projected_removed_and_its_citation_refused_as_removed(world):
    """AC-134, amended by ADR-5.2: `docs/notes/NOTE-2.md` added by one commit of the default branch's first-parent
    history and deleted by a later one, then `notes` declared over NOTE-1 and NOTE-3 with `DEC-1` citing NOTE-2."""
    remote = world.seeded_remote(REGISTRIES, {"docs/dec/DEC-1.md": "# DEC-1 — First\n\nBody.\n"})
    seeded = world.clone(remote, "seeded")
    assert world.tessr(seeded, "setup", "converge").code == 0
    world.tessr(seeded, "system", "engine", "stop")
    (seeded / "docs/notes").mkdir(parents=True)
    write_lf(seeded / "docs/notes/NOTE-2.md", NOTE.format(n=2))
    world.commit_all(seeded, "NOTE-2")
    world.git(seeded, "rm", "-q", "docs/notes/NOTE-2.md")
    removing = world.commit_all(seeded, "NOTE-2 drained")
    world.write_config(seeded, REGISTRIES + NOTES)
    for rel, text in {"docs/notes/NOTE-1.md": NOTE.format(n=1), "docs/notes/NOTE-3.md": NOTE.format(n=3),
                      "docs/dec/DEC-1.md": "# DEC-1 — First\n\nBody, after NOTE-3 and NOTE-2.\n"}.items():
        (seeded / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(seeded / rel, text)
    world.commit_all(seeded, "declare notes")
    world.git(seeded, "push", "-q", "origin", "main")
    clone = world.clone(remote, "clone")
    world.git(clone, "fetch", "-q", "origin", *FETCH)
    judged = world.tessr(clone, "check", "--verbose", "--tree", "default")
    assert judged.code == 1, judged.out + judged.err
    assert stamp_block(judged.out).ledgers["notes"] == (
        "absent, judged as its initialisation: counter 3, adopted NOTE-1, NOTE-3, removed NOTE-2"), judged.out
    payload = world.tessr(clone, "check", "--tree", "default", "--json").json()
    assert payload["projected"]["notes"]["removed"] == ["NOTE-2"], payload["projected"]
    line, column = line_of(clone, "docs/dec/DEC-1.md", "NOTE-2")
    assert [(error["code"], error["location"], error["found"]) for error in payload["errors"]] == [
        ("E-CITE-REMOVED", f"docs/dec/DEC-1.md:{line}:{column}", f"NOTE-2 removed by {removing[:12]}")], \
        payload["errors"]
    world.tessr(clone, "system", "engine", "stop")


# -- the rule, on a history built for it ------------------------------------------------------------------------------

def folded(world) -> tuple[Path, dict[str, str]]:
    """A plain repository whose first-parent history under `docs/notes`, named by `{PREFIX}-{n}-{title}.md`, exercises
    each clause of ADR-5.2's rule; its commits by name. NOTE-1 is renamed (a deletion and an addition under
    `--no-renames`); NOTE-2 is deleted then restored, the same document; NOTE-3 is stated by two files, deleted one commit at a time;
    NOTE-4 by two files deleted by one commit; NOTE-5 is deleted, restored, and deleted again; NOTE-6 is deleted on
    a branch merged with `--no-ff`, on which NOTE-10 is added and deleted, off the first-parent chain;
    `NOTE-7-old.md` is excluded; `sub/NOTE-8-a.md` is no name the template numbers;
    NOTE-9 lives and dies on a branch never merged."""
    repo = world.repo("folded")
    commits: dict[str, str] = {}

    def step(name: str, write: dict[str, str] | None = None, delete: tuple[str, ...] = (),
             move: tuple[str, str] | None = None) -> None:
        for rel, text in (write or {}).items():
            (repo / "docs/notes" / rel).parent.mkdir(parents=True, exist_ok=True)
            write_lf(repo / "docs/notes" / rel, text)
        for rel in delete:
            world.git(repo, "rm", "-q", f"docs/notes/{rel}")
        if move is not None:
            world.git(repo, "mv", f"docs/notes/{move[0]}", f"docs/notes/{move[1]}")
        commits[name] = world.commit_all(repo, name)

    step("c1", {**{f"NOTE-{n}-a.md": NOTE.format(n=n) for n in (1, 2, 3, 4, 5, 6)}, "README.md": "# Notes\n",
                "NOTE-7-old.md": NOTE.format(n=7), "sub/NOTE-8-a.md": NOTE.format(n=8)})
    step("c2", delete=("NOTE-2-a.md",), move=("NOTE-1-a.md", "NOTE-1-b.md"))
    step("c3", {"NOTE-2-a.md": NOTE.format(n=2)})
    step("c4", {"NOTE-3-b.md": NOTE.format(n=3) + "Copy.\n"})
    step("c5", delete=("NOTE-3-a.md",))
    step("c6", delete=("NOTE-3-b.md",))
    step("c7", {"NOTE-4-b.md": NOTE.format(n=4) + "Copy.\n"})
    step("c8", delete=("NOTE-4-b.md", "NOTE-4-a.md"))
    step("c9", delete=("NOTE-7-old.md", "README.md", "sub/NOTE-8-a.md"))
    step("c10", delete=("NOTE-5-a.md",))
    step("c11", {"NOTE-5-a.md": NOTE.format(n=5)})
    step("c12", delete=("NOTE-5-a.md",))
    world.git(repo, "checkout", "-q", "-b", "drain")
    step("b0", {"NOTE-10-a.md": NOTE.format(n=10)})
    step("b1", delete=("NOTE-6-a.md", "NOTE-10-a.md"))
    world.git(repo, "checkout", "-q", "main")
    step("c13", {"NOTE-1-b.md": NOTE.format(n=1) + "Edited.\n"})
    world.git(repo, "merge", "-q", "--no-ff", "-m", "merge drain", "drain")
    commits["merge"] = world.git(repo, "rev-parse", "HEAD")
    world.git(repo, "checkout", "-q", "-b", "side")
    step("s1", {"NOTE-9-a.md": NOTE.format(n=9)})
    step("s2", delete=("NOTE-9-a.md",))
    world.git(repo, "checkout", "-q", "main")
    return repo, commits


def notes_registry():
    from tessr.config.config import Registry
    from tessr.config.template import parse_template
    return Registry("notes", "NOTE", "Notes", 1, "docs/notes", parse_template("{PREFIX}-{n}-{title}.md").bind("NOTE"),
                    exclude=("*-old.md",))


def test_ac338_the_rule_records_each_number_its_history_stated_and_no_longer_states(world, tmp_path):
    from tessr.registries.converge import removed_rows, stated_history
    from tessr.registries.index import DerivedIndex

    repo, commits = folded(world)
    git, base = Git(repo), commits["merge"]
    read = stated_history(git, DerivedIndex(tmp_path / "index", through=(git,)), notes_registry(), base)

    def blob(spec: str) -> str:
        return world.git(repo, "rev-parse", spec)

    assert read["removed"] == {
        3: (commits["c6"], "docs/notes/NOTE-3-b.md", blob(f"{commits['c5']}:docs/notes/NOTE-3-b.md")),
        4: (commits["c8"], "docs/notes/NOTE-4-a.md", blob(f"{commits['c7']}:docs/notes/NOTE-4-a.md")),
        5: (commits["c12"], "docs/notes/NOTE-5-a.md", blob(f"{commits['c11']}:docs/notes/NOTE-5-a.md")),
        6: (commits["merge"], "docs/notes/NOTE-6-a.md", blob(f"{commits['c13']}:docs/notes/NOTE-6-a.md"))}, \
        read["removed"]
    assert read["present"] == {1: "docs/notes/NOTE-1-b.md", 2: "docs/notes/NOTE-2-a.md"}, read["present"]

    # The adopted tree states 1 and 3 again (3 restored), and no longer states 2, which `base` still does.
    rows = removed_rows(git, DerivedIndex(tmp_path / "index", through=(git,)), notes_registry(), base, {1, 3})
    assert [(row.number, row.state, row.locator, row.blob, row.removed_by) for row in rows] == [
        (2, "removed", "NOTE-2-a.md", blob(f"{base}:docs/notes/NOTE-2-a.md"), None),
        (4, "removed", "NOTE-4-a.md", read["removed"][4][2], commits["c8"]),
        (5, "removed", "NOTE-5-a.md", read["removed"][5][2], commits["c12"]),
        (6, "removed", "NOTE-6-a.md", read["removed"][6][2], commits["merge"])], rows


def test_ac338_a_cut_history_refuses_the_read_never_reads_it_as_empty(world, tmp_path):
    from tessr.foundation.errors import TesseraError
    from tessr.registries.converge import removed_rows
    from tessr.registries.index import DerivedIndex

    repo, commits = folded(world)
    shallow = world.root / "shallow-folded"
    world.git(world.root, "clone", "-q", "--depth", "1", f"file://{repo}", str(shallow))
    grafted = world.root / "grafted-folded"
    world.git(world.root, "clone", "-q", f"file://{repo}", str(grafted))
    write_lf(grafted / ".git/info/grafts", f"{commits['c12']}\n")
    for clone, reason in ((shallow, "shallow clone lacks"), (grafted, "info/grafts")):
        head = world.git(clone, "rev-parse", "HEAD")
        try:
            removed_rows(Git(clone), DerivedIndex(tmp_path / clone.name, through=(Git(clone),)), notes_registry(), head, set())
        except TesseraError as refusal:
            assert [(found.code, reason in found.message) for found in refusal.diagnostics] == [
                ("E-RESOLVE-SHALLOW", True)], refusal.diagnostics
        else:
            raise AssertionError(f"{clone.name}: the history read did not refuse")


# -- section identity judged from the adoption commit (ADR-6.2, RUL-162.2) --------------------------------------------

LABELLED = """
[registries.notes.document]
kind = "markdown"

[[registries.notes.document.labels]]
on = "heading"
shape = "code"
syntax = "{id}.{label} — "
"""
LABELLED_NOTE = "# NOTE-1 — Note 1\n\n## NOTE-1.D1 — {title}\n\n{body}\n"


def retitled(world, repo: Path, title: str, body: str) -> str:
    """A commit retitling `NOTE-1.D1` to `title` and giving it `body`: a change no rule of UGD-8.3 proves the same
    section across."""
    write_lf(repo / "docs/notes/NOTE-1.md", LABELLED_NOTE.format(title=title, body=body))
    return world.commit_all(repo, f"NOTE-1.D1 retitled {title}")


def labelled_history(world) -> History:
    """AC-338's variant: commit 1 adds `NOTE-1.md` holding `## NOTE-1.D1 — First` and `README.md` citing `NOTE-1.D1`;
    commit 2, before any declaration of `notes`, retitles it `## NOTE-1.D1 — Second` and edits its body; the clone
    stages the declaration of `notes` with the heading rule `"{id}.{label} — "`."""
    remote = world.seeded_remote(REGISTRIES, {"docs/dec/DEC-1.md": "# DEC-1 — First\n\nBody.\n"})
    seeded = world.clone(remote, "seeded")
    assert world.tessr(seeded, "setup", "converge").code == 0
    world.tessr(seeded, "system", "engine", "stop")
    (seeded / "docs/notes").mkdir(parents=True)
    write_lf(seeded / "docs/notes/NOTE-1.md", LABELLED_NOTE.format(title="First", body="The first body."))
    write_lf(seeded / "README.md", "Start with NOTE-1.D1.\n")
    commits = {1: world.commit_all(seeded, "commit 1"),
               2: retitled(world, seeded, "Second", "The second body.")}
    world.git(seeded, "push", "-q", "origin", "main")
    clone = world.clone(remote, "clone")
    world.git(clone, "fetch", "-q", "origin", *FETCH)
    world.write_config(clone, REGISTRIES + NOTES + LABELLED)
    world.git(clone, "add", "-A")
    return History(remote, clone, commits)


def at_path(world, repo: Path, path: str, *argv: str) -> list[tuple[str, str]]:
    judged = world.tessr(repo, "check", *argv, "--json")
    assert judged.code in (0, 1), judged.out + judged.err
    return [(error["code"], error["location"]) for error in judged.json()["errors"]
            if error["location"].startswith(path)]


def at_readme(world, repo: Path, *argv: str) -> list[tuple[str, str]]:
    return at_path(world, repo, "README.md", *argv)


def test_ac338_a_section_renamed_before_the_adoption_resolves_and_one_renamed_after_is_e_cite_identity(world):
    fixture = labelled_history(world)
    clone = fixture.clone
    assert at_readme(world, clone, "--tree", "staged") == [], \
        "in a projection the declaring commit's Judged tree stands for the adoption: resolving, never E-CITE-IDENTITY"
    world.git(clone, "commit", "-q", "-m", "declare notes")
    world.git(clone, "push", "-q", "origin", "main")
    assert world.tessr(clone, "setup", "converge").code == 0
    world.git(clone, "fetch", "-q", "origin", *FETCH)
    ledger = world.git(clone, "rev-parse", "refs/tessera/fetched/origin/notes")
    assert world.ledger_file(clone, ledger, "adopted") is None
    assert at_readme(world, clone, "--tree", "default") == [], \
        "a Citation that resolves at the adoption commit is taken as resolving there"
    assert at_readme(world, clone, "--tree", "HEAD") == []
    third = retitled(world, clone, "Third", "The third body.")
    line, column = line_of(clone, "README.md", "NOTE-1.D1")
    judged = world.tessr(clone, "check", "--tree", "HEAD", "--json")
    found = [error for error in judged.json()["errors"] if error["location"].startswith("README.md")]
    assert [(error["code"], error["location"]) for error in found] == [
        ("E-CITE-IDENTITY", f"README.md:{line}:{column}")], judged.out
    assert found[0]["message"].startswith(f'NOTE-1.D1 cites "Second"; commit {third[:12]} '), found[0]["message"]
    world.tessr(clone, "system", "engine", "stop")


def test_ac338_the_floor_is_the_newest_of_the_identity_baseline_and_the_adoption(world):
    """F, per Registry: A_K, the first commit whose configuration declares it, derived from the configuration's
    history; an identity baseline declared after it governs, one declared before it governs only the registries
    adopted before it; a horizon after it governs too."""
    from dataclasses import replace

    from tessr.engine.service import Service
    from tessr.foundation import gitio
    from tessr.registries.trees import CommitTree

    fixture = labelled_history(world)
    clone, commits = fixture.clone, fixture.commits
    world.git(clone, "commit", "-q", "-m", "declare notes")
    declaring = world.git(clone, "rev-parse", "HEAD")
    world.git(clone, "push", "-q", "origin", "main")
    assert world.tessr(clone, "setup", "converge").code == 0
    world.tessr(clone, "system", "engine", "stop")
    write_lf(clone / "CHANGES.md", "Nothing cites here.\n")
    after = world.commit_all(clone, "a commit after the adoption")
    world.git(clone, "push", "-q", "origin", "main")
    world.git(clone, "fetch", "-q", "origin", *FETCH)
    seeded = world.git(clone, "rev-list", "--max-parents=0", "HEAD")
    service = Service(clone)

    def judged(baseline: str | None, horizon: str | None = None) -> tuple[str | None, str | None, list[str]]:
        service.begin_operation()
        state = replace(service.desired(), baseline=baseline, horizon=horizon)
        tree = CommitTree(service.git, "default", state.coordinate)
        judge = service._citation_judge(state, service._judged_view(state, tree))
        codes = [verdict.diagnostic.code for verdict in judge.judge(tree).verdicts if verdict.diagnostic is not None]
        return judge.floor(tree, state.registries["notes"]), judge.floor(tree, state.registries["dec"]), codes

    assert gitio.serve(lambda: judged(None)) == (declaring, seeded, [])
    assert gitio.serve(lambda: judged(after)) == (after, after, []), \
        "an identity baseline declared after the adoption governs"
    notes_floor, dec_floor, codes = gitio.serve(lambda: judged(commits[1]))
    assert (notes_floor, codes) == (declaring, []), "an identity baseline older than the adoption does not govern it"
    assert dec_floor not in (None, seeded), "it governs the Registry adopted before it"
    assert gitio.serve(lambda: judged(None, after)) == (after, after, []), \
        "a horizon after the adoption governs: an adoption commit behind it is the horizon"


def test_ac338_a_branch_forked_before_the_adoption_enters_at_its_merge(world):
    """A branch forked at commit 1 adds a line citing `NOTE-1.D1`: checked before its merge, at its own tree, resolving;
    merged after a fourth commit retitling the section, the line is judged from the merge, its entry, so the retitle
    before the merge raises nothing, and one after it is `E-CITE-IDENTITY`."""
    fixture = labelled_history(world)
    clone, commits = fixture.clone, fixture.commits
    world.git(clone, "commit", "-q", "-m", "declare notes")
    world.git(clone, "push", "-q", "origin", "main")
    assert world.tessr(clone, "setup", "converge").code == 0
    world.git(clone, "fetch", "-q", "origin", *FETCH)
    world.git(clone, "checkout", "-q", "-b", "early", commits[1])
    write_lf(clone / "EARLY.md", "Early work on NOTE-1.D1.\n")
    world.commit_all(clone, "a line citing NOTE-1.D1, on a branch forked before the adoption")
    early = at_path(world, clone, "EARLY.md", "--tree", "HEAD")
    assert early == [], f"a tree that does not contain the adoption stands for it: {early}"
    world.git(clone, "checkout", "-q", "main")
    retitled(world, clone, "Fourth", "The fourth body.")
    world.git(clone, "merge", "-q", "--no-edit", "--no-ff", "early")
    assert at_path(world, clone, "EARLY.md", "--tree", "HEAD") == [], "the retitle before the merge raises nothing"
    retitled(world, clone, "Fifth", "The fifth body.")
    line, column = line_of(clone, "EARLY.md", "NOTE-1.D1")
    assert at_path(world, clone, "EARLY.md", "--tree", "HEAD") == [("E-CITE-IDENTITY", f"EARLY.md:{line}:{column}")]
    world.tessr(clone, "system", "engine", "stop")


# -- AC-386: the plan lists what the creation records -----------------------------------------------------------------

def test_ac386_adopt_and_converge_plans_list_each_removed_number_the_creation_records(world):
    """On AC-338's fixture, `notes` declared and landed with no Ledger: `adopt --plan docs/notes` prints its adoptions,
    then one `would record` line per number the creation records removed, ascending, the fields separated by tabs; its
    `--json` lists them under `removed`, the commits at 40 hexadecimal digits; `setup converge --plan` lists the same;
    the Ledger `adopt` then writes records exactly those numbers."""
    fixture = history(world)
    clone, commits = fixture.clone, fixture.commits
    landed(world, fixture)
    planned = world.tessr(clone, "adopt", "--plan", "docs/notes")
    assert planned.code == 0, planned.out + planned.err
    lines = planned.out.splitlines()
    records = [f"would record NOTE-13\tdocs/notes/NOTE-13.md\t(removed by {commits[2][:12]}, at ledger creation)",
               f"would record NOTE-108\tdocs/notes/NOTE-108.md\t(removed by {commits[4][:12]}, at ledger creation)"]
    adopted = [index for index, line in enumerate(lines) if line.startswith("would adopt NOTE-")]
    assert [lines[index].split("\t")[0] for index in adopted] == ["would adopt NOTE-1", "would adopt NOTE-2"], lines
    assert lines[adopted[-1] + 1:adopted[-1] + 3] == records, planned.out
    removed = [{"id": "NOTE-13", "commit": commits[2], "path": "docs/notes/NOTE-13.md"},
               {"id": "NOTE-108", "commit": commits[4], "path": "docs/notes/NOTE-108.md"}]
    assert world.tessr(clone, "adopt", "--plan", "docs/notes", "--json").json()["removed"] == removed
    converging = world.tessr(clone, "setup", "converge", "--plan")
    assert all(line in converging.out.splitlines() for line in records), converging.out
    assert world.tessr(clone, "setup", "converge", "--plan", "--json").json()["removed"] == removed
    assert world.tessr(clone, "adopt", "docs/notes").code == 0
    ledger = world.remote_refs(fixture.remote)["refs/tessera/alloc/notes"]
    recorded = [line.split("\t")[0] for line in world.ledger_file(clone, ledger, "entries").splitlines()
                if line.split("\t")[1] == "removed"]
    assert recorded == ["13", "108"], recorded
    world.tessr(clone, "system", "engine", "stop")
