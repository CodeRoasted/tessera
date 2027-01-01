"""Document forms: AC-32 the slug golden, AC-33 and AC-34 the default form's addresses,
AC-47 to AC-51 declared forms, AC-61 no shared forms."""

from __future__ import annotations

import difflib

import pytest

from support.paste import printed_nexts
from support.world import FIXTURES, FORMS_REGISTRIES, SPEC_FORM, local_repo_with, run_bounded, write_lf
from tessr.documents.forms import DocumentForm, LabelRule, declared_table, default_table
from tessr.foundation.slug import DEFAULT_POLICY, POLICIES

FIXTURE = FIXTURES / "slugs"
# note: the form errors.tsv calls `declared-anchored`, as the fixture's README declares it.
DECLARED_ANCHORED = DocumentForm((LabelRule("heading", "token", " {{#{label}}}", "end", required=True),))
SPEC = DocumentForm((LabelRule("heading", "number", "{label} ", required=True),
                     LabelRule("item", "code", "{label}. ", scope="parent")))
NESTING = "# Spec 2 — Adoption\nIntro.\n## 4 Forms\n### 4.1 Registry form\n- D1. Two forms.\n"


def line_start(text: str, number: int) -> int:
    """The byte offset where 1-based line `number` of `text` starts."""
    return len("".join(text.splitlines(keepends=True)[:number - 1]).encode("utf-8"))


def _diff(expected: list[str], actual: list[str]) -> str:
    return "\n".join(difflib.unified_diff(expected, actual, "golden", "parser", lineterm="", n=0))


def _policy_goldens() -> list[tuple[str, ...]]:
    return [tuple(line.split("\t")) for line in (FIXTURE / "policies.tsv").read_text("utf-8").splitlines()]


def test_ac32_every_slug_policy_has_its_golden():
    """Every declared option value has its own golden fixture; policies.tsv names them."""
    listed = sorted(row[0] for row in _policy_goldens())
    assert listed == sorted(POLICIES), f"policies.tsv lists {listed}, the slug policies are {sorted(POLICIES)}"


@pytest.mark.parametrize(("policy", "golden_name", "ranges_name"), _policy_goldens())
def test_ac32_golden_tables_byte_for_byte(policy, golden_name, ranges_name):
    golden, ranges = [], []
    for line in (FIXTURE / "manifest.tsv").read_text("utf-8").splitlines():
        entry_id, path = line.split("\t")
        table = default_table((FIXTURE / path).read_bytes(), entry_id, policy)
        assert table.errors == [], f"{path}: unexpected form errors {table.errors}"
        root = table.root
        ranges.append(f"{root.address}\t{root.line}\t{root.last_line}\t{root.start}\t{root.end}\n")
        for node in table.nodes:
            golden.append(f"{node.address}\t{node.kind}\t{node.line}\n")
            ranges.append(f"{node.address}\t{node.line}\t{node.last_line}\t{node.start}\t{node.end}\n")
    for name, actual in ((golden_name, golden), (ranges_name, ranges)):
        expected = (FIXTURE / name).read_bytes()
        produced = "".join(actual).encode("utf-8")
        assert produced == expected, (f"{name} (slugs = {policy!r}) differs:\n"
                                      + _diff(expected.decode().splitlines(), produced.decode().splitlines()))


def test_ac32_every_refusal_case():
    outcomes = []
    for line in (FIXTURE / "errors.tsv").read_text("utf-8").splitlines():
        path, form, code = line.split("\t")
        data = (FIXTURE / path).read_bytes()
        if form == "default":
            table = default_table(data, "DEC-1")
        else:
            assert form == "declared-anchored", line
            table = declared_table(data, "DEC-1", DECLARED_ANCHORED, DEFAULT_POLICY)
        codes = sorted({error.code for error in table.errors})
        outcomes.append((path, codes == [code], codes, code))
    failing = [item for item in outcomes if not item[1]]
    assert len(outcomes) == 14 and failing == [], f"refusals not produced (path, ok, found, expected): {failing}"


def test_a_heading_inside_code_or_a_container_is_never_a_section():
    data = b"# T\n\n```\n## Not a section\n```\n\n> ## Quoted\n\n## Real\n"
    assert [node.address for node in default_table(data, "DEC-1").nodes] == ["DEC-1.real"]


# -- declared forms ------------------------------------------------------------------------------

def addresses(data: str, entry_id: str, form: DocumentForm) -> dict[str, tuple[int, int, int, int]]:
    table = declared_table(data.encode("utf-8"), entry_id, form, DEFAULT_POLICY)
    assert table.errors == [], table.errors
    return {node.address: (node.line, node.last_line, node.start, node.end) for node in table.nodes}


def test_ac47_native_numbering_nesting_example():
    table = declared_table(NESTING.encode("utf-8"), "SPEC-2", SPEC, DEFAULT_POLICY)
    assert table.errors == []
    found = [(n.address, n.line, n.last_line, n.start, n.end) for n in [table.root, *table.nodes]]
    size = len(NESTING.encode("utf-8"))
    assert found == [("SPEC-2", 1, 5, 0, size), ("SPEC-2.4", 3, 5, line_start(NESTING, 3), size),
                     ("SPEC-2.4.1", 4, 5, line_start(NESTING, 4), size),
                     ("SPEC-2.4.1.D1", 5, 5, line_start(NESTING, 5), size)], found


@pytest.mark.parametrize("text, rule, entry_id, address", [
    ("# T\n\n### 4.1 Registry form\n", LabelRule("heading", "number", "{label} "), "SPEC-2", "SPEC-2.4.1"),
    ("# T\n\n## 4. Forms\n", LabelRule("heading", "number", "{label}. "), "SPEC-2", "SPEC-2.4"),
    ("# T\n\n- D4. Ledger is per registry.\n", LabelRule("item", "code", "{label}. "), "DEC-1", "DEC-1.D4"),
    ("# T\n\n## Decision {#d4}\n", LabelRule("heading", "token", " {{#{label}}}", "end"), "DEC-1", "DEC-1.d4"),
])
def test_ac48_convention_table(text, rule, entry_id, address):
    assert list(addresses(text, entry_id, DocumentForm((rule,)))) == [address]


SECTION_TEXT = "# T\n\n## 7. Mint\n\n## 7a. Adoption\n\n### 7a.1 Init\n\n### 5.4a Local mode\n\n### 14a. Rulings\n"
SECTION_RULES = (LabelRule("heading", "section", "{label}. "), LabelRule("heading", "section", "{label} "))


def test_ac48_section_shape_reads_a_letter_suffixed_numbering():
    """RUL-49: `section` reads `7a`, `7a.1`, `5.4a` and `14a` as written, each part `[1-9][0-9]*` with at
    most one lowercase letter after it; `number` leaves those headings unlabelled."""
    found = list(addresses(SECTION_TEXT, "SPEC-1", DocumentForm(SECTION_RULES)))
    assert found == ["SPEC-1.7", "SPEC-1.7a", "SPEC-1.7a.1", "SPEC-1.5.4a", "SPEC-1.14a"], found
    as_number = list(addresses(SECTION_TEXT, "SPEC-1", DocumentForm(tuple(
        LabelRule(rule.on, "number", rule.syntax) for rule in SECTION_RULES))))
    assert as_number == ["SPEC-1.7"], as_number


@pytest.mark.parametrize(("heading", "address"), [
    ("7a.1b Init", "SPEC-1.7a.1b"),
    ("10z. Late", "SPEC-1.10z"),
    ("0a. Zero", None),
    ("07a. Leading zero", None),
    ("7ab. Two letters", None),
    ("7A. Upper case", None),
    ("7a.0 Zero part", None),
    ("7a.0. Zero part", None),
    ("7.a Letter alone", None),
    ("7a1 No separator", None),
])
def test_ac48_section_shape_boundaries(heading, address):
    """RUL-49: a `section` part is `[1-9][0-9]*` and at most one lowercase letter; a heading that is not
    that shape followed by the declared syntax carries no label and no form error."""
    found = list(addresses(f"# T\n\n## {heading}\n", "SPEC-1", DocumentForm(SECTION_RULES)))
    expected = [] if address is None else [address]
    assert found == expected, f"heading {heading!r}: expected {expected}, found {found}"


def test_ac48_entry_scope_wherever_the_item_sits_and_code_needs_digits():
    form = DocumentForm((LabelRule("item", "code", "{label}. "),))
    text = "# T\n\n## Context\n\n- outer\n  - D4. Ledger is per registry.\n- Decision. Rationale follows.\n"
    assert list(addresses(text, "DEC-1", form)) == ["DEC-1.D4"]


@pytest.mark.parametrize("text, form, line, column, why", [
    ("# T\n\n## 4. x\n", DocumentForm((LabelRule("heading", "number", "{label}. "),
                                        LabelRule("heading", "number", "{label}"))), 3, 4, "two rules on one node"),
    ("# T\n\n## D4. a\n\n## d4. b\n", DocumentForm((LabelRule("heading", "code", "{label}. "),)), 5, 4,
     "two nodes reach one address but for case"),
    ("# T\n\n## 4 a\n\n## Plain\n", SPEC, 5, 4, "a required label missing"),
    ("# 1 Title\n\n## 2 a\n", SPEC, 1, 3, "a label on the root title"),
])
def test_ac49_label_refusals_located(text, form, line, column, why):
    table = declared_table(text.encode("utf-8"), "SPEC-2", form, DEFAULT_POLICY)
    found = [(error.code, error.line, error.column) for error in table.errors]
    assert found == [("E-FORM-LABEL", line, column)], f"{why}: {found}"


ESCAPES = ("{{", "}}", "{label}")
"""What a `next:` of `E-FORM-LABEL` never holds (AC-49): the configuration's escapes, not the label as a heading holds
it."""


@pytest.mark.parametrize("form, expected", [
    (DECLARED_ANCHORED, 'write the label as the syntax named above (token) in this heading'),
    (SPEC, 'write the label as "<label> " (number) in this heading'),
], ids=["token-at-end", "number"])
def test_ac49_a_missing_label_next_writes_the_syntax_as_a_heading_holds_it(form, expected):
    table = declared_table(b"# T\n\n## Plain\n", "SPEC-2", form, DEFAULT_POLICY)
    found = [(error.code, error.line, error.column, error.next) for error in table.errors]
    assert found == [("E-FORM-LABEL", 3, 4, expected)], f"expected the syntax unescaped, found {found}"


@pytest.mark.parametrize("text, form", [
    ("# T\n\n## 4. x\n", DocumentForm((LabelRule("heading", "number", "{label}. "),
                                        LabelRule("heading", "number", "{label}")))),
    ("# T\n\n## D4. a\n\n## d4. b\n", DocumentForm((LabelRule("heading", "code", "{label}. "),))),
    ("# T\n\n## Plain {#a}\n\n## Other\n", DECLARED_ANCHORED),
    ("# Title {#t}\n\n## 2 {#a}\n", DECLARED_ANCHORED),
], ids=["two-rules", "case", "missing", "root-title"])
def test_ac49_no_label_next_holds_an_escape(text, form):
    nexts = [error.next for error in declared_table(text.encode("utf-8"), "SPEC-2", form, DEFAULT_POLICY).errors]
    assert nexts and not [line for line in nexts if any(escape in line for escape in ESCAPES)], nexts


# -- through tessr check -------------------------------------------------------------------------------

DEC_1 = "# DEC-1 — Use postgres\n\n## Context\n\nWe need a store.\n"
DEC_ANCHORED = """
[registries.dec.document]
kind = "markdown"

[[registries.dec.document.labels]]
on = "heading"
shape = "token"
syntax = " {{#{label}}}"
at = "end"
required = true
"""
DEC_NUMBERED = DEC_ANCHORED.replace('shape = "token"', 'shape = "number"').replace('syntax = " {{#{label}}}"',
                                                                                    'syntax = "{label}. "')
DEC_MISSING = "docs/dec/DEC-1.md:3:4"
MIGRATE_NEXT = "tessr registry migrate dec"
"""The `next:` of a missing label in a file whose bytes are `HEAD`'s, under a form change `migrate` rewrites (AC-49)."""
FALSE_PLAN = "--plan, which writes"
"""What no `next:` of a missing label holds any longer (AC-49): a plan writes nothing."""


def staged_label_nexts(world, repo, staged: str, worktree: str) -> list[tuple[str, str, str]]:
    """`check --tree staged`'s E-FORM-LABEL findings (location, next) with `staged` the index's dec form and
    `worktree` the working tree's, each a text appended to FORMS_REGISTRIES."""
    world.write_config(repo, FORMS_REGISTRIES + staged, remote="")
    world.git(repo, "add", ".tessera/registries.toml")
    world.write_config(repo, FORMS_REGISTRIES + worktree, remote="")
    run = world.tessr(repo, "check", "--tree", "staged", "--json")
    payload = run.json()
    assert run.code == 1 and "errors" in payload, f"exit {run.code}\n{run.out}\n{run.err}"
    return [(error["code"], error["location"], error["next"]) for error in payload["errors"]]


def test_ac49_a_missing_label_names_migrate_when_the_working_tree_declares_a_form_migrate_writes(world):
    """The default branch reads dec in the default form; the index and the working tree declare a required heading
    token, pair 1; DEC-1.md's bytes are `HEAD`'s: the missing label's `next:` is the migration, which writes
    it, and nothing else."""
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": DEC_1}, adopt=("docs/dec",))
    found = staged_label_nexts(world, repo, DEC_ANCHORED, DEC_ANCHORED)
    assert found == [("E-FORM-LABEL", DEC_MISSING, MIGRATE_NEXT)], found


@pytest.mark.parametrize("staged, worktree, expected", [
    (DEC_NUMBERED, DEC_NUMBERED, 'write the label as "<label>. " (number) in this heading'),
    (DEC_NUMBERED, DEC_ANCHORED, 'write the label as "<label>. " (number) in this heading'),
], ids=["no-migration-for-the-pair", "working-tree-declares-another-form"])
def test_ac49_a_missing_label_names_no_migrate_otherwise(world, staged, worktree, expected):
    """The default form to a `number` rule has no migration; and where the index declares that rule while
    the working tree declares a form `migrate` writes, migrate would write the working tree's labels, not those the
    index's form refuses: neither `next:` names `tessr registry migrate`."""
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": DEC_1}, adopt=("docs/dec",))
    found = staged_label_nexts(world, repo, staged, worktree)
    assert found == [("E-FORM-LABEL", DEC_MISSING, expected)], found


def test_ac49_no_migrate_under_a_working_tree_that_fails_validate(world):
    """AC-49: the index declares the token rule, the working tree the same rule with `required` a string, so `tessr
    validate --worktree` refuses it: the missing label's `next:` holds no `tessr registry migrate`."""
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": DEC_1}, adopt=("docs/dec",))
    found = staged_label_nexts(world, repo, DEC_ANCHORED, DEC_ANCHORED.replace("required = true", 'required = "yes"'))
    refused = world.tessr(repo, "setup", "validate", "--worktree")
    assert refused.code != 0, f"the premise: the working tree fails validate\n{refused.out}"
    assert found == [("E-FORM-LABEL", DEC_MISSING, 'write the label as the syntax named above (token) in this heading')], found


def label_errors(world, repo) -> tuple[int, list[tuple[str, str, str]]]:
    """The exit of `check --tree staged`, and the code, location and `next:` of each of its findings."""
    run = world.tessr(repo, "check", "--tree", "staged", "--json")
    return run.code, [(error["code"], error["location"], error["next"]) for error in run.json()["errors"]]


def test_ac49_migrate_beside_a_change_outside_the_registry(world):
    """AC-49: the form change staged with `project.name` changed too, which is outside that Registry: the heading with
    no label is refused `E-FORM-LABEL`, its `next:` the migration, which ends it."""
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": DEC_1}, adopt=("docs/dec",))
    world.write_config(repo, FORMS_REGISTRIES.replace('name = "forms"', 'name = "renamed"') + DEC_ANCHORED, remote="")
    world.git(repo, "add", ".tessera/registries.toml")
    assert label_errors(world, repo) == (1, [("E-FORM-LABEL", DEC_MISSING, MIGRATE_NEXT)])
    migrated = world.tessr(repo, *MIGRATE_NEXT.split()[1:])
    assert migrated.code == 0, migrated.out + migrated.err
    world.git(repo, "add", "-A")
    assert label_errors(world, repo) == (0, [])


LABEL_BY_HAND = "write the label as the syntax named above (token) in this heading"
"""The `next:` of a missing label where the migration refuses the Registry (AC-49)."""
DEC_2 = "# DEC-2 — Cache reads\n\nReads follow the store.\n"
TEMPLATE = 'path = "docs/dec"\nfile_name = "D{n}.md"'


@pytest.mark.parametrize("files, old, new, written, relinked", [
    ({"docs/dec/DEC-1.md": DEC_1}, 'prefix = "DEC"', 'prefix = "MON"',
     {"docs/dec/DEC-1.md": ("docs/dec/DEC-1.md", DEC_1.replace("DEC-1", "MON-1"))}, []),
    ({"docs/dec/DEC-1.md": DEC_1}, 'path = "docs/dec"', 'path = "docs/records"',
     {"docs/dec/DEC-1.md": ("docs/records/DEC-1.md", DEC_1)}, []),
    ({"docs/dec/DEC-1.md": DEC_1, "docs/dec/DEC-2.md": DEC_2}, 'path = "docs/dec"', TEMPLATE,
     {"docs/dec/DEC-1.md": ("docs/dec/D1.md", DEC_1), "docs/dec/DEC-2.md": ("docs/dec/D2.md", DEC_2 + "More.\n")},
     ["tessr relink DEC-1 docs/dec/D1.md", "tessr relink DEC-2 docs/dec/D2.md"]),
    ({"docs/dec/DEC-1.md": DEC_1}, None, None, {"docs/dec/notes.md": (None, "# Notes\n")}, []),
], ids=["prefix", "path", "file_name-beside-an-edited-document", "landed-file-with-no-number"])
def test_ac49_the_label_is_written_by_hand_where_the_migration_refuses_the_registry(
        world, tmp_path, files, old, new, written, relinked):
    """AC-49: `tessr registry migrate dec` is refused `E-MIGRATE-STATE`, so the missing label's `next:` is the line that
    writes it. Each `next:` followed in turn, the commit of the whole change passes the hook, and the default branch,
    which that commit lands on, exits 0."""
    from support.check import shim

    repo = local_repo_with(world, files, adopt=("docs/dec",))
    registries = FORMS_REGISTRIES
    for path, (target, text) in written.items():
        if target is None:
            write_lf(repo / path, text)
            world.commit_all(repo, f"{path}, with no number")
        elif target != path:
            (repo / target).parent.mkdir(exist_ok=True)
            world.git(repo, "mv", path, target)
        write_lf(repo / (target or path), text)
    if old is not None:
        assert registries.count(old) == 1
        registries = registries.replace(old, new)
    assert world.tessr(repo, "setup", "hooks").code == 0
    world.write_config(repo, registries + DEC_ANCHORED, remote="")
    world.git(repo, "add", "-A")
    migrated = world.tessr(repo, "registry", "migrate", "dec", "--json")
    assert (migrated.code, migrated.error()["code"]) == (1, "E-MIGRATE-STATE"), migrated.out
    _, found = label_errors(world, repo)
    labels = [(location, line) for code, location, line in found if code == "E-FORM-LABEL"]
    document = written.get("docs/dec/DEC-1.md", ("docs/dec/DEC-1.md",))[0]
    assert labels == [(f"{document}:3:4", LABEL_BY_HAND)], found
    text = (repo / document).read_text("utf-8")
    write_lf(repo / document, text.replace("## Context\n", "## Context {#context}\n"))
    world.git(repo, "add", "-A")
    _, found = label_errors(world, repo)
    assert [line for code, _, line in found if code == "E-ENTRY-UNREGISTERED"] == relinked, found
    for line in relinked:
        ran = world.tessr(repo, *line.split()[1:])
        assert ran.code == 0, ran.out + ran.err
    world.git(repo, "add", "-A")
    assert label_errors(world, repo) == (0, [])
    landed = run_bounded(["git", "commit", "-q", "-m", "The whole change"], cwd=repo,
                         env={**world.env, **shim(tmp_path)}, capture_output=True, encoding="utf-8")
    assert landed.returncode == 0, landed.stdout + landed.stderr
    default = world.tessr(repo, "check", "--tree", "default")
    assert default.code == 0, default.out + default.err


# -- AC-49: the order of commits under a form change ---------------------------------------------------------------

DECISIONS = {"docs/dec/DEC-1.md": "# DEC-1 — Use git\n\n## Decision\n\nKeep every document in git.\n",
             "docs/dec/DEC-2.md": "# DEC-2 — Cache reads\n\nReads follow DEC-1.\n"}
"""AC-49's fixture: DEC-1 with a `## Decision` heading and DEC-2, both committed."""
CONSEQUENCES = "\n## Consequences\n\nA cache is allowed.\n"


def label_findings(err: str) -> list[tuple[str, str]]:
    """Each `E-FORM-LABEL` of a text output, by its location and the `next:` printed under it."""
    lines = err.splitlines()
    return [(line.removeprefix("tessr: error[E-FORM-LABEL]: ").split(": ", 1)[0], lines[at + 1].removeprefix("  next: "))
            for at, line in enumerate(lines) if line.startswith("tessr: error[E-FORM-LABEL]: ")]


def test_ac49_following_each_next_as_printed_ends_the_label_loop(world, tmp_path):
    """AC-49 (ADR-26.2.9): the working tree declares a required heading token for dec and adds `## Consequences` to
    DEC-2.md, neither committed. `check` gives DEC-1.md, whose bytes are `HEAD`'s, `tessr registry migrate dec`, and
    DEC-2.md `commit docs/dec/DEC-2.md in a commit that leaves out .tessera/registries.toml`; the hook gives the same two
    lines with both changes staged. The migration is refused `E-REWRITE-DIRTY`, writing nothing, with its own order.
    Then, following each `next:` as printed: DEC-2.md committed alone passes the hook; the migration writes both labels
    and two `section` lines; the commit of the documents, the moves file and the configuration passes the hook. No
    `next:` of the route is printed twice, and none holds a plan that writes."""
    from support.check import shim

    repo = local_repo_with(world, DECISIONS, adopt=("docs/dec",))
    assert world.tessr(repo, "setup", "hooks").code == 0
    env = {**world.env, **shim(tmp_path)}
    world.write_config(repo, FORMS_REGISTRIES + DEC_ANCHORED, remote="")
    write_lf(repo / "docs/dec/DEC-2.md", DECISIONS["docs/dec/DEC-2.md"] + CONSEQUENCES)
    printed: list[str] = []

    judged = world.tessr(repo, "check")
    expected = [("docs/dec/DEC-1.md:3:4", MIGRATE_NEXT),
                ("docs/dec/DEC-2.md:5:4", "commit docs/dec/DEC-2.md in a commit that leaves out .tessera/registries.toml")]
    assert (judged.code, label_findings(judged.err)) == (1, expected), \
        f"actual:   {label_findings(judged.err)!r}\nexpected: {expected!r}\n{judged.err}"
    printed += [line for _, line in label_findings(judged.err)]
    world.git(repo, "add", "-A")
    hooked = run_bounded(["git", "commit", "-q", "-m", "both"], cwd=repo, env=env, capture_output=True,
                         encoding="utf-8")
    assert (hooked.returncode, label_findings(hooked.stderr)) == (1, expected), hooked.stderr
    world.git(repo, "reset", "-q")

    refused = world.tessr(repo, "registry", "migrate", "dec")
    dirty_next = ("commit those changes in a commit that leaves out .tessera/registries.toml, then run it again: tessr "
                  "registry migrate dec")
    assert (refused.code, refused.err.splitlines()[0].split("]: ", 1)[0], printed_nexts(refused.err)) == (
        1, "tessr: error[E-REWRITE-DIRTY", [dirty_next]), refused.err
    assert not (repo / ".tessera/moves").exists() and (repo / "docs/dec/DEC-1.md").read_text("utf-8") == \
        DECISIONS["docs/dec/DEC-1.md"], "the refused migration wrote"
    printed.append(dirty_next)

    world.git(repo, "add", "docs/dec/DEC-2.md")
    alone = run_bounded(["git", "commit", "-q", "-m", "DEC-2's own change"], cwd=repo, env=env, capture_output=True,
                        encoding="utf-8")
    assert alone.returncode == 0, f"the commit of DEC-2.md alone, the configuration left out:\n{alone.stderr}"

    migrated = world.tessr(repo, "registry", "migrate", "dec")
    assert migrated.code == 0, migrated.out + migrated.err
    assert "## Decision {#decision}" in (repo / "docs/dec/DEC-1.md").read_text("utf-8")
    assert "## Consequences {#consequences}" in (repo / "docs/dec/DEC-2.md").read_text("utf-8")
    sections = [line for line in (repo / ".tessera/moves").read_text("utf-8").splitlines() if line.startswith("section\t")]
    assert len(sections) == 2, sections

    world.git(repo, "add", "docs/dec", ".tessera/moves", ".tessera/registries.toml")
    landed = run_bounded(["git", "commit", "-q", "-m", "the form and its migration"], cwd=repo, env=env,
                         capture_output=True, encoding="utf-8")
    assert landed.returncode == 0, f"the commit of the documents, the moves file and the configuration:\n{landed.stderr}"
    assert len(printed) == len(set(printed)), f"a next: was printed twice on the route: {printed}"
    assert not [line for line in printed if FALSE_PLAN in line], printed


def test_ac49_a_form_the_default_branch_declares_keeps_the_label_next(world):
    """AC-49: on a Registry whose form the default branch already declares, a new heading with no label keeps `next:
    write the label as the syntax named above (token) in this heading`, whose syntax, not plain (ADR-26.2.24.14), `found`
    holds."""
    repo = local_repo_with(world, DECISIONS, FORMS_REGISTRIES + DEC_ANCHORED, adopt=("docs/dec",))
    write_lf(repo / "docs/dec/DEC-2.md", DECISIONS["docs/dec/DEC-2.md"] + CONSEQUENCES)
    judged = world.tessr(repo, "check")
    assert [line for location, line in label_findings(judged.err) if location.startswith("docs/dec/DEC-2.md")] == [
        'write the label as the syntax named above (token) in this heading'], judged.err
    assert '" {{#{label}}}"' in judged.err, judged.err


# -- through tessr resolve -----------------------------------------------------------------------------

def resolve(world, repo, address, tree="worktree"):
    """(exit code, response) of `tessr resolve`, the response without its `coordinate` and `configuration` stamps,
    which name the commits it read rather than the answer."""
    result = world.tessr(repo, "resolve", address, "--tree", tree, "--json")
    payload = result.json()
    payload.pop("coordinate", None)
    payload.pop("configuration", None)
    return result.code, payload


def test_ac47_resolve_answers_labels_only(world):
    repo = local_repo_with(world, {"docs/spec/SPEC-2.md": NESTING}, adopt=("docs/spec",))
    size = len(NESTING.encode("utf-8"))
    expected = {"SPEC-2": ([1, 5], [0, size]), "SPEC-2.4": ([3, 5], [line_start(NESTING, 3), size]),
                "SPEC-2.4.1": ([4, 5], [line_start(NESTING, 4), size]),
                "SPEC-2.4.1.D1": ([5, 5], [line_start(NESTING, 5), size])}
    for address, (lines, spans) in expected.items():
        code, payload = resolve(world, repo, address)
        assert code == 0 and (payload["lines"], payload["bytes"]) == (lines, spans), (address, payload)
    for address in ("SPEC-2.registry-form", "SPEC-2.4.1.1"):
        code, payload = resolve(world, repo, address)
        assert (code, payload["error"]["code"]) == (1, "E-RESOLVE-SECTION"), (address, payload)


def test_ac49_resolve_reports_the_form_error_at_its_location(world):
    repo = local_repo_with(world, {"docs/spec/SPEC-2.md": "# T\n\n## 4 a\n\n## Plain\n"}, adopt=("docs/spec",))
    code, payload = resolve(world, repo, "SPEC-2.4")
    assert code == 1 and payload["error"]["code"] == "E-FORM-LABEL", payload
    assert payload["error"]["location"] == "docs/spec/SPEC-2.md:5:4", payload


def test_ac33_rename_moves_the_address(world):
    repo = local_repo_with(world, {"docs/dec/DEC-3.md": "# DEC-3\n\n## Decision\n\nWe decide.\n"}, adopt=("docs/dec",))
    assert resolve(world, repo, "DEC-3.decision")[0] == 0
    write_lf(repo / "docs/dec/DEC-3.md", "# DEC-3\n\n## Outcome\n\nWe decide.\n")
    code, payload = resolve(world, repo, "DEC-3.decision")
    assert (code, payload["error"]["code"]) == (1, "E-RESOLVE-SECTION"), payload
    assert resolve(world, repo, "DEC-3.outcome")[0] == 0
    code, payload = resolve(world, repo, "DEC-3.Outcome")
    assert (code, payload["error"]["code"]) == (1, "E-RESOLVE-ADDRESS") and "DEC-3.outcome" in payload["error"]["expected"]


def test_ac34_anchor_stability(world):
    before = "# DEC-3\n\n## Context\n\n## Decision {#d4}\n\nText.\n"
    repo = local_repo_with(world, {"docs/dec/DEC-3.md": before}, adopt=("docs/dec",))
    code, first = resolve(world, repo, "DEC-3.d4")
    assert code == 0 and first["lines"] == [5, 7], first
    assert resolve(world, repo, "DEC-3.decision")[1]["error"]["code"] == "E-RESOLVE-SECTION"
    after = "# DEC-3\n\n## Context\n\n### The outcome, reworded {#d4}\n\nText.\n\n## Other\n"
    write_lf(repo / "docs/dec/DEC-3.md", after)
    code, moved = resolve(world, repo, "DEC-3.d4")
    assert code == 0 and moved["lines"] == [5, 7] and moved["bytes"] != first["bytes"], moved
    for former in ("DEC-3.decision", "DEC-3.context.the-outcome-reworded"):
        assert resolve(world, repo, former)[1]["error"]["code"] == "E-RESOLVE-SECTION", former


def test_ac50_runtime_never_infers_a_document_form(world):
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1\n\n## Context\n\n- a\n"}, adopt=("docs/dec",))
    before = resolve(world, repo, "DEC-1.context.1")
    write_lf(repo / "docs/dec/DEC-9.md", "# DEC-9\n\n## 4.1 Registry form\n\n- D4. Ledger is per registry.\n")
    world.git(repo, "add", "docs/dec/DEC-9.md")
    world.git(repo, "commit", "-q", "-m", "DEC-9")
    assert world.tessr(repo, "adopt", "docs/dec/DEC-9.md").code == 0
    after = resolve(world, repo, "DEC-1.context.1")
    unstamped = [(code, {key: value for key, value in answer.items() if key != "ledger_digest"})
                 for code, answer in (before, after)]
    assert unstamped[0] == unstamped[1], "the answer is unchanged; the stamp names the ledger the adoption moved"
    assert before[1]["ledger_digest"] != after[1]["ledger_digest"], (before, after)
    assert resolve(world, repo, "DEC-9.4-1-registry-form")[0] == 0
    assert resolve(world, repo, "DEC-9.4-1-registry-form.1")[0] == 0
    for label_address in ("DEC-9.4.1", "DEC-9.D4"):
        assert resolve(world, repo, label_address)[1]["error"]["code"] == "E-RESOLVE-SECTION", label_address


def test_ac51_renumbering_is_visible(world):
    text = "# Spec\n\n## 4 Forms\n\n### 4.1 Registry form\n\nBody.\n\n### 4.2 Other\n"
    repo = local_repo_with(world, {"docs/spec/SPEC-2.md": text, "docs/dec/DEC-1.md": "# A\n\n3. one\n4. two\n"},
                           adopt=("docs/spec", "docs/dec"))
    path = repo / "docs/spec/SPEC-2.md"
    write_lf(path, text.replace("### 4.1 Registry form", "### 5.1 Registry form"))
    assert resolve(world, repo, "SPEC-2.4.1")[1]["error"]["code"] == "E-RESOLVE-SECTION"
    assert resolve(world, repo, "SPEC-2.5.1")[1]["lines"] == [5, 7]
    write_lf(path, text.replace("### 4.1 Registry form", "### 5.1 Registry form").replace("### 4.2 Other", "### 4.1 Other"))
    assert resolve(world, repo, "SPEC-2.4.1")[1]["lines"] == [9, 9], "resolve answers the address as it stands"
    lists = repo / "docs/dec/DEC-1.md"
    before = resolve(world, repo, "DEC-1.2")
    write_lf(lists, "# A\n\n7. one\n8. two\n")
    assert resolve(world, repo, "DEC-1.2") == before


# -- AC-61: no shared forms --------------------------------------------------------------------------------

TWIN = FORMS_REGISTRIES + """
[registries.job]
prefix = "JOB"
title = "Jobs"
counter_start = 1

[registries.job.storage]
kind = "directory"
path = "docs/job"
""" + SPEC_FORM.replace("registries.spec", "registries.job")
JOB_STORAGE = '\n[registries.job.storage]\nkind = "directory"\npath = "docs/job"\n'



def test_ac61_identical_tables_resolve_in_their_own_entries(world):
    repo = local_repo_with(world, {"docs/spec/SPEC-1.md": NESTING, "docs/job/JOB-1.md": NESTING},
                           registries=TWIN, adopt=("docs/spec", "docs/job"))
    for prefix in ("SPEC", "JOB"):
        code, payload = resolve(world, repo, f"{prefix}-1.4.1.D1")
        assert code == 0 and payload["lines"] == [5, 5], payload


@pytest.mark.parametrize("extra, location", [
    ('\n[forms.numbered]\nkind = "markdown"\n', ".tessera/registries.toml#forms"),
    ('\n[registries.job]\nprefix = "JOB"\ntitle = "Jobs"\ncounter_start = 1\nform = "spec"\n',
     ".tessera/registries.toml#registries.job.form"),
    ('\n[registries.job]\nprefix = "JOB"\ntitle = "Jobs"\ncounter_start = 1\ndocument = "spec"\n',
     ".tessera/registries.toml#registries.job.document"),
])
def test_ac61_shared_form_shapes_refused(world, extra, location):
    repo = world.repo("repo")
    world.write_config(repo, FORMS_REGISTRIES + extra + (JOB_STORAGE if "job" in extra else ""), remote="")
    result = world.tessr(repo, "setup", "validate", "--worktree", "--json")
    assert result.code == 1, result.out
    errors = result.error()
    errors = errors if isinstance(errors, list) else [errors]
    assert [(e["code"], e["location"]) for e in errors] == [("E-CONFIG-SCHEMA", location)], errors
