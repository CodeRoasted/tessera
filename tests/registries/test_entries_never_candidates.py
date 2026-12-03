"""AC-25 (ADR-5.2): README.md, index.md, template.md and _template.md, at any depth of a directory Registry's storage and
not numbered by its template, are never a candidate: no `E-ENTRY-UNREGISTERED`, no adoption by the hook or by the
folder, and `tessr adopt` of one refuses `E-ADOPT-OUTSIDE` naming the rename. A templated `README.md` is a candidate,
and a file a Ledger row resolves to stays its Entry. AC-30 (ADR-26.2.24.7): the message of an `E-ENTRY-UNREGISTERED`
whose `next:` names `tessr adopt` ends `; adopting it gives it a number for good`."""

from __future__ import annotations

from pathlib import Path

from support.check import shim
from support.world import local_repo_with, run_bounded, write_lf as write_file
from tessr.config.config import Registry
from tessr.engine.service import Service

SPEC = """\
schema = 14

[project]
name = "never"

[registries.spec]
prefix = "SPEC"
title = "Specifications"
counter_start = 1

[registries.spec.storage]
kind = "directory"
path = "docs/spec"
file_name = "{PREFIX}-{n}-{title}.md"
"""
REVIEWS = """
[registries.reviews]
prefix = "REV"
title = "Reviews"
counter_start = 1

[registries.reviews.storage]
kind = "directory"
path = "docs/reviews"
file_name = "{PREFIX}-{n:03}-{title}/README.md"
"""
NEVER = ("docs/spec/README.md", "docs/spec/index.md", "docs/spec/template.md", "docs/spec/old/_template.md")
NOTES = "docs/spec/notes.md"
FOR_GOOD = "; adopting it gives it a number for good"


def landed_spec(world, name: str = "repo", registries: str = SPEC) -> Path:
    """SPEC-1 landed in Local mode, then the four names and `notes.md` written; nothing staged."""
    repo = local_repo_with(world, {"docs/spec/SPEC-1-wire.md": "# SPEC-1 — Wire\n\nBody.\n"}, registries, name,
                           adopt=("docs/spec",))
    for path in NEVER:
        write_lf(repo / path, "# Folder notes\n\nThe documents of this folder.\n")
    write_lf(repo / NOTES, "# Notes\n\nA note.\n")
    return repo


def write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    write_file(path, text)


def errors(result) -> list[dict]:
    return result.json().get("errors", [])


def test_ac25_the_four_names_are_never_candidates_and_notes_md_is(world):
    """`check --tree staged` gives one finding, at `notes.md`, its message ending with the adoption's permanence."""
    repo = landed_spec(world)
    world.git(repo, "add", "-A")
    judged = world.tessr(repo, "check", "--tree", "staged", "--json")
    found = [(error["code"], error["location"], error["message"], error["next"]) for error in errors(judged)]
    expected = [("E-ENTRY-UNREGISTERED", NOTES, "the file is a candidate of registry spec and no ledger row resolves to "
                 f"it{FOR_GOOD}", f"tessr adopt {NOTES} --plan")]
    assert (judged.code, found) == (1, expected), f"actual:   {found!r}\nexpected: {expected!r}"
    text = world.tessr(repo, "check", "--tree", "staged")
    first = f"tessr: error[E-ENTRY-UNREGISTERED]: {NOTES}: {expected[0][2]}; expected every candidate an entry, " \
            "found an unregistered file."
    assert first in text.err.splitlines(), text.err


OTHER = "docs/spec/other.md"
OLD = "docs/spec/old.md"
DEBT_CHOICE = (f"if it is a record: tessr adopt {NOTES} --plan; if it is not: exclude it in "
               "registries.spec.storage.exclude")


def test_ac30_a_candidate_listed_in_debt_is_offered_the_adoption_or_the_exclusion(world, tmp_path):
    """AC-30 (ADR-26.2.24.7): `notes.md`, listed in `citations.debt` on the Default branch, is offered the adoption or
    the exclusion, its message unchanged; `other.md`, listed by no list, keeps the adoption's plan alone; the first
    clause, run as printed, plans the adoption; with `notes.md` also excluded (`exclude` reads paths relative to the
    storage path), it raises nothing; `old.md`, listed too, beside an unbound Entry keeps the relink or the adoption."""
    repo = landed_spec(world, "debt", SPEC + f'\n[citations]\ndebt = ["{NOTES}", "{OLD}"]\n')
    write_lf(repo / NOTES, "# Notes\n\nSee SPEC-9.\n")
    write_lf(repo / OTHER, "# Other\n\nAnother note.\n")
    world.git(repo, "add", NOTES, OTHER)
    judged = world.tessr(repo, "check", "--tree", "staged", "--json")
    found = {error["location"]: (error["code"], error["message"], error["next"]) for error in errors(judged)
             if error["code"] == "E-ENTRY-UNREGISTERED"}
    message = f"the file is a candidate of registry spec and no ledger row resolves to it{FOR_GOOD}"
    assert found == {NOTES: ("E-ENTRY-UNREGISTERED", message, DEBT_CHOICE),
                     OTHER: ("E-ENTRY-UNREGISTERED", message, f"tessr adopt {OTHER} --plan")}, \
        f"exit {judged.code}\n{judged.out}{judged.err}"
    printed = world.tessr(repo, "check", "--tree", "staged")
    assert f"  next: {DEBT_CHOICE}" in printed.err.splitlines(), printed.err
    first = DEBT_CHOICE.split("; ")[0].removeprefix("if it is a record: ")
    planned = run_bounded(["sh", "-c", first], cwd=repo, env={**world.env, **shim(tmp_path)}, capture_output=True,
                          encoding="utf-8")
    assert planned.returncode == 0 and f"would adopt SPEC-2\t{NOTES}" in planned.stdout, \
        planned.stdout + planned.stderr
    world.git(repo, "reset", "-q")
    config = repo / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8").replace('file_name = "{PREFIX}-{n}-{title}.md"\n',
                                                       'file_name = "{PREFIX}-{n}-{title}.md"\nexclude = ["notes.md"]\n'))
    world.git(repo, "add", ".tessera/registries.toml")
    world.git(repo, "commit", "-q", "-m", "exclude notes.md")
    world.git(repo, "add", NOTES, OTHER)
    excluded = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert [error["location"] for error in errors(excluded) if error["code"] == "E-ENTRY-UNREGISTERED"] == [OTHER], \
        excluded.out
    world.git(repo, "rm", "-q", "docs/spec/SPEC-1-wire.md")
    write_lf(repo / OLD, "# Old\n\nSee SPEC-9.\n")
    world.git(repo, "add", OLD)
    beside = {error["location"]: error["next"] for error in errors(world.tessr(repo, "check", "--tree", "staged",
                                                                                 "--json"))}
    assert beside[OLD] == (f"if it is that entry: tessr relink SPEC-1 {OLD}; if it is a new document: tessr adopt {OLD} "
                           "--plan"), f"beside an unbound Entry, the relink or the adoption: {beside}"


def test_ac25_without_notes_the_commit_passes_the_hook_and_the_hooks_adoption_adopts_none(world, tmp_path):
    repo = landed_spec(world)
    (repo / NOTES).unlink()
    assert world.tessr(repo, "setup", "hooks").code == 0
    env = {**world.env, **shim(tmp_path)}
    world.git(repo, "add", "-A")
    committed = run_bounded(["git", "commit", "-q", "-m", "the folder's own files"], cwd=repo, env=env,
                            capture_output=True, encoding="utf-8")
    assert committed.returncode == 0, committed.stderr
    policy = local_repo_with(world, {"docs/spec/SPEC-1-wire.md": "# SPEC-1 — Wire\n\nBody.\n"},
                             SPEC + "\n[policy]\nadopt_on_commit = true\n", "policy", adopt=("docs/spec",))
    for path in NEVER:
        write_lf(policy / path, "# Folder notes\n")
    assert world.tessr(policy, "setup", "hooks").code == 0
    world.git(policy, "add", "-A")
    hooked = run_bounded(["git", "commit", "-q", "-m", "the folder's own files"], cwd=policy, env=env,
                         capture_output=True, encoding="utf-8")
    assert hooked.returncode == 0 and not [line for line in hooked.stdout.splitlines() + hooked.stderr.splitlines()
                                           if line.startswith("adopted")], hooked.stdout + hooked.stderr
    listed = world.tessr(policy, "status", "--json").json()
    assert "SPEC-2" not in str(listed), listed


def test_ac25_the_folders_adoption_lists_none_and_adopt_of_one_names_the_rename(world):
    repo = landed_spec(world)
    plan = world.tessr(repo, "adopt", "docs/spec", "--plan")
    assert plan.code == 0 and not [path for path in NEVER if path in plan.out] and NOTES in plan.out, plan.out
    status = world.git(repo, "status", "--porcelain")
    refused = world.tessr(repo, "adopt", "docs/spec/README.md", "--json")
    error = refused.error()
    assert (refused.code, error["code"], error["message"], error["next"]) == (
        1, "E-ADOPT-OUTSIDE",
        "the path is not a candidate document (README.md, index.md, template.md and _template.md are never entries)",
        "rename it, then adopt it there: git mv docs/spec/README.md <new path> && tessr adopt <new path> --plan"), refused.out
    assert world.git(repo, "status", "--porcelain") == status, "the refused adoption wrote"


def test_ac25_a_citation_in_a_readme_is_still_judged(world):
    repo = landed_spec(world)
    write_lf(repo / "docs/spec/README.md", "# Folder notes\n\nSee SPEC-9.\n")
    world.git(repo, "add", "docs/spec/README.md")
    judged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert ("E-CITE-UNKNOWN", "docs/spec/README.md:3:5") in [(error["code"], error["location"])
                                                             for error in errors(judged)], judged.out


def test_ac25_a_templated_readme_is_a_candidate_as_before(world):
    """`{PREFIX}-{n:03}-{title}/README.md` numbers the file: staged and not adopted it is refused, and adopted it
    stays bound."""
    repo = local_repo_with(world, {"docs/reviews/REV-001-first/README.md": "# REV-001 — First\n"}, SPEC + REVIEWS,
                           "reviews", adopt=("docs/reviews",))
    write_lf(repo / "docs/reviews/REV-002-x/README.md", "# REV-002 — X\n")
    world.git(repo, "add", "-A")
    judged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert [(error["code"], error["location"]) for error in errors(judged)] == [
        ("E-ENTRY-UNREGISTERED", "docs/reviews/REV-002-x/README.md")], judged.out
    resolved = world.tessr(repo, "resolve", "REV-1", "--json")
    assert (resolved.code, resolved.json()["state"]) == (0, "bound"), resolved.out


def test_ac25_a_readme_adopted_before_the_rule_stays_bound(world, monkeypatch):
    """A `README.md` a build before this rule adopted, its name not numbered by the template, stays its row's Entry:
    `check` gives it no finding for its name. The earlier build is played by the service with the rule switched
    off for the adoption alone."""
    repo = landed_spec(world)
    for path in (*NEVER[1:], NOTES):
        Path(repo / path).unlink()
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "-m", "the folder's README")
    with monkeypatch.context() as patched:
        patched.setattr(Registry, "never_entry", lambda self, path: False)
        adopted = Service(repo).adopt(["docs/spec/README.md"], False)
    assert [item["id"] for report in adopted["registries"] for item in report["adopted"]] == ["SPEC-2"], adopted
    judged = world.tessr(repo, "check", "--json")
    assert (judged.code, errors(judged)) == (0, []), judged.out
    resolved = world.tessr(repo, "resolve", "SPEC-2", "--json")
    assert (resolved.json()["state"], resolved.json()["path"]) == ("bound", "docs/spec/README.md"), resolved.out


def test_ac25_a_pattern_covering_a_readme_names_the_four_and_the_rename_runs(world):
    """AC-25 (ADR-5.2): with `exclude = ["README.md", "drafts/**"]` landed, `tessr adopt docs/spec/README.md` is refused
    with the four-names message and the rename, never the pattern; the rename to `overview.md` then adopts it; a file
    the pattern covers that is none of the four, `drafts/x.md`, keeps the excluded message and its `next:`."""
    patterned = SPEC.replace('file_name = "{PREFIX}-{n}-{title}.md"\n',
                             'file_name = "{PREFIX}-{n}-{title}.md"\nexclude = ["README.md", "drafts/**"]\n')
    repo = local_repo_with(world, {"docs/spec/SPEC-1-wire.md": "# SPEC-1 — Wire\n\nBody.\n",
                                   "docs/spec/README.md": "# Overview\n\nThe folder.\n",
                                   "docs/spec/drafts/x.md": "# X\n"}, patterned, "patterned", adopt=("docs/spec",))
    readme = world.tessr(repo, "adopt", "docs/spec/README.md", "--json").error()
    assert (readme["code"], readme["message"], readme["next"]) == (
        "E-ADOPT-OUTSIDE",
        "the path is not a candidate document (README.md, index.md, template.md and _template.md are never entries)",
        "rename it, then adopt it there: git mv docs/spec/README.md <new path> && tessr adopt <new path> --plan"), readme
    world.git(repo, "mv", "docs/spec/README.md", "docs/spec/overview.md")
    adopted = world.tessr(repo, "adopt", "docs/spec/overview.md")
    assert adopted.code == 0 and "docs/spec/overview.md" in adopted.out, adopted.out + adopted.err
    draft = world.tessr(repo, "adopt", "docs/spec/drafts/x.md", "--json").error()
    assert (draft["code"], draft["message"], draft["next"]) == (
        "E-ADOPT-OUTSIDE", "the path is not a candidate document (excluded by registries.spec.storage.exclude)",
        "remove its pattern from registries.spec.storage.exclude, and land that change, to adopt it"), draft
