"""AC-621: no number is given below one that landed on the Default branch above the Ledger's counter (ADR-2.2).
Every remote is a local bare repository.

`Rewound`: DOC-1 to DOC-4 and DOC-7 landed, DOC-5 and DOC-6 were minted and never landed, then the Ledger of `adr` was
put back to the head S, at counter 4. `intact`: DOC-1 to DOC-4 landed and nothing was lost. A race is made by the test's
git, first on the PATH of the engine the command starts (`Raced`)."""

from __future__ import annotations

import re
import shlex
import shutil
from dataclasses import dataclass
from difflib import ndiff
from pathlib import Path

import pytest

from support.asked import exclusion
from support.ledgerlanded import ADR, CONFIG, REGISTRIES, TASKS, configured, intact, land, mint, write_lf
from support.question import at_a_console
from support.racing import Raced, raced
from support.recording_git import counting, recorded, told
from support.view import ok
from support.world import Result, run_bounded, shell_path

CLAIM = "tessr adopt docs/adr --plan"
BEHIND = "git merge --ff-only origin/main && "
IN_ONE_FILE = """
[registries.tasks]
prefix = "TK"
title = "Tasks"
counter_start = 1

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"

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


@dataclass
class Rewound:
    world: object
    remote: Path
    a: Path
    kept: str
    lost: str
    landed: str

    def rewind(self) -> None:
        self.world.git(self.remote, "update-ref", ADR, self.kept)

    def fresh(self, name: str = "fresh") -> Path:
        return self.world.clone(self.remote, name)


def rewound(world, rewind: bool = True, to: int = 4, **options) -> Rewound:
    """`to`, the counter of the head S: 4, or 6, where DOC-7 is the number the Ledger gives next."""
    remote, a = intact(world, **options)
    kept = world.git(remote, "rev-parse", ADR)
    assert mint(world, a, "Five", "Six") == ["DOC-5", "DOC-6"]
    kept = world.git(remote, "rev-parse", ADR) if to == 6 else kept
    assert mint(world, a, "Seven") == ["DOC-7"]
    for number in ("005-five", "006-six"):
        (a / f"docs/adr/{number}.md").unlink()
    landed = land(world, a, "DOC-7")
    case = Rewound(world, remote, a, kept, world.git(remote, "rev-parse", ADR), landed)
    if rewind:
        case.rewind()
    return case


def gone(number: int, removed: str, path: str) -> str:
    """The `next:` for a number whose file the commit `removed` took away: the line that keeps it, or the file back."""
    return then(number, f'land the line that keeps {number} from every document: [registries.adr.reused] {number} = '
                f'"{removed}" in {CONFIG}; if you want it back: put back the text that this prints, then adopt it: '
                f"git show {removed}^:{path}", "it was written by hand and is gone for good")


def then(number: int, claim: str = f"claim it: {CLAIM}", written: str = "it is a record written by hand") -> str:
    return (f"if tessr gave DOC-{number}, if it is a mistake or if you do not know: tessr explain E-ALLOC-LANDED; if "
            f"{written}, {claim}")


def refusal(commit: str, number: int = 7, counter: int = 4, following: str | None = None, branch: str = "origin/main") -> str:
    """The two lines ADR-2.2 gives, whole."""
    return (f"tessr: error[E-ALLOC-LANDED]: {ADR}: DOC-{number} landed on {branch} at {commit[:12]}, above the ledger's "
            f"counter {counter}: it was written by hand, or the ledger lost its grant and DOC-{counter + 1} may be given "
            f"already; expected no number of adr on {branch} above {counter}, found DOC-{number}.\n"
            f"  next: {following or then(number)}\n")


def refused(result: Result, text: str) -> str | None:
    """What differs from the refusal `text`, in one line; None when nothing does."""
    said = result.err + result.out
    if result.code != 1 or said.count("error[E-ALLOC-LANDED]") != 1:
        return f"exit {result.code}: {said[:500]}"
    return None if text in said else f"another refusal: {said[:900]}"


def state(world, repo: Path, remote: Path) -> tuple[str, str]:
    return world.git(repo, "status", "--porcelain", "--untracked-files=all"), world.git(remote, "for-each-ref")


@pytest.mark.parametrize("option", [(), ("--plan",)], ids=["mint", "plan"])
def test_a_mint_is_refused_below_a_landed_number_and_writes_nothing(world, option):
    # refs: AC-621
    case = rewound(world)
    fresh = case.fresh()
    before = state(world, fresh, case.remote)
    said = world.tessr(fresh, "mint", "adr", "x", *option)
    assert (said.code, said.out, said.err) == (1, "", refusal(case.landed))
    assert state(world, fresh, case.remote) == before
    error = world.tessr(fresh, "mint", "adr", "x", *option, "--json").error()
    assert (error["code"], error["location"], error["next"]) == ("E-ALLOC-LANDED", ADR, then(7)), error
    assert state(world, fresh, case.remote) == before


def test_another_registry_and_a_draft_are_given_their_numbers(world):
    # refs: AC-621
    case = rewound(world)
    fresh = case.fresh()
    assert mint(world, fresh, "x", registry="notes") == ["NOT-1"]
    drafted = ok(world.tessr(fresh, "mint", "adr", "--provisional", "x", "--json"), "a draft mint").json()
    assert drafted["provisional"], drafted
    assert refused(world.tessr(fresh, "mint", "adr", "x"), refusal(case.landed)) is None, "the control"


@pytest.mark.parametrize(("name", "line"), [
    ("loose.md", "would adopt DOC-5\tdocs/adr/loose.md"),
    ("006-six.md", "may adopt DOC-6\tdocs/adr/006-six.md\t(above this clone's ledger view at counter 4; it may have been "
                   "granted)")], ids=["loose.md", "006-six.md"])
def test_an_adoption_below_a_landed_number_is_refused(world, name, line):
    # refs: AC-621, AC-219
    """Its plan fetches nothing, so it reads as AC-219 says, right after the act's fetch too."""
    case = rewound(world)
    fresh = case.fresh()
    write_lf(fresh / "docs/adr" / name, "# A document\n")
    before = state(world, fresh, case.remote)
    said = world.tessr(fresh, "adopt", f"docs/adr/{name}")
    assert refused(said, refusal(case.landed)) is None, refused(said, refusal(case.landed))
    assert state(world, fresh, case.remote) == before
    planned = ok(world.tessr(fresh, "adopt", f"docs/adr/{name}", "--plan"), "the plan")
    assert [found for found in planned.out.splitlines() if " adopt DOC-" in found] == [line], planned.out
    assert "E-ALLOC-LANDED" not in planned.out + planned.err, planned.out + planned.err
    assert state(world, fresh, case.remote) == before


def test_a_commit_whose_hook_adopts_is_refused(world):
    # refs: AC-621
    case = rewound(world, registries=REGISTRIES + "\n[policy]\nadopt_on_commit = true\n")
    fresh = case.fresh()
    ok(world.tessr(fresh, "setup", "hooks"), "hooks")
    write_lf(fresh / "docs/adr/loose.md", "# A document\n")
    world.git(fresh, "add", "docs/adr/loose.md")
    before = state(world, fresh, case.remote)
    commit = run_bounded(["git", "commit", "-q", "-m", "x"], cwd=fresh, env=world.env,
                         capture_output=True, encoding="utf-8")
    said = commit.stdout + commit.stderr
    assert commit.returncode != 0 and refusal(case.landed) in said, said
    assert state(world, fresh, case.remote) == before


def test_check_takes_no_file_as_adopted_where_the_hook_is_refused(world):
    # refs: AC-298, AC-621
    """The exit 0 of `tessr check` says that a commit of those bytes passes, and `notice[adopt]` counts what the hook
    adopts: neither is given over a file whose adoption is refused for a number that landed. Once nothing is lost, the
    control, both are."""
    case = rewound(world, registries=REGISTRIES + "\n[policy]\nadopt_on_commit = true\n")
    fresh = case.fresh()
    write_lf(fresh / "docs/adr/loose.md", "# A document\n")
    answer = world.tessr(fresh, "check", "--json").json()
    assert (answer["exit"], answer["errors"], "adopt" in answer) == (1, [], False), answer
    assert "docs/adr/loose.md" in {error["location"].split(":")[0] for error in answer["unfinished"]}, answer
    world.git(case.remote, "update-ref", ADR, case.lost)
    ok(world.tessr(fresh, "system", "fetch"), "fetch")
    answer = world.tessr(fresh, "check", "--json").json()
    assert (answer["exit"], answer["adopt"]) == (0, {"count": 1}), answer


@pytest.mark.parametrize("drafting", [False, True], ids=["sync", "draft-stop"])
def test_a_validation_below_a_landed_number_is_refused(world, drafting):
    # refs: AC-621
    case = rewound(world)
    fresh = case.fresh()
    world.git(fresh, "switch", "-qc", "work")
    if drafting:
        ok(world.tessr(fresh, "draft", "start"), "draft start")
    ok(world.tessr(fresh, "mint", "adr", "--provisional", "Drafted"), "a draft")
    world.commit_all(fresh, "a draft")
    before = state(world, fresh, case.remote)
    for argv in ((("draft", "stop"), ("draft", "stop", "--plan")) if drafting else (("sync",), ("sync", "--plan"))):
        said = world.tessr(fresh, *argv)
        assert refused(said, refusal(case.landed)) is None, (argv, refused(said, refusal(case.landed)))
        assert state(world, fresh, case.remote) == before, argv


@pytest.mark.parametrize("act", ["mint", "loose.md", "007-other.md", "sync", "draft-stop"])
def test_the_landed_number_itself_is_given_to_no_other_document(world, act):
    # refs: AC-621
    case = rewound(world, to=6)
    fresh = case.fresh()
    argv = [("mint", "adr", "x"), ("mint", "adr", "x", "--plan")]
    if act.endswith(".md"):
        write_lf(fresh / "docs/adr" / act, "# A document\n")
        argv = [("adopt", f"docs/adr/{act}")]  # its plan fetches nothing, and is refused for no landed number
    elif act != "mint":
        world.git(fresh, "switch", "-qc", "work")
        if act == "draft-stop":
            ok(world.tessr(fresh, "draft", "start"), "draft start")
        ok(world.tessr(fresh, "mint", "adr", "--provisional", "Drafted"), "a draft")
        world.commit_all(fresh, "a draft")
        argv = [tuple(act.split("-")), (*act.split("-"), "--plan")]
    before, text = state(world, fresh, case.remote), refusal(case.landed, counter=6)
    for command in argv:
        said = world.tessr(fresh, *command)
        assert refused(said, text) is None, (command, refused(said, text))
        assert state(world, fresh, case.remote) == before, command
    if act.endswith(".md"):
        planned = ok(world.tessr(fresh, "adopt", f"docs/adr/{act}", "--plan"), "the plan")
        line = "would adopt DOC-8\tdocs/adr/loose.md" if act == "loose.md" else (
            "may adopt DOC-7\tdocs/adr/007-other.md\t(above this clone's ledger view at counter 6; it may have been granted)")
        assert [found for found in planned.out.splitlines() if " adopt DOC-" in found] == [line], planned.out
        assert "E-ALLOC-LANDED" not in planned.out + planned.err, planned.out + planned.err
        assert state(world, fresh, case.remote) == before


def test_the_landed_number_itself_is_claimed_by_the_file_that_landed(world):
    # refs: AC-621
    case = rewound(world, to=6)
    fresh = case.fresh()
    ok(world.tessr(fresh, "adopt", "docs/adr/007-seven.md"), "the claim of the very file that landed")
    assert mint(world, fresh, "x") == ["DOC-8"]


def test_a_landed_number_that_was_removed_is_refused_until_it_is_declared_reused(world):
    # refs: AC-621
    case = rewound(world, rewind=False)
    (case.a / "docs/adr/007-seven.md").unlink()
    removed = land(world, case.a, "DOC-7 removed")
    case.rewind()
    fresh = case.fresh()
    text = refusal(case.landed, following=gone(7, removed, "docs/adr/007-seven.md"))
    said = world.tessr(fresh, "mint", "adr", "x")
    assert refused(said, text) is None, refused(said, text)
    land(world, fresh, "7 is reused", configured(fresh, "", f'\n[registries.adr.reused]\n7 = "{removed}"\n'))
    assert mint(world, fresh, "x", "y", "z") == ["DOC-5", "DOC-6", "DOC-8"]


@pytest.mark.parametrize("act", ["mints", "mints-together", "adoption", "validation"])
def test_no_act_gives_a_number_declared_reused_that_no_file_states(world, act):
    # refs: AC-621
    """The first Ledger is made on a history that removed DOC-2 before the Registry was declared with it `reused`."""
    seed = world.repo("seed")
    write_lf(seed / "docs/adr/001-one.md", "# One\n")
    write_lf(seed / "docs/adr/002-two.md", "# Two\n")
    world.commit_all(seed, "two documents")
    (seed / "docs/adr/002-two.md").unlink()
    removed = world.commit_all(seed, "DOC-2 removed")
    world.write_config(seed, REGISTRIES + f'\n[registries.adr.reused]\n2 = "{removed}"\n')
    world.commit_all(seed, "configuration")
    remote = world.bare()
    world.git(seed, "push", "-q", str(remote), "HEAD:main")
    clone = world.clone(remote, "clone")
    ok(world.tessr(clone, "setup", "converge"), "converge")
    assert "\n2\t" not in "\n" + world.ledger_file(remote, ADR, "entries"), "the premise: no row records DOC-2"
    if act == "mints":
        assert mint(world, clone, "x", "y") == ["DOC-3", "DOC-4"]
        return
    if act == "mints-together":
        ok(world.tessr(clone, "mint", "adr", "x", "--also", "y"), "two titles")
    elif act == "adoption":
        for name in ("a.md", "b.md"):
            write_lf(clone / "docs/adr" / name, "# A document\n")
        ok(world.tessr(clone, "adopt", "docs/adr/a.md", "docs/adr/b.md"), "adopt")
    else:
        world.git(clone, "switch", "-qc", "work")
        for title in ("x", "y"):
            ok(world.tessr(clone, "mint", "adr", "--provisional", title), "a draft")
        world.commit_all(clone, "two drafts")
        ok(world.tessr(clone, "sync"), "sync")
    given = [line.split("\t")[0] for line in world.ledger_file(remote, ADR, "entries").splitlines() if line[:1].isdigit()]
    assert given == ["1", "3", "4"], given


@pytest.mark.parametrize("debt", [False, True], ids=["plain", "listed-in-debt"])
@pytest.mark.parametrize("deleted", [False, True], ids=["file-kept", "file-deleted"])
def test_a_mistake_is_refused_until_it_is_excluded(world, debt, deleted):
    # refs: AC-621
    listed = '\n[citations]\ndebt = ["docs/adr/9000-x.md"]\n' if debt else ""
    remote, a = intact(world, REGISTRIES + listed)
    landed = land(world, a, "a mistake", {"docs/adr/9000-x.md": "# A mistake\n"})
    text = refusal(landed, 9000)
    fresh = world.clone(remote, "fresh")  # a mint of `a`, which pushes first, would leave its grant
    for _ in range(2):
        said = world.tessr(fresh, "mint", "adr", "x")
        assert refused(said, text) is None, refused(said, text)
    if deleted:
        (a / "docs/adr/9000-x.md").unlink()
    template = 'file_name = "{n:03}-{title}.md"\n'
    land(world, a, "it is excluded", configured(a, template, template + 'exclude = ["9000-*.md"]\n'))
    assert mint(world, world.clone(remote, "after"), "x") == ["DOC-5"]


def test_a_mistake_deleted_alone_still_refuses(world):
    # refs: AC-621
    remote, a = intact(world)
    landed = land(world, a, "a mistake", {"docs/adr/9000-x.md": "# A mistake\n"})
    (a / "docs/adr/9000-x.md").unlink()
    removed = land(world, a, "deleted")
    text = refusal(landed, 9000, following=gone(9000, removed, "docs/adr/9000-x.md"))
    said = world.tessr(world.clone(remote, "fresh"), "mint", "adr", "x")
    assert refused(said, text) is None, refused(said, text)


def test_a_date_states_no_number(world):
    # refs: AC-621
    remote, a = intact(world)
    land(world, a, "a dated note", {"docs/adr/2026-12-23-x.md": "# A note\n"})
    assert mint(world, world.clone(remote, "fresh"), "x") == ["DOC-5"]


def test_a_row_written_by_hand_is_refused_and_a_name_never_is(world):
    # refs: AC-621
    names = "# Names\n\n| Id | Name | Aliases |\n|---|---|---|\n"
    remote = world.seeded_remote(REGISTRIES + IN_ONE_FILE, {"docs/tasks.md": "# Tasks\n", "docs/lexicon.md": names})
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    assert mint(world, a, "First", registry="tasks") == ["TK-1"]
    land(world, a, "TK-1")
    kept = (a / "docs/tasks.md").read_text("utf-8")
    landed = land(world, a, "TK-9 and WORD-9 by hand", {
        "docs/tasks.md": kept.rstrip("\n") + "\n\n## TK-9 — By hand\n\nBody.\n",
        "docs/lexicon.md": names + "| WORD-9 | By hand | |\n"})
    fresh = world.clone(remote, "fresh")
    error = world.tessr(fresh, "mint", "tasks", "x", "--json").error()
    assert (error["code"], error["location"]) == ("E-ALLOC-LANDED", TASKS), error
    assert f"TK-9 landed on origin/main at {landed[:12]}, above the ledger's counter 1" in error["message"], error
    assert error["next"].endswith("claim it: tessr adopt docs/tasks.md --plan"), error
    named = world.tessr(fresh, "mint", "lexicon", "Harbour", "--json")
    assert named.code == 0 and "E-ALLOC-LANDED" not in named.out, named.out
    world.git(fresh, "checkout", "-q", "--", ".")
    land(world, fresh, "the row is removed", {"docs/tasks.md": kept})
    assert mint(world, fresh, "x", registry="tasks") == ["TK-2"]


def test_the_claim_runs_as_printed(world):
    # refs: AC-621
    remote, a = intact(world)
    landed = land(world, a, "past the hook", {"docs/adr/007-by-hand.md": "# By hand\n", "docs/adr/loose.md": "# Loose\n"})
    fresh = world.clone(remote, "fresh")
    assert refused(world.tessr(fresh, "mint", "adr", "x"), refusal(landed)) is None, "the premise"
    planned = ok(world.tessr(fresh, *CLAIM.split()[1:]), "the claim").out
    apply = planned.strip().splitlines()[-1]
    assert apply.startswith("next: tessr adopt "), planned
    adopted = ok(world.tessr(fresh, *apply.split()[2:], "--json"), apply).json()
    assert [item["id"] for registry in adopted["registries"] for item in registry["adopted"]] == ["DOC-7", "DOC-8"], adopted
    assert mint(world, fresh, "x") == ["DOC-9"]


def test_the_claim_of_a_checkout_that_is_behind_brings_the_record_first(world):
    # refs: AC-621
    remote, a = intact(world)
    fresh = world.clone(remote, "fresh")
    landed = land(world, a, "past the hook", {"docs/adr/007-by-hand.md": "# By hand\n"})
    text = refusal(landed, following=then(7, f"claim it: {BEHIND}{CLAIM}"))
    said = world.tessr(fresh, "mint", "adr", "x")
    assert refused(said, text) is None, refused(said, text)
    world.git(fresh, *BEHIND.split()[1:-1])
    assert "DOC-7" in ok(world.tessr(fresh, *CLAIM.split()[1:]), "the claim").out


def test_one_validation_grants_a_drafted_claim_and_a_draft_above_it(world):
    # refs: AC-621
    """The draft's line comes first in the Moves file: the claim is taken first whatever the order."""
    remote, a = intact(world)
    land(world, a, "past the hook", {"docs/adr/007-by-hand.md": "# By hand\n"})
    fresh = world.clone(remote, "fresh")
    world.git(fresh, "switch", "-qc", "work")
    ok(world.tessr(fresh, "draft", "start"), "draft start")
    ok(world.tessr(fresh, "mint", "adr", "Drafted"), "a draft")
    ok(world.tessr(fresh, "adopt", "docs/adr/007-by-hand.md"), "a drafted adoption")
    world.commit_all(fresh, "a draft and a claim")
    ok(world.tessr(fresh, "draft", "stop", "--plan"), "the plan")
    ok(world.tessr(fresh, "draft", "stop"), "the validation")
    names = sorted(path.name for path in (fresh / "docs/adr").iterdir())
    assert names[-2:] == ["007-by-hand.md", "008-drafted.md"], names
    entries = world.ledger_file(remote, ADR, "entries")
    assert "\n7\t" in entries and "\n8\t" in entries and "\n5\t" not in entries, entries


def test_the_repair_ends_the_refusal(world):
    # refs: AC-621
    case = rewound(world)
    fresh = case.fresh()
    assert refused(world.tessr(fresh, "mint", "adr", "x"), refusal(case.landed)) is None, "the premise"
    world.git(case.a, "push", "-q", "origin", f"{case.lost}:{ADR}")
    assert mint(world, fresh, "x") == ["DOC-8"]


def test_a_clone_idle_since_before_is_refused_and_brought_level(world):
    # refs: AC-621
    remote, a = intact(world)
    idle = world.clone(remote, "idle")
    ok(world.tessr(idle, "system", "fetch"), "its last fetch, at counter 4")
    kept = world.git(remote, "rev-parse", ADR)
    assert mint(world, a, "Five", "Six", "Seven")[-1] == "DOC-7"
    for name in ("005-five.md", "006-six.md"):
        (a / "docs/adr" / name).unlink()
    landed = land(world, a, "DOC-7")
    world.git(remote, "update-ref", ADR, kept)
    assert world.git(idle, "rev-parse", "origin/main") != landed, "the premise: nothing in this clone shows DOC-7"
    text = refusal(landed, following=then(7, f"claim it: {BEHIND}{CLAIM}"))
    said = world.tessr(idle, "mint", "adr", "x")
    assert refused(said, text) is None, refused(said, text)
    assert world.git(idle, "rev-parse", "origin/main") == landed


def test_a_number_adopted_above_the_counter_and_its_gap_refuse_nobody(world):
    # refs: AC-621
    remote, a = intact(world)
    write_lf(a / "docs/adr/020-by-hand.md", "# By hand\n")
    ok(world.tessr(a, "adopt", "docs/adr/020-by-hand.md"), "the adoption")
    land(world, a, "DOC-20, adopted")
    assert mint(world, a, "x") == ["DOC-21"]
    assert mint(world, world.clone(remote, "fresh"), "y") == ["DOC-22"]


def test_the_files_moved_to_another_folder_refuse_nobody(world):
    # refs: AC-621
    remote, a = intact(world)
    ok(world.tessr(a, "registry", "move", "adr", "--path", "docs/decisions"), "registry move")
    land(world, a, "moved")
    ok(world.tessr(a, "setup", "converge"), "converge")
    assert mint(world, world.clone(remote, "fresh"), "x") == ["DOC-5"]


@pytest.mark.parametrize("cover", ["a floor", "a clear's witness", "a horizon"])
def test_numbers_that_something_covers_refuse_nobody(world, cover):
    # refs: AC-621
    """DOC-1 to DOC-4 are removed from the Default branch, whose history states them, and `adr` is started again."""
    remote, a = intact(world)
    declared = (a / CONFIG).read_text("utf-8")
    for path in (a / "docs/adr").glob("*.md"):
        path.unlink()
    if cover == "a clear's witness":
        land(world, a, "no documents")
        for _ in range(2):
            plan = ok(world.tessr(a, "setup", "clear", "--plan", "--json"), "clear plan").json()
            ok(world.tessr(a, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"]), "clear")
            if world.git(a, "status", "--porcelain"):
                land(world, a, "Clear Tessera")
    else:
        table = REGISTRIES[REGISTRIES.index("[registries.adr]"):REGISTRIES.index("[registries.notes]")]
        land(world, a, "adr is removed", configured(a, table, ""))
        plan = ok(world.tessr(a, "ledger", "purge", "adr", "--plan", "--json"), "purge plan").json()
        ok(world.tessr(a, "ledger", "purge", "adr", "--confirm", "adr", "--digest", plan["digest"]), "purge")
    land(world, a, "adr again", {CONFIG: declared})
    if cover == "a horizon":
        ok(world.tessr(a, "setup", "horizon", "HEAD"), "horizon")
        land(world, a, "the horizon alone")
    assert ADR not in world.remote_refs(remote), "the premise: its Ledger ended"
    fresh = world.clone(remote, "fresh")
    first = world.tessr(fresh, "mint", "adr", "x", "--json")
    assert first.code == 0 and "E-ALLOC-LANDED" not in first.out, first.out
    second = world.tessr(world.clone(remote, "second"), "mint", "adr", "y", "--json")
    assert second.code == 0 and second.json()["id"] == f"DOC-{int(first.json()['id'][4:]) + 1}", second.out


def recorded_above(world, end: str, put_back: bool = True) -> tuple[Path, Path]:
    """The remote and clone `b`: DOC-1 landed, DOC-2 minted and never landed; the Ledger of `adr` ended at counter 2, by
    `end`, `adr` declared again, then the head at counter 1 put back by `b`, which saw no more."""
    remote = world.seeded_remote(REGISTRIES)
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge"), "converge")
    assert mint(world, a, "One") == ["DOC-1"]
    land(world, a, "DOC-1")
    b = world.clone(remote, "b")
    ok(world.tessr(b, "system", "fetch"), "b saw counter 1")
    seen = world.git(remote, "rev-parse", ADR)
    assert mint(world, a, "Two") == ["DOC-2"]
    (a / "docs/adr/002-two.md").unlink()
    declared = (a / CONFIG).read_text("utf-8")
    if end == "a clear":
        for _ in range(2):
            plan = ok(world.tessr(a, "setup", "clear", "--plan", "--json"), "clear plan").json()
            ok(world.tessr(a, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"]), "clear")
            if world.git(a, "status", "--porcelain"):
                land(world, a, "Clear Tessera")
    else:
        table = REGISTRIES[REGISTRIES.index("[registries.adr]"):REGISTRIES.index("[registries.notes]")]
        land(world, a, "adr is removed", configured(a, table, ""))
        plan = ok(world.tessr(a, "ledger", "purge", "adr", "--plan", "--json"), "purge plan").json()
        ok(world.tessr(a, "ledger", "purge", "adr", "--confirm", "adr", "--digest", plan["digest"]), "purge")
    land(world, a, "adr again", {CONFIG: declared})
    assert ADR not in world.remote_refs(remote), "the premise: its Ledger ended"
    if put_back:
        world.git(b, "push", "-q", "origin", f"{seen}:{ADR}")
    return remote, b


@pytest.mark.parametrize("end", ["a clear"])
def test_a_ledger_put_back_by_the_lines_tessr_prints_gives_the_number_after_the_recorded_counter(world, end):
    # refs: AC-621
    """In the clone that saw counter 1: each `next:` a mint prints is run, its owner answering `y`, until one is given."""
    remote, b = recorded_above(world, end, put_back=False)
    world.git(b, "fetch", "-q", "origin")
    world.git(b, "merge", "-q", "--ff-only", "origin/main")
    printed: list[str] = []
    for _ in range(4):
        said = at_a_console(world, b, "mint", "adr", "x", "--json")
        if said.code == 0:
            break
        line = clauses_of(said)
        printed.append(line)
        for command in line.split(" && "):
            words = shlex.split(command)
            assert "ledger" not in words and "clear" not in words, f"no line ends a ledger: {printed}"
            if words[0] == "tessr":
                ok(at_a_console(world, b, *words[1:], typed="y\n"), command)
            else:
                world.git(b, *words[1:])
    assert said.code == 0 and said.json()["id"] == "DOC-3", (printed, said.out + said.err)


def clauses_of(refused: Result) -> str:
    """The command the last clause of a refusal's `next:` ends on."""
    lines = re.findall(r"^  next: (.+)$", refused.err, re.M)
    if not lines:
        told = refused.error()
        lines = [one["next"] for one in (told if isinstance(told, list) else [told])]
    return lines[-1].rsplit("; ", 1)[-1].rsplit(": ", 1)[-1]


def test_a_purge_undone_by_the_lines_its_clone_prints_gives_the_number_after_the_deleted_counter(world):
    # refs: AC-621, AC-450
    """In the clone that purged: the reset's plan of the deleted head, then the push that its `next:` names."""
    remote, _ = recorded_above(world, "a purge", put_back=False)
    a = world.root / "a"
    deleted = world.git(remote, "cat-file", "-p", "refs/tessera/floor/DOC:purged").split("\t")[1]
    undo = f"tessr ledger reset adr --plan --include {deleted}"
    named = world.tessr(a, "check")
    assert undo in named.out + named.err, named.out + named.err
    planned = ok(world.tessr(a, *shlex.split(undo)[1:]), undo)
    push = re.findall(r"^next: (?:restore it with: )?(.+)$", planned.out, re.M)
    assert push == [f"git push origin {deleted}:{ADR}"], planned.out
    world.git(a, *shlex.split(push[0])[1:])
    assert world.git(remote, "rev-parse", ADR) == deleted
    assert mint(world, a, "x") == ["DOC-3"]
    fresh = world.clone(remote, "fresh")
    write_lf(fresh / "docs/adr/loose.md", "# A document\n")
    adopted = ok(world.tessr(fresh, "adopt", "docs/adr/loose.md"), "once it is back, nothing is refused")
    assert "adopted DOC-4\t" in adopted.out, adopted.out


@pytest.mark.parametrize("act", ["mint", "plan", "adoption", "validation"])
@pytest.mark.parametrize("end", ["a purge", "a clear"])
def test_a_ledger_put_back_below_the_counter_that_ended_it_gives_the_number_after_that_counter(world, end, act):
    # refs: AC-621
    remote, _ = recorded_above(world, end)
    fresh = world.clone(remote, "fresh")
    if act == "plan":
        said = ok(world.tessr(fresh, "mint", "adr", "x", "--plan", "--json"), "mint --plan").json()
        assert said["id"] == "DOC-3", said
        return
    if act == "mint":
        assert mint(world, fresh, "x", "y") == ["DOC-3", "DOC-4"]
        return
    if act == "adoption":
        write_lf(fresh / "docs/adr/loose.md", "# A document\n")
        ok(world.tessr(fresh, "adopt", "docs/adr/loose.md"), "adopt")
    else:
        world.git(fresh, "switch", "-qc", "work")
        ok(world.tessr(fresh, "draft", "start"), "draft start")
        ok(world.tessr(fresh, "mint", "adr", "Drafted"), "a draft")
        world.commit_all(fresh, "a draft")
        ok(world.tessr(fresh, "draft", "stop"), "the validation")
    given = [line.split("\t")[0] for line in world.ledger_file(remote, ADR, "entries").splitlines() if line[:1].isdigit()]
    assert given == ["1", "3"], given


def test_a_horizon_past_the_purge_frees_the_numbers_its_floor_recorded(world):
    # refs: AC-621
    remote, _ = recorded_above(world, "a purge")
    fresh = world.clone(remote, "fresh")
    ok(world.tessr(fresh, "setup", "horizon", "HEAD"), "horizon")
    land(world, fresh, "the horizon alone")
    assert mint(world, fresh, "x") == ["DOC-2"]


def gits(world, repo: Path, *argv: str) -> list[str]:
    """The git processes `tessr <argv>` starts in `repo`, its engine started for it."""
    world.tessr(repo, "system", "engine", "stop")
    env, log = counting(world, f"{repo.name}-counted")
    ok(world.tessr(repo, *argv, env=env), str(argv))
    world.tessr(repo, "system", "engine", "stop")
    return [told(call) for call in recorded(log)]


@pytest.mark.parametrize("act", ["mint", "adoption", "validation"])
@pytest.mark.parametrize("end, record", [("a purge", "refs/tessera/floor/DOC"), ("a clear", "refs/tessera/cleared")])
def test_a_counter_on_record_costs_no_act_a_git_process(world, end, record, act):
    # refs: AC-621
    remote, _ = recorded_above(world, end)
    plain = world.root / "plain.git"
    shutil.copytree(remote, plain)
    assert record in world.remote_refs(plain), world.remote_refs(plain)
    world.git(plain, "update-ref", "-d", record)
    counted = {}
    for name, place in (("beside-it", remote), ("without-it", plain)):
        clone, argv = world.clone(place, name), ("mint", "adr", "x")
        if act == "adoption":
            write_lf(clone / LOOSE, "# Loose\n")
            argv = ("adopt", LOOSE)
        elif act == "validation":
            world.git(clone, "switch", "-qc", "work")
            ok(world.tessr(clone, "draft", "start"), "draft start")
            ok(world.tessr(clone, "mint", "adr", "Drafted"), "a draft")
            world.commit_all(clone, "a draft")
            planned = ok(world.tessr(clone, "draft", "stop", "--plan"), "the plan")
            argv = ("draft", "stop", "--digest", re.search(r"^digest:? ([0-9a-f]{16})$", planned.out, re.M)[1])
        counted[name] = gits(world, clone, *argv)
    beside, without = counted["beside-it"], counted["without-it"]
    assert 0 < len(beside) <= len(without), f"{len(beside)} for {len(without)}:\n" + "\n".join(ndiff(without, beside))


@pytest.mark.parametrize("late", ["the checked-out branch", "origin/main"])
def test_a_clone_that_is_behind_is_given_the_next_number(world, late):
    # refs: AC-621
    remote, a = intact(world)
    behind = world.clone(remote, "behind")
    assert mint(world, a, "Five", "Six") == ["DOC-5", "DOC-6"]
    land(world, a, "DOC-5 and DOC-6")
    if late == "the checked-out branch":
        world.git(behind, "fetch", "-q", "origin")
    assert mint(world, behind, "x") == ["DOC-7"]


def later(world, remote: Path, titles: tuple[str, ...]) -> tuple[list[list[str]], list[str]]:
    """The steps, run in the remote, by which another clone mints and lands `titles`, and the numbers it was given: made
    now, then taken back."""
    before = {ref: world.git(remote, "rev-parse", ref) for ref in (ADR, "refs/heads/main")}
    other = world.clone(remote, "other")
    given = mint(world, other, *titles)
    land(world, other, "landed meanwhile")
    after = {ref: world.git(remote, "rev-parse", ref) for ref in before}
    for ref, head in before.items():
        world.git(remote, "update-ref", ref, head)
    return [["update-ref", ref, after[ref]] for ref in before], given


@pytest.mark.parametrize("when", ["before", "between", "after"])
def test_a_number_landed_while_the_run_reads_refuses_nobody(world, when):
    # refs: AC-621
    remote, _ = intact(world)
    fresh = world.clone(remote, "fresh")
    steps, given = later(world, remote, ("Meanwhile",))
    assert given == ["DOC-5"], "the premise"
    ran = raced(world, fresh, remote, "mint", "adr", "x", "--json", when=when, steps=steps)
    assert ran.acted, f"the premise: the run fetched a Ledger: {ran.network}"
    assert ran.result.code == 0 and ran.result.json()["id"] == "DOC-6", ran.result.out + ran.result.err


def pushes_first(world, lands: tuple[str, ...], given: tuple[str, ...]) -> tuple[Path, Path, str, str]:
    """The remote, clone `a` whose last grant is S, the remote's Ledger put back to S after another clone was given
    `given` and landed `lands`, and the commit that landed them."""
    remote, a = intact(world)
    kept = world.git(remote, "rev-parse", ADR)
    other = world.clone(remote, "other")
    mint(world, other, *given)
    for path in (other / "docs/adr").glob("*.md"):
        if path.stem[4:].capitalize() in set(given) - set(lands):
            path.unlink()
    landed = land(world, other, "landed by another clone")
    world.git(remote, "update-ref", ADR, kept)
    return remote, a, kept, landed


@pytest.mark.parametrize("lands, given, greatest", [(("Seven",), ("Five", "Six", "Seven"), 7), (("Five",), ("Five",), 5)],
                         ids=["above-the-number-given", "the-number-given"])
def test_a_mint_that_pushes_first_is_refused_before_it_prints(world, lands, given, greatest):
    # refs: AC-621
    remote, a, kept, landed = pushes_first(world, lands, given)
    before = world.git(a, "status", "--porcelain", "--untracked-files=all")
    ran = raced(world, a, remote, "mint", "adr", "x")
    assert (ran.count("push"), ran.count("fetch"), ran.count("ls-remote")) == (1, 1, 0), ran.network
    said = ran.result.err
    assert (ran.result.code, ran.result.out) == (1, "") and f"error[E-ALLOC-LANDED]: {ADR}: DOC-{greatest} landed on " \
        f"origin/main at {landed[:12]}, above the ledger's counter" in said, ran.result.out + said
    assert world.git(a, "status", "--porcelain", "--untracked-files=all") == before, "a file was written"
    head = world.git(remote, "rev-parse", ADR)
    assert world.git(remote, "rev-parse", f"{head}^") == kept, "its grant stays, one commit above S"
    assert "\n5\t" in world.ledger_file(remote, head, "entries"), "the gap: DOC-5 is granted, and no file states it"


def test_a_number_that_lands_between_the_fetch_and_the_push_of_a_mint_is_not_given(world):
    # refs: AC-621
    remote, a = intact(world)
    fresh = world.clone(remote, "fresh")
    write_lf(a / "docs/adr/005-by-hand.md", "# By hand\n")
    late = world.commit_all(a, "DOC-5 by hand")
    world.git(a, "push", "-q", "origin", "HEAD:refs/heads/late")
    ran = raced(world, fresh, remote, "mint", "adr", "x", at="push", steps=[["update-ref", "refs/heads/main", late]])
    said = ran.result.err
    assert ran.acted and ran.network[0][0] == "fetch", f"the premise: it fetched, then pushed: {ran.network}"
    assert (ran.result.code, ran.result.out) == (1, "") and said.count("error[") == 1, ran.result.out + said
    assert f"error[E-ALLOC-LANDED]: {ADR}: DOC-5 landed on origin/main at {late[:12]}, " in said, said
    assert world.git(fresh, "status", "--porcelain", "--untracked-files=all") == "", "a file was written"
    assert "\n5\t" in world.ledger_file(remote, ADR, "entries"), "its grant stays, held by no file"


LOOSE, BY_HAND = "docs/adr/loose.md", "docs/adr/005-by-hand.md"
GIVEN_BACK = f"tessr relink DOC-5 {BY_HAND} --now"


def by_hand(world, a: Path) -> str:
    """`005-by-hand.md` committed on `main`'s next commit and pushed as `late`: landed by a step of `raced`."""
    write_lf(a / BY_HAND, "# By hand\n")
    late = world.commit_all(a, "DOC-5 by hand")
    world.git(a, "push", "-q", "origin", "HEAD:refs/heads/late")
    return late


def landed_between(world, act: str) -> tuple[Path, Path, Path, Raced]:
    """`act`, whose number, DOC-5, lands on `main` in `005-by-hand.md` between its fetch and its push."""
    remote, a = intact(world)
    fresh = world.clone(remote, "fresh")
    argv = ("adopt", LOOSE)
    if act == "validation":
        world.git(fresh, "switch", "-qc", "work")
        ok(world.tessr(fresh, "draft", "start"), "draft start")
        ok(world.tessr(fresh, "mint", "adr", "Drafted"), "a draft")
        world.commit_all(fresh, "a draft")
        planned = ok(world.tessr(fresh, "draft", "stop", "--plan"), "the plan")
        argv = ("draft", "stop", "--digest", re.search(r"^digest:? ([0-9a-f]{16})$", planned.out, re.M)[1])
    else:
        write_lf(fresh / LOOSE, "# Loose\n")
    late = by_hand(world, a)
    ran = raced(world, fresh, remote, *argv, at="push", steps=[["update-ref", "refs/heads/main", late]])
    commands = [argv[0] for argv in ran.network]
    assert ran.acted and "fetch" in commands[:commands.index("push")], f"the premise: it fetched, then pushed: {commands}"
    return remote, a, fresh, ran


@pytest.mark.parametrize("act", ["adoption", "validation"])
def test_a_number_that_lands_between_the_fetch_and_the_push_is_given_by_no_act(world, act):
    # refs: AC-621
    remote, a, fresh, ran = landed_between(world, act)
    said = ran.result.out + ran.result.err
    assert ran.result.code == 1 and said.count("error[") == 1, said
    assert f"error[E-ALLOC-LANDED]: {ADR}: DOC-5 landed on origin/main at " in said, said
    assert not re.search(r"^(adopted|granted) .*DOC-5", said, re.M), "it printed its number"
    left = world.git(fresh, "status", "--porcelain", "--untracked-files=all")
    assert left == (f"?? {LOOSE}" if act == "adoption" else ""), left


def test_after_the_repair_the_validation_gives_its_draft_another_number(world):
    # refs: AC-621
    remote, a, fresh, ran = landed_between(world, "validation")
    assert ran.result.code == 1, ran.result.out + ran.result.err
    world.git(fresh, "fetch", "-q", "origin")
    world.git(a, "fetch", "-q", "origin")
    ok(world.tessr(a, "system", "fetch"), "fetch")
    ok(world.tessr(a, "relink", "DOC-5", BY_HAND, "--now"), "the number goes to the file that landed")
    planned = ok(world.tessr(fresh, "draft", "stop", "--plan"), "the plan, again")
    digest = re.search(r"^digest:? ([0-9a-f]{16})$", planned.out, re.M)[1]
    ok(world.tessr(fresh, "draft", "stop", "--digest", digest), "the validation, again")
    assert [path.name for path in (fresh / "docs/adr").glob("*drafted.md")] == ["006-drafted.md"]


def test_an_adoption_of_the_very_file_that_lands_meanwhile_exits_0(world):
    # refs: AC-621
    remote, a = intact(world)
    fresh = world.clone(remote, "fresh")
    late = by_hand(world, a)
    write_lf(fresh / BY_HAND, "# By hand\n")
    ran = raced(world, fresh, remote, "adopt", BY_HAND, at="push", steps=[["update-ref", "refs/heads/main", late]])
    assert ran.acted and ran.result.code == 0, ran.result.out + ran.result.err


@pytest.mark.parametrize("landed_before, debt", [(False, False), (True, False), (True, True)],
                         ids=["adopted-on-a-branch", "adopted-file-landed", "adopted-file-landed-and-listed-in-debt"])
def test_the_number_goes_back_to_the_file_that_landed(world, landed_before, debt):
    # refs: AC-621
    """`loose.md` is adopted as DOC-5 while `005-by-hand.md` lands; every command here is the one that is printed. Listed
    in `citations.debt`, it holds a broken link too, or its entry would be `E-DEBT-STALE` once the file is adopted (AC-392)."""
    text_of = "# Loose\n" + ("\nSee [a page](missing.md).\n" if debt else "")
    listed = f'\n[citations]\ndebt = ["{LOOSE}"]\n' if debt else ""
    remote, a = intact(world, REGISTRIES + listed)
    if landed_before:
        land(world, a, "loose", {LOOSE: text_of})
    fresh = world.clone(remote, "fresh")
    if not landed_before:
        write_lf(fresh / LOOSE, text_of)
    late = by_hand(world, a)
    ran = raced(world, fresh, remote, "adopt", LOOSE, at="push", steps=[["update-ref", "refs/heads/main", late]])
    said = ran.result.out + ran.result.err
    assert ran.result.code == 1 and "error[E-ALLOC-LANDED]" in said, said
    assert said.rstrip().endswith(f"if it is a record written by hand, give it its number: {BEHIND}{GIVEN_BACK}"), said
    world.git(fresh, "merge", "-q", "--ff-only", "origin/main")
    checked = world.tessr(fresh, "check")
    text = checked.out + checked.err
    line = GIVEN_BACK if not landed_before else (
        f"if DOC-5 is this file: {GIVEN_BACK}; if DOC-5 is {LOOSE}: take DOC-5 out of this file's name and first line, "
        "then adopt it: tessr adopt <its path> --plan")
    assert checked.code == 1 and f"E-ENTRY-UNREGISTERED: {BY_HAND}" in text.replace("error[", "").replace("]:", ":"), text
    assert f"  next: {line}\n" in text, text
    ok(world.tessr(fresh, *GIVEN_BACK.split()[1:]), "the relink, as printed")
    assert BY_HAND in ok(world.tessr(fresh, "resolve", "DOC-5"), "DOC-5").out
    loose = LOOSE
    if landed_before:  # a name that DOC-5 has had is given to no other document
        loose = "docs/adr/loose-again.md"
        refused = world.tessr(fresh, "adopt", LOOSE)
        assert refused.code == 1 and "error[E-ADOPT-KNOWN]" in refused.err, refused.out + refused.err
        assert refused.err.rstrip().endswith(
            f"if it is a record of adr: rename it to <a new name>; if it is not: {exclusion('adr', 'loose.md')}"), refused.err
        world.git(fresh, "mv", LOOSE, loose)
        write_lf(fresh / CONFIG, (fresh / CONFIG).read_text("utf-8").replace(LOOSE, loose))
        world.git(fresh, "commit", "-q", "-a", "--no-verify", "-m", "loose.md renamed")
        world.git(fresh, "push", "-q", "origin", "HEAD:main")
    ok(world.tessr(fresh, "adopt", loose), "loose.md is a new document again")
    assert loose in ok(world.tessr(fresh, "resolve", "DOC-6"), "DOC-6").out
    if landed_before:
        for repo in (fresh, a):
            ok(world.tessr(repo, "system", "fetch"), "fetch")
            world.git(repo, "merge", "-q", "--ff-only", "origin/main")
            ok(world.tessr(repo, "check", "--tree", "default"), "check --tree default")
        head = world.git(remote, "rev-parse", ADR)
        ok(world.tessr(fresh, "sync"), "sync")
        assert world.git(remote, "rev-parse", ADR) == head, "sync recorded something"


def test_a_number_someone_wrote_in_a_later_file_stays_on_the_file_that_had_it(world):
    # refs: AC-621
    """`loose.md` was DOC-5 and landed; `005-by-hand.md` lands after it. The second action of the choice, done."""
    remote, a = intact(world)
    write_lf(a / LOOSE, "# Loose\n")
    ok(world.tessr(a, "adopt", LOOSE), "loose.md is DOC-5")
    land(world, a, "DOC-5 lands")
    land(world, a, "a number written by hand", {BY_HAND: "# By hand\n"})
    line = (f"if DOC-5 is this file: {GIVEN_BACK}; if DOC-5 is {LOOSE}: take DOC-5 out of this file's name and first line, "
            "then adopt it: tessr adopt <its path> --plan")
    for tree in ("worktree", "default"):
        checked = world.tessr(a, "check", "--tree", tree)
        assert checked.code == 1 and f"  next: {line}\n" in checked.out + checked.err, checked.out + checked.err
    renamed = "docs/adr/by-hand.md"
    world.git(a, "mv", BY_HAND, renamed)
    ok(world.tessr(a, "adopt", renamed, "--plan"), "the second action, as printed")
    ok(world.tessr(a, "adopt", renamed), "the adoption")
    for number, path in (("DOC-5", LOOSE), ("DOC-6", renamed)):
        assert path in ok(world.tessr(a, "resolve", number), number).out
    ok(world.tessr(a, "check"), "check")


@pytest.mark.parametrize("act", ["adoption", "a refused mint"])
def test_a_clone_that_did_not_give_the_number_gets_the_choice_of_a_pending_entry(world, act):
    # refs: AC-621, AC-30
    if act == "adoption":
        remote, _, _, ran = landed_between(world, act)
        named = ', "Loose"'
    else:
        remote, a = intact(world)
        late = by_hand(world, a)
        ran = raced(world, world.clone(remote, "fresh"), remote, "mint", "adr", "Unseen title", at="push",
                    steps=[["update-ref", "refs/heads/main", late]])
        named = ', "Unseen title"'
    assert ran.acted and ran.result.code == 1, ran.result.out + ran.result.err
    other = world.clone(remote, "other")
    ok(world.tessr(other, "system", "fetch"), "fetch")
    checked = world.tessr(other, "check")
    text, first = checked.out + checked.err, f"tessr relink DOC-5 {BY_HAND}"
    line = (f"if it is DOC-5{named}: {first}; if it is a new document: take DOC-5 out of its name and its first line, "
            "adopt it with this, then change each citation of DOC-5 that means it: tessr adopt <its path> --plan")
    assert checked.code == 1 and "E-ENTRY-UNREGISTERED" in text and f"  next: {line}\n" in text, text
    assert "--now" not in text, text
    ok(world.tessr(other, *first.split()[1:]), "the first action, as printed")
    ok(world.tessr(other, "check"), "check")


def test_after_the_reset_that_joins_both_histories_the_validation_gives_its_draft_a_new_number(world):
    # refs: AC-621
    """The Ledger was rewound to counter 4, below the DOC-5 `a` gave; `a` lands it between a validation's fetch and its
    push, then resets the Ledger, which joins the two histories. DOC-5, given in both to two documents, is released
    (RUL-53): neither holds it."""
    remote, a = intact(world)
    kept = world.git(remote, "rev-parse", ADR)
    assert mint(world, a, "Five") == ["DOC-5"]
    late = world.commit_all(a, "DOC-5")
    world.git(a, "push", "-q", "origin", "HEAD:refs/heads/late")
    world.git(remote, "update-ref", ADR, kept)
    fresh = world.clone(remote, "fresh")
    world.git(fresh, "switch", "-qc", "work")
    ok(world.tessr(fresh, "draft", "start"), "draft start")
    ok(world.tessr(fresh, "mint", "adr", "Drafted"), "a draft")
    world.commit_all(fresh, "a draft")

    def validation() -> tuple[str, ...]:
        planned = ok(world.tessr(fresh, "draft", "stop", "--plan"), "the plan")
        return ("draft", "stop", "--digest", re.search(r"^digest:? ([0-9a-f]{16})$", planned.out, re.M)[1])

    ran = raced(world, fresh, remote, *validation(), at="push", steps=[["update-ref", "refs/heads/main", late]])
    assert ran.acted and ran.result.code == 1 and "error[E-ALLOC-LANDED]" in ran.result.err, ran.result.out + ran.result.err
    assert world.tessr(a, "mint", "adr", "x").code == 1, "the premise: `a` saw a head the remote lost"
    plan = ok(world.tessr(a, "ledger", "reset", "adr", "--plan", "--json"), "the reset's plan").json()
    ok(world.tessr(a, "ledger", "reset", "adr", "--confirm", "adr", "--digest", plan["digest"]), "the reset")
    ok(world.tessr(fresh, *validation()), "the validation, again")
    given = [path.name for path in (fresh / "docs/adr").glob("*drafted.md")]
    assert len(given) == 1 and re.fullmatch(r"\d{3}-drafted\.md", given[0]) and int(given[0][:3]) > 5, given
    released = world.tessr(a, "resolve", "DOC-5")
    assert released.code == 1 and "error[E-RESOLVE-RELEASED]" in released.err, released.out + released.err


def test_after_a_refused_mint_the_relink_and_a_mint_give_the_next_number(world):
    # refs: AC-621
    remote, a = intact(world)
    fresh = world.clone(remote, "fresh")
    late = by_hand(world, a)
    ran = raced(world, fresh, remote, "mint", "adr", "x", at="push", steps=[["update-ref", "refs/heads/main", late]])
    assert ran.result.err.rstrip().endswith(f"{BEHIND}{GIVEN_BACK}"), ran.result.err
    world.git(fresh, "merge", "-q", "--ff-only", "origin/main")
    ok(world.tessr(fresh, *GIVEN_BACK.split()[1:]), "the relink, as printed")
    assert mint(world, fresh, "x") == ["DOC-6"]


@pytest.mark.parametrize("tree", ["not-stated", "stated-in-both", "drafting"])
def test_the_number_goes_back_to_no_file_the_default_branch_does_not_show(world, tree):
    # refs: AC-621
    remote, a = intact(world)
    write_lf(a / LOOSE, "# DOC-5 — Loose\n" if tree == "stated-in-both" else "# Loose\n")
    ok(world.tessr(a, "adopt", LOOSE), "loose.md is DOC-5")
    target = "docs/adr/other.md" if tree == "not-stated" else BY_HAND
    land(world, a, "both land", {target: "# Another\n"})
    if tree == "drafting":
        world.git(a, "switch", "-qc", "work")
        ok(world.tessr(a, "draft", "start"), "draft start")
    before = state(world, a, remote)
    said = world.tessr(a, "relink", "DOC-5", target, "--now")
    code = "E-DRAFT-SHARED" if tree == "drafting" else "E-RELINK-STATE"
    assert said.code == 1 and f"error[{code}]" in said.err, said.out + said.err
    assert tree != "drafting" or "  next: tessr draft stop --plan\n" in said.err, said.err
    assert state(world, a, remote) == before


def test_a_mint_that_pushes_first_exits_0_where_nothing_was_lost(world):
    # refs: AC-621
    """Another clone mints and lands DOC-6 between the run's push and its read-back."""
    remote, a = intact(world)
    twin = world.clone(remote, "twin")
    ran = raced(world, a, remote, "mint", "adr", "x", "--json", at="push", when="after",
                steps=[["-c", "alias.act=!" + lands_after(world, remote, twin), "act"]])
    assert ran.acted and ran.result.code == 0 and ran.result.json()["id"] == "DOC-5", ran.result.out + ran.result.err
    assert "landed" in world.git(remote, "log", "-1", "--format=%s", "main"), "the premise: DOC-6 landed meanwhile"


def lands_after(world, remote: Path, twin: Path) -> str:
    """A shell line that mints and lands a number from the clone `twin`."""
    script = world.root / "lands-after.sh"
    write_lf(script, f"""set -e
unset GIT_DIR GIT_PREFIX GIT_WORK_TREE
PATH='{shell_path(world.env["PATH"])}'
cd '{twin.as_posix()}'
tessr mint adr Later
git add -A
git commit -q -m landed
git push -q origin HEAD:main
""")
    return f"sh '{script.as_posix()}'"


def shallow(world, remote: Path) -> Path:
    path = world.root / "shallow"
    world.git(world.root, "clone", "-q", "--depth", "1", remote.as_uri(), str(path))
    world.clones.append(path)
    assert world.git(path, "rev-parse", "--is-shallow-repository") == "true"
    return path


def test_a_shallow_clone_is_refused_at_the_oldest_commit_it_holds(world):
    # refs: AC-621
    case = rewound(world)
    boundary = land(world, case.a, "a later commit", {"README.md": "Later.\n"})
    said = world.tessr(shallow(world, case.remote), "mint", "adr", "x")
    assert refused(said, refusal(boundary)) is None, refused(said, refusal(boundary))


def test_local_mode_reads_the_local_default_branch(world):
    # refs: AC-621
    repo = world.repo("local")
    world.write_config(repo, REGISTRIES, remote="")
    world.commit_all(repo, "configuration")
    ok(world.tessr(repo, "setup", "converge"), "converge")
    assert mint(world, repo, "One")[-1] == "DOC-1"
    world.commit_all(repo, "DOC-1")
    write_lf(repo / "docs/adr/007-by-hand.md", "# By hand\n")
    world.git(repo, "switch", "-qc", "work")
    world.commit_all(repo, "on a branch")
    assert mint(world, repo, "Two") == ["DOC-2"], "a branch that is not the default one refuses nobody"
    world.commit_all(repo, "DOC-2")
    world.git(repo, "switch", "-q", "main")
    world.git(repo, "merge", "-q", "--ff-only", "work")
    landed = world.git(repo, "log", "--format=%H", "-1", "--", "docs/adr/007-by-hand.md")
    text = refusal(landed, counter=2, branch="main")
    said = world.tessr(repo, "mint", "adr", "x")
    assert refused(said, text) is None, refused(said, text)
    write_lf(repo / "docs/adr/loose.md", "# A document\n")
    before = world.git(repo, "for-each-ref")
    for option in ((), ("--plan",)):
        said = world.tessr(repo, "adopt", "docs/adr/loose.md", *option)
        assert refused(said, text) is None, (option, refused(said, text))
    assert world.git(repo, "for-each-ref") == before


def test_explain_names_each_way_out(world):
    # refs: AC-621
    explained = " ".join(ok(world.tessr(world.repo("any"), "explain", "E-ALLOC-LANDED"), "explain").out.split())
    missing = [named for named in ("tessr system fetch", "E-ALLOC-REGRESSION", "tessr adopt", "tessr draft start",
                                   "registries.<key>.storage.exclude", "registries.<key>.reused") if named not in explained]
    assert missing == [], explained
