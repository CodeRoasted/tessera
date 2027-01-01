"""Drafts and `tessr sync` (ADR-2.2): AC-274 to AC-277. A mint never finalises a draft;
`sync` grants each Provisional id the working tree states, and each `adopt` line of the tree's moves file, its number
once, each Registry whole or not at all, in the order the moves file chooses, records each draft in the Ledger's `map`,
and rewrites every Citation of it and every link to its file; a draft committed on a branch other than the default is
counted in one notice, and refused wherever it would land.

The fixture (`support.drafts`) is two clones of one bare remote declaring a directory Registry `adr`, a File registry
`tasks` of heading rows and a File registry `notes` of table rows keyed by text. A clone part is the six hexadecimal
digits each clone draws once; every expectation is written from the part the clone drew, and the order cases write
their drafts' parts themselves, so no assertion depends on the draw."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from support.fixing import offered
from support.check import shim
from support.drafts import ADR, DRAFTS_REGISTRIES, FILES, MOVES, NOTES, NOTES_REF, TASKS_REF, TITLED, after_fetch
from support.scratch import scratch_ledgers, transplanted
from support.world import FETCH_LEDGERS, FORMS_REGISTRIES, TEMPLATE_LEFT_BEHIND, run_bounded, write_lf

BODY = "\n## 2 Second\n\nBody kept.\n"
"""Appended to each `adr` draft before it is committed: a section `2` its citations name, and bytes sync keeps."""
POSIX_ONLY = pytest.mark.skipif(os.name == "nt", reason="a directory's mode bits are what make it unwritable")


class Drafted:
    """Clone A of the fixture, on branch `drafts`, which it pushed: `DEC-1` and `CHORE-1` granted online, then, with
    the remote unreachable, `DEC-draft-<a6>-1`, `CHORE-draft-<a6>-2` and `DEC-draft-<a6>-3` minted, the remote
    reachable again. No sync has run. Grant order is `adr`'s two drafts, by `k`, then `tasks`'s, registries in key
    order."""

    def __init__(self, world, remote: Path, a: Path, a6: str):
        self.world, self.remote, self.a, self.a6 = world, remote, a, a6
        self.d1, self.t2, self.d3 = f"DEC-draft-{a6}-1", f"CHORE-draft-{a6}-2", f"DEC-draft-{a6}-3"

    def head(self, ref: str, remote: Path | None = None) -> str | None:
        return self.world.remote_refs(remote or self.remote).get(ref)


def drafted(world, registries: str = DRAFTS_REGISTRIES) -> Drafted:
    remote = world.seeded_remote(registries, FILES)
    a = world.clone(remote, "a")
    for registry, title, granted in (("adr", "First", "DEC-1"), ("tasks", "First chore", "CHORE-1")):
        minted = world.tessr(a, "mint", registry, title, "--json")
        assert minted.code == 0 and minted.json()["id"] == granted, minted.out
    world.commit_all(a, "DEC-1 and CHORE-1")
    world.git(a, "push", "-q", "origin", "main")
    offline = remote.with_name("away.git")
    remote.rename(offline)
    ids = []
    for registry, title in (("adr", "Draft A"), ("tasks", "Draft T"), ("adr", "Draft C")):
        minted = world.tessr(a, "mint", registry, title, "--provisional", "--json")
        assert minted.code == 0, minted.out
        ids.append(minted.json()["id"])
    offline.rename(remote)
    a6 = re.fullmatch(r"DEC-draft-([0-9a-f]{6})-1", ids[0]).group(1)
    built = Drafted(world, remote, a, a6)
    assert ids == [built.d1, built.t2, built.d3], ids
    for draft in (built.d1, built.d3):
        with (a / f"docs/adr/{draft}.md").open("a", encoding="utf-8", newline="\n") as file:
            file.write(BODY)
    world.git(a, "checkout", "-q", "-b", "drafts")
    world.commit_all(a, "three drafts")
    world.git(a, "push", "-q", "origin", "drafts")
    return built


def twin(world, fixture: Drafted, name: str) -> Drafted:
    """A byte copy of the fixture's remote and of clone A, the copy of A pointed at the copy of the remote: the same
    state, for a second run of a verb that writes."""
    assert world.tessr(fixture.a, "system", "engine", "stop").code == 0
    remote = world.root / f"{name}.git"
    shutil.copytree(fixture.remote, remote, symlinks=True)
    runtime = fixture.a / ".git/tessera"

    def left_behind(directory: str, names: list[str]) -> set[str]:
        return set(names) & TEMPLATE_LEFT_BEHIND if Path(directory) == runtime else set()

    a = world.root / name
    shutil.copytree(fixture.a, a, symlinks=True, ignore=left_behind)
    world.git(a, "remote", "set-url", "origin", str(remote))
    return Drafted(world, remote, a, fixture.a6)


def branch_heads(world, repo: Path) -> str:
    return world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)", "refs/heads")


def staged(world, repo: Path) -> bytes:
    return run_bounded(["git", "ls-files", "--stage"], cwd=repo, env=world.env, capture_output=True).stdout


def commits(world, remote: Path, before: str | None, ref: str) -> int:
    span = ref if before is None else f"{before}..{ref}"
    return int(world.git(remote, "rev-list", "--count", span))


def pending(world, repo: Path) -> dict[str, int]:
    """The `PENDING` cell of each Registry row `tessr status` prints; 0 for every row when it prints no such column."""
    lines = world.tessr(repo, "status").out.splitlines()
    header = next((line.split() for line in lines if line.split()[:1] == ["KEY"]), None)
    rows = {line.split()[0]: line.split() for line in lines
            if line.startswith("  ") and line.split()[0] in ("adr", "tasks", "notes")}
    if header is None or "PENDING" not in header:
        return {key: 0 for key in rows}
    return {key: int(cells[header.index("PENDING")]) for key, cells in rows.items()}


def located(result) -> list[tuple[str, str]]:
    return [(error["code"], error["location"]) for error in result.json()["errors"]]


MAPPING = {"provisional", "adopt", "id", "number", "path", "rewritten", "links", "days"}


def granted(result) -> list[tuple[str, str]]:
    """Each mapping of a sync's answer, in its order: the Provisional id it granted, or `adopt <operand>` for an
    `adopt` line, and the final id. Each mapping holds exactly AC-275's keys, `provisional` or `adopt` null."""
    mappings = result.json()["mappings"]
    assert all(set(m) == MAPPING and (m["provisional"] is None) != (m["adopt"] is None) for m in mappings), mappings
    return [(m["provisional"] if m["adopt"] is None else f"adopt {m['adopt']}", m["id"]) for m in mappings]


def moves_of(repo: Path) -> str | None:
    path = repo / MOVES
    return path.read_bytes().decode("utf-8") if path.exists() else None


def refused(result, code: str) -> None:
    assert result.code != 0 and result.error()["code"] == code, result.out


def files_of(repo: Path) -> dict[str, bytes]:
    return {path.relative_to(repo).as_posix(): path.read_bytes() for path in sorted(repo.rglob("*"))
            if path.is_file() and ".git" not in path.relative_to(repo).parts}


def runtime_of(repo: Path) -> dict[str, bytes]:
    """The clone's records under `$GIT_DIR/tessera/`: every file but the engine's and the Derived index's."""
    runtime = repo / ".git/tessera"
    return {path.relative_to(runtime).as_posix(): path.read_bytes() for path in sorted(runtime.rglob("*"))
            if path.is_file() and path.relative_to(runtime).parts[0] not in TEMPLATE_LEFT_BEHIND}


def entries(world, repo: Path, ref: str) -> list[list[str]]:
    """The Ledger's rows: number, state and locator."""
    return [line.split("\t")[:3] for line in (world.ledger_file(repo, ref, "entries") or "").splitlines()]


@contextmanager
def offline(remote: Path) -> Iterator[None]:
    away = remote.with_name("away.git")
    remote.rename(away)
    try:
        yield
    finally:
        away.rename(remote)


def test_ac274_a_mint_never_finalises_a_draft_and_a_draft_never_blocks_a_mint(world):
    built = drafted(world)
    world, a = built.world, built.a
    draft = a / f"docs/adr/{built.d1}.md"
    held = draft.read_bytes()

    adr_before = built.head(ADR)
    minted = world.tessr(a, "mint", "adr", "Second", "--json")
    assert minted.code == 0, minted.out
    answer = minted.json()
    assert (answer["id"], answer["path"]) == ("DEC-2", "docs/adr/DEC-2.md"), answer
    assert "synced" not in answer, answer
    assert draft.read_bytes() == held, "a mint touched the draft"
    assert commits(world, built.remote, adr_before, ADR) == 1, "the Ledger of adr gained more than its one mint"
    assert world.ledger_file(built.remote, ADR, "map") is None, "a mint recorded a draft"
    chore = world.tessr(a, "mint", "tasks", "Second chore", "--json")
    assert chore.code == 0 and chore.json()["id"] == "CHORE-2" and "synced" not in chore.json(), chore.out
    assert draft.read_bytes() == held, "a mint of another Registry touched the draft"

    for registry, title, line in (("adr", "Third", "DEC-3\tdocs/adr/DEC-3.md"),
                                  ("tasks", "Third chore", "CHORE-3\tdocs/tasks.md")):
        text = world.tessr(a, "mint", registry, title)
        assert (text.code, text.out.splitlines()) == (0, [line]), text.out
    assert draft.read_bytes() == held

    world.commit_all(a, "the grants, beside the drafts")
    world.git(a, "checkout", "-q", "main")
    assert not draft.exists(), "main does not hold the draft"
    on_main = world.tessr(a, "mint", "adr", "Fourth", "--json")
    assert on_main.code == 0 and on_main.json()["id"] == "DEC-4", on_main.out


# -- AC-275: grant, record, order -----------------------------------------------------------------------------------

def test_ac275_sync_grants_each_draft_once_one_ledger_commit_per_registry_and_records_it_in_the_map(world):
    built = drafted(world)
    world, a, remote = built.world, built.a, built.remote
    adr_before, tasks_before = built.head(ADR), built.head(TASKS_REF)
    d1_bytes = (a / f"docs/adr/{built.d1}.md").read_bytes()
    d3_bytes = (a / f"docs/adr/{built.d3}.md").read_bytes()
    tasks_bytes = (a / "docs/tasks.md").read_bytes()
    assert tasks_bytes.count(built.t2.encode()) == 1
    heads, index = branch_heads(world, a), staged(world, a)
    assert f"docs/adr/{built.d1}.md".encode() in index, "the draft files are tracked"
    assert pending(world, a) == {"adr": 2, "tasks": 1, "notes": 0}

    synced = world.tessr(a, "sync", "--json")
    assert synced.code == 0, synced.out
    assert granted(synced) == [(built.d1, "DEC-2"), (built.d3, "DEC-3"), (built.t2, "CHORE-2")], synced.out
    assert pending(world, a) == {"adr": 0, "tasks": 0, "notes": 0}

    assert commits(world, remote, adr_before, ADR) == 1 and commits(world, remote, tasks_before, TASKS_REF) == 1, \
        "a Registry's grants are one Ledger commit"
    assert world.ledger_file(remote, ADR, "map") == f"draft\t{built.d1}\tDEC-2\ndraft\t{built.d3}\tDEC-3\n"
    assert world.ledger_file(remote, TASKS_REF, "map") == f"draft\t{built.t2}\tCHORE-2\n"

    for draft, before, final, title, path in ((built.d1, d1_bytes, "DEC-2", "Draft A", "docs/adr/DEC-2.md"),
                                              (built.d3, d3_bytes, "DEC-3", "Draft C", "docs/adr/DEC-3.md")):
        assert not (a / f"docs/adr/{draft}.md").exists(), draft
        first, rest = before.split(b"\n", 1)
        assert first == f"# {draft} — {title}".encode(), first
        assert (a / path).read_bytes() == f"# {final} — {title}\n".encode() + rest, path
    assert (a / "docs/tasks.md").read_bytes() == tasks_bytes.replace(built.t2.encode(), b"CHORE-2")
    assert (branch_heads(world, a), staged(world, a)) == (heads, index), "sync committed or staged"
    written = sorted([f"docs/adr/{built.d1}.md", "docs/adr/DEC-2.md", f"docs/adr/{built.d3}.md", "docs/adr/DEC-3.md",
                      "docs/tasks.md"])
    assert synced.json()["next"] == (f"git add {' '.join(written)} && git commit -m \"Record what tessr sync wrote\""
                                     f" -- {' '.join(written)}; "
                                     "land that commit on main (merge or pull request)"), \
        f"the next: commits every path the sync wrote, a renamed draft by both its paths: {synced.json()['next']}"

    carried = world.ledger_file(remote, ADR, "map")
    assert world.tessr(a, "mint", "adr", "Later", "--json").code == 0
    assert commits(world, remote, adr_before, ADR) == 2
    assert world.ledger_file(remote, ADR, "map") == carried, "a later Ledger commit dropped or changed the map"


def test_ac275_a_draft_another_clone_synced_is_granted_once(world):
    built = drafted(world)
    world = built.world
    assert world.tessr(built.a, "sync").code == 0
    adr_after, tasks_after = built.head(ADR), built.head(TASKS_REF)
    b = world.clone(built.remote, "b")
    world.git(b, "checkout", "-q", "drafts")
    world.git(b, "fetch", "-q", "origin", *FETCH_LEDGERS)
    assert (b / f"docs/adr/{built.d1}.md").is_file(), "B's branch holds the draft as committed before A's sync"
    assert pending(world, b) == {"adr": 0, "tasks": 0, "notes": 0}, "every draft B's tree states is mapped"
    synced = world.tessr(b, "sync", "--json")
    assert synced.code == 0, synced.out
    assert (built.head(ADR), built.head(TASKS_REF)) == (adr_after, tasks_after), "B's sync granted a number again"
    assert dict(granted(synced))[built.d1] == "DEC-2", synced.out
    assert not (b / f"docs/adr/{built.d1}.md").exists()
    assert (b / "docs/adr/DEC-2.md").read_text("utf-8").startswith("# DEC-2 — Draft A\n")


def two_clones_drafts(world, built: Drafted, name: str) -> Path:
    """Clone `name`, which minted no draft, holding the drafts of two other clones, merged into its tree."""
    c = world.clone(built.remote, name)
    for draft in ("DEC-draft-00aa00-1", "DEC-draft-0000ff-10", "DEC-draft-0000ff-2"):
        write_lf(c / f"docs/adr/{draft}.md", f"# {draft} — From {draft[10:]}\n")
    world.commit_all(c, "drafts of two clones, merged into one tree")
    return c


def test_ac275_with_no_moves_file_sync_grants_by_clone_part_bytes_then_k_as_an_integer(world):
    built = drafted(world)
    world = built.world
    c = two_clones_drafts(world, built, "c")
    assert pending(world, c) == {"adr": 3, "tasks": 0, "notes": 0}
    text_twin = twin(world, Drafted(world, built.remote, c, built.a6), "c-text").a
    synced = world.tessr(c, "sync", "--json")
    assert synced.code == 0, synced.out
    assert granted(synced) == [("DEC-draft-0000ff-2", "DEC-2"), ("DEC-draft-0000ff-10", "DEC-3"),
                               ("DEC-draft-00aa00-1", "DEC-4")], synced.out
    text = world.tessr(text_twin, "sync")
    assert text.code == 0, text.err
    assert after_fetch(text.out) == [
        "granted DEC-draft-0000ff-2 -> DEC-2 docs/adr/DEC-2.md",
        "granted DEC-draft-0000ff-10 -> DEC-3 docs/adr/DEC-3.md",
        "granted DEC-draft-00aa00-1 -> DEC-4 docs/adr/DEC-4.md",
        "next: git add docs/adr/DEC-2.md docs/adr/DEC-3.md docs/adr/DEC-4.md docs/adr/DEC-draft-0000ff-10.md "
        "docs/adr/DEC-draft-0000ff-2.md docs/adr/DEC-draft-00aa00-1.md && git commit -m \"Record what tessr sync wrote\""
        " -- docs/adr/DEC-2.md docs/adr/DEC-3.md docs/adr/DEC-4.md docs/adr/DEC-draft-0000ff-10.md docs/adr/DEC-draft-0000ff-2.md docs/adr/DEC-draft-00aa00-1.md "
        "&& git push origin main"], text.out


def test_ac275_the_moves_file_chooses_the_order_and_sync_deletes_the_lines_it_consumes(world):
    """The moves file lists `DEC-draft-00aa00-1`, last by clone part, then the unnumbered candidate
    `docs/adr/foundations.md`; a comment and a blank line around them stay, and so does the file they leave."""
    built = drafted(world)
    world = built.world
    c = two_clones_drafts(world, built, "c")
    write_lf(c / "docs/adr/foundations.md", "# Foundations\n")
    write_lf(c / MOVES, "# Order of the first decisions\ndraft\tDEC-draft-00aa00-1\n\nadopt\tdocs/adr/foundations.md\n")
    world.commit_all(c, "an order for the drafts, and a candidate numbered with them")
    assert pending(world, c) == {"adr": 4, "tasks": 0, "notes": 0}, "PENDING counts the adopt line"
    plan = world.tessr(c, "sync", "--plan", "--json")
    assert plan.code == 0, plan.out
    assert plan.json()["grants"] == [
        {"draft": "DEC-draft-00aa00-1", "id": "DEC-2", "path": "docs/adr/DEC-2.md"},
        {"adopt": "docs/adr/foundations.md", "id": "DEC-3", "path": "docs/adr/foundations.md"},
        {"draft": "DEC-draft-0000ff-2", "id": "DEC-4", "path": "docs/adr/DEC-4.md"},
        {"draft": "DEC-draft-0000ff-10", "id": "DEC-5", "path": "docs/adr/DEC-5.md"}], plan.out
    text_twin = twin(world, Drafted(world, built.remote, c, built.a6), "c-text").a

    synced = world.tessr(c, "sync", "--json")
    assert synced.code == 0, synced.out
    assert granted(synced) == [("DEC-draft-00aa00-1", "DEC-2"), ("adopt docs/adr/foundations.md", "DEC-3"),
                               ("DEC-draft-0000ff-2", "DEC-4"), ("DEC-draft-0000ff-10", "DEC-5")], synced.out
    text = world.tessr(text_twin, "sync")
    assert (text.code, after_fetch(text.out)) == (0, [
        "granted DEC-draft-00aa00-1 -> DEC-2 docs/adr/DEC-2.md",
        "granted adopt docs/adr/foundations.md -> DEC-3 docs/adr/foundations.md",
        "granted DEC-draft-0000ff-2 -> DEC-4 docs/adr/DEC-4.md",
        "granted DEC-draft-0000ff-10 -> DEC-5 docs/adr/DEC-5.md",
        "next: git add .tessera/moves docs/adr/DEC-2.md docs/adr/DEC-4.md docs/adr/DEC-5.md "
        "docs/adr/DEC-draft-0000ff-10.md docs/adr/DEC-draft-0000ff-2.md docs/adr/DEC-draft-00aa00-1.md && git commit -m "
        "\"Record what tessr sync wrote\""
        " -- .tessera/moves docs/adr/DEC-2.md docs/adr/DEC-4.md docs/adr/DEC-5.md docs/adr/DEC-draft-0000ff-10.md docs/adr/DEC-draft-0000ff-2.md docs/adr/DEC-draft-00aa00-1.md && git push origin main"]), text.out + text.err
    assert ["3", "active"] in [row[:2] for row in entries(world, built.remote, ADR)], "foundations.md is adopted"
    assert moves_of(c) == "# Order of the first decisions\n\n", "sync deleted another byte than its two lines"


@pytest.mark.parametrize("converged", [True, False], ids=["converged", "before-convergence"])
def test_ac275_on_a_fresh_ledger_the_moves_files_first_line_takes_counter_start(world, tmp_path, converged):
    """The default branch declares `adr` with `counter_start = 5`. Converged, its Ledger exists and grants nothing: a
    branch `drafts` holding two drafts and a moves file commits through the hook with the draft notice. Before
    convergence, the remote holding no ref under `refs/tessera/`, the hook's own fetch finds no Ledger, so the Ledger is
    judged as its initialisation (AC-134 as amended on 2026-12-07) and the same commit passes the same way; `tessr sync`
    is then refused `E-ALLOC-ABSENT` and grants nothing until a person starts the ledgers (ADR-2.2). Either way it gives
    the moves file's first line `DEC-5`."""
    remote = world.seeded_remote(DRAFTS_REGISTRIES.replace("counter_start = 1", "counter_start = 5", 1), FILES,
                                 started=converged)
    f = world.clone(remote, "f")
    if converged:
        assert world.tessr(f, "setup", "converge").code == 0
        assert world.ledger_file(remote, ADR, "counter") == "4\n" and entries(world, remote, ADR) == []
    before = world.remote_refs(remote)
    assert world.tessr(f, "setup", "hooks").code == 0
    world.git(f, "checkout", "-q", "-b", "drafts")
    ids = []
    for title in ("Alpha", "Beta"):
        minted = world.tessr(f, "mint", "adr", title, "--provisional", "--json")
        assert minted.code == 0, minted.out
        ids.append(minted.json()["id"])
    assert world.remote_refs(remote) == before, "a draft mint wrote a ref of the remote"
    write_lf(f / MOVES, f"draft\t{ids[1]}\n")
    world.git(f, "add", "-A")
    judged = world.tessr(f, "check", "--tree", "staged")
    committed = run_bounded(["git", "commit", "-q", "-m", "two drafts"], cwd=f, env={**world.env, **shim(tmp_path)},
                            capture_output=True, encoding="utf-8")
    assert judged.code == 0, judged.out + judged.err
    assert committed.returncode == 0, committed.stdout + committed.stderr
    assert (committed.stdout + committed.stderr).splitlines() == [NOTICE.format(2, "drafts"),
                                                                  "  next: tessr sync --plan"]
    if not converged:
        for argv in (("sync", "--plan"), ("sync",)):
            waits = world.tessr(f, *argv)
            assert waits.code == 1 and f"error[E-ALLOC-ABSENT]: {ADR}: " in waits.err, waits.out + waits.err
        assert world.remote_refs(remote) == before, "a refused sync wrote a ref of the remote"
        world.first_ledgers(world.clone(remote, "owner"), "adr")
        before = world.remote_refs(remote)
        assert world.ledger_file(remote, ADR, "counter") == "4\n" and entries(world, remote, ADR) == []
    plan = world.tessr(f, "sync", "--plan", "--json")
    assert plan.code == 0, plan.out
    assert plan.json()["heads"] == {"adr": before[ADR]}, f"the Ledger head the plan read: {plan.out}"
    said = world.tessr(f, "sync", "--plan")
    assert said.out.splitlines()[-2:] == [f"adr: computed against ledger {before[ADR]}",
                                          f"digest {plan.json()['digest']}"], said.out + said.err
    synced = world.tessr(f, "sync", "--json")
    assert synced.code == 0, synced.out
    assert granted(synced) == [(ids[1], "DEC-5"), (ids[0], "DEC-6")], synced.out
    assert world.ledger_file(remote, ADR, "counter") == "6\n"
    assert not (f / MOVES).exists(), "a moves file left with no byte is deleted"


def test_ac275_a_draft_the_checked_out_branch_does_not_hold_is_no_error(world):
    built = drafted(world)
    world, a = built.world, built.a
    world.git(a, "checkout", "-q", "main")
    before = (built.head(ADR), built.head(TASKS_REF))
    assert pending(world, a) == {"adr": 0, "tasks": 0, "notes": 0}, "main's tree states no draft"
    synced = world.tessr(a, "sync", "--json")
    assert synced.code == 0, synced.out
    assert synced.json()["mappings"] == [], synced.out
    assert (built.head(ADR), built.head(TASKS_REF)) == before


def test_ac275_a_text_keyed_row_is_drafted_by_its_draft_line_every_clone_holding_it_syncs(world):
    """Clone A drafts the `notes` row `Quokka` with the remote unreachable, then `Wombat` by `adopt --provisional`,
    and writes by hand a line whose row no tree holds; clone B syncs A's committed branch."""
    built = drafted(world)
    world, a, remote = built.world, built.a, built.remote
    text_twin = twin(world, built, "text").a
    with offline(remote):
        minted = world.tessr(a, "mint", "notes", "Quokka", "--provisional", "--json")
        text = world.tessr(text_twin, "mint", "notes", "Quokka", "--provisional")
    assert minted.code == 0, minted.out
    quokka = minted.json()["id"]
    assert ({key: minted.json()[key] for key in ("provisional", "path")}, quokka) == (
        {"provisional": True, "path": "docs/notes.md"}, f"NOTE-draft-{built.a6}-4"), minted.out
    assert (text.code, len(text.out.splitlines())) == (0, 1) and text.out.endswith("\tdocs/notes.md\t(provisional)\n"), \
        text.out + text.err
    assert (a / "docs/notes.md").read_text("utf-8") == NOTES + "| Quokka |  |\n"
    assert moves_of(a) == f"draft\t{quokka}\tdocs/notes.md#quokka\n", "a drafted adoption (ADR-34.2.9)"
    assert json.loads((a / ".git/tessera/provisional.json").read_bytes()) == {"next": 5}, \
        "the clone records only its next k, which the text-keyed draft took"
    after = world.tessr(text_twin, "mint", "adr", "Draft D", "--provisional", "--json")
    twin6 = (text_twin / ".git/tessera/clone-id").read_text("ascii")[:6]
    assert twin6 != built.a6, "the byte copy of A drew its own clone id (ADR-3.2)"
    assert after.json()["id"] == f"DEC-draft-{twin6}-5", f"the text-keyed draft took its k: {after.out}"

    with (a / "docs/notes.md").open("a", encoding="utf-8", newline="\n") as file:
        file.write("| Wombat |  |\n")
    refs, ledgers = world.remote_refs(remote), world.git(a, "for-each-ref", "refs/tessera")
    adopted = world.tessr(a, "adopt", "--provisional", "docs/notes.md#wombat", "--json")
    assert adopted.code == 0 and adopted.json()["provisional"] is True, adopted.out
    first, row_line, _ = moves_of(a).split("\n")
    assert first == f"draft\t{quokka}\tdocs/notes.md#quokka" and re.fullmatch(r"draft\tNOTE-draft-[0-9a-f]{6}-[0-9]+\tdocs/notes"
                                                                   r"\.md#wombat", row_line), moves_of(a)
    assert (world.remote_refs(remote), world.git(a, "for-each-ref", "refs/tessera")) == (refs, ledgers), \
        "adopt --provisional wrote a Ledger"
    with (a / MOVES).open("a", encoding="utf-8", newline="\n") as file:
        file.write("adopt\tdocs/notes.md#absent\n")
    assert pending(world, a) == {"adr": 2, "tasks": 1, "notes": 2}, "a line whose row is absent is not pending"
    world.commit_all(a, "two rows drafted, and a line whose row no tree holds")
    world.git(a, "push", "-q", "origin", "drafts")
    notes = (a / "docs/notes.md").read_bytes()

    b = world.clone(remote, "b")
    world.git(b, "checkout", "-q", "drafts")
    assert pending(world, b) == {"adr": 2, "tasks": 1, "notes": 2}
    synced = world.tessr(b, "sync", "--json")
    assert synced.code == 0, synced.out
    assert granted(synced) == [(built.d1, "DEC-2"), (built.d3, "DEC-3"), ("adopt docs/notes.md#quokka", "NOTE-1"),
                               ("adopt docs/notes.md#wombat", "NOTE-2"), (built.t2, "CHORE-2")], synced.out
    assert entries(world, remote, NOTES_REF) == [["1", "active", "#quokka"], ["2", "active", "#wombat"]], \
        "the rows are adopted in the order of their lines"
    assert (b / "docs/notes.md").read_bytes() == notes, "sync wrote a byte of a text-keyed row's file"
    assert moves_of(b) == "adopt\tdocs/notes.md#absent\n", "the line whose row is absent is kept, alone"
    assert pending(world, b) == {"adr": 0, "tasks": 0, "notes": 0}


def test_ac275_an_adopt_line_whose_candidate_a_row_already_binds_is_consumed(world):
    """`docs/adr/foundations.md` is adopted by hand after its `adopt` line was written: sync deletes the line, grants
    nothing for it and lists no mapping for it."""
    built = drafted(world)
    world, a = built.world, built.a
    write_lf(a / "docs/adr/foundations.md", "# Foundations\n")
    write_lf(a / MOVES, "adopt\tdocs/adr/foundations.md\n")
    world.commit_all(a, "a candidate drafted for adoption")
    assert world.tessr(a, "adopt", "docs/adr/foundations.md").code == 0
    synced = world.tessr(a, "sync", "--json")
    assert synced.code == 0, synced.out
    assert granted(synced) == [(built.d1, "DEC-3"), (built.d3, "DEC-4"), (built.t2, "CHORE-2")], synced.out
    assert not (a / MOVES).exists(), "the consumed line was kept"


def test_ac275_an_adopt_line_naming_a_stated_number_adopts_it_under_that_number(world):
    """`docs/adr/DEC-9.md` states 9 under the default template: adopted under it in its line's place, the drafts
    around it keep consecutive numbers."""
    built = drafted(world)
    world, a = built.world, built.a
    write_lf(a / "docs/adr/DEC-9.md", "# DEC-9 — Ninth\n")
    write_lf(a / MOVES, f"draft\t{built.d1}\nadopt\tdocs/adr/DEC-9.md\ndraft\t{built.d3}\n")
    synced = world.tessr(a, "sync", "--json")
    assert synced.code == 0, synced.out
    assert granted(synced) == [(built.d1, "DEC-2"), ("adopt docs/adr/DEC-9.md", "DEC-9"), (built.d3, "DEC-3"),
                               (built.t2, "CHORE-2")], synced.out


def test_ac275_a_stated_number_the_ledger_already_holds_refuses_before_any_grant(world):
    """Under a template holding the title (`support.drafts.TITLED`), `DEC-1` is `docs/adr/001-first.md`, and another
    file, `docs/adr/001-again.md`, states the same number: `E-ADOPT-NUMBER-TAKEN`, every Ledger head unchanged."""
    built = drafted(world, TITLED)
    world, a = built.world, built.a
    write_lf(a / "docs/adr/001-again.md", "# DEC-1 — Again\n")
    write_lf(a / MOVES, "adopt\tdocs/adr/001-again.md\n")
    heads = world.remote_refs(built.remote)
    result = world.tessr(a, "sync", "--json")
    refused(result, "E-ADOPT-NUMBER-TAKEN")
    assert world.remote_refs(built.remote) == heads, "a stated number already held granted something"


@pytest.mark.parametrize("stated, gap, line", [
    (9, {"registry": "adr", "prefix": "DEC", "from": 3, "to": 8},
     "would leave DEC-3 to DEC-8 ungranted (a stated number skips them)"),
    (4, {"registry": "adr", "prefix": "DEC", "from": 3, "to": 3},
     "would leave DEC-3 ungranted (a stated number skips it)"),
], ids=["run", "one"])
def test_ac275_the_plan_names_the_numbers_a_stated_number_makes_the_counter_skip(world, stated, gap, line):
    """A converged fixture, the counter of `adr` at 0, its moves file `draft` (the first draft), `adopt
    docs/adr/DEC-<stated>.md` (the default template's rendering, so the name states the number), `draft` (the
    second): the plan grants `DEC-1`, `DEC-<stated>`, `DEC-2`, then names the numbers between that no grant takes;
    the sync leaves the counter at the stated number and grants none of them."""
    remote = world.seeded_remote(DRAFTS_REGISTRIES, FILES)
    c = world.clone(remote, "c")
    assert world.tessr(c, "setup", "converge").code == 0
    assert world.ledger_file(remote, ADR, "counter") == "0\n"
    first, second = (world.tessr(c, "mint", "adr", title, "--provisional", "--json").json()
                     for title in ("Alpha", "Beta"))
    stated_path = f"docs/adr/DEC-{stated}.md"
    write_lf(c / stated_path, f"# DEC-{stated} — Stated\n")
    write_lf(c / MOVES, f"draft\t{first['id']}\nadopt\t{stated_path}\ndraft\t{second['id']}\n")
    head = world.remote_refs(remote)[ADR]
    plan = world.tessr(c, "sync", "--plan", "--json")
    text = world.tessr(c, "sync", "--plan")
    assert (plan.code, text.code) == (0, 0), plan.out + text.err
    answer = plan.json()
    assert answer["grants"] == [{"draft": first["id"], "id": "DEC-1", "path": "docs/adr/DEC-1.md"},
                                {"adopt": stated_path, "id": f"DEC-{stated}", "path": stated_path},
                                {"draft": second["id"], "id": "DEC-2", "path": "docs/adr/DEC-2.md"}], plan.out
    assert answer["gaps"] == [gap], plan.out
    assert after_fetch(text.out) == [
        f"would grant {first['id']} -> DEC-1 docs/adr/DEC-1.md",
        f"would grant adopt {stated_path} -> DEC-{stated} {stated_path}",
        f"would grant {second['id']} -> DEC-2 docs/adr/DEC-2.md",
        line, f"adr: computed against ledger {head}", f"digest {answer['digest']}"], text.out

    synced = world.tessr(c, "sync", "--json")
    assert synced.code == 0, synced.out
    assert granted(synced) == [(first["id"], "DEC-1"), (f"adopt {stated_path}", f"DEC-{stated}"),
                               (second["id"], "DEC-2")], synced.out
    assert world.ledger_file(remote, ADR, "counter") == f"{stated}\n"
    assert sorted(int(row[0]) for row in entries(world, remote, ADR)) == [1, 2, stated], "a skipped number was granted"


# -- AC-275: the plan -----------------------------------------------------------------------------------------------

PLAN_KEYS = {"grants", "gaps", "relinks", "landing", "acts", "refused", "moves", "removed", "deleted_lines", "rewrites", "links",
             "days", "stale", "heads", "above", "claim", "digest", "fetch", "configuration"}
"""The plan's keys: each grant, rewrite and record it would make, the drafted acts it would record and the findings
that keep them back (ADR-34.2.9), the heads it read, the numbers the default branch states above the ledgers it
fetched and the command that claims them (ADR-26.2.21), its digest, which `--digest` alone applies (AC-454), the fetch
it ran first and the configuration it then read."""


ENVELOPE = {"coordinate", "engine_version"}
"""What every response carries (UGD-21), the plan's included."""


def test_ac275_sync_plan_writes_nothing_and_the_next_sync_grants_what_it_listed(world):
    built = drafted(world)
    world, a, remote = built.world, built.a, built.remote
    before = (world.remote_refs(remote), files_of(a), staged(world, a), branch_heads(world, a))
    plan = world.tessr(a, "sync", "--plan", "--json")
    text = world.tessr(a, "sync", "--plan")
    assert (plan.code, text.code) == (0, 0), plan.out + text.err
    answer = plan.json()
    assert (world.remote_refs(remote), files_of(a), staged(world, a), branch_heads(world, a)) == before, \
        "sync --plan wrote a ref, the working tree or the index"
    assert set(answer) == PLAN_KEYS | ENVELOPE, f"the plan's keys, and the envelope every response carries: {plan.out}"
    assert answer["grants"] == [{"draft": built.d1, "id": "DEC-2", "path": "docs/adr/DEC-2.md"},
                                {"draft": built.d3, "id": "DEC-3", "path": "docs/adr/DEC-3.md"},
                                {"draft": built.t2, "id": "CHORE-2", "path": "docs/tasks.md"}], plan.out
    assert (answer["gaps"], answer["relinks"], answer["rewrites"], answer["links"], answer["stale"]) == (
        [], [], [], [], []), plan.out
    assert answer["heads"] == {"adr": built.head(ADR), "tasks": built.head(TASKS_REF)}, \
        "one key per Registry the plan grants in, its Ledger head"
    assert after_fetch(text.out) == [
        f"would grant {built.d1} -> DEC-2 docs/adr/DEC-2.md",
        f"would grant {built.d3} -> DEC-3 docs/adr/DEC-3.md",
        f"would grant {built.t2} -> CHORE-2 docs/tasks.md",
        f"adr: computed against ledger {built.head(ADR)}",
        f"tasks: computed against ledger {built.head(TASKS_REF)}", f"digest {answer['digest']}"], text.out

    write_lf(a / "docs/cites.md", f"See {built.d1}.\n")
    citing = world.tessr(a, "sync", "--plan", "--json").json()
    assert citing["rewrites"] == [{"path": "docs/cites.md", "line": 1, "column": 5, "from": built.d1, "to": "DEC-2"}]
    (a / "docs/cites.md").unlink()

    synced = world.tessr(a, "sync", "--json")
    assert synced.code == 0, synced.out
    assert [final for _, final in granted(synced)] == [grant["id"] for grant in answer["grants"]]
    assert [m["path"] for m in synced.json()["mappings"]] == [grant["path"] for grant in answer["grants"]]


def test_ac275_with_nothing_to_sync_the_plan_says_so(world):
    built = drafted(world)
    world, a = built.world, built.a
    world.git(a, "checkout", "-q", "main")
    text = world.tessr(a, "sync", "--plan")
    assert text.code == 0, text.err
    assert after_fetch(text.out)[:-1] == ["nothing to sync"] and after_fetch(text.out)[-1].startswith("digest "), \
        text.out


def test_ac275_sync_grants_the_numbers_the_ledger_holds_when_it_runs_and_asks_for_no_digest(world):
    """After another clone's mint moved the Ledger, `sync --plan` lists the ids the grants get now, and `sync`, with
    no `--digest`, grants exactly those, printing each, with no digest asked for (AC-288): the plan's digest binds only
    a sync that names it (AC-454)."""
    built = drafted(world)
    world, a, remote = built.world, built.a, built.remote
    b = world.clone(remote, "b")
    assert world.tessr(b, "mint", "adr", "Taken meanwhile", "--json").json()["id"] == "DEC-2"
    replanned = world.tessr(a, "sync", "--plan", "--json").json()
    assert [grant["id"] for grant in replanned["grants"]] == ["DEC-3", "DEC-4", "CHORE-2"], replanned
    applied = world.tessr(a, "sync", "--json")
    assert applied.code == 0, applied.out
    assert [final for _, final in granted(applied)] == ["DEC-3", "DEC-4", "CHORE-2"], applied.out


def cited(built: Drafted) -> dict[str, str]:
    """`DEC-draft-<a6>-1` cited bare and with a segment in a tracked file, then in markdown code and linked there, in
    an untracked text file, in the record the configuration names, and in its own file below its first line; a link
    to its file from `DEC-1`'s file, with a fragment. `DEC-draft-<a6>-3`'s file cites nothing."""
    d1 = built.d1
    with (built.a / f"docs/adr/{d1}.md").open("a", encoding="utf-8", newline="\n") as file:
        file.write(f"\nSelf {d1}.2 here.\n")
    files = {
        "docs/plan.md": (f"# Plan\n\nSee {d1} here.\nAnd {d1}.2 there.\nCode `{d1}` stays.\n"
                         f"A [link](adr/{d1}.md) follows.\nAn [other](adr/DEC-1.md) stays.\n"),
        "docs/adr/DEC-1.md": f"# DEC-1 — First\n\nSee [y]({d1}.md#context).\n",
        "CHANGELOG.md": f"# Changelog\n\n- {d1} drafted.\n",
    }
    for rel, text in files.items():
        write_lf(built.a / rel, text)
    built.world.commit_all(built.a, "citations of a draft, and links to its file")
    write_lf(built.a / "notes.txt", f"Draft {d1} here, and {d1}.2.\n")
    return {**files, "notes.txt": f"Draft {d1} here, and {d1}.2.\n"}


def test_ac276_sync_rewrites_every_citation_of_the_drafts_it_grants_and_links_follow_the_file(world):
    built = drafted(world)
    world, a, d1 = built.world, built.a, built.d1
    before = cited(built)
    text_twin = twin(world, built, "text")
    plan = world.tessr(a, "sync", "--plan", "--json").json()
    links = [{"path": "docs/adr/DEC-1.md", "line": 3, "column": 5, "from": f"{d1}.md#context",
              "to": "DEC-2.md#context"},
             {"path": "docs/plan.md", "line": 6, "column": 3, "from": f"adr/{d1}.md", "to": "adr/DEC-2.md"}]
    assert plan["links"] == links, plan
    assert [item for item in plan["rewrites"] if item["path"] in ("docs/plan.md", "notes.txt")] == [
        {"path": "docs/plan.md", "line": 3, "column": 5, "from": d1, "to": "DEC-2"},
        {"path": "docs/plan.md", "line": 4, "column": 5, "from": f"{d1}.2", "to": "DEC-2.2"},
        {"path": "notes.txt", "line": 1, "column": 7, "from": d1, "to": "DEC-2"},
        {"path": "notes.txt", "line": 1, "column": 18 + len(d1), "from": f"{d1}.2", "to": "DEC-2.2"}], plan

    synced = world.tessr(a, "sync", "--json")
    assert synced.code == 0, synced.out
    mappings = synced.json()["mappings"]
    rewritten = [(m["provisional"], m["rewritten"]) for m in mappings]
    assert rewritten == [(d1, ["docs/adr/DEC-2.md", "docs/plan.md", "notes.txt"]), (built.d3, []),
                         (built.t2, [])], synced.out
    assert [(m["provisional"], m["links"]) for m in mappings] == [(d1, links), (built.d3, []), (built.t2, [])], \
        synced.out
    assert (a / "docs/adr/DEC-2.md").read_text("utf-8").endswith("\nSelf DEC-2.2 here.\n")
    assert (a / "docs/plan.md").read_text("utf-8") == (
        f"# Plan\n\nSee DEC-2 here.\nAnd DEC-2.2 there.\nCode `{d1}` stays.\n"
        "A [link](adr/DEC-2.md) follows.\nAn [other](adr/DEC-1.md) stays.\n")
    assert (a / "docs/adr/DEC-1.md").read_text("utf-8") == "# DEC-1 — First\n\nSee [y](DEC-2.md#context).\n"
    assert (a / "notes.txt").read_text("utf-8") == "Draft DEC-2 here, and DEC-2.2.\n"
    assert (a / "CHANGELOG.md").read_text("utf-8") == before["CHANGELOG.md"], "sync rewrote a record"
    world.git(a, "add", "-A")
    check = world.tessr(a, "check", "--tree", "staged", "--json")
    refused_here = [found for found in located(check)
                    if (found[0].startswith("E-CITE-") and found[1].split(":")[0] in ("docs/plan.md", "notes.txt"))
                    or found[0] == "E-LINK-TARGET"]
    assert refused_here == [], f"sync stages nothing; once added, no Citation or link it rewrote is refused: {check.out}"

    text = world.tessr(text_twin.a, "sync")
    assert text.code == 0, text.err
    assert after_fetch(text.out) == [
        f"granted {d1} -> DEC-2 docs/adr/DEC-2.md", "  rewritten in docs/adr/DEC-2.md",
        "  rewritten in docs/plan.md", "  rewritten in notes.txt", "  link rewritten in docs/adr/DEC-1.md",
        "  link rewritten in docs/plan.md",
        f"granted {built.d3} -> DEC-3 docs/adr/DEC-3.md",
        f"granted {built.t2} -> CHORE-2 docs/tasks.md",
        f"next: git add docs/adr/DEC-1.md docs/adr/DEC-2.md docs/adr/DEC-3.md docs/adr/{d1}.md docs/adr/{built.d3}.md "
        "docs/plan.md docs/tasks.md notes.txt && git commit -m \"Record what tessr sync wrote\""
        f" -- docs/adr/DEC-1.md docs/adr/DEC-2.md docs/adr/DEC-3.md docs/adr/{d1}.md docs/adr/{built.d3}.md docs/plan.md docs/tasks.md notes.txt; land that commit on main "
        "(merge or pull request)"], text.out


def errors_in(result) -> list[tuple[str, str, str]]:
    """Each error a human-readable check printed: its code, its location, and the `next:` line after it."""
    lines = result.err.splitlines()
    return [(line.split("[")[1].split("]")[0], line.split(": ")[2], lines[at + 1] if at + 1 < len(lines) else "")
            for at, line in enumerate(lines) if line.startswith("tessr: error[")]


def test_ac277_a_citation_of_a_mapped_provisional_id_is_stale_in_every_tree(world):
    """Clone B, on `drafts` as A committed it before A's sync, after fetching the ledgers A's sync wrote: its tree
    still holds the three drafts A's sync mapped, and a draft file of another clone that no `map` holds."""
    built = drafted(world)
    world, d1, d3, t2 = built.world, built.d1, built.d3, built.t2
    assert world.tessr(built.a, "sync").code == 0
    unmapped, foreign = f"DEC-draft-{built.a6}-9", "DEC-draft-0000ff-1"
    b = world.clone(built.remote, "b")
    world.git(b, "checkout", "-q", "drafts")
    world.git(b, "fetch", "-q", "origin", *FETCH_LEDGERS)
    write_lf(b / "docs/cite.md", f"Cite {d1} and {d1}.2.\nUnmapped {unmapped} here.\n")
    write_lf(b / f"docs/adr/{foreign}.md", f"# {foreign} — Foreign\n")
    world.commit_all(b, "citations of a synced draft and of an unmapped one; another clone's draft")
    tasks = (b / "docs/tasks.md").read_text("utf-8").split("\n")
    row = next(number for number, line in enumerate(tasks, start=1) if t2 in line)
    segment = f"docs/cite.md:1:{11 + len(d1)}"
    stale = {f"docs/adr/{d1}.md:1:3": "DEC-2", f"docs/adr/{d3}.md:1:3": "DEC-3",
             f"docs/tasks.md:{row}:{tasks[row - 1].index(t2) + 1}": "CHORE-2",
             "docs/cite.md:1:6": "DEC-2", segment: "DEC-2.2"}
    own = {location for location in stale if not location.startswith("docs/cite.md")}

    def order(location: str) -> tuple:
        path, line, column = location.rsplit(":", 2)
        return path.encode(), int(line), int(column)

    for tree in ("worktree", "staged", "HEAD"):
        result = world.tessr(b, "check", "--tree", tree)
        found = errors_in(result)
        assert "E-ENTRY-UNREGISTERED" not in result.err, f"--tree {tree}: a draft file is unregistered: {result.err}"
        expected = {**{location: "E-CITE-STALE" for location in stale},
                    "docs/cite.md:2:10": "E-CITE-PROVISIONAL"}
        if tree == "HEAD":
            expected[f"docs/adr/{foreign}.md:1:3"] = "E-CITE-PROVISIONAL"
        if tree == "staged":
            assert notice_of(result) == [NOTICE.format(1, "draft"), "  next: tessr sync --plan"], \
                f"on drafts, a branch other than the default, the unmapped draft is counted, no error: {result.out}"
        assert [(code, at) for code, at, _ in found] == [(expected[at], at) for at in sorted(expected, key=order)], \
            f"--tree {tree}: {result.err}"
        lines = {at: line for line in result.err.splitlines() if line.startswith("tessr: error[")
                 for at in [line.split(": ")[2]]}
        for at, final in stale.items():
            assert f"expected {final}, found " in lines[at], f"--tree {tree}: {lines[at]}"
        for _, at, after in found:
            if at in own:
                assert after == "  next: tessr sync", f"--tree {tree}, {at}: {after!r}"

    plan = world.tessr(b, "fix", "--plan", "--json").json()
    rewrites = {error["location"]: error["rewrites"] for error in offered(world, b)}
    assert rewrites["docs/cite.md:1:6"] == [{"path": "docs/cite.md", "line": 1, "column": 6, "old": d1, "new": "DEC-2"}]
    assert rewrites[segment] == [{"path": "docs/cite.md", "line": 1, "column": 11 + len(d1), "old": f"{d1}.2",
                                  "new": "DEC-2.2"}], rewrites
    assert rewrites["docs/cite.md:2:10"] == [] and all(rewrites[at] == [] for at in own), rewrites
    assert plan["fix_plan"]["diff"] == (
        f"--- a/docs/cite.md\n+++ b/docs/cite.md\n@@ -1,2 +1,2 @@\n-Cite {d1} and {d1}.2.\n"
        f"+Cite DEC-2 and DEC-2.2.\n Unmapped {unmapped} here.\n"), plan["fix_plan"]["diff"]


def test_ac277_a_text_keyed_row_an_adopt_line_names_is_a_draft_in_every_clone(world):
    """Clone A drafts the `notes` row `Quokka`, which carries no id; clone B checks out the branch A committed it on.
    Without the `adopt` line, the same row is an ordinary unregistered row."""
    built = drafted(world)
    world, a, remote = built.world, built.a, built.remote
    with offline(remote):
        minted = world.tessr(a, "mint", "notes", "Quokka", "--provisional", "--json")
        assert minted.code == 0, minted.out
    resolved = world.tessr(a, "resolve", minted.json()["id"], "--json")
    assert resolved.code == 0 and (resolved.json()["state"], resolved.json()["path"]) == ("draft", "docs/notes.md"), \
        f"the id mint printed, which the row does not write, answers the row: {resolved.out}"

    def notes_findings(repo: Path, tree: str) -> list[str]:
        """Each finding located in `docs/notes.md`: its error line, then its `next:` line."""
        result = world.tessr(repo, "check", "--tree", tree)
        lines = result.err.splitlines()
        return [text for at, line in enumerate(lines) if line.startswith("tessr: error[")
                and line.split(": ")[2].startswith("docs/notes.md") for text in (line, lines[at + 1])]

    assert notes_findings(a, "worktree") == [], "the working tree holds the draft"
    world.commit_all(a, "the drafted row")
    world.git(a, "push", "-q", "origin", "drafts")
    b = world.clone(remote, "b")
    world.git(b, "checkout", "-q", "drafts")
    world.git(b, "fetch", "-q", "origin", *FETCH_LEDGERS)
    assert notes_findings(b, "worktree") == [], "every clone holding the line holds the draft"
    in_a, in_b = notes_findings(a, "HEAD"), notes_findings(b, "HEAD")
    assert in_a == in_b, f"A: {in_a}\nB: {in_b}"
    assert len(in_a) == 2 and in_a[0].startswith("tessr: error[E-ENTRY-UNREGISTERED]: docs/notes.md:5:"), in_a
    assert in_a[1] == "  next: tessr sync", in_a

    (a / MOVES).unlink()
    world.git(a, "add", "-A")
    plain = notes_findings(a, "staged")
    assert len(plain) == 2 and plain[0].startswith("tessr: error[E-ENTRY-UNREGISTERED]: docs/notes.md:5:"), plain
    assert plain[1] == ("  next: if it is a record of notes: tessr adopt docs/notes.md#quokka --plan; if it is not: move "
                        'it to a table without the column "Term"'), plain


NOTICE = "tessr: notice[draft]: branch drafts holds {} {}; a draft lands only through tessr sync"


def notice_of(result) -> list[str]:
    """The draft notice a check printed, its line and the line after it, on either stream; empty when it printed none."""
    lines = (result.out + result.err).splitlines()
    return [text for at, line in enumerate(lines) if line.startswith("tessr: notice[draft]")
            for text in (line, lines[at + 1] if at + 1 < len(lines) else "")]


def test_ac277_on_a_branch_a_draft_is_one_notice_and_refused_wherever_it_would_land(world, tmp_path):
    """A fresh clone, its commit hook installed, on `drafts`, a branch other than the default: an `adr` draft, a
    Citation of it in `docs/plan.md`, and the `notes` row `Quokka` with its `adopt` line."""
    remote = world.seeded_remote(DRAFTS_REGISTRIES, FILES)
    c = world.clone(remote, "c")
    assert world.tessr(c, "setup", "converge").code == 0
    assert world.tessr(c, "setup", "hooks").code == 0
    env = {**world.env, **shim(tmp_path)}
    world.git(c, "checkout", "-q", "-b", "drafts")
    minted = world.tessr(c, "mint", "adr", "Cache", "--provisional", "--json")
    assert minted.code == 0, minted.out
    draft, path = minted.json()["id"], minted.json()["path"]

    world.git(c, "add", path)
    one = world.tessr(c, "check", "--tree", "staged")
    assert one.code == 0, one.out + one.err
    assert notice_of(one) == [NOTICE.format(1, "draft"), "  next: tessr sync --plan"], one.out + one.err

    write_lf(c / "docs/plan.md", f"# Plan\n\nSee {draft}.\n")
    assert world.tessr(c, "mint", "notes", "Quokka", "--provisional").code == 0
    world.git(c, "add", "-A")
    two = world.tessr(c, "check", "--tree", "staged")
    assert two.code == 0, two.out + two.err
    assert notice_of(two) == [NOTICE.format(2, "drafts"), "  next: tessr sync --plan"], two.out + two.err
    answer = world.tessr(c, "check", "--tree", "staged", "--json").json()
    assert answer["errors"] == [], "nothing else is refused"
    assert answer["drafts"] == {"branch": "drafts", "count": 2, "acts": 0}, answer
    worktree = world.tessr(c, "check", "--tree", "worktree")
    assert notice_of(worktree) == [], "the working tree prints no draft notice: the drafts resolve there"
    assert "drafts" not in world.tessr(c, "check", "--tree", "worktree", "--json").json()

    def commit(*argv: str) -> subprocess.CompletedProcess:
        return run_bounded(["git", "commit", "-q", "-m", "drafts", *argv], cwd=c, env=env, capture_output=True,
                           encoding="utf-8")

    before = world.git(c, "rev-parse", "HEAD")
    committed = commit()
    assert committed.returncode == 0, committed.stdout + committed.stderr
    assert world.git(c, "rev-parse", "HEAD") != before, "the commit was created"
    printed = (committed.stdout + committed.stderr).splitlines()
    assert [NOTICE.format(2, "drafts"), "  next: tessr sync --plan"] == printed[-2:] and len(printed) == 2, printed

    landed = [("E-CITE-PROVISIONAL", f"{path}:1:3"), ("E-CITE-PROVISIONAL", "docs/plan.md:3:5"),
              ("E-ENTRY-UNREGISTERED", "docs/notes.md:5:")]

    def three(result) -> None:
        assert result.code == 1, result.out
        found = sorted((code, at if code != "E-ENTRY-UNREGISTERED" else at[:len("docs/notes.md:5:")])
                       for code, at in located(result))
        assert found == sorted(landed), result.out

    three(world.tessr(c, "check", "--tree", "HEAD", "--json"))

    write_lf(c / "docs/unknown.md", "Cites DEC-99.\n")
    world.git(c, "add", "docs/unknown.md")
    unknown = world.tessr(c, "check", "--tree", "staged")
    assert unknown.code == 1, unknown.err
    assert [(code, at) for code, at, _ in errors_in(unknown)] == [("E-CITE-UNKNOWN", "docs/unknown.md:1:7")], unknown.err
    assert notice_of(unknown) == [NOTICE.format(2, "drafts"), "  next: tessr sync --plan"], unknown.out + unknown.err
    world.git(c, "rm", "-q", "--cached", "docs/unknown.md")
    (c / "docs/unknown.md").unlink()

    for where in ("detached", "main"):
        if where == "detached":
            world.git(c, "checkout", "-q", "--detach", "main")
        else:
            world.git(c, "reset", "-q", "--hard")
            world.git(c, "checkout", "-q", "main")
        world.git(c, "checkout", "-q", "drafts", "--", ".")
        head = world.git(c, "rev-parse", "HEAD")
        text = world.tessr(c, "check", "--tree", "staged")
        assert notice_of(text) == [], f"{where}: {text.out + text.err}"
        landing = world.tessr(c, "check", "--tree", "staged", "--json")
        three(landing)
        assert "drafts" not in landing.json(), f"{where}: no notice, no drafts key"
        refused_commit = commit()
        assert refused_commit.returncode != 0, f"{where}: {refused_commit.stderr}"
        assert world.git(c, "rev-parse", "HEAD") == head, f"{where}: the commit was created"


# -- AC-275: refusals, each Registry granted whole or not at all ----------------------------------------------------

def test_ac275_a_lost_first_line_refuses_every_registry_before_any_grant(world):
    """`DEC-draft-<a6>-3`'s first line loses its id: neither `DEC-draft-<a6>-1`, before it in `adr`, nor
    `CHORE-draft-<a6>-2`, in another Registry, is granted, and nothing is written."""
    built = drafted(world)
    world, a, remote = built.world, built.a, built.remote
    d3 = a / f"docs/adr/{built.d3}.md"
    write_lf(d3, "# Draft C, its id line rewritten\n")
    heads, before = world.remote_refs(remote), files_of(a)
    result = world.tessr(a, "sync", "--json")
    refused(result, "E-SYNC-CONFLICT")
    assert result.code == 1 and result.error()["location"] == f"docs/adr/{built.d3}.md", result.out
    assert world.remote_refs(remote) == heads, "a refusal found before any grant moved a Ledger head"
    assert files_of(a) == before, "a refusal found before any grant wrote the working tree"

    write_lf(d3, f"# {built.d3} — Draft C\n")
    again = world.tessr(a, "sync", "--json")
    assert again.code == 0, again.out
    assert granted(again) == [(built.d1, "DEC-2"), (built.d3, "DEC-3"), (built.t2, "CHORE-2")], again.out


STRIP_CLEAN = "sed -e 's/[[:space:]]*$//'"


def test_ac275_a_file_to_rewrite_whose_conversion_is_more_than_line_endings_grants_nothing(world):
    built = drafted(world)
    world, a = built.world, built.a
    write_lf(a / "docs/plan.md", f"# Plan\n\nSee {built.d1}.\n")
    world.commit_all(a, "a citation of the draft")
    world.git(a, "config", "filter.strip.clean", STRIP_CLEAN)
    write_lf(a / ".git/info/attributes", "docs/plan.md filter=strip\n")
    (a / "docs/plan.md").write_bytes(f"# Plan   \n\nSee {built.d1}.\n".encode())
    before, heads = files_of(a), world.remote_refs(built.remote)
    result = world.tessr(a, "sync", "--json")
    refused(result, "E-REWRITE-FILTER")
    assert world.remote_refs(built.remote) == heads, "a refusal before any grant granted"
    assert files_of(a) == before, "a refused sync wrote the working tree"


def test_ac275_an_unreachable_remote_or_a_regressed_ledger_grants_nothing(world):
    built = drafted(world)
    world, a, remote = built.world, built.a, built.remote
    before, heads = files_of(a), world.remote_refs(remote)
    with offline(remote):
        result = world.tessr(a, "sync", "--json")
    refused(result, "E-ALLOC-REMOTE")
    assert world.remote_refs(remote) == heads and files_of(a) == before
    world.git(remote, "update-ref", ADR, f"{heads[ADR]}~1")
    regressed = world.remote_refs(remote)
    result = world.tessr(a, "sync", "--json")
    refused(result, "E-ALLOC-REGRESSION")
    assert world.remote_refs(remote) == regressed and files_of(a) == before


def test_ac275_a_taken_final_path_is_found_before_the_push_and_no_later_draft_or_registry_is_granted(world):
    """The final path of `DEC-draft-<a6>-1`, `docs/adr/DEC-2.md`, is held by a folder; the moves file lists
    `DEC-draft-<a6>-1` and `CHORE-draft-<a6>-2`. `adr`'s Ledger head is unchanged, so `DEC-draft-<a6>-3` is not
    granted, and `tasks`, whose key sorts after `adr`, is not tried; no moves-file line is deleted."""
    built = drafted(world)
    world, a, remote = built.world, built.a, built.remote
    write_lf(a / "docs/plan.md", f"# Plan\n\nSee {built.d1}.\n")
    write_lf(a / MOVES, f"draft\t{built.d1}\ndraft\t{built.t2}\n")
    (a / "docs/adr/DEC-2.md").mkdir()
    adr_before, heads, before = built.head(ADR), world.remote_refs(remote), files_of(a)
    result = world.tessr(a, "sync", "--json")
    refused(result, "E-SYNC-CONFLICT")
    assert result.code == 1, result.out
    assert world.remote_refs(remote) == heads, "a refusal found before adr's commit was pushed moved a Ledger head"
    assert files_of(a) == before, "the refused sync wrote the working tree"

    (a / "docs/adr/DEC-2.md").rmdir()
    again = world.tessr(a, "sync", "--json")
    assert again.code == 0, again.out
    assert granted(again) == [(built.d1, "DEC-2"), (built.d3, "DEC-3"), (built.t2, "CHORE-2")], again.out
    assert world.ledger_file(remote, ADR, "counter") == "3\n"
    assert commits(world, remote, adr_before, ADR) == 1, "adr's drafts are one Ledger commit"
    assert (a / "docs/plan.md").read_text("utf-8") == "# Plan\n\nSee DEC-2.\n"
    assert not (a / MOVES).exists(), "a moves file left with no byte is deleted"


REFUSE_TASKS = """#!/bin/sh
# The remote's update hook: it refuses the Ledger of tasks alone.
if [ "$1" = "refs/tessera/alloc/tasks" ]; then echo "tasks refused by the remote" >&2; exit 1; fi
exit 0
"""


def test_ac275_the_registries_before_a_refusing_one_stay_granted_and_its_moves_lines_stay(world):
    """The remote's `update` hook refuses `refs/tessera/alloc/tasks` alone: `adr` and `notes`, whose keys sort before
    `tasks`, are granted, recorded and written, and their lines deleted; `tasks` is refused `E-ALLOC-REMOTE`, its
    Ledger head, its file and its line unchanged. Git for Windows runs the hook by its first line."""
    built = drafted(world)
    world, a, remote = built.world, built.a, built.remote
    assert world.tessr(a, "mint", "notes", "Quokka", "--provisional").code == 0
    write_lf(a / MOVES, f"draft\t{built.d1}\nadopt\tdocs/notes.md#quokka\ndraft\t{built.t2}\n")
    tasks, tasks_head = (a / "docs/tasks.md").read_bytes(), built.head(TASKS_REF)
    hook = remote / "hooks/update"
    write_lf(hook, REFUSE_TASKS)
    hook.chmod(0o755)
    result = world.tessr(a, "sync", "--json")
    refused(result, "E-ALLOC-REMOTE")
    assert world.ledger_file(remote, ADR, "map") == f"draft\t{built.d1}\tDEC-2\ndraft\t{built.d3}\tDEC-3\n"
    assert (a / "docs/adr/DEC-2.md").is_file() and (a / "docs/adr/DEC-3.md").is_file()
    assert entries(world, remote, NOTES_REF) == [["1", "active", "#quokka"]], "notes, before tasks, is granted"
    assert built.head(TASKS_REF) == tasks_head, "the refusing Registry's Ledger head moved"
    assert (a / "docs/tasks.md").read_bytes() == tasks, "the refusing Registry's draft was written"
    assert moves_of(a) == f"draft\t{built.t2}\n", "a line is deleted once, and only once, its Registry is pushed"


LITERAL = "p" * 200
"""The literal of the template that pushes a final file name past 255 bytes (AC-275)."""


def test_ac275_a_final_path_component_over_255_bytes_is_found_before_the_push(world):
    """Clone C holds one draft whose title renders a file name of 268 bytes under a template holding the title and
    200 characters of literal (`support.drafts.TITLED`, its template lengthened): the default template puts no title
    in a file name, and a title field is cut to 60 characters (ADR-4.2), so only the literal can push it past 255."""
    # Git for Windows stages a path past 260 characters only with core.longpaths, as this world's repositories write.
    world.git(world.root, "config", "--global", "core.longpaths", "true")
    built = drafted(world, TITLED.replace('file_name = "{n:03}-{title}.md"',
                                          f'file_name = "{{n:03}}-{LITERAL}-{{title}}.md"'))
    world, remote = built.world, built.remote
    c = world.clone(remote, "c")
    draft = "DEC-draft-0000ff-1"
    write_lf(c / f"docs/adr/{draft}.md", f"# {draft} — {'ß' * 200}\n")
    world.commit_all(c, "a draft with a long title")
    adr_before, before = built.head(ADR), (c / f"docs/adr/{draft}.md").read_bytes()
    result = world.tessr(c, "sync", "--json")
    refused(result, "E-MINT-TITLE")
    assert built.head(ADR) == adr_before, "a refusal found before the push granted the number"
    assert (c / f"docs/adr/{draft}.md").read_bytes() == before

    write_lf(c / f"docs/adr/{draft}.md", f"# {draft} — Short\n")
    again = world.tessr(c, "sync", "--json")
    assert again.code == 0, again.out
    assert [(m["provisional"], m["id"], m["path"]) for m in again.json()["mappings"]] == [
        (draft, "DEC-2", f"docs/adr/002-{LITERAL}-short.md")], again.out
    assert world.ledger_file(remote, ADR, "counter") == "2\n"


@POSIX_ONLY
@pytest.mark.skipif(os.name != "nt" and os.geteuid() == 0, reason="root writes in a read-only directory")
def test_ac275_a_write_that_fails_after_the_push_keeps_the_numbers_and_stops_there(world):
    """`docs/adr` is made read-only after the plan and before the sync: every final path is free, so the check passes
    and the renames fail after the one push that carries `adr`'s and `tasks`' commits (AC-535). Every number of both
    stays granted and recorded, sync stops at `adr`, the first in key order, naming each Ledger that landed; the next
    sync, the directory writable again, renames each draft to its number and grants neither Registry another.
    POSIX: a directory's mode bits are what make it read-only."""
    built = drafted(world)
    world, a, remote = built.world, built.a, built.remote
    adr_before, tasks_before = built.head(ADR), built.head(TASKS_REF)
    plan = world.tessr(a, "sync", "--plan", "--json")
    assert plan.code == 0, plan.out
    (a / "docs/adr").chmod(0o555)
    try:
        result = world.tessr(a, "sync", "--json")
    finally:
        (a / "docs/adr").chmod(0o755)
    assert result.code == 1, result.out
    error = result.error()
    assert (error["code"], error["location"], error["expected"]) == (
        "E-SYNC-CONFLICT", built.d1, "a writable docs/adr/DEC-2.md with no file at it"), \
        f"the refusal is located at the draft and expects its target free: {result.out}"
    assert world.ledger_file(remote, ADR, "map") == f"draft\t{built.d1}\tDEC-2\ndraft\t{built.d3}\tDEC-3\n"
    assert world.ledger_file(remote, TASKS_REF, "map") == f"draft\t{built.t2}\tCHORE-2\n"
    assert commits(world, remote, adr_before, ADR) == 1
    assert commits(world, remote, tasks_before, TASKS_REF) == 1, "tasks' commit landed in the same push"
    assert error["message"].endswith("; already landed: adr (DEC-2, DEC-3); tasks (CHORE-2)"), error["message"]
    pushed, tasks_pushed = built.head(ADR), built.head(TASKS_REF)

    again = world.tessr(a, "sync", "--json")
    assert again.code == 0, again.out
    assert built.head(ADR) == pushed, "the next sync granted adr another number"
    assert built.head(TASKS_REF) == tasks_pushed, "the next sync granted tasks another number"
    assert (a / "docs/adr/DEC-2.md").read_text("utf-8").startswith("# DEC-2 — Draft A\n")
    assert (a / "docs/adr/DEC-3.md").read_text("utf-8").startswith("# DEC-3 — Draft C\n")
    assert world.ledger_file(remote, TASKS_REF, "map") == f"draft\t{built.t2}\tCHORE-2\n"


@POSIX_ONLY
@pytest.mark.skipif(os.name != "nt" and os.geteuid() == 0, reason="root writes in a read-only directory")
def test_ac58_a_draft_line_whose_number_a_stopped_sync_granted_is_read_as_written_and_the_resumed_sync_deletes_it(
        world):
    """The moves file lists `DEC-draft-<a6>-1` and `DEC-draft-<a6>-3`, then a `section` line into the first, so the
    file names Provisional ids the Ledger's `map` will hold. The renames fail after `adr`'s commit is pushed: both
    numbers stay granted and recorded, the files keep their Provisional names and both `draft` lines stay. Read as
    written, each still names the draft the tree states, so `check` reports no `E-MOVES-LINE`; the resumed sync
    renames each draft under its kept number and deletes both `draft` lines, keeping the `section` line (ADR-6.2)."""
    built = drafted(world)
    world, a, remote = built.world, built.a, built.remote
    section = f"section\tDEC-9.2\tGone\t{built.d1}\t\n"
    write_lf(a / MOVES, f"draft\t{built.d1}\ndraft\t{built.d3}\n" + section)
    (a / "docs/adr").chmod(0o555)
    try:
        stopped = world.tessr(a, "sync", "--json")
    finally:
        (a / "docs/adr").chmod(0o755)
    assert stopped.code == 1, stopped.out
    assert world.ledger_file(remote, ADR, "map") == f"draft\t{built.d1}\tDEC-2\ndraft\t{built.d3}\tDEC-3\n"
    assert (a / f"docs/adr/{built.d1}.md").is_file() and moves_of(a).startswith(f"draft\t{built.d1}\n"), \
        "the stopped sync renamed the draft or deleted its line"
    lines = [error for error in world.tessr(a, "check", "--json").json()["errors"] if error["code"] == "E-MOVES-LINE"]
    assert lines == [], f"a draft line is read as written, never through the map: {lines}"
    pushed = built.head(ADR)
    resumed = world.tessr(a, "sync", "--json")
    assert resumed.code == 0, resumed.out
    assert built.head(ADR) == pushed, "the resumed sync granted adr another number"
    assert (a / "docs/adr/DEC-2.md").is_file() and not (a / f"docs/adr/{built.d1}.md").exists()
    assert moves_of(a) == section, "both draft lines deleted, the section line kept byte for byte"


def test_ac275_a_heading_row_whose_provisional_id_was_deleted_is_no_draft(world):
    """The `tasks` row of `CHORE-draft-<a6>-2` loses its id: sync grants nothing for it, as for an absent draft, and
    the staged tree refuses the row as unregistered."""
    built = drafted(world)
    world, a = built.world, built.a
    tasks = (a / "docs/tasks.md").read_text("utf-8")
    assert tasks.count(f"## {built.t2} — Draft T\n") == 1, tasks
    write_lf(a / "docs/tasks.md", tasks.replace(f"## {built.t2} — Draft T\n", "## Draft T\n"))
    edited = (a / "docs/tasks.md").read_bytes()
    row = edited.decode("utf-8").split("\n").index("## Draft T") + 1
    tasks_before = built.head(TASKS_REF)
    synced = world.tessr(a, "sync", "--json")
    assert synced.code == 0, synced.out
    assert built.t2 not in [m["provisional"] for m in synced.json()["mappings"]], synced.out
    assert built.head(TASKS_REF) == tasks_before, "sync granted a row that carries no Provisional id"
    assert (a / "docs/tasks.md").read_bytes() == edited
    world.git(a, "add", "docs/tasks.md")
    staged_check = world.tessr(a, "check", "--tree", "staged")
    found = [(line.split("[")[1].split("]")[0], line.split(": ")[2]) for line in staged_check.err.splitlines()
             if line.startswith("tessr: error[") and line.split(": ")[2].startswith("docs/tasks.md")]
    assert staged_check.code == 1 and len(found) == 1, staged_check.err
    assert found[0][0] == "E-ENTRY-UNREGISTERED" and found[0][1].startswith(f"docs/tasks.md:{row}:"), staged_check.err


# -- AC-276, AC-277: drafts after a prefix change, and in a prefix two Ledgers own (ADR-2.2) ------------------------

FORMER = {"adr": ("DEC", "REC"), "tasks": ("CHORE", "TODO")}
"""Each Registry's prefix before and after the change; `ADR`, the criterion's, is one this repository declares."""


class Renamed:
    """Clone A after `adr` moved from DEC to REC and `tasks` from CHORE to TODO, landed and converged: `first`, synced
    to `DEC-2` before the change; `last`, `adr`'s draft no `map` records, its file `docs/adr/<last>.md`; `chore`,
    `tasks`'s draft row; `docs/note.md` citing `first` and `last`; the moves file naming `last`, then a section."""

    def __init__(self, world, remote: Path, a: Path, first: str, last: str, chore: str):
        self.world, self.remote, self.a, self.first, self.last, self.chore = world, remote, a, first, last, chore
        self.c6 = first.split("-")[2]

    def declared(self, draft: str) -> str:
        """`draft` written in its Registry's declared prefix."""
        for old, new in FORMER.values():
            if draft.startswith(f"{old}-"):
                return new + draft[len(old):]
        return draft


SECTION_LINE = "section\tDEC-1.2\tSecond\tDEC-1\t\n"


def renamed(world) -> Renamed:
    remote = world.seeded_remote(DRAFTS_REGISTRIES, FILES)
    a = world.clone(remote, "a")
    for registry, title in (("adr", "First"), ("tasks", "First chore")):
        assert world.tessr(a, "mint", registry, title).code == 0
    first = world.tessr(a, "mint", "adr", "Second", "--provisional", "--json").json()["id"]
    world.commit_all(a, "DEC-1, CHORE-1 and a draft")
    world.git(a, "push", "-q", "origin", "main")
    assert world.tessr(a, "sync").code == 0
    assert world.ledger_file(remote, ADR, "map") == f"draft\t{first}\tDEC-2\n", "the premise: the draft is mapped"
    for title in ("Third", "Fourth", "Fifth", "Sixth"):
        last = world.tessr(a, "mint", "adr", title, "--provisional", "--json").json()["id"]
    for path in (a / "docs/adr").glob("DEC-draft-*.md"):
        if path.stem != last:
            path.unlink()
    chore = world.tessr(a, "mint", "tasks", "Chore draft", "--provisional", "--json").json()["id"]
    write_lf(a / "docs/note.md", f"see {first} and {last}\n")
    write_lf(a / MOVES, f"draft\t{last}\n" + SECTION_LINE)
    world.commit_all(a, "the drafts, a note and a moves file")
    world.git(a, "push", "-q", "origin", "main")
    changed = DRAFTS_REGISTRIES.replace('prefix = "DEC"', 'prefix = "REC"').replace('prefix = "CHORE"',
                                                                                     'prefix = "TODO"')
    world.write_config(a, changed)
    world.commit_all(a, "adr takes REC, tasks TODO")
    world.git(a, "push", "-q", "origin", "main")
    converged = world.tessr(a, "setup", "converge")
    assert converged.code == 0, converged.err
    return Renamed(world, remote, a, first, last, chore)


def stale_at(world, repo: Path) -> dict[str, tuple[str, list[str]]]:
    """Each `E-CITE-STALE` of the working tree, by location: its message, and the rewrites `fix --plan` offers."""
    return {error["location"]: (error["message"], [rewrite["new"] for rewrite in error["rewrites"]])
            for error in offered(world, repo) if error["code"] == "E-CITE-STALE"}


def test_ac277_after_a_prefix_change_a_draft_in_the_former_prefix_is_stale_with_one_rewrite(world):
    """A synced draft in DEC: one rewrite, its final id `REC-2`. A draft no `map` records, cited and in its own file's
    first line: one rewrite, the same draft in REC. `tasks`'s heading row carrying `CHORE-draft-<c6>-6` is that draft's
    row: its id stale with the one rewrite `TODO-draft-<c6>-6`, never unregistered. The moves file, in DEC, holds no
    finding. `resolve` and `brief` refuse each draft typed in DEC with its one rewrite."""
    built = renamed(world)
    world, a = built.world, built.a
    found = stale_at(world, a)
    at_last = f"docs/note.md:1:{10 + len(built.first)}"
    assert found["docs/note.md:1:5"] == (
        f"{built.first} is written in DEC, a former prefix of registry adr, whose prefix is REC, and tessr sync granted "
        "that draft REC-2", ["REC-2"]), found
    for location in (at_last, f"docs/adr/{built.last}.md:1:3"):
        assert found[location] == (f"{built.last} is written in DEC, a former prefix of registry adr, whose prefix is "
                                   "REC", [built.declared(built.last)]), (location, found)
    tasks = (a / "docs/tasks.md").read_text("utf-8").split("\n")
    row = next(number for number, line in enumerate(tasks, start=1) if built.chore in line)
    row_at = f"docs/tasks.md:{row}:{tasks[row - 1].index(built.chore) + 1}"
    assert found[row_at][1] == [built.declared(built.chore)], found
    checked = world.tessr(a, "check", "--tree", "worktree", "--json").json()["errors"]
    assert [error for error in checked if error["code"] == "E-ENTRY-UNREGISTERED"
            or error["location"].startswith(MOVES)] == [], checked
    for verb in ("resolve", "brief"):
        for draft, rewrite in ((built.first, "REC-2"), (built.last, built.declared(built.last))):
            answered = world.tessr(a, verb, draft, "--json")
            error = answered.error()
            assert (answered.code, error["code"], error["message"], error["next"]) == (
                1, "E-RESOLVE-ADDRESS", "the address does not resolve as written (DEC is a former prefix of registry "
                "adr, whose prefix is REC)", f"DEC is a former prefix of registry adr: tessr {verb} {rewrite}"), \
                (verb, draft, error)


def test_ac277_after_a_prefix_change_sync_rewrites_and_grants_the_draft_in_the_former_prefix(world):
    """`sync` rewrites both drafts' citations, grants the `adr` draft `REC-3`, renaming its DEC-named file, and the
    `tasks` row `TODO-2`, consuming the `draft` line read as REC and leaving the section line byte-unchanged; a later
    draft mint returns a `REC-draft-` id."""
    built = renamed(world)
    world, a = built.world, built.a
    synced = world.tessr(a, "sync", "--json")
    assert synced.code == 0, synced.out
    assert [m["id"] for m in synced.json()["mappings"]] == ["REC-3", "TODO-2"], synced.out
    assert not (a / f"docs/adr/{built.last}.md").exists()
    assert (a / "docs/adr/REC-3.md").read_text("utf-8").startswith("# REC-3 — Sixth\n")
    assert (a / "docs/note.md").read_text("utf-8") == "see REC-2 and REC-3\n"
    assert "## TODO-2 — Chore draft" in (a / "docs/tasks.md").read_text("utf-8")
    assert moves_of(a) == SECTION_LINE, "sync consumed the draft line and left the section line as written"
    later = world.tessr(a, "mint", "adr", "Later", "--provisional", "--json")
    assert later.json()["id"].startswith("REC-draft-"), later.out


def test_ac277_a_retirement_drafted_in_the_former_prefix_is_recorded_after_the_prefix_change(world):
    # refs: AC-277
    remote = world.seeded_remote(DRAFTS_REGISTRIES, {**FILES, "docs/adr/DEC-1.md": "# DEC-1 — One\n\nBody.\n"})
    a = world.clone(remote, "a")
    assert world.tessr(a, "setup", "converge").code == 0
    assert world.tessr(a, "retire", "DEC-1", "--force").code == 0
    assert moves_of(a) == "retire\tDEC-1\t0\n"
    world.write_config(a, DRAFTS_REGISTRIES.replace('prefix = "DEC"', 'prefix = "REC"'))
    world.commit_all(a, "adr takes REC, a retirement drafted in DEC")
    world.git(a, "push", "-q", "origin", "main")
    for verb in (("setup", "converge"), ("sync",)):
        ran = world.tessr(a, *verb)
        assert ran.code == 0, ran.out + ran.err
    assert [row[:2] for row in entries(world, remote, ADR)] == [["1", "retired"]]


def drafts_two_owners(world) -> tuple[Path, Path, str]:
    """AC-129's two-owner fixture, `adr` on ADN and `idle` on IDX, both owning IDL: `idle` granted `IDL-1` and
    `IDL-2`, then synced a draft to `IDL-3`, which its `map` records; `zed`, owning ZOL alone, now declares ZNW.
    `docs/note.md` cites the mapped draft, a draft no `map` records, `IDL-1` and `ZOL-1`."""
    x = scratch_ledgers(world, "x", IDLE_HEAD + emptied("idle", "IDL"),
                        (("mint", "idle", "One"), ("mint", "idle", "Two"), ("mint", "idle", "Three", "--provisional"),
                         ("sync",)))
    mapped = world.ledger_file(x, "refs/tessera/fetched/origin/idle", "map").split("\t")[1]
    y = scratch_ledgers(world, "y", IDLE_HEAD + emptied("adr", "IDL"), (("mint", "adr", "One"),))
    z = scratch_ledgers(world, "z", IDLE_HEAD + emptied("zed", "ZOL"), (("mint", "zed", "One"),))
    note = f"see {mapped}, IDL-draft-0000ff-8, IDL-1 and ZOL-1.\n"
    remote, clone = transplanted(
        world, {"docs/adr/IDL-1.md": (y / "docs/adr/IDL-1.md").read_text("utf-8"),
                "docs/zed/ZOL-1.md": (z / "docs/zed/ZOL-1.md").read_text("utf-8"), "docs/note.md": note},
        IDLE_HEAD + emptied("adr", "ADN") + "\n" + emptied("idle", "IDX") + "\n" + emptied("zed", "ZNW"),
        {"adr": y, "idle": x, "zed": z})
    assert world.tessr(clone, "setup", "converge").code == 0
    return remote, clone, mapped


IDLE_HEAD = """\
schema = 15

[project]
name = "owners"

"""


def emptied(key: str, prefix: str) -> str:
    """A directory Registry `key` under `prefix`, at `docs/<key>`, under the default template."""
    return (f'[registries.{key}]\nprefix = "{prefix}"\ntitle = "{key.title()}"\ncounter_start = 1\n\n'
            f'[registries.{key}.storage]\nkind = "directory"\npath = "docs/{key}"\n')


def test_ac276_ac277_in_a_prefix_two_ledgers_own_the_map_decides_and_only_one_rewrite_is_made(world):
    """The draft `idle`'s `map` records is stale with the one rewrite `IDX-3`; the draft no `map` records offers one
    rewrite per owner, `ADN-draft-0000ff-8` and `IDX-draft-0000ff-8`, joined by `; or `, and `IDL-1` offers two;
    `ZOL-1`, `zed`'s alone, one. `sync` and `renumber --apply` make the one-rewrite rewrites and touch no other."""
    remote, clone, mapped = drafts_two_owners(world)
    found = stale_at(world, clone)
    note = (clone / "docs/note.md").read_text("utf-8")
    where = {token: f"docs/note.md:1:{note.index(token) + 1}" for token in (mapped, "IDL-draft-0000ff-8", "IDL-1 ",
                                                                            "ZOL-1")}
    assert found[where[mapped]][1] == ["IDX-3"], found
    assert found[where["IDL-draft-0000ff-8"]][1] == [] and found[where["IDL-1 "]][1] == [], found
    assert found[where["ZOL-1"]][1] == ["ZNW-1"], found
    nexts = {error["location"]: error["next"] for error in world.tessr(
        clone, "check", "--tree", "worktree", "--json").json()["errors"]}
    assert "ADN-draft-0000ff-8" in nexts[where["IDL-draft-0000ff-8"]] and \
        "; or " in nexts[where["IDL-draft-0000ff-8"]] and "IDX-draft-0000ff-8" in nexts[where["IDL-draft-0000ff-8"]], \
        nexts[where["IDL-draft-0000ff-8"]]
    renumbering = copy_of_clone(world, clone, "renumbering")
    rewritten = "see IDX-3, IDL-draft-0000ff-8, IDL-1 and ZNW-1.\n"
    synced = world.tessr(clone, "sync", "--json")
    assert synced.code == 0, synced.out
    assert (clone / "docs/note.md").read_text("utf-8") == rewritten, "sync rewrote another token than a one-rewrite one"
    applied = world.tessr(renumbering, "fix", "--json")
    assert applied.code == (1 if applied.json()["fix_plan"]["not_planned"] else 0), applied.out
    assert (renumbering / "docs/note.md").read_text("utf-8") == rewritten, "fix rewrote another token"


def copy_of_clone(world, repo: Path, name: str) -> Path:
    """A byte copy of `repo`, its origin the same remote, less what its engine left."""
    assert world.tessr(repo, "system", "engine", "stop").code == 0
    runtime = repo / ".git/tessera"

    def left_behind(directory: str, names: list[str]) -> set[str]:
        return set(names) & TEMPLATE_LEFT_BEHIND if Path(directory) == runtime else set()

    copy = world.root / name
    shutil.copytree(repo, copy, symlinks=True, ignore=left_behind)
    return copy


ITEMS_REGISTRY = """
[registries.items]
prefix = "ITM"
title = "Items"
counter_start = 1

[registries.items.storage]
kind = "file"
path = "docs/items.md"

[registries.items.rows]
on = "table"
column = "Id"
key = "id"
title_column = "Title"
"""
ITEMS = "# Items\n\n| Id | Title |\n|---|---|\n"


def test_ac277_after_a_prefix_change_a_table_row_keyed_by_id_in_the_former_prefix_is_that_drafts_row(world):
    """A File registry of table rows keyed by id, `items`, moved from ITM to ITN: the row whose id cell carries
    `ITM-draft-<c6>-<k>` is that draft's row, as a heading row is: its id stale with the one rewrite in ITN, never
    `E-ENTRY-UNREGISTERED`; `sync` rewrites it and grants it the next number of `items`, `ITN-2`."""
    remote = world.seeded_remote(DRAFTS_REGISTRIES + ITEMS_REGISTRY, {**FILES, "docs/items.md": ITEMS})
    a = world.clone(remote, "a")
    assert world.tessr(a, "mint", "items", "First item").code == 0
    draft = world.tessr(a, "mint", "items", "Draft item", "--provisional", "--json").json()["id"]
    assert draft.startswith("ITM-draft-"), draft
    world.commit_all(a, "ITM-1 and a draft row")
    world.git(a, "push", "-q", "origin", "main")
    world.write_config(a, DRAFTS_REGISTRIES + ITEMS_REGISTRY.replace('prefix = "ITM"', 'prefix = "ITN"'))
    world.commit_all(a, "items takes ITN")
    world.git(a, "push", "-q", "origin", "main")
    assert world.tessr(a, "setup", "converge").code == 0
    lines = (a / "docs/items.md").read_text("utf-8").split("\n")
    row = next(number for number, line in enumerate(lines, start=1) if draft in line)
    at = f"docs/items.md:{row}:{lines[row - 1].index(draft) + 1}"
    rewritten = "ITN" + draft[len("ITM"):]
    assert stale_at(world, a)[at][1] == [rewritten], stale_at(world, a)
    checked = world.tessr(a, "check", "--tree", "worktree", "--json").json()["errors"]
    assert [error for error in checked if error["code"] == "E-ENTRY-UNREGISTERED"] == [], checked
    synced = world.tessr(a, "sync", "--json")
    assert synced.code == 0, synced.out
    assert [m["id"] for m in synced.json()["mappings"]] == ["ITN-2"], synced.out
    assert "| ITN-2 | Draft item |" in (a / "docs/items.md").read_text("utf-8")


# -- AC-290: adopt of a draft prints each line it appended --------------------------------------------------------

@pytest.mark.parametrize("count", [1, 3])
def test_ac290_adopt_provisional_prints_each_line_it_appended(world, count):
    """ADR-26.2.24.10: `tessr adopt --provisional` of one file and of three prints `appended to .tessera/moves:
    draft<TAB><Provisional id><TAB><path>` per file (ADR-34.2.9), in the order given, then `wrote .tessera/moves (not
    committed); tessr sync adopts each in its turn`, byte for byte; no line starts with `to `."""
    remote = world.seeded_remote(FORMS_REGISTRIES, {"docs/dec/DEC-1.md": "# DEC-1 — One\n\nBody.\n"})
    clone = world.clone(remote, f"adopting{count}")
    assert world.tessr(clone, "adopt", "docs/dec", "--json").code == 0
    paths = [f"docs/dec/draft-{name}.md" for name in ("c", "a", "b")[:count]]
    for path in paths:
        write_lf(clone / path, f"# {path}\n\nBody.\n")
    adopted = world.tessr(clone, "adopt", "--provisional", *paths)
    shown = adopted.out.splitlines()
    assert adopted.code == 0 and shown[-1] == "wrote .tessera/moves (not committed); tessr sync adopts each in its turn"
    assert [re.fullmatch(r"appended to \.tessera/moves: draft\tDEC-draft-[0-9a-f]{6}-[0-9]+\t(.+)", line)[1]
            for line in shown[:-1]] == paths, f"{shown!r}\n{adopted.err}"


def test_a_drafted_row_that_is_not_utf_8_is_granted_and_keeps_its_bytes(world):
    # refs: ADR-26.2.7
    built = drafted(world)
    path = built.a / "docs/tasks.md"
    before = path.read_bytes().replace(b"Draft T", b"Caf\xe9 T")
    assert b"Caf\xe9 T" in before, "the fixture's drafted row"
    path.write_bytes(before)
    synced = world.tessr(built.a, "sync")
    assert synced.code == 0, synced.err
    assert path.read_bytes() == before.replace(built.t2.encode("ascii"), b"CHORE-2")
    judged = world.tessr(built.a, "check")
    assert judged.code == 0, judged.out + judged.err
