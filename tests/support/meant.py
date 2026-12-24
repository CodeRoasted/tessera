"""Random histories in which each citing line carries what its author meant (ADR-6.2, AC-draft-0b0003-1). Every git command
runs twice: in the clone under test, and in a twin repository whose citing lines end with a tag, `<!--s3-->`, that names the
item meant. So git itself carries the intent through a merge, a rebase or a squash, and a history counts only where the
twin, its tags taken off, equals the clone's tree. What is right is read from the tree git made, never from a verdict."""

from __future__ import annotations

import random
import re
from collections.abc import Iterable
from dataclasses import dataclass, field

from support.rewritten import DEC_1, DEC_2, UNHOOKED, Desk, listing, said
from support.world import write_lf

LISTED, HEADED = DEC_1, DEC_2
"""A list, whose items are cited by their position, and a document whose sections are cited by the slug of their heading."""
FILES = {"said": "said.md", "rows": "rows.md", "table": "table.md", "pair": "pair.md"}
"""The citing files: sentences, each alone in its shape; a list and a table of bare ids; a list of two ids a row."""
TAG = re.compile(r" ?<!--(.*?)-->")
CITED = re.compile(r"DEC-\d+\.[\w-]+")
OPERATIONS = ("rebase", "onto", "squashed-by-i", "fixup", "reordered", "dropped", "amend", "pull", "squash", "two-squashes",
              "merged-main", "merged-main-then-repaired", "colleague", "colleague-cites", "twice")


class Skipped(Exception):
    """Git stopped on a conflict, or the two repositories do not hold the same work: the history proves nothing."""


def _title(item: str, words: str | None) -> str:
    return f"Rule {item} {words or 'holds'}"


def _documents(listed: list, headed: list) -> dict[str, str]:
    return {LISTED: listing(*(_title(*item) + "." for item in listed)),
            HEADED: "# DEC-2 — Scope\n" + "".join(
                f"\n## {_title(*item)}\n\nThe body of {item[0]}, long enough to be known by it.\n" for item in headed)}


def _addresses(texts: dict[str, str]) -> dict[str, tuple[str, str]]:
    """By item, the address that names it in a tree, and its title there."""
    out = {}
    for at, line in enumerate([line for line in texts[LISTED].split("\n") if line.startswith("- ")], 1):
        if line.split()[2] in out:
            raise Skipped("git merged the list with an item twice: two addresses are right")
        out[line.split()[2]] = f"DEC-1.{at}", line[2:]
    for title in re.findall(r"^## (.*)$", texts[HEADED], re.MULTILINE):
        out[title.split()[1]] = "DEC-2." + title.lower().replace(" ", "-"), title
    return out


class Side:
    """What one side of the work holds: the items of each document, and its citing lines, each with the items it means."""

    def __init__(self, draw: random.Random, mark: str, items: dict[str, list], lines: dict[str, list]) -> None:
        self.draw, self.mark, self.made = draw, mark, 0
        self.items = {path: list(held) for path, held in items.items()}
        self.lines = {kind: list(held) for kind, held in lines.items()}

    def _new(self) -> str:
        self.made += 1
        return f"{self.mark}{self.made}"

    def edit(self) -> None:
        """One edit of a document: an insertion mostly, a deletion, an exchange, a rewording or a move."""
        held = self.items[self.draw.choice((LISTED, LISTED, LISTED, HEADED))]
        act, at = self.draw.random(), self.draw.randrange(len(held))
        if act < .55 or len(held) < 4:
            held.insert(self.draw.choice((0, at, at)), (self._new(), None))
        elif act < .68:
            held.pop(at)
        elif act < .80:
            other = self.draw.randrange(len(held))
            held[at], held[other] = held[other], held[at]
        elif act < .90:
            held[at] = held[at][0], self.draw.choice(("is kept", "binds all"))
        else:
            held.insert(self.draw.randrange(len(held)), held.pop(at))
        live = {item for held in self.items.values() for item, _ in held}
        self.lines = {kind: [line for line in held if live.issuperset(line[1])] for kind, held in self.lines.items()}

    def cite(self) -> None:
        kind = self.draw.choice(("said", "rows", "rows", "table", "pair"))
        held = self.items[self.draw.choice((LISTED, LISTED, LISTED, HEADED))]
        meant = tuple(self.draw.choice(held)[0] for _ in range(2 if kind == "pair" else 1))
        lines = self.lines[kind]
        own = [at for at, (name, _) in enumerate(lines) if name[0] != "m"]
        first = min(own, default=len(lines))
        low, high = (0, first) if self.mark == "m" else (first, len(lines))
        lines.insert(self.draw.choice((high, self.draw.randint(low, high))), (self._new(), meant))

    def uncite(self) -> None:
        lines = self.lines[self.draw.choice(list(self.lines))]
        own = [at for at, (name, _) in enumerate(lines) if name[0] == self.mark]
        if own:
            lines.pop(self.draw.choice(own))

    def trees(self) -> tuple[dict[str, str], dict[str, str]]:
        """This side's files, every line right in them, and the same with their tags. The branch's lines stand below a
        paragraph that nobody changes, so that git merges them with `main`'s."""
        texts = _documents(self.items[LISTED], self.items[HEADED])
        at = _addresses(texts)
        plain, tagged = dict(texts), dict(texts)
        for kind, path in FILES.items():
            head = ["| Rule |", "|---|"] if kind == "table" else []
            parts = {part: ["", *lines, "", *head] for part, lines in
                     (("m", [f"# {kind}"]), ("t", ["The lines of the branch follow this paragraph,", "which nobody changes."]))}
            tags = {part: list(lines) for part, lines in parts.items()}
            for name, meant in self.lines[kind]:
                part, cited = "m" if name[0] == "m" else "t", [at[item][0] for item in meant]
                line = {"said": f"Word {name} rests on {cited[0]}.", "rows": f"- {cited[0]}", "table": f"| {cited[0]} |",
                        "pair": f"- {', '.join(cited)}"}[kind]
                parts[part] += [line] + [""] * (kind == "said")
                tags[part] += [f"{line} <!--{','.join(meant)}-->"] + [""] * (kind == "said")
            plain[path] = "\n".join(parts["m"][1:] + parts["t"]).rstrip("\n") + "\n"
            tagged[path] = "\n".join(tags["m"][1:] + tags["t"]).rstrip("\n") + "\n"
        return plain, tagged


@dataclass(frozen=True)
class Line:
    """One Citation of the tree under test: its address, the item it means, the address that names this item now, None
    where the item is gone, and whether the item was reworded since."""

    path: str
    line: int
    column: int
    address: str
    meant: str
    right: str | None
    reworded: bool

    @property
    def place(self) -> str:
        return f"{self.path}:{self.line}:{self.column}"


@dataclass
class History:
    """One work written again. `old`: the tip it had; `tree`, what is judged, `HEAD` or the staged tree; `printed`, what
    Tessera's hook said while git did it."""

    operation: str
    old: str
    tree: str
    printed: list[str] = field(default_factory=list)

    @property
    def told(self) -> tuple[str, ...]:
        return () if self.tree == "staged" else ("--was", self.old)


class Twins:
    """The clone `here`, its hooks run by git where a history says so, and its tagged twin."""

    def __init__(self, here: Desk) -> None:
        self.here, self.twin = here, here.repo.parent / "tagged"
        here.must("init", "-q", str(self.twin), cwd=here.repo.parent)
        write_lf(self.twin / "x", "x\n")
        here.must("add", "-A", cwd=self.twin)
        here.must("commit", "-q", "-m", "x", cwd=self.twin)
        self.do("tag", "zero")

    # -- git, twice ----------------------------------------------------------------------------------------------------

    def both(self, *argv: str, hooked: bool = False) -> tuple:
        assert (self.twin / ".git").is_dir()
        return (self.here.git(*(() if hooked else UNHOOKED), *argv), self.here.git(*UNHOOKED, *argv, cwd=self.twin))

    def do(self, *argv: str) -> None:
        for done in self.both(*argv):
            assert done.returncode == 0, f"git {' '.join(argv)}: {done.stdout}{done.stderr}"

    def may(self, *argv: str, hooked: bool = True) -> list[str]:
        """`argv`, which a conflict can stop; what Tessera's hook printed in the clone."""
        ours, theirs = self.both(*argv, hooked=hooked)
        if ours.returncode or theirs.returncode:
            raise Skipped("a conflict")
        return said(ours.stdout + "\n" + ours.stderr)

    def write(self, files: tuple[dict[str, str], dict[str, str]]) -> None:
        for root, texts in zip((self.here.repo, self.twin), files):
            for path, text in texts.items():
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                write_lf(root / path, text)

    def commit(self, files, subject: str, who: str = "Ann") -> None:
        self.write(files)
        self.do("add", "-A")
        self.do("commit", "-q", "--allow-empty", "-m", subject, "--author", f"{who} <{who}@example.invalid>")

    def fresh(self) -> None:
        for argv in (("rebase", "--abort"), ("merge", "--abort")):
            self.both(*argv)
        for argv in (("reset", "-q", "--hard"), ("switch", "-q", "-f", "--detach", "zero"), ("clean", "-q", "-f", "-d"),
                     ("branch", "-f", "main", "zero"), ("switch", "-q", "main")):
            self.do(*argv)
        self.here.env.pop("GIT_SEQUENCE_EDITOR", None)
        self.here.env["GIT_EDITOR"] = "true"

    def published(self) -> None:
        self.here.must("update-ref", "refs/remotes/origin/main", "main")
        self.do("tag", "-f", "upstream", "main")

    # -- the lines -------------------------------------------------------------------------------------------------------

    def lines(self) -> list[Line]:
        """Every tagged Citation of the working tree, beside what is right in it."""
        here = _addresses({path: self.here.read(path) for path in (LISTED, HEADED)})
        out = []
        for path in FILES.values():
            plain, tagged = (self.here.read(path).split("\n"), (self.twin / path).read_text("utf-8").split("\n"))
            if plain != [TAG.sub("", line) for line in tagged]:
                raise Skipped("git merged the twin otherwise")
            for number, line in enumerate(tagged, 1):
                tag = TAG.search(line)
                for found, item in zip(CITED.finditer(line), tag[1].split(",") if tag else ()):
                    right, title = here.get(item, (None, ""))
                    out.append(Line(path, number, found.start() + 1, found[0], item, right, "holds" not in title.split("-")[0]
                                    if title else False))
        return out

    def carried(self) -> None:
        """What a command wrote in the clone's citing files, written in the twin, each line keeping its tag."""
        for path in FILES.values():
            plain, tagged = self.here.read(path).split("\n"), (self.twin / path).read_text("utf-8").split("\n")
            assert len(plain) == len(tagged), f"{path}: a repair changes the number of lines"
            tags = [TAG.search(line) for line in tagged]
            write_lf(self.twin / path, "\n".join(line + (f" {tag[0].strip()}" if tag else "") for line, tag in zip(plain, tags)))

    def neighbour_credited(self, path: str) -> bool:
        """Whether git's blame of `path`, in the old tip or in a commit of its own, names for a row another commit than the
        one that wrote it. The twin tells: rows alike have the same bytes, their tagged twins do not. The two repositories'
        commits are matched by their subjects, each written once."""
        ours, theirs = ({subject: commit for commit, subject in (line.split(" ", 1) for line in self.here.must(
            "log", "--format=%H %s", "old", cwd=root).splitlines())} for root in (None, self.twin))
        named = {commit: subject for subject, commit in ours.items()} | {commit: subject for subject, commit in theirs.items()}
        for commit in self.here.must("rev-list", "--full-history", "old", "^fork", "--", path).split():
            blamed = [[named.get(line.split()[0].lstrip("^")) for line in self.here.git(
                "blame", "-s", "-l", "--root", revision, "--", path, cwd=root).stdout.splitlines()]
                for revision, root in ((commit, None), (theirs[named[commit]], self.twin))]
            if blamed[0] != blamed[1]:
                return True
        return False

    def credited_to_main(self, line: Line, tree: str) -> bool:
        """Whether git's blame of `line` in the judged tree names a commit of the default branch, which wrote a row alike,
        where the tagged twin tells that this line is not that row."""
        named = []
        for root in (None, self.twin):
            revision = () if tree == "staged" else (tree,)
            blamed = self.here.must("blame", "-s", "-l", "--root", f"-L{line.line},{line.line}", *revision, "--", line.path, cwd=root)
            commit = blamed.split()[0].lstrip("^")
            of_main = set(commit) != {"0"} and self.here.git("merge-base", "--is-ancestor", commit, "main", cwd=root).returncode == 0
            named.append(of_main)
        return named == [True, False]

    def rows_as_many(self, line: Line, tree: str) -> bool:
        """Whether the lines of the shape of `line` that the judged tree does not have from the default branch, by git's
        blame, are none, or as many as those that the old work wrote: the two sides then match, or nothing is judged."""
        shape, counts = CITED.sub("", self.here.read(line.path).split("\n")[line.line - 1]), []
        for revision in ((), ("old",)) if tree == "staged" else ((tree,), ("old",)):
            blamed = self.here.must("blame", "-s", "-l", "--root", *revision, "--", line.path).split("\n")
            rows = [row.split()[0].lstrip("^") for row in blamed if CITED.sub("", row.split(") ", 1)[-1]) == shape]
            counts.append(sum(set(commit) == {"0"} or self.here.git(
                "merge-base", "--is-ancestor", commit, "main").returncode != 0 for commit in rows))
        return counts[0] in (0, counts[1])


def play(twins: Twins, seed: int, operation: str) -> History:
    """The history of `seed`, its work written again by `operation`; `Skipped` where git stops."""
    draw, here = random.Random(f"{operation} {seed}"), twins.here
    twins.fresh()
    base = Side(draw, "m", {LISTED: [(f"s{at}", None) for at in range(draw.randrange(4, 7))],
                            HEADED: [(f"h{at}", None) for at in range(4)]}, {kind: [] for kind in FILES})
    for _ in range(draw.randrange(5)):
        base.cite()
    twins.commit(base.trees(), "the documents", "Max")
    twins.do("tag", "-f", "fork")
    main, topic = (Side(draw, mark, base.items, base.lines) for mark in "mt")
    main.made = base.made
    only_cites = draw.random() < .6
    step = iter(range(1000))

    def work(side: Side, count: int) -> None:
        for _ in range(count):
            if side is main or not only_cites and draw.random() < .4:
                side.edit()
            if side is topic:
                for _ in range(draw.randrange(1, 4)):
                    side.cite()
                if draw.random() < .15:
                    side.uncite()
            elif draw.random() < .3:
                side.cite()
            twins.commit(side.trees(), f"{side.mark} step {next(step)}", "Max" if side is main else draw.choice(("Ann", "Bob")))

    def plain(name: str) -> None:
        twins.commit(({name: "Not cited.\n"},) * 2, f"plain {name}")

    def main_moves(count: int) -> None:
        twins.do("switch", "-q", "main")
        work(main, count)
        twins.published()

    twins.do("switch", "-q", "-C", "topic")
    work(topic, draw.randrange(1, 4))
    twins.do("tag", "-f", "middle")
    if operation in ("two-squashes", "reordered", "dropped", "fixup"):
        work(topic, 2)
    twins.do("tag", "-f", "old")
    if operation != "amend":
        main_moves(draw.randrange(1, 4))
        twins.do("switch", "-q", "topic")

    def ended(printed: list[str], tree: str = "HEAD") -> History:
        return History(operation, here.at("old"), tree, printed)

    if operation == "rebase":
        return ended(twins.may("rebase", "main"))
    if operation == "onto":
        return ended(twins.may("rebase", "--onto", "main", "fork"))
    if operation in ("squashed-by-i", "fixup", "reordered", "dropped"):
        count = len(here.must("rev-list", "main..topic").split())
        script = {"squashed-by-i": "2,$s/^pick/squash/", "fixup": "2,$s/^pick/fixup/",
                  "reordered": f"{count - 1}{{h;d;}};{count}{{G;}}",
                  "dropped": f"{draw.randrange(1, count + 1)}s/^pick/drop/"}[operation]
        here.env["GIT_SEQUENCE_EDITOR"] = f"sed -i.bak -e '/^#/d' -e '/^$/d' -e '{script}'"
        return ended(twins.may("rebase", "-i", "--empty=drop", "main"))
    if operation == "amend":
        kept = tuple({path: (root / path).read_text("utf-8") for path in FILES.values()} for root in (here.repo, twins.twin))
        topic.edit()
        twins.write(topic.trees())
        twins.write(kept)
        twins.do("add", "-A")
        return ended(twins.may("commit", "-q", "--amend", "--no-verify", "--allow-empty", "--no-edit"))
    if operation == "pull":
        twins.do("switch", "-q", "-C", "theirs", "fork")
        other = Side(draw, "m", base.items, base.lines)
        other.made = 500
        other.edit()
        other.cite()
        twins.commit(other.trees(), "of a colleague", "Eve")
        twins.do("tag", "-f", "upstream")
        twins.do("switch", "-q", "topic")
        return ended(twins.may("rebase", "theirs"))
    if operation in ("squash", "two-squashes"):
        twins.do("switch", "-q", "main")
        if operation == "two-squashes":
            twins.may("merge", "-q", "--squash", "middle")
            twins.do("commit", "-q", "--allow-empty", "--no-edit")
            here.tessr("fix", "--was", "middle")
            twins.carried()
            repaired(twins)
            if any(line.right is None for line in twins.lines()):
                raise Skipped("an item is gone: its author would write another line")
            twins.do("commit", "-q", "--allow-empty", "-a", "-m", "the first squash repaired")
            twins.published()
        # the second squash meets the lines of the first, repaired: the author takes his branch's side
        side = ("-X", "theirs") if operation == "two-squashes" else ()
        return ended(twins.may("merge", "-q", "--squash", *side, "old"), "staged")
    if operation in ("merged-main", "merged-main-then-repaired"):
        twins.may("merge", "-q", "--no-ff", "--no-commit", "main", hooked=False)
        if operation == "merged-main-then-repaired":
            twins.do("commit", "-q", "--no-edit")
        repaired(twins)
        twins.do("add", "-A")
        twins.do("commit", "-q", "--allow-empty", *(("--no-edit",) if operation == "merged-main" else ("-m", "the repair")))
        plain("plain.md")
        twins.do("tag", "-f", "old")
        if draw.random() < .6:
            main_moves(1)
        twins.do("switch", "-q", "topic")
        if operation == "merged-main-then-repaired":
            here.env["GIT_SEQUENCE_EDITOR"] = "sed -i.bak -e '/ the repair$/s/^pick/drop/'"
            return ended(twins.may("rebase", "-i", "--empty=drop", "main"))
        return ended(twins.may("rebase", "--force-rebase", "main"))
    if operation in ("colleague", "colleague-cites"):
        twins.do("switch", "-q", "-C", "side", "middle")
        plain("side.md")
        if operation == "colleague-cites":
            text = next(iter(_addresses({path: here.read(path) for path in (LISTED, HEADED)}).items()))
            twins.commit(({"theirs.md": f"See {text[1][0]}.\n"},) * 2, "the colleague cites")
        twins.do("switch", "-q", "topic")
        plain("plain.md")
        twins.may("merge", "-q", "--no-ff", "--no-edit", "side", hooked=False)
        twins.do("tag", "-f", "old")
        return ended(twins.may("rebase", "main"))
    assert operation == "twice"
    old = here.at("old")
    twins.may("rebase", "main", hooked=False)
    here.tessr("fix", "--was", old)
    twins.carried()
    repaired(twins)
    if any(line.right is None for line in twins.lines()):
        raise Skipped("an item is gone: its author would write another line")
    twins.do("commit", "-q", "--allow-empty", "-a", "-m", "the repair")
    twins.do("tag", "-f", "old")
    main_moves(1)
    twins.do("switch", "-q", "topic")
    return ended(twins.may("rebase", "main"))


def repaired(twins: Twins, lines: Iterable[Line] | None = None) -> None:
    """The author corrects by hand each of `lines`, by default all of them, to the address of what he meant."""
    for line in sorted(twins.lines() if lines is None else lines, key=lambda line: -line.column):
        if line.right in (None, line.address):
            continue
        for root in (twins.here.repo, twins.twin):
            text = (root / line.path).read_text("utf-8").split("\n")
            held, at = text[line.line - 1], line.column - 1
            assert held[at:].startswith(line.address)
            text[line.line - 1] = held[:at] + line.right + held[at + len(line.address):]
            write_lf(root / line.path, "\n".join(text))
