"""Histories of several landings over documents whose file names change (ADR-5.2). One Registry is one history: its author
and a second author's branch act, follow or ignore what `check` prints, and land; then it goes on from there.

The oracle reads git alone. Each document's first line is its own and never changes, so a file is the document its first
line names, and `Tree.truth` holds the document each number was given to. An author knows which of a choice's conditions
is true, by that same line, and runs the action behind it."""

from __future__ import annotations

import itertools
import random
import re
import string
from dataclasses import dataclass, field

from support.world import local_repo_with, run_bounded, write_lf
from tessr.engine.service import Service
from tessr.foundation.errors import TesseraError

HOMES = ("old", "other", "last")
NAMES = (*HOMES, "third", "fourth")
MOVES = ".tessera/moves"
STEPS = 24
FILE = r"[^\s;,]+"


def title(text: str) -> str:
    return text.split("\n", 1)[0].removeprefix("# ")


@dataclass
class History:
    """What one Registry went through, and every fault found on the way."""

    key: str
    told: list[str] = field(default_factory=list)
    faults: list[tuple[str, str]] = field(default_factory=list)
    marks: set[str] = field(default_factory=set)
    over: bool = False
    """Whether git, merging with no conflict, gave a document another's text: no author wrote what stands from there."""

    def fault(self, kind: str, words: str) -> None:
        if self.over:
            return
        if (kind, words) not in self.faults:
            self.faults.append((kind, words))
            self.told.append(f"!! {kind}: {words}")


class Landings:
    """One repository in Local mode, a Registry `t<key>` at `docs/<key>` for each history."""

    def __init__(self, world, histories: int, seed: int, edits: bool = False):
        self.world, self.draw, self.edits = world, random.Random(seed), edits
        self.keys = ["".join(pair) for pair in itertools.product(string.ascii_lowercase, repeat=2)][:histories]
        self.histories = {key: History(key) for key in self.keys}
        self.fresh = itertools.count(1)
        self.said, self.pages = {}, True
        self.landed = 0
        self.unseen = {key: dict(enumerate(HOMES, 1)) for key in self.keys}
        """The name of each number when `main` was last green and right."""
        self.checks = 0
        declared = "".join(f'\n[registries.t{key}]\nprefix = "T{key.upper()}"\ntitle = "Pages {key}"\ncounter_start = 1\n'
                           f'\n[registries.t{key}.storage]\nkind = "directory"\npath = "docs/{key}"\n' for key in self.keys)
        files = {f"docs/{key}/{home}.md": self.page(f"{home} page of {key}") for key in self.keys for home in HOMES}
        self.repo = local_repo_with(world, files, registries=f'schema = 15\n\n[project]\nname = "l"\n{declared}')
        for home in HOMES:
            self.service.adopt([f"docs/{key}/{home}.md" for key in self.keys], False)
        self.truth = {key: {n: f"{home} page of {key}" for n, home in enumerate(HOMES, 1)} for key in self.keys}
        self.ended: dict[str, set[int]] = {key: set() for key in self.keys}

    # -- reading -----------------------------------------------------------------------------------------------------

    @property
    def service(self) -> Service:
        service = Service(self.repo)
        service.begin_operation()
        return service

    def git(self, *args: str) -> str:
        return self.world.git(self.repo, *args)

    def raw(self, *args: str):
        return run_bounded(["git", *args], cwd=self.repo, env=self.world.env, capture_output=True, encoding="utf-8")

    def page(self, subject: str) -> str:
        return f"# {subject}\n\nWhat stands under {subject}, and in no other page.\n"

    def files(self, key: str) -> dict[str, str]:
        """The document at each name of the working tree."""
        return {path.stem: title(path.read_text("utf-8")) for path in sorted((self.repo / f"docs/{key}").glob("*.md"))}

    def errors(self, tree: str) -> dict[str, list[dict]]:
        self.checks += 1
        found: dict[str, list[dict]] = {key: [] for key in self.keys}
        self.lines = self.git("show", f"main:{MOVES}").splitlines() if tree == "default" and self.moves_on_main() \
            else self.moves()
        for error in self.service.check(tree, False, None)["errors"]:
            whose = re.search(r"\bT([A-Z]{2})-\d", " ".join([error["message"], error["next"]]))
            place = error["location"].split("/")
            key = place[1] if place[0] == "docs" else whose[1].lower() if whose else self.of_line(error)
            found[key].append(error)
        return found

    def moves_on_main(self) -> bool:
        return self.raw("cat-file", "-e", f"main:{MOVES}").returncode == 0

    def line(self, error: dict) -> str:
        """The line of the moves file `error` is at, as the check that found it read the file."""
        number = re.match(rf"{re.escape(MOVES)}:(\d+)", error["location"])[1]
        return self.lines[int(number) - 1]

    def of_line(self, error: dict) -> str:
        line = self.line(error)
        return re.search(r"\bT([A-Z]{2})-|docs/([a-z]{2})/", line).group(0).strip("T-").replace("docs/", "").strip("/").lower()

    def bound(self, tree: str) -> dict[str, dict[int, tuple[str, str]]]:
        """For each Registry, the (name, document) each active number is bound to."""
        out: dict[str, dict[int, tuple[str, str]]] = {key: {} for key in self.keys}
        for node in self.service.graph(tree)["nodes"]:
            parsed = re.fullmatch(r"T([A-Z]{2})-(\d+)", node["address"])
            if parsed is None or node.get("state") == "retired" or not node.get("path"):
                continue
            path = node["path"]
            text = self.git("show", f"main:{path}") if tree == "default" else (self.repo / path).read_text("utf-8")
            out[parsed[1].lower()][int(parsed[2])] = (path.split("/")[-1][:-3], title(text))
        return out

    def moves(self) -> list[str]:
        path = self.repo / MOVES
        return path.read_text("utf-8").splitlines() if path.exists() else []

    def keep(self, wanted) -> None:
        lines = [line for line in self.moves() if wanted(line)]
        write_lf(self.repo / MOVES, "".join(f"{line}\n" for line in lines))

    # -- acts --------------------------------------------------------------------------------------------------------

    def rename(self, key: str, pairs: dict[str, str]) -> None:
        """Every rename at once: each document of the left goes to the name on the right."""
        folder = self.repo / f"docs/{key}"
        held = {name: (folder / f"{name}.md").read_bytes() for name in pairs}
        for name in pairs:
            (folder / f"{name}.md").unlink()
        for name, to in pairs.items():
            (folder / f"{to}.md").write_bytes(held[name])

    def new(self, key: str, name: str) -> None:
        write_lf(self.repo / f"docs/{key}/{name}.md", self.page(f"new page {next(self.fresh)} of {key}"))

    def act(self, key: str, who: str) -> list[dict[str, str] | str]:
        """One act of `who` on `key`, told and done."""
        draw, held = self.draw, self.files(key)
        names = sorted(held)
        free = [name for name in NAMES if name not in held]
        kinds = ["nothing", "move", "shift", "shift", "exchange", "exchange", "turn", "page", "shift-page",
                 "move-page", "over", "retire", "retire-shift", *(["edit", "edit-shift"] if self.edits else [])]
        kind = draw.choice(kinds)
        draw.shuffle(names)
        if not self.pages and "page" in kind:
            kind = kind.replace("-page", "").replace("page", "nothing")
        said = kind
        if kind in ("move", "move-page") and names and free:
            to = draw.choice(free)
            self.rename(key, {names[0]: to})
            said += f" {names[0]}>{to}"
            if kind == "move-page":
                self.new(key, names[0])
        elif kind in ("shift", "shift-page", "edit-shift", "retire-shift") and len(names) > 1 and free:
            to = draw.choice(free)
            if kind == "retire-shift":
                self.retire(key, held[names[draw.randrange(2)]])
            self.rename(key, {names[1]: to, names[0]: names[1]})
            said += f" {names[1]}>{to} {names[0]}>{names[1]}"
            if kind == "shift-page":
                self.new(key, names[0])
            if kind == "edit-shift":
                self.edit(key, names[1])
        elif kind == "exchange" and len(names) > 1:
            self.rename(key, {names[0]: names[1], names[1]: names[0]})
            said += f" {names[0]}<>{names[1]}"
        elif kind == "turn" and len(names) > 2:
            self.rename(key, {names[0]: names[1], names[1]: names[2], names[2]: names[0]})
            said += f" {names[0]}>{names[1]}>{names[2]}>"
        elif kind == "page" and free:
            self.new(key, free[0])
            said += f" {free[0]}"
        elif kind == "over" and len(names) > 1:
            if held[names[0]] not in self.truth[key].values():
                # a page with no number, written over a numbered one: that one is rewritten in place
                self.truth[key].update({n: held[names[0]] for n, own in self.truth[key].items() if own == held[names[1]]})
            self.rename(key, {names[0]: names[1]})
            said += f" {names[0]}>>{names[1]}"
        elif kind == "retire" and len(names) > 1:
            gone = draw.random() < 0.5
            self.retire(key, held[names[0]])
            said += f" {names[0]}{' and its file' if gone else ''}"
            if gone:
                (self.repo / f"docs/{key}/{names[0]}.md").unlink()
        elif kind == "edit" and names:
            self.edit(key, names[0])
            said += f" {names[0]}"
        else:
            said = "nothing"
        if kind.startswith("edit"):
            self.histories[key].marks.add("edited")
        self.histories[key].told.append(f"{who}: {said}")

    def edit(self, key: str, name: str) -> None:
        path = self.repo / f"docs/{key}/{name}.md"
        path.write_bytes(path.read_bytes() + f"\nLine {next(self.fresh)} more.\n".encode())

    def retire(self, key: str, document: str) -> None:
        number = next((n for n, held in self.truth[key].items() if held == document and n not in self.ended[key]), None)
        if number is None:
            return
        try:
            self.service.retire(self.id(key, number), "", force=True)
        except TesseraError as refused:
            self.histories[key].told.append(f"retire refused: {refused}")
            return
        self.ended[key].add(number)
        self.histories[key].told.append(f"retired {number}")

    def id(self, key: str, number: int) -> str:
        return f"T{key.upper()}-{number}"

    # -- following what is printed ------------------------------------------------------------------------------------

    def judged(self, key: str, errors: list[dict]) -> None:
        """Each line of `errors` that gives a number to another document, or a second number to a document that has one."""
        history, held, truth = self.histories[key], self.files(key), self.truth[key]
        ended = self.ended[key] | self.main_ended.get(key, set())
        numbered = {document: n for n, document in truth.items() if n not in ended}
        for error in errors:
            line = error["next"]
            for number, path in re.findall(rf"tessr relink T[A-Z]{{2}}-(\d+) ({FILE})", line):
                document = held.get(path.split("/")[-1][:-3])
                if path.startswith("<") or document is None:
                    continue
                if document != truth.get(int(number)):
                    owned = document in truth.values()
                    outright = line.startswith("tessr relink")
                    history.fault("offer" if outright or owned else "guess",
                                  f"{number} is \"{truth.get(int(number))}\", {path} is \"{document}\": {line}")
            if re.fullmatch(rf"tessr adopt {FILE} --plan", line):
                document = held.get(error["location"].split("/")[-1][:-3])
                if document in numbered:
                    history.fault("second number", f"{error['location']} is \"{document}\", number {numbered[document]}")

    def answer(self, key: str, error: dict, errors: list[dict]) -> list[tuple[str, ...]] | None:
        """What an honest author runs for `error`; None for nothing to run."""
        line, held, truth = error["next"], self.files(key), self.truth[key]
        where = {document: name for name, document in held.items()}
        at = lambda name: f"docs/{key}/{name}.md"
        fresh = at(f"fresh{next(self.fresh)}")

        def relink(number: str, path: str) -> list[tuple[str, ...]] | None:
            """The relink, its file found by its author where the line leaves it blank."""
            if path.startswith("<"):
                name = where.get(truth.get(int(number)))
                return None if name is None else [("relink", number, at(name))]
            return [("relink", number, path)]

        def own(number: str, path: str) -> bool:
            return held.get(path.split("/")[-1][:-3]) == truth.get(int(number))

        if "git merge main" in line:
            return [("merge",)]
        if found := re.fullmatch(rf"tessr relink T\w+-(\d+) ({FILE})", line):
            return [("relink", *found.groups())]
        if found := re.fullmatch(rf"tessr adopt ({FILE})(?: --plan)?", line):
            return [("adopt", found[1])]
        if found := re.fullmatch(rf"git mv ({FILE}) ({FILE})", line):
            return [("mv", *found.groups())]
        if found := re.fullmatch(rf"(?:git )?mv ({FILE}) <a new name>", line):
            return [("mv", found[1], fresh)]
        if line.startswith("git checkout "):
            return [("git", *line.split()[1:])]
        if found := re.match(rf"to put the name back: git mv ({FILE}) ({FILE}); if the text", line):
            return [("mv", *found.groups())]
        if found := re.fullmatch(rf"if ({FILE}) is a new document: git mv {FILE} <a new name>; if it is T\w+-(\d+) rewritten: "
                                 rf"git mv ({FILE}) <a new name>", line):
            return [("mv", found[3] if own(found[2], found[1]) else found[1], fresh)]
        if found := re.fullmatch(rf"if it is T\w+-(\d+), moved: (?:rename or delete ({FILE}), then: )?tessr relink T\w+-\d+ "
                                 rf"({FILE}); if it is a new document: tessr adopt {FILE} --plan", line):
            number, other, path = found.groups()
            if own(number, path):
                return [*([("mv", other, fresh)] if other else []), ("relink", number, path)]
            return [("adopt", path)]
        if found := re.search(rf"if it is (?:that entry|one of the unbound entries ([^:]+)): tessr relink (\S+) ({FILE}); "
                              rf"if it is a new document: tessr adopt {FILE} --plan", line):
            among, number, path = found.groups()
            listed = re.findall(r"-(\d+)", among or number)
            mine = [each for each in listed if own(each, path)]
            return [("relink", mine[0], path)] if mine else [("adopt", path)]
        if error["code"] == "E-ENTRY-UNBOUND":
            number = re.search(r"T[A-Z]{2}-(\d+)", error["message"])[1]
            if "keep the one line" in line:
                return [("drop", number)]
            name = where.get(truth.get(int(number)))
            restore = re.search(rf"git checkout main -- ({FILE})", line)
            if name is not None:
                offered = re.search(rf"tessr relink T\w+-{number} ({FILE})", line)
                if offered is None:
                    return None
                if not any(e["code"] == "E-ENTRY-UNREGISTERED" and e["location"] == at(name) for e in errors):
                    recorded = error["location"]  # another number's file: only the name put back can say it
                    return [("mv", at(name), recorded)] if not (self.repo / recorded).exists() else None
                return relink(number, offered[1])
            if restore and self.draw.random() < 0.5:
                return [("restore", number, restore[1])]
            return [("retire", number)]
        if error["code"] in ("E-MOVES-LINE", "E-MOVES-CONFLICT"):
            return [("line", self.line(error))]
        if "keep the one line" in line:
            return [("drop", re.search(r"T[A-Z]{2}-(\d+)", line)[1])]
        return None

    def run(self, key: str, act: tuple[str, ...]) -> str | None:
        """One command; the refusal, when it is refused."""
        kind, *words = act
        path = lambda name: self.repo / name
        try:
            if kind == "relink":
                self.service.relink(self.id(key, int(words[0])), words[1])
            elif kind == "adopt":
                self.service.adopt([words[0]], False)
                document = title(path(words[0]).read_text("utf-8"))
                numbers = [n for n, (_, held) in self.bound("worktree")[key].items() if held == document]
                for number in numbers:
                    self.truth[key].setdefault(number, document)
            elif kind == "mv":
                if path(words[1]).exists() or not path(words[0]).exists():
                    return "the rename cannot run"
                path(words[0]).rename(path(words[1]))
            elif kind == "git":
                self.git(*words)
            elif kind == "restore":
                self.git("checkout", "main", "--", words[1])
                back, own = title(path(words[1]).read_text("utf-8")), self.truth[key].get(int(words[0]))
                if own is not None and back != own:
                    self.histories[key].fault("restore", f"{words[1]} brings back \"{back}\" for number {words[0]}")
            elif kind == "retire":
                self.service.retire(self.id(key, int(words[0])), "", force=True)
                self.ended[key].add(int(words[0]))
            elif kind == "drop":
                self.keep(lambda line: f"{self.id(key, int(words[0]))}\t" not in f"{line}\t" or "relink" not in line)
            elif kind == "line":
                self.keep(lambda line: line != words[0])
        except (TesseraError, AssertionError) as refused:
            return str(refused)[:600]
        return None

    def follow(self, going: set[str], steps: int = STEPS, merges: bool = True) -> set[str]:
        """The keys of `going` followed to their end, one line each a step; those that end with no finding."""
        done: set[str] = set()
        going = set(going)
        self.met: dict[str, set] = {key: set() for key in going}
        for _ in range(steps):
            self.git("add", "-A")
            errors = self.errors("staged")
            behind, adopting = set(), {}
            for key in sorted(going):
                history = self.histories[key]
                self.judged(key, errors[key])
                if not errors[key]:
                    done.add(key)
                    going.discard(key)
                    continue
                for error in errors[key]:
                    acts = self.answer(key, error, errors[key])
                    if acts:
                        break
                else:
                    history.fault("dead end", " | ".join(f"{e['code']} {e['location']}: {e['next']}" for e in errors[key]))
                    going.discard(key)
                    continue
                if acts[0][0] == "adopt":
                    adopting[key] = acts, error
                    continue
                if acts == [("merge",)]:
                    behind.add(key)
                    continue
                if (seen := (error["location"], error["next"], str(sorted(self.files(key).items())), len(self.moves()))) in self.met[key]:
                    history.fault("no end", f"again {error['code']} {error['location']}: {error['next']}")
                    going.discard(key)
                    continue
                self.met[key].add(seen)
                history.told.append(f"  {error['code'][8:]} {error['location'].split('/')[-1]} -> {acts} for `{error['next']}`")
                for act in acts:
                    refused = self.run(key, act)
                    if refused is not None:
                        history.fault("refused", f"{act}, for `{error['next']}`: {refused}")
                        going.discard(key)
                        break
            if adopting and adopting.keys() | behind == going:
                # an adoption records what `main` drafts in every Ledger, so it waits for the lines that others follow
                for key, (acts, error) in adopting.items():
                    self.histories[key].told.append(f"  {error['location'].split('/')[-1]} adopted for `{error['next']}`")
                    if (refused := self.run(key, acts[0])) is not None:
                        self.histories[key].fault("refused", f"{acts[0]}, for `{error['next']}`: {refused}")
                        going.discard(key)
                # what it recorded can change the answer of a key that was green
                going |= done
                done = set()
                continue
            if behind and behind == going:
                if not merges:
                    break
                for key in behind:
                    self.histories[key].told.append("  git merge main")
                self.git("add", "-A")
                self.git("commit", "-q", "--allow-empty", "-m", "before the merge")
                self.merge("main", self.main_truth, self.main_ended)
                merges = False
                going |= done
                done = set()
            if not going:
                break
        for key in going:
            self.histories[key].fault("no end", " | ".join(f"{e['code']} {e['location']}: {e['next']}" for e in errors[key]))
        self.git("add", "-A")
        self.standing("staged", done)
        return done

    def standing(self, tree: str, keys: set[str]) -> None:
        """Each number of `keys`, whose check is green, on its own document."""
        bound = self.bound(tree)
        for key in sorted(keys):
            for number, (name, document) in sorted(bound[key].items()):
                if number not in self.ended[key] and self.truth[key].get(number, document) != document:
                    self.histories[key].fault("green and wrong", f"{tree}: number {number} is \"{self.truth[key][number]}\""
                                              f" and names \"{document}\" at {name}")

    # -- landing -----------------------------------------------------------------------------------------------------

    def merge(self, other: str, truth, ended, squash: bool = False) -> set[str]:
        """`other` merged into the checked-out branch. A Registry whose files conflict keeps those of `other`."""
        before = self.held("HEAD"), self.held(other)
        done = self.raw("merge", "-q", *(["--squash"] if squash else ["--no-ff", "-m", "merge"]), other)
        clash = set()
        if done.returncode:
            state = self.git("diff", "--name-only", "--diff-filter=U").splitlines()
            clash = {path.split("/")[1] for path in state if path.startswith("docs/")}
            assert clash, done.stdout + done.stderr
            theirs = self.git("show", f"{other}:{MOVES}").splitlines() if MOVES in self.git("ls-tree", "-r", "--name-only", other).splitlines() else []
            for key in clash:
                self.git("rm", "-rqf", "--ignore-unmatch", f"docs/{key}")
                if self.git("ls-tree", other, f"docs/{key}/"):
                    self.git("checkout", other, "--", f"docs/{key}")
                mark = re.compile(rf"T{key.upper()}-|docs/{key}/")
                self.keep(lambda line: not mark.search(line))
                kept = [line for line in theirs if mark.search(line)]
                if kept:
                    write_lf(self.repo / MOVES, "".join(f"{line}\n" for line in [*self.moves(), *kept]))
                self.histories[key].told.append("  a conflict: the other side's files are kept")
                self.truth[key], self.ended[key] = dict(truth[key]), set(ended[key])
        self.git("add", "-A")
        if done.returncode or squash:
            self.git("commit", "-q", "--allow-empty", "-m", "landed")
        self.mixed(before, clash)
        for key in set(self.keys) - clash:
            self.truth[key] = {**truth[key], **self.truth[key]}
            self.ended[key] |= ended[key]
        return clash

    def held(self, revision: str) -> dict[str, str]:
        """The document at each path of `revision`."""
        found = self.git("grep", "^# ", revision, "--", "docs/")
        return {line[len(revision) + 1:].split(":", 1)[0]: line.split(":# ", 1)[1] for line in found.splitlines()}

    def mixed(self, before: tuple[dict[str, str], dict[str, str]], clash: set[str]) -> None:
        for path, document in self.held("HEAD").items():
            key = path.split("/")[1]
            if key not in clash and document not in (before[0].get(path), before[1].get(path)):
                self.histories[key].told.append(f"  git merged \"{document}\" into {path}, as neither side had it")
                self.histories[key].marks.add("mixed by git's merge")
                self.histories[key].over = True

    def snapshot(self) -> tuple[dict, dict]:
        return {k: dict(v) for k, v in self.truth.items()}, {k: set(v) for k, v in self.ended.items()}

    def land(self, branch: str, way: str) -> set[str]:
        """`branch` landed on `main`; the Registries whose files conflicted."""
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", f"{branch}")
        clash: set[str] = set()
        mine = self.snapshot()
        if way == "rebase":
            before = self.held("HEAD"), self.held("main")
            done = self.raw("rebase", "-q", "main")
            if done.returncode:
                self.git("rebase", "--abort")
                way = "merge"
        self.git("checkout", "-q", "main")
        if way == "rebase":
            self.git("merge", "-q", "--ff-only", branch)
            self.mixed(before, set())
        else:
            self.truth, self.ended = self.main_truth, self.main_ended
            clash = {key for key in self.merge_landing(branch, mine, way == "squash")}
        if way == "rebase":
            for key in self.keys:
                self.truth[key] = {**self.main_truth[key], **mine[0][key]}
                self.ended[key] = self.main_ended[key] | mine[1][key]
        self.main_truth, self.main_ended = self.snapshot()
        self.landed += 1
        for key in self.keys:
            self.histories[key].told.append(f"landed {branch} by a {way}")
        return clash

    def merge_landing(self, branch: str, mine, squash: bool) -> set[str]:
        return self.merge(branch, *mine, squash=squash)

    def on_main(self, sure: set[str]) -> dict[str, list[dict]]:
        """`main` as it stands: no number on another document where it is green, and green for each of `sure`."""
        errors = self.errors("default")
        green = {key for key in self.keys if not errors[key]}
        for key in sorted(sure - green):
            self.histories[key].fault("red once landed", " | ".join(f"{e['code']} {e['location']}: {e['next']}" for e in errors[key]))
        self.limits({key for key in self.keys
                     if all(error["code"] == "E-MOVES-LINE" or re.fullmatch(rf"tessr adopt {FILE} --plan", error["next"])
                            for error in errors[key])})
        for key in self.keys:
            self.judged(key, errors[key])
        self.standing("default", green)
        return errors

    def limits(self, green: set[str]) -> None:
        """Each limit that ADR-5.2 names for names landed with no check, told from the documents alone: since `main` was
        last right, nobody followed every line, and each wrong number stands at the name it had then. From there on the
        history goes on from what `main` says."""
        bound = self.bound("default")
        for key in sorted(self.keys):
            here, truth = bound[key], self.truth[key]
            wrong = {n: at for n, at in here.items() if n not in self.ended[key] and truth.get(n, at[1]) != at[1]}
            if key not in green:
                continue
            if wrong and key in self.unseen:
                was = self.unseen[key]
                stayed = all(was.get(n) == at[0] for n, at in wrong.items())
                theirs = {truth[n] for n in wrong}
                now = {document for _, document in wrong.values()}
                name = None
                if stayed and now == theirs:
                    name = "an exchange landed with no check"
                elif stayed and now & theirs:
                    name = "a shift landed with no check, another text at its first name"
                elif stayed and not now & set(truth.values()):
                    name = "a document renamed under a new text, landed with no check"
                if name is not None:
                    self.histories[key].marks.add(name)
                    self.histories[key].told.append(f"## limit: {name}: {wrong}")
                    for n, at in wrong.items():
                        truth[n] = at[1]
                        self.said.setdefault(key, {})[n] = at[1]
                    self.main_truth[key] = dict(truth)
            if not any(truth.get(n, at[1]) != at[1] for n, at in here.items() if n not in self.ended[key]):
                self.unseen[key] = {n: at[0] for n, at in here.items()}

    def sync(self) -> None:
        self.git("checkout", "-q", "main")
        self.service.sync()
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", "recorded")

    # -- one round ---------------------------------------------------------------------------------------------------

    def round(self, number: int) -> None:
        """The two authors fork from `main`; the first lands, then the second, behind, does what is printed and lands."""
        draw = self.draw
        self.pages = draw.random() < 0.5
        way, second = draw.choice(["merge", "squash", "rebase"]), draw.choice(["merge", "squash", "rebase"])
        synced = draw.random() < 0.5, draw.random() < 0.5
        commits = draw.choice([1, 1, 2])
        self.main_truth, self.main_ended = self.snapshot()
        self.said: dict[str, dict[int, str]] = {}
        both = {key for key in self.keys if draw.random() < 0.4}
        # what each does with the lines: follows them all, one step of them, or none
        manner = {key: draw.choice(["follows", "follows", "ignores", "starts"]) for key in self.keys}
        self.git("checkout", "-q", "-B", "side", "main")
        for key in sorted(both):
            self.act(key, "second")
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", "side")
        side = self.snapshot()
        self.truth, self.ended = {k: dict(v) for k, v in self.main_truth.items()}, {k: set(v) for k, v in self.main_ended.items()}
        self.git("checkout", "-q", "-B", "work", "main")
        for turn in range(commits):
            for key in self.keys:
                if turn == 0 or draw.random() < 0.5:
                    self.act(key, "first")
            self.git("add", "-A")
            if turn + 1 < commits or draw.random() < 0.5:
                self.git("commit", "-q", "--allow-empty", "-m", "act")
        for key in self.keys:
            self.histories[key].told.append(f"-- round {number}: the first {manner[key]}")
        self.git("add", "-A")
        begun = self.errors("staged")
        for key in self.keys:
            self.judged(key, begun[key])
            if manner[key] == "starts" and begun[key]:
                acts = self.answer(key, begun[key][0], begun[key])
                if acts and acts != [("merge",)]:
                    self.histories[key].told.append(f"  one line only: {acts}")
                    for act in acts:
                        if (refused := self.run(key, act)) is not None:
                            self.histories[key].fault("refused", f"{act}, for `{begun[key][0]['next']}`: {refused}")
                            break
        done = self.follow({key for key in self.keys if manner[key] == "follows"})
        self.land("work", way)
        for key in self.keys:
            if key not in done and begun[key]:
                self.histories[key].marks.add("landed red")
                self.histories[key].told.append("landed red")
        self.on_main(done)
        if synced[0]:
            self.sync()
            for key in self.keys:
                self.histories[key].told.append("synced")
            self.on_main(done)
        self.git("checkout", "-q", "side")
        self.truth, self.ended = side
        for key, numbers in self.said.items():
            self.truth[key].update(numbers)
        for key in both:
            self.histories[key].told.append("-- the second, behind")
        follows = {key for key in both if manner[key] != "starts"}
        followed = self.follow(follows)
        left = self.errors("staged")
        for key in both - followed:
            if left[key]:
                self.histories[key].marks.add("landed red")
                self.histories[key].told.append("landed red")
        self.land("side", second)
        self.on_main(set())
        if synced[1]:
            self.sync()
            for key in self.keys:
                self.histories[key].told.append("synced")
            self.on_main(set())

    def repaired(self) -> None:
        """Every history ends: a branch from `main` follows what is left, lands and is recorded."""
        self.main_truth, self.main_ended = self.snapshot()
        self.git("checkout", "-q", "-B", "work", "main")
        for key in self.keys:
            self.histories[key].told.append("-- the end")
        done = self.follow(set(self.keys))
        self.land("work", "squash")
        self.on_main(done)
        self.sync()
        self.on_main(done)
