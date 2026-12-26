"""Which lines of a rewritten work are lines its old commits wrote (ADR-6.2, a rebase, an amend and a squash are judged
as the merge that git did not write down).

- **Told** (`Told`): the tips O the work had before git rewrote it, named by `--was` or the `post-rewrite` hook
  (`told_by_hand`), or by the `SQUASH_MSG` of a squash not yet committed (`told_by_squash`); never guessed.
- **Old lines** (`old_lines`): in one file, the lines of one shape that the rewritten commits brought, or that are not
  committed yet, matched in their order with those of that shape O's own commits wrote, where the two are as many.
- **Lines git brought back** (`_Search`): a committed line that O does not hold, matched in the same way with the file as
  an earlier commit of O's own left it: a rebase drops the merge, or the commit, that had corrected it.
- **The choice** (`Question`, `settled`): the `next:` of a finding only an old commit gives.

`identity.CitationJudge` gives each old line the commit that wrote it, and `Rewriting` carries one judgement's inputs in
and what it found out."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Collection, Iterable, Sequence
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any

from ..documents.markdown import split_lines
from ..foundation.errors import Diagnostic, fail
from ..foundation.gitio import Git, squash_waiting
from ..registries.trees import BlobTree, CommitTree, Tree
from .citations import Citation, CitationTable
from .uncommitted import committed

if TYPE_CHECKING:
    from .identity import Attributor

REBASE, AMEND, SQUASH, BY_HAND = "rebase", "amend", "squash", "rewrite"
"""What git did, as a step names it: `your rebase of <O>`; `rewrite` where a person gave `--was`."""
KEEP_SQUASHED = ('mv "$(git rev-parse --git-path SQUASH_MSG)" "$(git rev-parse --git-path MERGE_MSG)" '
                 "&& git commit --no-edit")
"""What keeps the lines of a squash as written: git's text under the name of a prepared message."""
KEEP_REWRITTEN = "nothing to do"
NEW_ADDRESS = "<its new address>"
"""What the reader fills in the command that moves the Citations of a section no rewrite is proven for."""
REFLOG_NEXT = "find it in the branch's reflog: git reflog"
CHOSEN = ("E-CITE-STALE", "E-CITE-IDENTITY", "E-CITE-DROPPED")
"""The findings whose `next:` is the choice between the old section and the new one (ADR-26.2.24.7)."""


def short(commit: str) -> str:
    return commit[:12]


# -- who tells ----------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Told:
    """The tips a work had before git rewrote it, none an ancestor of another, and what git did. `kept`: the author of a
    squash keeps its lines as written; `absent`, the commits it lists that the clone does not hold; `left`, the branch
    went back from the tips by a `git reset`: what they tell is said of each line the next commit writes, and refused
    for none."""

    tips: tuple[str, ...]
    word: str
    kept: bool = False
    absent: tuple[str, ...] = ()
    left: bool = False

    @property
    def squash(self) -> bool:
        return self.word == SQUASH

    def step(self, tip: str) -> str:
        return f"your {self.word} of {short(tip)}"


NOTHING = Told((), BY_HAND)


def told_by_hand(git: Git, written: Sequence[str], word: str = BY_HAND) -> Told | None:
    """What `"was"` names, None when it names nothing; refused `E-CLI-USAGE` for a commit the clone does not hold or that
    shares no history with `HEAD`, unless the clone is shallow, whose own refusal says why nothing is shared."""
    if not written:
        return None
    found = []
    head = git.resolve("HEAD")
    for name in written:
        commit = git.revision(name)
        if commit is None or head is None or not (git.shares_history(commit, head) or git.is_shallow()):
            raise fail("E-CLI-USAGE", "--was", "the commit your work was at before git rewrote it cannot be read",
                       "a commit this clone holds, with a history HEAD shares",
                       f"{name}, which names no commit this clone holds" if commit is None
                       else f"{name}, which shares no history with HEAD", REFLOG_NEXT)
        found.append(commit)
    return Told(tuple(git.heads(found)), word)


def told_by_squash(git: Git) -> Told:
    """What the squash not yet committed in this worktree tells (`gitio.squash_waiting`); `NOTHING` when none stands."""
    found = squash_waiting(git)
    return NOTHING if found is None else Told(tuple(found.tips), SQUASH, found.kept, tuple(found.absent))


# -- which lines are O's --------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Version:
    """One text the old work gave a line: `wrote`, the commit blame credits it to, and `addresses`, those of sections
    on it, in order."""

    wrote: str
    addresses: tuple[str, ...]


@dataclass(frozen=True)
class OldLine:
    """A line of the judged tree that is one of `tip`'s lines unchanged, or one an earlier commit of its own held:
    `wrote`, the commit that wrote it there, and `entered`, the rewritten commit that brought it, None for a line not
    committed yet. `versions`, for a line of an earlier commit, each text the old work gave it: it is judged where all
    lead to one section."""

    wrote: str
    entered: str | None
    tip: str
    versions: frozenset[Version] = frozenset()


@dataclass(frozen=True)
class Alike:
    """The lines of one shape in one file that no order matches with those of `tips`, those of another work with the same
    bytes included, or with `several` one line whose
    versions in the old work lead to more than one section, or with `back` one of which an earlier commit of the old work
    wrote and no order places; `citations`, those of a section they hold; `names`, the
    file's names in the tips; `wrote`, the commits that wrote such a line there."""

    path: str
    lines: tuple[int, ...]
    citations: tuple[Citation, ...]
    tips: tuple[str, ...]
    names: tuple[str, ...]
    wrote: frozenset[str]
    several: bool = False
    back: bool = False


@dataclass
class OldLines:
    lines: dict[tuple[str, int], OldLine] = field(default_factory=dict)
    """By (path, line), the line as a Citation counts it."""
    alike: list[Alike] = field(default_factory=list)
    names: dict[str, set[str]] = field(default_factory=dict)
    """By file, the names it has in the judged tree and in the tips."""


@dataclass(frozen=True)
class _Line:
    number: int
    text: bytes
    addresses: tuple[str, ...]
    """Those of the sections it cites, in order."""
    credited: str = ""
    """The commit git's blame credits the line to, the zero id for one not committed."""

    @property
    def version(self) -> Version:
        return Version(self.credited, self.addresses)


Shape = tuple[bytes, ...]
Shaped = dict[str, dict[Shape, list[_Line]]]
"""By path and shape, in file order, the lines that cite a section."""


def in_number(address: str) -> list[tuple[bool, int, str]]:
    """The order of Addresses as a reader counts them: `DEC-1.2` before `DEC-1.10`."""
    return [(not part.isdigit(), int(part) if part.isdigit() else 0, part) for part in re.split(r"([0-9]+)", address)]


def _section(citation: Citation) -> bool:
    return "." in citation.address


def _shaped(table: CitationTable, texts: dict[str, bytes | None], paths: Iterable[str]) -> Shaped:
    """The lines of `paths` that cite a section, by their shape: a line's bytes with each Address of a section taken
    out. No commit is credited yet."""
    cited: dict[str, dict[int, list[Citation]]] = {}
    wanted = set(paths)
    for citation in table.citations:
        if citation.path in wanted and _section(citation):
            cited.setdefault(citation.path, {}).setdefault(citation.line, []).append(citation)
    out: Shaped = {}
    for path, lines in cited.items():
        data = texts[path] or b""
        split = split_lines(data)
        for number in sorted(lines):
            line, held = split[number - 1], sorted(lines[number], key=lambda citation: citation.start)
            edges = [0, *(edge for citation in held for edge in (citation.start, citation.end)), len(line.text)]
            shape = tuple(line.text[edges[at]:edges[at + 1]].encode("utf-8", "surrogateescape")
                          for at in range(0, len(edges), 2))
            out.setdefault(path, {}).setdefault(shape, []).append(
                _Line(number, data[line.start:line.end], tuple(citation.address for citation in held)))
    return out


def _credited(shaped: Shaped, table: CitationTable, credited: Callable[[dict[str, list[int]]], dict[str, dict[int, str]]],
              keep: Callable[[str, str], bool]) -> Shaped:
    """`shaped`, each line with the commit blame credits it to, less those of a commit `keep` does not take in that
    path."""
    blamed = credited({path: sorted({table.git_line[(path, line.number)] for lines in shapes.values() for line in lines})
                       for path, shapes in shaped.items()})
    out: Shaped = {}
    for path, shapes in shaped.items():
        for shape, lines in shapes.items():
            held = [replace(line, credited=by) for line in lines
                    if keep(path, by := blamed[path][table.git_line[(path, line.number)]])]
            if held:
                out.setdefault(path, {})[shape] = held
    return out


def _named(out: bytes) -> list[str]:
    return [name.decode("utf-8", "surrogateescape") for raw in out.split(b"\0") if (name := raw.lstrip(b"\n"))]


def rewritten_block(git: Git, commit: str, told: Told, default: str | None) -> list[str]:
    """The revisions that select the rewritten commits of `commit`'s history: those neither a tip nor the default branch
    holds, or, where the default branch holds `commit` itself, those no tip holds."""
    landed = default is not None and git.is_ancestor(commit, default)
    return [*(f"^{tip}" for tip in told.tips), *([] if default is None or landed else [f"^{default}"])]


def rewritten_files(git: Git, commit: str, block: list[str]) -> set[str]:
    """The files the rewritten commits change, against each parent, under every name they had."""
    return set(_named(git.check("log", "--diff-merges=separate", "--name-only", "--no-renames", "-z", "--format=",
                                commit, *block).stdout))


def changed_files(git: Git, tree: Tree, told: Told, default: str | None) -> set[str]:
    """The files a line of the rewritten work can stand in: those the rewritten commits of `tree` change, or, for a
    squash not committed yet, those `tree` changes, as for the commit after a `git
    reset`."""
    if told.squash or told.left:
        return uncommitted_files(git, tree)
    return rewritten_files(git, tree.commit, rewritten_block(git, tree.commit, told, default))


def uncommitted_files(git: Git, tree: Tree) -> set[str]:
    cached = ["--cached"] if tree.kind == "index" else []
    changed = set(_named(git.check("diff-index", "--name-only", "--no-renames", "-z", *cached, tree.commit).stdout))
    return changed | set(tree.overlay if tree.kind == "worktree" else ())


def names_in(git: Git, tip: str, tree: Tree) -> dict[str, str]:
    """The name in `tip` of each file of `tree` that git reads as one of `tip`'s renamed."""
    asked = {"commit": ["diff-tree", "-r", "-M"], "index": ["diff-index", "--cached", "-M"]}.get(
        tree.kind, ["diff-index", "-M"])
    fields = git.check(*asked, "--diff-filter=R", "--name-status", "-z", tip,
                       *([tree.commit] if tree.kind == "commit" else [])).stdout.split(b"\0")
    decoded = [name.decode("utf-8", "surrogateescape") for name in fields]
    return {decoded[at + 2]: decoded[at + 1] for at in range(0, len(decoded) - 2, 3)}


def _state(commit: str, name: str) -> str:
    """The name of the text a commit gives a file, among the texts of several commits."""
    return f"{commit}/{name}"


@dataclass
class _Works:
    """The lines of one shape in each text O's own commits gave a file, `texts`, by `_state`, empty where it holds none,
    and which commit wrote each line there. Blame reads bytes, so where a commit repaired rows alike it gives a row the
    commit of its neighbour; a row is told from its neighbour by its place among as many."""

    git: Git
    parents: dict[str, list[str]]
    names: list[str]
    texts: dict[str, list[_Line]]

    def written(self, state: str) -> list[_Line]:
        lines = self.texts[state]
        return [replace(line, credited=self._writer(state, at)) for at, line in enumerate(lines)]

    def _writer(self, state: str, at: int) -> str:
        """The commit that wrote the line at the place `at`: the one blame names, unless that commit's own text holds
        another line there; then the first, back from `state`, whose parents hold another."""
        lines = self.texts[state]
        named = lines[at].credited
        there = self._before(named)
        if there is None or len(there[1]) != len(lines) or there[1][at].text == lines[at].text:
            return named
        commit = state.split("/", 1)[0]
        while True:
            earlier = (self._before(parent) for parent in self.parents[commit])
            same = next((found for found in earlier if found is not None and len(found[1]) == len(lines)
                         and found[1][at].text == lines[at].text), None)
            if same is None:
                return commit
            commit = same[0]

    def _before(self, commit: str) -> tuple[str, list[_Line]] | None:
        """The text the file has in `commit`, with the commit of O's own that gave it; None where that one is
        older."""
        while commit in self.parents:
            for name in self.names:
                if (state := _state(commit, name)) in self.texts:
                    return commit, self.texts[state]
            before = self.parents[commit]
            if len(before) > 1:
                ids = self.git.object_ids([f"{each}:{name}" for each in (commit, *before) for name in self.names])
                before = [parent for parent in before
                          if all(ids[f"{parent}:{name}"] == ids[f"{commit}:{name}"] for name in self.names)]
            if not before:
                return None
            commit = before[0]
        return None


@dataclass
class _Search:
    """The lines git brought back, looked for in the commits of O's own before O (ADR-6.2). `wanted`, by path and shape,
    the places in the shape's lines of the lines asked about; `names`, by path, the names the file has in the judged tree
    and in O; `held`, what the tips hold of each shape; `parents`, those of each of O's own commits."""

    git: Git
    attributor: "Attributor"
    tree: Tree
    tips: list[str]
    own: dict[str, set[str]]
    parents: dict[str, list[str]]
    ours: Shaped
    table_of: Callable[[Tree, set[str]], CitationTable]
    wanted: dict[str, dict[Shape, list[int]]] = field(default_factory=dict)
    names: dict[str, set[str]] = field(default_factory=dict)
    held: dict[tuple[str, Shape], list["_Held"]] = field(default_factory=dict)
    changed: dict[str, tuple[str, str, str]] = field(default_factory=dict)
    """By `_state`, each text O's own commits gave one of the files: the commit, the name and the path."""
    whole: dict[tuple[str, str, Shape], list[_Line]] = field(default_factory=dict)
    """By tip, name and shape, every line of the shape there, those older than O's own commits included."""

    def credit_rows(self, names: dict[str, set[str]]) -> None:
        """Credits to a merge of O's own the rows alike it wrote at their place (`_Works`), where blame gives them several
        commits. A rebase drops that merge, so no commit of the judged tree's says what they meant. A row another commit
        wrote keeps the commit blame names, as in the check of the merge, whose verdict this one is (ADR-6.2)."""
        merges = {commit for commit, before in self.parents.items() if len(before) > 1}
        due = [(place, at) for place, held in self.held.items() for at, item in enumerate(held)
               if len({line.credited for line in item.lines}) > 1] if merges else []
        if not due:
            return
        paths = {path for (path, _), _ in due}
        states = {_state(commit, name): (commit, name, path)
                  for commit, changed in self._changed(set().union(*(names[path] for path in paths)))
                  for path in paths for name in sorted(names[path] & changed)}
        read = self.git.read_objects([f"{commit}:{name}" for commit, name, _ in states.values()])
        held_then = {state: found for state, (commit, name, _) in states.items()
                     if (found := read[f"{commit}:{name}"]) is not None}
        shaped = _shaped(self.table_of(BlobTree(self.git, {state: found[0] for state, found in held_then.items()}),
                                       set(held_then)), {state: found[1] for state, found in held_then.items()}, held_then)
        for (path, shape), at in due:
            item = self.held[(path, shape)][at]
            credited = {line.number: line.credited for line in item.lines}
            works = _Works(self.git, self.parents, sorted(names[path]), {
                **{state: shaped.get(state, {}).get(shape, []) for state, found in states.items() if found[2] == path},
                item.state: [replace(line, credited=credited.get(line.number, ""))
                             for line in self.whole[(item.tip, item.name, shape)]]})
            wrote = {line.number: line.credited for line in works.written(item.state)}
            self.held[(path, shape)][at] = replace(item, lines=[
                replace(line, credited=wrote[line.number]) if wrote[line.number] in merges else line
                for line in item.lines])

    def _named_before(self) -> None:
        """Adds the name each file has in each commit where O's own history leaves the judged tree's."""
        out = self.git.check("rev-list", "--boundary", *self.tips, f"^{self.tree.commit}").lines
        forks = [line[1:] for line in out if line.startswith("-")]
        found = self.git.object_ids([f"{fork}:{path}" for fork in forks for path in self.wanted])
        for fork in forks:
            if any(found[f"{fork}:{path}"] is None for path in self.wanted):
                renamed = names_in(self.git, fork, self.tree)
                for path in self.wanted.keys() & renamed.keys():
                    self.names[path].add(renamed[path])

    def _changed(self, names: set[str]) -> list[tuple[str, set[str]]]:
        """The commits of O's own that change one of the files `names`, newest first, each with those it gives a text none
        of its parents holds."""
        read = self.git.check("-c", "log.showRoot=true", "log", "--full-history", "--diff-merges=separate", "--name-only",
                              "--no-renames", "-z", "--format=%x01%H%x01", *self.tips, f"^{self.tree.commit}", "--",
                              *(f":(top,literal){name}" for name in sorted(names))).stdout
        differs: dict[str, Counter[str]] = {}
        fields = read.split(b"\x01")
        for at in range(1, len(fields) - 1, 2):
            commit = fields[at].decode("ascii")
            differs.setdefault(commit, Counter()).update(set(_named(fields[at + 1])))
        return [(commit, {name for name, times in counted.items() if times >= len(self.parents[commit])})
                for commit, counted in differs.items()]

    def _read(self, states: dict[str, tuple[str, str, str]], texts: dict[str, bytes], blobs: dict[str, str],
              asked: Callable[[str, Shape, list[_Line]], bool]) -> Shaped:
        """The lines, credited to O's own commits, of the shapes `asked` takes in each of `states`; a shape it takes and
        whose lines are all older has none. Where a commit leaves the lines of a shape as its parent had them, they keep
        the commits that wrote them, and blame is not asked."""
        if not states:
            return {}
        table = self.table_of(BlobTree(self.git, {name: blobs[name] for name in states}), set(states))
        shaped = {name: kept for name, shapes in _shaped(table, texts, states).items()
                  if (kept := {shape: lines for shape, lines in shapes.items() if asked(name, shape, lines)})}
        every = set().union(*self.own.values())
        kept: dict[str, dict[Shape, str]] = {}
        for name, shapes in shaped.items():
            before = self._parent_state(*states[name][:2])
            kept[name] = {shape: before for shape, lines in shapes.items() if before is not None
                          and [line.text for line in shaped.get(before, {}).get(shape, ())] == [line.text for line in lines]}
        written = {name: own for name, shapes in shaped.items()
                   if (own := {shape: lines for shape, lines in shapes.items() if shape not in kept[name]})}
        found = _credited(written, table, lambda lines: self.attributor.credited_in(
            {name: (states[name][1], [f"^{self.tree.commit}", states[name][0]], numbers)
             for name, numbers in lines.items()}), lambda _, by: by in every)
        out: Shaped = {}
        for name, shapes in shaped.items():
            for shape, lines in shapes.items():
                writer = name
                while shape in kept[writer]:
                    writer = kept[writer][shape]
                places = {line.number: at for at, line in enumerate(shaped[writer][shape])}
                out.setdefault(name, {})[shape] = [replace(lines[places[line.number]], credited=line.credited)
                                                   for line in found.get(writer, {}).get(shape, [])]
        return out

    def _parent_state(self, commit: str, name: str) -> str | None:
        """The text the file `name` had before the commit that is no merge gave it another, among those of O's own
        commits; None for a merge, for a file it adds and where that text is older."""
        while len(before := self.parents.get(commit, ())) == 1:
            commit = before[0]
            if _state(commit, name) in self.changed:
                return _state(commit, name)
        return None

    def found(self) -> tuple[dict[tuple[str, int], OldLine], list[tuple[str, Shape]], dict[tuple[str, Shape], set[str]]]:
        """The lines found, by path and line; the shapes O holds another number of that no one commit accounts for; and
        any other shape of which a line is back that no order places, with the commits that wrote its bytes."""
        if not self.wanted or all(len(self.own[tip]) == 1 for tip in self.tips):
            return {}, self._other_number(self.wanted), {}
        self._named_before()
        self.changed = {_state(commit, name): (commit, name, path) for commit, changed in self._changed(set().union(*self.names.values()))
                        for path, names in self.names.items() for name in sorted(names & changed)}
        states = {state: found for state, found in self.changed.items() if found[0] not in self.tips}
        read = self.git.read_objects([f"{commit}:{name}" for commit, name, _ in states.values()])
        held = {state: found for state, (commit, name, _) in states.items()
                if (found := read[f"{commit}:{name}"]) is not None}
        texts, blobs = ({state: found[at] for state, found in held.items()} for at in (1, 0))
        sought = {path: {self.ours[path][shape][at].text for shape, places in shapes.items() for at in places}
                  for path, shapes in self.wanted.items()}
        first = {state: states[state] for state in held
                 if any(text in texts[state] for text in sought[states[state][2]])}
        lines = self._read(first, texts, blobs, lambda state, shape, lines: shape in self.wanted[states[state][2]] and any(
            line.text in sought[states[state][2]] for line in lines))
        back = {(path, shape) for path, shapes in self.wanted.items() for shape in shapes
                if any(self._same(path, shape, lines.get(state, {}).get(shape, []))
                       for state in first if states[state][2] == path)}
        rest = self._read({state: states[state] for state in held if any(path == states[state][2] for path, _ in back)},
                          texts, blobs, lambda state, shape, _: (states[state][2], shape) in back
                          and shape not in lines.get(state, {}))
        for state, shapes in rest.items():
            lines.setdefault(state, {}).update(shapes)
        out: dict[tuple[str, int], OldLine] = {}
        for path, shape in back:
            texts_of = {state: lines[state][shape] for state in held if states[state][2] == path
                        and shape in lines.get(state, {})}
            works = _Works(self.git, self.parents, sorted(self.names[path]),
                           {**{state: [] for state, found in self.changed.items() if found[2] == path},
                            **{item.state: item.lines for item in self.held.get((path, shape), [])}, **texts_of})
            self._placed(path, shape, [works.written(state) for state in texts_of], out,
                         [works.written(item.state) for item in self.held.get((path, shape), [])])
        unmatched = [(path, shape) for path, shape in self._other_number(self.wanted)
                     if (path, self.ours[path][shape][0].number) not in out]
        unplaced = {(path, shape): wrote for path, shapes in self.wanted.items() for shape, places in shapes.items()
                    if (path, shape) not in unmatched and (wrote := {
                        line.credited for state in first if states[state][2] == path
                        for line in lines.get(state, {}).get(shape, []) for at in places
                        if line.text == self.ours[path][shape][at].text
                        and (path, self.ours[path][shape][at].number) not in out})}
        return out, unmatched, unplaced

    def _other_number(self, wanted: dict[str, dict[Shape, list[int]]]) -> list[tuple[str, Shape]]:
        return [(path, shape) for path, shapes in wanted.items() for shape in shapes if self._counted(path, shape)]

    def _counted(self, path: str, shape: Shape) -> bool:
        """Whether O holds lines of the shape, but another number of them: more is then asked of an earlier commit."""
        held = self.held.get((path, shape), [])
        return bool(held) and len(held[0].lines) != len(self.ours[path][shape])

    def _same(self, path: str, shape: Shape, held: list[_Line]) -> list[int]:
        """The places asked about at which `held`, one earlier text's lines, is the judged tree's: none where they are
        not as many, nor, where O holds another number of them, unless every line is."""
        mine, places = self.ours[path][shape], self.wanted[path][shape]
        if len(held) != len(mine):
            return []
        same = [at for at in places if held[at].text == mine[at].text]
        return [] if self._counted(path, shape) and len(same) < len(mine) else same

    def _placed(self, path: str, shape: Shape, earlier: list[list[_Line]], out: dict[tuple[str, int], OldLine],
                last: list[list[_Line]]) -> None:
        """Adds to `out` the lines of one shape found in `earlier`, the texts O's own commits gave its lines, newest
        first; `last`, those O holds."""
        mine, every = self.ours[path][shape], [*last, *earlier]
        if self._counted(path, shape):
            writers: dict[bytes, set[str]] = {}
            for lines in every:
                for line in lines:
                    writers.setdefault(line.text, set()).add(line.credited)
            if any(len(writers.get(line.text, ())) != 1 for line in mine):
                return
        for lines in earlier:
            for at in self._same(path, shape, lines):
                place = (path, mine[at].number)
                if place not in out:
                    wrote = lines[at].credited
                    out[place] = OldLine(wrote, mine[at].credited, min(tip for tip in self.tips if wrote in self.own[tip]),
                                         frozenset(held[at].version for held in every if len(held) == len(mine)))


@dataclass(frozen=True)
class _Held:
    """The lines of one shape that `tip` holds in the file it calls `name`, written by its own commits."""

    tip: str
    name: str
    lines: list[_Line]

    @property
    def state(self) -> str:
        return _state(self.tip, self.name)

    def work(self) -> tuple[tuple[bytes, str], ...]:
        """What makes two tips hold one work: the same lines, each written by the same commit."""
        return tuple((line.text, line.credited) for line in self.lines)


def _in_tip(git: Git, attributor: "Attributor", tree: Tree, tip: str, own: set[str], paths: Collection[str],
            table_of: Callable[[Tree, set[str]], CitationTable]) -> tuple[Tree, CitationTable, dict[str, str], Shaped, Shaped]:
    """What `tip` holds of the files `paths` of `tree`: its tree, the Citations of these files, the name of each there, their
    lines, and those that its `own` commits wrote."""
    old = CommitTree(git, "was", tip)
    held = old.read_many(sorted(paths))
    renamed = names_in(git, tip, tree) if any(data is None for data in held.values()) else {}
    named = {path: name for path in paths
             if (name := path if held[path] is not None else renamed.get(path)) is not None}
    read = set(named.values())
    table = table_of(old, read)
    shaped = _shaped(table, old.read_many(sorted(read)), read)
    return old, table, named, shaped, _credited(
        shaped, table, lambda lines: attributor.credited(lines, [f"^{tree.commit}", tip]), lambda _, by: by in own)


def squashed_over(git: Git, attributor: "Attributor", tree: Tree, table: CitationTable, told: Told, lines: dict[str, set[int]],
                  table_of: Callable[[Tree, set[str]], CitationTable]) -> dict[tuple[str, int], list[tuple[OldLine, Version]]]:
    """Of `lines` of `tree`, by path, those at whose place among as many alike a tip of the squash not yet committed holds
    other Addresses, which a commit of its own wrote: what it holds there."""
    shaped = _shaped(table, tree.read_many(sorted(lines)), lines)
    out: dict[tuple[str, int], list[tuple[OldLine, Version]]] = {}
    for tip in told.tips:
        own = set(git.check("rev-list", tip, f"^{tree.commit}").lines)
        _, _, named, whole, wrote = _in_tip(git, attributor, tree, tip, own, lines, table_of)
        for path, name in named.items():
            for shape in shaped.get(path, {}).keys() & wrote.get(name, {}).keys():
                mine, theirs = shaped[path][shape], whole[name][shape]
                credited = {line.number: line for line in wrote[name][shape]}
                for line, before in zip(mine, theirs) if len(mine) == len(theirs) else ():
                    if line.number in lines[path] and before.number in credited and before.addresses != line.addresses:
                        held = credited[before.number].version
                        out.setdefault((path, line.number), []).append((OldLine(held.wrote, None, tip), held))
    return out


def old_lines(git: Git, attributor: "Attributor", tree: Tree, table: CitationTable, told: Told, default: str | None,
              paths: Collection[str], table_of: Callable[[Tree, set[str]], CitationTable],
              by_rule: Callable[[Tree, CitationTable, dict[str, set[int]]], dict[tuple[str, int], frozenset[str]]]) -> OldLines:
    """The lines of `paths` that are lines of `told`'s tips unchanged, or that git brought back from an earlier commit of
    theirs. `table` holds every Citation of `tree`, a commit's or one above `HEAD`; `default`, the default branch's
    commit; `table_of`, the Citations of some files of an old commit; `by_rule`, the commits that the rule of a pending
    change credits some lines of an old tip to, none for one it asks about, where blame's cannot stand."""
    out = OldLines()
    zero = git.zero_oid()
    loose = tree.kind != "commit"
    own: dict[str, set[str]] = {}
    parents: dict[str, list[str]] = {}
    for tip in told.tips:
        listed = [line.split() for line in git.check("rev-list", "--parents", tip, f"^{tree.commit}").lines]
        own[tip] = {commit for commit, *_ in listed}
        parents.update((commit, before) for commit, *before in listed)
    tips = [tip for tip in told.tips if own[tip]]
    if not tips:
        return out
    block, brought, touched = [f"^{tree.commit}"], set(), set()
    if not told.squash:
        block = rewritten_block(git, tree.commit, told, default)
        brought = set(git.check("rev-list", tree.commit, *block).lines)
        touched = rewritten_files(git, tree.commit, block) if brought else set()
    unlisted: set[str] = set()
    if loose:
        unlisted = set(table.untracked)
        if tree.kind == "worktree" and tree.proposed and not tree.tracked(tree.proposed):
            unlisted.add(tree.proposed)
        touched |= uncommitted_files(git, tree) | unlisted
    judged = sorted(touched & set(paths))
    if not judged:
        return out
    texts = tree.read_many(judged)

    def blamed(lines: dict[str, list[int]], hidden: list[str]) -> dict[str, dict[int, str]]:
        """The commit blame credits each line of the judged tree to, those `hidden` holds left out; its text not yet
        committed is blamed as a commit (`uncommitted.committed`)."""
        if not loose:
            return attributor.credited(lines, [*hidden, tree.commit])
        if not lines:
            return {}
        with committed(git, tree, sorted(lines), (tree.commit, *git.merge_heads())) as judged_text:
            return attributor.credited(lines, [*hidden, judged_text.commit], judged_text)

    def credited(lines: dict[str, list[int]]) -> dict[str, dict[int, str]]:
        listed = {path: numbers for path, numbers in lines.items() if path not in unlisted}
        return {**blamed(listed, block), **{path: dict.fromkeys(lines[path], zero) for path in lines.keys() & unlisted}}

    every = _shaped(table, texts, judged)
    ours = _credited(every, table, credited, lambda _, by: by in brought or by == zero)
    search = _Search(git, attributor, tree, tips, own, parents, ours, table_of)
    out.names = {path: {path} for path in ours}
    then: dict[str, tuple[Tree, CitationTable]] = {}
    for tip in tips:
        old, table_then, named, shaped, wrote = _in_tip(git, attributor, tree, tip, own[tip], ours, table_of)
        then[tip] = old, table_then
        for path, name in named.items():
            out.names[path].add(name)
            for shape in ours[path].keys() & wrote.get(name, {}).keys():
                search.held.setdefault((path, shape), []).append(_Held(tip, name, wrote[name][shape]))
                search.whole[(tip, name, shape)] = shaped[name][shape]
    search.credit_rows(out.names)
    cited: dict[tuple[str, int], list[Citation]] = {}
    for citation in table.citations:
        if citation.path in ours and _section(citation):
            cited.setdefault((citation.path, citation.line), []).append(citation)

    def of_another_work(path: str, shape: Shape, held: list[_Held]) -> list[_Line]:
        """The lines of the shape that no rewritten commit brought by blame, that have the bytes of a line of `held` and
        that blame gives to a commit no tip holds: as a row repaired after a first squash, which the second brings
        too."""
        theirs, there = {line.text for item in held for line in item.lines}, {line.number for line in ours[path][shape]}
        doubt = {line.number: line for line in every[path][shape] if line.number not in there and line.text in theirs}
        if not doubt:
            return []
        at = {number: table.git_line[(path, number)] for number in doubt}
        by = blamed({path: sorted(at.values())}, [f"^{tip}" for tip in tips])[path]
        older = {commit for commit in {by[line] for line in at.values()}
                 if any(git.is_ancestor(commit, tip) for tip in tips)}
        return [line for number, line in doubt.items() if by[at[number]] not in older]

    def alike(path: str, shape: Shape, held: list[_Held], back: Collection[str] = ()) -> None:
        mine = sorted([*ours[path][shape], *of_another_work(path, shape, held)], key=lambda line: line.number)
        out.alike.append(Alike(path, tuple(line.number for line in mine),
                               tuple(citation for line in mine for citation in cited[(path, line.number)]),
                               tuple(item.tip for item in held), tuple(item.name for item in held),
                               frozenset({*(line.credited for item in held for line in item.lines), *back}),
                               back=bool(back)))

    same: list[tuple[str, _Line, _Line, _Held]] = []
    for path, shapes in ours.items():
        for shape, mine in shapes.items():
            works: dict[tuple, _Held] = {}
            for item in sorted(search.held.get((path, shape), []), key=lambda item: item.tip):
                works.setdefault(item.work(), item)
            held = [item for item in search.held.get((path, shape), []) if works[item.work()] is item]
            search.held[(path, shape)] = held
            entered = [at for at, line in enumerate(mine) if line.credited != zero]
            if len(held) > 1:
                alike(path, shape, held)
                continue
            if held and len(held[0].lines) != len(mine):
                if len(entered) < len(mine):
                    alike(path, shape, held)
                    continue
            elif held:
                same += [(path, line, before, held[0]) for line, before in zip(mine, held[0].lines, strict=True)
                         if line.text == before.text]
                entered = [at for at in entered if mine[at].text != held[0].lines[at].text]
            if entered:
                search.wanted.setdefault(path, {})[shape] = entered
                search.names[path] = set(out.names[path])
    for tip, (old, table_then) in then.items():
        matched = [item for item in same if item[3].tip == tip]
        asked_of: dict[str, set[int]] = {}
        for _, _, before, held_there in matched:
            asked_of.setdefault(held_there.name, set()).add(before.number)
        ruled = by_rule(old, table_then, asked_of) if asked_of else {}
        for path, line, before, held_there in matched:
            wrote_it = ruled.get((held_there.name, before.number), {before.credited})
            if not wrote_it:
                out.alike.append(Alike(path, (line.number,), tuple(cited[(path, line.number)]), (tip,), tuple(out.names[path]),
                                       frozenset({before.credited}), several=True))
            elif by := before.credited if before.credited in wrote_it else min(wrote_it & own[tip], default=None):
                out.lines[(path, line.number)] = OldLine(by, None if line.credited == zero else line.credited, tip)
    back, uncounted, unplaced = search.found()
    out.lines.update(back)
    for path, shape in uncounted:
        alike(path, shape, search.held[(path, shape)])
    for (path, shape), wrote in unplaced.items():
        held = search.held.get((path, shape)) or [
            _Held(tip, name, []) for tip in tips if wrote & own[tip] for name in sorted(out.names[path])[:1]]
        alike(path, shape, held, wrote)
    return out


# -- what the author is asked ---------------------------------------------------------------------------------

@dataclass(frozen=True)
class Question:
    """A finding only an old commit gives: which section the line means. `meaning`, the title it had in the old commit;
    `now`, the title its Address holds in the rewritten work, None where it holds nothing; `plain`, the `next:` of the
    finding the line has when read from the rewritten work alone, None for none; `position`, the Address the finding
    names where a list position gives it."""

    finding: Diagnostic
    path: str
    line: int
    address: str
    tip: str
    meaning: str
    now: str | None
    plain: str | None = None
    position: str | None = None
    fresh: bool = False
    """Whether the line is not committed yet."""

    def next(self, told: Told, lines: int, rewritten: int, keep: str) -> str:
        """The choice when `lines` lines are asked about, `rewritten` of them with a rewrite; after a `git reset`, what to
        write in this line, and no command, which would take lines nobody asked about."""
        if told.left:
            repair = {"E-CITE-STALE": f"write {self.finding.expected}",
                      "E-CITE-DROPPED": "correct or remove the citation"}.get(self.finding.code, "write its new address")
            return f'if you meant "{self.meaning}": {repair}; if you meant "{self.now}": {KEEP_REWRITTEN}'
        was = short(self.tip)
        each = f"to repair the citations of {self.address}"
        if self.finding.code == "E-CITE-STALE":
            repair = "tessr fix" if told.squash else f"tessr fix --was {was}"
            each = f"to repair all {lines} lines" if rewritten == lines else "to repair each line that has a rewrite"
        elif self.finding.code == "E-CITE-DROPPED":
            repair = "correct or remove " + ("the citation" if lines == 1 or self.now is None else "them")
        else:
            repair = (f"tessr fix renumber --plan {self.address}={NEW_ADDRESS}" if told.squash
                      else f"tessr fix renumber --was {was} --plan {self.address}={NEW_ADDRESS}")
        if self.now is None:
            return f"if the section moved: {repair}" if self.finding.code == "E-CITE-IDENTITY" else repair
        keep = keep if self.plain is None else self.plain
        if lines == 1:
            return f'if you meant "{self.meaning}": {repair}; if you meant "{self.now}": {keep}'
        return f'{each}: {repair}; to keep all {lines} as written, {self.address} being "{self.now}" now: {keep}'


@dataclass
class Rewriting:
    """One judgement of a tree whose work git rewrote: what it reads (`tree`, `table`, every Citation of the tree, and
    `by_hand`, what `"was"` told) and what it finds."""

    git: Git
    tree: Tree
    table: CitationTable
    by_hand: Told | None = None
    questions: dict[tuple[str, str], Question] = field(default_factory=dict)
    """By (location, code) of the finding."""
    kept: dict[str, set[tuple[str, int]]] = field(default_factory=dict)
    """By old tip, the lines of a squash that would be asked about, had its author not kept them as written."""
    alike: list[dict[str, Any]] = field(default_factory=list)
    """Each citing file with lines alike that are not judged and of which one can be wrong (`notices`)."""
    right: list[dict[str, Any]] = field(default_factory=list)
    """Each line that still names the section it named in the old commit, and that `check` refuses told nothing."""
    unproved: set[str] = field(default_factory=set)
    """The Addresses the lines of `alike` cite that hold by a position in a list."""
    matched: set[tuple[str, int]] = field(default_factory=set)
    """By path and line, each line found to be one of an old tip."""
    _told: Told | None = None

    @property
    def told(self) -> Told:
        """What the old commits are, `SQUASH_MSG` read once and only for a tree above `HEAD`, outside a merge."""
        if self._told is None:
            above = self.tree.kind != "commit" and self.tree.commit is not None
            self._told = self.by_hand or (told_by_squash(self.git) if above else NOTHING)
        return self._told

    def ask(self, question: Question) -> Diagnostic:
        """The finding with the choice of one line, until `settled` counts them."""
        asked = replace(question.finding, next=question.next(self.told, 1, 1, self._keep(None)))
        self.questions[(asked.location, asked.code)] = replace(question, finding=asked)
        return asked

    def _keep(self, unsettled: str | None) -> str:
        if not self.told.squash:
            return KEEP_REWRITTEN
        return KEEP_SQUASHED if unsettled is None else f"settle the finding of {unsettled} first, then commit again"

    def _asked(self, errors: Iterable[Diagnostic]) -> list[Question]:
        """The questions of `errors`, less a finding a later step gave another `next:`."""
        return [question for error in errors if (question := self.questions.get((error.location, error.code))) is not None
                and question.finding.next == error.next]

    def settled(self, errors: list[Diagnostic], unsettled: str | None) -> list[Diagnostic]:
        """`errors`, the run's findings, each choice saying how many lines it takes. `unsettled`, an id a second document
        states: the squash is not committed before it is settled."""
        asked = self._asked(errors)
        lines = {(question.path, question.line) for question in asked}
        stale = {(question.path, question.line) for question in asked if question.finding.code == "E-CITE-STALE"}
        said = {(question.finding.location, question.finding.code): question.next(
            self.told, len(lines), len(stale), self._keep(unsettled)) for question in asked}
        for question in asked:
            place = (question.finding.location, question.finding.code)
            self.questions[place] = replace(question, finding=replace(question.finding, next=said[place]))
        return [replace(error, next=said[(error.location, error.code)])
                if (error.location, error.code) in said else error for error in errors]

    def notices(self, errors: Iterable[Diagnostic]) -> dict[str, Any]:
        """What the answer says beside its `errors`, already `settled`: `whole`, where each choice takes every line,
        what the author does with a line he corrects by hand: `stage` it, for a squash not committed, else `commit` it;
        `alike`; `right`; `kept`, per old tip, how many lines a squash keeps as written; `absent`, the commits it lists
        that the clone lacks; `positions`, the Addresses a list position gives that a finding names or that the lines of
        `alike` cite, and `unproved`, these last alone. After a `git reset`, `_left` alone."""
        asked = self._asked(errors)
        if self.told.left:
            return self._left(asked)
        choices = [question for question in asked if question.now is not None]
        out: dict[str, Any] = {}
        if choices and len({(question.path, question.line) for question in asked}) > 1:
            out["whole"] = "stage" if self.told.squash else "commit"
        if self.alike:
            out["alike"] = self.alike
        if self.right:
            out["right"] = sorted(self.right, key=lambda item: in_number(item["location"]))
        if self.kept:
            out["kept"] = [{"was": tip, "lines": len(self.kept[tip])} for tip in sorted(self.kept)]
        if self.told.absent:
            out["absent"] = list(self.told.absent)
        positions = {question.position for question in asked if question.position is not None} | self.unproved
        if positions:
            out["positions"] = sorted(positions, key=in_number)
        if self.unproved:
            out["unproved"] = sorted(self.unproved, key=in_number)
        return out

    def _left(self, asked: list[Question]) -> dict[str, Any]:
        """The lines of the commit a `git reset` left that the next commit writes again and that cite another section
        there: `left`, each with the title it had, the title it has, its choice, and `position`, the Address its section
        holds by a place in a list; `alike` and `unproved`; and `matched`, every line that is one of that commit's."""
        fresh = [question for question in asked if question.fresh and question.now is not None]
        return {"matched": self.matched, "alike": self.alike, "unproved": sorted(self.unproved, key=in_number),
                "left": [{"location": question.finding.location, "address": question.address, "meaning": question.meaning,
                          "now": question.now, "was": question.tip, "next": question.finding.next,
                          **({"position": question.position} if question.position is not None else {})}
                         for question in fresh]}
