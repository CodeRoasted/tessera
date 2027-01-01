"""AC-125, history this build cannot read (ADR-6.2): a Citation introduced before its readable
boundary, the oldest commit from which every commit to the judged tree declares the schema this build reads, is
`E-CITE-HISTORY`, never resolved by the present tree and never `E-CITE-SECTION`; `tessr fix confirm` re-affirms it with
a `confirm` line of the moves file whose two titles are the title its Address holds at the boundary and whose body is
that node's body there, and its lineage is then walked from the boundary.

The fixture is a local-mode repository: commit P declares `spec` under schema 8, holds
`docs/specs/SPEC-1.md` with `## 2. Errors`, and `NOTES.md` citing `SPEC-1.2`; commit B bumps the configuration to
schema 14; commit C changes a file no Citation names. Until the first release a build reads its own schema alone, so B
is the readable boundary."""

from __future__ import annotations

import re
from pathlib import Path

from support.world import configured, write_lf as _write_lf

SCHEMA_14 = """\
schema = 15

[project]
name = "unread"

[registries.spec]
prefix = "SPEC"
title = "Specs"
counter_start = 1

[registries.spec.storage]
kind = "directory"
path = "docs/specs"

[registries.spec.document]
kind = "markdown"

[[registries.spec.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
required = true
"""
SCHEMA_8_REGISTRIES = configured(SCHEMA_14, "").replace("schema = 15\n", "schema = 8\n", 1)
"""`SCHEMA_14` at schema 8, a schema this build does not read, in one file as schema 14 holds it in Local mode
(`configured`): its `[allocator]` and `[project]` tables are the bump's own, which a bump never changes (RUL-208)."""
SPEC = "docs/specs/SPEC-1.md"
SPEC_DOC = "# SPEC-1 — Spec\n\n## 1. Intro\n\nThe intro.\n\n## 2. Errors\n\nThe errors it raises.\n"
NOTES = "NOTES.md"
NOTES_AT = "NOTES.md:3:5"
LATER = "LATER.md"
LATER_AT = "LATER.md:3:5"
MOVES = ".tessera/moves"


def write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    _write_lf(path, text)


CONFIRMED = re.compile(r"confirm\tSPEC-1\.2\tErrors\tErrors\t[0-9a-f]{40}")


def unread(world, intro: bool = False) -> tuple[Path, str, str]:
    """The fixture: P, B and C committed on `main`, the Ledger adopted after the bump; P's and B's hashes. With
    `intro`, P's `INTRO.md` cites `SPEC-1.1` as well."""
    repo = world.repo("repo")
    write_lf(repo / ".tessera/registries.toml", SCHEMA_8_REGISTRIES)
    write_lf(repo / SPEC, SPEC_DOC)
    write_lf(repo / NOTES, "# Notes\n\nSee SPEC-1.2 for the errors.\n")
    if intro:
        write_lf(repo / "INTRO.md", "# Intro\n\nSee SPEC-1.1 first.\n")
    p = world.commit_all(repo, "P: spec under schema 8, NOTES.md cites SPEC-1.2")
    world.write_config(repo, SCHEMA_14, remote="")
    b = world.commit_all(repo, "B: the bump to schema 14")
    for argv in (("setup", "converge", "--json"), ("adopt", "docs/specs", "--json")):
        result = world.tessr(repo, *argv)
        assert result.code == 0, f"{argv}: {result.out}{result.err}"
    write_lf(repo / "README.md", "# Readme\n\nNothing cited.\n")
    world.commit_all(repo, "C: a file no Citation names")
    return repo, p, b


def findings(world, repo: Path, tree: str = "HEAD") -> list[dict]:
    result = world.tessr(repo, "check", "--tree", tree, "--json")
    return result.json()["errors"]


def codes(world, repo: Path, tree: str = "HEAD") -> list[tuple[str, str]]:
    return sorted((error["code"], error["location"]) for error in findings(world, repo, tree))


def ledger_refs(world, repo: Path) -> str:
    return world.git(repo, "for-each-ref", "refs/tessera/")


def confirmed(world, repo: Path) -> str:
    """`tessr fix confirm SPEC-1.2`, which must exit 0 and write no Ledger commit; the line it appended."""
    before = ledger_refs(world, repo)
    result = world.tessr(repo, "fix", "confirm", "SPEC-1.2", "--json")
    assert result.code == 0, f"confirm: {result.out}{result.err}"
    assert ledger_refs(world, repo) == before, "confirm wrote a Ledger commit"
    lines = (repo / MOVES).read_text("utf-8").splitlines()
    assert len(lines) == 1 and CONFIRMED.fullmatch(lines[0]), lines
    return lines[0]


def test_ac125_a_citation_written_before_the_readable_boundary_is_e_cite_history(world):
    repo, p, b = unread(world)
    result = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert result.code == 1, result.out
    errors = result.json()["errors"]
    assert [(error["code"], error["location"]) for error in errors] == [("E-CITE-HISTORY", NOTES_AT)], errors
    error = errors[0]
    assert error["message"] == (
        f"SPEC-1.2 was written at commit {p[:12]}, before commit {b[:12]}, the oldest whose configuration this build "
        f'reads; at {b[:12]}, SPEC-1.2 holds "Errors"'), error
    assert (error["expected"], error["found"]) == (
        "a citation whose meaning its history gives", "a line older than the readable history"), error
    assert error["next"] == 'if it meant "Errors": tessr fix confirm SPEC-1.2; else cite the section it meant', error


def test_ac125_confirm_re_affirms_it_with_a_moves_line_and_no_ledger_commit_and_it_then_resolves(world):
    repo, _, _ = unread(world)
    confirmed(world, repo)
    assert codes(world, repo, "worktree") == []
    world.commit_all(repo, "D: the confirm line")
    assert codes(world, repo) == []


def test_two_lines_older_than_the_readable_history_are_two_questions(world):
    # refs: AC-draft-fab8ce-2, AC-125
    """SPEC-1.2 was "Errors" for NOTES.md, then "Limits" for LATER.md, both before the boundary: one answer would settle both."""
    repo = world.repo("repo")
    write_lf(repo / ".tessera/registries.toml", SCHEMA_8_REGISTRIES)
    write_lf(repo / SPEC, SPEC_DOC)
    write_lf(repo / NOTES, "# Notes\n\nSee SPEC-1.2 for the errors.\n")
    world.commit_all(repo, "SPEC-1.2 is Errors, and cited")
    write_lf(repo / SPEC, SPEC_DOC.replace("2. Errors\n\nThe errors it raises.", "2. Limits\n\nThe limits it has."))
    world.commit_all(repo, "SPEC-1.2 is Limits")
    write_lf(repo / LATER, "# Later\n\nSee SPEC-1.2 for the limits.\n")
    world.commit_all(repo, "Limits is cited")
    world.write_config(repo, SCHEMA_14, remote="")
    world.commit_all(repo, "the bump to schema 14")
    for argv in (("setup", "converge", "--json"), ("adopt", "docs/specs", "--json")):
        assert world.tessr(repo, *argv).code == 0
    both = [("E-CITE-HISTORY", LATER_AT), ("E-CITE-HISTORY", NOTES_AT)]
    assert codes(world, repo) == both
    refused = world.tessr(repo, "fix", "confirm", "SPEC-1.2")
    assert refused.code == 1 and "E-CONFIRM-STATE" in refused.err, refused.out + refused.err
    assert LATER_AT in refused.err and NOTES_AT in refused.err, refused.err
    assert codes(world, repo, "worktree") == both, "nothing is written"
    write_lf(repo / NOTES, "# Notes\n\nSee the errors.\n")
    assert world.tessr(repo, "fix", "confirm", "SPEC-1.2").code == 0
    assert codes(world, repo, "worktree") == []


def test_ac125_the_same_line_answers_whatever_its_body(world):
    # refs: AC-125
    repo, _, _ = unread(world)
    line = confirmed(world, repo)
    write_lf(repo / MOVES, line.rsplit("\t", 1)[0] + "\t" + "0" * 40 + "\n")
    assert codes(world, repo, "worktree") == []


def test_ac125_a_confirmed_citation_is_walked_from_the_boundary_and_breaks_at_a_later_retitle_and_rewrite(world):
    repo, _, _ = unread(world)
    confirmed(world, repo)
    world.commit_all(repo, "D: the confirm line")
    write_lf(repo / SPEC, SPEC_DOC.replace("## 2. Errors\n\nThe errors it raises.", "## 2. Faults\n\nAnother text."))
    world.commit_all(repo, "E: ## 2. retitled and rewritten")
    assert codes(world, repo) == [("E-CITE-IDENTITY", NOTES_AT)]


def test_ac125_a_citation_written_after_the_boundary_is_judged_as_before(world):
    repo, _, _ = unread(world)
    write_lf(repo / LATER, "# Later\n\nSee SPEC-1.2 too.\n")
    world.commit_all(repo, "D: a Citation of SPEC-1.2 after the bump")
    assert codes(world, repo) == [("E-CITE-HISTORY", NOTES_AT)]
    write_lf(repo / SPEC, SPEC_DOC.replace("## 2. Errors\n\nThe errors it raises.", "## 2. Faults\n\nAnother text."))
    world.commit_all(repo, "E: ## 2. retitled and rewritten")
    assert codes(world, repo) == [("E-CITE-HISTORY", NOTES_AT), ("E-CITE-IDENTITY", LATER_AT)]


def test_ac125_an_ignore_entry_naming_e_cite_history_with_its_path_and_address_ignores_it(world):
    repo, _, _ = unread(world)
    write_lf(repo / ".tessera/ignore.toml", f"""schema = 1

[[ignore]]
code = "E-CITE-HISTORY"
path = "{NOTES}"
address = "SPEC-1.2"
count = 1
reason = "Read once against the history before the bump."
""")
    world.commit_all(repo, "D: the ignore entry")
    result = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert result.code == 0 and result.json()["errors"] == [], result.out


def test_ac125_confirm_takes_several_addresses_in_order_with_no_ledger_commit(world):
    repo, _, _ = unread(world, intro=True)
    before = ledger_refs(world, repo)
    result = world.tessr(repo, "fix", "confirm", "SPEC-1.2", "SPEC-1.1", "--json")
    assert result.code == 0, result.out + result.err
    assert ledger_refs(world, repo) == before, "confirm wrote a Ledger commit"
    assert [item["address"] for item in result.json()["addresses"]] == ["SPEC-1.2", "SPEC-1.1"], result.out
    lines = (repo / MOVES).read_text("utf-8").splitlines()
    assert [line.split("\t")[1:4] for line in lines] == [["SPEC-1.2", "Errors", "Errors"],
                                                          ["SPEC-1.1", "Intro", "Intro"]], lines


def test_ac125_confirm_refuses_every_address_before_any_write(world):
    repo, _, _ = unread(world)
    refused = world.tessr(repo, "fix", "confirm", "SPEC-1.2", "SPEC-1.9", "--json")
    assert (refused.code, refused.error()["code"], refused.error()["location"]) == (1, "E-CONFIRM-STATE", "SPEC-1.9"), \
        refused.out
    assert not (repo / MOVES).exists(), "a refused confirm wrote the moves file"
    twice = world.tessr(repo, "fix", "confirm", "SPEC-1.2", "SPEC-1.2", "--json")
    assert (twice.code, twice.error()["code"]) == (1, "E-CLI-USAGE"), twice.out
    assert not (repo / MOVES).exists(), "a refused confirm wrote the moves file"


def test_ac125_a_registries_file_that_does_not_parse_is_history_this_build_cannot_read(world):
    repo = world.repo("repo")
    write_lf(repo / ".tessera/registries.toml", SCHEMA_14.replace('name = "unread"', 'name = "unread'))
    write_lf(repo / SPEC, SPEC_DOC)
    write_lf(repo / NOTES, "# Notes\n\nSee SPEC-1.2 for the errors.\n")
    world.commit_all(repo, "P: schema 14 declared, not parsing as TOML")
    world.write_config(repo, SCHEMA_14, remote="")
    world.commit_all(repo, "B: the configuration repaired")
    for argv in (("setup", "converge", "--json"), ("adopt", "docs/specs", "--json")):
        assert world.tessr(repo, *argv).code == 0, argv
    assert codes(world, repo) == [("E-CITE-HISTORY", NOTES_AT)]


def adopted_later(world, schema_8: bool) -> Path:
    """Commits holding no `.tessera/`, one writing `## 2. Errors` and `NOTES.md` citing `SPEC-1.2`; then the
    adoption declaring `spec` under schema 14, or under schema 8 followed by the bump to schema 14."""
    repo = world.repo("repo")
    write_lf(repo / "README.md", "# Readme\n")
    world.commit_all(repo, "before Tessera")
    write_lf(repo / SPEC, SPEC_DOC)
    write_lf(repo / NOTES, "# Notes\n\nSee SPEC-1.2 for the errors.\n")
    world.commit_all(repo, "the spec, and NOTES.md citing SPEC-1.2, before Tessera")
    if schema_8:
        write_lf(repo / ".tessera/registries.toml", SCHEMA_8_REGISTRIES)
        world.commit_all(repo, "the adoption, under schema 8")
    world.write_config(repo, SCHEMA_14, remote="")
    world.commit_all(repo, "the adoption, under schema 14" if not schema_8 else "the bump to schema 14")
    for argv in (("setup", "converge", "--json"), ("adopt", "docs/specs", "--json")):
        assert world.tessr(repo, *argv).code == 0, argv
    return repo


def test_ac125_a_citation_before_the_adoption_is_followed_in_the_configuration_the_adoption_declared(world):
    repo = adopted_later(world, schema_8=False)
    assert codes(world, repo) == []
    write_lf(repo / SPEC, SPEC_DOC.replace("## 2. Errors\n\nThe errors it raises.", "## 2. Faults\n\nAnother text."))
    world.commit_all(repo, "## 2. retitled and rewritten")
    assert codes(world, repo) == [("E-CITE-IDENTITY", NOTES_AT)]


def test_ac125_a_citation_before_an_adoption_under_schema_8_is_e_cite_history(world):
    repo = adopted_later(world, schema_8=True)
    assert codes(world, repo) == [("E-CITE-HISTORY", NOTES_AT)]


def test_ac125_with_the_bump_staged_on_no_identity_baseline_it_is_e_check_bump(world):
    """A bump staged on a default branch that declares no identity baseline is refused before C2 (AC-125, ADR-6.2):
    no Citation is judged, so none is `E-CITE-HISTORY`."""
    repo = world.repo("repo")
    write_lf(repo / ".tessera/registries.toml", SCHEMA_8_REGISTRIES)
    write_lf(repo / SPEC, SPEC_DOC)
    write_lf(repo / NOTES, "# Notes\n\nSee SPEC-1.2 for the errors.\n")
    p = world.commit_all(repo, "P: spec under schema 8")
    world.write_config(repo, SCHEMA_14, remote="")
    world.git(repo, "add", "-A")
    result = world.tessr(repo, "check", "--tree", "staged", "--json")
    payload = result.json()
    assert (result.code, [error["code"] for error in payload["errors"]], payload["arms_run"]) == (
        1, ["E-CHECK-BUMP"], ["C1"]), result.out
    # Its new words: the value quoted, and the build that can commit it named (AC-125, AC-614).
    assert payload["errors"][0]["next"] == (f'with a tessr that reads schema 8, set baseline = "{p}" under [identity] '
                                            "and land it alone, then stage the bump on it"), payload


def test_ac125_with_head_unreadable_the_boundary_is_your_change(world):
    """A branch whose `HEAD` declares a configuration this build cannot read, repaired in the staged tree: no commit to
    the judged tree is readable, so the boundary is your change (ADR-6.2) for the Citation of P, and `tessr fix confirm`
    re-affirms it with the body the staged tree holds."""
    repo, p, _ = unread(world)
    world.git(repo, "checkout", "-q", "-b", "topic")
    write_lf(repo / ".tessera/registries.toml", SCHEMA_14.replace('name = "unread"', 'name = "unread'))
    world.commit_all(repo, "U: the configuration broken")
    world.write_config(repo, SCHEMA_14, remote="")
    world.git(repo, "add", "-A")
    errors = findings(world, repo, "staged")
    history = [error for error in errors if error["code"] == "E-CITE-HISTORY"]
    assert [error["location"] for error in history] == [NOTES_AT], errors
    assert history[0]["message"] == (f"SPEC-1.2 was written at commit {p[:12]}; this build reads no configuration older "
                                     'than your change; in your change, SPEC-1.2 holds "Errors"'), history
    result = world.tessr(repo, "fix", "confirm", "SPEC-1.2", "--json")
    assert result.code == 0, result.out + result.err
    assert [CONFIRMED.fullmatch(line) is not None for line in result.json()["lines"]] == [True], result.out
    world.git(repo, "add", "-A")
    assert [error for error in findings(world, repo, "staged") if error["code"] == "E-CITE-HISTORY"] == []


def test_ac125_a_schema_defect_in_a_key_no_arm_reads_leaves_a_commit_readable(world):
    """P declares schema 14 and an `[mcp]` table holding `max_results = 0`, a schema defect in a key no arm after C1
    reads (UGD-7.1): P is readable, and the Citation is followed from P."""
    repo = world.repo("repo")
    world.write_config(repo, SCHEMA_14 + "\n[mcp]\nclients = []\nmax_results = 0\n", remote="")
    write_lf(repo / SPEC, SPEC_DOC)
    write_lf(repo / NOTES, "# Notes\n\nSee SPEC-1.2 for the errors.\n")
    world.commit_all(repo, "P: schema 14, an [mcp] max_results of 0")
    world.write_config(repo, SCHEMA_14, remote="")
    world.commit_all(repo, "B: the [mcp] table removed")
    for argv in (("setup", "converge", "--json"), ("adopt", "docs/specs", "--json")):
        assert world.tessr(repo, *argv).code == 0, argv
    assert codes(world, repo) == []
    write_lf(repo / SPEC, SPEC_DOC.replace("## 2. Errors\n\nThe errors it raises.", "## 2. Faults\n\nAnother text."))
    world.commit_all(repo, "## 2. retitled and rewritten")
    assert codes(world, repo) == [("E-CITE-IDENTITY", NOTES_AT)]


def test_ac125_a_schema_defect_in_a_key_the_arms_read_leaves_a_commit_unreadable(world):
    """P's `[registries.spec.storage]` lacks its `path`, a key the arms read: P is unreadable, and the Citation is
    `E-CITE-HISTORY`."""
    repo = world.repo("repo")
    world.write_config(repo, SCHEMA_14.replace('path = "docs/specs"\n', ""), remote="")
    write_lf(repo / SPEC, SPEC_DOC)
    write_lf(repo / NOTES, "# Notes\n\nSee SPEC-1.2 for the errors.\n")
    world.commit_all(repo, "P: schema 14, a storage table without its path")
    world.write_config(repo, SCHEMA_14, remote="")
    world.commit_all(repo, "B: the path declared")
    for argv in (("setup", "converge", "--json"), ("adopt", "docs/specs", "--json")):
        assert world.tessr(repo, *argv).code == 0, argv
    assert codes(world, repo) == [("E-CITE-HISTORY", NOTES_AT)]


def test_ac125_a_configuration_breaking_only_a_rule_of_s1_s14_is_readable(world):
    """P declares schema 14 and a `max_age` on the durable Registry `spec` (`E-CONFIG-SEMANTIC`, S11, UGD-15): its
    validation by the schema passes, so P is readable and the Citation is followed from P."""
    repo = world.repo("repo")
    assert SCHEMA_14.count('[registries.spec]\nprefix = "SPEC"\n') == 1, SCHEMA_14
    world.write_config(repo, SCHEMA_14.replace('[registries.spec]\nprefix = "SPEC"\n',
                                               '[registries.spec]\nprefix = "SPEC"\nmax_age = 30\n'), remote="")
    write_lf(repo / SPEC, SPEC_DOC)
    write_lf(repo / NOTES, "# Notes\n\nSee SPEC-1.2 for the errors.\n")
    world.commit_all(repo, "P: schema 14, a max_age on a durable Registry")
    world.write_config(repo, SCHEMA_14, remote="")
    world.commit_all(repo, "B: the max_age removed")
    for argv in (("setup", "converge", "--json"), ("adopt", "docs/specs", "--json")):
        assert world.tessr(repo, *argv).code == 0, argv
    assert codes(world, repo) == []
    write_lf(repo / SPEC, SPEC_DOC.replace("## 2. Errors\n\nThe errors it raises.", "## 2. Faults\n\nAnother text."))
    world.commit_all(repo, "## 2. retitled and rewritten")
    assert codes(world, repo) == [("E-CITE-IDENTITY", NOTES_AT)]


RENAMED = "docs/specs/SPEC-1-errors.md"


def test_ac125_the_boundary_is_read_at_the_entry_s_file_on_its_chain_after_a_recorded_rename(world):
    """`docs/specs/SPEC-1.md` renamed after B, bytes unchanged, and `tessr sync` recording the move: the Entry's own
    recorded locator does not start its chain, so the boundary B is read at the file's name at B."""
    repo, p, b = unread(world)
    world.git(repo, "mv", SPEC, RENAMED)
    world.commit_all(repo, "D: SPEC-1 renamed, bytes unchanged")
    assert world.tessr(repo, "sync").code == 0
    errors = findings(world, repo)
    assert [(error["code"], error["location"]) for error in errors] == [("E-CITE-HISTORY", NOTES_AT)], errors
    assert errors[0]["message"] == (
        f"SPEC-1.2 was written at commit {p[:12]}, before commit {b[:12]}, the oldest whose configuration this build "
        f'reads; at {b[:12]}, SPEC-1.2 holds "Errors"'), errors


def started_after_the_boundary(world, retitled: bool) -> Path:
    """P under schema 8, B the bump, then `LATER.md` citing `SPEC-1.2` after B, then at R `docs/specs/SPEC-1.md`
    renamed and edited in one step (`## 2.` retitled with `retitled`), relinked and synced: the chain starts at R."""
    repo = world.repo("retitled" if retitled else "kept")
    write_lf(repo / ".tessera/registries.toml", SCHEMA_8_REGISTRIES)
    write_lf(repo / SPEC, SPEC_DOC)
    write_lf(repo / NOTES, "# Notes\n\nSee SPEC-1.2 for the errors.\n")
    world.commit_all(repo, "P: spec under schema 8")
    world.write_config(repo, SCHEMA_14, remote="")
    world.commit_all(repo, "B: the bump to schema 14")
    for argv in (("setup", "converge", "--json"), ("adopt", "docs/specs", "--json")):
        assert world.tessr(repo, *argv).code == 0, argv
    write_lf(repo / LATER, "# Later\n\nSee SPEC-1.2 too.\n")
    world.commit_all(repo, "a Citation of SPEC-1.2 after B")
    world.git(repo, "mv", SPEC, RENAMED)
    changed = "## 2. Faults\n\nAnother text." if retitled else "## 2. Errors\n\nThe errors it raises, at R."
    write_lf(repo / RENAMED, SPEC_DOC.replace("## 2. Errors\n\nThe errors it raises.", changed))
    world.commit_all(repo, "R: SPEC-1 renamed and edited in one step")
    assert world.tessr(repo, "relink", "SPEC-1", RENAMED).code == 0
    world.commit_all(repo, "the relink line")
    assert world.tessr(repo, "sync").code == 0
    return repo


def test_ac125_a_citation_after_the_boundary_and_before_the_chain_starts_is_never_e_cite_history(world):
    """Written after B and before R: judged as before, resolving while `## 2. Errors` keeps its title at R and
    `E-CITE-IDENTITY` once it is retitled there; only the Citation of P is `E-CITE-HISTORY`."""
    kept = started_after_the_boundary(world, retitled=False)
    assert codes(world, kept) == [("E-CITE-HISTORY", NOTES_AT)]
    retitled = started_after_the_boundary(world, retitled=True)
    assert codes(world, retitled) == [("E-CITE-HISTORY", NOTES_AT), ("E-CITE-IDENTITY", LATER_AT)]


def test_ac125_a_chain_that_starts_after_the_boundary_is_read_at_its_oldest_step(world):
    """At B's child R, `docs/specs/SPEC-1.md` renamed and edited in one step, then relinked: the chain starts at R,
    the boundary is R, and the line `tessr fix confirm` appends carries the body `## 2. Errors` has at R, which the
    Citation then resolves with."""
    repo = world.repo("repo")
    write_lf(repo / ".tessera/registries.toml", SCHEMA_8_REGISTRIES)
    write_lf(repo / SPEC, SPEC_DOC)
    write_lf(repo / NOTES, "# Notes\n\nSee SPEC-1.2 for the errors.\n")
    p = world.commit_all(repo, "P: spec under schema 8")
    world.write_config(repo, SCHEMA_14, remote="")
    world.commit_all(repo, "B: the bump to schema 14")
    for argv in (("setup", "converge", "--json"), ("adopt", "docs/specs", "--json")):
        assert world.tessr(repo, *argv).code == 0, argv
    world.git(repo, "mv", SPEC, RENAMED)
    write_lf(repo / RENAMED, SPEC_DOC.replace("The errors it raises.", "The errors it raises, at R."))
    r = world.commit_all(repo, "R: SPEC-1 renamed and its ## 2. edited in one step")
    assert world.tessr(repo, "relink", "SPEC-1", RENAMED).code == 0
    world.commit_all(repo, "the relink line")
    assert world.tessr(repo, "sync").code == 0
    errors = findings(world, repo)
    history = [error for error in errors if error["code"] == "E-CITE-HISTORY"]
    assert [error["location"] for error in history] == [NOTES_AT], errors
    assert history[0]["message"] == (
        f"SPEC-1.2 was written at commit {p[:12]}, before commit {r[:12]}, where the history Tessera follows for "
        f'SPEC-1 starts; at {r[:12]}, SPEC-1.2 holds "Errors"'), history
    confirmed(world, repo)
    assert codes(world, repo, "worktree") == []


def test_ac125_a_citation_introduced_in_a_readable_commit_before_the_boundary_is_never_e_cite_history(world):
    """P9 declares `spec` under schema 14 and cites `SPEC-1.2`; Q moves the configuration to schema 8; B bumps it back:
    B is the readable boundary, and P9, though before it, is a commit this build reads, so its Citation is judged as
    every Citation is, never `E-CITE-HISTORY`, while the Citation of Q is."""
    repo = world.repo("repo")
    world.write_config(repo, SCHEMA_14, remote="")
    write_lf(repo / SPEC, SPEC_DOC)
    write_lf(repo / NOTES, "# Notes\n\nSee SPEC-1.2 for the errors.\n")
    world.commit_all(repo, "P9: spec under schema 14, NOTES.md cites SPEC-1.2")
    (repo / ".tessera/registries.toml").unlink()
    write_lf(repo / ".tessera/registries.toml", SCHEMA_8_REGISTRIES)
    write_lf(repo / LATER, "# Later\n\nSee SPEC-1.2 too.\n")
    world.commit_all(repo, "Q: the configuration under schema 8, LATER.md cites SPEC-1.2")
    world.write_config(repo, SCHEMA_14, remote="")
    world.commit_all(repo, "B: the bump to schema 14")
    for argv in (("setup", "converge", "--json"), ("adopt", "docs/specs", "--json")):
        assert world.tessr(repo, *argv).code == 0, argv
    assert codes(world, repo) == [("E-CITE-HISTORY", LATER_AT)]
