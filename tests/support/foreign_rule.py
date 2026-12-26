"""An oracle of the rule that proves the rewrite of a foreign section, written from ADR-33.2.6.1 alone and sharing no
code with the product, and random histories to compare the two on: `drawn` gives one document's versions in the commits
of a graph with merges and the lines its Moves file holds; `unproved` says what the rule finds there.

An Entry has a file of its own, which goes from folder to folder and may leave a link behind, or is a row of a File
registry, whose heading changes. A `relink` line may name a place in one commit alone. It models a body as the text it
is."""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Hashable, Sequence
from typing import NamedTuple

from support import foreign_history as fh
from support.foreign_history import EXECUTABLE, LINK, Section, confirms, goes, replaces
from support.scopes import CITING, Scopes, spelled
from support.view import ok
from support.world import run_bounded, write_lf

Version = tuple[Section, ...]
"""What a document holds in a commit: two files of equal versions hold the same bytes."""
FILE = "100644"
FOLDERS = ("", "b/", "c/")
"""Where a file may stand: at the path that its Ledger records, or in a folder that an exact move leads to or a line
names."""
HEADINGS = {"BOOK-{n} — Entry": "BOOK-{n}", "Motor {n}": "motor-{n}", "HTTP-{n} support": "http-{n}-support"}
"""The headings that a row may have, each with its Row key, the first recorded. The last reads as an id under a prefix
that the tip declares."""


class Held(NamedTuple):
    """A version where it stands: in a folder, or under a heading. A link's target is the text of its version."""

    place: str
    version: Version
    mode: str = FILE


State = tuple[Held, ...]
"""What a commit holds of one Entry: a row's key may be there twice."""


class Line(NamedTuple):
    """A line of the Moves file on the section `.2`: `to` its new number, or None for a `confirm` line, `title` what it
    is titled after it; `recorded`, whether the line holds the section's body."""

    section: Section
    to: int | None
    title: str
    recorded: bool = True
    former: bool = False

    def written(self, entry: str, former: str) -> str:
        """The line of `entry`, or, where it was written before the prefix changed, of `former`, its id then."""
        entry = former if self.former else entry
        if self.to is None:
            return confirms(self.section, self.title, entry)
        return goes(self.section, self.to, self.title, self.recorded, entry)


class History(NamedTuple):
    parents: Sequence[Sequence[int]]
    held: list[State]
    lines: list[Line]
    row: bool = False
    named: Sequence[tuple[str, int]] = ()
    """Each place that a `relink` line of the Moves file names in one commit alone, that commit's number beside it."""


def reached(history: History) -> set[str]:
    """The places that are read: the recorded one, the tip's, those that a line of any commit names, and for a file the
    folders that exact moves lead to from them."""
    first = list(HEADINGS)[0] if history.row else FOLDERS[0]
    found = {first, *(held.place for held in history.held[-1]), *(place for place, _ in history.named)}
    if history.row:
        return found
    moves = []
    for child, parents in enumerate(history.parents):
        for parent in parents:
            before, after = ({held.place: held.version for held in history.held[at] if held.mode != LINK}
                             for at in (parent, child))
            gone, come = ({place: one[place] for place in one.keys() - other.keys()}
                          for one, other in ((before, after), (after, before)))
            moves += [{left, there} for left in gone for there in come if gone[left] == come[there]]
    while more := [move for move in moves if move & found and move - found]:
        found |= set().union(*more)
    return found


def unproved(history: History) -> str | None:
    """Why `history` does not prove a rewrite of the section `.2`, None where it does."""
    places = reached(history)
    read = [[held for held in state if held.mode != LINK and held.place in places] for state in history.held]

    def name(held: Held) -> Hashable:
        return (held.place, held.version) if history.row else held.version

    there = {name(held): [section for section in held.version if section.number == 2]
             for state in read for held in state}
    there = {version: sections for version, sections in there.items() if sections}
    if any(len(sections) > 1 for sections in there.values()):
        return "one document gives the Address twice"
    if history.row:
        for state in read:
            twice = {place for place, times in Counter(held.place for held in state).items() if times > 1}
            if any(held.place in twice and name(held) in there for held in state):
                return "one file gives the Row key twice"
    stood = {version: section for version, (section,) in there.items()}
    left = [line for line in history.lines if line.to is not None]
    taken = {(line.section.title, line.section.body) for line in left if line.recorded}
    confirmed = {(line.section.title, line.title, line.section.body) for line in history.lines if line.to is None}

    def one(old: Held, after: Section) -> bool:
        before = stood[name(old)]
        if (before.title, before.body) == (after.title, after.body):
            return True
        beside = [(section.title, section.body) for section in old.version if section.number != 2]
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
            for old, new in ((old, new) for old in read[parent] for new in read[child]):
                if name(old) in stood and name(new) in stood and one(old, stood[name(new)]):
                    joined = [group for group in groups if name(old) in group or name(new) in group]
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


def drawn(rng: random.Random, parents: Sequence[Sequence[int]], first: Section, row: bool = False,
          former: bool = False) -> History:
    """One Entry whose section `.2` is `first` in the first commit, and whose text, or place, one act changes in some of
    the others. One act gives the number 4 twice, once to a section that has the title or the body of `.2`; the next
    often gives it 2. The last commit moves what stands there with its line, so that most histories have a rewrite to judge;
    with `former`, some of the lines are written in a former prefix. A place that is not the tip's is often named by a
    line that one commit holds, for a row the last one too."""
    lines: list[Line] = []

    def line(section: Section, to: int | None, title: str, recorded: bool = True, was: bool = False) -> None:
        clash = any(other.section[1:] == section[1:] and (other.to is None) == (to is None)
                    and (other.to, other.title) != (to, title) for other in lines)
        if not clash:
            lines.append(Line(section, to, title, recorded, was))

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
                line(old, None, new.title, was=former and rng.random() < 0.5)
        elif act < 0.96:
            line(old, 3, old.title, rng.random() < 0.7, former and rng.random() < 0.5)
        else:
            return rest or (drawn_section(4),)
        return (new, *rest)

    def changed(state: State) -> State:
        if not state:
            return rng.choice(held)
        item, act = rng.choice(state), rng.random()
        rest = tuple(other for other in state if other is not item)
        edited = item._replace(version=after(item.version, [each.version for one in held for each in one]))
        if item.mode == LINK or act < (0.75 if row else 0.6):
            return state if item.mode == LINK else (*rest, edited)
        place = rng.choice(list(HEADINGS) if row else [folder for folder in FOLDERS if folder != item.place])
        if row:
            if act < 0.85 and not rest:  # a second row, often of the same key and without the Address
                beside = rng.choice((item, edited, item._replace(version=(drawn_section(4),))))
                return (*state, beside._replace(place=rng.choice((item.place, place))))
            return (*rest, rng.choice((item, edited))._replace(place=place))
        beside = tuple(other for other in rest if other.place != place)
        if act < 0.85:  # as it was, or edited as it goes, a link often left in its place
            left = (item._replace(mode=LINK),) if rng.random() < 0.4 else ()
            return (*beside, *left, (item if act < 0.78 else edited)._replace(place=place))
        if act < 0.90:
            return (*beside, item, edited._replace(place=place))
        if act < 0.96:
            return (*rest, item._replace(mode=EXECUTABLE if item.mode == FILE else FILE))
        return (*rest, item._replace(version=(drawn_section(),), mode=LINK))

    held: list[State] = [(Held(list(HEADINGS)[0] if row else FOLDERS[0], (first,)),)]
    for own in parents[1:-1]:
        held.append(changed(rng.choice([held[parent] for parent in own])))
    before = [item for item in rng.choice([held[parent] for parent in parents[-1]]) if item.mode != LINK]
    last = rng.choice(before or held[0])
    here = [section for section in last.version if section.number == 2]
    leaving = here[0] if here else first
    if rng.random() < 0.1:
        leaving = drawn_section()
    line(leaving, 3, leaving.title, rng.random() < 0.8)
    tip = (leaving._replace(number=3), *(section for section in last.version if section.number not in (2, 3)))
    place = list(HEADINGS)[0] if last.place == list(HEADINGS)[-1] else last.place  # no longer read as a text at the tip
    held.append((Held(place, tip),))
    named = [(other, rng.randrange(1, len(parents) - (not row))) for other in (HEADINGS if row else FOLDERS)
             if other != place and rng.random() < 0.6]
    return History(parents, held, lines, row, named)


REC = [replaces(spelled('prefix = "@"'), 'prefix = "REC"'), replaces('prefix = "REC"', spelled('prefix = "@"'))]
"""The changes of `pub`'s configuration to another prefix of the Registry of its files, and back."""


def many(world, parents: Sequence[Sequence[int]], histories: dict[str, History], former: Sequence[int] = ()) -> Scopes:
    """`begun` where `pub` holds one Entry for each of `histories`, all given the commits whose parents are `parents`,
    the first of them the one `priv` fetched as it cites the section `.2` of each, the last one holding every line but
    the `named` ones. The second half of them declares the prefix `HTTP`, and those of `former` the prefix `REC` for the
    files."""
    scopes = fh.begun(world)
    pub = scopes.pub
    if former:
        for change, entry in zip(REC, ("REC-1", "@-1")):
            fh.configures(change, files={fh.ENGINE_FILE: fh.document(fh.SECOND, entry=f"{entry} — Engine")})(world, pub)
            fh.synced(world, pub)

    def path(entry: str, place: str) -> str:
        return spelled(f"docs/adr/{place}{entry}.md")

    def texts(number: int) -> dict[str, tuple[str, str]]:
        """Each file of a commit, with its mode: every Entry's own, and the one that holds every row."""
        files, rows = {}, [fh.row(fh.SECOND), fh.BESIDE]
        for entry, history in histories.items():
            for place, version, mode in history.held[number]:
                if history.row:
                    rows.append(fh.row(*version, entry=place.format(n=entry.partition("-")[2])))
                else:
                    files[path(entry, place)] = mode, spelled(fh.document(*version, entry=f"{entry} — Entry"))
        return {**files, **{rel: (FILE, text) for rel, text in fh.book(*rows).items()}}

    for rel, (_, text) in texts(0).items():
        write_lf(pub / rel, text)
    world.commit_all(pub, "pub: the entries")
    world.git(pub, "push", "-q", "origin", "main")
    ok(world.tessr(pub, "adopt", "docs/adr"), "pub adopts its files")
    ok(world.tessr(pub, "adopt", fh.BOOK_FILE), "pub adopts its rows")
    if world.git(pub, "status", "--porcelain"):
        world.commit_all(pub, "pub: what tessr adopt wrote")
    ok(world.tessr(scopes.priv, "system", "fetch"), "priv fetches pub as it cites it")
    write_lf(scopes.priv / CITING, spelled("".join(f"See pub::{entry}.2.\n" for entry in histories)))
    moves, declared = [[] for _ in parents], (pub / fh.CONFIGURATION).read_text("utf-8")
    for entry, history in histories.items():
        was = entry.replace("@", "REC")
        ((last, _, _),) = history.held[-1]
        for place, number in (*history.named, (last, len(parents) - 1)):
            target = (f"{fh.BOOK_FILE}#{HEADINGS[place].format(n=entry.partition('-')[2])}" if history.row
                      else path(entry, place))
            if history.row or place != FOLDERS[0]:
                moves[number].append(f"relink\t{was if number in former else entry}\t{target}\n")
        moves[-1] += [line.written(entry, was) for line in history.lines]
    stream, held = [], {0: texts(0)}
    for number, own in enumerate(parents[1:], start=1):
        names = [f":{parent}" if parent else "refs/heads/main^0" for parent in own]
        stream.append(f"commit refs/heads/drawn\nmark :{number}\ncommitter Test <test@example.invalid> "
                      f"{1_800_000_000 + number} +0000\ndata 0\nfrom {names[0]}\n"
                      + "".join(f"merge {name}\n" for name in names[1:]))
        held[number] = texts(number)
        stream += [f"D {rel}\n" for rel in (*(held[own[0]].keys() - held[number].keys()), fh.MOVES)]
        config = declared + (fh.HTTP if number >= len(parents) // 2 else "")
        files = {**held[number], fh.CONFIGURATION: (FILE, REC[0](config) if number in former else config)}
        if moves[number]:
            files[fh.MOVES] = FILE, spelled("".join(moves[number]))
        stream += [f"M {mode} inline {rel}\ndata {len(text.encode('utf-8'))}\n{text}\n"
                   for rel, (mode, text) in files.items()]
    ran = run_bounded(["git", "fast-import", "--quiet"], cwd=pub, env=world.env, input="".join(stream).encode("utf-8"),
                      capture_output=True)
    assert ran.returncode == 0, ran.stderr.decode("utf-8", "replace")
    world.git(pub, "reset", "-q", "--hard", "drawn")
    fh.advanced(world, scopes, [])
    return scopes
