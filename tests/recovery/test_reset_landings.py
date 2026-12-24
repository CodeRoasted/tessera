"""A reset judges by the commit at which the remote's default branch stands, never by the clone's last fetch of it, and
a landing after that read voids its apply (ADR-13.2). `old` holds `DEC-1` and `DEC-2`, landed, and has fetched nothing
since; what the team landed afterwards says which of its numbers are in use."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from support.installed import CONFIGURATION, decision, edit, findings, installed, land, ok
from support.landed import HEAD, landed_repo
from support.stale import (ALLOC, PLACES, RESET, and_back, applied, cloned, confirmed, digest, keeps, plan,
                           prefix_changed, printed, recorded, renamed_by_the_template, sound, stale, synced,
                           template)
from support.world import World, command_shim, path_first, run_bounded, write_lf

RAISED = ("counter_start = 1\n", "counter_start = 100\n")


def readme_alone(world: World, author: Path) -> None:
    write_lf(author / "README.md", "# The project, described\n")


landings = pytest.mark.parametrize("change", [prefix_changed, readme_alone], ids=["the prefix", "README.md alone"])


def moved(world: World, remote: Path, refused, before: dict[str, str]) -> None:
    """The apply refused, and no ref of the remote other than the branch that landed moved."""
    after = world.remote_refs(remote)
    assert after == before, f"exit {refused.code}: the reset landed on a default branch it had not read\n{refused.out}"
    assert refused.code == 1, refused.out + refused.err
    error = refused.error()
    assert error["code"] == "E-RESET-MOVED" and "tessr ledger reset adr --plan" in error["next"], error


def test_the_plan_of_a_stale_clone_releases_no_number_that_a_changed_prefix_keeps(world):
    # refs: AC-draft-63bdd2-5, ADR-13.2
    remote, author, old = stale(world)
    prefix_changed(world, author)
    land(world, author, "The decisions are records")
    ok(world, author, "sync")
    head = land(world, author, "What the sync wrote")
    refs = world.remote_refs(old, "refs/")
    plans = {name: ok(world, repo, *RESET, "--plan").out.splitlines()
             for name, repo in (("a fresh clone", cloned(world, remote, "fresh")), ("the stale one", old))}
    for name, lines in plans.items():
        text = f"in {name}:\n" + "\n".join(lines)
        assert "kept 2: REC-1, REC-2" in lines and "released 0" in lines, text
        assert "nothing to reset: applying this plan is refused" in lines, text
        [configuration] = [line for line in lines if line.startswith("configuration: ")]
        assert head[:12] in configuration, text
    assert world.remote_refs(old, "refs/") == refs, "the plan moved a ref of the clone"


def test_the_reset_of_a_stale_clone_starts_at_the_counter_start_landed_since(world):
    # refs: AC-draft-63bdd2-5, AC-624, ADR-13.2
    remote, author, old = stale(world)
    edit(author / CONFIGURATION, *RAISED)
    head = land(world, author, "Number from 100")
    lines = ok(world, old, *RESET, "--plan").out.splitlines()
    assert "floor 99 (set by counter_start)" in lines, "\n".join(lines)
    applied = confirmed(world, old, digest(world, old))
    assert applied.code == 0, applied.out
    assert world.git(old, "rev-parse", "origin/main") == head, "the clone's view is the commit the apply read"
    here, fresh = (world.tessr(repo, "check", "--tree", "default", "--json") for repo in (old, cloned(world, remote, "fresh")))
    assert (here.code, findings(here)) == (fresh.code, findings(fresh)) == (0, []), here.out
    assert ok(world, old, "mint", "adr", "Hundred", "--json").json()["id"] == "DEC-100"


@landings
def test_a_landing_between_the_plan_and_the_apply_is_planned_again(world, change):
    # refs: AC-draft-63bdd2-5, ADR-13.2
    remote, author, old = stale(world)
    planned = digest(world, old, "--floor", "10")
    change(world, author)
    land(world, author, "Landed after the plan")
    before = world.remote_refs(remote)
    moved(world, remote, confirmed(world, old, planned, "--floor", "10"), before)
    again = confirmed(world, old, digest(world, old, "--floor", "10"), "--floor", "10")
    assert again.code == 0 and world.remote_refs(remote)[ALLOC] != before[ALLOC], again.out


@landings
def test_a_landing_between_the_applys_reads_and_its_push_is_planned_again(world, change):
    # refs: AC-draft-63bdd2-5, ADR-13.2
    # The `git` that lands is first on the PATH of every command, so of every engine; it acts once it is `armed`.
    remote, author, old = stale(world)
    armed, done = world.root / "armed", world.root / "landed"
    program = str(Path(run_bounded(["git", "--exec-path"], capture_output=True, encoding="utf-8",
                                   check=True).stdout.strip()) / "git")
    shim = command_shim(world.root / "landing", "git", f"""import os, subprocess, sys
argv = sys.argv[1:]
if "push" in argv and os.path.exists({str(armed)!r}) and not os.path.exists({str(done)!r}):
    open({str(done)!r}, "w").close()
    subprocess.run([{program!r}, "-C", {str(author)!r}, "push", "-q", "origin", "main"], check=True)
sys.exit(subprocess.run([{program!r}, *argv]).returncode)
""")
    world.env["PATH"] = path_first(shim.parent, world.env["PATH"])
    planned = digest(world, old, "--floor", "10")
    change(world, author)
    world.git(author, "add", "-A")
    world.git(author, "commit", "-q", "--no-verify", "-m", "Landed before the push")
    before = world.remote_refs(remote)
    armed.touch()
    refused = confirmed(world, old, planned, "--floor", "10")
    assert done.exists(), refused.out
    moved(world, remote, refused, before)


def test_in_local_mode_the_local_branch_is_read_and_no_remote_is_needed(world):
    # refs: AC-draft-63bdd2-5, ADR-13.2
    repo = world.repo("local")
    write_lf(repo / "README.md", "# The project\n")
    world.commit_all(repo)
    ok(world, repo, "init", "--defaults")
    edit(repo / CONFIGURATION, 'prefix = "ADR"', 'prefix = "DEC"')

    def committed(message: str) -> None:
        world.git(repo, "add", "-A")
        world.git(repo, "commit", "-q", "--no-verify", "-m", message)

    committed("Declare Tessera registries")
    ok(world, repo, "init")
    decision(world, repo, "One")
    edit(repo / CONFIGURATION, *RAISED)
    committed("Number from 100")
    world.git(repo, "remote", "add", "origin", str(world.root / "missing.git"))
    lines = ok(world, repo, *RESET, "--plan").out.splitlines()
    assert "floor 99 (set by counter_start)" in lines, "\n".join(lines)
    applied = confirmed(world, repo, digest(world, repo))
    assert applied.code == 0, applied.out
    assert ok(world, repo, "mint", "adr", "Hundred", "--json").json()["id"] == "DEC-100"


# -- a move that no sync has recorded ---------------------------------------------------------------------------------

def ids_after(move) -> tuple[str, str]:
    return ("REC-1", "REC-2") if move is prefix_changed else ("DEC-1", "DEC-2")


unrecorded = pytest.mark.parametrize("move", list(PLACES), ids=["the prefix", "file_name", "a relink line"])


@unrecorded
def test_the_plan_keeps_a_number_whose_move_no_sync_has_recorded(world, move):
    # refs: AC-draft-63bdd2-5, ADR-13.2
    remote, author, old = stale(world)
    move(world, author)
    land(world, author, "A move")
    plans = [ok(world, repo, *RESET, "--plan").out.splitlines() for repo in (cloned(world, remote, "fresh"), old)]
    sound(world, old)
    for lines in plans:
        keeps(lines, *ids_after(move))


@unrecorded
def test_after_the_apply_nothing_is_found_and_the_next_sync_records_the_new_places(world, move):
    # refs: AC-draft-63bdd2-5, ADR-13.2
    remote, author, old = stale(world)
    move(world, author)
    land(world, author, "A move")
    applied(world, old, "--floor", "10")
    assert [state for state, _ in recorded(world, remote)] == ["active", "active"], recorded(world, remote)
    sound(world, old)
    synced(world, old)
    assert recorded(world, remote) == [["active", place] for place in PLACES[move]]


@pytest.mark.parametrize("once", [True, False], ids=["one recorded the move", "neither recorded it"])
@pytest.mark.parametrize("move", [prefix_changed, renamed_by_the_template], ids=["the prefix", "file_name"])
def test_two_histories_joined_agree_on_an_entry_that_moved(world, move, once):
    # refs: AC-draft-63bdd2-5, ADR-13.2
    # The remote's Ledger went back, and went on without what `old` had written: only a reset joins the two, and no
    # sync runs in `old` before it.
    remote, author, old = stale(world)
    first = world.remote_refs(remote)[ALLOC]
    and_back(world, old, "DEC-2")
    world.git(remote, "update-ref", ALLOC, first)
    if not once:
        and_back(world, author, "DEC-1")
    move(world, author)
    land(world, author, "A move")
    if once:
        ok(world, author, "sync")
        land(world, author, "What the sync wrote")
        assert recorded(world, remote) == [["active", place] for place in PLACES[move]]
    lines = ok(world, old, *RESET, "--plan").out.splitlines()
    assert len([line for line in lines if line.startswith("parent ")]) == 2, "\n".join(lines)
    keeps(lines, *ids_after(move))
    applied(world, old)
    if once:
        assert recorded(world, remote) == [["active", place] for place in PLACES[move]]
    sound(world, old)
    if not once:
        synced(world, old)
        assert recorded(world, remote) == [["active", place] for place in PLACES[move]]


def test_a_file_registry_whose_prefix_changed_keeps_the_rows_rewritten_to_it(world):
    # refs: AC-draft-63bdd2-5, ADR-13.2, ADR-1.2
    adr = ('\n[registries.adr]\nprefix = "DEC"\ntitle = "Decisions"\ncounter_start = 1\n\n[registries.adr.storage]\n'
           'kind = "file"\npath = "docs/adr.md"\n\n[registries.adr.rows]\non = "heading"\nlevel = 2\n')
    author = landed_repo(world, HEAD + adr, {"docs/adr.md": "# Decisions\n"})
    for title in ("One", "Two"):
        ok(world, author, "mint", "adr", title)
    land(world, author, "Two decisions")
    old = cloned(world, world.root / "remote.git", "old")
    for path in (CONFIGURATION, "docs/adr.md"):
        write_lf(author / path, (author / path).read_text("utf-8").replace("DEC", "REC"))
    assert (author / "docs/adr.md").read_text("utf-8").count("## REC-") == 2
    land(world, author, "The decisions are records")
    for repo in (cloned(world, world.root / "remote.git", "fresh"), old):
        keeps(printed(world, repo), "REC-1", "REC-2")


@pytest.mark.parametrize("gone", [True, False], ids=["deleted", "moved to a name that states no number"])
def test_after_a_new_template_an_entry_deleted_or_moved_to_no_number_keeps_its_number(world, gone):
    # refs: AC-draft-63bdd2-5, ADR-13.2
    remote, author, old = stale(world)
    template(author)
    world.git(author, "mv", "docs/adr/DEC-1.md", "docs/adr/R001.md")
    world.git(author, *(("rm", "-q", "docs/adr/DEC-2.md") if gone else ("mv", "docs/adr/DEC-2.md", "docs/adr/notes.md")))
    land(world, author, "A new template")
    for repo in (cloned(world, remote, "fresh"), old):
        answer = plan(world, repo)
        assert (answer["kept"], answer["released"]) == (["DEC-1", "DEC-2"], []), answer


def test_a_clone_of_one_commit_keeps_what_the_paths_state(world):
    # refs: AC-draft-63bdd2-5, ADR-13.2
    remote, author, _ = stale(world)
    renamed_by_the_template(world, author)
    land(world, author, "A new template")
    keeps(printed(world, cloned(world, remote, "tip", "--depth", "1")), "DEC-1", "DEC-2")


def test_a_clone_too_shallow_to_tell_a_move_of_an_unnumbered_file_releases_nothing(world):
    # refs: AC-draft-63bdd2-5, ADR-13.2
    remote, author, _ = stale(world)
    write_lf(author / "docs/adr/loose.md", "# Loose\n\nA text no other file holds.\n")
    assert "DEC-3" in ok(world, author, "adopt", "docs/adr/loose.md").out
    land(world, author, "A loose document")
    world.git(author, "mv", "docs/adr/loose.md", "docs/adr/DEC-3.md")
    land(world, author, "Its number is its name")
    tip = cloned(world, remote, "tip", "--depth", "1")
    refused = world.tessr(tip, *RESET, "--plan", "--json")
    assert refused.code == 2, refused.out
    error = refused.error()
    assert error["code"] == "E-RESOLVE-SHALLOW" and "git fetch --unshallow" in error["next"], error
    world.git(tip, "fetch", "-q", "--unshallow")
    keeps(printed(world, tip), "DEC-1", "DEC-2", "DEC-3")


# -- two histories that differ on more than a move --------------------------------------------------------------------

@pytest.mark.parametrize("line", [False, True], ids=["alone", "beside a relink line"])
def test_a_number_that_a_second_history_gave_to_another_file_is_released(world, line):
    # refs: AC-draft-63bdd2-5, ADR-13.2
    # `old` adopted a file of its own as DEC-2, and never landed it: what a relink line says of DEC-2 is of the other.
    author, remote = installed(world)
    decision(world, author, "One")
    land(world, author, "One decision")
    first = world.remote_refs(remote)[ALLOC]
    old = cloned(world, remote, "old")
    write_lf(old / "docs/adr/loose.md", "# A file of this clone\n")
    assert "DEC-2" in ok(world, old, "adopt", "docs/adr/loose.md").out
    world.git(remote, "update-ref", ALLOC, first)
    assert decision(world, author, "Two") == "DEC-2"
    land(world, author, "The second decision")
    if line:
        (author / "docs/adr/kept").mkdir()
        world.git(author, "mv", "docs/adr/DEC-2.md", "docs/adr/kept/DEC-2.md")
        write_lf(author / "docs/adr/kept/DEC-2.md", "# Two, again\n\nNothing of the first text is left here.\n")
        ok(world, author, "relink", "DEC-2", "docs/adr/kept/DEC-2.md")
        land(world, author, "The second decision, moved and rewritten")
    answer = plan(world, old)
    assert answer["kept"] == ["DEC-1"], answer
    assert [(item["id"], item["reason"]) for item in answer["released"]] == [
        ("DEC-2", "granted twice before this reset")], answer


@pytest.mark.parametrize("after", [False, True], ids=["before the move", "after it"])
def test_an_entry_retired_in_one_of_two_histories_stays_retired(world, after):
    # refs: AC-draft-63bdd2-5, ADR-13.2
    remote, author, old = stale(world)
    first = world.remote_refs(remote)[ALLOC]
    if after:
        and_back(world, old, "DEC-2")
    else:
        ok(world, old, "retire", "DEC-1", "--now", "--force")
    world.git(remote, "update-ref", ALLOC, first)
    renamed_by_the_template(world, author)
    land(world, author, "A new template")
    ok(world, author, "sync")
    land(world, author, "What the sync wrote")
    if after:
        ok(world, author, "retire", "DEC-1", "--now", "--force")
    answer = plan(world, old)
    assert len(answer["parents"]) == 2, answer
    assert (answer["retired"], answer["kept"], answer["released"]) == (["DEC-1"], ["DEC-2"], []), answer


# -- a document that has not landed -----------------------------------------------------------------------------------

def on_a_branch(world: World, author: Path) -> None:
    """DEC-3, minted on the branch `later` as `DEC-3.md` and committed there alone."""
    world.git(author, "switch", "-q", "-c", "later")
    assert decision(world, author, "Three") == "DEC-3"
    world.git(author, "add", "-A")
    world.git(author, "commit", "-q", "--no-verify", "-m", "A third decision, not landed")
    world.git(author, "switch", "-q", "main")


def pending(world: World, author: Path) -> None:
    on_a_branch(world, author)
    renamed_by_the_template(world, author)
    land(world, author, "A new template")
    ok(world, author, "sync")


def landed_since(world: World, author: Path) -> None:
    """The branch lands `DEC-3.md` after the default branch took names of another form."""
    pending(world, author)
    land(world, author, "What the sync wrote")
    world.git(author, "merge", "-q", "--no-ff", "-m", "Land the third decision", "later")


def unnumbered(world: World, author: Path) -> None:
    """DEC-3, adopted on a branch from a file whose name states no number, never landed."""
    write_lf(author / "docs/adr/loose.md", "# Loose\n")
    assert "DEC-3" in ok(world, author, "adopt", "docs/adr/loose.md").out
    (author / "docs/adr/loose.md").unlink()
    renamed_by_the_template(world, author)


def test_a_number_whose_document_has_not_landed_is_kept_past_a_new_template(world):
    # refs: AC-draft-63bdd2-5, ADR-13.2, ADR-5.2
    remote, author, old = stale(world)
    pending(world, author)
    land(world, author, "What the sync wrote")
    for repo in (cloned(world, remote, "fresh"), old):
        answer = plan(world, repo)
        assert (answer["kept"], answer["released"]) == (["DEC-1", "DEC-2", "DEC-3"], []), answer


def test_a_number_whose_document_landed_under_the_former_template_is_kept(world):
    # refs: AC-draft-63bdd2-5, ADR-13.2, ADR-5.2
    remote, author, old = stale(world)
    landed_since(world, author)
    land(world, author, "The third decision")
    for repo in (cloned(world, remote, "fresh"), old):
        answer = plan(world, repo)
        assert (answer["kept"], answer["released"]) == (["DEC-1", "DEC-2", "DEC-3"], []), answer


def test_a_number_whose_document_never_landed_and_stated_none_is_released(world):
    # refs: AC-draft-63bdd2-5, ADR-13.2
    remote, author, old = stale(world)
    unnumbered(world, author)
    land(world, author, "A new template")
    answer = plan(world, old)
    assert [(item["id"], item["reason"]) for item in answer["released"]] == [("DEC-3", "unnumbered")], answer
    assert answer["kept"] == ["DEC-1", "DEC-2"], answer


# -- the rule, read from the two commands -----------------------------------------------------------------------------

def nothing(world: World, author: Path) -> None:
    pass


STATED = re.compile(r"(?:(?:DEC|REC)-|R0*)([1-9][0-9]*)[.]md")
"""The number that a file's name states, under any template of this file."""


@pytest.mark.parametrize("change", [nothing, *PLACES, pending, landed_since, unnumbered], ids=lambda change: change.__name__)
def test_a_reset_releases_no_number_whose_entry_check_binds_or_awaits_at_a_name_that_states_it(world, change):
    # refs: AC-draft-63bdd2-5, ADR-13.2
    remote, author, _ = stale(world)
    change(world, author)
    land(world, author, "What the change left")
    fresh = cloned(world, remote, "fresh")
    rows = {int(line.split("\t")[0]): line.split("\t")[2]
            for line in (world.ledger_file(remote, ALLOC, "entries") or "").splitlines()}
    held = set()
    for entry in ok(world, fresh, "status", "adr", "--json").json()["entries"]:
        number = int(entry["address"].rsplit("-", 1)[1])
        assert entry["state"] in ("bound", "followed", "relinked", "pending"), entry
        name = STATED.fullmatch((entry["path"] or rows[number]).rsplit("/", 1)[-1])
        if name is not None and int(name[1]) == number:
            held.add(entry["address"])
    assert len(held) == len(rows) - (change is unnumbered), (held, rows)
    answer = plan(world, fresh)
    assert held <= set(answer["kept"]), f"check holds {sorted(held)}; the plan keeps {answer['kept']}: {answer['released']}"
