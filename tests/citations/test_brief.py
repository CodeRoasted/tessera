"""`tessr brief` long: AC-78 to AC-82; `--short`'s first stage, the coverage as counts:
AC-199."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from support.fixing import offered
from support.brief import (FIXTURE, ROW_TABLE_ROWS, brief_repo, file_lines, keyed_repo, remote_pair, row_table_repo,
                           text)
from support.mcp import Mcp, declare_mcp, engine_post
from support.world import FORMS_REGISTRIES, local_repo_with, run_bounded, write_lf
from tessr.citations.directives import IGNORE


def brief(world, repo: Path, *argv: str):
    return world.tessr(repo, "brief", *argv)


def body(output: str) -> str:
    """The brief without its stamp, one line (AC-319), and its resolution line."""
    lines = output.split("\n")
    assert lines[0].startswith("stamp: ") and lines[1].startswith("resolved: "), output
    return "\n".join(lines[2:])


def golden(name: str, actual: str) -> None:
    expected = (FIXTURE / name).read_text("utf-8")
    assert actual == expected, f"{name} differs from the golden:\n--- actual ---\n{actual}--- expected ---\n{expected}"


def stamped(world, repo: Path, output: str) -> str:
    """`output` with the commit and the ledger digest of this run's repository named, not written: each ledger commit
    records the time it was written, so the digest of its heads differs from run to run (ADR-26.2.8)."""
    head = world.git(repo, "rev-parse", "HEAD")
    named = output.replace(f"worktree {head[:12]} · default branch {head[:12]} · ",
                           "worktree <HEAD> · default branch <HEAD> · ", 1)
    return re.sub(r"(?m)\A(stamp: .* · ledgers )[0-9a-f]{12}$", r"\1<DIGEST>", named)


def test_ac78_the_long_brief(world):
    repo = brief_repo(world)
    result = brief(world, repo, "Ledger")
    assert result.code == 0, result.err
    golden("ledger.txt", stamped(world, repo, result.out))
    for argument in ("LEX-3", "ledger", "LEDGER"):
        other = brief(world, repo, argument)
        assert other.code == 0, other.err
        assert body(other.out) == body(result.out), f"brief {argument} differs in its body:\n{other.out}"
    assert brief(world, repo, "LEX-3").out.split("\n")[1] == "resolved: address LEX-3"


def test_ac78_json_carries_the_same_content(world):
    repo = brief_repo(world)
    payload = brief(world, repo, "Ledger", "--json").json()
    assert payload["resolved"] == {"argument": "Ledger", "by": "name", "address": "LEX-3", "row": "Ledger",
                                   "name": "Ledger"}, payload
    assert [cited["address"] for cited in payload["cites"]] == ["DEC-2.d4", "DEC-1"], payload["cites"]
    assert [(group["address"], [(item["address"], item["path"], item["line"], item["kind"])
                                for item in group["citers"]]) for group in payload["cited_by"]] == [
        ("LEX-3", [(None, "README.md", 3, "name"), ("DEC-2", "docs/dec/DEC-2.md", 1, "name"),
                   ("NOTE-1.2", "docs/design-notes/NOTE-1.md", 4, "name")])], payload["cited_by"]
    assert payload["node"]["table_header"] == {"lines": [7, 8], "text": "| Term | Meaning |\n|---|---|\n"}, \
        f"the row's own table's header and delimiter rows, never the first table's: {payload['node']}"
    assert payload["node"]["text"] == text("docs/lexicon.md").split("\n")[10] + "\n", payload["node"]["text"]
    assert "fields" not in payload["node"], f"node.fields is dropped (UG-4): {sorted(payload['node'])}"



def test_ac79_deterministic_and_stamped(world):
    first, second = remote_pair(world)
    head = world.git(first, "rev-parse", "HEAD")
    for argv in (("Ledger",), ("Ledger", "--json"), ("DEC-2",)):
        one, two = brief(world, first, *argv), brief(world, second, *argv)
        assert one.code == 0 and two.code == 0, (one.err, two.err)
        assert one.out == two.out, f"brief {argv} differs between two clones:\n{one.out}\n---\n{two.out}"
        assert world.tessr(second, "system", "index", "rebuild").code == 0
        assert brief(world, second, *argv).out == one.out, f"brief {argv} changed after deleting the derived index"
    assert brief(world, first, "Ledger").out.split("\n")[0].startswith(f"stamp: worktree {head[:12]} · default branch ")
    stamps = []
    for edit in ("one edit\n", "another edit\n"):
        write_lf(first / "README.md", text("README.md") + edit)
        stamp = brief(world, first, "Ledger").out.split("\n")[0]
        assert stamp.startswith(f"stamp: worktree {head[:12]}, 1 path differs ("), stamp
        stamps.append(stamp)
    assert stamps[0] != stamps[1], f"two different edits of one path print one stamp: {stamps}"
    write_lf(first / "README.md", text("README.md") + "one edit\n")
    write_lf(second / "README.md", text("README.md") + "one edit\n")
    assert brief(world, first, "Ledger").out == brief(world, second, "Ledger").out


def test_ac79_an_untracked_file_the_judgement_does_not_read_is_neither_counted_nor_digested(world):
    """An untracked file outside every Registry's storage and outside `.tessera/`, citing the briefed Entry: the stamp
    is the clean tree's, whatever its bytes, and `git add` of it changes the count, the digest and the citers
    together. An untracked draft file in a Registry's storage, and an untracked file of `.tessera/`, are counted and
    digested: the judgement reads them."""
    repo = brief_repo(world)
    head = world.git(repo, "rev-parse", "HEAD")
    clean = brief(world, repo, "Ledger", "--json").json()
    (repo / "notes").mkdir()
    assert clean["coordinate"] == {"tree": "worktree", "head": head, "differ": 0, "digest": None}, clean["coordinate"]
    for words in ("See the Ledger.", "See the Ledger again."):
        write_lf(repo / "notes/scratch.md", f"# Scratch\n\n{words}\n")
        untracked = brief(world, repo, "Ledger", "--json").json()
        assert (untracked["coordinate"], untracked["cited_by"]) == (clean["coordinate"], clean["cited_by"]), \
            f"an untracked file nothing reads changed the brief: {untracked['coordinate']}"
    world.git(repo, "add", "notes/scratch.md")
    added = brief(world, repo, "Ledger", "--json").json()
    assert (added["coordinate"]["differ"], added["coordinate"]["digest"] is not None) == (1, True), added["coordinate"]
    citers = [(item["path"], item["line"]) for group in added["cited_by"] for item in group["citers"]]
    assert ("notes/scratch.md", 3) in citers, f"the added file is a citer: {citers}"
    world.git(repo, "rm", "-q", "--cached", "notes/scratch.md")
    (repo / "notes/scratch.md").unlink()
    for read in ("docs/dec/DEC-9.md", ".tessera/moves"):
        write_lf(repo / read, "# DEC-9 — Draft\n" if read.startswith("docs/") else "")
        stamp = brief(world, repo, "Ledger", "--json").json()["coordinate"]
        assert (stamp["differ"], stamp["digest"] is not None) == (1, True), (read, stamp)
        (repo / read).unlink()



@pytest.mark.skipif(not hasattr(Path, "symlink_to") or __import__("os").name == "nt",
                    reason="a symbolic link needs a POSIX file system")
def test_ac79_a_symbolic_link_is_digested_at_the_blob_git_commits_for_it(world):
    """A tracked file replaced by a symbolic link is counted at the blob of its target's text, the blob git commits
    for a link: its stamp is not a deleted path's, which has the zero id, and staging the link leaves it unchanged."""
    repo = brief_repo(world)
    readme = repo / "README.md"
    readme.unlink()
    deleted = brief(world, repo, "Ledger", "--json").json()["coordinate"]
    readme.symlink_to("docs/lexicon.md")
    linked = brief(world, repo, "Ledger", "--json").json()["coordinate"]
    world.git(repo, "add", "README.md")
    staged = brief(world, repo, "Ledger", "--json").json()["coordinate"]
    assert (deleted["differ"], linked["differ"]) == (1, 1), (deleted, linked)
    assert linked["digest"] != deleted["digest"], "a link and a deleted path print one stamp"
    assert staged == linked, f"staging a link changed the working tree's stamp: {linked} then {staged}"

def test_ac80_coverage(world):
    """The extended fixture's coverage, golden; a case variant of the name is listed with its spans, 50 lines then a
    count of the rest; the declared name, in its declared case, is a citation listed under cited by, never in the
    coverage (ADR-10.2)."""
    repo = brief_repo(world, extended=True)
    result = brief(world, repo, "Ledger")
    assert result.code == 0, result.err
    coverage = result.out[result.out.index("== coverage ==\n"):]
    golden("coverage.txt", coverage)
    payload = brief(world, repo, "Ledger", "--json").json()
    variants = payload["coverage"]["case_variants"]
    many = 60 - len(variants)
    assert many > 0, variants
    write_lf(repo / "docs/many.md", "".join(f"ledger variant {n}.\n" for n in range(many)))
    world.commit_all(repo, "sixty case variants")
    listed = brief(world, repo, "Ledger")
    line = next(line for line in listed.out.split("\n") if line.startswith("case variants (60): "))
    assert line.endswith(", and 10 more (--json lists every one)"), line
    assert len(brief(world, repo, "Ledger", "--json").json()["coverage"]["case_variants"]) == 60
    assert "undeclared mentions" not in listed.out, listed.out
    assert set(payload["coverage"]) == {"beyond", "case_variants", "equal_titles", "excluded"}, payload["coverage"]


def test_ac80_a_line_citing_the_entry_is_a_citer_and_no_case_variant(world):
    """`README.md:3` (`The Ledger is defined in the lexicon.`), the NOTE-1.2 line, and a heading `# ledger, the Ledger`
    each cite the entry by its name: each is listed under cited by and none among the case variants (ADR-10.2)."""
    repo = brief_repo(world)
    write_lf(repo / "docs/cache.md", "# ledger, the Ledger\n\nA cache of the ledger.\n")
    world.commit_all(repo, "a heading citing the entry")
    payload = brief(world, repo, "Ledger", "--json").json()
    citers = {(item["path"], item["line"]) for group in payload["cited_by"] for item in group["citers"]}
    variants = {(item["path"], item["line"]) for item in payload["coverage"]["case_variants"]}
    assert {("README.md", 3), ("docs/design-notes/NOTE-1.md", 4), ("docs/cache.md", 1)} <= citers, citers
    assert not citers & variants, f"lines listed both as citers and as case variants: {sorted(citers & variants)}"
    assert ("docs/cache.md", 3) in variants, f"the heading's file's plain case variant is still listed: {variants}"


def test_ac81_no_guess(world):
    repo = brief_repo(world)
    result = brief(world, repo, "Ledgers")
    assert result.code == 1 and "error[E-BRIEF-TERM]" in result.err, (result.code, result.err)
    assert "global registry global (docs/lexicon.md, 3 names bound)" in result.err, result.err
    for other in ("Engine", "Allocator", "engine", "allocator", "per-registry allocation history"):
        assert other not in result.err, f"the refusal names another name or a text ({other}): {result.err}"
    suggested = [line for line in result.err.split("\n") if line.startswith("  did you mean: ")]
    assert suggested == ["  did you mean: tessr brief Ledger"], \
        f"a suggestion names a global entry by its name alone (AC-293):\n{result.err}"
    assert result.out == "" and "== text ==" not in result.err, "a suggestion was resolved"
    unknown = brief(world, repo, "DEC-99", "--json")
    assert unknown.code == 1 and unknown.error()["code"] == "E-RESOLVE-UNKNOWN", unknown.out


def test_ac81_the_refusal_states_the_global_registry(world):
    """`E-BRIEF-TERM` states the global registry it compared against, and its `next` is the command that declares the
    argument as a name, after the brief of the entry it suggests."""
    repo = brief_repo(world)
    error = brief(world, repo, "Ledgers", "--json").error()
    assert (error["code"], error["message"], error["expected"], error["next"]) == (
        "E-BRIEF-TERM", "no name of the global registry global (docs/lexicon.md, 3 names bound) is the argument or has "
                        'its slug "ledgers", and the argument is not an address of a declared prefix',
        "a name of the global registry global, or an address",
        "tessr brief Ledger"), error


def test_ac82_brief_of_a_commit(world):
    repo = brief_repo(world)
    head = world.git(repo, "rev-parse", "HEAD")
    at_commit = brief(world, repo, "Ledger", "--tree", head)
    assert at_commit.code == 0, at_commit.err
    assert at_commit.out.split("\n")[0].startswith(f"stamp: commit {head[:12]} · "), at_commit.out
    assert body(at_commit.out) == body(brief(world, repo, "Ledger").out)
    by_name = brief(world, repo, "Ledger", "--tree", "HEAD")
    assert by_name.out == at_commit.out
    payload = brief(world, repo, "Ledger", "--tree", head, "--json").json()
    assert payload["coordinate"] == {"tree": "commit", "commit": head}, payload["coordinate"]


# -- AC-78.a (ruled after item 3: a declaration is not a citation, UGD-8.2) ------------------------------

DECLARING_REGISTRIES = """\
schema = 15

[project]
name = "declarations"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[registries.wip]
prefix = "WIP"
title = "Work in progress"
counter_start = 1

[registries.wip.storage]
kind = "file"
path = "docs/wip.md"

[registries.wip.rows]
on = "heading"
level = 2

[registries.roadmap]
prefix = "RM"
title = "Roadmap"
counter_start = 1

[registries.roadmap.storage]
kind = "file"
path = "docs/roadmap.md"

[registries.roadmap.rows]
on = "table"
column = "Id"
key = "id"
title_column = "Title"
"""
DECLARING = {
    "docs/dec/DEC-1.md": "# DEC-1 — One engine, after DEC-2\n\nThis is DEC-1 itself.\n",
    "docs/dec/DEC-2.md": "# DEC-2 — Ledger\n\nBody.\n",
    "docs/dec/DEC-3.md": "# DEC-3 — Withdrawn\n\nBody.\n",
    "docs/wip.md": "# Work\n\n## WIP-1 — First\n\nSee WIP-1 here.\n",
    "docs/roadmap.md": "| Id | Title | Status |\n|---|---|---|\n| RM-1 | Plan | |\n",
}


def test_ac78a_a_declaration_is_not_a_citation(world):
    repo = local_repo_with(world, DECLARING, registries=DECLARING_REGISTRIES,
                           adopt=("docs/dec", "docs/wip.md", "docs/roadmap.md"))

    def payload(address: str) -> dict:
        result = brief(world, repo, address, "--json")
        assert result.code == 0, result.out
        return result.json()

    def citers(found: dict) -> list[tuple[str, str, int]]:
        return [(group["address"], item["path"], item["line"]) for group in found["cited_by"]
                for item in group["citers"]]

    second = payload("DEC-2")
    assert second["cites"] == [], f"DEC-2 cites itself through its heading: {second['cites']}"
    assert citers(second) == [("DEC-2", "docs/dec/DEC-1.md", 1)], "another id on a heading line stays a citation"
    first = payload("DEC-1")
    assert [cited["address"] for cited in first["cites"]] == ["DEC-2", "DEC-1"], first["cites"]
    assert citers(first) == [("DEC-1", "docs/dec/DEC-1.md", 3)], "only the body line of DEC-1 cites DEC-1"
    row = payload("WIP-1")
    assert citers(row) == [("WIP-1", "docs/wip.md", 5)], "a heading row's own id on its heading is a declaration"
    keyed = payload("RM-1")
    assert keyed["cites"] == [] and citers(keyed) == [], "a table row's id key cell is a declaration"
    retired = world.tessr(repo, "retire", "--now", "DEC-3", "--force", "--reason", "withdrawn")
    assert retired.code == 0, retired.out
    assert (repo / "docs/dec/DEC-3.md").is_file(), "retire leaves the file untouched"
    withdrawn = payload("DEC-3")
    assert withdrawn["node"]["state"] == "retired", withdrawn["node"]
    assert citers(withdrawn) == [], "a retired entry still on disk declares its own id on its heading"
    summed = sorted({citer for address in ("DEC-1", "DEC-2", "DEC-3", "WIP-1", "RM-1")
                     for citer in citers(payload(address))})
    hand = [("DEC-1", "docs/dec/DEC-1.md", 3), ("DEC-2", "docs/dec/DEC-1.md", 1), ("WIP-1", "docs/wip.md", 5)]
    assert summed == hand, f"the briefs' citers, summed over every node: {summed}, the hand list: {hand}"
    assert world.tessr(repo, "check").code == 0


PADDED_REGISTRIES = """\
schema = 15

[project]
name = "padded"

[registries.adr]
prefix = "PROP"
title = "Proposals"
counter_start = 1
cite_policy = "strict"

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
file_name = "{n:03}-{title}.md"
"""
"""AC-78.a's padded titles. `PROP` stands for the contract's `ADR`, since this file is in this repository's citation
scope, which declares `ADR`."""
LABELLED = ('\n[registries.adr.document]\nkind = "markdown"\n\n[[registries.adr.document.labels]]\non = "heading"\n'
            'shape = "code"\nsyntax = "{id}.{label} — "\n')
PADDED = {
    "docs/adr/029-x.md": "# PROP-029 — X\n\nThe twenty-ninth.\n",
    "docs/adr/030-y.md": "# PROP-030 — Y\n\nIt follows PROP-029.\n",
}


def findings(world, repo: Path) -> list[tuple[str, str, str, str]]:
    payload = world.tessr(repo, "check", "--json").json()
    return [(error["code"], error["location"], error["found"], error["next"]) for error in payload.get("errors", [])]


def test_ac78a_a_padded_own_id_in_the_root_title_is_a_declaration(world):
    repo = local_repo_with(world, PADDED, registries=PADDED_REGISTRIES, adopt=("docs/adr",))
    own = brief(world, repo, "PROP-29", "--json").json()
    citers = [(item["path"], item["line"]) for group in own["cited_by"] for item in group["citers"]]
    assert all(path != "docs/adr/029-x.md" for path, _ in citers), f"PROP-29 is its own Citer by its title: {citers}"
    assert findings(world, repo) == [
        ("E-CITE-PADDED", "docs/adr/030-y.md:3:12", "PROP-029", "tessr fix")], \
        "the title's padded own id is declared; the padded id in PROP-30's body stays E-CITE-PADDED"
    plan = world.tessr(repo, "fix", "--plan")
    assert "029-x.md" not in plan.out and "fix: 1 planned, 0 not planned" in plan.out, \
        f"tessr fix --plan rewrites PROP-30's body alone, never PROP-29's title: {plan.out}"
    write_lf(repo / "docs/adr/029-x.md", "# PROP-029 — after PROP-007\n\nThe twenty-ninth.\n")
    assert [finding[:3] for finding in findings(world, repo) if finding[1].startswith("docs/adr/029-x.md")] == [
        ("E-CITE-PADDED", "docs/adr/029-x.md:1:20", "PROP-007")], \
        "a padded token in a title that names another number stays a finding, alone"


WIDTH_MESSAGE = ("{token} reads as {id} but for a padding of {digits} digits, where registry adr {pads}, so it may cite "
                 "another numbering of PROP")
WIDTH_NEXT = ("if it means {id}, write {id}; if it cites another numbering, list its file in citations.exclude, or write "
              "it in a code span")
"""AC-78.a's `E-CITE-WIDTH`, its message and its `next:` exactly as the contract gives them, `PROP` for `ADR`."""


def width_finding(location: str, token: str, width: str) -> tuple[str, str, str, str, str]:
    unpadded = "PROP-" + str(int(token.split("-")[1]))
    pads = "pads no number" if width == "none" else f"pads the numbers of its file names to {width} digits, never those of its ids"
    return ("E-CITE-WIDTH", location, token, WIDTH_MESSAGE.format(token=token, id=unpadded, digits=len(token) - 5,
                                                                 pads=pads), WIDTH_NEXT.format(id=unpadded))


def width_findings(world, repo: Path) -> list[tuple[str, str, str, str, str]]:
    payload = world.tessr(repo, "check", "--json").json()
    return [(error["code"], error["location"], error["found"], error["message"], error["next"])
            for error in payload.get("errors", [])]


def test_ac78a_a_token_padded_to_another_width_is_e_cite_width_and_never_rewritten(world):
    """AC-78.a: in `PROP-30`'s body, `PROP-029` is padded to the template's 3 digits, `E-CITE-PADDED` with `next: tessr
    fix`; `PROP-0015` (4 digits) and `PROP-05` (2) are `E-CITE-WIDTH`, its message and `next:` as the contract gives
    them, and `tessr fix --plan` rewrites neither; the text output prints the message, then `expected an address
    without leading zeros, found <token>.`"""
    body = {**PADDED, "docs/adr/030-y.md": "# PROP-030 — Y\n\nIt follows PROP-029, PROP-0015 and PROP-05.\n"}
    repo = local_repo_with(world, body, registries=PADDED_REGISTRIES, adopt=("docs/adr",))
    found = width_findings(world, repo)
    assert [finding[:3] for finding in found] == [("E-CITE-PADDED", "docs/adr/030-y.md:3:12", "PROP-029"),
                                                  ("E-CITE-WIDTH", "docs/adr/030-y.md:3:22", "PROP-0015"),
                                                  ("E-CITE-WIDTH", "docs/adr/030-y.md:3:36", "PROP-05")], found
    assert found[0][4] == "tessr fix", found[0]
    assert found[1:] == [width_finding("docs/adr/030-y.md:3:22", "PROP-0015", "3"),
                         width_finding("docs/adr/030-y.md:3:36", "PROP-05", "3")], found
    text = world.tessr(repo, "check")
    assert ("tessr: error[E-CITE-WIDTH]: docs/adr/030-y.md:3:22: PROP-0015 reads as PROP-15 but for a padding of 4 "
            "digits, where registry adr pads the numbers of its file names to 3 digits, never those of its ids, so it may cite "
            "another numbering of PROP; expected an address without "
            "leading zeros, found PROP-0015.") in text.err.splitlines(), text.err
    assert ("  next: if it means PROP-15, write PROP-15; if it cites another numbering, list its file in "
            "citations.exclude, or write it in a code span") in text.err.splitlines(), text.err
    plan = world.tessr(repo, "fix", "--plan", "--json").json()
    rewrites = {error["found"]: [item["new"] for item in error["rewrites"]] for error in offered(world, repo)}
    assert rewrites == {"PROP-029": ["PROP-29"], "PROP-0015": [], "PROP-05": []}, rewrites
    changed = [line for line in plan["fix_plan"]["diff"].splitlines() if line[:1] in "+-" and line[:3] not in ("+++", "---")]
    assert changed == ["-It follows PROP-029, PROP-0015 and PROP-05.", "+It follows PROP-29, PROP-0015 and PROP-05."], \
        plan["fix_plan"]["diff"]
    assert (plan["fix_plan"]["planned"], plan["fix_plan"]["not_planned"]) == (1, 2), plan["fix_plan"]
    assert world.tessr(repo, "fix").code == 1
    assert (repo / "docs/adr/030-y.md").read_text("utf-8") == \
        "# PROP-030 — Y\n\nIt follows PROP-29, PROP-0015 and PROP-05.\n", "fix rewrote a padding of another width"


WHOLE_NEXT = ("if it means {id}, write {id}; if it cites another numbering, write " + IGNORE
              + " <reason> on its line, or list its file in citations.exclude")
"""AC-78.a's `E-CITE-WIDTH` `next:` in a text read whole, where no markup exempts a token: a directive on its line, or
the exclusion of its file (ADR-7.2)."""


@pytest.mark.parametrize(("path", "text", "location", "whole"), [
    ("docs/old.yaml", "see: PROP-0015\n", "docs/old.yaml:1:6", True),
    ("docs/front.md", "---\nsee: PROP-0015\n---\n# Front\n\nText.\n", "docs/front.md:2:6", True),
    ("tools/probe.py", "# PROP-0015\n", "tools/probe.py:1:3", True),
    ("docs/notes.txt", "PROP-0015\n", "docs/notes.txt:1:1", True),
    ("docs/body.md", "# Body\n\nSee PROP-0015.\n", "docs/body.md:3:5", False),
], ids=["yaml", "front-matter", "source", "plain-text", "markdown-body"])
def test_ac78a_the_next_of_e_cite_width_depends_on_the_file_kind(world, path, text, location, whole):
    """AC-78.a, ADR-7.2: in a markdown file's body the `next:` offers the code span; in a text read whole (YAML, front
    matter, source, plain text) it offers a directive on its line, or the exclusion of its file."""
    repo = local_repo_with(world, {**PADDED, path: text}, registries=PADDED_REGISTRIES, adopt=("docs/adr",))
    found = [finding for finding in width_findings(world, repo) if finding[0] == "E-CITE-WIDTH"]
    expected = (WHOLE_NEXT if whole else WIDTH_NEXT).format(id="PROP-15")
    assert [(finding[1], finding[4]) for finding in found] == [(location, expected)], found


UNPADDED_REGISTRIES = PADDED_REGISTRIES.replace('file_name = "{n:03}-{title}.md"\n', 'file_name = "{PREFIX}-{n}.md"\n')
assert UNPADDED_REGISTRIES != PADDED_REGISTRIES


def test_ac78a_in_an_unpadded_registry_every_padded_token_is_e_cite_width(world):
    """AC-78.a, RUL-163.1: where the template is `{PREFIX}-{n}.md`, `PROP-007` is `E-CITE-WIDTH`, its message ending
    `where registry adr pads no number, …`, and `tessr fix` leaves it."""
    files = {"docs/adr/PROP-7.md": "# PROP-7 — Seven\n\nBody.\n", "docs/notes.md": "# Notes\n\nSee PROP-007.\n"}
    repo = local_repo_with(world, files, registries=UNPADDED_REGISTRIES, adopt=("docs/adr",))
    found = width_findings(world, repo)
    assert found == [width_finding("docs/notes.md:3:5", "PROP-007", "none")], found
    assert found[0][3].endswith("where registry adr pads no number, so it may cite another numbering of PROP"), found
    assert world.tessr(repo, "fix").code == 1
    assert (repo / "docs/notes.md").read_text("utf-8") == "# Notes\n\nSee PROP-007.\n"


RECORDED = '[citations]\nhistory = ["docs/journal.md"]\n\n'


@pytest.mark.parametrize("registries", [PADDED_REGISTRIES, UNPADDED_REGISTRIES], ids=["pads-to-3", "pads-to-none"])
def test_ac78a_a_padding_of_another_width_in_a_record_is_no_finding(world, registries):
    """AC-78.a: in a file `citations.history` lists, neither `PROP-0015` nor `PROP-05` (nor `PROP-007`) is a finding."""
    configured = registries.replace("[registries.adr]\n", RECORDED + "[registries.adr]\n", 1)
    files = {"docs/journal.md": "# Journal\n\nWe wrote PROP-0015, PROP-05 and PROP-007.\n"}
    repo = local_repo_with(world, files, registries=configured)
    payload = world.tessr(repo, "check", "--json")
    assert (payload.code, payload.json()["errors"]) == (0, []), payload.out


def test_ac78a_a_title_padded_to_another_width_declares_its_own_id(world):
    """AC-78.a: the title `# PROP-0029 — X` of `PROP-29` declares, as `# PROP-029 — X` does: no finding at its line 1,
    no Citer of itself, and `tessr fix --plan` rewrites nothing of it."""
    repo = local_repo_with(world, {"docs/adr/029-x.md": "# PROP-0029 — X\n\nThe twenty-ninth.\n"},
                           registries=PADDED_REGISTRIES, adopt=("docs/adr",))
    own = brief(world, repo, "PROP-29", "--json").json()
    assert [item for group in own["cited_by"] for item in group["citers"]] == [], own["cited_by"]
    assert width_findings(world, repo) == [], "the title's own id, padded to 4 digits, declares"
    plan = world.tessr(repo, "fix", "--plan", "--json").json()
    assert plan["fix_plan"]["diff"] == "", plan["fix_plan"]


ROWS_LABELLED = """
[registries.wip]
prefix = "WIP"
title = "Work in progress"
counter_start = 1

[registries.wip.storage]
kind = "file"
path = "docs/wip.md"

[registries.wip.rows]
on = "heading"
level = 2

[registries.wip.document]
kind = "markdown"

[[registries.wip.document.labels]]
on = "heading"
shape = "code"
syntax = "{id}.{label} — "
"""
ITEM_LABELLED = ('\n[[registries.adr.document.labels]]\non = "item"\nshape = "code"\nsyntax = "{label} ({id}) "\n')


def test_ac78a_a_declared_label_is_a_declaration(world):
    files = {"docs/adr/006-a.md": "# PROP-6 — A\n\n## PROP-6.D1 — Keep\n\n- Q1 (PROP-6) Why keep it.\n\n"
                                  "## PROP-6.D2 — Order, as PROP-6.D1 says\n",
             "docs/wip.md": "# Work\n\n## WIP-1 — First\n\n### WIP-1.D1 — Keep\n\nKept.\n",
             "NOTES.md": "Read PROP-6.D1, PROP-6.Q1 and WIP-1.D1.\n"}
    repo = local_repo_with(world, files, registries=PADDED_REGISTRIES + LABELLED + ITEM_LABELLED + ROWS_LABELLED,
                           adopt=("docs/adr", "docs/wip.md"))

    def citers(address: str) -> list[tuple[str, str, int]]:
        found = brief(world, repo, address, "--json").json()
        return [(group["address"], item["path"], item["line"]) for group in found["cited_by"]
                for item in group["citers"]]

    assert citers("PROP-6.D1") == [("PROP-6.D1", "NOTES.md", 1), ("PROP-6.D1", "docs/adr/006-a.md", 7)], \
        "the heading declares PROP-6.D1 and cites nothing; past its label's span, PROP-6.D1 is a Citation"
    assert citers("PROP-6.Q1") == [("PROP-6.Q1", "NOTES.md", 1)]
    assert [citer for citer in citers("PROP-6") if citer[0] == "PROP-6"] == [], \
        "the item's label reads PROP-6 as its identity field: a declaration, no Citation"
    assert citers("WIP-1.D1") == [("WIP-1.D1", "NOTES.md", 1)], "a heading row's label declares its node too"
    entry = brief(world, repo, "PROP-6", "--json").json()
    assert [cited["address"] for cited in entry["cites"]] == ["PROP-6.D1"], \
        f"PROP-6 cites nothing through its own labels, and PROP-6.D1 past a label's span: {entry['cites']}"
    assert findings(world, repo) == []


# -- AC-78.b (ruled 2026-11-05: a table row printed once) -----------------------------------------------------

def text_section(output: str) -> str:
    """The lines a brief prints under `== text ==`, each with the LF that ends it."""
    start = output.index("\n== text ==\n") + len("\n== text ==\n")
    return output[start:output.index("\n== cites (", start)]


def expected_row_block(data: bytes, row: str) -> tuple[str, str, str]:
    """A row's own table's header and delimiter rows, and its line, as the brief prints them: each the file's line
    with its line ending, an LF added after a line that has none, a byte that is not UTF-8 read as U+FFFD."""
    line, header = ROW_TABLE_ROWS[row]
    printed = [file_lines(data, at, at) for at in (header, header + 1, line)]
    printed = [piece if piece.endswith(b"\n") else piece + b"\n" for piece in printed]
    return tuple(piece.decode("utf-8", "replace") for piece in printed)


@pytest.mark.parametrize("ending", [b"\n", b"\r\n"], ids=["lf", "crlf"])
def test_ac78b_a_table_row_printed_once(world, ending):
    """AC-78.b: the brief of a row of each row table prints, under `== text ==`, its own table's header row and
    delimiter row, then its line, byte for byte as the file holds them, and nothing else; `--json` and `--short`
    carry `node.text` (the row's line alone) and `node.table_header`, and no `node.fields`; every other node's
    `node.table_header` is null."""
    repo = row_table_repo(world, ending)
    data = (repo / "docs/lexicon.md").read_bytes()
    for number, (row, (line, header)) in enumerate(ROW_TABLE_ROWS.items(), start=1):
        address = f"LEX-{number}"
        long = brief(world, repo, address)
        assert long.code == 0, f"brief {row}: {long.err}"
        block = expected_row_block(data, row)
        section = text_section(long.out)
        assert section == "".join(block), \
            f"brief {row} prints under == text ==\n{section!r}\nexpected its own table's header and delimiter rows, " \
            f"then its line, as the file holds them:\n{''.join(block)!r}"
        assert section.count("\n") == 3, f"brief {row} prints {section.count(chr(10))} lines, not three: {section!r}"
        if row == "Broken":
            assert "\ufffd" in block[2] and "\ufffd" in section, f"the byte that is not UTF-8 is U+FFFD: {section!r}"
        if row == "Tail":
            assert not data.endswith(b"\n") and section.endswith("active |\n"), \
                f"the last line, which has no line ending, is printed followed by one LF: {section!r}"
        node = brief(world, repo, address, "--json").json()["node"]
        assert "fields" not in node, f"brief {row} --json still carries node.fields: {sorted(node)}"
        assert node["lines"] == [line, line], f"the node is the row's line alone: {node['lines']}"
        assert node["text"] == file_lines(data, line, line).decode("utf-8", "replace"), \
            f"node.text of {row} is not the file's bytes over the row's range: {node['text']!r}"
        assert node["table_header"] == {"lines": [header, header + 1],
                                        "text": file_lines(data, header, header + 1).decode("utf-8", "replace")}, \
            f"node.table_header of {row}: {node['table_header']!r}"
        short = brief(world, repo, "--short", address)
        assert short.code == 0 and text_section(short.out) == section, \
            f"brief --short {row} prints another text block:\n{text_section(short.out)!r}"
        short_node = brief(world, repo, "--short", address, "--json").json()["node"]
        assert (short_node["text"], short_node["table_header"]) == (node["text"], node["table_header"]) \
            and "fields" not in short_node, short_node
    for address in ("DEC-1", "DEC-1.context", "WIP-1"):
        other = brief(world, repo, address, "--json")
        assert other.code == 0, f"brief {address}: {other.out}"
        node = other.json()["node"]
        assert node["table_header"] is None and "fields" not in node, f"brief {address}: {node}"
    engine = "LEX-1"
    assert world.tessr(repo, "retire", "--now", engine, "--force", "--reason", "withdrawn").code == 0
    retired = brief(world, repo, engine, "--json").json()["node"]
    assert retired["state"] == "retired" and retired["table_header"] is None and "fields" not in retired, retired


# -- AC-82.a (ruled after item 3: a retired node's brief) -----------------------------------------------------

def test_ac82a_retired_node(world):
    """A retired file still at its recorded path: its brief prints the file's text under `== text (retired) ==`, its
    cites, and every citer, golden-pinned, `node.text_from` null (ADR-10.2)."""
    repo = brief_repo(world)
    assert world.tessr(repo, "retire", "--now", "DEC-1", "--force", "--reason", "superseded").code == 0
    result = brief(world, repo, "DEC-1")
    assert result.code == 0, result.err
    golden("retired.txt", stamped(world, repo, result.out))
    node = brief(world, repo, "DEC-1", "--json").json()["node"]
    assert (node["state"], node["text"], node["text_from"]) == ("retired", text("docs/dec/DEC-1.md"), None), node


def test_ac82a_a_retired_file_deleted_later_prints_the_last_commit_that_held_it(world):
    """With the retired file deleted in a later commit, the brief prints the text of the last commit that held it under
    `== last text, commit <sha12> (retired) ==`, no cites, and `node.text_from` that commit (ADR-10.2)."""
    repo = brief_repo(world)
    write_lf(repo / "docs/dec/DEC-1.md", text("docs/dec/DEC-1.md") + "\nIt cites DEC-2.\n")
    held = world.commit_all(repo, "DEC-1 cites DEC-2")
    assert world.tessr(repo, "retire", "--now", "DEC-1", "--force", "--reason", "superseded").code == 0
    in_tree = brief(world, repo, "DEC-1", "--json").json()
    assert [cited["address"] for cited in in_tree["cites"]] == ["DEC-2"], \
        f"a retired file in the tree lists its cites: {in_tree['cites']}"
    world.git(repo, "rm", "-q", "docs/dec/DEC-1.md")
    world.commit_all(repo, "DEC-1 deleted")
    result = brief(world, repo, "DEC-1")
    assert result.code == 0, result.err
    lines = result.out.split("\n")
    head = lines.index(f"== last text, commit {held[:12]} (retired) ==")
    assert lines[head + 1:head + 5] == ["# DEC-1 — One engine per clone", "", "Every side effect runs in one process.",
                                        ""], result.out
    assert "== cites (0) ==" in lines and lines[2] == "node: DEC-1 · dec (Decisions) · no file in this tree · retired", \
        result.out
    payload = brief(world, repo, "DEC-1", "--json").json()
    assert (payload["node"]["text_from"], payload["node"]["text"], payload["cites"]) == (
        held, text("docs/dec/DEC-1.md") + "\nIt cites DEC-2.\n", []), payload["node"]
    shallow = world.root / "shallow"
    world.git(world.root, "clone", "-q", "--depth", "1", f"file://{repo}", str(shallow))
    world.git(shallow, "fetch", "-q", "origin", "+refs/tessera/*:refs/tessera/*")
    assert world.git(shallow, "rev-parse", "--is-shallow-repository") == "true"
    cut = brief(world, shallow, "DEC-1")
    assert cut.code == 0, cut.err
    assert "last text: needs history this shallow clone lacks (git fetch --unshallow)" in cut.out.split("\n"), cut.out
    assert "== last text" not in cut.out and "Every side effect" not in cut.out, \
        f"never another commit's text past the boundary: {cut.out}"
    cut_node = brief(world, shallow, "DEC-1", "--json").json()["node"]
    assert (cut_node["text"], cut_node["text_from"]) == (None, None), cut_node


def test_ac82a_a_retired_global_entry_answers_by_its_address_and_its_name(world):
    """Every global entry retired: `brief` of its Address and of its name answers the entry, marked retired, with no
    row text (ADR-10.2), and lists its citers."""
    repo = brief_repo(world)
    for address in ("LEX-1", "LEX-2", "LEX-3"):
        assert world.tessr(repo, "retire", "--now", address, "--force", "--reason", "withdrawn").code == 0
    by_name = brief(world, repo, "Ledger", "--json")
    by_address = brief(world, repo, "LEX-3", "--json")
    assert by_name.code == 0 and by_address.code == 0, (by_name.out, by_address.out)
    assert by_name.json()["resolved"] == {"argument": "Ledger", "by": "name", "address": "LEX-3", "row": None,
                                          "name": "Ledger", "name_state": {"state": "retired", "successor": None,
                                                                         "restored_from": None}}, \
        f"a retired name carries its own state (ADR-34.2.8): {by_name.json()['resolved']}"
    assert by_name.json()["node"] == by_address.json()["node"], (by_name.json()["node"], by_address.json()["node"])
    assert by_name.json()["node"]["state"] == "retired", by_name.json()["node"]


def test_ac82a_a_retired_row_whose_key_was_taken_with_no_own_row_in_history_prints_no_text(world):
    """In a text-keyed file registry, `Cache` minted on a branch that is dropped, its entry retired, then `Cache` granted
    on main under the same key: the retired entry's own row was never in main's history, so its brief prints no text
    section, `node.text` `""`, and never the row that took its key (ADR-10.2). A retired Entry keeps its place, so no
    mint grants that second row (ADR-2.2): it stands in a Ledger of a build before that rule, written here."""
    repo = row_table_repo(world, b"\n")
    world.git(repo, "checkout", "-q", "-b", "dropped")
    first = world.tessr(repo, "mint", "lexicon", "Cache", "--json")
    assert first.code == 0, first.out
    world.commit_all(repo, "Cache on a dropped branch")
    world.git(repo, "checkout", "-q", "main")
    world.git(repo, "branch", "-q", "-D", "dropped")
    retired = first.json()["id"]
    assert world.tessr(repo, "retire", "--now", retired, "--reason", "the branch was dropped").code == 0
    refused = world.tessr(repo, "mint", "lexicon", "Cache", "--json")
    assert (refused.code, refused.error()["code"]) == (1, "E-MINT-EXISTS"), refused.out
    again = world.tessr(repo, "mint", "lexicon", "Cache reads", "--json")
    assert again.code == 0, again.out
    terms = repo / "docs/lexicon.md"
    assert terms.read_bytes().count(b"| Cache reads |") == 1
    terms.write_bytes(terms.read_bytes().replace(b"| Cache reads |", b"| Cache |"))
    ref = "refs/tessera/alloc/lexicon"
    entries = world.ledger_file(repo, ref, "entries")
    assert entries.count("\t#cache-reads\t") == 1, entries
    write_lf(world.root / "entries", entries.replace("\t#cache-reads\t", "\t#cache\t"))
    blob = world.git(repo, "hash-object", "-w", str(world.root / "entries"))
    listed = [f"100644 blob {blob}\tentries" if line.endswith("\tentries") else line
              for line in world.git(repo, "ls-tree", ref).splitlines()]
    tree = run_bounded(["git", "mktree"], cwd=repo, env=world.env, input=("\n".join(listed) + "\n").encode("utf-8"),
                       capture_output=True, check=True).stdout.decode("utf-8").strip()
    world.git(repo, "update-ref", ref, world.git(repo, "commit-tree", tree, "-p", ref, "-m", "an older grant"))
    world.commit_all(repo, "Cache on main")
    result = brief(world, repo, retired)
    assert result.code == 0, result.err
    assert "== text" not in result.out and "== last text" not in result.out and "| Cache |" not in result.out, \
        f"no state of main's history held {retired}'s own row, and the row there is {again.json()['id']}'s: {result.out}"
    node = brief(world, repo, retired, "--json").json()["node"]
    assert (node["state"], node["path"], node["text"], node["text_from"]) == ("retired", None, "", None), node


def test_ac82a_a_retired_file_whose_path_another_file_took_prints_its_own_last_text(world):
    """DEC-1 retired, its file deleted, DEC-2 minted and its file moved onto that path (DEC-2 unbound): the
    path is no longer DEC-1's, so `brief DEC-1` prints DEC-1's own last text, from the first parent of the commit
    that deleted it, with no cites, and never DEC-2's moved text (ADR-10.2)."""
    own = "# Notes\n\nThe first notes, after DEC-9.\n"
    repo = local_repo_with(world, {"docs/dec/notes.md": own}, FORMS_REGISTRIES, adopt=("docs/dec/notes.md",))
    assert world.tessr(repo, "retire", "--now", "DEC-1", "--force", "--reason", "withdrawn").code == 0
    held = world.git(repo, "rev-parse", "HEAD")
    world.git(repo, "rm", "-q", "docs/dec/notes.md")
    world.commit_all(repo, "the retired file deleted")
    assert world.tessr(repo, "mint", "dec", "Later", "--json").code == 0
    world.commit_all(repo, "DEC-2")
    world.git(repo, "mv", "docs/dec/DEC-2.md", "docs/dec/notes.md")
    world.commit_all(repo, "DEC-2 moved onto the retired file's path")
    result = brief(world, repo, "DEC-1")
    assert result.code == 0, result.err
    lines = result.out.split("\n")
    head = lines.index(f"== last text, commit {held[:12]} (retired) ==")
    assert lines[2] == "node: DEC-1 · dec (Architecture decision records) · no file in this tree · retired" and \
        lines[head + 1:head + 4] == ["# Notes", "", "The first notes, after DEC-9."], result.out
    assert "Later" not in result.out and "== cites (0) ==" in lines, \
        f"never DEC-2's moved text, and no cites from a text no tree holds: {result.out}"
    node = brief(world, repo, "DEC-1", "--json").json()["node"]
    assert (node["path"], node["text"], node["text_from"]) == (None, own, held), node


def test_ac82a_a_retired_file_deleted_then_restored_reads_from_history(world):
    """A retired file deleted, then restored with identical bytes: a deletion ended its tie to the path, so the brief
    prints the text of the first parent of the deleting commit as last text, with no cites (ADR-10.2)."""
    repo = brief_repo(world)
    write_lf(repo / "docs/dec/DEC-1.md", text("docs/dec/DEC-1.md") + "\nIt cites DEC-2.\n")
    held = world.commit_all(repo, "DEC-1 cites DEC-2")
    assert world.tessr(repo, "retire", "--now", "DEC-1", "--force", "--reason", "superseded").code == 0
    world.git(repo, "rm", "-q", "docs/dec/DEC-1.md")
    world.commit_all(repo, "DEC-1 deleted")
    write_lf(repo / "docs/dec/DEC-1.md", text("docs/dec/DEC-1.md") + "\nIt cites DEC-2.\n")
    world.commit_all(repo, "DEC-1 restored, byte for byte")
    result = brief(world, repo, "DEC-1")
    assert result.code == 0, result.err
    lines = result.out.split("\n")
    assert f"== last text, commit {held[:12]} (retired) ==" in lines and "== text (retired) ==" not in lines, \
        result.out
    payload = brief(world, repo, "DEC-1", "--json").json()
    assert (payload["node"]["text_from"], payload["node"]["path"], payload["cites"]) == (held, None, []), \
        payload["node"]


# -- AC-199: the short brief's coverage as counts --------------------------------------------------------------

def by_registry(items: list[dict]) -> dict:
    """A neighbour list as ADR-10.2 counts it: its total and one count per Registry key in key order by bytes, then
    the count of `null`."""
    keys = sorted({item["registry"] for item in items if item["registry"] is not None}, key=lambda key: key.encode())
    nulls = sum(1 for item in items if item["registry"] is None)
    return {"total": len(items),
            "counts": [{"registry": key, "count": sum(1 for item in items if item["registry"] == key)} for key in keys]
            + ([{"registry": None, "count": nulls}] if nulls else [])}


def split_citers(payload: dict) -> tuple[list[dict], list[dict]]:
    """The long JSON's citers within and outside the node's cite-from policy, each flattened in the brief's order."""
    flat = [item for group in payload["cited_by"] for item in group["citers"]]
    return [item for item in flat if not item["outside_policy"]], [item for item in flat if item["outside_policy"]]


def long_as_short(payload: dict, outline: list | None = None, cites: list | None = None) -> dict:
    """The long brief's JSON with its coverage lists and its neighbour lists replaced by their counts and `list`
    holding the command of each count that is not zero, in block order (AC-199, ADR-10.2), written here independently
    of the engine; with `outline`, the node's `text` replaced by it and `list` ending with the long brief once; with
    `cites`, a row's (AC-547), `cites` that list in place of its counts, and no command listing it."""
    coverage = dict(payload["coverage"])
    variants, equal = coverage["case_variants"], coverage["equal_titles"]
    coverage["case_variants"] = None if variants is None else len(variants)
    coverage["equal_titles"] = len(equal)
    address = payload["node"]["address"]
    within, outside = split_citers(payload)
    blocks = (("cites", "cites", payload["cites"]), ("cited_by", "cited-by", within),
              ("outside_policy", "outside-policy", outside))
    commands = [f"tessr brief {address} --list {word}" for field, word, items in blocks
                if items and not (cites is not None and field == "cites")]
    if outline is not None or coverage["case_variants"] or coverage["equal_titles"]:
        commands.append(f"tessr brief {address}")
    node = payload["node"] if outline is None else {**{key: value for key, value in payload["node"].items()
                                                       if key != "text"}, "outline": outline}
    counted = {field: by_registry(items) for field, _, items in blocks}
    return {**payload, **counted, **({"cites": cites} if cites is not None else {}), "coverage": coverage,
            "list": commands, "node": node}


def neighbour_blocks(lines: list[str]) -> tuple[list[str], list[str]]:
    """A brief's text split at its neighbour blocks: the lines outside them, and those from `== cites` up to the line
    before `== coverage ==`."""
    start, end = lines.index(next(line for line in lines if line.startswith("== cites ("))), lines.index("== coverage ==")
    return lines[:start] + lines[end:], lines[start:end]


def test_ac199_the_short_briefs_coverage_as_counts(world):
    repo = brief_repo(world, extended=True)
    long, short = brief(world, repo, "Ledger"), brief(world, repo, "--short", "Ledger")
    assert long.code == 0 and short.code == 0, (long.err, short.err)
    golden("short.txt", stamped(world, repo, short.out))
    before_neighbours = long.out.index("== cites (")
    assert short.out[:before_neighbours] == long.out[:before_neighbours], \
        "the short brief differs from the long one before its neighbour blocks"
    cut = short.out.index("== coverage ==\n")
    assert long.out[long.out.index("== coverage ==\n"):].rstrip("\n").split("\n")[1:2] == \
        short.out[cut:].split("\n")[1:2], "the coverage's first line differs"
    coverage = short.out[cut:].rstrip("\n").split("\n")
    assert coverage[-1] == "list: tessr brief Ledger", coverage
    assert not any(":" in line.split(")", 1)[-1] for line in coverage
                   if line.startswith(("case variants", "equal titles"))), f"a location is listed: {coverage}"
    payload = brief(world, repo, "Ledger", "--json").json()
    short_json = brief(world, repo, "Ledger", "--short", "--json").json()
    cites = [listed_cite(world, repo, "DEC-2.d4", "D4", "dec", "docs/dec/DEC-2.md"),
             listed_cite(world, repo, "DEC-1", "One engine per clone", "dec", "docs/dec/DEC-1.md")]
    assert short.out.split("\n")[short.out.split("\n").index("== cites (2) ==") + 1:][:2] == [line for line, _ in cites], \
        f"the Ledger's row lists its two cites with the ranges tessr resolve gives:\n{short.out}"
    assert short_json == long_as_short(payload, cites=[item for _, item in cites]), \
        f"brief --short --json is not the long JSON with counts:\n{short_json['coverage']}\n{payload['coverage']}"
    many = 60 - len(payload["coverage"]["case_variants"])
    write_lf(repo / "docs/many.md", "".join(f"ledger variant {n}.\n" for n in range(many)))
    world.commit_all(repo, "sixty case variants")
    sixty = brief(world, repo, "--short", "Ledger").out
    counted = sixty[sixty.index("== coverage ==\n"):]
    before = short.out[cut:]
    held = len(payload["coverage"]["case_variants"])
    assert counted == before.replace(f"case variants ({held})", "case variants (60)"), \
        f"with 60 case variants the coverage is not the same lines with the count changed:\n{counted}\n---\n{before}"


def test_ac199_no_location_no_list_line(world):
    """AC-199: a brief whose coverage lists no location and that cites and is cited by nothing prints no `list:` line,
    and its short brief's bytes equal the long brief's."""
    repo = brief_repo(world)
    compared = []
    for argument in ("Allocator", "DEC-1", "NOTE-1.2"):
        long_json = brief(world, repo, argument, "--json").json()
        coverage = long_json["coverage"]
        if coverage["case_variants"] or coverage["equal_titles"] or long_json["cites"] or long_json["cited_by"]:
            continue
        long, short = brief(world, repo, argument), brief(world, repo, argument, "--short")
        assert long.code == 0 and short.code == 0, (long.err, short.err)
        assert short.out == long.out, f"brief --short {argument} lists no location yet differs from the long brief:" \
                                      f"\n{short.out}\n---\n{long.out}"
        assert "list: " not in short.out, short.out
        short_json = brief(world, repo, argument, "--short", "--json").json()
        row = long_json["node"]["registry"] == "global"
        assert short_json == long_as_short(long_json, cites=[] if row else None) and short_json["list"] == [], \
            short_json
        compared.append(argument)
    assert compared == ["Allocator"], f"briefs without a listed location or a neighbour: {compared}"


# -- AC-199: the short brief counts its neighbours per Registry, and its list: lines page them (ADR-10.2) ----------

NEIGHBOURS_REGISTRIES = """\
schema = 15

[project]
name = "neighbours"

[registries.adr]
prefix = "PROP"
title = "Proposals"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[registries.design-notes]
prefix = "DN"
title = "Design notes"
counter_start = 1

[registries.design-notes.storage]
kind = "directory"
path = "docs/dn"
"""
"""AC-199's fixture registries; `PROP` stands for the contract's `ADR`, since this file is in this repository's citation
scope, which declares `ADR`."""


def neighbours_repo(world) -> Path:
    """AC-199's fixture: `PROP-6` cites 37 nodes (30 of `adr`, 7 of `design-notes`) and is cited by 1 226 lines: 800 in
    `adr` entries (100 in each of `PROP-1` to `PROP-5` and `PROP-7` to `PROP-9`), 300 in `design-notes` entries (100 in
    each of `DN-1` to `DN-3`) and 126 in `notes/plain.md`, a file of no Registry; no case variant, no equal title."""
    cited = [f"PROP-{n}" for n in range(1, 32) if n != 6] + [f"DN-{n}" for n in range(1, 8)]
    files = {"docs/adr/PROP-6.md": "# PROP-6 — The cited one\n\n" + "".join(f"After {address}.\n" for address in cited)}
    for n in [*range(1, 6), *range(7, 32)]:
        lines = "".join(f"Line {k} follows PROP-6.\n" for k in range(100)) if n <= 9 else "Body.\n"
        files[f"docs/adr/PROP-{n}.md"] = f"# PROP-{n} — Proposal number {n}\n\n{lines}"
    for n in range(1, 8):
        lines = "".join(f"Line {k} follows PROP-6.\n" for k in range(100)) if n <= 3 else "Body.\n"
        files[f"docs/dn/DN-{n}.md"] = f"# DN-{n} — Design note number {n}\n\n{lines}"
    files["notes/plain.md"] = "".join(f"Line {k} follows PROP-6.\n" for k in range(126))
    return local_repo_with(world, files, registries=NEIGHBOURS_REGISTRIES, adopt=("docs/adr", "docs/dn"))


COUNTED_BLOCKS = ["== cites (37) ==", "  adr: 30", "  design-notes: 7", "",
                  "== cited by (1226) ==", "  adr: 800", "  design-notes: 300", "  not in a numbered document: 126", ""]
"""AC-199's two neighbour blocks of `tessr brief --short PROP-6`, each after the blank line that separates a brief's
blocks."""


def run_printed(world, repo: Path, line: str, prefix: str):
    """Run a `list:` or `next:` line as printed: `tessr <args>` split on spaces, the line holding no quoted word."""
    assert line.startswith(prefix + "tessr "), line
    return world.tessr(repo, *line[len(prefix) + len("tessr "):].split(" "))


def test_ac199_the_short_brief_counts_its_neighbours_per_registry(world):
    repo = neighbours_repo(world)
    long, short = brief(world, repo, "PROP-6"), brief(world, repo, "--short", "PROP-6")
    assert long.code == 0 and short.code == 0, (long.err, short.err)
    long_rest, _ = neighbour_blocks(long.out.rstrip("\n").split("\n"))
    short_rest, blocks = neighbour_blocks(short.out.rstrip("\n").split("\n"))
    assert blocks == COUNTED_BLOCKS, "\n".join(blocks)
    assert short_rest[-3:] == ["list: tessr brief PROP-6 --list cites", "list: tessr brief PROP-6 --list cited-by",
                               "list: tessr brief PROP-6"], short_rest
    text_at = long_rest.index("== text ==")
    outline_at = short_rest.index("== outline (0 sections) ==")
    assert short_rest[:outline_at] == long_rest[:text_at] and \
        short_rest[outline_at + 1] == f"PROP-6 · The cited one · lines 1-39 · {len((repo / 'docs/adr/PROP-6.md').read_bytes())} bytes" \
        and short_rest[outline_at + 2:-3] == long_rest[long_rest.index("== coverage ==") - 1:], \
        "the short brief's other lines are the long brief's, its text outlined"
    payload = brief(world, repo, "PROP-6", "--json").json()
    assert all(item["registry"] in ("adr", "design-notes") for item in payload["cites"]), payload["cites"]
    citers = [item for group in payload["cited_by"] for item in group["citers"]]
    assert sum(1 for item in citers if item["registry"] is None) == 126 and all(
        item["registry"] is None if item["path"] == "notes/plain.md" else item["registry"] in ("adr", "design-notes")
        for item in citers), "every citer carries its Registry, null for a file of no Registry"
    short_json = brief(world, repo, "PROP-6", "--short", "--json").json()
    assert short_json["cited_by"] == {"total": 1226, "counts": [{"registry": "adr", "count": 800},
                                                                {"registry": "design-notes", "count": 300},
                                                                {"registry": None, "count": 126}]}, short_json["cited_by"]
    assert short_json["cites"] == {"total": 37, "counts": [{"registry": "adr", "count": 30},
                                                           {"registry": "design-notes", "count": 7}]}
    assert short_json["list"] == ["tessr brief PROP-6 --list cites", "tessr brief PROP-6 --list cited-by",
                                  "tessr brief PROP-6"]
    outline = [{"address": "PROP-6", "title": "The cited one", "depth": 0, "lines": [1, 39],
                "bytes": [0, len((repo / "docs/adr/PROP-6.md").read_bytes())]}]
    assert short_json == long_as_short(payload, outline), "the short JSON is the long JSON with its lists counted"


# -- AC-199: the short brief outlines its node's text (ADR-10.2, RUL-165.3) ------------------------------------------

def outline_text() -> str:
    """AC-199's outlined Entry, `PROP-6` standing for the contract's `ADR-6` (this file is in this repository's citation
    scope): 814 lines, 65 681 bytes, titled `# PROP-6 — Docs governance`, holding `## Context` on lines 3 to 20, bytes
    40 to 1 244, `## Decision` from line 22 and, under it, a list whose items the default form addresses and `### Index`
    from line 30, both to line 814, the end of the file: under A17 a section runs to its last non-blank line
    before the next heading of its level or a lower one, and three headings leave none after them. Each line's length
    is chosen to put the ranges where the contract states them."""
    lines: dict[int, str] = {1: "# PROP-6 — Docs governance", 2: "Status: ok", 3: "## Context", 21: "",
                             22: "## Decision", 23: "", 24: "- First rule of the decision.",
                             25: "- Second rule of the decision.", 26: "- Third rule of the decision.", 27: "",
                             28: "The rules above bind every record.", 29: "", 30: "### Index"}
    context = 1244 - 40 - len("## Context\n")
    for number in range(4, 21):
        width = context // 17 + (1 if number - 4 < context % 17 else 0)
        lines[number] = "c" * (width - 1)
    filler = [number for number in range(1, 815) if number not in lines]
    taken = sum(len(text.encode("utf-8")) + 1 for text in lines.values())
    spare = 65681 - taken
    for position, number in enumerate(filler):
        width = spare // len(filler) + (1 if position < spare % len(filler) else 0)
        lines[number] = "w" * (width - 1)
    text = "".join(lines[number] + "\n" for number in range(1, 815))
    assert len(text.encode("utf-8")) == 65681 and text.count("\n") == 814, "the fixture's own sizes"
    return text


def outline_repo(world) -> Path:
    files = {f"docs/adr/PROP-{n}.md": f"# PROP-{n} — Proposal number {n}\n\nBody.\n" for n in range(1, 6)}
    files["docs/adr/PROP-6.md"] = outline_text()
    return local_repo_with(world, files, registries=NEIGHBOURS_REGISTRIES, adopt=("docs/adr",))


def test_ac199_the_short_brief_outlines_its_text(world):
    """AC-199: `tessr brief --short PROP-6` prints `== outline (3 sections) ==` in place of `== text ==` and the text:
    the node, then each addressed heading in document order, indented two spaces per level, each with the line range
    and the byte count `tessr resolve` gives its Address; no list item; its last line `list: tessr brief PROP-6`,
    printed once, which run as printed prints the text whole; `--json` holds `outline` with four items and no
    `text`; the long brief still prints the text whole, byte-unchanged."""
    repo = outline_repo(world)
    data = (repo / "docs/adr/PROP-6.md").read_bytes()
    ranges = {}
    for address in ("PROP-6", "PROP-6.context", "PROP-6.decision", "PROP-6.decision.index"):
        resolved = world.tessr(repo, "resolve", address, "--json")
        assert resolved.code == 0, f"resolve {address}: {resolved.err}"
        answer = resolved.json()
        ranges[address] = (answer["lines"], answer["bytes"])
    assert ranges["PROP-6"] == ([1, 814], [0, 65681]), ranges["PROP-6"]
    assert ranges["PROP-6.context"] == ([3, 20], [40, 1244]), ranges["PROP-6.context"]
    assert ranges["PROP-6.decision"][0] == [22, 814] and ranges["PROP-6.decision.index"][0] == [30, 814], ranges
    items = world.tessr(repo, "resolve", "PROP-6.decision.1", "--json")
    assert items.code == 0 and items.json()["kind"] == "item", f"the fixture's list item is addressed: {items.err}"

    def size(address: str) -> int:
        start, end = ranges[address][1]
        return end - start

    long, short = brief(world, repo, "PROP-6"), brief(world, repo, "--short", "PROP-6")
    assert long.code == 0 and short.code == 0, (long.err, short.err)
    expected = ["== outline (3 sections) ==",
                "PROP-6 · Docs governance · lines 1-814 · 65681 bytes",
                "  PROP-6.context · Context · lines 3-20 · 1204 bytes",
                f"  PROP-6.decision · Decision · lines 22-814 · {size('PROP-6.decision')} bytes",
                f"    PROP-6.decision.index · Index · lines 30-814 · {size('PROP-6.decision.index')} bytes"]
    lines = short.out.rstrip("\n").split("\n")
    assert "== outline (3 sections) ==" in lines, f"brief --short PROP-6 prints no outline:\n{short.out[:2000]}"
    start = lines.index("== outline (3 sections) ==")
    assert lines[start:start + 6] == [*expected, ""], \
        "the outline, then the blank line before the neighbour blocks:\n" + "\n".join(lines[start:start + 6])
    assert "== text ==" not in lines and "Status: ok" not in lines, "the short brief prints no text"
    assert lines[-1] == "list: tessr brief PROP-6" and lines.count("list: tessr brief PROP-6") == 1, lines[-3:]
    long_lines = long.out.rstrip("\n").split("\n")
    assert lines[:start] == long_lines[:long_lines.index("== text ==")], "the lines above the text are the long brief's"
    text_at = long_lines.index("== text ==")
    assert "\n".join(long_lines[text_at + 1:text_at + 815]) + "\n" == data.decode("utf-8"), \
        "the long brief prints the text whole"
    listed = run_printed(world, repo, lines[-1], "list: ")
    assert listed.code == 0 and listed.out == long.out, "the list: line, run as printed, is the long brief"
    payload = brief(world, repo, "PROP-6", "--short", "--json").json()
    node = payload["node"]
    assert "text" not in node, f"the short JSON holds no text: {sorted(node)}"
    assert node["outline"] == [
        {"address": "PROP-6", "title": "Docs governance", "depth": 0, "lines": [1, 814], "bytes": [0, 65681]},
        {"address": "PROP-6.context", "title": "Context", "depth": 1, "lines": [3, 20], "bytes": [40, 1244]},
        {"address": "PROP-6.decision", "title": "Decision", "depth": 1, "lines": [22, 814],
         "bytes": ranges["PROP-6.decision"][1]},
        {"address": "PROP-6.decision.index", "title": "Index", "depth": 2, "lines": [30, 814],
         "bytes": ranges["PROP-6.decision.index"][1]}], node["outline"]
    assert payload["list"] == ["tessr brief PROP-6"], payload["list"]
    full = brief(world, repo, "PROP-6", "--json").json()
    assert full["node"]["text"] == data.decode("utf-8") and "outline" not in full["node"], \
        "the long JSON keeps the text and holds no outline"


def test_ac199_a_section_outlines_from_itself(world):
    """AC-199: the short brief of a section outlines that section alone, its own line at depth 0 and the headings it
    holds below it; a section holding none prints `(0 sections)` and its own line."""
    repo = outline_repo(world)
    lines = brief(world, repo, "--short", "PROP-6.decision").out.rstrip("\n").split("\n")
    start = lines.index("== outline (1 section) ==")
    assert lines[start + 1].startswith("PROP-6.decision · Decision · lines 22-814 · ") and \
        lines[start + 2].startswith("  PROP-6.decision.index · Index · lines 30-814 · ") and lines[start + 3] == "", \
        "\n".join(lines[start:start + 4])
    lines = brief(world, repo, "--short", "PROP-6.context").out.rstrip("\n").split("\n")
    start = lines.index("== outline (0 sections) ==")
    assert lines[start + 1:start + 3] == ["PROP-6.context · Context · lines 3-20 · 1204 bytes", ""], lines[start:]


def long_citer_lines(output: str, heading: str) -> list[str]:
    """The citer lines of one `== cited by` block of a long brief, without its group lines."""
    lines = output.rstrip("\n").split("\n")
    start = next(index for index, line in enumerate(lines) if line.startswith(f"== {heading} ("))
    end = next(index for index in range(start + 1, len(lines)) if lines[index] == "")
    return [line for line in lines[start + 1:end] if line.startswith("  ")]


def test_ac199_each_list_line_pages_its_block_by_100_citers(world):
    repo = neighbours_repo(world)
    lines = brief(world, repo, "--short", "PROP-6").out.rstrip("\n").split("\n")
    listing = [line for line in lines if line.startswith("list: ")]
    cites = run_printed(world, repo, listing[0], "list: ")
    assert cites.code == 0, cites.err
    shown = cites.out.rstrip("\n").split("\n")
    long = brief(world, repo, "PROP-6").out
    long_lines = long.rstrip("\n").split("\n")
    start = long_lines.index("== cites (37) ==")
    assert shown[2:] == long_lines[start:start + 38], "--list cites prints the block, items in the long brief's form"
    pages, line, read = [], listing[1], []
    while True:
        page = run_printed(world, repo, line, "list: " if not pages else "next: ")
        assert page.code == 0, page.err
        printed = page.out.rstrip("\n").split("\n")
        pages.append(printed)
        assert printed[0].startswith("stamp: ") and printed[2] == "== cited by (1226) ==", printed[:3]
        body_lines = printed[3:-1] if printed[-1].startswith("next: ") else printed[3:]
        assert body_lines[0] == "PROP-6", "each page prints its group's Address line above its first item"
        items = [entry for entry in body_lines if entry.startswith("  ")]
        assert len(items) == (100 if printed[-1].startswith("next: ") else 26), len(items)
        read += items
        if not printed[-1].startswith("next: "):
            break
        line = printed[-1]
        assert line == f"next: tessr brief PROP-6 --list cited-by --offset {100 * len(pages)}", line
    assert len(pages) == 13 and len(read) == 1226, (len(pages), len(read))
    assert read == long_citer_lines(long, "cited by"), "the pages read the long brief's citers, in order and form"
    refused = world.tessr(repo, "brief", "--short", "PROP-6", "--list", "cited-by")
    assert refused.code == 1 and "error[E-CLI-USAGE]: tessr brief: --list pages one block" in refused.err, refused.err
    assert refused.err.splitlines()[-1] == "  next: tessr brief PROP-6 --list cited-by", refused.err
    assert run_printed(world, repo, refused.err.splitlines()[-1].strip(), "next: ").code == 0, "its next: runs"
    assert brief(world, repo, "PROP-6").out == long, "the long brief is unchanged by the pages"


def test_ac199_a_block_of_exactly_one_page_names_no_next_page(world):
    # refs: AC-199
    """100 citers fill one page, whose end is the block's: no `next:` line sends the reader to an empty page."""
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — Cited\n\nThe text.\n",
                                   "src/uses.py": "# see DEC-1\n" * 100}, adopt=("docs/dec",))
    page = brief(world, repo, "DEC-1", "--list", "cited-by")
    assert page.code == 0, page.err
    assert "== cited by (100) ==" in page.out and page.out.count("src/uses.py") == 100, page.out
    assert "next: " not in page.out, page.out[-300:]


def test_ac199_the_mcp_brief_tool_pages_the_same_citers(world):
    """AC-199: the MCP `brief` tool with `"list": "cited_by", "offset": 100` answers the same 100 citers the second
    page prints, each carrying its cited Address and its Registry, under a Truncation record whose `next_offset` is
    200; `list` with `short` is refused `E-CLI-USAGE`."""
    repo = neighbours_repo(world)
    declare_mcp(world, repo, max_results=100)
    status, data = engine_post(world, repo, "POST", "/v1/brief", {"term": "PROP-6", "tree": "worktree"}, door=False)
    full = json.loads(data)
    flat = [{"cited": group["address"], **item} for group in full["cited_by"] for item in group["citers"]
            if not item["outside_policy"]]
    session = Mcp(world, repo)
    try:
        page = session.data("brief", {"address": "PROP-6", "list": "cited_by", "offset": 100})
        refused = session.tool("brief", {"address": "PROP-6", "list": "cited_by", "short": True})
    finally:
        assert session.close() == 0
    assert status == 200 and page["cited_by"] == flat[100:200], \
        "the same 100 citers, each with its cited address and its registry"
    assert all(item["cited"] == "PROP-6" and "registry" in item for item in page["cited_by"])
    assert page["bounds"]["truncated"] == [{"field": "cited_by", "total": 1226, "offset": 100, "returned": 100,
                                            "next_offset": 200}], page["bounds"]
    assert refused.get("isError") and "error[E-CLI-USAGE]: brief.list" in refused["content"][0]["text"], refused


# -- AC-547: the short brief of a row lists what the row cites (ADR-10.2) -----------------------------

ROW_CITES_REGISTRIES = """\
schema = 15

[project]
name = "rowcites"

[registries.doc]
prefix = "DOC"
title = "Documents"
counter_start = 1

[registries.doc.storage]
kind = "directory"
path = "docs/doc"

[registries.doc.document]
kind = "markdown"

[[registries.doc.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "

[global]
key = "lexicon"
files = ["docs/lexicon.md"]
prefix = "LEX"
title = "Lexicon"

[global.rows]
on = "table"
column = "Term"
"""
"""The fixture of AC-547: the directory Registry `doc`, whose numbered headings are its sections
(`## 1. Setup` is `DOC-2.1`, titled `Setup`), and the Global registry `lexicon` over `docs/lexicon.md`."""

ROW_CITES_FILES = {
    "docs/doc/DOC-1.md": "# DOC-1 — First\n\nBody.\n",
    "docs/doc/DOC-2.md": "# DOC-2 — Second\n\nIntro.\n\n## 1. Setup\n\nInstall it, then run it.\n\n## 2. Use\n\nRun it.\n",
    "docs/lexicon.md": "# Lexicon\n\n| Term | Meaning |\n|---|---|\n"
                       "| Widget | A Widget holds a Gadget; set it up as DOC-2.1 says, and DOC-2.1 again. |\n"
                       "| Gadget | A part, citing nothing. |\n",
}
"""`DOC-2` holds `## 1. Setup`; `Widget`'s row writes `Widget`, `Gadget`, `DOC-2.1`, then `DOC-2.1` again;
`Gadget`'s row cites nothing."""


def row_cites_repo(world) -> Path:
    """The AC-547 fixture in local mode: `DOC-1` and `DOC-2` adopted, the lexicon's rows bound in file
    order by the Global ledger's creation (ADR-23.2.6), so that `Widget` is `LEX-1` and `Gadget` `LEX-2`."""
    repo = local_repo_with(world, ROW_CITES_FILES, registries=ROW_CITES_REGISTRIES, name="rowcites",
                           adopt=("docs/doc",))
    for name, address in (("Widget", "LEX-1"), ("Gadget", "LEX-2")):
        bound = brief(world, repo, name, "--json")
        assert bound.code == 0 and bound.json()["resolved"]["address"] == address, (name, bound.out, bound.err)
    return repo


def resolved_range(world, repo: Path, address: str) -> tuple[list[int], list[int]]:
    out = world.tessr(repo, "resolve", address, "--json")
    assert out.code == 0, f"tessr resolve {address}: {out.err}"
    found = out.json()
    return found["lines"], found["bytes"]


def listed_cite(world, repo: Path, address: str, title: str, registry: str, path: str) -> tuple[str, dict]:
    """A row's cited item, the line its short brief prints and its JSON item, each range read from `tessr resolve`."""
    lines, spans = resolved_range(world, repo, address)
    line = f"  {address} · {title} · {registry} · {path} · lines {lines[0]}-{lines[1]} · {spans[1] - spans[0]} bytes"
    return line, {"address": address, "entry": entry_written(address), "title": title, "registry": registry,
                  "state": "bound", "path": path, "lines": lines, "bytes": spans}


def entry_written(address: str) -> str:
    """The Entry of the node at `address` (ADR-12.2), its scope kept: the address less its section labels, read here
    apart from the engine."""
    scope, separator, bare = address.rpartition("::")
    return f"{scope}{separator}{bare.split('.', 1)[0]}"


def block(lines: list[str], heading: str) -> list[str]:
    """The lines of one block of a brief's text, its heading line included, up to the blank line that ends it."""
    start = next(index for index, line in enumerate(lines) if line.startswith(heading))
    end = next((index for index in range(start, len(lines)) if lines[index] == ""), len(lines))
    return lines[start:end]


def test_ac547_a_rows_short_brief_lists_what_the_row_cites(world):
    """AC-547: `tessr brief LEX-1 --short` lists, under `== cites (2) ==`, `LEX-2` then `DOC-2.1`, each
    with its title, Registry, path and the line and byte ranges `tessr resolve` gives, in the order of its first
    occurrence in the row, its own `LEX-1` left out and `DOC-2.1` once; no `--list cites` line; `cited by` still
    counted; its JSON's `cites` the same two items, and the MCP door's `brief` with `short` the same JSON."""
    repo = row_cites_repo(world)
    gadget_line, gadget = listed_cite(world, repo, "LEX-2", "Gadget", "lexicon", "docs/lexicon.md")
    setup_line, setup = listed_cite(world, repo, "DOC-2.1", "Setup", "doc", "docs/doc/DOC-2.md")
    short = brief(world, repo, "LEX-1", "--short")
    assert short.code == 0, short.err
    lines = short.out.rstrip("\n").split("\n")
    assert block(lines, "== cites (") == ["== cites (2) ==", gadget_line, setup_line], \
        f"the row's cites are not listed, in row order, once each, its own Address left out:\n{short.out}"
    assert not any(line.startswith("list: ") and line.endswith("--list cites") for line in lines), short.out
    long_json = brief(world, repo, "LEX-1", "--json").json()
    assert [item["address"] for item in long_json["cites"]] == ["LEX-1", "LEX-2", "DOC-2.1"], \
        f"the long brief's cites, which the short one lists from: {long_json['cites']}"
    assert all(set(item) == {"address", "entry", "code", "title", "registry", "path", "line", "state"}
               for item in long_json["cites"]), f"the long brief's items gained a field: {long_json['cites']}"
    within, outside = split_citers(long_json)
    expected_cited_by = by_registry(within)
    assert block(lines, "== cited by (") == [f"== cited by ({expected_cited_by['total']}) =="] + [
        f"  {count['registry'] if count['registry'] is not None else 'not in a numbered document'}: {count['count']}"
        for count in expected_cited_by["counts"]], f"cited by is no longer counted:\n{short.out}"
    text_at = lines.index("== text ==")
    long_lines = brief(world, repo, "LEX-1").out.rstrip("\n").split("\n")
    assert lines[:block_end(lines, text_at)] == long_lines[:block_end(long_lines, text_at)], \
        f"the row's one line under == text == changed:\n{short.out}"
    short_json = brief(world, repo, "LEX-1", "--short", "--json").json()
    assert short_json["cites"] == [gadget, setup], f"the JSON's cites: {short_json['cites']}"
    assert short_json["cited_by"] == expected_cited_by and short_json["outside_policy"] == by_registry(outside), \
        f"the JSON's citers: {short_json['cited_by']}"
    assert short_json == long_as_short(long_json, cites=[gadget, setup]), \
        "the short JSON is the long JSON with its cites listed and the rest counted"
    declare_mcp(world, repo, max_results=100)
    session = Mcp(world, repo)
    try:
        served = session.data("brief", {"address": "LEX-1", "short": True})
    finally:
        assert session.close() == 0
    again = brief(world, repo, "LEX-1", "--short", "--json").json()
    assert served["bounds"]["truncated"] == [], served["bounds"]
    assert {key: value for key, value in served.items() if key != "bounds"} == again, \
        f"the MCP door's short brief is not tessr brief --short --json:\n{served['cites']}\n{again['cites']}"


def block_end(lines: list[str], start: int) -> int:
    return next((index for index in range(start, len(lines)) if lines[index] == ""), len(lines))


def test_ac547_a_rows_cited_item_given_no_range_shows_its_state(world):
    """AC-547, an item no range is given for: with `DOC-2` retired, `LEX-1`'s short brief prints `DOC-2.1`
    as `  DOC-2.1 · Setup · doc · retired`, and its JSON item has `state` `retired` and no `lines` or `bytes`."""
    repo = row_cites_repo(world)
    retired = world.tessr(repo, "retire", "--now", "DOC-2", "--force", "--reason", "withdrawn")
    assert retired.code == 0, retired.err
    short = brief(world, repo, "LEX-1", "--short")
    assert short.code == 0, short.err
    gadget_line, gadget = listed_cite(world, repo, "LEX-2", "Gadget", "lexicon", "docs/lexicon.md")
    assert block(short.out.rstrip("\n").split("\n"), "== cites (") == [
        "== cites (2) ==", gadget_line, "  DOC-2.1 · Setup · doc · retired"], short.out
    items = brief(world, repo, "LEX-1", "--short", "--json").json()["cites"]
    assert items == [gadget, {"address": "DOC-2.1", "entry": "DOC-2", "title": "Setup", "registry": "doc",
                              "state": "retired",
                              "path": "docs/doc/DOC-2.md"}], items


def test_ac547_a_documents_short_brief_is_unchanged_by_row_cites(world):
    """AC-547: `tessr brief DOC-2 --short`, as text and as JSON, still counts its cites and its citers
    per Registry: a document's short brief is the long one counted (`long_as_short`), its text outlined."""
    repo = row_cites_repo(world)
    long_json = brief(world, repo, "DOC-2", "--json").json()
    short_json = brief(world, repo, "DOC-2", "--short", "--json").json()
    assert short_json == long_as_short(long_json, short_json["node"]["outline"]), short_json
    short = brief(world, repo, "DOC-2", "--short").out.rstrip("\n").split("\n")
    assert block(short, "== cites (") == ["== cites (0) =="], short
    assert block(short, "== cited by (") == ["== cited by (1) ==", "  not in a numbered document: 1"], \
        f"Widget's row, the one line citing DOC-2, is counted once as a row of no numbered document: {short}"


def test_ac547_a_file_registrys_table_row_lists_its_cites_and_a_heading_row_counts_them(world):
    """AC-547, a File registry's table row is a row: `LEX-3`, the Ledger's row of the text-keyed File
    registry `lexicon`, lists `DEC-2.d4` and `DEC-1` with their ranges; a heading row, `WIP-1` of AC-78.b's fixture,
    is outlined as a document is, and its cites stay counted."""
    keyed = keyed_repo(world)
    cites = [listed_cite(world, keyed, "DEC-2.d4", "D4", "dec", "docs/dec/DEC-2.md"),
             listed_cite(world, keyed, "DEC-1", "One engine per clone", "dec", "docs/dec/DEC-1.md")]
    short = brief(world, keyed, "LEX-3", "--short")
    assert short.code == 0, short.err
    assert block(short.out.rstrip("\n").split("\n"), "== cites (") == ["== cites (2) =="] + [line for line, _ in cites], \
        short.out
    long_json = brief(world, keyed, "LEX-3", "--json").json()
    assert brief(world, keyed, "LEX-3", "--short", "--json").json() == long_as_short(
        long_json, cites=[item for _, item in cites]), "a table row's short JSON lists its cites"
    rows = row_table_repo(world, b"\n")
    heading = brief(world, rows, "WIP-1", "--short", "--json").json()
    assert "outline" in heading["node"] and heading["cites"] == {"total": 0, "counts": []}, \
        f"a heading row is outlined and counts its cites: {heading['node']}, {heading['cites']}"


def test_adr12_2_each_cited_by_group_and_citer_names_its_entry(world):
    """ADR-12.2: in a clone's brief, each `cited_by` group names the Entry of the node it is cited as, a section's
    group its Entry, and each of its citers the Entry of the node that holds the citation, `null` outside every
    Entry; each `cites` item names the Entry of the node it cites."""
    keyed = keyed_repo(world)
    answer = brief(world, keyed, "DEC-2", "--json").json()
    groups = {group["address"]: group for group in answer["cited_by"]}
    assert groups["DEC-2.d4"]["entry"] == "DEC-2", answer["cited_by"]
    assert all(group["entry"] == entry_written(group["address"]) for group in answer["cited_by"]), answer["cited_by"]
    citers = [citer for group in answer["cited_by"] for citer in group["citers"]]
    assert citers and all(citer["entry"] == (entry_written(citer["address"]) if citer["address"] else None)
                          for citer in citers), citers
    cites = brief(world, keyed, "LEX-3", "--json").json()["cites"]
    assert [(item["address"], item["entry"]) for item in cites if item["address"] != "LEX-3"] == [
        ("DEC-2.d4", "DEC-2"), ("DEC-1", "DEC-1")], cites
    declare_mcp(world, keyed, max_results=100)
    session = Mcp(world, keyed)
    try:
        listed = session.data("citers", {"address": "DEC-2"})["citers"]
    finally:
        assert session.close() == 0
    assert ("DEC-2.d4", "DEC-2") in [(item["address"], item["entry"]) for item in listed] and all(
        item["entry"] == entry_written(item["address"]) for item in listed), listed


def test_ac547_a_row_that_cites_nothing(world):
    """AC-547, a row that cites nothing: `tessr brief LEX-2 --short` prints `== cites (0) ==` and no line under it, and
    its JSON `cites` is `[]`."""
    repo = row_cites_repo(world)
    short = brief(world, repo, "LEX-2", "--short")
    assert short.code == 0, short.err
    assert block(short.out.rstrip("\n").split("\n"), "== cites (") == ["== cites (0) =="], short.out
    assert brief(world, repo, "LEX-2", "--short", "--json").json()["cites"] == []


def widget_also_writes(world, repo: Path, written: str) -> None:
    """The fixture's variant where `Widget`'s row also writes `written` after its second `DOC-2.1`, committed."""
    lexicon = repo / "docs/lexicon.md"
    text = lexicon.read_text("utf-8")
    assert text.count("and DOC-2.1 again.") == 1, text
    lexicon.write_bytes(text.replace("and DOC-2.1 again.", f"and DOC-2.1 again, then {written}.").encode("utf-8"))
    world.commit_all(repo, f"Widget's row also writes {written}")


def test_ac547_a_cite_that_does_not_resolve_and_a_node_with_no_title(world):
    """AC-547: on the variant where `Widget`'s row also writes `DOC-9`, never granted, the list ends with
    `  DOC-9 · <code>`, the code the long brief prints beside it, its JSON item `address` `DOC-9` and that `code`,
    with `title`, `registry`, `state` and `path` null. A node with no title in the tree, `LEX-2` once `Gadget` is
    retired with its Entry, is printed without the title field, its JSON `title` null."""
    repo = row_cites_repo(world)
    widget_also_writes(world, repo, "DOC-9")
    long_json = brief(world, repo, "LEX-1", "--json").json()
    code = next(item["code"] for item in long_json["cites"] if item["address"] == "DOC-9")
    assert code is not None, long_json["cites"]
    gadget_line, gadget = listed_cite(world, repo, "LEX-2", "Gadget", "lexicon", "docs/lexicon.md")
    setup_line, setup = listed_cite(world, repo, "DOC-2.1", "Setup", "doc", "docs/doc/DOC-2.md")
    short = brief(world, repo, "LEX-1", "--short")
    assert block(short.out.rstrip("\n").split("\n"), "== cites (") == [
        "== cites (3) ==", gadget_line, setup_line, f"  DOC-9 · {code}"], short.out
    items = brief(world, repo, "LEX-1", "--short", "--json").json()["cites"]
    assert items == [gadget, setup, {"address": "DOC-9", "entry": None, "code": code, "title": None, "registry": None,
                                     "state": None, "path": None}], items
    retired = world.tessr(repo, "retire", "--now", "LEX-2", "--force", "--reason", "withdrawn")
    assert retired.code == 0, retired.err
    untitled = next(item for item in brief(world, repo, "LEX-1", "--short", "--json").json()["cites"]
                    if item["address"] == "LEX-2")
    assert untitled == {"address": "LEX-2", "entry": "LEX-2", "title": None, "registry": "lexicon", "state": "retired",
                        "path": "docs/lexicon.md"}, untitled
    lines = brief(world, repo, "LEX-1", "--short").out.rstrip("\n").split("\n")
    assert block(lines, "== cites (") == ["== cites (3) ==", "  LEX-2 · lexicon · retired", setup_line,
                                          f"  DOC-9 · {code}"], lines


PUB = "pub" + "::"
"""The foreign Scope's prefix to an Address or a name, joined here so this file writes no scoped Citation of its own."""


def test_ac547_a_foreign_cite_and_the_scopes_own_row(world):
    """AC-547, a foreign cite: a Scope `pub` holding the fixture's files, its Global registry keyed `glossary`, its
    store fetched; on the variant where `Widget`'s row writes `DOC-1` of `pub` (`PUB` before it), the item is written
    so, its Registry `doc` of `pub`, with the path, lines and bytes `tessr resolve` prints for it, its JSON item carrying
    `scope` `pub`; and the short brief of the Scope's own row, `Widget` of `pub`, lists its cites the same way, a row of
    the Scope's own configuration, whose Global registry this repository does not declare."""
    remote = world.seeded_remote(ROW_CITES_REGISTRIES.replace('name = "rowcites"', 'name = "pub"').replace(
        'key = "lexicon"', 'key = "glossary"'), ROW_CITES_FILES)
    pub = world.clone(remote, "pub-clone")
    converged = world.tessr(pub, "setup", "converge")
    assert converged.code == 0, converged.out + converged.err
    repo = local_repo_with(world, ROW_CITES_FILES, name="rowcites",
                           registries=ROW_CITES_REGISTRIES + f'\n[scopes.pub]\nurl = "{remote.as_posix()}"\n',
                           adopt=("docs/doc",))
    widget_also_writes(world, repo, f"{PUB}DOC-1")
    fetched = world.tessr(repo, "system", "fetch")
    assert fetched.code == 0 and "scope pub: fetched" in fetched.out, fetched.out + fetched.err

    def foreign(address: str, title: str, registry: str, path: str) -> tuple[str, dict]:
        found = world.tessr(repo, "resolve", address, "--json")
        assert found.code == 0 and found.json()["scope"] == "pub", found.out + found.err
        lines, spans = found.json()["lines"], found.json()["bytes"]
        return (f"  {address} · {title} · {registry} · {path} · lines {lines[0]}-{lines[1]} · {spans[1] - spans[0]} "
                f"bytes", {"address": address, "entry": entry_written(address), "title": title, "registry": registry,
                           "state": "bound", "path": path, "lines": lines, "bytes": spans, "scope": "pub"})

    gadget_line, gadget = listed_cite(world, repo, "LEX-2", "Gadget", "lexicon", "docs/lexicon.md")
    setup_line, setup = listed_cite(world, repo, "DOC-2.1", "Setup", "doc", "docs/doc/DOC-2.md")
    first_line, first = foreign(f"{PUB}DOC-1", "First", f"{PUB}doc", "docs/doc/DOC-1.md")
    short = brief(world, repo, "LEX-1", "--short")
    assert block(short.out.rstrip("\n").split("\n"), "== cites (") == [
        "== cites (3) ==", gadget_line, setup_line, first_line], short.out
    assert brief(world, repo, "LEX-1", "--short", "--json").json()["cites"] == [gadget, setup, first]
    own = [foreign(f"{PUB}LEX-2", "Gadget", f"{PUB}glossary", "docs/lexicon.md"),
           foreign(f"{PUB}DOC-2.1", "Setup", f"{PUB}doc", "docs/doc/DOC-2.md")]
    scope_row = brief(world, repo, f"{PUB}Widget", "--short")
    assert scope_row.code == 0, scope_row.err
    assert block(scope_row.out.rstrip("\n").split("\n"), "== cites (") == [
        "== cites (2) =="] + [line for line, _ in own], scope_row.out
    assert brief(world, repo, f"{PUB}Widget", "--short", "--json").json()["cites"] == [item for _, item in own]

