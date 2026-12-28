"""The moves file, `.tessera/moves` (ADR-6.2, RUL-153): a tree's statements about its own change, reviewed,
reverted and abandoned with it, as Terraform's `moved` blocks are.

UTF-8, one line per LF. A blank line, or one starting with `#`, is no line. Every other line is tab-separated, and its
first field is its kind:

- `section\t<from>\t<from-title>\t<to>\t<to-title>\t<body>`: where a cited section went (`tessr fix renumber <from>=<to>`),
  `<to>` an address, the entry's id or `-`, titles escaped (`%` as `%25`, a tab as `%09`),
  `<body>` the body hash of the node before the breaking step (ADR-6.2's body identity); a line written before
  `<body>` existed, with five fields, covers its address and title whatever the body;
- `confirm\t<address>\t<from-title>\t<to-title>\t<body>`: the node at `<address>` titled `<from-title>`, of that body,
  is the node titled `<to-title>` there after the step (`tessr fix confirm`);
- `draft\t<Provisional id>` and `adopt\t<path>` or `adopt\t<path>#<key>`: the order `tessr sync` grants in;
  `draft\t<Provisional id>\t<path>` or `draft\t<Provisional id>\t<path>#<key>`: the file or row at that locator is a
  drafted adoption, or for a declaring row of the Global registry a drafted name, granted by `tessr sync` through
  the Ledger's `map` (ADR-34.2.9);
- `relink\t<id>\t<path>` or `relink\t<id>\t<path>#<key>`: that file or row is the entry `<id>` (`tessr relink`,
ADR-5.2), followed in every tree holding the line while the entry's recorded locator is absent;
- `released\t<released id>\t<id>`: the released row's last document was adopted again as `<id>` (`tessr fix renumber`),
so each Citation of the released id is `E-CITE-STALE` with its rewrite under `<id>`;
- `drafting`, one field, at the file's head as `tessr draft start` writes it: the tree drafts every act (ADR-34.2.9);
- a drafted act (ADR-34.2.9, `drafted.py`), each naming the generation `<g>` of its Entry or name it was written
  against, in decimal: `retire\t<id>\t<g>`, then the successor's address and the reason (escaped) as further fields,
  the successor empty when only a reason is given; `retire-name\t<name>\t<g>`, then the successor name;
  `release-name\t<name>\t<g>`; `restore\t<id>\t<g>`; `restore-name\t<name>\t<g>`.

A line of another kind, or with another count of fields, or a drafted act whose generation is no decimal number, a
git conflict marker included, or a line that holds a number too long to be an Entry's (ADR-40.2.3), is
`E-MOVES-LINE`; two
`section` or `confirm` lines with one address, title and body (a five-field `section` line agreeing on any body) and
different target addresses, or one section of another entry under two titles (`clashes`), two `relink` lines with one `<id>` and different paths, or two `released` lines with one
`<released id>` and different ids, are `E-MOVES-CONFLICT`, at both lines, and neither is followed. Identical lines
count once. The file is no configuration: it is read from the judged tree, never from the default branch.
`.tessera/.gitattributes` holds `moves merge=union` (`ATTRIBUTES`), written with the file by the command that creates
it, so two branches' appends merge with no conflict marker (ADR-6.2)."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Collection, Hashable
from contextvars import ContextVar
from dataclasses import dataclass

from ..documents.address import PROVISIONAL_TOKEN, provisional_prefix, states_long
from ..documents.rows import LOCATOR_MARK
from ..foundation import ownfiles, toml
from ..foundation.errors import Diagnostic, TesseraError, fail, in_next, literal
from ..foundation import denied
from ..foundation.gitio import Git
from ..foundation.numbers import number_of
from ..config.config import DRAFT_ALL, DesiredState, Registry, source_ref
from ..foundation.wire import REGISTRIES_FILE
from .trees import CommitTree, Tree, head_commit

MOVES_FILE = ".tessera/moves"
ATTRIBUTES_FILE = ".tessera/.gitattributes"
ATTRIBUTES = b"moves merge=union\n"
"""The bytes of `ATTRIBUTES_FILE` the first command creating the moves file writes, never over an existing file."""
SECTION = "section"
CONFIRM = "confirm"
DRAFT = "draft"
ADOPT = "adopt"
RELINK = "relink"
RELEASED = "released"
RETIRE = "retire"
RETIRE_NAME = "retire-name"
RELEASE_NAME = "release-name"
RESTORE = "restore"
RESTORE_NAME = "restore-name"
DRAFTING = "drafting"
DRAFTED = (RETIRE, RETIRE_NAME, RELEASE_NAME, RESTORE, RESTORE_NAME)
"""The kinds of line that draft an act on the Ledger (ADR-34.2.9), each naming the generation it was written against
as its second field."""
DROPPED = "-"
FIELDS = {SECTION: (6, 5), CONFIRM: (5,), DRAFT: (2, 3), ADOPT: (2,), RELINK: (3,), RELEASED: (3,),
          RETIRE: (3, 4, 5), RETIRE_NAME: (3, 4), RELEASE_NAME: (3,), RESTORE: (3,), RESTORE_NAME: (3,), DRAFTING: (1,)}
"""Each kind of line and its counts of tab-separated fields, the kind included: a `section` line written before
`<body>` existed has five; a `released` line has no `<body>`, since a released id is never granted again; a
`retire` line holds its successor and its reason only when it records them."""
REQUIRED = {SECTION: (0, 2, 4), CONFIRM: (0, 3), DRAFT: (0, 1), ADOPT: (0,), RELINK: (0,), RELEASED: (0, 1),
            RETIRE: (0, 1, 3), RETIRE_NAME: (0, 1, 2), RELEASE_NAME: (0, 1), RESTORE: (0, 1), RESTORE_NAME: (0, 1),
            DRAFTING: ()}
"""The fields after the kind that a line of each kind must not leave empty, where the line has them."""
ADDRESSED = {SECTION: (0, 2), CONFIRM: (0,), DRAFT: (0,), RELINK: (0,), RELEASED: (0, 1), RETIRE: (0, 2), RESTORE: (0,)}
"""The fields after the kind that hold an Address, or an id."""
_GENERATION = re.compile(r"0|[1-9][0-9]*")
_ROW_ID = re.compile(r"[A-Z][A-Z0-9]*-[1-9][0-9]*")
MOVES_NEXT = f"edit or delete the line in {MOVES_FILE}"


def escape(title: str) -> str:
    return title.replace("%", "%25").replace("\t", "%09")


def unescape(title: str) -> str:
    return title.replace("%09", "\t").replace("%25", "%")


@dataclass(frozen=True)
class SectionMove:
    """A `section` line: the node at `source` titled `source_title`, whose body before the step has the hash
    `source_body`, became the node at `target` titled `target_title`; `target` is an address, the entry's id
    (`target_title` empty), or `-` (dropped). `source_body` is None for a line written before `<body>` existed, which
    covers any body."""

    source: str
    source_title: str
    target: str
    target_title: str
    source_body: str | None = None

    def line(self) -> str:
        body = "" if self.source_body is None else f"\t{self.source_body}"
        return (f"{SECTION}\t{self.source}\t{escape(self.source_title)}\t{self.target}\t{escape(self.target_title)}"
                f"{body}\n")

    def covers(self, address: str, title: str, body: str) -> bool:
        """Whether this line is keyed by the node at `address` titled `title` whose body has the hash `body`."""
        return (self.source, self.source_title) == (address, title) and self.source_body in (None, body)


@dataclass(frozen=True)
class Confirmation:
    """A `confirm` line: the node at `address` titled `source_title`, whose body before the step has the hash
    `source_body`, is the node titled `target_title` at `address` after it."""

    address: str
    source_title: str
    target_title: str
    source_body: str

    def line(self) -> str:
        return (f"{CONFIRM}\t{self.address}\t{escape(self.source_title)}\t{escape(self.target_title)}\t"
                f"{self.source_body}\n")


def row_declared(member: str, declared: Callable[[str], str]) -> str:
    """`member` with the id that names its row, `<file>#<id>`, read through `declared`: a row under a former prefix is the
    same place (ADR-1.2, ADR-5.2). A file's path, and a row keyed by its text, stay as written."""
    path, mark, key = member.rpartition(LOCATOR_MARK)
    return path + mark + declared(key) if mark and _ROW_ID.fullmatch(key) else member


def _keyed(move: SectionMove | Confirmation) -> tuple[str, str, str | None, tuple[str, str]]:
    """A `section` or `confirm` line's key, the address and title before the step, its body (None: any) and its
    target, the address and title after it."""
    if isinstance(move, Confirmation):
        return move.address, move.source_title, move.source_body, (move.address, move.target_title)
    return move.source, move.source_title, move.source_body, (move.target, move.target_title)


def _leaves(source: str, target: str) -> bool:
    """Whether `target` is a section of another entry than that of `source`."""
    head, _, segments = target.partition(".")
    return bool(segments) and head != source.split(".", 1)[0]


NAMED = 5
"""How many of the lines it conflicts with a finding names."""


class Apart:
    """The lines that state another value under the key a line states its own under, as the finding of that line lists
    them, for every line in time linear in the lines (ADR-40.2.2). A key keeps `NAMED` lines of one value at
    most, and twice as many in all: what it leaves out follows `NAMED` lines of another value, whichever value asks."""

    def __init__(self) -> None:
        self._first: dict[Hashable, list[tuple[Hashable, int]]] = {}
        self._held: Counter[Hashable] = Counter()

    def add(self, number: int, value: Hashable, *keys: Hashable) -> None:
        for key in keys:
            first = self._first.setdefault(key, [])
            if len(first) < 2 * NAMED and self._held[key, value] < NAMED:
                first.append((value, number))
            self._held[key, value] += 1
            self._held[key, None] += 1

    def others(self, value: Hashable, *keys: Hashable) -> str:
        """The numbers of the lines that state another value than `value` under one of `keys`: the first `NAMED`, then how
        many more; empty where there is none."""
        first = sorted(number for key in keys for other, number in self._first.get(key, ()) if other != value)[:NAMED]
        more = sum(self._held[key, None] - self._held[key, value] for key in keys) - len(first)
        return ", ".join(map(str, first)) + (f" and {more} more" if more else "")


def clashes(one: SectionMove | Confirmation, other: SectionMove | Confirmation) -> bool:
    """Whether two `section` or `confirm` lines move one section two ways (`E-MOVES-CONFLICT`): one address and
    title, bodies that agree (a line with no body agrees with any), and different target addresses, or one section of
    another entry under two titles. Two titles at one address of the same entry are two steps, each line covering
    only the step that gives its title (ADR-6.2)."""
    source, title, body, (target, target_title) = _keyed(one)
    other_source, other_title, other_body, (other_target, other_target_title) = _keyed(other)
    return ((source, title) == (other_source, other_title)
            and (target != other_target or _leaves(source, target) and target_title != other_target_title)
            and (body is None or other_body is None or body == other_body))


@dataclass(frozen=True)
class Line:
    """One line of the file that is a line (not blank, not `#`): its 1-based number, its kind and its fields after the
    kind; `fields` is None for a line of no known kind, of another count of fields, or not UTF-8."""

    number: int
    kind: str
    fields: tuple[str, ...] | None


def _apart(found: list[tuple[Line, str, str]]) -> list[tuple[Line, str, str, str]]:
    """Each of `found`, a line, what it speaks of and what it says of it, that another line contradicts, with those
    (`Apart.others`)."""
    apart = Apart()
    for line, key, value in found:
        apart.add(line.number, value, key)
    return [(line, key, value, others) for line, key, value in found if (others := apart.others(value, key))]


@dataclass(frozen=True)
class Moves:
    """A tree's moves file, parsed: every line in file order (`Line`)."""

    lines: tuple[Line, ...] = ()

    @property
    def present(self) -> bool:
        return bool(self.lines)

    @property
    def drafting(self) -> bool:
        """Whether the file holds the line `drafting`: the tree drafts every act (ADR-34.2.9)."""
        return self.drafting_at is not None

    @property
    def drafting_at(self) -> int | None:
        """The number of the file's line `drafting`, None when it holds none (ADR-34.2.9)."""
        return next((line.number for line in self.lines if line.kind == DRAFTING and line.fields is not None), None)

    def reading(self, declared: Callable[[str], str]) -> "Moves":
        """These lines with each Address read through `declared`: a `section` line's `<from>` and `<to>`, a `draft`
        line's Provisional id, a `relink` line's id and the id that names its row (`row_declared`); an `adopt` line
        names a path, kept as written."""
        out = []
        for line in self.lines:
            if line.fields is None or line.kind not in ADDRESSED:
                out.append(line)
                continue
            fields = tuple(declared(field) if index in ADDRESSED[line.kind] and field else field
                           for index, field in enumerate(line.fields))
            if line.kind == RELINK:
                fields = (fields[0], row_declared(fields[1], declared))
            out.append(Line(line.number, line.kind, fields))
        return Moves(tuple(out))

    def through(self, granted: Callable[[], dict[str, str]]) -> "Moves":
        """These lines with each `section` line's Address and `<to-title>` written with a Provisional id that the
        Ledger's `map` holds read with its final id (ADR-6.2, ADR-2.2), as a former prefix is read with the declared
        one, so a grant orphans no line and two lines that name one title name one target (`clashes`); `granted()` gives the declared registries' `map` files, Provisional id -> final id, each in its
        registry's declared prefix (`drafts.granted_all`), and is read only when a line names a Provisional id."""
        named = {line.number for line in self.lines if line.kind == SECTION and line.fields is not None
                 and (any(provisional_prefix(line.fields[index].split(".", 1)[0]) is not None for index in (0, 2))
                      or PROVISIONAL_TOKEN.search(line.fields[3]) is not None)}
        if not named:
            return self
        finals = granted()

        def final(address: str) -> str:
            head = address.split(".", 1)[0]
            return finals[head] + address[len(head):] if head in finals else address

        def read(index: int, field: str) -> str:
            if index == 3:
                return PROVISIONAL_TOKEN.sub(lambda found: finals.get(found[0], found[0]), field)
            return final(field) if index in (0, 2) else field

        return Moves(tuple(Line(line.number, line.kind, tuple(read(index, field)
                                                              for index, field in enumerate(line.fields)))
                           if line.number in named else line for line in self.lines))

    def _known(self, kind: str) -> list[Line]:
        return [line for line in self.lines if line.kind == kind and line.fields is not None]

    def section_lines(self) -> list[tuple[Line, SectionMove]]:
        """Each `section` line of a known shape and the move it states, in file order."""
        return [(line, SectionMove(line.fields[0], unescape(line.fields[1]), line.fields[2], unescape(line.fields[3]),
                                   line.fields[4] if len(line.fields) > 4 else None))
                for line in self._known(SECTION)]

    def confirm_lines(self) -> list[tuple[Line, Confirmation]]:
        """Each `confirm` line of a known shape and the confirmation it states, in file order."""
        return [(line, Confirmation(line.fields[0], unescape(line.fields[1]), unescape(line.fields[2]), line.fields[3]))
                for line in self._known(CONFIRM)]

    def keyed_lines(self) -> list[tuple[Line, SectionMove | Confirmation]]:
        """Each `section` and `confirm` line of a known shape and what it states, in file order."""
        found: list[tuple[Line, SectionMove | Confirmation]] = [*self.section_lines(), *self.confirm_lines()]
        return sorted(found, key=lambda pair: pair[0].number)

    def conflicts(self) -> list[tuple[Line, SectionMove | Confirmation, str]]:
        """Each `section` or `confirm` line that another line of either kind keys by the same address, title and body
        and gives a different target (`clashes`), with those lines (`Apart.others`)."""
        found, apart = [], Apart()
        for line, move in self.keyed_lines():
            source, title, body, target = _keyed(move)
            stated = target if _leaves(source, target[0]) else target[0]
            found.append((line, move, (source, title), body, stated))
            # The key of any body, and that of this line's own, None for a line that agrees with each.
            apart.add(line.number, stated, (source, title), (source, title, body))
        out = []
        for line, move, key, body, stated in found:
            others = apart.others(stated, *((key,) if body is None else ((*key, body), (*key, None))))
            if others:
                out.append((line, move, others))
        return out

    def _followed(self) -> list[SectionMove | Confirmation]:
        conflicted = {line.number for line, _, _ in self.conflicts()}
        followed: dict[SectionMove | Confirmation, None] = {}
        for line, move in self.keyed_lines():
            if line.number not in conflicted:
                followed.setdefault(move, None)
        return list(followed)

    @property
    def sections(self) -> tuple[SectionMove, ...]:
        """The section moves the identity of cited sections follows: every `section` line in no conflict, an identical
        line counted once, in file order."""
        return tuple(move for move in self._followed() if isinstance(move, SectionMove))

    @property
    def confirmations(self) -> tuple[Confirmation, ...]:
        """The confirmations the identity of cited sections follows: every `confirm` line in no conflict, an identical
        line counted once, in file order."""
        return tuple(move for move in self._followed() if isinstance(move, Confirmation))

    @property
    def grants(self) -> list[tuple[int, str, str]]:
        """Each `draft` line of a draft file or row and each `adopt` line, in file order: its number, its kind and what
        it names."""
        return [(line.number, line.kind, line.fields[0]) for line in self.lines
                if line.kind in (DRAFT, ADOPT) and line.fields is not None
                and not (line.kind == DRAFT and len(line.fields) == 2)]

    @property
    def drafts(self) -> list[tuple[int, str]]:
        """Each `draft` line of a draft file or row: its number and the Provisional id it names, in file order."""
        return [(line.number, line.fields[0]) for line in self._known(DRAFT) if len(line.fields) == 1]

    @property
    def named_drafts(self) -> list[tuple[Line, str, str]]:
        """Each `draft` line of a drafted adoption or a drafted name (ADR-34.2.9): the line, its Provisional id and
        what it names, a file's path, or `<path>#<key>` for a row, in file order."""
        return [(line, line.fields[0], line.fields[1]) for line in self._known(DRAFT) if len(line.fields) == 2]

    @property
    def adopts(self) -> list[tuple[int, str]]:
        """Each `adopt` line: its number and the member it names (`<path>` or `<path>#<key>`), in file order."""
        return [(line.number, line.fields[0]) for line in self._known(ADOPT)]

    @property
    def relink_lines(self) -> list[tuple[Line, str, str]]:
        """Each `relink` line: the line, the entry's id and the path (`<file>#<key>` for a row), in file order."""
        return [(line, line.fields[0], line.fields[1]) for line in self._known(RELINK)]

    def relink_conflicts(self, recorded: Callable[[str], str | None], old: Collection[int] = ()
                         ) -> list[tuple[Line, str, str, str]]:
        """Each `relink` line whose id another line relinks to a different path, with those (`Apart.others`); a
        line naming its entry's recorded locator (`recorded(id)`, what `sync` has written) is inert and in none, nor is one
        of the numbers `old` (`entries.old_lines`)."""
        found = [(line, entry_id, path) for line, entry_id, path in self.relink_lines
                 if recorded(entry_id) != path and line.number not in old]
        return _apart(found)

    def relinks(self, recorded: Callable[[str], str | None], old: Collection[int] = ()) -> dict[str, str]:
        """The relinks a tree holding the file follows: each id's path, a line naming the entry's recorded locator
        left out as inert, one of the numbers `old` too, and an id two other lines relink to different paths left out (`relink_conflicts`)."""
        conflicted = {entry_id for _, entry_id, _, _ in self.relink_conflicts(recorded, old)}
        return {entry_id: path for line, entry_id, path in self.relink_lines
                if entry_id not in conflicted and recorded(entry_id) != path and line.number not in old}

    def released_lines(self) -> list[tuple[Line, str, str]]:
        """Each `released` line: the line, the released id and the id its document was adopted again under."""
        return [(line, line.fields[0], line.fields[1]) for line in self._known(RELEASED)]

    def released_conflicts(self) -> list[tuple[Line, str, str, str]]:
        """Each `released` line whose released id another line gives a different id, with those
        (`Apart.others`)."""
        return _apart(self.released_lines())

    @property
    def released(self) -> dict[str, str]:
        """The id each released id's document was adopted again under: every `released` line in no conflict
        (`released_conflicts`)."""
        conflicted = {source for _, source, _, _ in self.released_conflicts()}
        return {line.fields[0]: line.fields[1] for line in self._known(RELEASED) if line.fields[0] not in conflicted}

    def errors(self) -> list[Diagnostic]:
        """`E-MOVES-LINE` for each line of no known kind or another count of fields, and `E-MOVES-CONFLICT` at each
        line of a `section`, `confirm` or `released` conflict, naming the lines it conflicts with; a `relink` conflict needs the
        ledger (`relink_conflicts`), and its caller reports it."""
        out = []
        for line in self.lines:
            if line.fields is None:
                expected = ", ".join(f"{kind} ({' or '.join(str(count) for count in counts)} tab-separated fields)"
                                     for kind, counts in FIELDS.items())
                found = (f"a {line.kind} line of another count of fields" if line.kind in FIELDS
                         else "a line that is not UTF-8" if line.kind == "" else f"a line of kind {literal(line.kind)}")
                out.append(Diagnostic("E-MOVES-LINE", located(line.number), "the moves file holds a line it cannot read",
                                      f"a line of a known kind: {expected}", found, MOVES_NEXT, path=MOVES_FILE))
        for line, move, others in self.conflicts():
            source, title, _, (target, _) = _keyed(move)
            out.append(Diagnostic(
                "E-MOVES-CONFLICT", located(line.number),
                f'{source} titled {literal(title)} is moved by two lines to different targets, so neither is followed',
                "one target per section", f"{target} here, another at line {others}",
                f"keep the one line that says where {in_next(source, '<from>')} went: {MOVES_NEXT}", path=MOVES_FILE))
        for line, source, target, others in self.released_conflicts():
            out.append(Diagnostic(
                "E-MOVES-CONFLICT", located(line.number),
                f"{source} is given two ids by two released lines, so neither is followed", "one id per released id",
                f"{target} here, another at line {others}",
                f"keep the one line that names the id {in_next(source, '<from>')}'s document was adopted under: {MOVES_NEXT}",
                path=MOVES_FILE))
        return out

    def unnamed(self, line: int, kind: str, named: str) -> Diagnostic:
        """`E-MOVES-LINE` for a `draft` or `adopt` line that names no draft or candidate of the tree."""
        what = "draft" if kind == DRAFT else "candidate, an unnumbered file or row"
        return Diagnostic("E-MOVES-LINE", located(line), f"the {kind} line names no {what} of this tree",
                          f"a {what} of this tree", named, MOVES_NEXT, path=MOVES_FILE)


def relink_conflict(line: int, entry_id: str, path: str, others: str) -> Diagnostic:
    """`E-MOVES-CONFLICT` at the `relink` line `line`, which relinks `entry_id` to `path` while the lines `others`
    relink it elsewhere: neither is followed."""
    return Diagnostic("E-MOVES-CONFLICT", located(line),
                      f"{entry_id} is relinked by two lines to different paths, so neither is followed",
                      "one path per entry", f"{path} here, another at line {others}", relink_conflict_next(entry_id),
                      path=MOVES_FILE)


def relink_refused(line: int, entry_id: str, held: str, path: str) -> Diagnostic:
    """`E-MOVES-CONFLICT` refusing `tessr relink <entry_id> <path>` before any write, at the `relink` line `line` that
    already relinks the entry to `held` (ADR-5.2, AC-28): its `expected` names the verb and what it says."""
    return Diagnostic("E-MOVES-CONFLICT", located(line),
                      f"this line of the moves file relinks {entry_id} to another path; nothing is written",
                      f"one path per entry, as this relink says {path}", f"{held} at line {line}",
                      relink_conflict_next(entry_id), path=MOVES_FILE)


LINE_ELSEWHERE_NEXT = f"edit or delete the line of {MOVES_FILE} that says where it is"
"""The act of a `next:` that would offer an entry a file while a `relink` line takes that entry elsewhere (ADR-5.2)."""


def relink_conflict_next(entry_id: str) -> str:
    """The `next:` of a `relink` conflict of `entry_id`, and of every finding of that entry or of a file a conflicting
    line names while it stands (ADR-5.2): keep one line, never `tessr relink`, which would write a third."""
    return f"keep the one line that says where {in_next(entry_id, 'the Entry named above')} is: {MOVES_NEXT}"


def released_refused(line: int, source: str, target: str) -> Diagnostic:
    """`E-MOVES-CONFLICT` refusing `tessr fix renumber <source>=<target>` before any write, at the `released` line `line`
    that already gives the released id `source` another id: compared by the released id alone."""
    return Diagnostic("E-MOVES-CONFLICT", located(line),
                      f"this line of the moves file gives {source} another id; nothing is written",
                      f"one id per released id, as this renumber says {target}", f"line {line} of {MOVES_FILE}",
                      MOVES_NEXT + " first", path=MOVES_FILE)


def released_line(source: str, target: str) -> str:
    """The `released` line `tessr fix renumber <released id>=<id>` appends."""
    return f"{RELEASED}\t{source}\t{target}\n"


def relink_line(entry_id: str, path: str) -> str:
    """The `relink` line `tessr relink` appends."""
    return f"{RELINK}\t{entry_id}\t{path}\n"


def named_draft_line(provisional: str, member: str) -> str:
    """The `draft` line of a drafted adoption or a drafted name (ADR-34.2.9): its Provisional id and the file or row it
    names."""
    return f"{DRAFT}\t{provisional}\t{member}\n"


def drafting_head(data: bytes | None) -> bytes:
    """`data`, the Moves file's bytes (None: no file), with the line `drafting` at its head (`tessr draft start`): the
    file unchanged when it holds the line already."""
    data = data or b""
    if parse(data).drafting:
        return data
    return f"{DRAFTING}\n".encode("ascii") + data


def without_drafting(data: bytes) -> bytes:
    """`data`, the Moves file's bytes, with its line `drafting` deleted and nothing else (`tessr draft stop`,
    ADR-34.2.9): every other line stays, byte for byte and in its order."""
    lines = data.split(b"\n")
    at = parse(data).drafting_at
    return data if at is None else b"\n".join(lines[:at - 1] + lines[at:])


VALIDATING: ContextVar[bool] = ContextVar("validating", default=False)
"""Whether the running request is `tessr draft stop`, the validation (ADR-34.2.9, RUL-186): the one command of a
drafting tree that writes what others share."""
SHARED_EXPECTED = "a tree that does not draft"
REVIEW_NEXT = "stop here, and tell the human the draft is ready for review"
"""The `next:` of a refusal whose one way on is the validation (ADR-34.2.11.6): an agent stops and reports."""
MEANT_NEXT = "stop here, and tell the human what you meant this command to do"
"""The `next:` of a refused command that no drafted act stands for (ADR-34.2.11.6)."""


@dataclass(frozen=True)
class Drafting:
    """What makes a tree draft every act (ADR-34.2.11): the line `drafting` of the Moves file of the tree a reader
    judges, `here`, and of `HEAD`'s tree, `head`, each its line number or None (ADR-34.2.11.3); and `policy`, the
    Default branch whose configuration sets `policy.draft = "all"`, None where it does not (ADR-34.2.11.4). The tree
    drafts while any of them holds: a deletion that is not committed ends nothing, a start drafts from the command on,
    and the policy drafts every tree of every clone."""

    here: int | None
    head: int | None
    policy: str | None = None

    @property
    def on(self) -> bool:
        return self.here is not None or self.head is not None or self.policy is not None

    @property
    def found(self) -> str:
        """What drafts, as `E-DRAFT-SHARED` names it: the judged tree's line, else `HEAD`'s, which the tree no longer
        holds, else the policy."""
        if self.here is not None:
            return f"the line \"drafting\" at {MOVES_FILE}:{self.here}"
        if self.head is not None:
            return f"the line \"drafting\" at {MOVES_FILE}:{self.head} of HEAD, which the working tree no longer holds"
        return f'policy.draft = "all" in the configuration of {self.policy}'


def head_line(git: Git, commit: str | None = None) -> int | None:
    """The line `drafting` of `HEAD`'s Moves file, `HEAD` read unless its `commit` is given, None with no commit yet or
    no such line (ADR-34.2.11.3)."""
    commit = commit if commit is not None else head_commit(git)
    return parse(CommitTree(git, "HEAD", commit).read(MOVES_FILE)).drafting_at if commit is not None else None


def drafting_of(git: Git, data: bytes | None, policy: str | None = None) -> Drafting:
    """The `Drafting` of a tree whose Moves file holds `data` (None: no file), read beside `HEAD`'s tree, under
    `policy`, the Default branch when its configuration sets `policy.draft = "all"`."""
    return Drafting(parse(data).drafting_at, head_line(git), policy)


def worktree_drafting(git: Git, policy: str | None = None) -> Drafting:
    """The working tree's `Drafting`: its Moves file on the disk, and `HEAD`'s, under `policy`."""
    return drafting_of(git, ownfiles.held(git.worktree, MOVES_FILE), policy)


def drafting_policy(git: Git, state: DesiredState | None) -> str | None:
    """The Default branch, when the configuration its commit holds now sets `policy.draft = "all"` (ADR-34.2.11.4),
    else None: read from the commit the Default branch's ref names at the call, not from `state`, so that a command
    whose own read of the remote brought the policy refuses by it in the same run, before any write; the blob is named
    by that commit's id, so no configured name begins an argument (ADR-29.2.4). None with no state, no commit or no
    configuration there, whose readers refuse before any write."""
    if state is None:
        return None
    tip = git.resolve(source_ref(state.default_branch, state.remote))
    if tip is None:
        return None
    spec = f"{tip}:{REGISTRIES_FILE}"
    data = git.read_paths([spec])[spec]
    if data is None:
        return None
    try:
        policy = toml.loads(data.decode("utf-8")).get("policy", {})
    except (toml.TOMLDecodeError, UnicodeDecodeError):
        return None
    return state.default_branch if isinstance(policy, dict) and policy.get("draft") == DRAFT_ALL else None


def taken_draft(registry: Registry, member: str, owner_id: str, provisional: str, line: int, location: str) -> Diagnostic:
    """`E-DRAFT-CONFLICT` at `location` of the drafted adoption of `member`, whose place the Entry `owner_id` holds in the
    Ledger (ADR-2.2, *A place holds one Entry*; ADR-34.2.9): line `line` of the Moves file drafts it."""
    if registry.is_file:
        return Diagnostic(
            "E-DRAFT-CONFLICT", location, f"{owner_id} holds this place in the ledger, on this branch or another, so this "
            "drafted row is not its row", f"a place no entry of {registry.key} holds, as {provisional} drafts it",
            f"{owner_id} at {member}", "to give this row a number of its own, change its title, edit line "
            f"{line} of {MOVES_FILE} to its new key, then grant it: tessr sync; if {owner_id} is this very row, delete "
            "that line", path=registry.path)
    return Diagnostic(
        "E-DRAFT-CONFLICT", location, f"{owner_id} was recorded at this path meanwhile, so this drafted "
        "adoption is not its file", f"a file no Ledger row records, as {provisional} drafts it",
        f"{owner_id} at {member}", f"to give this file a number of its own, move it, edit line {line} of {MOVES_FILE} to "
        f"its new path, then grant it: tessr sync; if {owner_id} is this very file, delete that line", path=member)


def shared_refusal(location: str, drafting: Drafting, next_action: str) -> TesseraError:
    """`E-DRAFT-SHARED` (ADR-34.2.9, RUL-186): a command of a tree that drafts every act (`drafting`) would write a
    Ledger or a ref of the remote. Its `next_action` never runs the validation (ADR-34.2.11.6): the command as typed
    without `--now`, which drafts the same act, the words that tell its reader to stop, or, for the one act no line can
    draft, a number given back to the document that landed (ADR-2.2), the validation's plan."""
    return fail("E-DRAFT-SHARED", location, "this tree drafts, and this command writes what others share, which "
                "nothing does before the draft is validated", SHARED_EXPECTED, drafting.found, next_action)


def guard_shared(git: Git, location: str, state: DesiredState | None) -> None:
    """The engine's backstop (ADR-34.2.9): every writer of a Ledger or of a ref of the remote calls it before it
    writes, and it refuses `E-DRAFT-SHARED` while the working tree drafts every act, by its line, read from its Moves
    file and from `HEAD`'s (ADR-34.2.11.3), or by the policy the Default branch's commit sets now
    (`drafting_policy`, ADR-34.2.11.4), outside the validation (`VALIDATING`), so a command the up-front refusals miss
    fails closed. Before it, what another account left in git's way, and a copy that took the clone's place, refuse too
    (ADR-3.2.2)."""
    denied.before_ledger(git, state is not None and state.local_mode)
    if VALIDATING.get():
        return
    drafting = worktree_drafting(git, drafting_policy(git, state))
    if drafting.on:
        raise shared_refusal(location, drafting, MEANT_NEXT)


def located(line: int) -> str:
    return f"{MOVES_FILE}:{line}:1"


def parse(data: bytes | None) -> Moves:
    if data is None:
        return Moves()
    out = []
    for number, raw in enumerate(data.split(b"\n"), start=1):
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            out.append(Line(number, "", None))
            continue
        if text == "" or text.startswith("#"):
            continue
        kind, *fields = text.split("\t")
        valid = kind in FIELDS and len(fields) + 1 in FIELDS[kind] and all(
            fields[index] for index in REQUIRED[kind] if index < len(fields)) and (
            kind not in DRAFTED or _GENERATION.fullmatch(fields[1]) is not None and number_of(fields[1]) is not None
            ) and not (kind == RETIRE and len(fields) == 3 and not fields[2]) and not any(
            states_long(fields[index]) for index in ADDRESSED.get(kind, ()) if index < len(fields))
        out.append(Line(number, kind, tuple(fields) if valid else None))
    return Moves(tuple(out))


def read(tree: Tree, declared: Callable[[str], str]) -> Moves:
    """The moves file of `tree`, parsed: its bytes as the tree holds them (as git would commit them, for the working
    tree), or none; each Address of its lines read through `declared`, which reads a former prefix as the declared one
    (`DesiredState.as_declared`, ADR-6.2), so a prefix change orphans no line. A reader of its `section` lines reads
    them through the Ledger's `map` too (`Moves.through`), so a grant orphans none either."""
    return parse(tree.read(MOVES_FILE)).reading(declared)


def appended(data: bytes | None, lines: list[str]) -> bytes:
    """`data`, the file's bytes (None: no file), with each of `lines` (each ending in LF) the file does not hold
    appended in order; a last line with no LF is ended first."""
    data = data or b""
    held = {raw for raw in data.split(b"\n")}
    added = [line for line in dict.fromkeys(lines) if line.encode("utf-8").rstrip(b"\n") not in held]
    if not added:
        return data
    if data and not data.endswith(b"\n"):
        data += b"\n"
    return data + "".join(added).encode("utf-8")


def without(data: bytes, numbers: set[int]) -> bytes:
    """`data` with the lines numbered `numbers` deleted, each with its LF, and no other byte changed."""
    return b"".join(piece for number, piece in enumerate(_lf_pieces(data), start=1) if number not in numbers)


def _lf_pieces(data: bytes) -> list[bytes]:
    """`data` cut after each LF, a CR kept inside its line: the file's lines are LF-terminated only."""
    pieces = [part + b"\n" for part in data.split(b"\n")]
    pieces[-1] = pieces[-1][:-1]
    return [piece for piece in pieces if piece]
