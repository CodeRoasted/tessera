"""Where a cited section is now: a Citation means a title, and what cannot be told is asked (ADR-6.2, *A section is followed by its
title*, *An answer is a line of the tree*). Values alone go in: no git, no disk, no clock and no Document form."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace

from ..foundation import deal

OURS, ANOTHERS = "ours", "another's"
"""Whose the Ledger's record says a file of an old commit is; any other word, that it says nothing."""


@dataclass(frozen=True, slots=True)
class Section:
    """A section or an item of a page: its Address, `""` for a heading that its form gives none, its title as the rule compares it,
    `""` for none, and its body hash."""

    address: str
    title: str
    text: str


@dataclass(frozen=True, slots=True)
class Answer:
    """A line of the Moves file: the section titled `title` at `address` is the one titled `now` at `to`, an Address of the page
    or anything out of it. `body` tells two lines apart, and is never compared with a text."""

    address: str
    title: str
    to: str
    now: str
    body: str = ""

    @property
    def leaves(self) -> bool:
        entry, _, _ = self.address.partition(".")
        return not self.to.startswith(f"{entry}.")


Page = tuple[Section, ...]


class _Told:
    """No truth value: a page absent and one not told are two answers, never one "nothing"."""

    def __bool__(self) -> bool:
        raise TypeError(f"{type(self).__name__} has no truth value: match it")


@dataclass(frozen=True)
class Found:
    path: str


@dataclass(frozen=True)
class Absent(_Told):
    """What the Citation names was not there, by `proof`."""

    proof: str


@dataclass(frozen=True)
class Untold(_Told):
    """Nothing tells which of `files` was the page."""

    files: tuple[str, ...] = ()


@dataclass(frozen=True)
class Version:
    """The page after one step, and the lines that its Moves file holds, one written twice held twice. At a merge alone,
    `vouched`: whether an answer that a branch gave counts there, and `beneath`: the lines that each parent holds. `titles`:
    under the form of a neighbour that declares another one, each title without what either form reads as a label."""

    page: Page | Absent | Untold
    answers: Sequence[Answer] = ()
    vouched: Callable[[], bool] | None = None
    form: str = ""
    titles: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    beneath: Sequence[Sequence[Answer]] = ()

    def joined(self, answer: Answer) -> int:
        """The most copies of `answer` that git's union makes of the parents of a merge; 0 for no merge."""
        return sum(held.count(answer) for held in self.beneath)

    def wrote(self, answer: Answer) -> bool:
        """Whether the version, a merge, writes `answer` itself: it holds it more often than its parents together."""
        return bool(self.beneath) and self.answers.count(answer) > self.joined(answer)

    def beside(self, other: Version) -> Page:
        if self.form == other.form:
            return self.page
        return tuple(replace(section, title=title) for section, title in zip(self.page, self.titles[other.form], strict=True))


@dataclass(frozen=True)
class Asks:
    """The last version before the step that does not tell, the section's place there, None where the page, or which of two
    sections at one Address was meant, is not told, and the Address where the section last stood, at which it is answered."""

    version: int
    place: int | None
    address: str


@dataclass(frozen=True)
class Answered:
    """A question, and the version whose lines answered it."""

    asked: Asks
    version: int


@dataclass(frozen=True)
class Stands:
    """The section's place in the last version, the version at which it last changed its Address, None if never, and each
    question answered on the way."""

    place: int
    moved: int | None = None
    answered: tuple[Answered, ...] = ()


@dataclass(frozen=True)
class Left:
    """The target out of the page that a line gives the section, the title that the line gives it there, and each question answered,
    the one that gives it last."""

    to: str
    title: str
    answered: tuple[Answered, ...]


def _places(page: Page, address: str) -> list[int]:
    return [place for place, section in enumerate(page) if section.address == address]


def _alone(title: str, *pages: Page) -> bool:
    return title != "" and all([section.title for section in page].count(title) == 1 for page in pages)


@deal.ensure(lambda old, new, place, result: result is not None or not _alone(old[place].title, old, new),
             message="a title that stands once on each side tells")
@deal.ensure(lambda old, new, place, result: result is None or _alone(old[place].title, old, new) or old[place] == new[result],
             message="a section with a namesake is followed only where its address and its text are kept")
@deal.ensure(lambda old, new, place, result: result is None or old[place].title == new[result].title,
             message="a section that a step follows keeps its title")
def step(old: Page, new: Page, place: int) -> int | None:
    """Where the section at `place` of `old` stands in `new`; None where nothing tells."""
    if old == new:
        return place
    section = old[place]
    before, after = ([at for at, other in enumerate(page) if other.title == section.title] for page in (old, new))
    if section.title and len(before) == len(after) == 1:
        return after[0]
    twins = [at for at in before if old[at].text == section.text]
    same = [at for at in after if new[at].text == section.text]
    return same[0] if len(twins) == len(same) == 1 and new[same[0]].address == section.address else None


def _brought(versions: Sequence[Version], asks: int, at: int) -> list[Answer]:
    """The lines that version `at` holds more often than each version since the one that asks, and the last one as often."""
    now, last = Counter(versions[at].answers), Counter(versions[-1].answers)
    before = [Counter(version.answers) for version in versions[asks:at]]
    return [line for line, times in now.items() if times <= last[line] and all(held[line] < times for held in before)]


def _ends(lines: Iterable[Answer], asked: Collection[tuple[str, str]], page: Page) -> set[int | tuple[str, str]]:
    """Where `lines`, read one after the other, lead from `asked`, each an Address and a title: a place of `page`, which holds that
    title once, or a target out of it and the title there."""
    lines = list(lines)
    reached: set[tuple[str, str]] = set()
    ends: set[int | tuple[str, str]] = set()
    pending = set(asked)
    while pending:
        led = [line for line in lines if (line.address, line.title) in pending]
        ends.update((line.to, line.now) for line in led if line.leaves)
        pending = {(line.to, line.now) for line in led if not line.leaves} - reached
        reached |= pending
    for address, title in reached:
        held = [place for place, section in enumerate(page) if section.title == title]
        if len(held) == 1 and page[held[0]].address == address:
            ends.add(held[0])
    return ends


def _answered(versions: Sequence[Version], asked: Asks) -> tuple[int, int | tuple[str, str]] | None:
    """The first version after the one that asks whose lines lead to one end, and that end: first the lines that the version
    writes itself, then, where its parents vouch for them, all those that it brings."""
    def led(lines: list[Answer], page: Page) -> int | tuple[str, str] | None:
        if asked.place is None:
            lines = [line for line in lines if line.address == line.to == asked.address and line.title == line.now]
            meant = {(asked.address, line.title) for line in lines}
        else:
            meant = {(asked.address, versions[asked.version].page[asked.place].title)}
        ends = _ends(lines, meant, page)
        return ends.pop() if len(ends) == 1 else None

    for at in range(asked.version + 1, len(versions)):
        version, lines = versions[at], _brought(versions, asked.version, at)
        own = led([line for line in lines if version.wrote(line)], version.page)
        end = led(lines, version.page) if own is None else own
        if end is not None and (own is not None or version.vouched is None or version.vouched()):
            return at, end
    return None


def _written(versions: Sequence[Version], address: str) -> list[str]:
    """The titles that `address` holds where the line was written."""
    first = versions[0].page
    return [] if isinstance(first, _Told) else [section.title for section in first if section.address == address]


@deal.ensure(lambda versions, address, result: len(_written(versions, address)) != 1
             or any((version.page, version.form) != (versions[0].page, versions[0].form) for version in versions)
             or result == Stands(_places(versions[0].page, address)[0]),
             message="nothing is asked, and nothing moves, where no version changes the page")
@deal.ensure(lambda versions, address, result: not isinstance(result, Stands) or result.answered != ()
             or len({version.form for version in versions}) > 1
             or _written(versions, address) == [versions[-1].page[result.place].title],
             message="a citation that no answer leads means the title it was written for")
@deal.ensure(lambda versions, address, result: not isinstance(result, Stands)
             or (held := versions[-1].page[result.place].address) != "" and len(_places(versions[-1].page, held)) == 1,
             message="a citation that stands is at an address that one section holds")
def follow(versions: Sequence[Version], address: str) -> Stands | Asks | Left | Absent:
    """What a Citation of `address`, written in the first of `versions`, means in the last one."""
    first = versions[0].page
    if isinstance(first, Absent):
        return first
    at, place = 0, None
    if not isinstance(first, Untold):
        held = _places(first, address)
        if not held:
            return Absent("the page held no section at the address")
        place = held[0] if len(held) == 1 else None
    moved: int | None = None
    answered: tuple[Answered, ...] = ()
    while place is None or at + 1 < len(versions):
        there = None if place is None else step(versions[at].beside(versions[at + 1]), versions[at + 1].beside(versions[at]), place)
        to = at + 1
        if there is None:
            asked = Asks(at, place, address)
            answer = _answered(versions, asked)
            if answer is None:
                return asked
            to, there = answer
            answered += (Answered(asked, to),)
            if isinstance(there, tuple):
                return Left(*there, answered)
        at, place = to, there
        if (now := versions[at].page[place].address) not in ("", address):
            address, moved = now, at
    return Stands(place, moved, answered) if _places(versions[at].page, address) == [place] else Asks(at, place, address)


def _namesakes(written: Version, address: str, other: Version) -> list[Section] | None:
    """The sections of `other` that have the title of the one section at `address` in `written`; None where nothing says."""
    if isinstance(written.page, _Told) or isinstance(other.page, _Told):
        return None
    here = written.beside(other)
    titles = [here[place].title for place in _places(here, address)]
    return [section for section in other.beside(written) if section.title == titles[0]] if len(titles) == 1 and titles[0] else None


def _alike(written: Version, address: str, other: Version) -> bool:
    """Whether one section alone of `other` has the title of the one at `address` in `written`, and its text."""
    texts = [section.text for section in _namesakes(written, address, other) or ()]
    return texts != [] and texts == [section.text for section in written.page if section.address == address]


@deal.ensure(lambda written, fork, after, address, result: result == 0 or all(
    _namesakes(written, address, version) == [] for version in (*([] if fork is None else [fork]), *after[:result])),
             message="a version is passed over only where it is read and lacks the title, as the page at the fork does")
@deal.ensure(lambda written, fork, after, address, result: result == 0 or _alike(written, address, after[result]),
             message="an old line enters late only where one section alone has the title it was written for, and its text")
def enters(written: Version, fork: Version | None, after: Sequence[Version], address: str) -> int:
    """The place in `after`, the versions since the rewritten commit that brought the bytes of an old line, of the one that a
    Citation of `address` written in `written` is first compared with. `fork`, the page where the old work and the new part, None
    for none; a page that was not read is an `Untold`."""
    if fork is not None and _namesakes(written, address, fork) != []:
        return 0
    first = next((at for at, version in enumerate(after) if _namesakes(written, address, version) != []), 0)
    return first if first and _alike(written, address, after[first]) else 0


def vouched(page: Page, parents: Iterable[tuple[Page | None, Callable[[], bool]]]) -> bool:
    """Whether an answer counts at the merge whose page is `page`; of each parent that holds the citing line, its page and whether it
    asks."""
    judged = [(held == page, asks()) for held, asks in parents]
    return not any(asks for _, asks in judged) or (True, False) in judged


def _holding(versions: Sequence[Version], answer: Answer, times: int) -> list[Version]:
    """`versions`, the last one holding `answer` `times` times."""
    *before, last = versions
    return [*before, replace(last, answers=(*(line for line in last.answers if line != answer), *[answer] * times))]


@deal.ensure(lambda versions, version, answer, result: answer in _brought(
    held := _holding(versions, answer, result), version, len(held) - 1) and result > held[-1].joined(answer),
             message="written that many times, an answer is one that the last version brings and writes itself")
def copies(versions: Sequence[Version], version: int, answer: Answer) -> int:
    """How many times the last version must hold `answer` to answer what `version` asks."""
    return 1 + max(versions[-1].joined(answer), *(held.answers.count(answer) for held in versions[version:]))


def page(files: Mapping[str, str], came: Collection[str]) -> Found | Absent | Untold:
    """Which file of an old commit was the page: `files`, each with whose the record says it is; `came`, those that a merge
    brought in."""
    held = [path for path, whose in files.items() if whose != ANOTHERS]
    if not held:
        return Absent("every file is another Entry's")
    for some in ([path for path in held if files[path] == OURS], [path for path in held if path in came]):
        if len(some) == 1:
            return Found(some[0])
    return Untold(tuple(held))
