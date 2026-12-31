"""AC-280: a Document form change with no supported pair is named as such, by `detect` and by `migrate`: both name
UGD-2's path (the form and the citations it moves in one commit), never `tessr setup detect --apply`, and that path runs
end to end; a pair `migrate` supports (pair 1, the anchors) still names `tessr registry migrate`."""

from __future__ import annotations

from pathlib import Path

from support.names import NAMES, names_fixture
from support.slicefour import until_slice_4
from support.world import configured, local_repo_with, write_lf

REGISTRIES = """\
schema = 15

[project]
name = "unsupported"

[registries.specs]
prefix = "SPEC"
title = "Specifications"
counter_start = 1

[registries.specs.storage]
kind = "directory"
path = "docs/specs"
"""
NUMBERED = """
[registries.specs.document]
kind = "markdown"

[[registries.specs.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
required = true
"""
ANCHORED = """
[registries.specs.document]
kind = "markdown"

[[registries.specs.document.labels]]
on = "heading"
shape = "token"
syntax = " {{#{label}}}"
at = "end"
required = true
"""
SPEC_1 = "# SPEC-1 — Wire format\n\n## 1. Frames{frames}\n\nx\n\n## 2. Errors{errors}\n\ny\n"
SPEC_2 = "# SPEC-2 — Auth\n\n## 1. Hello{hello}\n\nSee {cited}.\n"
NOTES = "# Notes\n\nThe frames are in {cited}.\n"
LAND = ("in the commit that changes the form, first renumber each section it leaves unproven, E-CITE-IDENTITY: tessr "
        "fix renumber --plan <address>=<its new address>; then correct the citations it moves: tessr fix")
MIGRATE = "tessr registry migrate specs --plan"
DETECT_APPLY = "tessr setup detect --apply"


def slugged(world) -> Path:
    """AC-280's fixture: `specs` declared in the default form on main, SPEC-1 and SPEC-2 bound, SPEC-2 citing
    `SPEC-1.2-errors` and the tracked NOTES.md citing `SPEC-1.1-frames`."""
    files = {"docs/specs/SPEC-1.md": SPEC_1.format(frames="", errors=""),
             "docs/specs/SPEC-2.md": SPEC_2.format(hello="", cited="SPEC-1.2-errors"),
             "NOTES.md": NOTES.format(cited="SPEC-1.1-frames")}
    return local_repo_with(world, files, registries=REGISTRIES, name="slugged")


def checked(world, repo: Path, tree: str):
    run = world.tessr(repo, "check", "--tree", tree, "--json")
    assert "errors" in run.json(), run.out
    return run.code, [(error["code"], error["location"]) for error in run.json()["errors"]]


def test_ac280_detect_and_migrate_name_the_landing_path_for_a_pair_no_migration_rewrites(world):
    repo = slugged(world)
    applied = world.tessr(repo, "setup", "detect", "specs")
    assert applied.code == 0, applied.out
    assert (repo / ".tessera/registries.toml").read_text("utf-8") == configured(REGISTRIES + NUMBERED, ""), \
        (repo / ".tessera/registries.toml").read_text("utf-8")
    nexts = [line.strip() for line in applied.out.splitlines() if line.strip().startswith("next:")]
    assert nexts == [f"next: {LAND}"], f"detect names UGD-2's path, never a migrate:\n{applied.out}"
    plan = world.tessr(repo, "setup", "detect", "specs", "--plan", "--json")
    report = next(item for item in plan.json()["registries"] if item["registry"] == "specs")
    assert report["form_next"] == LAND, report["form_next"]
    migrate = world.tessr(repo, "registry", "migrate", "specs", "--plan", "--json")
    error = migrate.error()
    assert (migrate.code, error["code"], error["next"]) == (1, "E-MIGRATE-FORM", LAND), migrate.out
    assert DETECT_APPLY not in error["next"], error["next"]


def test_ac280_the_landing_path_runs(world):
    repo = slugged(world)
    assert world.tessr(repo, "setup", "detect", "specs").code == 0
    world.git(repo, "add", ".tessera/registries.toml")
    assert world.git(repo, "status", "--porcelain") == "M  .tessera/registries.toml"
    assert checked(world, repo, "staged") == (1, [("E-CITE-STALE", "NOTES.md:3:19"),
                                                  ("E-CITE-STALE", "docs/specs/SPEC-2.md:5:5")]), \
        "the form alone leaves the citations it moves stale"
    assert world.tessr(repo, "fix").code == 0
    assert (repo / "NOTES.md").read_text("utf-8") == NOTES.format(cited="SPEC-1.1")
    assert (repo / "docs/specs/SPEC-2.md").read_text("utf-8") == SPEC_2.format(hello="", cited="SPEC-1.2")
    world.git(repo, "add", "-A")
    assert checked(world, repo, "staged") == (0, []), "the form with its citations passes"
    world.git(repo, "commit", "-q", "-m", "the numbered form with its citations")
    assert checked(world, repo, "default") == (0, []), "landed, the default branch passes"


def test_ac280_a_pair_migrate_supports_still_names_migrate(world):
    files = {"docs/specs/SPEC-1.md": SPEC_1.format(frames=" {#frames}", errors=" {#errors}"),
             "docs/specs/SPEC-2.md": SPEC_2.format(hello=" {#hello}", cited="SPEC-1.errors")}
    repo = local_repo_with(world, files, registries=REGISTRIES, name="anchored")
    world.write_config(repo, REGISTRIES + ANCHORED, remote="")
    plan = world.tessr(repo, "setup", "detect", "specs", "--plan", "--json")
    assert plan.code == 0 and plan.json()["diff"] == "", f"detect keeps the anchored form: {plan.out}"
    report = next(item for item in plan.json()["registries"] if item["registry"] == "specs")
    assert report["form_next"] == MIGRATE, report["form_next"]
    human = world.tessr(repo, "setup", "detect", "specs", "--plan")
    assert f"  next: {MIGRATE}" in human.out.splitlines(), human.out
    migrate = world.tessr(repo, "registry", "migrate", "specs", "--plan", "--json")
    assert migrate.code == 0, migrate.out


OTHER = "# Other\n\nErrors: {cited}.\n"
"""A file of the branch `other`, forked before the form change, citing SPEC-1's second section."""


@until_slice_4
def test_ac280_a_merge_bringing_the_form_change_names_the_form_commit_and_the_merge(world):
    """`other`, forked before the form change, cites `SPEC-1.2-errors` and resolves; once it merges `main`, whose form
    commit is followed by a commit that changes no configuration, that Citation is `E-CITE-STALE`, its message naming
    the form commit on `main`, never the merge commit nor the merged side's tip, and the merge that brought it; `tessr
    sync` rewrites it."""
    repo = slugged(world)
    world.git(repo, "checkout", "-q", "-b", "other")
    write_lf(repo / "OTHER.md", OTHER.format(cited="SPEC-1.2-errors"))
    world.commit_all(repo, "other cites the second section")
    assert checked(world, repo, "worktree") == (0, []), "before the merge, other's Citation resolves"
    world.git(repo, "checkout", "-q", "main")
    assert world.tessr(repo, "setup", "detect", "specs").code == 0
    assert world.tessr(repo, "fix").code == 0
    form = world.commit_all(repo, "the numbered form with its citations")
    write_lf(repo / "LATER.md", "# Later\n")
    later = world.commit_all(repo, "a later commit on main")
    world.git(repo, "checkout", "-q", "other")
    world.git(repo, "merge", "-q", "--no-edit", "main")
    merge = world.git(repo, "rev-parse", "HEAD")
    run = world.tessr(repo, "check", "--json")
    found = [(error["code"], error["location"], error["message"]) for error in run.json().get("errors", [])]
    expected = [("E-CITE-STALE", "OTHER.md:3:9",
                 f'SPEC-1.2-errors cites "2. Errors", which the form declared by commit {form[:12]} (Test) gives the '
                 f"address SPEC-1.2, brought by merge {merge[:12]}")]
    assert (run.code, found) == (1, expected), \
        f"exit {run.code}; form commit {form[:12]}, main's tip {later[:12]}, merge {merge[:12]}:\n{found}"
    assert world.tessr(repo, "sync").code == 0
    assert (repo / "OTHER.md").read_text("utf-8") == OTHER.format(cited="SPEC-1.2"), "sync rewrites it"


def other_cites_then(world):
    """`slugged` with the branch `other` forked from it, citing `SPEC-1.2-errors` in OTHER.md; `main` checked out."""
    repo = slugged(world)
    world.git(repo, "checkout", "-q", "-b", "other")
    write_lf(repo / "OTHER.md", OTHER.format(cited="SPEC-1.2-errors"))
    world.commit_all(repo, "other cites the second section")
    world.git(repo, "checkout", "-q", "main")
    return repo


def other_stale(world, repo) -> list[tuple[str, str]]:
    """`check`'s (code, message) for OTHER.md's Citation, on `other`."""
    run = world.tessr(repo, "check", "--json")
    return [(error["code"], error["message"].split("; expected ")[0]) for error in run.json().get("errors", [])
            if error["location"] == "OTHER.md:3:9"]


@until_slice_4
def test_ac280_a_form_set_undone_and_set_again_on_the_merged_side_names_the_last_setting(world):
    """ADR-6.2: the commit named is the oldest of the unbroken run of the merged side's first-parent commits that
    declare the new form: `main` sets the numbered form, undoes it, sets it again, then commits once more; `other`
    merging `main` is told the third commit set it."""
    repo = other_cites_then(world)
    world.write_config(repo, REGISTRIES + NUMBERED, remote="")
    first = world.commit_all(repo, "the numbered form")
    world.write_config(repo, REGISTRIES, remote="")
    world.commit_all(repo, "the numbered form undone")
    world.write_config(repo, REGISTRIES + NUMBERED, remote="")
    again = world.commit_all(repo, "the numbered form again")
    write_lf(repo / "LATER.md", "# Later\n")
    world.commit_all(repo, "a later commit on main")
    world.git(repo, "checkout", "-q", "other")
    world.git(repo, "merge", "-q", "--no-edit", "main")
    merge = world.git(repo, "rev-parse", "HEAD")
    expected = [("E-CITE-STALE", f'SPEC-1.2-errors cites "2. Errors", which the form declared by commit {again[:12]} (Test) '
                                 f"gives the address SPEC-1.2, brought by merge {merge[:12]}")]
    found = other_stale(world, repo)
    assert found == expected, f"first setting {first[:12]}, last {again[:12]}, merge {merge[:12]}:\n{found}"


@until_slice_4
def test_ac280_a_merge_that_sets_the_form_itself_is_named_with_no_brought_by(world):
    """AC-280: neither parent declares the numbered form, and the merge's resolution writes it: the merge is the form
    commit, named as a commit is."""
    repo = other_cites_then(world)
    write_lf(repo / "LATER.md", "# Later\n")
    world.commit_all(repo, "a commit on main")
    world.git(repo, "checkout", "-q", "other")
    world.git(repo, "merge", "-q", "--no-commit", "--no-ff", "main")
    world.write_config(repo, REGISTRIES + NUMBERED, remote="")
    merge = world.commit_all(repo, "merge main, the numbered form written in the resolution")
    expected = [("E-CITE-STALE", f'SPEC-1.2-errors cites "2. Errors", which the form declared by commit {merge[:12]} (Test) '
                                 "gives the address SPEC-1.2")]
    assert other_stale(world, repo) == expected


def test_migrate_of_the_global_registrys_key_is_refused_as_no_form_migration(world):
    """`tessr registry migrate global`, with and without `--plan`, on the names fixture: refused `E-MIGRATE-FORM` at
    the key, naming no `tessr setup detect --apply` (AC-280), and writing nothing: every ref, the status, the index's
    tree and the declaring file unchanged."""
    repo = names_fixture(world)

    def untouched() -> tuple[str, str, str, str]:
        return (world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)"),
                world.git(repo, "status", "--porcelain=v1", "--untracked-files=all"), world.git(repo, "write-tree"),
                (repo / NAMES).read_text(encoding="utf-8"))

    before = untouched()
    for flag in (("--plan",), ()):
        answer = world.tessr(repo, "registry", "migrate", "global", *flag, "--json")
        error = answer.error()
        assert (answer.code, error["code"], error["location"], error["message"], error["expected"], error["found"],
                error["next"]) == (
            1, "E-MIGRATE-FORM", "global", "global is the global registry, which has no form migration",
            "a registry with a form migration this version supports (UG-16.3)", "the global registry",
            "nothing to migrate: name another registry"), answer.out
        assert DETECT_APPLY not in error["next"], "no E-MIGRATE-FORM names detect --apply (AC-280)"
        assert untouched() == before, f"migrate {' '.join(flag)} wrote something"


def test_ac280_a_renumber_keeps_the_verdict_of_the_other_citations_on_the_line_it_rewrites(world):
    """One line of SPEC-2 cites a section the form change leaves unproven (`E-CITE-IDENTITY`,
    its heading reworded) and one it moves (`E-CITE-STALE`). The renumber of the first rewrites that line, and the
    second keeps the verdict its line's commit gives it, so `tessr fix` writes its rewrite and the change passes."""
    files = {"docs/specs/SPEC-1.md": "# SPEC-1 — Wire format\n\n## Frames\n\nx\n\n## Errors\n\ny\n",
             "docs/specs/SPEC-2.md": "# SPEC-2 — Auth\n\n## Hello\n\nSee SPEC-1.errors, as SPEC-1.frames says.\n"}
    repo = local_repo_with(world, files, registries=REGISTRIES, name="one-line")
    world.write_config(repo, REGISTRIES + NUMBERED, remote="")
    write_lf(repo / "docs/specs/SPEC-1.md", "# SPEC-1 — Wire format\n\n## 1. Frames\n\nx\n\n## 2. Failures\n\ny\n")
    write_lf(repo / "docs/specs/SPEC-2.md", "# SPEC-2 — Auth\n\n## 1. Hello\n\nSee SPEC-1.errors, as SPEC-1.frames says.\n")
    world.git(repo, "add", "-A")
    assert checked(world, repo, "staged") == (1, [("E-CITE-IDENTITY", "docs/specs/SPEC-2.md:5:5"),
                                                  ("E-CITE-STALE", "docs/specs/SPEC-2.md:5:23")]), \
        "the reworded heading is unproven, the other one moved"
    renumbered = world.tessr(repo, "fix", "renumber", "SPEC-1.errors=SPEC-1.2")
    assert renumbered.code == 0, renumbered.out
    assert (repo / "docs/specs/SPEC-2.md").read_text("utf-8").endswith("See SPEC-1.2, as SPEC-1.frames says.\n")
    world.git(repo, "add", "-A")
    run = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert [(error["code"], error["location"], error["expected"]) for error in run.json()["errors"]] == [
        ("E-CITE-STALE", "docs/specs/SPEC-2.md:5:18", "SPEC-1.1")], \
        f"the line the renumber rewrote keeps its commit for the Citation it left as written:\n{run.out}"
    plan = world.tessr(repo, "fix", "--plan")
    assert "fix: 1 planned, 0 not planned" in plan.out.splitlines(), plan.out
    assert world.tessr(repo, "fix").code == 0
    assert (repo / "docs/specs/SPEC-2.md").read_text("utf-8").endswith("See SPEC-1.2, as SPEC-1.1 says.\n")
    world.git(repo, "add", "-A")
    assert checked(world, repo, "staged") == (0, []), "the form with its renumber and its rewrite passes"


def test_ac280_a_line_written_twice_is_asked_about_after_a_renumber(world):
    """The renumber of one Citation, on a line written twice, leaves two lines alike, neither as they were nor
    repaired: each of their four Citations is asked about, and `tessr fix` leaves them (ADR-6.2)."""
    line = "See SPEC-1.errors, as SPEC-1.frames says.\n"
    files = {"docs/specs/SPEC-1.md": "# SPEC-1 — Wire format\n\n## Frames\n\nx\n\n## Errors\n\ny\n",
             "docs/specs/SPEC-2.md": f"# SPEC-2 — Auth\n\n## Hello\n\n{line}\n{line}"}
    repo = local_repo_with(world, files, registries=REGISTRIES, name="twice")
    world.write_config(repo, REGISTRIES + NUMBERED, remote="")
    write_lf(repo / "docs/specs/SPEC-1.md", "# SPEC-1 — Wire format\n\n## 1. Frames\n\nx\n\n## 2. Failures\n\ny\n")
    write_lf(repo / "docs/specs/SPEC-2.md", f"# SPEC-2 — Auth\n\n## 1. Hello\n\n{line}\n{line}")
    world.git(repo, "add", "-A")
    assert world.tessr(repo, "fix", "renumber", "SPEC-1.errors=SPEC-1.2").code == 0
    world.git(repo, "add", "-A")
    run = world.tessr(repo, "check", "--tree", "staged", "--json")
    errors = run.json()["errors"]
    assert [(error["code"], error["location"]) for error in errors] == [
        ("E-CITE-STALE", f"docs/specs/SPEC-2.md:{at}") for at in ("5:5", "5:18", "7:5", "7:18")], run.out
    assert all(error["next"].startswith("on each of these 2 lines, write the address you mean") for error in errors), \
        run.out
    before = (repo / "docs/specs/SPEC-2.md").read_bytes()
    world.tessr(repo, "fix")
    assert (repo / "docs/specs/SPEC-2.md").read_bytes() == before, "`tessr fix` wrote a line that is asked about"
    write_lf(repo / "docs/specs/SPEC-2.md", "# SPEC-2 — Auth\n\n## 1. Hello\n\nSee SPEC-1.2, as SPEC-1.1 says, first.\n\n"
                                            "See SPEC-1.2, as SPEC-1.1 says, then.\n")
    world.git(repo, "add", "-A")
    assert checked(world, repo, "staged") == (0, []), "both lines answered"
