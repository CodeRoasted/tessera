"""AC-216: the view notice of `tessr status` (RUL-128): a clone is told that its ledger view is
behind what it can already see, with no clock and no network.

In a clone of a remote, `status` reads two coordinates that move apart: the default branch's commit C
(`refs/remotes/<remote>/<default_branch>`, which a plain `git fetch` moves) and the ledger heads
(`refs/tessera/fetched/<remote>/*`, which it does not). A number C states above the view's counter may have been
granted, or may be a wrong id written by hand, and the two coordinates cannot tell which: the notice is a function of
the commit and the ledger heads (ADR-1), last in the `notices` of `status`, and it keeps AC-7's
byte-identical `status --json` (no wall-clock value in `status`).

Every scenario is a real bare remote and real clones driven through the CLI: the property is the gap between two
sets of refs that git, the engine and the two doors each touch, and no unit below them holds both.

The Action clause of AC-216 lives in `tests/system/test_action.py`, with the harness that runs `ci/action.sh`.
The accepted limit of RUL-128, a number on the remote and not on C, is proved here as silence: nothing can prove it
seen."""

from __future__ import annotations

import shutil

import pytest

from support.check import NEXT_FETCH, offline
from support.view import (BEHIND, POSITIONS, REGISTRIES, chores_file, claim_next, claim_of, default_branch, every_ref, fetch_of, grant,
                          land_by_hand, ok, placed, refreshed_clone, run_claimed, run_printed, seeded, status, view)
from support.world import FETCH_LEDGERS, STARTED, TESSR_SHIM, command_shim, local_repo_with, path_first, run_bounded, write_lf

TOLD = [pytest.param("chores", "docs/chores.md", ["Second", "Third"], "CHORE-3", id="file-registry-the-greatest-of-two"),
        pytest.param("notes", "docs/notes", ["Second"], "NOTE-2", id="directory-registry")]

NOT_IN_KEY_ORDER = """\
schema = 15

[project]
name = "viewed"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"

[registries.notes.shape]
enforce = "new"

[registries.chores]
prefix = "CHORE"
title = "Chores"
counter_start = 1
lifetime = "temporary"
max_age = 1

[registries.chores.storage]
kind = "file"
path = "docs/chores.md"

[registries.chores.rows]
on = "heading"
level = 2

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1
check_links = false

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""

LONG_AFTER_ANY_GRANT = "2099-01-01T12:00:00+0000"
"""A grant day is the wall clock's (`ledger.today`, in the mint): C dated here puts CHORE-1 past `max_age` on any
plausible clock, and the one test using it asserts the order of the kinds, no value the clock reaches."""


def told_reader(world, *granted: tuple[str, str]):
    """(remote, minter, reader): `reader`'s view stands at number 1 of both registries, the minter landed each of
    `granted` (registry, title), and a plain fetch brought C to the reader and left its view. Asserts that premise."""
    remote, minter = seeded(world)
    reader = refreshed_clone(world, remote, "reader")
    before = view(world, reader)
    for registry, title in granted:
        grant(world, minter, registry, title)
    world.git(reader, "fetch", "-q", "origin")
    assert view(world, reader) == before, "the premise: a plain git fetch leaves the ledger view alone"
    assert default_branch(world, reader) == default_branch(world, minter), "the premise: the fetch brought C"
    return remote, minter, reader


def expected_line(registry: str, address: str, viewed: int) -> str:
    """The view notice's head: neither the Registry's path nor C's hex, which `--json` keeps (AC-265)."""
    return (f"notice[view]: {registry}: {address} stands at the default branch, above this clone's ledger view at "
            f"counter {viewed}; it may have been granted (still above after the fetch, it was never allocated: tessr adopt "
            "claims it)")


def registry_row(lines: list[str], registry: str) -> list[str]:
    """The key, prefix, counter and path cells of `registry`'s row of the registries table."""
    return next(line.split()[:4] for line in lines if line.startswith(f"  {registry} "))


def view_notice(registry: str, path: str, address: str, commit: str, viewed: int, before: str = BEHIND) -> dict:
    return {"kind": "view", "registry": registry, "path": path, "commit": commit, "counter": viewed, "address": address,
            "next": claim_next(path, before)}


def counter(payload: dict, registry: str) -> int | None:
    return next(row["counter"] for row in payload["registries"] if row["registry"] == registry)


@pytest.mark.parametrize("registry, path, titles, address", TOLD)
def test_ac216_a_clone_whose_view_is_behind_the_default_branch_is_told(world, registry, path, titles, address):
    """The measured case, `tessr status` printing TASK counter 102 with a higher number in `docs/tasks.md`, to the byte: the
    registry behind, the greatest number C states, the counter of the view and how to refresh, the last lines of the
    output and on standard output; JSON the same, with the commit. Status stays a read (AC-31): no ref of
    the clone moves."""
    _, _, reader = told_reader(world, *((registry, title) for title in titles))
    before = every_ref(world, reader)
    commit = default_branch(world, reader)

    human = ok(world.tessr(reader, "status"), "status")
    assert human.err == "", human.err
    lines = human.out.splitlines()
    assert registry_row(lines, registry) == [registry, address.split("-")[0], "1", path], \
        f"status reads the view, whatever it tells: {human.out}"
    assert lines[-2:] == [expected_line(registry, address, 1), f"  next: {claim_next(path)}"], human.out
    assert lines[1] == f"configuration: default branch at {commit[:12]}", human.out
    assert sum(line.startswith("notice[") for line in lines) == 1, human.out

    payload = status(world, reader)
    assert counter(payload, registry) == 1, payload["registries"]
    assert payload["notices"] == [view_notice(registry, path, address, commit, 1)], payload["notices"]
    assert every_ref(world, reader) == before, "status moved a ref: a read refreshes nothing"


def test_ac216_the_notice_names_the_greatest_number_not_the_last_one_read(world):
    """Row order and git's name order are both not number order: NOTE-10 sorts before NOTE-9, CHORE-8 is written after
    CHORE-9."""
    remote, minter = seeded(world)
    reader = refreshed_clone(world, remote, "reader")
    chores = "# Chores\n\n## CHORE-1 — First\n\nBody.\n\n## CHORE-9 — Hand\n\nBody.\n\n## CHORE-8 — Hand\n\nBody.\n"
    land_by_hand(world, minter, {"docs/chores.md": chores, "docs/notes/NOTE-9.md": "# NOTE-9 — Hand\n",
                                 "docs/notes/NOTE-10.md": "# NOTE-10 — Hand\n"})
    world.git(reader, "fetch", "-q", "origin")
    told = {notice["registry"]: notice["address"] for notice in status(world, reader)["notices"]}
    assert told == {"chores": "CHORE-9", "notes": "NOTE-10"}, told


def test_ac216_two_view_notices_stand_in_the_order_of_their_registry_keys(world):
    """Declared `notes` then `chores`: the order of the declaration cannot pass for the order of the keys, should the
    configuration ever stop sorting them."""
    remote, minter = seeded(world, NOT_IN_KEY_ORDER)
    reader = refreshed_clone(world, remote, "reader")
    grant(world, minter, "notes", "Second")
    grant(world, minter, "chores", "Second")
    world.git(reader, "fetch", "-q", "origin")
    commit = default_branch(world, reader)
    views = [notice for notice in status(world, reader)["notices"] if notice["kind"] == "view"]
    assert views == [view_notice("chores", "docs/chores.md", "CHORE-2", commit, 1),
                     view_notice("notes", "docs/notes", "NOTE-2", commit, 1)], views
    lines = ok(world.tessr(reader, "status"), "status").out.splitlines()
    assert [line for line in lines if line.startswith("notice[view]")] == [
        expected_line("chores", "CHORE-2", 1), expected_line("notes", "NOTE-2", 1)], lines


def test_ac216_the_view_notices_come_after_age_links_and_shape(world):
    """Every kind firing in one run, text and JSON, in order: the fixture is a remote one, since local mode has
    no view notice to place."""
    remote, minter = seeded(world, NOT_IN_KEY_ORDER)
    reader = refreshed_clone(world, remote, "reader")
    ok(world.tessr(minter, "mint", "chores", "Second"), "mint")
    ok(world.tessr(minter, "mint", "notes", "Second"), "mint")
    world.git(minter, "add", "-A")
    env = {**world.env, "GIT_COMMITTER_DATE": LONG_AFTER_ANY_GRANT, "GIT_AUTHOR_DATE": LONG_AFTER_ANY_GRANT}
    run_bounded(["git", "commit", "-q", "-m", "landed long after"], cwd=minter, env=env, check=True)
    world.git(minter, "push", "-q", "origin", "main")
    world.git(reader, "fetch", "-q", "origin")

    notices = status(world, reader)["notices"]
    assert [notice["kind"] for notice in notices] == ["age", "links", "shape", "view", "view"], notices
    assert [notice["registry"] for notice in notices[-2:]] == ["chores", "notes"], notices
    lines = ok(world.tessr(reader, "status"), "status").out.splitlines()
    kinds = [line.split("]")[0] for line in lines if line.startswith("notice[")]
    assert kinds == ["notice[age", "notice[links", "notice[shape", "notice[view", "notice[view"], lines
    assert lines[1].startswith("configuration: ") and lines[-1] == f"  next: {claim_next('docs/notes')}", lines


@pytest.mark.parametrize("refresh", [
    pytest.param(lambda world, clone, line: run_printed(world, clone, line), id="the-next-line-as-printed"),
    pytest.param(lambda world, clone, line: ok(world.tessr(clone, "setup", "converge", "--plan"), "converge --plan"),
                 id="converge-plan-which-writes-nothing-else"),
])
def test_ac216_refreshing_the_view_ends_the_notice(world, refresh):
    """Either refresh a reader has, neither of them a mint, brings the counter up and the notice stops: a notice that
    outlives its cause would teach readers to ignore it."""
    _, _, reader = told_reader(world, ("chores", "Second"), ("chores", "Third"))
    told = status(world, reader)["notices"]
    assert [notice["address"] for notice in told] == ["CHORE-3"], "the premise: the clone is told before it refreshes"
    head = default_branch(world, reader)
    refresh(world, reader, fetch_of(told[0]["next"]))
    payload = status(world, reader)
    assert counter(payload, "chores") == 3, payload["registries"]
    assert payload["notices"] == [], f"told after the refresh: {payload['notices']}"
    assert default_branch(world, reader) == head, "the refresh brought ledgers only"


def test_ac216_tessr_fetch_brings_the_view_level_and_its_plan_moves_nothing(world):
    """`tessr system fetch --plan` prints the one `git fetch` it would run, on one line, and moves no ref; `tessr system fetch` then
    exits 0, prints the default branch's move and one line per Registry, `chores` moved `<old12>..<new12>`, and the
    next `status` reads the counter 3 and no view notice (ADR-2.2, UGD-17)."""
    _, _, reader = told_reader(world, ("chores", "Second"), ("chores", "Third"))
    before = every_ref(world, reader)
    old = world.git(reader, "rev-parse", "refs/tessera/fetched/origin/chores")
    notes = world.git(reader, "rev-parse", "refs/tessera/fetched/origin/notes")
    commit = default_branch(world, reader)
    planned = ok(world.tessr(reader, "system", "fetch", "--plan"), "fetch --plan")
    assert planned.out.splitlines() == [
        "git fetch --prune --end-of-options origin '+refs/heads/main:refs/remotes/origin/main' "
        "'+refs/tessera/alloc/*:refs/tessera/fetched/origin/*' '+refs/tessera/reset/*:refs/tessera/fetched-reset/origin/*' "
        "'+refs/tessera/floor/*:refs/tessera/fetched-floor/origin/*' '+refs/tessera/cleared*:refs/tessera/fetched-cleared/origin*' "
        "'+refs/tessera/identity*:refs/tessera/fetched-identity/origin*'",
        f"configuration: default branch at {commit[:12]}"], planned.out
    assert every_ref(world, reader) == before, "fetch --plan moved a ref"
    data = world.tessr(reader, "system", "fetch", "--plan", "--json")
    assert data.code == 0, data.out
    answer = {key: value for key, value in data.json().items() if key not in ("coordinate", "engine_version")}
    assert (sorted(answer), answer["mode"], answer["command"]) == (
        ["command", "configuration", "mode"], "remote", planned.out.splitlines()[0]), answer
    assert every_ref(world, reader) == before, "fetch --plan --json moved a ref"

    fetched = ok(world.tessr(reader, "system", "fetch"), "fetch")
    new = world.git(reader, "rev-parse", "refs/tessera/fetched/origin/chores")
    assert new != old, "the premise: the remote's chores ledger moved"
    assert fetched.out.splitlines() == [
        "fetched from origin: default branch main unchanged", f"  chores  ledger {old[:12]}..{new[:12]}",
        "  notes   ledger unchanged", f"configuration: default branch at {commit[:12]}"], fetched.out
    assert world.git(reader, "rev-parse", "refs/tessera/fetched/origin/notes") == notes
    payload = status(world, reader)
    assert counter(payload, "chores") == 3 and payload["notices"] == [], payload


def test_ac216_a_rewound_ledger_refuses_the_fetch_and_moves_no_mark(world):
    """With the remote's `chores` Ledger rewound by a force-push, `tessr system fetch` exits 1 with `E-ALLOC-REGRESSION`, the
    fetched refs kept and the clone's high-water mark where it stood (ADR-2.2)."""
    remote, minter = seeded(world)
    reader = refreshed_clone(world, remote, "reader")
    grant(world, minter, "chores", "Second")
    ok(world.tessr(reader, "system", "fetch"), "fetch")
    marks = reader / ".git/tessera/high-water.json"
    held = marks.read_bytes()
    head = world.git(remote, "rev-parse", "refs/tessera/alloc/chores")
    world.git(remote, "update-ref", "refs/tessera/alloc/chores", f"{head}^")
    refused = world.tessr(reader, "system", "fetch", "--json")
    assert (refused.code, refused.error()["code"], refused.error()["location"]) == (
        1, "E-ALLOC-REGRESSION", "refs/tessera/alloc/chores"), refused.out
    assert marks.read_bytes() == held, "a refused fetch moved a high-water mark"
    rewound = world.git(remote, "rev-parse", "refs/tessera/alloc/chores")
    assert world.git(reader, "rev-parse", "refs/tessera/fetched/origin/chores") == rewound, "the fetched ref is kept"


def test_ac216_local_mode_has_nothing_to_fetch(world):
    """The text says so, `--json` answers `{"mode": "local"}`, exit 0, and no ref moves."""
    repo = local_repo_with(world, {"docs/dec/DEC-1.md": "# DEC-1 — One\n"}, adopt=("docs/dec",))
    before = every_ref(world, repo)
    local = world.tessr(repo, "system", "fetch")
    assert (local.code, local.out, local.err) == (0, "local mode: this clone's ledgers are its own, nothing to fetch\n",
                                                  ""), local.out + local.err
    data = world.tessr(repo, "system", "fetch", "--json")
    assert data.code == 0 and {key: value for key, value in data.json().items()
                               if key not in ("coordinate", "engine_version")} == {"mode": "local"}, data.out
    assert every_ref(world, repo) == before


def test_ac216_the_json_answer_names_its_mode_and_each_reset_by_the_remotes_ref(world):
    """UGD-17: the act's `--json` says `"mode": "remote"`; a reset ref the remote holds is answered by its full remote
    ref, `refs/tessera/reset/<registry>/<k>`, `before` null and `after` its commit; ledgers by key, floors by prefix."""
    remote, minter = seeded(world)
    reader = refreshed_clone(world, remote, "reader")
    witness = world.git(minter, "rev-parse", "HEAD")
    world.git(minter, "push", "-q", "origin", f"{witness}:refs/tessera/reset/chores/1")
    payload = world.tessr(reader, "system", "fetch", "--json")
    assert payload.code == 0, payload.out
    answer = payload.json()
    resets = [reset for reset in answer["resets"] if reset["ref"] != STARTED]
    assert (answer["mode"], answer["remote"], resets, answer["floors"]) == (
        "remote", "origin", [{"ref": "refs/tessera/reset/chores/1", "before": None, "after": witness}], []), answer
    assert [item["registry"] for item in answer["ledgers"]] == ["chores", "notes"], answer["ledgers"]


def plant_floor(world, clone, prefix: str, counter: int) -> str:
    """Push a floor commit for `prefix` at `counter` to the remote of `clone`: a prefix no Registry here
    declares, so no grant reads it."""
    files = {"prefix": f"{prefix}\n", "counter": f"{counter}\n", "purged": ""}
    blobs = {name: run_bounded(["git", "hash-object", "-w", "--stdin"], cwd=clone, env=world.env, check=True,
                               input=text.encode(), capture_output=True).stdout.decode().strip()
             for name, text in files.items()}
    tree = run_bounded(["git", "mktree"], cwd=clone, env=world.env, check=True, capture_output=True,
                       input="".join(f"100644 blob {blobs[name]}\t{name}\n" for name in sorted(blobs)).encode()
                       ).stdout.decode().strip()
    floor = world.git(clone, "commit-tree", tree, "-m", f"Floor {prefix} at {counter}\n")
    world.git(clone, "push", "-q", "origin", f"{floor}:refs/tessera/floor/{prefix}")
    return floor


def fetched_views(world, clone) -> str:
    """The three views a ledgers' fetch writes: the ledgers', the reset refs' and the floors'."""
    return world.git(clone, "for-each-ref", "--format=%(refname) %(objectname)", "refs/tessera/fetched/origin/",
                     "refs/tessera/fetched-reset/origin/", "refs/tessera/fetched-floor/origin/")


def test_ac216_the_next_fetch_leaves_status_as_converge_plan_leaves_it(world):
    """After the notice's `next:`, `status --json` is byte-identical to `status --json` after `tessr setup converge --plan` in
    a clone holding the same refs, where the remote holds a reset ref and a floor the reader never fetched and has
    deleted a floor the reader fetched: the printed fetch is the one `tessr mint` runs, reset refs and `--prune`
    included, so the `RESETS` column and the floors' view cannot stay behind it."""
    remote, minter = seeded(world)
    gone = plant_floor(world, minter, "GONE", 4)
    reader = refreshed_clone(world, remote, "reader")
    assert f"refs/tessera/fetched-floor/origin/GONE {gone}" in fetched_views(world, reader), "the premise: B fetched GONE"
    grant(world, minter, "chores", "Second")
    grant(world, minter, "chores", "Third")
    world.git(reader, "fetch", "-q", "origin")
    plan = ok(world.tessr(minter, "ledger", "reset", "notes", "--floor", "5", "--plan", "--json"), "reset notes --plan").json()
    ok(world.tessr(minter, "ledger", "reset", "notes", "--floor", "5", "--confirm", "notes", "--digest", plan["digest"]),
       "reset notes")
    world.git(remote, "update-ref", "-d", "refs/tessera/floor/GONE")
    plant_floor(world, minter, "OLD", 7)
    remote_refs = world.remote_refs(remote)
    assert "refs/tessera/reset/notes/1" in remote_refs and "refs/tessera/floor/OLD" in remote_refs, remote_refs
    assert "refs/tessera/floor/GONE" not in remote_refs, remote_refs
    held = every_ref(world, reader)
    twin = world.root / "twin"
    shutil.copytree(reader, twin, symlinks=True,
                    ignore=lambda directory, names: {"engine.json", "engine.lock", "engine.log"} & set(names))
    assert every_ref(world, twin) == held, "the premise: the twin holds B's refs"
    told = status(world, reader)["notices"]
    assert [notice["address"] for notice in told] == ["CHORE-3"], f"the premise: B is told: {told}"

    run_printed(world, reader, fetch_of(told[0]["next"]))
    ok(world.tessr(twin, "setup", "converge", "--plan"), "converge --plan in the twin")
    after = [ok(world.tessr(clone, "status", "--json"), "status --json").out for clone in (reader, twin)]
    assert after[0] == after[1], f"status --json after the next:\n{after[0]}\nafter converge --plan:\n{after[1]}"
    assert fetched_views(world, reader) == fetched_views(world, twin), \
        f"the views the two refreshes left:\nnext:\n{fetched_views(world, reader)}\nconverge --plan:\n" \
        f"{fetched_views(world, twin)}"


def test_ac216_a_number_written_by_hand_stays_told_after_the_fetch(world):
    """No grant behind CHORE-9: C and the view cannot know that, so the text says "may have been granted", never
    "granted"; the fetch does not cure it, so the notice stays, at the same counter, and the number is a wrong id."""
    remote, minter = seeded(world)
    reader = refreshed_clone(world, remote, "reader")
    land_by_hand(world, minter, {"docs/chores.md": chores_file(world, minter) + "## CHORE-9 — Hand\n\nBody.\n"})
    world.git(reader, "fetch", "-q", "origin")
    assert world.remote_refs(remote)["refs/tessera/alloc/chores"] in view(world, reader), \
        "the premise: nothing to fetch, the view is level with the remote's ledger"
    commit = default_branch(world, reader)
    expected = [view_notice("chores", "docs/chores.md", "CHORE-9", commit, 1)]
    assert status(world, reader)["notices"] == expected

    run_printed(world, reader, fetch_of(expected[0]["next"]))
    payload = status(world, reader)
    assert (counter(payload, "chores"), payload["notices"]) == (1, expected), payload
    lines = ok(world.tessr(reader, "status"), "status").out.splitlines()
    assert expected_line("chores", "CHORE-9", 1) in lines, lines
    assert "it may have been granted" in lines[-2] and " it was granted" not in lines[-2], lines
    assert "wrong id" not in "\n".join(lines[-2:]), lines

    planned = ok(world.tessr(reader, "sync", "--plan"), "sync --plan").out.splitlines()
    claim = "git merge --ff-only origin/main && tessr adopt docs/chores.md --plan"
    assert f"nothing to sync; 1 number stands above the ledgers with no grant: {claim}" in planned, planned
    assert claim_of(expected[0]["next"]) == claim, expected
    run_claimed(world, reader, claim)
    assert status(world, reader)["notices"] == [], "told after the claim, run as printed from main behind C"


@pytest.mark.parametrize("position", POSITIONS)
def test_ac216_the_claim_makes_the_file_present_first_wherever_the_checkout_stands(world, position):
    """`<claim>` (ADR-26.2.21) by where B stands against C, for a number never granted, written by hand and landed:
    `git merge --ff-only origin/main && tessr adopt docs/chores.md --plan` with `main` behind C, `tessr adopt
    docs/chores.md --plan` alone with `main` at C, `git switch main && git merge --ff-only origin/main && tessr adopt
    docs/chores.md --plan` on another branch. The view notice's `next`, in text and JSON, and `sync --plan`'s line name
    the same claim; the fetch, run as printed, leaves the notice; the claim, run as printed and followed by the apply
    its plan names, adopts the number, after which `status` tells nothing."""
    remote, minter = seeded(world)
    reader = refreshed_clone(world, remote, "reader")
    land_by_hand(world, minter, {"docs/chores.md": chores_file(world, minter) + "## CHORE-9 — Hand\n\nBody.\n"})
    before = placed(world, reader, position)
    claim = f"{before}tessr adopt docs/chores.md --plan"
    expected = [view_notice("chores", "docs/chores.md", "CHORE-9", default_branch(world, reader), 1, before)]
    assert status(world, reader)["notices"] == expected
    assert ok(world.tessr(reader, "status"), "status").out.splitlines()[-1] == f"  next: {claim_next('docs/chores.md', before)}"

    run_printed(world, reader, fetch_of(expected[0]["next"]))
    assert status(world, reader)["notices"] == expected, "the fetch cures no number it never granted"
    planned = ok(world.tessr(reader, "sync", "--plan"), "sync --plan").out.splitlines()
    assert f"nothing to sync; 1 number stands above the ledgers with no grant: {claim}" in planned, planned
    assert ok(world.tessr(reader, "sync", "--plan", "--json"), "sync --plan --json").json()["claim"] == claim

    assert claim_of(expected[0]["next"]) == claim
    run_claimed(world, reader, claim)
    payload = status(world, reader)
    assert (payload["notices"], counter(payload, "chores")) == ([], 9), payload


def test_ac216_head_holding_some_of_the_numbers_still_takes_the_merge(world):
    """`<claim>` is `tessr adopt` alone only when `HEAD` holds every file or row stating the numbers (ADR-26.2.21):
    with CHORE-9 pulled and CHORE-10 only fetched, both never granted, the claim fast-forwards first, and run as
    printed it adopts both."""
    remote, minter = seeded(world)
    reader = refreshed_clone(world, remote, "reader")
    land_by_hand(world, minter, {"docs/chores.md": chores_file(world, minter) + "## CHORE-9 — Hand\n\nBody.\n"})
    world.git(reader, "pull", "-q", "origin", "main")
    land_by_hand(world, minter, {"docs/chores.md": chores_file(world, minter) + "## CHORE-10 — Later\n\nBody.\n"})
    world.git(reader, "fetch", "-q", "origin")
    run_printed(world, reader, "tessr system fetch")
    (notice,) = status(world, reader)["notices"]
    assert (notice["address"], claim_of(notice["next"])) == (
        "CHORE-10", "git merge --ff-only origin/main && tessr adopt docs/chores.md --plan"), notice
    run_claimed(world, reader, claim_of(notice["next"]))
    payload = status(world, reader)
    assert (payload["notices"], counter(payload, "chores")) == ([], 10), payload


def test_ac216_being_told_is_byte_identical_however_the_view_was_refreshed(world):
    """AC-7 on the told state: two clones holding one C and one view print the same bytes, in text and
    JSON, though one view came from a tessr verb and the other from git alone. Nothing a refresh leaves in one clone
    only (a time, a stamp file) can reach `status` without failing here, and no clock is needed to show it."""
    remote, minter = seeded(world)
    by_tessr = refreshed_clone(world, remote, "a/by-tessr")
    by_git = world.clone(remote, "elsewhere/deeper/by-git")
    world.git(by_git, "fetch", "-q", "origin", *FETCH_LEDGERS)
    assert view(world, by_tessr) == view(world, by_git), "the premise: one view in both clones"
    grant(world, minter, "chores", "Second")
    for clone in (by_tessr, by_git):
        world.git(clone, "fetch", "-q", "origin")
    told = [ok(world.tessr(clone, "status", "--json"), "status --json").out for clone in (by_tessr, by_git)]
    assert '"notices":[]' not in told[0], f"the premise: the clone is told\n{told[0]}"
    assert told[0] == told[1], f"status --json differs between the clones:\n{told[0]}\n{told[1]}"
    texts = [ok(world.tessr(clone, "status"), "status").out for clone in (by_tessr, by_git)]
    assert texts[0] == texts[1], f"status differs between the clones:\n{texts[0]}\n{texts[1]}"


def test_ac216_a_clone_level_with_the_remote_is_not_told(world):
    """The false positive of the instrument: the clone that granted the number, its view and C level."""
    _, minter = seeded(world)
    payload = status(world, minter)
    assert (counter(payload, "chores"), counter(payload, "notes")) == (1, 1), payload["registries"]
    assert payload["notices"] == [], payload["notices"]


def test_ac216_a_grant_not_landed_is_not_told(world):
    """A view ahead of C is the ordinary state between a mint and its merge, not an old view."""
    remote, minter = seeded(world)
    reader = refreshed_clone(world, remote, "reader")
    grant(world, minter, "chores", "Second", land=False)
    ok(world.tessr(reader, "setup", "converge"), "converge")
    payload = status(world, reader)
    assert counter(payload, "chores") == 2, payload["registries"]
    assert payload["notices"] == [], payload["notices"]


def test_ac216_a_local_mode_repository_is_never_told(world):
    """In local mode the view is the ledger: no refresh exists to name, and a row above the counter is a wrong id."""
    repo = world.repo("repo")
    world.write_config(repo, REGISTRIES, remote="")
    (repo / "docs").mkdir()
    write_lf(repo / "docs/chores.md", "# Chores\n\n")
    world.commit_all(repo, "the configuration")
    ok(world.tessr(repo, "setup", "converge", "--json"), "converge")
    write_lf(repo / "docs/chores.md", "# Chores\n\n## CHORE-9 — Never granted\n\nBody.\n")
    world.commit_all(repo, "a row no ledger granted")
    payload = status(world, repo)
    assert counter(payload, "chores") == 0, payload["registries"]
    assert payload["notices"] == [], payload["notices"]


def test_ac216_a_clone_holding_no_fetched_ledger_is_not_told(world):
    """A plain clone whose fetch fails holds no fetched ledger at all: every counter reads `unknown` (`null`, AC-286 as
    amended on 2026-12-08), not an old number, and a fetch may have nothing to bring."""
    remote, _ = seeded(world)
    reader = world.clone(remote, "reader")
    assert view(world, reader) == "", "the premise: a plain clone holds no ledger view"
    with offline(world, reader):
        lines = ok(world.tessr(reader, "status"), "status").out.splitlines()
        payload = status(world, reader)
    assert registry_row(lines, "chores") == ["chores", "CHORE", "unknown", "docs/chores.md"], lines
    assert (counter(payload, "chores"), counter(payload, "notes")) == (None, None), payload["registries"]
    assert payload["notices"] == [], payload["notices"]


def test_ac216_a_registry_without_a_ledger_in_the_view_is_passed_over_and_the_other_told(world):
    """The clause is per registry: `notes` missing from the view gives none, `chores` behind in the same run is told.
    `notes` reads its initialisation's counter (AC-216 as amended on 2026-12-08), never a view to measure against."""
    _, _, reader = told_reader(world, ("chores", "Second"), ("notes", "Second"))
    world.unseen(reader, "notes")
    payload = status(world, reader)
    notes = next(reg for reg in payload["registries"] if reg["registry"] == "notes")
    assert (notes["ledger"], notes.get("projected")) == (None, True), payload["registries"]
    assert [notice["registry"] for notice in payload["notices"]] == ["chores"], payload["notices"]


def test_ac216_a_ledger_of_another_registry_is_no_ledger_of_this_one(world):
    """The clause reads "no fetched ledger of the registry": a ref under `notes` holding `chores`' head is not one, so
    NOTE-2 is not measured against a counter of another registry. `chores`, level, stays silent."""
    _, _, reader = told_reader(world, ("notes", "Second"))
    head = world.git(reader, "rev-parse", "refs/tessera/fetched/origin/chores")
    world.git(reader, "update-ref", "refs/tessera/fetched/origin/notes", head)
    assert status(world, reader)["notices"] == []


NOTES_STORAGE = 'kind = "directory"\npath = "docs/notes"\n'


@pytest.mark.parametrize("storage, name", [
    pytest.param(NOTES_STORAGE + 'file_name = "{PREFIX}-{n:03}.md"\n', "NOTE-9.md", id="a-name-the-template-refuses"),
    pytest.param(NOTES_STORAGE + 'exclude = ["NOTE-9.md"]\n', "NOTE-9.md", id="an-excluded-file"),
    pytest.param(NOTES_STORAGE, "README.md", id="an-unnumbered-file"),
    pytest.param(NOTES_STORAGE, "sub/NOTE-9x.md", id="a-name-stating-no-number"),
])
def test_ac216_a_name_that_states_no_number_of_the_registry_is_not_told(world, storage, name):
    """The name reads NOTE-9 to a person and nothing to the registry; the clause is W4's reading, not a grep."""
    assert NOTES_STORAGE in REGISTRIES, REGISTRIES
    remote, minter = seeded(world, REGISTRIES.replace(NOTES_STORAGE, storage))
    reader = refreshed_clone(world, remote, "reader")
    land_by_hand(world, minter, {f"docs/notes/{name}": "# A note that names NOTE-9\n"})
    world.git(reader, "fetch", "-q", "origin")
    assert world.git(reader, "ls-tree", "-r", "--name-only", "origin/main", "docs/notes").count(name) == 1, \
        "the premise: C holds the name"
    payload = status(world, reader)
    assert (counter(payload, "notes"), payload["notices"]) == (1, []), payload


def test_ac216_a_row_keyed_by_its_text_is_not_told(world):
    """A file registry's row with no number states none; the numbers in its body state none either."""
    remote, minter = seeded(world)
    reader = refreshed_clone(world, remote, "reader")
    land_by_hand(world, minter, {"docs/chores.md": chores_file(world, minter) + "## Sweep\n\nSee CHORE-9.\n"})
    world.git(reader, "fetch", "-q", "origin")
    assert status(world, reader)["notices"] == []


def test_ac216_only_the_default_branch_tells(world):
    """Not another branch of the remote, and not this clone's own HEAD: C is `refs/remotes/origin/main`."""
    remote, minter = seeded(world)
    reader = refreshed_clone(world, remote, "reader")
    world.git(minter, "checkout", "-q", "-b", "feature")
    write_lf(minter / "docs/notes/NOTE-9.md", "# NOTE-9 — On a branch\n")
    world.commit_all(minter, "on a branch")
    world.git(minter, "push", "-q", "origin", "feature")
    world.git(reader, "fetch", "-q", "origin")
    assert world.git(reader, "rev-parse", "--verify", "refs/remotes/origin/feature"), "the premise: the branch came"
    write_lf(reader / "docs/notes/NOTE-8.md", "# NOTE-8 — Local\n")
    world.commit_all(reader, "ahead of C, on the clone's main")
    assert status(world, reader)["notices"] == []


def test_ac216_a_number_on_the_remote_and_not_on_c_is_not_told_and_status_needs_no_remote(world):
    """RUL-128's accepted limit, with the remote gone: `status` still answers and stays silent, since seeing that number
    would take the network."""
    remote, minter = seeded(world)
    reader = refreshed_clone(world, remote, "reader")
    before = every_ref(world, reader)
    grant(world, minter, "chores", "Second", land=False)
    assert world.remote_refs(remote)["refs/tessera/alloc/chores"] not in view(world, reader), \
        "the premise: the remote's ledger stands ahead of the view"
    remote.rename(remote.with_name("gone.git"))
    with pytest.raises(AssertionError):
        world.git(reader, "ls-remote", "origin")
    payload = status(world, reader)
    assert (counter(payload, "chores"), payload["notices"]) == (1, []), payload
    assert every_ref(world, reader) == before, "no ref moved"


def test_ac216_a_told_clone_is_told_the_same_with_the_remote_gone(world):
    """No part of the notice comes from the remote: the same bytes before and after it goes."""
    remote, _, reader = told_reader(world, ("chores", "Second"))
    reachable = ok(world.tessr(reader, "status", "--json"), "status --json").out
    assert '"kind":"view"' in reachable, reachable
    remote.rename(remote.with_name("gone.git"))
    assert ok(world.tessr(reader, "status", "--json"), "status --json").out == reachable


def test_ac216_a_shallow_clone_gets_the_same_answer(world):
    """Only C's tree is read, no history. A depth-one fetch leaves C itself the boundary of the clone, so a
    reading that walks history (`judge`) has nothing to walk; the full clone holding the same C and view is the oracle."""
    remote, minter = seeded(world)
    full = refreshed_clone(world, remote, "full")
    shallow = world.root / "shallow"
    world.git(world.root, "clone", "-q", "--depth", "1", remote.as_uri(), str(shallow))
    world.git(shallow, "fetch", "-q", "origin", *FETCH_LEDGERS)
    assert view(world, shallow) == view(world, full), "the premise: one view in both clones"
    grant(world, minter, "chores", "Second")
    grant(world, minter, "chores", "Third")
    world.git(full, "fetch", "-q", "origin")
    world.git(shallow, "fetch", "-q", "--depth", "1", "origin")
    assert world.git(shallow, "rev-parse", "--is-shallow-repository") == "true", "the premise: the clone stays shallow"
    assert world.git(shallow, "rev-list", "--count", "refs/remotes/origin/main") == "1", "the premise: C is the boundary"
    assert default_branch(world, shallow) == default_branch(world, full), "the premise: one C in both clones"

    expected = view_notice("chores", "docs/chores.md", "CHORE-3", default_branch(world, full), 1)
    assert status(world, shallow)["notices"] == [expected]
    answers = [ok(world.tessr(clone, "status", "--json"), "status --json").out for clone in (full, shallow)]
    assert answers[0] == answers[1], answers
    texts = [ok(world.tessr(clone, "status"), "status").out for clone in (full, shallow)]
    assert texts[0] == texts[1], texts


def test_ac216_no_other_command_prints_it_and_no_exit_code_changes(world):
    """AC-2 on the told state, the premise shown in the same clone: each command reads the same exit code before the
    fetch that makes the clone told and after it, and prints no notice. Each judges this clone's own tree, which the
    fetch leaves alone: `check --tree default` is not here, it is another judgement (it reads C with the old view)."""
    remote, minter = seeded(world)
    reader = refreshed_clone(world, remote, "reader")
    commands = (("check",), ("check", "--tree", "HEAD"), ("setup", "validate"), ("setup", "validate", "--worktree"),
                ("status", "chores"))
    before = {argv: world.tessr(reader, *argv).code for argv in commands}
    assert set(before.values()) == {0}, before
    grant(world, minter, "chores", "Second")
    world.git(reader, "fetch", "-q", "origin")
    assert status(world, reader)["notices"], "the premise: the clone is told"
    for argv in commands:
        result = world.tessr(reader, *argv)
        assert result.code == before[argv], f"tessr {' '.join(argv)}: exit {result.code}\n{result.out}{result.err}"
        assert "notice" not in result.out + result.err, f"tessr {' '.join(argv)} printed a notice:\n{result.out}"


def test_ac216_the_hook_prints_no_view_notice_but_the_sync_notice(world):
    """The installed hook, in a real commit of a told clone, under `tessr` on PATH: no view notice, which is `tessr
    status`'s; the sync notice (ADR-26.2.7, AC-288), the number counted, and the commit lands."""
    remote, minter = seeded(world)
    reader = refreshed_clone(world, remote, "reader")
    grant(world, minter, "chores", "Second")
    world.git(reader, "fetch", "-q", "origin")
    assert status(world, reader)["notices"], "the premise: the clone is told"
    ok(world.tessr(reader, "setup", "hooks"), "hooks install")
    write_lf(reader / "docs/notes/NOTE-1.md", (reader / "docs/notes/NOTE-1.md").read_text("utf-8") + "\nEdited.\n")
    world.git(reader, "add", "docs/notes/NOTE-1.md")
    command_shim(world.root / "shim", "tessr", TESSR_SHIM)
    proc = run_bounded(["git", "commit", "-q", "-m", "an edit under the hook"], cwd=reader,
                       env={**world.env, "PATH": path_first(world.root / "shim", world.env["PATH"])},
                       capture_output=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout + proc.stderr == (
        "tessr: notice[sync]: 1 number on the default branch is above this clone's ledger view (tessr status lists "
        f"them)\n  next: fetch the ledgers: {NEXT_FETCH}; if this notice stays, see each number and its claim: tessr "
        "status\n"), proc.stdout + proc.stderr


def test_ac216_sync_plan_counts_the_numbers_above_and_names_each_storage_once_in_key_order():
    """`tessr sync --plan` that finds nothing to sync while numbers stand above the ledgers (ADR-26.2.21): `<n> numbers
    stand` for several, each storage path once, in the key order the engine lists them; a plan with something to sync
    prints its lines alone."""
    from tessr.doors.cli import _sync_plan_text

    empty = {key: [] for key in ("grants", "gaps", "relinks", "rewrites", "links", "days", "stale", "moves", "removed",
                                 "deleted_lines", "acts", "refused")}
    empty["digest"] = "0123456789abcdef"
    above = [{"registry": "chores", "path": "docs/chores.md", "count": 2},
             {"registry": "notes", "path": "docs/notes", "count": 1}]
    claim = "git merge --ff-only origin/main && tessr adopt docs/chores.md docs/notes --plan"
    assert _sync_plan_text({**empty, "heads": {}, "above": above, "claim": claim}) == (
        f"nothing to sync; 3 numbers stand above the ledgers with no grant: {claim}\ndigest 0123456789abcdef")
    assert _sync_plan_text({**empty, "heads": {}, "above": [], "claim": None}) == \
        "nothing to sync\ndigest 0123456789abcdef"
    granting = {**empty, "grants": [{"draft": "CHORE-draft-abc123-1", "id": "CHORE-4", "path": "docs/chores.md"}]}
    assert _sync_plan_text({**granting, "heads": {}, "above": above, "claim": claim}) == \
        "would grant CHORE-draft-abc123-1 -> CHORE-4 docs/chores.md\ndigest 0123456789abcdef"
