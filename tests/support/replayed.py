"""Random histories in which one work is landed twice (AC-draft-0b0003-1): `main` and a branch each change two lists, and
the branch cites their items in sentences, in a list and in a table of bare ids, each time by the address its own tree
gives. Each Citation remembers the item it means, so what is right in a tree is read from the tree git made, never from a
verdict. The same seed gives the same history."""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from support.rewritten import DEC_1, DEC_2, Desk, listing

FILES = {"sentence": "said.md", "list": "rows.md", "table": "table.md"}
ROWS = {"sentence": "Word {name} is {address}.", "list": "- {address}", "table": "| {address} |"}
"""A sentence is alone in its shape; the rows of the list, and those of the table, differ in their address alone."""
DOCUMENTS = {1: DEC_1, 2: DEC_2}


@dataclass
class Cite:
    """One citing line: the item it means, by a name no edit changes."""

    kind: str
    number: int
    item: str
    name: str


@dataclass
class Side:
    """What one side of the work holds: the items of each list, as (name, text), and its citing lines in order."""

    random: random.Random
    mark: str
    items: dict[int, list[tuple[str, str]]]
    cites: list[Cite] = field(default_factory=list)
    made: int = 0
    reworded: set[str] = field(default_factory=set)

    def edit(self, number: int, reword: bool = True) -> None:
        """One edit of a list: an insertion, a deletion, a swap, or an item reworded, each item once."""
        items = self.items[number]
        act = self.random.choice(["insert"] * 4 + ["delete", "swap"] + ["reword"] * reword)
        at = self.random.randrange(len(items))
        if act == "insert" or len(items) < 3:
            self.made += 1
            name = f"{self.mark}{self.made}"
            items.insert(self.random.randrange(len(items) + 1), (name, f"Rule {name} holds."))
        elif act == "delete":
            items.pop(at)
        elif act == "swap":
            at = max(at, 1)
            items[at - 1], items[at] = items[at], items[at - 1]
        elif items[at][0] not in self.reworded:
            self.reworded.add(items[at][0])
            items[at] = (items[at][0], f"Rule {items[at][0]} is kept by all.")

    def cite(self, kind: str) -> None:
        self.made += 1
        number = self.random.choice((1, 1, 2))
        mine = Cite(kind, number, self.random.choice(self.items[number])[0], f"{self.mark}{self.made}")
        self.cites.insert(self.random.randrange(len(self.cites) + 1), mine)

    def address(self, cite: Cite) -> str | None:
        """The address that names what `cite` means in this side's tree."""
        at = next((at for at, (name, _) in enumerate(self.items[cite.number], 1) if name == cite.item), None)
        return None if at is None else f"DEC-{cite.number}.{at}"

    def lines(self, kind: str) -> list[str]:
        """The citing lines of `kind`, each right in this side's tree; one whose item is gone is dropped."""
        self.cites = [cite for cite in self.cites if self.address(cite) is not None]
        return [ROWS[kind].format(name=cite.name, address=self.address(cite)) for cite in self.cites if cite.kind == kind]


def page(kind: str, theirs: list[str], mine: list[str]) -> str:
    """A citing file of two parts, `main`'s and the branch's, so that git merges them with no conflict."""
    head = "| Rule |\n|---|\n" if kind == "table" else ""
    return "".join(f"# {part}\n\nThe rows of {part}.\n\n{head}" + "".join(f"{line}\n" for line in lines) + "\n"
                   for part, lines in (("Theirs", theirs), ("Mine", mine)))


@dataclass
class Landed:
    """One history, landed: O, the merge of the work, the tip rewritten, and the branch's citing lines."""

    old: str
    merge: str
    tip: str
    cites: list[Cite]
    texts: dict[str, str]
    """The text each item had for the branch."""
    edited: bool
    """Whether the branch changed a list itself, and so repaired its own rows."""


def play(here: Desk, seed: int, base: str, mixed: bool = True) -> Landed | None:
    """The history of `seed` from `base`; None where git stops on a conflict, or where the two trees differ. `mixed`:
    whether the branch edits the lists and rewords too, beside citing."""
    draw = random.Random(seed)
    lists = {number: [(f"s{number}{at}", f"Rule s{number}{at} holds.") for at in range(8)] for number in DOCUMENTS}
    main = Side(draw, "m", {number: list(items) for number, items in lists.items()})
    topic = Side(draw, "t", {number: list(items) for number, items in lists.items()})

    def tree(side: Side) -> dict[str, str]:
        rows = {kind: side.lines(kind) for kind in FILES}
        return {**{DOCUMENTS[number]: listing(*(text for _, text in items), number=number)
                   for number, items in side.items.items()},
                **{path: page(kind, rows[kind] if side is main else [], rows[kind] if side is topic else [])
                   for kind, path in FILES.items()}}

    here.must("switch", "-q", "-f", "--detach", base)
    here.must("clean", "-q", "-f", "-d")
    here.must("branch", "-f", "main", base)
    here.must("switch", "-q", "main")
    here.commit(tree(main), "the two lists")
    here.must("switch", "-q", "-C", "topic")
    for _ in range(draw.randrange(1, 4)):
        if mixed and draw.random() < .35:
            topic.edit(2 if draw.random() < .7 else 1)
        for _ in range(draw.randrange(2, 6)):
            topic.cite(draw.choice(list(FILES)))
        here.commit(tree(topic), "the branch cites")
    old = here.at()
    here.must("switch", "-q", "main")
    for step in range(draw.randrange(1, 4)):
        main.edit(draw.choice((1, 1, 2)) if step else 1)
        if draw.random() < .5:
            main.cite(draw.choice(("list", "table")))
        here.write(tree(main))
        if here.must("status", "--porcelain"):
            here.commit({}, "main moves")
    here.must("update-ref", "refs/remotes/origin/main", "main")
    here.must("switch", "-q", "--detach", "main")
    if here.git("merge", "-q", "--no-ff", "--no-verify", "--no-edit", old).returncode:
        here.must("merge", "--abort")
        return None
    merge = here.at()
    if seed % 3 == 0:  # one squashed commit, on main
        here.must("switch", "-q", "-C", "topic", "main")
        here.must("read-tree", "-m", "-u", "HEAD", merge)
        here.must("commit", "-q", "--no-verify", "-m", "the work, squashed")
    else:
        here.must("switch", "-q", "topic")
        if here.git("-c", "core.hooksPath=/dev/null", "rebase", "-q", "main").returncode:
            here.must("rebase", "--abort")
            return None
    tip = here.at()
    if here.must("rev-parse", f"{tip}^{{tree}}") != here.must("rev-parse", f"{merge}^{{tree}}"):
        return None
    return Landed(old, merge, tip, topic.cites, {name: text for items in topic.items.values() for name, text in items},
                  topic.items != lists)


def held(here: Desk) -> dict[str, str]:
    """The address of each text the two lists hold, read from the working tree."""
    return {line[2:]: f"DEC-{number}.{at}" for number, path in DOCUMENTS.items()
            for at, line in enumerate([line for line in here.read(path).split("\n") if line.startswith("- ")], 1)}


@dataclass
class Row:
    """One of the branch's citing lines as a file holds it: its line, its column, its address, and the address that names
    what it means there, None where the text it cited is gone or reworded."""

    path: str
    line: int
    column: int
    address: str
    right: str | None


def rows(here: Desk, landed: Landed) -> list[Row]:
    """The branch's citing lines in the working tree, each beside what it means, matched in order in its own part."""
    now, out = held(here), []
    for kind, path in FILES.items():
        lines = here.read(path).split("\n")
        start = lines.index("# Mine")
        found = [(at, line) for at, line in enumerate(lines, 1) if at > start and "DEC-" in line]
        cites = [cite for cite in landed.cites if cite.kind == kind]
        assert len(found) == len(cites), f"{path}: {found} for {cites}"
        for (at, line), cite in zip(found, cites):
            column = line.index("DEC-")
            address = line[column:].rstrip(".").split(" ")[0]
            out.append(Row(path, at, column + 1, address, now.get(landed.texts[cite.item])))
    return out
