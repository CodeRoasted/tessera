"""A trial, not to merge. THE RULE, whole, for the lines that cite the sections of one Entry in one file.

A line alike to another is one whose words, Addresses aside, are the same: such lines are one list. A list is SETTLED when each line means
what stands at its Address. A version of a file is read against the last settled one before it, of each parent it has.

1. No section cited there moved since: each line means what stands at its Address.
2. Else a list holds the Addresses it had, or those that `tessr fix` writes: it means what it meant. After two parents, "it had" is what
   the fork had with each side's changes added.
3. Anything else, the same Addresses read in two ways included, is refused, and stays so while the list stands. A line with new words is
   its author's (RUL-27): that is the answer.

One function reads a change not committed, a commit, a merge, and a commit that git wrote again (its old commit is one more parent)."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from typing import Any, Callable, Iterable

from ..foundation import leftout

SETTLED, STALE, REFUSED = "settled", "stale", "refused"
Meaning = tuple[str | None, str, bool]
"""A title, its text, and whether its page held that title once."""
Line = tuple[tuple[str, ...], tuple[Meaning, ...]]


@dataclass(frozen=True)
class Listed:
    verdict: str
    lines: tuple[Line, ...]
    """In order: as they stand where it is settled, else as they were in the last settled version."""
    gone: bool = False


State = dict[tuple[str, ...], Listed]


class Page:
    """The sections of an Entry in one version. `renamed`: (Address, old title) -> (Address, new title), the moves file's."""

    def __init__(self, facts: Iterable[Any], renamed: dict[tuple[str, str], tuple[str, str]], name: Callable[[Any], str]) -> None:
        self.at: dict[str, tuple[str, str]] = {}
        self.of: dict[str, list[str]] = {}
        self.renamed = renamed
        for fact in facts:
            if fact.address not in self.at:
                self.at[fact.address] = (name(fact), fact.rooted_body)
                self.of.setdefault(name(fact), []).append(fact.address)

    def meaning(self, address: str) -> Meaning:
        title, text = self.at.get(address, (None, ""))
        return title, text, title is not None and len(self.of[title]) == 1

    def to(self, address: str, meaning: Meaning) -> str | None:
        """Where the section is that `address` had, None where nothing tells."""
        title, text, once = meaning
        if title is None:
            return address
        places = self.of.get(title, [])
        if once and title and len(places) == 1:
            return places[0]
        if self.at.get(address) == (title, text) and sum(self.at[place] == (title, text) for place in places) == 1:
            return address
        moved = self.renamed.get((address, title))
        return moved[0] if moved is not None and (moved[1] == "" or self.at.get(moved[0], ("",))[0] == moved[1]) else None


def added(fork: Iterable[Line], parents: list[Iterable[Line]]) -> list[list[Line]]:
    """Each side's changes added up; one that they all made alike counts for each, or once: the file shows which.
    The text of a section is no part of what a line means where its title stands once."""
    whole: dict[Line, Line] = {}

    def bag(lines: Iterable[Line]) -> Counter:
        out: Counter = Counter()
        for addresses, meanings in lines:
            key = addresses, tuple((title, "" if once else text, once) for title, text, once in meanings)
            whole[key] = (addresses, meanings)
            out[key] += 1
        return out

    before, sides, out = bag(fork), [bag(lines) for lines in parents], []
    for alike in (sum, lambda changes: changes[0]):
        count = {}
        for line in {line for one in (before, *sides) for line in one}:
            changes = [side[line] - before[line] for side in sides if side[line] != before[line]]
            same = len(changes) == len(sides) and len(set(changes)) == 1
            count[line] = before[line] + (alike if same else sum)(changes) if changes else before[line]
        if min(count.values(), default=0) >= 0:
            rows = [whole[line] for line in sorted(count, key=str) for _ in range(count[line])]
            if rows not in out:
                out.append(rows)
    return out


def read(parents: list[State], fork: State, now: dict[tuple[str, ...], list[tuple[str, ...]]], page: Page,
         earlier: Iterable[State] = ()) -> State:
    """The lists `now` of a version whose page is `page`. `earlier`: in a work that git wrote again, every version that it had."""
    def there(line: Line) -> tuple[str, ...] | None:
        places = tuple(page.to(address, meaning) for address, meaning in zip(*line))
        return None if None in places else places  # type: ignore[return-value]

    def own(rows: list[tuple[str, ...]]) -> Listed:
        return Listed(SETTLED, tuple((row, tuple(page.meaning(address) for address in row)) for row in rows))

    def as_of(rows: list[tuple[tuple[str, ...], Line]], here: list[tuple[str, ...]], ordered: bool) -> dict | None:
        places = [place for place, _ in rows]
        if places != here if ordered else sorted(places) != sorted(here):
            return None
        out: dict[tuple[str, ...], Any] = {}
        return out if all(out.setdefault(place, there(line)) == there(line) for place, line in rows) else {}

    moved = any(there(line) != line[0] for state in parents for listed in state.values() for line in listed.lines)
    out: State = {}
    for shape, here in now.items():
        held = [state[shape] for state in parents if shape in state]
        one = len(parents) == 1
        if not held or not moved and all(listed.verdict == SETTLED for listed in held):
            back = {line[0]: line for state in earlier if shape in state for line in state[shape].lines if there(line) != line[0]}
            due = added(fork[shape].lines if shape in fork else (), [state[shape].lines if shape in state else () for state in parents]) \
                if back and not one else []
            came = [set(Counter(here) - Counter(line[0] for line in rows)) & back.keys() for rows in due or [[]]]
            # nobody wrote what git takes out: a line that an earlier version held, with another meaning, came back
            out[shape] = Listed(REFUSED, tuple(back[row] for row in sorted(came[0]))) if back and all(came) else own(here)
            continue
        ways = [list(held[0].lines)] if one else added(fork[shape].lines if shape in fork else (),
                                                       [state[shape].lines if shape in state else () for state in parents])
        there_all = [rows for rows in ways if all(there(line) is not None for line in rows)]
        gone = bool(ways) and not there_all
        last = tuple(ways[0]) if ways else held[0].lines
        if not there_all or any(listed.verdict == REFUSED and not listed.gone for listed in held):
            out[shape] = Listed(REFUSED, last, gone)
            continue
        read_as = [(ways_, rows) for rows in there_all for ways_ in (
            as_of([(line[0], line) for line in rows], here, one), as_of([(there(line), line) for line in rows], here, one)) if ways_ is not None]
        found = [ways_ for ways_, _ in read_as] + [ways_ for state in parents if not one and shape in state and (ways_ := as_of(
            [(line[0], line) for line in state[shape].lines], here, True)) is not None]
        if not read_as or here and not all(found) or any(ways_ != found[0] for ways_ in found):
            out[shape] = Listed(REFUSED, last)
        elif all(place == to for place, to in found[0].items()):
            out[shape] = own(here)
        else:
            meant = {line[0]: line for line in read_as[0][1]}
            out[shape] = Listed(STALE, tuple(meant[row] for row in here))
    return out


class Versions:
    """The states of the lists of the files of one repository, asked by one judgement."""

    def __init__(self, sections: Any, name: Callable[[Any], str]) -> None:
        self.sections, self.judge, self.name = sections, sections.judge, name
        self.git = self.judge.git
        self._parents: dict[str, list[str]] = {}
        self._states: dict[tuple[str, str, str], State] = {}
        self._names: dict[tuple[str, str], dict[str, str]] = {}
        self._pages: dict[tuple[str, str], Page | None] = {}
        self._texts: dict[tuple[str, str], bytes | None] = {}

    def _git(self, *args: str) -> str:
        return self.git.check(*args).stdout.decode("utf-8", "surrogateescape")

    def parents(self, commit: str) -> list[str]:
        if commit not in self._parents:
            for line in self._git("rev-list", "--parents", commit).splitlines():
                one, *rest = line.split()
                self._parents[one] = rest
        return self._parents[commit]

    def text(self, commit: str, path: str) -> bytes | None:
        if (commit, path) not in self._texts:
            row = self._git("ls-tree", "-z", commit, "--", path).split("\0")[0]
            self._texts[(commit, path)] = self.git.check("cat-file", "blob", row.split("\t")[0].split()[2]).stdout if row else None
        return self._texts[(commit, path)]

    def named(self, path: str, commit: str, parent: str) -> str:
        """The name that `parent` knows the file `path` of `commit` by."""
        if self.text(parent, path) is not None:
            return path
        if (parent, commit) not in self._names:
            fields = self._git("diff-tree", "-r", "-M", "--diff-filter=R", "--name-status", "-z", parent, commit).split("\0")
            self._names[(parent, commit)] = {fields[at + 2]: fields[at + 1] for at in range(0, len(fields) - 2, 3)}
        return self._names[(parent, commit)].get(path, path)

    def page(self, entry: Any, commit: str) -> Page | None:
        """The page of `entry` in `commit`; None where it is not found, which is never taken for absent."""
        slot = (entry.entry_id, commit)
        if slot not in self._pages:
            self._pages[slot] = None
            for path in sorted(self.sections.files(entry)):
                data = self.text(commit, path)
                if data is None:
                    continue
                with leftout.passing():
                    reader = self.judge._reader(entry.registry, self.judge._registries_at(commit))
                    self._pages[slot] = Page(self.judge.read_facts(self.git.object_oid("blob", data), entry.entry_id, reader) or [],
                                             self.renamed(entry), self.name)
                    break
        return self._pages[slot]

    def renamed(self, entry: Any) -> dict[tuple[str, str], tuple[str, str]]:
        out = {}
        for move in self.sections.moved:
            if hasattr(move, "address"):
                out[(move.address, _bare(move.source_title))] = (move.address, _bare(move.target_title))
            else:
                out[(move.source, _bare(move.source_title))] = (move.target, _bare(move.target_title))
        return out

    def lists(self, entry_id: str, tokens: list[Any], data: bytes) -> dict[tuple[str, ...], list[tuple[str, ...]]]:
        out: dict[tuple[str, ...], list[tuple[str, ...]]] = {}
        for shape, _, addresses in lines_of(entry_id, tokens, data, self.judge.state.as_declared):
            out.setdefault(shape, []).append(addresses)
        return out

    def held(self, entry: Any, path: str, commit: str) -> dict[tuple[str, ...], list[tuple[str, ...]]]:
        data = self.text(commit, path)
        if data is None:
            return {}
        return self.lists(entry.entry_id, self.sections.tokens(path, self.git.object_oid("blob", data), lambda: data)[0], data)

    def state(self, entry: Any, path: str, commit: str) -> State:
        """Iterative: the oldest commit first."""
        slot = (entry.entry_id, path, commit)
        if slot in self._states:
            return self._states[slot]
        stack = [(path, commit)]
        while stack:
            here, at = stack[-1]
            if (entry.entry_id, here, at) in self._states:
                stack.pop()
                continue
            floor = self.sections._floor(f"{entry.entry_id}.1")
            behind = self.sections.behind(at, f"{entry.entry_id}.1")
            before = [] if behind else [(self.named(here, at, parent), parent) for parent in self.parents(at)]
            asked = [one for one in before if (entry.entry_id, *one) not in self._states]
            if asked:
                stack.extend(asked)
                continue
            stack.pop()
            page = self.page(entry, at)
            states = [self._states[(entry.entry_id, *one)] for one in before]
            if behind and at != floor:
                found: State = {}
            elif page is None:
                found = {shape: listed for state in reversed(states) for shape, listed in state.items()}
            else:
                found = read(states, self.fork(entry, before), self.held(entry, here, at), page)
            self._states[(entry.entry_id, here, at)] = found
        return self._states[slot]

    def onto(self, commit: str, told: tuple[str, ...]) -> str:
        """The newest first parent of `commit` that the work wrote again does not hold: what git put it on."""
        default = self.judge.state.coordinate
        for one in self._git("rev-list", "--first-parent", commit).split():
            if any(self.git.is_ancestor(one, tip) for tip in told) or default is not None and default != commit and self.git.is_ancestor(one, default):
                return one
        return commit

    def known(self, path: str, commit: str, old: str) -> str | None:
        name = self.named(path, commit, old)
        return name if self.text(old, name) is not None else path

    def fork(self, entry: Any, before: list[tuple[str, str]]) -> State:
        if len(before) < 2:
            return {}
        base = self.git.merge_base(before[0][1], before[1][1])
        if base is None:
            return {}
        path = before[0][0] if self.text(base, before[0][0]) is not None else before[1][0]
        return self.state(entry, path, base) if self.text(base, path) is not None else {}

    def judged(self, entry: Any, path: str, facts: Iterable[Any], tokens: list[Any], data: bytes, told: tuple[str, ...] = ()
               ) -> dict[tuple[int, int], tuple[str, str | None, str | None]]:
        """`told`: the tips that the work had before git wrote it again: it is read as the merge of them into what it stands on now.
        By line and first column of each Citation of `entry` in the judged tree: (verdict, the title it means, where that is)."""
        sections, tree = self.sections, self.sections.tree
        if tree.kind == "commit":
            before = [(self.named(path, tree.commit, parent), parent) for parent in self.parents(tree.commit)]
            if self.sections.behind(tree.commit, f"{entry.entry_id}.1"):
                before = []
        else:
            before = [(sections.named(path, commit), commit) for commit in (tree.commit, *sections.merging)]
        if told:
            onto = tree.commit
            if tree.kind == "commit" or any(self.git.merge_base(tip, onto) != self.git.merge_base(tip, before[0][1]) for tip in told if before):
                onto = self.onto(tree.commit, told)
            before = [(name, commit) for commit in (onto, *told) if (name := self.known(path, tree.commit, commit)) is not None]
        earlier = [] if not told else [self.state(entry, self.known(path, tree.commit, one), one)
                                       for one in self._git("rev-list", *told, f"^{onto}").split()]
        page = Page(facts, self.renamed(entry), self.name)
        states = [self.state(entry, *one) for one in before]
        now = self.lists(entry.entry_id, tokens, data)
        found = read(states, self.fork(entry, before), now, page, earlier)
        out = {}
        at: Counter = Counter()
        for shape, cited, _ in lines_of(entry.entry_id, tokens, data, self.judge.state.as_declared):
            listed, place = found[shape], at[shape]
            at[shape] += 1
            for column, token in enumerate(cited):
                if listed.verdict == REFUSED or place >= len(listed.lines):
                    line = next((line for line in listed.lines if line[0][column:column + 1] == (token.address,)), None)
                    meant = line[1][column] if line is not None else (None, "", False)
                    out[(token.line, token.start)] = (REFUSED, meant[0], "gone" if listed.gone else None)
                else:
                    addresses, meanings = listed.lines[place]
                    out[(token.line, token.start)] = (listed.verdict, meanings[column][0], page.to(addresses[column], meanings[column]))
        return out


def _bare(title: str) -> str:
    return re.sub(r"^\d+(\.\d+)*[.)]?\s+", "", title)


def lines_of(entry_id: str, tokens: list[Any], data: bytes, declared: Callable[[str], str]) -> list[tuple[tuple[str, ...], list[Any], tuple[str, ...]]]:
    """The lines of `data` that cite a section of `entry_id`: (words, their Citations of it, the Addresses), in order."""
    from .pending import shaped
    out = []
    for shape, held in shaped(data, tokens).items():
        for number, cited in held:
            mine = [token for token in cited if declared(token.address).split(".", 1)[0] == entry_id]
            if mine:
                marks = tuple("=" if token in mine else "-" for token in cited)
                out.append((number, (*shape, *marks), mine, tuple(declared(token.address) for token in mine)))
    return [(shape, mine, addresses) for _, shape, mine, addresses in sorted(out, key=lambda one: one[0])]
