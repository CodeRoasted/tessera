"""Adoption in place and entry states: AC-23 to AC-29, AC-31, AC-37, AC-39, AC-40, and
`sync`'s record-move."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

from support.granting import mint_in
from support.check import shim
from support.identity import SPEC_DOC, commit, fixture
from support.paste import paste_defects
from support.routes import run_route
from support.world import EXAMPLE_REGISTRIES, FORMS_REGISTRIES, index_root, local_repo_with, run_bounded, write_lf
from tessr.doors.client import Client
from tessr.foundation.gitio import Git
from tessr.foundation.wire import canonical_json
from tessr.registries import history

REF = "refs/tessera/alloc/dec"
PADDED = EXAMPLE_REGISTRIES.replace(
    'path = "docs/dec"\n', 'path = "docs/dec"\nfile_name = "{n:04}-{title}.md"\nexclude = ["README.md"]\n')
SHAPE = re.compile(r"^tessr: error\[(E-[A-Z-]+)\]: [^:\n]+(?::\d+:\d+)?: .+; expected .+, found .+\.$")


def snapshot(world, repo: Path) -> dict[str, object]:
    files = {path.relative_to(repo).as_posix(): (path.read_bytes() if not path.is_symlink() else os.readlink(path))
             for path in sorted(repo.rglob("*")) if (path.is_file() or path.is_symlink())
             and ".git" not in path.relative_to(repo).parts}
    return {"files": files, "index": (repo / ".git/index").read_bytes(), "status": world.git(repo, "status", "--porcelain"),
            "refs": world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)")}


def write(repo: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, text)


def dec_clone(world, name: str = "clone") -> tuple[Path, Path]:
    remote = world.seeded_remote(PADDED)
    clone = world.clone(remote, name)
    assert world.tessr(clone, "setup", "converge").code == 0
    return remote, clone


def entries(world, remote: Path) -> list[tuple[str, str, str]]:
    text = world.ledger_file(remote, REF, "entries") or ""
    return [tuple(line.split("\t")[:3]) for line in text.splitlines()]


def adopted_ids(payload: dict) -> list[tuple[str, str]]:
    return [(row["id"], row["path"]) for report in payload["registries"] for row in report["adopted"]]


def error_codes(result) -> list[tuple[str, str]]:
    error = result.error()
    return [(item["code"], item["location"]) for item in (error if isinstance(error, list) else [error])]


def test_ac23_zero_change_adoption(world):
    remote, clone = dec_clone(world)
    write(clone, {"docs/dec/0001-a.md": "# a\n", "docs/dec/0003-b.md": "# b\n", "docs/dec/intro.md": "intro\n",
                  "docs/dec/zeta.md": "zeta\n", "docs/dec/alpha/notes.md": "notes\n"})
    world.commit_all(clone, "existing documents")
    commits = int(world.git(remote, "rev-list", "--count", REF))
    before = snapshot(world, clone)
    result = world.tessr(clone, "adopt", "docs/dec", "--json")
    assert result.code == 0, result.out
    assert adopted_ids(result.json()) == [("DEC-1", "docs/dec/0001-a.md"), ("DEC-3", "docs/dec/0003-b.md"),
                                          ("DEC-4", "docs/dec/alpha/notes.md"), ("DEC-5", "docs/dec/intro.md"),
                                          ("DEC-6", "docs/dec/zeta.md")]
    after = snapshot(world, clone)
    after["refs"] = before["refs"] = None
    assert after == before, "adoption changed the working tree, the index or git status"
    assert int(world.git(remote, "rev-list", "--count", REF)) == commits + 1, "one adoption is one ledger commit"
    assert entries(world, remote) == [("1", "active", "0001-a.md"), ("3", "active", "0003-b.md"),
                                      ("4", "active", "alpha/notes.md"), ("5", "active", "intro.md"),
                                      ("6", "active", "zeta.md")]
    assert world.ledger_file(remote, REF, "op") == "adopt 1 3 4 5 6\ntitle 1 a\ntitle 3 b\n", \
        "the title of each document that has one (AC-draft-753603-3)"
    blob = world.git(clone, "hash-object", "docs/dec/intro.md")
    assert f"5\tactive\tintro.md\t{blob}\n" in world.ledger_file(remote, REF, "entries")


SKIP_ONE = "{} DEC-2: tessr mint never grants it; a file that states it is still adopted at it"
SKIP_RUN = "{} DEC-12 to DEC-18: tessr mint never grants them; a file that states one is still adopted at it"


def test_ac23_an_adoption_plan_names_the_numbers_it_skips(world):
    """ADR-5.2: an adoption that moves the counter past numbers no row holds prints one line per run of them, after
    its assignments and before the Registry's `computed against ledger` line, `skipped` once applied, and `--json`
    lists them under `skipped`; a number skipped is still adopted by a file that states it, and a plan that skips no
    number prints no such line."""
    remote, clone = dec_clone(world)
    write(clone, {"docs/dec/0001-a.md": "# a\n", "docs/dec/0003-b.md": "# b\n", "docs/dec/intro.md": "intro\n",
                  "docs/dec/zeta.md": "zeta\n", "docs/dec/alpha/notes.md": "notes\n"})
    world.commit_all(clone, "existing documents")
    planned = world.tessr(clone, "adopt", "docs/dec", "--plan")
    lines = planned.out.splitlines()
    at = lines.index(SKIP_ONE.format("would skip")) if SKIP_ONE.format("would skip") in lines else 0
    assert planned.code == 0 and lines[at - 1].startswith("would adopt DEC-6\t") \
        and lines[at + 1].startswith("dec: computed against ledger "), f"exit {planned.code}\n{planned.out}{planned.err}"
    assert world.tessr(clone, "adopt", "docs/dec", "--plan", "--json").json()["registries"][0]["skipped"] == [
        {"from": "DEC-2", "to": "DEC-2"}]
    applied = world.tessr(clone, "adopt", "docs/dec")
    assert applied.code == 0 and SKIP_ONE.format("skipped") in applied.out.splitlines(), applied.out + applied.err
    for title in ("g", "h", "i", "j", "k"):
        assert world.tessr(clone, "mint", "dec", title).code == 0
    write(clone, {"docs/dec/0019-c.md": "# c\n"})
    planned = world.tessr(clone, "adopt", "docs/dec/0019-c.md", "--plan")
    lines = planned.out.splitlines()
    assert planned.code == 0 and SKIP_RUN.format("would skip") in lines and lines[
        lines.index(SKIP_RUN.format("would skip")) + 1].startswith("dec: computed against ledger "), \
        planned.out + planned.err
    payload = world.tessr(clone, "adopt", "docs/dec/0019-c.md", "--plan", "--json").json()
    assert payload["registries"][0]["skipped"] == [{"from": "DEC-12", "to": "DEC-18"}], payload
    applied = world.tessr(clone, "adopt", "docs/dec/0019-c.md", "--json")
    assert applied.code == 0 and applied.json()["registries"][0]["skipped"] == payload["registries"][0]["skipped"], \
        applied.out + applied.err
    write(clone, {"docs/dec/0015-d.md": "# d\n"})
    planned = world.tessr(clone, "adopt", "docs/dec/0015-d.md", "--plan")
    assert planned.code == 0 and "skip" not in planned.out, planned.out + planned.err
    applied = world.tessr(clone, "adopt", "docs/dec/0015-d.md")
    assert applied.code == 0 and applied.out.splitlines() == ["adopted DEC-15\tdocs/dec/0015-d.md"], applied.out
    minted = world.tessr(clone, "mint", "dec", "Next")
    assert minted.code == 0 and minted.out.startswith("DEC-20\t"), minted.out + minted.err


def test_ac23_a_ledger_creation_names_the_numbers_it_skips(world):
    """ADR-5.2: the creation's skipped numbers count, in `setup converge --plan` and in the apply's own words. An
    adoption creates no Ledger, so its plan is refused and names none (ADR-2.2)."""
    remote = world.seeded_remote(PADDED, {"docs/dec/0001-a.md": "# a\n", "docs/dec/0004-d.md": "# d\n"}, started=False)
    clone = world.clone(remote, "created")
    converged = world.tessr(clone, "setup", "converge", "--plan", "--json")
    assert converged.code == 0 and [action.get("skipped") for action in converged.json()["actions"]
                                     if action.get("skipped")] == [[{"from": "DEC-2", "to": "DEC-3"}]], \
        converged.out + converged.err
    printed = world.tessr(clone, "setup", "converge", "--plan")
    assert ("would skip DEC-2 to DEC-3: tessr mint never grants them; a file that states one is still adopted at it"
            in printed.out.splitlines()), printed.out
    planned = world.tessr(clone, "adopt", "docs/dec", "--plan")
    assert planned.code == 1 and "error[E-ALLOC-ABSENT]" in planned.err and "skip" not in planned.out + planned.err, \
        planned.out + planned.err
    world.owned.add(remote)  # the owner gives the word
    applied = world.tessr(clone, "setup", "converge")
    assert applied.code == 0 and ("skipped DEC-2 to DEC-3: tessr mint never grants them; a file that states one is "
                                  "still adopted at it") in applied.out.splitlines(), applied.out + applied.err


def test_ac30_a_file_in_no_commit_listed_in_debt_is_offered_the_adoption_or_the_exclusion(world):
    """ADR-26.2.24.7: a candidate `citations.debt` lists whose name states a number above the Ledger view in no commit
    is given the adoption at once, as any such file, in the named choice beside the exclusion."""
    remote = world.seeded_remote(PADDED + '\n[citations]\ndebt = ["docs/dec/0007-x.md"]\n')
    clone = world.clone(remote, "fresh-debt")
    assert world.tessr(clone, "setup", "converge").code == 0
    write(clone, {"docs/dec/0007-x.md": "# X\n\nSee DEC-99.\n"})
    world.git(clone, "add", "docs/dec/0007-x.md")
    staged = world.tessr(clone, "check", "--tree", "staged", "--json")
    found = [(error["message"], error["next"]) for error in staged.json()["errors"]
             if error["code"] == "E-ENTRY-UNREGISTERED"]
    assert len(found) == 1 and "in no commit" in found[0][0] and found[0][1] == (
        "if it is a record: tessr adopt docs/dec/0007-x.md --plan; if it is not: exclude it in "
        "registries.dec.storage.exclude"), staged.out


def test_ac24_recorded_never_recomputed(world):
    remote, clone = dec_clone(world)
    write(clone, {"docs/dec/0001-a.md": "# a\n", "docs/dec/intro.md": "intro\n", "docs/dec/zeta.md": "zeta\n"})
    assert world.tessr(clone, "adopt", "docs/dec").code == 0
    first = entries(world, remote)
    write(clone, {"docs/dec/aaa.md": "sorts first\n"})
    plan = world.tessr(clone, "adopt", "docs/dec", "--plan", "--json")
    assert plan.code == 0, plan.out
    assert plan.json()["registries"][0]["ledger"] == world.git(clone, "rev-parse", "refs/tessera/fetched/origin/dec")
    applied = world.tessr(clone, "adopt", "docs/dec", "--json")
    assert adopted_ids(plan.json()) == adopted_ids(applied.json()) == [("DEC-4", "docs/dec/aaa.md")]
    assert entries(world, remote)[:3] == first, "earlier rows must never be recomputed"


def colliding_pair(directory: Path) -> tuple[str, str]:
    """Two file names that differ on a case-sensitive filesystem and are one under case folding or NFC normalisation,
    both held by the disk under `directory`: `Upper.md` and `upper.md`, or on a case-folding disk (NTFS, by default
    APFS), which holds one of them, `Café.md` written composed and decomposed, which NTFS holds as two."""
    for pair in (("Upper.md", "upper.md"), ("Caf\u00e9.md", "Cafe\u0301.md")):
        with tempfile.TemporaryDirectory(dir=directory) as probe:
            for name in pair:
                write_lf(Path(probe) / name, name)
            if sorted(os.listdir(probe)) == sorted(pair):
                return pair
    if sys.platform == "darwin":
        pytest.skip(f"this disk folds both case and Unicode normalisation under {directory}, as APFS does by default "
                    "(hosted macOS 26 runner, 2026-12-06), so no pair of colliding names exists in a working tree on it; "
                    "the Linux and Windows legs judge the refusal")
    raise AssertionError(f"this disk holds neither pair of colliding names under {directory}")


def test_ac25_adoption_refusals(world):
    remote, clone = dec_clone(world)
    write(clone, {"docs/dec/0005-e.md": "# e\n", "docs/dec/intro.md": "intro\n"})
    assert world.tessr(clone, "adopt", "docs/dec").code == 0
    first, second = colliding_pair(world.root)
    write(clone, {"docs/dec/0005-again.md": "x\n", "docs/dec/0008-a.md": "x\n", "docs/dec/0008-b.md": "y\n",
                  f"docs/dec/{first}": "u\n", f"docs/dec/{second}": "l\n", "docs/dec/README.md": "index\n",
                  "docs/dec/03-x.md": "x\n", "docs/dec/picture.png": "png\n", "notes.md": "outside\n"})
    try:
        os.symlink("intro.md", clone / "docs/dec/link.md")
    except OSError as exc:
        pytest.skip(f"this account cannot create a symbolic link: {exc}")
    head = world.remote_refs(remote)[REF]
    cases = [
        (["docs/dec/link.md"], [("E-ADOPT-SYMLINK", "docs/dec/link.md")]),
        (["docs/dec/intro.md"], [("E-ADOPT-KNOWN", "docs/dec/intro.md")]),
        (["docs/dec/0005-again.md"], [("E-ADOPT-NUMBER-TAKEN", "docs/dec/0005-again.md")]),
        (["docs/dec/0008-a.md", "docs/dec/0008-b.md"], [("E-ADOPT-DUPLICATE", "docs/dec/0008-a.md"),
                                                        ("E-ADOPT-DUPLICATE", "docs/dec/0008-b.md")]),
        ([f"docs/dec/{first}"], [("E-ADOPT-CASE", f"docs/dec/{first}")]),
        (["docs/dec/README.md"], [("E-ADOPT-OUTSIDE", "docs/dec/README.md")]),
        (["docs/dec/03-x.md"], [("E-FORM-NAME", "docs/dec/03-x.md")]),
        (["docs/dec/picture.png"], [("E-ADOPT-OUTSIDE", "docs/dec/picture.png")]),
        (["notes.md"], [("E-ADOPT-OUTSIDE", "notes.md")]),
        (["docs/dec/absent.md"], [("E-ADOPT-MISSING", "docs/dec/absent.md")]),
    ]
    for paths, expected in cases:
        result = world.tessr(clone, "adopt", *paths, "--json")
        assert (result.code, error_codes(result)) == (1, expected), (paths, result.out)
        assert world.remote_refs(remote)[REF] == head, f"{paths}: a refused adoption moved the ledger"


def test_one_adoption_run_names_every_refusal_and_adopts_nothing(world):
    # refs: AC-25
    remote, clone = dec_clone(world)
    write(clone, {"docs/dec/0005-e.md": "# e\n"})
    assert world.tessr(clone, "adopt", "docs/dec").code == 0
    write(clone, {"docs/dec/0005-again.md": "x\n", "docs/dec/0008-a.md": "x\n", "docs/dec/0008-b.md": "y\n",
                  "docs/dec/03-x.md": "x\n", "docs/dec/README.md": "index\n", "docs/dec/sound.md": "nothing wrong\n"})
    refs = world.remote_refs(remote)
    paths = [f"docs/dec/{name}" for name in ("03-x.md", "0008-a.md", "0008-b.md", "0005-again.md", "README.md", "sound.md")]
    for plan in (("--plan",), ()):
        result = world.tessr(clone, "adopt", *paths, *plan, "--json")
        assert result.code == 1 and sorted(error_codes(result)) == [
            ("E-ADOPT-DUPLICATE", "docs/dec/0008-a.md"), ("E-ADOPT-DUPLICATE", "docs/dec/0008-b.md"),
            ("E-ADOPT-NUMBER-TAKEN", "docs/dec/0005-again.md"), ("E-ADOPT-OUTSIDE", "docs/dec/README.md"),
            ("E-FORM-NAME", "docs/dec/03-x.md")], result.out
        assert world.remote_refs(remote) == refs, "a refused adoption moved a Ledger"
    taken = world.tessr(clone, "adopt", *paths).err
    assert "E-ADOPT-NUMBER-TAKEN" in taken and "E-FORM-NAME" in taken, taken


def history_repo(world, name: str) -> Path:
    files = {f"docs/dec/{letter}.md": f"# {letter}\n\n" + f"line of {letter}\n" * 20 for letter in "abcdef"}
    return local_repo_with(world, files, name=name, adopt=("docs/dec",))


def state(world, repo: Path, address: str, tree: str) -> tuple[str, str | None]:
    result = world.tessr(repo, "resolve", address, "--tree", tree, "--json")
    payload = result.json()
    if result.code == 0:
        return payload["state"], payload.get("path")
    return payload["error"]["code"], None


def unregistered(world, repo: Path) -> list[str]:
    plan = world.tessr(repo, "adopt", "docs/dec", "--plan", "--json").json()
    return [row["path"] for report in plan["registries"] for row in report["adopted"]]


def pending_on_other_branch(world, repo: Path) -> str:
    world.git(repo, "checkout", "-q", "-b", "feature")
    minted = world.tessr(repo, "mint", "dec", "Elsewhere", "--json").json()
    world.commit_all(repo, "a document on the feature branch")
    world.git(repo, "checkout", "-q", "main")
    return minted["id"]


EXPECTED = {"DEC-1": ("bound", "docs/dec/a.md"), "DEC-2": ("followed", "docs/dec/b2.md"),
            "DEC-3": ("E-ENTRY-UNBOUND", None), "DEC-4": ("followed", "docs/dec/d2.md"),
            "DEC-5": ("E-ENTRY-UNBOUND", None)}


def test_ac26_state_matrix_committed(world):
    repo = history_repo(world, "committed")
    pending = pending_on_other_branch(world, repo)
    write_lf(repo / "docs/dec/a.md", "# a\n\nedited in place\n")
    world.git(repo, "mv", "docs/dec/b.md", "docs/dec/b2.md")
    world.git(repo, "mv", "docs/dec/c.md", "docs/dec/c2.md")
    write_lf(repo / "docs/dec/c2.md", "# c\n\nmoved and edited\n")
    world.git(repo, "mv", "docs/dec/d.md", "docs/dec/d2.md")
    world.git(repo, "rm", "-q", "docs/dec/e.md")
    world.commit_all(repo, "edit, move, move and edit, move, delete")
    write_lf(repo / "docs/dec/d2.md", "# d\n\nedited after the move\n")
    world.commit_all(repo, "edit the moved file")
    for tree in ("HEAD", "default"):
        found = {entry_id: state(world, repo, entry_id, tree) for entry_id in EXPECTED}
        assert found == EXPECTED, (tree, found)
        assert state(world, repo, pending, tree) == ("E-RESOLVE-PENDING", None)
    assert unregistered(world, repo) == ["docs/dec/c2.md"]


def test_ac26_state_matrix_staged(world):
    repo = history_repo(world, "staged")
    pending = pending_on_other_branch(world, repo)
    write_lf(repo / "docs/dec/a.md", "# a\n\nedited in place\n")
    world.git(repo, "mv", "docs/dec/d.md", "docs/dec/d2.md")
    world.commit_all(repo, "a committed move, edited below in the index")
    world.git(repo, "mv", "docs/dec/b.md", "docs/dec/b2.md")
    world.git(repo, "mv", "docs/dec/c.md", "docs/dec/c2.md")
    write_lf(repo / "docs/dec/c2.md", "# c\n\nmoved and edited\n")
    write_lf(repo / "docs/dec/d2.md", "# d\n\nedited after the move\n")
    world.git(repo, "add", "docs/dec")
    world.git(repo, "rm", "-q", "--cached", "docs/dec/e.md")
    found = {entry_id: state(world, repo, entry_id, "staged") for entry_id in EXPECTED}
    assert found == EXPECTED, found
    assert state(world, repo, pending, "staged") == ("E-RESOLVE-PENDING", None)
    assert state(world, repo, "DEC-2", "HEAD") == ("bound", "docs/dec/b.md"), "HEAD itself is unchanged"


def test_ac26_state_matrix_worktree(world):
    repo = history_repo(world, "worktree")
    pending = pending_on_other_branch(world, repo)
    dec = repo / "docs/dec"
    write_lf(dec / "a.md", "# a\n\nedited in place\n")
    (dec / "b.md").rename(dec / "b2.md")
    (dec / "c.md").rename(dec / "c2.md")
    write_lf(dec / "c2.md", "# c\n\nmoved and edited\n")
    world.git(repo, "mv", "docs/dec/d.md", "docs/dec/d2.md")
    world.commit_all(repo, "d moved")
    write_lf(dec / "d2.md", "# d\n\nedited after the move\n")
    (dec / "e.md").unlink()
    found = {entry_id: state(world, repo, entry_id, "worktree") for entry_id in EXPECTED}
    assert found == EXPECTED, found
    assert state(world, repo, pending, "worktree") == ("E-RESOLVE-PENDING", None)
    assert unregistered(world, repo) == ["docs/dec/c2.md"]


def test_move_following_sees_the_root_commit_under_log_showroot_false(world):
    """The walk pins `--root`: a user's `log.showRoot = false` hides the root commit's additions, so an entry
    added at the root and moved later would read as pending instead of followed."""
    repo = history_repo(world, "repo")
    world.git(repo, "config", "log.showRoot", "false")
    world.git(repo, "mv", "docs/dec/b.md", "docs/dec/b2.md")
    world.commit_all(repo, "move b, added at the root commit")
    for tree in ("HEAD", "worktree"):
        assert state(world, repo, "DEC-2", tree) == ("followed", "docs/dec/b2.md"), tree


def test_ac27_no_inference(world):
    repo = history_repo(world, "repo")
    dec = repo / "docs/dec"
    shutil.copy(dec / "a.md", dec / "a-copy1.md")
    shutil.copy(dec / "a.md", dec / "a-copy2.md")
    world.git(repo, "rm", "-q", "docs/dec/a.md")
    text = (dec / "b.md").read_text("utf-8")
    world.git(repo, "rm", "-q", "docs/dec/b.md")
    write_lf(dec / "b-similar.md", text.replace("line of b\n", "line of B\n", 1))
    world.commit_all(repo, "two copies, and a 95 % similar move")
    for tree in ("HEAD", "worktree"):
        assert state(world, repo, "DEC-1", tree) == ("E-ENTRY-UNBOUND", None), tree
        assert state(world, repo, "DEC-2", tree) == ("E-ENTRY-UNBOUND", None), tree


def test_ac28_relink(world):
    repo = history_repo(world, "repo")
    pending = pending_on_other_branch(world, repo)
    world.git(repo, "mv", "docs/dec/e.md", "docs/dec/new.md")
    write_lf(repo / "docs/dec/new.md", "# e, rewritten\n")
    world.commit_all(repo, "move and edit")
    assert state(world, repo, "DEC-5", "worktree") == ("E-ENTRY-UNBOUND", None)
    result = world.tessr(repo, "relink", "DEC-5", "docs/dec/new.md", "--json")
    assert result.code == 0, result.out
    assert state(world, repo, "DEC-5", "worktree") == ("relinked", "docs/dec/new.md")
    assert (repo / ".tessera/moves").read_text("utf-8") == "relink\tDEC-5\tdocs/dec/new.md\n", "relink writes a line"
    assert world.tessr(repo, "retire", "--now", "DEC-6", "--force").code == 0
    world.git(repo, "rm", "-q", "docs/dec/a.md")
    write_lf(repo / "docs/dec/spare.md", "spare\n")
    for entry_id in ("DEC-2", "DEC-6"):
        refused = world.tessr(repo, "relink", entry_id, "docs/dec/spare.md", "--json")
        assert error_codes(refused)[0][0] == "E-RELINK-STATE", (entry_id, refused.out)
    relinked = world.tessr(repo, "relink", pending, "docs/dec/spare.md", "--json")
    assert relinked.code == 0, f"a pending entry may be relinked (UG-9.2): {relinked.out}"
    onto_bound = world.tessr(repo, "relink", "DEC-1", "docs/dec/b.md", "--json")
    assert error_codes(onto_bound) == [("E-RELINK-TARGET", "docs/dec/b.md")], onto_bound.out


def test_ac29_retire(world):
    repo = history_repo(world, "repo")
    result = world.tessr(repo, "retire", "--now", "DEC-6", "--force", "--reason", "superseded by DEC-2", "--json")
    assert result.code == 0, result.out
    code_and_state = world.tessr(repo, "resolve", "DEC-6", "--json")
    assert code_and_state.code == 0
    assert (code_and_state.json()["state"], code_and_state.json()["reason"]) == ("retired", "superseded by DEC-2")
    assert world.tessr(repo, "mint", "dec", "Next", "--json").json()["id"] == "DEC-7"
    (repo / "docs/dec/f.md").unlink()
    checked = world.tessr(repo, "check")
    assert checked.code == 0, f"a retired Entry whose file is deleted breaks no check: {checked.out}{checked.err}"
    again = world.tessr(repo, "retire", "--now", "DEC-6", "--json")
    assert error_codes(again) == [("E-RETIRE-STATE", "DEC-6")]
    assert error_codes(world.tessr(repo, "retire", "--now", "DEC-99", "--json")) == [("E-RETIRE-STATE", "DEC-99")]
    (repo / "docs/dec/a.md").unlink()
    assert state(world, repo, "DEC-1", "worktree") == ("E-ENTRY-UNBOUND", None), "deleting never retires"


def test_ac29_a_drafted_retirement_reads_as_retired_where_no_global_registry_is_declared(world):
    # refs: AC-29
    repo = history_repo(world, "repo")
    drafted = world.tessr(repo, "retire", "DEC-6", "--force")
    assert drafted.code == 0 and (repo / ".tessera/moves").read_text("utf-8") == "retire\tDEC-6\t0\n", drafted.err
    assert state(world, repo, "DEC-6", "worktree")[0] == "retired"


def test_ac29_a_retired_entrys_file_is_bound_by_no_other_entry(world):
    """A directory registry's retired entry keeps its recorded file to itself (ADR-5.2): DEC-2's file moved
    exactly onto the path of the retired DEC-1 is not followed, so no other entry binds that locator, and `brief`'s
    reading of a retired row whose key another entry took (ADR-10.2, `entries.last_absence`) has no directory case."""
    repo = local_repo_with(world, {"docs/dec/notes.md": "# Notes\n\nThe first notes.\n"}, FORMS_REGISTRIES,
                           adopt=("docs/dec/notes.md",))
    assert world.tessr(repo, "retire", "--now", "DEC-1", "--force", "--reason", "withdrawn").code == 0
    world.git(repo, "rm", "-q", "docs/dec/notes.md")
    world.commit_all(repo, "the retired file deleted")
    minted = world.tessr(repo, "mint", "dec", "Later", "--json")
    assert (minted.code, minted.json()["id"]) == (0, "DEC-2"), minted.out
    world.commit_all(repo, "DEC-2")
    world.git(repo, "mv", "docs/dec/DEC-2.md", "docs/dec/notes.md")
    world.commit_all(repo, "DEC-2 moved onto the retired file's path")
    held = {entry: world.tessr(repo, "resolve", entry, "--json").json() for entry in ("DEC-1", "DEC-2")}
    found = {entry: (answer.get("state"), answer.get("path"), (answer.get("error") or {}).get("code"))
             for entry, answer in held.items()}
    assert found == {"DEC-1": ("retired", "docs/dec/notes.md", None), "DEC-2": (None, None, "E-ENTRY-UNBOUND")}, \
        f"the retired DEC-1 keeps docs/dec/notes.md, and DEC-2's move onto it binds nothing: {held}"


def index_files(repo: Path) -> dict[str, bytes]:
    root = index_root(repo)
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in sorted(root.rglob("*.json"))}


RANGE_BASES = ("attribution-last", "path-log-last")
"""The record kinds of the identity judge whose value names a commit a later range read starts from."""


def test_ac31_an_index_restored_from_another_pull_request_is_a_cache_miss(world):
    """A CI run, in its shape: two checkouts of one history, each with a pull request's commit on top, judged one
    after the other on a runner whose cache restores `$GIT_DIR/tessera/index/` from the first. The second holds none of
    the commits the restored records name as a range's base (`RANGE_BASES`): its `check --tree HEAD` answers, byte for
    byte and with the same exit code, what it answers with no index, never `E-GIT`, and a second run answers the same
    from the index it rebuilt."""
    base = fixture(world, "base")
    assert world.tessr(base, "system", "engine", "stop").code == 0

    def without_runtime(directory: str, names: list[str]) -> set[str]:
        return {"tessera"} & set(names) if Path(directory).name == ".git" else set()

    checkouts = {}
    for name in ("a", "b"):
        checkout = world.root / name
        shutil.copytree(base, checkout, symlinks=True, ignore=without_runtime)
        commit(world, checkout, {f"docs/pr-{name}.md": f"PR {name} cites SPEC-1.4.2 and DEC-3.decision.\n",
                                 "docs/spec/SPEC-1.md": SPEC_DOC.replace("Intro.", f"Intro, as PR {name} says.")},
               f"pull request {name}")
        checkouts[name] = checkout
    first = world.tessr(checkouts["a"], "check", "--tree", "HEAD")
    assert first.code == 0, first.err
    assert world.tessr(checkouts["a"], "system", "engine", "stop").code == 0
    kinds = {record.split("/", 1)[0] for record in index_files(checkouts["a"])}
    assert set(RANGE_BASES) <= kinds, f"the first checkout's index records no range base of each kind: {sorted(kinds)}"

    pull = checkouts["b"]
    cold = world.tessr(pull, "check", "--tree", "HEAD")
    assert world.tessr(pull, "system", "engine", "stop").code == 0
    shutil.rmtree(pull / ".git/tessera/index")
    shutil.copytree(checkouts["a"] / ".git/tessera/index", pull / ".git/tessera/index")
    warm = world.tessr(pull, "check", "--tree", "HEAD")
    assert (warm.code, warm.out, warm.err) == (cold.code, cold.out, cold.err), \
        f"the restored index changed the answer:\n{cold.code} {cold.out}{cold.err}\n{warm.code} {warm.out}{warm.err}"
    assert world.tessr(pull, "system", "engine", "stop").code == 0
    again = world.tessr(pull, "check", "--tree", "HEAD")
    assert (again.code, again.out, again.err) == (cold.code, cold.out, cold.err), \
        f"the index rebuilt over the restored one changed the answer:\n{again.code} {again.out}{again.err}"


FOLLOWERS = (("status", "GET", "/v1/status", None),
             ("resolve DEC-1", "POST", "/v1/resolve", {"address": "DEC-1", "tree": "worktree"}),
             ("check", "POST", "/v1/check", {"tree": "worktree", "changed": False, "index_file": None}))
"""The read that follows each of AC-31's edits, as its CLI verb sends it to the engine (`doors/cli.py`, `_request`)."""


def test_ac31_derived_index(world):
    """The 1 000 edits' reads go to the clone's engine through an in-process `Client`, as the CLI sends them, and each
    must answer as an exit 0 would (no error, a check's `exit` 0): the clause is the engine's, and the CLI's own bytes
    are compared above, across the index's deletion."""
    repo = history_repo(world, "repo")
    world.git(repo, "mv", "docs/dec/b.md", "docs/dec/b2.md")
    world.commit_all(repo, "a move to follow")
    resolves = [("resolve", "DEC-2", "--json"), ("resolve", "DEC-2", "--tree", "default", "--json"),
                ("resolve", "DEC-1", "--json")]
    queries = [("status", "--json"), *resolves, ("check", "--json"), ("check", "--tree", "default", "--json"),
               ("setup", "validate", "--json")]
    first = [world.tessr(repo, *query).out for query in queries]
    assert index_files(repo), "the queries must have filled the derived index"
    shutil.rmtree(repo / ".git/tessera/index")
    for query, before, after in zip(queries, first, [world.tessr(repo, *query).out for query in queries]):
        assert after == before, f"tessr {' '.join(query)} changed once the index was deleted:\n{before}\n{after}"
    refs = world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/")
    client = Client(repo)
    for edit in range(1000):
        write_lf(repo / "docs/dec/a.md", f"# a\n\nedit {edit}, after DEC-2\n")
        verb, method, path, body = FOLLOWERS[edit % len(FOLLOWERS)]
        answered = client.request(method, path, body, start=False)
        assert answered is not None, f"edit {edit}: no engine serves the clone for tessr {verb}"
        status, payload = answered
        assert status == 200 and "error" not in payload and payload.get("exit", 0) == 0, \
            f"edit {edit}: tessr {verb} answered {status}: {payload}"
    after = world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/")
    assert after == refs, f"1 000 edits and their queries moved refs/tessera/*:\n{refs}\n{after}"
    twin = world.root / "twin"
    shutil.copytree(repo, twin, symlinks=True)
    shutil.rmtree(twin / ".git/tessera")
    shutil.rmtree(repo / ".git/tessera/index")
    for clone in (repo, twin):
        for query in resolves:
            world.tessr(clone, *query)
    assert index_files(repo) == index_files(twin), "two clones with the same inputs hold different index bytes"


ANCHORED = """
[registries.dec.document]
kind = "markdown"

[[registries.dec.document.labels]]
on = "heading"
shape = "token"
syntax = " {{#{label}}}"
at = "end"
required = true
"""
"""A Document form of `dec` that writes a label on each heading, so that migrating to it rewrites documents."""


def test_ac37_read_verbs_and_plans_never_write(world):
    repo = history_repo(world, "repo")
    world.git(repo, "mv", "docs/dec/b.md", "docs/dec/b2.md")
    world.commit_all(repo, "a move")
    write_lf(repo / "docs/dec/new.md", "draft\n")
    write_lf(repo / "docs/dec/c.md", "# c\n\nunstaged edit\n")
    before = snapshot(world, repo)
    for argv in (("status",), ("setup", "validate",), ("setup", "validate", "--worktree"), ("resolve", "DEC-2"),
                 ("resolve", "DEC-2", "--tree", "staged"), ("resolve", "DEC-2", "--tree", "default"),
                 ("resolve", "DEC-2", "--tree", "HEAD~1"), ("adopt", "docs/dec", "--plan"),
                 ("setup", "detect", "--plan"), ("setup", "converge", "--plan")):
        answered = world.tessr(repo, *argv, "--json")
        assert answered.code == 0, f"tessr {' '.join(argv)} was refused, so it proves nothing: {answered.out}"
        assert snapshot(world, repo) == before, f"tessr {' '.join(argv)} wrote"
    refused = world.tessr(repo, "registry", "migrate", "dec", "--plan", "--json")
    assert refused.code == 1 and refused.json()["error"]["code"] == "E-MIGRATE-STATE", refused.out
    assert snapshot(world, repo) == before, "a refused tessr registry migrate dec --plan wrote"
    (repo / "docs/dec/new.md").unlink()
    write_lf(repo / "docs/dec/c.md", "# c\n\n## Context\n\nA section.\n")
    world.commit_all(repo, "a section the new form labels")
    world.write_config(repo, FORMS_REGISTRIES + ANCHORED, remote="")
    before = snapshot(world, repo)
    planned = world.tessr(repo, "registry", "migrate", "dec", "--plan", "--json")
    assert planned.code == 0 and planned.json()["diff"], f"no document to rewrite, so it proves nothing: {planned.out}"
    assert snapshot(world, repo) == before, "tessr registry migrate dec --plan wrote"


def test_ac40_shallow_honesty(world):
    remote = world.seeded_remote(PADDED)
    full = world.clone(remote, "full")
    write(full, {"docs/dec/0001-a.md": "# a\n" + "text\n" * 10, "docs/dec/0002-b.md": "# b\n" + "more\n" * 10})
    world.commit_all(full, "documents")
    world.git(full, "push", "-q", "origin", "main")
    assert world.tessr(full, "setup", "converge", "--new-ledger", "dec").code == 0, "numbered by hand after the declaration"
    assert world.tessr(full, "adopt", "docs/dec").code == 0
    world.git(full, "mv", "docs/dec/0002-b.md", "docs/dec/0002-moved.md")
    world.commit_all(full, "a move")
    world.git(full, "push", "-q", "origin", "main")
    assert state(world, full, "DEC-2", "default") == ("followed", "docs/dec/0002-moved.md")
    shallow = world.root / "shallow"
    world.git(world.root, "clone", "-q", "--depth", "1", remote.as_uri(), str(shallow))
    assert world.tessr(shallow, "setup", "converge").code == 0
    result = world.tessr(shallow, "resolve", "DEC-2", "--tree", "default", "--json")
    assert (result.code, result.error()["code"]) == (2, "E-RESOLVE-SHALLOW"), result.out
    assert "fetch --unshallow" in result.error()["next"]
    assert state(world, shallow, "DEC-1", "default") == ("bound", "docs/dec/0001-a.md"), "no history needed here"
    graft = full / ".git/info/grafts"
    graft.parent.mkdir(exist_ok=True)
    write_lf(graft, world.git(full, "rev-parse", "HEAD") + "\n")
    grafted = world.tessr(full, "resolve", "DEC-2", "--tree", "default", "--json")
    assert (grafted.code, grafted.error()["code"]) == (2, "E-RESOLVE-SHALLOW"), grafted.out
    assert grafted.error()["next"] == "git replace --convert-graft-file"


def test_ac40_a_blob_the_clone_lacks_is_named_never_read_as_no_move(world):
    remote, clone = dec_clone(world)
    for key, value in (("maintenance.auto", "false"), ("gc.auto", "0")):  # git's own upkeep changes what is copied below
        world.git(clone, "config", key, value)
    text = "# a\n" + "text\n" * 10
    write(clone, {"docs/dec/0001-a.md": text})
    world.commit_all(clone, "a document")
    world.git(clone, "push", "-q", "origin", "main")
    assert world.tessr(clone, "adopt", "docs/dec").code == 0
    blob = world.git(clone, "rev-parse", "HEAD:docs/dec/0001-a.md")
    world.git(clone, "mv", "docs/dec/0001-a.md", "docs/dec/0001-moved.md")
    (clone / "docs/dec/0001-moved.md").write_bytes(text.replace("\n", "\r\n").encode())
    world.git(clone, "-c", "core.autocrlf=false", "add", "-A")
    world.git(clone, "commit", "-q", "-m", "moved, with other line ends")
    twin = world.root / "twin"
    shutil.copytree(clone, twin, ignore=shutil.ignore_patterns("tessera"))
    shutil.copytree(clone / ".git/refs/tessera", twin / ".git/refs/tessera", dirs_exist_ok=True)
    world.clones.append(twin)
    assert state(world, clone, "DEC-1", "HEAD") == ("followed", "docs/dec/0001-moved.md"), "the control: a proven move"
    loose = twin / ".git/objects" / blob[:2] / blob[2:]
    loose.chmod(0o644)
    loose.unlink()
    for argv in (("resolve", "DEC-1"), ("check",)):
        told = world.tessr(twin, *argv)
        assert told.code == 2 and "error[E-GIT]" in told.err and blob in told.err, f"{argv}: {told.out}{told.err}"
        assert re.search(rf"next: fetch the object: git .*\bfetch .* origin {blob}(;|$)", told.err, re.M), told.err
        assert "unbound" not in told.out + told.err, f"{argv}: {told.out}{told.err}"


RELOCATED = EXAMPLE_REGISTRIES.replace('kind = "directory"\npath = "docs/dec"\n',
                                       'kind = "file"\npath = "docs/dec.md"\n\n[registries.dec.rows]\non = "heading"\n'
                                       'level = 2\nsyntax = "{id} — {title}"\n')
UNSHALLOW = "git fetch --unshallow"


def test_ac40_a_relocated_entry_in_a_shallow_clone_is_shallow_never_unbound(world):
    """`dec`, a directory Registry of two entries, relocated to a File registry with heading rows, the relocation
    landed: a depth-1 clone, its Ledgers fetched, before `tessr sync`, reads each Entry's number through a former
    declaration its history does not hold, so `resolve` and `brief` answer `E-RESOLVE-SHALLOW` (exit 2) with the
    unshallow `next:`, no output names `tessr relink`, and `list` prints neither Entry `unbound`. Once a full clone
    syncs, the same depth-1 clone, its Ledgers fetched again, resolves both, `bound`."""
    remote = world.seeded_remote(EXAMPLE_REGISTRIES)
    full = world.clone(remote, "full")
    assert world.tessr(full, "setup", "converge").code == 0
    write(full, {"docs/dec/DEC-1.md": "# DEC-1 — One\n\nBody one.\n", "docs/dec/DEC-2.md": "# DEC-2 — Two\n\nBody two.\n"})
    world.commit_all(full, "documents")
    world.git(full, "push", "-q", "origin", "main")
    assert world.tessr(full, "adopt", "docs/dec").code == 0
    world.write_config(full, RELOCATED)
    migrated = world.tessr(full, "registry", "migrate", "dec")
    assert migrated.code == 0, migrated.out + migrated.err
    world.commit_all(full, "dec becomes one file")
    world.git(full, "push", "-q", "origin", "main")
    assert state(world, full, "DEC-1", "default") == ("other-kind", "docs/dec.md"), "the premise: bound, other kind"
    shallow = world.root / "shallow"
    world.git(world.root, "clone", "-q", "--depth", "1", remote.as_uri(), str(shallow))
    assert world.tessr(shallow, "setup", "converge").code == 0
    outputs = []
    for verb in ("resolve", "brief"):
        for number in (1, 2):
            human = world.tessr(shallow, verb, f"DEC-{number}")
            answer = world.tessr(shallow, verb, f"DEC-{number}", "--json")
            outputs += [human.out + human.err, answer.out]
            assert (answer.code, answer.error()["code"], answer.error()["next"]) == (2, "E-RESOLVE-SHALLOW", UNSHALLOW), \
                f"tessr {verb} DEC-{number}: exit {answer.code}\n{answer.out}"
    listed = world.tessr(shallow, "status", "dec")
    outputs.append(listed.out + listed.err)
    assert listed.code == 0 and "unbound" not in listed.out, listed.out
    assert not [output for output in outputs if "tessr relink" in output], "\n".join(outputs)
    assert world.tessr(full, "sync").code == 0
    assert world.tessr(shallow, "setup", "converge").code == 0
    assert [state(world, shallow, f"DEC-{number}", "default") for number in (1, 2)] == \
        [("bound", "docs/dec.md"), ("bound", "docs/dec.md")], "synced, the Ledger alone binds both"


def test_sync_records_moves_proven_on_the_default_branch(world):
    remote, clone = dec_clone(world)
    write(clone, {"docs/dec/0001-a.md": "# a\n", "docs/dec/0002-b.md": "# b\n"})
    world.commit_all(clone, "documents")
    world.git(clone, "push", "-q", "origin", "main")
    assert world.tessr(clone, "adopt", "docs/dec").code == 0
    world.git(clone, "mv", "docs/dec/0002-b.md", "docs/dec/0002-renamed.md")
    world.commit_all(clone, "rename")
    world.git(clone, "push", "-q", "origin", "main")
    world.git(clone, "fetch", "-q", "origin")
    result = world.tessr(clone, "sync", "--json")
    assert result.code == 0, result.out
    assert result.json()["moves"] == [{"id": "DEC-2", "from": "docs/dec/0002-b.md", "to": "docs/dec/0002-renamed.md"}]
    assert world.ledger_file(remote, REF, "op") == "record-move 2\n"
    assert entries(world, remote)[1] == ("2", "active", "0002-renamed.md")
    assert state(world, clone, "DEC-2", "default") == ("bound", "docs/dec/0002-renamed.md")
    assert world.tessr(clone, "sync", "--json").json()["moves"] == []


@pytest.mark.parametrize("argv, code, exit_code", [
    (("adopt", "docs/dec/absent.md"), "E-ADOPT-MISSING", 1),
    (("adopt", "elsewhere.md"), "E-ADOPT-OUTSIDE", 1),
    (("resolve", "DEC-000"), "E-RESOLVE-ADDRESS", 1),
    (("resolve", "DEC-99"), "E-RESOLVE-UNKNOWN", 1),
    (("resolve", "DEC-1.nowhere"), "E-RESOLVE-SECTION", 1),
    (("resolve", "DEC-2"), "E-ENTRY-UNBOUND", 1),
    (("resolve", "DEC-3.x"), "E-FORM-ANCHOR", 1),
    (("resolve", "SPEC-1.4"), "E-FORM-LABEL", 1),
    (("retire", "--now", "DEC-99"), "E-RETIRE-STATE", 1),
    (("relink", "DEC-1", "docs/dec/spare.md"), "E-RELINK-STATE", 1),
    (("relink", "DEC-2", "docs/spec/SPEC-1.md"), "E-RELINK-TARGET", 1),
    (("registry", "migrate", "spec", "--plan"), "E-MIGRATE-FORM", 1),
])
def test_ac39_error_shape(world, argv, code, exit_code):
    files = {"docs/dec/DEC-1.md": "# one\n", "docs/dec/DEC-2.md": "# two\n",
             "docs/dec/DEC-3.md": "# three\n\n## A {#dup}\n\n## B {#dup}\n", "docs/spec/SPEC-1.md": "# s\n\n## Plain\n"}
    repo = local_repo_with(world, files, adopt=("docs/dec", "docs/spec"))
    (repo / "docs/dec/DEC-2.md").unlink()
    write_lf(repo / "docs/dec/spare.md", "spare\n")
    write_lf(repo / "elsewhere.md", "not in a registry\n")
    world.write_config(repo, FORMS_REGISTRIES.replace('shape = "code"', 'shape = "token"'), remote="")
    result = world.tessr(repo, *argv)
    first = result.err.splitlines()[0]
    match = SHAPE.match(first)
    assert match is not None and match.group(1) == code, f"tessr {' '.join(argv)}: {result.err!r}"
    assert result.err.splitlines()[-1].startswith("  next: ")
    printed = result.err.splitlines()[-1].removeprefix("  next: ")
    assert paste_defects(printed) == [], f"AC-39 judges the next: as printed: {printed!r}"
    if code == "E-MIGRATE-FORM":
        assert "tessr setup detect --apply" not in result.err.splitlines()[1], "no E-MIGRATE-FORM names detect --apply (AC-280)"
    assert result.code == exit_code


def test_adopt_across_registries_pushes_once_and_names_a_landing_in_part(world, monkeypatch):
    """ADR-5.2, ADR-2.2 (*One push for several ledgers*): an adoption across registries writes one Ledger commit per
    registry in one step. A concurrent mint in `spec` made in the window, after the commits are built and before
    they are written, loses `spec` alone; built again on the moved head, `spec`'s commit is refused (the concurrent
    mint renders SPEC-1.md itself, so the refusal is E-ADOPT-KNOWN), which exits 1 naming `dec` landed, with its id,
    and `spec` not landed, and writes nothing more."""
    from tessr.registries.allocator import Allocator
    from tessr.foundation.errors import TesseraError
    from tessr.engine.service import Service

    repo = local_repo_with(world, {"docs/dec/.keep.md": "", "docs/spec/.keep.md": ""})
    write(repo, {"docs/dec/DEC-5.md": "# DEC-5\n", "docs/spec/SPEC-1.md": "# SPEC-1\n"})
    world.commit_all(repo, "two numbered documents")
    original = Allocator._write_refs
    injected: list[list[str]] = []
    written: list[list[str]] = []

    def in_the_window(self, writes):
        if not injected:
            injected.append(sorted(writes))
            mint_in(Allocator(self.git, self.runtime, self.state), self.state.registries["spec"], ["Concurrent"])
        written.append(sorted(writes))
        return original(self, writes)

    monkeypatch.setattr(Allocator, "_write_refs", in_the_window)
    with pytest.raises(TesseraError) as refused:
        Service(repo).adopt(["docs/spec/SPEC-1.md", "docs/dec/DEC-5.md"], False)
    diagnostic, = refused.value.diagnostics
    assert (diagnostic.code, refused.value.exit_code) == ("E-ADOPT-KNOWN", 1), diagnostic
    assert diagnostic.message.endswith("; already landed: dec (DEC-5); not landed: spec"), diagnostic.message
    assert injected == [["dec", "spec"]], f"the adoption's first write must carry both ledgers: {injected}"
    assert written == [["spec"], ["dec", "spec"]], f"the concurrent mint's write, then the adoption's one: {written}"
    assert "5\tactive\tDEC-5.md\t" in world.ledger_file(repo, "refs/tessera/alloc/dec", "entries")
    assert world.ledger_file(repo, "refs/tessera/alloc/spec", "op") == "mint 1 Concurrent\n"


# -- AC-200: a move with a line-ending flip -------------------------------------------------------------------------

DECISIONS_REGISTRIES = EXAMPLE_REGISTRIES.replace('path = "docs/dec"\n', 'path = "docs/decisions"\n')
DECISION = "# Verdict\n\nThe first line of the decision.\nThe second line.\n\n## Why\n\nBecause.\n"
FLIPPED = "docs/decisions/DEC-3-verdict.md"
PREVIOUS_BUILD = "0" * 64


def decisions_clone(world, name: str) -> tuple[Path, Path]:
    """`DEC-3` adopted at `docs/decisions/DEC-3.md` with LF line endings on the pushed default branch, `DEC-1`
    beside it, with `core.autocrlf=false` and no attributes."""
    world.git(world.root, "config", "--global", "core.autocrlf", "false")
    remote = world.seeded_remote(DECISIONS_REGISTRIES, extra={
        "docs/decisions/DEC-1.md": "# One\n\nThe first decision.\n", "docs/decisions/DEC-3.md": DECISION})
    clone = world.clone(remote, name)
    assert world.tessr(clone, "setup", "converge").code == 0, "convergence adopts the numbered files"
    assert state(world, clone, "DEC-3", "HEAD") == ("bound", "docs/decisions/DEC-3.md")
    return remote, clone


def _crlf(text: str) -> bytes:
    return text.replace("\n", "\r\n").encode("utf-8")


def _bare_cr(text: str) -> bytes:
    return text.replace("\n", "\r").encode("utf-8")


def _one_more(text: str) -> bytes:
    return _crlf(text.replace("Because.", "Because!."))


def move_in_one_step(world, repo: Path, variant: str, writes: dict[str, bytes]) -> str:
    """One step that deletes `DEC-3.md` and writes `writes`: a commit, the index or the working tree; the tree
    label that judges that step."""
    (repo / "docs/decisions/DEC-3.md").unlink()
    for rel, data in writes.items():
        (repo / rel).write_bytes(data)
    if variant == "worktree":
        return "worktree"
    world.git(repo, "add", "-A", "docs/decisions")
    if variant == "staged":
        return "staged"
    world.git(repo, "commit", "-q", "-m", "move DEC-3 and rewrite its line endings")
    return "HEAD"


def findings(world, repo: Path, tree: str) -> tuple[int, list[tuple[str, str]]]:
    result = world.tessr(repo, "check", "--tree", tree, "--json")
    errors = result.json().get("errors", []) if result.out else []
    return result.code, sorted((error["code"], error["location"].split(":", 1)[0]) for error in errors)


def plant_previous_walks(world, repo: Path) -> int:
    """Rewrite the clone's derived index as a previous build (raw blob ids) left it: each walk record moved to that
    build's directory under the same key, its tracks the byte rule's at the same tip. The count of records
    planted."""
    git = Git(repo)
    planted = 0
    walks = index_root(repo) / "walks"
    previous = repo / ".git/tessera/index" / PREVIOUS_BUILD / "walks"
    previous.mkdir(parents=True, exist_ok=True)
    for record_file in sorted(walks.glob("*.json")):
        record = json.loads(record_file.read_bytes())
        record_file.unlink()
        key, value = record["key"], record["value"]
        tracks = {locator: history.Track() for locator in key["locators"]}
        for _, _, step in history.log_steps(git, value["tip"], tuple(key["path"].split("\n"))):
            for locator, track in tracks.items():
                if locator in step.added:
                    track.seen, track.current = True, locator
                elif track.current is not None and track.current in step.deleted:
                    targets = [path for path, blob in step.added.items()
                               if blob == step.deleted[track.current] and path not in tracks]
                    track.current = targets[0] if len(targets) == 1 else None
        payload = {"key": key, "value": {"tip": value["tip"], "tracks": {
            locator: track.to_json() for locator, track in sorted(tracks.items())}}}
        digest = hashlib.sha256(canonical_json(key)).hexdigest()
        (previous / f"{digest}.json").write_bytes(canonical_json(payload) + b"\n")
        planted += 1
    return planted


@pytest.mark.parametrize("variant", ["committed", "staged", "worktree"])
@pytest.mark.parametrize("flip", [_crlf, _bare_cr], ids=["crlf", "bare-cr"])
def test_ac200_a_move_with_a_line_ending_flip_is_followed(world, variant, flip):
    _, repo = decisions_clone(world, f"{variant}-{flip.__name__.strip('_')}")
    tree = move_in_one_step(world, repo, variant, {FLIPPED: flip(DECISION)})
    expected = ("followed", FLIPPED)
    assert state(world, repo, "DEC-3", tree) == expected, f"--tree {tree}: {state(world, repo, 'DEC-3', tree)}"
    assert findings(world, repo, tree) == (0, []), f"check --tree {tree}: {findings(world, repo, tree)}"
    world.tessr(repo, "system", "engine", "stop")
    shutil.rmtree(repo / ".git/tessera/index")
    assert state(world, repo, "DEC-3", tree) == expected, f"--tree {tree} after deleting the derived index"
    if variant == "committed":
        world.tessr(repo, "system", "engine", "stop")
        assert plant_previous_walks(world, repo) > 0, "no walk record to plant"
        assert state(world, repo, "DEC-3", tree) == expected, \
            f"--tree {tree} read a walk the previous engine cached under the byte rule"


@pytest.mark.parametrize("variant", ["committed", "staged", "worktree"])
def test_ac200_a_flip_with_an_edit_is_not_followed(world, variant):
    _, repo = decisions_clone(world, f"{variant}-edit")
    tree = move_in_one_step(world, repo, variant, {FLIPPED: _one_more(DECISION)})
    assert state(world, repo, "DEC-3", tree) == ("E-ENTRY-UNBOUND", None), tree
    unbound, unregistered = ("E-ENTRY-UNBOUND", "docs/decisions/DEC-3.md"), ("E-ENTRY-UNREGISTERED", FLIPPED)
    if variant == "worktree":
        assert findings(world, repo, tree) == (1, [unbound]), \
            f"check --tree worktree allows an unregistered file (C3): {findings(world, repo, tree)}"
        world.git(repo, "add", "-A", "docs/decisions")
        tree = "staged"
    assert findings(world, repo, tree) == (1, [unbound, unregistered]), \
        f"check --tree {tree}: {findings(world, repo, tree)}"


@pytest.mark.parametrize("variant", ["committed", "staged", "worktree"])
def test_ac200_two_copies_equal_once_line_endings_are_lf_end_the_chain(world, variant):
    _, repo = decisions_clone(world, f"{variant}-copies")
    tree = move_in_one_step(world, repo, variant, {"docs/decisions/copy-a.md": _crlf(DECISION),
                                                   "docs/decisions/copy-b.md": DECISION.encode("utf-8")})
    assert state(world, repo, "DEC-3", tree) == ("E-ENTRY-UNBOUND", None), \
        f"--tree {tree}: two copies equal under the canonical form, one byte-identical, followed DEC-3"


def test_ac200_sync_records_the_followed_move_with_its_own_blob(world):
    remote, repo = decisions_clone(world, "sync")
    move_in_one_step(world, repo, "committed", {FLIPPED: _crlf(DECISION)})
    world.git(repo, "push", "-q", "origin", "main")
    result = world.tessr(repo, "sync", "--json")
    assert result.code == 0, result.out
    assert result.json()["moves"] == [{"id": "DEC-3", "from": "docs/decisions/DEC-3.md", "to": FLIPPED}], result.out
    blob = world.git(repo, "rev-parse", f"HEAD:{FLIPPED}")
    assert f"3\tactive\tDEC-3-verdict.md\t{blob}\n" in world.ledger_file(remote, REF, "entries"), \
        world.ledger_file(remote, REF, "entries")
    assert state(world, repo, "DEC-3", "default") == ("bound", FLIPPED)


# -- AC-174: adopting under a number the name contradicts -----------------------------------------------------------

RETRY = "docs/dec/DEC-5-retry-budget.md"
TITLED = "{PREFIX}-{n}-{title}.md"
RETRY_KEPT = ("to adopt it as DEC-5, the number its name states: mv -n docs/dec/DEC-5-retry-budget.md docs/dec/DEC-5.md "
              "&& tessr adopt docs/dec/DEC-5.md --plan")
"""The first choice of `E-ADOPT-NAME-NUMBER`'s `next:` for `RETRY` while no row holds 5 (ADR-5.2): the rename to the
declared template's rendering of the number its name states, then the adoption there."""
EXCLUDE_DEC = "if it is no record: exclude it in registries.dec.storage.exclude"


def planned_then_adopted(stdout: str) -> tuple[str, list[str]]:
    """The first and last two lines of a route that ran an adoption's plan, then the apply it named: the plan's row,
    its last `next:` and the apply's row, the plan's ledger and configuration lines between them naming commits."""
    lines = stdout.splitlines()
    return lines[0], lines[-2:]


def contradicted_repo(world, name: str, registries: str = FORMS_REGISTRIES, last: str = "docs/dec/DEC-28.md") -> Path:
    """Registry `dec` as `registries` declares it (the default template `{PREFIX}-{n}.md` unless it says otherwise), its
    counter at 28 (`DEC-28` adopted at `last`), with `DEC-5-retry-budget.md` and `notes.md` unregistered beside
    it."""
    repo = local_repo_with(world, {last: "# Twenty-eight\n"}, registries, name=name)
    assert state(world, repo, "DEC-28", "HEAD") == ("bound", last)
    write(repo, {RETRY: "# Retry budget\n", "docs/dec/notes.md": "# Notes\n"})
    return repo


def ledger_heads(world, repo: Path) -> str:
    return world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/")


def test_ac174_adopting_under_a_number_the_name_contradicts_is_refused(world):
    repo = contradicted_repo(world, "repo")
    before = ledger_heads(world, repo)
    for plan in ((), ("--plan",)):
        result = world.tessr(repo, "adopt", RETRY, "docs/dec/notes.md", *plan, "--json")
        error = result.error()
        assert (result.code, error["code"], error["location"]) == (1, "E-ADOPT-NAME-NUMBER", RETRY), result.out
        assert TITLED in error["message"] and "DEC-5" in error["message"] and error["found"] == "5", error
        assert error["next"] == (f"{RETRY_KEPT}; to number every such file by its name: declare {TITLED} as "
                                 "registries.dec.storage.file_name, which takes "
                                 f"effect once .tessera/registries.toml lands on the default branch; {EXCLUDE_DEC}"), error
        assert ledger_heads(world, repo) == before, f"adopt {plan}: a refused adoption moved a ledger ref"
    text = world.tessr(repo, "adopt", RETRY, "docs/dec/notes.md")
    assert text.err.startswith(f"tessr: error[E-ADOPT-NAME-NUMBER]: {RETRY}: the name states DEC-5 under {TITLED}, "
                               "a template registry dec does not declare; expected no number in the name of a file "
                               "{PREFIX}-{n}.md does not number, found 5.\n"), text.err
    whole = world.tessr(repo, "adopt", "docs/dec", "--json")
    assert (whole.code, whole.error()["code"]) == (1, "E-ADOPT-NAME-NUMBER"), whole.out
    assert ledger_heads(world, repo) == before
    alone = world.tessr(repo, "adopt", "docs/dec/notes.md", "--json")
    assert alone.code == 0 and adopted_ids(alone.json()) == [("DEC-29", "docs/dec/notes.md")], alone.out


def test_ac174_check_names_the_rename_the_adoption_needs_and_the_plan_for_a_name_stating_none(world):
    """`check`'s `E-ENTRY-UNREGISTERED` for `RETRY`, whose name states a number off the declared template,
    names the rename `E-ADOPT-NAME-NUMBER` names first, then the plan under the new name, and its message says the
    adoption is for good; `notes.md`, whose name states none, keeps `tessr adopt <path> --plan`."""
    repo = contradicted_repo(world, "checked")
    findings = {item["location"]: item for item in world.tessr(repo, "check", "--json").json()["unfinished"]
                if item["code"] == "E-ENTRY-UNREGISTERED"}
    assert sorted(findings) == [RETRY, "docs/dec/notes.md"], findings
    assert findings[RETRY]["next"] == RETRY_KEPT, findings[RETRY]
    assert findings[RETRY]["message"].endswith("; adopting it gives it a number for good"), findings[RETRY]
    assert findings["docs/dec/notes.md"]["next"] == "tessr adopt docs/dec/notes.md --plan", findings
    (repo / "docs/dec/DEC-28.md").unlink()
    unbound = {item["location"]: item["next"] for item in world.tessr(repo, "check", "--json").json()["unfinished"]
               if item["code"] == "E-ENTRY-UNREGISTERED"}
    assert unbound[RETRY] == (f"if it is that entry: tessr relink DEC-28 {RETRY}; if it is a new document: "
                              f"{RETRY_KEPT.split(': ', 1)[1]}"), unbound


def test_ac174_the_declared_template_numbers_it(world):
    registries = FORMS_REGISTRIES.replace('path = "docs/dec"\n', 'path = "docs/dec"\nfile_name = "' + TITLED + '"\n')
    repo = contradicted_repo(world, "titled", registries, "docs/dec/DEC-28-twenty-eight.md")
    result = world.tessr(repo, "adopt", RETRY, "--json")
    assert result.code == 0 and adopted_ids(result.json()) == [("DEC-5", RETRY)], result.out


def test_ac174_a_year_is_refused_too(world):
    repo = local_repo_with(world, {"docs/dec/DEC-28.md": "# Twenty-eight\n"}, name="year")
    write(repo, {"docs/dec/2024-roadmap.md": "# Roadmap\n"})
    result = world.tessr(repo, "adopt", "docs/dec/2024-roadmap.md", "--json")
    error = result.error()
    assert (result.code, error["code"], error["found"]) == (1, "E-ADOPT-NAME-NUMBER", "2024"), result.out
    assert "{n}-{title}.md" in error["message"] and "DEC-2024" in error["message"], error
    assert error["next"] == NO_TEMPLATE_NEXT, error


def test_ac174_the_hook_refuses_the_same_way(world, tmp_path):
    repo = contradicted_repo(world, "hooked")
    policy = FORMS_REGISTRIES + "\n[policy]\nadopt_on_commit = true\n"
    world.write_config(repo, policy, remote="")
    world.git(repo, "add", ".tessera/registries.toml")
    world.git(repo, "commit", "-q", "-m", "consent to adoption on commit")
    assert world.tessr(repo, "setup", "hooks").code == 0
    world.git(repo, "add", RETRY)
    before = ledger_heads(world, repo)
    refused = run_bounded(["git", "commit", "-q", "-m", "a contradicted name"], cwd=repo,
                          env={**world.env, **shim(tmp_path)}, capture_output=True, encoding="utf-8")
    assert refused.returncode != 0 and f"error[E-ADOPT-NAME-NUMBER]: {RETRY}: " in refused.stderr, refused.stderr
    assert ledger_heads(world, repo) == before, "a refused hooked adoption moved a ledger head"


DATED_DEC = ("docs/dec/2026-08-18-v1.md", "docs/dec/2026-09-01-v2.md")
ROADMAP = "docs/dec/2024-roadmap.md"
NO_TEMPLATE_NEXT = ("to adopt it under the counter's next number, its name stating none: mv -n docs/dec/2024-roadmap.md "
                    f"docs/dec/roadmap.md && tessr adopt docs/dec/roadmap.md --plan; {EXCLUDE_DEC}")
"""The `next:` of `ROADMAP`, whose number is a year: no template, and the rename to its title alone."""


def dated_repo(world, name: str, extra: dict[str, str] | None = None) -> Path:
    """Registry `dec` under the default template, its counter at 28 (`DEC-28` adopted), the two dated files beside it,
    unregistered, and `extra`."""
    repo = local_repo_with(world, {"docs/dec/DEC-28.md": "# Twenty-eight\n"}, name=name)
    write(repo, {**{path: "# Dated\n" for path in DATED_DEC}, **(extra or {})})
    return repo


def test_ac174_a_dated_name_is_no_number_its_plan_line_says_so_and_the_apply_adopts_it_so(world):
    repo = dated_repo(world, "dated")
    before = ledger_heads(world, repo)
    plan = world.tessr(repo, "adopt", *DATED_DEC, "--plan")
    assert plan.code == 0, plan.out + plan.err
    expected = [f"would adopt DEC-29\t{DATED_DEC[0]}\t(not numbered: a date)",
                f"would adopt DEC-30\t{DATED_DEC[1]}\t(not numbered: a date)"]
    assert plan.out.splitlines()[:2] == expected, plan.out
    assert ledger_heads(world, repo) == before, "a plan moved a ledger head"
    applied = world.tessr(repo, "adopt", *DATED_DEC, "--json")
    assert applied.code == 0 and adopted_ids(applied.json()) == [("DEC-29", DATED_DEC[0]), ("DEC-30", DATED_DEC[1])], \
        applied.out
    assert all(row.get("dated") is True for report in applied.json()["registries"] for row in report["adopted"]), \
        applied.out


def test_ac174_a_dated_name_is_never_refused_name_number_by_any_template(world):
    for source in ("{PREFIX}-{n}.md", "{n}-{title}.md", "{n:04}-{title}.md"):
        registries = FORMS_REGISTRIES.replace('path = "docs/dec"\n', f'path = "docs/dec"\nfile_name = "{source}"\n')
        repo = local_repo_with(world, {}, registries, name=f"declared-{source.count('{')}-{len(source)}")
        write(repo, {path: "# Dated\n" for path in DATED_DEC})
        result = world.tessr(repo, "adopt", "docs/dec", "--plan", "--json")
        assert result.code == 0, f"{source}: {result.out}{result.err}"
        rows = [row for report in result.json()["registries"] for row in report["adopted"]]
        assert [row.get("dated") for row in rows] == [True, True], f"{source}: {rows}"


def test_ac174_beside_dated_files_a_year_is_refused_naming_no_template(world):
    repo = dated_repo(world, "roadmap", {ROADMAP: "# Roadmap\n"})
    result = world.tessr(repo, "adopt", ROADMAP, "--json")
    error = result.error()
    assert (result.code, error["code"], error["found"]) == (1, "E-ADOPT-NAME-NUMBER", "2024"), result.out
    assert error["next"] == NO_TEMPLATE_NEXT, error


def test_ac174_a_template_that_would_number_two_files_once_is_not_named(world):
    repo = contradicted_repo(world, "twice")
    write(repo, {"docs/dec/DEC-6-a.md": "# A\n", "docs/dec/DEC-6-b.md": "# B\n"})
    result = world.tessr(repo, "adopt", RETRY, "--json")
    error = result.error()
    error = error[0] if isinstance(error, list) else error
    assert (error["code"], error["location"], error["next"]) == ("E-ADOPT-NAME-NUMBER", RETRY,
                                                                 f"{RETRY_KEPT}; {EXCLUDE_DEC}"), result.out


def test_ac174_a_template_that_would_refuse_a_candidate_is_not_named(world):
    repo = contradicted_repo(world, "refuses")
    write(repo, {"docs/dec/DEC-0-zero.md": "# Zero\n"})
    error = world.tessr(repo, "adopt", RETRY, "--json").error()
    error = error[0] if isinstance(error, list) else error
    assert (error["location"], error["next"]) == (RETRY, f"{RETRY_KEPT}; {EXCLUDE_DEC}"), error


def test_ac174_the_first_choice_of_the_next_runs_as_printed_and_adopts_the_number_the_name_states(world, tmp_path):
    repo = contradicted_repo(world, "kept")
    route = world.tessr(repo, "adopt", RETRY, "--json").error()["next"]
    ran = run_route(route, lambda command: run_bounded(["sh", "-c", command], cwd=repo,
                                                       env={**world.env, **shim(tmp_path)}, capture_output=True,
                                                       encoding="utf-8"))
    assert (ran.returncode, planned_then_adopted(ran.stdout)) == (0, (
        "would adopt DEC-5\tdocs/dec/DEC-5.md",
        ["next: tessr adopt docs/dec/DEC-5.md", "adopted DEC-5\tdocs/dec/DEC-5.md"])), \
        f"{route}\n{ran.stdout}{ran.stderr}"


def test_ac174_a_number_a_row_holds_is_renamed_away_and_adopted_under_the_next_one_never_offered_its_template(
        world, tmp_path):
    """The loop of the second quickstart run (ADR-5.2): `check` names, for the unregistered file, the rename the
    adoption's refusal names first, and `adopt`'s `next:` leads to an adoption, never back to `tessr adopt` of
    the same file."""
    repo = local_repo_with(world, {"docs/dec/DEC-5.md": "# Five\n"}, FORMS_REGISTRIES, name="taken")
    write(repo, {"docs/dec/0005-use-kafka.md": "# Use Kafka\n"})
    world.git(repo, "add", "docs/dec/0005-use-kafka.md")
    renamed = ("to adopt it under the counter's next number, its name stating none: git mv docs/dec/0005-use-kafka.md "
               "docs/dec/use-kafka.md && tessr adopt docs/dec/use-kafka.md --plan")
    checked = world.tessr(repo, "check", "--json")
    assert [item["next"] for item in checked.json()["unfinished"] if item["location"] == "docs/dec/0005-use-kafka.md"] \
        == [renamed], checked.out
    error = world.tessr(repo, "adopt", "docs/dec/0005-use-kafka.md", "--json").error()
    assert error["next"] == f"{renamed}; {EXCLUDE_DEC}", error
    ran = run_route(error["next"], lambda command: run_bounded(["sh", "-c", command], cwd=repo,
                                                               env={**world.env, **shim(tmp_path)},
                                                               capture_output=True, encoding="utf-8"))
    assert (ran.returncode, planned_then_adopted(ran.stdout)) == (0, (
        "would adopt DEC-6\tdocs/dec/use-kafka.md",
        ["next: tessr adopt docs/dec/use-kafka.md", "adopted DEC-6\tdocs/dec/use-kafka.md"])), \
        ran.stdout + ran.stderr


def test_ac174_detect_labels_the_file(world):
    repo = contradicted_repo(world, "detected")
    result = world.tessr(repo, "setup", "detect", "dec", "--plan", "--json")
    assert result.code == 0, result.out
    proposal = next(item for item in result.json()["registries"] if item["registry"] == "dec")
    assert proposal["file_name"] is None, f"the proposal no longer keeps the default template: {proposal}"
    files = {row["path"]: row for row in proposal["files"]}
    assert files[RETRY]["outcome"] == "not-numbered" and files[RETRY]["stated"] == {
        "template": TITLED, "number": 5, "proposed": "{PREFIX}-{n}.md"}, files
    assert files["docs/dec/notes.md"]["stated"] is None, files
    text = world.tessr(repo, "setup", "detect", "dec", "--plan", "--verbose")
    assert f"  {RETRY}\tnumbered 5 by {TITLED}, not by the proposed {{PREFIX}}-{{n}}.md" in text.out.splitlines(), \
        text.out
    assert "a template this registry does not declare" not in text.out + text.err, "AC-385 names both templates"


# -- AC-215: a name padded where its candidate is not states its number ---------------------------------------------

SPEC_REGISTRIES = """\
schema = 15

[project]
name = "padded"

[registries.spec]
prefix = "SPEC"
title = "Specs"
counter_start = 1

[registries.spec.storage]
kind = "directory"
path = "docs/spec"
"""
SPEC_TITLED = SPEC_REGISTRIES + 'file_name = "{PREFIX}-{n}-{title}.md"\n'
PADDED_NAME = "docs/spec/SPEC-006.md"
PADDED_TWIN = "{PREFIX}-{n:03}.md"


def test_ac215_adopt_refuses_a_padded_name_its_twin_numbers(world):
    repo = local_repo_with(world, {"docs/spec/SPEC-1-intro.md": "# Intro\n", "docs/spec/SPEC-2-scope.md": "# Scope\n"},
                           SPEC_TITLED, "padded")
    assert state(world, repo, "SPEC-2", "HEAD") == ("bound", "docs/spec/SPEC-2-scope.md")
    write(repo, {PADDED_NAME: "# Six\n"})
    before = ledger_heads(world, repo)
    for plan in ((), ("--plan",)):
        result = world.tessr(repo, "adopt", PADDED_NAME, *plan, "--json")
        error = result.error()
        assert (result.code, error["code"], error["location"]) == (1, "E-ADOPT-NAME-NUMBER", PADDED_NAME), result.out
        assert PADDED_TWIN in error["message"] and "SPEC-6" in error["message"] and error["found"] == "6", error
        assert (PADDED_TWIN in error["next"] and "rename" in error["next"]
                and "registries.spec.storage.exclude" in error["next"]), error
        assert ledger_heads(world, repo) == before, f"adopt {plan}: a refused adoption moved a ledger ref"
    detected = world.tessr(repo, "setup", "detect", "spec", "--plan", "--verbose")
    assert detected.code == 0 and detected.out.splitlines()[0] == "no change to the configuration", detected.out
    label = f"  {PADDED_NAME}\tnumbered 6 by {PADDED_TWIN}, not by the proposed {{PREFIX}}-{{n}}-{{title}}.md"
    assert label in detected.out.splitlines(), detected.out


def test_ac215_detect_proposes_the_padded_twin(world):
    repo = world.repo("twin")
    world.write_config(repo, SPEC_REGISTRIES, remote="")
    world.commit_all(repo, "configuration")
    write(repo, {"docs/spec/SPEC-001.md": "# One\n", "docs/spec/SPEC-002.md": "# Two\n",
                 "docs/spec/SPEC-010.md": "# Ten\n"})
    plan = world.tessr(repo, "setup", "detect", "--plan", "--json")
    assert plan.code == 0, plan.out + plan.err
    added = [line for line in plan.json()["diff"].splitlines() if line.startswith("+") and not line.startswith("+++")]
    assert added == ['+file_name = "{PREFIX}-{n:03}.md"'], \
        plan.json()["diff"]
    applied = world.tessr(repo, "setup", "detect")
    assert applied.code == 0, applied.err
    again = world.tessr(repo, "setup", "detect", "--plan", "--json")
    assert again.code == 0 and again.json()["diff"] == "", again.json()["diff"]
