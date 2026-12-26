"""AC-468 and AC-469 (ADR-34.2.9, RUL-186): the line `drafting` never lands, and nothing a drafting tree runs writes a
Ledger or a ref of the remote until its owner validates the draft with `tessr draft stop`.

Every clause runs the CLI on AC-455's repository (`support.drafted.drafted_fixture`): clone A, a branch `cache` forked
from `main`, the Default branch, holding the line `drafting` that `tessr draft start` wrote. What a drafting tree leaves
untouched is read from every ref of the remote and of the clone, its working tree and its index."""

from __future__ import annotations

import random
import re

import pytest

from support.drafted import (EVERY_COMMAND, IDENTITY, LEXICON_REF, READ_STDIN, cache, drafted_fixture, findings, fingerprint_alone,
                             moves_lines, rows, second, untouched)
from support.restore import land, refs_of
from support.view import ok
from support.world import write_lf

SHARED_MESSAGE = ("this tree drafts, and this command writes what others share, which nothing does before the draft "
                  "is validated; expected a tree that does not draft, found the line \"drafting\" at .tessera/moves:1.")
OWNER_NEXT = "once its owner has reviewed the draft: tessr draft stop"
"""The opening of the validation's plan's last line, the one `next:` that names the validation (AC-481)."""
REPORT_NEXT = ("when the work is done, review the draft's plan (an agent shows it to its human): tessr draft stop --plan; "
               "nothing is granted until the draft is validated")
REVIEW_NEXT = "stop here, and tell the human the draft is ready for review"
PLAN_LINE = ('drafting: nothing above is written until the draft is validated, which also deletes the line "drafting" '
             "at .tessera/moves:1")
STOPPED = "drafting: stopped; this tree drafts its endings alone from now on"
NO_LINE = "drafting: .tessera/moves holds no line \"drafting\""


def test_ac468_draft_stop_deletes_the_line_alone_and_a_second_stop_writes_nothing(world):
    remote, a = cache(world, start=False)
    write_lf(a / ".tessera/moves", "retire\tDEC-4\t0\n")
    before = (a / ".tessera/moves").read_bytes()
    ok(world.tessr(a, "draft", "start"), "draft start")
    stopped = ok(world.tessr(a, "draft", "stop"), "draft stop")
    lines = stopped.out.splitlines()
    assert lines[-4:-1] == [
        "endings: 1 drafted act lands with this branch, written by no validation; tessr sync on main records it after "
        "the landing", STOPPED, "wrote .tessera/moves (not committed)"], stopped.out
    assert lines[-1].startswith("next: git add .tessera/moves") and lines[-1].endswith(
        '&& git commit -m "Validate the draft" -- .tessera/moves .tessera/.gitattributes; until this commit, the branch still drafts and cannot land; land that '
        "commit on main (merge or pull request), then record its drafted act there: tessr sync"), stopped.out
    assert (a / ".tessera/moves").read_bytes() == before, "every other line stays, byte for byte and in its order"
    again = ok(world.tessr(a, "draft", "stop"), "draft stop again")
    assert again.out.splitlines() == [NO_LINE] and (a / ".tessera/moves").read_bytes() == before
    (a / ".tessera/moves").unlink()
    ok(world.tessr(a, "draft", "start"), "draft start, the file created")
    stopped = ok(world.tessr(a, "draft", "stop"), "draft stop")
    assert "deleted .tessera/moves (not committed)" in stopped.out.splitlines(), stopped.out
    assert not (a / ".tessera/moves").exists(), "a start then a stop leave no file the start created"


def test_ac468_draft_start_is_refused_on_the_default_branch(world):
    remote, a = drafted_fixture(world)
    refused = world.tessr(a, "draft", "start")
    assert refused.code == 1 and refused.err.splitlines() == [
        "tessr: error[E-MOVES-DRAFTING]: tessr draft start: main is the default branch, whose tree never holds the line "
        "\"drafting\"; expected a branch other than main, found main.",
        "  next: to draft on a branch of your own: git switch -c <branch> && tessr draft start"], refused.err
    assert not (a / ".tessera/moves").exists()
    world.git(a, "checkout", "-q", "--detach")
    ok(world.tessr(a, "draft", "start"), "draft start with HEAD detached")
    assert moves_lines(a) == ["drafting"]


def test_ac468_the_line_drafting_is_refused_in_every_tree_that_lands(world):
    remote, a = cache(world)
    assert findings(world, a) == [] and findings(world, a, "--tree", "staged") == []
    staged = world.tessr(a, "check", "--tree", "staged")
    assert [line for line in staged.out.splitlines() if "draft" in line] == ["tessr: notice[draft]: branch cache drafts every act",
                                            f"  next: {REPORT_NEXT}"], staged.out
    refused = [("E-MOVES-DRAFTING", ".tessera/moves:1:1")]
    assert findings(world, a, "--tree", "HEAD") == refused
    answer = world.tessr(a, "check", "--tree", "HEAD", "--json").json()["errors"][0]
    assert answer["next"] == REVIEW_NEXT, answer
    world.git(a, "checkout", "-q", "--detach")
    assert findings(world, a, "--tree", "staged") == refused, "a detached HEAD lands"
    world.git(a, "checkout", "-q", "main")
    world.git(a, "merge", "-q", "--ff-only", "cache")
    assert findings(world, a, "--tree", "staged") == refused
    worktree = world.tessr(a, "check", "--json").json()
    assert (worktree["exit"], [item["code"] for item in worktree.get("unfinished", [])]) == (1, ["E-MOVES-DRAFTING"])


def test_ac468_a_fast_forward_that_carries_the_line_drafts_main_until_its_validation_lands(world):
    remote, a = cache(world)
    world.git(a, "checkout", "-q", "main")
    world.git(a, "merge", "-q", "--ff-only", "cache")
    world.git(a, "push", "-q", "origin", "main")
    assert world.tessr(a, "check", "--tree", "default").code == 1
    before = refs_of(world, remote)
    minted = ok(world.tessr(a, "mint", "decisions", "Six", "--json"), "mint on main").json()
    assert minted["provisional"] is True, minted
    ok(world.tessr(a, "retire", "DEC-4", "--force"), "retire on main, drafted")
    assert world.tessr(a, "retire", "DEC-5", "--force", "--now").code == 1
    assert refs_of(world, remote) == before, "main drafts and writes nothing shared"
    (a / minted["path"]).unlink()
    world.commit_all(a, "Retire DEC-4")
    world.git(a, "push", "-q", "origin", "main")
    ok(world.tessr(a, "draft", "stop"), "the validation on main")
    assert "drafting" not in moves_lines(a)
    land(world, a, "Validate the draft")
    ok(world.tessr(a, "sync"), "sync records the retirement main drafts")
    assert ok(world.tessr(a, "check", "--tree", "default"), "check default").code == 0
    assert ok(world.tessr(a, "resolve", "DEC-4", "--tree", "default", "--json"), "resolve").json()["state"] == "retired"


def test_ac468_fifty_acts_then_the_validation_and_the_merge_leave_main_free_of_the_line(world):
    remote, a = cache(world)
    draw = random.Random(468)
    for n in range(50):
        act = draw.choice(("mint", "name", "retire", "restore"))
        if act == "mint":
            ok(world.tessr(a, "mint", "decisions", f"Draft {n}"), f"mint {n}")
        elif act == "name":
            ok(world.tessr(a, "mint", "lexicon", f"Term{n}"), f"name {n}")
        elif act == "retire":
            world.tessr(a, "retire", f"DEC-{draw.randint(1, 5)}", "--force")
        else:
            world.tessr(a, "ledger", "restore", f"DEC-{draw.randint(1, 5)}")
    ok(world.tessr(a, "draft", "stop"), "the validation")
    world.commit_all(a, "Validate the draft")
    world.git(a, "checkout", "-q", "main")
    world.git(a, "merge", "-q", "--no-edit", "cache")
    world.git(a, "push", "-q", "origin", "main")
    ok(world.tessr(a, "sync"), "sync on main")
    land(world, a, "Record what tessr sync wrote")
    assert "drafting" not in world.git(a, "show", "origin/main:.tessera/moves", check=False)
    assert ok(world.tessr(a, "check", "--tree", "default"), "check default").code == 0
    world.git(a, "checkout", "-q", "-b", "expiry")
    assert ok(world.tessr(a, "mint", "decisions", "Expiry", "--json"), "mint on expiry").json()["provisional"] is False


def drafting_cache(world, local: bool = False):
    """AC-469's tree: `cache` holding the line, a drafted mint, adoption, name, retirement and rename, the rename's
    successor bound by no Ledger row."""
    remote, a = cache(world)
    ok(world.tessr(a, "mint", "decisions", "Six"), "mint, drafted")
    write_lf(a / "docs/decisions/notes.md", "# Notes\n\nHand written.\n")
    ok(world.tessr(a, "adopt", "docs/decisions/notes.md"), "adopt, drafted")
    ok(world.tessr(a, "mint", "lexicon", "Portal"), "mint lexicon, drafted")
    ok(world.tessr(a, "retire", "DEC-3", "--force"), "retire, drafted")
    ok(world.tessr(a, "retire", "--name", "Wall", "--by", "Barrier"), "rename, drafted")
    lexicon = a / "docs/lexicon.md"
    write_lf(lexicon, lexicon.read_text("utf-8").replace("| Fence | Wall |", "| Fence | Wall, Barrier |"))
    world.commit_all(a, "Drafts")
    return remote, a


REFUSED = [
    (("retire", "DEC-4", "--force", "--now"), "--now", "tessr retire DEC-4 --force"),
    (("retire", "--name", "Gate", "--now"), "--now", 'tessr retire --name "Gate"'),
    (("relink", "DEC-5", "docs/decisions/later.md", "--now"), "--now", "tessr relink DEC-5 docs/decisions/later.md"),
    (("sync", "--digest", "0123456789abcdef"), "--digest", REVIEW_NEXT),
]
"""Each command a drafting tree refuses, where, and its `next:`: the same act drafted, or the words that stop its
reader (AC-481)."""


def test_ac469_each_command_that_writes_what_others_share_is_refused_and_writes_nothing(world):
    remote, a = drafting_cache(world)
    write_lf(a / "docs/decisions/later.md", "# Later\n\nBody.\n")
    before = untouched(world, remote, a)
    for argv, at, then in REFUSED:
        refused = world.tessr(a, *argv)
        assert refused.code == 1 and refused.err.splitlines()[:2] == [
            f"tessr: error[E-DRAFT-SHARED]: {at}: {SHARED_MESSAGE}", f"  next: {then}"], (argv, refused.err)
        assert untouched(world, remote, a) == before, argv
    for argv in (("ledger", "reset", "decisions"), ("ledger", "purge", "decisions"), ("setup", "clear")):
        plan = world.tessr(a, *argv, "--plan", "--json").json()
        refused = world.tessr(a, *argv, "--confirm", "x", "--digest", str(plan.get("digest", "0")))
        assert refused.code == 1 and f"error[E-DRAFT-SHARED]: tessr {' '.join(argv[:2])}: " in refused.err, \
            (argv, refused.err)
        assert untouched(world, remote, a) == before, argv


def test_ac469_restore_now_and_a_convergence_that_would_create_a_ledger_are_refused(world):
    remote, a = drafting_cache(world)
    plan = ok(world.tessr(a, "ledger", "restore", "DEC-2", "--plan", "--json"), "restore --plan").json()
    before = untouched(world, remote, a)
    refused = world.tessr(a, "ledger", "restore", "DEC-2", "--now", "--confirm", "decisions", "--digest", plan["digest"])
    assert refused.code == 1 and "error[E-DRAFT-SHARED]: --now: " in refused.err, refused.err
    config = a / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8") + '\n[registries.notes]\nprefix = "NOTE"\ntitle = "Notes"\n'
             'counter_start = 1\n\n[registries.notes.storage]\nkind = "directory"\npath = "docs/notes"\n')
    land(world, a, "Declare notes")
    before = untouched(world, remote, a)
    planned = world.tessr(a, "setup", "converge", "--plan")
    assert planned.code == 0 and "would create ledger" in planned.out, planned.out
    refused = world.tessr(a, "setup", "converge")
    assert refused.code == 1 and "error[E-DRAFT-SHARED]: tessr setup converge: " in refused.err, refused.err
    assert untouched(world, remote, a) == before


def test_ac469_sync_and_the_plans_print_the_validation_s_plan_and_write_nothing(world):
    remote, a = drafting_cache(world)
    before = untouched(world, remote, a)
    printed = []
    for argv in (("sync",), ("sync", "--plan"), ("draft", "stop", "--plan")):
        result = ok(world.tessr(a, *argv), " ".join(argv))
        lines = result.out.splitlines()
        digest = next(line for line in lines if line.startswith("digest ")).split()[1]
        assert lines[-3:] == [PLAN_LINE, f"digest {digest}", f"next: {OWNER_NEXT} --digest {digest}"], result.out
        assert untouched(world, remote, a) == before, argv
        printed.append(lines)
    assert printed[0] == printed[1] == printed[2]


def test_ac469_the_drafted_rename_binds_nothing_and_another_clones_binding_is_a_conflict(world):
    remote, a = drafting_cache(world)
    assert world.git(a, "show", f"{LEXICON_REF}:names", check=False).find("Barrier") == -1, "the rename bound nothing"
    assert findings(world, a) == [] and findings(world, a, "--tree", "staged") == [], \
        "the row declaring Barrier, which no Ledger row binds, reads as its Entry's name where the rename's line stands"
    b = second(world, remote)
    ok(world.tessr(b, "mint", "lexicon", "Barrier"), "Barrier bound in B")
    ok(world.tessr(a, "system", "fetch"), "fetch in A")
    (line,) = [n for n, text in enumerate(moves_lines(a), 1) if text.startswith("retire-name\tWall")]
    assert ("E-DRAFT-CONFLICT", f".tessera/moves:{line}:1") in findings(world, a), findings(world, a)


def test_ac469_the_hook_with_adopt_on_commit_writes_no_ref_and_names_the_owner(world):
    remote, a = drafted_fixture(world)
    config = a / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8") + "\n[policy]\nadopt_on_commit = true\n")
    land(world, a, "adopt on commit")
    world.git(a, "checkout", "-q", "-b", "cache")
    ok(world.tessr(a, "draft", "start"), "draft start")
    ok(world.tessr(a, "mint", "decisions", "Six"), "mint, drafted")
    world.git(a, "add", "-A")
    before = untouched(world, remote, a)[:2]
    hooked = world.tessr(a, "system", "pre-commit")
    assert hooked.code == 0 and f"  next: {REPORT_NEXT}" in (hooked.out + hooked.err).splitlines(), \
        hooked.out + hooked.err
    assert untouched(world, remote, a)[:2] == before


DRAFTED_PLAN = "drafted: written to .tessera/moves, granted at tessr draft stop"
DRAFTED_MINT_PLAN = "drafted: written under a provisional id, granted at tessr draft stop"


def test_ac469_on_a_drafting_tree_each_act_plan_and_the_unregistered_finding_say_the_act_is_drafted(world):
    """A drafting tree grants nothing before `tessr draft stop`: `E-ENTRY-UNREGISTERED` says adopting drafts, and the
    plans of `adopt`, `mint` and `retire` each print the drafted line, then one `next:` at most."""
    _, a = cache(world)
    write_lf(a / "docs/decisions/new.md", "# New\n\nBody.\n")
    unregistered = [error for error in world.tessr(a, "check", "--json").json()["unfinished"]
                    if error["code"] == "E-ENTRY-UNREGISTERED"]
    assert [error["message"].rsplit("; ", 1)[1] for error in unregistered] == [
        "adopting it here drafts it, its number granted at tessr draft stop"], unregistered
    adopted = ok(world.tessr(a, "adopt", "docs/decisions/new.md", "--plan"), "adopt --plan").out.splitlines()
    assert adopted[-2:] == [DRAFTED_PLAN, "next: tessr adopt docs/decisions/new.md"], adopted
    assert sum(line.startswith("next: ") for line in adopted) == 1, adopted
    minted = ok(world.tessr(a, "mint", "decisions", "Use caches", "--plan"), "mint --plan").out.splitlines()
    assert minted[-1] == DRAFTED_MINT_PLAN and not any(line.startswith("next: ") for line in minted), minted
    retired = world.tessr(a, "retire", "DEC-3", "--reason", "obsolete", "--force", "--plan").out.splitlines()
    assert DRAFTED_PLAN in retired and sum(line.startswith("next: ") for line in retired) <= 1, retired
    world.git(a, "checkout", "-q", "main")
    on_main = ok(world.tessr(a, "adopt", "docs/decisions/new.md", "--plan"), "adopt --plan on main").out
    assert DRAFTED_PLAN not in on_main, on_main
    granted = [error["message"].rsplit("; ", 1)[1] for error in world.tessr(a, "check", "--json").json()["unfinished"]
               if error["code"] == "E-ENTRY-UNREGISTERED"]
    assert granted == ["adopting it gives it a number for good"], granted


def test_ac469_the_engine_s_writers_refuse_in_a_drafting_tree(world):
    """The backstop: the allocator's push and its write of a Ledger ref, and the remote writes of reset, purge and
    clear, refuse `E-DRAFT-SHARED` in a drafting tree, whatever calls them, and move no ref."""
    from tessr.engine.service import Service
    from tessr.recovery import clear as clearing
    from tessr.foundation.errors import TesseraError

    remote, a = drafting_cache(world)
    before = untouched(world, remote, a)[:2]
    service = Service(a)
    state = service.desired()
    allocator = service.allocator(state)
    head = world.git(a, "rev-parse", "HEAD")
    writers = [lambda: allocator.push({"decisions": (head, None)}), lambda: allocator._write_refs({"decisions": (head, None)}),
               lambda: service.resetter(state).push(head, None, "refs/tessera/alloc/decisions", "refs/x"),
               lambda: service.purger(state).push(None, ()),
               lambda: clearing.Clear(service.git, service.index, service.worktree, service.runtime.dir, state, None,
                                      service.runtime.high_water())._remote_part(None)]
    for writer in writers:
        with pytest.raises(TesseraError) as refused:
            writer()
        assert refused.value.diagnostics[0].code == "E-DRAFT-SHARED", refused.value.diagnostics[0]
    assert untouched(world, remote, a)[:2] == before


def test_ac469_the_validation_grants_binds_the_successor_first_then_deletes_the_line(world):
    remote, a = drafting_cache(world)
    head = world.git(a, "rev-parse", LEXICON_REF)
    stopped = ok(world.tessr(a, "draft", "stop", "--json"), "the validation").json()
    granted = [mapping.get("adopt") for mapping in stopped["sync"]["mappings"]]
    assert "docs/decisions/notes.md" in granted, stopped["sync"]["mappings"]
    written = world.git(a, "log", "--reverse", "--format=%s", f"{head}..{LEXICON_REF}").splitlines()
    assert written and written[0].startswith('Bind "Barrier" to LEX-2'), written
    assert "drafting" not in moves_lines(a) and stopped["written"] == [".tessera/moves"], stopped
    assert re.search(r'git commit -m "Validate the draft" -- \S', stopped["sync"]["next"]), stopped["sync"]["next"]
    drafted = ok(world.tessr(a, "mint", "decisions", "Eight", "--json"), "mint before the commit").json()
    assert drafted["provisional"] is True, "the tree drafts until the validation's commit (AC-478)"
    (a / drafted["path"]).unlink()
    world.commit_all(a, "Validate the draft")
    minted = ok(world.tessr(a, "mint", "decisions", "Nine", "--json"), "mint after the commit").json()
    assert minted["provisional"] is False


def test_ac469_a_validation_refused_on_the_way_keeps_the_line_and_resumes(world):
    remote, a = drafting_cache(world)
    gone = remote.rename(remote.with_name("gone.git"))
    refused = world.tessr(a, "draft", "stop")
    assert refused.code != 0 and moves_lines(a)[0] == "drafting", refused.err
    gone.rename(remote)
    ok(world.tessr(a, "draft", "stop"), "the validation, resumed")
    assert "drafting" not in moves_lines(a)


def test_ac469_a_digest_of_a_plan_that_moved_is_refused_at_draft_stop(world):
    remote, a = drafting_cache(world)
    planned = ok(world.tessr(a, "draft", "stop", "--plan", "--json"), "plan").json()["sync"]["digest"]
    b = second(world, remote)
    ok(world.tessr(b, "mint", "decisions", "Elsewhere"), "a grant in B moves the Ledger")
    refused = world.tessr(a, "draft", "stop", "--digest", planned)
    assert refused.code == 1 and refused.err.splitlines()[0].startswith(
        "tessr: error[E-SYNC-MOVED]: tessr draft stop: "), refused.err
    assert refused.err.splitlines()[1] == "  next: read the plan again, then apply it by its digest: tessr draft stop --plan"
    assert moves_lines(a)[0] == "drafting"


def help_pages() -> list[str]:
    """Every command `tessr help --all` lists, as the parser declares it (tests/doors/test_cli_help_examples.py)."""
    from tessr.doors.cli import _parser

    found, pending = [], [_parser()]
    while pending:
        parser = pending.pop(0)
        pending[:0] = list(parser.commands.values())
        declared = parser.declared
        if declared is not None and not (declared.subcommands and not declared.acts):
            found.append(parser.location())
    return found


def test_ac469_the_table_holds_every_command_help_lists():
    assert sorted(help_pages()) == sorted(EVERY_COMMAND), sorted(set(help_pages()) ^ set(EVERY_COMMAND))


def test_ac469_no_command_run_on_a_drafting_branch_moves_a_ref_of_the_remote_or_a_ledger_of_the_clone(world):
    remote, a = drafting_cache(world)
    write_lf(a / "docs/decisions/later.md", "# Later\n\nBody.\n")

    def shared() -> tuple[str, str]:
        kept = [line for line in refs_of(world, a).splitlines()
                if line.split()[0].startswith("refs/tessera/") and not line.split()[0].startswith("refs/tessera/fetched/")]
        return refs_of(world, remote), "\n".join(kept)

    before = shared()
    moved = []
    for command, argv in EVERY_COMMAND.items():
        lines = moves_lines(a)
        world.tessr(a, *argv, stdin=b"" if argv[:2] in READ_STDIN else None)
        after = shared()
        if command == "tessr system identity" and after != before:
            fingerprint_alone(before, after)
            assert moves_lines(a) == lines, (lines, moves_lines(a))
        elif after != before:
            moved.append(command)
        before = after
    assert moved == [], f"commands that moved a shared ref in a drafting tree: {moved}"
    assert IDENTITY in refs_of(world, remote), "tessr system identity created no fingerprint in a drafting tree"


def test_ac469_in_local_mode_the_same_commands_are_refused_alike_and_move_no_ref(world):
    from support.restore import NAMES_REGISTRIES
    from support.world import local_repo_with

    files = {f"docs/decisions/DEC-{n}.md": f"# DEC-{n} — Decision {n}\n\nBody.\n" for n in range(1, 6)}
    repo = local_repo_with(world, {"docs/lexicon.md": "# Names\n\n| Name | Aliases |\n|---|---|\n", **files},
                           registries=NAMES_REGISTRIES, name="local", adopt=("docs/decisions",))
    world.git(repo, "checkout", "-q", "-b", "cache")
    ok(world.tessr(repo, "draft", "start"), "draft start")
    write_lf(repo / "docs/decisions/later.md", "# Later\n\nBody.\n")
    before = refs_of(world, repo)
    for argv, at, _ in REFUSED:
        refused = world.tessr(repo, *argv)
        assert refused.code == 1 and f"error[E-DRAFT-SHARED]: {at}: " in refused.err, (argv, refused.err)
    for argv in (("ledger", "reset", "decisions"), ("ledger", "purge", "decisions"), ("setup", "clear")):
        refused = world.tessr(repo, *argv, "--confirm", "x", "--digest", "0123456789abcdef")
        assert refused.code == 1 and "error[E-DRAFT-SHARED]: " in refused.err, (argv, refused.err)
    from tessr.engine.service import Service
    from tessr.foundation.errors import TesseraError

    service = Service(repo)
    with pytest.raises(TesseraError) as written:
        service.allocator(service.desired())._write_refs({"decisions": (world.git(repo, "rev-parse", "HEAD"), None)})
    assert written.value.diagnostics[0].code == "E-DRAFT-SHARED", "Local mode's update-ref of a Ledger refuses too"
    assert refs_of(world, repo) == before


def digest_of(out: str) -> str:
    return next(line.removeprefix("digest ") for line in out.splitlines() if line.startswith("digest "))


def named_in(out: str, name: str) -> bool:
    """Whether a plan's text says anything of `name`, in whatever words."""
    return re.search(rf"\b{name}\b", out) is not None


def test_the_validation_s_plan_names_each_drafted_name_it_binds(world):
    # refs: ADR-34.2.9
    remote, a = cache(world)
    ok(world.tessr(a, "mint", "lexicon", "Portal"), "mint a name")
    planned = ok(world.tessr(a, "draft", "stop", "--plan"), "the plan")
    stopped = ok(world.tessr(a, "draft", "stop"), "draft stop")
    assert named_in(stopped.out, "Portal"), stopped.out
    assert named_in(planned.out, "Portal"), f"the validation binds a name its plan does not list:\n{planned.out}"


def test_a_digest_printed_before_a_name_was_drafted_is_refused_and_binds_nothing(world):
    # refs: ADR-34.2.9
    remote, a = cache(world)
    ok(world.tessr(a, "mint", "decisions", "Reviewed"), "mint")
    reviewed = digest_of(ok(world.tessr(a, "draft", "stop", "--plan"), "the reviewed plan").out)
    ok(world.tessr(a, "mint", "lexicon", "Portal"), "a name drafted after the review")
    before = world.remote_refs(remote)
    applied = world.tessr(a, "draft", "stop", "--digest", reviewed)
    assert world.remote_refs(remote) == before, f"a name the reviewed plan never held is bound:\n{applied.out}"
    assert applied.code == 1 and "error[E-SYNC-MOVED]" in applied.err, applied.out + applied.err


def test_the_plan_of_a_drafted_rename_says_the_validation_binds_its_successor(world):
    # refs: ADR-34.2.9
    """The successor is bound by the validation itself, and the retirement of the old name by the sync after the
    landing: a plan that lists the retirement alone, as "written by no validation", hides a write the owner approves."""
    remote, a = cache(world)
    ok(world.tessr(a, "retire", "--name", "Door", "--by", "Portal"), "the drafted rename")
    rows(a, "Gate | Portal", "Fence | Wall")
    write_lf(a / "docs/prose.md", "# Prose\n\nThe Gate opens.\n")
    before = world.remote_refs(remote)
    planned = ok(world.tessr(a, "draft", "stop", "--plan", "--json"), "the plan").json()
    ok(world.tessr(a, "draft", "stop"), "draft stop")
    assert world.remote_refs(remote) != before, "the validation binds the successor on the remote"
    acts = {key: value for key, value in planned["sync"].items() if key != "endings"}
    assert "Portal" in str(acts), f"no act of the plan binds the successor: {acts}"


def test_the_plan_of_a_sync_names_a_provisional_name_in_a_tree_that_does_not_draft(world):
    # refs: ADR-34.2.9
    remote, a = drafted_fixture(world)
    ok(world.tessr(a, "mint", "lexicon", "Portal", "--provisional"), "a provisional name")
    planned = ok(world.tessr(a, "sync", "--plan"), "the plan")
    synced = ok(world.tessr(a, "sync"), "sync")
    assert named_in(synced.out, "Portal"), synced.out
    assert named_in(planned.out, "Portal"), f"sync binds a name its plan does not list:\n{planned.out}"


def test_where_every_act_is_drafted_the_validation_binds_a_branch_that_drafted_names_alone(world):
    # refs: ADR-34.2.9, ADR-34.2.11.4
    remote, a = drafted_fixture(world)
    config = a / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8") + '\n[policy]\ndraft = "all"\n')
    land(world, a, "every act is drafted")
    world.git(a, "checkout", "-q", "-b", "cache")
    ok(world.tessr(a, "mint", "lexicon", "Portal"), "mint a name")
    world.commit_all(a, "a drafted name")
    stopped = ok(world.tessr(a, "draft", "stop"), "draft stop")
    world.git(a, "add", "-A")
    world.git(a, "commit", "-q", "--allow-empty", "-m", "Validate the draft")
    judged = world.tessr(a, "check", "--tree", "HEAD")
    assert judged.code == 0, f"{stopped.out}\n{judged.err}"


def refused_untouched(world, remote, repo, *argv: str) -> str:
    before = world.remote_refs(remote)
    answer = world.tessr(repo, *argv)
    assert answer.code == 1, answer.out
    assert world.remote_refs(remote) == before, f"refused after a push:\n{answer.err}"
    return answer.err


def test_the_plan_of_numbers_names_and_a_successor_says_each_id_the_validation_then_gives(world):
    # refs: ADR-34.2.9
    remote, a = cache(world)
    ok(world.tessr(a, "mint", "decisions", "One"), "a number")
    ok(world.tessr(a, "mint", "lexicon", "Portal", "--alias", "Porch"), "a name and its alias")
    ok(world.tessr(a, "mint", "lexicon", "Attic"), "a second name")
    ok(world.tessr(a, "retire", "--name", "Door", "--by", "Hatch"), "a drafted rename")
    rows(a, "Gate | Hatch", "Fence | Wall", "Portal | Porch", "Attic | ")
    write_lf(a / "docs/prose.md", "# Prose\n\nThe Gate opens.\n")
    planned = ok(world.tessr(a, "draft", "stop", "--plan"), "the plan")
    listed = ok(world.tessr(a, "draft", "stop", "--plan", "--json"), "the plan's JSON").json()["sync"]
    assert [(row["id"], [name["name"] for name in row["names"]]) for row in listed["bound"]] == [
        ("LEX-1", ["Hatch"]), ("LEX-3", ["Portal", "Porch"]), ("LEX-4", ["Attic"])]
    assert listed["digest"] == digest_of(planned.out)
    stopped = ok(world.tessr(a, "draft", "stop", "--digest", listed["digest"]), "draft stop")
    lines = ['bind "Hatch" to LEX-1', 'bind "Portal", "Porch" to LEX-3', 'bind "Attic" to LEX-4']
    assert [line.removeprefix("would ") for line in planned.out.splitlines() if line.startswith("would bind")] == lines
    assert [line.replace("bound", "bind", 1) for line in stopped.out.splitlines() if line.startswith("bound")] == lines


def test_a_drafted_name_that_collides_is_refused_before_a_drafted_number_is_granted(world):
    # refs: ADR-34.2.9
    remote, a = drafted_fixture(world)
    ok(world.tessr(a, "mint", "decisions", "Six", "--provisional"), "a number")
    ok(world.tessr(a, "mint", "lexicon", "Portal", "--provisional"), "a name")
    lexicon = a / "docs/lexicon.md"
    write_lf(lexicon, lexicon.read_text("utf-8") + "| portal |  |\n")
    assert "error[E-NAME-DUPLICATE]" in refused_untouched(world, remote, a, "sync")


def test_an_alias_added_to_a_drafted_name_after_the_review_changes_the_digest(world):
    # refs: ADR-34.2.9
    remote, a = cache(world)
    ok(world.tessr(a, "mint", "lexicon", "Portal"), "a name")
    reviewed = digest_of(ok(world.tessr(a, "draft", "stop", "--plan"), "the reviewed plan").out)
    rows(a, "Gate | Door", "Fence | Wall", "Portal | Porch")
    assert "error[E-SYNC-MOVED]" in refused_untouched(world, remote, a, "draft", "stop", "--digest", reviewed)


def test_a_drafted_name_no_git_identity_can_sign_is_refused_before_a_drafted_number_is_granted(world):
    # refs: ADR-34.2.9
    remote, a = drafted_fixture(world)
    ok(world.tessr(a, "mint", "decisions", "Six", "--provisional"), "a number, which Tessera's own identity signs")
    ok(world.tessr(a, "mint", "lexicon", "Portal", "--provisional"), "a name, which its author signs")
    world.git(a, "config", "user.name", "")
    ok(world.tessr(a, "system", "engine", "stop"), "the engine started before the identity went")
    before = world.remote_refs(remote)
    refused = world.tessr(a, "sync")
    assert world.remote_refs(remote) == before, f"refused after a push:\n{refused.err}"
    assert refused.code != 0 and "GIT_AUTHOR_IDENT" in refused.err, refused.out + refused.err
