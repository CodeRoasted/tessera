"""AC-273, *A file that states a released number*: how a file stating a released number is
told to rename before adopting, what an adoption plan says of lines citing a released id, and how `tessr fix renumber
<released id>=<id>` carries every citation of the released id over to the id its document was adopted again under, in
a directory registry and in a File registry of heading or table rows. The worlds, and what the reset records and plans
there, are tests/support/released.py's and tests/recovery/test_reset_released.py's."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from support.hiding import partial_clone
from support.released import STATED, errors, ok, released_row, released_twice, released_unheld
from support.strangers import KINDS, WRITTEN, loose
from support.world import run_bounded, write_lf

RENAMED = "docs/adr/cache.md"
RENAME_NEXT = (f"rename it to a name stating no number, then adopt it there: git mv {STATED} <new path> && "
               "tessr adopt <new path> --plan")
NO_NODE = "holds no node"


def test_a_file_stating_a_released_number_is_told_to_rename_before_adopting(world):
    _, b, _, _, _ = released_twice(world)
    check = world.tessr(b, "check", "--tree", "default", "--json")
    assert check.code == 1, check.out + check.err
    found = {(error["code"], error["location"]): error for error in check.json()["errors"]}
    assert found[("E-ENTRY-UNREGISTERED", STATED)]["next"] == RENAME_NEXT, found
    refused = world.tessr(b, "adopt", STATED, "--json")
    assert refused.code == 1, refused.out + refused.err
    assert [(error["code"], error["location"], error["next"]) for error in errors(refused)] == [
        ("E-ADOPT-NUMBER-TAKEN", STATED, RENAME_NEXT)], refused.out


@pytest.mark.parametrize("tracked", [True, False], ids=["in the index", "not in the index"])
def test_the_rename_of_a_file_that_states_a_released_number_runs_as_printed(world, tracked):
    # refs: AC-273
    _, b, _, _, _ = released_twice(world)
    if not tracked:
        world.git(b, "rm", "-q", "--cached", STATED)
    [error] = errors(world.tessr(b, "adopt", STATED, "--json"))
    printed = error["next"].partition("then adopt it there: ")[2].replace("<new path>", RENAMED)
    ran = run_bounded(["sh", "-c", printed.partition(" && ")[0]], cwd=b, env=world.env, capture_output=True, encoding="utf-8")
    assert ran.returncode == 0 and (b / RENAMED).is_file() and not (b / STATED).exists(), (printed, ran.stderr)


def test_the_adopt_plan_lists_each_line_left_citing_a_released_number_and_names_the_renumber(world):
    _, b, _, _, _ = released_twice(world)
    world.git(b, "mv", STATED, RENAMED)
    before = (b / RENAMED).read_bytes()
    plan = ok(world.tessr(b, "adopt", RENAMED, "--plan", "--json"), "adopt --plan").json()
    assert [(row["id"], row["path"]) for report in plan["registries"] for row in report["adopted"]] == [
        ("DEC-3", RENAMED)], plan["registries"]
    assert plan["leave"] == [{"path": RENAMED, "line": 1, "cites": "DEC-2", "epoch": 1, "to": "DEC-3",
                              "renumber": "tessr fix renumber DEC-2=DEC-3 --plan"}], plan["leave"]
    assert plan["renumber"] == "tessr fix renumber DEC-2=DEC-3 --plan", plan
    text = ok(world.tessr(b, "adopt", RENAMED, "--plan"), "adopt --plan").out
    assert f"would leave {RENAMED}:1 citing DEC-2, released by reset 1: rewrite it to DEC-3\n" in text, text
    assert "  next: tessr fix renumber DEC-2=DEC-3 --plan\n" in text, text
    assert (b / RENAMED).read_bytes() == before, "an adoption plan writes no file"
    ok(world.tessr(b, "adopt", RENAMED), "adopt")
    check = world.tessr(b, "check", "--tree", "worktree", "--json")
    assert [(error["code"], error["location"]) for error in check.json()["errors"]] == [
        ("E-CITE-RELEASED", f"{RENAMED}:1:3")], check.out


def adopted_again(world) -> tuple[Path, Path]:
    """B after `docs/adr/cache.md` is adopted as DEC-3 and committed, `docs/plan.md` staged citing DEC-2 and
    DEC-2.decision."""
    remote, b, _, _, _ = released_twice(world)
    world.git(b, "mv", STATED, RENAMED)
    ok(world.tessr(b, "adopt", RENAMED), "adopt")
    world.commit_all(b, "adopt DEC-2's document again")
    world.git(b, "push", "-q", "origin", "main")
    write_lf(b / "docs/plan.md", "# Plan\n\nSee DEC-2 and DEC-2.decision.\n")
    world.git(b, "add", "docs/plan.md")
    return remote, b


def test_renumber_rewrites_a_released_ids_citations_and_records_the_released_line(world):
    remote, b = adopted_again(world)
    refs = world.remote_refs(remote)
    applied = ok(world.tessr(b, "fix", "renumber", "DEC-2=DEC-3", "--json"), "renumber --apply").json()
    assert [(item["path"], item["line"], item["from"], item["to"]) for item in applied["rewrites"]] == [
        (RENAMED, 1, "DEC-2", "DEC-3"), ("docs/plan.md", 3, "DEC-2", "DEC-3"),
        ("docs/plan.md", 3, "DEC-2.decision", "DEC-3.decision")], applied["rewrites"]
    assert (applied["released"], applied["choices"]) == ([{"from": "DEC-2", "to": "DEC-3"}], []), applied
    assert (b / "docs/plan.md").read_text("utf-8") == "# Plan\n\nSee DEC-3 and DEC-3.decision.\n"
    assert (b / RENAMED).read_text("utf-8").startswith("# DEC-3 — Cache\n"), (b / RENAMED).read_text("utf-8")
    assert (b / ".tessera/moves").read_text("utf-8") == "released\tDEC-2\tDEC-3\n"
    assert (b / ".tessera/.gitattributes").read_bytes() == b"moves merge=union\n", \
        "the renumber that creates the moves file writes its union merge attribute"
    assert world.remote_refs(remote) == refs, "renumber writes no Ledger"
    ok(world.tessr(b, "check", "--tree", "worktree"), "check after renumber")
    again = ok(world.tessr(b, "fix", "renumber", "DEC-2=DEC-3", "--json"), "renumber again").json()
    assert again["rewrites"] == [] and (b / ".tessera/moves").read_text("utf-8") == "released\tDEC-2\tDEC-3\n", \
        "an identical released line counts once: the pair applied again adds no line"


def test_a_released_id_and_a_section_retitled_where_it_stands_are_answered_in_one_command(world):
    # refs: AC-57, AC-273
    """The released pair goes its own way; the pair that names one Address twice is judged as in any repository."""
    _, b, _, _, _ = released_twice(world)
    world.git(b, "mv", STATED, RENAMED)
    ok(world.tessr(b, "adopt", RENAMED), "adopt")
    write_lf(b / "docs/plan.md", "It is DEC-3.decision.\n")
    world.commit_all(b, "adopt DEC-2's document again, and cite it")
    text = (b / RENAMED).read_text("utf-8")
    assert text.count("## Decision\n") == 1, text
    for heading in ("Decision {#d1}", "Choice {#d1}"):
        write_lf(b / RENAMED, text.replace("## Decision\n", f"## {heading}\n"))
        world.commit_all(b, heading)
    refused = errors(world.tessr(b, "fix", "renumber", "DEC-2=DEC-2", "--json"))
    assert [(error["code"], error["next"]) for error in refused] == [("E-CLI-USAGE", "tessr check --tree worktree")], refused
    done = ok(world.tessr(b, "fix", "renumber", "DEC-2=DEC-3", "DEC-3.d1=DEC-3.d1", "--json"), "renumber").json()
    assert [(one["path"], one["from"], one["to"]) for one in done["rewrites"]] == [
        (RENAMED, "DEC-2", "DEC-3"), ("docs/plan.md", "DEC-3.decision", "DEC-3.d1")], done
    ok(world.tessr(b, "check", "--tree", "worktree"), "check")


def test_renumber_refuses_before_writing_when_a_released_line_gives_the_id_another_target(world):
    """The released pair's line is compared by its released id alone with the lines the file holds."""
    _, b = adopted_again(world)
    write_lf(b / ".tessera/moves", "released\tDEC-2\tDEC-9\n")
    before = (b / "docs/plan.md").read_bytes()
    refused = world.tessr(b, "fix", "renumber", "DEC-2=DEC-3", "--json")
    assert refused.code == 1, refused.out + refused.err
    error = refused.error()
    assert (error["code"], error["location"], error["expected"]) == (
        "E-MOVES-CONFLICT", ".tessera/moves:1:1", "one id per released id, as this renumber says DEC-3"), error
    assert (b / ".tessera/moves").read_text("utf-8") == "released\tDEC-2\tDEC-9\n", "nothing is written"
    assert (b / "docs/plan.md").read_bytes() == before, "nothing is written"


def test_two_branches_released_lines_merge_by_union(world):
    """ADR-6.2: the renumber that creates the moves file writes `moves merge=union`, so another branch's lines merge
    in with no conflict marker."""
    _, b = adopted_again(world)
    world.git(b, "rm", "-q", "-f", "docs/plan.md")
    world.git(b, "checkout", "-q", "-b", "other")
    write_lf(b / ".tessera/moves", "released\tDEC-7\tDEC-8\n")
    world.commit_all(b, "another branch's line")
    world.git(b, "checkout", "-q", "main")
    ok(world.tessr(b, "fix", "renumber", "DEC-2=DEC-3"), "renumber --apply")
    world.commit_all(b, "renumber DEC-2")
    world.git(b, "merge", "-q", "--no-edit", "other")
    assert sorted((b / ".tessera/moves").read_text("utf-8").splitlines()) == [
        "released\tDEC-2\tDEC-3", "released\tDEC-7\tDEC-8"], (b / ".tessera/moves").read_text("utf-8")


def test_a_retitled_section_is_left_and_listed_with_its_choice_which_renumber_then_takes(world):
    _, b = adopted_again(world)
    write_lf(b / RENAMED, (b / RENAMED).read_text("utf-8").replace("## Decision", "## Choice"))
    applied = ok(world.tessr(b, "fix", "renumber", "DEC-2=DEC-3", "--json"), "renumber --apply").json()
    assert [(item["from"], item["to"]) for item in applied["rewrites"]] == [("DEC-2", "DEC-3"), ("DEC-2", "DEC-3")], \
        applied["rewrites"]
    assert applied["choices"] == [{"path": "docs/plan.md", "line": 3, "column": 15, "address": "DEC-2.decision",
                                   "next": "if a section holds it now: tessr fix renumber --plan "
                                           "DEC-2.decision=<its address>; if only the Entry does: tessr fix renumber "
                                           "--plan DEC-2.decision=DEC-3; if nothing does: tessr fix renumber --plan "
                                           "DEC-2.decision=-"}], applied["choices"]
    check = world.tessr(b, "check", "--tree", "worktree", "--json")
    assert [(error["code"], error["location"], error["next"]) for error in check.json()["errors"]] == [
        ("E-CITE-RELEASED", "docs/plan.md:3:15", applied["choices"][0]["next"])], check.out
    chosen = ok(world.tessr(b, "fix", "renumber", "DEC-2.decision=DEC-3.choice", "--json"), "the choice").json()
    assert [(item["from"], item["to"]) for item in chosen["rewrites"]] == [("DEC-2.decision", "DEC-3.choice")], chosen
    released, section = (b / ".tessera/moves").read_text("utf-8").splitlines()
    assert released == "released\tDEC-2\tDEC-3", released
    fields = section.split("\t")
    assert fields[:5] == ["section", "DEC-2.decision", "Decision", "DEC-3.choice", "Choice"], fields
    assert re.fullmatch(r"[0-9a-f]{40}", fields[5]), f"a section line carries the body hash of the released node: {fields}"
    ok(world.tessr(b, "check", "--tree", "worktree"), "check after the choice")


def test_a_branch_merging_the_renumber_reads_its_citations_stale_and_sync_rewrites_them(world):
    _, b = adopted_again(world)
    world.git(b, "rm", "-q", "-f", "docs/plan.md")
    world.git(b, "checkout", "-q", "-b", "feature")
    write_lf(b / "docs/feature.md", "# Feature\n\nAfter DEC-2 and DEC-2.decision.\n")
    world.commit_all(b, "feature")
    world.git(b, "checkout", "-q", "main")
    ok(world.tessr(b, "fix", "renumber", "DEC-2=DEC-3"), "renumber --apply")
    world.commit_all(b, "renumber DEC-2")
    world.git(b, "checkout", "-q", "feature")
    world.git(b, "merge", "-q", "--no-edit", "main")
    check = world.tessr(b, "check", "--tree", "worktree", "--json")
    assert [(error["code"], error["location"], error["expected"]) for error in check.json()["errors"]] == [
        ("E-CITE-STALE", "docs/feature.md:3:7", "DEC-3"),
        ("E-CITE-STALE", "docs/feature.md:3:17", "DEC-3.decision")], check.out
    ok(world.tessr(b, "sync"), "sync")
    assert (b / "docs/feature.md").read_text("utf-8") == "# Feature\n\nAfter DEC-3 and DEC-3.decision.\n"
    assert (b / ".tessera/moves").read_text("utf-8") == "released\tDEC-2\tDEC-3\n", "sync never deletes a released line"
    ok(world.tessr(b, "check", "--tree", "worktree"), "check after sync")



@pytest.mark.parametrize("act", ["sync", "fix"])
def test_the_next_of_a_released_ids_rewrite_stages_the_released_line_it_follows(world, act):
    """Main's `released` line brought into a branch's `.tessera/moves` and not staged: the rewrites of
    `DEC-2` and `DEC-2.decision`, and of DEC-3's own title, follow that line, so the `next:` of the act that writes
    them stages the moves file with the rewritten files. Pasted, then committed, it leaves the working tree clean and a commit whose own tree
    `check` judges with no finding."""
    _, b = adopted_again(world)
    world.git(b, "rm", "-q", "-f", "docs/plan.md")
    world.git(b, "checkout", "-q", "-b", "feature")
    write_lf(b / "docs/feature.md", "# Feature\n\nAfter DEC-2 and DEC-2.decision.\n")
    world.commit_all(b, "feature")
    world.git(b, "checkout", "-q", "main")
    ok(world.tessr(b, "fix", "renumber", "DEC-2=DEC-3"), "renumber --apply")
    world.commit_all(b, "renumber DEC-2")
    world.git(b, "checkout", "-q", "feature")
    write_lf(b / ".tessera/moves", "released\tDEC-2\tDEC-3\n")
    line = ok(world.tessr(b, act, "--json"), act).json()["next"]
    staged = "git add .tessera/moves docs/adr/cache.md docs/feature.md"
    assert line == staged or line.startswith(staged + " && git commit "), f"{act}'s next: {line!r}"
    ran = run_bounded(["sh", "-c", staged + ' && git commit -q -m "Record the rewrites"'], cwd=b, env=world.env,
                      capture_output=True, encoding="utf-8")
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert world.git(b, "status", "--porcelain") == "", "the next left changes out of its commit"
    committed = world.tessr(b, "check", "--tree", "HEAD", "--json")
    assert (committed.code, committed.json()["errors"]) == (0, []), committed.out + committed.err


def test_a_section_dropped_by_choice_reads_dropped(world):
    _, b = adopted_again(world)
    write_lf(b / RENAMED, (b / RENAMED).read_text("utf-8").replace("## Decision", "## Choice"))
    ok(world.tessr(b, "fix", "renumber", "DEC-2=DEC-3"), "renumber --apply")
    dropped = ok(world.tessr(b, "fix", "renumber", "DEC-2.decision=-", "--json"), "drop").json()
    assert (dropped["rewrites"], dropped["pairs"]) == ([], [{"from": "DEC-2.decision", "from_title": "Decision",
                                                             "to": "-", "to_title": ""}]), dropped
    check = world.tessr(b, "check", "--tree", "worktree", "--json")
    assert [(error["code"], error["location"], error["next"]) for error in check.json()["errors"]] == [
        ("E-CITE-DROPPED", "docs/plan.md:3:15",
         "cite the address that now holds what you meant, or remove the citation")], check.out


def test_renumber_refuses_an_id_bound_to_another_document_and_writes_nothing(world):
    _, b = adopted_again(world)
    before = (b / "docs/plan.md").read_bytes()
    refused = world.tessr(b, "fix", "renumber", "DEC-2=DEC-1", "--json")
    assert refused.code == 1, refused.out + refused.err
    error = refused.error()
    assert (error["code"], error["location"]) == ("E-RENUMBER-SOURCE", "DEC-2"), error
    assert STATED in error["message"], error["message"]
    assert (b / "docs/plan.md").read_bytes() == before and not (b / ".tessera/moves").exists(), "nothing is written"


def test_two_released_lines_giving_one_id_two_targets_conflict_and_neither_is_followed(world):
    _, b = adopted_again(world)
    write_lf(b / ".tessera/moves", "released\tDEC-2\tDEC-3\nreleased\tDEC-2\tDEC-1\n")
    check = world.tessr(b, "check", "--tree", "worktree", "--json")
    found = [(error["code"], error["location"]) for error in check.json()["errors"]]
    assert ("E-MOVES-CONFLICT", ".tessera/moves:1:1") in found and ("E-MOVES-CONFLICT", ".tessera/moves:2:1") in found, \
        found
    assert ("E-CITE-RELEASED", "docs/plan.md:3:5") in found, f"neither line is followed: {found}"


def test_a_section_pair_its_readable_released_content_holds_no_node_at_is_refused_saying_so(world):
    """"Holds no node" is said only where the released content was read: DEC-2's blob is the document the
    default branch held, an object this clone holds, and it has no section `nothing`."""
    _, b = adopted_again(world)
    refused = world.tessr(b, "fix", "renumber", "--plan", "DEC-2.nothing=-", "--json")
    assert refused.code == 1, refused.out + refused.err
    assert (refused.error()["code"], refused.error()["found"]) == ("E-RENUMBER-SOURCE", "none"), refused.error()
    assert NO_NODE in refused.error()["message"] and STATED in refused.error()["message"], refused.error()


def cite_tsk2(world, b: Path, sections: bool = True) -> None:
    write_lf(b / "docs/plan.md", "# Plan\n\nSee TSK-2 and TSK-2.notes.\n" if sections else "# Plan\n\nSee TSK-2.\n")
    world.git(b, "add", "docs/plan.md")


def adopted(world, b: Path, path: str) -> list[tuple[str, str]]:
    applied = ok(world.tessr(b, "adopt", path, "--json"), "adopt").json()
    return [(row["id"], row["path"]) for report in applied["registries"] for row in report["adopted"]]


def test_a_slug_keyed_released_row_adopted_again_under_its_key_is_bound(world):
    """AC-273: a File registry's released row binds at its last Row key; its section citations take the hand
    rewrite, and a section pair is refused, its found naming a File registry's row, never holding no node."""
    remote, b, _, _ = released_row(world, slug=True)
    assert adopted(world, b, "docs/tasks.md") == [("TSK-3", "docs/tasks.md#ship-it")]
    rows = world.git(remote, "cat-file", "-p", "refs/tessera/alloc/tasks:entries").splitlines()
    assert rows[-1].split("\t")[:3] == ["3", "active", "#ship-it"], "adoption keeps the row's #<slug> locator"
    cite_tsk2(world, b)
    applied = ok(world.tessr(b, "fix", "renumber", "TSK-2=TSK-3", "--json"), "renumber --apply").json()
    assert [(item["from"], item["to"]) for item in applied["rewrites"]] == [("TSK-2", "TSK-3")], applied["rewrites"]
    assert [(item["address"], item["next"]) for item in applied["choices"]] == [
        ("TSK-2.notes", "rewrite TSK-2.notes by hand to an address of TSK-3, or remove it")], applied["choices"]
    check = world.tessr(b, "check", "--tree", "worktree", "--json")
    assert [(error["code"], error["next"]) for error in check.json()["errors"]] == [
        ("E-CITE-RELEASED", "rewrite TSK-2.notes by hand to an address of TSK-3, or remove it")], check.out
    refused = world.tessr(b, "fix", "renumber", "--plan", "TSK-2.notes=-", "--json")
    assert refused.code == 1, refused.out + refused.err
    assert (refused.error()["code"], refused.error()["found"]) == (
        "E-RENUMBER-SOURCE", "a File registry's row, whose released content no object holds"), refused.error()
    assert NO_NODE not in refused.out + refused.err + check.out, refused.out


def test_a_released_row_rekeyed_binds_nothing_and_names_the_hand_rewrite(world):
    """AC-273: the row `## TSK-2 — Ship`, released and rekeyed to `## Ship` by item 7's step, is a new row."""
    _, b, _, _ = released_row(world, slug=False)
    tasks = b / "docs/tasks.md"
    write_lf(tasks, tasks.read_text("utf-8").replace("## TSK-2 — Ship", "## Ship"))
    assert adopted(world, b, "docs/tasks.md") == [("TSK-3", "docs/tasks.md#ship")]
    cite_tsk2(world, b)
    refused = world.tessr(b, "fix", "renumber", "TSK-2=TSK-3", "--json")
    assert refused.code == 1, refused.out + refused.err
    assert (refused.error()["code"], refused.error()["next"]) == (
        "E-RENUMBER-SOURCE", "rewrite each citation of TSK-2 by hand, or remove it"), refused.error()
    assert not (b / ".tessera/moves").exists(), "a refused renumber writes nothing"


def test_a_slug_keyed_released_table_row_adopted_again_under_its_key_is_bound(world):
    """Table rows keyed by id: A's `| Ship it | |`, keyed `ship-it`, released and adopted again under its key,
    binds; a table row has no Address inside it, so the entry's Citation is all there is to rewrite."""
    _, b, _, _ = released_row(world, slug=True, table=True)
    assert adopted(world, b, "docs/tasks.md") == [("TSK-3", "docs/tasks.md#ship-it")]
    cite_tsk2(world, b, sections=False)
    applied = ok(world.tessr(b, "fix", "renumber", "TSK-2=TSK-3", "--json"), "renumber --apply").json()
    assert ([(item["from"], item["to"]) for item in applied["rewrites"]], applied["choices"]) == (
        [("TSK-2", "TSK-3")], []), applied
    assert (b / "docs/plan.md").read_text("utf-8") == "# Plan\n\nSee TSK-3.\n"
    ok(world.tessr(b, "check", "--tree", "worktree"), "check after renumber")


def test_a_released_table_row_rekeyed_binds_nothing_and_names_the_hand_rewrite(world):
    """The row `| TSK-2 | Ship |`, released and rekeyed to `| Ship | Ship |`, is a new row keyed `ship`."""
    _, b, _, _ = released_row(world, slug=False, table=True)
    tasks = b / "docs/tasks.md"
    write_lf(tasks, tasks.read_text("utf-8").replace("| TSK-2 | Ship |", "| Ship | Ship |"))
    assert adopted(world, b, "docs/tasks.md") == [("TSK-3", "docs/tasks.md#ship")]
    cite_tsk2(world, b, sections=False)
    refused = world.tessr(b, "fix", "renumber", "TSK-2=TSK-3", "--json")
    assert refused.code == 1, refused.out + refused.err
    assert (refused.error()["code"], refused.error()["next"]) == (
        "E-RENUMBER-SOURCE", "rewrite each citation of TSK-2 by hand, or remove it"), refused.error()
    assert not (b / ".tessera/moves").exists(), "a refused renumber writes nothing"


def test_a_released_blob_this_clone_lacks_is_unreadable_never_holding_no_node(world):
    """AC-273: A minted DEC-2 and never committed it, so the reset in B records its minted blob, an object B lacks:
    a section citation takes the hand rewrite, and a section pair is refused naming the blob."""
    _, b, blob = released_unheld(world)
    write_lf(b / "docs/adr/new.md", "# New\n\n## Decision\n\nX.\n")
    ok(world.tessr(b, "adopt", "docs/adr/new.md"), "adopt")
    write_lf(b / ".tessera/moves", "released\tDEC-2\tDEC-3\n")
    write_lf(b / "docs/plan.md", "# Plan\n\nSee DEC-2.decision.\n")
    world.git(b, "add", "-A")
    check = world.tessr(b, "check", "--tree", "worktree", "--json")
    assert [(error["code"], error["next"]) for error in check.json()["errors"]] == [
        ("E-CITE-RELEASED", "rewrite DEC-2.decision by hand to an address of DEC-3, or remove it")], check.out
    refused = world.tessr(b, "fix", "renumber", "--plan", "DEC-2.decision=-", "--json")
    assert refused.code == 1, refused.out + refused.err
    assert (refused.error()["code"], refused.error()["found"]) == (
        "E-RENUMBER-SOURCE", f"blob {blob}, not in this clone"), refused.error()
    assert NO_NODE not in refused.out + refused.err + check.out, refused.out


def on_a_topic(world, repo: Path) -> None:
    """What `repo` holds, committed and pushed on a branch that a partial clone then reads."""
    world.git(repo, "commit", "-q", "--no-verify", "-m", "a citation of the released section")
    world.git(repo, "push", "-q", "--no-verify", "origin", "HEAD:refs/heads/topic")


def partial(world, remote: Path, name: str) -> Path:
    """A clone of `remote` on that branch, which lacks every blob that its files do not hold."""
    clone = partial_clone(world, remote, name, "blob:none")
    world.git(clone, "checkout", "-q", "topic")
    ok(world.tessr(clone, "system", "fetch"), "fetch")
    return clone


def said_of_the_section(world, repo: Path) -> tuple:
    """What `check` says of the Citation of the released section, and `fix renumber` of a pair that names it."""
    check = world.tessr(repo, "check", "--tree", "worktree", "--json")
    pair = world.tessr(repo, "fix", "renumber", "--plan", "DEC-2.decision=-", "--json")
    held = check.json()
    found = held["errors"] if "errors" in held else [held["error"]]
    return ([(error["code"], error["next"]) for error in found
             if error["location"].startswith("docs/plan.md") or error["code"] == "E-GIT"],
            pair.code, pair.json().get("rewrites") if pair.code == 0 else pair.error())


def never_committed(world) -> tuple[Path, Path, str]:
    """The remote, clone B with a staged Citation of a section of the released `DEC-2`, whose text no commit holds, and
    the text's id."""
    remote, b, blob = released_unheld(world)
    write_lf(b / "docs/adr/new.md", "# New\n\n## Decision\n\nX.\n")
    ok(world.tessr(b, "adopt", "docs/adr/new.md"), "adopt")
    write_lf(b / ".tessera/moves", "released\tDEC-2\tDEC-3\n")
    write_lf(b / "docs/plan.md", "# Plan\n\nSee DEC-2.decision.\n")
    world.git(b, "add", "-A")
    return remote, b, blob


def test_a_released_text_that_was_never_committed_is_not_in_a_partial_clone_either(world):
    # refs: AC-638
    """No remote can give it, so it is no object to repair: the hand rewrite, never `E-GIT`; so it is with the remote
    out of reach."""
    remote, b, blob = never_committed(world)
    wanted = said_of_the_section(world, b)
    assert [code for code, _ in wanted[0]] == ["E-CITE-RELEASED"] and wanted[2]["found"] == f"blob {blob}, not in this clone"
    on_a_topic(world, b)
    clone = partial(world, remote, "partial")
    assert said_of_the_section(world, clone) == wanted
    remote.rename(remote.with_name("away"))
    try:
        assert said_of_the_section(world, clone) == wanted
    finally:
        remote.with_name("away").rename(remote)


def test_a_released_text_that_the_remote_holds_is_fetched_before_it_is_called_lacking(world):
    # refs: AC-638
    remote, b = adopted_again(world)
    write_lf(b / ".tessera/moves", "released\tDEC-2\tDEC-3\n")
    write_lf(b / RENAMED, (b / RENAMED).read_text("utf-8") + "\nMore, since.\n")  # so that no file is the released text
    world.git(b, "add", ".tessera/moves", RENAMED)
    wanted = said_of_the_section(world, b)
    assert "not in this clone" not in str(wanted) and "E-GIT" not in str(wanted), wanted
    on_a_topic(world, b)
    world.git(b, "push", "-q", "--no-verify", "origin", "HEAD:main")  # which the clone's checkout would fetch the text of
    assert said_of_the_section(world, partial(world, remote, "partial")) == wanted
    clone = partial(world, remote, "cut off")
    renamed = world.git(b, "log", "-1", "--format=%H", "--no-renames", "--diff-filter=D", "--", STATED)
    blob = world.git(b, "rev-parse", f"{renamed}^:{STATED}")
    lacked = [line[1:] for line in world.git(clone, "rev-list", "--objects", "--missing=print", "--all").splitlines()
              if line.startswith("?")]
    assert blob in lacked, "the clone holds the text: nothing is fetched"
    for oid in lacked:  # every other object, so that this text alone is out of reach
        if oid != blob:
            world.git(clone, "cat-file", "-e", oid)
    remote.rename(remote.with_name("away"))
    try:
        assert "not in this clone" in str(said_of_the_section(world, clone)), "with its remote away"
    finally:
        remote.with_name("away").rename(remote)
    assert said_of_the_section(world, clone) == wanted, "the engine that found it lacking"


@pytest.mark.parametrize("where", ["the clone", "the remote of a partial clone"])
def test_a_released_text_that_arrives_is_read_by_the_same_engine(world, where):
    # refs: AC-638
    remote, b, blob = never_committed(world)
    clone, store = b, b
    if where != "the clone":
        on_a_topic(world, b)
        clone, store = partial(world, remote, "partial"), remote
    assert "not in this clone" in str(said_of_the_section(world, clone))
    text = world.root / "a/docs/adr/DEC-2-cache.md"
    assert world.git(store, "hash-object", "-w", "--no-filters", str(text)) == blob
    found = said_of_the_section(world, clone)
    assert "not in this clone" not in str(found) and "by hand" not in str(found) and "E-GIT" not in str(found), found


@pytest.mark.parametrize("target, found", [("DEC-99", "E-RESOLVE-UNKNOWN"),
                                           ("DEC-x", '"DEC-x", no address, no Provisional id and not -')])
def test_renumber_refuses_an_id_that_does_not_resolve_target_first_its_next_the_adoption(world, target, found):
    """AC-273: `<released id>=<id>` with an `<id>` that does not parse or resolve is
    `E-RENUMBER-TARGET`, checked before every other refusal, its `next:` the adoption, and writes nothing."""
    _, b = adopted_again(world)
    before = (b / "docs/plan.md").read_bytes()
    refused = world.tessr(b, "fix", "renumber", f"DEC-2={target}", "--json")
    assert refused.code == 1, refused.out + refused.err
    error = refused.error()
    assert (error["code"], error["location"], error["found"], error["next"]) == (
        "E-RENUMBER-TARGET", target, found,
        f"adopt the file of {STATED}: tessr adopt <that file> --plan; then, once adopted, rewrite its citations to the "
        "id it gives: tessr fix renumber DEC-2=<the id it gives> --plan"), error
    assert (b / "docs/plan.md").read_bytes() == before and not (b / ".tessera/moves").exists(), "nothing is written"


def test_a_released_section_moved_into_a_draft_records_the_drafts_node_and_its_title(world):
    """ADR-6.2: a released id's section moved into a draft's section, written with its Provisional id, is
    rewritten there and recorded by a `section` line whose target is the draft's Address and whose target title is the
    draft node's."""
    _, b = adopted_again(world)
    minted = ok(world.tessr(b, "mint", "adr", "Forms", "--provisional", "--json"), "mint --provisional").json()
    draft_path = b / minted["path"]
    write_lf(draft_path, draft_path.read_text("utf-8") + "\n## Settled\n\nWe decide this.\n")
    target = f"{minted['id']}.settled"
    applied = ok(world.tessr(b, "fix", "renumber", f"DEC-2.decision={target}", "--json"), "renumber").json()
    assert [(item["from"], item["to"]) for item in applied["rewrites"]] == [("DEC-2.decision", target)], applied
    assert applied["pairs"] == [{"from": "DEC-2.decision", "from_title": "Decision", "to": target,
                                 "to_title": "Settled"}], applied["pairs"]
    (line,) = (b / ".tessera/moves").read_text("utf-8").splitlines()
    fields = line.split("\t")
    assert fields[:5] == ["section", "DEC-2.decision", "Decision", target, "Settled"], fields
    assert re.fullmatch(r"[0-9a-f]{40}", fields[5]), fields
    assert (b / "docs/plan.md").read_text("utf-8") == f"# Plan\n\nSee DEC-2 and {target}.\n"


@pytest.mark.parametrize("text", WRITTEN, ids=KINDS)
def test_no_word_of_the_id_that_a_released_line_gives_is_a_word_of_a_next(world, text):
    # refs: ADR-6.2, ADR-26.2.24.14
    """A line of the moves file is what any branch writes; the choice names its id in a command."""
    _, b = adopted_again(world)
    write_lf(b / ".tessera/moves", f"released\tDEC-2\t{text}\n")
    world.git(b, "add", ".tessera/moves")
    found = world.tessr(b, "check", "--tree", "worktree", "--json").json()["errors"]
    steps = [error["next"] for error in found if error["code"] == "E-CITE-RELEASED"]
    assert steps and not [step for step in steps if loose(step)], found
