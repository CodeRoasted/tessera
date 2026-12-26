"""`tessr setup clear` and the reinstall it leaves for (ADR-13, ADR-26.2.22, ADR-6.2; RUL-159): AC-354, the parts that
need neither `tessr setup horizon`, the horizon's gate nor the history read's one identity per number.

The invariant under test first: a clear removes what Tessera installed and frees no number; a reinstall reads the
history again from the horizon the witness records. Every remote is a local bare repository; nothing touches a network
remote. Every `--plan` proves that it wrote nothing."""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from support.mcp import engine_post
from support.printed import clear_undo
from support.recovery import cleared, diff_state, first_run, git_state, next_line, planned, raw_commit, shell
from support.world import write_lf
from support.terminal import interrupted_at_prompt
from tessr.foundation.gitio import Git

CLEARING = re.compile(r'git commit -m "Clear Tessera" -- (\S.*?) && git push origin main && tessr setup clear --plan')
"""The line that lands the first run, and the files that it names."""

CLEARED = "refs/tessera/cleared"
CONFIG = """\
schema = 15

[project]
name = "acme"

[registries.adr]
prefix = "ADR"
title = "Architecture decision records"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[global]
key = "lexicon"
prefix = "TERM"
files = ["docs/lexicon.md"]

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""
LEXICON = "# Names\n\n| Name | Aliases |\n|---|---|\n"
USER_LINE = "My own line, outside Tessera's block."


# -- helpers ----------------------------------------------------------------------------------------------------

def written(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    write_lf(path, text)


def payload(result):
    return json.loads(result.out)


def ok(result, what):
    assert result.code == 0, f"{what}: exit {result.code}\nstdout: {result.out}\nstderr: {result.err}"
    return payload(result) if result.out.startswith("{") else result


def refused(result, code, what):
    error = result.error()
    errors = error if isinstance(error, list) else [error]
    assert result.code == 1 and [item["code"] for item in errors] == [code], \
        f"{what}: expected exit 1 and [{code}], found exit {result.code}\nstdout: {result.out}\nstderr: {result.err}"
    return errors[0]


def commit_pushed(world, repo: Path, message: str) -> str:
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "-m", message)
    world.git(repo, "push", "-q", "origin", "main")
    return world.git(repo, "rev-parse", "HEAD")


class Fixture:
    def __init__(self, remote: Path, a: Path, b: Path, s1: str, adopted_at: str):
        self.remote, self.a, self.b, self.s1, self.adopted_at = remote, a, b, s1, adopted_at


def installed(world, horizon: bool = True) -> Fixture:
    """AC-354's fixture, as far as this build declares it: a remote whose default branch declares `adr` (ADR-1 to ADR-5
    stated, ADR-4 deleted before the declaration and recorded removed, ADR-3 retired, its file kept) and a Global
    registry, `[horizon] start` at S1 (the commit adding the documents) unless `horizon` is False, `tessr setup agents`
    and `tessr setup hooks` run and committed, a user's own line appended to `CLAUDE.md` outside Tessera's block; the
    clone `a` that did it and the clone `b` that converged, whose high-water marks name the Ledgers' heads."""
    remote = world.bare()
    seed = world.repo("seed")
    for number in range(1, 6):
        written(seed / f"docs/adr/ADR-{number}.md", f"# ADR-{number} — Decision {number}\n\nBody {number}.\n")
    written(seed / "docs/lexicon.md", LEXICON)
    write_lf(seed / "CLAUDE.md", "# Acme\n")
    s1 = world.commit_all(seed, "S1: the documents")
    world.git(seed, "rm", "-q", f"docs/adr/ADR-{4}.md")
    world.commit_all(seed, "ADR-4 deleted")
    world.write_config(seed, CONFIG + (f'\n[horizon]\nstart = "{s1}"\n' if horizon else ""))
    world.commit_all(seed, "configuration")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    a = world.clone(remote, "a")
    ok(world.tessr(a, "setup", "converge", "--json"), "converge in a")
    ok(world.tessr(a, "retire", "--now", "ADR-3", "--force", "--reason", "done", "--json"), "retire ADR-3")
    ok(world.tessr(a, "setup", "agents", "--edit", "CLAUDE.md", "--json"), "setup agents")
    ok(world.tessr(a, "setup", "hooks", "--json"), "setup hooks")
    with open(a / "CLAUDE.md", "a", encoding="utf-8", newline="\n") as handle:
        handle.write(USER_LINE + "\n")
    adopted_at = commit_pushed(world, a, "agents, attributes and a user's line")
    b = world.clone(remote, "b")
    ok(world.tessr(b, "setup", "converge", "--json"), "converge in b")
    assert set(json.loads((b / ".git/tessera/high-water.json").read_text("utf-8"))) == {"adr", "lexicon"}
    return Fixture(remote, a, b, s1, adopted_at)


# -- AC-354: the plan, the refusals, the apply ------------------------------------------------------------------

def test_ac354_the_plan_lists_what_tessera_installed_and_writes_nothing(world):
    """AC-354 as AC-462 rewrites it: the first plan lists the tree part and each ref of the remote as waiting, outside
    its digest; once the commit that removes the configuration has landed, the second lists the ledgers, the witness
    and the clone's part."""
    fixture = installed(world)
    a = fixture.a
    plan = planned(world, a, fixture.remote)
    tracked = sorted(path for path in world.git(a, "ls-files", ".tessera").splitlines())
    assert plan["files"] == tracked and ".tessera/registries.toml" in tracked, plan["files"]
    assert [(item["path"], item["by"], item["whole"]) for item in plan["blocks"]] == [
        (".gitattributes", "tessr setup converge", True), ("CLAUDE.md", "tessr setup agents", False)], plan["blocks"]
    assert plan["whole"] == ["llms.txt", ".claude/plugins/.claude-plugin/marketplace.json",
                             ".claude/plugins/tessera/.claude-plugin/plugin.json",
                             ".claude/plugins/tessera/hooks/hooks.json",
                             ".claude/plugins/tessera/skills/tessera-lookup/SKILL.md",
                             ".claude/skills/tessera-map/SKILL.md", ".claude/skills/tessera/SKILL.md"], plan["whole"]
    assert plan["hooks"] == [".git/hooks/pre-commit", ".git/hooks/pre-merge-commit", ".git/hooks/post-merge",
                             ".git/hooks/post-rewrite"], plan["hooks"]
    assert (plan["runtime"], plan["refs"], plan["remote_refs"], plan["witness"]) == (None, [], [], None), plan
    remote_refs = world.remote_refs(fixture.remote)
    assert {item["ref"]: item["head"] for item in plan["waiting"]} == remote_refs, (plan["waiting"], remote_refs)
    assert sorted(remote_refs) == ["refs/tessera/alloc/adr", "refs/tessera/alloc/lexicon"], remote_refs
    user = (a / "CLAUDE.md").read_text("utf-8").splitlines().index(USER_LINE) + 1
    assert [item for item in plan["kept"] if item["path"] == "CLAUDE.md"] == [
        {"path": "CLAUDE.md", "line": 1, "text": "# Acme"}, {"path": "CLAUDE.md", "line": user, "text": USER_LINE}], \
        plan["kept"]
    main = world.git(a, "rev-parse", "origin/main")
    assert plan["read"] == main and "horizon" not in plan, plan

    text = ok(world.tessr(a, "setup", "clear", "--plan"), "the plan as text").out
    lines = text.splitlines()
    for line in (".tessera/registries.toml", ".git/hooks/pre-commit", ".git/hooks/pre-merge-commit",
                 ".git/hooks/post-merge", ".git/hooks/post-rewrite"):
        assert any(shown.startswith("delete ") and line in shown for shown in lines), (line, text)
    for line in ("delete llms.txt, which tessr setup agents wrote", f"keep CLAUDE.md:{user}: {USER_LINE}",
                 f"digest {plan['digest']}"):
        assert line in lines, f"the plan lacks {line!r}:\n{text}"
    assert any(line.startswith("remove lines ") and line.endswith("of CLAUDE.md, the block tessr setup agents wrote")
               for line in lines), text
    assert lines[lines.index(f"digest {plan['digest']}") + 1:] == [
        f"after main declares no registry: delete {ref} at {head} on origin" for ref, head in sorted(remote_refs.items())
    ], text

    second = first_run(world, a, fixture.remote)
    assert second["phase"] == "ledgers" and second["runtime"] == ".git/tessera/", second
    clone_refs = world.git(a, "for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/").splitlines()
    assert [f"{item['ref']} {item['head']}" for item in second["refs"]] == clone_refs and clone_refs, second["refs"]
    assert {item["ref"]: item["head"] for item in second["remote_refs"]} == remote_refs, second["remote_refs"]
    witness = second["witness"]
    assert (witness["ref"], witness["parent"], witness["start"]) == (CLEARED, None, fixture.s1), witness
    assert witness["counters"] == [{"prefix": "ADR", "counter": 5}], witness
    assert second["not_rebuilt"] == [{"id": "ADR-3", "state": "retired",
                                      "after": "its file stands: adopted active again"}], second["not_rebuilt"]
    assert second["read"] == world.git(a, "rev-parse", "origin/main") != main, second
    text = ok(world.tessr(a, "setup", "clear", "--plan"), "the second plan as text").out
    lines = text.splitlines()
    for line in ("delete .git/tessera/, once the engine stops", "ADR-3 retired, its file stands: adopted active again",
                 f"create {CLEARED} on origin to {witness['commit']}, recording the horizon {fixture.s1} and the "
                 "counter ADR 5",
                 f"delete refs/tessera/alloc/adr at {remote_refs['refs/tessera/alloc/adr']} on origin"):
        assert line in lines, f"the second plan lacks {line!r}:\n{text}"
    assert lines[-1] == f"digest {second['digest']}", text


def test_ac354_the_apply_is_confirmed_removes_what_tessera_installed_and_keeps_the_documents(world):
    fixture = installed(world)
    a, remote = fixture.a, fixture.remote
    plan = planned(world, a, remote)
    before = world.remote_refs(remote)
    documents = {path: (a / path).read_bytes() for path in world.git(a, "ls-files", "docs").splitlines()}
    for argv, code in ((("--json",), "E-CLEAR-CONFIRM"), (("--confirm", "other", "--digest", plan["digest"], "--json"),
                                                            "E-CLEAR-CONFIRM"),
                       (("--confirm", "acme", "--json"), "E-CLEAR-CONFIRM"),
                       (("--confirm", "acme", "--digest", "0" * 16, "--json"), "E-CLEAR-MOVED")):
        refused(world.tessr(a, "setup", "clear", *argv), code, f"setup clear {argv}")
        assert world.remote_refs(remote) == before
    for body in ({"plan": True}, {"plan": False, "confirm": "acme", "digest": plan["digest"]}):
        status, data = engine_post(world, a, "POST", "/v1/clear", body)
        assert (status, json.loads(data)["error"]["code"]) == (422, "E-MCP-READONLY"), data
    assert world.remote_refs(remote) == before

    applied = world.tessr(a, "setup", "clear", "--confirm", "acme", "--digest", plan["digest"])
    assert applied.code == 0, applied.out + applied.err
    assert world.remote_refs(remote) == before, "the first run moves nothing on the remote"
    assert world.git(a, "for-each-ref", "refs/tessera/") != "" and (a / ".git/tessera").is_dir()
    assert not any((a / ".git/hooks" / hook).exists() for hook in ("pre-commit", "pre-merge-commit", "post-merge", "post-rewrite"))
    assert {path: (a / path).read_bytes() for path in documents} == documents
    claude = (a / "CLAUDE.md").read_text("utf-8")
    assert claude == f"# Acme\n\n{USER_LINE}\n", claude
    staged = world.git(a, "diff", "--cached", "--name-status").splitlines()
    assert "M\tCLAUDE.md" in staged and "D\t.tessera/registries.toml" in staged and "D\tllms.txt" in staged, staged
    assert "D\t.gitattributes" in staged, staged
    assert not any(line.startswith(("??", " M", " D")) for line in world.git(
        a, "status", "--porcelain", "--untracked-files=all").splitlines()), "every change is staged"
    assert applied.out.splitlines()[0] == "clear: staged", "nothing landed: the first run stages"
    [undo] = [line for line in applied.out.splitlines() if line.startswith("if this clear was a mistake: ")]
    named = clear_undo(world, a, undo.removeprefix("if this clear was a mistake: "), hooks=True)
    assert named == sorted(line.split("\t", 1)[1] for line in staged), undo
    then = next_line(applied.out)
    then_named = CLEARING.fullmatch(then)
    assert then_named and sorted(shlex.split(then_named[1])) == named, applied.out
    shell(world, a, then)

    second = planned(world, a, remote)
    assert second["project"] == "a", second
    second_applied = world.tessr(a, "setup", "clear", "--confirm", "a", "--digest", second["digest"])
    assert second_applied.code == 0, second_applied.out + second_applied.err
    after = world.remote_refs(remote)
    assert sorted(after) == [CLEARED], after
    witness = after[CLEARED]
    assert witness == second["witness"]["commit"], (witness, second["witness"])
    assert world.ledger_file(remote, witness, "start") == f"{fixture.s1}\n"
    assert world.ledger_file(remote, witness, "cleared") == "".join(
        f"{ref}\t{head}\n" for ref, head in sorted(before.items()))
    assert world.git(a, "ls-remote", "origin", CLEARED).split()[0] == witness
    assert world.git(a, "for-each-ref", "refs/tessera/") == ""
    assert not (a / ".git/tessera").exists(), sorted((a / ".git/tessera").rglob("*"))
    assert "next: " not in second_applied.out, "the second run stages nothing"

    again = world.tessr(a, "setup", "clear", "--plan")
    assert (again.code, again.out.strip()) == (0, "nothing to clear"), again.out + again.err
    quiet = ok(world.tessr(a, "setup", "clear", "--plan", "--json"), "the third plan")
    assert quiet["nothing"] is True, quiet
    held = git_state(world, a, remote)
    ok(world.tessr(a, "setup", "clear", "--confirm", "a", "--digest", quiet["digest"], "--json"), "a third apply")
    assert not diff_state(held, git_state(world, a, remote)), "a third apply wrote"
    assert world.remote_refs(remote) == after


@pytest.mark.skipif(os.name == "nt" or not os.geteuid(), reason="this account deletes from every folder")
def test_ac354_a_clear_that_landed_prints_its_answer_though_its_runtime_folder_cannot_be_deleted(world):
    """The remote's part is done, so what it deleted and each Ledger's way back are printed; the folder left is named."""
    fixture = installed(world)
    a, remote = fixture.a, fixture.remote
    shell(world, a, next_line(ok_text(world, a, planned(world, a, remote))))
    second = planned(world, a, remote)
    returns = [f"if {second['branch']} declares {item['registry']} again: {item['command']}" for item in second["returns"]]
    assert returns, "the premise: a Ledger has a way back"
    kept = a / ".git/tessera/kept"
    kept.mkdir()
    write_lf(kept / "note", "Of the account.\n")
    kept.chmod(0o500)
    try:
        applied = world.tessr(a, "setup", "clear", "--confirm", second["project"], "--digest", second["digest"])
    finally:
        kept.chmod(0o755)
    assert sorted(world.remote_refs(remote)) == [CLEARED], "the premise: the clear landed"
    assert "Traceback" not in applied.err, applied.out + applied.err
    assert {"clear: landed", *returns} <= set(applied.out.splitlines()), applied.out + applied.err
    assert ".git/tessera" in applied.err and "deleted the runtime state" not in applied.out, applied.out + applied.err


def ok_text(world, repo: Path, plan: dict) -> str:
    result = world.tessr(repo, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"])
    assert result.code == 0, result.out + result.err
    return result.out


def test_ac354_a_reinstall_starts_from_the_witness_and_reopens_no_number(world):
    fixture = installed(world)
    a, b = fixture.a, fixture.b
    plan, _ = cleared(world, a, fixture.remote)

    drafted = world.tessr(a, "init", "--defaults")
    assert drafted.code == 0, drafted.out + drafted.err
    lines = drafted.out.splitlines()
    assert f"horizon: {fixture.s1[:12]}, the newest ever declared on main" in lines, drafted.out
    assert lines[-2:-1] == ["to move it further: tessr setup horizon <commit>"] and lines[-1].startswith("next: "), \
        drafted.out
    assert f'[horizon]\nstart = "{fixture.s1}"\n' in (a / ".tessera/registries.toml").read_text("utf-8")
    shell(world, a, next_line(drafted.out))
    ok(world.tessr(a, "setup", "converge", "--json"), "the reinstall converges")
    entries = world.ledger_file(a, "refs/tessera/fetched/origin/adr", "entries").splitlines()
    assert [line.split("\t")[:2] for line in entries] == [["1", "active"], ["2", "active"], ["3", "active"],
                                                        ["4", "removed"], ["5", "active"]], entries
    assert ok(world.tessr(a, "mint", "adr", "Six", "--json"), "mint in a")["id"] == "ADR-6"

    world.git(b, "pull", "-q", "--ff-only")
    minted = world.tessr(b, "mint", "adr", "From b", "--json")
    assert (minted.code, payload(minted).get("id")) == (0, "ADR-7"), minted.out + minted.err
    marks = json.loads((b / ".git/tessera/high-water.json").read_text("utf-8"))
    assert "lexicon" not in marks and marks["adr"]["counter"] == 7, marks


def reinstalled_behind(world) -> tuple[Fixture, dict]:
    """AC-354's fixture, `adr`'s Ledger moved on in `a` after `b` last saw it (ADR-6 and ADR-7), then cleared and
    reinstalled from `a`, so `b` never fetched the head the witness lists as deleted; `b` pulled the reinstall.
    Returns the fixture and `b`'s marks before its first fetch since the clear."""
    fixture = installed(world)
    a, b = fixture.a, fixture.b
    seen = json.loads((b / ".git/tessera/high-water.json").read_text("utf-8"))
    assert seen["adr"]["counter"] == 5, seen
    for title in ("Six", "Seven"):
        ok(world.tessr(a, "mint", "adr", title, "--json"), f"mint {title} in a")
    world.git(a, "push", "-q", "origin", "main")
    cleared(world, a, fixture.remote)
    listed = world.git(a, "cat-file", "-p", f"{world.remote_refs(fixture.remote)[CLEARED]}:cleared")
    gone = [line.split()[1] for line in listed.splitlines() if line.split()[0] == "refs/tessera/alloc/adr"]
    assert gone and world.git(b, "cat-file", "-t", gone[0], check=False) != "commit", (
        "b never fetched the cleared head", listed)
    drafted = world.tessr(a, "init", "--defaults")
    assert drafted.code == 0, drafted.out + drafted.err
    shell(world, a, next_line(drafted.out))
    ok(world.tessr(a, "setup", "converge", "--json"), "the reinstall converges")
    world.git(b, "pull", "-q", "--ff-only")
    return fixture, seen


def test_ac354_a_mark_older_than_the_cleared_head_this_clone_never_fetched_is_dropped(world):
    """The witness lists the head the clear deleted, which `b` never fetched, so ancestry cannot place `b`'s mark;
    the witness's counter for ADR, at or above the mark's, does: the reinstall grants no number at or below it. `b`'s
    fetch drops the mark, and its mint takes the next number, never asked to join the cleared history."""
    fixture, _ = reinstalled_behind(world)
    b = fixture.b
    ok(world.tessr(b, "system", "fetch", "--json"), "b's fetch after the reinstall")
    marks = json.loads((b / ".git/tessera/high-water.json").read_text("utf-8"))
    assert marks.get("adr", {}).get("counter") != 5, ("the fetch drops the mark the witness covers", marks)
    minted = world.tessr(b, "mint", "adr", "From b", "--json")
    assert (minted.code, payload(minted).get("id")) == (0, "ADR-8"), minted.out + minted.err


@pytest.mark.parametrize("key, counter, dropped", [("adr", 7, True), ("adr", 8, False), ("other", 5, False)])
def test_ac354_a_mark_this_clone_cannot_place_is_dropped_up_to_the_witness_counter_and_refused_otherwise(
        world, key, counter, dropped):
    """The witness records ADR at counter 7. A mark of `adr` at 7 is covered, as at 5, and dropped. A mark above it
    names numbers the witness does not hold, and a mark of another Registry is no clear the witness lists: the fetch
    refuses either `E-ALLOC-REGRESSION`, keeping the mark, and writes one other alone: `adr`'s, where the clone has none,
    at the head its view held before the fetch (AC-130). The mark is written by hand, as a clone that saw a head
    another history granted would hold it."""
    fixture, seen = reinstalled_behind(world)
    b = fixture.b
    path = b / ".git/tessera/high-water.json"
    held = {name: mark for name, mark in json.loads(path.read_text("utf-8")).items() if name != "adr"}
    of_other = {"counter": f"{counter}\n", "registry": "other\n", "prefixes": "OTH\n"}
    head = seen["adr"]["ledger"] if key == "adr" else raw_commit(world, b, of_other, f"Ledger other at {counter}")
    written_marks = {**held, key: {"ledger": head, "counter": counter}}
    write_lf(path, json.dumps(written_marks))
    viewed = world.git(b, "rev-parse", "refs/tessera/fetched/origin/adr")
    brought = {"ledger": viewed, "counter": int(world.ledger_file(b, viewed, "counter"))}
    fetched = world.tessr(b, "system", "fetch", "--json")
    marks = json.loads(path.read_text("utf-8"))
    if dropped:
        ok(fetched, f"b's fetch, its mark of {key} at {counter}")
        assert marks.get(key, {}).get("ledger") != seen["adr"]["ledger"], ("the fetch drops the covered mark", marks)
        return
    error = refused(fetched, "E-ALLOC-REGRESSION", f"a mark of {key} at {counter}")
    assert error["location"] == f"refs/tessera/alloc/{key}", error
    assert marks == (written_marks if key == "adr" else {**written_marks, "adr": brought}), ("the refused fetch keeps the mark", marks)


@pytest.mark.parametrize("prefixes", [("ADR", "XDR"), ()])
def test_ac354_a_mark_whose_ledger_records_a_prefix_the_witness_does_not_or_none_is_refused(world, prefixes):
    """The witness covers a mark it cannot place only for every prefix the mark's Ledger records: one that records
    XDR beside ADR names numbers under XDR the witness holds no counter for, and one that records no prefix, which
    only a pre-release build wrote, names none the witness can be read for. The fetch refuses either
    `E-ALLOC-REGRESSION`, keeping the mark; each Ledger head is written with git's plumbing alone."""
    fixture, _ = reinstalled_behind(world)
    b = fixture.b
    files = {"counter": "5\n", "registry": "adr\n", **({"prefixes": "".join(f"{p}\n" for p in prefixes)} if prefixes
                                                         else {})}
    head = raw_commit(world, b, files, "Ledger adr at 5")
    path = b / ".git/tessera/high-water.json"
    written_marks = {**json.loads(path.read_text("utf-8")), "adr": {"ledger": head, "counter": 5}}
    write_lf(path, json.dumps(written_marks))
    error = refused(world.tessr(b, "system", "fetch", "--json"), "E-ALLOC-REGRESSION",
                    f"a mark whose Ledger records {list(prefixes)}")
    assert error["location"] == "refs/tessera/alloc/adr", error
    assert json.loads(path.read_text("utf-8")) == written_marks, "the refused fetch keeps the mark"


def test_ac354_a_mark_the_witness_lists_deleted_and_does_not_cover_is_refused_with_the_resets_plan(world):
    """ADR-13.2, rule 4: the witness lists the Global registry's Ledger deleted, the reinstall did not declare it
    again, and `b`'s mark of it names a head the witness neither lists nor covers (it records no counter for TERM). The
    fetch refuses `E-ALLOC-REGRESSION`, keeping the mark, its `next:` the reset's plan, never the push of the head."""
    fixture, _ = reinstalled_behind(world)
    b = fixture.b
    assert "refs/tessera/alloc/lexicon" not in world.remote_refs(fixture.remote), "the reinstall declared no Global registry"
    head = raw_commit(world, b, {"counter": "1\n", "registry": "lexicon\n", "prefixes": "TERM\n"}, "Ledger lexicon")
    path = b / ".git/tessera/high-water.json"
    written_marks = {**json.loads(path.read_text("utf-8")), "lexicon": {"ledger": head, "counter": 1}}
    write_lf(path, json.dumps(written_marks))
    fetched = world.tessr(b, "system", "fetch", "--json")
    error = refused(fetched, "E-ALLOC-REGRESSION", "a mark the witness lists deleted and does not cover")
    assert (error["location"], error["next"]) == ("refs/tessera/alloc/lexicon", "tessr ledger reset lexicon --plan"), \
        error
    assert "git push" not in fetched.out and "update-ref" not in fetched.out, fetched.out
    assert json.loads(path.read_text("utf-8")) == written_marks, "the refused fetch keeps the mark"


def test_ac354_with_no_horizon_the_witness_holds_no_start_and_the_reinstall_reads_from_the_root(world):
    fixture = installed(world, horizon=False)
    a = fixture.a
    plan, _ = cleared(world, a, fixture.remote)
    assert plan["witness"]["start"] is None, plan["witness"]
    witness = world.remote_refs(fixture.remote)[CLEARED]
    assert world.ledger_file(fixture.remote, witness, "start") is None
    drafted = world.tessr(a, "init", "--defaults")
    assert drafted.code == 0 and "horizon:" not in drafted.out, drafted.out
    assert "[horizon]" not in (a / ".tessera/registries.toml").read_text("utf-8")
    shell(world, a, next_line(drafted.out))
    ok(world.tessr(a, "setup", "converge", "--json"), "the reinstall converges")
    assert ok(world.tessr(a, "mint", "adr", "Six", "--json"), "mint")["id"] == "ADR-6"
    removed = f"docs/adr/ADR-{4}.md"
    write_lf(a / removed, "# ADR-4 — Again\n\nBody.\n")
    refused(world.tessr(a, "adopt", removed, "--json"), "E-ADOPT-NUMBER-TAKEN", "adopting ADR-4 again")


def spawned_by(monkeypatch) -> list[tuple[str, ...]]:
    """Every git process started from now on, by its arguments, the `git rev-parse` that says where an object store
    lies (ADR-29.2.5) aside, at most one for each."""
    spawned: list[tuple[str, ...]] = []
    located: list[str] = []
    real = Git.popen

    def popen(self, args, *rest):
        if "--show-object-format" not in args:
            spawned.append(tuple(args))
        else:
            located.append(str(self.worktree))
            assert len(set(located)) == len(located), f"asked twice where a store lies: {located}"
        return real(self, args, *rest)

    monkeypatch.setattr(Git, "popen", popen)
    return spawned


def subcommands(spawned: list[tuple[str, ...]]) -> list[str]:
    return [next(arg for arg in args if not arg.startswith("-") and "=" not in arg) for args in spawned]


def test_ac354_the_newest_horizon_reads_the_clones_view_of_the_witness_offline_and_walks_only_without_one(
        world, monkeypatch):
    """In the second clone, whose fetch brought the witness, the read starts no `git log` and opens no connection to
    the remote, an unreachable remote included; in the clearing clone, whose refs the clear removed, it walks the
    configuration's history once and finds the same start."""
    from tessr.citations.horizon import newest_horizon

    fixture = installed(world)
    a, b = fixture.a, fixture.b
    plan, _ = cleared(world, a, fixture.remote)
    world.git(b, "fetch", "-q", "origin", "+refs/tessera/cleared:refs/tessera/fetched-cleared/origin")
    world.git(b, "remote", "set-url", "origin", str(world.root / "unreachable.git"))
    main = world.git(b, "rev-parse", "origin/main")
    spawned = spawned_by(monkeypatch)
    assert newest_horizon(Git(b), "origin", main) == fixture.s1
    verbs = subcommands(spawned)
    assert "log" not in verbs and "ls-remote" not in verbs and "fetch" not in verbs, spawned
    spawned.clear()
    assert newest_horizon(Git(a), "origin", world.git(a, "rev-parse", "origin/main")) == fixture.s1
    walked = subcommands(spawned)
    assert walked.count("log") == 1 and walked[walked.index("log") + 1:] == ["cat-file"], spawned
    monkeypatch.undo()



def test_ac354_a_clone_holding_a_ledger_head_still_walks_the_history_for_a_reinstalls_start(world, monkeypatch):
    """ADR-6.2: while the Desired state holds no configuration, the gate always walks: Ledger heads fetched before a
    clear are records of an older state, so the second clone, which holds them and has not fetched the witness, reads
    the history once, one path-limited `git log`, and refuses a start older than the newest it finds."""
    from tessr.citations.horizon import reinstall_refusal

    fixture = installed(world)
    a, b = fixture.a, fixture.b
    plan, _ = cleared(world, a, fixture.remote)
    world.git(b, "fetch", "-q", "origin", "main")
    assert world.git(b, "for-each-ref", "refs/tessera/fetched/origin/"), "the second clone holds no Ledger head"
    spawned = spawned_by(monkeypatch)
    judged = {"allocator": {"remote": "origin"}, "horizon": {"start": fixture.s1}}
    assert reinstall_refusal(Git(b), judged, None, world.git(b, "rev-parse", "origin/main")) is None
    assert subcommands(spawned).count("log") == 1, spawned
    monkeypatch.undo()


def test_ac354_a_reinstalls_start_is_the_newest_of_the_ledger_heads_and_the_witness_with_no_history_to_walk(world):
    """ADR-6.2: the gate takes the newest of the clone's Ledger heads, its view of the witness and the history's start.
    With no history to walk, the second clone, holding Ledger heads that record S1, and the clearing clone, holding
    the witness's view alone once fetched, each refuse a configuration that declares no start, the key removed."""
    from tessr.citations.horizon import reinstall_refusal

    fixture = installed(world)
    a, b = fixture.a, fixture.b
    plan, _ = cleared(world, a, fixture.remote)
    judged = {"allocator": {"remote": "origin"}}
    assert world.git(b, "for-each-ref", "refs/tessera/fetched/origin/"), "the second clone holds no Ledger head"
    by_heads = reinstall_refusal(Git(b), judged, None, None)
    assert by_heads is not None and by_heads.code == "E-CHECK-START", by_heads
    assert world.git(a, "for-each-ref", "refs/tessera/") == ""
    world.git(a, "fetch", "-q", "origin", "+refs/tessera/cleared:refs/tessera/fetched-cleared/origin")
    by_witness = reinstall_refusal(Git(a), judged, None, None)
    assert by_witness is not None and by_witness.code == "E-CHECK-START", by_witness

# -- AC-354: Local mode, and a clear interrupted between its two parts ------------------------------------------

def test_ac354_in_local_mode_the_remote_part_is_one_transaction_and_the_witness_stays(world):
    repo = world.repo("local")
    for number in (1, 2):
        written(repo / f"docs/adr/ADR-{number}.md", f"# ADR-{number} — Decision\n\nBody.\n")
    written(repo / "docs/lexicon.md", LEXICON)
    world.write_config(repo, CONFIG, "")
    world.commit_all(repo, "configuration")
    ok(world.tessr(repo, "setup", "converge", "--json"), "converge")
    heads = world.remote_refs(repo, "refs/tessera/")
    first = planned(world, repo, None)
    assert first["mode"] == "local" and first["phase"] == "tree", first
    assert {item["ref"]: item["head"] for item in first["waiting"]} == heads, first["waiting"]
    applied = ok(world.tessr(repo, "setup", "clear", "--confirm", "acme", "--digest", first["digest"]),
                 "the first run in local mode")
    assert next_line(applied.out) == \
        'git commit -m "Clear Tessera" -- .tessera/registries.toml && tessr setup clear --plan', applied.out
    assert world.remote_refs(repo, "refs/tessera/") == heads, "the first run deletes no ledger"
    shell(world, repo, next_line(applied.out))
    plan = planned(world, repo, None)
    assert plan["mode"] == "local" and plan["phase"] == "ledgers" and plan["refs"] == [], plan
    assert {item["ref"]: item["head"] for item in plan["remote_refs"]} == heads, plan["remote_refs"]
    ok(world.tessr(repo, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"], "--json"),
       "the second run in local mode")
    refs = world.remote_refs(repo, "refs/tessera/")
    assert sorted(refs) == [CLEARED], refs
    assert world.ledger_file(repo, refs[CLEARED], "cleared") == "".join(
        f"{ref}\t{head}\n" for ref, head in sorted(heads.items()))
    assert ok(world.tessr(repo, "setup", "clear", "--plan", "--json"), "the second plan")["nothing"] is True


UNQUARANTINED = "env -u GIT_QUARANTINE_PATH -u GIT_OBJECT_DIRECTORY -u GIT_ALTERNATE_OBJECT_DIRECTORIES git"
"""git as a `pre-receive` hook may run it to move a ref: outside the quarantine of the push it judges, which forbids
ref updates."""

LEXICON_REF = "refs/tessera/alloc/lexicon"


@pytest.mark.parametrize("case", ["refused", "moved", "landed in part", "landed whole"])
def test_ac354_a_push_that_does_not_land_whole_is_judged_by_its_read_back_and_clears_nothing_in_the_clone(world, case):
    """The red buttons judge a push by its `ls-remote` read-back, never by git's report (AC-354: "one atomic push
    [...] read back by `ls-remote`"). The remote's `pre-receive` hook refuses the clear's push:
    - `refused`, with no other act: nothing landed and the refusal is the remote's, `E-ALLOC-REMOTE`;
    - `moved`, after moving the lexicon's Ledger ref itself: nothing of the clear landed and a ref moved,
      `E-CLEAR-MOVED`;
    - `landed in part`, after deleting that ref itself, as the clear would: `E-ALLOC-REMOTE` naming the ref that landed;
    - `landed whole`, after writing the whole clear itself, the push's objects taken out of its quarantine: every ref
      reads back as planned, yet the push exited 1, so it is no landing either, `E-ALLOC-REMOTE` naming every ref.
    Each refusal is located at the first ref of the plan, its `found` the read-back of every ref in the plan's order,
    and the clone part never runs. The push is the second run's (AC-462)."""
    fixture = installed(world)
    a, remote = fixture.a, fixture.remote
    plan = first_run(world, a, remote)
    before = world.remote_refs(remote)
    adr, witness = before["refs/tessera/alloc/adr"], plan["witness"]["commit"]
    names = [item["ref"] for item in plan["remote_refs"]] + [CLEARED]
    act, after_hook, code, landed = {
        "refused": ("", before, "E-ALLOC-REMOTE", None),
        "moved": (f"{UNQUARANTINED} update-ref {LEXICON_REF} {adr}\n", {**before, LEXICON_REF: adr}, "E-CLEAR-MOVED",
                  None),
        "landed in part": (f"{UNQUARANTINED} update-ref -d {LEXICON_REF}\n",
                           {ref: head for ref, head in before.items() if ref != LEXICON_REF}, "E-ALLOC-REMOTE",
                           LEXICON_REF),
        "landed whole": ('cp -R "$GIT_QUARANTINE_PATH"/. objects/\n'
                         + "".join(f"{UNQUARANTINED} update-ref -d {ref}\n" for ref in sorted(before))
                         + f"{UNQUARANTINED} update-ref {CLEARED} {witness}\n",
                         {CLEARED: witness}, "E-ALLOC-REMOTE", ", ".join(names)),
    }[case]
    hook = remote / "hooks/pre-receive"
    write_lf(hook, f"#!/bin/sh\nset -e\n{act}echo 'test: the clear is refused' >&2\nexit 1\n")
    hook.chmod(0o755)
    clone_refs = world.git(a, "for-each-ref", "refs/tessera/")
    result = world.tessr(a, "setup", "clear", "--confirm", plan["project"], "--digest", plan["digest"], "--json")
    after = world.remote_refs(remote)
    assert after == after_hook, f"the hook left {after}, expected {after_hook}"
    error = result.error()
    assert (result.code != 0, error["code"], error["location"]) == (True, code, names[0]), result.out
    shown = "read back: " + ", ".join(f"{name} at {after.get(name) or 'no ref'}" for name in names)
    if case == "refused":
        assert error["found"].startswith(f"{shown}; "), (error["found"], shown)
    else:
        assert error["found"] == shown, (error["found"], shown)
    if landed is not None:
        assert error["message"] == f"the clear's push did not complete as one transaction: {landed} landed", \
            error["message"]
    assert (a / ".git/tessera").is_dir(), "the clone part ran after a remote part that did not land"
    assert world.git(a, "for-each-ref", "refs/tessera/") == clone_refs, "the clone's refs moved"


def test_ac354_an_apply_interrupted_after_the_remote_part_plans_the_clone_part_alone(world, monkeypatch):
    from tessr.engine.service import Service
    from tessr.recovery import clear as clearing

    fixture = installed(world)
    a = fixture.a
    first_run(world, a, fixture.remote)
    ok(world.tessr(a, "system", "engine", "stop"), "stop the engine")
    plan = planned(world, a, fixture.remote)
    ok(world.tessr(a, "system", "engine", "stop"), "stop the engine again")

    real = clearing.Clear._remote_part

    def interrupted(self, plan):
        raise RuntimeError("interrupted after the remote part")

    monkeypatch.setattr(clearing.Clear, "_remote_part", lambda self, plan: (real(self, plan), interrupted(self, plan)))
    with pytest.raises(RuntimeError):
        Service(a).clear({"confirm": plan["project"], "digest": plan["digest"]}, False)
    monkeypatch.undo()
    assert sorted(world.remote_refs(fixture.remote)) == [CLEARED]
    rest = ok(world.tessr(a, "setup", "clear", "--plan", "--json"), "the plan after the interruption")
    assert (rest["remote_refs"], rest["witness"]) == ([], None), rest
    assert rest["refs"] and rest["runtime"] and not rest["nothing"], rest
    ok(world.tessr(a, "setup", "clear", "--confirm", rest["project"], "--digest", rest["digest"], "--json"),
       "the clone's part")
    assert sorted(world.remote_refs(fixture.remote)) == [CLEARED]


# -- AC-354: the interactive prompt ------------------------------------------------------------------------------

def test_ac354_interactive_prompt(world):
    pty = pytest.importorskip("pty", reason="Windows has no pseudo-terminal, which an interactive prompt needs")
    fixture = installed(world)
    a = fixture.a
    ok(world.tessr(a, "status"), "start the engine")
    before = world.remote_refs(fixture.remote)
    for typed, code in (("ACME\n", 1), ("acme\n", 0)):
        master, slave = pty.openpty()
        proc = subprocess.Popen([sys.executable, "-m", "tessr", "setup", "clear"], cwd=a, env=world.env,
                                stdin=slave, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        os.close(slave)
        os.write(master, typed.encode())
        out, err = proc.communicate(timeout=120)
        os.close(master)
        assert proc.returncode == code, (typed, out, err)
        assert b"type the project's name (acme) to apply this clear: " in out, out
        if code:
            assert b"E-CLEAR-CONFIRM" in err and world.remote_refs(fixture.remote) == before, err
        else:
            assert world.remote_refs(fixture.remote) == before, "the first run moves nothing on the remote"
            assert CLEARING.fullmatch(next_line(out.decode("utf-8"))), out


def test_ac354_an_edited_block_or_file_is_kept_whole_and_left_byte_unchanged(world):
    """The agent block this fixture's `setup agents` writes is CLAUDE.md's, which stands for AGENTS.md's."""
    fixture = installed(world)
    a = fixture.a
    agents = a / "CLAUDE.md"
    text = agents.read_text("utf-8")
    end = text.index("<!-- tessera:end")
    written(agents, text[:end] + "A line of mine inside the block.\n" + text[end:])
    attributes = (a / ".gitattributes").read_text("utf-8")
    end = attributes.index("# tessera:end")
    written(a / ".gitattributes", attributes[:end] + "*.png binary\n" + attributes[end:])
    skill = a / ".claude/skills/tessera/SKILL.md"
    data = skill.read_bytes()
    skill.write_bytes(data[:-1] + (b"!" if data[-1:] != b"!" else b"?"))
    edited = {path: (a / path).read_bytes() for path in ("CLAUDE.md", ".gitattributes", ".claude/skills/tessera/SKILL.md")}
    plan = planned(world, a, fixture.remote)
    kept = {item["path"] for item in plan["kept"]}
    assert set(edited) <= kept, plan["kept"]
    ok(world.tessr(a, "setup", "clear", "--confirm", "acme", "--digest", plan["digest"], "--json"), "the clear")
    assert {path: (a / path).read_bytes() for path in edited} == edited


@pytest.mark.skipif(os.name == "nt", reason="Windows has no pseudo-terminal, which an interactive prompt needs")
def test_ac354_an_interrupt_just_before_the_typed_names_read_exits_130_clearing_nothing(world):
    """The typed name is read through `doorlog.Answers` (`support.terminal.LATE_INTERRUPT`)."""
    fixture = installed(world)
    a = fixture.a
    ok(world.tessr(a, "status"), "start the engine")
    before = (world.remote_refs(fixture.remote), git_state(world, a, fixture.remote))
    done = interrupted_at_prompt(world, a, "setup", "clear")
    assert (done.code, done.err) == (130, b""), done.shown()
    assert b"type the project's name (acme) to apply this clear: " in done.out, done.shown()
    assert (world.remote_refs(fixture.remote), git_state(world, a, fixture.remote)) == before, done.shown()


@pytest.mark.parametrize("route", ["declare", "branch"])
def test_ac354_a_first_draft_that_writes_the_horizon_prints_how_to_move_it_just_before_its_next(world, route):
    """After a clear, the first draft writes the witness's horizon and prints `to move it further: tessr setup
    horizon <commit>` just before its `next:`, the last line: by `tessr setup declare`, and by `tessr init` whose
    chain ends at its draft, off the default branch."""
    fixture = installed(world)
    a = fixture.a
    cleared(world, a, fixture.remote)
    if route == "branch":
        world.git(a, "checkout", "-q", "-b", "feature")
    drafted = world.tessr(a, *(("setup", "declare", "docs/adr") if route == "declare" else ("init", "--defaults")))
    assert drafted.code == 0, drafted.out + drafted.err
    lines = drafted.out.splitlines()
    assert lines[-2:-1] == ["to move it further: tessr setup horizon <commit>"] and lines[-1].startswith("next: "), \
        drafted.out
