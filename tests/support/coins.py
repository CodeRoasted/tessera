"""The world of the tests on a number and its document (ADR-5.2, *A place keeps its Entry's document*): a remote whose
`main` holds COIN-1 "Alpha" and COIN-2 "Beta", and two authors, each with a clone, in the three kinds of place that say
only the number: a table keyed by its id, a file of heading rows, and a folder of files named by their number.

A path alone looks right when it is wrong, so every end is read as id, place and title (`Clone.ends`). The sentences of
the contract are written here once, from ADR-26.2.24.7 and ADR-5.2, never read back from the product."""

from __future__ import annotations

import hashlib
import re
import shlex
import shutil
from collections.abc import Callable
from pathlib import Path

from support.scratch import VIEW
from support.world import World, local_repo_with, write_lf
from tessr.engine.service import MintRequest, Service
from tessr.foundation.errors import TesseraError

KINDS = ("table", "heading", "file")
MOVES = ".tessera/moves"
LEDGER = "refs/tessera/alloc/coins"
STORAGE = {
    "table": 'kind = "file"\npath = "docs/coins.md"\n\n[registries.coins.rows]\non = "table"\ncolumn = "Id"\n'
             'key = "id"\ntitle_column = "Name"\n',
    "heading": 'kind = "file"\npath = "docs/coins.md"\n\n[registries.coins.rows]\non = "heading"\nlevel = 2\n',
    "file": 'kind = "directory"\npath = "docs/coins"\nfile_name = "{PREFIX}-{n}.md"\n',
}
Row = tuple[int, str, str]
"""A document: its number, its title and its text, which is one line."""
FIRST: list[Row] = [(1, "Alpha", "a"), (2, "Beta", "b")]
"""What `main` holds at the start."""
HERS, HIS = "The first author's text.", "The second author's text."


def registries(kind: str) -> str:
    return ('schema = 15\n\n[project]\nname = "coins"\n\n[registries.coins]\nprefix = "COIN"\ntitle = "Coins"\n'
            f"counter_start = 1\n\n[registries.coins.storage]\n{STORAGE[kind]}")


def storage(kind: str) -> str:
    """The path of the Registry: its file, or its folder."""
    return "docs/coins" if kind == "file" else "docs/coins.md"


def place(kind: str, number: int) -> str:
    return f"docs/coins/COIN-{number}.md" if kind == "file" else f"docs/coins.md#COIN-{number}"


def page(number: int, title: str, body: str) -> str:
    return f"# COIN-{number} — {title}\n\n{body}\n"


def written(kind: str, rows: list[Row]) -> str:
    """The file of a File registry that holds `rows`, in their order; one number may stand twice."""
    if kind == "table":
        return "# Coins\n\n| Id | Name | Note |\n|---|---|---|\n" + "".join(
            f"| COIN-{number} | {title} | {body} |\n" for number, title, body in rows)
    return "# Coins\n" + "".join(f"\n## COIN-{number} — {title}\n\n{body}\n" for number, title, body in rows)


def read(kind: str, text: str) -> list[Row]:
    """The rows `text` holds: `written` read back."""
    if kind == "table":
        found = re.findall(r"^\| COIN-(\d+) \| (.*?) \| (.*?) ?\|$", text, re.M)
        return [(int(number), title.strip(), body.strip()) for number, title, body in found]
    parts = re.split(r"^## COIN-(\d+) — (.*)$", text, flags=re.M)
    return [(int(number), title, body.strip()) for number, title, body in zip(parts[1::3], parts[2::3], parts[3::3])]


# -- the sentences of the contract -----------------------------------------------------------------------------------

def _of(kind: str) -> str:
    return "file" if kind == "file" else "row"


def way_out(kind: str, number: int, title: str) -> str:
    """The second action: a number of its own for the document `title`, and for the citations that mean it."""
    cited = f"change each citation of COIN-{number} that means it: "
    if kind == "file":
        return (f"take COIN-{number} out of its name and its first line, adopt it with this, then {cited}"
                "tessr adopt <its path> --plan")
    return f"move its text into the row that this writes, delete it here, and {cited}tessr mint coins {title}"


def relink(kind: str, number: int) -> str:
    return f"tessr relink COIN-{number} {place(kind, number)}"


def choice(kind: str, number: int, given: str, title: str) -> str:
    return (f'if it is COIN-{number}, "{given}": {relink(kind, number)}; if it is a new document: '
            f"{way_out(kind, number, title)}")


def edited_or_new(kind: str, number: int, title: str) -> str:
    """The choice of two rows with one key."""
    return f"if it is COIN-{number}, edited: make the two rows one; if it is a new document: {way_out(kind, number, title)}"


STANDINGS = {"landed": 'is "{was}" on {main}', "deleted": 'was "{was}" on {main}', "given": 'was given to "{was}"',
             "retired": 'was "{was}" and is retired'}


def another(kind: str, number: int, standing: str, was: str, main: str = "origin/main") -> str:
    """The message of a second document at the place of `number`, whose own document was titled `was`."""
    told = STANDINGS[standing].format(was=was, main=main)
    return f"COIN-{number} {told}, and the {_of(kind)} added at its place is another document"


def refusal(kind: str, number: int, standing: str, was: str, title: str, main: str = "origin/main"
            ) -> tuple[str, str, str]:
    """The code, the whole sentence and the `next:` of the finding at the second document `title`: the choice only
    where the default branch holds no document at the place and the Entry is not retired."""
    asks = standing in ("given", "deleted")
    return ("E-ENTRY-UNREGISTERED",
            f"{another(kind, number, standing, was, main)}; expected COIN-{number}'s document, found \"{title}\".",
            choice(kind, number, was, title) if asks else way_out(kind, number, title))


def told(kind: str, number: int, was: str, title: str, how: str, main: str = "origin/main", of: int | None = None
         ) -> tuple[dict, list[str]]:
    """The item of `retitled` and the printed lines of `notice[title]`: `landed` where the default branch holds the
    document, or held it, `asks` where it never did, `line` where the tree holds the relink line. `of` is the number whose
    title the document has now."""
    item = {"id": f"COIN-{number}", "path": place(kind, number), "was": was, "title": title}
    end = "if this is another document, it needs a number of its own"
    head = f"tessr: notice[title]: COIN-{number} "
    if how == "landed":
        whose, of_ = (f", the title of COIN-{of}", {"of": f"COIN-{of}"}) if of else ("", {})
        return {**item, "on": main, **of_}, [f'{head}was "{was}" on {main} and is "{title}" here{whose}; {end}']
    if how == "line":
        return item, [f'{head}was given to "{was}" and is "{title}" here; {end}']
    then = f"if it is still that document: {relink(kind, number)}; if it is another: {way_out(kind, number, title)}"
    return {**item, "next": then}, [f'{head}was given to "{was}" and is "{title}" here: once a squash or an amend of '
                                    "yours erases the first title, check asks whose document it is", f"  next: {then}"]


# -- one author's clone ----------------------------------------------------------------------------------------------

class Clone:
    """One author's clone. Each request is asked of a `Service` built for it, so nothing one keeps in memory reaches
    the next. No hook is installed: a commit here is the one `check` has to judge."""

    def __init__(self, world, repo: Path, kind: str, remote: bool = True):
        self.world, self.repo, self.kind, self.remote = world, repo, kind, remote

    @property
    def main(self) -> str:
        """The default branch as a message names it."""
        return "origin/main" if self.remote else "main"

    @property
    def service(self) -> Service:
        service = Service(self.repo)
        service.begin_operation()
        return service

    def git(self, *args: str, check: bool = True) -> str:
        return self.world.git(self.repo, *args, check=check)

    # -- the documents of the working tree

    def rows(self, revision: str | None = None) -> list[Row]:
        """Every document that states its number, of the working tree or of `revision`."""
        if self.kind != "file":
            path = storage(self.kind)
            text = self.git("show", f"{revision}:{path}") if revision else (self.repo / path).read_text("utf-8")
            return read(self.kind, text)
        listed = (self.git("ls-tree", "-r", "--name-only", revision, "docs/coins").split() if revision else
                  [path.relative_to(self.repo).as_posix() for path in (self.repo / "docs/coins").glob("COIN-*.md")])
        found = []
        for path in listed:
            if number := re.fullmatch(r"docs/coins/COIN-(\d+)\.md", path):
                text = self.git("show", f"{revision}:{path}") if revision else (self.repo / path).read_text("utf-8")
                head, _, body = text.partition("\n")
                found.append((int(number[1]), re.sub(r"^# (COIN-\d+ — )?", "", head), body.strip()))
        return sorted(found)

    def holds(self, rows: list[Row]) -> None:
        """The Registry left with `rows` alone, in their order."""
        if self.kind != "file":
            write_lf(self.repo / storage(self.kind), written(self.kind, rows))
            return
        for path in (self.repo / "docs/coins").glob("COIN-*.md"):
            path.unlink()
        for number, title, body in rows:
            write_lf(self.repo / place("file", number), page(number, title, body))

    def put(self, number: int, title: str, body: str | None = None) -> None:
        """The document `title` at `number`, in place of the one there, else after the last."""
        row = (number, title, f"What is said of {title}." if body is None else body)
        rows = self.rows()
        self.holds([row if each[0] == number else each for each in rows] if number in {each[0] for each in rows}
                   else [*rows, row])

    def drop(self, number: int) -> None:
        kept = [row for row in self.rows() if row[0] != number]
        assert len(kept) < len(self.rows()), f"no COIN-{number} to delete"
        self.holds(kept)

    def write(self, path: str, text: str) -> None:
        write_lf(self.repo / path, text)

    def text(self, path: str) -> str:
        return (self.repo / path).read_bytes().decode("utf-8")

    def moves(self) -> list[str]:
        return self.text(MOVES).splitlines() if (self.repo / MOVES).exists() else []

    # -- acts

    def branch(self, name: str, start: str | None = None) -> None:
        """A new branch at `start`, the default branch's commit when None, whatever stood in the tree dropped."""
        self.git("checkout", "-q", "-f", "-B", name, "--no-track", start or self.main)

    def save(self, message: str = "an act") -> str:
        """Everything committed; a step that changes nothing is a mistake of the test."""
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    def stage(self) -> None:
        self.git("add", "-A")

    def did(self, number: int, title: str, body: str | None = None) -> str:
        """`put`, committed."""
        self.put(number, title, body)
        return self.save(f"COIN-{number} is {title}")

    def mint(self, title: str) -> int:
        """`tessr mint coins <title>`; its number. The document it writes stands in the working tree."""
        minted = self.service.mint([MintRequest("coins", title, False)])[0]
        if isinstance(minted, TesseraError):
            raise minted
        return int(minted["id"].removeprefix("COIN-"))

    def minted(self, title: str = "Gamma", body: str = HERS) -> int:
        """`mint`, its text written, committed: the first commit of a number holds its title."""
        number = self.mint(title)
        self.put(number, title, body)
        self.save(f"mint {title}")
        return number

    def adopt(self, path: str) -> dict:
        return self.service.adopt([path], False)

    def sync(self) -> dict:
        return self.service.sync()

    def run(self, line: str) -> None:
        """One printed `tessr` command run as printed; an adoption's plan as the adoption it plans."""
        words = shlex.split(line)
        assert words[0] == "tessr" and "<" not in line, f"no command to run as printed: {line}"
        if words[1] == "relink":
            assert len(words) == 4, line
            self.service.relink(words[2], words[3])
        elif words[1] == "mint":
            assert len(words) == 4, line
            self.service.mint([MintRequest(words[2], words[3], False)])
        else:
            assert words[1] == "adopt" and words[3:] in ([], ["--plan"]), line
            self.service.adopt([words[2]], False)

    def own_number(self, number: int, title: str, line: str) -> int:
        """The second action of `line` done: the document `title` at `number` given a number of its own, its text moved
        with it, and the citations of `n.md` that meant it changed. Its new number."""
        body = next(body for each, name, body in self.rows() if (each, name) == (number, title))
        action = line[line.index("take " if self.kind == "file" else "move "):]
        assert action == way_out(self.kind, number, title), line
        command = action.rsplit(": ", 1)[1]
        if self.kind == "file":
            path = f"docs/coins/{title.lower()}.md"
            self.git("add", "-A")
            self.git("mv", place("file", number), path)
            self.write(path, self.text(path).replace(f"COIN-{number} — ", "", 1))
            self.run(command.replace("<its path>", path))
        else:
            self.run(command)
            own = max(each for each, name, _ in self.rows() if name == title)
            assert own != number, f"{line} gave no number"
            self.holds([(own, title, body) if each == own else (each, name, text) for each, name, text in self.rows()
                        if (each, name) != (number, title)])
        own = max(self.numbers())
        if (self.repo / "n.md").exists():
            self.write("n.md", self.text("n.md").replace(f"COIN-{number}", f"COIN-{own}"))
        return own

    def fetch(self) -> None:
        """What the remote holds, its branches and its ledgers, by git alone."""
        self.git("fetch", "-q", "--prune", "origin", "+refs/heads/*:refs/remotes/origin/*", *VIEW)

    def push(self, to: str) -> None:
        self.git("push", "-q", "-f", "origin", f"HEAD:refs/heads/{to}")
        self.fetch()

    def on_main(self, act: Callable[[], object], message: str = "an act of main's own") -> str:
        """`act` committed on `main` and pushed, the branch at hand left as it was."""
        here = self.git("symbolic-ref", "--short", "HEAD")
        assert here != "main" and self.git("status", "--porcelain") == "", "an act on main starts from a clean branch"
        self.git("checkout", "-q", "main")
        if self.remote:
            self.git("reset", "-q", "--hard", "origin/main")
        act()
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", message)
        if self.remote:
            self.push("main")
        self.git("checkout", "-q", here)
        return self.git("rev-parse", "main")

    def land(self, how: str = "merge") -> None:
        """The branch at hand landed on `main`, by the host's merge or its squash; it is still checked out after it."""
        here = self.git("symbolic-ref", "--short", "HEAD")

        def lands() -> None:
            if how == "squash":
                self.git("merge", "-q", "--squash", here)
            else:
                self.git("merge", "-q", "--no-ff", "-m", f"Merge {here}", here)

        self.on_main(lands, f"{here}, landed by a {how}")

    def merge(self, revision: str, keep: str | list[Row]) -> None:
        """`revision` merged, whatever git makes of the Registry replaced by what the author kept: his own side,
        `ours`; the other's, `theirs`; or the rows listed. Every other file is as git merged it."""
        rows = {"ours": lambda: self.rows("HEAD"), "theirs": lambda: self.rows(revision)}[keep]() \
            if isinstance(keep, str) else keep
        self.git("merge", "-q", "--no-ff", "--no-commit", revision, check=False)
        assert self.git("rev-parse", "-q", "--verify", "MERGE_HEAD"), f"no merge of {revision}"
        self.holds(rows)
        left = [path for path in self.git("diff", "--name-only", "--diff-filter=U").split()
                if not path.startswith("docs/coins")]
        assert left == [], f"unmerged beside the Registry: {left}"
        self.git("add", "-A")
        self.git("commit", "-q", "-m", f"Merge {revision}")

    def squash(self, onto: str | None = None) -> None:
        """The author's own squash: his branch's tree in one commit after the default branch's."""
        self.git("reset", "-q", "--soft", onto or self.main)
        self.git("commit", "-q", "-m", "one commit")

    # -- readings

    def answer(self, tree: str = "HEAD", changed: bool = False) -> dict:
        return self.service.check(tree, changed, None)

    def errors(self, tree: str = "HEAD") -> list[dict]:
        answer = self.answer(tree)
        return [*answer["errors"], *answer.get("unfinished", [])]

    def found(self, tree: str = "HEAD") -> list[tuple[str, str, str]]:
        """Each finding: its code, its whole sentence and its `next:`."""
        return [(error["code"], f"{error['message']}; expected {error['expected']}, found {error['found']}.",
                 error["next"]) for error in self.errors(tree)]

    def verdict(self, tree: str = "HEAD") -> tuple[list[tuple[str, str, str]], list[dict]]:
        """Each finding, then each changed title told."""
        answer = self.answer(tree)
        errors = [*answer["errors"], *answer.get("unfinished", [])]
        return ([(error["code"], f"{error['message']}; expected {error['expected']}, found {error['found']}.",
                  error["next"]) for error in errors], answer.get("retitled", []))

    def refused(self, act: Callable[[], object]) -> dict:
        """The one refusal of `act`, a call that must be refused."""
        try:
            answered = act()
        except TesseraError as refused:
            assert len(refused.diagnostics) == 1, refused
            return refused.diagnostics[0].to_json()
        raise AssertionError(f"not refused: {answered}")

    def numbers(self) -> list[int]:
        """Every number the Ledger this clone fetched has given."""
        head = "refs/tessera/fetched/origin/coins" if self.remote else LEDGER
        counter = self.service.status()["registries"][0]["counter"]
        assert self.git("rev-parse", head)
        return [*range(1, counter + 1)]

    def ends(self, *numbers: int, tree: str = "HEAD") -> dict[int, tuple[str, str]]:
        """Each of `numbers` with the place it leads to and the title of the document there; for one that leads
        nowhere, the refusal's code, or the state of a retired one, and an empty title."""
        found = {}
        revision = {"HEAD": "HEAD", "default": self.main, "staged": "", "worktree": None}[tree]
        for number in numbers:
            try:
                node = self.service.resolve(f"COIN-{number}", tree)
            except TesseraError as refused:
                found[number] = (refused.diagnostics[0].code, "")
                continue
            if "lines" not in node:
                found[number] = (node["state"], "")
                continue
            path, (first, _) = node["path"], node["lines"]
            text = self.text(path) if revision is None else self.git("show", f"{revision}:{path}")
            head = text.split("\n")[first - 1]
            if self.kind == "table":
                key, title = [cell.strip() for cell in head.strip("| ").split("|")][:2]
            else:
                named = re.fullmatch(r"#+ (?:(COIN-\d+) — )?(.*)", head)
                assert named, f"COIN-{number} leads to {path}:{first}, {head!r}"
                key, title = named.groups()
            found[number] = (path if self.kind == "file" else f"{path}#{key}", title)
        return found

    def cited(self, tree: str = "HEAD") -> str:
        """The title of the document that the one citation of `n.md` leads to."""
        number = int(re.findall(r"COIN-(\d+)", self.text("n.md"))[0])
        return self.ends(number, tree=tree)[number][1]


# -- the repository of two authors -------------------------------------------------------------------------------------

class Coins:
    """The remote and its two clones, `a` and `b`, each on `main`, every Ledger fetched. `configured` changes the
    configuration, `rows` what `main` holds, `files` what it holds beside the Registry."""

    def __init__(self, world, kind: str, configured: Callable[[str], str] = lambda text: text,
                 rows: list[Row] | None = None, files: dict[str, str] | None = None, at_root: str = "coins"):
        text = configured(registries(kind))
        rows = FIRST if rows is None else rows
        files = files or {}
        key = hashlib.sha256(repr((at_root, kind, text, rows, sorted(files.items()))).encode()).hexdigest()[:16]

        def built(builder: World, name: str) -> Path:
            held = {place(kind, row[0]): page(*row) for row in rows} if kind == "file" else \
                {storage(kind): written(kind, rows)}
            bare = builder.seeded_remote(text, {**held, **files})
            clone = builder.clone(bare, "a")
            converged = builder.tessr(clone, "setup", "converge")
            assert converged.code == 0, converged.err
            if builder.git(clone, "status", "--porcelain"):
                builder.commit_all(clone, "what converge writes")
                builder.git(clone, "push", "-q", "origin", "main")
            builder.git(clone, "fetch", "-q", "origin", *VIEW)
            other = builder.clone(bare, "b")
            builder.git(other, "fetch", "-q", "origin", *VIEW)
            builder.stop_all()
            (builder.root / name).mkdir()
            for source, to in ((bare, "remote.git"), (clone, "a"), (other, "b")):
                shutil.move(source, builder.root / name / to)
                if source in builder.clones:
                    builder.clones.remove(source)
            return builder.root / name

        root = world.from_template(at_root, f"coins-{key}", built)
        world.clones.remove(root)
        self.world, self.kind, self.root, self.bare = world, kind, root, root / "remote.git"
        world.owned.add(self.bare)
        self.a, self.b = (Clone(world, root / name, kind) for name in ("a", "b"))
        for each in (self.a, self.b):
            world.clones.append(each.repo)
            each.git("remote", "set-url", "origin", str(self.bare))

    def op(self) -> list[str]:
        """The `op` lines of the Ledger's head on the remote."""
        return self.world.git(self.bare, "show", f"{LEDGER}:op").splitlines()


def local(world, kind: str) -> Clone:
    """One repository in Local mode, whose `main` holds the same two documents: no remote, and one working tree."""
    held = {place(kind, row[0]): page(*row) for row in FIRST} if kind == "file" else {storage(kind): written(kind, FIRST)}
    repo = local_repo_with(world, held, registries=registries(kind), name="local")
    if world.git(repo, "status", "--porcelain"):
        world.commit_all(repo, "what converge writes")
    return Clone(world, repo, kind, remote=False)


def two_numbers(world, kind: str, **options) -> tuple[Clone, Clone]:
    """The first author has minted COIN-3 "Gamma" on her branch `first` and pushed it; the second, his ledgers fetched,
    has written by hand COIN-3 "Delta" on his branch `second`, and `n.md`, which cites it."""
    coins = Coins(world, kind, **options)
    coins.a.branch("first")
    assert coins.a.minted() == 3
    coins.a.push("first")
    coins.b.fetch()
    coins.b.branch("second")
    coins.b.put(3, "Delta", HIS)
    coins.b.write("n.md", "His coin is COIN-3.\n")
    coins.b.save("COIN-3, typed by hand")
    return coins.a, coins.b
