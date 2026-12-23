"""Who is old under `enforce = "new"` where the Ledger's history is no plain line, and what `check` reads of it
(ADR-21.2): a reset that joins two histories, the order of the Ledger's commits, a commit put between two, one answer in
every clone, and no Ledger commit but the head read when no Entry needs it.

The histories a command cannot draw to order are made of Ledger commits written by git alone, each holding the files
the commit before it holds, with the rows of its `entries` replaced."""

from __future__ import annotations

import json
import shutil

import pytest

from support.oldnotes import LEDGER, Notes, doc
from support.world import removed

GRANT, EDITED, LOOSE = doc("grant", 600), doc("edited", 600), doc("loose", 500)


def blob(notes: Notes, text: str) -> str:
    path = notes.repo / ".git/a-text"
    path.write_bytes(text.encode("utf-8"))
    return notes.git("hash-object", "-w", str(path)).strip()


def ledger_commit(notes: Notes, like: str, parents: list[str], message: str, rows: str | None = None) -> str:
    """A Ledger commit holding the files of the Ledger commit `like`, its `entries` replaced by `rows` when given."""
    index = {**notes.world.env, "GIT_INDEX_FILE": str(notes.repo / ".git/a-ledger-index")}
    before, notes.world.env = notes.world.env, index
    try:
        notes.git("read-tree", like)
        if rows is not None:
            notes.git("update-index", "--cacheinfo", f"100644,{blob(notes, rows)},entries")
        tree = notes.git("write-tree").strip()
    finally:
        notes.world.env = before
    author = notes.git("show", "-s", "--format=%an|%ae", like).strip().split("|")
    return notes.git("-c", f"user.name={author[0]}", "-c", f"user.email={author[1]}", "commit-tree", tree,
                     *(word for parent in parents for word in ("-p", parent)), "-m", message).strip()


def at_ledger(notes: Notes, commit: str) -> None:
    """The Ledger set to `commit`, in a clone that saw no other."""
    notes.without_ledger()
    source = notes.world.root / "repo"
    notes.git("fetch", "-q", str(source), f"{commit}:{LEDGER}")


def head(notes: Notes) -> str:
    return notes.git("rev-parse", LEDGER).strip()


# -- A reset that joins two histories --------------------------------------------------------------------------------

def two_histories(world) -> tuple[Notes, str, str]:
    """NOTE-1 is edited at `a.md`, then moved to `b.md`, before P. One history of the Ledger, `told`, records that move;
    the other, `untold`, does not. After B the file moves to `NOTE-1.md` with another text, and each records that place,
    the one place a reset keeps a number at: both histories agree on it, and its name states the number."""
    notes = Notes(world, {"a": GRANT, "loose": LOOSE}, adopt=("a",))
    grant = head(notes)
    notes.land("a", EDITED)
    notes.move("a", "b")
    notes.sync()
    recorded = head(notes)
    assert notes.recorded(1, "b") and recorded != grant
    notes.commit("P")
    notes.declare()
    notes.git("mv", notes.at("b"), notes.at("NOTE-1"))
    notes.land("NOTE-1", doc("edited", 600, take=1))
    ends = []
    for start in (recorded, grant):
        rows = f"1\tactive\tNOTE-1.md\t{blob(notes, notes.text('NOTE-1'))}\n"
        ends.append(ledger_commit(notes, start, [start], "relink 1", rows))
    for name, end in zip(("told", "untold"), ends):
        notes.git("update-ref", f"refs/{name}", end)
    return notes, ends[0], ends[1]


@pytest.mark.parametrize("first", ["told", "untold"])
def test_after_a_reset_that_keeps_the_number_the_record_of_either_parent_finds_the_entry(world, first):
    # refs: AC-draft-26e73e-3
    notes, told, untold = two_histories(world)
    ours, theirs = (told, untold) if first == "told" else (untold, told)
    at_ledger(notes, ours)
    notes.git("fetch", "-q", str(world.root / "repo"), theirs)
    body = {"registry": "notes", "include": [theirs]}
    plan = notes.service.reset(body, True)
    assert plan["kept"] == ["NOTE-1"], plan
    notes.service.reset({**body, "confirm": "notes", "digest": plan["digest"]}, False)
    parents = notes.git("show", "-s", "--format=%P", LEDGER).split()
    assert sorted(parents) == sorted([told, untold]), parents
    notes.is_old("NOTE-1", EDITED, "edited", landed=False)
    swapped = ledger_commit(notes, head(notes), parents[::-1], notes.git("show", "-s", "--format=%B", LEDGER))
    notes.git("update-ref", "refs/swapped", swapped)
    other = notes.repo
    notes.repo = world.root / "repo"
    notes.git("fetch", "-q", str(other), "refs/swapped:refs/swapped")
    shutil.rmtree(other)
    at_ledger(notes, swapped)
    notes.is_old("NOTE-1", EDITED, "edited", landed=False)


@pytest.mark.parametrize("history, old", [("told", True), ("untold", False)])
def test_before_the_reset_each_history_gives_the_answer_of_its_own_records(world, history, old):
    # refs: AC-draft-26e73e-3
    notes, told, untold = two_histories(world)
    at_ledger(notes, told if history == "told" else untold)
    if old:
        notes.is_old("NOTE-1", EDITED, "edited", landed=False)
    else:
        notes.judged("NOTE-1", None)
        notes.is_new("NOTE-1", landed=False, back=EDITED)


@pytest.mark.parametrize("edited", [False, True], ids=["as-p-holds-it", "edited-at-c"])
def test_after_a_reset_that_releases_the_number_the_document_adopted_again_is_judged_by_its_text(world, edited):
    # refs: AC-draft-26e73e-3
    notes = Notes(world, {"a": GRANT, "loose": LOOSE}, adopt=("a",))
    grant = head(notes)
    notes.land("a", EDITED)
    notes.move("a", "b")
    notes.sync()
    told = head(notes)
    notes.commit("P")
    notes.declare()
    untold = ledger_commit(notes, grant, [grant], "sync")
    notes.git("update-ref", "refs/untold", untold)
    at_ledger(notes, told)
    notes.git("fetch", "-q", str(world.root / "repo"), untold)
    body = {"registry": "notes", "include": [untold]}
    plan = notes.service.reset(body, True)
    assert [item["id"] for item in plan["released"]] == ["NOTE-1"], plan
    notes.service.reset({**body, "confirm": "notes", "digest": plan["digest"]}, False)
    if edited:
        notes.git("mv", notes.at("b"), notes.at("c"))
        notes.land("c", doc("edited", 600, take=1))
    name = "c" if edited else "b"
    assert notes.adopt(name) == 2
    if edited:
        notes.judged(name, None)
        notes.is_new(name, landed=False, back=EDITED)
    else:
        notes.is_old(name, EDITED, "edited", landed=False)


# -- The order of the commits ----------------------------------------------------------------------------------------

SMALL, LARGE = doc("small", 450), doc("large", 550)


@pytest.mark.parametrize("first", ["small", "large"])
@pytest.mark.parametrize("parents", ["in-order", "swapped"])
def test_of_two_records_at_one_distance_from_the_start_the_first_commit_id_answers(world, first, parents):
    # refs: AC-draft-26e73e-3
    """P holds no `a.md`, and two documents of 450 and 550 bytes. Each parent of the join records a move of NOTE-1 with
    the text of one of them; the commit that is to sort first is drawn by its message."""
    notes = Notes(world, {"a": GRANT, "loose": LOOSE}, adopt=("a",))
    grant = head(notes)
    notes.move("a", "c")
    notes.land("c", doc("elsewhere", 600))
    notes.land("small", SMALL)
    notes.land("large", LARGE)
    notes.commit("P")
    notes.declare()
    ends = {name: "" for name in ("small", "large")}
    other = "large" if first == "small" else "small"
    for draw in range(64):
        ends = {name: ledger_commit(notes, grant, [grant], f"relink 1 {draw}",
                                    f"1\tactive\tq.md\t{blob(notes, text)}\n")
                for name, text in (("small", SMALL), ("large", LARGE))}
        if ends[first] < ends[other]:
            break
    assert ends[first] < ends[other], ends
    order = [ends["small"], ends["large"]] if parents == "in-order" else [ends["large"], ends["small"]]
    joined = ledger_commit(notes, grant, order, "reset 1",
                           f"1\tactive\tc.md\t{blob(notes, doc('elsewhere', 600))}\n")
    notes.git("update-ref", "refs/joined", joined)
    at_ledger(notes, joined)
    text = doc("elsewhere", 600, take=1)
    notes.land("c", text)
    notes.judged("c", SMALL if first == "small" else LARGE, "default")


@pytest.mark.parametrize("parents", ["long-first", "short-first"])
def test_a_reset_that_joins_a_long_history_and_a_short_one_comes_after_every_commit_of_both(world, parents):
    # refs: AC-draft-26e73e-3
    """One parent of the join is three commits from the grant, the other one. The last commit of the long side records
    the text of 450 bytes, and the join itself the text of 550: by its longest path the join is the later of the two, by
    its shortest it would be the earlier."""
    notes = Notes(world, {"a": GRANT, "loose": LOOSE}, adopt=("a",))
    grant = head(notes)
    notes.move("a", "c")
    notes.land("c", doc("elsewhere", 600))
    notes.land("small", SMALL)
    notes.land("large", LARGE)
    notes.commit("P")
    notes.declare()

    def recording(text: str) -> str:
        return f"1\tactive\tq.md\t{blob(notes, text)}\n"

    long = grant
    for text in (GRANT, GRANT, SMALL):
        long = ledger_commit(notes, long, [long], "relink 1", recording(text))
    short = ledger_commit(notes, grant, [grant], "sync")
    ends = [long, short] if parents == "long-first" else [short, long]
    joined = ledger_commit(notes, grant, ends, "reset 1", recording(LARGE))
    last = ledger_commit(notes, joined, [joined], "relink 1",
                         f"1\tactive\tc.md\t{blob(notes, doc('elsewhere', 600))}\n")
    notes.git("update-ref", "refs/joined", last)
    at_ledger(notes, last)
    notes.land("c", doc("elsewhere", 600, take=1))
    notes.judged("c", SMALL, "default")


def test_a_commit_that_is_no_ledger_commit_put_between_two_changes_no_answer(world):
    # refs: AC-draft-26e73e-3
    notes = Notes(world, {"a": GRANT, "loose": LOOSE}, adopt=("a",))
    grant = head(notes)
    notes.land("a", EDITED)
    notes.commit("P")
    notes.declare()
    notes.move("a", "c")
    notes.sync()
    record = head(notes)
    stray = notes.git("commit-tree", "HEAD^{tree}", "-p", grant, "-m", "no Ledger commit").strip()
    replayed = ledger_commit(notes, record, [stray], notes.git("show", "-s", "--format=%B", record))
    notes.git("update-ref", "refs/replayed", replayed)
    at_ledger(notes, replayed)
    notes.is_old("c", EDITED, "edited")


# -- One answer in every clone ---------------------------------------------------------------------------------------

def test_every_clone_prints_the_same_bytes_with_an_engine_and_without(world):
    # refs: AC-draft-26e73e-3, AC-592
    """NOTE-1, moved and recorded, is old at 601 bytes, and a new Entry of 401 stands beside it: a verdict with a
    finding of each. The clone cut at the Horizon has its first commit there."""
    notes = Notes(world, {"a": GRANT, "loose": LOOSE}, adopt=("a",))
    notes.land("a", EDITED)
    start = notes.commit("P")
    notes.registries += f'\n[horizon]\nstart = "{start}"\n'
    notes.declare()
    notes.delete("loose")
    notes.move("a", "c")
    notes.sync()
    notes.land("n", doc("n", 401, kept=False))
    notes.adopt("n")
    notes.land("c", doc("edited", 601, take=1))
    notes.judged("c", EDITED, "default")
    notes.judged("n", None, "default")

    def printed(repo) -> str:
        result = world.tessr(repo, "check", "--tree", "default", "--json")
        assert result.code == 1, (result.out, result.err)
        return result.out

    full = printed(notes.repo)
    fields = ("code", "location", "message", "expected", "found", "next")
    in_process = [[error[key] for key in fields] for error in notes.errors("default")]
    assert in_process == [[error[key] for key in fields] for error in json.loads(full)["errors"]], "with no engine"
    world.tessr(notes.repo, "system", "engine", "stop")
    removed(notes.repo / ".git/tessera/index")
    assert printed(notes.repo) == full, "its Derived index deleted"
    below = int(notes.git("rev-list", "--count", f"{start}..HEAD"))
    for name, depth in (("cloned", ()), ("shallow", ("--depth", str(below + 1)))):
        clone = world.root / name
        world.git(world.root, "clone", "-q", *depth, notes.repo.as_uri(), str(clone))
        world.git(clone, "fetch", "-q", "origin", "+refs/tessera/*:refs/tessera/*")
        roots = world.git(clone, "rev-list", "--max-parents=0", "HEAD").split()
        assert (roots == [start]) == bool(depth), (name, roots)
        assert printed(clone) == full, name


# -- What is read ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("needed", [False, True], ids=["none-needs-it", "one-does"])
def test_check_reads_no_ledger_commit_but_the_head_unless_an_entry_needs_one(world, needed):
    # refs: AC-draft-26e73e-3
    """The oldest Ledger commit's object is taken out of the clone. With every Entry within the shape or unchanged since
    P, the verdict is the same; one Entry moved and edited cannot be judged, which shows that the object was gone."""
    notes = Notes(world, {"a": GRANT, "loose": LOOSE}, adopt=("a",))
    notes.land("a", EDITED)
    notes.commit("P")
    notes.declare()
    notes.move("a", "c")
    notes.sync()
    notes.land("n", doc("n", 400, kept=False, owner=True))
    notes.adopt("n")
    if needed:
        notes.land("c", doc("edited", 600, take=1))
    oldest = notes.git("rev-list", "--max-parents=0", LEDGER).strip()
    assert notes.git("rev-list", "--count", LEDGER) != "1"
    removed(notes.repo / ".git/tessera/index")
    path = notes.repo / ".git/objects" / oldest[:2] / oldest[2:]
    path.chmod(0o644)
    path.unlink()
    result = world.tessr(notes.repo, "check", "--tree", "default", "--json")
    assert "E-SHAPE-" not in result.out, result.out
    if needed:
        assert result.code == 2 and "errors" not in result.json(), f"no verdict can be given: {result.out}"
        assert result.error()["code"] == "E-GIT", result.out
        return
    assert "errors" in result.json(), f"the head alone gives the verdict: {result.out}"
    found = [error for error in result.json()["errors"] if "loose.md" not in error["location"]]
    assert found == [], result.out
