"""The identity judge reads each Entry's document ids under that Entry's own declarations: two Entries of two
registries whose documents hold the same bytes (one git blob, one document id) are each read in their own Document
form, so the verdicts do not depend on which Entry the judge builds first."""

from __future__ import annotations

import itertools
import json
import re
from pathlib import Path

import pytest

from support.identity import DEC_DOC, SPEC_DOC, commit, write
from support.world import (FORMS_REGISTRIES, SPEC_FORM, SRC, configured, local_repo_with, path_first, run_bounded,
                           write_lf, write_sitecustomize)
from tessr.citations.identity import _form_tag, _is_form_step
from tessr.config.config import REGISTRIES_FILE, declared_registries
from tessr.foundation.gitio import Git

CHANGED = SPEC_DOC.replace("### 4.1 Registry form\n\nThe registry form names documents.\nIt has two lines.",
                           "### 4.1 Naming\n\nNames are chosen.\nBy a template.")
"""Section 4.1 retitled with a new body: a Citation of it written before is `E-CITE-IDENTITY` in either form."""

SPEC_CITATION = "SPEC-1.4.1"
DEC_CITATION = "DEC-3.4-forms.4-1-registry-form"
"""The one section, `### 4.1 Registry form`, in SPEC's numbered form and in DEC's default (slug) form."""

EXPECTED = {
    SPEC_CITATION: ("E-CITE-IDENTITY", '"Registry form"', '"Naming"'),
    DEC_CITATION: ("E-CITE-IDENTITY", '"4.1 Registry form"', "no section at DEC-3.4-forms.4-1-registry-form"),
}


def shared_blob(world, name: str, citing: str) -> Path:
    """SPEC-1 and DEC-3 holding the same bytes, one git blob read in two Document forms; `docs/plan.md` holding
    `citing`, committed; then both documents rewriting 4.1, DEC-3 also gaining a line so the two blobs part."""
    repo = local_repo_with(world, {"docs/spec/SPEC-1.md": SPEC_DOC, "docs/dec/DEC-3.md": SPEC_DOC}, FORMS_REGISTRIES,
                           name=name)
    commit(world, repo, {"docs/plan.md": citing}, "plan cites 4.1 in both registries")
    commit(world, repo, {"docs/spec/SPEC-1.md": CHANGED, "docs/dec/DEC-3.md": CHANGED + "\nOne more line.\n"},
           "4.1 rewritten in both")
    return repo


def by_address(out: str) -> dict[str, tuple[str, str, str]]:
    """Each finding of `check --json`, by the Citation its message opens with."""
    found = {}
    for error in json.loads(out)["errors"]:
        address = error["message"].split(" ", 1)[0]
        assert address not in found, f"two findings for {address}: {out}"
        found[address] = (error["code"], error["expected"], error["found"])
    return found


def test_the_citing_order_changes_no_verdict_of_a_shared_document(world):
    """The judge builds Entries in the order their Citations come: each order of the two lines gives each Citation
    its own registry's verdict. While one owner set served every Entry, the first Entry built claimed the shared
    blob, and the other Entry's Citation was read in the first one's form: `E-CITE-SECTION`, or no finding at all."""
    for name, order in (("spec-first", (SPEC_CITATION, DEC_CITATION)), ("dec-first", (DEC_CITATION, SPEC_CITATION))):
        repo = shared_blob(world, name, "# Plan\n\n" + "".join(f"See {address}.\n" for address in order))
        result = world.tessr(repo, "check", "--tree", "HEAD", "--json")
        assert result.code == 1, f"{name}: exit {result.code}\n{result.out}\n{result.err}"
        assert by_address(result.out) == EXPECTED, f"{name}: the citing order changed a verdict\n{result.out}"


ORDER_ENV = "TESSR_TEST_BUILD_ORDER"
PERMUTED = """import os, sys
if "tessr.engine.engine" in sys.orig_argv:
    from tessr.citations import identity
    candidates = identity.CitationJudge.candidates

    def permuted(self, tree, table):
        cited, judgements = candidates(self, tree, table)
        with open(os.environ["{order}"], encoding="utf-8") as told:
            order = [int(i) for i in told.read().split(",")]
        if sorted(order) != list(range(len(cited))):
            raise AssertionError(f"build order {{order}} for {{len(cited)}} cited Citations")
        with open(os.environ["{order}"] + ".applied", "a", encoding="utf-8") as applied:
            applied.write(",".join(map(str, order)) + "\\n")
        return [cited[i] for i in order], judgements

    identity.CitationJudge.candidates = permuted
"""
"""A `sitecustomize` under which the engine's identity judge builds its Entries in the order the file `ORDER_ENV`
names gives its cited Citations, read at each judgement: the same tree, any build order. Each order applied is
appended to that file's `.applied` twin, so a shim that never reached the judge fails the test instead of passing
it."""


def permuting(world, repo: Path) -> tuple[dict[str, str], Path]:
    """The environment that loads `PERMUTED` into the engine `repo`'s commands start, and the order file it reads; the
    engine the fixture started is stopped, so the next command starts one under the shim."""
    shim = world.root / "permuted-build"
    shim.mkdir(exist_ok=True)
    write_sitecustomize(shim, PERMUTED.format(order=ORDER_ENV))
    order = shim / "order"
    stopped = world.tessr(repo, "system", "engine", "stop")
    assert stopped.code == 0, f"engine stop: exit {stopped.code}\n{stopped.out}{stopped.err}"
    return {"PYTHONPATH": path_first(shim, str(SRC)), ORDER_ENV: str(order)}, order


def test_every_build_order_prints_byte_identical_verdicts(world):
    """Four Citations, two of each Entry, the Entries' documents one blob: `check --json` prints the same bytes
    whichever order the judge builds them in, all 24, and every Citation has its own registry's verdict."""
    citing = ("# Plan\n\n"
              f"See {SPEC_CITATION}.\nSee {DEC_CITATION}.\n"
              "The slot SPEC-1.4.2.D4 holds.\nAnd DEC-3.4-forms.4-2-document-form.\n")
    repo = shared_blob(world, "repo", citing)
    env, order_file = permuting(world, repo)
    outputs = {}
    for order in itertools.permutations(range(4)):
        applied = ",".join(map(str, order))
        write_lf(order_file, applied)
        result = world.tessr(repo, "check", "--tree", "HEAD", "--json", env=env)
        assert result.code == 1, f"order {applied}: exit {result.code}\n{result.out}\n{result.err}"
        outputs[order] = result.out
    told = order_file.with_name("order.applied").read_text(encoding="utf-8").splitlines()
    assert sorted(set(told)) == sorted(",".join(map(str, order)) for order in outputs), \
        f"the judge built in {len(set(told))} of the 24 orders: {told}"
    first = outputs[(0, 1, 2, 3)]
    differ = {",".join(map(str, order)): out for order, out in outputs.items() if out != first}
    assert not differ, f"{len(differ)} of 24 build orders print other bytes than 0,1,2,3:\n{first}\n" + "\n".join(
        f"{order}:\n{out}" for order, out in differ.items())
    assert by_address(first) == EXPECTED, first


def test_a_form_step_after_a_relocation_is_read_under_the_declaration_that_owns_the_step(world):
    """SPEC-1 cited at `SPEC-1.4.1`, then moved to `docs/specs` with an edit (a new blob, its timeline crossing the
    relocation), then given the default form, then a later commit: the Citation is `E-CITE-STALE` naming the form
    commit. Each step's document id is read under the declaration that owns it, the relocated one past the move; read
    under the declaration of the document the Citation was written against, the form commit would read in the former
    form and the change would surface at the tip, naming the wrong commit."""
    repo = local_repo_with(world, {"docs/spec/SPEC-1.md": SPEC_DOC}, FORMS_REGISTRIES, name="relocated")
    commit(world, repo, {"docs/plan.md": "# Plan\n\nSee SPEC-1.4.1.\n"}, "plan cites 4.1")
    moved = FORMS_REGISTRIES.replace('path = "docs/spec"', 'path = "docs/specs"')
    world.write_config(repo, moved, remote="")
    world.git(repo, "mv", "docs/spec", "docs/specs")
    write_lf(repo / "docs/specs/SPEC-1.md", SPEC_DOC.replace("Intro.", "Intro, moved."))
    world.commit_all(repo, "spec relocated, its intro edited")
    world.write_config(repo, moved.replace(SPEC_FORM, ""), remote="")
    form = world.commit_all(repo, "spec takes the default form")
    commit(world, repo, {"notes.md": "# Notes\n"}, "a later commit")
    result = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert result.code == 1, f"exit {result.code}\n{result.out}\n{result.err}"
    assert [(error["code"], error["message"]) for error in result.json()["errors"]] == [
        ("E-CITE-STALE", f'SPEC-1.4.1 cites "Registry form", which the form declared by commit {form[:12]} (Test) gives '
                         "the address SPEC-1.4-forms.4-1-registry-form")], result.out


MOVED = FORMS_REGISTRIES.replace('path = "docs/spec"', 'path = "docs/specs"')
"""`FORMS_REGISTRIES` with `spec` relocated to `docs/specs`, still in its numbered form."""
RETITLED = 'title = "Specifications"'
"""A change to `spec`'s declaration that leaves its storage and its form as they were."""


def test_a_configuration_only_commit_before_a_relocation_is_read_under_the_former_declaration(world):
    """SPEC-1 cited at `SPEC-1.4.1`; then a commit changing only the configuration (`spec` retitled, storage and form
    kept); then the move to `docs/specs` with an edit; then the default form: the Citation is `E-CITE-STALE` naming
    the form commit. The configuration-only commit's document id is the one the Citation was written against, owned
    by the former declaration, and is read in the numbered form that commit declares; read under the relocated
    declaration, which that commit does not declare, it is read in the tip's default form, a form step at the
    retitle that no section survives: `E-CITE-IDENTITY` naming the retitle."""
    repo = local_repo_with(world, {"docs/spec/SPEC-1.md": SPEC_DOC}, FORMS_REGISTRIES, name="configured")
    commit(world, repo, {"docs/plan.md": "# Plan\n\nSee SPEC-1.4.1.\n"}, "plan cites 4.1")
    world.write_config(repo, FORMS_REGISTRIES.replace('title = "Specs"', RETITLED), remote="")
    world.commit_all(repo, "spec retitled, nothing else")
    moved = MOVED.replace('title = "Specs"', RETITLED)
    world.write_config(repo, moved, remote="")
    world.git(repo, "mv", "docs/spec", "docs/specs")
    write_lf(repo / "docs/specs/SPEC-1.md", SPEC_DOC.replace("Intro.", "Intro, moved."))
    world.commit_all(repo, "spec relocated, its intro edited")
    world.write_config(repo, moved.replace(SPEC_FORM, ""), remote="")
    form = world.commit_all(repo, "spec takes the default form")
    result = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert result.code == 1, f"exit {result.code}\n{result.out}\n{result.err}"
    assert [(error["code"], error["message"]) for error in result.json()["errors"]] == [
        ("E-CITE-STALE", f'SPEC-1.4.1 cites "Registry form", which the form declared by commit {form[:12]} (Test) gives '
                         "the address SPEC-1.4-forms.4-1-registry-form")], result.out


SCHEMA_8 = FORMS_REGISTRIES.replace("schema = 14\n", "schema = 8\n", 1) + '\n[allocator]\nremote = ""\n'
"""`FORMS_REGISTRIES` at schema 8, a schema this build does not read: a commit declaring it is before the readable
boundary."""


def test_the_readable_boundary_before_a_relocation_is_read_under_the_former_declaration(world):
    """SPEC-1 cited at `SPEC-1.4.1` under schema 8; then the bump to schema 14, the readable boundary; then the move
    to `docs/specs` with an edit; then the default form: the Citation is `E-CITE-HISTORY`, and at the boundary
    `SPEC-1.4.1` holds "Registry form", the boundary's document id read under the former declaration in the numbered
    form the boundary declares. Read under the relocated declaration, which the boundary does not declare, it is read
    in the tip's default form, where `SPEC-1.4.1` holds no section. The move carries an edit so the boundary's
    document id is the former storage's alone."""
    repo = world.repo("bounded")
    world.write_config(repo, SCHEMA_8, remote=None)
    write(repo, {"docs/spec/SPEC-1.md": SPEC_DOC, "docs/plan.md": "# Plan\n\nSee SPEC-1.4.1.\n"})
    written = world.commit_all(repo, "spec under schema 8, plan cites 4.1")
    world.write_config(repo, FORMS_REGISTRIES, remote="")
    boundary = world.commit_all(repo, "the bump to schema 14")
    for argv in (("setup", "converge", "--json"), ("adopt", "docs/spec", "--json")):
        result = world.tessr(repo, *argv)
        assert result.code == 0, f"{argv}: {result.out}{result.err}"
    world.write_config(repo, MOVED, remote="")
    world.git(repo, "mv", "docs/spec", "docs/specs")
    write_lf(repo / "docs/specs/SPEC-1.md", SPEC_DOC.replace("Intro.", "Intro, moved."))
    world.commit_all(repo, "spec relocated, its intro edited")
    world.write_config(repo, MOVED.replace(SPEC_FORM, ""), remote="")
    world.commit_all(repo, "spec takes the default form")
    result = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert result.code == 1, f"exit {result.code}\n{result.out}\n{result.err}"
    assert [(error["code"], error["message"]) for error in result.json()["errors"]] == [
        ("E-CITE-HISTORY", f"SPEC-1.4.1 was written at commit {written[:12]}, before commit {boundary[:12]}, the "
                           f'oldest whose configuration this build reads; at {boundary[:12]}, SPEC-1.4.1 holds '
                           '"Registry form"')], result.out


def test_an_exact_relocation_reads_the_judged_tree_under_the_relocated_declaration(world):
    """SPEC-1 cited at `SPEC-1.4.1`, moved to `docs/specs` with its bytes unchanged, then given the default form: the
    Citation is `E-CITE-STALE` naming the form commit, as it is when the move carries an edit and when there is no
    move, and as `tessr resolve SPEC-1.4.1` refuses it at the tip. The one document id is the Entry's on both sides
    of the move; owned by the former declaration alone, the judged tree is read in the numbered form and the
    Citation resolves."""
    repo = local_repo_with(world, {"docs/spec/SPEC-1.md": SPEC_DOC}, FORMS_REGISTRIES, name="exact")
    commit(world, repo, {"docs/plan.md": "# Plan\n\nSee SPEC-1.4.1.\n"}, "plan cites 4.1")
    world.write_config(repo, MOVED, remote="")
    world.git(repo, "mv", "docs/spec", "docs/specs")
    world.commit_all(repo, "spec relocated, bytes unchanged")
    world.write_config(repo, MOVED.replace(SPEC_FORM, ""), remote="")
    form = world.commit_all(repo, "spec takes the default form")
    resolved = world.tessr(repo, "resolve", "SPEC-1.4.1")
    assert resolved.code == 1 and "E-RESOLVE-SECTION" in resolved.err, f"{resolved.out}{resolved.err}"
    result = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert result.code == 1, f"exit {result.code}\n{result.out}\n{result.err}"
    assert [(error["code"], error["message"]) for error in result.json()["errors"]] == [
        ("E-CITE-STALE", f'SPEC-1.4.1 cites "Registry form", which the form declared by commit {form[:12]} (Test) gives '
                         "the address SPEC-1.4-forms.4-1-registry-form")], result.out


def test_a_relocation_moved_back_reads_each_side_under_its_own_declaration(world):
    """SPEC-1 cited at `SPEC-1.4.1`, moved to `docs/specs` with its bytes unchanged, given the default form there, then
    moved back to `docs/spec`, bytes unchanged again: one (path, document id) is the Entry's state both before the
    first move, under the numbered form, and in the judged tree, under the default form. Each is read under its own
    declaration, so the Citation is `E-CITE-STALE` naming the form commit; owned by the oldest declaration, the
    judged tree would read in the numbered form and the Citation would resolve."""
    repo = local_repo_with(world, {"docs/spec/SPEC-1.md": SPEC_DOC}, FORMS_REGISTRIES, name="back")
    commit(world, repo, {"docs/plan.md": "# Plan\n\nSee SPEC-1.4.1.\n"}, "plan cites 4.1")
    world.write_config(repo, MOVED, remote="")
    world.git(repo, "mv", "docs/spec", "docs/specs")
    world.commit_all(repo, "spec relocated, bytes unchanged")
    world.write_config(repo, MOVED.replace(SPEC_FORM, ""), remote="")
    form = world.commit_all(repo, "spec takes the default form")
    world.write_config(repo, FORMS_REGISTRIES.replace(SPEC_FORM, ""), remote="")
    world.git(repo, "mv", "docs/specs", "docs/spec")
    world.commit_all(repo, "spec relocated back, bytes unchanged")
    resolved = world.tessr(repo, "resolve", "SPEC-1.4.1")
    assert resolved.code == 1 and "E-RESOLVE-SECTION" in resolved.err, f"{resolved.out}{resolved.err}"
    result = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert result.code == 1, f"exit {result.code}\n{result.out}\n{result.err}"
    assert [(error["code"], error["message"]) for error in result.json()["errors"]] == [
        ("E-CITE-STALE", f'SPEC-1.4.1 cites "Registry form", which the form declared by commit {form[:12]} (Test) gives '
                         "the address SPEC-1.4-forms.4-1-registry-form")], result.out


def merging_with_a_relocation(world, name: str, judged_before: bool) -> list[tuple[str, str]]:
    """A branch cites `SPEC-1.4.1` in the numbered form; main gives `spec` the default form; during their merge the
    working tree alone moves `spec` to `docs/specs`. With `judged_before`, `check` judges the merge once before the
    move. The findings of `check --tree worktree` after the move."""
    repo = local_repo_with(world, {"docs/spec/SPEC-1.md": SPEC_DOC}, FORMS_REGISTRIES, name=name)
    world.git(repo, "switch", "-q", "-c", "b")
    commit(world, repo, {"branch.md": "# Branch\n\nSee SPEC-1.4.1.\n"}, "the branch cites 4.1")
    world.git(repo, "switch", "-q", "main")
    world.write_config(repo, FORMS_REGISTRIES.replace(SPEC_FORM, ""), remote="")
    world.commit_all(repo, "spec takes the default form")
    world.git(repo, "merge", "-q", "--no-ff", "--no-commit", "b")
    if judged_before:
        assert world.tessr(repo, "check", "--tree", "worktree", "--json").code == 1
    world.write_config(repo, MOVED.replace(SPEC_FORM, ""), remote="")
    (repo / "docs/spec").rename(repo / "docs/specs")
    assert world.git(repo, "diff", "--cached", "--name-only", "HEAD") == "branch.md", "the premise: only the merge staged"
    result = world.tessr(repo, "check", "--tree", "worktree", "--json")
    assert result.code == 1, f"exit {result.code}\n{result.out}\n{result.err}"
    return [(error["code"], error["message"]) for error in result.json()["errors"]]


def test_a_merged_citation_during_a_merge_is_read_under_the_index_declaration(world):
    """The Citation enters the judged tree at the index: its introducing commit's document is read under the index's
    declaration, `docs/spec`, in the numbered form that commit declares, and the Citation is `E-CITE-STALE`, as it is
    without the move (a relocation keeps every identity verdict). Read under the working tree's declaration, a
    relocation that commit does not declare, it is read in the default form, where `SPEC-1.4.1` held no section:
    `E-CITE-SECTION`."""
    assert merging_with_a_relocation(world, "merging", judged_before=False) == [
        ("E-CITE-STALE", 'SPEC-1.4.1 cites "Registry form", which your change\'s form gives the address '
                         "SPEC-1.4-forms.4-1-registry-form")]


def test_a_merged_citation_s_verdict_does_not_depend_on_an_earlier_judgement(world):
    """The same tree, judged cold and judged after the merge was judged once before the move: the same findings."""
    assert merging_with_a_relocation(world, "cold", judged_before=False) == \
        merging_with_a_relocation(world, "warm", judged_before=True)


def test_fix_during_the_merge_stages_the_form_and_the_relocation_its_rewrite_follows(world):
    """ADR-26.2.5: the merge's rewrite of `SPEC-1.4.1` follows the form of the tree's own change, and SPEC-1 moved
    with it in the working tree, not staged: `tessr fix`'s `next:` stages the configuration file and SPEC-1 at both
    its paths with the rewritten file. Pasted whole, then committed, it leaves the working tree clean and a merge
    commit whose own tree `check` judges with no finding; staging the rewritten file alone would commit a Citation
    the index reads under a declaration that holds no file at its path."""
    merging_with_a_relocation(world, "fixed", judged_before=False)
    repo = world.root / "fixed"
    fixed = world.tessr(repo, "fix", "--json")
    assert fixed.code == 0, fixed.out + fixed.err
    line = fixed.json()["next"]
    assert line == "git add .tessera/registries.toml branch.md docs/spec/SPEC-1.md docs/specs/SPEC-1.md", \
        f"fix's next, given the relocation unstaged: {line!r}"
    pasted = line + ' && git commit -q -m "Merge b, with what tessr fix wrote"'
    ran = run_bounded(["sh", "-c", pasted], cwd=repo, env=world.env, capture_output=True, encoding="utf-8")
    assert ran.returncode == 0, f"{pasted}\n{ran.stdout}{ran.stderr}"
    assert world.git(repo, "status", "--porcelain") == "", "the next left changes out of its commit"
    committed = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert (committed.code, committed.json()["errors"]) == (0, []), committed.out + committed.err


DECLARATIONS = {
    "numbered": FORMS_REGISTRIES,
    "numbered-moved": MOVED,
    "default": FORMS_REGISTRIES.replace(SPEC_FORM, ""),
    "default-moved": MOVED.replace(SPEC_FORM, ""),
    "numbered-renamed": FORMS_REGISTRIES.replace('path = "docs/spec"\n', 'path = "docs/spec"\nfile_name = "S-{n}.md"\n'),
    "numbered-retitled": FORMS_REGISTRIES.replace('title = "Specs"', 'title = "Specifications"'),
}
"""`spec` declared in two forms, two storage paths and two file-name templates, and once retitled alone."""


def test_a_lineage_record_s_key_holds_every_input_of_a_form_step(world):
    """The `lineage` record's key reads each step's declaration through `_form_tag`: two declarations whose step is a
    form step (`_is_form_step`, two Document forms whatever their storage, ADR-6.2) never share a tag, so a lineage
    judged across a form step is never the answer for one judged without it, a cold and a warm engine alike."""
    repo = world.repo("declarations")
    git = Git(repo)
    declared = {name: declared_registries(git, {REGISTRIES_FILE: configured(text, "").encode("utf-8")})["spec"]
                for name, text in DECLARATIONS.items()}
    steps = {True: 0, False: 0}
    for (one, a), (other, b) in itertools.combinations(declared.items(), 2):
        step = _is_form_step(a, b)
        assert not step or _form_tag(a) != _form_tag(b), f"{one} and {other}: a form step under one tag"
        steps[step] += 1
    assert steps == {True: 8, False: 7}, f"the premise: each numbered declaration and each default one is a form step; {steps}"


def test_a_configuration_only_commit_before_a_relocation_reads_a_later_rename_in_the_former_form(world):
    """SPEC-1.4.1 cited; a commit retitling `spec` alone; the move to `docs/specs` that also renames 4.1 in place, its
    body kept, in the numbered form; then the default form: the Citation is `E-CITE-STALE` naming the form commit, the
    rename in place followed at the move. Read under the relocated declaration, the retitle would be read in the tip's
    default form, a form step there, and the rename at the move a form step with an edited heading: a break."""
    repo = local_repo_with(world, {"docs/spec/SPEC-1.md": SPEC_DOC}, FORMS_REGISTRIES, name="configured-renamed")
    commit(world, repo, {"docs/plan.md": "# Plan\n\nSee SPEC-1.4.1.\n"}, "plan cites 4.1")
    world.write_config(repo, FORMS_REGISTRIES.replace('title = "Specs"', 'title = "Specifications"'), remote="")
    world.commit_all(repo, "spec retitled, nothing else")
    moved = MOVED.replace('title = "Specs"', 'title = "Specifications"')
    world.write_config(repo, moved, remote="")
    world.git(repo, "mv", "docs/spec", "docs/specs")
    renamed = SPEC_DOC.replace("### 4.1 Registry form", "### 4.1 Naming form")
    write_lf(repo / "docs/specs/SPEC-1.md", renamed)
    world.commit_all(repo, "spec relocated, 4.1 renamed in place")
    world.write_config(repo, moved.replace(SPEC_FORM, ""), remote="")
    form = world.commit_all(repo, "spec takes the default form")
    result = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert result.code == 1, f"exit {result.code}\n{result.out}\n{result.err}"
    assert [(error["code"], error["message"]) for error in result.json()["errors"]] == [
        ("E-CITE-STALE", f'SPEC-1.4.1 cites "Registry form", which the form declared by commit {form[:12]} (Test) gives '
                         "the address SPEC-1.4-forms.4-1-naming-form")], result.out


def test_a_merged_citation_follows_the_index_s_rename_then_the_working_tree_s_form(world):
    """A branch cites SPEC-1.4.1; main renames 4.1 in place, its body kept; during their merge the working tree alone
    gives `spec` the default form: the Citation is `E-CITE-STALE`, the rename followed at the index, read in the
    index's numbered form, then the form followed at the working tree. Straight from the merged commit to the working
    tree, or with the index read in the working tree's form, the rename and the form would be one step: a break."""
    repo = local_repo_with(world, {"docs/spec/SPEC-1.md": SPEC_DOC}, FORMS_REGISTRIES, name="merged-renamed")
    world.git(repo, "switch", "-q", "-c", "b")
    commit(world, repo, {"branch.md": "# Branch\n\nSee SPEC-1.4.1.\n"}, "the branch cites 4.1")
    world.git(repo, "switch", "-q", "main")
    commit(world, repo, {"docs/spec/SPEC-1.md": SPEC_DOC.replace("### 4.1 Registry form", "### 4.1 Naming form")},
           "4.1 renamed in place")
    world.git(repo, "merge", "-q", "--no-ff", "--no-commit", "b")
    world.write_config(repo, FORMS_REGISTRIES.replace(SPEC_FORM, ""), remote="")
    result = world.tessr(repo, "check", "--tree", "worktree", "--json")
    assert result.code == 1, f"exit {result.code}\n{result.out}\n{result.err}"
    assert [(error["code"], error["message"]) for error in result.json()["errors"]] == [
        ("E-CITE-STALE", 'SPEC-1.4.1 cites "Registry form", which your change\'s form gives the address '
                         "SPEC-1.4-forms.4-1-naming-form")], result.out


def test_a_slug_policy_change_is_a_form_step(world):
    """`DEC-3.section` cites `## Ελληνικά`, its `ascii` slug; a commit declares `slugs = "unicode"`: the Citation is
    `E-CITE-STALE` naming that commit as the form commit, the Address `DEC-3.ελληνικά` its slug there (ADR-6.2: the
    Document form a side is read in includes its slug policy)."""
    greek = "# DEC-3\n\n## Ελληνικά\n\nSome text.\n"
    repo = local_repo_with(world, {"docs/dec/DEC-3.md": greek}, FORMS_REGISTRIES, name="slugs")
    commit(world, repo, {"docs/plan.md": "# Plan\n\nSee DEC-3.section.\n"}, "plan cites the Greek section")
    world.write_config(repo, FORMS_REGISTRIES.replace('name = "forms"\n', 'name = "forms"\nslugs = "unicode"\n'),
                       remote="")
    form = world.commit_all(repo, "unicode slugs")
    result = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert result.code == 1, f"exit {result.code}\n{result.out}\n{result.err}"
    assert [(error["code"], error["message"]) for error in result.json()["errors"]] == [
        ("E-CITE-STALE", f'DEC-3.section cites "Ελληνικά", which the form declared by commit {form[:12]} (Test) gives '
                         "the address DEC-3.ελληνικά")], result.out


def reformed_working_tree(world, name: str, judged_before: bool) -> list[tuple[str, str]]:
    """SPEC-1.4.1 cited, then 4.1 renamed in place, its body kept, so its Citation's lineage is walked; with
    `judged_before`, the clean working tree judged once; then the working tree alone gives `spec` the default form, its
    bytes unchanged. The findings of `check --tree worktree` then."""
    repo = local_repo_with(world, {"docs/spec/SPEC-1.md": SPEC_DOC}, FORMS_REGISTRIES, name=name)
    commit(world, repo, {"docs/plan.md": "# Plan\n\nSee SPEC-1.4.1.\n"}, "plan cites 4.1")
    commit(world, repo, {"docs/spec/SPEC-1.md": SPEC_DOC.replace("### 4.1 Registry form", "### 4.1 Naming form")},
           "4.1 renamed in place")
    if judged_before:
        assert world.tessr(repo, "check", "--tree", "worktree", "--json").code == 0
    world.write_config(repo, FORMS_REGISTRIES.replace(SPEC_FORM, ""), remote="")
    result = world.tessr(repo, "check", "--tree", "worktree", "--json")
    return [(error["code"], error["message"]) for error in result.json()["errors"]]


def test_a_lineage_record_is_keyed_by_each_step_s_form(world):
    """The same steps and document ids, the working tree read first in the numbered form, where the rename in place
    resolves, and then in the default one: the second judgement is not answered by the first one's `lineage` record,
    and gives what a cold engine gives."""
    cold = reformed_working_tree(world, "reformed-cold", judged_before=False)
    assert cold == [("E-CITE-STALE", 'SPEC-1.4.1 cites "Registry form", which your change\'s form gives the address '
                                     "SPEC-1.4-forms.4-1-naming-form")], cold
    assert reformed_working_tree(world, "reformed-warm", judged_before=True) == cold


def test_a_slug_policy_brought_by_a_merge_names_the_merged_side_s_form_commit(world):
    """`DEC-3.section` cites `## Ελληνικά` on main; a branch commits an unrelated note, then `slugs = "unicode"`;
    main merges it: the Citation is `E-CITE-STALE` naming the branch's slug commit, brought by the merge. The side's
    commits are compared in their slug policy too: compared in the Document form alone, the note's commit would read
    as declaring the same form and would be named."""
    greek = "# DEC-3\n\n## Ελληνικά\n\nSome text.\n"
    repo = local_repo_with(world, {"docs/dec/DEC-3.md": greek}, FORMS_REGISTRIES, name="merged-slugs")
    commit(world, repo, {"docs/plan.md": "# Plan\n\nSee DEC-3.section.\n"}, "plan cites the Greek section")
    world.git(repo, "switch", "-q", "-c", "b")
    commit(world, repo, {"notes.md": "# Notes\n"}, "a note on the branch")
    world.write_config(repo, FORMS_REGISTRIES.replace('name = "forms"\n', 'name = "forms"\nslugs = "unicode"\n'),
                       remote="")
    form = world.commit_all(repo, "unicode slugs on the branch")
    world.git(repo, "switch", "-q", "main")
    world.git(repo, "merge", "-q", "--no-ff", "-m", "the merge of b", "b")
    merge = world.git(repo, "rev-parse", "HEAD")
    result = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert result.code == 1, f"exit {result.code}\n{result.out}\n{result.err}"
    assert [(error["code"], error["message"]) for error in result.json()["errors"]] == [
        ("E-CITE-STALE", f'DEC-3.section cites "Ελληνικά", which the form declared by commit {form[:12]} (Test) gives '
                         f"the address DEC-3.ελληνικά, brought by merge {merge[:12]}")], result.out


@pytest.mark.parametrize("warm", [False, True], ids=["cold", "warm"])
def test_a_merge_that_relocates_the_registry_keeps_its_merged_citation_s_verdict(world, warm):
    """A branch cites `SPEC-1.4.1`; main renames 4.1 in place, its body kept, so the Address still holds it and the
    Citation resolves during the merge. The merge also moves `spec` to `docs/specs`: staged, then committed, the
    Citation still resolves (a relocation keeps every identity verdict). The introducing commit's document lies in the
    storage that commit declares, `docs/spec`, which a diff limited to the entry point's storage never sees. `warm`:
    the merge judged once before the move, a cold engine and a warm one giving the same findings."""
    repo = local_repo_with(world, {"docs/spec/SPEC-1.md": SPEC_DOC}, FORMS_REGISTRIES, name="merge-relocates")
    world.git(repo, "switch", "-q", "-c", "b")
    commit(world, repo, {"branch.md": "# Branch\n\nSee SPEC-1.4.1.\n"}, "the branch cites 4.1")
    world.git(repo, "switch", "-q", "main")
    commit(world, repo, {"docs/spec/SPEC-1.md": SPEC_DOC.replace("### 4.1 Registry form", "### 4.1 Naming form")},
           "main renames 4.1 in place")
    world.git(repo, "merge", "-q", "--no-ff", "--no-commit", "b")
    if warm:
        assert world.tessr(repo, "check", "--tree", "staged", "--json").json()["errors"] == []
    world.write_config(repo, MOVED, remote="")
    world.git(repo, "mv", "docs/spec", "docs/specs")
    world.git(repo, "add", "-A")
    for tree in ("staged", "worktree"):
        result = world.tessr(repo, "check", "--tree", tree, "--json")
        assert (result.code, result.json()["errors"]) == (0, []), f"{tree}: {result.out}"
    world.git(repo, "commit", "-q", "-m", "the merge of b, spec relocated")
    result = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert (result.code, result.json()["errors"]) == (0, []), result.out


def test_a_merge_that_relocates_the_registry_reads_its_merged_citation_in_the_introducing_form(world):
    """A branch cites `SPEC-1.4.1` in the numbered form; main gives `spec` the default form; the merge also moves
    `spec` to `docs/specs`: the Citation is `E-CITE-STALE`, its document read in the storage and the numbered form the
    introducing commit declares, the form followed to the default one. Read under the relocated declaration, which that
    commit does not declare, it would be read in the default form, where `SPEC-1.4.1` held no section."""
    repo = local_repo_with(world, {"docs/spec/SPEC-1.md": SPEC_DOC}, FORMS_REGISTRIES, name="merge-relocates-form")
    world.git(repo, "switch", "-q", "-c", "b")
    commit(world, repo, {"branch.md": "# Branch\n\nSee SPEC-1.4.1.\n"}, "the branch cites 4.1")
    world.git(repo, "switch", "-q", "main")
    world.write_config(repo, FORMS_REGISTRIES.replace(SPEC_FORM, ""), remote="")
    world.commit_all(repo, "spec takes the default form")
    world.git(repo, "merge", "-q", "--no-ff", "--no-commit", "b")
    world.write_config(repo, MOVED.replace(SPEC_FORM, ""), remote="")
    world.git(repo, "mv", "docs/spec", "docs/specs")
    world.git(repo, "add", "-A")
    for tree in ("staged", "worktree"):
        result = world.tessr(repo, "check", "--tree", tree, "--json")
        assert result.code == 1, f"{tree}: exit {result.code}\n{result.out}\n{result.err}"
        assert [(error["code"], error["expected"]) for error in result.json()["errors"]] == [
            ("E-CITE-STALE", "SPEC-1.4-forms.4-1-registry-form")], f"{tree}: {result.out}"


ROWS = """\
schema = 14

[project]
name = "rows"

[registries.crit]
prefix = "CRIT"
title = "Criteria"
counter_start = 1

[registries.crit.storage]
kind = "file"
path = "docs/criteria.md"

[registries.crit.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"
"""
"""A file registry, one row per `## CRIT-n — title` heading of `docs/criteria.md`."""
CRITERIA = "# Criteria\n\n## CRIT-1 — One\n\nBody one.\n\n### Alpha\n\nAlpha body.\n\n### Beta\n\nBeta body.\n"


def test_a_merge_that_relocates_a_file_registry_reads_its_merged_citation_in_the_introducing_file(world):
    """A branch cites `CRIT-1.alpha`, a section of the row CRIT-1; main renames it in place to "Alpha prime", its body
    kept; the merge also moves the file to `docs/crit.md`. The introducing commit declares the former file: the row is
    found there by its key and its lineage followed, so the Citation is `E-CITE-STALE` naming the rename in place:
    your merge, staged and in the working tree; the merge commit, committed; as without the move. Looked for in the
    relocated file alone, which the introducing commit does not hold, the row is never found, and the Citation falls
    to `E-CITE-IDENTITY` naming the oldest commit."""
    repo = local_repo_with(world, {"docs/criteria.md": CRITERIA}, ROWS, name="rows-relocated")
    world.git(repo, "switch", "-q", "-c", "b")
    branch = commit(world, repo, {"branch.md": "# Branch\n\nSee CRIT-1.alpha.\n"}, "the branch cites alpha")
    world.git(repo, "switch", "-q", "main")
    commit(world, repo, {"docs/criteria.md": CRITERIA.replace("### Alpha\n", "### Alpha prime\n")}, "alpha renamed in place")
    world.git(repo, "merge", "-q", "--no-ff", "--no-commit", "b")
    world.write_config(repo, ROWS.replace('path = "docs/criteria.md"', 'path = "docs/crit.md"'), remote="")
    world.git(repo, "mv", "docs/criteria.md", "docs/crit.md")
    world.git(repo, "add", "-A")
    merging = f"your merge of {branch[:12]} renames"
    for tree in ("staged", "worktree", "HEAD"):
        step = merging
        if tree == "HEAD":
            step = f"commit {world.commit_all(repo, 'the merge of b, the file relocated')[:12]} (Test) renamed"
        result = world.tessr(repo, "check", "--tree", tree, "--json")
        assert result.code == 1, f"{tree}: exit {result.code}\n{result.out}\n{result.err}"
        assert [(error["code"], error["message"]) for error in result.json()["errors"]] == [
            ("E-CITE-STALE", f'CRIT-1.alpha cites "Alpha", which {step} in place to "Alpha prime" at '
                             "CRIT-1.alpha-prime")], f"{tree}: {result.out}"


ADR = """\
schema = 14

[project]
name = "prefixed"

[registries.adr]
prefix = "PROP"
title = "Proposals"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
file_name = "{PREFIX}-{n}.md"
""" + SPEC_FORM.replace("registries.spec", "registries.adr")
"""`adr` in the numbered form under the prefix `PROP`, its files named by their prefix."""
DEC = ADR.replace('prefix = "PROP"', 'prefix = "DEC"')


def prefixed_then_relocated(world, name: str, relocate: bool, warm: bool = False) -> list[tuple[str, str]]:
    """A branch's line cites `DEC-1.4.1` while its commit declares `adr` under `PROP`; main changes the prefix to
    `DEC`, then (with `relocate`) moves `adr` to `docs/dec`, then renumbers 4.1 to 4.3, title and body kept; the merge
    of the branch. The findings of `check --tree HEAD` on the merge, the one on `DEC-1.4.1`'s line; with `warm`, the
    engine judged the tree once before the renumbering."""
    document = SPEC_DOC.replace("# Spec 1", "# PROP-1")
    repo = local_repo_with(world, {"docs/adr/PROP-1.md": document}, ADR, name=name)
    world.git(repo, "switch", "-q", "-c", "b")
    commit(world, repo, {"branch.md": "# Branch\n\nSee DEC-1.4.1.\n"}, "the branch cites DEC-1.4.1")
    world.git(repo, "switch", "-q", "main")
    world.write_config(repo, DEC, remote="")
    assert world.tessr(repo, "fix", "--json").code == 0
    world.commit_all(repo, "PROP becomes DEC")
    assert world.tessr(repo, "setup", "converge", "--json").code == 0
    storage = "docs/adr"
    if relocate:
        world.write_config(repo, DEC.replace('path = "docs/adr"', 'path = "docs/dec"'), remote="")
        world.git(repo, "mv", "docs/adr", "docs/dec")
        world.commit_all(repo, "adr relocated to docs/dec")
        storage = "docs/dec"
    if warm:
        world.tessr(repo, "check", "--tree", "HEAD", "--json")
    commit(world, repo, {f"{storage}/PROP-1.md": document.replace("# PROP-1", "# DEC-1").replace(
        "### 4.1 Registry form", "### 4.3 Registry form")}, "4.1 renumbered 4.3")
    world.git(repo, "merge", "-q", "--no-ff", "-m", "the merge of b", "b")
    result = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    return [(error["code"], error["message"]) for error in result.json()["errors"]]


def test_a_merged_citation_before_a_prefix_change_and_a_relocation_keeps_its_verdict(world):
    """Without the move the Citation is `E-CITE-STALE`, "moved unchanged to DEC-1.4.3"; the move keeps that verdict.
    The introducing commit declares `adr` in `docs/adr` under `PROP`, a former prefix: its document is that storage's
    `PROP-1.md`. Skipped because its prefix differs, the document is looked for in `docs/dec` alone and the Citation is
    `E-CITE-SECTION`, "did not where the line was written", which the introducing commit contradicts."""
    def merge_named(findings):
        return [(code, re.sub(r"commit [0-9a-f]{12} ", "commit <merge> ", message)) for code, message in findings]

    expected = merge_named(prefixed_then_relocated(world, "prefixed", relocate=False))
    assert expected == [("E-CITE-STALE", 'DEC-1.4.1 cites "Registry form", which commit <merge> (Test) moved unchanged '
                                         "to DEC-1.4.3")], expected
    assert merge_named(prefixed_then_relocated(world, "prefixed-relocated", relocate=True)) == expected
    assert merge_named(prefixed_then_relocated(world, "prefixed-relocated-warm", relocate=True, warm=True)) == expected


def chain_prefixed_and_relocated(world, name: str, order: str, warm: bool = False) -> list[tuple[str, str]]:
    """On one first-parent chain: `adr` under `PROP` in `docs/adr`; a line citing `DEC-1.4.1`, written before the
    prefix changes; then the prefix change to `DEC` and the move to `docs/dec`, in the `order` given (`prefix-first`,
    `move-first`, `together`, or `none` for the prefix change alone); then 4.1 renumbered 4.3, title and body kept.
    The findings of `check --tree HEAD`, the commit naming the renumbering written `<renumber>`; with `warm`, the engine
    judged the tree once before the renumbering."""
    document = SPEC_DOC.replace("# Spec 1", "# PROP-1")
    repo = local_repo_with(world, {"docs/adr/PROP-1.md": document}, ADR, name=name)
    commit(world, repo, {"plan.md": "# Plan\n\nSee DEC-1.4.1.\n"}, "the plan cites DEC-1.4.1")
    moved = 'path = "docs/dec"'

    def prefix(text: str) -> None:
        world.write_config(repo, text, remote="")
        assert world.tessr(repo, "fix", "--json").code == 0

    def move(text: str) -> None:
        world.write_config(repo, text, remote="")
        world.git(repo, "mv", "docs/adr", "docs/dec")

    if order == "prefix-first":
        prefix(DEC)
        world.commit_all(repo, "PROP becomes DEC")
        move(DEC.replace('path = "docs/adr"', moved))
        world.commit_all(repo, "adr relocated to docs/dec")
    elif order == "move-first":
        move(ADR.replace('path = "docs/adr"', moved))
        world.commit_all(repo, "adr relocated to docs/dec")
        prefix(DEC.replace('path = "docs/adr"', moved))
        world.commit_all(repo, "PROP becomes DEC")
    elif order == "together":
        move(DEC.replace('path = "docs/adr"', moved))
        world.git(repo, "add", "-A")
        world.git(repo, "commit", "-q", "--no-verify", "-m", "PROP becomes DEC in docs/dec")
    else:
        prefix(DEC)
        world.commit_all(repo, "PROP becomes DEC")
    assert world.tessr(repo, "setup", "converge", "--json").code == 0
    storage = "docs/adr" if order == "none" else "docs/dec"
    if warm:
        world.tessr(repo, "check", "--tree", "HEAD", "--json")
    renumber = commit(world, repo, {f"{storage}/PROP-1.md": document.replace("# PROP-1", "# DEC-1").replace(
        "### 4.1 Registry form", "### 4.3 Registry form")}, "4.1 renumbered 4.3")
    result = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    return [(error["code"], error["message"].replace(renumber[:12], "<renumber>"))
            for error in result.json()["errors"]]


def test_a_citation_before_a_prefix_change_and_a_relocation_on_the_chain_keeps_its_verdict(world):
    """The same Citation, the prefix change and the move in either order or in one commit: `E-CITE-STALE`, "moved
    unchanged to DEC-1.4.3", as with the prefix change alone, from a fresh engine and from one that judged the tree
    before the renumbering. A move whose parent declares the former prefix is crossed like any other, to that storage's
    file."""
    expected = chain_prefixed_and_relocated(world, "chain", "none")
    assert expected == [("E-CITE-STALE", 'DEC-1.4.1 cites "Registry form", which commit <renumber> (Test) moved '
                                         "unchanged to DEC-1.4.3")], expected
    for order in ("prefix-first", "move-first", "together"):
        assert chain_prefixed_and_relocated(world, f"chain-{order}", order) == expected, order
        assert chain_prefixed_and_relocated(world, f"chain-{order}-warm", order, warm=True) == expected, f"{order}, warm"


LEDGERED = """\
schema = 14

[project]
name = "prefixed"

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
file_name = "{PREFIX}-{n}.md"
""" + SPEC_FORM.replace("registries.spec", "registries.adr")
"""`adr` in the numbered form under the prefix `DEC`; `.replace('"DEC"', '"MID"')` declares it under `MID`."""
LEDGERED_FORM = SPEC_FORM.replace("registries.spec", "registries.adr")


def unrecorded_prefix(world, name: str, on_branch: bool) -> tuple[str, list[tuple[str, str]]]:
    """`plan.md` cites `DEC-1.4.1`; then, with no converge, `adr` takes the prefix `MID` (nothing rewritten), then the
    default form, then the prefix `DEC` again: the Ledger records `DEC` alone. With `on_branch`, those three commits
    are a branch's, merged into main after a commit of main's. The form commit's id and the findings of `check`."""
    mid = LEDGERED.replace('prefix = "DEC"', 'prefix = "MID"')
    repo = local_repo_with(world, {"docs/adr/DEC-1.md": SPEC_DOC.replace("# Spec 1", "# DEC-1")}, LEDGERED, name=name)
    commit(world, repo, {"plan.md": "# Plan\n\nSee DEC-1.4.1.\n"}, "plan cites DEC-1.4.1")
    if on_branch:
        world.git(repo, "switch", "-q", "-c", "b")
    world.write_config(repo, mid, remote="")
    world.commit_all(repo, "adr takes the prefix MID")
    world.write_config(repo, mid.replace(LEDGERED_FORM, ""), remote="")
    form = world.commit_all(repo, "adr takes the default form")
    world.write_config(repo, LEDGERED.replace(LEDGERED_FORM, ""), remote="")
    world.commit_all(repo, "adr takes the prefix DEC again")
    if on_branch:
        world.git(repo, "switch", "-q", "main")
        commit(world, repo, {"notes.md": "# Notes\n"}, "main moves on")
        world.git(repo, "merge", "-q", "--no-ff", "-m", "the merge of b", "b")
    result = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    return form, [(error["code"], error["message"]) for error in result.json()["errors"]]


def test_a_form_changed_under_a_prefix_the_ledger_never_recorded_names_its_form_commit(world):
    """The form commit declares `MID`, a prefix no converge recorded: it is still `adr`'s declaration, read in the form
    it declares, so the Citation's form step is that commit. Read as `adr`'s own declaration instead, the commit
    taking `MID`, still numbered, is read in the default form and named as the form commit."""
    form, findings = unrecorded_prefix(world, "unrecorded", on_branch=False)
    assert findings == [("E-CITE-STALE", f'DEC-1.4.1 cites "Registry form", which the form declared by commit {form[:12]} (Test) '
                                         "gives the address DEC-1.4-forms.4-1-registry-form")], findings


def test_a_merged_side_s_form_commit_under_a_prefix_the_ledger_never_recorded_is_named(world):
    """The same three commits on a merged branch: the merge brings the form, and the form commit named is the
    branch's, which declares `MID`. A walk of the branch's configurations that stops at a prefix no converge recorded
    names the commit taking `DEC` again."""
    form, findings = unrecorded_prefix(world, "unrecorded-merged", on_branch=True)
    assert len(findings) == 1 and findings[0][0] == "E-CITE-STALE" and \
        f"which the form declared by commit {form[:12]} (Test) gives" in findings[0][1], findings


def head_under_an_unrecorded_prefix(world, name: str, relocate: bool, warm: bool) -> list[tuple[str, str]]:
    """`plan.md` cites `DEC-1.4.1` on main; on a branch, with no converge, `adr` takes the prefix `MID` (nothing
    rewritten) and 4.1 is renumbered 4.3, title and body kept; then the branch's working tree alone takes `DEC` again,
    main's declaration, and (with `relocate`) moves `adr` to `docs/dec`, nothing staged. With `warm`, the engine judged the working tree once before. The findings of
    `check --tree worktree`, the renumbering's commit written `<renumber>`."""
    mid = LEDGERED.replace('prefix = "DEC"', 'prefix = "MID"')
    document = SPEC_DOC.replace("# Spec 1", "# DEC-1")
    repo = local_repo_with(world, {"docs/adr/DEC-1.md": document}, LEDGERED, name=name)
    commit(world, repo, {"plan.md": "# Plan\n\nSee DEC-1.4.1.\n"}, "plan cites DEC-1.4.1")
    world.git(repo, "switch", "-q", "-c", "feature")
    world.write_config(repo, mid, remote="")
    world.commit_all(repo, "adr takes the prefix MID")
    renumber = commit(world, repo, {"docs/adr/DEC-1.md": document.replace("### 4.1 Registry form",
                                                                          "### 4.3 Registry form")}, "4.1 renumbered 4.3")
    if warm:
        world.tessr(repo, "check", "--tree", "worktree", "--json")
    if relocate:
        world.write_config(repo, LEDGERED.replace('path = "docs/adr"', 'path = "docs/dec"'), remote="")
        (repo / "docs/adr").rename(repo / "docs/dec")
    else:
        world.write_config(repo, LEDGERED, remote="")
    result = world.tessr(repo, "check", "--tree", "worktree", "--json")
    return [(error["code"], error["message"].replace(renumber[:12], "<renumber>"))
            for error in result.json()["errors"] if error["location"].startswith("plan.md")]


def test_head_under_a_prefix_the_ledger_never_recorded_is_read_in_its_own_storage(world):
    """HEAD, a branch, declares `adr` under `MID`, a prefix no converge recorded, in `docs/adr`; its working tree moves
    it to `docs/dec` under main's `DEC`: HEAD's state is still `adr`'s, found in the storage HEAD declares, and the Citation is `E-CITE-STALE`,
    "moved unchanged to DEC-1.4.3", as without the move, from a fresh engine and a warm one. Taken as no declaration
    of `adr`, HEAD would be looked up in `docs/dec`, where it holds nothing."""
    expected = head_under_an_unrecorded_prefix(world, "unrecorded-head", relocate=False, warm=False)
    assert expected == [("E-CITE-STALE", 'DEC-1.4.1 cites "Registry form", which commit <renumber> (Test) moved '
                                         "unchanged to DEC-1.4.3")], expected
    for warm in (False, True):
        found = head_under_an_unrecorded_prefix(world, f"unrecorded-head-moved-{warm}", relocate=True, warm=warm)
        assert found == expected, f"warm {warm}: {found}"


def test_a_citation_the_chain_does_not_reach_is_read_in_the_storage_and_prefix_its_commit_declares(world):
    """`adr` holds `PROP-1.md` under `PROP`, never converged; `plan.md` cites `DEC-1.4.1`; `adr` takes `DEC`, and only
    then is converged and `PROP-1.md` adopted by its path, since a name stating `PROP-1` under a Registry that records
    no Former prefix `PROP` is withheld from its folder's adoption (ADR-5.2), so the Ledger never records `PROP`;
    `PROP-1.md` is removed, then added again with
    4.1 retitled. The Entry's chain starts at that addition, so the Citation's meaning is read at its own commit
    (`_node_in_commit`): there the file `PROP`'s template numbers 1 holds 4.1 "Registry form", and the Citation is
    `E-CITE-IDENTITY` at the addition. Found only under a prefix the Ledger records, or numbered by the commit's own
    prefix, which `DEC-1` is not written in, the commit holds no such file and the Citation is never judged."""
    repo = world.repo("unreached")
    world.write_config(repo, ADR, remote="")
    document = SPEC_DOC.replace("# Spec 1", "# PROP-1")
    write(repo, {"docs/adr/PROP-1.md": document})
    world.commit_all(repo, "PROP-1 under PROP, never converged")
    commit(world, repo, {"plan.md": "# Plan\n\nSee DEC-1.4.1.\n"}, "plan cites DEC-1.4.1")
    world.write_config(repo, DEC, remote="")
    world.commit_all(repo, "adr takes DEC")
    for argv in (("setup", "converge", "--json"), ("adopt", "docs/adr/PROP-1.md", "--json")):
        result = world.tessr(repo, *argv)
        assert result.code == 0, f"{argv}: {result.out}{result.err}"
    world.git(repo, "rm", "-q", "docs/adr/PROP-1.md")
    world.commit_all(repo, "PROP-1.md removed")
    added = commit(world, repo, {"docs/adr/PROP-1.md": document.replace("# PROP-1", "# DEC-1").replace(
        "### 4.1 Registry form", "### 4.1 Naming form")}, "PROP-1.md added again, 4.1 retitled")
    result = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert result.code == 1, f"exit {result.code}\n{result.out}\n{result.err}"
    errors = result.json()["errors"]
    assert [(error["code"], error["location"]) for error in errors] == [("E-CITE-IDENTITY", "plan.md:3:5")], errors
    assert errors[0]["message"] == (f'DEC-1.4.1 cites "Registry form"; commit {added[:12]} (Test) gives DEC-1.4.1 '
                                    'the title "Naming form", so Tessera cannot prove it is the same section'), \
        f"the body is unchanged, so the message names the title alone: {errors}"


def test_a_break_names_only_what_changed(world):
    """`DEC-3.context` cited; a commit puts a section before it and retitles it `Context!`, its body unchanged: the slug
    `context` now holds a node in another slot, so the lineage breaks there, and the message gives that node's title
    alone. A body edited too adds "and a different body". The second judgement, answered from the `lineage` record the
    first one kept, says the same."""
    for edited in (False, True):
        repo = local_repo_with(world, {"docs/dec/DEC-3.md": DEC_DOC}, FORMS_REGISTRIES, name=f"break-{edited}")
        commit(world, repo, {"docs/plan.md": "# Plan\n\nSee DEC-3.context.\n"}, "plan cites the context")
        body = "Some context, edited." if edited else "Some context."
        step = commit(world, repo, {"docs/dec/DEC-3.md": DEC_DOC.replace(
            "## Context\n\nSome context.", f"## Preface\n\nA preface.\n\n## Context!\n\n{body}")}, "preface, retitle")
        changed = 'the title "Context!" and a different body' if edited else 'the title "Context!"'
        for judgement in ("cold", "warm"):
            result = world.tessr(repo, "check", "--tree", "HEAD", "--json")
            assert [(error["code"], error["message"]) for error in result.json()["errors"]] == [
                ("E-CITE-IDENTITY", f'DEC-3.context cites "Context"; commit {step[:12]} (Test) gives DEC-3.context '
                                    f"{changed}, so Tessera cannot prove it is the same section")], \
                f"{judgement}: {result.out}"


def learned(prefix: str, path: str) -> str:
    """A File registry `a` of heading rows under `prefix`, stored in `path`."""
    return ('schema = 14\n\n[project]\nname = "learned"\n\n[registries.a]\nprefix = "' + prefix + '"\ntitle = "A"\n'
            'counter_start = 1\n\n[registries.a.storage]\nkind = "file"\npath = "' + path + '"\n\n'
            '[registries.a.rows]\non = "heading"\nlevel = 2\nsyntax = "{id} — {title}"\n')


def learned_rows(prefix: str, alpha: str = "Alpha") -> str:
    return f"# Rows\n\n## {prefix}-1 — One\n\nBody.\n\n### {alpha}\n\nAlpha body.\n"


def judged_after_the_ledger_learns_a_prefix(world, name: str, judged_before: bool) -> list[tuple[str, str]]:
    """`a` holds `P-1` under `P`, never converged, and `early.md` cites `X-1.alpha`; `a` then declares `X`, its rows
    still in `P`; then its rows are written in `X` and `alpha` renamed in place; then it is relocated, converged and
    adopted, so the Ledger records `X` alone: its rows, written after the declaration and never converged, make its
    first convergence the first install of ADR-2.2 that `--new-ledger` creates. With `judged_before`, that commit is judged now. Then `a` takes `P` and
    `X` again, each converged, so the Ledger records `P` too. The findings of `check --tree <the relocation>` then."""
    repo = world.repo(name)
    world.write_config(repo, learned("P", "docs/a.md"), remote="")
    write(repo, {"docs/a.md": learned_rows("P"), "early.md": "# Early\n\nSee X-1.alpha.\n"})
    world.commit_all(repo, "a under P, never converged")
    world.write_config(repo, learned("X", "docs/a.md"), remote="")
    world.commit_all(repo, "a declares X, its rows still in P")
    write(repo, {"docs/a.md": learned_rows("X", "Alpha prime")})
    world.commit_all(repo, "rows in X, alpha renamed in place")
    world.write_config(repo, learned("X", "docs/aa.md"), remote="")
    world.git(repo, "mv", "docs/a.md", "docs/aa.md")
    relocated_at = world.commit_all(repo, "a relocated")
    for argv in (("setup", "converge", "--new-ledger", "a", "--json"), ("adopt", "docs/aa.md", "--json")):
        result = world.tessr(repo, *argv)
        assert result.code == 0, f"{argv}: {result.out}{result.err}"
    if judged_before:
        assert world.tessr(repo, "check", "--tree", relocated_at, "--json").code == 1
    for prefix in ("P", "X"):
        world.write_config(repo, learned(prefix, "docs/aa.md"), remote="")
        write(repo, {"docs/aa.md": learned_rows(prefix, "Alpha prime")})
        world.commit_all(repo, f"a takes {prefix}")
        assert world.tessr(repo, "setup", "converge", "--json").code == 0
    result = world.tessr(repo, "check", "--tree", relocated_at, "--json")
    return [(error["code"], re.sub(r"[0-9a-f]{12}", "<commit>", error["message"]))
            for error in result.json()["errors"] if error["location"] == "early.md:3:5"]


def test_a_row_timeline_judged_before_the_ledger_learns_a_prefix_is_not_reused_after(world):
    """Once the Ledger records `P`, the rows `P-1` of the commit that declared `X` are `a`'s, the timeline below the
    relocation reaches the rename, and the Citation is `E-CITE-STALE` renamed in place, a cold engine and one that
    judged the same commit before the Ledger learned `P` alike. A `timelines` record keyed without the prefixes its
    reading knew, or a timeline below the relocation read under the raw declaration, would hand the second engine the
    first judgement's timeline, which stops at the rename: `E-CITE-IDENTITY`."""
    cold = judged_after_the_ledger_learns_a_prefix(world, "learned-cold", judged_before=False)
    assert cold == [("E-CITE-STALE", 'X-1.alpha cites "Alpha", which commit <commit> (Test) renamed in place to '
                                     '"Alpha prime" at X-1.alpha-prime')], cold
    assert judged_after_the_ledger_learns_a_prefix(world, "learned-warm", judged_before=True) == cold
