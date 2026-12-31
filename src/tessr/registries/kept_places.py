"""A place keeps its Entry's document (ADR-5.2). A place that says only the number, a file that a template with no
`{title}` names or a row keyed by its id, says nothing of the document that stands there. `keep` asks whose it is, once
every place of a registry is read:

1. a document that the branch has from the default branch, by its fork or by a merge, is the Entry's, whatever either
   made of it since;
2. one that the branch added there is the Entry's when it has the text or the title recorded for the number, now or in
   an earlier commit of the branch, or when a `relink` line says so while the default branch holds none there;
3. any other is a **second document**: it binds nothing, and the Entry has the state it has with the place empty.

Recorded are the title the number was given under, the text its row records, and every document that the default branch
holds, or has held, at the place. Where a title is missing on either side, or history is, nothing is judged.

`_Branch` is the one reader of a branch's commits: a judge that is told the commits a rebase, an amend or a squash
replaced gives them to it."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace
from functools import cache, cached_property
from typing import TYPE_CHECKING

from ..config.config import REGISTRIES_FILE, Registry, registries_at_many
from ..config.template import Field
from ..documents.forms import document_title
from ..documents.markdown import plain_text
from ..documents.rows import LOCATOR_MARK, FileRow, RowTable, read_rows
from ..foundation import leftout
from ..foundation.errors import Blank, Diagnostic, adoption, command, literal, operand, pattern_in_next, renaming, title_in_next
from ..foundation.gitio import Git, remembered
from . import moves as moving
from .index import UNREAD_ROWS, DerivedIndex
from .ledger import ACTIVE, REMOVED, RETIRED, Row, granted_titles, title_line
from .states import BOUND, FOLLOWED, PENDING, RELINKED, UNBOUND
from .trees import Tree, WorktreeTree, history_cut, merge_heads, tree_records, versions_before, blobs_at

if TYPE_CHECKING:
    from .entries import Judgement

NEW_PATH = Blank("<new path>")
_LOGGED = re.compile(rb"\x01[0-9a-f]{40,64}")
TREE = ""
"""The judged tree, where a walk begins, as a commit is named."""
_REGULAR = ("100644", "100755")
MOST_NAMED = 8
"""How many places a command line of git names. Past them it asks for every one of the registry, since a system bounds the
length of a command line, and what is asked of too many is left out here."""

KeysSeen = Callable[[Registry, str], Iterable[str]]
"""Every row key the file of a File registry has held on the first-parent history of a commit (`entries.keys_seen`)."""


# -- a document and its title ---------------------------------------------------------------------------------------

def entry_title(registry: Registry, title: str) -> str:
    """`title` less the id of `registry` that `tessr mint` writes before it, whatever entry it names."""
    lead, _, rest = title.partition(" — ")
    return rest if rest and registry.id_number(lead) is not None else title


@dataclass(frozen=True)
class Document:
    """What stands at a place: its bytes, as git stores them, and its title on one line, empty for none."""

    data: bytes
    title: str

    def same_text(self, other: Document) -> bool:
        return self.data.rstrip(b"\r\n") == other.data.rstrip(b"\r\n")


def _file_document(registry: Registry, tree: Tree, data: bytes, path: str) -> Document:
    """The document of the file at `path` of `tree`: with no title, which judges nothing, where a reader fails on
    it (`leftout.reading`)."""
    title = ""
    with leftout.of(tree), leftout.reading(path, data):
        title = document_title(data)
    return Document(data, title_line(entry_title(registry, title)))


def _row_document(data: bytes, row: FileRow) -> Document:
    return Document(data[row.start:row.end], title_line(row.title))


def _rows_by_number(data: bytes, table: RowTable) -> dict[int, tuple[Document, ...]]:
    out: dict[int, list[Document]] = {}
    for row in (*table.rows, *table.duplicates):
        if row.number is not None:
            out.setdefault(row.number, []).append(_row_document(data, row))
    return {number: tuple(documents) for number, documents in out.items()}


def says_number_alone(registry: Registry, row: Row) -> bool:
    """Whether the place that `row` records says its number and no title."""
    if registry.is_file:
        return row.locator.startswith(LOCATOR_MARK) and registry.id_number(row.locator[len(LOCATOR_MARK):]) == row.number
    if row.locator.startswith(LOCATOR_MARK) \
            or any(isinstance(part, Field) and part.kind == "title" for part in registry.template.template.parts):
        return False
    return registry.bears(row.locator) == row.number and any(
        row.locator == registry.template.template.bind(prefix).render_text(row.number, "") for prefix in registry.prefixes)


# -- what is said of a place ------------------------------------------------------------------------------------------

HELD, DELETED, GIVEN, ENDED = "held", "deleted", "given", "ended"
"""What the default branch says of an Entry whose place a second document has: it holds the Entry's document, it held it
and deleted it, it never held it; or the Entry is retired."""


def own_number(registry: Registry, entry_id: str, title: str) -> str:
    """The way out of a second document at the place of `entry_id`: a number of its own, for it and for the citations
    that mean it (ADR-26.2.24.7)."""
    cited = f"change each citation of {entry_id} that means it"
    if registry.is_file:
        return (f"move its text into the row that this writes, delete it here, and {cited}: "
                f"{command('tessr mint', [registry.key, title])}")
    return f"take {entry_id} out of its name and its first line, adopt it with this, then {cited}: tessr adopt <its path> --plan"


def template_in_next(registry: Registry) -> str:
    source, parts = registry.template.source, registry.template.template.parts
    return pattern_in_next(source, [part for part in parts if isinstance(part, str)],
                           "its registry's file_name")


def renamed_as_template(registry: Registry, path: str, tracked: bool) -> str:
    """The rename of the file at `path` to a name of its author's choice, which the Registry's template numbers, then the plan of
    its adoption there; `tracked`, whether `git mv` renames it (`in_index`)."""
    return (f"rename it as {template_in_next(registry)} names a record, then adopt it there: "
            f"{renaming(tracked, [path, NEW_PATH])} && tessr adopt <new path> --plan")


def in_index(tree: Tree, path: str) -> bool:
    """Whether `git mv` renames `path` (`renaming`): not a file of the working tree that the index does not hold."""
    return not isinstance(tree, WorktreeTree) or tree.tracked(path)


def new_record(registry: Registry, path: str, tracked: bool) -> str:
    """The clause that makes the file at `path`, whose name bears another document's number, a record of its own: under a name
    with no number, or, where the declaration takes no such name, under one of its author's choice (ADR-5.2)."""
    folder = path.rpartition("/")[0]
    another = f"{folder}/another.md" if folder else "another.md"
    return "if it is a new record: " + (renamed_as_template(registry, path, tracked) if registry.named else
                                        f"{renaming(tracked, [path, another])} && {adoption(another)}")


def rewritten_or_new(registry: Registry, number: int, member: str, tracked: bool) -> str:
    """The choice of the author of the document at `member`, which bears `number`, the number of an entry whose document is
    gone and which nothing tells it to be (ADR-26.2.24.7)."""
    entry_id = registry.entry_id(number)
    held, own = ("row", "if it is a new row: change its key, then adopt it") if registry.is_file else \
        ("file", new_record(registry, member, tracked))
    return f"if this {held} is {entry_id}, rewritten: {command('tessr relink', [entry_id, member])}; {own}"


def relink_or_own(registry: Registry, number: int, was: str | None, member: str, title: str) -> str:
    """The choice of the author of the document `title` at `member`, which may be that of entry `number`, titled `was`,
    or a new one (ADR-26.2.24.7)."""
    entry_id = registry.entry_id(number)
    shown = title_in_next(was, "") if was else ""
    return (f"if it is {entry_id}{f', {shown}' if shown else ''}: {command('tessr relink', [entry_id, member])}; if it is "
            f"a new document: {own_number(registry, entry_id, title)}")


def unrepeated(entry_id: str, was: str | None, how: str = "was granted as") -> str:
    """What `found` ends with where the line of `relink_or_own` does not repeat the title `was`, `how` the entry had it."""
    return f"; {entry_id} {how} {literal(was)}" if was and not title_in_next(was, "") else ""


@dataclass(frozen=True)
class SecondDocument:
    """Another document at the place of the Entry `number`: the title of each, and what the default branch says of the
    Entry (`HELD` and the others)."""

    registry: Registry
    number: int
    member: str
    title: str
    was: str
    standing: str
    titled: bool = False
    """Whether the place says a title beside the number, so that the document there needs another name."""
    tracked: bool = True
    """Whether `git mv` renames its file (`in_index`)."""
    moved: bool = False
    """Whether a new storage path made this the place of the Entry (`moved_storage`), so that another name is the way out."""
    gone: bool = False
    """Whether, there, the Entry's own document is gone, and the file is none that the default branch holds."""

    @property
    def entry_id(self) -> str:
        return self.registry.entry_id(self.number)

    @property
    def relinks(self) -> bool:
        """Whether its author may say that it is the Entry's document."""
        return self.gone if self.moved else self.standing in (DELETED, GIVEN)

    @property
    def next(self) -> str:
        if self.moved:
            return renamed_or_own(self)
        if self.titled:
            return rewritten_or_new(self.registry, self.number, self.member, self.tracked)
        if not self.relinks:
            return own_number(self.registry, self.entry_id, self.title)
        return relink_or_own(self.registry, self.number, self.was, self.member, self.title)

    def error(self, code: str, location: str, default_ref: str, path: str | None = None) -> Diagnostic:
        """The one message of the place, under the `code` of what met it."""
        was = {HELD: f"is {literal(self.was)} on {default_ref}", DELETED: f"was {literal(self.was)} on {default_ref}",
               GIVEN: f"was given to {literal(self.was)}", ENDED: f"was {literal(self.was)} and is retired"}[self.standing]
        return Diagnostic(code, location, f"{self.entry_id} {was}, and the {'row' if self.registry.is_file else 'file'} "
                          "added at its place is another document", f"{self.entry_id}'s document", literal(self.title),
                          self.next, path=path)


def renamed_or_own(second: SecondDocument) -> str:
    """The way out of another document where a new storage path puts an entry: another name, or, where the Entry's own is gone,
    the word of its author."""
    folder = second.member.rpartition("/")[0]
    other = renaming(second.tracked, [second.member, Blank(f"{operand(folder)}/<another name>.md" if folder
                                                           else "<another name>.md")])
    if not second.relinks:
        return other
    entry_id, shown = second.registry.entry_id(second.number), title_in_next(second.was, "")
    return (f"if it is {entry_id}{f', {shown}' if shown else ''}: {command('tessr relink', [entry_id, second.member])}; if it is another document: {other}")


@dataclass(frozen=True)
class Retitled:
    """An Entry that keeps its document under a title the branch changed, from `was`: told, never refused. `landed`: `was`
    is a title that the default branch holds or held; `again`: a squash or an amend would make `check` ask whose document it
    is, which the `relink` line of the place answers; `of`: the Entry whose document's title it now is."""

    registry: Registry
    number: int
    member: str
    was: str
    title: str
    landed: bool
    again: bool
    of: str | None = None

    @property
    def entry_id(self) -> str:
        return self.registry.entry_id(self.number)

    def to_json(self, default_ref: str) -> dict[str, str]:
        out = {"id": self.entry_id, "path": self.member, "was": self.was, "title": self.title}
        if self.of is not None:
            out["of"] = self.of
        if self.landed:
            out["on"] = default_ref
        if self.again:
            out["next"] = (f"if it is still that document: {command('tessr relink', [self.entry_id, self.member])}; if it is "
                           f"another: {own_number(self.registry, self.entry_id, self.title)}")
        return out


# -- the documents of commits --------------------------------------------------------------------------------------------

class _Commits:
    """The documents that commits hold at the places of a registry, each file read once, by the request's object reader,
    which starts no process. A place is read as the configuration of its own commit gives it, else as the judged tree's or
    the default branch's does, so a change of path, of prefix or of Row form moves no document."""

    def __init__(self, git: Git, index: DerivedIndex, judgement: Judgement, default: str):
        self.git, self.index, self.judgement, self.default = git, index, judgement, default
        self._folders: dict[tuple[str, str], str | None] = {}
        self._names: dict[str, dict[str, str]] = {}
        self._versions: dict[tuple[str, str], dict[int, tuple[Document, ...]] | Document | None] = {}
        self._before: dict[tuple[str, str, str], list[str]] = {}
        self._declared: dict[str | None, Registry | None] = {}

    @cached_property
    def former(self) -> Registry | None:
        """The registry as the default branch declares it, None where the judged tree declares it alike."""
        ours, tree = self.judgement.registry, self.judgement.tree
        spec = f"{self.default}:{REGISTRIES_FILE}"
        if self.git.read_paths([spec])[spec] == tree.shown(REGISTRIES_FILE):
            return None
        declared = (registries_at_many(self.git, [self.default])[self.default] or {}).get(ours.key)
        if declared is None or declared.is_file != ours.is_file:
            return None
        declared = declared.reading(tuple(prefix for prefix in ours.prefixes if prefix != declared.prefix))
        alike = all(getattr(declared, name) == getattr(ours, name) for name in ("path", "prefix", "rows"))
        return None if alike else declared

    def file_of(self, registry: Registry, number: int) -> str:
        """The file that holds the place of entry `number`, as `registry` declares it."""
        return registry.path if registry.is_file else registry.repo_path(self.judgement.head.row(number).locator)

    def blob(self, commit: str, path: str) -> str | None:
        """The blob `commit` holds at `path`, read from the tree above it: the file itself is not."""
        folder, _, name = path.rpartition("/")
        if (commit, folder) not in self._folders:
            found = self.git.objects([f"{commit}:{folder}"])[0]
            held = found is not None and found[1] == "tree"
            self._folders[commit, folder] = found[0] if held else None
            if held and found[0] not in self._names:
                self._names[found[0]] = {name: oid for mode, name, oid in tree_records(found[2], len(found[0]) // 2)
                                         if mode in _REGULAR}
        return self._names.get(self._folders[commit, folder] or "", {}).get(name)

    def at(self, commit: str, number: int) -> tuple[Document, ...]:
        """The documents `commit` holds at the place of entry `number`: none, one, or two: rows of one id, or what the two
        sides of a merge held where its own version does not read."""
        own = self.declared(commit)
        if own is not None:
            return self._documents_of(own, commit, number)
        found = self._documents_of(self.judgement.registry, commit, number)
        if any(document.title for document in found) or self.former is None:
            return found
        return self._documents_of(self.former, commit, number) or found

    def declared(self, commit: str) -> Registry | None:
        """The registry as the configuration of `commit` declares it, None where nothing there reads it."""
        ours = self.judgement.registry
        source = self.blob(commit, REGISTRIES_FILE)
        if source not in self._declared:
            declared = (registries_at_many(self.git, [commit])[commit] or {}).get(ours.key) if source is not None else None
            self._declared[source] = None if declared is None or declared.is_file != ours.is_file else declared.reading(
                tuple(prefix for prefix in ours.prefixes if prefix != declared.prefix))
        return self._declared[source]

    def _documents_of(self, registry: Registry, commit: str, number: int) -> tuple[Document, ...]:
        path = self.file_of(registry, number)
        blob = self.blob(commit, path)
        if blob is None:
            return ()
        slot = registry.prefix + path, blob
        if slot not in self._versions:
            self._versions[slot] = self._read(registry, commit, path, blob)
        found = self._versions[slot]
        if found is None:
            return tuple(document for before in self._read_before(registry, commit, path)
                         for document in self._documents_of(registry, before, number))
        return (found,) if isinstance(found, Document) else found.get(number, ())

    def _read(self, registry: Registry, commit: str, path: str, blob: str) -> dict[int, tuple[Document, ...]] | Document | None:
        """What the version `blob` of the file at `path`, that of `commit`, holds: its document, or its rows by number; None
        where a reader fails on it, which is said (`leftout.reading`)."""
        data = self.git.read_paths([blob])[blob]
        with leftout.older(commit), leftout.reading(path, data):
            if not registry.is_file:
                return Document(data, title_line(entry_title(registry, document_title(data))))
            # Only the default branch's own version is worth a record: the walk's versions are read for a suspect alone.
            table = self.index.rows(data, registry) if commit == self.default else read_rows(
                data, registry.rows, registry.prefix, list(registry.peers), registry.slugs, registry.former)
            return None if table is UNREAD_ROWS else _rows_by_number(data, table)
        return None

    def _read_before(self, registry: Registry, commit: str, path: str) -> list[str]:
        """The newest commits that `commit` stands on whose version of the file at `path` reads (`versions_before`)."""
        slot = registry.prefix, commit, path
        if slot not in self._before:
            def reads(older: str, blob: str) -> bool:
                at = registry.prefix + path, blob
                if at not in self._versions:
                    self._versions[at] = self._read(registry, older, path, blob)
                return self._versions[at] is not None
            self._before[slot] = list(versions_before(self.git, commit, path, lambda older: self.blob(older, path), reads).values())
        return self._before[slot]

    def held(self, numbers: list[int], keys_seen: KeysSeen) -> dict[int, tuple[Document, ...]]:
        """Every document that the first-parent history of the default branch has held at each place, the newest first:
        one log for all the places, and none for a row whose id that history never held."""
        registry = self.former or self.judgement.registry
        if registry.is_file and numbers:
            seen = set(keys_seen(registry, self.default))
            numbers = [number for number in numbers if any(f"{prefix}-{number}" in seen for prefix in registry.prefixes)]
        if not numbers:
            return {}
        declared = [self.judgement.registry, *([self.former] if self.former is not None else [])]
        places = {number: {self.file_of(each, number) for each in declared} for number in numbers}
        paths = sorted(set().union(*places.values()))
        which = "|".join(map(str, numbers)) if len(numbers) <= MOST_NAMED else "[0-9]+"
        ids = f"({'|'.join(registry.prefixes)})-({which})([^0-9]|$)"
        out = self.git.check(
            "log", "--name-only", "-z", "--format=%x01%H", "--first-parent", "--diff-merges=first-parent",
            "--root", "--no-renames", "--no-ext-diff", "--no-textconv", "--text",
            *([f"-G{ids}"] if registry.is_file else []), self.default, "--",
            *(paths if len(paths) <= MOST_NAMED else sorted({each.path for each in declared}))).stdout
        touching: dict[str, list[tuple[int, str]]] = {path: [] for path in paths}
        at, commit = 0, ""
        for token in out.split(b"\0"):
            token = token.lstrip(b"\n")
            if _LOGGED.fullmatch(token):
                at, commit = at + 1, token[1:].decode("ascii")
            elif (path := token.decode("utf-8", "surrogateescape")) in touching:
                touching[path].append((at, commit))
        return {number: tuple(document for _, commit in sorted({each for path in places[number] for each in touching[path]})
                              for document in self.at(commit, number)) for number in numbers}


# -- the branch's history ---------------------------------------------------------------------------------------------

@dataclass
class _Life:
    """A place followed back from the judged tree: the documents the branch `had` from the default branch, and its `own`,
    each it held there since it added one, the newest first."""

    had: list[Document] = field(default_factory=list)
    own: list[Document] = field(default_factory=list)


class _Branch:
    """The commits between the judged tree and the default branch's commit, and the life of a place in them."""

    def __init__(self, git: Git, judgement: Judgement, commits: _Commits, here: dict[int, Document]):
        tree = judgement.tree
        self.commits, self.here = commits, here
        self.heads = (tree.commit, *(merge_heads(git) if tree.kind in ("index", "worktree") else ()))
        self.parents = _above(git, self.heads, commits.default)

    def life(self, number: int) -> _Life:
        life, met = _Life(), set()
        ahead: list[tuple[str, Document | None]] = [(TREE, None)] if number in self.here else [
            (commit, None) for commit in self._nearest(self.heads, number) if commit in self.parents]
        while ahead:
            commit, newer = ahead.pop()
            if commit in met:
                continue
            met.add(commit)
            document = _followed(self._at(commit, number), newer)
            if commit != TREE and commit not in self.parents:
                life.had.append(document)
                continue
            life.own.append(document)
            ahead += [(parent, document) for parent in self._kept(commit, number, document)]
        return life

    def beneath(self, number: int) -> bool:
        """Whether a commit of the default branch that the branch stands on holds a document at the place."""
        return any(self._at(commit, number) for commit in dict.fromkeys(
            parent for above in (self.heads, *self.parents.values()) for parent in above) if commit not in self.parents)

    def _at(self, commit: str, number: int) -> tuple[Document, ...]:
        if commit == TREE:
            return (self.here[number],) if number in self.here else ()
        return self.commits.at(commit, number)

    def _above(self, commit: str) -> tuple[str, ...]:
        return self.heads if commit == TREE else self.parents[commit]

    def _kept(self, commit: str, number: int, document: Document) -> list[str]:
        """The parents whose document `commit` kept: the one of its text, else those of its title, else each that holds
        the place. Where none does, the nearest commit that did on every side: a document deleted, then written again, is
        an edit of what stood there, whatever its title."""
        above = self._above(commit)
        holding = [parent for parent in above if self._at(parent, number)]
        if not holding:
            return self._nearest(above, number)
        text = [parent for parent in holding if any(document.same_text(each) for each in self._at(parent, number))]
        title = [parent for parent in holding if any(document.title == each.title for each in self._at(parent, number))]
        return text[:1] or title or holding

    def _nearest(self, commits: Iterable[str], number: int) -> list[str]:
        found, ahead, met = [], list(commits), set()
        while ahead:
            commit = ahead.pop(0)
            if commit in met:
                continue
            met.add(commit)
            if self._at(commit, number):
                found.append(commit)
            else:
                ahead += self.parents.get(commit, ())
        return found


def _followed(documents: tuple[Document, ...], newer: Document | None) -> Document:
    """The one of `documents`, two rows of one id, that became `newer`: by its text, else by its title, else the first."""
    if newer is None:
        return documents[0]
    return next((each for each in documents if each.same_text(newer)),
                next((each for each in documents if each.title == newer.title), documents[0]))


def _above(git: Git, heads: tuple[str, ...], default: str) -> dict[str, tuple[str, ...]]:
    """The parents of each commit that `heads` reach and `default` does not, listed once per request."""
    if set(heads) == {default}:
        return {}

    def listed() -> dict[str, tuple[str, ...]]:
        out = git.check("rev-list", "--parents", *heads, f"^{default}").text
        return {commit: tuple(parents) for commit, *parents in (line.split() for line in out.splitlines())}

    return remembered(("kept-places-commits", str(git.worktree), heads, default), listed)


# -- the rule -----------------------------------------------------------------------------------------------------------

GRANTED_TITLES = "granted-titles"
"""The derived index's record of the titles a Ledger's head gave its numbers under (`ledger.granted_titles`)."""


def given_titles(git: Git, index: DerivedIndex, registry: Registry, head: str) -> dict[int, list[str]]:
    """The titles each number was given under, the newest first, as a read of its document gives them: a row's title is
    the plain text of what a mint was asked, a file's the text itself."""
    key = {"head": head}
    stored = index.get(GRANTED_TITLES, key)
    if stored is None:
        stored = {str(number): titles for number, titles in sorted(granted_titles(git, registry.key, head).items())}
        index.put(GRANTED_TITLES, key, stored)
    return {int(number): [title_line(plain_text(title, {}) if registry.is_file else title) for title in titles]
            for number, titles in stored.items()}


def keep(git: Git, index: DerivedIndex, judgement: Judgement, default: str | None, keys_seen: KeysSeen,
         emptied: frozenset[int] = frozenset()) -> None:
    """Take from each Entry of `judgement` the second document at its place, against the default branch's commit
    `default`: `Judgement.seconds`, and the changed titles, `Judgement.retitled`. A place under a name that says a title, which
    that branch emptied, is judged for the numbers of `emptied` alone, and any other suspect there is named in
    `Judgement.emptied`. With no suspect it starts no git process."""
    registry, head, tree = judgement.registry, judgement.head, judgement.tree
    if head is None or head.projected or not head.commit or default is None or tree.commit is None:
        return
    commits = _Commits(git, index, judgement, default)
    if registry.is_file and judgement.rows.duplicates:
        judgement.twins = _twins(judgement, commits, given_titles(git, index, registry, head.commit))
    if tree.kind == "commit" and tree.commit == default:
        return
    here, absent = _suspects(git, index, judgement, commits)
    judgement.emptied = frozenset(number for number in here if number not in emptied
                                  and not says_number_alone(registry, judgement.entries[number].row))
    here = {number: document for number, document in here.items() if number not in judgement.emptied}
    if not here and not absent or history_cut(git, tree.commit, registry.horizon) is not None:
        return
    branch = _Branch(git, judgement, commits, here)
    lives = {number: life for number in sorted([*here, *absent]) if (life := branch.life(number)).own}
    given = given_titles(git, index, registry, head.commit)
    landed = {number: commits.at(default, number) for number in lives}
    told: dict[int, list[str]] = {number: [document.title for document in landed[number]] + given.get(number, [])
                                  for number in lives}

    def known(number: int) -> bool:
        """Whether the Entry's document is told with no read of what the default branch held before."""
        life = lives[number]
        if number in here and here[number].title in [*told[number], *(document.title for document in life.had)]:
            return True
        return number not in here and (bool(life.had) or any(document.title in told[number] for document in life.own))

    held = commits.held([number for number in lives if not known(number)], keys_seen)
    lines = {(entry_id, path) for _, entry_id, path in moving.read(tree, registry.declared_form).relink_lines}
    for number, life in lives.items():
        entry, now, past = judgement.entries[number], here.get(number), held.get(number, ())
        recorded = {title for title in [*told[number], *(document.title for document in past)] if title}
        retired = entry.row.state == RETIRED
        was = next((document.title for document in landed[number]), None)
        if was == "" or not recorded or not any(document.title for document in life.own) and (landed[number] or not past):
            continue
        last = next((document.title for document in past if document.title), None)
        if not says_number_alone(registry, entry.row) and (landed[number] or retired or not past):
            continue  # the default branch emptied no place here, and a name that says a title takes no second document
        lined = not landed[number] and not retired and entry.member is not None \
            and (entry.entry_id, moving.row_declared(entry.member, registry.declared_form)) in lines
        its_own = bool(life.had) or any(document.title in recorded or _records(git, entry.row, document)
                                        or any(document.same_text(other) for other in (*landed[number], *past))
                                        for document in life.own)
        if its_own or lined:
            if now is not None and now.title not in {*recorded, *(document.title for document in life.had)}:
                judgement.retitled.append(Retitled(
                    registry, number, entry.member, was or last or given[number][-1], now.title,
                    bool(was or last), not (landed[number] or retired or lined)))
                if lined:
                    judgement.entries[number] = replace(entry, state=RELINKED)
            continue
        if now is not None:
            standing = ENDED if retired else HELD if landed[number] else DELETED if past else GIVEN
            judgement.seconds[entry.member] = SecondDocument(
                registry, number, entry.member, now.title, was or last or next(iter(given.get(number, ())), ""), standing,
                not says_number_alone(registry, entry.row), registry.is_file or in_index(judgement.tree, entry.member))
        landed_beneath = branch.beneath(number) or last is not None and not landed[number]
        judgement.entries[number] = replace(entry, state=RETIRED if retired else UNBOUND if landed_beneath else PENDING,
                                            path=None, followed_from=None)


def _suspects(git: Git, index: DerivedIndex, judgement: Judgement, commits: _Commits
              ) -> tuple[dict[int, Document], list[int]]:
    """The documents to ask about, by number: each whose title is neither the one the default branch holds at its place
    nor, where that branch holds none, one its number was given under; and the entries whose place is empty, though the
    branch may have held a second document there."""
    registry, head = judgement.registry, judgement.head
    doubled = {row.number for row in judgement.rows.duplicates} if registry.is_file else set()
    judged = {number: entry for number, entry in judgement.entries.items()
              if number not in doubled and number not in judgement.earlier and entry.row is not None
              and says_number_alone(registry, entry.row)}
    emptied = {} if registry.is_file else {
        number: entry for number, entry in judgement.entries.items()
        if number not in judged and number not in judgement.earlier and entry.row is not None and entry.state == BOUND and entry.row.state == ACTIVE
        and entry.path == registry.repo_path(entry.row.locator) and commits.blob(commits.default, entry.path) is None}
    standing = {number: entry for number, entry in judged.items()
                if entry.path is not None and entry.state in (BOUND, RETIRED)}
    given = cache(lambda: given_titles(git, index, registry, head.commit))

    def suspect(number: int, document: Document) -> bool:
        titles = [each.title for each in commits.at(commits.default, number)]
        if not document.title and number not in emptied or not titles and _records(git, head.row(number), document):
            return False
        return document.title not in (titles or given().get(number, []))

    suspects = _standing(git, judgement, commits, {**standing, **emptied}, suspect)
    absent = [number for number, entry in judged.items() if entry.row.state == ACTIVE and (
        entry.state == UNBOUND or entry.state == REMOVED
        or entry.state == FOLLOWED and not _followed_own(judgement, commits, number))]
    return suspects, absent


def _standing(git: Git, judgement: Judgement, commits: _Commits, standing: dict,
              suspect: Callable[[int, Document], bool]) -> dict[int, Document]:
    """The document at each place of `standing` that differs from what the default branch holds in the same file, and is a
    `suspect`. A file is read as it stands on the disk, then as git would commit it where that leaves it one."""
    registry, tree = judgement.registry, judgement.tree
    if registry.is_file:
        if not standing or commits.blob(commits.default, registry.path) == git.object_oid("blob", judgement.data):
            return {}
        rows = {row.number: _row_document(judgement.data, row) for row in judgement.rows.rows if row.number in standing}
        return {number: document for number, document in rows.items() if suspect(number, document)}
    differing = set(tree.differing_from({entry.path: commits.blob(commits.default, entry.path)
                                         for entry in standing.values()}))
    changed = {number: entry.path for number, entry in standing.items() if entry.path in differing
               and suspect(number, _file_document(registry, tree, tree.shown(entry.path) or b"", entry.path))}
    texts = tree.read_many(list(changed.values())) if changed else {}
    documents = {number: _file_document(registry, tree, texts[path] or b"", path) for number, path in changed.items()}
    return {number: document for number, document in documents.items() if suspect(number, document)}


def _followed_own(judgement: Judgement, commits: _Commits, number: int) -> bool:
    """Whether the file git follows entry `number` to has the title of the document the default branch holds at its
    place, so it is the Entry's, with no history read."""
    path = judgement.entries[number].path
    title = _file_document(judgement.registry, judgement.tree, judgement.tree.read(path) or b"", path).title
    return bool(title) and title in [document.title for document in commits.at(commits.default, number)]


def _records(git: Git, row: Row, document: Document) -> bool:
    """Whether the ledger's `row` records the text of `document`."""
    return row.blob == git.object_oid("blob", document.data)


# -- two rows of one id --------------------------------------------------------------------------------------------------

def _twins(judgement: Judgement, commits: _Commits, given: dict[int, list[str]]) -> dict[str, list[Diagnostic]]:
    """The refusal of the rows of each key that two rows or more have, by key, where one alone has the title of the
    Entry's document (ADR-9.2): one at each other row."""
    registry, table, out = judgement.registry, judgement.rows, {}
    alike: dict[str, list[FileRow]] = {row.key: [] for row in table.duplicates}
    for row in (*table.rows, *table.duplicates):
        if row.key in alike:
            alike[row.key].append(row)
    for key, rows in alike.items():
        number = rows[0].number
        entry = judgement.entries.get(number) if number is not None else None
        if entry is None or not says_number_alone(registry, entry.row):
            continue
        landed = [document.title for document in commits.at(commits.default, number)]
        last = landed[0] if len(landed) == 1 else next(iter(given.get(number, [])), "")
        own = [row for row in rows if last and title_line(row.title) == last]
        if len(own) != 1:
            continue
        out[key] = [Diagnostic(
            "E-FORM-ROWS", f"{registry.path}:{row.key_line}:{row.key_column}",
            f"two rows have one key, and {entry.entry_id} is the one of line {own[0].line}, {literal(last)}",
            f"{entry.entry_id} on one row", literal(title_line(row.title)),
            f"if it is {registry.entry_id(number)}, edited: make the two rows one; if it is a new document: "
            f"{own_number(registry, registry.entry_id(number), title_line(row.title))}", path=registry.path,
            about=("E-FORM-ROWS", registry.key, number)) for row in rows if row is not own[0]]
    return out


# -- whose title a relink is offered under ---------------------------------------------------------------------------------

class LastTitles:
    """The last title of each entry of a judged tree (ADR-26.2.24.7): the one its document has on the default branch's
    commit `default`, else the one its number was given under."""

    def __init__(self, git: Git, index: DerivedIndex, judgement: Judgement, default: str | None):
        self.git, self.index, self.judgement, self.default = git, index, judgement, default

    @cached_property
    def _commits(self) -> _Commits:
        return _Commits(self.git, self.index, self.judgement, self.default)

    def landed(self, number: int) -> str | None:
        """The title of the document that the default branch holds at the place of entry `number`, None for none."""
        registry, head = self.judgement.registry, self.judgement.head
        row = head.row(number) if head is not None else None
        if self.default is None or row is None or not row.locator \
                or row.locator.startswith(LOCATOR_MARK) != registry.is_file:
            return None
        found = self._commits.at(self.default, number)
        return found[0].title if found else None

    def of(self, number: int) -> str | None:
        """None where nothing says it."""
        head = self.judgement.head
        landed = self.landed(number)
        if landed is not None or head is None or head.projected or not head.commit:
            return landed or None
        return next(iter(self._given.get(number, [])), None)

    @cached_property
    def _given(self) -> dict[int, list[str]]:
        return given_titles(self.git, self.index, self.judgement.registry, self.judgement.head.commit)

    def title(self, member: str) -> str:
        """The title of the candidate `member`, an id of the registry before it left out."""
        judgement, registry = self.judgement, self.judgement.registry
        if registry.is_file:
            return title_line(self._row(member).title)
        return _file_document(registry, judgement.tree, judgement.tree.read(member) or b"", member).title

    def _row(self, member: str) -> FileRow:
        return self.judgement.rows.find(self.judgement.registry.locator(member)[len(LOCATOR_MARK):])

    def admit(self, number: int, member: str) -> bool:
        """Whether `tessr relink` of entry `number` to `member` may be offered alone: under the entry's last title, or
        where one of the two has none. A row keyed by its text has a new title with every new key, which says nothing."""
        if self.judgement.registry.is_file and self._row(member).number != number:
            return True
        title = self.title(member)
        last = self.of(number) if title else None
        return not last or title == last

    def relinking(self, number: int, member: str) -> tuple[str, str]:
        """The `next:` of a candidate that states entry `number`, its relink, alone or in the choice, and what `found` then
        ends with (`unrepeated`)."""
        registry = self.judgement.registry
        entry_id, was = registry.entry_id(number), self.of(number)
        if self.admit(number, member):
            return command("tessr relink", [entry_id, member]), ""
        return relink_or_own(registry, number, was, member, self.title(member)), \
            unrepeated(entry_id, was, "was titled" if self.landed(number) else "was granted as")


def landed_rows(git: Git, index: DerivedIndex, registry: Registry, commit: str) -> RowTable:
    """The rows of the file of `registry` at the default branch's `commit`, once a request: those of the newest version that
    reads (`versions_before`), the first parent's of two, none where none does."""
    def read(at: str) -> RowTable:
        spec = f"{at}:{registry.path}"
        with leftout.older(at):
            return index.rows(git.read_paths([spec])[spec], registry)

    def found() -> RowTable:
        table = read(commit)
        if table is not UNREAD_ROWS:
            return table
        before = versions_before(git, commit, registry.path, lambda at: blobs_at(git, at, [registry.path]).get(registry.path),
                                 lambda at, _: read(at) is not UNREAD_ROWS)
        return next(map(read, before.values()), table)
    return remembered(("landed-rows", git.reader_key, registry, commit), found)


def holds(git: Git, index: DerivedIndex, registry: Registry, default: str, member: str) -> bool:
    """Whether the default branch's commit `default`, which declares `registry`, holds a document at `member`, a file or
    `<file>#<key>`."""
    if not registry.is_file:
        return git.read_paths([f"{default}:{member}"])[f"{default}:{member}"] is not None
    key = member.partition(LOCATOR_MARK)[2]
    number = registry.id_number(key)
    rows = landed_rows(git, index, registry, default).rows
    return any(row.key == key or number is not None and row.number == number for row in rows)
