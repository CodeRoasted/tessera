"""The model of the search over short histories of two authors and one number (ADR-5.2, *A place keeps its Entry's
document*). The first mints the number for "Gamma"; the second may write a document of his own at its place. A history
is a `Shape`, the acts of git, and an `Acts`, what each author writes. `outcome` replays it on documents that carry
who wrote them, and says what the contract makes of the second author's last commit, and of the first's.

It states the limits of the contract by name (`LIMITS`): each is a history where the second author's document stands at
the number and passes. A pass that is none of them is a number that went to another document."""

from __future__ import annotations

import itertools
from typing import NamedTuple

HERS, HIS = "hers", "his"
GRANTED = "Gamma"


class Shape(NamedTuple):
    """What git does. `squashed`: the first author squashes her branch before she lands it; `landing`: how `main` gets
    it, if it does; `merged`: the second author merges `main`, or her branch where nothing landed; `folded`: his own
    squash at the end."""
    squashed: bool
    landing: str
    merged: bool
    folded: bool


class Acts(NamedTuple):
    """What each writes. `she`: after her mint; `he`: his first commit; `then`: his second; `main`: after her landing;
    `kept`: the side his merge keeps; `last`: his commit after it."""
    she: str
    he: str
    then: str
    main: str
    kept: str
    last: str


class Doc(NamedTuple):
    author: str
    title: str
    body: str


class Outcome(NamedTuple):
    """`verdict`: `empty`, `silent`, `told` or `refused`; `doc`: what stands at the place; `limit`: the limit by which
    his document passes; `was`: the title that a finding or a notice names; `main`: whether `main` holds a document."""
    verdict: str
    doc: Doc | None
    limit: str
    was: str
    main: bool


LIMITS = {
    "one title": "two documents with one title are one to this rule",
    "over a landed one": "one commit that writes another document over a landed one, or his squash of it",
    "over a merged one": "a second document put in place of the first, which a merge had brought",
}


def shapes() -> list[Shape]:
    """Every shape but her squash landed by a squash: the host's squash of one commit is that commit, so `main` holds
    what it holds without hers."""
    return [Shape(*each) for each in itertools.product((False, True), ("", "merge", "squash"), (False, True), (False, True))
            if each[:2] != (True, "squash")]


def acts(shape: Shape) -> list[Acts]:
    """Every content of `shape`, an act that it leaves without effect given one value."""
    his = [("nothing", "nothing"), *itertools.product(("Delta", GRANTED), ("nothing", "edit", "retitle", "delete"))]
    return [Acts(she, *each, main, kept, last)
            for she in ("nothing", "edit", "retitle")
            for each in his
            for main in (("nothing", "retitle", "delete") if shape.landing else ("nothing",))
            for kept in (("ours", "theirs", "neither") if shape.merged else ("ours",))
            for last in (("nothing", "write") if shape.merged else ("nothing",))]


def edited(doc: Doc | None, act: str, title: str) -> Doc | None:
    """`doc` after one act of its own author."""
    if doc is None or act == "nothing":
        return doc
    if act == "delete":
        return None
    return doc._replace(body=doc.body + ", edited") if act == "edit" else doc._replace(title=title)


class Steps(NamedTuple):
    """The document at the place after each step."""
    minted: Doc
    first: Doc
    landed: Doc | None
    main: Doc | None
    written: Doc | None
    second: Doc | None
    merged: Doc | None
    last: Doc | None


def steps(shape: Shape, act: Acts) -> Steps:
    minted = Doc(HERS, GRANTED, "her text")
    first = edited(minted, act.she, "Renamed")
    landed = first if shape.landing else None
    main = edited(landed, act.main, "Omega")
    written = None if act.he == "nothing" else Doc(HIS, act.he, "his text")
    second = edited(written, act.then, "Epsilon")
    theirs = main if shape.landing else first
    merged = {"ours": second, "theirs": theirs, "neither": None}[act.kept] if shape.merged else second
    last = Doc(HIS, "Delta", "his last text") if act.last == "write" else merged
    return Steps(minted, first, landed, main, written, second, merged, last)


def outcome(shape: Shape, act: Acts) -> Outcome:
    """What the contract makes of the second author's last commit."""
    at = steps(shape, act)
    doc = at.last
    held = {each.title for each in (at.landed, at.main) if each}
    recorded = {GRANTED, *held}
    was = at.main.title if at.main else at.landed.title if at.landed else GRANTED
    lands = at.main is not None

    def made(verdict: str, limit: str = "") -> Outcome:
        return Outcome(verdict, doc, limit if doc and doc.author == HIS else "", was, lands)

    if doc is None:
        return made("empty")
    if doc.title in recorded:
        return made("silent", "one title")
    his = {each.title for each in (at.written, at.second) if each} & recorded
    if shape.folded:
        # One commit after main's where he merged it, else after his fork, which holds nothing at the place.
        over = lands and shape.merged
        return made("told", "over a landed one") if over else made("refused")
    if not shape.merged:
        return made("told", "one title") if his else made("refused")
    if at.merged is not None and at.merged == at.second:
        return made("told", "one title") if his else made("refused")
    hers = lands if shape.landing else at.first.title in recorded or not shape.squashed
    if at.merged is not None:
        return made("told", "over a merged one") if hers else made("refused")
    # The merge kept nothing: each parent that holds the place is read.
    if hers:
        return made("told", "over a merged one")
    return made("told", "one title") if his else made("refused")


def hers(shape: Shape, act: Acts) -> Outcome:
    """What the contract makes of the first author's branch, left as it was once `main` has moved."""
    at = steps(shape, act)
    was = at.main.title if at.main else at.landed.title if at.landed else GRANTED
    if shape.landing or at.first.title == GRANTED:
        verdict = "silent"
    else:
        verdict = "refused" if shape.squashed else "told"
    return Outcome(verdict, at.first, "", was, at.main is not None)
