"""A Registry that holds no Entry is redeclared, not relocated (ADR-8.2), and `registry move --plan` previews the
configuration it writes (ADR-26.2.21): AC-342 and AC-345."""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

from support.check import shim
from support.move import relocation_repo
from support.world import FORMS_REGISTRIES, local_repo_with, run_bounded, unhooked, write_lf
from tessr.citations.check import redeclarable, redeclared_keys, tightened_keys
from tessr.registries.adoption import storage_changes

ADR_REGISTRIES = """\
schema = 14

[project]
name = "adopter"

[registries.adr]
prefix = "ADR"
title = "Architecture decision records"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""

DIFF = [
    "--- a/.tessera/registries.toml",
    "+++ b/.tessera/registries.toml",
    "@@ -8,10 +8,11 @@",
    ' prefix = "ADR"',
    ' title = "Architecture decision records"',
    " counter_start = 1",
    "+check_links = false",
    " ",
    " [registries.adr.storage]",
    ' kind = "directory"',
    '-path = "docs/adr"',
    '+path = "technical_docs/adr"',
]
"""The configuration diff the move of the empty `adr` onto `technical_docs/adr` stages, in Local mode, whose
`default_branch` line opens `[project]`, when `006-a.md` holds a link C5 would refuse: the hunk ends on the
`[allocator]` table's first lines, `UNCHANGED_TAIL`."""
UNLINKED_DIFF = [*DIFF[:2], "@@ -11,7 +11,7 @@", *DIFF[DIFF.index(" "):]]
"""The same diff when `006-a.md` holds no link C5 would refuse: no `check_links` line (ADR-26.2.21, AC-342)."""
DEAD_LINKED = "# A\n\nSee [the draft](draft.md).\n"
"""A document whose link C5 would refuse."""
DOCUMENTS = [pytest.param(DEAD_LINKED, DIFF, id="dead-link"), pytest.param("# A\n\nText.\n", UNLINKED_DIFF, id="no-link")]

UNCHANGED_TAIL = [" ", " [allocator]", ' remote = ""']


def state(world, repo: Path) -> tuple[str, str, str]:
    """What a plan must leave as it found it: the working tree's status, the index and every ref."""
    return (world.git(repo, "status", "--porcelain", "--untracked-files=all"), world.git(repo, "ls-files", "--stage"),
            world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)"))


def empty_registry(world, name: str, document: str = "# A\n\nText.\n") -> Path:
    """AC-342's fixture, in Local mode: `adr` declared at `docs/adr`, its Ledger holding no row, and
    `technical_docs/adr/006-a.md` committed, holding `document`."""
    return local_repo_with(world, {"technical_docs/adr/006-a.md": document}, ADR_REGISTRIES, name)


# -- AC-342 ---------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("document", "diff"), DOCUMENTS)
def test_ac342_the_plan_prints_the_configuration_diff_then_no_file_to_move(world, document, diff):
    """AC-342: the diff holds `+check_links = false` only when `006-a.md` holds a link C5 would refuse."""
    repo = empty_registry(world, "plan", document)
    before = state(world, repo)
    planned = world.tessr(repo, "registry", "move", "adr", "--path", "technical_docs/adr", "--plan")
    assert (planned.code, planned.err) == (0, ""), planned.err
    lines = planned.out.splitlines()
    assert lines[:len(diff)] == diff, f"the diff first, the path and check_links by the one rule:\n{planned.out}"
    rest = lines[len(diff):]
    assert rest[:len(UNCHANGED_TAIL)] == UNCHANGED_TAIL, planned.out
    assert rest[len(UNCHANGED_TAIL)] == "no file to move", planned.out
    assert rest[len(UNCHANGED_TAIL) + 1].startswith("configuration: default branch at "), planned.out
    assert len(rest) == len(UNCHANGED_TAIL) + 2, f"the configuration line ends the plan:\n{planned.out}"
    assert state(world, repo) == before, "a plan changes no file, no index entry and no ref"


@pytest.mark.parametrize(("document", "diff"), DOCUMENTS)
def test_ac342_the_move_prints_the_same_diff_then_what_it_staged(world, document, diff):
    repo = empty_registry(world, "apply", document)
    planned = world.tessr(repo, "registry", "move", "adr", "--path", "technical_docs/adr", "--plan")
    moved = world.tessr(repo, "registry", "move", "adr", "--path", "technical_docs/adr")
    assert (moved.code, unhooked(moved.err)) == (0, ""), moved.err
    diff = diff + UNCHANGED_TAIL
    assert moved.out.splitlines() == [*diff, "no file to move", "staged .tessera/registries.toml (not committed)"], \
        moved.out
    assert planned.out.splitlines()[:len(diff)] == diff, "the plan printed the same diff"
    assert world.git(repo, "diff", "--cached", "--name-only") == ".tessera/registries.toml", "the configuration is staged"
    assert world.git(repo, "status", "--porcelain") == "M  .tessera/registries.toml", "staged, not committed"


def test_ac342_nothing_to_move_only_when_nothing_would_change(world):
    repo = empty_registry(world, "nothing")
    before = state(world, repo)
    unchanged = world.tessr(repo, "registry", "move", "adr", "--path", "docs/adr", "--plan")
    assert (unchanged.code, unhooked(unchanged.err)) == (0, ""), unchanged.err
    lines = unchanged.out.splitlines()
    assert lines[0] == "nothing to move" and len(lines) == 2 and lines[1].startswith("configuration: "), unchanged.out
    assert state(world, repo) == before


def test_ac342_a_registry_holding_entries_plans_the_diff_then_one_line_per_move(world):
    repo = relocation_repo(world, "entries")
    planned = world.tessr(repo, "registry", "move", "spec", "--path", "docs/spec", "--plan")
    assert (planned.code, planned.err) == (0, ""), planned.err
    lines = planned.out.splitlines()
    moves = [index for index, line in enumerate(lines) if line.startswith("git mv ")]
    assert lines[0] == "--- a/.tessera/registries.toml" and '+path = "docs/spec"' in lines[:moves[0]], planned.out
    assert [lines[index] for index in moves] == ["git mv spec/PLN-1.md docs/spec/PLN-1.md"], planned.out
    assert "check_links = false" not in planned.out, "a registry holding an Entry is relocated, its links still judged"


# -- AC-345 ---------------------------------------------------------------------------------------------------------

ADR_FILES = {
    "technical_docs/adr/001-a.md": "# A\n\nSee [the missing note](missing.md).\n",
    "technical_docs/adr/002-b.md": "# B\n\nText.\n",
    "technical_docs/adr/README.md": "# Decisions\n\nThe index.\n",
}

CONFIG_REFUSAL = (
    "tessr: error[E-ADOPT-CONFIG]: technical_docs/adr: your working tree's configuration changes "
    "registries.adr.storage.exclude, registries.adr.storage.file_name, registries.adr.storage.path, and an adoption "
    "grants for good; expected the configuration of the default branch, found a change in flight.\n"
    "  next: commit the change to .tessera/registries.toml and push it to origin main, then adopt again: tessr adopt "
    "technical_docs/adr --plan\n")


KEPT = 1
"""The number of the one Entry of `adr` in the fixture holding a Ledger row, its file `docs/adr/ADR-<KEPT>.md`."""


def remote_fixture(world, extra: dict[str, str] | None = None,
                   registries: str = ADR_REGISTRIES) -> tuple[Path, Path]:
    """AC-345's fixture: a remote whose default branch declares `adr` at `docs/adr` (by `registries`) and holds
    `ADR_FILES` (and `extra`), and its clone, converged, `adr`'s Ledger at counter 0 with no row, `docs/adr` a
    folder."""
    remote = world.seeded_remote(registries, {**ADR_FILES, **(extra or {})})
    clone = world.clone(remote, "clone")
    converged = world.tessr(clone, "setup", "converge")
    assert converged.code == 0, converged.out + converged.err
    (clone / "docs/adr").mkdir(parents=True, exist_ok=True)
    return remote, clone


def refs(world, repo: Path) -> str:
    return world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/")


def redeclared(world, clone: Path) -> None:
    """The move of the empty `adr` onto `technical_docs/adr`, then `setup detect adr`, both in the working tree."""
    moved = world.tessr(clone, "registry", "move", "adr", "--path", "technical_docs/adr")
    assert moved.code == 0, moved.out + moved.err
    detected = world.tessr(clone, "setup", "detect", "adr")
    assert detected.code == 0, detected.out + detected.err


def test_ac345_an_empty_registry_moves_onto_its_documents_and_lands_in_one_commit(world, tmp_path):
    remote, clone = remote_fixture(world)
    ledgers = world.remote_refs(remote)
    moved = world.tessr(clone, "registry", "move", "adr", "--path", "technical_docs/adr")
    assert moved.code == 0, moved.out + moved.err
    staged = tomllib.loads(world.git(clone, "show", ":.tessera/registries.toml"))["registries"]["adr"]
    assert (staged["storage"]["path"], staged["check_links"]) == ("technical_docs/adr", False), staged
    assert not (clone / "docs/adr").exists(), "the old storage folder, holding no file, is removed"
    detected = world.tessr(clone, "setup", "detect", "adr")
    assert detected.code == 0, detected.out + detected.err
    written = tomllib.loads((clone / ".tessera/registries.toml").read_text("utf-8"))["registries"]["adr"]["storage"]
    assert (written["file_name"], written["exclude"]) == ("{n:03}-{title}.md", ["README.md"]), written
    world.git(clone, "add", ".tessera/registries.toml")
    judged = world.tessr(clone, "check", "--tree", "staged", "--verbose")
    assert "configuration: staged (redeclares adr)" in judged.out.splitlines(), judged.out
    assert "E-CHECK-" not in judged.out + judged.err, "judged by its own configuration, past C1"
    env = {**world.env, **shim(tmp_path)}
    assert world.tessr(clone, "setup", "hooks").code == 0
    committed = run_bounded(["git", "commit", "-m", "Move adr onto its documents"], cwd=clone, env=env,
                            capture_output=True, encoding="utf-8")
    assert committed.returncode == 0, committed.stdout + committed.stderr
    landed = world.tessr(clone, "check", "--tree", "HEAD", "--verbose")
    assert "configuration: commit (redeclares adr)" in landed.out.splitlines(), landed.out
    assert world.remote_refs(remote) == ledgers, "the commit writes no Ledger"


def test_ac345_adopt_waits_for_the_configuration_in_flight(world):
    remote, clone = remote_fixture(world)
    redeclared(world, clone)
    ledgers, remote_ledgers = refs(world, clone), world.remote_refs(remote)
    for plan in ((), ("--plan",)):
        refused = world.tessr(clone, "adopt", "technical_docs/adr", *plan)
        assert (refused.code, refused.out, refused.err) == (1, "", CONFIG_REFUSAL), (plan, refused.err)
    assert (refs(world, clone), world.remote_refs(remote)) == (ledgers, remote_ledgers), "no Ledger is written"
    world.git(clone, "commit", "-q", "--no-verify", "-a", "-m", "Move adr onto its documents")
    pushed = world.tessr(clone, "adopt", "technical_docs/adr")
    assert pushed.code == 1 and pushed.err.endswith(
        "  next: push the commit that changes .tessera/registries.toml to origin main, then adopt again: tessr adopt "
        "technical_docs/adr --plan\n"), pushed.err


NEW_DOCUMENT = "technical_docs/adr/003-c.md"
IN_FLIGHT_ROUTE = ("git restore --staged -- technical_docs/adr/003-c.md && git commit -m \"Change the storage of adr\" && "
                   "git push origin main && tessr adopt technical_docs/adr/003-c.md --plan")
"""The `next:` of the new document's `E-ENTRY-UNREGISTERED` while the redeclaration of `adr` is staged with it (AC-345,
ADR-8.2): the change lands without the file, then the file's adoption is planned, the plan ending on its apply
(ADR-26.2.24.7)."""
APPLY = f"tessr adopt {NEW_DOCUMENT}"
"""The `next:` the route's adoption plan ends on."""


def applied(world, clone: Path, env: dict[str, str], route) -> str:
    """The route's output ends on the plan's apply line; that line, run as printed, adopts the document: its output."""
    assert route.stdout.splitlines()[-1] == f"next: {APPLY}", route.stdout
    ran = run_bounded(["sh", "-c", APPLY], cwd=clone, env=env, capture_output=True, encoding="utf-8")
    assert ran.returncode == 0, ran.stdout + ran.stderr
    return ran.stdout


UNDECIDED = {"technical_docs/adr/notes.md": "# Notes\n"}
"""A document the new template does not number, which the default branch holds: the projection of `adr`'s Ledger, which
has granted no number, then decides nothing, so the Ledger is read as it stands and a new numbered document staged
beside the redeclaration is refused with the route (ADR-8.2); without it the commit passes, and the first convergence
after the landing adopts every document (tests/registries/test_converge_first_grant_numbering.py)."""


def hooked_check(world, clone: Path):
    """`check` as the commit hook runs it: the staged tree, `--changed`, so the documents the default branch already
    held under the old storage, which the commit does not touch, are out of its scope."""
    return world.tessr(clone, "check", "--tree", "staged", "--changed", "--json")


def staged_with_a_new_document(world, clone: Path, policy: bool) -> None:
    """The redeclaration of `adr` and a new `technical_docs/adr/003-c.md`, both staged; with `policy`, the default
    branch's `policy.adopt_on_commit = true`, landed first."""
    if policy:
        config = clone / ".tessera/registries.toml"
        write_lf(config, config.read_text("utf-8") + "\n[policy]\nadopt_on_commit = true\n")
        world.git(clone, "commit", "-q", "-a", "-m", "adopt on commit")
        world.git(clone, "push", "-q", "origin", "main")
    redeclared(world, clone)
    write_lf(clone / NEW_DOCUMENT, "# C\n\nText.\n")
    world.git(clone, "add", "-A")


@pytest.mark.parametrize("policy", [False, True], ids=["policy-absent", "adopt-on-commit"])
def test_ac345_a_new_document_beside_the_redeclaration_names_the_order_that_passes(world, tmp_path, policy):
    """That commit is refused `E-ENTRY-UNREGISTERED` at the new document, its `next:` the route that lands the
    redeclaration without it and then adopts it; run as printed, through the commit hook, every command of it passes,
    the redeclaration lands on the remote and the document is adopted."""
    remote, clone = remote_fixture(world, UNDECIDED)
    staged_with_a_new_document(world, clone, policy)
    env = {**world.env, **shim(tmp_path)}
    assert world.tessr(clone, "setup", "hooks").code == 0
    refused = run_bounded(["git", "commit", "-m", "Move adr with a new document"], cwd=clone, env=env,
                          capture_output=True, encoding="utf-8")
    assert refused.returncode == 1, refused.stdout + refused.stderr
    findings = hooked_check(world, clone).json()["errors"]
    assert [(error["code"], error["location"], error["next"]) for error in findings] == [
        ("E-ENTRY-UNREGISTERED", NEW_DOCUMENT, IN_FLIGHT_ROUTE)], findings
    assert f"  next: {IN_FLIGHT_ROUTE}\n" in refused.stdout + refused.stderr, refused.stdout + refused.stderr

    route = run_bounded(["sh", "-c", IN_FLIGHT_ROUTE], cwd=clone, env=env, capture_output=True, encoding="utf-8")
    assert route.returncode == 0, route.stdout + route.stderr
    assert world.git(clone, "rev-parse", "HEAD") == world.git(remote, "rev-parse", "main"), "the redeclaration landed"
    landed = tomllib.loads(world.git(remote, "show", "main:.tessera/registries.toml"))["registries"]["adr"]
    assert landed["storage"]["path"] == "technical_docs/adr", landed
    adopted = applied(world, clone, env, route)
    assert "adopted ADR-" in adopted and NEW_DOCUMENT in adopted, adopted
    resolved = world.tessr(clone, "resolve", "ADR-3", "--json")
    assert resolved.code == 0 and resolved.json()["path"] == NEW_DOCUMENT, resolved.out + resolved.err


def test_a_document_an_exclude_in_flight_leaves_out_is_landed_out_and_never_adopted(world, tmp_path):
    """ADR-26.2.24.7: the staged configuration adds an `exclude` covering a new document staged beside it. Once that
    change lands, the document is no candidate and `tessr adopt` would refuse it, so the route ends at the landing,
    and the message says nothing of an adoption. Run as printed, every command passes, and the staged tree then
    gives the document no finding."""
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — One\n\nBody.\n"}, FORMS_REGISTRIES, "excluding",
                           adopt=("docs/dec",))
    config = repo / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8").replace('path = "docs/dec"\n', 'path = "docs/dec"\nexclude = ["draft.md"]\n'))
    write_lf(repo / "docs/dec/draft.md", "# Draft\n\nNot a record yet.\n")
    world.git(repo, "add", "-A")
    route = 'git restore --staged -- docs/dec/draft.md && git commit -m "Change the storage of dec"'
    findings = hooked_check(world, repo).json()["errors"]
    assert [(error["code"], error["location"], error["next"]) for error in findings] == [
        ("E-ENTRY-UNREGISTERED", "docs/dec/draft.md", route)], findings
    assert "adopting it" not in findings[0]["message"], findings[0]
    env = {**world.env, **shim(tmp_path)}
    assert world.tessr(repo, "setup", "hooks").code == 0
    ran = run_bounded(["sh", "-c", route], cwd=repo, env=env, capture_output=True, encoding="utf-8")
    assert ran.returncode == 0, ran.stdout + ran.stderr
    world.git(repo, "add", "docs/dec/draft.md")
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, staged.json()["errors"]) == (0, []), staged.out


def test_ac345_in_local_mode_the_route_holds_no_push(world, tmp_path):
    repo = local_repo_with(world, {**ADR_FILES, **UNDECIDED}, ADR_REGISTRIES, "local")
    (repo / "docs/adr").mkdir(parents=True, exist_ok=True)
    staged_with_a_new_document(world, repo, False)
    route = IN_FLIGHT_ROUTE.replace("git push origin main && ", "")
    findings = hooked_check(world, repo).json()["errors"]
    assert [(error["location"], error["next"]) for error in findings] == [(NEW_DOCUMENT, route)], findings
    env = {**world.env, **shim(tmp_path)}
    assert world.tessr(repo, "setup", "hooks").code == 0
    ran = run_bounded(["sh", "-c", route], cwd=repo, env=env, capture_output=True, encoding="utf-8")
    assert ran.returncode == 0, ran.stdout + ran.stderr
    applied(world, repo, env, ran)
    assert world.tessr(repo, "resolve", "ADR-3", "--json").json()["path"] == NEW_DOCUMENT


def test_ac345_on_another_branch_the_route_lands_the_commit_on_the_default_branch(world):
    remote, clone = remote_fixture(world, UNDECIDED)
    world.git(clone, "checkout", "-q", "-b", "topic")
    staged_with_a_new_document(world, clone, False)
    findings = hooked_check(world, clone).json()["errors"]
    assert [(error["location"], error["next"]) for error in findings] == [(NEW_DOCUMENT, (
        "git restore --staged -- technical_docs/adr/003-c.md && git commit -m \"Change the storage of adr\"; then land "
        "that commit on main (merge or pull request), and adopt again: tessr adopt technical_docs/adr/003-c.md --plan"))], findings


def test_ac345_a_commit_names_the_landing_without_the_document_first(world):
    """The same commit, made with `--no-verify`, judged as CI judges a commit: nothing to unstage, so its `next:` lands
    the storage change without the document first, then adopts it."""
    remote, clone = remote_fixture(world, UNDECIDED)
    staged_with_a_new_document(world, clone, False)
    world.git(clone, "commit", "-q", "--no-verify", "-m", "Move adr with a new document")
    commit = world.git(clone, "rev-parse", "HEAD")
    findings = world.tessr(clone, "check", "--tree", commit, "--json").json()["errors"]
    assert [(error["code"], error["next"]) for error in findings if error["location"] == NEW_DOCUMENT] == [
        ("E-ENTRY-UNREGISTERED", "land the change to registries.adr.storage without technical_docs/adr/003-c.md first, "
                                 "then adopt again: tessr adopt technical_docs/adr/003-c.md --plan")], findings
    held = [error["next"] for error in findings if error["location"] == "technical_docs/adr/001-a.md"]
    assert held and "land the change" not in held[0], \
        f"a document the default branch already holds cannot be left out of the change: {findings}"


def test_ac345_in_local_mode_on_another_branch_the_route_merges_or_cherry_picks(world):
    repo = local_repo_with(world, {**ADR_FILES, **UNDECIDED}, ADR_REGISTRIES, "local-branch")
    (repo / "docs/adr").mkdir(parents=True, exist_ok=True)
    world.git(repo, "checkout", "-q", "-b", "topic")
    staged_with_a_new_document(world, repo, False)
    findings = hooked_check(world, repo).json()["errors"]
    assert [(error["location"], error["next"]) for error in findings] == [(NEW_DOCUMENT, (
        "git restore --staged -- technical_docs/adr/003-c.md && git commit -m \"Change the storage of adr\"; then land "
        "that commit on main (merge or cherry-pick), and adopt again: tessr adopt technical_docs/adr/003-c.md --plan"))], findings


def test_ac345_several_new_documents_go_into_one_restore_and_one_adoption(world):
    remote, clone = remote_fixture(world, UNDECIDED)
    staged_with_a_new_document(world, clone, False)
    write_lf(clone / "technical_docs/adr/004-d.md", "# D\n\nText.\n")
    world.git(clone, "add", "-A")
    findings = hooked_check(world, clone).json()["errors"]
    route = ("git restore --staged -- technical_docs/adr/003-c.md technical_docs/adr/004-d.md && git commit -m "
             "\"Change the storage of adr\" && git push origin main && tessr adopt technical_docs/adr/003-c.md "
             "technical_docs/adr/004-d.md --plan")
    assert [(error["location"], error["next"]) for error in findings] == [
        (NEW_DOCUMENT, route), ("technical_docs/adr/004-d.md", route)], findings


def test_ac345_a_redeclaration_with_an_exclusion_is_named_a_redeclaration(world):
    """The redeclaration of `adr` with `citations.exclude` changed too is refused `E-CHECK-DECLARE`, its message
    naming it as the stamp does, `redeclares adr`, never `declares adr`; its `next:` names the exclusion first (AC-343)."""
    _, clone = remote_fixture(world)
    redeclared(world, clone)
    registries = clone / ".tessera/registries.toml"
    write_lf(registries, registries.read_text("utf-8").replace("\n[allocator]\n",
                                                               '\n[citations]\nexclude = ["scripts/**"]\n\n[allocator]\n'))
    refused = world.tessr(clone, "check", "--json")
    errors = refused.json()["errors"]
    assert (refused.code, [error["code"] for error in errors]) == (1, ["E-CHECK-DECLARE"]), refused.out
    assert errors[0]["message"] == "the judged tree redeclares adr and also changes citations.exclude", errors[0]
    assert errors[0]["next"] == ("commit the change to citations.exclude alone and push it to origin main, then commit "
                                 "the redeclaration of adr and push it"), errors[0]
    printed = world.tessr(clone, "check")
    assert "declares adr" not in printed.err.replace("redeclares adr", ""), printed.err


def test_ac345_once_landed_adopt_numbers_the_documents_and_check_judges_no_link(world):
    remote, clone = remote_fixture(world)
    redeclared(world, clone)
    world.git(clone, "add", ".tessera/registries.toml")
    world.git(clone, "commit", "-q", "-m", "Move adr onto its documents")
    world.git(clone, "push", "-q", "origin", "main")
    adopted = world.tessr(clone, "adopt", "technical_docs/adr")
    assert adopted.code == 0, adopted.out + adopted.err
    lines = adopted.out.splitlines()
    assert lines == ["adopted ADR-1\ttechnical_docs/adr/001-a.md\t(at convergence)",
                     "adopted ADR-2\ttechnical_docs/adr/002-b.md\t(at convergence)"], adopted.out
    assert "README.md" not in adopted.out
    checked = world.tessr(clone, "check", "--json")
    findings = [(error["code"], error["location"]) for error in checked.json()["errors"]]
    assert not [item for item in findings if item[0] == "E-LINK-TARGET" and item[1].startswith("technical_docs/adr")], \
        findings


def test_ac345_the_same_commit_on_a_registry_holding_a_row_is_a_relocation_refused(world):
    kept = f"docs/adr/ADR-{KEPT}.md"
    remote, clone = remote_fixture(world, {kept: "# A kept decision\n\nText.\n"})
    held = world.tessr(clone, "resolve", "ADR-1", "--json")
    assert (held.code, held.json()["state"]) == (0, "bound"), "the Ledger's initialisation records ADR-1"
    path = clone / ".tessera/registries.toml"
    text = path.read_text("utf-8")
    write_lf(path, text.replace('counter_start = 1\n', 'counter_start = 1\ncheck_links = false\n', 1).replace(
        'path = "docs/adr"\n', 'path = "technical_docs/adr"\nfile_name = "{n:03}-{title}.md"\n'
                               'exclude = ["README.md"]\n'))
    world.git(clone, "mv", kept, "technical_docs/adr/003-kept.md")
    world.git(clone, "add", ".tessera/registries.toml")
    refused = hooked_check(world, clone)
    payload = refused.json()
    assert (refused.code, [error["code"] for error in payload["errors"]]) == (1, ["E-CHECK-RELOCATE"]), refused.out
    assert "registries.adr.check_links" in payload["errors"][0]["message"], payload["errors"][0]


# -- the rules under AC-345, each on its own --------------------------------------------------------------------------

def plain(text: str) -> dict:
    return {".tessera/registries.toml": tomllib.loads(text)}


MOVED = ADR_REGISTRIES.replace('path = "docs/adr"', 'path = "technical_docs/adr"')


class Head:
    """A Ledger head as `redeclared_keys` reads it: its rows alone."""

    def __init__(self, rows: int):
        self.rows = tuple(range(rows))


def test_a_registry_is_redeclared_only_while_its_ledger_holds_no_row():
    desired, judged = plain(ADR_REGISTRIES), plain(MOVED)
    assert redeclared_keys(desired, judged, [], {}) == ["adr"], "no Ledger in the view"
    assert redeclared_keys(desired, judged, [], {"adr": None}) == ["adr"], "an absent Ledger"
    assert redeclared_keys(desired, judged, [], {"adr": Head(0)}) == ["adr"], "a Ledger with no row"
    assert redeclared_keys(desired, judged, [], {"adr": Head(1)}) == [], "a Ledger with a row: a relocation"


def test_a_redeclaration_keeps_the_key_and_the_prefix():
    desired = plain(ADR_REGISTRIES)
    assert redeclared_keys(desired, plain(MOVED.replace('prefix = "ADR"', 'prefix = "DEC"')), [], {}) == []
    assert redeclared_keys(desired, plain(MOVED.replace("[registries.adr", "[registries.dec")), [], {}) == []


def test_a_redeclaration_is_a_change_of_storage_forms_shape_or_check_links():
    desired = plain(ADR_REGISTRIES)
    changed = {
        "storage": MOVED,
        "document": ADR_REGISTRIES + '\n[registries.adr.document]\nkind = "markdown"\n',
        "shape": ADR_REGISTRIES + "\n[registries.adr.shape]\nmax_lines = 9\n",
        "check_links": ADR_REGISTRIES.replace("counter_start = 1\n", "counter_start = 1\ncheck_links = false\n"),
    }
    for name, text in changed.items():
        assert redeclared_keys(desired, plain(text), [], {}) == ["adr"], name
    kept = {
        "the title": ADR_REGISTRIES.replace('title = "Architecture', 'title = "All the'),
        "counter_start": ADR_REGISTRIES.replace("counter_start = 1", "counter_start = 5"),
        "nothing": ADR_REGISTRIES,
    }
    for name, text in kept.items():
        assert redeclared_keys(desired, plain(text), [], {}) == [], name


def test_a_tightening_alone_is_no_redeclaration():
    loose = ADR_REGISTRIES.replace("counter_start = 1\n", "counter_start = 1\ncheck_links = false\n")
    desired, judged = plain(loose), plain(ADR_REGISTRIES)
    tight = tightened_keys(desired, judged)
    assert tight == [("registries", "adr", "check_links")], tight
    assert redeclared_keys(desired, judged, tight, {}) == [], "check_links false to true rides as a tightening"
    assert redeclared_keys(desired, judged, [], {}) == ["adr"], "the same change, read as no tightening"


def test_redeclarable_names_a_whole_table_or_a_key_under_it():
    assert redeclarable("registries.adr.storage", ["adr"])
    assert redeclarable("registries.adr.storage.path", ["adr"])
    assert redeclarable("registries.adr.check_links", ["adr"])
    assert not redeclarable("registries.adr.storagex", ["adr"])
    assert not redeclarable("registries.adr.counter_start", ["adr"])
    assert not redeclarable("registries.adrx.storage.path", ["adr"])
    assert not redeclarable("registries.dec.storage.path", ["adr"])


def staged_check(world, repo: Path, text: str):
    write_lf(repo / ".tessera/registries.toml", text)
    world.git(repo, "add", ".tessera/registries.toml")
    return hooked_check(world, repo)


TWO_REGISTRIES = ADR_REGISTRIES + """
[registries.spec]
prefix = "SPEC"
title = "Specifications"
counter_start = 1

[registries.spec.storage]
kind = "directory"
path = "docs/spec"
"""


def test_a_redeclaration_lands_alone(world):
    repo = local_repo_with(world, {"docs/spec/SPEC-1.md": "# Spec\n\nText.\n"}, TWO_REGISTRIES, "alone")
    text = (repo / ".tessera/registries.toml").read_text("utf-8")
    moved = text.replace('path = "docs/adr"', 'path = "technical_docs/adr"')
    beside = {
        "a relocation of a Registry holding an Entry": (moved.replace('path = "docs/spec"', 'path = "spec"'),
                                                         "registries.spec.storage.path"),
        "another key of the redeclared Registry": (moved.replace("counter_start = 1", "counter_start = 3", 1),
                                                   "registries.adr.counter_start"),
    }
    for name, (changed, what) in beside.items():
        refused = staged_check(world, repo, changed)
        payload = refused.json()
        assert (refused.code, [error["code"] for error in payload["errors"]]) == (1, ["E-CHECK-DECLARE"]), \
            f"{name}: {refused.out}"
        assert payload["errors"][0]["message"].endswith(f"and also changes {what}"), (name, payload["errors"][0])
    alone = staged_check(world, repo, moved)
    assert alone.json()["configuration"]["redeclares"] == ["adr"], alone.out


def moved_registry(world, name: str, files: dict[str, str], registries: str = ADR_REGISTRIES):
    repo = local_repo_with(world, files, registries, name)
    moved = world.tessr(repo, "registry", "move", "adr", "--path", "technical_docs/adr", "--json")
    assert moved.code == 0, moved.out + moved.err
    return repo, moved.json()


def test_check_links_is_written_only_for_an_empty_registry_moved_onto_markdown(world):
    _, onto_nothing = moved_registry(world, "no-markdown", {"technical_docs/adr/notes.txt": "plain\n"})
    assert "check_links" not in onto_nothing["diff"], "a folder holding no markdown file"
    already = ADR_REGISTRIES.replace("counter_start = 1\n", "counter_start = 1\ncheck_links = false\n")
    _, unchanged = moved_registry(world, "already", {"technical_docs/adr/001-a.md": "# A\n"}, already)
    assert "check_links" not in unchanged["diff"], "a Registry that already judges no link"
    _, unlinked = moved_registry(world, "unlinked", {"technical_docs/adr/001-a.md": "# A\n"})
    assert "check_links" not in unlinked["diff"], "no link C5 would refuse (ADR-26.2.21)"
    _, written = moved_registry(world, "written", {"technical_docs/adr/001-a.md": DEAD_LINKED})
    assert "+check_links = false" in written["diff"].splitlines(), written["diff"]
    repo = local_repo_with(world, {f"docs/adr/ADR-{KEPT}.md": "# A decision\n", "technical_docs/adr/notes.md": "# N\n"},
                           ADR_REGISTRIES, "holding")
    held = world.tessr(repo, "registry", "move", "adr", "--path", "technical_docs/adr", "--json")
    assert held.code == 0, held.out + held.err
    assert "check_links" not in held.json()["diff"] and held.json()["removed"] is None, \
        "a Registry holding an Entry is relocated: its links stay judged and its folder moves with it"


def test_the_old_storage_folder_is_removed_only_when_it_holds_no_file(world):
    repo = local_repo_with(world, {"technical_docs/adr/001-a.md": "# A\n"}, ADR_REGISTRIES, "kept")
    (repo / "docs/adr/drafts").mkdir(parents=True)
    write_lf(repo / "docs/adr/drafts/idea.txt", "an untracked idea\n")
    moved = world.tessr(repo, "registry", "move", "adr", "--path", "technical_docs/adr", "--json")
    assert (moved.code, moved.json()["removed"]) == (0, None), moved.out + moved.err
    assert (repo / "docs/adr/drafts/idea.txt").is_file()
    repo = local_repo_with(world, {"technical_docs/adr/001-a.md": "# A\n"}, ADR_REGISTRIES, "emptied")
    (repo / "docs/adr/a/b").mkdir(parents=True)
    moved = world.tessr(repo, "registry", "move", "adr", "--path", "technical_docs/adr", "--json")
    assert (moved.code, moved.json()["removed"]) == (0, "docs/adr"), moved.out + moved.err
    assert not (repo / "docs").exists(), "the folder, its empty folders and its emptied parents"
    planned = local_repo_with(world, {"technical_docs/adr/001-a.md": "# A\n"}, ADR_REGISTRIES, "planned")
    (planned / "docs/adr").mkdir(parents=True, exist_ok=True)
    plan = world.tessr(planned, "registry", "move", "adr", "--path", "technical_docs/adr", "--plan", "--json")
    assert (plan.json()["removed"], (planned / "docs/adr").is_dir()) == ("docs/adr", True), "a plan removes nothing"


def test_a_second_move_adds_to_a_redeclaration_in_flight(world):
    repo = local_repo_with(world, {"decisions/002-b.md": "# B\n"}, ADR_REGISTRIES, "twice")
    path = repo / ".tessera/registries.toml"
    in_flight = path.read_text("utf-8").replace("counter_start = 1\n", "counter_start = 1\ncheck_links = false\n") \
        .replace('path = "docs/adr"', 'path = "elsewhere"')
    write_lf(path, in_flight.replace("counter_start = 1", "counter_start = 2"))
    mixed = world.tessr(repo, "registry", "move", "adr", "--path", "decisions")
    assert mixed.code == 1 and "error[E-REWRITE-DIRTY]: .tessera/registries.toml" in mixed.err, \
        f"a change beside the redeclaration is the user's own: {mixed.err}"
    write_lf(path, in_flight)
    again = world.tessr(repo, "registry", "move", "adr", "--path", "decisions")
    assert again.code == 0, again.out + again.err
    registry = tomllib.loads(world.git(repo, "show", ":.tessera/registries.toml"))["registries"]["adr"]
    assert (registry["storage"]["path"], registry["check_links"]) == ("decisions", False), registry


def test_storage_changes_names_each_differing_key_of_the_registries_named():
    desired = tomllib.loads(ADR_REGISTRIES + TWO_REGISTRIES[len(ADR_REGISTRIES):])
    worktree = tomllib.loads(TWO_REGISTRIES.replace('path = "docs/adr"\n', 'path = "x"\nexclude = ["README.md"]\n')
                             .replace('path = "docs/spec"', 'path = "y"'))
    assert storage_changes(desired, worktree, ["adr"]) == [
        "registries.adr.storage.exclude", "registries.adr.storage.path"]
    assert storage_changes(desired, worktree, ["adr", "spec"])[-1] == "registries.spec.storage.path"
    assert storage_changes(desired, desired, ["adr", "spec"]) == []
    assert storage_changes(desired, {}, ["adr"]) == ["registries.adr.storage.kind", "registries.adr.storage.path"]


def test_adopt_names_the_landing_of_the_change_in_flight(world):
    repo = local_repo_with(world, {"docs/adr/README.md": "# Index\n"}, ADR_REGISTRIES, "local")
    path = repo / ".tessera/registries.toml"
    write_lf(path, path.read_text("utf-8").replace('path = "docs/adr"\n', 'path = "docs/adr"\nexclude = ["README.md"]\n'))
    refused = world.tessr(repo, "adopt", "docs/adr/README.md")
    assert refused.code == 1 and refused.err.endswith(
        "registries.adr.storage.exclude, and an adoption grants for good; expected the configuration of the default "
        "branch, found a change in flight.\n  next: commit the change to .tessera/registries.toml, then adopt again: tessr adopt "
        "docs/adr/README.md --plan\n"), refused.err
    world.git(repo, "checkout", "-q", "-b", "side")
    refused = world.tessr(repo, "adopt", "docs/adr")
    assert refused.err.endswith("  next: commit the change to .tessera/registries.toml and land it on main (merge or "
                                "cherry-pick), then adopt again: tessr adopt docs/adr --plan\n"), refused.err
    world.git(repo, "commit", "-q", "--no-verify", "-am", "exclude the index")
    refused = world.tessr(repo, "adopt", "docs/adr")
    assert refused.err.endswith("  next: land the commit that changes .tessera/registries.toml on main (merge or "
                                "cherry-pick), then adopt again: tessr adopt docs/adr --plan\n"), refused.err
    elsewhere = world.tessr(repo, "adopt", "docs/other.md")
    assert "E-ADOPT-CONFIG" not in elsewhere.err, "a path no changed Registry holds"


def test_a_form_change_of_an_empty_registry_rides_in_its_redeclaration(world):
    repo = local_repo_with(world, {"docs/spec/SPEC-1.md": "# Spec\n\nText.\n"}, TWO_REGISTRIES, "form")
    text = (repo / ".tessera/registries.toml").read_text("utf-8")
    both = text.replace('path = "docs/adr"', 'path = "technical_docs/adr"') + \
        '\n[registries.adr.document]\nkind = "markdown"\n\n[[registries.adr.document.labels]]\non = "heading"\n' \
        'shape = "number"\nsyntax = "{label} "\n'
    judged = staged_check(world, repo, both)
    assert judged.json().get("configuration", {}).get("redeclares") == ["adr"], judged.out + judged.err


def test_a_registry_holding_a_row_keeps_its_empty_folder(world):
    kept = f"docs/adr/ADR-{KEPT}.md"
    repo = local_repo_with(world, {kept: "# A decision\n"}, ADR_REGISTRIES, "retired")
    retired = world.tessr(repo, "retire", "--now", f"ADR-{KEPT}", "--force")
    assert retired.code == 0, retired.out + retired.err
    world.git(repo, "rm", "-q", kept)
    world.git(repo, "commit", "-q", "--no-verify", "-m", "drop the retired file")
    (repo / "docs/adr").mkdir(parents=True, exist_ok=True)
    moved = world.tessr(repo, "registry", "move", "adr", "--path", "elsewhere", "--json")
    assert (moved.code, moved.json()["removed"]) == (0, None), moved.out + moved.err
    assert (repo / "docs/adr").is_dir(), "only a Registry that holds no Entry leaves its folder behind removed"


# -- one check_links rule (ADR-26.2.21): the move of a Registry with no entry --------------------------------------------

def moved_table(repo: Path) -> dict:
    return tomllib.loads((repo / ".tessera/registries.toml").read_text("utf-8"))["registries"]["adr"]


@pytest.mark.parametrize(("document", "expected"), [(DEAD_LINKED, False), ("# A\n\n[b](007-b.md)\n", None)],
                         ids=["dead-link", "link-to-an-untracked-file"])
def test_the_move_onto_a_folder_holding_only_untracked_markdown_files_judges_their_links(world, document, expected):
    """The rule reads the working tree: an untracked file's dead link writes the line; its link to another untracked
    document of the folder lands, as C5 lands it on the working tree (ADR-26.2.17), and writes none."""
    repo = local_repo_with(world, {"README.md": "# Repo\n"}, ADR_REGISTRIES, "untracked")
    (repo / "technical_docs/adr").mkdir(parents=True)
    write_lf(repo / "technical_docs/adr/006-a.md", document)
    write_lf(repo / "technical_docs/adr/007-b.md", "# B\n")
    moved = world.tessr(repo, "registry", "move", "adr", "--path", "technical_docs/adr")
    assert moved.code == 0, moved.out + moved.err
    assert moved_table(repo).get("check_links") is expected, (repo / ".tessera/registries.toml").read_text("utf-8")


def test_a_dead_link_in_a_record_writes_no_check_links_line(world):
    """C5 never judges a record's links (UGD-7.1), so a dead link written in one is no link C5 would refuse, and the
    move writes no `check_links` line for it (ADR-26.2.21)."""
    recorded = ADR_REGISTRIES.replace("[registries.adr]\n", '[citations]\nhistory = ["technical_docs/adr/006-a.md"]\n\n'
                                      "[registries.adr]\n", 1)
    assert recorded != ADR_REGISTRIES
    repo, moved = moved_registry(world, "recorded", {"technical_docs/adr/006-a.md": DEAD_LINKED}, recorded)
    assert "check_links" not in moved["diff"] and "check_links" not in moved_table(repo), moved["diff"]


def test_the_move_onto_a_folder_holding_no_markdown_file_writes_no_check_links_line(world):
    repo = local_repo_with(world, {"technical_docs/adr/notes.txt": "text\n"}, ADR_REGISTRIES, "nomarkdown")
    moved = world.tessr(repo, "registry", "move", "adr", "--path", "technical_docs/adr")
    assert moved.code == 0, moved.out + moved.err
    assert "check_links" not in moved_table(repo), (repo / ".tessera/registries.toml").read_text("utf-8")


# -- AC-345 as amended: the move leaves the old folder's files, the hook adopts nothing a change in flight numbers -----

DRAFT = "docs/adr/draft.md"
STAYS = f"stays: {DRAFT} (no entry: adopt it where its registry is, or move it yourself)"


def test_ac345_the_move_of_an_empty_registry_leaves_an_unadopted_file_where_it_is(world):
    _, clone = remote_fixture(world, {DRAFT: "# A draft\n\nText.\n"})
    status = world.tessr(clone, "status", "--json")
    assert [(reg["registry"], reg["counter"]) for reg in status.json()["registries"]] == [("adr", 0)], \
        f"the fixture's adr holds no entry:\n{status.out}"
    for plan in (("--plan",), ()):
        moved = world.tessr(clone, "registry", "move", "adr", "--path", "technical_docs/adr", *plan)
        assert (moved.code, unhooked(moved.err)) == (0, ""), f"{plan}: never refused E-MIGRATE-STATE:\n{moved.out}{moved.err}"
        lines = moved.out.splitlines()
        assert "no file to move" in lines and not [line for line in lines if line.startswith("git mv ")], \
            f"{plan}: moves no file:\n{moved.out}"
        assert STAYS in lines, f"{plan}: lists the file it leaves:\n{moved.out}"
        assert f"{DRAFT} stays (untracked)" not in lines, f"{plan}: one line per file:\n{moved.out}"
    assert (clone / DRAFT).is_file(), "the file stays where it is"
    assert world.git(clone, "ls-files", "--", DRAFT) == DRAFT, "still tracked at its path"
    assert (clone / "docs/adr").is_dir(), "a folder holding a file is kept"
    staged = tomllib.loads(world.git(clone, "show", ":.tessera/registries.toml"))["registries"]["adr"]
    assert staged["storage"]["path"] == "technical_docs/adr", staged
    assert world.git(clone, "diff", "--cached", "--name-only") == ".tessera/registries.toml", \
        "the configuration alone is staged"


def test_ac345_the_move_of_an_empty_registry_lists_every_file_of_the_old_folder_tracked_or_not(world):
    _, clone = remote_fixture(world, {DRAFT: "# A draft\n", "docs/adr/figure.txt": "a figure\n"})
    write_lf(clone / "docs/adr/later.md", "# Later\n")
    moved = world.tessr(clone, "registry", "move", "adr", "--path", "technical_docs/adr", "--json")
    assert moved.code == 0, moved.out + moved.err
    payload = moved.json()
    assert payload["stays"] == ["docs/adr/draft.md", "docs/adr/figure.txt", "docs/adr/later.md"], payload
    assert (payload["moves"], payload["untracked"], payload["removed"]) == ([], [], None), payload


def test_a_template_change_of_an_empty_registry_leaves_its_files_and_lists_none(world):
    """`stays:` lists the files a move leaves behind: a template changed in place leaves no folder, so it lists none,
    and moves none, there being no Entry to rename."""
    _, clone = remote_fixture(world, {DRAFT: "# A draft\n"})
    renamed = world.tessr(clone, "registry", "move", "adr", "--template", "{n:03}-{title}.md", "--json")
    assert renamed.code == 0, renamed.out + renamed.err
    assert (renamed.json()["stays"], renamed.json()["moves"]) == ([], []), renamed.out
    assert (clone / DRAFT).is_file()


def test_ac345_a_registry_holding_an_entry_still_refuses_an_unadopted_file(world):
    kept = f"docs/adr/ADR-{KEPT}.md"
    repo = local_repo_with(world, {kept: "# A decision\n"}, ADR_REGISTRIES, "held")
    write_lf(repo / "docs/adr/draft.md", "# A draft\n")
    world.git(repo, "add", "docs/adr/draft.md")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "a draft")
    refused = world.tessr(repo, "registry", "move", "adr", "--path", "elsewhere")
    assert refused.code == 1 and "error[E-MIGRATE-STATE]: adr" in refused.err, \
        f"only a Registry with no entry leaves its files behind:\n{refused.out}{refused.err}"


POLICY = ADR_REGISTRIES + "\n[policy]\nadopt_on_commit = true\n"
NEW = "technical_docs/adr/003-c.md"
WITHHELD = "withheld\t{path}\t(the commit changes registries.adr.storage; adopt it once the change lands)"


def test_ac345_the_hook_adopts_nothing_a_storage_change_in_flight_would_number(world, tmp_path):
    remote, clone = remote_fixture(world, registries=POLICY)
    assert world.tessr(clone, "setup", "hooks").code == 0
    redeclared(world, clone)
    write_lf(clone / NEW, "# C\n\nText.\n")
    world.git(clone, "add", ".tessera/registries.toml", NEW)
    ledgers, remote_ledgers = refs(world, clone), world.remote_refs(remote)
    env = {**world.env, **shim(tmp_path)}
    committed = run_bounded(["git", "commit", "-m", "Move adr onto its documents"], cwd=clone, env=env,
                            capture_output=True, encoding="utf-8")
    printed = committed.stdout + committed.stderr
    assert WITHHELD.format(path=NEW) in printed.splitlines(), printed
    withheld = sorted(line for line in printed.splitlines() if line.startswith("withheld\t"))
    assert withheld == [WITHHELD.format(path=f"technical_docs/adr/{name}") for name in ("001-a.md", "002-b.md",
                                                                                         "003-c.md")], \
        f"every candidate of the redeclared adr, README.md excluded by the staged configuration:\n{printed}"
    assert "adopted" not in printed, printed
    assert (refs(world, clone), world.remote_refs(remote)) == (ledgers, remote_ledgers), "no Ledger ref moves"


def test_the_hook_withholds_the_candidates_the_default_branch_gives_a_registry_in_flight(world, tmp_path):
    """A candidate the Desired state's storage gives the Registry is withheld too: here `docs/adr/later.md`, while
    the commit moves `adr` to another folder."""
    remote, clone = remote_fixture(world, registries=POLICY)
    assert world.tessr(clone, "setup", "hooks").code == 0
    moved = world.tessr(clone, "registry", "move", "adr", "--path", "technical_docs/adr")
    assert moved.code == 0, moved.out + moved.err
    (clone / "docs/adr").mkdir(parents=True, exist_ok=True)
    write_lf(clone / "docs/adr/later.md", "# Later\n")
    world.git(clone, "add", "docs/adr/later.md")
    ledgers = world.remote_refs(remote)
    env = {**world.env, **shim(tmp_path)}
    committed = run_bounded(["git", "commit", "-m", "Move adr"], cwd=clone, env=env, capture_output=True,
                            encoding="utf-8")
    printed = (committed.stdout + committed.stderr).splitlines()
    assert WITHHELD.format(path="docs/adr/later.md") in printed, printed
    assert world.remote_refs(remote) == ledgers, "no Ledger ref moves"


NUMBER = 7
"""The number a new file of `adr` states in the commit the hook adopts."""


def test_the_hook_withholds_while_the_staged_configuration_does_not_validate(world, tmp_path):
    """A staged configuration that changes `adr`'s storage and does not validate gives no candidate of its own, and
    the Desired state's still wait: `check` refuses the commit for the configuration."""
    remote, clone = remote_fixture(world, registries=POLICY)
    assert world.tessr(clone, "setup", "hooks").code == 0
    (clone / "docs/adr").mkdir(parents=True, exist_ok=True)
    write_lf(clone / "docs/adr/later.md", "# Later\n")
    path = clone / ".tessera/registries.toml"
    write_lf(path, path.read_text("utf-8").replace('path = "docs/adr"', 'path = "technical_docs/adr"\nunknown = 1'))
    world.git(clone, "add", "docs/adr/later.md", ".tessera/registries.toml")
    ledgers = world.remote_refs(remote)
    env = {**world.env, **shim(tmp_path)}
    committed = run_bounded(["git", "commit", "-m", "Move adr"], cwd=clone, env=env, capture_output=True,
                            encoding="utf-8")
    printed = (committed.stdout + committed.stderr).splitlines()
    assert committed.returncode != 0 and WITHHELD.format(path="docs/adr/later.md") in printed, printed
    assert world.remote_refs(remote) == ledgers, "no Ledger ref moves"


def test_the_hook_still_adopts_a_registry_whose_storage_the_commit_leaves(world, tmp_path):
    """Only the Registry whose `storage` the commit changes waits: with the configuration unchanged, the hook adopts
    a new file as before."""
    remote, clone = remote_fixture(world, registries=POLICY)
    assert world.tessr(clone, "setup", "hooks").code == 0
    new = f"docs/adr/ADR-{NUMBER}.md"
    write_lf(clone / new, "# Seven\n")
    world.git(clone, "add", new)
    env = {**world.env, **shim(tmp_path)}
    committed = run_bounded(["git", "commit", "-m", "A decision"], cwd=clone, env=env, capture_output=True,
                            encoding="utf-8")
    printed = committed.stdout + committed.stderr
    assert committed.returncode == 0 and f"adopted ADR-{NUMBER}\t{new}" in printed.splitlines(), printed
    assert "withheld" not in printed, printed


# -- AC-345 as amended on 2026-12-08: the restore names only what the staged tree brings ---------------------------

NOTES = "docs/dec/notes.md"
"""A candidate of `dec` committed on the default branch and never adopted: the default branch holds it, so a storage
change staged alone has nothing of it to unstage (ADR-8.2 as amended on 2026-12-08)."""
EXCLUDE_DRAFT = 'path = "docs/dec"\nexclude = ["draft.md"]\n'
STORAGE_COMMIT = 'git commit -m "Change the storage of dec"'
ADOPT_NOTES = f"tessr adopt {NOTES} --plan"


def unregistered_notes(world, repo: Path) -> Path:
    """`repo`, `dec` converged at `docs/dec` with `DEC-1` its Entry, then `docs/dec/notes.md` committed unregistered."""
    write_lf(repo / NOTES, "# Notes\n\nNo number.\n")
    world.git(repo, "add", NOTES)
    world.git(repo, "commit", "-q", "--no-verify", "-m", "notes")
    return repo


def local_notes(world) -> Path:
    """AC-345's amended fixture in Local mode, on `main`."""
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — One\n\nBody.\n"}, FORMS_REGISTRIES, "notes",
                           adopt=("docs/dec",))
    return unregistered_notes(world, repo)


def staged_storage(world, repo: Path, storage: str = EXCLUDE_DRAFT) -> None:
    """`registries.dec.storage` changed to `storage` and staged, alone."""
    config = repo / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8").replace('path = "docs/dec"\n', storage))
    world.git(repo, "add", ".tessera/registries.toml")


def unregistered(world, repo: Path) -> list[tuple[str, str]]:
    """`tessr check --tree staged`'s `E-ENTRY-UNREGISTERED` findings, each its location and `next:`."""
    judged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert judged.code == 1, f"the staged tree is refused, exit {judged.code}:\n{judged.out}{judged.err}"
    return [(error["location"], error["next"]) for error in judged.json()["errors"]
            if error["code"] == "E-ENTRY-UNREGISTERED"]


def through_the_hook(world, repo: Path, tmp_path: Path, route: str) -> str:
    """`route` run as printed with the commit hook installed: every command of it passes; its output."""
    assert world.tessr(repo, "setup", "hooks").code == 0
    env = {**world.env, **shim(tmp_path)}
    ran = run_bounded(["sh", "-c", route], cwd=repo, env=env, capture_output=True, encoding="utf-8")
    assert ran.returncode == 0, f"the route, run as printed, exits {ran.returncode}:\n{route}\n{ran.stdout}{ran.stderr}"
    return ran.stdout + ran.stderr


def test_ac345_a_candidate_the_default_branch_holds_is_never_restored(world, tmp_path):
    repo = local_notes(world)
    staged_storage(world, repo)
    route = f"{STORAGE_COMMIT} && {ADOPT_NOTES}"
    found = unregistered(world, repo)
    assert found == [(NOTES, route)], \
        f"nothing to unstage, so no restore:\n  actual:   {found!r}\n  expected: {[(NOTES, route)]!r}"
    printed = through_the_hook(world, repo, tmp_path, route)
    assert f"next: tessr adopt {NOTES}" in printed.splitlines(), f"the route ends on the adoption's plan:\n{printed}"
    assert world.git(repo, "diff", "--cached", "--name-only") == "", "the storage change is committed"


def test_ac345_with_a_remote_the_push_comes_before_the_adoption(world, tmp_path):
    remote = world.seeded_remote(FORMS_REGISTRIES, {"docs/dec/DEC-1.md": "# DEC-1 — One\n\nBody.\n"})
    clone = world.clone(remote, "clone")
    adopted = world.tessr(clone, "adopt", "docs/dec", "--json")
    assert adopted.code == 0, adopted.out + adopted.err
    unregistered_notes(world, clone)
    world.git(clone, "push", "-q", "origin", "main")
    staged_storage(world, clone)
    route = f"{STORAGE_COMMIT} && git push origin main && {ADOPT_NOTES}"
    found = unregistered(world, clone)
    assert found == [(NOTES, route)], f"\n  actual:   {found!r}\n  expected: {[(NOTES, route)]!r}"
    through_the_hook(world, clone, tmp_path, route)
    assert world.git(clone, "rev-parse", "HEAD") == world.git(remote, "rev-parse", "main"), "the change landed"


def test_ac345_a_candidate_edited_and_staged_is_restored_so_the_hook_does_not_judge_it(world, tmp_path):
    repo = local_notes(world)
    staged_storage(world, repo)
    write_lf(repo / NOTES, "# Notes\n\nNo number, edited.\n")
    world.git(repo, "add", NOTES)
    route = f"git restore --staged -- {NOTES} && {STORAGE_COMMIT} && {ADOPT_NOTES}"
    found = unregistered(world, repo)
    assert found == [(NOTES, route)], f"\n  actual:   {found!r}\n  expected: {[(NOTES, route)]!r}"
    through_the_hook(world, repo, tmp_path, route)
    assert world.git(repo, "diff", "--name-only") == NOTES, "the edit is unstaged and kept in the working tree"


def test_ac345_a_candidate_the_change_excludes_ends_the_route_at_the_commit(world, tmp_path):
    repo = local_notes(world)
    staged_storage(world, repo, 'path = "docs/dec"\nexclude = ["notes.md"]\n')
    judged = world.tessr(repo, "check", "--tree", "staged", "--json")
    findings = [error for error in judged.json()["errors"] if error["code"] == "E-ENTRY-UNREGISTERED"]
    assert [(error["location"], error["next"]) for error in findings] == [(NOTES, STORAGE_COMMIT)], \
        f"the route is the commit alone:\n  actual: {findings!r}"
    assert "adopting it" not in findings[0]["message"], f"the message says nothing of an adoption: {findings[0]!r}"
    through_the_hook(world, repo, tmp_path, STORAGE_COMMIT)


def test_ac345_a_new_candidate_is_restored_and_both_are_adopted(world, tmp_path):
    repo = local_notes(world)
    staged_storage(world, repo)
    write_lf(repo / "docs/dec/draft2.md", "# Draft 2\n\nText.\n")
    world.git(repo, "add", "docs/dec/draft2.md")
    route = (f"git restore --staged -- docs/dec/draft2.md && {STORAGE_COMMIT} && tessr adopt docs/dec/draft2.md "
             f"{NOTES} --plan")
    found = unregistered(world, repo)
    expected = [("docs/dec/draft2.md", route), (NOTES, route)]
    assert found == expected, f"\n  actual:   {found!r}\n  expected: {expected!r}"
    through_the_hook(world, repo, tmp_path, route)


def test_ac345_a_candidate_an_earlier_commit_of_the_branch_carries_is_landed_without(world, tmp_path):
    repo = local_notes(world)
    world.git(repo, "checkout", "-q", "-b", "topic")
    write_lf(repo / "docs/dec/new.md", "# New\n\nText.\n")
    world.git(repo, "add", "docs/dec/new.md")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "new")
    staged_storage(world, repo)
    route = (f"{STORAGE_COMMIT}; land the change to registries.dec.storage without docs/dec/new.md first, then adopt "
             f"again: tessr adopt docs/dec/new.md {NOTES} --plan")
    found = unregistered(world, repo)
    expected = [("docs/dec/new.md", route), (NOTES, route)]
    assert found == expected, f"\n  actual:   {found!r}\n  expected: {expected!r}"
    through_the_hook(world, repo, tmp_path, STORAGE_COMMIT)
