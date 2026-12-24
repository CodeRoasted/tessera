"""AC-460, AC-461, AC-462: no number is granted twice through a fork, a clear followed by a reinstall, or a clear on a
team (ADR-2.2, ADR-13.2, ADR-34.2.6). Every remote is a local bare repository.

`upstream`: a remote declaring `adr` with `DOC-1` in the commit D that declares it, `DOC-2` minted and landed after
D, and `DOC-3` minted in clone A and never committed."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from support.question import at_a_console
from support.recovery import first_run
from support.view import ok
from support.world import run_bounded
from support.world import write_lf as _write_lf

REGISTRIES = """\
schema = 15

[project]
name = "acme"

[registries.adr]
prefix = "DOC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/doc"
"""
ABSENT_NEXT = ("git remote rename origin fork && git remote add origin <the URL of the repository you forked> && "
               "git fetch origin && git remote set-head origin --auto && tessr system fetch")


def write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    _write_lf(path, text)


def upstream(world) -> tuple[Path, Path, str]:
    """The upstream remote, clone A, and D, the commit that declares `adr` with `DOC-1`."""
    remote = world.seeded_remote(REGISTRIES, {"docs/doc/DOC-1.md": "# DOC-1 — One\n\nBody.\n"})
    a = world.clone(remote, "a")
    declared = world.git(a, "rev-parse", "HEAD")
    ok(world.tessr(a, "setup", "converge"), "converge in A")
    ok(world.tessr(a, "mint", "adr", "Two"), "mint DOC-2")
    world.commit_all(a, "DOC-2")
    world.git(a, "push", "-q", "origin", "main")
    ok(world.tessr(a, "mint", "adr", "Three"), "mint DOC-3, never committed")
    return remote, a, declared


def forked(world, remote: Path, name: str = "f") -> Path:
    """A clone of a fork made by `git clone --bare` of `remote`, which holds no ref under refs/tessera/."""
    fork = world.root / f"{name}-fork.git"
    world.git(world.root, "clone", "-q", "--bare", str(remote), str(fork))
    assert world.git(fork, "for-each-ref", "refs/tessera/") == ""
    return world.clone(fork, name)


def unanswered(world, repo: Path) -> dict[str, str]:
    """The environment of a shell with no terminal, `tessr` being this build: nobody answers a question there."""
    shim = repo.parent / "tessr-bin"
    if not (shim / "tessr").exists():
        shim.mkdir(exist_ok=True)
        write_lf(shim / "tessr", f'#!/bin/sh\nexec "{sys.executable}" -m tessr "$@"\n')
        os.chmod(shim / "tessr", 0o755)
    return {**world.env, "PATH": f"{shim}{os.pathsep}{world.env.get('PATH', os.environ['PATH'])}"}


def run(world, repo: Path, line: str) -> None:
    """`line`, a command a `next:` names, run as printed through `sh` with no terminal."""
    ran = run_bounded(["sh", "-c", line], cwd=repo, env=unanswered(world, repo), capture_output=True, encoding="utf-8")
    assert ran.returncode == 0, f"{line}: exit {ran.returncode}\n{ran.stdout}{ran.stderr}"


def test_ac460_a_clone_of_a_fork_refuses_before_it_grants_and_its_next_brings_the_ledgers(world):
    remote, a, declared = upstream(world)
    added = world.git(a, "rev-parse", "HEAD")
    f = forked(world, remote)
    before = (world.git(f, "for-each-ref"), world.git(f, "status", "--porcelain"))
    refused = world.tessr(f, "mint", "adr", "Three")
    assert (refused.code, refused.err.splitlines()) == (1, [
        f"tessr: error[E-ALLOC-ABSENT]: refs/tessera/alloc/adr: origin holds no ledger of registry adr, though the "
        f"default branch added DOC-2 at {added[:12]} after declaring the registry at {declared[:12]}: a ledger granted "
        "it on another remote, as a fork's upstream holds its ledgers, and a new ledger would grant again every number "
        "granted there and never landed; if origin is no fork, tessr explain E-ALLOC-ABSENT gives the other ways out; "
        "expected the ledger that granted DOC-2, found no ref of registry adr on "
        "origin.", f"  next: {ABSENT_NEXT}"]), refused.err
    drafted = ok(world.tessr(f, "mint", "adr", "--provisional", "For sync", "--json"), "a draft, for sync").json()["path"]
    for argv in (("setup", "converge"), ("sync",)):
        again = world.tessr(f, *argv)
        assert again.code == 1 and "error[E-ALLOC-ABSENT]" in again.err, (argv, again.out, again.err)
    (f / drafted).unlink()
    write_lf(f / "docs/doc/DOC-9-new.md", "# New\n\nBody.\n")
    adopted = world.tessr(f, "adopt", "docs/doc/DOC-9-new.md")
    assert adopted.code == 1 and "error[E-ALLOC-ABSENT]" in adopted.err, adopted.err
    (f / "docs/doc/DOC-9-new.md").unlink()
    assert (world.git(f, "for-each-ref"), world.git(f, "status", "--porcelain")) == before, "a refusal wrote"
    going = world.tessr(f, "init")
    lines = (going.err + going.out).splitlines()
    told = [line.replace("error[E-ALLOC-ABSENT]", "notice[ledger]", 1) for line in refused.err.splitlines()]
    at = lines.index(told[0])
    assert (going.code, lines[at + 1], lines.count(told[0])) == (0, told[1], 1), going.out + going.err
    assert (f / ".git/hooks/pre-commit").is_file() and world.git(f.parent / "f-fork.git", "for-each-ref", "refs/tessera") == ""
    explained = " ".join(world.tessr(f, "explain", "E-ALLOC-ABSENT").out.split())
    after = explained[explained.index(ABSENT_NEXT) + len(ABSENT_NEXT):]
    places = [after.find(named) for named in ("git push fork <branch>", "tessr draft start", "tessr system fetch",
                                              "tessr setup converge --help")]
    assert -1 not in places and places == sorted(places), (places, explained)
    assert "--new-ledger" not in explained, explained
    assert ok(world.tessr(f, "mint", "adr", "--provisional", "Three", "--json"), "provisional").json()["provisional"]
    run(world, f, ABSENT_NEXT.replace("<the URL of the repository you forked>", remote.as_posix()))  # `\\` is sh's escape
    assert "adr" in world.tessr(f, "status").out and world.git(f, "rev-parse", "--abbrev-ref", "@{u}") == "fork/main"
    held = world.tessr(f, "check", "--json")
    assert (held.code, held.json()["errors"]) == (1, []), "check once the remote holds the ledgers: the draft alone is " \
        f"unfinished, which a commit refuses: {held.out}"
    assert ok(world.tessr(f, "mint", "adr", "Four", "--json"), "mint on the upstream's ledger").json()["id"] == "DOC-4"


def test_ac460_a_remote_of_the_clone_that_holds_the_ledger_is_named_and_new_ledger_starts_one_with_its_notice(world):
    remote, _, _ = upstream(world)
    f = forked(world, remote)
    world.git(f, "remote", "add", "zzz", str(world.root / "nowhere.git"))
    world.git(f, "remote", "add", "upstream", str(remote))
    refused = world.tessr(f, "mint", "adr", "Three")
    assert refused.err.splitlines()[-1] == ("  next: git remote rename origin fork && git remote rename upstream origin "
                                            "&& tessr system fetch"), refused.err
    g = forked(world, remote, "g")
    created = ok(world.tessr(g, "setup", "converge", "--new-ledger", "adr"), "--new-ledger")
    assert created.out.splitlines()[:2] == [
        "created ledger adr refs/tessera/alloc/adr",
        "tessr: notice[ledger]: adr: a new ledger, though DOC-2 was granted elsewhere: a number granted there and never "
        "landed may be granted again"], created.out
    assert ok(world.tessr(g, "mint", "adr", "Three", "--json"), "mint on the fork's ledger").json()["id"] == "DOC-3"


def test_ac460_a_ledger_deleted_by_hand_is_refused_in_a_fresh_clone_and_a_regression_in_the_one_that_saw_it(world):
    remote, a, _ = upstream(world)
    ok(world.tessr(a, "mint", "adr", "Four"), "mint DOC-4")
    world.commit_all(a, "DOC-3 and DOC-4")
    world.git(a, "push", "-q", "origin", "main")
    world.git(remote, "update-ref", "-d", "refs/tessera/alloc/adr")
    fresh = world.clone(remote, "fresh")
    refused = world.tessr(fresh, "mint", "adr", "Five")
    assert "error[E-ALLOC-ABSENT]" in refused.err and "added DOC-4 at" in refused.err, refused.err
    regressed = world.tessr(a, "mint", "adr", "Five")
    assert "error[E-ALLOC-REGRESSION]" in regressed.err and "git push" not in regressed.err, regressed.err
    assert regressed.err.rstrip().endswith("at a terminal: tessr setup converge"), regressed.err


def test_ac460_in_local_mode_a_second_clone_refuses_and_names_the_clone_that_holds_the_ledgers(world):
    repo = world.repo("local")
    world.write_config(repo, REGISTRIES, remote="")
    write_lf(repo / "docs/doc/DOC-1.md", "# DOC-1 — One\n\nBody.\n")
    world.commit_all(repo, "configuration and DOC-1")
    ok(world.tessr(repo, "setup", "converge"), "converge")
    ok(world.tessr(repo, "mint", "adr", "Two"), "mint DOC-2")
    world.commit_all(repo, "DOC-2")
    second = world.root / "second"
    world.git(world.root, "clone", "-q", str(repo), str(second))
    refused = world.tessr(second, "mint", "adr", "Three")
    assert "this clone holds no ledger of registry adr" in refused.err and \
        "found no ref of registry adr in this clone" in refused.err, refused.err
    assert "if no clone holds them, tessr explain E-ALLOC-ABSENT gives the other ways out" in refused.err, refused.err
    assert refused.err.splitlines()[-1] == "  next: work in the clone that holds this repository's ledgers", refused.err


MISSING = ("tessr: notice[ledger]: adr: this clone holds no ledger of adr, though DOC-2 landed after its declaration: this "
           "answer reads the files alone, where a retired entry reads as bound\n  next: fetch the ledgers: tessr system "
           "fetch; if this notice stays: tessr explain E-ALLOC-ABSENT\n")
JUDGES = [("check",), ("check", "--tree", "default"), ("check", "--tree", "staged"), ("system", "pre-commit"), ("status",)]
NOTES = """
[registries.notes]
prefix = "NOT"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""


def judged(world, repo: Path, *argv: str) -> tuple[int, str]:
    """`tessr <argv>` as nobody's harness runs it: the commit hook's own command prints its refusal on its output."""
    done = run_bounded([sys.executable, "-m", "tessr", *argv], cwd=repo, env=world.env, capture_output=True,
                       encoding="utf-8", stdin=subprocess.DEVNULL)
    return done.returncode, done.stdout + done.stderr


@pytest.mark.parametrize("state", ["a-fork", "the-ledger-deleted", "beside-another-ledger"])
def test_a_judgement_with_a_ledger_missing_passes_and_says_what_it_could_not_read(world, state):
    # refs: AC-460
    remote, a, _ = upstream(world)
    if state == "beside-another-ledger":
        with (a / ".tessera/registries.toml").open("a", encoding="utf-8", newline="\n") as config:
            config.write(NOTES)
        (a / "docs/doc/DOC-3.md").unlink()
        world.commit_all(a, "notes")
        world.git(a, "push", "-q", "origin", "main")
        ok(world.tessr(a, "setup", "converge"), "converge notes")
    commit = world.git(a, "log", "-1", "--format=%H", "origin/main", "--", "docs/doc/DOC-2.md")
    if state == "a-fork":
        clone = forked(world, remote)
    else:
        world.git(remote, "update-ref", "-d", "refs/tessera/alloc/adr")
        clone = world.clone(remote, "fresh")
    write_lf(clone / "README.md", "Something staged, or the hook has nothing to judge.\n")
    world.git(clone, "add", "README.md")
    said = {" ".join(argv): judged(world, clone, *argv) for argv in JUDGES}
    assert {told: (code, text.count(MISSING), text.count("notice[ledger]")) for told, (code, text) in said.items()} == \
        dict.fromkeys(said, (0, 1, 1)), said
    entry = [{"registry": "adr", "landed": "DOC-2", "commit": commit}]
    for verb in ("check", "status"):
        assert ok(world.tessr(clone, verb, "--json"), verb).json()["missing"] == entry, verb
    assert ok(world.tessr(clone, "resolve", "DOC-2", "--json"), "resolve").json()["state"] == "bound"
    write_lf(clone / "NOTES.md", "See DOC-3.\n")
    world.git(clone, "add", "NOTES.md")
    checked = world.tessr(clone, "check", "--json")
    [error] = checked.json()["errors"]
    minted = world.tessr(clone, "mint", "adr", "x").err.splitlines()[-1].removeprefix("  next: ")
    assert (checked.code, error["code"], error["next"]) == (2, "E-CHECK-LEDGER", minted), checked.out
    assert minted == ABSENT_NEXT


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="status, which fetches nothing, tells a clone that fetched "
                   "no Ledger to rename its remote; the mark goes with the repair")
def test_in_a_fork_the_fetch_that_status_names_ends_on_the_way_to_the_ledgers(world):
    # refs: AC-460, ADR-2.2
    """`status` fetches nothing, so it cannot tell the fork from a clone that lacks a fetch; the check after the fetch
    can, and never names that fetch again."""
    remote, _, _ = upstream(world)
    f = forked(world, remote)
    write_lf(f / "NOTES.md", "See DOC-3.\n")
    world.commit_all(f, "a text that cites it")
    world.git(f, "push", "-q", "origin", "main")
    status = world.tessr(f, "status")
    line = status.out.splitlines()[-1]
    assert line == "next: tessr system fetch && tessr check", status.out + status.err
    ran = run_bounded(["sh", "-c", line.removeprefix("next: ")], cwd=f, env=unanswered(world, f), capture_output=True,
                      encoding="utf-8")
    assert ran.returncode == 2 and "error[E-CHECK-LEDGER]" in ran.stderr, ran.stdout + ran.stderr
    named = [line.strip().removeprefix("next: ") for line in ran.stderr.splitlines() if line.strip().startswith("next: ")]
    assert ABSENT_NEXT in named and not any("tessr check" in following for following in named), ran.stderr


def test_in_a_fork_a_read_in_a_shell_answers_from_the_files_after_its_own_fetch(world):
    # refs: AC-460, AC-560, ADR-22.2.5
    remote, _, _ = upstream(world)
    f = forked(world, remote)
    assert ok(world.tessr(f, "brief", "DOC-2", "--json"), "brief").json()["node"]["address"] == "DOC-2"
    assert ok(world.tessr(f, "resolve", "DOC-1", "--json"), "resolve").json()["state"] == "bound"
    found = world.tessr(f, "find", "adr", "--json")
    if found.code != 0:
        run(world, f, found.json()["error"]["next"])


def test_a_judgement_says_nothing_of_a_ledger_that_no_landed_number_shows_missing(world):
    # refs: AC-460
    remote = world.seeded_remote(REGISTRIES, {"docs/doc/DOC-1.md": "# DOC-1 — One\n"}, started=False)
    clone = world.clone(remote, "early")
    write_lf(clone / "README.md", "Something staged.\n")
    world.git(clone, "add", "README.md")
    for argv in JUDGES:
        code, text = judged(world, clone, *argv)
        assert code == 0 and "notice[ledger]" not in text, (argv, text)
    for verb in ("check", "status"):
        assert "missing" not in ok(world.tessr(clone, verb, "--json"), verb).json(), verb


def test_a_sync_with_nothing_drafted_in_a_fork_writes_nothing_and_is_not_refused(world):
    # refs: AC-460
    remote, _, _ = upstream(world)
    f = forked(world, remote)
    fork = world.root / "f-fork.git"
    before = (world.git(fork, "for-each-ref"), world.git(remote, "for-each-ref"), world.git(f, "status", "--porcelain"))
    for argv in (("sync",), ("sync", "--plan")):
        ok(world.tessr(f, *argv), " ".join(argv))
    ok(world.tessr(f, "mint", "adr", "--provisional", "Drafted"), "a draft")
    for argv in (("sync",), ("sync", "--plan")):
        refused = world.tessr(f, *argv)
        assert refused.code == 1 and "error[E-ALLOC-ABSENT]" in refused.err and ABSENT_NEXT in refused.err, refused.err
    for path in (f / "docs/doc").glob("*draft*"):
        path.unlink()
    assert (world.git(fork, "for-each-ref"), world.git(remote, "for-each-ref"), world.git(f, "status", "--porcelain")) == before


IN_ONE_FILE = """\
schema = 15

[project]
name = "acme"

[registries.adr]
prefix = "DOC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "file"
path = "docs/decisions.md"

[registries.adr.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"
"""


@pytest.mark.parametrize("known", [False, True], ids=["the-fork-alone", "upstream-known"])
@pytest.mark.parametrize("kind", ["directory", "file"])
def test_a_shallow_clone_is_refused_for_its_history_before_anybody_is_asked(world, kind, known):
    # refs: AC-460, AC-627
    """DOC-2 landed after the declaration, in a commit that a clone of depth 1 cannot tell from it: read as history
    that shows nothing, it lets a `y` start a second Ledger."""
    path = "docs/decisions.md" if kind == "file" else "docs/doc/DOC-1.md"
    one = "# Decisions\n\n## DOC-1 — One\n\nBody.\n" if kind == "file" else "# DOC-1 — One\n"
    remote = world.seeded_remote(IN_ONE_FILE if kind == "file" else REGISTRIES, {path: one})
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    ok(world.tessr(a, "mint", "adr", "Two"), "DOC-2")
    world.commit_all(a, "DOC-2")
    world.git(a, "push", "-q", "origin", "main")
    fork = world.root / "fork.git"
    world.git(world.root, "clone", "-q", "--bare", str(remote), str(fork))
    clone = world.root / "shallow"
    world.git(world.root, "clone", "-q", "--depth", "1", fork.as_uri(), str(clone))
    world.clones.append(clone)
    if known:
        world.git(clone, "remote", "add", "upstream", str(remote))
    new = "docs/doc/new.md"
    if kind == "directory":
        write_lf(clone / new, "# New\n")
    before = world.git(fork, "for-each-ref")
    commands = [("mint", "adr", "Three"), ("mint", "adr", "Three", "--plan"), ("setup", "converge"),
                ("setup", "converge", "--plan"), ("setup", "converge", "--new-ledger", "adr"),
                *([("adopt", new), ("adopt", new, "--plan")] if kind == "directory" else [])]
    for argv in commands:
        for told in (world.tessr(clone, *argv), at_a_console(world, clone, *argv, typed="y\n")):
            said = told.err + told.out
            assert told.code == 2 and "error[E-RESOLVE-SHALLOW]: refs/tessera/alloc/adr: " in said, (argv, said)
            assert said.rstrip().endswith("next: git fetch --unshallow"), (argv, said)
            assert "[y/N]" not in said and world.git(fork, "for-each-ref") == before, (argv, said)
    for told in (world.tessr(clone, "init"), at_a_console(world, clone, "init", typed="y\n")):
        said = told.err + told.out
        assert told.code == 0 and "[y/N]" not in said, said
        assert said.count("tessr: notice[ledger]: refs/tessera/alloc/adr: ") == 1, said
        assert said.count("next: git fetch --unshallow\n") == 1, said
    assert (clone / ".git/hooks/pre-commit").is_file()
    assert world.git(fork, "for-each-ref") == before, "a second Ledger was started"
    world.git(clone, "fetch", "-q", "--unshallow")
    full = world.tessr(clone, "mint", "adr", "Three")
    assert full.code == 1 and "error[E-ALLOC-ABSENT]" in full.err and "added DOC-2 at" in full.err, full.err


def test_ac460_no_refusal_where_no_ledger_granted_a_number_since_the_declaration(world):
    for name, files, separate in (("before", {"docs/doc/DOC-1.md": "# DOC-1 — One\n"}, True),
                                  ("together", {"docs/doc/DOC-1.md": "# DOC-1 — One\n"}, False),
                                  ("empty", {}, False)):
        repo = world.repo(name)
        if separate:
            for rel, text in files.items():
                write_lf(repo / rel, text)
            world.commit_all(repo, "documents first")
        world.write_config(repo, REGISTRIES, remote="")
        for rel, text in ({} if separate else files).items():
            write_lf(repo / rel, text)
        (repo / "docs/doc").mkdir(parents=True, exist_ok=True)
        world.commit_all(repo, "configuration")
        converged = world.tessr(repo, "setup", "converge")
        assert converged.code == 0 and "notice[ledger]" not in converged.out, (name, converged.out, converged.err)
    remote = world.seeded_remote(REGISTRIES, {"docs/doc/DOC-1.md": "# DOC-1 — One\n"})
    f = forked(world, remote, "early")
    world.first_ledgers(f, "adr")  # a copy, whose Ledger this world gives no word for
    assert world.tessr(f, "mint", "adr", "Two", "--json").json()["id"] == "DOC-2", "a fork before any number landed"


def cleared(world, repo: Path) -> None:
    """Both runs of the clear (ADR-13.2), each confirmed as its plan asks, the first's `next:` run as printed."""
    plan = ok(world.tessr(repo, "setup", "clear", "--plan", "--json"), "first plan").json()
    first = ok(world.tessr(repo, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"]), "first")
    run(world, repo, next(line for line in first.out.splitlines() if line.startswith("next: "))[len("next: "):])
    plan = ok(world.tessr(repo, "setup", "clear", "--plan", "--json"), "second plan").json()
    ok(world.tessr(repo, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"]), "second")


def reinstalled(world, repo: Path, config: str) -> str:
    write_lf(repo / ".tessera/registries.toml", config)
    world.commit_all(repo, "reinstall")
    world.git(repo, "push", "-q", "origin", "main")
    return ok(world.tessr(repo, "setup", "converge"), "the reinstall converges").out


def test_ac461_a_clear_records_each_prefixs_counter_and_a_reinstall_grants_above_it(world):
    remote, a, _ = upstream(world)
    b = world.clone(remote, "b")
    config = (a / ".tessera/registries.toml").read_text("utf-8")
    for path in a.glob("docs/doc/DOC-3*.md"):
        path.unlink()
    plan_first = ok(world.tessr(a, "setup", "clear", "--plan", "--json"), "first plan").json()
    first = ok(world.tessr(a, "setup", "clear", "--confirm", "acme", "--digest", plan_first["digest"]), "first run")
    run(world, a, next(line for line in first.out.splitlines() if line.startswith("next: "))[len("next: "):])
    text = ok(world.tessr(a, "setup", "clear", "--plan"), "the second plan").out
    assert any(line.endswith("recording no horizon and the counter DOC 3") for line in text.splitlines()), text
    assert ("DOC-3 pending, its file never on main: the number stays taken; once its file lands after a reinstall: "
            "tessr adopt docs/doc/DOC-3.md --plan") in text.splitlines(), text
    plan = ok(world.tessr(a, "setup", "clear", "--plan", "--json"), "the second plan").json()
    ok(world.tessr(a, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"]), "the second run")
    witness = world.git(remote, "rev-parse", "refs/tessera/cleared")
    read = plan["read"]
    assert world.ledger_file(remote, witness, "counters") == f"DOC\t3\t{read}\n"
    assert "created ledger adr refs/tessera/alloc/adr, counter 3 from refs/tessera/cleared" in reinstalled(
        world, a, config).splitlines()
    assert ok(world.tessr(a, "mint", "adr", "Four", "--json"), "mint after the reinstall").json()["id"] == "DOC-4"
    world.git(b, "pull", "-q", "--ff-only")
    write_lf(b / "docs/doc/DOC-3.md", "# DOC-3 — Three\n\nBody.\n")
    world.commit_all(b, "B lands DOC-3")
    world.git(b, "push", "-q", "origin", "main")
    world.git(a, "pull", "-q", "--ff-only")
    adopted = ok(world.tessr(a, "adopt", "docs/doc/DOC-3.md", "--json"), "adopt").json()
    assert [item["id"] for registry in adopted["registries"] for item in registry["adopted"]] == ["DOC-3"], adopted


def test_ac461_a_reinstall_names_where_a_counter_of_one_comes_from(world):
    # refs: AC-461
    a = world.clone(world.seeded_remote(REGISTRIES, {"docs/readme.md": "# Acme\n"}), "a")
    minted = ok(world.tessr(a, "mint", "adr", "One", "--json"), "mint DOC-1, never committed").json()
    (a / minted["path"]).unlink()
    config = (a / ".tessera/registries.toml").read_text("utf-8")
    cleared(world, a)
    assert "created ledger adr refs/tessera/alloc/adr, counter 1 from refs/tessera/cleared" in reinstalled(
        world, a, config).splitlines()


def test_ac461_a_ledger_that_only_recorded_a_new_prefix_adds_no_counter(world):
    # refs: AC-461
    """The prefix change is the Ledger's second commit, and no number was granted: the witness holds no counter."""
    remote = world.seeded_remote(REGISTRIES, {"docs/readme.md": "# Acme\n"})
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    reinstalled(world, a, (a / ".tessera/registries.toml").read_text("utf-8").replace('"DOC"', '"MEMO"'))
    assert world.git(remote, "rev-list", "--count", "refs/tessera/alloc/adr") == "2", "the prefix is a second commit"
    cleared(world, a)
    assert not world.ledger_file(remote, "refs/tessera/cleared", "counters")


def test_ac461_a_horizon_moved_to_the_clears_commit_frees_the_counter(world):
    remote, a, _ = upstream(world)
    config = (a / ".tessera/registries.toml").read_text("utf-8")
    for path in a.glob("docs/doc/DOC-3*.md"):
        path.unlink()
    plan = ok(world.tessr(a, "setup", "clear", "--plan", "--json"), "first plan").json()
    first = ok(world.tessr(a, "setup", "clear", "--confirm", "acme", "--digest", plan["digest"]), "first run")
    run(world, a, next(line for line in first.out.splitlines() if line.startswith("next: "))[len("next: "):])
    plan = ok(world.tessr(a, "setup", "clear", "--plan", "--json"), "second plan").json()
    second = ok(world.tessr(a, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"]), "second")
    free = second.out.splitlines()[-1]
    assert free == ("to free these numbers when Tessera is installed again, once tessr init has drafted its "
                    f"configuration: tessr setup horizon {plan['read']}"), second.out
    write_lf(a / ".tessera/registries.toml", config)
    run(world, a, free.split(": ", 1)[1])
    assert f'start = "{plan["read"]}"' in (a / ".tessera/registries.toml").read_text("utf-8")
    world.commit_all(a, "reinstall at the clear's commit")
    world.git(a, "push", "-q", "origin", "main")
    converged = ok(world.tessr(a, "setup", "converge"), "converge").out
    assert "from refs/tessera/cleared" not in converged, converged
    assert ok(world.tessr(a, "mint", "adr", "Again", "--json"), "mint").json()["id"] == "DOC-3", \
        "the next number the history alone gives, above DOC-1 and DOC-2"


def test_a_horizon_moved_past_the_clears_commit_frees_the_counter(world):
    # refs: AC-461, ADR-13.2
    remote, a, _ = upstream(world)
    config = (a / ".tessera/registries.toml").read_text("utf-8")
    for path in a.glob("docs/doc/DOC-3*.md"):
        path.unlink()
    cleared(world, a)
    [read] = [line.split("\t")[2] for line in (world.ledger_file(remote, "refs/tessera/cleared", "counters") or "")
              .splitlines()]
    write_lf(a / "docs/later.md", "# Later\n")
    later = world.commit_all(a, "work after the clear")
    world.git(a, "push", "-q", "origin", "main")
    assert world.git(a, "rev-list", "--count", f"{read}..{later}") != "0", "the start must stand after the clear's read"
    write_lf(a / ".tessera/registries.toml", config)
    ok(world.tessr(a, "setup", "horizon", later), "the horizon at the later commit")
    converged = reinstalled(world, a, (a / ".tessera/registries.toml").read_text("utf-8"))
    assert "from refs/tessera/cleared" not in converged, converged
    assert ok(world.tessr(a, "mint", "adr", "Again", "--json"), "mint").json()["id"] == "DOC-3", \
        "the next number the history alone gives, above DOC-1 and DOC-2"


def test_ac461_a_malformed_counters_line_makes_the_commit_no_witness(world):
    from tessr.foundation.gitio import Git
    from tessr.registries import ledger

    repo = world.repo("witness")
    git = Git(repo)
    good = ledger.build_cleared(git, (), None, None, (("DOC", 3, "a" * 40), ("PLN", 12, "b" * 40)))
    good.write(git)
    assert ledger.read_cleared(git, good.commit).counters == (("DOC", 3, "a" * 40), ("PLN", 12, "b" * 40))
    assert world.git(repo, "cat-file", "-p", f"{good.commit}:counters") == f"DOC\t3\t{'a' * 40}\nPLN\t12\t{'b' * 40}"
    def fed(*argv: str, text: str) -> str:
        """git's plumbing, run by the test: `mktree` and `commit-tree` are no subcommand Tessera runs."""
        proc = run_bounded(["git", *argv], cwd=repo, env=world.env, input=text.encode("utf-8"), capture_output=True)
        assert proc.returncode == 0, f"git {' '.join(argv)}: {proc.stderr!r}"
        return proc.stdout.decode("utf-8").strip()

    empty = fed("hash-object", "-w", "--stdin", text="")
    for line in ("DOC\t3\n", "DOC\tthree\t" + "a" * 40 + "\n", "adr\t3\t" + "a" * 40 + "\n"):
        blob = fed("hash-object", "-w", "--stdin", text=line)
        tree = fed("mktree", text=f"100644 blob {empty}\tcleared\n100644 blob {blob}\tcounters\n")
        commit = fed("commit-tree", tree, "-m", "Clear Tessera", text="")
        assert ledger.read_cleared(git, commit) is None, line
    again = ledger.merged_counters(ledger.read_cleared(git, good.commit), {"DOC": 4}, "c" * 40)
    assert sorted(again) == [("DOC", 4, "c" * 40), ("PLN", 12, "b" * 40)], again
    lower = ledger.merged_counters(ledger.read_cleared(git, good.commit), {"DOC": 2}, "c" * 40)
    assert sorted(lower) == [("DOC", 3, "c" * 40), ("PLN", 12, "b" * 40)], "a counter never decreases"


def test_ac462_the_first_run_moves_nothing_on_the_remote_and_a_mint_meanwhile_grants_on_the_ledger_that_stands(world):
    remote, a, _ = upstream(world)
    b = world.clone(remote, "b")
    for path in a.glob("docs/doc/DOC-3*.md"):
        path.unlink()
    before = world.remote_refs(remote)
    plan = ok(world.tessr(a, "setup", "clear", "--plan", "--json"), "first plan").json()
    assert all("horizon" not in line for line in world.tessr(a, "setup", "clear", "--plan").out.splitlines()
               if line.startswith("to also free"))
    first = ok(world.tessr(a, "setup", "clear", "--confirm", "acme", "--digest", plan["digest"]), "first run")
    assert world.remote_refs(remote) == before and (a / ".git/tessera").is_dir()
    assert first.out.splitlines()[-2:] == [
        "if this clear was a mistake: git restore --staged --worktree . && tessr setup hooks",
        'next: git commit -m "Clear Tessera" && git push origin main && tessr setup clear --plan'], first.out
    world.git(a, "commit", "-q", "-m", "Clear Tessera")
    between = world.tessr(a, "setup", "clear", "--plan")
    assert (between.code, between.out.strip()) == (0, "nothing to clear until main declares no registry: the commit "
                                                      "that removes .tessera/ has not landed"), between.out
    assert ok(world.tessr(b, "mint", "adr", "Seven", "--json"), "mint in B").json()["id"] == "DOC-4"
    world.git(a, "push", "-q", "origin", "main")
    plan = ok(world.tessr(a, "setup", "clear", "--plan", "--json"), "second plan").json()
    ok(world.tessr(b, "mint", "adr", "Eight", "--json"), "a mint between the second plan's read and its push")
    moved = world.tessr(a, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"], "--json")
    assert moved.code != 0 and moved.json()["error"]["code"] in ("E-CLEAR-MOVED", "E-ALLOC-REMOTE"), moved.out
    assert world.git(remote, "rev-parse", "refs/tessera/alloc/adr") != "", "the lease deleted nothing"
    assert json.loads((b / ".git/tessera/high-water.json").read_text("utf-8"))["adr"]["counter"] == 5


def test_ac462_the_second_run_reads_the_configured_remote_never_a_mirror_ahead_of_it(world):
    # refs: AC-462
    """The horizon the second run prints is the commit it read, `origin/main`, though the clone also holds the remote
    `backup`, before `origin` in name order, whose `main` holds one commit more."""
    remote, a, _ = upstream(world)
    for path in a.glob("docs/doc/DOC-3*.md"):
        path.unlink()
    first_run(world, a, remote)
    landed = world.git(a, "rev-parse", "origin/main")
    mirror = world.bare("mirror.git")
    world.git(a, "remote", "add", "backup", str(mirror))
    world.git(a, "commit", "-q", "--allow-empty", "--no-verify", "-m", "only on the mirror")
    world.git(a, "push", "-q", "backup", "main")
    world.record_default(a, mirror, name="backup")
    plan = ok(world.tessr(a, "setup", "clear", "--plan", "--json"), "the second plan").json()
    second = ok(world.tessr(a, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"]), "second")
    assert second.out.splitlines()[-1].endswith(f": tessr setup horizon {landed}"), second.out


def test_ac460_a_reinstall_with_a_colleagues_number_landed_at_the_clears_counter_is_not_refused(world):
    """AC-460's no-refusal clause: the clear's witness records `DOC 3`, B's `DOC-3` lands after the reinstall's
    configuration and before its first convergence, at the counter: the counter explains it, so the Ledger is created
    with no refusal and no notice."""
    remote, a, _ = upstream(world)
    b = world.clone(remote, "b")
    world.git(b, "fetch", "-q", "origin")
    pending = (a / "docs/doc").glob("DOC-3*.md")
    written = {path.name: path.read_text("utf-8") for path in pending}
    for name in written:
        (a / "docs/doc" / name).unlink()
    config = (a / ".tessera/registries.toml").read_text("utf-8")
    cleared(world, a)
    write_lf(a / ".tessera/registries.toml", config)
    world.commit_all(a, "reinstall")
    world.git(a, "push", "-q", "origin", "main")
    world.git(b, "pull", "-q", "--ff-only")
    for name, text in written.items():
        write_lf(b / "docs/doc" / name, text)
    world.commit_all(b, "B lands DOC-3 at the counter")
    world.git(b, "push", "-q", "origin", "main")
    world.git(a, "pull", "-q", "--ff-only")
    converged = world.tessr(a, "setup", "converge")
    assert converged.code == 0 and "notice[ledger]" not in converged.out, converged.out + converged.err
    assert ok(world.tessr(a, "mint", "adr", "Four", "--json"), "mint").json()["id"] == "DOC-4"


def test_ac462_in_local_mode_a_branch_off_the_default_branch_is_never_read_as_its_second_run(world):
    """The second run reads the configuration the default branch removed: a branch made from that commit, checked out,
    is no default branch, and its plan never deletes the ledgers."""
    repo = world.repo("local-branch")
    world.write_config(repo, REGISTRIES, remote="")
    write_lf(repo / "docs/doc/DOC-1.md", "# DOC-1 — One\n\nBody.\n")
    world.commit_all(repo, "configuration and DOC-1")
    ok(world.tessr(repo, "setup", "converge"), "converge")
    plan = ok(world.tessr(repo, "setup", "clear", "--plan", "--json"), "first plan").json()
    ok(world.tessr(repo, "setup", "clear", "--confirm", "acme", "--digest", plan["digest"]), "first run")
    world.git(repo, "commit", "-q", "-m", "Clear Tessera")
    world.git(repo, "checkout", "-q", "-b", "work")
    plan = ok(world.tessr(repo, "setup", "clear", "--plan", "--json"), "a plan on the branch").json()
    assert plan["phase"] != "ledgers" and plan["witness"] is None, plan
    world.git(repo, "checkout", "-q", "main")
    assert ok(world.tessr(repo, "setup", "clear", "--plan", "--json"), "the plan on main").json()["phase"] == "ledgers"


UNSEEN = [pytest.param("no number landed", id="no-number-landed-since-the-declaration"),
          pytest.param("behind the horizon", id="a-landed-number-behind-the-horizon"),
          pytest.param("a number landed", id="a-landed-number-the-evidence-reads")]


@pytest.mark.parametrize("state", UNSEEN)
def test_the_next_of_a_check_never_starts_a_second_ledger_for_a_number_granted_elsewhere(world, state):
    # refs: AC-627
    """ADR-2.2, a number is never granted twice: main cites a number the upstream granted, whose document is still on
    its author's branch, and `check` runs in a clone of a copy of the upstream that holds its branches alone. What its
    `next:` names is run as printed, with no terminal, by someone who may write to that copy. The third state is the control: a number
    landed since the declaration shows the ledger was granted elsewhere (AC-460)."""
    remote = world.seeded_remote(REGISTRIES, {"docs/doc/DOC-1.md": "# DOC-1 — One\n\nBody.\n"})
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge in A")
    if state != "no number landed":
        ok(world.tessr(a, "mint", "adr", "Landed"), "mint DOC-2")
        world.commit_all(a, "DOC-2")
        world.git(a, "push", "-q", "origin", "main")
    if state == "behind the horizon":
        ok(world.tessr(a, "setup", "horizon", "HEAD"), "horizon")
        world.commit_all(a, "horizon")
    cited = ok(world.tessr(a, "mint", "adr", "On a branch", "--json"), "mint").json()["id"]
    (a / f"docs/doc/{cited}.md").unlink()
    write_lf(a / "NOTES.md", f"See {cited}.\n")
    world.commit_all(a, f"cite {cited}")
    world.git(a, "push", "-q", "origin", "main")
    copy = world.root / "f-fork.git"
    f = forked(world, remote)

    checked = world.tessr(f, "check", "--json")
    [error] = checked.json()["errors"]
    assert (checked.code, error["code"]) == (2, "E-CHECK-LEDGER"), checked.out
    command = error["next"].rpartition(": ")[2].replace("<the URL of the repository you forked>", remote.as_posix())
    run_bounded(["sh", "-c", command], cwd=f, env=unanswered(world, f), capture_output=True, encoding="utf-8")

    started = world.remote_refs(copy)
    given = world.tessr(f, "mint", "adr", "Another document", "--json").json().get("id") if started else None
    assert started == {}, (f"`{command}` started a second ledger beside the upstream's; the next mint gave {given}, "
                           f"and the upstream had granted {cited} to another document")
