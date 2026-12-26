"""One branch written again several times in a row (ADR-6.2, AC-642): random lives of a clone and of its tagged
twin (support/meant.py). Their author edits the text git left him, goes back with `git reset`, amends, rebases, merges and
squashes, reads what the hooks print, and corrects each wrong line, or keeps it for the item it names now. A citing line
that is wrong while nothing says so counts as a fault, but where one of the limits the documents state holds of it: each is
told from the two repositories, never from a verdict, and is counted under its name."""

from __future__ import annotations

import random
import re
from collections import Counter

from support.meant import CITED, FILES, HEADED, LISTED, TAG, Line, Side, Skipped, Twins, _addresses, repaired
from support.rewritten import listing, said
from support.world import write_lf

RESETS = ("reset", "reset", "in-two-parts", "amend")
EVERY = (*RESETS, "rebase", "squashed-by-i", "reordered", "dropped", "colleague", "merged-main", "squash")
OF_THE_BRANCH = "The lines of the branch follow this paragraph,"
UNASKED = "limit: the last old work that holds the line was committed past the hook, and the line was wrong there"
STANDING = "limit: a commit made past the hook, which the branch still holds, wrote the line"
REPAIR_DROPPED = "limit: the commit that corrected the line, once told, was dropped by its author"
EXCHANGED = "limit: as many rows alike, and other bytes at this place"
NEIGHBOUR = "limit: blame names the commit of a line alike"
ROW_OF_MAIN = "limit: a row alike of the default branch"
BESIDE = "stated: in `HEAD` this line cites another section, which moved, and the check is told no tip"
SILENT, REFUSED, ASKED, ANOTHER = ("wrong, and nothing is said", "wrong, and refused by every check",
                                   "right, and asked about", "wrong, and told another address")
ROW_REFUSED = "right, and refused by every check: a row alike"
TOLD = re.compile(r"tessr: (?:error|notice)\[[A-Za-z-]+\]: (\S+?:\d+:\d+): ")
STILL_NAMES = re.compile(r"tessr: notice\[rewrite\]: (\S+?:\d+:\d+): \S+ still names ")
ALIKE = re.compile(r"tessr: notice\[rewrite\]: (\S+?): \d+ lines? ")
ADDRESS = re.compile(r"(?:if you meant \"[^\"]*\": write|; expected) (DEC-\d+\.[\w-]+)")


class Life:
    """The life of `seed`, drawn from `operations`. `seen` counts the citing lines after each operation, by what became of
    them, and `wrongs` holds those that no name covers."""

    def __init__(self, twins: Twins, seed: int, operations: tuple[str, ...]) -> None:
        self.twins, self.here, self.seed, self.operations = twins, twins.here, seed, operations
        self.draw = random.Random(f"a life of {len(operations)} operations, {seed}")
        self.left: list[tuple[str, str]] = []
        self.past_the_hook: set[str] = set()
        self.settling = self.keeps = False
        self.made, self.seen, self.wrongs, self.log = 0, Counter(), [], []

    def run(self) -> None:
        self._born()
        steps = [self.draw.choice(self.operations) for _ in range(self.draw.randint(2, 4))]
        try:
            for step, after in zip(steps, [*steps[1:], ""]):
                self.log.append(step)
                self.left += [self._tips()] if step in RESETS else []
                getattr(self, "_" + step.replace("-", "_"))()
                self.seen["operations"] += 1
                if step == "squash":
                    break
                if self.here.at() not in self.past_the_hook or after not in ("reset", "in-two-parts"):
                    self._settle()
        except Skipped as stopped:
            self.seen[f"stopped: {stopped}"] += 1

    # -- what the author writes ------------------------------------------------------------------------------------------

    def _born(self) -> None:
        self.twins.fresh()
        base = Side(self.draw, "m", {LISTED: [(f"s{at}", None) for at in range(self.draw.randrange(4, 7))],
                                     HEADED: [("h0", None), ("h1", None)]}, {kind: [] for kind in FILES})
        for _ in range(self.draw.randrange(3)):
            base.cite()
        self.twins.commit(base.trees(), "the documents")
        self.twins.do("tag", "-f", "fork")
        self.twins.published()
        self.twins.do("switch", "-q", "-C", "topic")
        self._work("t", self.draw.randint(1, 3))

    def _name(self, mark: str) -> str:
        self.made += 1
        return f"{mark}{900 + self.made}"

    def _now(self) -> dict[str, tuple[str, str]]:
        return _addresses({path: self.here.read(path) for path in (LISTED, HEADED)})

    def _edit(self, mark: str) -> None:
        items = [line[2:] for line in self.here.read(LISTED).split("\n") if line.startswith("- ")]
        act, at = self.draw.random(), self.draw.randrange(len(items))
        if act < .8 or len(items) < 4:
            items.insert(self.draw.choice((0, at)), f"Rule {self._name(mark)} holds.")
        elif act < .9:
            items.pop(at)
        else:
            items.insert(self.draw.randrange(len(items)), items.pop(at))
        self.twins.write(({LISTED: listing(*items)},) * 2)

    def _own(self, lines: list[str]) -> list[int]:
        return [at for at in range(lines.index(OF_THE_BRANCH), len(lines)) if CITED.search(lines[at])]

    def _cite(self, mark: str) -> None:
        """A line at the end of the side's part of a file, or now and then above the branch's others."""
        kind = self.draw.choice(("said", "rows", "rows", "table"))
        item, (address, _) = self.draw.choice(list(self._now().items()))
        line = {"said": f"Word {self._name(mark)} rests on {address}.", "rows": f"- {address}", "table": f"| {address} |"}[kind]
        above = self.draw.random() < .3
        for root, text in ((self.here.repo, line), (self.twins.twin, f"{line} <!--{item}-->")):
            lines = (root / FILES[kind]).read_text("utf-8").split("\n")
            own = self._own(lines)
            at = lines.index(OF_THE_BRANCH) - 1 if mark == "m" else own[0] if own and above else len(lines) - 1
            lines[at:at] = [text, ""] if kind == "said" else [text]
            write_lf(root / FILES[kind], "\n".join(lines))

    def _uncite(self) -> None:
        kind, part = self.draw.choice(("rows", "table")), self.draw.random()
        for root in (self.here.repo, self.twins.twin):
            lines = (root / FILES[kind]).read_text("utf-8").split("\n")
            if own := self._own(lines):
                lines.pop(own[int(part * len(own))])
                write_lf(root / FILES[kind], "\n".join(lines))

    def _corrected(self, kept: float = 0.) -> None:
        """Each wrong line is given the address of what it means; one whose item is gone, and `kept` of the others, are kept
        for the item that their address names now, unless every check refuses them so. A right line that every check refuses
        is written with one more word, as the notice says."""
        refused = self._refused("HEAD") if kept else set()
        now = {address: item for item, (address, _) in self._now().items()}
        for line in sorted(self.twins.lines(), key=lambda line: -line.column):
            if line.right == line.address and line.place in refused:
                for root in (self.here.repo, self.twins.twin):
                    text = (root / line.path).read_text("utf-8").split("\n")
                    held, end = text[line.line - 1], line.column - 1 + len(line.address)
                    text[line.line - 1] = f"{held[:end]} too{held[end:]}"
                    write_lf(root / line.path, "\n".join(text))
            if line.right == line.address or line.right is not None and (
                    self.draw.random() >= kept or line.place in refused):
                continue
            if line.address not in now:
                raise Skipped("an item is gone, and nothing holds its address")
            text = (self.twins.twin / line.path).read_text("utf-8").split("\n")
            text[line.line - 1] = TAG.sub(f" <!--{now[line.address]}-->", text[line.line - 1])
            write_lf(self.twins.twin / line.path, "\n".join(text))
            self.keeps = True
        repaired(self.twins)

    def _work(self, mark: str, commits: int) -> None:
        """Commits whose lines are right, past the hook."""
        for _ in range(commits):
            if self.draw.random() < (.9 if mark == "m" else .4):
                self._edit(mark)
                self._corrected()
            for _ in range(self.draw.randint(0, 1) if mark == "m" else self.draw.randint(1, 2)):
                self._cite(mark)
            self.twins.do("add", "-A")
            self.twins.do("commit", "-q", "--allow-empty", "-m", self._name(f"{mark} work "))

    # -- the operations ------------------------------------------------------------------------------------------------------

    def _tips(self) -> tuple[str, str]:
        return self.here.at(), self.here.must("rev-parse", "HEAD", cwd=self.twins.twin)

    def _hooked(self, subject: str) -> tuple[list[str], bool]:
        """The staged work committed through the hook; what it printed, and whether the check refused it."""
        done = self.here.git("commit", "-q", "--allow-empty", "-m", subject)
        printed = said(done.stdout + "\n" + done.stderr)
        assert done.returncode == 0 or any("error[" in line for line in printed), \
            f"refused with no finding: {done.stdout}{done.stderr}"
        if done.returncode == 0:
            self.here.must("commit", "-q", "--allow-empty", "-m", subject, cwd=self.twins.twin)
        return printed, done.returncode != 0

    def _past_the_hook(self, subject: str) -> None:
        self.twins.do("commit", "-q", "--allow-empty", "-m", subject)
        self.past_the_hook.add(self.here.at())

    def _commit(self) -> None:
        """All the work, committed and judged. Where the check refuses it, the author corrects it, or in a hurry commits it
        past the hook."""
        self.twins.do("add", "-A")
        subject = self._name("again ")
        printed, refused = self._hooked(subject)
        self._judge(printed, tree="staged" if refused else "HEAD")
        if refused and self.draw.random() < .5:
            self._past_the_hook(subject)
        elif refused:
            self._corrected()
            self.twins.do("add", "-A")
            printed, refused = self._hooked(subject)
            self._judge(printed, tree="staged" if refused else "HEAD")
            if refused:
                self._past_the_hook(subject)

    def _settle(self) -> None:
        self._corrected(kept=.3)
        self.settling = True
        self._commit()
        self.settling = False
        if self.draw.random() < .4:
            self._work("t", 1)

    def _back(self, *how: str) -> None:
        """The branch goes back by some of its own commits. Its author inserts an item, or drops a row for another."""
        own = len(self.here.must("rev-list", "--first-parent", "main..HEAD").split())
        if not own:
            raise Skipped("no commit of the branch's own")
        self.twins.do("reset", "-q", *how, f"HEAD~{self.draw.randint(1, min(own, 3))}")
        if self.draw.random() < .8:
            self._edit("t")
        if self.draw.random() < .15:
            self._uncite()
            self._cite("t")

    def _reset(self) -> None:
        self._back(self.draw.choice(("--soft", "--mixed")))
        self._commit()

    def _in_two_parts(self) -> None:
        """Two commits, each of some of the files. What the first is told of a line that the second leaves right is no fault:
        the author had not finished."""
        self._back("--mixed")
        paths = [LISTED, *FILES.values()]
        self.draw.shuffle(paths)
        cut, printed = self.draw.randint(1, 3), []
        for part in (paths[:cut], paths[cut:]):
            self.twins.do("add", "--", *part)
            if self.here.git("diff", "--cached", "--quiet").returncode == 0:
                continue
            subject = self._name("a part ")
            lines, refused = self._hooked(subject)
            if refused:
                self._past_the_hook(subject)
            printed.append(lines)
        self._judge([line for lines in printed for line in lines], early=[line for lines in printed[:-1] for line in lines])

    def _amend(self) -> None:
        self._edit("t")
        self.twins.do("add", "-A")
        self._judge(self.twins.may("commit", "-q", "--amend", "--no-verify", "--allow-empty", "--no-edit"))

    def _or_theirs(self, command: str, *argv: str) -> list[str]:
        """Git's `command`, or where it stops on a conflict, the same with the branch's side taken."""
        try:
            return self.twins.may(command, *argv)
        except Skipped:
            self.twins.both("rebase", "--abort")
            self.twins.do("reset", "-q", "--hard")
            return self.twins.may(command, "-X", "theirs", *argv)

    def _onto(self, branch: str, *how: str, script: str | None = None) -> None:
        old = self._tips()
        if script is not None:
            self.here.env["GIT_SEQUENCE_EDITOR"] = f"sed -i.bak -e '/^#/d' -e '/^$/d' -e '{script}'"
        printed = self._or_theirs("rebase", *how, branch)
        self.left = [old]
        self._judge(printed)
        self.left = []

    def _main_moves(self) -> None:
        self.twins.do("switch", "-q", "main")
        self._work("m", self.draw.randint(1, 2))
        self.twins.published()
        self.twins.do("switch", "-q", "topic")

    def _rebase(self) -> None:
        self._main_moves()
        self._onto("main", *(("--force-rebase",) if self.draw.random() < .5 else ()))

    def _by_hand(self, script: str) -> None:
        self._main_moves()
        own = len(self.here.must("rev-list", "--no-merges", "main..topic").split())
        if own < 2:
            raise Skipped("one commit")
        self._onto("main", "-i", "--empty=drop", script=script.format(last=own, before=own - 1, one=self.draw.randint(1, own)))

    def _squashed_by_i(self) -> None:
        self._by_hand("2,$s/^pick/squash/")

    def _reordered(self) -> None:
        self._by_hand("{before}{{h;d;}};{last}{{G;}}")

    def _dropped(self) -> None:
        """Not where the author kept a line for another item: the twin alone holds that, and would lose it with the commit."""
        if self.keeps:
            raise Skipped("a line was kept: no commit is dropped")
        self._by_hand("{one}s/^pick/drop/")

    def _colleague(self) -> None:
        """A colleague's branch, begun from `main`, goes under this one."""
        self.twins.do("switch", "-q", "-C", "theirs", "main")
        self._work("m", 1)
        self.twins.do("switch", "-q", "topic")
        self._onto("theirs")

    def _merged_main(self) -> None:
        """The author merges `main` and corrects his lines in the merge itself: nothing is judged but what comes after."""
        self._main_moves()
        self.twins.may("merge", "-q", "--no-ff", "--no-commit", "main", hooked=False)
        self._corrected()
        self.twins.do("add", "-A")
        self.twins.do("commit", "-q", "--allow-empty", "-m", self._name("the merge "))

    def _squash(self) -> None:
        self._main_moves()
        old = self._tips()
        self.twins.do("switch", "-q", "main")
        printed = self._or_theirs("merge", "--squash", "topic")
        self.left = [old]
        self._judge(printed, tree="staged")

    def _refused(self, tree: str) -> set[str]:
        """The places that every check refuses, whatever it is told."""
        argv = ("--was", "main") if tree == "staged" and self.log[-1] == "squash" else ()
        return {error["location"] for error in self.here.tessr("check", "--tree", tree, *argv, "--json").json()["errors"]}

    # -- what became of each line ----------------------------------------------------------------------------------------------

    def _judge(self, printed: list[str], tree: str = "HEAD", early: list[str] | tuple = ()) -> None:
        """`printed` holds the check's own findings too, where the `pre-commit` hook printed it: they are every check's, and
        the check answers for them. `early` are those of its lines that an earlier part of the work printed."""
        told, checked, first, defended, alike = set(), set(), set(), set(), set()
        addresses: dict[str, str] = {}
        place = None
        for line in printed:
            if found := STILL_NAMES.match(line):
                defended.add(found[1])
            elif found := TOLD.match(line):
                place = found[1]
                if "error[" in line and (self.settling or self.log[-1] in ("reset", "in-two-parts")):
                    checked.add(place)
                told.add(place)
                if line in early:
                    first.add(place)
            if place in told and (address := ADDRESS.search(line)) and line not in early:
                addresses.setdefault(place, address[1])
            if found := ALIKE.match(line):
                alike.add(found[1])
        refused: set[str] | None = None
        for line in self.twins.lines():
            became = None
            if line.place in defended and line.right == line.address:
                self.seen["right, and said to be right"] += 1
                continue
            if line.place in first and line.right == line.address:
                self.seen["right, and asked about before the work was whole"] += 1
                continue
            if line.place in checked and (line.right != line.address or line.path != FILES["said"]):
                self.seen[REFUSED if line.right != line.address else ROW_REFUSED] += 1
                continue
            if line.right == line.address:
                became = ASKED if line.place in told else None
                if became is None:
                    self.seen["right"] += 1
                    continue
            elif line.place in told:
                if line.right is None or addresses.get(line.place, line.right) == line.right:
                    self.seen["wrong, and told"] += 1
                    continue
                became = ANOTHER
            elif line.path in alike:
                self.seen["wrong, and said not checked"] += 1
                continue
            else:
                if refused is None:
                    refused = self._refused(tree)
                if line.place in refused:
                    self.seen[REFUSED] += 1
                    continue
                became = SILENT
            limit = BESIDE if became == ASKED and self._beside_a_move(line, tree) else self._limit(line, tree)
            self.seen[f"{became}; {limit}" if limit else became] += 1
            if limit is None:
                self.wrongs.append(f"seed {self.seed}, {' '.join(self.log)}: {line}: {became}; the commits left "
                                   f"{[tip[:12] for tip, _ in self.left]}; printed {printed}")

    def _beside_a_move(self, line: Line, tree: str) -> bool:
        """Whether the sentence `line` has the same words in the commit that the judged work stands on, with an Address that
        names another item there; that item has another Address now, and `line` has neither. So it is once a `git reset`
        takes back the commit that corrected a wrong sentence: a check that is told no tip sees the wrong one in `HEAD`,
        and asks which section is meant (AC-draft-e3d8c0-1, "An author's choice")."""
        if line.path != FILES["said"]:
            return False
        on = "HEAD" if tree == "staged" else "HEAD~"
        words = CITED.sub("", self.here.read(line.path).split("\n")[line.line - 1])
        was = [text for text in self._show(on, line.path).split("\n") if CITED.sub("", text) == words]
        if len(was) != 1:
            return False
        cited = CITED.search(was[0])[0]
        there = {address: item for item, (address, _) in _addresses(
            {path: self._show(on, path) for path in (LISTED, HEADED)}).items()}
        now = self._now().get(there.get(cited), (cited,))[0]
        return (there.get(cited) != line.meant and now != cited and line.address not in (cited, now)
                and line.address.split(".")[0] == cited.split(".")[0])

    def _limit(self, line: Line, tree: str) -> str | None:
        """The stated limit that holds of `line`, None where none does. A sentence is alone in its shape, so that only a
        commit made past the hook can hide it."""
        text = self.here.read(line.path).split("\n")[line.line - 1]
        rows, at = self._alike(self.here.read(line.path), text, line.line)
        held = [(ours, theirs, self._alike(self._show(ours, line.path), text)[0]) for ours, theirs in reversed(self.left)]
        whole = [(ours, theirs) for ours, theirs, old in held if len(old) == len(rows) and old[at] == text]
        if whole and self._written_past_the_hook(*whole[0], line, text, at):
            return UNASKED
        writer = None
        for commit in self.here.must("rev-list", "--first-parent", "HEAD").split():
            if text not in self._show(commit, line.path).split("\n"):
                break
            writer = commit
        if writer in self.past_the_hook:
            return STANDING
        if self.log[-1] == "dropped":
            old, new = (self.here.must("log", "--no-merges", "--format=%H %s", f"main..{tip}").splitlines()
                        for tip in (self.left[-1][0], "HEAD"))
            kept = {commit.split(" ", 1)[1] for commit in new}
            for commit, subject in (commit.split(" ", 1) for commit in old):
                if subject not in kept and subject.startswith("again ") and line.path in self.here.must(
                        "diff-tree", "--no-commit-id", "--name-only", "-r", commit).splitlines():
                    return REPAIR_DROPPED
        if line.path == FILES["said"]:
            return None
        if not whole and any(len(old) == len(rows) for _, _, old in held):
            return EXCHANGED
        for ours, theirs in (*self.left, self._tips()):
            self.here.must("tag", "-f", "old", ours)
            self.here.must("tag", "-f", "old", theirs, cwd=self.twins.twin)
            if self.twins.neighbour_credited(line.path):
                return NEIGHBOUR
        if self.left and self.twins.credited_to_main(line, tree) and self.twins.rows_as_many(line, tree):
            return ROW_OF_MAIN
        return None

    def _show(self, commit: str, path: str, cwd=None) -> str:
        return self.here.git("show", f"{commit}:{path}", cwd=cwd).stdout

    @staticmethod
    def _alike(held: str, text: str, number: int | None = None) -> tuple[list[str], int]:
        """The lines of `held` in the shape of `text`, and how many of them stand above the line `number`."""
        shape, lines = CITED.sub("", text), held.split("\n")
        alike = [at for at, row in enumerate(lines, 1) if CITED.sub("", row) == shape]
        return [lines[at - 1] for at in alike], sum(at < (number or 0) for at in alike)

    def _written_past_the_hook(self, ours: str, theirs: str, line: Line, text: str, at: int) -> bool:
        """Whether, among the last commits of the old work `ours` that hold `text`, one was made past the hook, and the line at
        its place was wrong already in one."""
        passed = wrong = False
        for commit, twin in zip(self.here.must("rev-list", "--first-parent", f"main..{ours}").split(),
                                self.here.must("rev-list", "--first-parent", f"main..{theirs}", cwd=self.twins.twin).split()):
            rows, _ = self._alike(self._show(commit, line.path), text)
            if len(rows) <= at or rows[at] != text:
                break
            passed |= commit in self.past_the_hook
            wrong |= self._was_wrong(twin, line, text, at)
        return passed and wrong

    def _was_wrong(self, theirs: str, line: Line, text: str, at: int) -> bool:
        """Whether the line at the place of `line` was wrong already in the twin's commit `theirs`."""
        twin = self.twins.twin
        tagged = self._show(theirs, line.path, twin).split("\n")
        rows = [row for row in tagged if CITED.sub("", TAG.sub("", row)) == CITED.sub("", text)]
        now = _addresses({path: self._show(theirs, path, twin) for path in (LISTED, HEADED)})
        items = TAG.search(rows[at])[1].split(",")
        cited = [found[0] for found in CITED.finditer(TAG.sub("", rows[at]))]
        return any(now.get(item, ("",))[0] != address for item, address in zip(items, cited))
