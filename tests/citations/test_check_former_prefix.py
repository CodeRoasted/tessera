"""AC-282 (ADR-1.2, ADR-7.2, ADR-8.2): a former prefix reads as its Registry's where the tool numbers, and is refused
`E-CITE-STALE` with its one rewrite where an Address is written; a prefix change is judged by its own configuration in
a commit of its own; a Registry's key is permanent.

Placement: `check`, `renumber`, `resolve`, `brief`, `adopt --plan` and `mint` verdicts on a clone of a scratch remote,
beside the other `check` system tests. The fixture's prefixes are spelled apart from the contract's, since this file is
in this repository's citation scope, which declares the contract's own `ADR` and `RUL`: `PROP` stands for `ADR`,
`RULE` for `RUL` and `RL` keeps its letters; `DEC` is the new prefix of `adr`, as written. Determinism: every file and
every number is fixed; the coordinate lines compared across two clones name one commit."""

from __future__ import annotations

import json
from pathlib import Path

from support.check import NEXT_FETCH, located, stamp_block
from support.world import write_lf

REGISTRIES = """\
schema = 15

[project]
name = "prefixes"

[citations]
history = ["docs/changelog.md"]

[global]
files = ["docs/names.md"]
prefix = "WORD"
title = "Names"

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"

[registries.adr]
prefix = "PROP"
title = "Proposals"
counter_start = 1
cite_policy = "strict"

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
file_name = "{PREFIX}-{n}.md"

[registries.rul]
prefix = "RULE"
title = "Rulings"
counter_start = 1

[registries.rul.storage]
kind = "file"
path = "docs/rulings.md"

[registries.rul.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"
"""
ADR_ONLY = REGISTRIES[:REGISTRIES.index("\n[registries.rul]")] + "\n"
NO_GLOBAL = REGISTRIES[:REGISTRIES.index("[global]")] + REGISTRIES[REGISTRIES.index("[registries.adr]"):]
"""The fixture without the Global registry, which binds each Registry's table to a global id: withdrawing a Registry
would leave that id unbound, a finding of its own."""
OLD = """
[registries.old]
prefix = "OLD"
title = "Old"
counter_start = 1

[registries.old.storage]
kind = "directory"
path = "docs/old"
"""
CODE_LINE = "A line holding `PROP-1` as code.\n"
FILES = {
    "docs/names.md": "# Names\n\n| Name | Aliases | Meaning |\n|---|---|---|\n",
    "docs/adr/PROP-1.md": "# PROP-1 — First\n\nThe first proposal.\n",
    "docs/rulings.md": "# Rulings\n\n## RULE-1 — One\n\nThe first ruling.\n\n## RULE-2 — Two\n\nThe second ruling.\n",
    "docs/c.md": "See PROP-1 and RULE-2.\n\n" + CODE_LINE,
    "docs/changelog.md": "PROP-1 shipped.\n",
}
STALE_NEXT = "tessr fix"
"""Every `E-CITE-STALE`'s `next:`."""
FORMER = "PROP-1 is written in PROP, a former prefix of registry adr, whose prefix is DEC"


def landed(world, registries: str = REGISTRIES, name: str = "acme") -> tuple[Path, Path]:
    """AC-282's fixture on a scratch remote: `adr` holding `PROP-1`, `rul` holding the rows `RULE-1` and `RULE-2`,
    `docs/c.md` citing both with a code span, the record `docs/changelog.md`; every Ledger converged and fetched, the
    default branch green."""
    files = FILES if "[registries.rul]" in registries else {
        path: text for path, text in FILES.items() if path != "docs/rulings.md"}
    remote = world.seeded_remote(registries, files)
    clone = world.clone(remote, name)
    converged = world.tessr(clone, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err
    if "[registries.rul]" not in registries:
        write_lf(clone / "docs/c.md", "See PROP-1.\n\n" + CODE_LINE)
        world.commit_all(clone, "no rulings")
        world.git(clone, "push", "-q", "origin", "main")
    green = world.tessr(clone, "check", "--tree", "HEAD")
    assert (green.code, green.err) == (0, ""), green.err
    return remote, clone


def with_prefix(text: str, key: str, old: str, new: str) -> str:
    declared = f'[registries.{key}]\nprefix = "{old}"'
    assert declared in text, (key, old)
    return text.replace(declared, f'[registries.{key}]\nprefix = "{new}"')


def configured(world, clone: Path, text: str) -> None:
    """`.tessera/registries.toml` written as `text` (its allocator kept) and staged."""
    world.write_config(clone, text)
    world.git(clone, "add", ".tessera/registries.toml")


def config_text(clone: Path) -> str:
    text = (clone / ".tessera/registries.toml").read_text("utf-8")
    return text[:text.index("\n[allocator]")] + "\n"


def errors_of(result) -> list[dict]:
    return result.json()["errors"]


def stale(error: dict) -> tuple:
    return error["code"], error["location"], error["expected"], error["found"]


def land(world, clone: Path, message: str) -> None:
    world.commit_all(clone, message)
    world.git(clone, "push", "-q", "origin", "main")
    converged = world.tessr(clone, "setup", "converge", "--json")
    assert converged.code == 0, converged.out + converged.err


def renamed_adr(world, clone: Path) -> None:
    """The prefix change, `PROP` to `DEC`, staged, then its two rewrites applied by `tessr fix` and staged."""
    configured(world, clone, with_prefix(config_text(clone), "adr", "PROP", "DEC"))
    applied = world.tessr(clone, "fix", "--json")
    assert applied.code == 0, applied.out + applied.err
    world.git(clone, "add", "-A")


# -- the prefix change is judged in its own commit --------------------------------------------------------------

def test_ac282_a_prefix_change_is_judged_by_its_own_configuration(world):
    _, clone = landed(world)
    configured(world, clone, with_prefix(config_text(clone), "adr", "PROP", "DEC"))
    human = world.tessr(clone, "check", "--verbose", "--tree", "staged")
    assert human.code == 1 and stamp_block(human.out).configuration == "configuration: staged (edits adr)", \
        human.out + human.err
    assert located(human) == [("E-CITE-STALE", "docs/adr/PROP-1.md:1:3"), ("E-CITE-STALE", "docs/c.md:1:5")], \
        human.err
    payload = world.tessr(clone, "check", "--tree", "staged", "--json").json()
    errors = payload["errors"]
    assert [stale(error) for error in errors] == [
        ("E-CITE-STALE", "docs/adr/PROP-1.md:1:3", "DEC-1", "PROP-1"),
        ("E-CITE-STALE", "docs/c.md:1:5", "DEC-1", "PROP-1")], json.dumps(errors, indent=1)
    assert all(error["message"] == FORMER and error["next"] == STALE_NEXT for error in errors), errors
    record = [item for item in payload["history"] if item["path"] == "docs/changelog.md"]
    assert [(item["address"], item["code"]) for item in record] == [("PROP-1", "E-CITE-STALE")], payload["history"]


def test_ac282_fix_and_its_plan_rewrite_exactly_the_old_tokens(world):
    remote, clone = landed(world)
    configured(world, clone, with_prefix(config_text(clone), "adr", "PROP", "DEC"))
    planned = world.tessr(clone, "fix", "--plan", "--json").json()["fix_plan"]
    assert planned["planned"] == 2 and planned["diff"] == (
        "--- a/docs/adr/PROP-1.md\n+++ b/docs/adr/PROP-1.md\n@@ -1,3 +1,3 @@\n-# PROP-1 — First\n+# DEC-1 — First\n"
        " \n The first proposal.\n"
        "--- a/docs/c.md\n+++ b/docs/c.md\n@@ -1,3 +1,3 @@\n-See PROP-1 and RULE-2.\n+See DEC-1 and RULE-2.\n"
        " \n " + CODE_LINE), planned["diff"]
    heads = world.remote_refs(remote)
    applied = world.tessr(clone, "fix", "--json")
    assert applied.code == 0, applied.out + applied.err
    assert (clone / "docs/adr/PROP-1.md").read_text("utf-8") == "# DEC-1 — First\n\nThe first proposal.\n"
    assert (clone / "docs/c.md").read_text("utf-8") == "See DEC-1 and RULE-2.\n\n" + CODE_LINE, \
        "the code span is left byte-unchanged"
    assert (clone / "docs/changelog.md").read_text("utf-8") == FILES["docs/changelog.md"], "the record is never rewritten"
    assert world.remote_refs(remote) == heads, "a rewrite wrote a Ledger"
    world.git(clone, "add", "-A")
    after = world.tessr(clone, "check", "--tree", "staged")
    assert (after.code, after.err) == (0, ""), after.err
    resolved = world.tessr(clone, "resolve", "DEC-1", "--tree", "staged", "--json")
    assert (resolved.code, resolved.json().get("path")) == (0, "docs/adr/PROP-1.md"), resolved.out


def test_ac282_a_zero_padded_lookalike_in_a_former_prefix_is_not_read(world):
    _, clone = landed(world)
    write_lf(clone / "docs/padded.md", "See PROP-007 in prose.\n")
    world.git(clone, "add", "-A")
    before = world.tessr(clone, "check", "--tree", "staged")
    assert ("E-CITE-WIDTH", "docs/padded.md:1:5") in located(before), \
        "the lookalike is a finding under PROP, whose unpadded template pads to none (ADR-7.2)"
    renamed_adr(world, clone)
    after = world.tessr(clone, "check", "--tree", "staged")
    assert (after.code, after.err) == (0, ""), after.err


# -- then the change lands green ----------------------------------------------------------------------------

def test_ac282_the_change_lands_green_and_an_old_token_stays_refused(world):
    remote, clone = landed(world)
    world.git(clone, "branch", "predates")
    renamed_adr(world, clone)
    land(world, clone, "adr's prefix is DEC")
    assert world.ledger_file(clone, "refs/tessera/fetched/origin/adr", "prefixes") == "PROP\nDEC\n"
    green = world.tessr(clone, "check", "--tree", "HEAD")
    assert (green.code, green.err) == (0, ""), green.err
    brief = world.tessr(clone, "brief", "DEC-1", "--json")
    assert brief.code == 0, brief.out + brief.err
    citers = [item["path"] for group in brief.json()["cited_by"] for item in group["citers"]]
    assert "docs/c.md" in citers, brief.out

    write_lf(clone / "docs/later.md", "PROP-1, written after the landing.\n")
    world.git(clone, "add", "-A")
    later = world.tessr(clone, "check", "--tree", "staged", "--json")
    assert later.code == 1 and [stale(error) for error in errors_of(later)] == [
        ("E-CITE-STALE", "docs/later.md:1:1", "DEC-1", "PROP-1")], later.out
    world.git(clone, "reset", "-q", "--hard", "HEAD")

    world.git(clone, "checkout", "-q", "predates")
    write_lf(clone / "docs/branch.md", "PROP-1, from a branch that predates the change.\n")
    world.commit_all(clone, "a citation on an old branch")
    world.git(clone, "checkout", "-q", "main")
    world.git(clone, "merge", "-q", "--no-edit", "predates")
    merged = world.tessr(clone, "check", "--tree", "HEAD", "--json")
    assert merged.code == 1 and [stale(error) for error in errors_of(merged)] == [
        ("E-CITE-STALE", "docs/branch.md:1:1", "DEC-1", "PROP-1")], merged.out


# -- where the tool numbers, a former prefix reads as the declared one --------------------------------------

def test_ac282_where_the_tool_numbers_a_former_prefix_reads_as_declared(world):
    _, clone = landed(world)
    renamed_adr(world, clone)
    land(world, clone, "adr's prefix is DEC")
    resolved = world.tessr(clone, "resolve", "DEC-1", "--json")
    assert (resolved.code, resolved.json().get("state"), resolved.json().get("path")) == (
        0, "bound", "docs/adr/PROP-1.md"), resolved.out
    minted = world.tessr(clone, "mint", "adr", "Second", "--json")
    assert (minted.code, minted.json()["id"], minted.json()["path"]) == (0, "DEC-2", "docs/adr/DEC-2.md"), minted.out
    write_lf(clone / "docs/adr/PROP-7.md", "# Seventh\n\nWritten by hand.\n")
    plan = world.tessr(clone, "adopt", "--plan", "docs/adr/PROP-7.md")
    assert plan.code == 0 and plan.out.splitlines()[0] == (
        "may adopt DEC-7\tdocs/adr/PROP-7.md\t(above this clone's ledger view at counter 2; it may have been granted)"), \
        plan.out + plan.err
    (clone / "docs/adr/PROP-7.md").unlink()
    write_lf(clone / "docs/adr/PROP-2.md", "# Second, again\n\nWritten by hand.\n")
    taken = world.tessr(clone, "adopt", "--plan", "docs/adr/PROP-2.md", "--json")
    assert (taken.code, taken.error()["code"], taken.error()["found"]) == (
        1, "E-ADOPT-NUMBER-TAKEN", "DEC-2 recorded at DEC-2.md (active)"), taken.out


def test_ac282_a_file_registry_keyed_by_id_keeps_its_rows_bound(world):
    """The prefix case of a File registry whose rows are keyed by their id (the `r3` reproduction): the Ledger's
    locators `#RULE-1` and `#RULE-2` bind the rows of `RL-1` and `RL-2`, never pending or unregistered; each row's
    id is refused with its rewrite, and after it the rows stay bound with no Ledger write."""
    remote, clone = landed(world)
    heads = world.remote_refs(remote)
    configured(world, clone, with_prefix(config_text(clone), "rul", "RULE", "RL"))
    payload = world.tessr(clone, "check", "--tree", "staged", "--json")
    assert payload.code == 1 and [stale(error) for error in errors_of(payload)] == [
        ("E-CITE-STALE", "docs/c.md:1:16", "RL-2", "RULE-2"),
        ("E-CITE-STALE", "docs/rulings.md:3:4", "RL-1", "RULE-1"),
        ("E-CITE-STALE", "docs/rulings.md:7:4", "RL-2", "RULE-2")], payload.out
    for entry_id in ("RL-1", "RL-2"):
        resolved = world.tessr(clone, "resolve", entry_id, "--tree", "staged", "--json")
        assert (resolved.code, resolved.json().get("state")) == (0, "bound"), resolved.out

    applied = world.tessr(clone, "fix", "--json")
    assert applied.code == 0, applied.out + applied.err
    assert (clone / "docs/rulings.md").read_text("utf-8") == FILES["docs/rulings.md"].replace("RULE-", "RL-")
    world.git(clone, "add", "-A")
    after = world.tessr(clone, "check", "--tree", "staged")
    assert (after.code, after.err) == (0, ""), after.err
    for entry_id in ("RL-1", "RL-2"):
        resolved = world.tessr(clone, "resolve", entry_id, "--tree", "staged", "--json")
        assert (resolved.code, resolved.json().get("state")) == (0, "bound"), resolved.out
    assert world.remote_refs(remote) == heads, "the rewrite of a row's id wrote a Ledger"
    land(world, clone, "rul's prefix is RL")
    for entry_id in ("RL-1", "RL-2"):
        resolved = world.tessr(clone, "resolve", entry_id, "--json")
        assert (resolved.code, resolved.json().get("state")) == (0, "bound"), resolved.out


# -- the reads refuse it with its rewrite; a switch back reverses the reading ---------------------------------

def test_ac282_resolve_and_brief_refuse_a_former_prefix_with_its_rewrite(world):
    _, clone = landed(world)
    renamed_adr(world, clone)
    land(world, clone, "adr's prefix is DEC")
    resolved = world.tessr(clone, "resolve", "PROP-1", "--json")
    assert (resolved.code, resolved.error()["code"], resolved.error()["next"]) == (
        1, "E-RESOLVE-ADDRESS", "PROP is a former prefix of registry adr: tessr resolve DEC-1"), resolved.out
    brief = world.tessr(clone, "brief", "PROP-1", "--json")
    assert (brief.code, brief.error()["code"]) == (1, "E-RESOLVE-ADDRESS"), brief.out
    assert brief.error()["next"] == "PROP is a former prefix of registry adr: tessr brief DEC-1", brief.out


def test_ac282_a_switch_back_reverses_the_reading(world):
    _, clone = landed(world)
    renamed_adr(world, clone)
    land(world, clone, "adr's prefix is DEC")
    configured(world, clone, with_prefix(config_text(clone), "adr", "DEC", "PROP"))
    payload = world.tessr(clone, "check", "--tree", "staged", "--json")
    assert payload.code == 1 and [stale(error) for error in errors_of(payload)] == [
        ("E-CITE-STALE", "docs/adr/PROP-1.md:1:3", "PROP-1", "DEC-1"),
        ("E-CITE-STALE", "docs/c.md:1:5", "PROP-1", "DEC-1")], payload.out
    resolved = world.tessr(clone, "resolve", "PROP-1", "--tree", "staged", "--json")
    assert (resolved.code, resolved.json().get("path")) == (0, "docs/adr/PROP-1.md"), resolved.out


def token_lines(data: list[int]) -> list[int]:
    """The 0-based line of each semantic token the protocol's five integers encode."""
    lines, line = [], 0
    for index in range(0, len(data), 5):
        line += data[index]
        lines.append(line)
    return lines


def test_ac282_only_check_and_its_rewriters_read_a_former_prefix_token(world):
    """ADR-7.4: after the change lands, a token `PROP-1` written in the body of `RULE-1` is published by the language
    server as `check`'s `E-CITE-STALE` alone; the server's semantic tokens and `brief`'s `cites` and `cited by` read
    none; the Prompt hint, which reads a prompt and no tree, reads it through its rewrite."""
    from support.lsp import Session
    _, clone = landed(world)
    renamed_adr(world, clone)
    land(world, clone, "adr's prefix is DEC")
    rulings = (clone / "docs/rulings.md").read_text("utf-8")
    write_lf(clone / "docs/rulings.md", rulings.replace("The first ruling.", "The first ruling, after PROP-1."))
    session = Session(world, clone)
    try:
        uri = session.open("docs/rulings.md")
        diagnostics = session.diagnostics(uri)
        data = session.request("textDocument/semanticTokens/full", {"textDocument": {"uri": uri}})["data"]
    finally:
        session.close()
    assert [(found["code"], found["range"]["start"]) for found in diagnostics] == [
        ("E-CITE-STALE", {"line": 4, "character": 24})], diagnostics
    assert 4 not in token_lines(data), f"a former-prefix token on line 5 has a semantic token: {data}"
    cited = world.tessr(clone, "brief", "DEC-1", "--json")
    citers = [item["path"] for group in cited.json()["cited_by"] for item in group["citers"]]
    assert cited.code == 0 and "docs/rulings.md" not in citers, cited.out
    citing = world.tessr(clone, "brief", "RULE-1", "--json")
    assert citing.code == 0 and citing.json()["cites"] == [], citing.out
    hinted = world.tessr(clone, "system", "hint", "read PROP-1")
    assert hinted.out.splitlines()[1:] == ['- DEC-1 "First" (did you mean, for "PROP-1")'], \
        "the Prompt hint, which reads a prompt and no tree, reads a former-prefix token through its rewrite (AC-380)"


# -- the guard and the class hold ------------------------------------------------------------------------------

def test_ac282_a_prefix_another_ledger_records_is_refused_as_convergence_would(world):
    """`adr`'s prefix changed to `OLD`, recorded by the withdrawn Registry `old`, whose Ledger granted `OLD-1` (a
    withdrawn Ledger that granted nothing guards no prefix, at convergence as at check): `E-CONVERGE-PREFIX` at
    `registries.adr.prefix`; the same change with `adr`'s storage path is `E-CHECK-DECLARE`, and nothing else is
    judged."""
    remote, clone = landed(world, NO_GLOBAL + OLD)
    write_lf(clone / "docs/old/OLD-1.md", "# OLD-1 — Old\n")
    world.commit_all(clone, "an old entry")
    assert world.tessr(clone, "adopt", "docs/old").code == 0
    assert world.tessr(clone, "retire", "--now", "OLD-1").code == 0
    (clone / "docs/old/OLD-1.md").unlink()
    configured(world, clone, NO_GLOBAL)
    land(world, clone, "withdraw old")
    assert "refs/tessera/alloc/old" in world.remote_refs(remote)
    green = world.tessr(clone, "check", "--tree", "HEAD")
    assert (green.code, green.err) == (0, ""), green.err
    configured(world, clone, with_prefix(NO_GLOBAL, "adr", "PROP", "OLD"))
    guarded = world.tessr(clone, "check", "--tree", "staged", "--json")
    assert guarded.code == 1 and ("E-CONVERGE-PREFIX", "registries.adr.prefix") in [
        (error["code"], error["location"]) for error in errors_of(guarded)], guarded.out

    configured(world, clone, with_prefix(NO_GLOBAL, "adr", "PROP", "DEC").replace(
        'path = "docs/adr"', 'path = "docs/decisions"'))
    declared = world.tessr(clone, "check", "--tree", "staged", "--json")
    assert (declared.code, [(error["code"], error["location"]) for error in errors_of(declared)]) == (
        1, [("E-CHECK-DECLARE", ".tessera/registries.toml")]), declared.out
    assert declared.json()["arms_run"] == ["C1"], declared.json()["arms_run"]


def test_ac282_a_prefix_another_ledger_records_is_refused_at_global_prefix(world):
    # refs: AC-282
    """`global.prefix` changed to `OLD`, which the Ledger of the withdrawn Registry `old` records: refused as `adr`'s
    is."""
    registries = REGISTRIES.replace('names = ["Decisions"]\n', "").replace('names = ["Rulings"]\n', "")
    _, clone = landed(world, registries + OLD)
    minted = world.tessr(clone, "mint", "old", "Old", "--json")
    assert minted.code == 0, minted.out
    assert world.tessr(clone, "retire", "--now", "OLD-1").code == 0
    (clone / minted.json()["path"]).unlink()
    configured(world, clone, registries)
    land(world, clone, "withdraw old")
    configured(world, clone, registries.replace('prefix = "WORD"', 'prefix = "OLD"'))
    staged = world.tessr(clone, "check", "--tree", "staged", "--json")
    assert staged.code == 1 and ("E-CONVERGE-PREFIX", "global.prefix") in [
        (error["code"], error["location"]) for error in errors_of(staged)], staged.out


def test_ac282_the_global_prefix_changes_the_same_way(world):
    """`global.prefix` changed in a commit of its own (the contract's `TERM` spelled `WORD`, its new prefix `NAME`):
    judged by its own configuration, `configuration: staged (edits global)`. The token `WORD-1` is refused
    `E-CITE-NAME-NUMBER` before the change, and still after it, never `E-CITE-STALE`, its `next:` the name to write, and
    the fix plan plans no rewrite of it (AC-432, ADR-23.2.10); the name citation of the row, `Ledger`, unchanged."""
    _, clone = landed(world)
    minted = world.tessr(clone, "mint", "global", "Ledger", "--json")
    assert (minted.code, minted.json()["id"]) == (0, "WORD-1"), minted.out + minted.err
    write_lf(clone / "docs/g.md", "See WORD-1, the Ledger.\n")
    land(world, clone, "a name, cited by its number and by its name")
    before = errors_of(world.tessr(clone, "check", "--tree", "HEAD", "--json"))
    assert [(error["code"], error["location"], error["next"]) for error in before] == [
        ("E-CITE-NAME-NUMBER", "docs/g.md:1:5", "write the name Ledger in its place")], before
    configured(world, clone, config_text(clone).replace('prefix = "WORD"', 'prefix = "NAME"'))
    human = world.tessr(clone, "check", "--verbose", "--tree", "staged")
    assert human.code == 1 and stamp_block(human.out).configuration == "configuration: staged (edits global)", \
        human.out + human.err
    payload = world.tessr(clone, "check", "--tree", "staged", "--json")
    errors = errors_of(payload)
    assert [(error["code"], error["location"], error["next"]) for error in errors] == [
        ("E-CITE-NAME-NUMBER", "docs/g.md:1:5", "write the name Ledger in its place")], payload.out
    planned = world.tessr(clone, "fix", "--plan", "--json").json()["fix_plan"]
    assert (planned["planned"], planned["diff"]) == (0, ""), planned
    resolved = world.tessr(clone, "resolve", "NAME-1", "--tree", "staged", "--json")
    assert resolved.code == 0, resolved.out


# -- a Registry's key is permanent ------------------------------------------------------------------------------

KEY_MESSAGE = "a registry's key is permanent: adr names the ledger refs/tessera/alloc/adr that granted its numbers"
KEY_NEXT = "keep [registries.adr], and change its prefix, title, storage or forms under that key"


def assert_key_refused(world, clone: Path, text: str) -> None:
    configured(world, clone, text.replace("[registries.adr", "[registries.decisions"))
    refused = world.tessr(clone, "check", "--tree", "staged", "--json")
    errors = errors_of(refused)
    assert (refused.code, [(error["code"], error["location"]) for error in errors]) == (
        1, [("E-CONVERGE-PREFIX", "registries.decisions.prefix")]), refused.out
    assert (errors[0]["message"], errors[0]["next"]) == (KEY_MESSAGE, KEY_NEXT), errors[0]


def test_ac282_a_registrys_key_is_permanent(world):
    """Refused whether or not another declared Registry's Ledger is in the clone: with every Ledger, without `rul`'s,
    and in a fresh clone that fetched none, never `E-CHECK-LEDGER` with a fetch."""
    remote, clone = landed(world)
    assert_key_refused(world, clone, REGISTRIES)
    world.git(clone, "update-ref", "-d", "refs/tessera/fetched/origin/rul")
    assert_key_refused(world, clone, REGISTRIES)
    fresh = world.clone(remote, "fresh")
    assert not world.git(fresh, "for-each-ref", "refs/tessera/"), "a fresh clone has fetched no Ledger"
    assert_key_refused(world, fresh, REGISTRIES)
    assert NEXT_FETCH not in world.tessr(fresh, "check", "--tree", "staged").err


def test_ac282_a_registrys_key_is_permanent_in_a_single_registry_clone(world):
    _, clone = landed(world, ADR_ONLY)
    assert_key_refused(world, clone, ADR_ONLY)


def test_ac282_a_renamed_key_under_a_former_prefix_is_refused_the_same_way(world):
    _, clone = landed(world)
    renamed_adr(world, clone)
    land(world, clone, "adr's prefix is DEC")
    assert_key_refused(world, clone, REGISTRIES)


# -- two clones, one verdict --------------------------------------------------------------------------------

def test_ac282_two_clones_print_byte_identical_findings(world):
    remote, first = landed(world, name="first")
    configured(world, first, with_prefix(config_text(first), "adr", "PROP", "DEC"))
    commit = world.commit_all(first, "adr's prefix is DEC, without its rewrites")
    world.git(first, "push", "-q", "origin", "HEAD:refs/heads/prefix")
    second = world.clone(remote, "second")
    assert world.tessr(second, "setup", "converge").code == 0
    world.git(second, "fetch", "-q", "origin", "prefix")
    outputs = []
    for clone in (first, second):
        human = world.tessr(clone, "check", "--tree", commit)
        machine = world.tessr(clone, "check", "--tree", commit, "--json")
        assert human.code == machine.code == 1, human.err
        outputs.append((human.out, human.err, machine.out))
    assert outputs[0] == outputs[1], "two clones of one tree, ledgers and configuration differ"


RELAXED = REGISTRIES.replace('cite_policy = "strict"\n', "", 1)
"""The fixture under the default cite policy, `relaxed` (ADR-7.2)."""


def test_ac466_a_padded_token_in_a_former_prefix_is_stale_and_fix_keeps_its_digits(world):
    _, clone = landed(world, RELAXED, "relaxed")
    write_lf(clone / "docs/padded.md", "See PROP-001 in prose.\n")
    world.commit_all(clone, "padded")
    configured(world, clone, with_prefix(config_text(clone), "adr", "PROP", "DEC"))
    found = [error for error in errors_of(world.tessr(clone, "check", "--tree", "staged", "--json"))
             if error["location"] == "docs/padded.md:1:5"]
    assert [error["code"] for error in found] == ["E-CITE-STALE"], found
    applied = world.tessr(clone, "fix", "--json")
    assert applied.code == 0, applied.out + applied.err
    assert (clone / "docs/padded.md").read_text("utf-8") == "See DEC-001 in prose.\n"
