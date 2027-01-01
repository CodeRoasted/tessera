"""A new storage path moves an Entry's place, and never gives its number to another document (ADR-5.2): over every small
case of what stands at the place, at the one it left and beside both, in one commit or in two, with the old folder
excluded and without. The scenes after it land the way out, and read what `sync` records.

One repository holds a Registry per case, so one `tessr check` judges a batch."""

from __future__ import annotations

import itertools
import string
from typing import NamedTuple

import pytest

from support.pull_request import WAYS, Branch
from support.world import World, local_repo_with, write_lf
from tessr.config.config import SCHEMA_VERSION
from tessr.engine.service import Service

OWN, EDITED, RETITLED, OTHER, ALIKE = "own", "edited", "retitled", "other", "alike"
TEXTS = {OWN: "# Alpha\n\none\n", EDITED: "# Alpha\n\ntwo\n", RETITLED: "# Beta\n\none\n",
         OTHER: "# Other\n\nanother document\n", ALIKE: "# Alpha\n\nanother document\n"}
"""The Entry's document as `main` holds it, edited, and under another title; another document, and one of the same title."""
CONTENTS = (None, *TEXTS)
KEPT = (OWN, EDITED, ALIKE)
"""What is the Entry's at a place that it did not have: its text or its title says so."""
ORDERS = ("one commit", "the file first", "the path first")
WIDTH = 48


class Case(NamedTuple):
    main: str | None
    """What `main` holds at `a.md`, the place that the new path gives."""
    here: str | None
    """What the branch holds there."""
    left: str | None
    """What the branch holds at `dec/a.md`, where the Entry's document stood."""
    beside: str | None
    """What the branch holds at `dec/b.md`."""


CASES = [Case(*each) for each in itertools.product((None, OTHER), CONTENTS, (None, OWN, EDITED, OTHER), (None, OWN))]


def expected(case: Case) -> tuple[str, str | None]:
    """The rule, by the words of the record: the verdict, and the file that the number leads to."""
    if case.here is not None:
        return ("bound", "a.md") if case.here in KEPT else ("refused", "dec/a.md")
    if case.left is not None:
        return "bound", "dec/a.md"
    return ("bound", "dec/b.md") if case.beside == OWN else ("unbound", None)


def agrees(found: tuple[str, str | None, str], case: Case) -> bool:
    """Whether `found` is the rule's. Beside a refusal, the number leads to the Entry's document where it still stands as
    granted; where it does not, all that is asked is that it does not lead to the file refused."""
    verdict, path = expected(case)
    return found[0] == verdict and (found[1] == path if verdict != "refused" or case.left == OWN else found[1] != "a.md")


class Moved:
    """One Registry per case, `c<key>`: declared at `docs/<key>/dec`, its Entry 1 recorded there as `a.md`."""

    def __init__(self, world: World):
        keys = ["".join(pair) for pair in itertools.product(string.ascii_lowercase, repeat=2)][:WIDTH]
        self.world, self.keys = world, keys
        self.repo = local_repo_with(world, {f"docs/{key}/dec/a.md": TEXTS[OWN] for key in keys},
                                    registries=self.declared({key: "dec" for key in keys}), name="moved")
        self.service.adopt([f"docs/{key}/dec/a.md" for key in keys], False)
        if world.git(self.repo, "status", "--porcelain"):
            world.commit_all(self.repo, "what the adoption writes")
        self.start = world.git(self.repo, "rev-parse", "main")

    @property
    def service(self) -> Service:
        service = Service(self.repo)
        service.begin_operation()
        return service

    def declared(self, folders: dict[str, str], excluded: bool = False) -> str:
        return 'schema = 15\n\n[project]\nname = "moved"\n' + "".join(
            f'\n[registries.c{key}]\nprefix = "C{key.upper()}"\ntitle = "Documents {key}"\ncounter_start = 1\n\n'
            f'[registries.c{key}.storage]\nkind = "directory"\npath = "docs/{key}{"/" + folder if folder else ""}"\n'
            + ('exclude = ["dec/**"]\n' if excluded else "") for key, folder in folders.items())

    def put(self, files: dict[str, str | None]) -> None:
        for path, content in files.items():
            if content is None:
                (self.repo / path).unlink(missing_ok=True)
            else:
                write_lf(self.repo / path, TEXTS[content])

    def save(self) -> None:
        self.world.git(self.repo, "add", "-A")
        self.world.git(self.repo, "commit", "-q", "--allow-empty", "-m", "a change")

    def play(self, batch: dict[str, Case], order: str, excluded: bool) -> None:
        git = self.world.git
        git(self.repo, "checkout", "-q", "-f", "-B", "main", self.start)
        self.put({f"docs/{key}/a.md": case.main for key, case in batch.items()})
        self.save()
        git(self.repo, "checkout", "-q", "-B", "work")
        files = {f"docs/{key}/{name}": content for key, case in batch.items()
                 for name, content in (("a.md", case.here), ("dec/a.md", case.left), ("dec/b.md", case.beside))}

        def move() -> None:
            (self.repo / "docs").mkdir(exist_ok=True)
            self.world.write_config(self.repo, self.declared({key: "" for key in self.keys}, excluded), remote="")

        for step in {"one commit": [lambda: (move(), self.put(files))], "the file first": [lambda: self.put(files), move],
                     "the path first": [move, lambda: self.put(files)]}[order]:
            for key in batch:
                (self.repo / f"docs/{key}/dec").mkdir(parents=True, exist_ok=True)
            step()
            self.save()

    def found(self, batch: dict[str, Case]) -> dict[str, tuple[str, str | None, str]]:
        """For each Registry, its verdict, the file that its number leads to, and the `next:` of the refusal."""
        service = self.service
        errors = {error["location"]: error for error in service.check("HEAD", False, None)["errors"]
                  if error["code"] == "E-ENTRY-UNREGISTERED" and "is another document" in error["message"]}
        places = {node["address"]: node["path"] for node in service.graph("HEAD")["nodes"] if node["address"].endswith("-1")}
        out = {}
        for key in batch:
            error, path = errors.get(f"docs/{key}/a.md"), places.get(f"C{key.upper()}-1")
            out[key] = ("refused" if error else "bound" if path else "unbound",
                        path and path.removeprefix(f"docs/{key}/"), error["next"] if error else "")
        return out


def batches() -> list[list[Case]]:
    return [CASES[at::-(-len(CASES) // WIDTH)] for at in range(-(-len(CASES) // WIDTH))]


@pytest.mark.parametrize("order, excluded", [*((order, False) for order in ORDERS), ("the path first", True)],
                         ids=[*ORDERS, "the path first, the old folder excluded"])
def test_a_moved_storage_gives_no_number_to_another_document(world, order, excluded):
    # refs: AC-draft-2b4b1f-4, ADR-5.2
    moved, wrong, seen = Moved(world), [], set()
    for contents in batches():
        batch = dict(zip(moved.keys, contents))
        moved.play(batch, order, excluded)
        found = moved.found(batch)
        wrong += [f"{case}: {found[key][:2]} in place of {expected(case)}"
                  for key, case in batch.items() if not agrees(found[key], case)]
        seen |= {verdict for verdict, _, _ in found.values()}
        # The way out of each refusal, done by its words, leaves none refused and none on another document.
        renamed = {key: case._replace(here=None) for key, case in batch.items() if found[key][0] == "refused"}
        for key in renamed:
            was = f"docs/{key}/a.md"
            if f"git mv {was} docs/{key}/<" not in found[key][2]:
                wrong.append(f"{batch[key]}: no way out in {found[key][2]!r}")
            moved.world.git(moved.repo, "mv", was, f"docs/{key}/another.md")
        moved.save()
        wrong += [f"{batch[key]}, once renamed: {after[:2]} in place of {expected(case)}" for key, after in
                  (moved.found(renamed) if renamed else {}).items() for case in [renamed[key]] if not agrees(after, case)]
    assert not wrong, f"{len(wrong)} of {len(CASES)} cases\n" + "\n".join(wrong[:12])
    assert seen == {"bound", "refused", "unbound"}


# -- the refusal, its way out and the landing, on one Entry with a remote and the hook -----------------------------------

ALPHA = f"""schema = {SCHEMA_VERSION}

[project]
name = "places"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""
UP = ALPHA.replace('"docs/dec"', '"docs"')
WAS, PLACE, ELSEWHERE = "docs/dec/a.md", "docs/a.md", "docs/z.md"


def leads_to(work: Branch, tree: str = "worktree") -> str:
    return next(line.split("\t")[1].partition(":")[0] for line in work.run("resolve", "DEC-1", "--tree", tree).splitlines()
                if line.startswith("DEC-1\t"))


@pytest.mark.parametrize("way", WAYS)
@pytest.mark.parametrize("came, exclude", (("on main", ""), ("one commit after", 'exclude = ["dec/**"]\n')),
                         ids=("on main", "after, its folder excluded"))
def test_the_other_document_is_renamed_as_printed_and_the_entry_lands_where_it_was(world, came, exclude, way):
    # refs: AC-draft-2b4b1f-4, ADR-5.2
    work = Branch(world, ALPHA, {WAS: TEXTS[OWN], **({PLACE: TEXTS[OTHER]} if came == "on main" else {})}, (WAS,))
    work.configure(UP + exclude)
    if came != "on main":
        assert work.commit()[0] == 0
        work.put({PLACE: TEXTS[OTHER]})
    found = work.check()
    assert found.errors == [("E-ENTRY-UNREGISTERED", PLACE)], found.said
    assert found.answer["errors"][0]["message"].startswith('DEC-1 is "Alpha" on origin/main, and the file added at its place is '
                                                           "another document")
    assert found.next_of(PLACE) == f"git mv {PLACE} docs/<another name>.md"
    code, said = work.commit()
    assert code != 0 and f"error[E-ENTRY-UNREGISTERED]: {PLACE}" in said, said
    assert leads_to(work) == WAS
    work.git("mv", PLACE, ELSEWHERE)
    done = work.check()
    assert (done.code, done.errors, [each["path"] for each in done.answer["unregistered"]]) == (0, [], [ELSEWHERE]), done.said
    assert (work.commit()[0], leads_to(work), work.check("HEAD").code) == (0, WAS, 0)
    work.land(way)
    assert (work.check("default").code, leads_to(work, "default")) == (0, WAS)
    work.run("sync")
    assert (work.check("default").code, leads_to(work, "default")) == (0, WAS)


@pytest.mark.parametrize("held", (False, True), ids=("new at the place", "on main"))
def test_a_relink_is_offered_only_where_the_document_is_gone_and_the_file_at_the_place_is_new(world, held):
    # refs: AC-draft-2b4b1f-4, ADR-5.2
    work = Branch(world, ALPHA, {WAS: TEXTS[OWN], **({PLACE: TEXTS[OTHER]} if held else {})}, (WAS,))
    line = work.configure(UP).put({WAS: None, PLACE: TEXTS[OTHER]}).check().next_of(PLACE)
    assert f"git mv {PLACE} docs/<another name>.md" in line
    assert (f"tessr relink DEC-1 {PLACE}" in line) is not held, line


@pytest.mark.parametrize("landed", ("the document gone", "the new path, then the document gone"))
def test_another_document_where_the_lost_one_stood_gets_no_number(world, landed):
    # refs: AC-draft-2b4b1f-4, ADR-5.2
    """`main` lost the Entry's document. A later file at the path where it stood is refused under the same path
    (`E-ENTRY-UNREGISTERED`), and a new storage path in the same commit, or landed before, hides nothing of it."""
    work = Branch(world, ALPHA, {WAS: TEXTS[OWN]}, (WAS,))
    if landed != "the document gone":
        work.configure(UP).past_the_hook()
        work.land()
        work.branch()
    work.put({WAS: None}).past_the_hook()
    work.land()
    work.branch()
    found = work.configure(UP).put({WAS: TEXTS[OTHER]}).check()
    assert found.code == 1 and found.errors, found.said
    assert WAS not in world.tessr(work.repo, "resolve", "DEC-1").out


@pytest.mark.parametrize("text", (OWN, EDITED))
def test_the_document_moved_over_another_keeps_its_number(world, text):
    # refs: AC-draft-2b4b1f-4, ADR-5.2
    work = Branch(world, ALPHA, {WAS: TEXTS[OWN], PLACE: TEXTS[OTHER]}, (WAS,))
    work.git("mv", "-f", WAS, PLACE)
    assert work.configure(UP).put({PLACE: TEXTS[text]}).check().errors == []
    assert (work.commit()[0], leads_to(work)) == (0, PLACE)
    assert TEXTS[text].splitlines()[-1] in work.run("brief", "DEC-1")


@pytest.mark.parametrize("first", ("the title", "the path"))
def test_a_document_under_the_title_that_landed_last_is_the_entrys_at_its_new_place(world, first):
    # refs: AC-draft-2b4b1f-4, ADR-5.2
    """The document is retitled and its storage moves, in two landings: whichever comes first, the number follows it."""
    work = Branch(world, ALPHA, {WAS: TEXTS[OWN]}, (WAS,))

    def moved(text: str) -> None:
        work.git("mv", WAS, PLACE)
        work.configure(UP).put({PLACE: text})

    later = TEXTS[RETITLED] + "\nA line more.\n"
    steps = [lambda: work.put({WAS: TEXTS[RETITLED]}), lambda: moved(later)] if first == "the title" else \
        [lambda: moved(TEXTS[OWN]), lambda: work.put({PLACE: later})]
    for step in steps:
        step()
        found = work.check()
        assert (found.code, found.errors) == (0, []), found.said
        assert work.commit()[0] == 0
        work.land()
        work.branch()
    assert leads_to(work) == PLACE


def test_a_path_that_comes_back_gives_no_number_to_what_took_the_first_place(world):
    # refs: AC-draft-2b4b1f-4, ADR-5.2
    """The new path's place held the Entry's own document once, before an earlier move: that says nothing of the file there."""
    work = Branch(world, UP, {PLACE: TEXTS[OWN]}, (PLACE,))
    (work.repo / WAS).parent.mkdir()
    work.git("mv", PLACE, WAS)
    assert work.configure(ALPHA).commit()[0] == 0
    work.land()
    work.branch()
    found = work.configure(UP).put({PLACE: TEXTS[OTHER]}).check()
    assert found.errors == [("E-ENTRY-UNREGISTERED", PLACE)], found.said
    assert leads_to(work) == WAS


def test_a_path_that_holds_neither_place_leaves_the_entry_unbound(world):
    # refs: AC-draft-2b4b1f-4
    work = Branch(world, ALPHA, {WAS: TEXTS[OWN]}, (WAS,))
    assert work.configure(UP).check().errors == [] and leads_to(work) == WAS
    assert [code for code, _ in work.configure(ALPHA.replace("docs/dec", "docs/other")).check().errors] == ["E-ENTRY-UNBOUND"]
