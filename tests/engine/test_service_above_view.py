"""AC-219: the fetch for a number above the ledger view. An ordinary `git pull`
brings the entries another clone landed and leaves the ledger view, so C3 meets a candidate stating a number above the
view's counter: `check` keeps `E-ENTRY-UNREGISTERED` and names the view notice's fetch first, `adopt --plan` prints
`may adopt`, both in the view notice's words, and neither tells a clone that may only be stale to adopt.

Every scenario is a real bare remote and real clones driven through the CLI, as AC-216's: the property is the gap
between the refs `git pull` moves and the ledger heads it leaves, read by `check`, the commit hook, `adopt --plan` and
`status` alike, and no unit below the service holds all four. The judgements run with the remote renamed away, so a
verb that fetched would fail or move a ref, and each test asserts that no ref moved.

The lexicon clause (`brief` of a row stating a number) is not here: a lexicon is a table registry keyed by text, whose
rows state no number, so the clause names a state the configuration refuses."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from support.asked import no_record, question
from support.check import NEXT_FETCH
from support.view import (AT_C, POSITIONS, REGISTRIES, default_branch, every_ref, fetch_of, grant, land_by_hand, ok,
                          placed, refreshed_clone, run_printed, seeded, status, view)
from support.world import FETCH_LEDGERS, TESSR_SHIM, command_shim, path_first, run_bounded, write_lf

TREES = ("HEAD", "default", "origin/main", "staged")
NOTE = "docs/notes/NOTE-2.md"
CHORE = "docs/chores.md#CHORE-2"
MEMBERS = [pytest.param(NOTE, "notes", "NOTE-2", id="an-entry-file"),
           pytest.param(CHORE, "chores", "CHORE-2", id="a-file-registry-row")]
POLICY = "\n[policy]\nadopt_on_commit = true\n"


def found(address: str, counter: int) -> str:
    return f"{address} above this clone's ledger view at counter {counter}; it may have been granted"


def check_next(tree: str) -> str:
    """The `next:` of a candidate above the view before a fetch (ADR-26.2.24.7): the fetch, then the check of the same
    tree stating it, the working tree named by no `--tree`."""
    named = "" if tree == "worktree" else f" --tree {tree}"
    return f"{NEXT_FETCH} && tessr check{named} --fetched"


def check_after(member: str, before: str = AT_C) -> str:
    """What the message of a candidate above the view says after its own words, the `next:` holding the fetch alone
    (AC-219): never "a wrong id", the claim (`<claim>`, ADR-26.2.21, `before` by where the checkout stands) or the
    rename."""
    return (f"; still above after the fetch, it was never allocated: claim it with {before}tessr adopt {member} --plan, or "
            "rename it")


def check_before(address: str, counter: int = 1) -> str:
    """What the message of a candidate above the view says before a fetch (ADR-26.2.24.5, AC-385): that the number
    may have been granted since, and never what it is after one; its `next:` the fetch alone."""
    return f"; {address} stands above this clone's ledger view at counter {counter}, so it may have been granted since the last fetch"


def plan_next(fetch: str) -> str:
    return fetch


def pulled(world, registries: str = REGISTRIES):
    """(remote, minter, reader, F): AC-219's premise. `reader`'s view stands at counter 1 of both registries; the
    minter lands CHORE-2 and NOTE-2; the reader runs `git pull origin main`, which moves C and the reader's branch and
    no ledger ref; F is the `next` of the view notice `tessr status` then prints."""
    remote, minter = seeded(world, registries)
    reader = refreshed_clone(world, remote, "reader")
    before = view(world, reader)
    grant(world, minter, "chores", "Second")
    grant(world, minter, "notes", "Second")
    world.git(reader, "pull", "-q", "origin", "main")
    assert view(world, reader) == before, "the premise: git pull leaves the ledger view alone"
    landed = world.git(minter, "rev-parse", "HEAD")
    assert default_branch(world, reader) == landed == world.git(reader, "rev-parse", "HEAD"), \
        "the premise: the pull moved C and the reader's branch"
    told = {fetch_of(notice["next"]) for notice in status(world, reader)["notices"]}
    assert told == {NEXT_FETCH}, f"the premise: one view notice's fetch, F; told {told}"
    return remote, minter, reader, told.pop()


def unreachable(world, remote: Path) -> Path:
    """Rename the remote away; the returned path renames it back."""
    gone = remote.rename(remote.with_name("gone.git"))
    with pytest.raises(AssertionError):
        world.git(remote.parent, "ls-remote", str(remote))
    return gone


def check_json(world, clone, tree: str) -> dict:
    return world.tessr(clone, "check", "--tree", tree, "--json").json()


def chores_row_location(clone: Path, key: str) -> str:
    """`docs/chores.md:<line>:<column>` of the row heading `## <key>`, bare or followed by ` — <title>`; the column of
    the key itself."""
    lines = (clone / "docs/chores.md").read_text("utf-8").splitlines()
    return f"docs/chores.md:{next(n for n, line in enumerate(lines, 1) if line.split(' — ')[0] == f'## {key}')}:4"


def expected_findings(clone: Path, tree: str, counter: int = 1) -> list[dict]:
    """The two findings of the pulled clone judged at `tree`, `location` and `message` as for any unregistered
    candidate."""
    return [{"code": "E-ENTRY-UNREGISTERED", "location": chores_row_location(clone, "CHORE-2"),
             "message": "the row CHORE-2 of registry chores is not registered: no ledger row resolves to it"
                        + check_before("CHORE-2", counter),
             "expected": "every row of the file an entry", "found": found("CHORE-2", counter),
             "next": check_next(tree)},
            {"code": "E-ENTRY-UNREGISTERED", "location": NOTE,
             "message": "the file is a candidate of registry notes and no ledger row resolves to it"
                        + check_before("NOTE-2", counter),
             "expected": "every candidate an entry", "found": found("NOTE-2", counter),
             "next": check_next(tree)}]


def hooked(world, clone: Path) -> dict[str, str]:
    """Install the commit hook in `clone`; the environment its hook finds `tessr` in."""
    ok(world.tessr(clone, "setup", "hooks"), "hooks install")
    command_shim(world.root / "shim", "tessr", TESSR_SHIM)
    return {**world.env, "PATH": path_first(world.root / "shim", world.env["PATH"])}


def commit(clone: Path, env: dict[str, str], message: str) -> subprocess.CompletedProcess:
    return run_bounded(["git", "commit", "-q", "-m", message], cwd=clone, env=env, capture_output=True,
                       encoding="utf-8")


def edit(world, clone: Path, path: str, text: str = "\nEdited.\n") -> None:
    write_lf(clone / path, (clone / path).read_text("utf-8") + text)
    world.git(clone, "add", path)


# -- check -------------------------------------------------------------------------------------------------------

def test_ac219_check_names_the_fetch_for_a_number_the_pull_brought(world):
    """On every committed and staged tree, exactly the two findings, their `found` in the view notice's words and their
    `next` F byte for byte; the worktree, which allows unfinished findings and runs no C3, passes. The remote is gone and no ref
    moves: the finding is a function of the tree and the ledger heads alone."""
    remote, _, reader, fetch = pulled(world)
    notice_lines = ok(world.tessr(reader, "status"), "status").out.splitlines()
    unreachable(world, remote)
    before = every_ref(world, reader)
    for tree in TREES:
        payload = check_json(world, reader, tree)
        assert (payload["exit"], payload["errors"]) == (1, expected_findings(reader, tree)), f"--tree {tree}: {payload}"
    expected = expected_findings(reader, "HEAD")
    human = world.tessr(reader, "check", "--tree", "HEAD")
    assert human.code == 1, human.out + human.err
    assert human.err.splitlines()[:4] == [
        f"tessr: error[E-ENTRY-UNREGISTERED]: {expected[0]['location']}: {expected[0]['message']}; expected "
        f"{expected[0]['expected']}, found {expected[0]['found']}.", f"  next: {expected[0]['next']}",
        f"tessr: error[E-ENTRY-UNREGISTERED]: {NOTE}: {expected[1]['message']}; expected {expected[1]['expected']}, "
        f"found {expected[1]['found']}.", f"  next: {expected[1]['next']}"], human.err
    assert "notice[" not in human.out + human.err, human.out + human.err
    assert any(f", {found('CHORE-2', 1).split(' ', 1)[1]} (still above" in line for line in notice_lines), \
        f"check's found is not the view notice's words:\n{notice_lines}"

    worktree = world.tessr(reader, "check", "--tree", "worktree")
    assert worktree.code == 1 and "error[" not in worktree.err, worktree.out + worktree.err
    assert every_ref(world, reader) == before, "a check moved a ref"


def test_ac219_a_citation_of_the_number_keeps_ac69(world):
    """One cause, two verdicts: the citation of CHORE-2 is still `E-CITE-UNKNOWN`, its message the fetched head, its
    `next` the fetch and the staged check that states it, and never a mint, beside the row's own finding."""
    remote, _, reader, fetch = pulled(world)
    unreachable(world, remote)
    write_lf(reader / "plan.md", "Follows CHORE-2.\n")
    world.git(reader, "add", "plan.md")
    head = world.git(reader, "rev-parse", "refs/tessera/fetched/origin/chores")
    errors = check_json(world, reader, "staged")["errors"]
    cited = [error for error in errors if error["location"] == "plan.md:1:9"]
    assert [[item["address"] for item in error.pop("suggestions")] for error in cited] == [["CHORE-1"]], cited
    assert cited == [{"code": "E-CITE-UNKNOWN", "location": "plan.md:1:9",
                      "message": f"CHORE-2 is above this clone's view of the chores ledger, last fetched at head "
                                 f"{head[:12]}", "expected": "an id up to CHORE-1", "found": "CHORE-2",
                      "next": "tessr system fetch && tessr check --tree staged --fetched"}
                     ], errors
    assert [error["code"] for error in errors if error is not cited[0]] == ["E-ENTRY-UNREGISTERED"] * 2, errors



def test_ac219_fetched_names_tessr_adopt_for_a_number_still_above(world):
    """With `--fetched`, each candidate stating a number above the view keeps its code, location and
    expected; its message and found say it was never granted, never that it may have been (ADR-26.2.24.5); its `next:` says the number was never granted, naming the correction or its claim, `tessr
    adopt` from the pulled checkout, and no fetch; the exit code is unchanged."""
    remote, _, reader, fetch = pulled(world)
    unreachable(world, remote)
    before = every_ref(world, reader)
    stated = world.tessr(reader, "check", "--tree", "HEAD", "--fetched", "--json").json()
    expected = [{**finding, "next": f"{finding['found'].split(' ', 1)[0]} was never allocated, though the ledgers were "
                                    f"just fetched: claim it: tessr adopt {member} --plan",
                 "message": finding["message"].split("; ", 1)[0] + check_after(member),
                 "found": finding["found"].removesuffix("; it may have been granted")}
                for finding, member in zip(expected_findings(reader, "HEAD"), (CHORE, NOTE))]
    assert (stated["exit"], stated["errors"]) == (1, expected), stated
    assert every_ref(world, reader) == before, "a check moved a ref"


def test_ac219_a_file_no_commit_states_is_given_the_adoption_before_any_fetch(world):
    """A file another numbering tool just wrote in the pulled clone, `docs/notes/NOTE-3.md`, staged, states NOTE-3
    above the view, which neither `HEAD` nor C states (ADR-26.2.24.7): no fetch can make it resolve, so its finding names
    the adoption at once, `found` the unregistered file, while the two candidates the pull brought keep F. The
    adoption reads the remote's ledger before it grants: once reachable, it grants NOTE-3 and the staged tree passes
    for that file; a clone that wrote the same file and took no fetch since is refused `E-ADOPT-KNOWN` by its own
    adoption, which read the grant on the remote."""
    remote, minter, reader, _ = pulled(world)
    fresh = "docs/notes/NOTE-3.md"
    write_lf(reader / fresh, "# NOTE-3 — Written by another tool\n")
    world.git(reader, "add", fresh)
    gone = unreachable(world, remote)
    before = every_ref(world, reader)
    errors = check_json(world, reader, "staged")["errors"]
    assert errors == [*expected_findings(reader, "staged"), {
        "code": "E-ENTRY-UNREGISTERED", "location": fresh,
        "message": "the file is a candidate of registry notes and no ledger row resolves to it; NOTE-3 stands above "
                   "this clone's ledger view at counter 1, in no commit: tessr adopt checks the remote's ledger "
                   "before it grants it; adopting it gives it a number for good",
        "expected": "every candidate an entry", "found": "an unregistered file", "next": f"tessr adopt {fresh} --plan"}], \
        errors
    assert every_ref(world, reader) == before, "a check moved a ref"
    gone.rename(remote)
    taken = world.clone(remote, "taken")
    write_lf(taken / fresh, "# NOTE-3 — Written by another tool\n")
    raced = world.tessr(reader, "adopt", fresh)
    assert raced.code == 0 and raced.out.startswith(f"adopted NOTE-3\t{fresh}"), raced.out + raced.err
    left = check_json(world, reader, "staged")["errors"]
    assert [error["location"] for error in left if error["location"] == fresh] == [], left
    refused = world.tessr(taken, "adopt", fresh)
    assert refused.code == 1 and refused.err.startswith(f"tessr: error[E-ADOPT-KNOWN]: {fresh}: "), \
        refused.out + refused.err


def test_ac219_a_number_the_default_branch_states_keeps_the_fetch(world):
    """The adoption at once is for a number no commit states (ADR-26.2.24.7): once the default branch as last fetched states
    NOTE-3, which the minter landed and B fetched with a plain `git fetch`, B's own staged file stating NOTE-3 keeps
    the fetch, as a number another clone may have granted to that very file."""
    remote, minter, reader, _ = pulled(world)
    grant(world, minter, "notes", "Third")
    world.git(reader, "fetch", "-q", "origin")
    mine = "docs/notes/NOTE-3.md"
    write_lf(reader / mine, "# NOTE-3 — Mine\n")
    world.git(reader, "add", mine)
    unreachable(world, remote)
    errors = [error for error in check_json(world, reader, "staged")["errors"] if error["location"] == mine]
    assert errors == [{"code": "E-ENTRY-UNREGISTERED", "location": mine,
                       "message": "the file is a candidate of registry notes and no ledger row resolves to it"
                                  + check_before("NOTE-3"),
                       "expected": "every candidate an entry", "found": found("NOTE-3", 1),
                       "next": check_next("staged")}], errors


def test_ac219_a_row_no_commit_states_is_given_the_adoption_too(world):
    """A row of the file Registry `chores` stating CHORE-3, written and staged in the pulled clone, which no commit
    states, is given its adoption at once, as a file is (ADR-26.2.24.7)."""
    remote, _, reader, _ = pulled(world)
    with (reader / "docs/chores.md").open("a", encoding="utf-8", newline="\n") as chores:
        chores.write("\n## CHORE-3 — Third\n")
    world.git(reader, "add", "docs/chores.md")
    unreachable(world, remote)
    location = chores_row_location(reader, "CHORE-3")
    errors = [error for error in check_json(world, reader, "staged")["errors"] if error["location"] == location]
    assert [(error["next"], error["found"]) for error in errors] == [
        ("tessr adopt docs/chores.md#CHORE-3 --plan", "the unregistered row CHORE-3")], errors
    assert errors[0]["message"].endswith("; CHORE-3 stands above this clone's ledger view at counter 1, in no commit: "
                                         "tessr adopt checks the remote's ledger before it grants it; adopting it "
                                         "gives it a number for good"), errors


def test_ac219_a_number_head_states_keeps_the_fetch_and_a_drafted_adoption_is_counted_as_a_draft(world):
    """The adoption at once is for a candidate whose `next:` is the adoption and whose number no commit states
    (ADR-26.2.24.7): a file committed on a branch, which `HEAD` states and the default branch does not, keeps the fetch;
    a file whose adoption a `draft` line of `.tessera/moves` drafts is a drafted adoption whatever number it states,
    counted in the draft notice on a branch (ADR-34.2.9)."""
    remote, _, reader, _ = pulled(world)
    world.git(reader, "checkout", "-q", "-b", "topic")
    committed, drafted = "docs/notes/NOTE-3.md", "docs/notes/NOTE-4.md"
    write_lf(reader / committed, "# NOTE-3 — On a branch\n")
    world.commit_all(reader, "NOTE-3 on a branch")
    write_lf(reader / drafted, "# NOTE-4 — Drafted\n")
    ok(world.tessr(reader, "adopt", "--provisional", drafted), "adopt --provisional")
    world.git(reader, "add", "-A")
    unreachable(world, remote)
    judged = check_json(world, reader, "staged")
    errors = {error["location"]: error for error in judged["errors"]}
    assert (errors[committed]["found"], errors[committed]["next"]) == (found("NOTE-3", 1), check_next("staged")), errors
    assert drafted not in errors, errors
    assert "branch topic holds 1 draft" in world.tessr(reader, "check", "--tree", "staged").out


# -- the commit hook ---------------------------------------------------------------------------------------------

def test_ac219_the_hook_refuses_only_a_commit_touching_the_finding_and_passes_it_after_f(world):
    """Policy absent, the hook never fetches and runs `--changed`: a commit elsewhere passes, an edit of NOTE-1 alone
    passes beside the unregistered NOTE-2, an edit of `docs/chores.md` is refused with CHORE-2's finding and that
    one only, and the same staged commit passes once F has run."""
    remote, _, reader, fetch = pulled(world)
    env = hooked(world, reader)
    gone = unreachable(world, remote)

    write_lf(reader / "README.md", "Outside every registry.\n")
    world.git(reader, "add", "README.md")
    elsewhere = commit(reader, env, "outside the storage")
    assert elsewhere.returncode == 0, elsewhere.stderr
    edit(world, reader, "docs/notes/NOTE-1.md")
    note = commit(reader, env, "NOTE-1 alone")
    assert note.returncode == 0, note.stderr

    edit(world, reader, "docs/chores.md")
    refused = commit(reader, env, "the chores file")
    assert refused.returncode == 1, refused.stderr
    finding = expected_findings(reader, "staged")[0]
    assert (f"error[E-ENTRY-UNREGISTERED]: {finding['location']}: {finding['message']}; expected "
            f"{finding['expected']}, found {finding['found']}.\n  next: {finding['next']}\n") in refused.stderr, \
        refused.stderr
    assert refused.stderr.count("error[") == 1, refused.stderr

    gone.rename(remote)
    run_printed(world, reader, finding["next"])
    landed = commit(reader, env, "the chores file")
    assert landed.returncode == 0, landed.stderr


def test_ac219_with_the_policy_on_the_hook_fetches_before_it_adopts(world):
    """`policy.adopt_on_commit = true` on the default branch: the same commit passes in the stale clone and adds no
    ledger row anywhere, since the hook's adoption fetched first and found CHORE-2 an entry."""
    remote, _, reader, _ = pulled(world, REGISTRIES + POLICY)
    env = hooked(world, reader)
    granted = world.remote_refs(remote)
    edit(world, reader, "docs/chores.md")
    landed = commit(reader, env, "the chores file")
    assert landed.returncode == 0, landed.stderr
    assert world.remote_refs(remote) == granted, "the hook's adoption wrote a ledger row"
    assert view(world, reader) == "\n".join(f"{ref.replace('/alloc/', '/fetched/origin/')} {oid}"
                                            for ref, oid in sorted(granted.items()) if "/alloc/" in ref), \
        "the hook's adoption did not fetch"


def test_ac219_the_stale_policy_commit_is_refused_without_the_policy(world):
    """The control of the policy test: the same clone and commit with the policy absent, the remote unreachable, is
    refused, so its pass is the policy's fetch and not a commit the hook never judged. Reachable, the hook's own one
    fetch (RUL-187) would bring the grant and pass it too."""
    remote, _, reader, _ = pulled(world)
    env = hooked(world, reader)
    unreachable(world, remote)
    edit(world, reader, "docs/chores.md")
    refused = commit(reader, env, "the chores file")
    assert refused.returncode == 1 and "error[E-ENTRY-UNREGISTERED]: docs/chores.md:" in refused.stderr, refused.stderr


# -- adopt --plan and adopt --------------------------------------------------------------------------------------

@pytest.mark.parametrize("member, registry, address", MEMBERS)
def test_ac219_the_plan_says_may_adopt_and_names_the_fetch(world, member, registry, address):
    """Exit 0, no error code and no notice: `may adopt` in the view notice's words, then the fetch once, right after it,
    then the ledger line; JSON the same, `above_view` and `next` present."""
    remote, _, reader, fetch = pulled(world)
    unreachable(world, remote)
    before = every_ref(world, reader)
    head = world.git(reader, "rev-parse", f"refs/tessera/fetched/origin/{registry}")

    human = world.tessr(reader, "adopt", "--plan", member)
    assert (human.code, human.err) == (0, ""), human.out + human.err
    assert human.out.splitlines() == [
        f"may adopt {address}\t{member}\t({found(address, 1).split(' ', 1)[1]})",
        "  still above after the fetch, tessr adopt claims it", f"  next: {plan_next(fetch)}",
        f"{registry}: computed against ledger {head}",
        f"configuration: default branch at {default_branch(world, reader)[:12]}", f"next: tessr adopt {member}"], human.out
    assert "would adopt" not in human.out and "error[" not in human.out and "notice[" not in human.out, human.out

    payload = ok(world.tessr(reader, "adopt", "--plan", member, "--json"), "adopt --plan --json").json()
    assert payload["registries"] == [{"registry": registry, "ledger": head, "adopted": [
        {"id": address, "number": 2, "path": member, "above_view": 1}]}], payload
    assert (payload["next"], payload["apply"]) == (plan_next(fetch), f"tessr adopt {member}"), payload
    assert every_ref(world, reader) == before, "a plan moved a ref"


def test_ac219_the_plan_names_the_fetch_once_for_the_invocation(world):
    """Two registries in one plan, each with a number above the view: one `next` line, after the last `may adopt`."""
    remote, _, reader, fetch = pulled(world)
    unreachable(world, remote)
    lines = ok(world.tessr(reader, "adopt", "--plan", NOTE, CHORE), "adopt --plan").out.splitlines()
    assert [line.split(" ", 1)[0] for line in lines] == ["may", "chores:", "may", "", "", "notes:", "configuration:", "next:"], \
        lines
    assert lines[3:5] == ["  still above after the fetch, tessr adopt claims it", f"  next: {plan_next(fetch)}"], lines


def test_ac219_the_apply_still_fetches_first_and_refuses_a_granted_number(world):
    """`tessr adopt` of NOTE-2 fetches, finds it an entry and refuses it `E-ADOPT-KNOWN`; the view is level after."""
    remote, _, reader, _ = pulled(world)
    applied = world.tessr(reader, "adopt", NOTE)
    assert applied.code == 1 and "error[E-ADOPT-KNOWN]" in applied.err, applied.out + applied.err
    assert view(world, reader) == "\n".join(f"{ref.replace('/alloc/', '/fetched/origin/')} {oid}" for ref, oid in
                                            sorted(world.remote_refs(remote).items()) if "/alloc/" in ref)


def test_ac219_after_the_fetch_every_tree_passes_and_the_plan_refuses(world):
    """F run: the findings go on all four trees, and the plan of either member is `E-ADOPT-KNOWN`, as the apply."""
    remote, _, reader, fetch = pulled(world)
    run_printed(world, reader, fetch)
    unreachable(world, remote)
    for tree in TREES:
        result = world.tessr(reader, "check", "--tree", tree)
        assert result.code == 0, f"--tree {tree}: {result.out}{result.err}"
    for member in (NOTE, CHORE):
        planned = world.tessr(reader, "adopt", "--plan", member)
        assert planned.code == 1 and "error[E-ADOPT-KNOWN]" in planned.err, planned.out + planned.err


def test_ac219_a_number_written_by_hand_reads_the_same_and_the_apply_claims_it(world):
    """NOTE-40, landed with no grant, in a view level with the remote after F: the same finding with the fetched
    counter, `may adopt NOTE-40`, and the apply records NOTE-40, the id the plan named. Never "granted"."""
    remote, minter = seeded(world)
    reader = refreshed_clone(world, remote, "reader")
    land_by_hand(world, minter, {"docs/notes/NOTE-40.md": "# NOTE-40 — Hand\n"})
    world.git(reader, "pull", "-q", "origin", "main")
    run_printed(world, reader, NEXT_FETCH)
    level = view(world, reader)
    assert world.remote_refs(remote)["refs/tessera/alloc/notes"] in level, "the premise: the view is level"
    member = "docs/notes/NOTE-40.md"
    gone = unreachable(world, remote)

    errors = check_json(world, reader, "HEAD")["errors"]
    assert [(error["location"], error["found"], error["next"]) for error in errors] == [
        (member, found("NOTE-40", 1), check_next("HEAD"))], errors
    planned = ok(world.tessr(reader, "adopt", "--plan", member), "adopt --plan").out
    assert planned.startswith(f"may adopt NOTE-40\t{member}\t("), planned
    for text in (planned, *(error["found"] for error in errors)):
        assert text.count("granted") == text.count("may have been granted"), text

    gone.rename(remote)
    applied = ok(world.tessr(reader, "adopt", member), "adopt")
    assert applied.out.splitlines()[0] == f"adopted NOTE-40\t{member}", applied.out
    assert ok(world.tessr(reader, "check", "--tree", "HEAD"), "check after the adoption")


@pytest.mark.parametrize("position", POSITIONS)
def test_ac219_the_finding_names_the_claim_wherever_the_checkout_stands(world, position):
    """`E-ENTRY-UNREGISTERED` above the view (AC-219), judged once the ledgers were fetched (`--fetched`, ADR-26.2.24.5),
    reads `; still above after the fetch, it was never allocated: claim it with <claim>, or rename it`, never "a wrong id", `<claim>` in the form where the checkout stands
    (ADR-26.2.21), for NOTE-40, landed with no grant, judged on the default branch after F; the claim, run as
    printed, adopts NOTE-40, after which that tree passes."""
    remote, minter = seeded(world)
    reader = refreshed_clone(world, remote, "reader")
    land_by_hand(world, minter, {"docs/notes/NOTE-40.md": "# NOTE-40 — Hand\n"})
    before = placed(world, reader, position)
    run_printed(world, reader, NEXT_FETCH)
    member = "docs/notes/NOTE-40.md"
    gone = unreachable(world, remote)
    (error,) = world.tessr(reader, "check", "--tree", "default", "--fetched", "--json").json()["errors"]
    claimed = f"{before}tessr adopt {member} --plan"
    assert (error["location"], error["message"], error["next"]) == (
        member, "the file is a candidate of registry notes and no ledger row resolves to it"
        + check_after(member, before),
        f"NOTE-40 was never allocated, though the ledgers were just fetched: claim it: {claimed}"), error
    assert "wrong id" not in error["message"], error
    claim = error["message"].split("claim it with ", 1)[1].removesuffix(", or rename it")
    assert claim == f"{before}tessr adopt {member} --plan", error
    fetched = world.tessr(reader, "check", "--tree", "default", "--fetched", "--json").json()["errors"]
    assert [item["next"] for item in fetched] == [
        f"NOTE-40 was never allocated, though the ledgers were just fetched: claim it: {claim}"], fetched

    gone.rename(remote)
    planned = run_printed(world, reader, claim)
    assert planned.splitlines()[-1] == f"next: tessr adopt {member}", "the claim's plan ends on its apply"
    run_printed(world, reader, planned.splitlines()[-1].removeprefix("next: "))
    assert ok(world.tessr(reader, "check", "--tree", "default"), "check of the default branch after the claim")
    assert world.tessr(reader, "brief", "NOTE-40").code == 0


def test_ac219_a_number_only_the_index_states_is_claimed_where_it_stands(world):
    """A candidate above the view that neither `HEAD` nor the default branch states, staged on a branch, is claimed by
    `tessr adopt` alone, its `next:` before any fetch (ADR-26.2.24.7): C has nothing of it to bring, so no merge or switch
    is named, and the claim, run as printed on that branch, adopts it from the working tree."""
    remote, _ = seeded(world)
    reader = refreshed_clone(world, remote, "reader")
    world.git(reader, "checkout", "-q", "-b", "topic")
    member = "docs/notes/NOTE-7.md"
    write_lf(reader / member, "# NOTE-7 — Local\n")
    world.git(reader, "add", member)
    gone = unreachable(world, remote)
    (error,) = world.tessr(reader, "check", "--tree", "staged", "--fetched", "--json").json()["errors"]
    gone.rename(remote)
    claim = error["next"]
    assert claim == f"tessr adopt {member} --plan" and "claim it with" not in error["message"], error
    planned = run_printed(world, reader, claim)
    assert planned.splitlines()[-1] == f"next: tessr adopt {member}", "the plan ends on its apply"
    run_printed(world, reader, planned.splitlines()[-1].removeprefix("next: "))
    assert world.tessr(reader, "brief", "NOTE-7").code == 0


# -- what keeps tessr adopt --------------------------------------------------------------------------------------

def keeps_adopt(world, clone: Path, member: str, location: str, address: str, line: str = "") -> None:
    """`check --tree HEAD` gives `member`, at `location`, its ordinary finding, `next` `tessr adopt <member>` or `line`, and
    `adopt --plan` of it says `would adopt <address>`, with no top-level `next`."""
    errors = [error for error in check_json(world, clone, "HEAD")["errors"] if error["location"] == location]
    assert [(error["code"], error["next"]) for error in errors] == [
        ("E-ENTRY-UNREGISTERED", line or f"tessr adopt {member} --plan")], errors
    assert "above this clone" not in errors[0]["found"], errors
    payload = ok(world.tessr(clone, "adopt", "--plan", member, "--json"), "adopt --plan --json").json()
    rows = [row for report in payload["registries"] for row in report["adopted"]]
    assert [row["id"] for row in rows] == [address] and "above_view" not in rows[0] and "next" not in payload, payload
    human = ok(world.tessr(clone, "adopt", "--plan", member), "adopt --plan").out
    assert human.startswith(f"would adopt {address}\t{member}") and "  next: " not in human, human


def test_ac219_a_candidate_stating_no_number_keeps_adopt(world):
    """A file the template does not number and a row keyed by its text, in the stale clone: no number, nothing above,
    `would adopt` against the view, past the numbers
    that `NOTE-2.md` and the row `CHORE-2` hold in this clone."""
    remote, _, reader, _ = pulled(world)
    write_lf(reader / "docs/notes/sweep.md", "# Sweep\n")
    edit(world, reader, "docs/chores.md", "\n## Sweep\n\nBody.\n")
    world.commit_all(reader, "two unnumbered candidates")
    unreachable(world, remote)
    keeps_adopt(world, reader, "docs/notes/sweep.md", "docs/notes/sweep.md", "NOTE-3",
                question("notes", "docs/notes/sweep.md", "sweep.md"))
    keeps_adopt(world, reader, "docs/chores.md#sweep", chores_row_location(reader, "Sweep"), "CHORE-3",
                "if it is a record of chores: tessr adopt docs/chores.md#sweep --plan; if it is not: write it with no level 2 heading")


def test_ac219_a_number_at_or_below_the_counter_keeps_adopt_even_claimed_elsewhere(world):
    """The view's notes counter is 5 (NOTE-5 claimed by a numbered adoption); another clone then claims the skipped
    NOTE-3 and lands it. NOTE-3 is at or below the view, so `check` cannot see the claim and keeps `tessr adopt`,
    whose own fetch decides."""
    remote, minter = seeded(world)
    land_by_hand(world, minter, {"docs/notes/NOTE-5.md": "# NOTE-5 — Hand\n"})
    ok(world.tessr(minter, "adopt", "docs/notes/NOTE-5.md"), "adopt NOTE-5")
    reader = refreshed_clone(world, remote, "reader")
    land_by_hand(world, minter, {"docs/notes/NOTE-3.md": "# NOTE-3 — Hand\n"})
    ok(world.tessr(minter, "adopt", "docs/notes/NOTE-3.md"), "adopt the skipped NOTE-3")
    world.git(reader, "pull", "-q", "origin", "main")
    unreachable(world, remote)
    assert [row["counter"] for row in status(world, reader)["registries"] if row["registry"] == "notes"] == [5], \
        "the premise: the view's counter is 5"
    keeps_adopt(world, reader, "docs/notes/NOTE-3.md", "docs/notes/NOTE-3.md", "NOTE-3")


def test_ac219_local_mode_keeps_adopt_whatever_the_number(world):
    """In local mode the view is the ledger: NOTE-9 above its counter is an ordinary candidate."""
    repo = world.repo("repo")
    world.write_config(repo, REGISTRIES, remote="")
    (repo / "docs/notes").mkdir(parents=True)
    write_lf(repo / "docs/chores.md", "# Chores\n\n")
    world.commit_all(repo, "the configuration")
    ok(world.tessr(repo, "setup", "converge"), "converge")
    write_lf(repo / "docs/notes/NOTE-9.md", "# NOTE-9 — Hand\n")
    world.commit_all(repo, "a number no ledger granted")
    keeps_adopt(world, repo, "docs/notes/NOTE-9.md", "docs/notes/NOTE-9.md", "NOTE-9")


def test_ac219_a_registry_with_no_ledger_in_the_view_is_left_to_its_absence(world):
    """With `notes` missing from the view, the coordinate reports the absence and `check` judges the registry as its
    initialisation (AC-76's), so NOTE-2 gets no finding; the plan, against the ledger its creation would write, keeps
    `would adopt` for NOTE-7, written on the clone's branch above that projection, and names no fetch. `chores`, behind
    in the same run, is told."""
    remote, _, reader, fetch = pulled(world)
    world.unseen(reader, "notes")
    write_lf(reader / "docs/notes/NOTE-7.md", "# NOTE-7 — Local\n")
    world.commit_all(reader, "above any projection of the default branch")
    unreachable(world, remote)
    human = world.tessr(reader, "check", "--tree", "HEAD", "--verbose")
    assert "notes absent, judged as its initialisation" in human.out, human.out
    errors = check_json(world, reader, "HEAD")["errors"]
    assert errors == expected_findings(reader, "HEAD")[:1], errors
    member = "docs/notes/NOTE-7.md"
    payload = ok(world.tessr(reader, "adopt", "--plan", member, "--json"), "adopt --plan --json").json()
    assert payload["registries"][0]["adopted"][-1] == {"id": "NOTE-7", "number": 7, "path": member}, payload
    assert "next" not in payload, payload
    lines = ok(world.tessr(reader, "adopt", "--plan", member), "adopt --plan").out.splitlines()
    assert f"would adopt NOTE-7\t{member}" in lines and not any(line.startswith("  next: ") for line in lines), lines


# -- what takes the fetch whatever else holds --------------------------------------------------------------------

def test_ac219_a_number_the_default_branch_does_not_hold_takes_the_fetch(world):
    """NOTE-7 written on the clone's own branch, never pushed: `check` reads no default branch, so it is told the
    same; `status`, which reads only C, is not."""
    remote, _ = seeded(world)
    reader = refreshed_clone(world, remote, "reader")
    write_lf(reader / "docs/notes/NOTE-7.md", "# NOTE-7 — Local\n")
    world.commit_all(reader, "ahead of C")
    unreachable(world, remote)
    errors = check_json(world, reader, "HEAD")["errors"]
    assert [(error["found"], error["next"]) for error in errors] == [
        (found("NOTE-7", 1), check_next("HEAD"))], errors
    assert status(world, reader)["notices"] == [], "the premise: C does not hold NOTE-7"


def test_ac219_one_unbound_entry_does_not_displace_the_fetch(world):
    """NOTE-1 deleted, so `notes` holds one unbound entry: an unnumbered candidate may be its successor and gets
    the choice between `tessr relink` and `tessr adopt`, while NOTE-2, above the view, still gets the fetch."""
    remote, _, reader, fetch = pulled(world)
    world.git(reader, "rm", "-q", "docs/notes/NOTE-1.md")
    write_lf(reader / "docs/notes/moved.md", "# Moved\n")
    world.commit_all(reader, "NOTE-1 unbound, one unnumbered candidate")
    unreachable(world, remote)
    errors = {error["location"]: error for error in check_json(world, reader, "HEAD")["errors"]
              if error["code"] == "E-ENTRY-UNREGISTERED"}
    assert errors["docs/notes/moved.md"]["next"] == ("if it is that entry: tessr relink NOTE-1 docs/notes/moved.md; if "
                                                     "it is a new document: tessr adopt docs/notes/moved.md --plan"
                                                     + no_record("notes", "moved.md")), errors
    assert (errors[NOTE]["found"], errors[NOTE]["next"]) == (found("NOTE-2", 1), check_next("HEAD")), errors


# -- determinism -------------------------------------------------------------------------------------------------

def test_ac219_two_clones_print_byte_identical_findings_and_plans(world):
    """One tree, one set of ledger heads, one configuration: one view from a tessr verb, the other from git alone,
    at different depths of the filesystem; `check` and `adopt --plan`, text and JSON, are the same bytes."""
    remote, minter = seeded(world)
    by_tessr = refreshed_clone(world, remote, "a/by-tessr")
    by_git = world.clone(remote, "elsewhere/deeper/by-git")
    world.git(by_git, "fetch", "-q", "origin", *FETCH_LEDGERS)
    assert view(world, by_tessr) == view(world, by_git), "the premise: one view in both clones"
    grant(world, minter, "chores", "Second")
    grant(world, minter, "notes", "Second")
    for clone in (by_tessr, by_git):
        world.git(clone, "pull", "-q", "origin", "main")
    unreachable(world, remote)
    for argv in (("check", "--tree", "HEAD"), ("check", "--tree", "HEAD", "--json"), ("adopt", "--plan", NOTE, CHORE),
                 ("adopt", "--plan", NOTE, CHORE, "--json")):
        results = [world.tessr(clone, *argv) for clone in (by_tessr, by_git)]
        assert "above" in results[0].out + results[0].err, f"the premise: tessr {' '.join(argv)} is told"
        assert (results[0].code, results[0].out, results[0].err) == (results[1].code, results[1].out, results[1].err), \
            f"tessr {' '.join(argv)} differs between the clones:\n{results[0]}\n{results[1]}"


def test_the_working_tree_gives_its_unfinished_finding_in_its_form_after_a_lazy_fetch_that_moves_nothing(world):
    """ADR-26.2.8, ADR-8.2: `tessr check` of the working tree fetches lazily for a Citation above the view, and when
    the fetch moves nothing, each finding takes its after-fetch form, the unfinished ones included: NOTE-40, landed
    by hand with no grant, pulled and cited, is an unfinished finding whose `next:` says it was never allocated."""
    remote, minter = seeded(world)
    reader = refreshed_clone(world, remote, "reader")
    land_by_hand(world, minter, {"docs/notes/NOTE-40.md": "# NOTE-40 — Hand\n"})
    world.git(reader, "pull", "-q", "origin", "main")
    write_lf(reader / "plan.md", "Follows NOTE-40.\n")
    world.git(reader, "add", "plan.md")
    before = every_ref(world, reader)
    judged = world.tessr(reader, "check", "--json").json()
    (finding,) = [item for item in judged.get("unfinished", []) if item["location"] == "docs/notes/NOTE-40.md"]
    assert judged["fetched"] is not None and finding["next"] == (
        "NOTE-40 was never allocated, though the ledgers were just fetched: claim it: tessr adopt "
        "docs/notes/NOTE-40.md --plan"), judged
    assert every_ref(world, reader) == before, "a fetch that moved nothing moved a ref"


def test_a_lazy_fetch_that_moves_nothing_answers_a_landed_entry_as_a_stated_fetch_does(world):
    # refs: AC-287
    """NOTE-40, landed by hand with no grant: the finding says it was never granted, and nothing of it says that it may
    have been."""
    remote, minter = seeded(world)
    reader = refreshed_clone(world, remote, "reader")
    land_by_hand(world, minter, {"docs/notes/NOTE-40.md": "# NOTE-40 — Hand\n"})
    world.git(reader, "pull", "-q", "origin", "main")
    write_lf(reader / "plan.md", "Follows NOTE-40.\n")
    world.git(reader, "add", "plan.md")
    lazy, stated = (world.tessr(reader, "check", "--json", *more).json() for more in ((), ("--fetched",)))
    assert (lazy.pop("fetched"), stated.pop("fetched")) == ("run", "stated")
    assert lazy == stated
