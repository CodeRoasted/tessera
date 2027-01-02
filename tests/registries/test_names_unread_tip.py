"""A version that a reader fails on, at the default branch's own tip or where a branch left it, met by the rule of the
names that change hands. The findings, their ways out and the changed titles are those of the history without it; where no
version of a document reads, nothing passes with no word.

One repository holds the two histories, the default branch set to the one that is judged, and a branch for each act, so
one engine answers for all of them. A test says each act whose answers differ, by its name."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest

from support.coins import registries, storage, written
from support.oddfiles import FILES, HEADINGS, NODES, PARSER, REGISTRIES, ROWS, UNREADABLE, committed, failing_reader, put
from support.world import World, local_repo_with, write_lf

FAILS = f"\n{UNREADABLE}\n"
NAMED = ("docs/adr/alpha.md", "docs/adr/beta.md", "docs/adr/gamma.md")
NUMBERED = ("docs/adr/DEC-1.md", "docs/adr/DEC-2.md", "docs/adr/DEC-3.md")
FIRST, LANDED = ("Alpha", "Beta", "Gamma"), ("Omega", "Psi", "Chi")
BODIES = {"Alpha": "a", "Beta": "b", "Gamma": "c", "Omega": "a", "Psi": "b", "Chi": "c", "Newer": "d",
          "Sigma": "a", "Tau": "b", "Rho": "c"}
"""Each title, and what tells the text of its document from every other."""
Files = dict[str, str | None]
Act = Callable[[tuple[str, ...], tuple[str, ...]], Files]
"""What a branch writes, told the places of the three documents and the title each has there."""


def page(title: str, more: str = "") -> str:
    body = BODIES[title]
    return f"# {title}\n\n- The {body} first.\n- The {body} second.\n{more}"


def edited(title: str) -> str:
    return page(title, f"- The {BODIES[title]} third.\n")


def lines(*pairs: tuple[int, str]) -> Files:
    return {".tessera/moves": "".join(f"relink\tDEC-{number}\t{path}\n" for number, path in pairs)}


def swapped(at: tuple[str, ...], had: tuple[str, ...]) -> Files:
    return {at[0]: edited(had[1]), at[1]: edited(had[0])}


WRONG: dict[str, Act] = {
    "exchange": swapped,
    "one-replaced": lambda at, had: {at[0]: edited(had[1]), at[1]: None},
}


# -- the two histories -------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Tip:
    """The places of the three documents on the default branch, and the titles they have there."""

    at: tuple[str, ...] = NAMED
    titles: tuple[str, ...] = LANDED


def adopted(world: World, at: tuple[str, ...], more: str = "", called: str = "tip") -> Path:
    """Three documents, adopted, in the repository `called`; `more` ends the text of each."""
    def build(builder: World, name: str) -> Path:
        texts = {path: page(title, more) for path, title in zip(at, FIRST)}
        others = {path: text for path, text in FILES.items() if "/adr/" not in path}
        return local_repo_with(builder, {**texts, **others}, REGISTRIES, name, adopt=at if at == NAMED else ())

    repo = world.from_template(called, f"unread-{called}-{'named' if at == NAMED else 'numbered'}-{len(more)}", build)
    world.clones.append(repo)
    return repo


def landing(world: World, repo: Path, files: dict[str, str], merged: bool) -> None:
    """`files` committed on the default branch, checked out, or on a branch that a merge commit brings there."""
    if not merged:
        committed(world, repo, files)
        return
    world.git(repo, "switch", "-q", "-C", "topic")
    committed(world, repo, files)
    world.git(repo, "switch", "-q", "main")
    world.git(repo, "merge", "-q", "--no-ff", "--no-verify", "-m", "a branch lands", "topic")


def on_branch(world: World, repo: Path, start: str, tip: Tip, act: Act) -> None:
    """`act` staged on a branch from `start`, each document that it leaves alone as it was before its version that fails."""
    world.git(repo, "switch", "-q", "-C", "work", start)
    files = {**dict(zip(tip.at, map(page, tip.titles))), **act(tip.at, tip.titles)}
    for path, text in files.items():
        if text is None:
            (repo / path).unlink()
    put(world, repo, {path: text for path, text in files.items() if text is not None})


def commit(world: World, repo: Path) -> None:
    world.git(repo, "commit", "-q", "--allow-empty", "--no-verify", "-m", "the branch")


def answer(world: World, repo: Path, *argv: str) -> tuple[object, ...]:
    """The exit code, each error with its place and its `next:`, and each changed title."""
    result = world.tessr(repo, *argv, "--json")
    said = result.json()
    errors = said.get("errors") or ([said["error"]] if "error" in said else [])
    return (result.code, sorted((each["code"], each["location"], each["next"]) for each in errors),
            sorted((each["id"], each["was"], each["title"], each.get("of")) for each in said.get("retitled", ())))


HEAD = ("check", "--tree", "HEAD")
SILENT = (0, [], [])


def reading(world: World, *readers: str) -> Path:
    """The file while which stands a reader fails, absent now."""
    fails = failing_reader(world, readers=(PARSER, HEADINGS, NODES, *readers))
    fails.unlink()
    return fails


def differing(beside: dict[str, object], without: dict[str, object]) -> str:
    assert beside.keys() == without.keys()
    return "\n".join(f"{name}:\n  beside:  {beside[name]}\n  without: {without[name]}" for name in without if beside[name] != without[name])


# -- a merge whose own version fails ----------------------------------------------------------------------------------------------


def merged_by_hand(world: World, repo: Path, base: str, ours: Files, theirs: Files, own: Files) -> str:
    """The default branch set to a merge, on `base`, of its own commit of `ours` and of a branch's `theirs`: it holds `own`."""
    world.git(repo, "switch", "-q", "-C", "topic", base)
    committed(world, repo, theirs)
    world.git(repo, "switch", "-q", "-C", "main", base)
    committed(world, repo, ours)
    world.git(repo, "merge", "-q", "--no-ff", "--no-commit", "-s", "ours", "topic")
    put(world, repo, own)
    world.git(repo, "commit", "-q", "--no-verify", "-m", "a branch lands")
    return world.git(repo, "rev-parse", "HEAD")


def held(at: tuple[str, ...], titles: tuple[str, ...], more: str = "") -> Files:
    return {path: page(title, more) for path, title in zip(at, titles)}


OTHERS, EXCHANGED = ("Sigma", "Tau", "Rho"), ("Psi", "Omega", "Chi")


@pytest.mark.parametrize("more", ["", "- One line more.\n"], ids=["the-same-texts", "edited"])
def test_an_exchange_that_the_merge_or_the_branch_may_have_made_never_passes_with_no_word_whichever_did(world, more):
    # refs: AC-654, ADR-40.2.5, ADR-5.2
    """The merged side exchanged two documents. The merge kept that, and the branch leaves them there; or the merge kept
    those of the default branch, and the branch exchanges them. The judged tree and both sides are the same: only the
    version that fails tells one from the other, so the answers are the same: a refusal with its ways out, or, of texts
    edited since, each changed title at least."""
    fails = reading(world)
    repo = adopted(world, NAMED)
    write_lf(fails, "RuntimeError")
    base, told, trees = committed(world, repo, {"other.md": "What the adoption wrote is committed too.\n"}), {}, {}
    for name, kept in {"the merge": EXCHANGED, "the branch": LANDED}.items():
        start = merged_by_hand(world, repo, base, held(NAMED, LANDED), held(NAMED, EXCHANGED), held(NAMED, kept, FAILS))
        on_branch(world, repo, start, Tip(titles=EXCHANGED), lambda at, had: held(at, had, more))
        commit(world, repo)
        told[name] = answer(world, repo, *HEAD)
        trees[name] = [world.git(repo, "rev-parse", f"{at}^{{tree}}") for at in ("HEAD", "main^1", "main^2", "main")]
    merge, branch = trees.values()
    assert merge[:3] == branch[:3] and merge[3] != branch[3], "the premise"
    assert told["the merge"] == told["the branch"], told
    code, errors, changed = told["the branch"]
    if more:
        assert code == 1 or [number for number, *_ in changed] == ["DEC-1", "DEC-2"], told
        return
    assert (code, [each[:2] for each in errors if each[0] == "E-ENTRY-NAME"]) == (1, [("E-ENTRY-NAME", path) for path in NAMED[:2]]), told
    for path, (_, _, way) in zip(NAMED[:2], errors):
        assert way.startswith(f"if {path} was renamed: rename it to <a new name>; "), told


@pytest.mark.parametrize("at", [NAMED, NUMBERED], ids=["named", "numbered"])
def test_an_exchange_of_documents_of_which_no_version_reads_does_not_pass_with_no_word(world, at):
    # refs: AC-654, ADR-40.2.5
    fails = reading(world)
    repo = adopted(world, at, FAILS)
    committed(world, repo, {path: page(title, FAILS) for path, title in zip(at, LANDED)})
    write_lf(fails, "RuntimeError")
    on_branch(world, repo, "HEAD", Tip(at), WRONG["exchange"])
    commit(world, repo)
    told = world.tessr(repo, *HEAD)
    assert told.code in (0, 1) and "tessr: notice[unread]: " in told.err, told


# -- rows ----------------------------------------------------------------------------------------------------------------

ROWS_ACTS = {"exchange": ("Psi", "Omega"), "one-replaced": ("Psi",), "each-at-home": ("Omega", "Psi"), "one-new-title": ("Omega", "Newer")}


@pytest.mark.parametrize("merged", [False, True], ids=["a-commit", "a-merge"])
def test_rows_that_change_hands_are_judged_as_without_the_tip_s_version_that_fails(world, merged):
    # refs: AC-654, ADR-40.2.5, AC-648, AC-649
    def rows(titles: tuple[str, ...], of: str = "Of") -> str:
        return written("table", [(number, title, f"{of} {title}.") for number, title in enumerate(titles, 1)])

    fails, path = reading(world, ROWS), storage("table")
    repo = local_repo_with(world, {path: rows(FIRST[:2])}, registries("table"), adopt=(path,))
    before = committed(world, repo, {path: rows(LANDED[:2])})
    committed(world, repo, {path: rows(LANDED)})
    adopted_since = world.tessr(repo, "adopt", path)
    assert adopted_since.code == 0, adopted_since
    write_lf(fails, "RuntimeError")
    base, said = world.git(repo, "rev-parse", "HEAD"), []
    for failing in (False, True):
        world.git(repo, "switch", "-q", "-C", "main", base)
        landing(world, repo, {"other.md": "Another.\n", **({path: rows(LANDED) + FAILS} if failing else {})}, merged)
        told = {}
        for name, titles in ROWS_ACTS.items():
            world.git(repo, "switch", "-q", "-C", "work", "main")
            committed(world, repo, {path: rows((*titles, LANDED[2]) if len(titles) == 2 else titles, "More of")})
            told[name] = answer(world, repo, *HEAD)
        world.git(repo, "switch", "-q", "-C", "work", before)
        told["behind"] = answer(world, repo, "resolve", "COIN-3")
        said.append(told)
    assert [said[0][name] == SILENT for name in ROWS_ACTS] == [False, False, True, False], f"the premise: {said[0]}"
    assert "git merge main" in str(said[0]["behind"]), f"the premise: {said[0]}"
    assert not (wrong := differing(said[1], said[0])), wrong


# -- what follows from an answer ---------------------------------------------------------------------------------------------

OTHER = "docs/adr/other.md"
MOVES = ".tessera/moves"
Histories = Callable[[Path, bool], dict[str, object]]


def each_in_its_own(world: World, judged: Histories, more: Callable[[bool], str] = lambda failing: "") -> tuple[dict[str, object], dict[str, object]]:
    """What `judged` answers in a repository of its own without the versions that fail, then with them."""
    fails = reading(world)
    repos = [adopted(world, NAMED, more(failing), called) for called, failing in (("without", False), ("beside", True))]
    write_lf(fails, "RuntimeError")
    without, beside = (judged(repo, failing) for repo, failing in zip(repos, (False, True)))
    return without, beside


def landed(world: World, repo: Path, how: str) -> None:
    world.git(repo, "switch", "-q", "main")
    world.git(repo, "merge", "-q", *(("--squash",) if how == "squash" else ("--no-ff", "--no-verify", "-m", "landed")), "work")
    if how == "squash":
        commit(world, repo)


def test_a_document_mended_then_renamed_is_recorded_as_from_a_version_that_reads(world):
    # refs: AC-654, ADR-40.2.5, ADR-5.2
    """The default branch's tip holds the version, so its landing alone folds the two commits into one step, whose move git
    cannot prove: a line has to say it, whether that version reads or not."""
    def judged(repo: Path, failing: bool) -> dict[str, object]:
        told: dict[str, object] = {}
        start = committed(world, repo, {NAMED[0]: page("Alpha", FAILS if failing else "\nA text that reads.\n")})
        on_branch(world, repo, start, Tip(titles=FIRST), lambda at, had: {})
        commit(world, repo)
        world.git(repo, "mv", NAMED[0], OTHER)
        commit(world, repo)
        told["branch"] = answer(world, repo, *HEAD)
        told["sync"] = world.tessr(repo, "sync").code
        told["lines"] = (repo / MOVES).read_text("utf-8") if (repo / MOVES).exists() else ""
        world.git(repo, "add", "-A")
        commit(world, repo)
        for how in ("merge", "squash"):
            landed(world, repo, how)
            told[how] = answer(world, repo, *HEAD)
            world.git(repo, "reset", "-q", "--hard", start)
        return told

    without, beside = each_in_its_own(world, judged)
    assert without == {"branch": SILENT, "sync": 0, "lines": f"relink\tDEC-1\t{OTHER}\n", "merge": SILENT, "squash": SILENT}, "the premise"
    assert not (wrong := differing(beside, without)), wrong


def test_a_citation_follows_its_document_through_a_move_over_a_version_that_fails(world):
    # refs: AC-654, ADR-40.2.5, ADR-5.2, ADR-6.2
    """The move has its line, and the citations were written before that version: one just before, one earlier."""
    def judged(repo: Path, failing: bool) -> dict[str, object]:
        told: dict[str, object] = {}
        committed(world, repo, {"older.md": "See DEC-1.2.\n"})
        committed(world, repo, {"other.md": "Another.\n"})
        committed(world, repo, {"before.md": "See DEC-1.2.\n"})
        committed(world, repo, {"other.md": "The tip.\n", **({NAMED[0]: page("Alpha", FAILS)} if failing else {})})
        on_branch(world, repo, "HEAD", Tip(titles=FIRST), lambda at, had: {at[0]: None, OTHER: edited(had[0]), **lines((1, OTHER))})
        commit(world, repo)
        told["branch"] = answer(world, repo, *HEAD)
        landed(world, repo, "merge")
        told["landed"] = answer(world, repo, *HEAD)
        return told

    without, beside = each_in_its_own(world, judged)
    assert (without["branch"], without["landed"]) == (SILENT, SILENT), f"the premise: {without}"
    assert not (wrong := differing(beside, without)), wrong


def test_the_way_out_of_a_lost_document_looks_past_the_version_that_fails(world):
    # refs: AC-654, ADR-40.2.5, ADR-5.2
    """The default branch put the second document over the first, with no check: its file gives the first one back to
    nobody, though its last version does not read."""
    def judged(repo: Path, failing: bool) -> dict[str, object]:
        told, base = {}, world.git(repo, "rev-parse", "HEAD")
        world.git(repo, "rm", "-q", NAMED[0])
        world.git(repo, "mv", NAMED[1], NAMED[0])
        commit(world, repo)
        committed(world, repo, {"other.md": "The tip.\n", **({NAMED[0]: page("Beta", FAILS)} if failing else {})})
        for name, start in (("level", "main"), ("behind", base)):
            world.git(repo, "switch", "-q", "-C", "work", start)
            world.git(repo, "rm", "-q", NAMED[0])
            commit(world, repo)
            told[name] = answer(world, repo, *HEAD)
        return told

    without, beside = each_in_its_own(world, judged)
    assert "DEC-1" in str(without["level"]) and "git checkout main -- docs/adr/alpha.md" not in str(without["level"]), "the premise"
    assert not (wrong := differing(beside, without)), wrong


def test_an_exchange_is_refused_by_the_ledger_s_titles_where_no_version_of_a_document_reads(world):
    # refs: AC-654, ADR-40.2.5, ADR-5.2
    """The first document reads in no version since its adoption, but the Ledger holds the title it was adopted under."""
    def judged(repo: Path, failing: bool) -> dict[str, object]:
        told = {}
        for name, act in {"exchange": swapped, "one-replaced": WRONG["one-replaced"]}.items():
            on_branch(world, repo, "main", Tip(titles=FIRST), act)
            commit(world, repo)
            code, errors, _ = answer(world, repo, *HEAD)
            told[name] = code, [(each, at) for each, at, _ in errors if at != NAMED[2]]  # its own version fails: asked about
        return told

    without, beside = each_in_its_own(world, judged, lambda failing: FAILS if failing else "")
    assert without["exchange"] == (1, [("E-ENTRY-NAME", NAMED[0]), ("E-ENTRY-NAME", NAMED[1])]), "the premise"
    assert not (wrong := differing(beside, without)), wrong
