"""`tessr check` and the citation table: AC-68 to AC-76, AC-119, and AC-294's sequence of edits under a
shape. AC-77 (the edit-time budget on Tessera's repository after its documentation is migrated) is measured, not
asserted here."""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from support.fixing import offered
from support.check import (FIXTURE, NEXT_FETCH, TOKENS_REGISTRIES, located, offline, shim, stale_clone, stamp_block,
                           token_repo)
from support.odd import digits_aside, noted, odd_repo, whole
from support.identity import DEC_DOC, PLAN, RETITLED, SPEC_DOC, fixture
from support.world import (FORMS_REGISTRIES, git_shell, local_repo_with, padded_storage, removed, run_bounded,
                           strict_policy, write_lf)
from tessr.config.config import SCHEMA_VERSION
from tessr.foundation.wire import INSTALL_LINE, hook_guard


def check(world, repo: Path, *argv: str, env: dict[str, str] | None = None):
    return world.tessr(repo, "check", *argv, env=env)


def payload_errors(result) -> list[tuple[str, str]]:
    return [(error["code"], error["location"]) for error in result.json()["errors"]]


def snapshot(world, repo: Path) -> dict:
    files = {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
             if path.is_file() and ".git" not in path.relative_to(repo).parts}
    return {"files": files, "index": (repo / ".git/index").read_bytes(),
            "refs": world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)")}


ANCHORED = """
[registries.dec.document]
kind = "markdown"

[[registries.dec.document.labels]]
on = "heading"
shape = "token"
syntax = " {{#{label}}}"
at = "end"
required = true
"""


def table_of(repo: Path) -> str:
    from tessr.citations.citations import citation_table
    from tessr.engine.service import Service
    from tessr.registries.trees import WorktreeTree
    service = Service(repo)
    state = service.desired()
    tree = WorktreeTree(service.git, "worktree", service.git.resolve("HEAD"))
    table = citation_table(service.git, tree, state, service.index,
                           service._judge(state, service._view(state), tree))
    return "".join(f"{c.path}\t{c.line}\t{c.column}\t{c.address}\n" for c in table.citations)


def shared_table(repo: Path, parsed: dict) -> str:
    """`table_of`, from a cold index, its markdown files scanned from `parsed` where it holds their bytes' parse."""
    from tessr.citations.citations import citation_table
    from tessr.engine.service import Service
    from tessr.registries.trees import WorktreeTree
    removed(repo / ".git/tessera/index")
    service = Service(repo)
    state = service.desired()
    tree = WorktreeTree(service.git, "worktree", service.git.resolve("HEAD"))
    table = citation_table(service.git, tree, state, service.index,
                           service._judge(state, service._view(state), tree), parsed=parsed)
    return "".join(f"{c.path}\t{c.line}\t{c.column}\t{c.address}\n" for c in table.citations)


def test_ac539_the_citation_table_scans_from_the_drafts_parse_only_of_the_bytes_it_parsed(world):
    import hashlib
    from tessr.citations.citations import Parsed, read_parse
    from tessr.documents.markdown import parse
    repo = token_repo(world)
    path = "docs/tokens.md"
    data = (repo / path).read_bytes()
    golden = shared_table(repo, {})
    assert golden.count(path) >= 10, golden
    same = Parsed(hashlib.sha256(data).hexdigest(), read_parse(parse(data, tables=True)))
    assert shared_table(repo, {path: same}) == golden
    fenced = b"```\n" + data + b"\n```\n"
    other = Parsed(hashlib.sha256(fenced).hexdigest(), read_parse(parse(fenced, tables=True)))
    assert shared_table(repo, {path: other}) == golden, "a parse of other bytes was scanned from"


def test_ac68_the_token(world):
    repo = token_repo(world)
    golden = (FIXTURE / "table.tsv").read_text("utf-8")
    assert len((FIXTURE / "repo/docs/tokens.md").read_text("utf-8").splitlines()) >= 40
    assert table_of(repo) == golden, f"citation table differs from the golden:\n{table_of(repo)}"
    rows = [line.split("\t") for line in golden.splitlines()]
    world.write_config(repo, TOKENS_REGISTRIES + ANCHORED, remote="")
    migrated = world.tessr(repo, "registry", "migrate", "dec", "--plan", "--json")
    assert migrated.code == 0, migrated.out
    rewritten = sorted((item["path"], str(item["line"]), str(item["column"]), item["from"])
                       for item in migrated.json()["rewrites"])
    assert rewritten == sorted(tuple(row) for row in rows if row[3].startswith("DEC-1.options.")), rewritten
    world.write_config(repo, TOKENS_REGISTRIES, remote="")
    text = (repo / "docs/dec/DEC-1.md").read_text("utf-8")
    write_lf(repo / "docs/dec/DEC-1.md", text.replace("## Context", "## Background"))
    world.commit_all(repo, "rename the cited Context section")
    fixed = world.tessr(repo, "fix", "--plan", "--json")
    assert fixed.code == 1, fixed.out
    stale = sorted((*error["location"].split(":"), error["found"]) for error in offered(world, repo)
                   if error["code"] == "E-CITE-STALE" and len(error["rewrites"]) == 1)
    assert stale == sorted(tuple(row) for row in rows if row[3] == "DEC-1.context"), stale


def test_ac68_a_file_name_in_prose_is_a_section_citation(world):
    repo = token_repo(world)
    result = check(world, repo, "--tree", "HEAD")
    assert ("E-CITE-SECTION", "docs/tokens.md:9:23") in located(result), result.err
    assert "`DEC-11.md`" in result.err, "next: a file name in prose is written in a code span"
    assert not any(location.startswith("docs/tokens.md:10:") for _, location in located(result)), \
        "a file name in a code span is an example"


SPEC_ENTRY = "# SPEC-1 — Spec\n\n## 1 Scope\n\nWe specify.\n"
"""An entry with one section, `SPEC-1.1`: `SPEC-1.md` resolves its entry and not its section."""
READ_WHOLE = {
    "docs/notes.yaml": "see: SPEC-1.md\n",
    "docs/front.md": "---\nsee: SPEC-1.md\n---\n# Front\n\nText.\n",
    "docs/spanned.md": "---\nsee: `SPEC-1.md`\n---\n# Spanned\n\nText.\n",
}
"""Text read whole: a YAML file, a markdown file's front matter, and front matter whose token is in a code
span, which there exempts nothing."""
BODY = {"docs/body.md": "# Body\n\nSee SPEC-1.md here, and `SPEC-1.md` there.\n"}
"""A markdown file's body: the bare token is a section citation, the one in a code span an example."""


def file_name_refusals(world) -> dict[str, dict]:
    """Every `E-CITE-SECTION` of `SPEC-1.md`, by location, in one repository holding every place above."""
    repo = local_repo_with(world, {"docs/spec/SPEC-1.md": SPEC_ENTRY, **READ_WHOLE, **BODY})
    result = check(world, repo, "--json")
    assert result.code == 1, result.out
    return {error["location"]: error for error in result.json()["errors"]
            if error["code"] == "E-CITE-SECTION" and error["found"] == "SPEC-1.md"}


@pytest.mark.parametrize("location", ["docs/notes.yaml:1:6", "docs/front.md:2:6", "docs/spanned.md:2:7"],
                         ids=["yaml", "front-matter", "front-matter-code-span"])
def test_ac235_a_file_name_in_text_read_whole_is_refused_and_offered_no_code_span(world, location):
    """Where a code span exempts nothing, `next:` names the address repair and offers no code span."""
    refused = file_name_refusals(world)
    assert location in refused, f"SPEC-1.md is refused E-CITE-SECTION, in a code span or not: {sorted(refused)}"
    advice = refused[location]["next"]
    assert "correct the address" in advice and "code span" not in advice and "`" not in advice, \
        f"next: offers no code span, which would leave the citation red: {advice!r}"


def test_ac235_a_file_name_in_a_markdown_body_is_offered_the_code_span(world):
    """In a markdown file's body a code span exempts, so `next:` offers it, and following it clears it."""
    refused = file_name_refusals(world)
    assert [location for location in refused if location.startswith("docs/body.md")] == ["docs/body.md:3:5"], \
        f"the bare token is refused, the token in a code span is an example: {sorted(refused)}"
    advice = refused["docs/body.md:3:5"]["next"]
    assert "code span" in advice and "`SPEC-1.md`" in advice, f"next: offers the code span: {advice!r}"


PADDED_WHOLE = {
    "docs/padded.yaml": "see: SPEC-001.2\n",
    "docs/padded-front.md": "---\nsee: SPEC-001.2\n---\n# Front\n\nText.\n",
    "docs/padded-spanned.md": "---\nsee: `SPEC-001.2`\n---\n# Spanned\n\nText.\n",
}
"""The same places read whole, each holding a padded lookalike with a section, `SPEC-001.2`."""
PADDED_BODY = {"docs/padded-body.md": "# Body\n\nSee SPEC-001.2 here, and `SPEC-001.2` there.\n"}
"""A markdown file's body: the bare lookalike is reported, the one in a code span an example."""


def padded_reports(world) -> dict[str, dict]:
    """Every `E-CITE-PADDED` of `SPEC-001.2`, by location, in one repository holding every place above, as
    `tessr check` lists it, with the `rewrites` `tessr fix --plan`'s `fix_plan.rewrites` offers it (AC-235)."""
    repo = local_repo_with(world, {"docs/spec/SPEC-001.md": SPEC_ENTRY, **PADDED_WHOLE, **PADDED_BODY},
                           padded_storage(FORMS_REGISTRIES, "docs/spec", 3))
    result = world.tessr(repo, "fix", "--plan", "--json")
    assert result.code == 1, result.out
    return {error["location"]: error for error in offered(world, repo)
            if error["code"] == "E-CITE-PADDED" and error["found"] == "SPEC-001.2"}


@pytest.mark.parametrize("location", ["docs/padded.yaml:1:6", "docs/padded-front.md:2:6",
                                      "docs/padded-spanned.md:2:7"],
                         ids=["yaml", "front-matter", "front-matter-code-span"])
def test_ac235_a_padded_lookalike_in_text_read_whole_is_offered_no_code_span(world, location):
    """Where a code span exempts nothing, `next:` and `rewrites` name the address and the entry alone, and
    `next:` says the text is read whole."""
    reported = padded_reports(world)
    assert location in reported, f"SPEC-001.2 is reported E-CITE-PADDED, in a code span or not: {sorted(reported)}"
    error = reported[location]
    advice = error["next"]
    assert "SPEC-1.2" in advice and "entry SPEC-1" in advice and "read whole" in advice, \
        f"next: names the address, the entry, and that the text is read whole: {advice!r}"
    assert "code span" not in advice and "`" not in advice, \
        f"next: offers no code span, which would leave the lookalike red: {advice!r}"
    assert [rewrite["new"] for rewrite in error["rewrites"]] == ["SPEC-1.2", "SPEC-1"], \
        f"rewrites: the address and the entry alone, no code span: {error['rewrites']}"


def test_ac235_a_padded_lookalike_in_a_markdown_body_is_offered_the_code_span(world):
    """In a markdown file's body a code span exempts, so `next:` and `rewrites` also offer it."""
    reported = padded_reports(world)
    assert [location for location in reported if location.startswith("docs/padded-body.md")] == \
        ["docs/padded-body.md:3:5"], f"the bare lookalike is reported, the one in a code span an example: {sorted(reported)}"
    error = reported["docs/padded-body.md:3:5"]
    assert "code span" in error["next"] and "`SPEC-001.2`" in error["next"], f"next: offers the code span: {error}"
    assert [rewrite["new"] for rewrite in error["rewrites"]] == ["SPEC-1.2", "SPEC-1", "`SPEC-001.2`"], \
        f"rewrites: the address, the entry, and the code span: {error['rewrites']}"


DANGLING = ("Unknown DEC-41 here.\nSection DEC-3.nowhere here.\nPending DEC-5 here.\nDraft DEC-draft-abc123-1 here.\n"
            "Retired DEC-4 is fine.\nWhole DEC-3 is fine.\n")


def dangling_repo(world, name: str = "repo") -> Path:
    repo = local_repo_with(world, {"docs/dec/DEC-3.md": DEC_DOC, "docs/spec/SPEC-1.md": SPEC_DOC}, name=name)
    assert world.tessr(repo, "mint", "dec", "Retired soon").code == 0
    world.commit_all(repo, "DEC-4")
    assert world.tessr(repo, "retire", "--now", "DEC-4", "--force").code == 0
    world.git(repo, "checkout", "-q", "-b", "feature")
    minted = world.tessr(repo, "mint", "dec", "Elsewhere", "--json")
    assert minted.json()["id"] == "DEC-5", minted.out
    world.commit_all(repo, "DEC-5 on a feature branch")
    world.git(repo, "checkout", "-q", "main")
    write_lf(repo / "docs/plan.md", DANGLING)
    world.git(repo, "add", "docs/plan.md")
    return repo


def test_ac69_dangling_refused(world):
    repo = dangling_repo(world)
    staged = check(world, repo, "--tree", "staged")
    assert (staged.code, located(staged)) == (1, [("E-CITE-UNKNOWN", "docs/plan.md:1:9"),
                                                  ("E-CITE-SECTION", "docs/plan.md:2:9"),
                                                  ("E-CITE-PENDING", "docs/plan.md:3:9"),
                                                  ("E-CITE-PROVISIONAL", "docs/plan.md:4:7")]), staged.err
    worktree = check(world, repo, "--tree", "worktree")
    assert (worktree.code, located(worktree)) == (1, [("E-CITE-UNKNOWN", "docs/plan.md:1:9"),
                                                      ("E-CITE-SECTION", "docs/plan.md:2:9"),
                                                      ("E-CITE-PENDING", "docs/plan.md:3:9"),
                                                      ("E-CITE-PROVISIONAL", "docs/plan.md:4:7")]), \
        f"no draft of the working tree states DEC-draft-abc123-1, so its Citation is refused there too:\n{worktree.err}"
    write_lf(repo / "docs/dec/DEC-draft-abc123-1.md", "# DEC-draft-abc123-1 — Drafted\n")
    drafted = check(world, repo, "--tree", "worktree")
    assert (drafted.code, located(drafted)) == (1, [("E-CITE-UNKNOWN", "docs/plan.md:1:9"),
                                                ("E-CITE-SECTION", "docs/plan.md:2:9"),
                                                ("E-CITE-PENDING", "docs/plan.md:3:9")]), \
        f"the draft file docs/dec/DEC-draft-abc123-1.md states its id, so the working tree resolves it:\n{drafted.err}"
    assert "expected an id up to DEC-5, found DEC-41." in staged.err, staged.err
    assert "expected an address under DEC-3 (context, decision, d4), found DEC-3.nowhere." in staged.err, staged.err


SKIPPING = {"docs/dec/DEC-1.md": "# DEC-1 — One\n", "docs/dec/DEC-5.md": "# DEC-5 — Five\n",
            "docs/plan.md": "See DEC-3, then DEC-9.\n"}
"""ethereum/EIPs's sparse numbering, small: the adoption of `DEC-1` and `DEC-5` moves the counter to 5 past DEC-2 to
DEC-4, and `docs/plan.md` cites `DEC-3`, which the counter skipped, and `DEC-9`, above it."""


def test_ac69_a_number_the_counter_skipped_is_said_skipped_never_given_a_range_that_holds_it(world):
    """ADR-26.2.24.7, amended: a number at or below the counter that no row holds was skipped by the counter, so the
    refusal says so and expects an id the Ledger holds, where "an id up to DEC-5" named a range holding DEC-3. A
    number above the counter keeps the range. `brief` of the skipped id says the same."""
    repo = local_repo_with(world, SKIPPING, adopt=("docs/dec",))
    checked = check(world, repo)
    lines = [line for line in checked.err.splitlines() if line.startswith("tessr: error[E-CITE-UNKNOWN]")]
    assert lines == [
        "tessr: error[E-CITE-UNKNOWN]: docs/plan.md:1:5: DEC-3 was never allocated in registry dec, whose counter "
        "skipped it; expected an id the dec ledger holds, found DEC-3.",
        "tessr: error[E-CITE-UNKNOWN]: docs/plan.md:1:17: DEC-9 was never allocated in registry dec; expected an id up "
        "to DEC-5, found DEC-9."], f"the two refusals of check, exit {checked.code}:\n{checked.err}"
    briefed = world.tessr(repo, "brief", "DEC-3")
    assert briefed.code == 1 and briefed.err.splitlines()[0] == (
        "tessr: error[E-RESOLVE-UNKNOWN]: DEC-3: the id was never allocated in registry dec, whose counter skipped "
        "it; expected an id the dec ledger holds, found DEC-3."), f"brief DEC-3, exit {briefed.code}:\n{briefed.err}"
    above = world.tessr(repo, "brief", "DEC-9")
    assert above.code == 1 and above.err.splitlines()[0] == (
        "tessr: error[E-RESOLVE-UNKNOWN]: DEC-9: the id was never allocated in registry dec; expected an allocated id "
        "of dec (counter 5), found DEC-9."), f"brief DEC-9, exit {above.code}:\n{above.err}"


LATE_START = """\
schema = 15

[project]
name = "late"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 10

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""
"""A Registry numbered from 10: a number below 10 was never in its numbering, so its counter skipped none of them."""


def test_ac69_a_number_below_counter_start_is_never_said_skipped_and_never_given_the_range(world):
    """ADR-26.2.24.7, amended: `DEC-3`, below `counter_start` 10, was never in the numbering, so its refusal adds no
    skip; the range up to `DEC-12` holds it all the same, so it expects an id the Ledger holds. `DEC-11`, between, is
    skipped."""
    repo = local_repo_with(world, {"docs/dec/DEC-10.md": "# DEC-10 — Ten\n", "docs/dec/DEC-12.md": "# DEC-12 — Twelve\n",
                                   "docs/plan.md": "See DEC-3, then DEC-11.\n"}, LATE_START, adopt=("docs/dec",))
    checked = check(world, repo)
    lines = [line for line in checked.err.splitlines() if line.startswith("tessr: error[E-CITE-UNKNOWN]")]
    assert lines == [
        "tessr: error[E-CITE-UNKNOWN]: docs/plan.md:1:5: DEC-3 was never allocated in registry dec; expected an id the "
        "dec ledger holds, found DEC-3.",
        "tessr: error[E-CITE-UNKNOWN]: docs/plan.md:1:17: DEC-11 was never allocated in registry dec, whose counter "
        "skipped it; expected an id the dec ledger holds, found DEC-11."], \
        f"the two refusals of check, exit {checked.code}:\n{checked.err}"
    empty = local_repo_with(world, {"docs/plan.md": "See DEC-3.\n"}, LATE_START, name="empty")
    refused = [line for line in check(world, empty).err.splitlines() if line.startswith("tessr: error[E-CITE-UNKNOWN]")]
    assert [line.split("; expected ", 1)[1] for line in refused] == ["no id yet, found DEC-3."], (
        f"a Registry holding no Entry has no range to name, so DEC-3 below its counter_start expects no id yet:\n"
        f"{refused}")


def unknown_findings(result) -> list[tuple[str, str, str]]:
    """Each `E-CITE-UNKNOWN` of a text `check` as printed: its location, its message and its `next:`."""
    lines = result.err.splitlines()
    out = []
    for at, line in enumerate(lines):
        if line.startswith("tessr: error[E-CITE-UNKNOWN]: "):
            location, rest = line.removeprefix("tessr: error[E-CITE-UNKNOWN]: ").split(": ", 1)
            follow = next(item for item in lines[at + 1:] if item.startswith("  next: "))
            out.append((location, rest.split("; expected ", 1)[0], follow.removeprefix("  next: ")))
    return out


def test_ac69_a_stale_clone_is_told_to_fetch_and_check_again_never_to_mint(world, tmp_path):
    """AC-69 as amended (ADR-26.2.24.7): in the stale clone, offline, `check --tree staged` gives the Citation of
    DEC-4, above the view, the view's head and the one action `tessr system fetch && tessr check --tree staged
    --fetched`; DEC-2, below the counter, `correct the id`. That line, pasted whole online, exits as the second
    `check` does, and its answer is the second row's: DEC-9, never granted, is a wrong id once fetched. With
    `--fetched`, DEC-4 is never granted and corrected. No `next:` names a mint, the exclusion or a code span; `tessr
    explain E-CITE-UNKNOWN` names all three."""
    stale, seen = stale_clone(world)
    write_lf(stale / "docs/plan.md", "Granted elsewhere: DEC-4.\nNever granted: DEC-2.\nNever at all: DEC-9.\n")
    world.git(stale, "add", "docs/plan.md")
    refetch = "tessr system fetch && tessr check --tree staged --fetched"
    with offline(world, stale):
        staged = check(world, stale, "--tree", "staged")
    expected = [("docs/plan.md:1:20", f"DEC-4 is above this clone's view of the dec ledger, last fetched at head {seen}",
                 refetch),
                ("docs/plan.md:2:16", "DEC-2 was never allocated in registry dec, whose counter skipped it", "correct the id"),
                ("docs/plan.md:3:15", f"DEC-9 is above this clone's view of the dec ledger, last fetched at head {seen}",
                 refetch)]
    assert (staged.code, unknown_findings(staged)) == (1, expected), \
        f"actual:   {unknown_findings(staged)!r}\nexpected: {expected!r}\n{staged.err}"
    stated = check(world, stale, "--tree", "staged", "--fetched")
    expected = [("docs/plan.md:1:20", "DEC-4 was never allocated, though the ledgers were just fetched", "correct the id"),
                ("docs/plan.md:2:16", "DEC-2 was never allocated in registry dec, whose counter skipped it", "correct the id"),
                ("docs/plan.md:3:15", "DEC-9 was never allocated, though the ledgers were just fetched", "correct the id")]
    assert (stated.code, unknown_findings(stated)) == (1, expected), \
        f"actual:   {unknown_findings(stated)!r}\nexpected: {expected!r}\n{stated.err}"
    for result in (staged, stated):
        for _, _, line in unknown_findings(result):
            named = [word for word in ("tessr mint", "citations.exclude", "code span") if word in line]
            assert named == [], f"the next: names {named}:\n{line}"
    pasted = run_bounded([git_shell("sh"), "-c", refetch], cwd=stale, env={**world.env, **shim(tmp_path)},
                         capture_output=True, encoding="utf-8")
    second = check(world, stale, "--tree", "staged", "--fetched")
    assert (pasted.returncode, second.code) == (1, 1) and pasted.stderr.endswith(second.err), \
        f"the pasted line, exit {pasted.returncode}:\n{pasted.stderr}\nthe second check, exit {second.code}:\n{second.err}"
    assert unknown_findings(second) == [
        ("docs/plan.md:2:16", "DEC-2 was never allocated in registry dec, whose counter skipped it", "correct the id"),
        ("docs/plan.md:3:15", "DEC-9 was never allocated, though the ledgers were just fetched", "correct the id")], \
        f"the route ends at the second row once fetched:\n{second.err}"
    meaning = world.tessr(stale, "explain", "E-CITE-UNKNOWN")
    assert meaning.code == 0 and all(word in " ".join(meaning.out.split()) for word in (
        "never mint", "citations.exclude", "code span")), meaning.out


def near_lines(result) -> dict[str, list[str]]:
    """The `did you mean:` lines and the lines under them of each `E-CITE-UNKNOWN` of a text `check`, by location."""
    lines = result.err.splitlines()
    out = {}
    for at, line in enumerate(lines):
        if line.startswith("tessr: error[E-CITE-UNKNOWN]: "):
            location = line.removeprefix("tessr: error[E-CITE-UNKNOWN]: ").split(": ", 1)[0]
            end = next(index for index in range(at + 1, len(lines)) if lines[index].startswith("  next: "))
            out[location] = lines[at + 1:end]
    return out


def test_ac69_every_unknown_id_names_the_ids_one_edit_away_whatever_its_next(world):
    """AC-69 as amended by ADR-26.2.24.7: each `E-CITE-UNKNOWN`, above the view before a fetch, below the counter, or above
    it once fetched, carries in its first message a `did you mean:` line per id of its Registry one edit away from the
    cited number, `tessr brief <id>` with its title under it, as `brief` suggests them; its `next:` is unchanged, the
    fetch first where one is due. A number no id is one edit away from prints no such line; the JSON answer lists the
    same suggestions."""
    stale, _ = stale_clone(world)
    write_lf(stale / "docs/plan.md", "Granted elsewhere: DEC-4.\nNever granted: DEC-2.\nNever at all: DEC-9.\n"
                                     "Far: DEC-77.\n")
    world.git(stale, "add", "docs/plan.md")
    title = world.tessr(stale, "brief", "DEC-3", "--json").json()["node"]["title"]
    near = ["  did you mean: tessr brief DEC-3", " " * 16 + json.dumps(title)]
    expected = {"docs/plan.md:1:20": near, "docs/plan.md:2:16": near, "docs/plan.md:3:15": near,
                "docs/plan.md:4:6": []}
    with offline(world, stale):
        staged = check(world, stale, "--tree", "staged")
    assert (staged.code, near_lines(staged)) == (1, expected), staged.err
    assert [line for line in staged.err.splitlines() if line.startswith("  next: ")][0] == \
        f"  next: {NEXT_FETCH} && tessr check --tree staged --fetched", staged.err
    stated = check(world, stale, "--tree", "staged", "--fetched")
    assert (stated.code, near_lines(stated)) == (1, expected), stated.err
    answer = world.tessr(stale, "check", "--tree", "staged", "--fetched", "--json").json()
    assert [[item["address"] for item in error.get("suggestions", [])] for error in answer["errors"]
            if error["code"] == "E-CITE-UNKNOWN"] == [["DEC-3"], ["DEC-3"], ["DEC-3"], []], answer["errors"]


def test_ac69_a_near_id_retired_is_named_with_its_successor_nearest_number_first(world):
    """AC-69 as amended by ADR-26.2.24.7, in Local mode: DEC-1 and DEC-2 granted, DEC-2 retired with DEC-1 its successor; a
    Citation of DEC-12, never allocated, names DEC-2 then DEC-1, the nearer number first, DEC-2 marked retired and
    superseded by DEC-1, as `brief DEC-12` suggests them; its `next:` is `correct the id`."""
    repo = local_repo_with(world, {})
    for title in ("Use git", "Use mercurial"):
        assert world.tessr(repo, "mint", "dec", title).code == 0
    world.commit_all(repo, "DEC-1, DEC-2")
    assert world.tessr(repo, "retire", "--now", "DEC-2", "--by", "DEC-1").code == 0
    write_lf(repo / "docs/plan.md", "See DEC-12.\n")
    world.git(repo, "add", "docs/plan.md")
    staged = check(world, repo, "--tree", "staged")
    assert (staged.code, near_lines(staged)) == (1, {"docs/plan.md:1:5": [
        "  did you mean: tessr brief DEC-2", " " * 16 + '"Use mercurial" (retired; superseded by DEC-1)',
        "  did you mean: tessr brief DEC-1", " " * 16 + '"Use git"']}), staged.err
    assert "  next: correct the id" in staged.err.splitlines(), staged.err
    briefed = world.tessr(repo, "brief", "DEC-12")
    assert near_lines(staged)["docs/plan.md:1:5"] == [line for line in briefed.err.splitlines()
                                                      if line.startswith(("  did you mean: ", " " * 16))], briefed.err


def test_ac69_a_citation_above_a_ledger_this_clone_never_fetched_is_refused_e_check_ledger_first(world):
    """The ordering `resolution.unknown_message` relies on (`ABOVE_UNFETCHED`): a clone that fetched the `dec` ledger
    and not the `spec` one, offline so no lazy fetch runs, cites SPEC-7; `check` refuses `spec` `E-CHECK-LEDGER` and
    gives SPEC-7 no `E-CITE-UNKNOWN`, whose message would have no head to name. Judged the other way round, the
    message refuses loudly rather than print a line naming no head."""
    from tessr.citations.resolution import ABOVE_UNFETCHED, unknown_message

    remote = world.seeded_remote(FORMS_REGISTRIES)
    assert world.tessr(world.clone(remote, "first"), "setup", "converge").code == 0
    partial = world.clone(remote, "partial")
    world.git(partial, "fetch", "-q", "origin", "+refs/tessera/alloc/dec:refs/tessera/fetched/origin/dec")
    (partial / "docs").mkdir(exist_ok=True)
    write_lf(partial / "docs/plan.md", "See SPEC-7.\n")
    world.git(partial, "add", "docs/plan.md")
    with offline(world, partial):
        judged = world.tessr(partial, "check", "--json").json()
    codes = [(error["code"], error["location"]) for error in judged["errors"]]
    assert ("E-CHECK-LEDGER", "refs/tessera/alloc/spec") in codes and not [
        code for code, location in codes if code == "E-CITE-UNKNOWN"], codes

    class Unfetched:
        local_mode = False

    class Spec:
        key, counter_start = "spec", 1

        @staticmethod
        def entry_id(number: int) -> str:
            return f"SPEC-{number}"

    with pytest.raises(RuntimeError) as refused:
        unknown_message(Unfetched(), Spec(), None, 7, False)
    assert str(refused.value) == ABOVE_UNFETCHED.format(entry_id="SPEC-7", key="spec"), refused.value


def one_verdict(result) -> None:
    locations = [location for code, location in located(result) if code.startswith("E-CITE-") or ":" in location]
    assert len(locations) == len(set(locations)), f"a citation received more than one error: {result.err}"


def test_ac70_one_verdict_per_citation(world):
    one_verdict(check(world, dangling_repo(world, "dangling"), "--tree", "staged"))
    repo = fixture(world, "identity")
    write_lf(repo / "docs/spec/SPEC-1.md", RETITLED)
    world.commit_all(repo, "4.1 rewritten")
    one_verdict(check(world, repo, "--tree", "HEAD"))
    stale = fixture(world, "stale")
    write_lf(stale / "docs/dec/DEC-3.md", DEC_DOC.replace("## Decision", "## Outcome"))
    world.commit_all(stale, "rename Decision")
    renamed = check(world, stale, "--tree", "HEAD")
    assert located(renamed) == [("E-CITE-STALE", "docs/plan.md:5:6")], renamed.err
    one_verdict(renamed)
    unbound = fixture(world, "unbound")
    world.git(unbound, "mv", "docs/dec/DEC-3.md", "docs/dec/moved.md")
    write_lf(unbound / "docs/dec/moved.md", DEC_DOC + "\nEdited in the same step.\n")
    world.commit_all(unbound, "move and edit the cited DEC")
    result = check(world, unbound, "--tree", "HEAD")
    assert located(result) == [("E-ENTRY-UNBOUND", "docs/dec/DEC-3.md"),
                               ("E-ENTRY-UNREGISTERED", "docs/dec/moved.md")], result.err


# -- the next lines of an unbound entry and its successor ------------------------------

def nexts(result) -> dict[tuple[str, str], str]:
    return {(error["code"], error["location"]): error["next"] for error in result.json()["errors"]}


def test_a_moved_and_edited_entry_offers_relink_and_retire(world):
    repo = fixture(world, "relinked")
    world.git(repo, "mv", "docs/dec/DEC-3.md", "docs/dec/moved.md")
    write_lf(repo / "docs/dec/moved.md", DEC_DOC + "\nEdited in the same step.\n")
    world.commit_all(repo, "move and edit the cited DEC")
    result = check(world, repo, "--tree", "HEAD", "--json")
    assert nexts(result) == {
        ("E-ENTRY-UNBOUND", "docs/dec/DEC-3.md"):
            "to restore it: put docs/dec/DEC-3.md back; to bind it to another file: tessr relink DEC-3 docs/dec/moved.md; "
            "to end it, drafted, if it is superseded: tessr retire DEC-3 --by <its successor>; if it is withdrawn for "
            "good: tessr retire DEC-3 --force",
        ("E-ENTRY-UNREGISTERED", "docs/dec/moved.md"):
            "if it is that entry: tessr relink DEC-3 docs/dec/moved.md; if it is a new document: tessr adopt "
            "docs/dec/moved.md --plan",
    }, result.out


def test_a_deleted_entry_offers_retire(world):
    repo = fixture(world, "deleted")
    world.git(repo, "rm", "-q", "docs/dec/DEC-3.md")
    world.commit_all(repo, "delete the cited DEC")
    result = check(world, repo, "--tree", "HEAD", "--json")
    assert nexts(result) == {("E-ENTRY-UNBOUND", "docs/dec/DEC-3.md"):
                             "to restore it: put docs/dec/DEC-3.md back; to bind it to another file: tessr relink "
                             "DEC-3 <its file>; to end it, drafted, if it is superseded: tessr retire DEC-3 --by <its "
                             "successor>; if it is withdrawn for good: tessr retire DEC-3 --force"}, \
        result.out


def test_an_unregistered_candidate_offers_relink_to_the_unbound_entries_of_its_registry(world):
    """AC-30: `adopt` alone only in a registry holding no unbound entry, or for a name stating a number no unbound entry
    has, or relink alone for a name stating the unbound entry's number; else the choice between the two, beside one
    unbound entry or several."""
    repo = local_repo_with(world, {"docs/dec/DEC-3.md": DEC_DOC, "docs/dec/DEC-4.md": "# DEC-4\n",
                                   "docs/spec/SPEC-1.md": SPEC_DOC}, name="adoptable")
    write_lf(repo / "docs/dec/draft.md", "# A draft\n")
    world.commit_all(repo, "nothing unbound")
    assert nexts(check(world, repo, "--tree", "HEAD", "--json"))[("E-ENTRY-UNREGISTERED", "docs/dec/draft.md")] \
        == "tessr adopt docs/dec/draft.md --plan"
    world.git(repo, "rm", "-q", "docs/spec/SPEC-1.md")
    world.commit_all(repo, "an unbound entry in another registry")
    other = nexts(check(world, repo, "--tree", "HEAD", "--json"))
    assert other[("E-ENTRY-UNREGISTERED", "docs/dec/draft.md")] == "tessr adopt docs/dec/draft.md --plan", other
    world.git(repo, "rm", "-q", "docs/dec/DEC-3.md", "docs/dec/DEC-4.md")
    world.commit_all(repo, "two unbound entries in its registry")
    two = nexts(check(world, repo, "--tree", "HEAD", "--json"))
    assert two[("E-ENTRY-UNREGISTERED", "docs/dec/draft.md")] == (
        "if it is one of the unbound entries DEC-3, DEC-4: tessr relink <its id> docs/dec/draft.md; if it is a new "
        "document: tessr adopt docs/dec/draft.md --plan"), two
    write_lf(repo / "docs/dec/DEC-4.md", "# DEC-4\n")
    write_lf(repo / "docs/dec/DEC-9.md", "# DEC-9\n")
    world.commit_all(repo, "one unbound entry; a candidate naming another number")
    one = nexts(check(world, repo, "--tree", "HEAD", "--json"))
    assert one[("E-ENTRY-UNREGISTERED", "docs/dec/draft.md")] == (
        "if it is that entry: tessr relink DEC-3 docs/dec/draft.md; if it is a new document: tessr adopt "
        "docs/dec/draft.md --plan"), one
    assert one[("E-ENTRY-UNREGISTERED", "docs/dec/DEC-9.md")] == "tessr adopt docs/dec/DEC-9.md --plan", \
        "relink refuses a name the template numbers with another number (E-RELINK-TARGET)"


def test_a_new_file_beside_one_unbound_entry_is_never_told_to_relink_alone(world):
    """AC-30: beside one unbound `SPEC-9`, a new `docs/spec/limits.md`, whose name states no number, is offered relink
    or adopt; `docs/spec/SPEC-9-limits.md`, whose name states 9 under the template `{PREFIX}-{n}-{title}.md`, keeps
    relink alone: the name is the evidence."""
    template = 'file_name = "{PREFIX}-{n}-{title}.md"\n'
    titled = FORMS_REGISTRIES.replace('path = "docs/spec"\n', 'path = "docs/spec"\n' + template)
    assert titled != FORMS_REGISTRIES
    repo = local_repo_with(world, {"docs/spec/SPEC-9-first.md": SPEC_DOC}, titled, name="limits")
    assert world.tessr(repo, "resolve", "SPEC-9", "--json").json()["path"] == "docs/spec/SPEC-9-first.md", "the premise"
    write_lf(repo / "docs/spec/limits.md", SPEC_DOC)
    write_lf(repo / "docs/spec/SPEC-9-limits.md", SPEC_DOC)
    world.git(repo, "rm", "-q", "docs/spec/SPEC-9-first.md")
    world.commit_all(repo, "SPEC-9 unbound; a new file and a file stating 9")
    found = nexts(check(world, repo, "--tree", "HEAD", "--json"))
    assert {location: text for (code, location), text in found.items() if code == "E-ENTRY-UNREGISTERED"} == {
        "docs/spec/limits.md": "if it is that entry: tessr relink SPEC-9 docs/spec/limits.md; if it is a new document: "
                               "tessr adopt docs/spec/limits.md --plan",
        "docs/spec/SPEC-9-limits.md": "tessr relink SPEC-9 docs/spec/SPEC-9-limits.md"}, found


LABEL_DOC = "# Spec 2\n\n## 4 Forms\n\n## 4 Again\n"


def arms_main(world) -> Path:
    """The AC-71 fixture's default branch: SPEC-1, SPEC-2 and DEC-3 adopted, docs/plan.md citing them; clean."""
    repo = fixture(world, "arms")
    write_lf(repo / "docs/spec/SPEC-2.md", "# Spec 2\n\n## 4 Forms\n")
    world.commit_all(repo, "SPEC-2")
    assert world.tessr(repo, "adopt", "docs/spec").code == 0
    return repo


def every_arm_commit(world) -> tuple[Path, str]:
    repo = arms_main(world)
    world.git(repo, "checkout", "-q", "-b", "defects")
    config = (repo / ".tessera/registries.toml").read_text("utf-8")
    assert config.count('[registries.dec]\nprefix = "DEC"\n') == 1, config
    write_lf(repo / ".tessera/registries.toml",
             config.replace('[registries.dec]\nprefix = "DEC"\n', '[registries.dec]\nprefix = "DEC"\nmax_age = 30\n', 1))
    world.git(repo, "rm", "-q", "docs/dec/DEC-3.md")
    write_lf(repo / "docs/spec/SPEC-2.md", LABEL_DOC)
    (repo / "docs/dec").mkdir(exist_ok=True)
    write_lf(repo / "docs/dec/draft.md", "# A draft\n")
    write_lf(repo / "docs/spec/SPEC-1.md", RETITLED)
    write_lf(repo / "docs/plan.md", PLAN.replace("Also DEC-3.decision and DEC-3.d4.", "Also DEC-77."))
    return repo, world.commit_all(repo, "one defect per arm")


def test_ac71_one_run_every_arm(world):
    repo, rev = every_arm_commit(world)
    result = check(world, repo, "--verbose", "--tree", rev)
    assert (result.code, located(result)) == (1, [
        ("E-CONFIG-SEMANTIC", ".tessera/registries.toml#registries.dec.max_age"),
        ("E-ENTRY-UNBOUND", "docs/dec/DEC-3.md"),
        ("E-ENTRY-UNREGISTERED", "docs/dec/draft.md"),
        ("E-CITE-IDENTITY", "docs/plan.md:3:5"),
        ("E-CITE-UNKNOWN", "docs/plan.md:5:6"),
        ("E-FORM-LABEL", "docs/spec/SPEC-2.md:5:4"),
    ]), result.err
    stamped = stamp_block(result.out)
    assert (stamped.coordinate, list(stamped.ledgers)) == (f"coordinate: commit {rev}", ["dec", "spec"]), result.out

    world.git(repo, "branch", "-q", "-f", "clean", "main")
    shallow = world.root / "shallow"
    world.git(world.root, "clone", "-q", "--depth", "1", "--no-single-branch", repo.as_uri(), str(shallow))
    for branch, label in (("defects", "the planted defects"), ("clean", "the clean commit")):
        refused = check(world, shallow, "--tree", world.git(shallow, "rev-parse", f"origin/{branch}"), "--json")
        assert refused.code == 2, (label, refused.out)
        assert [code for code, _ in payload_errors(refused)] == ["E-CHECK-SHALLOW"], (label, refused.out)
        assert refused.json()["arms_run"] == [], (label, refused.out)


def test_ac71_a_clean_commit_prints_only_the_stamp_block(world):
    """A clean commit prints its verdict and its stamp's one line (AC-319); under `--verbose` the stamp is five lines on
    `dec` and `spec`: the coordinate, the configuration line `tessr status` prints in the same clone, byte for byte,
    then `ledgers:` and each ledger's head as `--json` names it, in key order."""
    from tessr.foundation.wire import ledger_digest
    repo = arms_main(world)
    head = world.git(repo, "rev-parse", "main")
    status = world.tessr(repo, "status")
    assert status.code == 0, status.out + status.err
    configured = [line for line in status.out.splitlines() if line.startswith("configuration: ")]
    assert configured == [f"configuration: default branch at {head[:12]}"], status.out
    ledgers = check(world, repo, "--tree", "main", "--json").json()["ledgers"]
    assert list(ledgers) == ["dec", "spec"] and all(HEAD_40.fullmatch(sha) for sha in ledgers.values()), ledgers
    short = check(world, repo, "--tree", "main")
    assert short.out == (f"✓ 0 findings\nstamp: commit {head[:12]} · default branch {head[:12]} · ledgers "
                         f"{ledger_digest(ledgers)}\n"), short.out
    clean = check(world, repo, "--tree", "main", "--verbose")
    assert (clean.code, clean.err) == (0, ""), clean.err
    assert clean.out == (f"✓ 0 findings\ncoordinate: commit {head}\n{configured[0]}\nledgers:\n"
                         f"  dec {ledgers['dec']}\n  spec {ledgers['spec']}\n"), clean.out


def test_ac71_a_run_stopped_after_c1_stamps_no_configuration_and_no_ledger(world):
    """A configuration syntax error stops the run after C1: the stamp is the coordinate and `ledgers: none read`,
    with no `configuration:` line, after the `not run:` line that says why."""
    repo = arms_main(world)
    world.git(repo, "checkout", "-q", "-b", "broken")
    write_lf(repo / ".tessera/registries.toml", "schema = 15\n[project\n")
    broken = world.commit_all(repo, "a configuration syntax error")
    stopped = check(world, repo, "--tree", broken, "--json")
    assert stopped.code == 1 and stopped.json()["arms_run"] == ["C1"], stopped.out
    assert [code for code, _ in payload_errors(stopped)] == ["E-CONFIG-SYNTAX"], stopped.out
    short = check(world, repo, "--tree", broken)
    assert short.out.endswith(f"\nstamp: commit {broken[:12]} · ledgers none read\n"), short.out
    human = check(world, repo, "--tree", broken, "--verbose")
    assert human.code == 1, human.out + human.err
    lines = human.out.splitlines()
    assert lines[0] == "1 finding in 1 file" and lines[1].startswith("not run: C2 entries, C3 unregistered, C4 citations, C5 links, C6 shapes"), human.out
    assert human.out.endswith(f"\ncoordinate: commit {broken}\nledgers: none read\n"), human.out
    assert not any(line.startswith("configuration: ") for line in lines), human.out


# -- AC-114 (the local half: ADR-14.2) -----------------------------------------------------------------

SHALLOW_LINE = ("tessr: error[E-CHECK-SHALLOW]: .git/shallow: this clone is shallow, so the identity of cited sections "
                "cannot be judged; expected full history, found a shallow clone.")


def test_ac114_check_refuses_every_tree_of_a_shallow_clone(world):
    remote = world.seeded_remote(FORMS_REGISTRIES,
                                 {"docs/dec/DEC-3.md": DEC_DOC, "docs/spec/SPEC-1.md": SPEC_DOC, "docs/plan.md": PLAN})
    full = world.clone(remote, "full")
    assert world.tessr(full, "adopt", "docs/dec", "docs/spec").code == 0
    world.git(full, "fetch", "-q", "origin")
    assert check(world, full, "--tree", "default").code == 0
    shallow = world.root / "shallow"
    world.git(world.root, "clone", "-q", "--depth", "1", remote.as_uri(), str(shallow))
    world.git(shallow, "fetch", "-q", "--no-tags", "origin", "+refs/tessera/alloc/*:refs/tessera/fetched/origin/*")
    assert world.git(shallow, "rev-parse", "--is-shallow-repository") == "true"
    for tree in ("default", "worktree", "staged", "HEAD"):
        result = check(world, shallow, "--tree", tree)
        assert result.code == 2, (tree, result.err)
        assert result.err.splitlines() == [SHALLOW_LINE, "  next: git fetch --unshallow; in CI, check out with fetch-depth 0"], \
            (tree, result.err)
        assert result.out.splitlines()[:2] == ["cannot judge: 1 finding",
                                               "not run: C1 configuration, C2 entries, C3 unregistered, C4 citations, C5 links, C6 shapes (this clone is shallow)"], \
            (tree, result.out)
        changed = check(world, shallow, "--tree", tree, "--changed", "--json")
        assert [code for code, _ in payload_errors(changed)] == ["E-CHECK-SHALLOW"], (tree, changed.out)
    resolved = world.tessr(shallow, "resolve", "DEC-3", "--tree", "default", "--json")
    assert resolved.code == 0, ("an address whose state needs no history still resolves", resolved.out)
    world.git(shallow, "fetch", "-q", "--unshallow")
    assert check(world, shallow, "--tree", "default").code == 0, "a full clone judges"


def test_ac72_check_never_writes(world):
    repo, rev = every_arm_commit(world)
    write_lf(repo / "docs/plan.md", PLAN + "Worktree DEC-99.\n")
    write_lf(repo / "docs/dec/unstaged.md", "# Unstaged\n")
    before = snapshot(world, repo)
    for argv in (("--tree", rev), ("--tree", "staged"), ("--tree", "worktree"), ("--tree", "default"),
                 ("--tree", "staged", "--changed"), ("--tree", "worktree", "--changed"), ("--tree", rev, "--changed"),
                 ("--json",)):
        result = check(world, repo, *argv)
        assert result.code in (0, 1), (argv, result.err)
        assert snapshot(world, repo) == before, f"check {' '.join(argv)} wrote"


def test_ac73_determinism(world):
    remote = world.seeded_remote(FORMS_REGISTRIES,
                                 {"docs/dec/DEC-3.md": DEC_DOC, "docs/spec/SPEC-1.md": SPEC_DOC,
                                  "docs/plan.md": PLAN.replace("DEC-3.d4.", "DEC-3.d4 and DEC-9.")})
    first = world.clone(remote, "one")
    assert world.tessr(first, "setup", "converge").code == 0
    second = world.root / "deeper" / "two"
    second.parent.mkdir()
    world.git(world.root, "clone", "-q", str(remote), str(second))
    assert world.tessr(second, "setup", "converge").code == 0
    outputs = []
    for repo in (first, second, first):
        if outputs:
            assert world.tessr(repo, "system", "index", "rebuild").code == 0
        outputs.append(check(world, repo, "--tree", "default", "--json").out)
    assert outputs[0] == outputs[1] == outputs[2], outputs
    assert json.loads(outputs[0])["errors"][0]["code"] == "E-CITE-UNKNOWN"


def cited_address(repo: Path, tree: str, location: str) -> str | None:
    path, line, column = location.rsplit(":", 2)
    data = run_bounded(["git", "show", f"{':' if tree == 'staged' else 'HEAD:'}{path}"], cwd=repo,
                       capture_output=True).stdout.decode("utf-8")
    text = data.splitlines()[int(line) - 1][int(column) - 1:]
    return re.match(r"[A-Z][A-Z0-9]*-[^\s,;!?()]*[^\s,;!?().]", text).group(0)


def node_bytes(world, repo: Path, tree: str, address: str) -> bytes | None:
    result = world.tessr(repo, "resolve", address, "--tree", tree, "--json")
    if result.code != 0 or "bytes" not in result.json():
        return None
    payload = result.json()
    spec = f":{payload['path']}" if tree == "staged" else f"HEAD:{payload['path']}"
    data = run_bounded(["git", "show", spec], cwd=repo, capture_output=True).stdout
    return data[payload["bytes"][0]:payload["bytes"][1]]


EDITS = [
    ("docs/plan.md", lambda text: text + "New DEC-60 citation.\n"),
    ("docs/plan.md", lambda text: text.replace("DEC-60", "DEC-3")),
    ("docs/spec/SPEC-1.md", lambda text: text.replace("### 5.1 Another", "### 5.1 Renamed")),
    ("docs/spec/SPEC-1.md", lambda text: text.replace("Spare body.", "Spare body, longer.")),
    ("docs/dec/DEC-3.md", lambda text: text.replace("## Context", "## Background")),
    ("docs/dec/DEC-3.md", lambda text: text.replace("## Background", "## Context")),
    ("docs/notes.md", lambda text: "Notes cite SPEC-1.4.2.D4 and DEC-3.nothing.\n"),
    ("docs/notes.md", lambda text: text + "And SPEC-1.9.\n"),
    ("docs/dec/DEC-3.md", lambda text: text.replace("We decide this.", "We decide that.")),
    ("docs/spec/SPEC-1.md", lambda text: text.replace("- D5. Second slot.", "- D5. Second slot, edited.")),
    ("docs/plan.md", lambda text: text.replace("SPEC-1.4.1", "SPEC-1.5.1")),
    ("docs/dec/fresh.md", lambda text: "# Fresh\n\nCites DEC-3.decision.\n"),
    ("docs/spec/SPEC-1.md", lambda text: text + "\n## 6 New\n\nNew body citing DEC-3.\n"),
    ("docs/plan.md", lambda text: text + "Cite SPEC-1.6 now.\n"),
    ("docs/dec/DEC-3.md", lambda text: text.replace("## Record {#d4}", "## Recorded {#d4}")),
    ("docs/notes.md", lambda text: text.replace("DEC-3.nothing", "DEC-3.context")),
    ("docs/spec/SPEC-1.md", lambda text: text.replace("## 6 New", "## 7 New")),
    ("docs/plan.md", lambda text: text.replace("SPEC-1.6", "SPEC-1.7")),
    ("docs/dec/fresh.md", lambda text: text + "And DEC-3.d4.\n"),
    ("docs/spec/SPEC-1.md", lambda text: text.replace("Intro.", "Intro, rewritten.")),
    ("docs/plan.md", lambda text: text.replace("DEC-77", "DEC-3")),
    ("docs/dec/DEC-3.md", lambda text: text + "\n## Appendix\n\nMore.\n"),
    ("docs/notes.md", lambda text: text + "See DEC-3.appendix.\n"),
    ("docs/spec/SPEC-1.md", lambda text: text.replace("### 4.2 Document form", "### 4.2 Forms of documents")),
    ("docs/dec/DEC-3.md", lambda text: text.replace("## Appendix", "## Annex")),
    ("docs/plan.md", lambda text: text + "Draft DEC-draft-abc123-9.\n"),
    ("docs/notes.md", lambda text: text.replace("DEC-3.appendix", "DEC-3.annex")),
    ("docs/spec/SPEC-1.md", lambda text: text.replace("The registry form names documents.", "Names come first.")),
    ("docs/dec/fresh.md", lambda text: text.replace("DEC-3.d4", "DEC-3.record")),
    ("docs/plan.md", lambda text: text.replace("DEC-draft-abc123-9", "DEC-3.annex")),
]


DEC_OWNER = """
[registries.dec.shape]

[[registries.dec.shape.fields]]
name = "Owner"
"""
"""A shape no decision of the sequence satisfies, so every staged check of a decision holds its C6 finding (AC-294)."""


def test_ac74_changed_is_the_full_verdict_restricted(world):
    repo, rev = every_arm_commit(world)
    world.git(repo, "checkout", "-q", "main")
    world.git(repo, "merge", "-q", "--no-ff", "-m", "land the defects branch", "defects")
    world.write_config(repo, FORMS_REGISTRIES + DEC_OWNER, remote="")
    write_lf(repo / "docs/dec/DEC-3.md", DEC_DOC)
    world.commit_all(repo, "restore the configuration and DEC-3")
    assert len(EDITS) == 30
    for step, (rel, edit) in enumerate(EDITS, start=1):
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        write_lf(path, edit(path.read_text("utf-8") if path.exists() else ""))
        world.git(repo, "add", "-A")
        full = check(world, repo, "--tree", "staged", "--json")
        changed = check(world, repo, "--tree", "staged", "--changed", "--json")
        files = set(world.git(repo, "diff", "--cached", "--name-only").split())
        expected = []
        for error in full.json()["errors"]:
            where = error["location"].split("#", 1)[0].split(":", 1)[0]
            if where in files:
                expected.append(error)
            elif error["code"].startswith("E-CITE-"):
                address = cited_address(repo, "staged", error["location"])
                if node_bytes(world, repo, "HEAD", address) != node_bytes(world, repo, "staged", address):
                    expected.append(error)
        assert changed.json()["errors"] == expected, (step, rel, changed.json()["errors"], expected)
        assert changed.code == (1 if expected else 0), (step, changed.out)
        if step % 3 == 0:
            world.git(repo, "commit", "-q", "-m", f"edits up to {step}")


HOOK_LINES = [hook_guard("pre-commit", INSTALL_LINE).encode("utf-8"), b"exec tessr system pre-commit"]
"""The lines after the note of the hook `tessr setup hooks` writes: the refusal of a commit when no `tessr` is on the
hook's PATH, then the gate (ADR-26.2.18)."""


def test_ac75_the_hook_judges_what_the_commit_records(world, tmp_path):
    repo = local_repo_with(world, {"docs/dec/DEC-3.md": DEC_DOC, "docs/spec/SPEC-1.md": SPEC_DOC})
    env = {**world.env, **shim(tmp_path)}
    installed = world.tessr(repo, "setup", "hooks", "--json")
    assert installed.code == 0 and [hook["changed"] for hook in installed.json()["hooks"]] == [True, True, True], \
        installed.out
    hook = repo / ".git/hooks/pre-commit"
    script = hook.read_bytes()
    assert os.name == "nt" or hook.stat().st_mode & stat.S_IXUSR, oct(hook.stat().st_mode)
    assert script.splitlines()[2:] == HOOK_LINES, script
    assert b"\r" not in script, f"the hook holds a CR byte, which its own reinstall refuses: {script!r}"
    again = world.tessr(repo, "setup", "hooks", "--json")
    assert again.code == 0 and [hook["changed"] for hook in again.json()["hooks"]] == [False, False, False] \
        and hook.read_bytes() == script, again.out

    def commit(*argv: str) -> subprocess.CompletedProcess:
        return run_bounded(["git", "commit", "-q", "-m", "attempt", *argv], cwd=repo, env=env,
                           capture_output=True, encoding="utf-8")

    write_lf(repo / "docs/plan.md", "Cites DEC-41, never allocated.\n")
    world.git(repo, "add", "docs/plan.md")
    refused = commit()
    assert refused.returncode != 0 and "error[E-CITE-UNKNOWN]: docs/plan.md:1:7" in refused.stderr, refused.stderr
    world.git(repo, "reset", "-q", "docs/plan.md")
    write_lf(repo / "notes.md", "Clean notes citing DEC-3.\n")
    world.git(repo, "add", "notes.md")
    accepted = commit()
    assert accepted.returncode == 0, accepted.stderr
    write_lf(repo / "clean.md", "Also clean.\n")
    world.git(repo, "add", "clean.md")
    world.git(repo, "add", "docs/plan.md")
    only_clean = commit("--", "clean.md")
    assert only_clean.returncode == 0, f"git commit -- <clean path> judged the shared index: {only_clean.stderr}"
    only_defective = commit("--", "docs/plan.md")
    assert only_defective.returncode != 0 and "E-CITE-UNKNOWN" in only_defective.stderr, only_defective.stderr
    write_lf(hook, "#!/bin/sh\necho foreign\n")
    foreign = hook.read_bytes()
    kept = world.tessr(repo, "setup", "hooks", "--json")
    assert kept.code == 0 and kept.json()["foreign"] == [".git/hooks/pre-commit"], kept.out
    assert hook.read_bytes() == foreign


def test_ac291_the_hook_names_no_command_but_the_one_it_runs_and_replaces_an_earlier_builds(world):
    """The hook `tessr setup hooks` writes is four lines, its second a note naming no command, its third the refusal of a
    commit when no `tessr` is on the hook's PATH (`HOOK_LINES`); a hook an earlier build
    wrote, its second line beginning `# Tessera pre-commit hook` too, is replaced by it; any other is kept, and named
    under `foreign` unless it runs the gate (ADR-26.2.18)."""
    from tessr import product_version
    repo = local_repo_with(world, {"docs/dec/DEC-3.md": DEC_DOC})
    hook = repo / ".git/hooks/pre-commit"
    hook.parent.mkdir(parents=True, exist_ok=True)
    write_lf(hook, "#!/bin/sh\n# Tessera pre-commit hook, written by tessr hooks install (tessr 0.1.0); edits are "
                   "replaced.\nexec tessr hooks run\n")
    installed = world.tessr(repo, "setup", "hooks", "--json")
    assert (installed.code, installed.json()["hooks"][0]["changed"]) == (0, True), installed.out
    assert hook.read_bytes().splitlines() == [
        b"#!/bin/sh", f"# Tessera pre-commit hook (tessr {product_version()}); edits are replaced.".encode("utf-8"),
        *HOOK_LINES], hook.read_bytes()
    write_lf(hook, "#!/bin/sh\n# Tessera-ish hook of someone else\nexec true\n")
    foreign = hook.read_bytes()
    kept = world.tessr(repo, "setup", "hooks", "--json")
    assert (kept.code, kept.json()["foreign"], hook.read_bytes()) == (0, [".git/hooks/pre-commit"], foreign), kept.out


def test_the_hooks_adoption_exits_2_where_the_remote_does_not_answer(world):
    """UGD-20: the hook's adoption needs the remote in Remote mode. Where it does not answer, the hook's
    command prints `E-ALLOC-REMOTE` and exits with that code's own exit, 2, as every other command does: it could not
    run, which is not the 1 of a refused commit. No Ledger head moves."""
    remote = world.seeded_remote(FORMS_REGISTRIES + "\n[policy]\nadopt_on_commit = true\n")
    clone = world.clone(remote, "clone")
    assert world.tessr(clone, "setup", "converge").code == 0
    write_lf(clone / "docs/dec/later.md", "# Decided later\n")
    world.git(clone, "add", "docs/dec/later.md")
    heads = world.remote_refs(remote)
    with offline(world, clone):
        hooked = world.tessr(clone, "system", "pre-commit")
    assert hooked.code == 2 and hooked.err.startswith("tessr: error[E-ALLOC-REMOTE]: origin: "), \
        f"exit {hooked.code}\nstdout: {hooked.out}\nstderr: {hooked.err}"
    assert world.remote_refs(remote) == heads, "a hook that could not reach the remote moved a ledger head"


def test_ac75_adopt_on_commit_is_the_default_branch_policy(world, tmp_path):
    """(Extended after items 1-2.) The hook is byte-identical with the policy on and off; with the policy true on
    the default branch, a commit staging an unregistered file succeeds and the file has a ledger row; with the
    policy true only in the staged configuration, the commit is refused and no ledger head moves."""
    repo = local_repo_with(world, {"docs/dec/DEC-3.md": DEC_DOC, "docs/spec/SPEC-1.md": SPEC_DOC})
    env = {**world.env, **shim(tmp_path)}
    assert world.tessr(repo, "setup", "hooks").code == 0
    hook = repo / ".git/hooks/pre-commit"
    script = hook.read_bytes()
    assert script.splitlines()[2:] == HOOK_LINES, script

    def commit() -> subprocess.CompletedProcess:
        return run_bounded(["git", "commit", "-q", "-m", "attempt"], cwd=repo, env=env, capture_output=True, encoding="utf-8")

    def heads() -> str:
        return world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/")

    policy = FORMS_REGISTRIES + "\n[policy]\nadopt_on_commit = true\n"
    world.write_config(repo, policy, remote="")
    write_lf(repo / "docs/dec/later.md", "# Decided later\n")
    world.git(repo, "add", ".tessera/registries.toml", "docs/dec/later.md")
    before = heads()
    refused = commit()
    assert refused.returncode != 0 and "error[E-ENTRY-UNREGISTERED]: docs/dec/later.md" in refused.stderr, \
        refused.stderr
    assert heads() == before, "a policy granted only by the staged configuration moved a ledger head"
    world.git(repo, "reset", "-q", "docs/dec/later.md")
    landed = commit()
    assert landed.returncode == 0, f"committing the policy alone: {landed.stderr}"
    assert [hook["changed"] for hook in world.tessr(repo, "setup", "hooks", "--json").json()["hooks"]] == [False, False, False]
    assert hook.read_bytes() == script, "the hook script depends on the policy"
    world.git(repo, "add", "docs/dec/later.md")
    adopted = commit()
    assert adopted.returncode == 0, f"policy on the default branch, an unregistered file staged: {adopted.stderr}"
    rows = world.ledger_file(repo, "refs/tessera/alloc/dec", "entries") or ""
    assert any(line.split("\t")[2] == "later.md" for line in rows.splitlines()), rows
    assert world.tessr(repo, "check", "--tree", "HEAD").code == 0


def run_hook(repo: Path, env: dict[str, str]) -> subprocess.CompletedProcess:
    """The pre-commit hook run by hand through git's shell, its two streams kept apart."""
    return run_bounded([git_shell("sh"), str(repo / ".git/hooks/pre-commit")], cwd=repo, env=env, capture_output=True,
                       encoding="utf-8")


def check_by_hand(repo: Path, env: dict[str, str]) -> subprocess.CompletedProcess:
    """`tessr check --tree staged --changed` run by hand, its standard output and standard error as one stream."""
    return run_bounded([sys.executable, "-m", "tessr", "check", "--tree", "staged", "--changed"], cwd=repo, env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8")


def test_ac75_the_hook_is_silent_on_a_pass(world, tmp_path):
    """(Amended 2026-10-28.) With the policy absent a passing hooked commit prints no byte; a refused one prints
    check's full output, as by hand but for its trailing newlines, which become one, with check's exit code, 1 for a
    finding and 2 when it cannot judge; with the policy true, a pass prints the adoption's line and not check's."""
    repo = local_repo_with(world, {"docs/dec/DEC-3.md": DEC_DOC, "docs/spec/SPEC-1.md": SPEC_DOC})
    env = {**world.env, **shim(tmp_path)}
    assert world.tessr(repo, "setup", "hooks").code == 0

    def commit() -> subprocess.CompletedProcess:
        return run_bounded(["git", "commit", "-q", "-m", "attempt"], cwd=repo, env=env, capture_output=True,
                           encoding="utf-8")

    write_lf(repo / "notes.md", "Clean notes citing DEC-3.\n")
    world.git(repo, "add", "notes.md")
    hooked = run_hook(repo, env)
    assert (hooked.returncode, hooked.stdout, hooked.stderr) == (0, "", ""), \
        f"a passing hook: exit {hooked.returncode}, out {hooked.stdout!r}, err {hooked.stderr!r}"
    landed = commit()
    assert (landed.returncode, landed.stdout, landed.stderr) == (0, "", ""), \
        f"a passing hooked commit: exit {landed.returncode}, out {landed.stdout!r}, err {landed.stderr!r}"

    write_lf(repo / "docs/plan.md", "Cites DEC-41, never allocated.\n")
    world.git(repo, "add", "docs/plan.md")
    by_hand = check_by_hand(repo, env)
    assert by_hand.returncode == 1 and "error[E-CITE-UNKNOWN]: docs/plan.md:1:7" in by_hand.stdout, by_hand.stdout
    assert "stamp: " in by_hand.stdout and "  next: " in by_hand.stdout, by_hand.stdout
    expected = by_hand.stdout.rstrip("\n") + "\n"
    hooked = run_hook(repo, env)
    assert (hooked.returncode, hooked.stdout, hooked.stderr) == (1, expected, ""), \
        f"a refusing hook: exit {hooked.returncode}, out {hooked.stdout!r}, err {hooked.stderr!r}; expected {expected!r}"
    refused = commit()
    assert (refused.returncode, refused.stdout, refused.stderr) == (1, "", expected), \
        f"a refused hooked commit: exit {refused.returncode}, out {refused.stdout!r}, err {refused.stderr!r}"
    world.git(repo, "reset", "-q", "docs/plan.md")

    policy = FORMS_REGISTRIES + "\n[policy]\nadopt_on_commit = true\n"
    world.write_config(repo, policy, remote="")
    world.git(repo, "add", ".tessera/registries.toml")
    assert commit().returncode == 0, "committing the policy alone"
    write_lf(repo / "docs/dec/later.md", "# Decided later\n")
    world.git(repo, "add", "docs/dec/later.md")
    adopted = commit()
    assert adopted.returncode == 0 and adopted.stdout == "", adopted
    printed = adopted.stderr.splitlines()
    assert printed and not any(line.startswith("coordinate: ") for line in printed), \
        f"a passing hooked commit with the policy true printed check's output: {printed}"
    assert world.tessr(repo, "check", "--tree", "HEAD").code == 0
    assert any(line.split("\t")[2] == "later.md"
               for line in (world.ledger_file(repo, "refs/tessera/alloc/dec", "entries") or "").splitlines())


def test_ac75_the_hook_exits_2_when_check_cannot_judge(world, tmp_path):
    remote = world.seeded_remote(FORMS_REGISTRIES,
                                 {"docs/dec/DEC-3.md": DEC_DOC})
    seeded = world.clone(remote, "seeded")
    assert world.tessr(seeded, "setup", "converge").code == 0
    fresh = world.clone(remote, "fresh")
    env = {**world.env, **shim(tmp_path)}
    assert world.tessr(fresh, "setup", "hooks").code == 0
    world.git(fresh, "remote", "set-url", "origin", str(tmp_path / "gone.git"))  # the hook's one fetch fails (RUL-187)
    write_lf(fresh / "notes.md", "Notes.\n")
    world.git(fresh, "add", "notes.md")
    by_hand = check_by_hand(fresh, env)
    assert by_hand.returncode == 2 and "error[E-CHECK-LEDGER]" in by_hand.stdout, by_hand.stdout
    hooked = run_hook(fresh, env)
    assert (hooked.returncode, hooked.stdout, hooked.stderr) == (2, by_hand.stdout.rstrip("\n") + "\n", ""), \
        f"a hook whose check cannot judge: exit {hooked.returncode}, out {hooked.stdout!r}, err {hooked.stderr!r}"


FOREIGN_HOOK = "#!/bin/sh\necho a hook manager ran first\ntessr system pre-commit || exit $?\necho and went on after it\n"
"""A hook Tessera did not write, calling `tessr system pre-commit` as husky or lefthook do, with lines of its own around it."""


def both_hooks(repo: Path, tmp_path: Path) -> tuple[Path, Path]:
    """The installed pre-commit hook and a foreign one, `FOREIGN_HOOK`, outside `.git/hooks`."""
    foreign = tmp_path / "foreign-pre-commit"
    write_lf(foreign, FOREIGN_HOOK)
    return repo / ".git/hooks/pre-commit", foreign


def run_script(repo: Path, script: Path, env: dict[str, str]) -> tuple[int, str, str]:
    proc = run_bounded([git_shell("sh"), str(script)], cwd=repo, env=env, capture_output=True, encoding="utf-8")
    return proc.returncode, proc.stdout, proc.stderr


def as_foreign_prints(installed: tuple[int, str, str]) -> tuple[int, str, str]:
    """What `FOREIGN_HOOK` prints when `tessr system pre-commit` prints `installed`: its own first line, then the run's bytes,
    then, on a pass alone, its own last line; its exit code the run's."""
    code, out, err = installed
    return code, "a hook manager ran first\n" + out + ("and went on after it\n" if code == 0 else ""), err


def test_ac75_hooks_run_from_a_foreign_hook_prints_and_exits_as_the_installed_hook_does(world, tmp_path):
    """On the same staged trees, a pass, a pass holding a draft (its notice the only lines printed) and a refusal:
    the installed hook, `exec tessr system pre-commit`, and a foreign hook calling `tessr system pre-commit || exit $?` print the same
    bytes on each stream and exit with the same code."""
    repo = local_repo_with(world, {"docs/dec/DEC-3.md": DEC_DOC, "docs/spec/SPEC-1.md": SPEC_DOC})
    env = {**world.env, **shim(tmp_path)}
    assert world.tessr(repo, "setup", "hooks").code == 0
    installed, foreign = both_hooks(repo, tmp_path)
    world.git(repo, "checkout", "-q", "-b", "drafts")
    seen = []
    for step in ("pass", "draft", "refusal"):
        if step == "pass":
            write_lf(repo / "notes.md", "Clean notes citing DEC-3.\n")
        elif step == "draft":
            assert world.tessr(repo, "mint", "dec", "Cache", "--provisional").code == 0
        else:
            write_lf(repo / "docs/plan.md", "Cites DEC-41, never allocated.\n")
        world.git(repo, "add", "-A")
        hooked = run_script(repo, installed, env)
        assert run_script(repo, foreign, env) == as_foreign_prints(hooked), (step, hooked)
        seen.append(hooked)
    passed, drafted, refused = seen
    assert passed == (0, "", ""), passed
    by_hand = check_by_hand(repo, env)
    world.git(repo, "rm", "-q", "--cached", "docs/plan.md")
    noticed = check_by_hand(repo, env).stdout.splitlines()
    at = next(index for index, line in enumerate(noticed) if line.startswith("tessr: notice[draft]"))
    assert drafted == (0, "\n".join(noticed[at:at + 2]) + "\n", ""), (drafted, noticed)
    assert refused == (1, by_hand.stdout.rstrip("\n") + "\n", ""), (refused, by_hand.stdout)


def test_ac75_hooks_run_from_a_foreign_hook_exits_2_when_check_cannot_judge(world, tmp_path):
    remote = world.seeded_remote(FORMS_REGISTRIES, {"docs/dec/DEC-3.md": DEC_DOC})
    assert world.tessr(world.clone(remote, "seeded"), "setup", "converge").code == 0
    fresh = world.clone(remote, "fresh")
    env = {**world.env, **shim(tmp_path)}
    assert world.tessr(fresh, "setup", "hooks").code == 0
    world.git(fresh, "remote", "set-url", "origin", str(tmp_path / "gone.git"))  # the hook's one fetch fails (RUL-187)
    installed, foreign = both_hooks(fresh, tmp_path)
    write_lf(fresh / "notes.md", "Notes.\n")
    world.git(fresh, "add", "notes.md")
    hooked = run_script(fresh, installed, env)
    assert hooked[0] == 2 and "error[E-CHECK-LEDGER]" in hooked[1], hooked
    assert run_script(fresh, foreign, env) == as_foreign_prints(hooked), hooked


def test_ac76_no_ledger_no_verdict(world):
    """Offline, a clone holding no ledger gets no verdict, and the refresh as its `next:`; online, the lazy fetch
    brings the ledgers and the verdict is given against them, the stamp saying so (ADR-26.2.8)."""
    remote = world.seeded_remote(FORMS_REGISTRIES,
                                 {"docs/dec/DEC-3.md": DEC_DOC})
    seeded = world.clone(remote, "seeded")
    assert world.tessr(seeded, "setup", "converge").code == 0
    fresh = world.clone(remote, "fresh")
    with offline(world, fresh):
        result = check(world, fresh, "--tree", "default")
    assert result.code == 2, result.err
    assert located(result) == [("E-CHECK-LEDGER", "refs/tessera/alloc/dec"),
                               ("E-CHECK-LEDGER", "refs/tessera/alloc/spec")], result.err
    assert f"  next: {NEXT_FETCH}" in result.err.splitlines(), result.err
    fetched = check(world, fresh, "--verbose", "--tree", "default")
    assert (fetched.code, fetched.err, stamp_block(fetched.out).fetched) == (0, "", "fetched by this run"), \
        fetched.out + fetched.err


# -- an absent ledger with nothing to judge (RUL-99) ------------------------------------------------------

ABSENT_REGISTRIES = """\
schema = 15

[project]
name = "absent"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""
NOTES_DECLARATION = """
[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
FETCH = "+refs/tessera/alloc/*:refs/tessera/fetched/origin/*"


def test_an_absent_ledger_with_nothing_to_judge_is_its_empty_initialisation(world):
    remote = world.seeded_remote(ABSENT_REGISTRIES, {"docs/dec/DEC-1.md": "# DEC-1 — First\n\nBody.\n"})
    seeded = world.clone(remote, "seeded")
    assert world.tessr(seeded, "setup", "converge").code == 0
    world.write_config(seeded, ABSENT_REGISTRIES + NOTES_DECLARATION)
    world.commit_all(seeded, "declare notes")
    world.git(seeded, "push", "-q", "origin", "main")
    assert "refs/tessera/alloc/notes" not in world.remote_refs(remote)

    unfetched = world.clone(remote, "unfetched")
    with offline(world, unfetched):
        refused = check(world, unfetched, "--tree", "default")
    assert (refused.code, located(refused)) == (2, [("E-CHECK-LEDGER", "refs/tessera/alloc/dec"),
                                                    ("E-CHECK-LEDGER", "refs/tessera/alloc/notes")]), refused.err

    clone = world.clone(remote, "clone")
    world.git(clone, "fetch", "-q", "origin", FETCH)
    empty = check(world, clone, "--tree", "default", "--verbose")
    assert (empty.code, empty.err) == (0, ""), empty.err
    assert "notes absent, judged as its initialisation: counter 0, adopted none" in empty.out, empty.out
    assert check(world, clone, "--tree", "default", "--json").json()["ledgers"]["notes"] is None

    def committed(files: dict[str, str], what: str):
        for rel, text in files.items():
            (clone / rel).parent.mkdir(parents=True, exist_ok=True)
            write_lf(clone / rel, text)
        world.commit_all(clone, what)
        world.git(clone, "update-ref", "refs/remotes/origin/main", "HEAD")
        result = check(world, clone, "--tree", "default", "--verbose")
        world.git(clone, "reset", "-q", "--hard", "HEAD^")
        world.git(clone, "update-ref", "refs/remotes/origin/main", "HEAD")
        return result

    judged = committed({"docs/notes/NOTE-1.md": "# NOTE-1 — A note\n\nBody.\n"}, "an entry file of notes")
    assert (judged.code, judged.err) == (0, ""), judged.err
    assert "notes absent, judged as its initialisation: counter 1, adopted NOTE-1" in judged.out, judged.out
    refused = committed({"docs/dec/DEC-1.md": "# DEC-1 — First\n\nSee NOTE-2.\n"}, "a citation of a notes id")
    assert (refused.code, located(refused)) == (2, [("E-CHECK-LEDGER", "refs/tessera/alloc/notes")]), \
        f"a citation of a notes id: exit {refused.code}\n{refused.err}"
    assert check(world, clone, "--tree", "default").code == 0

    minted = world.tessr(clone, "mint", "notes", "First note", "--json")
    assert (minted.code, minted.json()["id"]) == (0, "NOTE-1"), minted.out + minted.err
    head = world.remote_refs(remote)["refs/tessera/alloc/notes"]
    read = check(world, clone, "--tree", "default", "--json").json()
    assert read["ledgers"]["notes"] == head, read["ledgers"]


# -- AC-134: an absent ledger judged as its initialisation ------------------------------------------

FLOORS = "+refs/tessera/floor/*:refs/tessera/fetched-floor/origin/*"
NOTE_DOC = "# NOTE-{n} — Note {n}\n\nBody of note {n}.\n"
PROJECTED = "absent, judged as its initialisation: counter 3, adopted NOTE-1, NOTE-3"


def raw_ledger(world, repo: Path, files: dict[str, str]) -> str:
    """A root commit of `files`, written with git's plumbing alone (a ledger or a floor, independent of the code
    under test)."""
    lines = []
    for name in sorted(files):
        blob = run_bounded(["git", "hash-object", "-w", "--stdin"], cwd=repo, env=world.env, check=True,
                           input=files[name].encode("utf-8"), capture_output=True).stdout.decode().strip()
        lines.append(f"100644 blob {blob}\t{name}\n")
    tree = run_bounded(["git", "mktree"], cwd=repo, env=world.env, check=True, input="".join(lines).encode(),
                       capture_output=True).stdout.decode().strip()
    env = {**world.env, "GIT_AUTHOR_DATE": "@0 +0000", "GIT_COMMITTER_DATE": "@0 +0000"}
    return run_bounded(["git", "commit-tree", tree, "-m", "fixture\n"], cwd=repo, env=env, check=True,
                       capture_output=True).stdout.decode().strip()


def declared_notes(world, notes: str = NOTES_DECLARATION, files: dict[str, str] | None = None):
    """AC-134's fixture: a remote whose default branch declares `dec` (its ledger on the remote) and has just
    declared `notes` over `files` (by default NOTE-1 and NOTE-3, and DEC-1 citing NOTE-3), with no `notes`
    ledger; the clone `clone`, whose last fetch brought the ledgers and the floors."""
    remote = world.seeded_remote(ABSENT_REGISTRIES, {"docs/dec/DEC-1.md": "# DEC-1 — First\n\nBody.\n"})
    seeded = world.clone(remote, "seeded")
    assert world.tessr(seeded, "setup", "converge").code == 0
    world.write_config(seeded, ABSENT_REGISTRIES + notes)
    chosen = files if files is not None else {
        "docs/notes/NOTE-1.md": NOTE_DOC.format(n=1), "docs/notes/NOTE-3.md": NOTE_DOC.format(n=3),
        "docs/dec/DEC-1.md": "# DEC-1 — First\n\nBody, after NOTE-3.\n"}
    for rel, text in chosen.items():
        (seeded / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(seeded / rel, text)
    world.commit_all(seeded, "declare notes")
    world.git(seeded, "push", "-q", "origin", "main")
    world.tessr(seeded, "system", "engine", "stop")
    assert "refs/tessera/alloc/notes" not in world.remote_refs(remote)
    clone = world.clone(remote, "clone")
    world.git(clone, "fetch", "-q", "origin", FETCH, FLOORS)
    return remote, clone


UNDECIDED_FLOOR = ("refs/tessera/fetched-floor/origin/NOTE",
                   {"prefix": "NOTE\n", "counter": "3\n", "purged": "gone\t" + "1" * 40 + "\t3\t" + "2" * 40 + "\n"})
UNDECIDED_PREFIX = ("refs/tessera/fetched/origin/old", {
    "counter": "2\n", "registry": "old\n", "prefixes": "NOTE\n",
    "entries": "1\tretired\tNOTE-1.md\t" + "2" * 40 + "\n2\tretired\tNOTE-2.md\t" + "2" * 40 + "\n",
    "granted": "1\t2026-01-01\n2\t2026-01-01\n"})
FLOOR_NEXT = ("rename docs/notes/NOTE-1.md to a name stating no number and land it, then converge and adopt the renamed "
              "file: tessr setup converge && tessr adopt <renamed file> --plan")
"""The floor's `next:` (AC-134, decided 2026-11-11): the first file stating a number at or below the floor."""
DUPLICATE_NEXT = ("if both are records, rename one to a name stating no number: git mv docs/notes/NOTE-1-first.md "
                  "<new path>; if one is not: exclude it in registries.notes.storage.exclude")
"""`E-CONVERGE-DUPLICATE`'s own `next:`."""
PREFIX_NEXT = ("if it is that registry: declare it again in [registries.old]; if nothing cites that ledger's ids: tessr "
               "ledger purge old --plan; if something does: choose another prefix")
"""`E-CONVERGE-PREFIX`'s own `next:` for a prefix a withdrawn Ledger records."""


def test_ac134_an_absent_ledger_is_judged_as_its_initialisation(world):
    remote, clone = declared_notes(world)
    judged = check(world, clone, "--verbose", "--tree", "default")
    assert (judged.code, judged.err) == (0, ""), judged.err
    assert stamp_block(judged.out).ledgers["notes"] == PROJECTED, judged.out
    body = check(world, clone, "--tree", "default", "--json").json()
    projected = body["projected"]["notes"]
    assert body["ledgers"]["notes"] is None and body["ledgers"]["dec"] is not None, body["ledgers"]
    assert (projected["counter"], projected["adopted"]) == (3, ["NOTE-1", "NOTE-3"]), projected
    assert list(body["projected"]) == ["notes"], body["projected"]
    for argv in (("--tree", "staged"), ("--tree", "default", "--changed"), ("--tree", "staged", "--changed")):
        other = check(world, clone, *argv, "--json")
        assert (other.code, other.json()["projected"]) == (0, body["projected"]), (argv, other.out)
    resolved = world.tessr(clone, "resolve", "NOTE-3", "--tree", "default", "--json")
    assert resolved.code == 0 and resolved.json()["path"] == "docs/notes/NOTE-3.md", resolved.out + resolved.err
    assert resolved.json()["state"] == "bound", resolved.out
    brief = world.tessr(clone, "brief", "NOTE-3", "--json")
    assert brief.code == 0 and brief.json()["node"]["title"] == "Note 3", brief.out + brief.err

    from support.lsp import Session
    session = Session(world, clone)
    line = (clone / "docs/dec/DEC-1.md").read_text("utf-8").split("\n")[2]
    hover = session.request("textDocument/hover", session.at("docs/dec/DEC-1.md", 2, line.index("NOTE-3") + 1))
    assert hover is not None and hover["contents"]["value"].startswith("**NOTE-3** · Note 3"), hover
    assert "docs/notes/NOTE-3.md" in hover["contents"]["value"], hover
    session.close()

    def undecided(change, what: str, found: str, next_: str) -> None:
        """`change` makes the landed tree undecided by one item: its `found` names the item and its `next:` follows
        it (AC-134, amended 2026-11-11), never `correct the judged tree, then tessr setup converge`. Offline: a lazy
        fetch would replace the refs `change` wrote into the view with the remote's (ADR-26.2.8)."""
        undo = change()
        with offline(world, clone):
            result = check(world, clone, "--tree", "default", "--json")
            text = check(world, clone, "--verbose", "--tree", "default")
        payload = result.json()
        errors = [(error["code"], error["location"]) for error in payload["errors"]]
        assert (result.code, errors) == (2, [("E-CHECK-LEDGER", "refs/tessera/alloc/notes")]), \
            f"{what}: exit {result.code}, {payload['errors']}"
        assert found in payload["errors"][0]["found"], f"{what}: found {payload['errors'][0]['found']!r}"
        assert payload["errors"][0]["next"] == next_, f"{what}: {payload['errors'][0]}"
        assert "projected" not in payload, payload
        assert stamp_block(text.out).ledgers["notes"] == "absent" and "judged as its initialisation" not in text.out, \
            text.out
        undo()

    def committed(files: dict[str, str | None]):
        def change():
            for rel, text in files.items():
                if text is None:
                    (clone / rel).unlink()
                else:
                    (clone / rel).parent.mkdir(parents=True, exist_ok=True)
                    write_lf(clone / rel, text)
            world.commit_all(clone, "a change")
            world.git(clone, "update-ref", "refs/remotes/origin/main", "HEAD")

            def undo():
                world.git(clone, "reset", "-q", "--hard", "HEAD^")
                world.git(clone, "update-ref", "refs/remotes/origin/main", "HEAD")
            return undo
        return change

    def ref(name: str, files: dict[str, str]):
        """A ref written into the view by hand: a command that reads it records it as a head this clone saw (ADR-2.2,
        the High-water mark's rule 2), so undoing it drops that mark too, once the engine's queue has moved it."""
        def change():
            world.git(clone, "update-ref", name, raw_ledger(world, clone, files))

            def undo():
                world.git(clone, "update-ref", "-d", name)
                world.tessr(clone, "system", "engine", "stop")
                marks = clone / ".git/tessera/high-water.json"
                held = json.loads(marks.read_text("utf-8"))
                held.pop(name.rsplit("/", 1)[1], None)
                write_lf(marks, json.dumps(held))
            return undo
        return change

    undecided(committed({"docs/dec/DEC-1.md": "# DEC-1 — First\n\nBody, after NOTE-3 and NOTE-2.\n"}),
              "a citation of NOTE-2", "NOTE-2",
              "NOTE-2 is no number the initialisation adopts: converge, then check again: tessr setup converge && "
              "tessr check")
    undecided(committed({"docs/notes/draft.md": "# A draft\n\nNo number.\n"}), "an unnumbered file",
              "docs/notes/draft.md", "tessr setup converge && tessr adopt docs/notes/draft.md --plan")
    undecided(ref(*UNDECIDED_FLOOR), "a floor at 3", "E-ADOPT-FLOOR", FLOOR_NEXT)
    undecided(ref(*UNDECIDED_PREFIX), "an undeclared ledger recording NOTE", "E-CONVERGE-PREFIX", PREFIX_NEXT)

    emptied = committed({"docs/notes/NOTE-1.md": None, "docs/notes/NOTE-3.md": None,
                         "docs/dec/DEC-1.md": "# DEC-1 — First\n\nBody.\n"})
    undo = emptied()
    # The files leave a folder whose first-parent history stated them: the initialisation records them removed
    # (ADR-5.2). A folder that never held one reads `counter 0, adopted none`
    # (test_an_absent_ledger_with_nothing_to_judge_is_its_empty_initialisation).
    empty = check(world, clone, "--verbose", "--tree", "default")
    assert empty.code == 0 and stamp_block(empty.out).ledgers["notes"] == \
        "absent, judged as its initialisation: counter 3, adopted none, removed NOTE-1, NOTE-3", empty.out + empty.err
    undo()

    unfetched = world.clone(remote, "unfetched")
    with offline(world, unfetched):
        refused = check(world, unfetched, "--tree", "default", "--json")
    errors = refused.json()["errors"]
    assert (refused.code, [(error["code"], error["location"]) for error in errors]) == (
        2, [("E-CHECK-LEDGER", "refs/tessera/alloc/dec"), ("E-CHECK-LEDGER", "refs/tessera/alloc/notes")]), errors
    assert [error["next"] for error in errors] == [NEXT_FETCH] * 2, errors

    converged = world.tessr(clone, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    assert world.remote_refs(remote)["refs/tessera/alloc/notes"] == projected["commit"], (
        world.remote_refs(remote), projected)


def test_ac134_a_duplicate_number_is_not_decided(world):
    """A second file stating the number 1 (the duplicate): a file-name template with a title, under which two files
    can state one number (the default template names exactly one file per number)."""
    notes = NOTES_DECLARATION + 'file_name = "{PREFIX}-{n}-{title}.md"\n'
    _, clone = declared_notes(world, notes, {"docs/notes/NOTE-1-first.md": NOTE_DOC.format(n=1),
                                               "docs/notes/NOTE-1-again.md": NOTE_DOC.format(n=1)})
    result = check(world, clone, "--tree", "default", "--json")
    errors = result.json()["errors"]
    assert (result.code, [(error["code"], error["location"]) for error in errors]) == (
        2, [("E-CHECK-LEDGER", "refs/tessera/alloc/notes")]), errors
    assert "E-CONVERGE-DUPLICATE" in errors[0]["found"], errors[0]
    assert errors[0]["next"] == DUPLICATE_NEXT, errors[0]


def test_ac134_unnumbered_rows_of_a_landed_file_registry_name_converge_then_adopt(world):
    """AC-134 (decided 2026-11-11): a File registry `chores` landed over two unnumbered rows, its Ledger absent: the
    initialisation adopts no row, and the `next:` converges, then adopts the file."""
    _, clone = declared_notes(world, CHORES_DECLARATION, {
        "docs/chores.md": "# Chores\n\n## Water the plants\n\nWeekly.\n\n## Feed the cat\n\nDaily.\n"})
    result = check(world, clone, "--tree", "default", "--json")
    errors = result.json()["errors"]
    assert (result.code, [(error["code"], error["location"]) for error in errors]) == (
        2, [("E-CHECK-LEDGER", "refs/tessera/alloc/chores")]), errors
    assert errors[0]["next"] == "tessr setup converge && tessr adopt docs/chores.md --plan", errors[0]


def commit_through_hook(world, clone: Path, tmp_path: Path, message: str) -> tuple[int, str]:
    """`git commit` through the hook `tessr setup hooks` wrote: its exit and its output, the hook's included."""
    proc = run_bounded(["git", "commit", "-q", "-m", message], cwd=clone, env={**world.env, **shim(tmp_path)},
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8")
    return proc.returncode, proc.stdout


def test_ac134_the_hook_names_each_undecided_items_next(world, tmp_path):
    """AC-134 through the commit hook, which runs `check --tree staged --changed`: each undecided item of the landed
    declaration refuses the commit with that item's own `next:`, never `correct the judged tree`."""
    _, clone = declared_notes(world)
    assert world.tessr(clone, "setup", "hooks").code == 0

    def refused(what: str, next_: str) -> None:
        code, out = commit_through_hook(world, clone, tmp_path, what)
        assert code != 0 and "error[E-CHECK-LEDGER]: refs/tessera/alloc/notes: " in out, f"{what}: {out}"
        assert f"  next: {next_}\n" in out and "correct the judged tree" not in out, f"{what}: {out}"
        world.git(clone, "reset", "-q", "--hard", "HEAD")

    write_lf(clone / "docs/dec/DEC-1.md", "# DEC-1 — First\n\nBody, after NOTE-3 and NOTE-2.\n")
    world.git(clone, "add", "-A")
    refused("a citation of NOTE-2", "NOTE-2 is no number the initialisation adopts: converge, then check again: "
            "tessr setup converge && tessr check")
    write_lf(clone / "docs/notes/draft.md", "# A draft\n\nNo number.\n")
    world.git(clone, "add", "-A")
    refused("an unnumbered file", "tessr setup converge && tessr adopt docs/notes/draft.md --plan")
    for (name, files), what, next_ in ((UNDECIDED_FLOOR, "a floor at 3", FLOOR_NEXT),
                                       (UNDECIDED_PREFIX, "an undeclared ledger recording NOTE", PREFIX_NEXT)):
        world.git(clone, "update-ref", name, raw_ledger(world, clone, files))
        write_lf(clone / "docs/dec/DEC-1.md", "# DEC-1 — First\n\nBody, after NOTE-3, edited.\n")
        world.git(clone, "add", "-A")
        refused(what, next_)
        world.git(clone, "update-ref", "-d", name)


# -- AC-135: a declaring commit is judged by its own configuration (UGD-7.1) ----------------------------------

DEC_FORM = """
[registries.dec.document]
kind = "markdown"

[[registries.dec.document.labels]]
on = "heading"
shape = "number"
syntax = "{label} "
"""


CHORES_DECLARATION = """
[registries.chores]
prefix = "CHORE"
title = "Chores"
counter_start = 1

[registries.chores.storage]
kind = "file"
path = "docs/chores.md"

[registries.chores.rows]
on = "heading"
level = 2
"""


def declaring_commit(world, clone: Path, registries: str, files: dict[str, str]) -> str:
    """Commit, on the clone's branch and never on the default branch, the configuration `registries` and `files`;
    its sha."""
    world.write_config(clone, registries)
    for rel, text in files.items():
        (clone / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(clone / rel, text)
    return world.commit_all(clone, "declare notes")


def test_ac135_a_declaring_commit_is_judged_by_its_own_configuration(world):
    remote = world.seeded_remote(ABSENT_REGISTRIES, {"docs/dec/DEC-1.md": "# DEC-1 — First\n\nBody.\n"})
    seeded = world.clone(remote, "seeded")
    assert world.tessr(seeded, "setup", "converge").code == 0
    world.tessr(seeded, "system", "engine", "stop")
    clone = world.clone(remote, "clone")
    world.git(clone, "fetch", "-q", "origin", FETCH, FLOORS)
    base = world.git(clone, "rev-parse", "HEAD")
    note = {"docs/notes/NOTE-1.md": NOTE_DOC.format(n=1)}
    commit = declaring_commit(world, clone, ABSENT_REGISTRIES + NOTES_DECLARATION, note)
    judged = check(world, clone, "--verbose", "--tree", commit)
    assert (judged.code, judged.err) == (0, ""), judged.err
    stamped = stamp_block(judged.out)
    assert stamped.configuration == "configuration: commit (declares notes)", judged.out
    assert stamped.ledgers["notes"] == "absent, judged as its initialisation: counter 1, adopted NOTE-1", judged.out
    body = check(world, clone, "--tree", commit, "--json").json()
    assert body["configuration"]["declares"] == ["notes"], body.get("configuration")
    for tree in ("worktree", "staged", "HEAD"):
        assert check(world, clone, "--tree", tree, "--json").json()["configuration"]["declares"] == ["notes"], tree

    minted = world.tessr(clone, "mint", "notes", "Too early", "--json")
    assert (minted.code, minted.error()["code"]) == (1, "E-MINT-REGISTRY"), minted.out
    assert world.tessr(clone, "setup", "converge").code == 0
    assert "refs/tessera/alloc/notes" not in world.remote_refs(remote), "the allocator reads the default branch only"

    def judged_after(registries: str, files: dict[str, str]):
        world.git(clone, "reset", "-q", "--hard", base)
        made = declaring_commit(world, clone, registries, files)
        return check(world, clone, "--tree", made, "--json")

    cited = judged_after(ABSENT_REGISTRIES + NOTES_DECLARATION,
                         {**note, "docs/dec/DEC-1.md": "# DEC-1 — First\n\nBody, after NOTE-2.\n"})
    assert (cited.code, [(error["code"], error["location"]) for error in cited.json()["errors"]]) == (
        1, [("E-CITE-UNKNOWN", "docs/dec/DEC-1.md:3:13")]), \
        f"a declaration decides the numbers it never granted (ADR-8.2):\n{cited.out}"
    assert cited.json()["errors"][0]["next"] == DECIDED_NEXT, cited.out
    drafted = judged_after(ABSENT_REGISTRIES + NOTES_DECLARATION, {**note, "docs/notes/draft.md": "# Draft\n"})
    assert [error["next"] for error in drafted.json()["errors"]] == [
        "land the declaration without docs/notes/draft.md, or with a name stating its number; then converge and adopt it: "
        "tessr setup converge && tessr adopt docs/notes/draft.md --plan"], drafted.out
    rows = judged_after(ABSENT_REGISTRIES + CHORES_DECLARATION,
                        {"docs/chores.md": "# Chores\n\n## Water the plants\n\n## Feed the cat\n"})
    assert [error["next"] for error in rows.json()["errors"]] == [
        "land the declaration without the unnumbered rows of docs/chores.md, or with each row stating its number; then "
        "converge and adopt it: tessr setup converge && tessr adopt docs/chores.md --plan"], rows.out

    carried = judged_after(ABSENT_REGISTRIES + '\n[citations]\nexclude = ["docs/generated/**"]\n' + NOTES_DECLARATION,
                           note)
    assert (carried.code, carried.json()["errors"]) == (0, []), \
        f"a declaration carries the entries it adds to the outcome lists (ADR-8.2, AC-343):\n{carried.out}"
    alongside = {
        "links.untracked": (ABSENT_REGISTRIES + '\n[links]\nuntracked = ["https://example.org/**"]\n'
                            + NOTES_DECLARATION, "E-CHECK-DECLARE"),
        "a document form of dec": (ABSENT_REGISTRIES + DEC_FORM + NOTES_DECLARATION, "E-CHECK-FORM"),
        "dec's storage path": (ABSENT_REGISTRIES.replace("docs/dec", "docs/decisions") + NOTES_DECLARATION,
                               "E-CHECK-DECLARE"),
        "an edit of dec, which carries no list entry": (
            ABSENT_REGISTRIES.replace('title = "Decisions"', 'title = "Decided"')
            + '\n[citations]\nexclude = ["docs/generated/**"]\n' + NOTES_DECLARATION, "E-CHECK-DECLARE"),
    }
    for what, (registries, code) in alongside.items():
        refused = judged_after(registries, note)
        payload = refused.json()
        assert (refused.code, [(error["code"], error["location"]) for error in payload["errors"]]) == (
            1, [(code, ".tessera/registries.toml")]), f"{what}: {refused.out}"
        assert payload["arms_run"] == ["C1"], f"{what}: {payload['arms_run']}"
        if what.startswith("an edit"):
            assert payload["errors"][0]["next"].startswith("commit the change to citations.exclude alone"), \
                f"an edit splits its list entries, the lists first (ADR-8.2, AC-345): {payload['errors'][0]}"


DECIDED_NEXT = "correct the id"
"""The `next:` of a number a declaration's projection decides (ADR-8.2): no fetch can grant it, and the Registry is not
the default branch's to mint in."""
CHORES_NEXT = ("land the declaration without the unnumbered rows of docs/chores.md, or with each row stating its "
               "number; then converge and adopt it: tessr setup converge && tessr adopt docs/chores.md --plan")


def test_ac135_the_hook_refuses_a_declaration_its_initialisation_does_not_decide(world, tmp_path):
    """AC-135 through the commit hook, on a branch: a File registry `chores` declared with two unnumbered rows, and
    `notes` declared with an unnumbered file, each refused `E-CHECK-LEDGER` naming the landing of the declaration
    first; `notes` declared with a citation of NOTE-2 refused `E-CITE-UNKNOWN`, exit 1, the number decided by the
    declaration (ADR-8.2); and `notes` declared under a floor, with a duplicate number, or under a prefix an
    undeclared Ledger records, each with AC-134's `next:` for that item, word for word. The same staged trees judged
    without the hook give the same `next:`."""
    remote = world.seeded_remote(ABSENT_REGISTRIES, {"docs/dec/DEC-1.md": "# DEC-1 — First\n\nBody.\n"})
    seeded = world.clone(remote, "seeded")
    assert world.tessr(seeded, "setup", "converge").code == 0
    world.tessr(seeded, "system", "engine", "stop")
    clone = world.clone(remote, "clone")
    world.git(clone, "fetch", "-q", "origin", FETCH, FLOORS)
    assert world.tessr(clone, "setup", "hooks").code == 0
    world.git(clone, "checkout", "-q", "-b", "declare")
    note = {"docs/notes/NOTE-1.md": NOTE_DOC.format(n=1)}
    cases = [
        ("chores", ABSENT_REGISTRIES + CHORES_DECLARATION,
         {"docs/chores.md": "# Chores\n\n## Water the plants\n\nWeekly.\n\n## Feed the cat\n\nDaily.\n"},
         "refs/tessera/alloc/chores", CHORES_NEXT),
        ("an unnumbered file", ABSENT_REGISTRIES + NOTES_DECLARATION, {**note, "docs/notes/draft.md": "# A draft\n"},
         "refs/tessera/alloc/notes",
         "land the declaration without docs/notes/draft.md, or with a name stating its number; then converge and adopt it: "
         "tessr setup converge && tessr adopt docs/notes/draft.md --plan"),
    ]
    titled = NOTES_DECLARATION + 'file_name = "{PREFIX}-{n}-{title}.md"\n'
    cases += [
        ("a floor at 3", ABSENT_REGISTRIES + NOTES_DECLARATION, note, "refs/tessera/alloc/notes", FLOOR_NEXT),
        ("a duplicate number", ABSENT_REGISTRIES + titled, {"docs/notes/NOTE-1-first.md": NOTE_DOC.format(n=1),
                                                           "docs/notes/NOTE-1-again.md": NOTE_DOC.format(n=1)},
         "refs/tessera/alloc/notes", DUPLICATE_NEXT),
        ("an undeclared ledger recording NOTE", ABSENT_REGISTRIES + NOTES_DECLARATION, note, "refs/tessera/alloc/notes",
         PREFIX_NEXT),
    ]
    planted = {"a floor at 3": UNDECIDED_FLOOR, "an undeclared ledger recording NOTE": UNDECIDED_PREFIX}
    for what, registries, files, ref, next_ in cases:
        if what in planted:
            world.git(clone, "update-ref", planted[what][0], raw_ledger(world, clone, planted[what][1]))
        world.write_config(clone, registries)
        for rel, text in files.items():
            (clone / rel).parent.mkdir(parents=True, exist_ok=True)
            write_lf(clone / rel, text)
        world.git(clone, "add", "-A")
        staged = check(world, clone, "--tree", "staged", "--json")
        assert (staged.code, payload_errors(staged)) == (2, [("E-CHECK-LEDGER", ref)]), f"{what}: {staged.out}"
        assert staged.json()["errors"][0]["next"] == next_, f"{what}: {staged.json()['errors'][0]}"
        code, out = commit_through_hook(world, clone, tmp_path, what)
        assert code != 0 and f"error[E-CHECK-LEDGER]: {ref}: " in out, f"{what}: {out}"
        assert f"  next: {next_}\n" in out, f"{what}: {out}"
        world.git(clone, "reset", "-q", "--hard", "HEAD")
        world.git(clone, "clean", "-q", "-fd", "docs")
        if what in planted:
            world.git(clone, "update-ref", "-d", planted[what][0])
    world.write_config(clone, ABSENT_REGISTRIES + NOTES_DECLARATION)
    for rel, text in {**note, "docs/dec/DEC-1.md": "# DEC-1 — First\n\nBody, after NOTE-2.\n"}.items():
        (clone / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(clone / rel, text)
    world.git(clone, "add", "-A")
    staged = check(world, clone, "--tree", "staged", "--json")
    assert (staged.code, payload_errors(staged)) == (1, [("E-CITE-UNKNOWN", "docs/dec/DEC-1.md:3:13")]), staged.out
    assert staged.json()["errors"][0]["next"] == DECIDED_NEXT, staged.json()["errors"][0]
    code, out = commit_through_hook(world, clone, tmp_path, "a citation of NOTE-2")
    assert code == 1 and "error[E-CITE-UNKNOWN]: docs/dec/DEC-1.md:3:13: " in out, out
    assert f"  next: {DECIDED_NEXT}\n" in out, out


def test_ac135_a_declaration_over_unnumbered_documents_main_holds_lands_through_the_hook(world, tmp_path):
    """AC-135: on a default branch that already holds `docs/notes/auth.md`, unnumbered, beside
    `docs/notes/NOTE-1.md`, and `docs/chores.md` with two unnumbered rows, the commit that declares `notes` and `chores`
    passes the hook with no finding, the projection adopting NOTE-1 alone; a declaration that also adds the unnumbered
    `docs/notes/draft.md` is still refused, naming that file alone. Landed, the default branch names `tessr setup
    converge, then tessr adopt docs/notes/auth.md`, and once `tessr adopt` ran, `check` exits 0."""
    held = {"docs/dec/DEC-1.md": "# DEC-1 — First\n\nBody.\n", "docs/notes/NOTE-1.md": NOTE_DOC.format(n=1),
            "docs/notes/auth.md": "# Auth\n\nThe auth note, already on main.\n",
            "docs/chores.md": "# Chores\n\n## Water the plants\n\nWeekly.\n\n## Feed the cat\n\nDaily.\n"}
    remote = world.seeded_remote(ABSENT_REGISTRIES, held)
    seeded = world.clone(remote, "seeded")
    assert world.tessr(seeded, "setup", "converge").code == 0
    world.tessr(seeded, "system", "engine", "stop")
    clone = world.clone(remote, "clone")
    world.git(clone, "fetch", "-q", "origin", FETCH, FLOORS)
    assert world.tessr(clone, "setup", "hooks").code == 0
    world.write_config(clone, ABSENT_REGISTRIES + NOTES_DECLARATION + CHORES_DECLARATION)
    world.git(clone, "add", "-A")
    staged = check(world, clone, "--tree", "staged", "--json")
    assert (staged.code, staged.json()["errors"]) == (0, []), staged.out
    lines = stamp_block(check(world, clone, "--verbose", "--tree", "staged").out).ledgers
    assert (lines["notes"], lines["chores"]) == ("absent, judged as its initialisation: counter 1, adopted NOTE-1",
                                                 "absent, judged as its initialisation: counter 0, adopted none"), lines
    write_lf(clone / "docs/notes/draft.md", "# A draft\n")
    world.git(clone, "add", "-A")
    added = check(world, clone, "--tree", "staged", "--json")
    assert (added.code, [(error["code"], error["found"], error["next"]) for error in added.json()["errors"]]) == (
        2, [("E-CHECK-LEDGER", "docs/notes/draft.md, a candidate of notes its initialisation does not adopt",
             "land the declaration without docs/notes/draft.md, or with a name stating its number; then converge and adopt it: "
             "tessr setup converge && tessr adopt docs/notes/draft.md --plan")]), added.out
    world.git(clone, "rm", "-q", "--cached", "docs/notes/draft.md")
    (clone / "docs/notes/draft.md").unlink()
    code, out = commit_through_hook(world, clone, tmp_path, "declare notes and chores")
    assert code == 0, out
    world.git(clone, "push", "-q", "origin", "main")
    landed = check(world, clone, "--tree", "default", "--json")
    assert (landed.code, [(error["code"], error["next"]) for error in landed.json()["errors"]]) == (2, [
        ("E-CHECK-LEDGER", "tessr setup converge && tessr adopt docs/chores.md --plan"),
        ("E-CHECK-LEDGER", "tessr setup converge && tessr adopt docs/notes/auth.md --plan")]), landed.out
    adopted = world.tessr(clone, "adopt", "docs/notes/auth.md", "docs/chores.md", "--json")
    assert adopted.code == 0, adopted.out
    final = check(world, clone, "--tree", "default", "--json")
    assert (final.code, final.json()["errors"]) == (0, []), final.out


def test_ac135_a_redeclared_key_is_judged_against_its_withdrawn_ledger(world):
    remote = world.seeded_remote(ABSENT_REGISTRIES + NOTES_DECLARATION,
                                 {"docs/dec/DEC-1.md": "# DEC-1 — First\n\nBody.\n"})
    seeded = world.clone(remote, "seeded")
    assert world.tessr(seeded, "setup", "converge").code == 0
    minted = world.tessr(seeded, "mint", "notes", "Once", "--json").json()["id"]
    assert world.tessr(seeded, "retire", "--now", minted, "--reason", "done").code == 0
    shutil.rmtree(seeded / "docs/notes")
    world.write_config(seeded, ABSENT_REGISTRIES)
    world.commit_all(seeded, "withdraw notes")
    world.git(seeded, "push", "-q", "origin", "main")
    assert world.tessr(seeded, "setup", "converge").code == 0
    withdrawn = world.remote_refs(remote)["refs/tessera/alloc/notes"]
    world.tessr(seeded, "system", "engine", "stop")
    clone = world.clone(remote, "clone")
    world.git(clone, "fetch", "-q", "origin", FETCH, FLOORS)
    commit = declaring_commit(world, clone, ABSENT_REGISTRIES + NOTES_DECLARATION, {})
    body = check(world, clone, "--tree", commit, "--json")
    payload = body.json()
    assert body.code == 0, body.out
    assert payload["ledgers"]["notes"] == withdrawn and "projected" not in payload, payload
    assert payload["configuration"]["declares"] == ["notes"], payload["configuration"]


# -- a zero-padded lookalike (RUL-101) -------------------------------------------------------------

PADDED_REGISTRIES = ABSENT_REGISTRIES.replace("[registries.dec]\nprefix = \"DEC\"", "[registries.adr]\nprefix = \"ADR\"").replace(
    "[registries.dec.storage]\nkind = \"directory\"\npath = \"docs/dec\"",
    "[registries.adr.storage]\nkind = \"directory\"\npath = \"docs/adr\"") + """
[registries.spec]
prefix = "SPEC"
title = "Specifications"
counter_start = 1

[registries.spec.storage]
kind = "directory"
path = "docs/spec"
"""
PADDED_REGISTRIES = strict_policy(padded_storage(PADDED_REGISTRIES, "docs/adr", 3), "spec")
"""`adr` names its files `{PREFIX}-{n:03}.md`: a token of its prefix padded to 3 digits is `E-CITE-PADDED`; both
Registries read their prefixes under the cite policy `strict` (ADR-7.2)."""
PADDED_TOKEN = "ADR"


def spelled(text: str) -> str:
    """`text` with `@` spelled as the fixture's prefix: this file is in this repository's citation scope, which
    declares the same prefix, so its source never holds the tokens it tests."""
    return text.replace("@", PADDED_TOKEN)


SILENT = ["docs/adr/@-001-x.md", "[the run](/docs/specs/SPEC-001-x/README.md)", "/@-007.md",
          "@-001-declared-desired-state.md", "XYZ-001 is undeclared"]
REPORTED = [("see @-001.2", 4, "@-1.2"), ("(@-007)", 1, "@-7"), ("@-007, then", 0, "@-7"),
            ("a line ending @-007", 14, "@-7"), ("@-007.md written bare", 0, "@-7")]


GRANTED = {spelled("docs/adr/@-001.md"): spelled("# @-1 — One\n\n## 2. Two\n\nBody.\n"),
           spelled("docs/adr/@-007.md"): spelled("# @-7 — Seven\n\nBody.\n")}
"""The entries the lookalikes resemble, granted, so each one's rewrite resolves."""


def test_a_zero_padded_lookalike_is_reported(world):
    prose = spelled("\n".join(["# Notes", "", *SILENT, "", *(text for text, _, _ in REPORTED), "",
                                "In code, `@-001.2` and `@-007`.", "", "```", "@-001.2", "```", ""]))
    script = spelled("\n".join([*(f"# {text}" for text in SILENT), *(f"# {text}" for text, _, _ in REPORTED), ""]))
    files = {"docs/notes.md": prose, "tools/probe.py": script, "tools/probe.sh": script,
             "docs/specs/SPEC-001-x/README.md": "# The run\n", **GRANTED}
    repo = local_repo_with(world, files, PADDED_REGISTRIES, "padded", adopt=("docs/adr",))
    result = check(world, repo, "--tree", "HEAD", "--json")
    errors = result.json()["errors"]
    first = 3 + len(SILENT) + 1
    expected = [("E-CITE-PADDED", f"docs/notes.md:{first + index}:{column + 1}")
                for index, (_, column, _) in enumerate(REPORTED)]
    for path in ("tools/probe.py", "tools/probe.sh"):
        expected += [("E-CITE-PADDED", f"{path}:{len(SILENT) + 1 + index}:{column + 3}")
                     for index, (_, column, _) in enumerate(REPORTED)]
    found = [(error["code"], error["location"]) for error in errors]
    assert (result.code, sorted(found)) == (1, sorted(expected)), result.out + result.err
    by_location = {error["location"]: error for error in errors}
    for index, (_, column, address) in enumerate(REPORTED):
        error = by_location[f"docs/notes.md:{first + index}:{column + 1}"]
        if "." in error["found"]:
            assert spelled(address) in error["next"] and "code span" in error["next"], error
        else:
            assert error["next"] == "tessr fix", \
                f"a lookalike with no segment of a granted entry names tessr fix, its one rewrite (UG-8.1): {error}"
    bare = by_location[f"docs/notes.md:{first + 4}:1"]["next"]
    assert bare == spelled("write the address @-7.md (entry @-7, section md) or the entry @-7 alone, or put a file "
                           "name in a code span (`@-007.md`)"), bare
    assert result.json()["errors"] == check(world, repo, "--tree", "HEAD", "--json").json()["errors"], "cached scan"


def test_a_padded_lookalike_of_an_entry_never_granted_is_left_by_fix(world):
    """Of `@-001` and `@-004` where only @-1 is granted, `check` names `tessr fix` for the first
    and, for the second, says @-4 was never granted, its `next:` to correct the number; `tessr fix` writes @-1 alone,
    never the address of an entry never granted, and the next `check` holds the second's finding alone."""
    entry = spelled("# @-1 — One\n\nBody.\n")
    repo = local_repo_with(world, {"docs/adr/" + spelled("@-001.md"): entry}, PADDED_REGISTRIES, "never",
                           adopt=("docs/adr",))
    write_lf(repo / "docs/notes.md", spelled("# Notes\n\nAs @-001 decided, and @-004 too.\n"))
    world.git(repo, "add", "docs/notes.md")
    first = check(world, repo, "--json").json()["errors"]
    assert [(error["location"], error["message"], error["next"]) for error in first] == [
        ("docs/notes.md:3:4", spelled("@-001 reads as @-1 but for the zeros of its number, so it cites nothing"),
         "tessr fix"),
        ("docs/notes.md:3:25", spelled("@-004 reads as @-4 but for the zeros of its number, so it cites nothing, "
                                       "and the ledger this clone holds never granted @-4"),
         "correct the number: its entry was never granted, so no fix writes it")], first
    planned = offered(world, repo)
    assert [(error["location"], [item["new"] for item in error["rewrites"]]) for error in planned] == [
        ("docs/notes.md:3:4", [spelled("@-1")]), ("docs/notes.md:3:25", [])], planned
    assert world.tessr(repo, "fix").code == 1
    assert (repo / "docs/notes.md").read_text("utf-8") == spelled("# Notes\n\nAs @-1 decided, and @-004 too.\n")
    after = check(world, repo, "--json").json()["errors"]
    assert [(error["code"], error["location"]) for error in after] == [("E-CITE-PADDED", "docs/notes.md:3:23")], after


def test_a_padded_lookalike_above_the_ledger_view_names_the_fetch_before_fix(world, tmp_path):
    """In a clone whose view of the `dec` Ledger stops at counter 1 while another clone was
    granted DEC-2, `DEC-0002` says DEC-2 stands above the view and may have been granted, its `next:` the fetch, then
    the check of the fetched view, and no rewrite; run as printed, that check names `tessr fix`, which writes DEC-2.
    Under `--fetched`, the same stale view reads DEC-2 as never granted."""
    remote = world.seeded_remote(padded_storage(ABSENT_REGISTRIES, "docs/dec", 4),
                                 {"docs/dec/DEC-0001.md": "# DEC-1 — First\n\nBody.\n"})
    seeded = world.clone(remote, "seeded")
    assert world.tessr(seeded, "setup", "converge").code == 0
    clone = world.clone(remote, "clone")
    world.git(clone, "fetch", "-q", "origin", FETCH, FLOORS)
    assert world.tessr(seeded, "mint", "dec", "Two").code == 0
    world.tessr(seeded, "system", "engine", "stop")
    write_lf(clone / "docs/plan.md", "# Plan\n\nAs DEC-0002 says.\n")
    world.git(clone, "add", "docs/plan.md")
    stale = check(world, clone, "--json").json()["errors"]
    assert [(error["code"], error["message"], error["next"]) for error in stale] == [
        ("E-CITE-PADDED", "DEC-0002 reads as DEC-2 but for the zeros of its number, so it cites nothing, and DEC-2 is "
         "above this clone's ledger view at counter 1; it may have been granted",
         "correct the number; if DEC-2 was granted since, fetch the ledgers and judge the tree again, which names the "
         "rewrite: tessr system fetch && tessr check --fetched")], stale
    fetched = check(world, clone, "--fetched", "--json").json()["errors"]
    assert [error["message"] for error in fetched] == [
        "DEC-0002 reads as DEC-2 but for the zeros of its number, so it cites nothing, and the ledger this clone holds "
        "never granted DEC-2"], fetched
    refetch = stale[0]["next"].split("which names the rewrite: ", 1)[1]
    judged = run_bounded(["sh", "-c", refetch], cwd=clone, env={**world.env, **shim(tmp_path)}, capture_output=True,
                         encoding="utf-8")
    assert judged.returncode == 1 and "  next: tessr fix" in judged.stdout + judged.stderr, (
        f"{refetch}: exit {judged.returncode}\n{judged.stdout}{judged.stderr}")
    level = check(world, clone, "--json").json()["errors"]
    assert [(error["code"], error["next"]) for error in level] == [("E-CITE-PADDED", "tessr fix")], level
    assert world.tessr(clone, "fix").code == 0
    assert (clone / "docs/plan.md").read_text("utf-8") == "# Plan\n\nAs DEC-2 says.\n"


def test_each_repair_a_padded_lookalike_names_leaves_check_clean(world):
    """A bare `@-007.md` where @-7 exists and has no section `md` — written as the address its `next:` names
    first it is `E-CITE-SECTION`, written as the entry alone or in the code span its `next:` names, `check` is clean."""
    entry = spelled("# @-7 — Seven\n\nBody.\n")
    repo = local_repo_with(world, {"docs/adr/" + spelled("@-007.md"): entry}, PADDED_REGISTRIES,
                           "repairs", adopt=("docs/adr",))
    notes = Path(repo / "docs/notes.md")

    def judged(text: str):
        write_lf(notes, f"# Notes\n\nSee {text} here.\n")
        world.commit_all(repo, f"notes cite {text}")
        return check(world, repo, "--tree", "HEAD", "--json")

    padded = judged(spelled("@-007.md"))
    errors = padded.json()["errors"]
    assert [(error["code"], error["location"]) for error in errors] == [("E-CITE-PADDED", "docs/notes.md:3:5")], errors
    advice = errors[0]["next"]
    alone = re.search(r"or the entry (\S+) alone", advice)
    span = re.search(r"in a code span \((`[^`]+`)\)", advice)
    assert alone is not None and span is not None, advice
    sectioned = judged(spelled("@-7.md")).json()["errors"]
    assert [(error["code"], error["location"]) for error in sectioned] == [("E-CITE-SECTION", "docs/notes.md:3:5")], \
        sectioned
    for repair in (alone.group(1), span.group(1)):
        result = judged(repair)
        assert (result.code, result.json()["errors"]) == (0, []), (repair, result.out, result.err)


# -- check over file registries (UGD-7.1) ------------------------------------------------------------

def test_check_judges_file_registries(world):
    from support.rows import FILE_REGISTRIES, file_repo
    wip = "# WIP\n\n## Alpha\n\n### Status\n\nGreen.\n\n## Beta\n\nSecond.\n"
    lexicon = "| Term | Meaning |\n|---|---|\n| Ledger | history |\n"
    repo = file_repo(world, {"docs/wip.md": wip, "docs/lexicon.md": lexicon}, FILE_REGISTRIES)
    assert world.tessr(repo, "adopt", "docs/wip.md", "docs/lexicon.md").code == 0
    write_lf(repo / "docs/plan.md", "See WIP-1.status, LEX-1 and LEX-1.meaning.\n")
    world.commit_all(repo, "cite rows")
    result = check(world, repo, "--tree", "HEAD")
    assert (result.code, located(result)) == (1, [("E-CITE-SECTION", "docs/plan.md:1:29")]), result.err
    assert "a table row holds no address inside it" in result.err
    write_lf(repo / "docs/wip.md", wip.replace("### Status", "### State") + "\n## Gamma\n")
    write_lf(repo / "docs/lexicon.md", lexicon + "| Ledger | again |\n")
    world.git(repo, "add", "-A")
    staged = check(world, repo, "--tree", "staged")
    assert (staged.code, located(staged)) == (1, [("E-FORM-ROWS", "docs/lexicon.md:4:3"),
                                                  ("E-CITE-STALE", "docs/plan.md:1:5"),
                                                  ("E-CITE-SECTION", "docs/plan.md:1:29"),
                                                  ("E-ENTRY-UNREGISTERED", "docs/wip.md:13:4")]), staged.err
    assert "your change renames in place to \"State\" at WIP-1.state" in staged.err, staged.err
    worktree = check(world, repo, "--tree", "worktree")
    assert ("E-ENTRY-UNREGISTERED", "docs/wip.md:13:4") not in located(worktree), "the working tree allows unregistered rows"


def test_a_never_allocated_entry_is_reported_once(world):
    """An unregistered candidate's own id position declares its id (UGD-8.2): a file its template numbers with an id
    never allocated is E-ENTRY-UNREGISTERED in a staged tree or a commit, never also E-CITE-UNKNOWN on its own heading,
    and in the working tree an unfinished finding alone (AC-350); a citation of that id elsewhere stays E-CITE-UNKNOWN."""
    from support.move import relocation_repo
    repo = relocation_repo(world, "ghost")
    write_lf(repo / "spec/PLN-9.md", "# PLN-9 — Never allocated\n\nGhost.\n")
    world.git(repo, "add", "spec/PLN-9.md")
    staged = check(world, repo, "--tree", "staged")
    assert (staged.code, located(staged)) == (1, [("E-ENTRY-UNREGISTERED", "spec/PLN-9.md")]), staged.err
    worktree = check(world, repo, "--tree", "worktree")
    assert (worktree.code, worktree.err) == (1, "tessr: notice[unfinished]: E-ENTRY-UNREGISTERED: " + staged.err.split(
        "error[E-ENTRY-UNREGISTERED]: ", 1)[1]), f"staged:\n{staged.err}\nworking tree:\n{worktree.err}"
    assert worktree.out.splitlines()[0] == "1 unfinished finding in 1 file, which a commit refuses", worktree.out
    write_lf(repo / "docs/notes.md", "See PLN-9.\n")
    world.git(repo, "add", "docs/notes.md")
    cited = check(world, repo, "--tree", "staged")
    assert (cited.code, located(cited)) == (1, [("E-CITE-UNKNOWN", "docs/notes.md:1:5"),
                                                ("E-ENTRY-UNREGISTERED", "spec/PLN-9.md")]), cited.err


def test_identity_follows_a_heading_row_across_commits(world):
    from support.rows import FILE_REGISTRIES, file_repo
    wip = "# WIP\n\n## Alpha\n\n### Status\n\nGreen.\n\n## Beta\n\nSecond.\n"
    repo = file_repo(world, {"docs/wip.md": wip}, FILE_REGISTRIES)
    assert world.tessr(repo, "adopt", "docs/wip.md").code == 0
    write_lf(repo / "docs/plan.md", "See WIP-1.status.\n")
    world.commit_all(repo, "cite a row's section")
    write_lf(repo / "docs/wip.md", wip.replace("Second.", "Second, edited."))
    world.commit_all(repo, "edit another row only")
    write_lf(repo / "docs/wip.md", wip.replace("### Status", "### State").replace("Second.", "Second, edited."))
    renamed = world.commit_all(repo, "rename the cited section")
    write_lf(repo / "docs/wip.md", "# WIP\n\n## Beta\n\nSecond, edited.\n\n" + wip.split("## Beta")[0].split("# WIP\n\n")[1]
                                      .replace("### Status", "### State"))
    world.commit_all(repo, "reorder the rows")
    result = check(world, repo, "--tree", "HEAD")
    assert (result.code, located(result)) == (1, [("E-CITE-STALE", "docs/plan.md:1:5")]), result.err
    assert f'which commit {renamed[:12]} (Test) renamed in place to "State" at WIP-1.state' in result.err, result.err


SCHEMA_LINE = re.compile(r"^schema = \d+$", re.MULTILINE)
DANGLING_LINE = "Dangling DEC-41.\n"
COMMIT_COORDINATE = re.compile(r"coordinate: commit [0-9a-f]{40}")
HEAD_40 = re.compile(r"[0-9a-f]{40}")


def at_schema(repo: Path, number: int) -> None:
    path = repo / ".tessera/registries.toml"
    write_lf(path, SCHEMA_LINE.sub(f"schema = {number}", path.read_text("utf-8"), count=1))


def bump_repo(world, name: str = "bump") -> Path:
    """`fixture`'s repository, its default branch's configuration moved to the schema before the one this tool
    reads and its tip declared the identity baseline (`on_baseline`), and the same configuration at this tool's schema
    staged on it: a schema bump in flight."""
    repo = fixture(world, name)
    at_schema(repo, SCHEMA_VERSION - 1)
    world.commit_all(repo, f"the default branch at schema {SCHEMA_VERSION - 1}")
    on_baseline(world, repo)
    at_schema(repo, SCHEMA_VERSION)
    world.git(repo, "add", ".tessera")
    return repo


def on_baseline(world, repo: Path) -> str:
    """The default branch's tip declared as the identity baseline, `[identity] baseline` appended to its registries
    file in a configuration-only commit of its own (ADR-6.2, UGD-7.1): a bump staged on it is reached from the identity
    baseline through configuration-only commits, so no Citation written before it is `E-CITE-HISTORY`. The table
    appended, which the staged bump keeps."""
    registries = repo / ".tessera/registries.toml"
    table = f'\n[identity]\nbaseline = "{world.git(repo, "rev-parse", "HEAD")}"\n'
    write_lf(registries, registries.read_text("utf-8") + table)
    world.commit_all(repo, "the identity baseline at the default branch's tip")
    return table


def bumped(tree: str) -> str:
    return f"configuration: {tree} (default branch at schema {SCHEMA_VERSION - 1}, this tool reads schema {SCHEMA_VERSION})"


def test_ac119_a_bump_is_judged_by_its_own_configuration(world):
    repo = bump_repo(world)
    for tree in ("staged", "worktree"):
        clean = check(world, repo, "--verbose", "--tree", tree)
        assert (clean.code, clean.err) == (0, ""), f"--tree {tree}: {clean.err}"
        assert stamp_block(clean.out).configuration == bumped(tree), f"--tree {tree}: {clean.out}"
    world.git(repo, "checkout", "-q", "-b", "bump")
    sha = world.commit_all(repo, "the schema bump")
    spelled = {name: check(world, repo, "--verbose", "--tree", name) for name in ("bump", "HEAD", sha)}
    outputs = {name: (commit.out, check(world, repo, "--tree", name, "--json").out) for name, commit in spelled.items()}
    assert outputs["HEAD"] == outputs[sha] == outputs["bump"], \
        f"one judged commit, three spellings, one output (UG-7.1): {outputs}"
    for name, commit in spelled.items():
        assert (commit.code, commit.err) == (0, ""), f"--tree {name}: {commit.err}"
        assert stamp_block(commit.out).configuration == bumped("commit"), f"--tree {name}: {commit.out}"
    write_lf(repo / "docs/plan.md", PLAN + DANGLING_LINE)
    world.git(repo, "add", "docs/plan.md")
    line = len((PLAN + DANGLING_LINE).splitlines())
    for tree in ("staged", "worktree"):
        dangling = check(world, repo, "--verbose", "--tree", tree)
        assert (dangling.code, located(dangling)) == (1, [("E-CITE-UNKNOWN", f"docs/plan.md:{line}:10")]), \
            f"--tree {tree}: the planted citation is reported once, judged by the staged configuration: {dangling.err}"
        assert stamp_block(dangling.out).configuration == bumped(tree), f"--tree {tree}: {dangling.out}"
    payload = check(world, repo, "--tree", "staged", "--json").json()
    assert payload["configuration"] == {"source": "tree", "tree": "staged", "default_schema": SCHEMA_VERSION - 1,
                                        "tool_schema": SCHEMA_VERSION,
                                        "baseline": {"declared": world.git(repo, "rev-parse", "HEAD~2"),
                                                     "effective": world.git(repo, "rev-parse", "HEAD~1"),
                                                     "read_at": "staged"}}, payload


def test_ac119_a_landed_bump_is_judged_as_before(world):
    repo = bump_repo(world)
    world.commit_all(repo, "the schema bump lands on the default branch")
    landed = check(world, repo, "--verbose", "--tree", "HEAD")
    assert (landed.code, landed.err) == (0, ""), landed.err
    head = world.git(repo, "rev-parse", "HEAD")
    stamped = stamp_block(landed.out)
    assert landed.out.splitlines()[0] == "✓ 0 findings" and len(landed.out.splitlines()) == 6 and COMMIT_COORDINATE.fullmatch(stamped.coordinate) \
        and list(stamped.ledgers) == ["dec", "spec"] and all(HEAD_40.fullmatch(read) for read in stamped.ledgers.values()), \
        f"the stamp is the plain coordinate, the default branch's configuration and the two ledgers: {landed.out!r}"
    assert stamped.configuration == f"configuration: default branch at {head[:12]}", landed.out
    payload = check(world, repo, "--tree", "staged", "--json").json()
    assert {key: value for key, value in payload["configuration"].items() if key != "baseline"} == {
        "source": "default", "commit": head, "branch": "main", "worktree_differs": []}, payload
    assert payload["configuration"]["baseline"]["effective"] == head, payload


BUMP_NEXTS = {"a registry added": "commit the schema bump alone, then the change to the registry set",
              "citations.exclude changed": "commit the schema bump alone, then the change to citations.exclude",
              "a document form changed": "commit the schema bump alone, then the change to the document form of "
                                         "registry spec"}
"""AC-343: `E-CHECK-BUMP`'s `next:` names its parts in the words of every split refusal, landing in Local mode a
commit. The bump comes first: this tool reads no configuration of the schema before it, so no other part can pass its
gate ahead of the bump."""


def test_ac119_a_bump_lands_alone(world):
    changes = {
        "a registry added": ('\n[registries.rfc]\nprefix = "RFC"\ntitle = "Requests"\ncounter_start = 1\n\n'
                             '[registries.rfc.storage]\nkind = "directory"\npath = "docs/rfc"\n'),
        "citations.exclude changed": '\n[citations]\nexclude = ["excluded/**"]\n',
        "a document form changed": None,
    }
    for name, change in changes.items():
        repo = bump_repo(world, name.replace(" ", "-").replace(".", "-"))
        registries = repo / ".tessera/registries.toml"
        if change is None:
            text = registries.read_text("utf-8")
            assert text.count("required = true") == 1, text
            write_lf(registries, text.replace("required = true", "required = false"))
        else:
            write_lf(registries, registries.read_text("utf-8") + change)
        world.git(repo, "add", ".tessera")
        refused = check(world, repo, "--tree", "staged", "--json")
        payload = refused.json()
        assert (refused.code, payload_errors(refused), payload["arms_run"]) == (
            1, [("E-CHECK-BUMP", ".tessera/registries.toml")], ["C1"]), f"{name}: {refused.out}"
        assert payload["errors"][0]["next"] == BUMP_NEXTS[name], f"{name}: {payload['errors'][0]}"
        human = check(world, repo, "--tree", "staged")
        assert human.out.splitlines()[0] == "1 finding in 1 file" and \
            human.out.splitlines()[1].startswith("not run: C2 entries, C3 unregistered, C4 citations, C5 links, C6 shapes"), f"{name}: {human.out}"
    titled = bump_repo(world, "titled")
    registries = titled / ".tessera/registries.toml"
    write_lf(registries, registries.read_text("utf-8").replace('title = "Specs"', 'title = "Stages"'))
    world.git(titled, "add", ".tessera")
    retitled = check(world, titled, "--tree", "staged")
    assert (retitled.code, retitled.err) == (0, ""), \
        f"a title is none of the registry set, citations.exclude or a document form: {retitled.err}"


IDENTITY_KEYS = {
    "an identity field": ('syntax = "{label} "', 'syntax = "{id}.{label} "'),
    "unlabelled": ('[registries.spec.document]\nkind = "markdown"\n',
                   '[registries.spec.document]\nkind = "markdown"\nunlabelled = "default"\n'),
}
"""AC-339's last clause: each value or key the schema bump admits, as the spec registry's Document form holds it."""


def test_ac339_an_earlier_schema_holding_an_identity_field_is_refused_as_that_schema(world):
    repo = world.repo("earlier")
    for name, (before, after) in IDENTITY_KEYS.items():
        registries = FORMS_REGISTRIES.replace(f"schema = {SCHEMA_VERSION}\n", f"schema = {SCHEMA_VERSION - 1}\n", 1)
        assert registries.count(before) == 1, (name, registries)
        world.write_config(repo, registries.replace(before, after), remote="")
        result = world.tessr(repo, "setup", "validate", "--worktree", "--json")
        refused = result.json()["error"]
        found = [(error["code"], error["location"]) for error in (refused if isinstance(refused, list) else [refused])]
        assert (result.code, found) == (1, [("E-CONFIG-SCHEMA", ".tessera/registries.toml#schema")]), \
            f"{name}: a schema-{SCHEMA_VERSION - 1} configuration is refused as that schema's, by its schema key alone"


def test_ac339_the_bump_that_admits_the_identity_fields_lands_alone(world):
    for name, (before, after) in IDENTITY_KEYS.items():
        repo = bump_repo(world, name.replace(" ", "-"))
        registries = repo / ".tessera/registries.toml"
        text = registries.read_text("utf-8")
        assert text.count(before) == 1, (name, text)
        write_lf(registries, text.replace(before, after))
        world.git(repo, "add", ".tessera")
        refused = check(world, repo, "--tree", "staged", "--json")
        assert (refused.code, payload_errors(refused), refused.json()["arms_run"]) == (
            1, [("E-CHECK-BUMP", ".tessera/registries.toml")], ["C1"]), f"{name}: {refused.out}"
        assert refused.json()["errors"][0]["message"].endswith("and also the document form of registry spec"), \
            f"{name}: {refused.json()['errors'][0]}"
    alone = check(world, bump_repo(world, "alone"), "--tree", "staged")
    assert (alone.code, alone.err) == (0, ""), f"the bump alone passes: {alone.err}"


DEC_DECLARED = '[registries.dec]\nprefix = "DEC"\ntitle = "Architecture decision records"\ncounter_start = 1\n'
TASKS_DECLARED = '\n[registries.tasks]\nprefix = "TASK"\ntitle = "Tasks"\ncounter_start = 1\nlifetime = "temporary"\n'
TASKS_STORAGE = '\n[registries.tasks.storage]\nkind = "directory"\npath = "docs/tasks"\n'


def policy_bump_repo(world, name: str, default: str, staged: str, dec_key: str = "") -> Path:
    """`bump_repo`'s bump in flight on the identity baseline, the default branch's configuration (read as plain TOML)
    appended with `default`, the staged one with `staged`, and `dec_key` added to the staged `[registries.dec]`
    table."""
    repo = fixture(world, name)
    registries = repo / ".tessera/registries.toml"
    base = registries.read_text("utf-8")
    assert base.count(DEC_DECLARED) == 1, base
    write_lf(registries, base + default)
    at_schema(repo, SCHEMA_VERSION - 1)
    world.commit_all(repo, f"the default branch at schema {SCHEMA_VERSION - 1}")
    identity = on_baseline(world, repo)
    write_lf(registries, base.replace(DEC_DECLARED, DEC_DECLARED + dec_key) + staged + identity)
    world.git(repo, "add", ".tessera")
    return repo


def test_ac119_a_bump_never_loosens_its_own_judging(world):
    """AC-119's amended clause (UGD-7.1): a bump that also loosens `citations.history`, a `check_links`, a shape or
    `links.untracked`, each compared after its default and a list as written, is refused E-CHECK-BUMP; a
    `links.untracked` that only removes patterns rides as a tightening; the defaults written out, and a
    `max_age`, which changes no verdict of check, pass; a shape added where none was only tightens (ADR-8.2), so it rides
    the bump and judges the tree."""
    none = ""
    refused_cases = {
        "citations-history": (none, '\n[citations]\nhistory = ["CHANGELOG.md"]\n', "", "citations.history"),
        "record-reordered": ('\n[citations]\nhistory = ["a.md", "b.md"]\n', '\n[citations]\nhistory = ["b.md", "a.md"]\n',
                             "", "citations.history"),
        "check-links-false": (none, none, "check_links = false\n", "the check_links of registry dec"),
        "links-untracked-added": ('\n[links]\nuntracked = ["site/**"]\n',
                                  '\n[links]\nuntracked = ["site/**", "dist/**"]\n', "", "links.untracked"),
    }
    for name, (default, staged, dec_key, change) in refused_cases.items():
        repo = policy_bump_repo(world, name, default, staged, dec_key)
        refused = check(world, repo, "--tree", "staged", "--json")
        payload = refused.json()
        assert (refused.code, payload_errors(refused), payload["arms_run"]) == (
            1, [("E-CHECK-BUMP", ".tessera/registries.toml")], ["C1"]), f"{name}: {refused.out}"
        assert payload["errors"][0]["message"].endswith(f"and also {change}"), f"{name}: {payload['errors'][0]}"
    passing_cases = {
        "check-links-true": (none, none, "check_links = true\n"),
        "record-empty": (none, '\n[citations]\nhistory = []\n', ""),
        "links-untracked-empty": (none, '\n[links]\nuntracked = []\n', ""),
        "max-age": (TASKS_DECLARED + TASKS_STORAGE, TASKS_DECLARED + "max_age = 30\n" + TASKS_STORAGE, ""),
    }
    for name, (default, staged, dec_key) in passing_cases.items():
        repo = policy_bump_repo(world, name, default, staged, dec_key)
        passed = check(world, repo, "--verbose", "--tree", "staged")
        assert (passed.code, passed.err) == (0, ""), f"{name}: {passed.err}"
        assert stamp_block(passed.out).configuration == bumped("staged"), f"{name}: {passed.out}"
    removed = policy_bump_repo(world, "links-untracked-removed", '\n[links]\nuntracked = ["site/**", "dist/**"]\n',
                               '\n[links]\nuntracked = ["site/**"]\n')
    tightening = check(world, removed, "--tree", "staged", "--json")
    assert (tightening.code, payload_errors(tightening), tightening.json()["configuration"].get("tightened")) == (
        0, [], ["links.untracked"]), f"a bump that only removes a pattern rides as a tightening: {tightening.out}"
    repo = policy_bump_repo(world, "shape-cited-from-only", none, '\n[registries.dec.shape]\ncited_from = ["dec"]\n',
                            "")
    tightened = check(world, repo, "--tree", "staged", "--json")
    payload = tightened.json()
    assert (tightened.code, {code for code, _ in payload_errors(tightened)}, payload["arms_run"]) == (
        1, {"E-CITE-FROM"}, ["C1", "C2", "C3", "C4", "C5", "C6"]), f"a shape added rides the bump and judges the tree: {tightened.out}"


def test_ac388_the_bump_renaming_citations_record_to_history_is_a_bump_alone(world):
    """ADR-26.2.25.1: the bump's shape renames `citations.record` to `citations.history`, its patterns unchanged, and
    nothing else: the rename alone passes and is judged by its own configuration; a bump that also changes a pattern,
    or adds a `citations.debt` entry, is refused E-CHECK-BUMP naming that list."""
    default = '\n[citations]\nrecord = ["CHANGELOG.md", "docs/history/**"]\n'
    renamed = '\n[citations]\nhistory = ["CHANGELOG.md", "docs/history/**"]\n'
    repo = policy_bump_repo(world, "record-renamed", default, renamed)
    passed = check(world, repo, "--verbose", "--tree", "staged")
    assert (passed.code, passed.err) == (0, ""), f"the rename alone is the bump's shape: {passed.err}"
    assert stamp_block(passed.out).configuration == bumped("staged"), passed.out
    refused_cases = {
        "record-renamed-and-widened": ('\n[citations]\nhistory = ["CHANGELOG.md", "docs/history/**", "x.md"]\n',
                                       "citations.history"),
        "record-renamed-and-debt": (renamed + 'debt = ["README.md"]\n', "citations.debt"),
        "record-dropped": ("", "citations.history"),
    }
    for name, (staged, change) in refused_cases.items():
        repo = policy_bump_repo(world, name, default, staged)
        refused = check(world, repo, "--tree", "staged", "--json")
        payload = refused.json()
        assert (refused.code, payload_errors(refused), payload["arms_run"]) == (
            1, [("E-CHECK-BUMP", ".tessera/registries.toml")], ["C1"]), f"{name}: {refused.out}"
        assert payload["errors"][0]["message"].endswith(f"and also {change}"), f"{name}: {payload['errors'][0]}"


def test_ac119_the_default_tree_is_unchanged(world):
    repo = bump_repo(world)
    default = check(world, repo, "--tree", "default", "--json")
    payload = default.json()
    assert (default.code, payload["arms_run"]) == (1, ["C1"]), default.out
    assert ("E-CONFIG-SCHEMA", ".tessera/registries.toml#schema") in payload_errors(default), default.out
    assert "configuration" not in payload, payload


def hooked_bump_repo(world, tmp_path: Path, name: str, registries_at_default: str | None = None
                     ) -> tuple[Path, dict[str, str]]:
    """`bump_repo`'s schema bump in flight on the identity baseline, its default branch consenting to adoption on
    commit (`policy.adopt_on_commit = true` in the old-schema file), or holding `registries_at_default` as its
    registries file instead, with `tessr setup hooks` run; and the environment its hook finds tessr in."""
    repo = fixture(world, name)
    registries = repo / ".tessera/registries.toml"
    write_lf(registries, registries.read_text("utf-8") + "\n[policy]\nadopt_on_commit = true\n")
    staged = registries.read_text("utf-8")
    at_schema(repo, SCHEMA_VERSION - 1)
    if registries_at_default is not None:
        write_lf(registries, registries_at_default)
    world.commit_all(repo, f"the default branch at schema {SCHEMA_VERSION - 1}, consenting to adoption on commit")
    identity = on_baseline(world, repo)
    write_lf(registries, staged + identity)
    at_schema(repo, SCHEMA_VERSION)
    world.git(repo, "add", ".tessera")
    assert world.tessr(repo, "setup", "hooks").code == 0
    return repo, {**world.env, **shim(tmp_path)}


def ledger_heads(world, repo: Path) -> str:
    return world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/")


def hooked_commit(repo: Path, env: dict[str, str]) -> subprocess.CompletedProcess:
    return run_bounded(["git", "commit", "-q", "-m", "the schema bump"], cwd=repo, env=env, capture_output=True,
                       encoding="utf-8")


def test_ac119_the_hook_adopts_nothing_during_a_bump(world, tmp_path):
    """AC-119's hook clause: while the default branch is of another schema, the hook's adoption writes
    nothing, prints nothing and exits 0, whatever the old-schema file consents to; an unregistered file staged with
    the bump, a change to a judged path, is refused `E-CHECK-BUMP` before C2, so a bump lands alone; a default branch
    this tool cannot parse still refuses from the adopt line."""
    from support.mcp import engine_post

    repo, env = hooked_bump_repo(world, tmp_path, "hooked")
    before = ledger_heads(world, repo)
    status, direct = engine_post(world, repo, "POST", "/v1/adopt", {"staged_if_policy": True, "plan": False},
                                 door=False)
    answer = {key: value for key, value in json.loads(direct).items() if key not in ("coordinate", "engine_version")}
    assert (status, answer) == (200, {"plan": False, "policy": False, "registries": []}), direct
    assert ledger_heads(world, repo) == before, "the hook's adoption moved a ledger head during a bump"

    write_lf(repo / "docs/dec/later.md", "# Decided later\n")
    world.git(repo, "add", "docs/dec/later.md")
    before = ledger_heads(world, repo)
    refused = hooked_commit(repo, env)
    assert refused.returncode != 0 and "error[E-CHECK-BUMP]: .tessera/registries.toml#identity.baseline" \
        in refused.stderr and "a commit since it changes a judged path" in refused.stderr, \
        f"exit {refused.returncode}; stderr {refused.stderr!r}"
    assert ledger_heads(world, repo) == before, "the hook's adoption moved a ledger head during a bump"

    world.git(repo, "rm", "-q", "--cached", "docs/dec/later.md")
    landed = hooked_commit(repo, env)
    assert landed.returncode == 0, f"the bump alone, hooked: exit {landed.returncode}; stderr {landed.stderr!r}"
    assert (landed.stdout, landed.stderr) == ("", ""), \
        f"the hooked bump printed: out {landed.stdout!r}, err {landed.stderr!r}"
    assert ledger_heads(world, repo) == before, "the hook's adoption moved a ledger head during a bump"

    broken, env = hooked_bump_repo(world, tmp_path, "broken", registries_at_default="schema = [\n")
    before = ledger_heads(world, broken)
    unreadable = hooked_commit(broken, env)
    assert unreadable.returncode != 0 and "error[E-CONFIG-SYNTAX]" in unreadable.stderr, \
        f"exit {unreadable.returncode}; stderr {unreadable.stderr!r}"
    assert "coordinate: " not in unreadable.stdout + unreadable.stderr, \
        f"check ran after the adopt line refused: {unreadable.stdout!r}"
    assert ledger_heads(world, broken) == before


LONG_NUMBERS = pytest.mark.parametrize("nines", [4_300, 4_301, 20_000], ids=lambda nines: f"{nines} digits")
"""The longest number Python converts, the control, then one digit more and many more."""
PADDINGS = pytest.mark.parametrize("prefix", ["DEC-", "DEC-0"], ids=["plain", "padded"])


@PADDINGS
@LONG_NUMBERS
def test_check_refuses_a_number_of_any_length_as_one_above_the_counter(world, prefix, nines):
    # refs: AC-draft-bd6c7f-1
    """The number is a Citation no Ledger granted, and the Citation beside it is judged too. 4 300 nines of the same
    spelling, judged in the same repository, give the finding a longer number must have, its digits aside; each
    finding writes its own number whole."""
    def judged(count: int) -> list[dict]:
        write_lf(repo / "notes.md", f"See DEC-7, not {prefix}{'9' * count}.\n")
        world.commit_all(repo, f"cite {count} nines")
        answer = check(world, repo, "--json")
        assert answer.code == 1, (answer.code, (answer.out + answer.err)[-300:])
        found = sorted(answer.json()["errors"], key=lambda error: error["location"])
        whole(found[0], count)
        return digits_aside(found)

    repo = odd_repo(world)
    expected = judged(4_300)
    assert [(error["code"], error["location"], error["next"]) for error in expected] == [
        ("E-CITE-UNKNOWN", "notes.md:1:16", "correct the id"),
        ("E-CITE-UNKNOWN", "notes.md:1:5", "correct the id")], expected
    if nines != 4_300:
        assert judged(nines) == expected


@PADDINGS
@LONG_NUMBERS
def test_fix_plans_nothing_over_a_number_of_any_length(world, prefix, nines):
    # refs: AC-draft-bd6c7f-1
    planned = world.tessr(noted(world, f"See DEC-7, not {prefix}{'9' * nines}.\n"), "fix", "--plan", "--json")
    assert planned.code == 1, (planned.code, (planned.out + planned.err)[-300:])
    plan = planned.json()["fix_plan"]
    assert (plan["planned"], plan["rewrites"], plan["paths"], plan["diff"]) == (0, [], [], ""), digits_aside(plan)


@PADDINGS
@LONG_NUMBERS
def test_the_graph_is_written_over_a_number_of_any_length(world, prefix, nines):
    # refs: AC-draft-bd6c7f-1
    graph = world.tessr(noted(world, f"See DEC-7, not {prefix}{'9' * nines}.\n"), "system", "graph", "--json")
    assert graph.code == 0, (graph.code, (graph.out + graph.err)[-300:])
    assert {"DEC-1", "DEC-2", "DEC-3"} <= {node["resolve"]["address"] for node in graph.json()["nodes"]}


@pytest.mark.parametrize("digits", ["9", "9" * 4_300, "9" * 4_301], ids=lambda digits: f"{len(digits)} digits")
def test_check_refuses_a_name_s_number_of_any_length_as_a_name_s_number(world, digits):
    # refs: AC-draft-bd6c7f-1
    """The Citation stands alone in the file. The two shorter numbers are the controls."""
    answer = check(world, noted(world, f"See LEX-{digits}.\n"), "--json")
    assert answer.code == 1, (answer.code, (answer.out + answer.err)[-300:])
    assert [(error["code"], error["location"], error["next"]) for error in answer.json()["errors"]] == [
        ("E-CITE-NAME-NUMBER", "notes.md:1:5", "write the words you mean: a name is never cited by a number")]
    whole(answer.json()["errors"][0], len(digits))
