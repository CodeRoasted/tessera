"""AC-626: a place, a file's path or a row's key, holds one Entry, and no number is given for a place the
Ledger already holds (ADR-2.2). Every remote is a local bare repository. `wip` is a table keyed by its text, `dec` a
directory; clones `a` and `b` are level with the remote unless a test says so."""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

from support.racing import raced
from support.view import ok
from support.world import Result
from support.world import write_lf as _write_lf

ALLOC = "refs/tessera/alloc/"
WIP, DEC, LOG = f"{ALLOC}wip", f"{ALLOC}dec", f"{ALLOC}log"
CONFIG = ".tessera/registries.toml"
TABLE = "| Work | Note |\n|---|---|\n"
REGISTRIES = """\
schema = 15

[project]
name = "acme"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[registries.wip]
prefix = "WIP"
title = "Work"
counter_start = 1

[registries.wip.storage]
kind = "file"
path = "docs/wip.md"

[registries.wip.rows]
on = "table"
column = "Work"
key = "text"

[registries.log]
prefix = "LOG"
title = "Log"
counter_start = 2026

[registries.log.storage]
kind = "directory"
path = "docs/log"
file_name = "{n}-{title}.md"
"""
TEMPORARY = REGISTRIES.replace('title = "Work"\n', 'title = "Work"\nlifetime = "temporary"\n')


def write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    _write_lf(path, text)


def two_clones(world, registries: str = REGISTRIES, files: dict[str, str] | None = None) -> tuple[Path, Path, Path]:
    remote = world.seeded_remote(registries, {"docs/wip.md": TABLE, **(files or {})})
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    b = world.clone(remote, "b")
    ok(world.tessr(b, "system", "fetch"), "fetch")
    return remote, a, b


def mint(world, repo: Path, registry: str, title: str) -> str:
    return ok(world.tessr(repo, "mint", registry, title, "--json"), title).json()["id"]


def land(world, repo: Path, message: str = "land") -> None:
    world.commit_all(repo, message)
    world.git(repo, "push", "-q", "origin", "HEAD:main")
    world.git(repo, "fetch", "-q", "origin", "+refs/heads/main:refs/remotes/origin/main")


def pull(world, repo: Path) -> None:
    world.git(repo, "pull", "-q", "--ff-only", "origin", "main")
    world.git(repo, "fetch", "-q", "origin", "+refs/heads/main:refs/remotes/origin/main")


def counter(world, remote: Path, ref: str) -> int:
    return int(world.ledger_file(remote, ref, "counter"))


def ledgers(world, remote: Path) -> str:
    return world.git(remote, "for-each-ref", "refs/tessera/")


def held(result: Result, place: str, holder: str, code: str = "E-MINT-EXISTS", then: str | None = "take another title") -> str | None:
    """What differs from the refusal of a place that `holder` has; None when nothing does."""
    said = result.err + result.out
    if result.code != 1 or said.count("error[") != 1 or f"error[{code}]: {place}: " not in said or holder not in said:
        return f"exit {result.code}: {said[:700]}"
    return None if then is None or f"\n  next: {then}\n" in said else f"another next: {said[:700]}"


def validated(world, repo: Path) -> Result:
    """`draft stop`, on the digest its plan prints; the plan where it is refused."""
    planned = world.tessr(repo, "draft", "stop", "--plan")
    digest = re.search(r"^digest:? ([0-9a-f]{16})$", planned.out, re.M)
    return world.tessr(repo, "draft", "stop", "--digest", digest[1]) if planned.code == 0 and digest else planned


@pytest.mark.parametrize("fetched", [False, True], ids=["fetched-before", "fetched-after"])
@pytest.mark.parametrize("end", ["on-its-branch", "landed", "retired"])
def test_two_titles_of_one_key_are_given_one_number(world, end, fetched):
    # refs: AC-626
    remote, a, b = two_clones(world)
    assert mint(world, a, "wip", "fix login") == "WIP-1"
    if end != "on-its-branch":
        land(world, a)
    if end == "retired":
        ok(world.tessr(a, "retire", "WIP-1", "--reason", "x", "--force", "--now"), "retire")
    if fetched:
        ok(world.tessr(b, "system", "fetch"), "fetch")
    said = world.tessr(b, "mint", "wip", "fix, login")
    assert held(said, "docs/wip.md#fix-login", "WIP-1") is None, held(said, "docs/wip.md#fix-login", "WIP-1")
    assert (counter(world, remote, WIP), (b / "docs/wip.md").read_text("utf-8")) == (1, TABLE)
    assert mint(world, b, "wip", "Fix the login") == "WIP-2"


def test_a_row_a_reset_released_holds_its_place_no_more(world):
    # refs: AC-626
    remote, a, b = two_clones(world)
    assert mint(world, a, "wip", "fix login") == "WIP-1"
    planned = ok(world.tessr(a, "ledger", "reset", "wip", "--floor", "5", "--plan"), "reset --plan")
    digest = re.search(r"^digest:? ([0-9a-f]{16})$", planned.out, re.M)[1]
    ok(world.tessr(a, "ledger", "reset", "wip", "--floor", "5", "--confirm", "wip", "--digest", digest), "reset")
    assert mint(world, b, "wip", "fix, login") == "WIP-6"


def test_of_two_mints_at_the_same_moment_one_is_given_a_number(world):
    # refs: AC-626
    """`a`'s push lands between `b`'s fetch and `b`'s push."""
    remote, a, b = two_clones(world)
    before = world.git(remote, "rev-parse", WIP)
    assert mint(world, a, "wip", "fix login") == "WIP-1"
    after = world.git(remote, "rev-parse", WIP)
    world.git(remote, "update-ref", WIP, before)
    world.git(b, "commit", "-q", "--allow-empty", "-m", "x")
    ran = raced(world, b, remote, "mint", "wip", "fix, login", at="push", steps=[["update-ref", WIP, after]])
    assert ran.acted, f"the premise: it pushed: {ran.network}"
    assert held(ran.result, "docs/wip.md#fix-login", "WIP-1") is None, held(ran.result, "docs/wip.md#fix-login", "WIP-1")
    assert world.git(remote, "rev-parse", WIP) == after, "one grant"
    assert (b / "docs/wip.md").read_text("utf-8") == TABLE


@pytest.mark.parametrize("synced", [False, True], ids=["not-recorded", "recorded"])
@pytest.mark.parametrize("mode", ["remote", "local"])
def test_a_removed_row_keeps_its_place_and_the_task_takes_another_title(world, synced, mode):
    # refs: AC-626
    if mode == "remote":
        remote, a, _ = two_clones(world, TEMPORARY)
    else:
        a = remote = world.repo("local")
        world.write_config(a, TEMPORARY, "")
        write_lf(a / "docs/wip.md", TABLE)
        world.commit_all(a, "configuration")
        ok(world.tessr(a, "setup", "converge"), "converge")

    def landed(message: str) -> None:
        land(world, a, message) if mode == "remote" else world.commit_all(a, message)

    assert mint(world, a, "wip", "fix login") == "WIP-1"
    landed("the task")
    row = (a / "docs/wip.md").read_text("utf-8")
    write_lf(a / "docs/wip.md", TABLE)
    landed("the task is done")
    if synced:
        ok(world.tessr(a, "sync"), "sync")
    said = world.tessr(a, "mint", "wip", "fix login")
    assert held(said, "docs/wip.md#fix-login", "WIP-1") is None, held(said, "docs/wip.md#fix-login", "WIP-1")
    assert counter(world, remote, WIP) == 1
    if synced:
        world.git(a, "switch", "-qc", "back")
        write_lf(a / "docs/wip.md", row)
        world.commit_all(a, "the row is back")
        back = world.tessr(a, "check")
        assert back.code == 1 and "E-ENTRY-UNREGISTERED: docs/wip.md" in back.out + back.err, back.out + back.err
        assert "reopen it under another title" in back.out + back.err, back.out + back.err
        world.git(a, "switch", "-q", "main")
    assert mint(world, a, "wip", "Fix the login again") == "WIP-2"
    landed("the task again")
    brief = ok(world.tessr(a, "brief", "WIP-2"), "brief WIP-2").out
    assert "Fix the login again" in brief and "bound" in brief, brief
    ok(world.tessr(a, "sync"), "sync")
    row = [line for line in world.ledger_file(remote, WIP, "entries").splitlines() if line.startswith("2\t")]
    assert len(row) == 1 and "removed" not in row[0], row


def drafted_row(world, b: Path, committed: bool = True) -> None:
    world.git(b, "switch", "-qc", "work")
    ok(world.tessr(b, "draft", "start"), "draft start")
    ok(world.tessr(b, "mint", "wip", "fix, login"), "a drafted row")
    if committed:
        world.commit_all(b, "a draft")


@pytest.mark.parametrize("committed", [False, True], ids=["not-committed", "committed"])
def test_a_drafted_row_at_a_key_another_clone_took_is_a_conflict_until_its_title_changes(world, committed):
    # refs: AC-626
    remote, a, b = two_clones(world)
    drafted_row(world, b, committed)
    assert mint(world, a, "wip", "fix login") == "WIP-1"
    before = ledgers(world, remote)
    line = next(n for n, text in enumerate((b / ".tessera/moves").read_text("utf-8").splitlines(), 1) if "#fix-login" in text)
    then = (f"to give this row a number of its own, change its title, edit line {line} of .tessera/moves to its new key, "
            "then grant it: tessr sync; if WIP-1 is this very row, delete that line")
    ok(world.tessr(b, "system", "fetch"), "fetch")
    said = world.tessr(b, "check")
    said = said.out + said.err
    assert "error[E-DRAFT-CONFLICT]: docs/wip.md" in said and f"  next: {then}\n" in said and "WIP-1" in said, said
    assert validated(world, b).code == 1 and ledgers(world, remote) == before
    for path, old, new in (("docs/wip.md", "fix, login", "fix the login"), (".tessera/moves", "#fix-login", "#fix-the-login")):
        text = (b / path).read_text("utf-8")
        assert text.count(old) == 1, text
        write_lf(b / path, text.replace(old, new))
    world.commit_all(b, "another title")
    ok(world.tessr(b, "check"), "check, its first action done")
    ok(validated(world, b), "the validation")
    assert [row.split("\t")[0] for row in world.ledger_file(remote, WIP, "entries").splitlines()] == ["1", "2"]


def test_a_key_taken_while_a_validation_runs_is_a_conflict(world):
    # refs: AC-626
    """`a`'s push lands between the fetch and the push of `b`'s validation."""
    remote, a, b = two_clones(world)
    drafted_row(world, b)
    before = world.git(remote, "rev-parse", WIP)
    assert mint(world, a, "wip", "fix login") == "WIP-1"
    after = world.git(remote, "rev-parse", WIP)
    world.git(remote, "update-ref", WIP, before)
    planned = ok(world.tessr(b, "draft", "stop", "--plan"), "the plan")
    digest = re.search(r"^digest:? ([0-9a-f]{16})$", planned.out, re.M)[1]
    ran = raced(world, b, remote, "draft", "stop", "--digest", digest, at="push", steps=[["update-ref", WIP, after]])
    assert ran.acted, f"the premise: it pushed: {ran.network}"
    said = ran.result.out + ran.result.err
    assert ran.result.code == 1 and "error[E-DRAFT-CONFLICT]" in said and "WIP-1" in said, said
    assert world.git(remote, "rev-parse", WIP) == after, "nothing given"


def test_a_row_written_by_hand_at_a_key_another_clone_took_is_not_adopted(world):
    # refs: AC-626
    remote, a, b = two_clones(world)
    assert mint(world, a, "wip", "fix login") == "WIP-1"
    before = ledgers(world, remote)
    write_lf(b / "docs/wip.md", TABLE + "| fix, login |  |\n")
    said = world.tessr(b, "adopt", "docs/wip.md#fix-login")
    assert held(said, "docs/wip.md#fix-login", "WIP-1", "E-ADOPT-KNOWN", None) is None, said.out + said.err
    assert ledgers(world, remote) == before


GLOBAL = """
[global]
key = "lexicon"
prefix = "WORD"
title = "Names"
files = ["docs/lexicon.md"]

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""
NAMES = {"docs/lexicon.md": "# Names\n\n| Name | Aliases | Meaning |\n|---|---|---|\n"}
MOVES = ".tessera/moves"
LOOSE, OTHER = "docs/dec/loose.md", "docs/dec/other.md"
TAKEN = {"wip": ("WIP", "docs/wip.md"), "lexicon": ("WORD", "docs/lexicon.md"), "dec": ("DEC", LOOSE)}
TYPED = {"wip": "fix, login", "lexicon": "fix-login"}
"""What `b` types, its key the `fix-login` of the `fix login` that `a` types."""


def drafts(world, b: Path, key: str) -> None:
    """`b`'s draft at the place, committed on its branch."""
    world.git(b, "switch", "-qc", "work")
    ok(world.tessr(b, "draft", "start"), "draft start")
    if key == "dec":
        write_lf(b / LOOSE, "# The loose document of b\n\nIts text.\n")
        ok(world.tessr(b, "adopt", LOOSE), "a drafted adoption")
    else:
        ok(world.tessr(b, "mint", key, TYPED[key]), "a drafted row")
    world.commit_all(b, "a draft")


def takes(world, a: Path, key: str) -> None:
    """`a` is given number 1 for a document of its own at the same place."""
    if key == "dec":
        write_lf(a / LOOSE, "# Loose, of a\n\nAnother document.\n")
        assert "adopted DEC-1\t" in ok(world.tessr(a, "adopt", LOOSE), "adopt").out
    else:
        assert mint(world, a, key, "fix login") == f"{TAKEN[key][0]}-1"


def refused_after_a_plan_that_fetched_nothing(world, remote: Path, b: Path, ref: str, place: str, listed: str = "") -> None:
    """`b` has not fetched since another clone took `place`: its adoption's plan judges the Ledger it names, the one last
    fetched, and the act, which fetches, is refused (ADR-5.2). The plan prints `listed`, the name git lists `place` under
    where a disk may hold it under another, as macOS composes a letter and its accent."""
    key, path = ref.rpartition("/")[2], place.partition("#")[0]
    viewed = world.git(b, "rev-parse", f"refs/tessera/fetched/origin/{key}")
    before, held_bytes, status = ledgers(world, remote), (b / path).read_bytes(), world.git(b, "status", "--porcelain")
    assert viewed != world.git(remote, "rev-parse", ref), "the premise: `b` is behind"
    planned = ok(world.tessr(b, "adopt", place, "--plan"), "the plan of a clone that is behind")
    assert re.search(rf"^would adopt \S+\t{re.escape(listed or place)}$", planned.out, re.M), planned.out
    assert f"{key}: computed against ledger {viewed}" in planned.out.splitlines(), planned.out
    assert world.git(b, "rev-parse", f"refs/tessera/fetched/origin/{key}") == viewed, "the plan fetched"
    done = world.tessr(b, "adopt", place)
    holder = f"{key.upper()}-1"
    assert done.code == 1 and "error[E-ADOPT-KNOWN]: " in done.err and holder in done.err, done.out + done.err
    assert f"{key.upper()}-2" not in done.out + done.err, done.out + done.err
    assert ((b / path).read_bytes(), world.git(b, "status", "--porcelain")) == (held_bytes, status)
    assert ledgers(world, remote) == before


def replace_in(path: Path, old: str, new: str) -> None:
    text = path.read_text("utf-8")
    assert text.count(old) == 1, text
    write_lf(path, text.replace(old, new))


def changes_place(world, b: Path, key: str, edited: bool = False) -> None:
    """What the `next:` of the conflict says: another title, or another path, and the line of the Moves file edited."""
    if key == "dec":
        world.git(b, "mv", LOOSE, OTHER)
        replace_in(b / MOVES, LOOSE, OTHER)
        if edited:
            write_lf(b / OTHER, "# Another document of b\n\nNo line of the first text stands.\n")
    else:
        replace_in(b / TAKEN[key][1], TYPED[key], "fix the login")
        replace_in(b / MOVES, "#fix-login", "#fix-the-login")
    world.commit_all(b, "another place")


@pytest.mark.parametrize("key, edited", [("wip", False), ("dec", False), ("dec", True), ("lexicon", False)],
                         ids=["a-row", "a-file-moved", "a-file-moved-and-edited", "a-name"])
def test_a_draft_committed_before_its_place_changed_is_never_the_other_clones_entry(world, key, edited):
    # refs: AC-626
    remote, a, b = two_clones(world, REGISTRIES + GLOBAL, NAMES)
    drafts(world, b, key)
    takes(world, a, key)
    ok(world.tessr(b, "system", "fetch"), "fetch")
    refused = world.tessr(b, "check")
    assert refused.code == 1 and "error[E-DRAFT-CONFLICT]" in refused.err, refused.out + refused.err
    changes_place(world, b, key, edited)
    first, second = (f"{TAKEN[key][0]}-{number}" for number in (1, 2))

    def judged(when: str) -> None:
        ok(world.tessr(b, "check"), f"check {when}")
        resolved = world.tessr(b, "resolve", first)
        assert resolved.code == 1 and "error[E-RESOLVE-PENDING]" in resolved.err, (when, resolved.out + resolved.err)

    judged("before the validation")
    ok(validated(world, b), "the validation")
    world.commit_all(b, "validated")
    judged("after the validation's commit")
    place = OTHER if key == "dec" else TAKEN[key][1]
    assert place in ok(world.tessr(b, "resolve", second), second).out
    given = world.ledger_file(remote, f"{ALLOC}{key}", "entries").splitlines()
    assert [row.split("\t")[0] for row in given] == ["1", "2"], given


def test_the_row_of_the_other_clone_merged_then_deleted_is_unbound(world):
    # refs: AC-626
    remote, a, b = two_clones(world)
    drafts(world, b, "wip")
    takes(world, a, "wip")
    world.commit_all(a, "WIP-1")
    world.git(a, "push", "-q", "origin", "HEAD:refs/heads/a-work")
    ok(world.tessr(b, "system", "fetch"), "fetch")
    changes_place(world, b, "wip")
    world.git(b, "fetch", "-q", "origin", "a-work")
    world.git(b, "merge", "-q", "--no-edit", "FETCH_HEAD", check=False)  # both added a row at one line
    both = TABLE + "| fix login |  |\n| fix the login |  |\n"
    write_lf(b / "docs/wip.md", both)
    world.commit_all(b, "both rows")
    assert len(world.git(b, "rev-list", "--parents", "-1", "HEAD").split()) == 3, "the premise: a merge commit"
    ok(world.tessr(b, "check"), "check with both rows")
    write_lf(b / "docs/wip.md", both.replace("| fix login |  |\n", ""))
    world.commit_all(b, "the row of WIP-1 is deleted")
    said = world.tessr(b, "check")
    assert said.code == 1 and re.search(r"error\[E-ENTRY-UNBOUND\]: [^\n]*WIP-1\b", said.err), said.out + said.err


@pytest.mark.parametrize("act, code", [("mint", "E-MINT-EXISTS"), ("adopt", "E-ADOPT-KNOWN")])
def test_a_plan_at_a_held_place_is_refused_with_the_lines_of_its_act(world, act, code):
    # refs: AC-626
    remote, a, b = two_clones(world)
    takes(world, a, "wip")
    if act == "adopt":
        write_lf(b / "docs/wip.md", TABLE + "| fix, login |  |\n")
    argv = ("mint", "wip", "fix, login") if act == "mint" else ("adopt", "docs/wip.md#fix-login")
    before = ledgers(world, remote)
    if act == "adopt":
        refused_after_a_plan_that_fetched_nothing(world, remote, b, WIP, "docs/wip.md#fix-login")
    planned, done = world.tessr(b, *argv, "--plan"), world.tessr(b, *argv)
    for said in (planned, done):
        assert held(said, "docs/wip.md#fix-login", "WIP-1", code, "take another title" if act == "mint" else None) is None, \
            said.out + said.err
        assert "WIP-2" not in said.out + said.err, said.out + said.err
    assert (planned.code, planned.out, planned.err) == (done.code, done.out, done.err)
    assert ledgers(world, remote) == before


def test_in_a_tree_that_drafts_neither_the_mint_nor_its_plan_is_refused(world):
    # refs: AC-626
    remote, a, b = two_clones(world)
    takes(world, a, "wip")
    before = ledgers(world, remote)
    world.git(b, "switch", "-qc", "work")
    ok(world.tessr(b, "draft", "start"), "draft start")
    ok(world.tessr(b, "mint", "wip", "fix, login", "--plan"), "the plan")
    assert "WIP-draft-" in ok(world.tessr(b, "mint", "wip", "fix, login"), "the mint").out
    assert ledgers(world, remote) == before


# One key, `strasse-plan`: the key of a row is folded already, so no two keys differ and fold alike.
FOLDED = ("Straße plan", "STRASSE plan")
FILES_ALIKE = [("docs/dec/Straße.md", "docs/dec/STRASSE.md"), ("docs/dec/caf\u00e9.md", "docs/dec/cafe\u0301.md")]


def both_tracked(world, repo: Path, paths: tuple[str, str]) -> None:
    """The two files of `paths` in `repo`. On macOS their disk holds one file under both names, so the index alone holds
    the two, as the checkout of a commit made on Linux leaves it."""
    for path in paths:
        write_lf(repo / path, f"# A document\n\nAt {path}.\n")
    if os.path.samefile(*(repo / path for path in paths)):
        for path in paths:
            blob = world.git(repo, "hash-object", "-w", str(repo / path))
            world.git(repo, "-c", "core.precomposeUnicode=false", "update-index", "--add", "--cacheinfo", f"100644,{blob},{path}")


@pytest.mark.parametrize("act", ["adoption", "validation"])
def test_two_rows_of_one_commit_with_one_folded_key_are_given_no_number(world, act):
    # refs: AC-626
    remote, _, b = two_clones(world)
    before = ledgers(world, remote)
    write_lf(b / "docs/wip.md", TABLE + "".join(f"| {title} |  |\n" for title in FOLDED))
    if act == "validation":
        world.git(b, "switch", "-qc", "work")
        write_lf(b / MOVES, "".join(f"draft\tWIP-draft-abcdef-{k}\tdocs/wip.md#strasse-plan\n" for k in (1, 2)))
        world.commit_all(b, "two drafts")
    said = world.tessr(b, *(("adopt", "docs/wip.md") if act == "adoption" else ("sync",)))
    assert said.code == 1 and said.err.count("error[E-ADOPT-DUPLICATE]: docs/wip.md") == 2, said.out + said.err
    assert said.err.count("error[") == 2 and ledgers(world, remote) == before, said.err


@pytest.mark.parametrize("act", ["adoption", "validation"])
@pytest.mark.parametrize("paths", FILES_ALIKE, ids=["case", "accents"])
def test_two_files_of_one_commit_whose_paths_fold_alike_are_given_no_number(world, act, paths):
    # refs: AC-626
    remote, _, b = two_clones(world)
    before = ledgers(world, remote)
    both_tracked(world, b, paths)
    if act == "validation":
        world.git(b, "switch", "-qc", "work")
        write_lf(b / MOVES, "".join(f"draft\tDEC-draft-abcdef-{k}\t{path}\n" for k, path in enumerate(paths, 1)))
        world.commit_all(b, "two drafts")
    said = world.tessr(b, *(("adopt", *paths) if act == "adoption" else ("sync",)))
    assert said.code == 1 and said.err.count("error[E-ADOPT-CASE]: ") == said.err.count("error[") == 2, said.out + said.err
    assert all(f"error[E-ADOPT-CASE]: {path}: " in said.err for path in paths), said.err
    assert ledgers(world, remote) == before


@pytest.mark.parametrize("paths", FILES_ALIKE, ids=["case", "accents"])
def test_a_file_whose_path_folds_as_one_another_clone_adopted_is_given_no_number(world, paths):
    # refs: AC-626
    remote, a, b = two_clones(world)
    write_lf(a / paths[0], "# A document of a\n")
    assert "adopted DEC-1\t" in ok(world.tessr(a, "adopt", paths[0]), "adopt").out
    before = ledgers(world, remote)
    write_lf(b / paths[1], "# Another document, of b\n")
    (listed,) = filter(None, world.git(b, "ls-files", "-z", "--others", "--", "docs/dec").split("\0"))
    refused_after_a_plan_that_fetched_nothing(world, remote, b, DEC, paths[1], listed)
    planned, done = world.tessr(b, "adopt", paths[1], "--plan"), world.tessr(b, "adopt", paths[1])
    for said in (planned, done):
        assert said.code == 1 and "error[E-ADOPT-KNOWN]: " in said.err and "DEC-1" in said.err, said.out + said.err
        assert "DEC-2" not in said.out + said.err and ledgers(world, remote) == before
    assert (planned.out, planned.err) == (done.out, done.err)


def test_a_mint_never_writes_the_path_another_entry_was_moved_to(world):
    # refs: AC-626
    remote, a, b = two_clones(world)
    assert mint(world, a, "dec", "One") == "DEC-1"
    land(world, a)
    pull(world, b)
    world.git(a, "mv", "docs/dec/DEC-1.md", "docs/dec/DEC-2.md")
    world.git(a, "commit", "-q", "-m", "moved")
    world.git(a, "push", "-q", "origin", "HEAD:main")
    world.git(a, "fetch", "-q", "origin")
    ok(world.tessr(a, "sync"), "sync")
    said = ok(world.tessr(b, "mint", "dec", "Two"), "mint").out
    assert said.splitlines()[:2] == [
        "DEC-3\tdocs/dec/DEC-3.md", "DEC-2 is not given: docs/dec/DEC-2.md holds it in its name"], said
    assert not (b / "docs/dec/DEC-2.md").exists()


@pytest.mark.parametrize("tracked", [True, False], ids=["tracked", "untracked"])
def test_a_file_equal_but_for_case_holds_its_number_from_a_validation_as_from_a_mint(world, tracked):
    # refs: AC-626, AC-275
    registries = REGISTRIES.replace('path = "docs/dec"\n', 'path = "docs/dec"\nfile_name = "{PREFIX}-{n:03}-{title}.md"\nexclude = ["dec-*.md"]\n')
    remote, a, b = two_clones(world, registries)
    assert mint(world, a, "dec", "One") == "DEC-1"
    land(world, a)
    pull(world, b)
    world.git(b, "switch", "-qc", "work")
    small = b / "docs/dec/dec-002-five.md"
    write_lf(small, "Five, in small letters.\n")
    if tracked:
        world.commit_all(b, "a file")
    line = "DEC-2 is not given: docs/dec/dec-002-five.md holds it in its name"
    if tracked:
        planned = ok(world.tessr(b, "mint", "dec", "Five", "--plan"), "the plan of a mint").out.splitlines()
        assert planned[0] == "would mint DEC-3\tdocs/dec/DEC-003-five.md" and line in planned, planned
    ok(world.tessr(b, "draft", "start"), "draft start")
    ok(world.tessr(b, "mint", "dec", "Five"), "a draft")
    world.git(b, "add", "-A")
    if not tracked:
        world.git(b, "reset", "-q", "--", str(small.relative_to(b)))
    world.git(b, "commit", "-q", "-m", "a draft")
    assert (small.name in world.git(b, "ls-files", "docs/dec")) == tracked, "the premise"
    said = validated(world, b)
    assert said.code == 0 and "-> DEC-3 docs/dec/DEC-003-five.md" in said.out and line in said.out, said.out + said.err
    assert small.read_text("utf-8") == "Five, in small letters.\n"


@pytest.mark.parametrize("act", ["mint", "validation"])
def test_a_name_that_would_read_as_a_date_is_given_no_number(world, act):
    # refs: AC-626
    remote, _, b = two_clones(world)
    before = ledgers(world, remote)
    if act == "mint":
        said = world.tessr(b, "mint", "log", "10-year plan")
    else:
        world.git(b, "switch", "-qc", "work")
        ok(world.tessr(b, "draft", "start"), "draft start")
        ok(world.tessr(b, "mint", "log", "10-year plan"), "a draft")
        world.commit_all(b, "a draft")
        said = validated(world, b)
    assert said.code == 1 and "error[E-MINT-TITLE]" in said.err and "2026-10-year-plan.md" in said.err, said.out + said.err
    assert ledgers(world, remote) == before
    assert not (b / "docs/log/2026-10-year-plan.md").exists()
    if act == "mint":
        assert mint(world, b, "log", "Rust 2") == "LOG-2026", "the control"
