"""A new storage path moves an Entry's place, and never gives its number to another document (ADR-5.2): over every small
case of what stands at the place, at the one it left and beside both, in one commit or in two, with the old folder
excluded and without. The scenes after it land the way out, and read what `sync` records.

One repository holds a Registry per case, so one `tessr check` judges a batch."""

from __future__ import annotations

import itertools
import string
from typing import NamedTuple

import pytest

from support.world import World, local_repo_with, write_lf
from tessr.engine.service import Service

OWN, EDITED, RETITLED, OTHER, ALIKE = "own", "edited", "retitled", "other", "alike"
TEXTS = {OWN: "# Alpha\n\none\n", EDITED: "# Alpha\n\ntwo\n", RETITLED: "# Beta\n\none\n",
         OTHER: "# Other\n\nanother document\n", ALIKE: "# Alpha\n\nanother document\n"}
"""The Entry's document as `main` holds it, edited, and under another title; another document, and one of the same title."""
CONTENTS = (None, *TEXTS)
KEPT = (OWN, EDITED, ALIKE)
"""What is the Entry's at a place that it did not have: its text or its title says so."""
ORDERS = ("one commit", "the file first", "the path first")
WIDTH = 54


class Case(NamedTuple):
    main: str | None
    """What `main` holds at `a.md`, the place that the new path gives."""
    here: str | None
    """What the branch holds there."""
    left: str | None
    """What the branch holds at `dec/a.md`, where the Entry's document stood."""
    beside: str | None
    """What the branch holds at `dec/b.md`."""


CASES = [Case(*each) for each in itertools.product((None, OTHER, ALIKE), CONTENTS, CONTENTS, (None, OWN))]


def expected(case: Case) -> tuple[str, str | None]:
    """The rule, by the words of the record: the verdict, and the file that the number leads to."""
    if case.here is not None:
        return ("bound", "a.md") if case.here in KEPT else ("refused", None)
    if case.left is not None:
        return "bound", "dec/a.md"
    return ("bound", "dec/b.md") if case.beside == OWN else ("unbound", None)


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


@pytest.mark.parametrize("excluded", (False, True), ids=("kept", "excluded"))
@pytest.mark.parametrize("order", ORDERS)
def test_a_moved_storage_gives_no_number_to_another_document(world, order, excluded):
    # refs: AC-draft-2b4b1f-4, ADR-5.2
    moved, wrong, seen = Moved(world), [], set()
    for contents in batches():
        batch = dict(zip(moved.keys, contents))
        moved.play(batch, order, excluded)
        found = moved.found(batch)
        wrong += [f"{case}: {found[key][:2]} in place of {expected(case)}"
                  for key, case in batch.items() if found[key][:2] != expected(case)]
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
                  (moved.found(renamed) if renamed else {}).items() for case in [renamed[key]] if after[:2] != expected(case)]
    assert not wrong, f"{len(wrong)} of {len(CASES)} cases\n" + "\n".join(wrong[:12])
    assert seen == {"bound", "refused", "unbound"}
