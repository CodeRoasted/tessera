"""AC-draft-3b2d9d-1: a repository at a released schema moves to the next with the new build alone, in one bump judged
through the history the released schema wrote (ADR-6.2, ADR-8.2). One section per clause, in the criterion's order; each
runs in Remote mode and in Local mode, from every schema of `support.upgrade.RELEASED`.

A test named `control` holds a clause the build before the reader already keeps."""

from __future__ import annotations

import re
import tomllib

import pytest

from support.upgrade import (BASELINE_AT, CITED_AT, CITING, CONFIG, LIMITS_EDITED, MODES, README, RECORDED, RELEASED,
                             SCHEMA_AT, SET_TOOL, SPEC, SPEC_DOC, TOOL, UNRELEASED, clean, configuration, follow_nexts,
                             located, misread, printed, recorded, release_findings, repository, rewritten)
from support.world import REPO

BOTH = pytest.mark.parametrize("mode", MODES)
FROM_RELEASED = pytest.mark.parametrize("schema", RELEASED)


# -- The user's path -------------------------------------------------------------------------------------------------

@BOTH
def test_a_repository_the_published_release_set_up_reaches_a_passing_check_by_its_next_lines(world, mode):
    # refs: AC-draft-3b2d9d-1
    """The repository 0.1.0.dev6 left, its own commit hook in place, then this build alone: each `next:` run as printed
    until `tessr check` passes and the hook takes the commit; landed, the Default branch passes and mints."""
    repo = recorded(world, "user", mode)
    trail = follow_nexts(repo)
    assert repo.git("show", "--numstat", "--format=", "HEAD") == f"1\t1\t{CONFIG}", "\n".join(trail)
    repo.push()
    clean(repo.check("--tree", "default"), "landed")
    minted = repo.tessr("mint", "spec", "The next one")
    assert minted.code == 0 and "SPEC-2" in minted.out, minted.out + minted.err


# -- The sequence ends -----------------------------------------------------------------------------------------------

@BOTH
@FROM_RELEASED
def test_control_the_older_file_gives_one_finding_whose_next_sets_the_schema(world, mode, schema):
    # refs: AC-draft-3b2d9d-1
    """Green before the reader: the first step of the sequence."""
    repo = repository(world, mode, schema)
    payload = repo.check()
    assert (payload["exit"], located(payload)) == (1, [("E-CONFIG-SCHEMA", SCHEMA_AT)]), payload
    assert payload["errors"][0]["next"] == SET_TOOL, payload


@BOTH
@FROM_RELEASED
def test_the_schema_line_alone_passes_the_hook_then_the_commit_then_the_default_branch(world, mode, schema):
    # refs: AC-draft-3b2d9d-1
    repo = repository(world, mode, schema)
    repo.git("switch", "-q", "-c", "bump")
    repo.stage_bump()
    assert repo.git("diff", "--cached", "--numstat") == f"1\t1\t{CONFIG}"
    repo.passes_hook()
    clean(repo.check("--tree", "HEAD"), "the bump before it lands")
    repo.land("bump")
    clean(repo.check("--tree", "default"), "the bump landed")


WAITS = ("the default branch is at schema {default} and this tool reads schema {tool}: land the schema bump alone, "
         "judged by its own configuration: tessr check --tree staged")
"""The `next:` of a command that waits for the landing (RUL-208.5), whole: one route, and no build of schema N."""


@BOTH
@FROM_RELEASED
@pytest.mark.parametrize("command", [("status",), ("mint", "spec", "Another")], ids=["status", "mint"])
def test_a_command_refused_while_the_bump_waits_names_the_landing_alone(world, mode, schema, command):
    # refs: AC-draft-3b2d9d-1, RUL-208.5
    repo = repository(world, mode, schema)
    repo.git("switch", "-q", "-c", "bump")
    repo.stage_bump()
    repo.passes_hook()
    refused = repo.tessr(*command)
    said = [line for line in (refused.out + refused.err).splitlines() if line.startswith("  next: ")]
    assert (refused.code, said) == (1, ["  next: " + WAITS.format(default=schema, tool=TOOL)]), \
        refused.out + refused.err


# -- A protected Default branch ---------------------------------------------------------------------------------------

@BOTH
@FROM_RELEASED
def test_a_bump_on_a_branch_merges_with_a_default_branch_that_gained_an_edit(world, mode, schema):
    # refs: AC-draft-3b2d9d-1
    repo = repository(world, mode, schema)
    repo.git("switch", "-q", "-c", "bump")
    repo.stage_bump()
    repo.passes_hook()
    repo.git("switch", "-q", "main")
    repo.commit({SPEC: LIMITS_EDITED}, "the body of ## 2. Limits edited meanwhile")
    repo.git("switch", "-q", "-c", "landing")
    repo.git("merge", "-q", "--no-ff", "--no-verify", "-m", "the merge of the bump", "bump")
    clean(repo.check("--tree", "HEAD"), "the merge commit before it lands")
    repo.git("switch", "-q", "main")
    repo.git("merge", "-q", "--ff-only", "landing")
    repo.push()
    clean(repo.check("--tree", "default"), "the merge commit landed")


# -- A baseline already declared --------------------------------------------------------------------------------------

@BOTH
@FROM_RELEASED
def test_a_bump_passes_whatever_was_edited_since_the_identity_baseline(world, mode, schema):
    # refs: AC-draft-3b2d9d-1
    repo = repository(world, mode, schema, baseline=True)
    repo.commit({SPEC: LIMITS_EDITED}, "the body of ## 2. Limits edited")
    repo.stage_bump()
    repo.passes_hook()


# -- No meaning changes in silence ------------------------------------------------------------------------------------

@BOTH
@FROM_RELEASED
@pytest.mark.parametrize("place, baseline", [("before", False), ("before", True), ("in", False), ("in", True),
                                             ("after", False)],
                         ids=["before-no-baseline", "before-baseline", "in-no-baseline", "in-baseline",
                              "after-no-baseline"])
def test_a_cited_section_rewritten_before_in_or_after_the_bump_is_found(world, mode, schema, place, baseline):
    # refs: AC-draft-3b2d9d-1
    found_wherever_it_was_rewritten(world, mode, schema, place, baseline)


@BOTH
@FROM_RELEASED
def test_control_a_cited_section_rewritten_after_the_bump_is_found_with_a_baseline(world, mode, schema):
    # refs: AC-draft-3b2d9d-1
    """Green before the reader, the sixth of the six cases: a baseline that crosses the one-line bump covers it."""
    found_wherever_it_was_rewritten(world, mode, schema, "after", True)


def found_wherever_it_was_rewritten(world, mode: str, schema: int, place: str, baseline: bool) -> None:
    """The bump is committed with no hook in each case, so that this reads the judgement of what landed alone."""
    repo = repository(world, mode, schema, baseline=baseline)
    if place == "before":
        rewriting = repo.commit({SPEC: rewritten()}, "## 1. Errors rewritten before the bump")
    repo.stage_bump({SPEC: rewritten()} if place == "in" else None)
    bump = repo.commit({}, "the bump")
    if place == "in":
        rewriting = bump
    if place == "after":
        rewriting = repo.commit({SPEC: rewritten()}, "## 1. Errors rewritten after the bump")
    payload = repo.check("--tree", "default")
    assert located(payload) == [("E-CITE-IDENTITY", CITED_AT)], payload["errors"]
    assert f"commit {rewriting[:12]}" in payload["errors"][0]["message"], payload["errors"]


@BOTH
@FROM_RELEASED
def test_a_defect_the_released_schema_refused_too_leaves_that_commit_alone_unreadable(world, mode, schema):
    # refs: ADR-6.2, AC-draft-3b2d9d-1
    """A reader still validates: a commit whose configuration holds a key no schema accepts is history no build reads,
    so a Citation written there is `E-CITE-HISTORY`, where the one written in a commit the reader reads is judged."""
    repo = repository(world, mode, schema)
    whole = repo.read(CONFIG)
    repo.commit({CONFIG: whole.replace("counter_start = 1\n", "counter_start = 1\ncolour = 1\n"),
                 README: CITING + "\nAnd SPEC-1.2.\n"}, "a defect, and a Citation of SPEC-1.2")
    repo.commit({CONFIG: whole}, "the defect removed")
    repo.stage_bump()
    repo.commit({}, "the bump")
    assert located(repo.check("--tree", "default")) == [("E-CITE-HISTORY", "README.md:5:5")]


# -- A bump that carried a document hides nothing after it ------------------------------------------------------------

@BOTH
@FROM_RELEASED
def test_a_bump_that_carried_a_document_hides_no_later_rewrite(world, mode, schema):
    # refs: AC-draft-3b2d9d-1
    repo = repository(world, mode, schema, baseline=True)
    repo.stage_bump({SPEC: LIMITS_EDITED})
    repo.commit({}, "the bump, and the body of ## 2. Limits edited")
    clean(repo.check("--tree", "default"), "the bump landed")
    later = repo.commit({SPEC: rewritten(LIMITS_EDITED)}, "## 1. Errors rewritten later")
    payload = repo.check("--tree", "default")
    assert located(payload) == [("E-CITE-IDENTITY", CITED_AT)], payload["errors"]
    assert f"commit {later[:12]}" in payload["errors"][0]["message"], payload["errors"]


# -- The verdicts are those of the release ----------------------------------------------------------------------------

def bumped_verdicts(world, mode: str, stream: bytes | None = None) -> list[tuple[str, str]]:
    """The findings of the recorded history at the Default branch, once its bump, committed with no hook, landed."""
    repo = recorded(world, "verdicts", mode, stream)
    repo.stage_bump()
    repo.commit({}, "the bump")
    return located(repo.check("--tree", "default"))


@BOTH
def test_the_findings_after_the_bump_are_the_list_the_release_gave_before_it(world, mode):
    # refs: AC-draft-3b2d9d-1
    """`verdicts.json` holds the list 0.1.0.dev6 printed at the commit before the bump (`record.py`)."""
    assert bumped_verdicts(world, mode) == release_findings(mode)


@pytest.mark.parametrize("before, after", [('path = "docs/spec"', 'path = "docs/elsewhere"'),
                                           ('syntax = "{label}. "', 'syntax = "{label}: "')],
                         ids=["storage-path", "label-rule"])
def test_a_reader_that_changes_a_storage_path_or_a_label_rule_changes_that_list(world, before, after):
    # refs: AC-draft-3b2d9d-1
    """What gives the test above its teeth: the same history, one key of its older configurations read as another value.
    The list of the unchanged history is asserted first, so that a build with no reader never passes here."""
    assert bumped_verdicts(world, "local") == release_findings("local")
    stream = (RECORDED / "verdicts-local.fi").read_bytes()
    world.root = world.root / "misread"
    world.root.mkdir()
    assert bumped_verdicts(world, "local", misread(stream, before, after)) != release_findings("local")


# -- A document the new schema refuses is repaired beside the bump ----------------------------------------------------

CAPPED = '\n[registries.spec.shape]\nenforce = "new"\nmax_lines = 8\n'
GROWN = SPEC_DOC + "\nOne more limit.\n"


def capped(world, mode: str):
    """SPEC-1, over `max_lines` when the shape is declared, then grown, all at schema 14; a branch to bump on."""
    repo = repository(world, mode, 14)
    repo.commit({CONFIG: repo.read(CONFIG) + CAPPED}, "the shape, on new entries")
    repo.commit({SPEC: GROWN}, "SPEC-1 grows")
    repo.git("switch", "-q", "-c", "bump")
    return repo


@BOTH
def test_an_entry_the_new_schema_refuses_is_shortened_in_the_bumps_own_commit(world, mode):
    # refs: AC-draft-3b2d9d-1
    repo = capped(world, mode)
    repo.stage_bump({SPEC: SPEC_DOC})
    repo.passes_hook()
    clean(repo.check("--tree", "HEAD"), "the bump that shortens SPEC-1")


@BOTH
def test_an_entry_the_new_schema_refuses_is_shortened_in_the_next_commit_of_the_branch(world, mode):
    # refs: AC-draft-3b2d9d-1
    repo = capped(world, mode)
    repo.stage_bump()
    repo.commit({}, "the one-line bump")
    refused = repo.check("--tree", "HEAD")
    assert [code for code, _ in located(refused)] == ["E-SHAPE-LINES"], refused["errors"]
    repo.stage({SPEC: SPEC_DOC})
    repo.passes_hook("SPEC-1 shortened")
    clean(repo.check("--tree", "HEAD"), "the commit that shortens SPEC-1")


# -- Any other file is judged as in any commit ------------------------------------------------------------------------

@BOTH
@FROM_RELEASED
def test_an_unregistered_file_beside_the_bump_is_refused_as_such_and_never_adopted(world, mode, schema):
    # refs: AC-draft-3b2d9d-1
    repo = repository(world, mode, schema, extra="\n[policy]\nadopt_on_commit = true\n")
    before = repo.ledgers()
    assert before
    repo.stage_bump({"docs/spec/new.md": "# A new spec\n\n## 1. Scope\n\nWhat it holds.\n"})
    refused = repo.hooked()
    assert refused.returncode != 0
    assert [found[:2] for found in printed(refused)] == [("E-ENTRY-UNREGISTERED", "docs/spec/new.md")], refused.stderr
    assert repo.ledgers() == before


@BOTH
@FROM_RELEASED
def test_a_bump_that_rewrites_a_cited_section_passes_with_the_line_that_confirms_it(world, mode, schema):
    # refs: AC-draft-3b2d9d-1
    """The line is the one `tessr fix confirm` writes over the bump and the rewriting in the working tree."""
    repo = repository(world, mode, schema)
    repo.stage_bump({SPEC: rewritten()})
    confirmed = repo.tessr("fix", "confirm", "SPEC-1.1")
    assert confirmed.code == 0, confirmed.out + confirmed.err
    assert "SPEC-1.1" in repo.read(".tessera/moves")
    repo.git("add", "-A")
    repo.passes_hook()


# -- The identity baseline still lands apart --------------------------------------------------------------------------

APART = {
    ("remote", "main"): "commit the schema bump alone and push it to origin main, then commit the change to "
                        "identity.baseline and push it",
    ("local", "main"): "commit the schema bump alone, then the change to identity.baseline",
    ("remote", "bump"): "land the schema bump alone on main (merge or pull request), then the change to "
                        "identity.baseline",
    ("local", "bump"): "land the schema bump alone on main (merge or cherry-pick), then the change to "
                       "identity.baseline",
}


def refused_once(repo, step: str, code: str = "E-CHECK-BUMP") -> str:
    """The staged tree refused with one finding, before C2, at the identity baseline; its `next:`."""
    payload = repo.check("--tree", "staged")
    assert (payload["exit"], located(payload)) == (1, [(code, BASELINE_AT)]), f"{step}: {payload['errors']}"
    if code == "E-CHECK-BUMP":
        assert payload["arms_run"] == ["C1"], f"{step}: {payload['arms_run']}"
    return payload["errors"][0]["next"]


@BOTH
@FROM_RELEASED
@pytest.mark.parametrize("change", ["added", "changed", "removed"])
@pytest.mark.parametrize("branch", ["main", "bump"])
def test_a_bump_that_changes_the_identity_baseline_names_the_two_landings(world, mode, schema, change, branch):
    # refs: AC-draft-3b2d9d-1
    repo = repository(world, mode, schema, baseline=change != "added")
    tip = repo.git("rev-parse", "HEAD")
    if branch != "main":
        repo.git("switch", "-q", "-c", branch)
    repo.stage({CONFIG: configuration(mode, TOOL, None if change == "removed" else tip)})
    assert refused_once(repo, change) == APART[mode, branch]


@FROM_RELEASED
@pytest.mark.parametrize("change", ["added", "removed"])
def test_a_baseline_staged_on_a_bump_committed_and_not_pushed_asks_for_the_push(world, schema, change):
    # refs: AC-draft-3b2d9d-1
    """Remote mode alone: in Local mode a bump committed on the Default branch has landed. The `next:` is then followed:
    the push, and the baseline committed through the hook."""
    repo = repository(world, "remote", schema, baseline=change == "removed")
    repo.stage_bump()
    bump = repo.passes_hook()
    repo.stage({CONFIG: configuration("remote", TOOL, bump if change == "added" else None)})
    assert refused_once(repo, change) == (
        "land the schema bump, already committed: git push origin main; commit the change to identity.baseline and "
        "push it")
    repo.push()
    if change == "added":
        repo.passes_hook("the identity baseline at the landed bump")
        repo.push()
        clean(repo.check("--tree", "default"), "the identity baseline landed")


@BOTH
@pytest.mark.parametrize("own", ["released", "unreleased", "no-toml"])
def test_control_a_baseline_whose_own_tree_check_cannot_judge_is_refused(world, mode, own):
    # refs: ADR-6.2, AC-draft-3b2d9d-1
    """Green before the reader, which must not make a commit of an older schema pass here: the tree is judged, not read.
    The commit named holds a configuration of an older schema, or one that does not parse. The commit after it
    changes the configuration alone, so the advance reaches a commit this build reads, and that is not enough."""
    repo = repository(world, mode, {"released": RELEASED[-1], "unreleased": UNRELEASED}.get(own, TOOL))
    named = repo.git("rev-parse", "HEAD")
    if own == "no-toml":
        named = repo.commit({CONFIG: configuration(mode, TOOL) + "\n[broken\n"}, "a configuration that does not parse")
    repo.commit({CONFIG: configuration(mode, TOOL)}, "the configuration this build reads")
    repo.stage({CONFIG: configuration(mode, TOOL, named)})
    refused_once(repo, own, "E-CHECK-BASELINE")


@BOTH
@FROM_RELEASED
@pytest.mark.parametrize("branch", ["main", "bump"])
def test_the_two_landings_pass_the_hook_and_the_baseline_names_no_commit_of_the_older_schema(
        world, mode, schema, branch):
    # refs: AC-draft-3b2d9d-1
    repo = repository(world, mode, schema)
    older = repo.git("rev-parse", "HEAD")
    if branch != "main":
        repo.git("switch", "-q", "-c", branch)
    repo.stage_bump()
    bump = repo.passes_hook("the schema bump alone")
    landed = repo.land(branch) if branch != "main" else bump
    repo.push()
    if branch != "main":
        repo.git("switch", "-q", "-c", "baseline")
    repo.stage({CONFIG: configuration(mode, TOOL, older)})
    refused_once(repo, "a baseline at a commit of the older schema", "E-CHECK-BASELINE")
    repo.stage({CONFIG: configuration(mode, TOOL, landed)})
    repo.passes_hook("the identity baseline at the landed bump")


# -- A schema no release has carried keeps its baseline ---------------------------------------------------------------

@BOTH
@pytest.mark.parametrize("case", ["none-declared", "none-declared-and-changed", "unreached", "unreached-and-changed"])
def test_a_bump_from_an_unreleased_schema_no_baseline_reaches_names_the_build_that_commits_one(world, mode, case):
    # refs: AC-draft-3b2d9d-1
    repo = repository(world, mode, UNRELEASED, baseline=case.startswith("unreached"))
    if case.startswith("unreached"):
        repo.commit({SPEC: LIMITS_EDITED}, "the body of ## 2. Limits edited")
    tip = repo.git("rev-parse", "HEAD")
    declared = tomllib.loads(repo.read(CONFIG)).get("identity", {}).get("baseline")
    repo.stage({CONFIG: configuration(mode, TOOL, tip if case.endswith("changed") else declared)})
    said = refused_once(repo, case)
    assert said == (f'with a tessr that reads schema {UNRELEASED}, set baseline = "{tip}" under [identity] and land it '
                    "alone, then stage the bump on it")
    pasted = re.search(r"set (baseline = .+) under \[identity\]", said)[1]
    assert tomllib.loads(f"[identity]\n{pasted}\n") == {"identity": {"baseline": tip}}
    # Followed: the baseline committed at the older schema, as a build that reads it would, then the bump on it.
    repo.git("reset", "-q", "--hard", "HEAD")
    repo.commit({CONFIG: configuration(mode, UNRELEASED, tip)}, "the identity baseline, alone")
    repo.stage_bump()
    clean(repo.check("--tree", "staged"), "the bump on the baseline")


@BOTH
@pytest.mark.parametrize("branch", ["main", "bump"])
def test_a_bump_from_an_unreleased_schema_a_baseline_reaches_lands_before_the_change_to_it(world, mode, branch):
    # refs: AC-draft-3b2d9d-1
    repo = repository(world, mode, UNRELEASED, baseline=True)
    tip = repo.git("rev-parse", "HEAD")
    if branch != "main":
        repo.git("switch", "-q", "-c", branch)
    repo.stage({CONFIG: configuration(mode, TOOL, tip)})
    assert refused_once(repo, "changed") == APART[mode, branch]


# -- No released schema is forgotten ----------------------------------------------------------------------------------

FIRST_RELEASES = {f"v0.1.0.dev{n}" for n in range(1, 7)}
"""The releases the criterion names: a clone that lacks one of their tags holds too few to judge by."""


def tagged_schemas(world, clone) -> dict[str, int]:
    """The schema that the build of each release tag of `clone` reads, by tag. It fails, and never answers fewer, in a
    clone without the release tags."""
    tags = world.git(clone, "tag", "--list", "v*").split()
    missing = sorted(FIRST_RELEASES - set(tags))
    assert not missing, (f"{clone} holds no tag {', '.join(missing)}: the schemas the releases carried cannot be read; "
                         "fetch them: git fetch --tags origin")
    out = {}
    for tag in tags:
        names = world.git(clone, "ls-tree", "-r", "--name-only", tag, "src/tessr").split()
        text = "\n".join(world.git(clone, "show", f"{tag}:{name}") for name in names if name.endswith("/config.py"))
        stated = re.findall(r"^SCHEMA_VERSION = (\d+)$", text, re.M)
        assert len(stated) == 1, f"{tag}: SCHEMA_VERSION is stated {len(stated)} times"
        out[tag] = int(stated[0])
    return out


@pytest.mark.reads_repository
def test_each_schema_a_release_tag_carried_is_the_tools_own_or_one_it_reads_in_history(world):
    # refs: AC-draft-3b2d9d-1
    """A reader is asked for what it does: over a bump from that schema, a section rewritten before it is found, where a
    history with no reader is `E-CITE-HISTORY`."""
    carried = tagged_schemas(world, REPO)
    unread = {}
    for schema in sorted(set(carried.values()) - {TOOL}):
        repo = repository(world, "local", schema, name=f"from-{schema}")
        repo.commit({SPEC: rewritten()}, "## 1. Errors rewritten")
        repo.stage_bump()
        repo.commit({}, "the bump")
        found = located(repo.check("--tree", "default"))
        if found != [("E-CITE-IDENTITY", CITED_AT)]:
            unread[schema] = [tag for tag in carried if carried[tag] == schema], found
    assert not unread, f"schemas a release carried that this build does not read in history: {unread}"


@pytest.mark.reads_repository
def test_control_the_schemas_these_tests_upgrade_from_are_those_the_release_tags_carried(world):
    # refs: AC-draft-3b2d9d-1
    """Green before the reader: a schema released later joins `RELEASED`, and with it every clause above."""
    assert set(RELEASED) == set(tagged_schemas(world, REPO).values()) - {TOOL}


def test_control_a_clone_without_the_release_tags_fails_that_test(world):
    # refs: AC-draft-3b2d9d-1
    """Green before the reader: `tagged_schemas` over a clone with no tag, and over one that lacks a single release. It
    fails on the list of the tags, before it reads one, so an empty commit stands for each release."""
    source, clone = world.repo("source"), world.root / "tagless"
    world.git(source, "commit", "-q", "--allow-empty", "-m", "a release")
    for tag in FIRST_RELEASES:
        world.git(source, "tag", tag)
    world.git(world.root, "clone", "-q", "--no-tags", str(source), str(clone))
    with pytest.raises(AssertionError, match="holds no tag v0.1.0.dev1, .*git fetch --tags origin"):
        tagged_schemas(world, clone)
    world.git(clone, "fetch", "-q", "--tags", "origin")
    world.git(clone, "tag", "-d", "v0.1.0.dev3")
    with pytest.raises(AssertionError, match="holds no tag v0.1.0.dev3:"):
        tagged_schemas(world, clone)
