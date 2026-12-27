"""A version that a reader fails on, at the default branch's own tip or where a branch left it, met by the rule of the
names that change hands. The findings, their ways out and the changed titles are those of the history without it; where no
version of a document reads, nothing passes with no word."""

from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest

from support.coins import registries, storage, written
from support.lacking import forgotten
from support.oddfiles import FILES, HEADINGS, NODES, PARSER, REGISTRIES, ROWS, UNREADABLE, committed, failing_reader, put
from support.world import World, local_repo_with, run_bounded, write_lf

FAILS = f"\n{UNREADABLE}\n"
PLACES = {"named": ("docs/adr/alpha.md", "docs/adr/beta.md", "docs/adr/gamma.md"),
          "numbered": ("docs/adr/DEC-1.md", "docs/adr/DEC-2.md", "docs/adr/DEC-3.md")}
places = pytest.mark.parametrize("at", PLACES.values(), ids=PLACES)
FIRST, LANDED = ("Alpha", "Beta", "Gamma"), ("Omega", "Psi", "Chi")
BODIES = {"Alpha": "a", "Beta": "b", "Gamma": "c", "Omega": "a", "Psi": "b", "Chi": "c", "Newer": "d"}
"""Each title, and what tells the text of its document from every other."""
Files = dict[str, str | None]


def page(title: str, more: str = "") -> str:
    body = BODIES[title]
    return f"# {title}\n\n- The {body} first.\n- The {body} second.\n{more}"


def edited(title: str) -> str:
    return page(title, f"- The {BODIES[title]} third.\n")


def on_branch(world: World, repo: Path, at: tuple[str, ...], files: Files, titles: tuple[str, ...] = LANDED) -> None:
    """`files` put on the branch, each document that they leave alone as it was before its version that fails."""
    put_or_deleted(world, repo, {**{path: page(title) for path, title in zip(at, titles)}, **files})


def put_or_deleted(world: World, repo: Path, files: Files) -> None:
    for path, text in files.items():
        if text is None:
            (repo / path).unlink()
    put(world, repo, {path: text for path, text in files.items() if text is not None})


@dataclass(frozen=True)
class Tip:
    """Which versions fail, of the default branch's: the documents, by their places, and in how many of its last
    commits; `every`, in each there is of them, the adopted one included."""

    documents: tuple[int, ...]
    commits: int = 1
    every: bool = False
    titles: tuple[str, ...] = LANDED
    """Those of the documents since the adoption: others than the Ledger recorded, or the same."""


ALL, ONE, TWICE, EVERY = Tip((0, 1, 2)), Tip((0,)), Tip((0, 1, 2), 2), Tip((0, 1, 2), 1, every=True)
KEPT = Tip((0, 1, 2), titles=FIRST)


def main_of(world: World, at: tuple[str, ...], tip: Tip, fails: bool) -> Path:
    """Three documents adopted, then each under another title, then the commits of `tip`: with `fails` a version that no
    reader reads, else another file alone, so the two histories differ by those versions only."""
    repo = world.from_template("fails" if fails else "reads", f"unread-tip-{PLACES['named'] == at}-{tip}-{fails}".replace(" ", ""),
                               lambda builder, name: _built(builder, name, at, tip, fails))
    world.clones.append(repo)
    world.git(repo, "switch", "-q", "-c", "work")
    return repo


def _built(world: World, name: str, at: tuple[str, ...], tip: Tip, fails: bool) -> Path:
    first = FAILS if tip.every and fails else ""
    texts = {path: page(title, first) for path, title in zip(at, FIRST)}
    others = {path: text for path, text in FILES.items() if "/adr/" not in path}
    repo = local_repo_with(world, {**texts, **others}, REGISTRIES, name, adopt=at if at == PLACES["named"] else ())
    committed(world, repo, {"titles.md": "Since.\n", **{path: page(title, first) for path, title in zip(at, tip.titles)}})
    for turn in range(tip.commits):
        failing = {at[each]: page(tip.titles[each], f"{FAILS}Turn {turn}.\n") for each in tip.documents} if fails else {}
        committed(world, repo, {"other.md": f"Turn {turn}.\n", **failing})
    return repo


def answer(world: World, repo: Path, *argv: str) -> tuple[object, ...]:
    """The exit code, each error with its place and its `next:`, and each changed title, from an empty index."""
    forgotten(world, repo)
    result = world.tessr(repo, *argv, "--json")
    said = result.json()
    errors = said.get("errors") or ([said["error"]] if "error" in said else [])
    return (result.code, sorted((each["code"], each["location"], each["next"]) for each in errors),
            sorted((each["id"], each["was"], each["title"], each.get("of")) for each in said.get("retitled", ())))


def by_the_hook(world: World, repo: Path) -> tuple[int, list[str]]:
    """The exit code of the commit hook, and the head of each error it prints."""
    forgotten(world, repo)
    done = run_bounded([sys.executable, "-m", "tessr", "system", "pre-commit"], cwd=repo, env=world.env, capture_output=True,
                       encoding="utf-8")
    return done.returncode, sorted(line.split(": ", 3)[1] + line.split(": ", 3)[2] for line in (done.stdout + done.stderr).splitlines()
                                   if line.startswith("tessr: error["))


def told(world: World, repo: Path) -> bool:
    forgotten(world, repo)
    return "tessr: notice[unread]: " in world.tessr(repo, "check", "--tree", "HEAD").err


# -- documents that change hands -----------------------------------------------------------------------------------------

def lines(*pairs: tuple[int, str]) -> Files:
    return {".tessera/moves": "".join(f"relink\tDEC-{number}\t{path}\n" for number, path in pairs)}


Act = Callable[[tuple[str, ...], tuple[str, ...]], Files]
ACTS: dict[str, tuple[Act, bool]] = {
    "exchange": (lambda at, had: {at[0]: edited(had[1]), at[1]: edited(had[0])}, False),
    "round-of-three": (lambda at, had: {at[0]: edited(had[1]), at[1]: edited(had[2]), at[2]: edited(had[0])}, False),
    "one-replaced": (lambda at, had: {at[0]: edited(had[1]), at[1]: None}, False),
    "exchange-one-line": (lambda at, had: {at[0]: edited(had[1]), at[1]: edited(had[0]), **lines((1, at[1]))}, False),
    "exchange-wrong-lines": (lambda at, had: {at[0]: edited(had[1]), at[1]: edited(had[0]), **lines((1, at[2]), (2, at[0]))}, False),
    "exchange-right-lines": (lambda at, had: {at[0]: edited(had[1]), at[1]: edited(had[0]), **lines((1, at[1]), (2, at[0]))}, True),
    "each-edited-at-home": (lambda at, had: {path: edited(title) for path, title in zip(at, had)}, True),
    "one-renamed-with-its-line": (lambda at, had: {at[0]: None, "docs/adr/other.md": edited(had[0]), **lines((1, "docs/adr/other.md"))}, True),
}
"""What a branch does to the three documents, and whether nothing is wrong with it."""


def everywhere(world: World, repo: Path) -> list[tuple[object, ...]]:
    """What is said of the staged tree, by the hook, once committed, and once the branch is merged."""
    said = [answer(world, repo, "check", "--tree", "staged"), by_the_hook(world, repo)]
    world.git(repo, "commit", "-q", "--no-verify", "-m", "the branch")
    said.append(answer(world, repo, "check", "--tree", "HEAD"))
    world.git(repo, "switch", "-q", "main")
    world.git(repo, "merge", "-q", "--no-ff", "--no-verify", "-m", "merged", "work")
    return [*said, answer(world, repo, "check", "--tree", "HEAD")]


def twins(world: World, at: tuple[str, ...], tip: Tip, judged: Callable[[Path], object]) -> tuple[object, object]:
    """What `judged` says of the history without the versions of `tip`, and of the one with them, the reader failing."""
    fails = failing_reader(world, readers=(PARSER, HEADINGS, NODES, ROWS))
    fails.unlink()
    without = judged(main_of(world, at, tip, False))
    repo = main_of(world, at, tip, True)
    write_lf(fails, "RuntimeError")
    return without, judged(repo)


HISTORIES = {"named": (PLACES["named"], ALL), "numbered": (PLACES["numbered"], ALL), "titles-kept": (PLACES["named"], KEPT)}


@pytest.mark.parametrize("act, right, at, tip", [
    pytest.param(act, right, *HISTORIES[history], id=f"{name}-{history}") for name, (act, right) in ACTS.items() for history in HISTORIES
    if (name, history) != ("exchange-right-lines", "numbered")])  # no line takes a number to a file that states another
def test_documents_that_change_hands_are_judged_as_without_the_tip_s_version_that_fails(world, act, right, at, tip):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5, ADR-5.2
    without, beside = twins(world, at, tip, lambda repo: (on_branch(world, repo, at, act(at, tip.titles), tip.titles), everywhere(world, repo))[1])
    assert (without[0] == (0, [], [])) is right, f"the premise: {without}"
    assert beside == without


@places
@pytest.mark.parametrize("tip", [ONE, TWICE], ids=["one-document", "two-commits"])
@pytest.mark.parametrize("act, right", [ACTS["exchange"], ACTS["each-edited-at-home"]], ids=["exchange", "each-edited-at-home"])
def test_whichever_versions_fail_at_the_tip_an_exchange_is_judged_as_without_them(world, act, right, tip, at):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5, ADR-5.2
    without, beside = twins(world, at, tip, lambda repo: (on_branch(world, repo, at, act(at, tip.titles), tip.titles), everywhere(world, repo))[1])
    assert (without[0] == (0, [], [])) is right, f"the premise: {without}"
    assert beside == without


@places
def test_an_exchange_of_documents_of_which_no_version_reads_does_not_pass_with_no_word(world, at):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5
    fails = failing_reader(world, readers=(PARSER, HEADINGS, NODES))
    fails.unlink()
    repo = main_of(world, at, EVERY, True)
    write_lf(fails, "RuntimeError")
    on_branch(world, repo, at, ACTS["exchange"][0](at, LANDED))
    world.git(repo, "commit", "-q", "--no-verify", "-m", "the branch")
    assert answer(world, repo, "check", "--tree", "HEAD")[0] in (0, 1)
    assert told(world, repo)


# -- rows ----------------------------------------------------------------------------------------------------------------

def rows(*titles: str, more: str = "") -> str:
    return written(KIND, [(number, title, f"Of {title}.") for number, title in enumerate(titles, 1)]) + more


KIND = "table"
ROWS_ACTS = {"exchange": ("Psi", "Omega"), "one-replaced": ("Psi",), "each-at-home": ("Omega", "Psi"), "one-new-title": ("Omega", "Newer")}


@pytest.mark.parametrize("titles", ROWS_ACTS.values(), ids=ROWS_ACTS)
def test_rows_that_change_hands_are_judged_as_without_the_tip_s_version_that_fails(world, titles):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5, AC-648, AC-649
    fails = failing_reader(world, readers=(PARSER, HEADINGS, NODES, ROWS))
    fails.unlink()
    path, said = storage(KIND), []
    for name in ("without", "with"):
        repo = local_repo_with(world, {path: rows("Alpha", "Beta")}, registries(KIND), name, adopt=(path,))
        committed(world, repo, {path: rows("Omega", "Psi")})
        committed(world, repo, {"other.md": "Another.\n", **({path: rows("Omega", "Psi", more=FAILS)} if name == "with" else {})})
        world.git(repo, "switch", "-q", "-c", "work")
        if name == "with":
            write_lf(fails, "RuntimeError")
        text = rows(*titles) if titles != ROWS_ACTS["each-at-home"] else rows(*titles).replace("Of Omega", "More of Omega")
        put(world, repo, {path: text})
        said.append(everywhere(world, repo))
    assert said[1] == said[0]


# -- each reader of the tip, and of where the branch left it ----------------------------------------------------------------

FACES: dict[str, Callable[[tuple[str, ...]], Files]] = {
    "another-s-title": lambda at: {at[0]: page("Psi", "- A line of its own.\n").replace("The b", "The a")},
    "a-new-title": lambda at: {at[0]: page("Newer").replace("The d", "The a")},
    "a-file-with-its-title-beside-another-text": lambda at: {at[0]: page("Newer"), "docs/adr/third.md": edited("Omega")},
    "its-text-beside-another-text": lambda at: {at[0]: page("Newer"), "docs/adr/third.md": page("Omega")},
    "gone": lambda at: {at[0]: None},
    "gone-and-a-file-of-its-title": lambda at: {at[0]: None, "docs/adr/third.md": edited("Omega")},
    "gone-and-a-file-of-another-title": lambda at: {at[0]: None, "docs/adr/third.md": edited("Newer")},
    "a-shift-to-a-new-name": lambda at: {at[0]: edited("Psi"), at[1]: None, "docs/adr/third.md": edited("Omega")},
    "a-copy-beside-it": lambda at: {"docs/adr/third.md": page("Omega")},
}
"""What a branch does, so that another part of the rule asks for the text or the title that the default branch has."""
READS = (("check", "--tree", "staged"), ("resolve", "DEC-1"), ("adopt", "docs/adr", "--plan"), ("relink", "DEC-1", "docs/adr/third.md", "--now"))


@pytest.mark.parametrize("left", [False, True], ids=["at-the-tip", "where-the-branch-left"])
@pytest.mark.parametrize("face", FACES.values(), ids=FACES)
def test_each_reader_of_the_default_branch_answers_as_without_a_version_that_fails(world, face, left):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5, ADR-5.2
    """Where the branch left it, the default branch went on: its tip reads again, one of its documents under another name."""
    at = PLACES["named"]

    def judged(repo: Path) -> list[tuple[object, ...]]:
        if left:
            world.git(repo, "switch", "-q", "main")
            committed(world, repo, {**{path: page(title) for path, title in zip(at, LANDED)}, "main.md": "On main.\n"})
            world.git(repo, "mv", at[2], "docs/adr/moved.md")
            world.git(repo, "commit", "-q", "--no-verify", "-m", "main gives a document another name")
            world.git(repo, "switch", "-q", "work")
        on_branch(world, repo, at, face(at))
        return [answer(world, repo, *argv) for argv in READS]

    without, beside = twins(world, at, ALL, judged)
    assert beside == without


@pytest.mark.parametrize("synced", [False, True], ids=["landed", "recorded"])
@pytest.mark.parametrize("face", [lambda at: {}, lambda at: {at[0]: edited("Omega")}, lambda at: {"docs/adr/third.md": edited("Psi")}],
                         ids=["untouched", "edited", "a-copy"])
def test_a_branch_left_at_a_version_that_fails_is_told_that_names_changed_hands_since(world, face, synced):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5, ADR-5.2
    at = PLACES["named"]

    def judged(repo: Path) -> list[tuple[object, ...]]:
        world.git(repo, "switch", "-q", "main")
        committed(world, repo, {**{path: page(title) for path, title in zip(at, LANDED)}, "main.md": "On main.\n"})
        committed(world, repo, {at[0]: page("Psi"), at[1]: page("Omega"), **lines((1, at[1]), (2, at[0]))})
        if synced:
            done = world.tessr(repo, "sync")
            assert done.code == 0, done
            world.git(repo, "checkout", "-q", "--", ".")
        world.git(repo, "switch", "-q", "work")
        on_branch(world, repo, at, face(at))
        return [answer(world, repo, *argv) for argv in (("check", "--tree", "staged"), ("resolve", "DEC-1"), ("check",))]

    without, beside = twins(world, at, ALL, judged)
    assert beside == without
