"""The world of the tests on names that change hands (ADR-5.2): documents that shift or exchange their file names, and
the reading of what a `next:` offers and of where each number ends.

Each document has a title and a text of its own. A path alone looks right when it is wrong, so every end is read as id,
path and title (`Names.ends`)."""

from __future__ import annotations

import copy
import hashlib
import json
import re
import shlex
from collections.abc import Callable, Iterable
from pathlib import Path

from support.asked import question
from support.check import shim
from support.scratch import VIEW
from support.world import World, local_repo_with, run_bounded, write_lf
from tessr.engine.service import Service
from tessr.foundation.errors import TesseraError

FOLDER = "docs/adr"
MOVES = ".tessera/moves"
REGISTRIES = """\
schema = 15

[project]
name = "names"

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 5

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""
SECTIONED = REGISTRIES + """
[registries.adr.document]
kind = "markdown"

[[registries.adr.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
"""
"""The same Registry, whose documents have numbered sections (`sectioned`)."""
SUBJECTS = {5: "Cold store", 6: "Night shift", 7: "Harbour gate"}
HOMES = {5: "old", 6: "other", 7: "last"}
BODIES = {5: "The cold store keeps its doors shut from dusk, and the porter alone holds the key.",
          6: "A night shift is two people, one of whom has worked the week before it.",
          7: "The harbour gate opens at high water, whatever the hour the pilots would like."}

UNTITLED = {5: "The cold store keeps it.\n", 6: "A night shift is two people.\n"}
"""Two documents with no title."""


def at(name: str) -> str:
    """The path of `name`, a bare name of the folder `docs/adr` or a path already."""
    return name if "/" in name or name.startswith(".") else f"{FOLDER}/{name}.md"


def document(number: int) -> str:
    return f"# {SUBJECTS[number]}\n\n{BODIES[number]}\n"


def sectioned(number: int) -> str:
    """`document`, with a section 1 whose title is its own."""
    return f"{document(number)}\n## 1. Rules of the {SUBJECTS[number].lower()}\n\nThey hold for {number} seasons.\n"


def new_text(subject: str) -> str:
    return f"# {subject}\n\nWritten today about {subject.lower()}, with no line of any other page.\n"


def title_of(text: str) -> str:
    return text.split("\n", 1)[0].removeprefix("# ")


def line_of(number: int, name: str) -> str:
    """The relink line of the moves file, as the contract writes it."""
    return f"relink\tDEC-{number}\t{at(name)}"


def relink(number: int, name: str) -> str:
    return f"tessr relink DEC-{number} {at(name)}"


def plan(name: str) -> str:
    return f"tessr adopt {at(name)} --plan"


def item_of(name: str) -> str:
    """The item of `registries.adr.storage.exclude` that takes the file of `name` alone."""
    return at(name).removeprefix(f"{FOLDER}/")


def unnumbered(name: str) -> str:
    """The line of `name`, which nothing shows to be an Entry's document: a question (ADR-26.2.24.7)."""
    return question("adr", at(name), item_of(name))


def beside(number: int, held: str | None, name: str) -> str:
    """The choice for `name`, which holds the text `main` holds at the home of `number`, whose own file is `held`; None
    where git already follows the Entry elsewhere."""
    clear = f"rename or delete {at(held)}, then: " if held else ""
    return f"if it is DEC-{number}, moved: {clear}{relink(number, name)}; if it is a new document: {plan(name)}"


def new_or_rewritten(first: str, number: int, stands: str) -> str:
    """The choice of a shift whose first name, `first`, holds another text, the document of `number` being at `stands`."""
    return (f"if {at(first)} is a new document: git mv {at(first)} <a new name>; if it is DEC-{number} rewritten: "
            f"git mv {at(stands)} <a new name>")


_CHANGED_OR_RIGHT = re.compile(r"if the files changed names: (.+?); if each number is right where it stands: "
                               r"give (.+) each a new title")


def changed_or_right(first: str, *names: str) -> str:
    """The choice of an exchange, `first` being what it says where the files changed names."""
    one, other = names
    return (f"if the files changed names: {first}; if each number is right where it stands: give {at(one)} and "
            f"{at(other)} each a new title")


def asked(line: str) -> tuple[str, list[str]] | None:
    """What the choice of an exchange or a turn says where the files changed names, and the files it asks a new title
    of; None of any other line."""
    found = _CHANGED_OR_RIGHT.fullmatch(line)
    return (found[1], re.split(r", and |, | and ", found[2])) if found else None


NEW_NAME = "give the file a new name: "
PUT_BACK = "to put the names back: "
"""The words that open a line whose command holds a blank, where no condition stands before it (AC-39)."""


def new_name(name: str) -> str:
    """The line of a file that can only be a new document, at a name that is not free."""
    return f"{NEW_NAME}git mv {at(name)} <a new name>"


def back_in_a_round(first: str, second: str) -> str:
    """The commands that put two exchanged names back through a free one, as a choice holds them."""
    return (f"git mv {at(first)} <a new name> && git mv {at(second)} {at(first)} && "
            f"git mv <that new name> {at(second)}")


# -- what a `next:` offers -------------------------------------------------------------------------------------------

_RELINK = re.compile(r"tessr relink (<its id>|[A-Z]+-\d+) ([^\s;,]+)")
_AMONG = re.compile(r"one of the unbound entries ([A-Z]+-\d+(?:, [A-Z]+-\d+)*)")


def offers(line: str) -> set[tuple[str, str]]:
    """Each (id, path) a `next:` offers to relink, whatever condition stands before it. `<its id>` offers each Entry
    the line lists; `<its file>` names no file, and offers none."""
    found = set()
    for named, path in _RELINK.findall(line):
        among = _AMONG.search(line)
        assert named != "<its id>" or among, f"a relink of no named entry: {line}"
        found |= {(entry, path) for entry in (among[1].split(", ") if named == "<its id>" else [named])}
    return {(entry, path) for entry, path in found if not path.startswith("<")}


def outright(line: str) -> str | None:
    """The one command a `next:` gives to run as it stands, with no condition and no blank to fill; of the choice for a
    document put over another's, the action that puts the name back. None of any other line."""
    back = re.match(r"to put the name back: (git mv [^;<>]+); if the text is [A-Z]+-\d+'s new version: ", line)
    if back:
        return back[1]
    return line if re.fullmatch(r"(tessr relink|git mv|git checkout|git merge) [^;<>]+", line) else None


_PUT_OVER = re.compile(r"to put the name back: (git mv \S+ \S+); if the text is \S+'s new version: "
                       r"(tessr retire \S+ --by \S+)")
_NEW_OR_REWRITTEN = re.compile(r"if (\S+) is a new document: (git mv \1 <a new name>); if it is \S+ rewritten: "
                               r"(git mv \S+ <a new name>)")
_BESIDE = re.compile(r"if it is (\S+), moved: (?:rename or delete (\S+), then: )?(tessr relink \1 \S+); "
                     r"if it is a new document: (tessr adopt \S+) --plan")


def _in_turn(line: str, fresh: str) -> list[str]:
    return line.replace("<a new name>", fresh).replace("<that new name>", fresh).split(" && ")


def actions(line: str, fresh: str) -> tuple[list[str], list[str]] | None:
    """The commands of the first action of a choice of ADR-5.2, then those of the second, `<a new name>` being `fresh`
    and `retitle <path>` an edit that `Names.run` makes; None of a line that is none of its four choices, nor the `git
    mv` of a new document alone, nor the round that puts names back."""
    if found := asked(line):
        return _in_turn(found[0], fresh), [f"retitle {path}" for path in found[1]]
    if re.fullmatch(PUT_BACK + r"git mv \S+ <a new name>( && git mv .+)+", line):
        commands = _in_turn(line.removeprefix(PUT_BACK), fresh)
        return commands, commands
    if found := _PUT_OVER.fullmatch(line):
        return [found[1]], [found[2]]
    if found := _NEW_OR_REWRITTEN.fullmatch(line):
        return [found[2].replace("<a new name>", fresh)], [found[3].replace("<a new name>", fresh)]
    if found := _BESIDE.fullmatch(line):
        return [*([f"git mv {found[2]} {fresh}"] if found[2] else []), found[3]], [found[4]]
    if re.fullmatch(NEW_NAME + r"git mv \S+ <a new name>", line):
        commands = _in_turn(line.removeprefix(NEW_NAME), fresh)
        return commands, commands
    return None


# -- one repository --------------------------------------------------------------------------------------------------

def _built(builder: World, name: str, remote: bool, registries: str, files: dict[str, str], adopted: list[str]) -> Path:
    """`<root>/<name>/clone`, on `main`, each file of `adopted` numbered in turn; with `remote`, its `origin` is
    `<root>/<name>/remote.git`."""
    if remote:
        repo = builder.clone(builder.seeded_remote(registries, files, name=f"{name}/remote.git"), f"{name}/clone")
        converged = builder.tessr(repo, "setup", "converge")
        assert converged.code == 0, converged.err
    else:
        repo = local_repo_with(builder, files, registries=registries, name=f"{name}/clone")
    for path in adopted:
        service = Service(repo)
        service.begin_operation()
        if path not in {node["path"] for node in service.graph("worktree")["nodes"]}:  # a name that states it gave it
            service.adopt([path], False)
    assert builder.git(repo, "status", "--porcelain") == "", "the numbers are in the Ledger alone"
    if remote:
        builder.git(repo, "fetch", "-q", "origin", *VIEW)
    return builder.root / name


class Names:
    """A repository whose `main` binds DEC-5 at `old.md`, DEC-6 at `other.md` and, when asked, DEC-7 at `last.md`, and
    its branch `work`. With `remote`, a clone of a bare `origin` that holds them. Each request is asked of a `Service`
    built for it, so nothing one keeps in memory reaches the next."""

    def __init__(self, world, numbers: Iterable[int] = (5, 6), remote: bool = False, registries: str = REGISTRIES,
                 texts: dict[str, str] | None = None, extra: dict[str, str] | None = None, drafting: bool = False,
                 at_root: str = "names"):
        self.world, self.remote = world, remote
        self.numbers = list(range(5, 5 + len(texts))) if texts is not None else sorted(numbers)
        texts = texts if texts is not None else {HOMES[number]: document(number) for number in numbers}
        files = {at(name): text for name, text in {**texts, **(extra or {})}.items()}
        adopted = [at(name) for name in texts]
        key = hashlib.sha256(json.dumps([at_root, remote, registries, files, adopted]).encode()).hexdigest()[:16]
        self.root = world.from_template(at_root, f"names-{key}",
                                        lambda builder, name: _built(builder, name, remote, registries, files, adopted))
        world.clones.remove(self.root)
        self.repo: Path = self.root / "clone"
        world.clones.append(self.repo)
        if remote:
            self.git("remote", "set-url", "origin", str(self.root / "remote.git"))
        self.branch("work")
        if drafting:
            self.service.draft_start()
            self.commit("Draft every act")

    def colleague(self, name: str) -> Names:
        """The same repository through a clone of `origin` that never saw a branch made here, on its own `work`."""
        other = copy.copy(self)
        other.repo = self.world.clone(self.root / "remote.git", name)
        other.fetch()
        other.branch("work")
        return other

    # -- acts --------------------------------------------------------------------------------------------------------

    @property
    def service(self) -> Service:
        service = Service(self.repo)
        service.begin_operation()
        return service

    @property
    def main(self) -> str:
        """The default branch as a `next:` names it."""
        return "origin/main" if self.remote else "main"

    def git(self, *args: str) -> str:
        return self.world.git(self.repo, *args)

    def branch(self, name: str, start: str | None = None) -> None:
        self.git("checkout", "-q", "-b", name, *([start] if start else []))

    def fetch(self) -> None:
        if self.remote:
            self.git("fetch", "-q", "origin", "+refs/heads/*:refs/remotes/origin/*", *VIEW)

    def commit(self, message: str = "an act") -> None:
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", message)

    def write(self, name: str, text: str) -> None:
        write_lf(self.repo / at(name), text)

    def text(self, name: str) -> str:
        return (self.repo / at(name)).read_bytes().decode("utf-8")

    def append(self, name: str, line: str = "\nOne more line of this document alone.\n") -> None:
        self.write(name, self.text(name) + line)

    def retitle(self, name: str, title: str | None = None) -> None:
        """The first line of `name` alone changed, to `title` or to its own with a word more."""
        first, _, rest = self.text(name).partition("\n")
        self.write(name, f"# {title}\n{rest}" if title else f"{first}, as numbered\n{rest}")

    def holds(self, files: dict[str, str | None]) -> None:
        """Each name written with its text, or deleted (None), and all staged: the act as one step."""
        for name, text in files.items():
            if text is None:
                (self.repo / at(name)).unlink()
            else:
                self.write(name, text)
        self.git("add", "-A")

    def renamed(self, pairs: list[tuple[str, str]], commits: int = 1) -> None:
        """Every rename of `pairs`, in order and staged. With two commits, the last rename is a commit of its own and
        both are made; with one, nothing is committed."""
        for index, (name, to) in enumerate(pairs):
            if commits == 2 and index == len(pairs) - 1:
                self.commit("the first renames")
            self.git("mv", at(name), at(to))
        if commits == 2:
            self.commit("the last rename")

    def run(self, line: str) -> None:
        """One `next:` run as printed; an adoption's plan is run as the adoption it plans, and `retitle` is an edit."""
        words = shlex.split(line)
        if words[0] == "retitle":
            self.retitle(words[1])
            self.git("add", "-A")
            return
        if words[:2] == ["tessr", "relink"]:
            assert len(words) == 4, line
            self.service.relink(words[2], words[3])
        elif words[:2] == ["tessr", "retire"]:
            assert len(words) == 5 and words[3] == "--by", line
            self.service.retire(words[2], "", by=words[4])
        elif words[:2] == ["tessr", "adopt"]:
            assert words[3:] in ([], ["--plan"]), line
            self.service.adopt([words[2]], False)
        else:
            assert words[0] == "git", f"no command this world runs: {line}"
            self.git(*words[1:])
        self.git("add", "-A")

    def land(self, how: str) -> None:
        """`work`, committed, landed on `main`; by a rebase, a merge or a squash, after a commit of `main`'s own."""
        self.git("checkout", "-q", "main")
        if how != "fast-forward":
            self.write("docs/beside.md", "# Beside\n")
            self.commit("a commit of main's own")
        if how == "rebase":
            self.git("checkout", "-q", "work")
            self.git("rebase", "-q", "main")
            self.git("checkout", "-q", "main")
        if how == "squash":
            self.git("merge", "-q", "--squash", "work")
            self.commit("work, squashed")
        else:
            self.git("merge", "-q", *(["--no-ff", "-m", "Merge work"] if how == "merge" else ["--ff-only"]), "work")
        self.push()

    def rows(self) -> list[str]:
        """The rows of the Ledger, as its file holds them."""
        home = self.root / "remote.git" if self.remote else self.repo
        return (self.world.ledger_file(home, "refs/tessera/alloc/adr", "entries") or "").splitlines()

    def row(self, number: int) -> str:
        return next(line for line in self.rows() if line.split("\t")[0] == str(number))

    # -- readings ----------------------------------------------------------------------------------------------------

    def answer(self, tree: str = "staged", changed: bool = False) -> dict:
        return self.service.check(tree, changed, None)

    def errors(self, tree: str = "staged", changed: bool = False) -> list[dict]:
        return self.answer(tree, changed)["errors"]

    def lines(self, tree: str = "staged", changed: bool = False) -> dict[tuple[str, str], str]:
        """The `next:` of each finding, by its code and its location."""
        errors = self.errors(tree, changed)
        found = {(error["code"], error["location"]): error["next"] for error in errors}
        assert len(found) == len(errors), f"two findings of one code at one place: {errors}"
        return found

    def refusal(self, act) -> dict:
        """The one refusal of `act`, a call that must be refused."""
        try:
            answered = act()
        except TesseraError as refused:
            assert len(refused.diagnostics) == 1, refused
            return refused.diagnostics[0].to_json()
        raise AssertionError(f"not refused: {answered}")

    def on_main(self, act: Callable[[], None], message: str = "an act of main's own") -> None:
        """`act` committed on `main` and pushed, then `work` restarted there."""
        self.git("checkout", "-q", "main")
        act()
        self.commit(message)
        self.push()
        self.git("checkout", "-q", "-B", "work")

    def recorded(self) -> None:
        """What `main` holds recorded by `tessr sync`, and what that wrote committed."""
        self.on_main(lambda: self.service.sync(), "what sync wrote")
        assert not [line for line in self.moves() if line.startswith("relink")], "recorded, the lines go"

    def lands(self, how: str, ends: dict[str, tuple[str, str]]) -> None:
        """`work` landed: nothing is found and each id of `ends` is where it says, before `tessr sync` and after it."""
        numbers = [int(entry[4:]) for entry in ends]
        self.land(how)
        assert (self.errors("default"), self.ends(*numbers, tree="default")) == ([], ends), f"landed by a {how}"
        self.recorded()
        assert (self.errors("default"), self.ends(*numbers, tree="default")) == ([], ends), "once recorded"

    def push(self) -> None:
        """`main` pushed and fetched, in a repository with a remote."""
        if self.remote:
            self.git("push", "-q", "origin", "main")
            self.fetch()

    def retired_on_main(self, number: int, recorded: bool) -> None:
        """`number` retired on `main`, as a line that no sync has recorded or in the Ledger, `work` restarted there."""
        self.git("checkout", "-q", "main")
        self.service.retire(f"DEC-{number}", "", force=True, now=recorded)
        self.commit(f"DEC-{number} retired")
        self.push()
        self.git("checkout", "-q", "-B", "work")

    def typed(self, *lines: tuple[int, str]) -> None:
        """A relink line for each (number, name) added to the moves file by an editor, and staged."""
        held = self.moves() + [line_of(number, name) for number, name in lines]
        self.write(MOVES, "".join(f"{line}\n" for line in held))
        self.git("add", "-A")

    def untyped(self, *numbers: int) -> None:
        """The relink lines of `numbers` deleted from the moves file by an editor, and staged."""
        gone = tuple(f"relink\tDEC-{number}\t" for number in numbers)
        self.write(MOVES, "".join(f"{line}\n" for line in self.moves() if not line.startswith(gone)))
        self.git("add", "-A")

    def told(self, kind: str, *arguments: str) -> list[str]:
        """The lines `notice[<kind>]` that `tessr check` prints."""
        ran = self.world.tessr(self.repo, "check", *arguments)
        return [line for line in (ran.out + ran.err).splitlines() if line.startswith(f"tessr: notice[{kind}]")]

    def folder(self, tree: str) -> dict[str, str]:
        """The title of each file of the folder in `tree`."""
        listed = self.git("ls-files", FOLDER) if tree == "staged" else self.git(
            "ls-tree", "-r", "--name-only", "HEAD" if tree == "HEAD" else self.main, FOLDER)
        return {path: title_of(self.held(path, tree)) for path in listed.splitlines()}

    def wrong_offers(self, tree: str = "staged", titles: dict[int, str] | None = None) -> list[str]:
        """Each `next:` of `check` and of `resolve` that offers a number a file ADR-5.2 withholds: another number's
        document, or any file but its own document where that stands. `titles` holds the title each number was given
        under, those of the documents `main` began with when absent."""
        titles, held = titles or {number: SUBJECTS[number] for number in self.numbers}, self.folder(tree)
        printed = [error["next"] for error in self.errors(tree)]
        printed += [end[1] for end in self.ends(*titles, tree=tree).values() if end[0].startswith("E-")]
        return [f"{entry} the file {path}, \"{held[path]}\": {line}"
                for line in printed for entry, path in sorted(offers(line)) if held[path] != titles[int(entry[4:])]
                and (held[path] in titles.values() or titles[int(entry[4:])] in held.values())]

    def moves(self) -> list[str]:
        path = self.repo / MOVES
        return path.read_text("utf-8").splitlines() if path.exists() else []

    def held(self, path: str, tree: str) -> str:
        if tree == "worktree":
            return self.text(path)
        revision = {"HEAD": "HEAD:", "default": f"{self.main}:", "staged": ":"}[tree]
        return self.git("show", f"{revision}{path}")

    def ends(self, *numbers: int, tree: str = "staged") -> dict[str, tuple[str, str]]:
        """Each id of `numbers` with the path `tessr resolve` answers and the title the file holds there; for an id it
        refuses, the refusal's code and `next:`."""
        found = {}
        for number in numbers:
            try:
                path = self.service.resolve(f"DEC-{number}", tree)["path"]
            except TesseraError as refused:
                found[f"DEC-{number}"] = (refused.diagnostics[0].code, refused.diagnostics[0].next)
            else:
                found[f"DEC-{number}"] = (path, title_of(self.held(path, tree)))
        return found


def own(**names: str) -> dict[str, tuple[str, str]]:
    """What `Names.ends` reads when each document stands where it is said to: `own(_5="other", _6="third")`."""
    return {f"DEC-{key[1:]}": (at(name), SUBJECTS[int(key[1:])]) for key, name in names.items()}


SHIFT = [("other", "third"), ("old", "other")]
EXCHANGE = [("old", "between"), ("other", "old"), ("between", "other")]
TURN = [("old", "between"), ("last", "old"), ("other", "last"), ("between", "other")]
"""The renames of a shift, of an exchange through a third name, and of three names that turn."""
ENDS = {"shift": own(_5="other", _6="third"), "exchange": own(_5="other", _6="old"),
        "turn": own(_5="other", _6="last", _7="old")}
ACTS = {"shift": SHIFT, "exchange": EXCHANGE, "turn": TURN}


def exchanged(world, act: str, commits: int = 1, **options) -> Names:
    """A repository whose branch `work` holds `act`, one of `ACTS`, staged, or in two commits."""
    names = Names(world, numbers=sorted(int(entry[4:]) for entry in ENDS[act]), **options)
    names.renamed(ACTS[act], commits)
    return names


def refused(act: str) -> dict[tuple[str, str], tuple[str, tuple[str, ...]]]:
    """What `check` says of `act`, any file of it edited or not, as `answered` reads it: the relink of each number that
    moved, and the files that the choice asks a new title of, none in a shift."""
    homes = {"DEC-5": at("old"), "DEC-6": at("other"), "DEC-7": at("last")}
    asks = () if act == "shift" else tuple(sorted(homes[entry] for entry in ENDS[act]))
    found = {("E-ENTRY-UNBOUND", homes[entry]): (f"tessr relink {entry} {path}", asks)
             for entry, (path, _) in ENDS[act].items()}
    if act == "shift":
        found["E-ENTRY-UNREGISTERED", at("third")] = (relink(6, "third"), ())
    return found


def answered(lines: dict[tuple[str, str], str]) -> dict[tuple[str, str], tuple[str, tuple[str, ...]]]:
    """Each line of `Names.lines` as its first action and the files it asks a new title of, in the order it names them."""
    return {key: (choice[0], tuple(choice[1])) if (choice := asked(line)) else (line, ()) for key, line in lines.items()}


def relinks(act: str) -> list[str]:
    """The line of each number `act` moved, in the numbers' order."""
    return [f"tessr relink {entry} {path}" for entry, (path, _) in ENDS[act].items()]


def numbers(act: str) -> list[int]:
    return [int(entry[4:]) for entry in ENDS[act]]


def files(act: str) -> list[str]:
    """The names that hold a document of `act` once it is made."""
    return [Path(path).stem for path, _ in ENDS[act].values()]


def with_its_lines(world, act: str, commits: int = 1, **options) -> Names:
    """`exchanged`, its lines run as printed and committed with it."""
    names = exchanged(world, act, commits, **options)
    for line in relinks(act):
        names.run(line)
    names.commit("the lines")
    return names


ADOPTING = "\n[policy]\nadopt_on_commit = true\n"
"""The hook that adopts, for the registries of a `Names`."""


def hooked(world, names: Names, tmp_path) -> list[str]:
    """The lines a commit prints when the hook that adopts refuses it; the Ledger stays as it was."""
    rows = names.rows()
    names.git("add", "-A")
    assert world.tessr(names.repo, "setup", "hooks").code == 0
    commit = run_bounded(["git", "commit", "-q", "-m", "an act"], cwd=names.repo, env={**world.env, **shim(tmp_path)},
                         capture_output=True, encoding="utf-8")
    said = commit.stdout + commit.stderr
    assert commit.returncode != 0, said
    assert names.rows() == rows, said
    return said.splitlines()
