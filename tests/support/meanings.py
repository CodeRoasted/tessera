"""The names by which the tests call the one function that says what a Citation of a section means (ADR-6.2, *A section is
followed by its title*). The contract gives the rule, `Absent`, and that the function reads no git, no disk and no clock.
The module, `tessr.citations.meaning`, and the names below are chosen here, in this one file: no test calls it another way.

- `Section(address, title, text)`: `title` as the version's own form reads it, its link destinations masked, read through the
  Ledger's `map`, without its label, `""` for none; `text` the body hash. A page is the tuple of its headings, in order, one that
  its form gives no Address included: its `address` is `""`.
- `Answer(address, title, to, now, body)`: a `confirm` line, `to` its Address again, or a `section` line, `to` another
  Address of the page, the Entry's id, an Address of another Entry or `-`. `body` tells two lines apart, and no more.
- `Version(page, answers, vouched, form, titles, beneath)`: the lines that its Moves file holds, one written twice held twice;
  `vouched`, None but at a merge, where it is asked once an answer of that version is needed, and never else; `form`, a name
  of the Document form that the version declares; `titles`, for the form of each neighbour that declares another, the title
  of each section of the page without what either form reads as a label; `beneath`, at a merge alone, the lines each parent holds.
- `step(old, new, place)`: the place in `new` of the section at `place` in `old`, None where nothing tells.
- `follow(versions, address)`: `Stands(place, moved)`, its place in the last page, and the version at which it last changed its
  Address, None if it never did; `Asks(version, place)`, the version that asks and its place there, None where the page or
  the section is not told; `Left(to, title)`, where a `section` line ends it out of the page, and the title that the line gives it
  there; or an `Absent`. The page of the first version alone can be an `Absent` or an `Untold`.
- `enters(written, fork, after, address)`: the place in `after`, the versions from the rewritten commit that brought an old line
  on, of the one that the version `written`, where the line was written, is first compared with. `fork`: the version where the old
  work and the new part, None where the Entry had no page there.
- `page(files)`: which file of an old commit was the page, `files` each with whose the record says it is: `Found(path)`, `Absent(proof)` or `Untold(files)`.
- `vouched(page, parents)`: whether an answer counts at the merge whose page is `page`. `parents`: for each parent that
  holds the citing line, its page and a callable, whether it is asked.
- `copies(versions, version, answer)`: how many times the last version must hold `answer` to answer what `version` asks."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from functools import cache
from importlib import import_module
from inspect import signature
from typing import Any

OURS, ANOTHERS, NOBODYS = "ours", "another's", "nobody's"
ENTRY = "DEC-1"
OUT = (ENTRY, "DEC-2.1", "-")
"""Where a `section` line ends a Citation out of its page: at the Entry, in another one, or nowhere."""


@cache
def core() -> Any:
    return import_module("tessr.citations.meaning")


def address(number: int | str | None) -> str:
    """The Address of the section `number` of the page, `""` for a heading that has none; a target out of the page as it is."""
    return f"{ENTRY}.{number}" if isinstance(number, int) else number or ""


def section(number: int | None, title: str, text: str) -> Any:
    return core().Section(address(number), title, text)


def answer(number: int, title: str, to: int | str, now: str, body: str = "") -> Any:
    return core().Answer(address(number), title, address(to), now, body)


def version(page: Any, answers: Iterable[Any] = (), vouched: Callable[[], bool] | None = None, form: str = "", *,
            beneath: Iterable[Iterable[Any]] = (),
            titles: Mapping[str, tuple[str, ...]] | None = None) -> Any:
    held = {"beneath": tuple(map(tuple, beneath))} if beneath else {}
    return core().Version(page, tuple(answers), vouched, form, titles or {}, **held)


def told(versions: Sequence[Any], number: int) -> tuple:
    """`("stands", place)`, `("asks", version, place)`, `("left", to, title)` or `("absent",)`."""
    names, found = core(), core().follow(tuple(versions), address(number))
    match found:
        case names.Stands():
            return "stands", found.place
        case names.Asks():
            return "asks", found.version, found.place
        case names.Left():
            return "left", found.to, getattr(found, "title", "no title")
        case names.Absent():
            return ("absent",)
    raise AssertionError(f"`follow` answers {found!r}")


def paged(files: Mapping[str, str]) -> Any:
    """`page`'s own answer, whose second parameter, always empty, may leave."""
    called = core().page
    return called(files, *[()] * (len(signature(called).parameters) - 1))


def page(files: Mapping[str, str]) -> tuple[str, str | None]:
    """`("found", path)`, `("absent", None)` or `("not told", None)`."""
    names, found = core(), paged(files)
    match found:
        case names.Found():
            return "found", found.path
        case names.Absent():
            return "absent", None
        case names.Untold():
            return "not told", None
    raise AssertionError(f"`page` answers {found!r}")
