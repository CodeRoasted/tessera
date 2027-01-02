"""AC-288: `tessr sync` fetches what `tessr system fetch` fetches before it syncs, `tessr system fetch` only fetches,
every refresh a `next:` asks for names `tessr system fetch`, and the commit's gate notices a ledger view behind the
default branch without fetching or refusing (DEC-26.2.7).

Every scenario is AC-287's fixture (`support.lazy`): a real bare remote that counts the fetches it serves, a minter and
clones driven through the CLI and the commit hook."""

from __future__ import annotations

import ast
import re

from support.check import NEXT_FETCH
from support.lazy import REGISTRIES, Remote, landed, refs, stale_pair, view
from support.view import ok
from support.world import SRC, local_repo_with, write_lf

SYNC_NOTICE = ("tessr: notice[sync]: {count} above this clone's ledger view (tessr status lists them)\n"
               f"  next: fetch the ledgers: {NEXT_FETCH}; if this notice stays, see each number and its claim: tessr "
               "status")
"""`notice[sync]` (AC-288): its count, then the fetch and, for a number the fetch leaves above, where its claim is
named (ADR-26.2.21)."""


def every_ref(world, clone) -> str:
    return refs(world, clone, "refs/")


def snapshot(world, clone) -> tuple[str, bytes, str]:
    """What a preview leaves byte-unchanged in `clone`: the working tree's status, the index's bytes, its branches."""
    return (world.git(clone, "status", "--porcelain=v1", "--untracked-files=all"),
            (clone / ".git/index").read_bytes(), refs(world, clone, "refs/heads/"))


def test_ac288_sync_fetches_first_and_has_nothing_to_sync(world):
    """B landed a third commit on `main`; A, which has not fetched it, runs `tessr sync`: the fetch's lines, the
    configuration it then reads, `nothing to sync`; afterwards A's tracking ref and fetched ledger are the remote's,
    and no file of the working tree and no index entry changed."""
    remote, minter, (clone,) = stale_pair(world, "A", pull=False)
    tracked, viewed = world.git(clone, "rev-parse", "refs/remotes/origin/main"), view(world, clone)
    main = world.git(remote.path, "rev-parse", "main")
    status, index, _ = snapshot(world, clone)
    with remote.count() as served:
        synced = ok(world.tessr(clone, "sync"), "sync")
    assert served == [1], served
    assert synced.out.splitlines() == [
        f"fetched from origin: default branch main {tracked[:12]}..{main[:12]}",
        f"  dec  ledger {viewed[:12]}..{remote.ledger()[:12]}",
        f"configuration: default branch at {main[:12]}",
        "nothing to sync"], synced.out
    assert (world.git(clone, "rev-parse", "refs/remotes/origin/main"), view(world, clone)) == (main, remote.ledger())
    assert snapshot(world, clone)[:2] == (status, index)
    payload = ok(world.tessr(clone, "sync", "--json"), "sync --json").json()
    assert payload["configuration"]["commit"] == main and payload["fetch"]["remote"] == "origin", payload


def test_ac288_sync_prints_and_answers_the_fetch_system_fetch_makes(world):
    """Two clones at the same heads, behind the remote: `sync` in A prints the lines `system fetch` prints in A2, its
    configuration line last, then `nothing to sync`. Both then current, `sync --json` in A holds `fetch`, the object
    `system fetch --json` answers in A2 without its `configuration` (and the stamp and engine version every answer
    carries), and `configuration`, that one."""
    _, _, (clone, twin) = stale_pair(world, "A", "A2", pull=False)
    synced = ok(world.tessr(clone, "sync"), "sync")
    fetched = ok(world.tessr(twin, "system", "fetch"), "system fetch")
    assert fetched.out.splitlines()[-1].startswith("configuration: "), fetched.out
    assert synced.out == fetched.out + "nothing to sync\n", f"sync:\n{synced.out}system fetch:\n{fetched.out}"
    payload = ok(world.tessr(clone, "sync", "--json"), "sync --json").json()
    answer = ok(world.tessr(twin, "system", "fetch", "--json"), "system fetch --json").json()
    configuration = answer.pop("configuration")
    for envelope in ("coordinate", "engine_version"):
        answer.pop(envelope)
    assert (payload["fetch"], payload["configuration"]) == (answer, configuration), (payload, answer)


def test_ac288_local_mode_sync_prints_its_own_lines_alone(world):
    """In Local mode there is nothing to fetch: `sync` prints `nothing to sync` alone, no fetch line and no
    configuration line, and `sync --json` holds `"fetch": null` beside the configuration it read."""
    local = local_repo_with(world, {})
    assert ok(world.tessr(local, "sync"), "sync").out == "nothing to sync\n"
    payload = ok(world.tessr(local, "sync", "--json"), "sync --json").json()
    assert payload["fetch"] is None and payload["configuration"] is not None, payload


def test_ac288_sync_plan_reads_the_remote_then_previews_and_sync_grants(world):
    """A draft in A's working tree: `sync --plan` lists its grant computed against the remote's Ledger head, prints
    `read from origin (not fetched)` in place of the fetch line, moves no ref of A (its tracking ref, its fetched
    Ledger and its high-water marks included), writes no FETCH_HEAD, and leaves the working tree, the index, the
    remote's refs and A's branches byte-unchanged; `sync` then grants it and prints the grant, no digest asked."""
    remote, _, (clone,) = stale_pair(world, "A", pull=False)
    drafted = ok(world.tessr(clone, "mint", "dec", "Drafted", "--provisional", "--json"), "mint --provisional").json()
    draft = drafted["id"]
    assert re.fullmatch(r"DEC-draft-[0-9a-f]{6}-1", draft), drafted
    (clone / ".git/FETCH_HEAD").unlink(missing_ok=True)
    marks = (clone / ".git/tessera/high-water.json").read_bytes()
    before, remote_refs, held = snapshot(world, clone), every_ref(world, remote.path), every_ref(world, clone)
    tracked, main = world.git(clone, "rev-parse", "refs/remotes/origin/main"), world.git(remote.path, "rev-parse", "main")
    planned = ok(world.tessr(clone, "sync", "--plan"), "sync --plan")
    lines = planned.out.splitlines()
    assert lines[0] == f"read from origin (not fetched): default branch main {tracked[:12]}..{main[:12]}", planned.out
    assert not any(line.startswith("fetched from") for line in lines), planned.out
    assert any(draft in line and "DEC-4" in line for line in lines[3:]), planned.out
    assert every_ref(world, clone) == held and not (clone / ".git/FETCH_HEAD").exists()
    assert (clone / ".git/tessera/high-water.json").read_bytes() == marks
    assert (snapshot(world, clone), every_ref(world, remote.path)) == (before, remote_refs)
    granted = ok(world.tessr(clone, "sync"), "sync")
    assert f"granted {draft} -> DEC-4 docs/dec/DEC-4.md" in granted.out.splitlines(), granted.out
    assert "digest" not in granted.out + granted.err, granted.out


def test_ac288_system_fetch_only_fetches(world):
    """`tessr system fetch` prints the default branch's move, one line per Registry and the configuration line, and
    writes no Ledger, no file and no branch; `--plan` prints the command and runs nothing; Local mode has nothing to
    fetch."""
    remote, _, (clone,) = stale_pair(world, "A", pull=False)
    status, index, branches = snapshot(world, clone)
    remote_refs = every_ref(world, remote.path)
    with remote.count() as planned_served:
        planned = ok(world.tessr(clone, "system", "fetch", "--plan"), "system fetch --plan")
    assert planned_served == [0] and planned.out.startswith(
        "git fetch --prune --no-auto-maintenance --no-write-fetch-head --no-filter --end-of-options origin "), planned.out
    with remote.count() as served:
        fetched = ok(world.tessr(clone, "system", "fetch"), "system fetch")
    lines = fetched.out.splitlines()
    assert served == [1] and len(lines) == 3, fetched.out
    assert lines[0].startswith("fetched from origin: default branch main ") and lines[1].startswith("  dec  ledger "), \
        fetched.out
    assert lines[2].startswith("configuration: default branch at "), fetched.out
    assert snapshot(world, clone) == (status, index, branches) and every_ref(world, remote.path) == remote_refs
    local = local_repo_with(world, {})
    assert ok(world.tessr(local, "system", "fetch"), "local fetch").out == (
        "local mode: this clone's ledgers are its own, nothing to fetch\n")


def test_ac288_no_next_the_package_writes_names_a_bare_fetch():
    """The refresh every `next:` names is `tessr system fetch`: no string the package can print (every string literal
    but a docstring, a bare string statement, f-strings' parts included) names `tessr fetch`, and none that speaks of a
    fetch names `tessr sync`, with `--plan` or without."""
    bare_fetch = re.compile(r"tessr fetch\b")
    bare_sync = re.compile(r"tessr sync\b")
    found = []
    for path in sorted((SRC / "tessr").rglob("*.py")):
        tree = ast.parse(path.read_text("utf-8"))
        docstrings = {id(node.value) for node in ast.walk(tree)
                      if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)}
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings:
                text = node.value
                if bare_fetch.search(text) or ("fetch" in text and bare_sync.search(text)):
                    found.append(f"{path.relative_to(SRC).as_posix()}:{node.lineno}: {text!r}")
    assert not found, "\n".join(found)


def test_ac288_the_commit_gate_notices_a_view_behind_the_default_branch(world):
    """On a branch other than `main`, A's default branch as last fetched holding DEC-3 above A's view at counter 2:
    `system pre-commit` and `check --tree staged` each print the sync notice, counted, and serve no fetch, exiting as
    they would without it; two numbers above the view are counted in the plural; at counter 3, neither prints it."""
    remote, minter, (clone,) = stale_pair(world, "A", pull=False)
    world.git(clone, "fetch", "-q", "origin")
    world.git(clone, "checkout", "-q", "-b", "topic")
    write_lf(clone / "docs/notes.md", "# Notes\n\nNothing cited.\n")
    world.git(clone, "add", "docs/notes.md")
    one = SYNC_NOTICE.format(count="1 number on the default branch is")
    for argv in (("system", "pre-commit"), ("check", "--tree", "staged")):
        with remote.count() as served:
            result = world.tessr(clone, *argv)
        assert served == [0] and (result.code, result.err) == (0, ""), (argv, served, result.out, result.err)
        assert one in result.out, f"tessr {' '.join(argv)}:\n{result.out}"
    assert world.tessr(clone, "system", "pre-commit").out == one + "\n"
    landed(world, minter, "Four")
    world.git(clone, "fetch", "-q", "origin")
    two = world.tessr(clone, "check", "--tree", "staged")
    assert SYNC_NOTICE.format(count="2 numbers on the default branch are") in two.out, two.out
    assert two.code == 0, two.out + two.err
    ok(world.tessr(clone, "system", "fetch"), "system fetch")
    for argv in (("system", "pre-commit"), ("check", "--tree", "staged")):
        result = world.tessr(clone, *argv)
        assert result.code == 0 and "notice[sync]" not in result.out, (argv, result.out)
    payload = world.tessr(clone, "check", "--tree", "staged", "--json").json()
    assert "sync" not in payload, payload


def test_ac288_the_sync_notice_is_counted_in_json(world):
    remote, _, (clone,) = stale_pair(world, "A", pull=False)
    world.git(clone, "fetch", "-q", "origin")
    with remote.count() as served:
        payload = world.tessr(clone, "check", "--tree", "staged", "--json").json()
    assert served == [0] and payload["sync"] == {"count": 1}, payload


TITLED = REGISTRIES.replace('path = "docs/dec"\n', 'path = "docs/dec"\nfile_name = "{PREFIX}-{n}-{title}.md"\n')
"""AC-287's configuration, its file names carrying a title, so two files of the default branch can state one number."""


def test_ac288_a_number_two_files_state_is_counted_once(world):
    """The default branch, as last fetched, holds DEC-3 twice, under two titles, above A's view at counter 2: the
    sync notice counts one number, in text and in `--json`."""
    remote = Remote(world, world.seeded_remote(TITLED))
    minter = world.clone(remote.path, "B")
    landed(world, minter, "One")
    landed(world, minter, "Two")
    clone = remote.counting(world.clone(remote.path, "A"))
    ok(world.tessr(clone, "setup", "converge"), "converge in A")
    assert landed(world, minter, "Three") == "DEC-3"
    (stated,) = (minter / "docs/dec").glob("DEC-3-*.md")
    write_lf(minter / "docs/dec/DEC-3-copy.md", stated.read_text("utf-8"))
    world.commit_all(minter, "a second file stating DEC-3")
    world.git(minter, "push", "-q", "origin", "main")
    world.git(clone, "fetch", "-q", "origin")
    world.git(clone, "checkout", "-q", "-b", "topic")
    write_lf(clone / "docs/notes.md", "# Notes\n\nNothing cited.\n")
    world.git(clone, "add", "docs/notes.md")
    with remote.count() as served:
        text = world.tessr(clone, "check", "--tree", "staged")
        payload = world.tessr(clone, "check", "--tree", "staged", "--json").json()
    assert served == [0], served
    assert SYNC_NOTICE.format(count="1 number on the default branch is") in text.out, text.out
    assert payload["sync"] == {"count": 1}, payload
