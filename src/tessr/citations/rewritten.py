"""Which lines of a rewritten work are lines its old commits wrote (ADR-6.2, a rebase, an amend and a squash are judged
as the merge that git did not write down).

- **Told** (`Told`): the tips O the work had before git rewrote it, named by `--was` or the `post-rewrite` hook
  (`told_by_hand`), or by the `SQUASH_MSG` of a squash not yet committed (`told_by_squash`); never guessed.
- **Old lines** (`old_lines`): in one file, the lines of one shape that the rewritten commits brought, or that are not
  committed yet, matched in their order with those of that shape O's own commits wrote, where the two are as many.
- **The choice** (`Question`, `settled`): the `next:` of a finding only an old commit gives.

`identity.CitationJudge` gives each old line the commit that wrote it, and `Rewriting` carries one judgement's inputs in
and what it found out."""

from __future__ import annotations

import re
from collections.abc import Callable, Collection, Iterable, Sequence
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any

from ..documents.markdown import split_lines
from ..foundation.errors import Diagnostic, fail
from ..foundation.gitio import Git
from ..registries.trees import CommitTree, Tree
from .citations import Citation, CitationTable

if TYPE_CHECKING:
    from .identity import Attributor

REBASE, AMEND, SQUASH, BY_HAND = "rebase", "amend", "squash", "rewrite"
"""What git did, as a step names it: `your rebase of <O>`; `rewrite` where a person gave `--was`."""
SQUASHED = b"Squashed commit of the following:"
"""The first line `git merge --squash` writes in `SQUASH_MSG`; `git rebase -i` leaves another text under that name."""
_LISTED = re.compile(rb"^commit ([0-9a-f]{40}|[0-9a-f]{64})$", re.MULTILINE)
KEEP_SQUASHED = ('mv "$(git rev-parse --git-path SQUASH_MSG)" "$(git rev-parse --git-path MERGE_MSG)" '
                 "&& git commit --no-edit")
"""What keeps the lines of a squash as written: git's text under the name of a prepared message."""
KEEP_REWRITTEN = "nothing to do"
NEW_ADDRESS = "<its new address>"
"""What the reader fills in the command that moves the Citations of a section no rewrite is proven for."""
REFLOG_NEXT = "find it in the branch's reflog: git reflog"
CHOSEN = ("E-CITE-STALE", "E-CITE-IDENTITY")
"""The findings whose `next:` is the choice between the old section and the new one (ADR-26.2.24.7)."""


def short(commit: str) -> str:
    return commit[:12]


# -- who tells ----------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Told:
    """The tips a work had before git rewrote it, none an ancestor of another, and what git did. `kept`: the author of a
    squash keeps its lines as written; `absent`, the commits it lists that the clone does not hold."""

    tips: tuple[str, ...]
    word: str
    kept: bool = False
    absent: tuple[str, ...] = ()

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
        commit = git.resolve(name)
        if commit is None or head is None or not (git.shares_history(commit, head) or git.is_shallow()):
            raise fail("E-CLI-USAGE", "--was", "the commit your work was at before git rewrote it cannot be read",
                       "a commit this clone holds, with a history HEAD shares",
                       f"{name}, which names no commit this clone holds" if commit is None
                       else f"{name}, which shares no history with HEAD", REFLOG_NEXT)
        found.append(commit)
    return Told(tuple(git.heads(found)), word)


def told_by_squash(git: Git) -> Told:
    """What the squash not yet committed in this worktree tells: `SQUASH_MSG`, which git removes at the commit, or the
    same text under `MERGE_MSG`, by which the author keeps the lines as written; `NOTHING` when no squash stands, or a
    merge is in progress. The three files are the worktree's own, so no process asks git where they are."""
    folder = git.git_dir()
    if (folder / "MERGE_HEAD").is_file():
        return NOTHING
    message = folder / "SQUASH_MSG"
    kept = not message.is_file()
    if kept:
        message = folder / "MERGE_MSG"
        if not message.is_file():
            return NOTHING
    text = message.read_bytes()
    if text.split(b"\n", 1)[0] != SQUASHED:
        return NOTHING
    listed = [commit.decode("ascii") for commit in _LISTED.findall(text)]
    held = [commit for commit, found in zip(listed, git.objects(listed)) if found is not None and found[1] == "commit"]
    absent = tuple(commit for commit in listed if commit not in set(held))
    return Told(tuple(git.heads(held)), SQUASH, kept, absent)


# -- which lines are O's --------------------------------------------------------------------------------------

@dataclass(frozen=True)
class OldLine:
    """A line of the judged tree that is one of `tip`'s lines unchanged: `wrote`, the commit that wrote it there, and
    `entered`, the rewritten commit that brought it, None for a line not committed yet."""

    wrote: str
    entered: str | None
    tip: str


@dataclass(frozen=True)
class Alike:
    """The lines of one shape in one file that no order matches with those of `tips`, with the Citations of a section
    they hold; `names`, the file's name in each tip."""

    path: str
    lines: tuple[int, ...]
    citations: tuple[Citation, ...]
    tips: tuple[str, ...]
    names: tuple[str, ...]


@dataclass
class OldLines:
    lines: dict[tuple[str, int], OldLine] = field(default_factory=dict)
    """By (path, line), the line as a Citation counts it."""
    alike: list[Alike] = field(default_factory=list)


@dataclass(frozen=True)
class _Line:
    number: int
    text: bytes
    credited: str
    """The commit git's blame credits the line to, the zero id for one not committed."""


Shape = tuple[bytes, ...]


def _in_number(address: str) -> list[tuple[bool, int, str]]:
    """The order of Addresses as a reader counts them: `DEC-1.2` before `DEC-1.10`."""
    return [(not part.isdigit(), int(part) if part.isdigit() else 0, part) for part in re.split(r"([0-9]+)", address)]


def _section(citation: Citation) -> bool:
    return "." in citation.address


def _shaped(data: bytes, cited: dict[int, list[Citation]]) -> dict[int, tuple[Shape, bytes]]:
    """Each line of `cited` with its shape, its bytes with each Address of a section taken out, and its bytes."""
    out = {}
    texts = split_lines(data)
    for number, held in cited.items():
        line = texts[number - 1]
        edges = [0, *(edge for citation in sorted(held, key=lambda citation: citation.start)
                      for edge in (citation.start, citation.end)), len(line.text)]
        shape = tuple(line.text[edges[at]:edges[at + 1]].encode("utf-8", "surrogateescape")
                      for at in range(0, len(edges), 2))
        out[number] = shape, data[line.start:line.end]
    return out


def _by_shape(table: CitationTable, texts: dict[str, bytes | None], paths: Iterable[str],
              credited: Callable[[dict[str, list[int]]], dict[str, dict[int, str]]],
              keep: Callable[[str], bool]) -> dict[str, dict[Shape, list[_Line]]]:
    """By path and shape, in file order, the lines of `paths` that cite a section and that blame credits to a commit
    `keep` takes."""
    cited: dict[str, dict[int, list[Citation]]] = {}
    wanted = set(paths)
    for citation in table.citations:
        if citation.path in wanted and _section(citation):
            cited.setdefault(citation.path, {}).setdefault(citation.line, []).append(citation)
    blamed = credited({path: sorted({table.git_line[(path, number)] for number in lines})
                       for path, lines in cited.items()})
    out: dict[str, dict[Shape, list[_Line]]] = {}
    for path, lines in cited.items():
        shapes = _shaped(texts[path] or b"", lines)
        for number in sorted(lines):
            by = blamed[path][table.git_line[(path, number)]]
            if keep(by):
                shape, text = shapes[number]
                out.setdefault(path, {}).setdefault(shape, []).append(_Line(number, text, by))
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


def _uncommitted_files(git: Git, tree: Tree) -> set[str]:
    cached = ["--cached"] if tree.kind == "index" else []
    changed = set(_named(git.check("diff-index", "--name-only", "--no-renames", "-z", *cached, tree.commit).stdout))
    return changed | set(tree.overlay if tree.kind == "worktree" else ())


def _names_in(git: Git, tip: str, tree: Tree) -> dict[str, str]:
    """The name in `tip` of each file of `tree` that git reads as one of `tip`'s renamed."""
    asked = {"commit": ["diff-tree", "-r", "-M"], "index": ["diff-index", "--cached", "-M"]}.get(
        tree.kind, ["diff-index", "-M"])
    fields = git.check(*asked, "--diff-filter=R", "--name-status", "-z", tip,
                       *([tree.commit] if tree.kind == "commit" else [])).stdout.split(b"\0")
    decoded = [name.decode("utf-8", "surrogateescape") for name in fields]
    return {decoded[at + 2]: decoded[at + 1] for at in range(0, len(decoded) - 2, 3)}


def old_lines(git: Git, attributor: "Attributor", tree: Tree, table: CitationTable, told: Told, default: str | None,
              paths: Collection[str], table_of: Callable[[CommitTree, set[str]], CitationTable]) -> OldLines:
    """The lines of `paths` that are lines of `told`'s tips unchanged. `table` holds every Citation of `tree`, a commit's
    or one above `HEAD`; `default`, the default branch's commit; `table_of`, the Citations of some files of a tip."""
    out = OldLines()
    zero = git.zero_oid()
    loose = tree.kind != "commit"
    own = {tip: set(git.check("rev-list", tip, f"^{tree.commit}").lines) for tip in told.tips}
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
        touched |= _uncommitted_files(git, tree) | unlisted
    judged = sorted(touched & set(paths))
    if not judged:
        return out
    texts = tree.read_many(judged)
    contents = {"commit": {}, "index": texts}.get(tree.kind, getattr(tree, "overlay", {}))

    def credited(lines: dict[str, list[int]]) -> dict[str, dict[int, str]]:
        listed = {path: numbers for path, numbers in lines.items() if path not in unlisted}
        found = attributor.credited(listed, [*block, *([] if loose else [tree.commit])], contents)
        return {**found, **{path: dict.fromkeys(lines[path], zero) for path in lines.keys() & unlisted}}

    ours = _by_shape(table, texts, judged, credited, lambda by: by in brought or by == zero)
    theirs: dict[tuple[str, Shape], list[tuple[str, str, list[_Line]]]] = {}
    for tip in tips:
        old = CommitTree(git, "was", tip)
        held = old.read_many(sorted(ours))
        renamed = _names_in(git, tip, tree) if any(data is None for data in held.values()) else {}
        names = {path: name for path in ours
                 if (name := path if held[path] is not None else renamed.get(path)) is not None}
        read = set(names.values())
        wrote = _by_shape(table_of(old, read), old.read_many(sorted(read)), read,
                          lambda lines, tip=tip: attributor.credited(lines, [f"^{tree.commit}", tip], {}),
                          own[tip].__contains__)
        for path, name in names.items():
            for shape in ours[path].keys() & wrote.get(name, {}).keys():
                theirs.setdefault((path, shape), []).append((tip, name, wrote[name][shape]))
    cited: dict[tuple[str, int], list[Citation]] = {}
    for citation in table.citations:
        if citation.path in ours and _section(citation):
            cited.setdefault((citation.path, citation.line), []).append(citation)
    for (path, shape), held_by in theirs.items():
        mine = ours[path][shape]
        tip, _, written = held_by[0]
        if len(held_by) > 1 or len(written) != len(mine):
            out.alike.append(Alike(path, tuple(line.number for line in mine),
                                   tuple(citation for line in mine for citation in cited[(path, line.number)]),
                                   tuple(tip for tip, _, _ in held_by), tuple(name for _, name, _ in held_by)))
            continue
        for line, before in zip(mine, written, strict=True):
            if line.text == before.text:
                out.lines[(path, line.number)] = OldLine(before.credited,
                                                         None if line.credited == zero else line.credited, tip)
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

    def next(self, told: Told, lines: int, rewritten: int, keep: str) -> str:
        """The choice when `lines` lines are asked about, `rewritten` of them with a rewrite."""
        was = short(self.tip)
        if self.finding.code == "E-CITE-STALE":
            repair = "tessr fix" if told.squash else f"tessr fix --was {was}"
            each = f"to repair all {lines} lines" if rewritten == lines else "to repair each line that has a rewrite"
        else:
            repair = (f"tessr fix renumber --plan {self.address}={NEW_ADDRESS}" if told.squash
                      else f"tessr fix renumber --was {was} --plan {self.address}={NEW_ADDRESS}")
            each = f"to repair the citations of {self.address}"
        if self.now is None:
            return repair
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
        `alike`; `kept`, per old tip, how many lines a squash keeps as written; `absent`, the commits it lists that
        the clone lacks; and `positions`, the Addresses the findings name that a list position gives."""
        asked = self._asked(errors)
        choices = [question for question in asked if question.now is not None]
        out: dict[str, Any] = {}
        if choices and len({(question.path, question.line) for question in asked}) > 1:
            out["whole"] = "stage" if self.told.squash else "commit"
        if self.alike:
            out["alike"] = self.alike
        if self.kept:
            out["kept"] = [{"was": tip, "lines": len(self.kept[tip])} for tip in sorted(self.kept)]
        if self.told.absent:
            out["absent"] = list(self.told.absent)
        positions = sorted({question.position for question in asked if question.position is not None}, key=_in_number)
        if positions:
            out["positions"] = positions
        return out
