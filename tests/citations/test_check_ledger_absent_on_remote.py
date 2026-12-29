"""AC-134 as amended on 2026-12-07 (ADR-8.2): a run's own fetch of the ledgers that finds a Registry's Ledger absent on
the remote shows the ledgers were fetched, so the absent Ledger is judged as its initialisation; `--fetched`, the
caller's statement, is taken only in a clone where a fetch of Tessera's has run, and keeps the fetch as its `next:` in
any other.

The fixture is the case the amendment was read from: a repository of one Registry, declared and landed before any
Ledger exists, where no other Ledger can show a fetch. The remote counts the fetches it serves (`support.lazy.Remote`),
so "fetches once" and "never fetches" are the remote's own count."""

from __future__ import annotations

import subprocess
from pathlib import Path

from support.check import NEXT_FETCH, offline, shim, stamp_block
from support.lazy import Remote
from support.mcp import Mcp
from support.world import run_bounded, write_lf

REGISTRIES = """\
schema = 15

[project]
name = "ercs"

[registries.ercs]
prefix = "ERC"
title = "ERCs"
counter_start = 1

[registries.ercs.storage]
kind = "directory"
path = "ERCS"
file_name = "erc-{n}.md"
"""
FILES = {"ERCS/erc-20.md": "# ERC-20 — Token\n\nBody.\n", "ERCS/erc-721.md": "# ERC-721 — NFT\n\nBody.\n"}
PROJECTED = "absent, judged as its initialisation: counter 721, adopted ERC-20, ERC-721"
"""The stamp's `ercs` line once the run's own fetch found no Ledger (AC-134 as amended)."""
ADOPT_NOTES = "tessr setup converge && tessr adopt ERCS/notes.md --plan"
"""The `next:` of the one item the projection does not decide, an unnumbered file (AC-134)."""


def one_registry(world) -> tuple[Remote, Path]:
    """A remote whose `main` declares `ercs` alone over ERC-20 and ERC-721 and holds no Ledger, and a clone of it whose
    fetches the remote counts."""
    remote = Remote(world, world.seeded_remote(REGISTRIES, FILES))
    clone = remote.counting(world.clone(remote.path, "clone"))
    assert world.git(remote.path, "for-each-ref", "refs/tessera/") == "", "the premise: the remote holds no Ledger"
    return remote, clone


def nexts(result) -> list[str]:
    return [error["next"] for error in result.json()["errors"]]


def test_ac134_a_runs_own_fetch_that_finds_no_ledger_judges_it_as_its_initialisation(world):
    remote, clone = one_registry(world)
    with remote.count() as served:
        result = world.tessr(clone, "check", "--tree", "default", "--verbose")
    assert served == [1], f"the run fetches once, served {served}:\n{result.out}{result.err}"
    assert (result.code, result.err) == (0, ""), f"exit {result.code}:\n{result.out}{result.err}"
    stamp = stamp_block(result.out)
    assert (stamp.fetched, stamp.ledgers) == ("fetched by this run", {"ercs": PROJECTED}), \
        f"the stamp names the run's fetch and the projection:\n  actual: {(stamp.fetched, stamp.ledgers)!r}\n{result.out}"
    with remote.count() as served:
        payload = world.tessr(clone, "check", "--tree", "default", "--json")
    assert (payload.code, payload.json()["errors"], payload.json()["fetched"], served) == (0, [], "earlier", [0]), \
        f"the next run reads what that fetch answered (ADR-22.2.5), served {served}: {payload.out}"


def test_ac134_after_the_runs_own_fetch_an_undecided_item_names_its_own_next_never_the_fetch(world):
    _, clone = one_registry(world)
    write_lf(clone / "ERCS/notes.md", "# Notes\n\nNo number.\n")
    world.commit_all(clone, "notes")
    world.git(clone, "push", "-q", "origin", "main")
    result = world.tessr(clone, "check", "--tree", "default", "--json")
    errors = [(error["code"], error["location"]) for error in result.json()["errors"]]
    assert (result.code, errors) == (2, [("E-CHECK-LEDGER", "refs/tessera/alloc/ercs")]), \
        f"exit {result.code}, {result.json()['errors']}"
    error = result.json()["errors"][0]
    assert "ERCS/notes.md" in error["found"], f"found names the undecided file: {error['found']!r}"
    assert error["next"] == ADOPT_NOTES, f"next:\n  actual:   {error['next']!r}\n  expected: {ADOPT_NOTES!r}"
    assert result.json()["fetched"] == "run", result.out


def test_ac134_the_commit_hook_answers_as_the_runs_own_fetch_does(world, tmp_path):
    remote, clone = one_registry(world)
    assert world.tessr(clone, "setup", "hooks").code == 0
    write_lf(clone / "ERCS/erc-20.md", "# ERC-20 — Token\n\nBody, edited.\n")
    world.git(clone, "add", "ERCS/erc-20.md")
    with remote.count() as served:
        proc = run_bounded(["git", "commit", "-q", "-m", "edit ERC-20"], cwd=clone,
                           env={**world.env, **shim(tmp_path)}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           encoding="utf-8")
    assert proc.returncode == 0, f"the hook passes the commit, exit {proc.returncode}:\n{proc.stdout}"
    assert served == [1], f"the hook fetches once, served {served}:\n{proc.stdout}"
    assert NEXT_FETCH not in proc.stdout, f"no next: of the hook is the fetch:\n{proc.stdout}"


def test_ac134_fetched_states_a_fetch_and_shows_none_so_it_keeps_the_fetch(world):
    remote, clone = one_registry(world)
    with remote.count() as served:
        result = world.tessr(clone, "check", "--tree", "default", "--fetched", "--json")
    assert served == [0], f"--fetched never fetches, served {served}"
    errors = [(error["code"], error["location"]) for error in result.json()["errors"]]
    assert (result.code, errors) == (2, [("E-CHECK-LEDGER", "refs/tessera/alloc/ercs")]), \
        f"--fetched is no observation, so the precondition does not hold: exit {result.code}, {result.json()['errors']}"
    assert nexts(result) == [NEXT_FETCH], f"next:\n  actual: {nexts(result)!r}"


def test_a_stated_fetch_is_taken_once_a_fetch_of_tesseras_has_run_and_not_after_one_that_failed(world):
    # refs: AC-134
    remote, clone = one_registry(world)

    def stated() -> tuple:
        shown = world.tessr(clone, "check", "--tree", "default", "--fetched", "--verbose")
        payload = world.tessr(clone, "check", "--tree", "default", "--fetched", "--json")
        assert "fetched" in payload.json(), payload.out
        return shown.code, "stated fetched" in shown.out + shown.err, payload.json()["fetched"], nexts(payload), shown

    assert stated()[:4] == (2, False, None, [NEXT_FETCH]), "in a fresh clone"
    with offline(world, clone):
        failed = world.tessr(clone, "system", "fetch")
    assert failed.code != 0, "the premise: the fetch failed"
    assert stated()[:4] == (2, False, None, [NEXT_FETCH]), "after a fetch that failed"
    done = world.tessr(clone, *NEXT_FETCH.split()[1:])
    assert done.code == 0, done.out + done.err
    with remote.count() as served:
        code, said, fetched, then, shown = stated()
    assert (served, code, said, fetched, then) == ([0], 0, True, "stated", []), shown.out + shown.err
    assert stamp_block(shown.out).ledgers == {"ercs": PROJECTED}, shown.out


# -- AC-134 as amended on 2026-12-08: resolve and brief judge the absent Ledger as check does -------------------------

ERC_20 = {"address": "ERC-20", "id": "ERC-20", "registry": "ercs", "tree": "worktree", "state": "bound",
          "path": "ERCS/erc-20.md", "kind": "root"}
"""The fields of `tessr resolve ERC-20 --json` that name the Entry, once the run's own fetch found no Ledger."""


def read(world, clone: Path, verb: str, address: str):
    return world.tessr(clone, verb, address, "--json")


def refusal(result) -> dict:
    """The one finding of a refused read's `--json`, or of `check --json`, asserted single."""
    payload = result.json()
    errors = [payload["error"]] if isinstance(payload.get("error"), dict) else payload.get("error", payload.get("errors"))
    assert len(errors) == 1, f"one finding, found {len(errors)}:\n{result.out}{result.err}"
    return errors[0]


def test_ac134_resolve_fetches_and_brief_reads_the_projection_of_that_fetch(world):
    remote, clone = one_registry(world)
    with remote.count() as served:
        resolved = read(world, clone, "resolve", "ERC-20")
    assert served == [1], f"resolve fetches once, served {served}:\n{resolved.out}{resolved.err}"
    assert resolved.code == 0, f"exit {resolved.code}:\n{resolved.out}{resolved.err}"
    named = {key: resolved.json()[key] for key in ERC_20}
    assert named == ERC_20, f"resolve names the Entry its projection adopts:\n  actual:   {named!r}\n  expected: {ERC_20!r}"
    assert resolved.json()["fetched"] == "run", resolved.out
    with remote.count() as served:
        briefed = read(world, clone, "brief", "ERC-20")
    assert (served, briefed.json()["fetched"]) == ([0], "earlier"), f"brief reads what that fetch answered (ADR-22.2.5), served {served}:\n{briefed.out}{briefed.err}"
    assert briefed.code == 0, f"exit {briefed.code}:\n{briefed.out}{briefed.err}"
    node = briefed.json()["node"]
    assert (node["address"], node["path"], node["title"]) == ("ERC-20", "ERCS/erc-20.md", "Token"), \
        f"brief gives the node, titled Token:\n  actual: {node!r}"


def test_ac134_a_number_the_projection_does_not_hold_is_unknown_with_its_counter(world):
    _, clone = one_registry(world)
    skipped = read(world, clone, "resolve", "ERC-30")
    above = read(world, clone, "resolve", "ERC-800")
    found = [(result.code, refusal(result)["code"], refusal(result)["message"], refusal(result)["expected"],
              refusal(result)["next"]) for result in (skipped, above)]
    assert found == [
        (1, "E-RESOLVE-UNKNOWN", "the id was never allocated in registry ercs, whose counter skipped it",
         "an id the ercs ledger holds", "correct the address"),
        (1, "E-RESOLVE-UNKNOWN", "the id was never allocated in registry ercs",
         "an allocated id of ercs (counter 721)", "correct the address")], \
        f"each refusal names the projected counter, never 0:\n  actual: {found!r}"
    shown = world.tessr(clone, "resolve", "ERC-30")
    assert shown.err.startswith(
        "tessr: error[E-RESOLVE-UNKNOWN]: ERC-30: the id was never allocated in registry ercs, whose counter skipped "
        "it; expected an id the ercs ledger holds, found ERC-30.\n"), shown.err
    assert "(counter 0)" not in skipped.out + above.out + shown.err, skipped.out + above.out + shown.err


def test_ac134_an_undecided_item_refuses_resolve_and_brief_as_check_refuses_it(world):
    _, clone = one_registry(world)
    write_lf(clone / "ERCS/notes.md", "# Notes\n\nNo number.\n")
    world.commit_all(clone, "notes")
    world.git(clone, "push", "-q", "origin", "main")
    checked = refusal(world.tessr(clone, "check", "--json"))
    for verb in ("resolve", "brief"):
        result = read(world, clone, verb, "ERC-20")
        finding = refusal(result)
        assert (result.code, finding["code"], finding["location"]) == (2, "E-CHECK-LEDGER", "refs/tessera/alloc/ercs"), \
            f"{verb} exits 2 with E-CHECK-LEDGER: exit {result.code}, {finding!r}"
        assert "ERCS/notes.md" in finding["found"], f"{verb}'s found names the undecided file: {finding['found']!r}"
        assert finding["next"] == ADOPT_NOTES, \
            f"{verb}'s next:\n  actual:   {finding['next']!r}\n  expected: {ADOPT_NOTES!r}"
        same = {key: finding[key] for key in ("code", "location", "message", "expected", "found", "next")}
        assert same == {key: checked[key] for key in same}, \
            f"{verb} gives the finding check gives:\n  {verb}: {same!r}\n  check:  {checked!r}"


def test_ac134_a_failed_fetch_names_the_fetch_then_the_read_as_typed(world):
    remote, clone = one_registry(world)
    for verb in ("resolve", "brief"):
        with offline(world, clone):
            result = read(world, clone, verb, "ERC-20")
        finding = refusal(result)
        route = f"{NEXT_FETCH} && tessr {verb} ERC-20"
        assert (result.code, finding["code"], finding["next"]) == (2, "E-CHECK-LEDGER", route), \
            f"{verb} after a failed fetch: exit {result.code}, {finding!r}\n  expected next: {route!r}"
        with remote.count() as served:
            ran = run_bounded(["sh", "-c", f"{route} --json"], cwd=clone, env=world.env, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, encoding="utf-8")
        assert ran.returncode == 0, f"the route, run as printed, answers:\n{ran.stdout}{ran.stderr}"
        assert served[0] >= 1, f"the route fetches, served {served}"


def test_ac134_the_mcp_door_fetches_once_for_two_reads_and_answers_both(world):
    # refs: AC-560, ADR-22.2.5
    """Through the MCP door, in a clone holding no Ledger of a remote that holds none, the first read waits for the
    session's fetch, which finds none and so answers: one fetch for the two reads, each answered from the files."""
    remote = Remote(world, world.seeded_remote(REGISTRIES + '\n[mcp]\nclients = ["claude-code"]\n', FILES))
    clone = remote.counting(world.clone(remote.path, "clone"))
    session = Mcp(world, clone)
    with remote.count() as served:
        answers = {verb: session.tool(verb, {"address": "ERC-20"}) for verb in ("resolve", "brief")}
    assert session.close() == 0
    assert served == [1], f"the MCP door fetches once for the two reads, served {served}"
    for verb, answer in answers.items():
        text = answer["content"][0]["text"]
        assert not answer.get("isError") and "ERCS/erc-20.md" in text, f"{verb} through the MCP door:\n{text}"


# -- AC-286 as amended on 2026-12-08: status reads the projection, and its next: never loops -------------------------

PROJECTED_LINE = "  ercs absent, judged as its initialisation"


def counter_row(out: str) -> list[str]:
    """The `ercs` row of `tessr status`'s table, split on white space."""
    rows = [line.split() for line in out.splitlines() if line.split()[:2] == ["ercs", "ERC"]]
    assert len(rows) >= 1, f"no ercs row:\n{out}"
    return rows[0]


def test_ac286_status_fetches_once_and_reads_the_projections_counter(world):
    remote, clone = one_registry(world)
    with remote.count() as served:
        shown = world.tessr(clone, "status", "--color=never")
    assert served == [1], f"status fetches once, served {served}:\n{shown.out}{shown.err}"
    assert (shown.code, shown.err) == (0, ""), f"exit {shown.code}:\n{shown.out}{shown.err}"
    lines = shown.out.splitlines()
    assert counter_row(shown.out)[:3] == ["ercs", "ERC", "721"], f"COUNTER reads the projection's:\n{shown.out}"
    row = next(index for index, line in enumerate(lines) if line.startswith("  ercs "))
    assert lines[row + 1] == PROJECTED_LINE, f"the line after the row says it is projected:\n{shown.out}"
    assert not [line for line in lines if line.startswith("next: ")], f"no next:\n{shown.out}"
    again = world.tessr(clone, "status", "--color=never")
    assert again.out == shown.out, f"a second status prints the same bytes:\n{shown.out}---\n{again.out}"
    one = world.tessr(clone, "status", "ercs", "--color=never")
    first = one.out.splitlines()[0]
    assert "· counter 721 (absent, judged as its initialisation) · 2 active" in first, one.out
    assert [line.split(" ", 1)[0] for line in one.out.splitlines()[1:3]] == ["ERC-20", "ERC-721"], one.out
    payload = world.tessr(clone, "status", "--json").json()
    ercs = next(reg for reg in payload["registries"] if reg["registry"] == "ercs")
    assert (ercs["counter"], ercs.get("projected"), payload.get("next")) == (721, True, None), ercs


def test_ac286_status_of_an_undecided_ledger_names_checks_next(world):
    _, clone = one_registry(world)
    write_lf(clone / "ERCS/notes.md", "# Notes\n\nNo number.\n")
    world.commit_all(clone, "notes")
    world.git(clone, "push", "-q", "origin", "main")
    shown = world.tessr(clone, "status", "--color=never")
    assert shown.code == 0, shown.out + shown.err
    assert counter_row(shown.out)[:3] == ["ercs", "ERC", "-"], shown.out
    assert PROJECTED_LINE not in shown.out.splitlines(), shown.out
    assert shown.out.splitlines()[-1] == f"next: {ADOPT_NOTES}", shown.out
    one = world.tessr(clone, "status", "ercs", "--color=never")
    lines = one.out.splitlines()
    assert "· counter none (no ledger; its initialisation does not decide everything)" in lines[0], one.out
    assert not [line for line in lines if line.startswith("ERC-")], f"no number is listed:\n{one.out}"
    assert lines[-1] == f"next: {ADOPT_NOTES}", one.out


def test_ac286_status_after_a_failed_fetch_names_the_fetch_then_status(world, tmp_path):
    remote, clone = one_registry(world)
    with offline(world, clone):
        shown = world.tessr(clone, "status", "--color=never")
        one = world.tessr(clone, "status", "ercs", "--color=never")
    assert shown.code == 0, shown.out + shown.err
    assert counter_row(shown.out)[:3] == ["ercs", "ERC", "unknown"], shown.out
    route = f"{NEXT_FETCH} && tessr status"
    assert shown.out.splitlines()[-1] == f"next: {route}", shown.out
    assert one.out.splitlines()[-1] == f"next: {route} ercs", one.out
    assert [line for line in (shown.out + one.out).splitlines() if line == f"next: {NEXT_FETCH}"] == [], \
        "no next: of status is the fetch alone"
    ran = run_bounded(["sh", "-c", f"{route} --color=never"], cwd=clone, env={**world.env, **shim(tmp_path)},
                      stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8")
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert counter_row(ran.stdout)[:3] == ["ercs", "ERC", "721"], f"the route answers as the first status:\n{ran.stdout}"


# -- AC-134 as amended on 2026-12-08: a Citation in a debt file never makes the initialisation undecided -----------

DEBT_REGISTRIES = REGISTRIES + '\n[citations]\ndebt = ["ERCS/erc-721.md"]\n'
CITING_791 = "# ERC-721 — NFT\n\nExtends ERC-791.\n"


def test_ac134_a_debt_citation_of_a_number_the_projection_does_not_adopt_is_debt_not_undecided(world):
    remote = Remote(world, world.seeded_remote(DEBT_REGISTRIES, {**FILES, "ERCS/erc-721.md": CITING_791}))
    clone = remote.counting(world.clone(remote.path, "clone"))
    judged = world.tessr(clone, "check", "--tree", "default", "--verbose")
    assert (judged.code, judged.err) == (0, ""), f"exit {judged.code}:\n{judged.out}{judged.err}"
    assert stamp_block(judged.out).ledgers == {"ercs": PROJECTED}, f"the projection decides:\n{judged.out}"
    listed = world.tessr(clone, "check", "--tree", "default", "--debt", "--json")
    assert "debt" in listed.json(), f"a second run, which reads the first one's fetch, is judged: {listed.out}{listed.err}"
    debt = [(item["code"], item["location"].split(":")[0], item["found"]) for item in listed.json()["debt"]]
    assert listed.code == 0 and [(code, path) for code, path, _ in debt] == [("E-CITE-UNKNOWN", "ERCS/erc-721.md")], \
        f"ERC-791 is listed as debt:\n  actual: {debt!r}\n{listed.out}"
    assert "ERC-791" in listed.json()["debt"][0]["message"], listed.json()["debt"]
    resolved = read(world, clone, "resolve", "ERC-20")
    assert (resolved.code, resolved.json()["path"]) == (0, "ERCS/erc-20.md"), resolved.out + resolved.err
    shown = world.tessr(clone, "status", "--color=never")
    assert counter_row(shown.out)[:3] == ["ercs", "ERC", "721"] and PROJECTED_LINE in shown.out.splitlines(), shown.out


def test_ac134_the_same_citation_outside_debt_keeps_the_initialisation_undecided(world):
    files = {**FILES, "ERCS/erc-20.md": "# ERC-20 — Token\n\nSee ERC-791.\n", "ERCS/erc-721.md": CITING_791}
    remote = Remote(world, world.seeded_remote(DEBT_REGISTRIES, files))
    clone = remote.counting(world.clone(remote.path, "clone"))
    result = world.tessr(clone, "check", "--tree", "default", "--json")
    finding = refusal(result)
    assert (result.code, finding["code"]) == (2, "E-CHECK-LEDGER"), f"exit {result.code}, {finding!r}"
    assert "ERC-791 at ERCS/erc-20.md" in finding["found"], f"found names the citation outside debt: {finding!r}"


# -- ADR-26.2.4 as amended on 2026-12-08: an undecided Ledger beside a present one starts no fetch -------------------

TWO_REGISTRIES = REGISTRIES + """
[registries.eips]
prefix = "EIP"
title = "EIPs"
counter_start = 1

[registries.eips.storage]
kind = "directory"
path = "EIPS"
file_name = "eip-{n}.md"
"""


def test_status_beside_a_present_ledger_starts_no_fetch_for_an_undecided_one(world):
    remote = Remote(world, world.seeded_remote(TWO_REGISTRIES, {**FILES, "EIPS/eip-1.md": "# EIP-1 — Purpose\n"}))
    first = world.clone(remote.path, "first")
    converged = world.tessr(first, "setup", "converge")
    assert converged.code == 0, converged.out + converged.err
    clone = remote.counting(world.clone(remote.path, "clone"))
    fetched = world.tessr(clone, "system", "fetch")
    assert fetched.code == 0, fetched.out + fetched.err
    write_lf(clone / "ERCS/notes.md", "# Notes\n\nNo number.\n")
    world.commit_all(clone, "notes")
    world.unseen(clone, "ercs")
    with remote.count() as served:
        shown = world.tessr(clone, "status", "--color=never")
    assert served == [0], f"the eips Ledger shows a fetch, so status fetches nothing, served {served}:\n{shown.out}"
    assert shown.code == 0 and counter_row(shown.out)[:3] == ["ercs", "ERC", "-"], shown.out
    assert shown.out.splitlines()[-1] == f"next: {ADOPT_NOTES}", shown.out


# -- ADR-26.2.25.6 and ADR-8.2: status and a debt's growth count debt as check does, after the run's own fetch --------

def test_ac391_status_counts_the_debt_check_lists_once_its_fetch_finds_no_ledger(world):
    remote = Remote(world, world.seeded_remote(DEBT_REGISTRIES, {**FILES, "ERCS/erc-721.md": CITING_791}))
    clone = remote.counting(world.clone(remote.path, "clone"))
    listed = world.tessr(clone, "check", "--tree", "default", "--debt", "--json")
    assert (listed.code, len(listed.json()["debt"])) == (0, 1), f"check lists one debt finding:\n{listed.out}"
    shown = world.tessr(clone, "status", "--color=never")
    assert (shown.code, debt_lines(shown.out)) == (0, ["debt: 1 finding in 1 file (+0 since adoption)"]), \
        f"status counts the finding check lists, judged with the projection its own fetch reads:\n{shown.out}"
    assert counter_row(shown.out)[:3] == ["ercs", "ERC", "721"] and PROJECTED_LINE in shown.out.splitlines(), \
        f"the counter beside the count reads the same projection:\n{shown.out}"
    payload = world.tessr(clone, "status", "--json").json()["debt"]
    assert payload["by_file"] == [{"path": "ERCS/erc-721.md", "findings": 1, "adopted": payload["commit"],
                                   "at_adoption": 1, "unknown": None}], f"by_file:\n  actual: {payload['by_file']!r}"


UNKNOWN_DEBT = ("debt: 1 file listed, findings unknown (tessr check --tree default cannot judge the default branch's "
                "commit)")
"""`status`'s debt line where `check --tree default` exits 2 (ADR-26.2.25.6 as amended on 2026-12-08)."""


def debt_lines(out: str) -> list[str]:
    return [line for line in out.splitlines() if line.startswith("debt:")]


def test_ac391_after_a_failed_fetch_neither_the_counter_nor_the_debt_is_counted(world):
    remote = Remote(world, world.seeded_remote(DEBT_REGISTRIES, {**FILES, "ERCS/erc-721.md": CITING_791}))
    clone = remote.counting(world.clone(remote.path, "clone"))
    with offline(world, clone):
        judged = world.tessr(clone, "check", "--tree", "default", "--json")
        shown = world.tessr(clone, "status", "--color=never")
    assert judged.code == 2, f"the premise: check cannot judge the default branch's commit:\n{judged.out}"
    assert shown.code == 0, shown.out + shown.err
    assert (counter_row(shown.out)[:3], debt_lines(shown.out)) == (["ercs", "ERC", "unknown"], [UNKNOWN_DEBT]), \
        f"an unknown counter sits beside unknown findings, never a count:\n{shown.out}"


def test_ac391_an_undecided_initialisation_counts_no_debt_beside_its_counter(world):
    remote = Remote(world, world.seeded_remote(DEBT_REGISTRIES, {**FILES, "ERCS/erc-721.md": CITING_791,
                                                                 "ERCS/notes.md": "# Notes\n\nNo number.\n"}))
    clone = remote.counting(world.clone(remote.path, "clone"))
    judged = world.tessr(clone, "check", "--tree", "default", "--json")
    assert [error["code"] for error in judged.json()["errors"]] == ["E-CHECK-LEDGER"], judged.out
    shown = world.tessr(clone, "status", "--color=never")
    assert shown.code == 0, shown.out + shown.err
    assert (counter_row(shown.out)[:3], debt_lines(shown.out)) == (["ercs", "ERC", "-"], [UNKNOWN_DEBT]), \
        f"a counter the projection does not decide sits beside unknown findings:\n{shown.out}"
    assert PROJECTED_LINE not in shown.out.splitlines(), shown.out


def test_ac391_debt_growth_reads_the_base_with_the_projection_the_runs_fetch_reads(world):
    remote = Remote(world, world.seeded_remote(DEBT_REGISTRIES, {**FILES, "ERCS/erc-721.md": CITING_791}))
    clone = remote.counting(world.clone(remote.path, "clone"))
    write_lf(clone / "ERCS/erc-721.md", CITING_791 + "\nAnd ERC-792.\n")
    judged = world.tessr(clone, "check", "--tree", "worktree", "--json")
    assert judged.code == 0, f"exit {judged.code}:\n{judged.out}{judged.err}"
    assert judged.json()["fetched"] == "run", f"the run fetched, so its judgement is the projection's:\n{judged.out}"
    grown = judged.json()["debt_grown"]["files"]
    assert grown == [{"path": "ERCS/erc-721.md", "added": 1, "before": 1, "after": 2}], \
        f"the base holds ERC-791 as debt, judged with the same projection, so one finding is added:\n  actual: {grown!r}"
