"""AC-314 and AC-315: in the working tree, `tessr check` and every reader of the Citation table judge the untracked
candidates of the declared Registries (ADR-26.2.17), the verdict line counts them, and the staged tree judges none.

The fixture's Registry is `dec`, prefix `DEC`, storage `docs/dec`, where the criteria write `adr`, `ADR` and
`docs/adr`: this repository declares `ADR`, and its own check would read the fixture's text as its citations.

Each test drives the CLI (and, for the language server, `tessr system lsp`) over a clone of a bare remote, as a user
does: `tessr mint` writes the untracked file, never `git add`. Every expected line is written out literally from the
criteria, never computed by the rule they test."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from support.check import located, shim
from support.lsp import Session
from support.world import padded_storage, run_bounded, strict_policy, write_lf

REGISTRIES = """\
schema = 15

[project]
name = "untracked"

[citations]
exclude = ["docs/dec/private/**"]
history = ["docs/dec/journal.md"]

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
exclude = ["old/**"]

[global]
key = "lexicon"
prefix = "TERM"
files = ["docs/lexicon.md"]

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""
TASKS = """
[registries.tasks]
prefix = "TASK"
title = "Tasks"
counter_start = 1

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2
"""
DEC_1 = "# DEC-1 — Use git\n\n## Decision\n\nWe use git.\n"
LEXICON = "# Names\n\n| Name | Aliases | Meaning |\n|---|---|---|\n"
NEW = "docs/dec/DEC-2.md"
TYPO = "\nSee DEC-11 and DEC-1.decsion.\n"
FINDINGS = [("E-CITE-UNKNOWN", f"{NEW}:3:5"), ("E-CITE-SECTION", f"{NEW}:3:16")]
"""The two findings of the first bullet of AC-314, located in the untracked file."""


def first_line(text: str) -> str:
    return text.split("\n", 1)[0]


def untracked_clone(world, registries: str = REGISTRIES, name: str = "author",
                    first: str = "docs/dec/DEC-1.md") -> tuple[Path, Path]:
    """The bare remote and a clone of it: the configuration and `DEC-1` (with its section `decision`) on main, at
    `first`, `DEC-1` adopted, the name `Ledger` declared, every Ledger fetched; the remote holds no number above the
    clone's view."""
    remote = world.seeded_remote(registries, {first: DEC_1, "docs/lexicon.md": LEXICON})
    clone = world.clone(remote, name)
    adopted = world.tessr(clone, "adopt", "docs/dec", "--json")
    assert adopted.code == 0, adopted.out + adopted.err
    declared = world.tessr(clone, "mint", "lexicon", "Ledger")
    assert declared.code == 0, declared.out + declared.err
    world.commit_all(clone, "the name Ledger")
    world.git(clone, "push", "-q", "origin", "main")
    return remote, clone


def minted(world, clone: Path, title: str, expected: str) -> Path:
    """`tessr mint dec <title>`, which writes `expected`, untracked."""
    done = world.tessr(clone, "mint", "dec", title, "--json")
    assert done.code == 0 and done.json()["path"] == expected, done.out + done.err
    assert world.git(clone, "status", "--porcelain", "--", expected) == f"?? {expected}", "mint stages nothing"
    return clone / expected


def append(path: Path, text: str) -> None:
    write_lf(path, path.read_text("utf-8") + text)


def checked(world, clone: Path, *argv: str):
    return world.tessr(clone, "check", *argv)


def test_ac314_check_judges_an_untracked_candidate_and_its_verdict_counts_it(world):
    _, clone = untracked_clone(world)
    new = minted(world, clone, "Use PostgreSQL", NEW)
    append(new, TYPO)
    for argv in ((), ("--changed",)):
        result = checked(world, clone, *argv)
        assert result.code == 1, result
        assert first_line(result.out) == "2 findings in 1 file (1 untracked file checked)", \
            f"check {' '.join(argv)}: the first line of standard output:\n{result.out}"
        assert located(result) == FINDINGS, f"check {' '.join(argv)}: {result.err}"
    write_lf(new, new.read_text("utf-8").replace(TYPO, "\nSee DEC-1.decision.\n"))
    result = checked(world, clone)
    assert (result.code, result.err) == (0, ""), result
    assert first_line(result.out) == "✓ 0 findings (1 untracked file checked)", result.out
    minted(world, clone, "Use Redis", "docs/dec/DEC-3.md")
    result = checked(world, clone)
    assert result.code == 0 and first_line(result.out) == "✓ 0 findings (2 untracked files checked)", result


def test_ac314_the_staged_tree_judges_no_untracked_file_and_the_commit_refuses_the_added_typo(world, tmp_path):
    _, clone = untracked_clone(world)
    assert world.tessr(clone, "setup", "hooks").code == 0
    new = minted(world, clone, "Use PostgreSQL", NEW)
    append(new, TYPO)
    staged = checked(world, clone, "--tree", "staged")
    assert (staged.code, first_line(staged.out)) == (0, "✓ 0 findings"), \
        f"the staged tree holds no untracked file and prints no clause:\n{staged.out}{staged.err}"
    world.git(clone, "add", "docs")
    commit = run_bounded(["git", "commit", "-q", "-m", "the typo"], cwd=clone, env={**world.env, **shim(tmp_path)},
                         capture_output=True, encoding="utf-8")
    said = commit.stdout + commit.stderr
    assert commit.returncode != 0, f"the hook let the typo through:\n{said}"
    for code, location in FINDINGS:
        assert f"error[{code}]: {location}:" in said, f"the hook's refusal lacks {code} at {location}:\n{said}"


def test_ac314_an_untracked_file_outside_the_candidates_is_neither_judged_nor_counted(world):
    _, clone = untracked_clone(world)
    write_lf(clone / ".gitignore", "docs/dec/scratch.md\n")
    world.commit_all(clone, "ignore the scratch file")
    for rel in ("docs/dec/notes.txt", "docs/dec/scratch.md", "docs/dec/old/draft.md", "notes/todo.md"):
        (clone / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(clone / rel, "See DEC-11.\n")
    result = checked(world, clone)
    assert (result.code, result.err) == (0, ""), result
    assert first_line(result.out) == "✓ 0 findings", result.out
    assert "untracked_judged" not in checked(world, clone, "--json").json()


def test_ac314_citations_exclude_leaves_an_untracked_candidate_uncounted_and_a_record_is_counted_and_listed(world):
    _, clone = untracked_clone(world)
    for rel in ("docs/dec/private/draft.md", "docs/dec/journal.md"):
        (clone / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(clone / rel, "See DEC-11.\n")
    result = checked(world, clone)
    assert result.code == 1, result
    assert first_line(result.out) == (
        "2 unfinished findings in 2 files, which a commit refuses (1 untracked file checked)"), result.out
    payload = checked(world, clone, "--json").json()
    assert payload["untracked_judged"] == ["docs/dec/journal.md"], payload
    assert [(item["code"], item["location"]) for item in payload["unfinished"]] == [
        ("E-ENTRY-UNREGISTERED", "docs/dec/journal.md"), ("E-ENTRY-UNREGISTERED", "docs/dec/private/draft.md")], \
        payload["unfinished"]
    assert [(item["path"], item["line"], item["address"], item["code"]) for item in payload["history"]] == [
        ("docs/dec/journal.md", 1, "DEC-11", "E-CITE-UNKNOWN")], payload["history"]


def test_ac314_the_untracked_file_of_a_file_registry_is_judged_and_counted(world):
    _, clone = untracked_clone(world, REGISTRIES + TASKS)
    write_lf(clone / "docs/tasks.md", "# Tasks\n\nSee DEC-11.\n")
    result = checked(world, clone)
    assert result.code == 1, result
    assert first_line(result.out) == "1 finding in 1 file (1 untracked file checked)", result.out
    assert located(result) == [("E-CITE-UNKNOWN", "docs/tasks.md:3:5")], result.err


def test_ac314_json_lists_the_untracked_files_judged_and_only_the_working_tree_holds_the_key(world):
    _, clone = untracked_clone(world)
    before = checked(world, clone, "--json")
    assert before.code == 0 and "untracked_judged" not in before.json(), before.out
    minted(world, clone, "Use PostgreSQL", NEW)
    payload = checked(world, clone, "--json").json()
    assert payload["untracked_judged"] == [NEW], payload
    for tree in ("staged", "HEAD"):
        answer = checked(world, clone, "--tree", tree, "--json").json()
        assert "untracked_judged" not in answer, f"--tree {tree}: {answer}"
    world.git(clone, "add", NEW)
    added = checked(world, clone, "--json").json()
    assert "untracked_judged" not in added, f"an added file is no untracked file: {added}"
    assert set(added) == set(before.json()), f"the key set of a tree with no untracked candidate:\n{added}"


def test_ac314_the_coordinate_counts_the_untracked_file_and_two_runs_print_the_same_bytes(world):
    _, clone = untracked_clone(world)
    new = minted(world, clone, "Use PostgreSQL", NEW)
    append(new, TYPO)
    text = [checked(world, clone) for _ in range(2)]
    assert text[0].out == text[1].out and text[0].err == text[1].err, f"two text runs:\n{text[0]}\n{text[1]}"
    assert ", 1 path differs (" in text[0].out.splitlines()[-1], text[0].out
    answers = [checked(world, clone, "--json").out for _ in range(2)]
    assert answers[0] == answers[1], f"two --json runs:\n{answers[0]}\n{answers[1]}"
    assert json.loads(answers[0])["coordinate"]["differ"] == 1, answers[0]


def test_ac314_an_id_above_the_ledger_view_written_in_an_untracked_file_is_fetched_once_and_then_resolves(world):
    """Another clone grants DEC-2 to DEC-11 and lands their documents on main; this clone pulls main, not the Ledger,
    so DEC-11 is above its Ledger view."""
    remote, clone = untracked_clone(world)
    minter = world.clone(remote, "minter")
    for number in range(2, 12):
        done = world.tessr(minter, "mint", "dec", f"Decision {number}", "--json")
        assert done.code == 0 and done.json()["id"] == f"DEC-{number}", done.out + done.err
    world.commit_all(minter, "DEC-2 to DEC-11")
    world.git(minter, "push", "-q", "origin", "main")
    world.git(clone, "pull", "-q", "--ff-only")
    write_lf(clone / "docs/dec/draft.md", "# Draft\n\nSee DEC-11.\n")
    result = checked(world, clone, "--json")
    payload = result.json()
    assert (result.code, payload["errors"]) == (1, []), f"DEC-11 resolves once the Ledger is fetched: {payload}"
    assert [item["code"] for item in payload["unfinished"]] == ["E-ENTRY-UNREGISTERED"], \
        f"the draft itself, unregistered, is the one finding a commit refuses (ADR-26.2.13): {payload}"
    assert payload["fetched"] == "run", f"the run fetched the Ledger itself, once: {payload}"
    assert payload["untracked_judged"] == ["docs/dec/draft.md"], payload


def test_ac315_brief_lists_the_untracked_file_among_the_citers(world):
    _, clone = untracked_clone(world)
    append(minted(world, clone, "Use PostgreSQL", NEW), "\nBuilt on DEC-1.\n")
    brief = world.tessr(clone, "brief", "DEC-1")
    assert brief.code == 0, brief
    cited_by = brief.out.split("== cited by", 1)[1].split("== coverage", 1)[0]
    assert f'  DEC-2 "Use PostgreSQL" · {NEW}:3\n' in cited_by, f"brief DEC-1's cited by section:\n{cited_by}"


def test_ac315_fix_rewrites_a_padded_id_written_in_the_untracked_file(world):
    """`dec` names its files `{PREFIX}-{n:03}.md`, so `DEC-001` is padded to its own width, `E-CITE-PADDED`, the one
    padding `tessr fix` rewrites (ADR-7.2)."""
    _, clone = untracked_clone(world, padded_storage(REGISTRIES, "docs/dec", 3), first="docs/dec/DEC-001.md")
    written = "docs/dec/DEC-002.md"
    new = minted(world, clone, "Use PostgreSQL", written)
    append(new, "\nBuilt on DEC-001.\n")
    plan = world.tessr(clone, "fix", "--plan")
    assert f"+++ b/{written}" in plan.out.splitlines() and "-Built on DEC-001." in plan.out.splitlines() \
        and "fix: 1 planned, 0 not planned" in plan.out.splitlines(), f"fix --plan:\n{plan}"
    fixed = world.tessr(clone, "fix")
    assert fixed.code == 0, fixed
    assert new.read_text("utf-8").endswith("\nBuilt on DEC-1.\n"), new.read_text("utf-8")


def test_ac315_fix_leaves_a_padded_id_of_another_width_written_in_the_untracked_file(world):
    """`dec` names its files `{PREFIX}-{n}.md`, which pads to none, so `DEC-001` may cite another numbering:
    `E-CITE-WIDTH` under `cite_policy = "strict"`, which `tessr fix` never rewrites (ADR-7.2, RUL-163.1)."""
    _, clone = untracked_clone(world, strict_policy(REGISTRIES, "dec"))
    new = minted(world, clone, "Use PostgreSQL", NEW)
    append(new, "\nBuilt on DEC-001.\n")
    judged = checked(world, clone)
    assert located(judged) == [("E-CITE-WIDTH", f"{NEW}:3:10")], judged.err
    plan = world.tessr(clone, "fix", "--plan")
    assert "fix: 0 planned, 1 not planned" in plan.out, f"fix --plan:\n{plan}"
    assert world.tessr(clone, "fix").code == 1
    assert new.read_text("utf-8").endswith("\nBuilt on DEC-001.\n"), new.read_text("utf-8")


def test_ac315_a_name_written_in_the_untracked_file_is_a_name_citation(world):
    _, clone = untracked_clone(world)
    append(minted(world, clone, "Use PostgreSQL", NEW), "\nThe Ledger holds it.\n")
    brief = world.tessr(clone, "brief", "Ledger", "--json")
    assert brief.code == 0, brief
    citers = [item["path"] for group in brief.json()["cited_by"] for item in group["citers"]]
    assert NEW in citers, f"brief Ledger's citers: {citers}"


def test_ac315_a_link_lands_on_the_untracked_file_in_the_working_tree_and_not_in_the_staged_tree(world):
    _, clone = untracked_clone(world)
    new = minted(world, clone, "Use PostgreSQL", NEW)
    write_lf(clone / "README.md", "# Readme\n\nSee [decision](docs/dec/DEC-2.md).\n")
    world.git(clone, "add", "README.md")
    result = checked(world, clone)
    assert (result.code, result.err) == (0, ""), f"the link lands on the untracked file: {result}"
    staged = checked(world, clone, "--tree", "staged")
    assert located(staged) == [("E-LINK-TARGET", "README.md:3:5")], staged
    append(new, "\nSee [missing](missing.md).\n")
    result = checked(world, clone)
    assert located(result) == [("E-LINK-TARGET", f"{NEW}:3:5")], result
    world.git(clone, "add", NEW)
    staged = checked(world, clone, "--tree", "staged")
    assert located(staged) == [("E-LINK-TARGET", f"{NEW}:3:5")], f"once added, the README's link lands: {staged}"


def test_ac315_the_language_server_publishes_the_untracked_file_s_diagnostics(world):
    _, clone = untracked_clone(world)
    append(minted(world, clone, "Use PostgreSQL", NEW), TYPO)
    session = Session(world, clone)
    try:
        uri = session.open(NEW)
        diagnostics = session.diagnostics(uri)
    finally:
        session.close()
    assert [(found["code"], found["range"]["start"]["line"], found["range"]["start"]["character"])
            for found in diagnostics] == [("E-CITE-UNKNOWN", 2, 4), ("E-CITE-SECTION", 2, 15)], diagnostics


def test_ac315_check_propose_judges_no_untracked_file(world):
    _, clone = untracked_clone(world)
    append(minted(world, clone, "Use PostgreSQL", NEW), TYPO)
    proposed = world.tessr(clone, "check", "--propose", "docs/dec/DEC-3.md", "--json",
                           stdin="# DEC-3 — Use Redis\n\nBuilt on DEC-1.\n".encode("utf-8"))
    payload = proposed.json()
    assert [error for error in payload["errors"] if NEW in error.get("location", "")] == [], \
        f"--propose judged the untracked file: {payload['errors']}"
    assert "untracked_judged" not in payload, payload


# -- ADR-26.2.17: an unmerged path ----------------------------------------------------------------------------------

def test_an_unmerged_path_is_a_file_of_the_working_tree(world):
    """ADR-26.2.17: a path the index holds at stages 1 to 3 alone, during a merge, is read from the disk as a modified
    tracked file is; it is no untracked file, and the clause does not count it."""
    _, clone = untracked_clone(world)
    world.git(clone, "checkout", "-q", "-b", "side")
    write_lf(clone / "docs/dec/DEC-1.md", DEC_1 + "\nOn the side.\n")
    world.commit_all(clone, "side")
    world.git(clone, "checkout", "-q", "main")
    write_lf(clone / "docs/dec/DEC-1.md", DEC_1 + "\nOn main.\n")
    world.commit_all(clone, "main")
    world.git(clone, "merge", "-q", "side", check=False)
    assert world.git(clone, "ls-files", "-u", "--", "docs/dec/DEC-1.md") != "", "the merge left DEC-1.md unmerged"
    write_lf(clone / "docs/dec/DEC-1.md", DEC_1 + "\nOn both.\n\nSee DEC-99.\n")
    result = checked(world, clone)
    assert result.code == 1, result
    assert first_line(result.out) == "1 finding in 1 file", result.out
    assert located(result) == [("E-CITE-UNKNOWN", "docs/dec/DEC-1.md:9:5")], result.err


ADOPTING = REGISTRIES.replace('path = "docs/dec"\n', 'path = "docs/dec"\nfile_name = "{PREFIX}-{n}-{title}.md"\n'
                              ) + "\n[policy]\nadopt_on_commit = true\n"
UNADOPTABLE = {
    "a number an Entry holds": ("docs/dec/DEC-1-other.md",),
    "a number two files state": ("docs/dec/DEC-7-p.md", "docs/dec/DEC-7-q.md"),
    "an id of another numbering": ("docs/dec/eip-1.md",),
    "a tree that drafts": ("docs/dec/plain.md",),
}


@pytest.mark.parametrize("staged", [False, True], ids=["untracked", "staged"])
@pytest.mark.parametrize("beside", [False, True], ids=["alone", "beside an adoptable file"])
@pytest.mark.parametrize("case", sorted(UNADOPTABLE))
def test_check_exits_1_on_a_candidate_the_commit_hook_would_not_adopt(world, tmp_path, case, beside, staged):
    # refs: AC-298, ADR-26.2.13
    """`✓ 0 findings` and exit 0 are given only where a commit of those bytes passes: under `policy.adopt_on_commit` a
    candidate the hook does not adopt is an Unfinished finding, and `notice[adopt]` counts the others alone."""
    _, clone = untracked_clone(world, ADOPTING, first="docs/dec/DEC-1-use-git.md")
    assert world.tessr(clone, "setup", "hooks").code == 0
    drafts = case == "a tree that drafts"
    if drafts:
        world.git(clone, "switch", "-q", "-c", "work")
        started = world.tessr(clone, "draft", "start")
        assert started.code == 0, started.out + started.err
        world.commit_all(clone, "Draft every act")
    refused = list(UNADOPTABLE[case])
    for path in (*refused, *(("docs/dec/free.md",) if beside else ())):
        write_lf(clone / path, "# Other\n")
    if drafts and beside:
        refused.append("docs/dec/free.md")
    if staged:
        world.git(clone, "add", "-A")
    shown, answer = checked(world, clone), checked(world, clone, "--json").json()
    world.git(clone, "add", "-A")
    committed = run_bounded(["git", "commit", "-m", "candidates"], cwd=clone, env={**world.env, **shim(tmp_path)},
                            capture_output=True, encoding="utf-8")
    said = committed.stdout + committed.stderr
    assert committed.returncode != 0 and "tessr: error[E-" in said, said
    assert shown.code == 1 and not first_line(shown.out).startswith("✓"), \
        f"check passed a tree whose commit the hook refuses:\n{shown.out}\n{said}"
    assert (answer["exit"], answer["errors"]) == (1, []), answer
    assert sorted(error["location"].split(":")[0] for error in answer["unfinished"]) == sorted(refused), answer
    counted = 1 if beside and not drafts else 0
    assert answer.get("adopt", {"count": 0})["count"] == counted, answer
    assert ("notice[adopt]" in shown.out) == bool(counted), shown.out
