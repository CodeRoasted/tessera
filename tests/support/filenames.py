"""The words and the author of the tests on file names (ADR-5.2, *A file name that an Entry has had is never given to another
Entry*), over the repository of `support.exchanged`: the line that each row of the table gives, and an author who answers
what `check` asks as it is, until it asks no more."""

from __future__ import annotations

import re
from collections.abc import Callable

from support.asked import exclusion, no_record
from support.exchanged import MOVES, SUBJECTS, Names, at, item_of, relink, title_of
from support.world import write_lf

UNBOUND, UNREGISTERED, NAME, LINE = "E-ENTRY-UNBOUND", "E-ENTRY-UNREGISTERED", "E-ENTRY-NAME", "E-MOVES-LINE"
A_NEW_NAME = "<a new name>"


def name_line(name: str) -> str:
    """The third row: a page at a name that an Entry has had."""
    return f"if it is a record of adr: rename it to {A_NEW_NAME}; if it is not: {exclusion('adr', item_of(name))}"


def choice(name: str, to: str = A_NEW_NAME) -> str:
    """The first row: the document of one Entry at the name of another."""
    return f"if {at(name)} was renamed: rename it to {to}; if its text was written there: give it a title of its own"


def question(number: int, name: str, new: str, first: str = "") -> str:
    """The second row: `new` is what the file lacks to be a new document, `first` what its relink waits for."""
    act = f"rename {at(name)} to {A_NEW_NAME}, then: tessr relink DEC-{number} {A_NEW_NAME}" if first else relink(number, name)
    return f"if it is DEC-{number}: {act}; if it is a new document: {new}{no_record('adr', item_of(name))}"


RENAME = f"rename it to {A_NEW_NAME}"
TITLE_AND_NAME = f"give it a title of its own, and {RENAME}"


def title(name: str) -> str:
    return f"give it a title of its own, then: tessr adopt {at(name)} --plan"


def asked(number: int, held: str | None, title_was: str | None = None) -> str:
    """The message of the second row; `held` is the file at the Entry's place, None where it is gone."""
    was = f'DEC-{number} was "{title_was or SUBJECTS[number]}"'
    return f"the file may be DEC-{number}'s document: {was}, and its file {at(held) + ' holds another text' if held else 'is gone'}"


def at_anothers(name: str, owner: int, holds: int) -> str:
    """The message of the first row."""
    return (f"{at(name)} is the name of DEC-{owner} and holds the document of DEC-{holds}: a name that an entry had is given to "
            "no other one")


def findings(names: Names, tree: str = "staged", changed: bool = False) -> dict[tuple[str, str], str]:
    return names.lines(tree, changed)


def of_files(found: dict[tuple[str, str], str]) -> dict[tuple[str, str], str]:
    """The findings of files alone: that of an Entry with no file names the Default branch, and its commits."""
    return {(code, where): line for (code, where), line in found.items() if code != UNBOUND}


def messages(names: Names, tree: str = "staged") -> dict[str, str]:
    return {error["location"]: error["message"] for error in names.errors(tree)}


def exclude(names: Names, name: str) -> None:
    """The exclusion, done by its words alone: the list written under the table that they name."""
    path = names.repo / ".tessera/registries.toml"
    text, table = path.read_text("utf-8"), "[registries.adr.storage]\n"
    assert text.count(table) == 1
    held = re.search(r"^exclude = \[(.*)\]\n", text, re.M)
    text = text.replace(held[0], f'exclude = [{held[1]}, "{item_of(name)}"]\n') if held else \
        text.replace(table, f'{table}exclude = ["{item_of(name)}"]\n')
    write_lf(path, text)
    names.git("add", "-A")


_NAME = re.compile(r"if (\S+) was renamed: rename it to (.+?); if its text was written there: give it a title of its own")
_SECOND = re.compile(r"rename (\S+) to (docs/\S+)")
_RESTORE = re.compile(r"to restore it: put (\S+) back(?: as ([0-9a-f]{12}) holds it)?")
_AS_MAIN = re.compile(r"(\S+) binds \S+ at (\S+): (?:git checkout|put its document there)")
_RELINK = re.compile(r"if it is ([A-Z]+-\d+): (?:rename \S+ to <a new name>, then: )?tessr relink \1 (\S+|<a new name>)(?=;|$)")
_NOT_THERE = re.compile(r"if ([A-Z]+-\d+)'s document is in another file: tessr relink \1 <its file>; if it is in none: put (\S+) "
                        r"back as ([0-9a-f]{12}) holds it")
_NOT_READ = re.compile(r"if (\S+) is ([A-Z]+-\d+)'s document: tessr relink \2 \1; if it is not: tessr relink \2 <its file>")


def in_turn(error: dict) -> int:
    """The order of the answers: a file's own line, then its Entry's, then what a Citation is asked while the two are open."""
    return [UNBOUND, "E-CITE-IDENTITY"].index(error["code"]) + 1 if error["code"] in (UNBOUND, "E-CITE-IDENTITY") else 0


class Author:
    """He knows which file is the document of each Entry, `truth`, and answers each line by it. What he has not is a new
    document, or, where `pointer` names it, a page that says where one went."""

    def __init__(self, names: Names, truth: dict[int, str | None], pointers: tuple[str, ...] = (), each: bool = False,
                 prefix: str = "DEC", twins: tuple[int, ...] = ()):
        self.names, self.truth, self.pointers, self.each, self.prefix = names, dict(truth), pointers, each, prefix
        self.fresh = (f"fresh-{k}" for k in range(1, 99))
        self.ran: list[str] = []
        self.twins = twins
        """Two Entries of one text: a file that holds it is the document of either, and he alone can say of which."""

    def twin(self, path: str, offered: list[str]) -> None:
        """The two documents taken the other way round, where the file is offered to the other of the twins alone."""
        own, twins = self.owner(path), [f"{self.prefix}-{number}" for number in self.twins]
        if own in twins and own not in offered and set(twins) & set(offered):
            first, second = self.twins
            self.truth[first], self.truth[second] = self.truth[second], self.truth[first]

    def until_green(self, steps: int = 12, but: Callable[[dict], bool] = lambda error: False) -> Author:
        """Every line answered, one a step, until `check` finds nothing, `but` those left aside."""
        for _ in range(steps):
            errors = [error for error in self.names.errors() if not but(error)]
            if not errors:
                return self
            self.answer(min(errors, key=in_turn))
            self.names.git("add", "-A")
            if self.each:
                self.names.commit("one answer")
        left = [(one["code"], one["location"], one["next"]) for one in self.names.errors()]
        raise AssertionError(f"never ends: {self.ran}, then {left}")

    def renamed(self, path: str, to: str | None = None) -> str:
        name = to or f"{path.rpartition('/')[0]}/{next(self.fresh)}.md"
        self.names.git("add", "-A")
        self.names.git("mv", path, name)
        self.truth = {n: name if where and at(where) == path else where for n, where in self.truth.items()}
        self.ran.append(f"rename {path} {name}")
        return name

    def retitled(self, path: str) -> None:
        self.names.retitle(path, f"A title of its own, {len(self.ran)}")
        self.ran.append(f"retitle {path}")

    def relinked(self, number: str, path: str) -> None:
        self.ran.append(f"relink {number} {path}")
        self.names.run(f"tessr relink {number} {path}")

    def adopted(self, path: str) -> None:
        self.names.git("add", "-A")
        self.ran.append(f"adopt {path}")
        self.names.run(f"tessr adopt {path} --plan")

    def owner(self, path: str) -> str | None:
        return next((f"{self.prefix}-{n}" for n, name in self.truth.items() if name and at(name) == path), None)

    def where(self, number: str) -> str | None:
        name = self.truth[int(number.rpartition("-")[2])]
        return at(name) if name else None

    def restored(self, number: str, path: str, commit: str) -> None:
        if self.owner(path) or (self.names.repo / path).exists():
            self.renamed(path)
        self.names.git("checkout", commit, "--", path)
        self.truth[int(number.rpartition("-")[2])] = path
        self.ran.append(f"restore {path}")

    def answer(self, error: dict) -> None:
        code, place, line = error["code"], error["location"], error["next"]
        if code == LINE and "delete" in line:
            number = re.search(rf"{self.prefix}-\d+", error["message"])[0]
            assert self.where(number) != error["found"], f"the line is true: {error}"
            moves = self.names.repo / MOVES
            write_lf(moves, "".join(f"{kept}\n" for kept in moves.read_text("utf-8").splitlines()
                                    if not kept.startswith(f"relink\t{number}\t")))
            self.ran.append(f"delete the line of {number}")
            return
        if found := _SECOND.fullmatch(line):
            self.renamed(*found.groups())
        elif found := _NAME.fullmatch(line):
            assert found[1] == place, error
            if self.owner(place):
                self.renamed(place, None if found[2] == A_NEW_NAME else found[2])
            else:
                self.retitled(place)
        elif code == UNREGISTERED and (offers := _RELINK.findall(line)):
            self.twin(place, [number for number, _ in offers])
            own = self.owner(place)
            if own in [number for number, _ in offers]:
                path = self.renamed(place) if dict(offers)[own] == A_NEW_NAME else place
                self.relinked(own, path)
            else:
                assert own is None, f"{own}'s document is offered to others alone: {error}"
                self.a_new_document(place, line)
        elif code == UNREGISTERED:
            own = self.owner(place)
            if own is not None:
                said = f"tessr relink {own} " in line or own in [f"{self.prefix}-{number}" for number in self.twins]
                assert said, f"no line leads {own} to its document: {error}"
                self.relinked(own, self.renamed(place) if "rename it to <a new name>" in line else place)
            else:
                self.a_new_document(place, line)
        elif code == UNBOUND and (found := _NOT_READ.fullmatch(line)):
            self.relinked(found[2], self.where(found[2]) or place)
        elif code == UNBOUND and (found := _NOT_THERE.fullmatch(line)):
            where = self.where(found[1])
            if where:
                self.relinked(found[1], where)
            else:
                self.restored(*found.groups())
        elif code == UNBOUND:
            number = re.search(rf"{self.prefix}-\d+", error["message"])[0]
            where, back, as_main = self.where(number), _RESTORE.match(line), _AS_MAIN.match(line)
            if where is not None:
                self.relinked(number, where)
            elif as_main:
                self.restored(number, as_main[2], as_main[1])
            else:
                assert back, f"nothing says how {number} comes back: {error}"
                self.restored(number, back[1], back[2] or "main")
        else:
            raise AssertionError(f"no answer to {error}")

    def a_new_document(self, place: str, line: str) -> None:
        if place.removesuffix(".md").rpartition("/")[2] in self.pointers:
            assert exclusion("adr", item_of(place)) in line, line
            exclude(self.names, place)
            self.ran.append(f"exclude {place}")
            return
        if "give it a title of its own" in line:
            self.retitled(place)
        renames = re.search(r"rename it to <a new name>", line)
        if renames:
            self.renamed(place)
        elif "tessr adopt " in line:
            self.adopted(place)


def right(names: Names, author: Author, tree: str = "staged") -> None:
    """Each number is on its own document."""
    ends = names.ends(*author.truth, tree=tree)
    assert {entry: path for entry, (path, _) in ends.items()} == \
        {f"DEC-{n}": at(name) for n, name in author.truth.items()}, author.ran


def lands_right(names: Names, author: Author, how: str = "squash") -> None:
    """The branch landed: nothing is found and each number is on its document, before `tessr sync` and after it."""
    names.commit("answered")
    names.land(how)
    for when in ("landed", "recorded"):
        assert names.errors("default") == [], when
        right(names, author, "default")
        if when == "landed":
            names.recorded()


def landed(names: Names, act: Callable[[], None], recorded: bool = False, how: str = "squash") -> None:
    """`act` made on `work`, landed, recorded by a sync when asked, and `work` started again there."""
    act()
    names.commit("an act that lands")
    names.land(how)
    if recorded:
        names.recorded()
    names.git("checkout", "-q", "-B", "work", "main")


def titles(names: Names, tree: str = "staged") -> dict[str, str]:
    return {path: title_of(names.held(path, tree)) for path in names.folder(tree)}
