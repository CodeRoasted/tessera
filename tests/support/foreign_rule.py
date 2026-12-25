"""An oracle of the rule that proves the rewrite of a foreign section, written from ADR-33.2.6.1 alone and sharing no
code with the product, and random histories to compare the two on: `drawn` gives one document's versions in the commits
of a graph with merges and the lines its Moves file holds; `unproved` says what the rule finds there.

It models one document at one path under one configuration, and a body as the text it is."""

from __future__ import annotations

import random
from collections.abc import Sequence
from typing import NamedTuple

from support.foreign_history import Section, confirms, goes

Version = tuple[Section, ...]
"""What a document holds in a commit: two commits of equal versions hold the same bytes."""


class Line(NamedTuple):
    """A line of the Moves file on the section `.2`: `to` its new number, or None for a `confirm` line, `title` what it
    is titled after it; `recorded`, whether the line holds the section's body."""

    section: Section
    to: int | None
    title: str
    recorded: bool = True

    def written(self, entry: str) -> str:
        if self.to is None:
            return confirms(self.section, self.title, entry)
        return goes(self.section, self.to, self.title, self.recorded, entry)


class History(NamedTuple):
    parents: Sequence[Sequence[int]]
    held: list[Version]
    lines: list[Line]


def unproved(history: History) -> str | None:
    """Why `history` does not prove a rewrite of the section `.2`, None where it does."""
    there = {version: [section for section in version if section.number == 2] for version in history.held}
    there = {version: sections for version, sections in there.items() if sections}
    if any(len(sections) > 1 for sections in there.values()):
        return "one document gives the Address twice"
    stood = {version: section for version, (section,) in there.items()}
    left = [line for line in history.lines if line.to is not None]
    taken = {(line.section.title, line.section.body) for line in left if line.recorded}
    confirmed = {(line.section.title, line.title, line.section.body) for line in history.lines if line.to is None}

    def one(version: Version, after: Section) -> bool:
        before = stood[version]
        if (before.title, before.body) == (after.title, after.body):
            return True
        beside = [(section.title, section.body) for section in version if section.number != 2]
        if (after.title, after.body) in beside:
            return False
        if (before.title, before.body) in taken:
            return False
        if before.title == after.title:
            return True
        if before.body == after.body and before.body:
            return True
        return (before.title, after.title, before.body) in confirmed

    groups = [{version} for version in stood]
    for child, parents in enumerate(history.parents):
        for parent in parents:
            before, after = history.held[parent], history.held[child]
            if before in stood and after in stood and one(before, stood[after]):
                joined = [group for group in groups if before in group or after in group]
                groups = [group for group in groups if group not in joined] + [set().union(*joined)]
    if len(groups) != 1:
        return f"{len(groups)} sections stood there"
    titles = {section.title for section in stood.values()}
    for _ in confirmed:
        titles |= {after for before, after, _ in confirmed if before in titles}
    if not any(line.section.title in titles for line in left):
        return "no line names the section"
    for line in left:
        bodies = {section.body for section in stood.values() if section.title == line.section.title}
        if not line.recorded and len(bodies) > 1:
            return "a line does not say which one left"
    return None


TITLES, BODIES = ("First", "Second", "Third"), ("Some words.", "Other words.", "More words.", "")


def graph(rng: random.Random, commits: int) -> list[list[int]]:
    """The parents of each commit: one branch at a time leaves the last commit and is merged later, its two parents in
    either order; the last commit reaches every other."""
    parents: list[list[int]] = [[]]
    tips = [0]
    for number in range(1, commits):
        if len(tips) == 2 and (number >= commits - 2 or rng.random() < 0.3):
            parents.append(rng.sample(tips, 2))
            tips = [number]
            continue
        parents.append([rng.choice(tips)])
        if len(tips) == 1 and number < commits - 2 and rng.random() < 0.7:
            tips.append(number)
        else:
            tips[tips.index(parents[-1][0])] = number
    return parents


def drawn(rng: random.Random, parents: Sequence[Sequence[int]], first: Section) -> History:
    """One document whose section `.2` is `first` in the first commit, and which one act changes in some of the others.
    One act gives the number 4 twice, once to a section that has the title or the body of `.2`; the next often gives it 2.
    The last commit moves what stands there with its line, so that most histories have a rewrite to judge."""
    lines: list[Line] = []

    def line(section: Section, to: int | None, title: str, recorded: bool = True) -> None:
        clash = any(other.section[1:] == section[1:] and (other.to is None) == (to is None)
                    and (other.to, other.title) != (to, title) for other in lines)
        if not clash:
            lines.append(Line(section, to, title, recorded))

    def drawn_section(number: int = 2) -> Section:
        return Section(number, rng.choice(TITLES), rng.choice(BODIES))

    def after(version: Version, seen: list[Version]) -> Version:
        here = [section for section in version if section.number == 2]
        rest = tuple(section for section in version if section.number != 2)
        if len(rest) > 1 and rng.random() < 0.5:
            return (rest[0]._replace(number=2),)
        act = rng.random()
        if act < 0.35:
            return version
        if act < 0.40:
            return rng.choice(seen)
        if act < 0.41:
            return (*here, drawn_section(), *rest)
        if act < 0.46 and here:
            other = drawn_section(4)
            near = other._replace(title=here[0].title) if rng.random() < 0.5 else other._replace(words=here[0].words)
            return (*here, near, drawn_section(4))
        if act < 0.50:
            return (*here, drawn_section(4)) if rng.random() < 0.7 else tuple(here) or version
        if act < 0.57 and rest:
            taking = rest[0]._replace(number=2)
            return (taking, here[0]._replace(number=4)) if here and rng.random() < 0.5 else (taking,)
        if not here:
            return (drawn_section(), *rest)
        old, new = here[0], drawn_section()
        if act < 0.66:
            new = old._replace(words=new.words)
        elif act < 0.76:
            new = old._replace(title=new.title)
        elif act < 0.92:
            if act < 0.86 and new.title != old.title:
                line(old, None, new.title)
        elif act < 0.96:
            line(old, 3, old.title, rng.random() < 0.7)
        else:
            return rest or (drawn_section(4),)
        return (new, *rest)

    held: list[Version] = [(first,)]
    for own in parents[1:-1]:
        held.append(after(rng.choice([held[parent] for parent in own]), held))
    last = rng.choice([held[parent] for parent in parents[-1]])
    here = [section for section in last if section.number == 2]
    leaving = here[0] if here else first
    if rng.random() < 0.1:
        leaving = drawn_section()
    line(leaving, 3, leaving.title, rng.random() < 0.8)
    held.append((leaving._replace(number=3), *(section for section in last if section.number not in (2, 3))))
    return History(parents, held, lines)
