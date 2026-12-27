"""Histories drawn at random in which documents change hands, are deleted and stand where another stood, landed by commits,
merges and squashes, with a version that no reader reads at the default branch's tip, where the branch left it, in the
middle, or on a branch that was merged. `check` of the branch, and of its landing, answers as in the same history without
that version, or, where git's own proof of a move meets the text, as where the version reads. A document that no version
reads at its place is judged as where it reads.

One repository holds every history, written by `git fast-import`, and one engine answers. A failure says the seed, the
number of the history, and its steps."""

from __future__ import annotations

import os
import random
from copy import deepcopy
from dataclasses import dataclass, field
from itertools import count as counted

import pytest

from support.oddfiles import FILES, HEADINGS, NODES, PARSER, REGISTRIES, ROWS, UNREADABLE, committed, failing_reader
from support.world import World, local_repo_with, run_bounded, write_lf

PLACES = {"named": [f"docs/adr/{name}.md" for name in ("alpha", "beta", "gamma", "delta")],
          "numbered": [f"docs/adr/DEC-{number}.md" for number in (1, 2, 3, 4)]}
FREE = "docs/adr/free.md"
MOVES = ".tessera/moves"
ENDS = {"fails": f"\n{UNREADABLE}\n", "reads": "\nA text that reads.\n"}
Document = tuple[int, str, tuple[str, ...]]
"""Its number, its title and its items."""


def text_of(document: Document) -> str:
    _, title, items = document
    return f"# {title}\n\n" + "".join(f"- {item}.\n" for item in items)


@dataclass
class State:
    """The documents by their paths, and the `relink` lines by their numbers."""

    files: dict[str, Document]
    lines: dict[int, str] = field(default_factory=dict)


@dataclass
class Commit:
    """A commit: its parents, by their places in the history, what it holds, and the paths whose version is the one judged."""

    parents: tuple[int, ...]
    state: State
    odd: set[str] = field(default_factory=set)


class Drawn:
    """One history: `main` and `work`, the places of their tips; `landing`, that of the branch's landing, None where the
    default branch went on since; `alone`, whether a judged version comes where no file stood."""

    def __init__(self, draw: random.Random, places: list[str], start: State, fourth: Document | None):
        self.draw, self.places, self.fourth = draw, places, fourth
        self.words = (f"w{number}" for number in counted())
        self.commits, self.steps = [Commit((), deepcopy(start))], []
        self.landings = [0]
        for _ in range(draw.randint(2, 4)):
            self._lands()
        fork = draw.choice(self.landings[-2:]) if draw.random() < 0.4 else self.landings[-1]
        self.main, self.work = self.landings[-1], fork
        for _ in range(draw.randint(1, 2)):
            self.work = self._commit((self.work,), "work")
        self.landing = None if fork != self.main else self._add((self.main, self.work), self.commits[self.work].state, "the landing")
        self.alone = self._fails(fork)

    def _add(self, parents: tuple[int, ...], state: State, said: str) -> int:
        self.commits.append(Commit(parents, deepcopy(state)))
        self.steps.append(f"{len(self.commits) - 1} on {parents}: {said}")
        return len(self.commits) - 1

    def _commit(self, parents: tuple[int, ...], where: str) -> int:
        state = deepcopy(self.commits[parents[0]].state)
        return self._add(parents, state, f"{where}: {self._act(state)}")

    def _lands(self) -> None:
        """One more landing on the default branch: a commit, a merge or a squash of a branch of one commit or two."""
        how, tip = self.draw.choice(("commit", "merge", "merge", "squash")), self.landings[-1]
        if how == "commit":
            self.landings.append(self._commit((tip,), "main"))
            return
        topic = tip
        for _ in range(self.draw.randint(1, 2)):
            topic = self._commit((topic,), "topic")
        parents = (tip, topic) if how == "merge" else (tip,)
        self.landings.append(self._add(parents, self.commits[topic].state, how))

    def _act(self, state: State) -> str:
        """One act on `state`, said in a few words."""
        draw, files, paths = self.draw, state.files, sorted(state.files)
        act = draw.choices(("exchange", "edit", "title", "rename", "delete", "over", "again", "nothing"), (6, 4, 2, 2, 3, 2, 4, 1))[0]
        if act == "again" and self.fourth is not None and self.places[0] not in files \
                and self.fourth[0] not in {document[0] for document in files.values()}:
            number, title, items = self.fourth
            edited = draw.random() < 0.5
            files[self.places[0]] = number, title, (*items, *([next(self.words)] if edited else []))
            return f"DEC-{number} at {self.places[0]}{', edited' if edited else ''}"
        if act == "exchange" and len(paths) > 1:
            one, two = draw.sample(paths, 2)
            files[one], files[two] = files[two], files[one]
            lined = draw.random() < 0.5
            for path in (one, two) if lined else ():
                state.lines[files[path][0]] = path
            edited = draw.random() < 0.5
            for path in (one, two) if edited else ():
                files[path] = self._edited(files[path])
            return f"exchange of {one} and {two}{', lined' if lined else ''}{', edited' if edited else ''}"
        if act == "rename" and FREE not in files and paths:
            path = draw.choice(paths)
            files[FREE] = files.pop(path)
            return f"{path} renamed {FREE}"
        if act == "over" and len(paths) > 1:
            one, two = draw.sample(paths, 2)
            files[two] = files.pop(one)
            return f"{one} renamed over {two}"
        if act == "delete" and len(paths) > 1:
            path = self.places[0] if self.places[0] in paths and draw.random() < 0.5 else draw.choice(paths)
            del files[path]
            return f"{path} deleted"
        if act in ("edit", "title") and paths:
            path = draw.choice(paths)
            number, _, items = files[path]
            files[path] = self._edited(files[path]) if act == "edit" else (number, next(self.words).title(), items)
            return f"{path}: {'a line more' if act == 'edit' else 'another title'}"
        return "another file"

    def _edited(self, document: Document) -> Document:
        number, title, items = document
        return number, title, (*items, next(self.words))

    def _fails(self, fork: int) -> bool:
        """The versions judged, drawn; whether one comes where no file stood, so that none before it reads there."""
        where = self.draw.choice(("the tip", "where the branch left", "the middle", "a merged branch", "the last two"))
        topics = [each.parents[1] for each in self.commits if len(each.parents) == 2 and self.commits.index(each) != self.landing]
        at = {"the tip": [self.main], "where the branch left": [fork], "the middle": [self.draw.choice(self.landings[1:])],
              "a merged branch": topics[-1:] or [self.main], "the last two": self.landings[-2:]}[where]
        if where == "a merged branch" and self.draw.random() < 0.5:  # it came to the default branch by that merge
            at = [*at, *(place for place, each in enumerate(self.commits) if each.parents[1:] == tuple(at) and place != self.landing)]
        at = [place for place in at if place]
        held = sorted(self.commits[at[-1]].state.files) if at else []
        path = self.draw.choice(held) if held else None
        used = self.places[0]  # where DEC-4 stands after DEC-1: twice as often as another
        if self.fourth is not None and used in held and self.draw.random() < 0.5:
            path = used
        alone = False
        for place in sorted(at):
            commit = self.commits[place]
            if path in commit.state.files:
                before = self.commits[commit.parents[0]]
                alone |= path not in before.state.files
                commit.odd.add(path)
        self.steps.append(f"judged: {path} at {where}, {at}{', the first there' if alone else ''}")
        return alone

    def written(self, kind: str) -> list[dict[str, str]]:
        """What each commit holds: the versions judged as `kind` ends them, or, `without` them, as the parent has them."""
        out: list[dict[str, str]] = []
        for commit in self.commits:
            now = {path: text_of(document) for path, document in commit.state.files.items()}
            for path in commit.odd:
                if kind != "without":
                    now[path] += ENDS[kind]
                elif path in (before := out[commit.parents[-1]]):
                    now[path] = before[path]
                else:
                    del now[path]
            if commit.state.lines:
                now[MOVES] = "".join(f"relink\tDEC-{number}\t{path}\n" for number, path in sorted(commit.state.lines.items()))
            out.append(now)
        return out


class Repository:
    """The base that every history starts from, adopted, and the engine that judges them."""

    def __init__(self, world: World, place: str):
        self.world, self.marks = world, counted(1)
        fails = failing_reader(world, readers=(PARSER, HEADINGS, NODES, ROWS))
        fails.unlink()
        paths = PLACES[place]
        documents = [(number, title, (f"{title.lower()} one", f"{title.lower()} two"))
                     for number, title in enumerate(("Alpha", "Beta", "Gamma"), 1)]
        others = {path: text for path, text in FILES.items() if "/adr/" not in path}
        self.repo = local_repo_with(world, {**{path: text_of(document) for path, document in zip(paths, documents)}, **others},
                                    REGISTRIES, adopt=tuple(paths[:3]) if place == "named" else ())
        self.start = State(dict(zip(paths, documents)))
        self.fourth = None
        if place == "named":
            self._place_used_again(paths)
        write_lf(fails, "RuntimeError")
        self.base = world.git(self.repo, "rev-parse", "main")
        world.git(self.repo, "switch", "-q", "--detach")

    def _place_used_again(self, paths: list[str]) -> None:
        """DEC-1 goes to the last path, recorded there; DEC-4 is given at the first on a branch that has not landed."""
        self.world.git(self.repo, "mv", paths[0], paths[3])
        self.world.git(self.repo, "commit", "-q", "--no-verify", "-m", "the first moves")
        assert self.world.tessr(self.repo, "sync").code == 0
        self.start.files[paths[3]] = self.start.files.pop(paths[0])
        self.fourth = 4, "Newer", ("newer one", "newer two")
        self.world.git(self.repo, "switch", "-q", "-c", "unlanded")
        committed(self.world, self.repo, {paths[0]: text_of(self.fourth)})
        given = self.world.tessr(self.repo, "adopt", paths[0])
        assert given.code == 0 and "DEC-4" in given.out, given
        self.world.git(self.repo, "switch", "-q", "main")

    def written(self, drawn: Drawn, kind: str) -> dict[int, str]:
        """Each commit of `drawn` as `kind` ends its versions, by its place."""
        held, stream, marks = drawn.written(kind), [], {}
        for place, commit in enumerate(drawn.commits[1:], 1):
            marks[place] = next(self.marks)
            names = [self.base if parent == 0 else f":{marks[parent]}" for parent in commit.parents]
            before = held[commit.parents[0]]
            stream += [f"commit refs/drawn/{marks[place]}\nmark :{marks[place]}\nauthor T <t@example.invalid> {1767312000 + place * 60} +0000\n"
                       f"committer T <t@example.invalid> {1767312000 + place * 60} +0000\ndata 2\nx\nfrom {names[0]}\n",
                       *(f"merge {name}\n" for name in names[1:]), *(f"D {path}\n" for path in before.keys() - held[place].keys())]
            for path, text in {**held[place], "other.md": f"Commit {place}.\n"}.items():
                stream.append(f"M 100644 inline {path}\ndata {len(text.encode())}\n{text}\n")
        told = self.world.root / "marks"
        done = run_bounded(["git", "fast-import", "--quiet", "--force", f"--export-marks={told}"], cwd=self.repo, env=self.world.env,
                           input="".join(stream).encode(), capture_output=True)
        assert done.returncode == 0, done.stderr.decode()
        named = dict(line.split() for line in told.read_text("ascii").splitlines())
        return {0: self.base, **{place: named[f":{mark}"] for place, mark in marks.items()}}

    def answers(self, drawn: Drawn, kind: str) -> list[object]:
        """What `check` says of the branch, then of its landing: the exit code, each error and each title that changed."""
        commits, out = self.written(drawn, kind), []
        for main, judged in ((drawn.main, drawn.work), *([(drawn.landing, drawn.landing)] if drawn.landing is not None else [])):
            self.world.git(self.repo, "update-ref", "refs/heads/main", commits[main])
            result = self.world.tessr(self.repo, "check", "--tree", commits[judged], "--json")
            said = result.json()
            errors = said.get("errors") or ([said["error"]] if "error" in said else [])
            out.append((result.code, sorted((each["code"], each["location"]) for each in errors),
                        sorted((each["id"], each["title"]) for each in said.get("retitled", ()))))
        return out


def wrong(repository: Repository, drawn: Drawn) -> str:
    """How the answers beside the versions that fail differ from what they should be; nothing where they do not."""
    beside = repository.answers(drawn, "fails")
    without = repository.answers(drawn, "without") if not drawn.alone else None
    if beside == without:
        return ""
    reads = repository.answers(drawn, "reads")
    allowed = [{str(each) for each in pair} for pair in zip(reads, without or reads)]
    if all(str(each) in either for each, either in zip(beside, allowed)):
        return ""
    return f"beside:  {beside}\nwithout: {without}\nreads:   {reads}"


SEEDS = [("named", 2), ("named", 10), ("numbered", 2)]
HISTORIES = int(os.environ.get("TESSR_TEST_DRAWN_HISTORIES", "12"))


@pytest.mark.parametrize("place, seed", SEEDS)
def test_histories_drawn_at_random_are_judged_as_without_their_version_that_fails(world, place, seed):
    # refs: AC-draft-32c1f8-5, ADR-draft-32c1f8-13.2.5, ADR-5.2
    repository = Repository(world, place)
    found = []
    for number in range(HISTORIES):
        drawn = Drawn(random.Random(f"{place} {seed} {number}"), PLACES[place], repository.start, repository.fourth)
        if told := wrong(repository, drawn):
            found.append(f"{place}, seed {seed}, history {number}:\n" + "\n".join(drawn.steps) + f"\n{told}")
    assert not found, f"{len(found)} of {HISTORIES}\n\n" + "\n\n".join(found[:4])
