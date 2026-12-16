"""The moves file across branches, and confirmations in it (ADR-5.2, ADR-6.2): AC-278's union and
conflict, and AC-57's `confirm` line.

The fixture is a local-mode repository whose `main` holds `NOTE-1` (`## Old {#old}`, cited from `docs/plan.md`) and
`NOTE-2` (`## Gamma {#gamma}`, cited from `docs/other.md`), then one commit that retitles and rewrites both sections,
so both citations are refused `E-CITE-IDENTITY`. `NOTE` is a prefix this repository does not declare."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from support.identity import SPEC_DOC, commit, fixture
from support.world import local_repo_with, write_lf
from tessr.registries import moves as movesfile

REGISTRIES = """\
schema = 14

[project]
name = "acme"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
FILES = {
    "docs/notes/NOTE-1.md": "# NOTE-1 — First\n\n## Old {#old}\n\nThe old body.\n",
    "docs/notes/NOTE-2.md": "# NOTE-2 — Second\n\n## Gamma {#gamma}\n\nGamma body.\n",
    "docs/plan.md": "# Plan\n\nSee NOTE-1.old for the rule.\n",
    "docs/other.md": "# Other\n\nSee NOTE-2.gamma too.\n",
}
STEP = {
    "docs/notes/NOTE-1.md": "# NOTE-1 — First\n\n## New {#old}\n\nA rewritten body.\n",
    "docs/notes/NOTE-2.md": "# NOTE-2 — Second\n\n## Delta {#gamma}\n\nDelta body, rewritten.\n",
}
MOVES = ".tessera/moves"
ATTRIBUTES = ".tessera/.gitattributes"
PLAN_AT, OTHER_AT = "docs/plan.md:3:5", "docs/other.md:3:5"
OLD_BODY = "4f4e639905fd8c6b2a0f5dd4cd0d78f0aaf407dc"
"""The body hash of `## Old` before the step (ADR-6.2, UGD-8.3), the `<body>` field a line about it writes."""
LEDGER = "refs/tessera/alloc/notes"


def stepped(world, name: str = "repo") -> Path:
    repo = local_repo_with(world, FILES, REGISTRIES, name=name)
    for rel, text in STEP.items():
        write_lf(repo / rel, text)
    world.commit_all(repo, "retitle and rewrite NOTE-1.old and NOTE-2.gamma")
    assert found(world, repo) == [("E-CITE-IDENTITY", OTHER_AT), ("E-CITE-IDENTITY", PLAN_AT)]
    return repo


def found(world, repo: Path, tree: str = "worktree") -> list[tuple[str, str]]:
    result = world.tessr(repo, "check", "--tree", tree, "--json")
    return sorted((error["code"], error["location"]) for error in result.json()["errors"])


def errors(world, repo: Path, tree: str = "worktree") -> list[dict]:
    return world.tessr(repo, "check", "--tree", tree, "--json").json()["errors"]


def act(world, repo: Path, *argv: str) -> None:
    result = world.tessr(repo, *argv)
    assert result.code == 0, f"{argv}: {result.out}{result.err}"


def branch(world, repo: Path, name: str, *argv: str) -> None:
    """A branch `name` from `main` holding one commit: what `tessr <argv>` wrote."""
    world.git(repo, "checkout", "-q", "-b", name, "main")
    act(world, repo, *argv)
    world.commit_all(repo, name)


def lines_of(repo: Path) -> list[str]:
    return (repo / MOVES).read_text("utf-8").splitlines()


def refs(world, repo: Path) -> str:
    return world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/")


# -- the union -----------------------------------------------------------------------------------------------------

def test_ac278_the_command_that_creates_the_moves_file_writes_the_union_and_two_branches_merge_by_it(world):
    repo = stepped(world)
    branch(world, repo, "a", "fix", "renumber", "NOTE-1.old=NOTE-1")
    assert (repo / ATTRIBUTES).read_bytes() == b"moves merge=union\n"
    assert world.git(repo, "check-attr", "merge", MOVES) == f"{MOVES}: merge: union"
    branch(world, repo, "b", "fix", "renumber", "NOTE-2.gamma=NOTE-2")
    world.git(repo, "checkout", "-q", "a")
    world.git(repo, "merge", "-q", "--no-ff", "-m", "merge b", "b")
    assert sorted(lines_of(repo)) == sorted([f"section\tNOTE-1.old\tOld\tNOTE-1\t\t{OLD_BODY}",
                                             next(line for line in lines_of(repo) if "NOTE-2.gamma" in line)])
    assert len(lines_of(repo)) == 2 and found(world, repo, "HEAD") == [], "both lines merged, no marker, no finding"


@pytest.mark.parametrize("verb", [("fix", "confirm", "NOTE-1.old"), ("fix", "renumber", "NOTE-1.old=NOTE-1")],
                         ids=["confirm", "renumber"])
def test_ac278_an_existing_gitattributes_is_never_rewritten_and_an_append_writes_none(world, verb):
    repo = stepped(world)
    write_lf(repo / ATTRIBUTES, "moves -merge\n")
    write_lf(repo / ".gitattributes", "*.md text eol=lf\n")
    act(world, repo, *verb)
    assert (repo / MOVES).exists(), "the verb created the moves file"
    assert ((repo / ATTRIBUTES).read_bytes(), (repo / ".gitattributes").read_bytes()) == (
        b"moves -merge\n", b"*.md text eol=lf\n"), "an existing attributes file is never rewritten"
    (repo / ATTRIBUTES).unlink()
    act(world, repo, "fix", "renumber", "NOTE-2.gamma=NOTE-2")
    assert len(lines_of(repo)) == 2 and not (repo / ATTRIBUTES).exists(), "an append to an existing file writes none"


def test_ac278_where_git_info_attributes_overrides_the_union_git_leaves_markers_each_a_moves_line_finding(world):
    """`.git/info/attributes` wins over `.tessera/.gitattributes` (git's precedence): the file Tessera wrote
    stays, and the merge leaves git's conflict markers in the moves file."""
    repo = stepped(world)
    branch(world, repo, "a", "fix", "renumber", "NOTE-1.old=NOTE-1")
    branch(world, repo, "b", "fix", "renumber", "NOTE-2.gamma=NOTE-2")
    info = repo / world.git(repo, "rev-parse", "--git-path", "info/attributes")
    info.parent.mkdir(parents=True, exist_ok=True)
    write_lf(info, f"{MOVES} merge=text\n")
    assert world.git(repo, "check-attr", "merge", MOVES) == f"{MOVES}: merge: text"
    world.git(repo, "checkout", "-q", "a")
    world.git(repo, "merge", "-q", "--no-ff", "-m", "merge b", "b", check=False)
    assert (repo / ATTRIBUTES).read_bytes() == b"moves merge=union\n", "the union Tessera wrote is still there"
    markers = [number for number, line in enumerate(lines_of(repo), start=1)
               if line.startswith(("<<<<<<<", "=======", ">>>>>>>"))]
    assert len(markers) == 3, lines_of(repo)
    assert [at for code, at in found(world, repo) if code == "E-MOVES-LINE"] == [f"{MOVES}:{n}:1" for n in markers]


# -- E-MOVES-CONFLICT, within a kind and across kinds --------------------------------------------------------------

@pytest.mark.parametrize("second", [("fix", "renumber", "NOTE-1.old=-"), ("fix", "confirm", "NOTE-1.old")],
                         ids=["section-and-section", "section-and-confirm"])
def test_ac278_two_branches_deciding_one_break_two_ways_merge_and_are_refused_at_both_lines(world, second):
    repo = stepped(world)
    branch(world, repo, "a", "fix", "renumber", "NOTE-1.old=NOTE-1")
    branch(world, repo, "b", *second)
    world.git(repo, "checkout", "-q", "a")
    world.git(repo, "merge", "-q", "--no-ff", "-m", "merge b", "b")
    assert len(lines_of(repo)) == 2 and all(line.split("\t")[1:3] == ["NOTE-1.old", "Old"] for line in lines_of(repo))
    conflicts = [error for error in errors(world, repo, "HEAD") if error["code"] == "E-MOVES-CONFLICT"]
    assert [error["location"] for error in conflicts] == [f"{MOVES}:1:1", f"{MOVES}:2:1"], conflicts
    assert "line 2" in conflicts[0]["found"] and "line 1" in conflicts[1]["found"], "each names the other's line"


# -- AC-57: confirm writes a confirm line ---------------------------------------------------------------------------

def test_ac57_confirm_plans_then_appends_exactly_one_line_and_moves_no_ledger(world):
    repo = stepped(world)
    line = f"confirm\tNOTE-1.old\tOld\tNew\t{OLD_BODY}"
    before = refs(world, repo)
    plan = world.tessr(repo, "fix", "confirm", "NOTE-1.old", "--plan")
    assert plan.code == 0, plan.out + plan.err
    assert not (repo / MOVES).exists(), "the plan writes nothing"
    data = world.tessr(repo, "fix", "confirm", "NOTE-1.old", "--plan", "--json").json()
    assert {"plan", "addresses", "lines", "configuration"} <= set(data), data
    assert (data["plan"], data["addresses"], data["lines"]) == (
        True, [{"address": "NOTE-1.old", "registry": "notes"}], [line])
    applied = world.tessr(repo, "fix", "confirm", "NOTE-1.old", "--json")
    assert applied.code == 0, applied.out + applied.err
    assert (applied.json()["plan"], applied.json()["lines"]) == (False, [line]), applied.out
    assert lines_of(repo) == [line] and refs(world, repo) == before, "one line, and no Ledger ref moves"
    assert found(world, repo) == [("E-CITE-IDENTITY", OTHER_AT)], "the confirmed break is covered"


def test_ac57_confirm_works_with_the_remote_unreachable_and_writes_what_it_writes_online(world):
    remote = world.seeded_remote(REGISTRIES, FILES)
    repo = world.clone(remote, "repo")
    act(world, repo, "setup", "converge")
    for rel, text in STEP.items():
        write_lf(repo / rel, text)
    world.commit_all(repo, "the step")
    world.git(repo, "push", "-q", "origin", "main")
    on_remote, in_clone = world.remote_refs(remote), refs(world, repo)
    world.git(repo, "remote", "set-url", "origin", str(world.root / "unreachable.git"))
    act(world, repo, "fix", "confirm", "NOTE-1.old")
    assert lines_of(repo) == [f"confirm\tNOTE-1.old\tOld\tNew\t{OLD_BODY}"]
    assert (world.remote_refs(remote), refs(world, repo)) == (on_remote, in_clone), "confirm wrote a Ledger"


def test_ac57_a_committed_confirm_line_covers_the_break_and_a_revert_takes_it_back(world):
    repo = stepped(world)
    act(world, repo, "fix", "confirm", "NOTE-1.old")
    world.commit_all(repo, "confirm NOTE-1.old")
    assert found(world, repo, "HEAD") == [("E-CITE-IDENTITY", OTHER_AT)]
    world.git(repo, "revert", "--no-edit", "HEAD")
    assert found(world, repo, "HEAD") == [("E-CITE-IDENTITY", OTHER_AT), ("E-CITE-IDENTITY", PLAN_AT)]


def test_ac57_confirm_refuses_a_line_that_would_conflict_before_it_writes(world):
    """A `section` line keyed as the break is, its target found nowhere, covers nothing: the citation is still
    refused `E-CITE-IDENTITY`, and the `confirm` line would share its Address, title and body with another target."""
    repo = stepped(world)
    held = f"section\tNOTE-1.old\tOld\tNOTE-1.gone\tGone\t{OLD_BODY}\n"
    write_lf(repo / MOVES, held)
    for flags in (("--plan",), ()):
        refused = world.tessr(repo, "fix", "confirm", "NOTE-1.old", *flags, "--json")
        assert (refused.code, refused.error()["code"], refused.error()["location"]) == (
            1, "E-MOVES-CONFLICT", f"{MOVES}:1:1"), refused.out
        assert ((repo / MOVES).read_text("utf-8"), (repo / ATTRIBUTES).exists()) == (held, False), \
            "the refusal comes before any write"


# -- the body field -------------------------------------------------------------------------------------------------

def test_ac278_a_five_field_line_covers_its_address_and_title_whatever_the_body(world):
    repo = stepped(world)
    write_lf(repo / MOVES, "section\tNOTE-1.old\tOld\tNOTE-1\t\n")
    assert found(world, repo) == [("E-CITE-IDENTITY", OTHER_AT), ("E-CITE-STALE", PLAN_AT)]


@pytest.mark.parametrize("line", ["section\tNOTE-1.old\tOld\tNOTE-1\t\t\n", "confirm\tNOTE-1.old\tOld\tNew\t\n"],
                         ids=["section", "confirm"])
def test_ac278_an_empty_body_field_is_a_moves_line_finding(world, line):
    repo = stepped(world)
    write_lf(repo / MOVES, line)
    assert found(world, repo) == [("E-CITE-IDENTITY", OTHER_AT), ("E-CITE-IDENTITY", PLAN_AT),
                                  ("E-MOVES-LINE", f"{MOVES}:1:1")]


# -- renumber's pre-write check counts the lines the pair writes ----------------------------------------------------

REUSED = ("# NOTE-1 — First\n\n## New {#gone}\n\nA rewritten body.\n\n## Old {#old}\n\n"
          "A second section reusing the address and title.\n\n## Later {#later}\n\nLater.\n")


def test_ac278_an_address_and_title_reused_with_another_body_is_another_key_and_its_pair_writes_its_own_line(world):
    """`docs/plan.md` keeps its citation of the first `Old` as written, as a branch merged after the move would bring
    it: the line covers it (`E-CITE-STALE`, naming `NOTE-1`), and that covered break is not the second pair's to
    answer."""
    repo = stepped(world)
    act(world, repo, "fix", "renumber", "NOTE-1.old=NOTE-1")
    write_lf(repo / "docs/plan.md", FILES["docs/plan.md"])
    world.commit_all(repo, "the first Old moved to NOTE-1, its citation still as written")
    write_lf(repo / "docs/notes/NOTE-1.md", REUSED)
    write_lf(repo / "docs/new.md", "# New\n\nSee NOTE-1.old, the second one.\n")
    world.commit_all(repo, "NOTE-1.old reused, titled Old, with another body, and cited")
    write_lf(repo / "docs/notes/NOTE-1.md", REUSED.replace(
        "## Old {#old}\n\nA second section reusing the address and title.", "## Other {#old}\n\nSomething else again."))
    world.commit_all(repo, "the second Old changes title and body")
    act(world, repo, "fix", "renumber", "NOTE-1.old=NOTE-1.later")
    first, second = lines_of(repo)
    assert first == f"section\tNOTE-1.old\tOld\tNOTE-1\t\t{OLD_BODY}", first
    assert second.split("\t")[:5] == ["section", "NOTE-1.old", "Old", "NOTE-1.later", "Later"], second
    assert second.split("\t")[5] not in ("", OLD_BODY), "the second line carries the second section's body"
    assert found(world, repo) == [("E-CITE-IDENTITY", OTHER_AT), ("E-CITE-STALE", PLAN_AT)], \
        "no E-MOVES-CONFLICT, and the first section's citation still followed to NOTE-1"
    assert ((repo / "docs/plan.md").read_text("utf-8"), (repo / "docs/new.md").read_text("utf-8")) == (
        FILES["docs/plan.md"], "# New\n\nSee NOTE-1.later, the second one.\n")


def test_ac278_a_pair_whose_every_break_a_line_covers_is_refused_by_that_line_naming_the_verb(world):
    repo = stepped(world)
    held = f"section\tNOTE-1.old\tOld\tNOTE-1\t\t{OLD_BODY}\n"
    write_lf(repo / MOVES, held)
    before = {rel: (repo / rel).read_bytes() for rel in (MOVES, "docs/plan.md")}
    refused = world.tessr(repo, "fix", "renumber", "NOTE-1.old=-", "--json")
    assert (refused.code, refused.error()["code"], refused.error()["location"]) == (
        1, "E-MOVES-CONFLICT", f"{MOVES}:1:1"), refused.out
    assert {rel: (repo / rel).read_bytes() for rel in before} == before, "the refusal comes before any write"


# -- the ruled texts ------------------------------------------------------------------------------------------------

def test_ac57_ac278_confirm_and_renumber_texts_as_the_criteria_write_them(world):
    """Every text compared, every difference reported at once: confirm's plan and applied lines (AC-57), and the
    conflict refusal of each verb naming it and what it says, as its rendered refusal prints it."""
    differ: list[str] = []

    def same(what: str, found, wanted) -> None:
        if found != wanted:
            differ.append(f"{what}:\n  found  {found!r}\n  wanted {wanted!r}")

    repo = stepped(world)
    line = f"confirm\tNOTE-1.old\tOld\tNew\t{OLD_BODY}"
    plan = world.tessr(repo, "fix", "confirm", "NOTE-1.old", "--plan")
    same("confirm --plan's line", [text for text in plan.out.splitlines() if text.startswith("would append")],
         [f"would append to .tessera/moves: {line}"])
    applied = world.tessr(repo, "fix", "confirm", "NOTE-1.old")
    same("confirm's applied lines", applied.out.splitlines()[:2],
         [f"appended to .tessera/moves: {line}", "wrote .tessera/moves (not committed)"])

    held = stepped(world, "held")
    write_lf(held / MOVES, f"section\tNOTE-1.old\tOld\tNOTE-1.gone\tGone\t{OLD_BODY}\n")
    refused = world.tessr(held, "fix", "confirm", "NOTE-1.old")
    same("confirm's conflict names its verb", 'as this confirm says NOTE-1.old titled "New"' in refused.err, True)
    write_lf(held / MOVES, f"section\tNOTE-1.old\tOld\tNOTE-1\t\t{OLD_BODY}\n")
    refused = world.tessr(held, "fix", "renumber", "NOTE-1.old=-")
    same("renumber's conflict names its verb", "as this renumber says -" in refused.err, True)
    assert not differ, "\n".join(differ)


# -- a line naming a draft, read through the Ledger's map (ADR-6.2) --------------------------------------------------

def test_adr62_a_line_read_through_the_map_keeps_every_field_after_its_addresses():
    """`Moves.through` reads a granted draft's Provisional id with its final id in a `section` line's two Addresses and
    keeps every other field: a six-field line keeps its body, so it still covers only that body; a five-field line,
    written before `<body>` existed, stays five fields and covers any body; a line of another kind is untouched."""
    draft, final = "NOTE-draft-a1b2c3-1", "NOTE-7"
    text = (f"section\tNOTE-1.old\tOld\t{draft}.1\tOld\t{OLD_BODY}\n"
            f"section\tNOTE-1.gamma\tGamma\t{draft}.2\tGamma\n"
            f"draft\t{draft}\n"
            f"confirm\tNOTE-2.gamma\tGamma\tDelta\t{OLD_BODY}\n")
    read = movesfile.parse(text.encode("utf-8")).through(lambda: {draft: final})
    assert [line.fields for line in read.lines] == [
        ("NOTE-1.old", "Old", f"{final}.1", "Old", OLD_BODY), ("NOTE-1.gamma", "Gamma", f"{final}.2", "Gamma"),
        (draft,), ("NOTE-2.gamma", "Gamma", "Delta", OLD_BODY)], read.lines
    six, five = read.sections
    assert (six.source_body, five.source_body) == (OLD_BODY, None), read.sections
    assert (six.covers("NOTE-1.old", "Old", OLD_BODY), six.covers("NOTE-1.old", "Old", "0" * 40)) == (True, False), \
        "read through the map, the six-field line still covers only its body"


def test_ac57_the_validation_of_a_draft_writes_the_line_its_landing_needs(world):
    """A drafting branch renames SPEC-1.4.1 in place, then edits its body to cite a Provisional id it minted: the
    validation of the draft grants the id, rewrites it in that body and appends the one `confirm` line whose `<body>`
    is the section's on `main`; the merge commit of the validated branch on `main` then passes, with no `fix confirm`
    run anywhere (ADR-6.2, a branch writes the lines its landing needs)."""
    repo = fixture(world)
    world.git(repo, "checkout", "-q", "-b", "drafting")
    assert world.tessr(repo, "draft", "start").code == 0
    world.commit_all(repo, "draft every act")
    renamed = SPEC_DOC.replace("### 4.1 Registry form", "### 4.1 Register form")
    commit(world, repo, {"docs/spec/SPEC-1.md": renamed}, "rename 4.1 in place")
    minted = world.tessr(repo, "mint", "dec", "A choice")
    draft = re.search(r"DEC-draft-[0-9a-f]+-1", minted.out)
    assert minted.code == 0 and draft is not None, minted.out + minted.err
    commit(world, repo, {"docs/spec/SPEC-1.md": renamed.replace("It has two lines.",
                                                                f"It has two lines, as {draft.group(0)} says.")},
           "edit 4.1, citing the draft")
    planned = world.tessr(repo, "draft", "stop", "--plan")
    digest = re.search(r"tessr draft stop --digest ([0-9a-f]+)", planned.out)
    assert planned.code == 0 and digest is not None, planned.out + planned.err
    validated = world.tessr(repo, "draft", "stop", "--digest", digest.group(1))
    assert validated.code == 0, validated.out + validated.err
    assert "It has two lines, as DEC-4 says." in (repo / "docs/spec/SPEC-1.md").read_text("utf-8")
    lines = [line for line in (repo / movesfile.MOVES_FILE).read_text("utf-8").splitlines() if line]
    assert len(lines) == 1 and lines[0].startswith("confirm\tSPEC-1.4.1\tRegistry form\tRegister form\t"), lines
    world.commit_all(repo, "validate the draft")
    world.git(repo, "checkout", "-q", "main")
    world.git(repo, "merge", "-q", "--no-ff", "-m", "merge drafting", "drafting")
    landed = world.tessr(repo, "check", "--tree", "HEAD")
    assert landed.code == 0, landed.err
