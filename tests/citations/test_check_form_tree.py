"""A tree judged by the form it declares (ADR-6.2, ADR-8.2): AC-280's form steps, proved or not, AC-160's tightenings
read from the staged tree, a heading row whose Row form changes, and AC-277's `brief` of a row draft. Every
repository is in Local mode or on a scratch remote; `DEC`, `SPEC`, `NOTE`, `GL` and `CHORE` are prefixes this
repository does not declare."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.check import stamp_block
from support.drafts import DRAFTS_REGISTRIES, FILES as DRAFT_FILES
from support.slicefour import until_slice_4
from support.tense import assert_plan_then_write
from support.world import local_repo_with, write_lf

LEGACY = """\
schema = 15

[project]
name = "legacy"

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[registries.specs]
prefix = "SPEC"
title = "Specifications"
counter_start = 1

[registries.specs.storage]
kind = "directory"
path = "docs/specs"
"""
SPECS_NUMBERED = """
[registries.specs.document]
kind = "markdown"

[[registries.specs.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
required = true
"""
SPEC_1 = "# SPEC-1 — Wire format\n\n## 1. Frames\n\nx\n\n## 2. Errors\n\ny\n"
SPEC_1_RENUMBERED = "# SPEC-1 — Wire format\n\n## 1. Framing\n\nx\n\n## 2. Error codes\n\nwhy\n"


def errors(world, repo: Path, tree: str = "HEAD") -> list[tuple[str, str, str]]:
    checked = world.tessr(repo, "check", "--tree", tree, "--json")
    return [(error["code"], error["location"], error["message"]) for error in checked.json().get("errors", [])]


def unproved(world) -> tuple[Path, str]:
    """`specs` numbered by `"{label}. "` on main, `NOTES.md` citing `SPEC-1.2` (`## 2. Errors`) in an earlier commit;
    then one commit changes the syntax to `"{label}: "` and writes `## 2: Error codes` with another body, with no
    `section` line, so the form step cannot be proved. Returns the repository and that commit."""
    numbered = LEGACY + SPECS_NUMBERED
    repo = local_repo_with(world, {"docs/specs/SPEC-1.md": SPEC_1}, numbered, "unproved")
    write_lf(repo / "NOTES.md", "# Notes\n\nErrors: SPEC-1.2.\n")
    world.commit_all(repo, "cite")
    world.write_config(repo, numbered.replace('syntax = "{label}. "', 'syntax = "{label}: "'), remote="")
    write_lf(repo / "docs/specs/SPEC-1.md", SPEC_1_RENUMBERED.replace(". ", ": "))
    step = world.commit_all(repo, "specs relabelled and the errors retitled, no section line")
    assert not (repo / ".tessera/moves").exists(), "the premise: no section line"
    return repo, step


def test_ac280_a_form_step_that_cannot_be_proved_breaks_there_unless_a_confirmation_covers_it(world):
    """ADR-8.2, ADR-1.2: the Citation of `SPEC-1.2` written before the step is `E-CITE-IDENTITY` naming that step,
    with the named choice; no older reading of the commits before the step is made. `tessr fix confirm SPEC-1.2` writes the
    line that covers the step, and the tree passes."""
    repo, step = unproved(world)
    checked = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    found = [(error["code"], error["location"], error["message"], error["next"])
             for error in checked.json().get("errors", [])]
    assert [(code, at) for code, at, _, _ in found] == [("E-CITE-IDENTITY", "NOTES.md:3:9")], found
    assert found[0][2] == (f'SPEC-1.2 cites "Errors"; commit {step[:12]} (Test) gives SPEC-1.2 the title "Error codes" '
                           "and a different body, so Tessera cannot prove it is the same section"), found
    assert found[0][3] == ("if the section moved: tessr fix renumber --plan SPEC-1.2=<its new address>; if it is the same "
                           "section renamed: tessr fix confirm --plan SPEC-1.2; if it was taken out: take this citation out"), found
    confirmed = world.tessr(repo, "fix", "confirm", "SPEC-1.2")
    assert confirmed.code == 0, confirmed.out + confirmed.err
    passed = world.tessr(repo, "check", "--tree", "worktree")
    assert passed.code == 0, f"the confirm line covers the step: {passed.out}{passed.err}"


# -- AC-160: a tightening read from the staged tree ------------------------------------------------------------------

TIGHT = """\
schema = 15

[project]
name = "tight"

[citations]
history = ["docs/history/**"]

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
TIGHT_FILES = {"docs/notes/NOTE-1.md": "# NOTE-1 — First\n\n## Kept\n\nk\n",
               "docs/history/v1.md": "# History\n\nOnce NOTE-1.gone.\n"}
GONE_AT = "docs/history/v1.md:3:6"


def tight(world) -> Path:
    return local_repo_with(world, TIGHT_FILES, TIGHT, "tight")


def staged_check(world, repo: Path):
    world.git(repo, "add", "-A")
    text, data = world.tessr(repo, "check", "--verbose", "--tree", "staged"), world.tessr(repo, "check", "--tree", "staged", "--json")
    return text, data


def test_ac160_a_record_pattern_removed_on_a_branch_is_a_tightening_the_stamp_names(world):
    repo = tight(world)
    world.git(repo, "checkout", "-q", "-b", "tighten")
    world.write_config(repo, TIGHT.replace('history = ["docs/history/**"]', "history = []"), remote="")
    text, data = staged_check(world, repo)
    assert text.code == 1, text.out + text.err
    assert [(e["code"], e["location"]) for e in data.json()["errors"]] == [("E-CITE-SECTION", GONE_AT)], data.out
    assert stamp_block(text.out).configuration.endswith("; tightened by the staged tree: citations.history"), text.out
    assert data.json()["configuration"]["tightened"] == ["citations.history"], data.out
    write_lf(repo / "docs/history/v1.md", "# History\n\nOnce NOTE-1.kept.\n")
    fixed, _ = staged_check(world, repo)
    assert fixed.code == 0, fixed.err


def test_ac160_a_revert_restoring_the_pattern_is_a_loosening_whose_finding_stays_until_it_lands(world):
    """The tightening lands on `main` with the history line corrected; `git revert` of it, staged, restores the pattern
    and the line: judged with the Desired state's list, the tree's finding stays; landed, `check --tree default`
    exits 0."""
    repo = tight(world)
    world.write_config(repo, TIGHT.replace('history = ["docs/history/**"]', "history = []"), remote="")
    write_lf(repo / "docs/history/v1.md", "# History\n\nOnce NOTE-1.kept.\n")
    world.commit_all(repo, "history judged, its line corrected")
    assert world.tessr(repo, "check", "--tree", "default").code == 0
    world.git(repo, "revert", "--no-commit", "HEAD")
    text, data = staged_check(world, repo)
    assert [(e["code"], e["location"]) for e in data.json()["errors"]] == [("E-CITE-SECTION", GONE_AT)], data.out
    assert "tightened" not in data.json()["configuration"], data.out
    world.git(repo, "commit", "-q", "-m", "revert")
    assert world.tessr(repo, "check", "--tree", "default").code == 0, "landed, the pattern judges again"


@pytest.mark.parametrize("beside", ["relocation", "declaration"])
def test_ac160_a_tightening_beside_another_change_is_not_refused_as_one(world, beside):
    repo = tight(world)
    text_toml = TIGHT.replace('history = ["docs/history/**"]', "history = []")
    if beside == "relocation":
        (repo / "docs/notes2").mkdir()
        world.git(repo, "mv", "docs/notes/NOTE-1.md", "docs/notes2/NOTE-1.md")
        text_toml = text_toml.replace('path = "docs/notes"', 'path = "docs/notes2"')
    else:
        text_toml += ('\n[registries.memo]\nprefix = "MEMX"\ntitle = "Memos"\ncounter_start = 1\n\n'
                      '[registries.memo.storage]\nkind = "directory"\npath = "docs/memo"\n')
    world.write_config(repo, text_toml, remote="")
    text, data = staged_check(world, repo)
    codes = [(e["code"], e["location"]) for e in data.json()["errors"]]
    assert ("E-CITE-SECTION", GONE_AT) in codes and "E-CHECK-FORM" not in [c for c, _ in codes], data.out
    assert data.json()["configuration"]["tightened"] == ["citations.history"], data.out
    assert "; tightened by the staged tree: citations.history" in stamp_block(text.out).configuration, text.out


def test_ac160_a_pattern_listed_twice_with_one_copy_removed_is_no_change(world):
    twice = TIGHT.replace('history = ["docs/history/**"]', 'history = ["docs/history/**", "docs/history/**"]')
    repo = local_repo_with(world, TIGHT_FILES, twice, "twice")
    world.write_config(repo, TIGHT, remote="")
    text, data = staged_check(world, repo)
    assert text.code == 0, text.out + text.err
    assert "tightened" not in data.json()["configuration"], data.out


def test_ac160_a_relocation_rewriting_its_record_patterns_in_another_order_is_that_relocation(world):
    """ADR-8.2: the relocation's `citations.history` patterns, each rewritten by the moved prefix, compare as a sorted
    multiset, no pattern paired with another: listed in another order, the change is the relocation alone, judged by
    its own configuration, and no tightening."""
    two = TIGHT.replace('history = ["docs/history/**"]', 'history = ["docs/notes/a/**", "docs/notes/b/**"]')
    repo = local_repo_with(world, TIGHT_FILES, two, "reorder")
    (repo / "docs/notes2").mkdir()
    world.git(repo, "mv", "docs/notes/NOTE-1.md", "docs/notes2/NOTE-1.md")
    world.write_config(repo, two.replace('path = "docs/notes"', 'path = "docs/notes2"').replace(
        'history = ["docs/notes/a/**", "docs/notes/b/**"]', 'history = ["docs/notes2/b/**", "docs/notes2/a/**"]'),
        remote="")
    text, data = staged_check(world, repo)
    assert stamp_block(text.out).configuration == "configuration: staged (relocates notes)", text.out + text.err
    assert "tightened" not in data.json()["configuration"], data.out


# -- AC-280: the anchored form's migrate writes its section lines ---------------------------------------------------

def test_ac280_migrate_plans_and_appends_each_section_line_and_the_staged_tree_passes(world):
    """`specs` in the default form: the working tree declares the anchor rule;
    `migrate specs --plan` prints each line its apply would append, the apply appends exactly those, every rewritten
    heading has its line, and the configuration staged with the apply passes `check --tree staged`."""
    repo = local_repo_with(world, {"docs/specs/SPEC-1.md": SPEC_1,
                                   "NOTES.md": "Frames: SPEC-1.1-frames. Errors: SPEC-1.2-errors.\n"}, LEGACY, "pair2")
    world.write_config(repo, LEGACY + SPECS_NUMBERED.replace('shape = "number"\nsyntax = "{label}. "',
                                                            'shape = "token"\nsyntax = " {{#{label}}}"\nat = "end"'),
                       remote="")
    plan = world.tessr(repo, "registry", "migrate", "specs", "--plan")
    assert plan.code == 0, plan.out + plan.err
    planned = [line.removeprefix("would append to .tessera/moves: ") for line in plan.out.splitlines()
               if line.startswith("would append to .tessera/moves: ")]
    assert planned, plan.out
    applied = world.tessr(repo, "registry", "migrate", "specs")
    assert applied.code == 0, applied.out + applied.err
    lines = (repo / ".tessera/moves").read_text("utf-8").splitlines()
    assert lines == planned, (lines, planned)
    assert len(lines) == 2 and all(line.startswith("section\tSPEC-1.") for line in lines), lines
    text, _ = staged_check(world, repo)
    assert text.code == 0, text.out + text.err


KEPT = """\
schema = 15

[project]
name = "kept"

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
file_name = "{PREFIX}-{n}-{title}.md"

[registries.adr.document]
kind = "markdown"

[[registries.adr.document.labels]]
on = "heading"
shape = "code"
syntax = "{label}. "
at = "start"
"""
KEPT_PATH = "docs/adr/DEC-1-use-postgres.md"
KEPT_DOC = "# DEC-1 — Use postgres\n\n## D4{syntax}{title}\n\n{body}\n"


def kept(world) -> tuple[Path, str]:
    """AC-280's kept Address: `adr` labelled by `code` `"{label}. "` at `start` on main, `NOTES.md` citing `DEC-1.D4`
    in an earlier commit, then `tessr registry migrate adr --apply` to `"{label}: "` committed on main. Returns the repository
    and the line the migration appended."""
    repo = local_repo_with(world, {KEPT_PATH: KEPT_DOC.format(syntax=". ", title="Decision", body="We use postgres.")},
                           KEPT, "kept", adopt=("docs/adr",))
    write_lf(repo / "NOTES.md", "# Notes\n\nSee DEC-1.D4.\n")
    world.commit_all(repo, "cite the decision")
    world.write_config(repo, KEPT.replace('syntax = "{label}. "', 'syntax = "{label}: "'), remote="")
    applied = world.tessr(repo, "registry", "migrate", "adr")
    assert applied.code == 0, applied.out + applied.err
    assert (repo / KEPT_PATH).read_text("utf-8") == KEPT_DOC.format(syntax=": ", title="Decision",
                                                                    body="We use postgres.")
    moves = repo / ".tessera/moves"
    lines = moves.read_text("utf-8").splitlines() if moves.exists() else []
    assert len(lines) == 1 and lines[0].startswith("section\tDEC-1.D4\tDecision\tDEC-1.D4\tDecision\t"), \
        f"migrate writes the kept Address's line, its body hash last: {lines}"
    text, _ = staged_check(world, repo)
    assert text.code == 0, text.out + text.err
    world.git(repo, "commit", "-q", "-m", "the form change")
    return repo, lines[0]


@until_slice_4
def test_ac280_a_kept_address_has_its_line_and_the_line_judges_a_later_retitle(world):
    """With the line, a later commit retitling the node and rewriting its body is `E-CITE-IDENTITY`, naming that
    commit; the same history with the line deleted gives the same verdict, the form step proven by the label alone
    (`## D4. Decision` and `## D4: Decision` less their labels are both `## Decision`); retitled with the body
    unchanged, it resolves with the line or without."""
    repo, line = kept(world)
    body_hash = line.split("\t")[5]
    assert len(body_hash) == 40, f"the line's body field is a hash: {line!r}"
    form = world.git(repo, "rev-parse", "HEAD")
    write_lf(repo / KEPT_PATH, KEPT_DOC.format(syntax=": ", title="Choice", body="We use sqlite."))
    rewritten = world.commit_all(repo, "the decision retitled and rewritten")
    found = errors(world, repo)
    assert [(code, at) for code, at, _ in found] == [("E-CITE-IDENTITY", "NOTES.md:3:5")], found
    assert f"commit {rewritten[:12]} (Test) gives DEC-1.D4 the title \"Choice\"" in found[0][2], found
    write_lf(repo / ".tessera/moves", "")
    gone = errors(world, repo, "worktree")
    assert [(code, at) for code, at, _ in gone] == [("E-CITE-IDENTITY", "NOTES.md:3:5")], \
        f"the line deleted, the form step is proven by the label alone and the retitle breaks it the same: {gone}"
    world.git(repo, "reset", "-q", "--hard", form)
    write_lf(repo / KEPT_PATH, KEPT_DOC.format(syntax=": ", title="Choice", body="We use postgres."))
    world.commit_all(repo, "the decision retitled, its body unchanged")
    assert errors(world, repo) == [], "retitled alone, with the line"
    write_lf(repo / ".tessera/moves", "")
    assert errors(world, repo, "worktree") == [], "retitled alone, without the line"



@pytest.mark.parametrize("reworded", [pytest.param(False, marks=until_slice_4, id="headings-kept"), pytest.param(True, id="errors-reworded")])
def test_ac280_a_form_change_that_also_relocated_in_history_is_a_form_step(world, reworded):
    """ADR-6.2: one commit, made without the hook, moves `specs` from `docs/specs` to `docs/spec` and declares the
    heading rule `number` `"{label}. "`, the headings kept byte for byte: the Citation of `SPEC-1.2-errors` written
    before it is exactly one `E-CITE-STALE` expecting `SPEC-1.2`, naming that commit as the form commit, and `tessr fix`
    rewrites it. The same commit also rewording `## 2. Errors` makes the Citation `E-CITE-IDENTITY` naming that
    commit, with the named choice."""
    repo = local_repo_with(world, {"docs/specs/SPEC-1.md": SPEC_1}, LEGACY, "moveform")
    write_lf(repo / "NOTES.md", "# Notes\n\nErrors: SPEC-1.2-errors.\n")
    world.commit_all(repo, "cite")
    assert world.tessr(repo, "check", "--tree", "HEAD").code == 0, "the premise: the Citation resolves"
    world.write_config(repo, LEGACY.replace('path = "docs/specs"', 'path = "docs/spec"') + SPECS_NUMBERED, remote="")
    world.git(repo, "mv", "docs/specs", "docs/spec")
    if reworded:
        write_lf(repo / "docs/spec/SPEC-1.md", SPEC_1.replace("## 2. Errors", "## 2. Error codes"))
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "specs moved and numbered in one commit")
    step = world.git(repo, "rev-parse", "HEAD")
    checked = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    found = [(error["code"], error["location"], error["expected"], error["message"], error["next"])
             for error in checked.json()["errors"]]
    if not reworded:
        assert [(code, at, expected) for code, at, expected, _, _ in found] == [
            ("E-CITE-STALE", "NOTES.md:3:9", "SPEC-1.2")], found
        assert found[0][3] == (f'SPEC-1.2-errors cites "2. Errors", which the form declared by commit {step[:12]} (Test) '
                               "gives the address SPEC-1.2"), found
        fixed = world.tessr(repo, "fix")
        assert fixed.code == 0, fixed.out + fixed.err
        assert (repo / "NOTES.md").read_text("utf-8") == "# Notes\n\nErrors: SPEC-1.2.\n"
    else:
        assert [(code, at) for code, at, _, _, _ in found] == [("E-CITE-IDENTITY", "NOTES.md:3:9")], found
        assert f"commit {step[:12]} (Test)" in found[0][3], found
        assert found[0][4].startswith("if the section moved: tessr fix renumber --plan SPEC-1.2-errors="), found


SPECS_FILE = LEGACY.replace('kind = "directory"\npath = "docs/specs"', 'kind = "file"\npath = "docs/specs.md"') + """
[registries.specs.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"
"""
"""`specs` as one File registry with heading rows of level 2, in the default form."""


@until_slice_4
def test_ac280_a_form_change_that_also_changed_the_kind_in_history_is_a_form_step(world):
    """ADR-6.2, bytes compared counted from the Entry's root: one commit, made without the hook, makes `specs` one File
    registry with heading rows of level 2, its document written as `registry migrate` writes it, and declares the
    heading rule `number` `"{label}. "`: the Citation of `SPEC-1.2-errors` is exactly one `E-CITE-STALE` expecting
    `SPEC-1.2`, naming that commit as the form commit, as the same commit moving `specs` gives. The change of kind
    writes `## 2. Errors` as `### 2. Errors`, which changes no rooted form."""
    repo = local_repo_with(world, {"docs/specs/SPEC-1.md": SPEC_1}, LEGACY, "kindform")
    write_lf(repo / "NOTES.md", "# Notes\n\nErrors: SPEC-1.2-errors.\n")
    world.commit_all(repo, "cite")
    world.write_config(repo, SPECS_FILE, remote="")
    migrated = world.tessr(repo, "registry", "migrate", "specs")
    assert migrated.code == 0, migrated.out + migrated.err
    assert "### 2. Errors\n" in (repo / "docs/specs.md").read_text("utf-8"), "the premise: migrate writes it a level down"
    world.write_config(repo, SPECS_FILE + SPECS_NUMBERED, remote="")
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "specs made one file and numbered in one commit")
    step = world.git(repo, "rev-parse", "HEAD")
    found = world.tessr(repo, "check", "--tree", "HEAD", "--json").json()["errors"]
    assert [(error["code"], error["location"], error["expected"], error["message"]) for error in found] == [
        ("E-CITE-STALE", "NOTES.md:3:9", "SPEC-1.2", f'SPEC-1.2-errors cites "2. Errors", which the form declared by commit '
                                                     f"{step[:12]} (Test) gives the address SPEC-1.2")], found


@pytest.mark.parametrize("labelled", [True, False], ids=["labels-kept", "label-by-hand"])
@until_slice_4
def test_ac280_a_form_change_with_a_change_of_kind_compares_a_section_s_subsections_rooted(world, labelled):
    """The cited section holds a subsection, which the change of kind writes a level down in the same commit as the
    form change: its heading line, its line less its label and its body are compared in their rooted forms, so the
    Citation is `E-CITE-STALE` expecting `SPEC-1.2`, naming that commit as the form commit, with the labels already
    written (`labels-kept`, the heading lines compared) and with `2. ` written by hand into `## Errors`
    (`label-by-hand`, the lines less their labels compared)."""
    errors = "## 2. Errors" if labelled else "## Errors"
    document = f"# SPEC-1 — Wire format\n\n## 1. Frames\n\nx\n\n{errors}\n\ny\n\n### 2.1. Codes\n\nz\n"
    cited = "SPEC-1.2-errors" if labelled else "SPEC-1.errors"
    repo = local_repo_with(world, {"docs/specs/SPEC-1.md": document}, LEGACY, f"kindform-{labelled}")
    write_lf(repo / "NOTES.md", f"# Notes\n\nErrors: {cited}.\n")
    world.commit_all(repo, "cite")
    world.write_config(repo, SPECS_FILE, remote="")
    assert world.tessr(repo, "registry", "migrate", "specs").code == 0
    one = repo / "docs/specs.md"
    text = one.read_text("utf-8")
    assert "#### 2.1. Codes\n" in text, "the premise: migrate writes the subsection a level down"
    if not labelled:
        write_lf(one, text.replace("### Errors\n", "### 2. Errors\n"))
    world.write_config(repo, SPECS_FILE + SPECS_NUMBERED, remote="")
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "-m", "specs made one file and numbered in one commit")
    step = world.git(repo, "rev-parse", "HEAD")
    found = world.tessr(repo, "check", "--tree", "HEAD", "--json").json()["errors"]
    title = "2. Errors" if labelled else "Errors"
    assert [(error["code"], error["location"], error["expected"], error["message"]) for error in found] == [
        ("E-CITE-STALE", "NOTES.md:3:9", "SPEC-1.2", f'{cited} cites "{title}", which the form declared by commit {step[:12]} '
                                                     "(Test) gives the address SPEC-1.2")], found

# -- AC-280: a label written by hand is proven -----------------------------------------------------------------------

PLAIN_SPEC = "# SPEC-1 — Wire format\n\n## Frames\n\nx\n\n## Errors\n\ny\n"


@pytest.mark.parametrize("frames", ["Frames", "Frame"], ids=["label-alone", "label-and-reworded"])
def test_ac280_a_label_written_by_hand_is_proven(world, frames):
    """The default branch declares `specs` in the default form, `SPEC-1` holding `## Frames` and `## Errors`, `NOTES.md`
    citing `SPEC-1.frames`; the working tree declares the heading rule `number` `"{label}. "` and writes `## 1. Frames`
    and `## 2. Errors` by hand: the step proves the heading changed by its label alone (ADR-6.2), so the Citation is
    exactly one `E-CITE-STALE` expecting `SPEC-1.1`, whose rewrite `tessr fix --plan` plans. With `## 1. Frame`, the
    heading's text is edited too, and the Citation is `E-CITE-IDENTITY`."""
    repo = local_repo_with(world, {"docs/specs/SPEC-1.md": PLAIN_SPEC, "NOTES.md": "# Notes\n\nFrames: SPEC-1.frames.\n"},
                           LEGACY, "byhand")
    assert world.tessr(repo, "check", "--tree", "HEAD").code == 0
    world.write_config(repo, LEGACY + SPECS_NUMBERED, remote="")
    write_lf(repo / "docs/specs/SPEC-1.md", PLAIN_SPEC.replace("## Frames", f"## 1. {frames}")
             .replace("## Errors", "## 2. Errors"))
    text, data = staged_check(world, repo)
    found = [(error["code"], error["location"], error["expected"]) for error in data.json()["errors"]]
    if frames == "Frames":
        assert (text.code, found) == (1, [("E-CITE-STALE", "NOTES.md:3:9", "SPEC-1.1")]), text.err
        plan = world.tessr(repo, "fix", "--plan", "--json").json()["fix_plan"]
        assert [rewrite["new"] for item in plan["rewrites"] for rewrite in item["rewrites"]] == ["SPEC-1.1"], plan
    else:
        assert (text.code, [(code, at) for code, at, _ in found]) == (1, [("E-CITE-IDENTITY", "NOTES.md:3:9")]), \
            text.err


# -- AC-280: a heading row whose Row form changes --------------------------------------------------------------------

GLOSSARY = """\
schema = 15

[project]
name = "hrows"

[registries.gl]
prefix = "GL"
title = "Glossary"
counter_start = 1

[registries.gl.storage]
kind = "file"
path = "docs/glossary.md"

[registries.gl.rows]
on = "heading"
level = 2
syntax = "{id}: {title}"
"""


def test_ac280_a_heading_row_whose_row_form_changes_stays_bound_and_its_section_citation_is_stale(world):
    """`## GL-1 — Alpha` under the row syntax `{id}: {title}` is a row keyed by its text, `#gl-1-alpha`; the syntax
    becomes `{id} — {title}`, under which the same heading line states its number, and the sections are numbered: the row
    stays bound, and `GL-1.1-usage` is stale with the rewrite `GL-1.1`."""
    text = "# Glossary\n\n## GL-1 — Alpha\n\nThe first.\n\n### 1. Usage\n\nUse alpha.\n"
    repo = local_repo_with(world, {"docs/glossary.md": text, "NOTES.md": "See GL-1.1-usage.\n"}, GLOSSARY, "hrows",
                           adopt=("docs/glossary.md#gl-1-alpha",))
    assert world.tessr(repo, "check", "--tree", "HEAD").code == 0
    world.write_config(repo, GLOSSARY.replace('syntax = "{id}: {title}"', 'syntax = "{id} — {title}"')
                       + SPECS_NUMBERED.replace("specs", "gl"), remote="")
    world.commit_all(repo, "the row syntax and numbered sections, the heading line unchanged")
    found = errors(world, repo)
    assert [(code, at) for code, at, _ in found] == [("E-CITE-STALE", "NOTES.md:1:5")], found
    plan = world.tessr(repo, "fix", "--plan", "--json").json()["fix_plan"]
    assert [rewrite["new"] for item in plan["rewrites"] for rewrite in item["rewrites"]] == ["GL-1.1"], plan
    assert world.tessr(repo, "resolve", "GL-1", "--json").json()["state"] in ("bound", "other-kind"), \
        "the row stays bound by its number"


# -- AC-277: brief of a row draft ------------------------------------------------------------------------------------

def test_ac277_resolve_and_brief_of_a_row_draft_answer_its_row_and_no_draft_is_pending(world):
    remote = world.seeded_remote(DRAFTS_REGISTRIES, DRAFT_FILES)
    a = world.clone(remote, "a")
    draft = world.tessr(a, "mint", "tasks", "A chore", "--provisional", "--json").json()["id"]
    for verb in ("resolve", "brief"):
        answered = world.tessr(a, verb, draft, "--json")
        assert answered.code == 0, (verb, answered.out)
    resolved = world.tessr(a, "resolve", draft, "--json").json()
    assert (resolved["state"], resolved["path"]) == ("draft", "docs/tasks.md"), resolved
    world.git(a, "checkout", "-q", "--", "docs/tasks.md")
    gone = world.tessr(a, "resolve", draft, "--json")
    assert (gone.code, gone.error()["code"], gone.error()["found"]) == (
        1, "E-RESOLVE-PENDING", "no draft of this tree states it"), gone.out


# -- the texts and readings ADR-8.2 and AC-160 write (2026-11-11) --------------------------------------------------

def test_ac160_a_tightened_selections_json_names_its_tree_beside_the_default_branchs_commit(world):
    repo = tight(world)
    main = world.git(repo, "rev-parse", "main")
    world.write_config(repo, TIGHT.replace('history = ["docs/history/**"]', "history = []"), remote="")
    _, data = staged_check(world, repo)
    configuration = data.json()["configuration"]
    assert (configuration.get("tree"), configuration.get("commit"), configuration.get("tightened")) == (
        "staged", main, ["citations.history"]), configuration


@pytest.mark.parametrize("key", ["exclude", "history"])
def test_adr82_a_relocations_citation_patterns_compare_as_multisets_and_one_left_under_the_old_path_is_removed(
        world, key):
    """`citations.<key>` holding two patterns under `docs/notes`, which moves to `docs/notes2`: listed in another order
    in the tree, the change is the relocation alone; with one pattern kept as written under the old path, it matches
    nothing once the files have moved, so it counts as removed: a tightening beside the relocation, never refused."""
    lists = f'[citations]\n{key} = ["docs/notes/a/**", "docs/notes/b/**"]\n'
    base = TIGHT.replace('[citations]\nhistory = ["docs/history/**"]\n', lists)
    repo = local_repo_with(world, TIGHT_FILES, base, f"multiset-{key}")
    (repo / "docs/notes2").mkdir()
    world.git(repo, "mv", "docs/notes/NOTE-1.md", "docs/notes2/NOTE-1.md")
    moved = base.replace('path = "docs/notes"', 'path = "docs/notes2"')
    world.write_config(repo, moved.replace(lists, f'[citations]\n{key} = ["docs/notes2/b/**", "docs/notes2/a/**"]\n'),
                       remote="")
    text, data = staged_check(world, repo)
    assert stamp_block(text.out).configuration == "configuration: staged (relocates notes)", text.out + text.err
    assert "tightened" not in data.json()["configuration"], data.out
    world.write_config(repo, moved.replace(lists, f'[citations]\n{key} = ["docs/notes/a/**", "docs/notes2/b/**"]\n'),
                       remote="")
    text, data = staged_check(world, repo)
    assert "E-CHECK-FORM" not in text.err and data.json()["configuration"].get("tightened") == [f"citations.{key}"], \
        text.out + text.err


# -- AC-290: a plan says would, a write says what it did ---------------------------------------------------------

def test_ac290_registry_migrate_plans_would_and_writes_in_the_past(world):
    """ADR-26.2.24.9: on AC-280's fixture, `registry migrate --plan` prints `would rewrite` for each Citation it
    rewrites and `would append to .tessera/moves:` for each line; the write prints `rewrote` and `appended to
    .tessera/moves:`, then the files it wrote."""
    repo = local_repo_with(world, {"docs/specs/SPEC-1.md": SPEC_1,
                                   "NOTES.md": "Frames: SPEC-1.1-frames. Errors: SPEC-1.2-errors.\n"}, LEGACY, "tense")
    world.write_config(repo, LEGACY + SPECS_NUMBERED.replace('shape = "number"\nsyntax = "{label}. "',
                                                            'shape = "token"\nsyntax = " {{#{label}}}"\nat = "end"'),
                       remote="")
    plan = world.tessr(repo, "registry", "migrate", "specs", "--plan")
    assert plan.code == 0, plan.out + plan.err
    assert any(line.startswith("would append to .tessera/moves: ") for line in plan.out.splitlines()), plan.out
    written = world.tessr(repo, "registry", "migrate", "specs")
    assert written.code == 0, written.out + written.err
    assert any(line.startswith("appended to .tessera/moves: ") for line in written.out.splitlines()), written.out
    assert_plan_then_write(plan.out, written.out)
