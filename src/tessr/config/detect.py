"""Autodetection on demand: propose a registry's file-name template
from its files, its `exclude` patterns, its document form from its documents, and, for `detect`, its entry shape
from its entries, and `check_links = false` for a registry discovered over documents holding a link C5 would refuse
(UGD-2), as
the declaration diff that writes them, and the command renaming each file whose name states a number the proposed
template does not render, or the reason it is withheld (`renames`, UGD-2). Shared by `tessr init` and `tessr setup detect`,
and by `adopt`'s judgement of a name the declared template does not number (`stated_number`).

The proposal is a function of the listed files' names and bytes and the declaration only; the renames also read the
ledger and the paths the working tree holds, through the `Worktree` `renames` is given."""

from __future__ import annotations

import difflib
import json
import posixpath
import re
import tomllib
import unicodedata
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from typing import Any

from ..documents.forms import (PARAGRAPH, PARAGRAPH_SHAPE, PARAGRAPH_SYNTAX, UNLABELLED_DEFAULT, UNLABELLED_NONE,
                               DocumentForm, FormError, LabelRule, Outline, claimed_entry, compile_rule, match_rule,
                               node_table, outline, structure_nodes)
from ..documents.shapes import (ADDRESS_SEPARATOR, ADDRESSES, DATE, ENFORCE_NEW, HEADINGS_CLOSED, HEADINGS_OPEN, TEXT,
                                EntryFacts, FieldRule, Finding, SectionRule, Shape, cited_registry, field_names,
                                fields_of, is_date, judge_entry, matches_section, measure, own_texts,
                                section_name)
from ..foundation.errors import TesseraError, fail
from . import wildmatch
from .config import NEVER_ENTRIES, REGISTRIES_FILE, ROOT, Registry, make_registry, rewrite_prefix, states_foreign
from .template import (DEFAULT_TEMPLATE, ENDINGS, NOT_NUMBERED, NUMBERED, REFUSED, BoundTemplate, Field, Outcome, TemplateError, is_year,
                       name_title, oversized_component, parse_template, unportable)

STORAGE_TABLE = "storage"
PATH_KEY = "path"
FILE_NAME_KEY = "file_name"
EXCLUDE_KEY = "exclude"
INCLUDE_KEY = "include"
CANDIDATES_KEY = "candidates"
EXCLUDED = "excluded"
"""The coverage outcome of a file the proposed `exclude` covers (UGD-2), judged by no template."""
ZERO = "zero"
"""The coverage outcome of a file the proposed `exclude` covers whose name states 0 under the proposed template
(ADR-4.2): it holds no number, since an id's number is at least 1."""
WIDTH_MAX = 9
FORM_CANDIDATES = (
    LabelRule("heading", "token", " {{#{label}}}", "end"),
    LabelRule("heading", "number", "{label}. "),
    LabelRule("heading", "number", "{label} "),
    LabelRule("item", "code", "{label}. "),
    LabelRule("item", "code", "{label} "),
    LabelRule("item", "token", "{{#{label}}} "),
)

_BARE_KEY = re.compile(r"[A-Za-z0-9_-]+")


LOWERCASE = "{prefix}"
"""Where a candidate writes the registry's prefix in lowercase, as a literal of the template it gives (UGD-2)."""
CANDIDATE_SHAPES = (("{PREFIX}-{n}.md", False), ("{PREFIX}-{n:0W}.md", True), ("{PREFIX}-{n:0W}-{title}.md", True),
                    ("{PREFIX}-{n}-{title}.md", False), ("{n:0W}-{title}.md", True), ("{n}-{title}.md", False),
                    (LOWERCASE + "-{n}.md", False), (LOWERCASE + "-{n:0W}.md", True),
                    (LOWERCASE + "-{n:0W}-{title}.md", True), (LOWERCASE + "-{n}-{title}.md", False),
                    ("{n:0W}-{title}/README.md", True), ("{n}-{title}/README.md", False))
"""The fixed candidate templates in their order (UGD-2), each with whether it is the padded twin of an unpadded one:
the seventh to the tenth write the prefix in lowercase, a literal of the template (`adr-{n:03}-{title}.md` for `ADR`),
as adr-tools and others name records; the last two name one folder per Entry, its document the folder's `README.md`,
as kubernetes/enhancements names its proposals."""


def _width(twin: str, prefix: str, locators: list[str]) -> int | None:
    """W of the padded twin of `twin` (ADR-26.2.21): the one length of the digit runs beginning with `0` that `twin`'s
    number field parses in `locators`, numbered or refused for their padding, never a run elsewhere in a name; None
    when those runs have no length, or more than one, or one above 9."""
    bound = parse_template(twin).bind(prefix)
    widths = {len(outcome.digits) for outcome in (bound.parse(locator) for locator in locators)
              if outcome.digits is not None and outcome.digits.startswith("0")}
    width = widths.pop() if len(widths) == 1 else None
    return width if width is not None and width <= WIDTH_MAX else None


def candidates(locators: list[str], prefix: str) -> list[str]:
    """The fixed candidate list (UGD-2), each `{n:0W}` candidate only when its unpadded twin's number field parses,
    in `locators` under `prefix`, digit runs beginning with `0` of one length W (1 to 9); `LOWERCASE` written as
    `prefix` in lowercase."""
    out = []
    for written, padded in CANDIDATE_SHAPES:
        shape = written.replace(LOWERCASE, prefix.lower())
        if not padded:
            out.append(shape)
            continue
        width = _width(shape.replace("{n:0W}", "{n}"), prefix, locators)
        if width is not None:
            out.append(shape.replace("{n:0W}", f"{{n:0{width}}}"))
    return out


_LEAD = re.compile(r"([A-Za-z][^0-9/{}]*)([0-9]+)(-[^/]+)?\.md")
"""A file name that states its number after a text of its own (ADR-draft-77aa66-1.2.7): the text, which starts with a letter and
holds no digit, the digits, then `-` and a title, or nothing, before `.md`."""


def shared_text(locators: list[str]) -> str | None:
    """The text that the most names of `locators` hold before their number (ADR-draft-77aa66-1.2.7), the first in byte order on
    a tie; None when no two names share one."""
    counted: dict[str, int] = {}
    for match in map(_LEAD.fullmatch, locators):
        if match is not None:
            counted[match.group(1)] = counted.get(match.group(1), 0) + 1
    shared = max(sorted(counted, key=lambda text: text.encode("utf-8", "surrogateescape")), key=counted.__getitem__,
                 default=None)
    return shared if shared is not None and counted[shared] >= 2 else None


def text_candidates(text: str, locators: list[str]) -> list[str]:
    """The templates that hold `text` as a literal before the number (ADR-draft-77aa66-1.2.7), in the order of the fixed list: with
    no title, then with one, the padded twin of each as `candidates` offers it. None for a text no template takes."""
    out = []
    for shape in (f"{text}{{n}}.md", f"{text}{{n}}-{{title}}.md"):
        try:
            width = _width(shape, "", locators)
        except TemplateError:
            return []
        out += [shape.replace("{n}", f"{{n:0{width}}}")] if width is not None else []
        out.append(shape)
    return out


@dataclass(frozen=True)
class Stated:
    """The number a candidate template other than the declared one reads from a name: the template, the
    number, and the digit run it read; or the number a name states beside its Registry's prefix (`stated_beside`), the
    template then None when no text of the name gives one, with the `title` the name holds after it."""

    template: str | None
    number: int
    digits: str
    title: str | None = None


def stated_number(declared: str, prefix: str, locator: str) -> Stated | None:
    """The first candidate template other than `declared`, in the fixed order with each W read from the locator as
    `candidates` reads it, that numbers `locator`, the number it reads and the digits it read them from; None
    when none does. For a locator `declared` does not number, it is the number its name states under a template the
    registry does not declare."""
    for candidate in candidates([locator], prefix):
        if candidate == declared:
            continue
        outcome = parse_template(candidate).bind(prefix).parse(locator)
        if outcome.kind == NUMBERED:
            return Stated(candidate, outcome.number, outcome.digits)
    return None


def stated_beside(prefix: str, locator: str) -> Stated | None:
    """The number the name of `locator` states beside `prefix` (ADR-draft-77aa66-1.2.7, ADR-5.2): the prefix in its own case, at
    the start of the name or after a separator (`-`, `_` or a space), then digits, directly or after one separator,
    then a separator or the end, `.md` left out; the title what follows that separator. The name alone is read, so its
    template is that of its own text, None when it starts with no letter. None for a name that states none, or 0."""
    name = locator.rsplit("/", 1)[-1].removesuffix(".md")
    match = re.search(rf"(?:\A|[-_ ]){re.escape(prefix)}[-_ ]?([0-9]+)(?=[-_ ]|\Z)(?:[-_ ](.+))?", name)
    if match is None or int(match.group(1)) < 1:
        return None
    number, digits = int(match.group(1)), match.group(1)
    own = _LEAD.fullmatch(locator)
    template = next((source for source in text_candidates(own.group(1), [locator]) if parse_template(source).bind(
        prefix).parse(locator).number == number), None) if own is not None else None
    return Stated(template, number, digits, match.group(2))


UNHELD = (".rst", ".adoc", ".asciidoc", ".org", ".txt", ".textile", ".html")
"""The endings, beside those a Registry may hold, whose names state numbers no grant gives (`stated_unread`)."""


def stated_unread(registry: Registry, paths: Iterable[str]) -> dict[int, str]:
    """Each number that a file of `paths` under the storage of `registry`, a directory Registry, states in a format the
    Registry does not hold (ADR-draft-77aa66-1.2.7), with the first such file in byte order: the number its name states under
    the Registry's template, or under a candidate shape, read with the file's own ending; none for a dated name."""
    own = "." + registry.template.source.rpartition(".")[2]
    under = "" if registry.path == ROOT else registry.path + "/"
    out: dict[int, str] = {}
    for path in sorted(paths, key=lambda path: path.encode("utf-8", "surrogateescape")):
        stem, dot, ending = path.rpartition(".")
        if dot + ending == own or dot + ending not in (*ENDINGS, *UNHELD) or not path.startswith(under) \
                or not re.search(r"[0-9]", stem[len(under):]):
            continue
        locator = registry.locator(stem + own)
        outcome = registry.template.parse(locator)
        stated = outcome if outcome.kind == NUMBERED else statement(registry.template, locator)
        if stated is not None and stated.number >= 1:
            out.setdefault(stated.number, path)
    return out


SHALLOW = "shallow"
DATED = "date"
DUPLICATE = "duplicate"
TAKEN = "taken"
NO_TITLE = "no-title"
TARGET = "target"
UNSHALLOW_NEXT = {"shallow": "git fetch --unshallow", "grafts": "git replace --convert-graft-file"}


@dataclass(frozen=True)
class Statement:
    """The number a file's name states (UGD-2), the digit run the reading took it from, and the `{title}` text of
    the template that read it, None when that template has no `{title}`."""

    number: int
    digits: str
    title: str | None

    @property
    def year(self) -> bool:
        """Whether the digits read are a year: exactly four, reading 1900 to 2099 (UGD-2, `date`)."""
        return is_year(self.digits)


def statement(template: BoundTemplate, locator: str) -> Statement | None:
    """What `locator`'s name states under the first reading of UGD-2 that applies: the digits `template` refuses it
    with (none for digits reading 0), else the number the first candidate template other than it reads; None for a
    name `template` numbers, for a name neither reading numbers, and for a dated name, which states no number
    (ADR-4.2)."""
    outcome = template.parse(locator)
    if outcome.kind == NUMBERED or dated(template, locator):
        return None
    if outcome.kind == REFUSED:
        number = int(outcome.digits)
        return Statement(number, outcome.digits, template.title_text(locator)) if number >= 1 else None
    stated = stated_number(template.source, template.prefix, locator)
    if stated is None:
        return None
    return Statement(stated.number, stated.digits,
                     parse_template(stated.template).bind(template.prefix).title_text(locator))


@dataclass(frozen=True)
class Rename:
    """One runnable rename (UGD-2): `tracked` when the git index holds the source (`git mv`, else `mv`), and
    `mkdir` the target's directory the command creates first, None when it exists."""

    source: str
    target: str
    number: int
    tracked: bool
    mkdir: str | None

    def to_json(self) -> dict[str, Any]:
        return {"from": self.source, "to": self.target, "number": self.number, "tracked": self.tracked,
                "mkdir": self.mkdir}


@dataclass(frozen=True)
class Withheld:
    path: str
    number: int
    reason: str

    def to_json(self) -> dict[str, Any]:
        return {"path": self.path, "number": self.number, "reason": self.reason}


@dataclass(frozen=True)
class Worktree:
    """What the renames read of the working tree beyond the registry's files (UGD-2): `shallow`, the reason
    a row of the registry is judged `shallow` (`shallow` or `grafts`, None when none is); `taken`, whether the ledger
    as last fetched has a row for a number; `heading`, a document's root title heading on one line, empty without
    one; `occupied`, whether a target exists or collides with a tracked path; `tracked`, whether the git index holds
    a path; `directory`, whether a directory exists."""

    shallow: str | None
    taken: Callable[[int], bool]
    heading: Callable[[str], str]
    occupied: Callable[[str], bool]
    tracked: Callable[[str], bool]
    directory: Callable[[str], bool]


def renames(registry: Registry, paths: list[str], unregistered: set[str],
            worktree: Worktree) -> tuple[list[Rename], list[Withheld]]:
    """The renames the proposed template P of `registry` (as proposed: its template and its `exclude`) needs (UGD-2):
    each unregistered candidate of `paths` P does not number whose name states a number, moved to P's rendering of it
    with the `{title}` text of its old name, else the slug of its name title (`template.name_title`). A file is
    withheld, the first reason in this order: every one when a row of the registry is judged `shallow`; a number
    read from a year (`date`, which states nothing for the others); another candidate stating its number too (every
    one of them listed, a file P numbers included); `taken`; P needing a title the document lacks; a target not
    portable, with a component over 255 bytes, or `occupied`. Both lists ascend by path as UTF-8 bytes."""
    template = registry.template
    titled = any(isinstance(part, Field) and part.kind == "title" for part in template.template.parts)
    stating: dict[int, list[str]] = {}
    statements: dict[str, Statement] = {}
    for path in paths:
        if not registry.is_candidate(path):
            continue
        locator = registry.locator(path)
        outcome = template.parse(locator)
        found = (Statement(outcome.number, outcome.digits, None) if outcome.kind == NUMBERED
                 else statement(template, locator))
        if found is None:
            continue
        if outcome.kind != NUMBERED and path in unregistered:
            statements[path] = found
        if outcome.kind == NUMBERED or not found.year:
            stating.setdefault(found.number, []).append(path)
    moved: list[Rename] = []
    withheld: dict[str, Withheld] = {}
    for path, found in statements.items():
        number = found.number
        if worktree.shallow is not None:
            withheld[path] = Withheld(path, number, SHALLOW)
            continue
        if found.year:
            withheld[path] = Withheld(path, number, DATED)
            continue
        if len(stating[number]) > 1:
            withheld.update((other, Withheld(other, number, DUPLICATE)) for other in stating[number])
            continue
        if worktree.taken(number):
            withheld[path] = Withheld(path, number, TAKEN)
            continue
        if found.title is not None:
            locator = template.render_text(number, found.title)
        elif titled:
            title = name_title(worktree.heading(path), (registry.prefix,), number)
            if not title:
                withheld[path] = Withheld(path, number, NO_TITLE)
                continue
            locator = template.render(number, title, registry.slugs)
        else:
            locator = template.render_text(number, "")
        target = registry.repo_path(locator)
        if oversized_component(target) is not None or unportable(target) is not None or worktree.occupied(target):
            withheld[path] = Withheld(path, number, TARGET)
            continue
        directory = posixpath.dirname(target)
        moved.append(Rename(path, target, number, worktree.tracked(path),
                            None if not directory or worktree.directory(directory) else directory))

    def by_path(path: str) -> bytes:
        return path.encode("utf-8", "surrogateescape")

    return (sorted(moved, key=lambda rename: by_path(rename.source)),
            sorted(withheld.values(), key=lambda item: by_path(item.path)))


@dataclass(frozen=True)
class Duplicate:
    """A number the proposed template reads in two files or more, none of which a Ledger row binds to it (ADR-26.2.21):
    numbered in neither, each left out by the proposed `exclude` unless its owner named it the record."""

    number: int
    locators: tuple[str, ...]


@dataclass(frozen=True)
class NotProposed:
    """The challenger that numbers the most files where none was eligible and one numbers more than the incumbent
    (ADR-26.2.21): its template, the files it numbers, those it refuses and the first of them, and the files its
    duplicates hold."""

    template: str
    numbered: int
    refused: int
    first_refused: str | None
    duplicated: int


@dataclass(frozen=True)
class Proposal:
    """`file_name` is the proposed declaration (None: the default, no key); `rows` judge, under the proposed
    template, every file the declared `exclude` does not cover; `duplicates`, the numbers it reads twice that no Ledger
    row holds, in number order; `not_proposed`, why a challenger that numbers more than the incumbent kept was not
    proposed, None otherwise."""

    file_name: str | None
    rows: tuple[tuple[str, Outcome], ...]
    duplicates: tuple[Duplicate, ...] = ()
    not_proposed: NotProposed | None = None

    @property
    def template(self) -> str:
        return self.file_name or DEFAULT_TEMPLATE

    def rows_json(self, registry: Registry, paths: list[str]) -> list[dict[str, Any]]:
        """Each file of `paths` in order: `excluded` for one the proposed `exclude` of `registry` (the registry as
        proposed) covers, judged by no template (UGD-2); else its outcome under the proposed template, with `stated`,
        for a file it does not number whose name another candidate numbers, that template and number, and the proposed
        template that does not number it (`adopt` refuses the file, ADR-26.2.24.5), else None. A file whose number
        field, under the proposed template or a candidate, would read
        a date lead is `date`, its `stated` None: no template reads a date as a number (ADR-4.2). A file it does not
        number whose name states an id of another numbering carries that id, `states` (`states_foreign`, ADR-5.2)."""
        judged = dict(self.rows)
        out = []
        bound = parse_template(self.template).bind(registry.prefix)
        for path in paths:
            if registry.excluded(registry.locator(path)):
                zero = bound.parse(registry.locator(path)).states_zero
                out.append({"path": path, "outcome": ZERO if zero else EXCLUDED, "id": None, "stated": None})
                continue
            outcome = judged[path]
            locator = registry.locator(path)
            if outcome.kind == NOT_NUMBERED and dated(registry.template, locator):
                out.append({"path": path, "outcome": DATED, "id": None, "stated": None})
                continue
            stated = stated_number(self.template, registry.prefix, locator) if outcome.kind == NOT_NUMBERED else None
            foreign = states_foreign(registry, path) if outcome.kind == NOT_NUMBERED else None
            out.append({"path": path, "outcome": outcome.kind,
                        "id": registry.entry_id(outcome.number) if outcome.number is not None else None,
                        "stated": {"template": stated.template, "number": stated.number, "proposed": self.template}
                        if stated is not None else None, **({"states": foreign} if foreign is not None else {})})
        return out


def dated(template: BoundTemplate, locator: str) -> bool:
    """Whether `locator` is a dated name (ADR-4.2): the number field of `template`, or of a candidate template of the
    fixed list, would read a date lead in it, so no template numbers it and it states no number."""
    return template.parse(locator).dated or any(parse_template(candidate).bind(template.prefix).parse(locator).dated
                                                for candidate in candidates([locator], template.prefix))


@dataclass(frozen=True)
class _Judged:
    """One template over the files (`_judge`): the files it numbers, those it refuses and the first of them, and the
    numbers it reads in two files or more that no Ledger row holds."""

    numbered: int
    refused: int
    first_refused: str | None
    duplicates: tuple[Duplicate, ...]

    @property
    def duplicated(self) -> int:
        return sum(len(item.locators) for item in self.duplicates)


def _judge(source: str, prefix: str, locators: list[str], challenger: bool,
           held: dict[int, str] | None = None) -> _Judged:
    """One template over `locators` (ADR-26.2.21). The incumbent numbers each file it reads a number in. A
    `challenger` numbers neither file of a number it reads in two files or more, a duplicate, and refuses neither: a
    number a Ledger row binds to one of those files (`held`, number to locator) is that file's, and no duplicate, the
    other file numbered by neither. A dated name is simply not numbered (ADR-4.2), and a name that states 0 counts
    against no template: it holds no number, and the proposal excludes it (`propose_exclude`, ADR-4.2)."""
    bound = parse_template(source).bind(prefix)
    outcomes = [(locator, bound.parse(locator)) for locator in locators]
    refused = [locator for locator, outcome in outcomes if outcome.kind == REFUSED and not outcome.states_zero]
    holders: dict[int, list[str]] = {}
    for locator, outcome in outcomes:
        if outcome.kind == NUMBERED:
            holders.setdefault(outcome.number, []).append(locator)
    first = refused[0] if refused else None
    if not challenger:
        return _Judged(sum(len(found) for found in holders.values()), len(refused), first, ())
    numbered, duplicates = 0, []
    for number in sorted(holders):
        found = holders[number]
        if len(found) == 1 or (held or {}).get(number) in found:
            numbered += 1
        else:
            duplicates.append(Duplicate(number, tuple(found)))
    return _Judged(numbered, len(refused), first, tuple(duplicates))


def propose(registry: Registry, paths: list[str], held: dict[int, str] | None = None) -> Proposal:
    """The registry's declared template (or the default) is the incumbent, judged with each challenger over the
    files of `paths` the declared `exclude` does not cover (UGD-2, ADR-26.2.21); a challenger, of the
    fixed list, then of the text the names share (`shared_text`, ADR-draft-77aa66-1.2.7), is
    eligible when it refuses no file, numbers more files than the incumbent, or as many while the incumbent refuses
    one, and numbers more files than its duplicates hold (`_judge`, `held` the numbers a Ledger row binds). The
    eligible challenger numbering the most files wins, the earlier on a tie; with none eligible the incumbent stays,
    and the challenger that numbers the most, the earlier on a tie, is named when it numbers more than the incumbent
    (`NotProposed`). The proposal's duplicates are the proposed template's."""
    paths = [path for path in paths if not registry.excluded(registry.locator(path))]
    locators = [registry.locator(path) for path in paths]
    incumbent = registry.template.source
    kept = _judge(incumbent, registry.prefix, locators, False)
    winner, winner_numbered = incumbent, None
    best: tuple[str, _Judged] | None = None
    fixed = candidates(locators, registry.prefix)
    text = shared_text(locators)
    shared = [source for source in text_candidates(text, locators) if source not in fixed] if text is not None else []
    for candidate in fixed + shared:
        if candidate == incumbent:
            continue
        judged = _judge(candidate, registry.prefix, locators, True, held)
        beats = judged.numbered > kept.numbered or (judged.numbered == kept.numbered and kept.refused > 0)
        if judged.refused == 0 and beats and judged.numbered > judged.duplicated \
                and (winner_numbered is None or judged.numbered > winner_numbered):
            winner, winner_numbered = candidate, judged.numbered
        if best is None or judged.numbered > best[1].numbered:
            best = (candidate, judged)
    not_proposed = None
    if winner == incumbent and best is not None and best[1].numbered > kept.numbered:
        template, judged = best
        not_proposed = NotProposed(template, judged.numbered, judged.refused,
                                   None if judged.first_refused is None else registry.repo_path(judged.first_refused),
                                   judged.duplicated)
    file_name = None if winner == DEFAULT_TEMPLATE else winner
    judged_registry = make_registry(registry.key, registry.prefix, registry.title, registry.counter_start,
                                    registry.path, file_name, registry.slugs)
    rows = tuple((path, judged_registry.template.parse(locator)) for path, locator in zip(paths, locators))
    duplicates = _judge(winner, registry.prefix, locators, True, held).duplicates
    return Proposal(file_name, rows, duplicates, not_proposed)


def propose_exclude(registry: Registry, paths: list[str], template: str, duplicates: tuple[Duplicate, ...] = (),
                    records: dict[int, str] | None = None) -> tuple[str, ...]:
    """The declared patterns, then, sorted: the files among README.md, index.md, template.md and _template.md at any
    depth that `template` does not number (their locators) and `include` does not list (ADR-26.2.26.4), when no
    declared pattern covers them, none for a `"named"` storage, whose template names no such file a candidate (ADR-5.2); each file whose name states 0 under
    `template`, which holds no number (ADR-4.2); and each file of each of `duplicates` but the one its owner named the
    record (`records`, number to locator); each as a pattern matching it alone (`wildmatch.literal`): no file is
    chosen for the owner, and the number stays free (ADR-26.2.21)."""
    bound = parse_template(template).bind(registry.prefix)
    found = set() if registry.named else {
        registry.locator(path) for path in paths
        if path.rsplit("/", 1)[-1] in NEVER_ENTRIES and bound.parse(registry.locator(path)).kind != NUMBERED
        and not registry.included(path)}
    found.update(registry.locator(path) for path in paths if bound.parse(registry.locator(path)).states_zero)
    found.update(locator for item in duplicates for locator in item.locators
                 if (records or {}).get(item.number) != locator)
    return registry.exclude + tuple(wildmatch.literal(locator)
                                    for locator in sorted(found, key=lambda locator: locator.encode("utf-8"))
                                    if not registry.excluded(locator))


@dataclass(frozen=True)
class RuleCoverage:
    """A proposed rule's coverage: the nodes of its kind it matches and does not match, and, under `unlabelled =
    "default"`, the nodes of its kind no rule of the form labels, which keep their default Address (None otherwise)."""

    rule: LabelRule
    matched: int
    unmatched: int
    unlabelled: int | None = None

    def to_json(self) -> dict[str, Any]:
        return {**self.rule.to_json(), "matched": self.matched, "unmatched": self.unmatched,
                "unlabelled": self.unlabelled}


@dataclass(frozen=True)
class HeldRule:
    """The identity-qualified heading rule that matches the most headings, not proposed (ADR-4.2): the headings it
    matches, and the first node that bars it, as `<path>:<line>` and why."""

    rule: LabelRule
    matched: int
    reason: str

    def to_json(self) -> dict[str, Any]:
        return {**self.rule.to_json(), "matched": self.matched, "reason": self.reason}


@dataclass(frozen=True)
class FormProposal:
    """`form` is the proposed document form (None: the default form, no `document` table); `held`, the identity rule
    detection found and does not propose, None when it found none or proposes it."""

    form: DocumentForm | None
    coverage: tuple[RuleCoverage, ...]
    dropped: int
    held: HeldRule | None = None


IDENTITY_SHAPES = ("code", "number", "section")
IDENTITY_SEPARATORS = (" — ", " – ", " - ", ": ", ". ", " ")
"""The shapes and separators of the identity-qualified heading rules, in their order (ADR-4.2)."""


def identity_candidates(width: int) -> list[LabelRule]:
    """The identity-qualified heading rules `detect` tries after its fixed candidates (ADR-4.2), in order: the leads
    `{id}`, then `{PREFIX}-{n:0W}` when the proposed file-name template pads to `width` (0: it does not); the shapes;
    the separators; each `"<lead>.{label}<separator>"`, `scope = "entry"`."""
    leads = ["{id}"] + ([f"{{PREFIX}}-{{n:0{width}}}"] if width else [])
    return [LabelRule("heading", shape, f"{lead}.{{label}}{separator}")
            for lead in leads for shape in IDENTITY_SHAPES for separator in IDENTITY_SEPARATORS]


@dataclass(frozen=True)
class _Document:
    """A candidate document as the form proposal reads it: its path, bytes, the id its proposed template gives it
    (None for a file it does not number), and its headings below the title as (line, text)."""

    path: str
    data: bytes
    entry_id: str | None
    headings: tuple[tuple[int, str], ...]


def _form_errors(documents: list[_Document], placeholder: str, form: DocumentForm) -> list[tuple[str, FormError]]:
    """Each document's form errors under `form`, read as its own entry (`placeholder` for one with no id)."""
    return [(document.path, error) for document in documents
            for error in node_table(document.data, document.entry_id or placeholder, form).errors]


def propose_form(registry: Registry, documents: list[tuple[str, bytes]]) -> FormProposal:
    """The document form proposal: per node kind, the first candidate rule with the most matches,
    when it matches at least half of that kind's nodes and the documents read under it raise no
    E-FORM-LABEL; a heading rule is `required` when it matches every non-root heading. Then the identity-qualified
    heading rule of ADR-4.2 (`_identity`). A declared form under which every document reads without a form error is
    kept (the incumbent, as a declared template is kept). The plain rules together must also read cleanly, else
    none is proposed. Each document is read as its own entry, the id `registry`'s template gives it."""
    placeholder = registry.entry_id(1)
    read = []
    for path, data in documents:
        parsed = registry.template.parse(registry.locator(path))
        entry_id = registry.entry_id(parsed.number) if parsed.kind == NUMBERED else None
        read.append(_Document(path, data, entry_id,
                              tuple((heading.line, heading.text) for heading in outline(data, None).headings)))
    current = [node_table(document.data, document.entry_id or placeholder, registry.form, registry.slugs)
               for document in read]
    nodes = [structure_nodes(data) for _, data in documents]
    if registry.form is not None and all(not table.errors for table in current):
        kept = _with_paragraphs(registry.form, read, placeholder, nodes)
        return FormProposal(kept, _coverage(kept, nodes), 0)
    chosen: dict[str, LabelRule] = {}
    for kind in ("heading", "item"):
        texts = [text for document in nodes for node_kind, text in document if node_kind == kind]
        best: tuple[int, LabelRule] | None = None
        for rule in (candidate for candidate in FORM_CANDIDATES if candidate.on == kind):
            compiled = compile_rule(rule)
            count = sum(1 for text in texts if match_rule(compiled, text) is not None)
            if not texts or 2 * count < len(texts) or (best is not None and count <= best[0]):
                continue
            if kind == "heading" and count == len(texts):
                rule = replace(rule, required=True)
            if not _form_errors(read, placeholder, DocumentForm((rule,))):
                best = (count, rule)
        if best is not None:
            chosen[kind] = best[1]
    if chosen and _form_errors(read, placeholder, DocumentForm(tuple(chosen.values()))):
        chosen = {}
    form, held = _identity(registry, read, placeholder, chosen)
    if form is None and chosen:
        form = DocumentForm(tuple(chosen.values()))
    if form is not None:
        form = _with_paragraphs(form, read, placeholder, nodes)
    proposed = [node_table(document.data, document.entry_id or placeholder, form, registry.slugs) for document in read]
    kept = {(index, node.kind, node.line) for index, table in enumerate(proposed) for node in table.nodes}
    dropped = sum(1 for index, table in enumerate(current) for node in table.nodes
                  if (index, node.kind, node.line) not in kept)
    return FormProposal(form, _coverage(form, nodes) if form is not None else (), dropped, held)


PARAGRAPH_RULE = LabelRule(PARAGRAPH, PARAGRAPH_SHAPE, PARAGRAPH_SYNTAX)
PARAGRAPH_LEAST = 2
"""The paragraphs of a Registry's documents, at least, that open with one code label and `. ` for the paragraph rule
to be proposed (ADR-26.2.26.5): one `Q1.` opening a report is no slot."""


def _with_paragraphs(form: DocumentForm, documents: list[_Document], placeholder: str,
                     nodes: list[list[tuple[str, str]]]) -> DocumentForm:
    """`form` with the paragraph rule (ADR-26.2.26.5) when at least `PARAGRAPH_LEAST` paragraphs match it, their
    labels all one run of letters, and every document reads with no form error under the form with it; a form that
    declares a paragraph rule, or none of heading and item, as it is: the rule adds nodes to a declared form, and
    never takes the default form's Addresses away."""
    if any(rule.on == PARAGRAPH for rule in form.labels):
        return form
    compiled = compile_rule(PARAGRAPH_RULE)
    labels = [found.label for document in nodes for kind, text in document
              if kind == PARAGRAPH and (found := match_rule(compiled, text)) is not None]
    letters = {label.rstrip("0123456789") for label in labels}
    if len(labels) < PARAGRAPH_LEAST or len(letters) != 1:
        return form
    widened = replace(form, labels=(*form.labels, PARAGRAPH_RULE))
    return form if _form_errors(documents, placeholder, widened) else widened


def _identity(registry: Registry, documents: list[_Document], placeholder: str, chosen: dict[str, LabelRule]
              ) -> tuple[DocumentForm | None, HeldRule | None]:
    """The form holding the identity-qualified heading rule of ADR-4.2 beside the plain rules `chosen`, or None, and
    the rule found and not proposed. The first candidate (`identity_candidates`) that matches the most headings is
    proposed when it matches one, every heading it matches states its own Entry's id, no heading is matched by it and
    by the plain heading rule, and the form reads with no form error. It is `required` when it matches every heading
    below the title; otherwise the form keeps unlabelled nodes' default Addresses (`unlabelled = "default"`) unless
    the plain heading rule labels every other heading."""
    headings = [(document, line, text) for document in documents for line, text in document.headings]
    best: tuple[int, LabelRule] | None = None
    for rule in identity_candidates(registry.template.template.number_field.width):
        compiled = compile_rule(rule)
        count = sum(1 for _, _, text in headings if match_rule(compiled, text) is not None)
        if count and (best is None or count > best[0]):
            best = (count, rule)
    if best is None:
        return None, None
    count, rule = best
    compiled = compile_rule(rule)
    plain = chosen.get("heading")
    plain_compiled = compile_rule(plain) if plain is not None else None
    plain_count = 0
    for document, line, text in headings:
        found = match_rule(compiled, text)
        also = plain_compiled is not None and match_rule(plain_compiled, text) is not None
        plain_count += also
        if found is None:
            continue
        claimed = (claimed_entry(found, document.entry_id, ()) if document.entry_id is not None
                   else f"{found.prefix or registry.prefix}-{found.number}")
        if claimed is not None:
            return None, HeldRule(rule, count, f"{document.path}:{line} states {claimed}")
        if also:
            return None, HeldRule(rule, count, f'{document.path}:{line} is also labelled by "{plain.syntax}"')
    if count == len(headings):
        rule, unlabelled = replace(rule, required=True), UNLABELLED_NONE
    else:
        unlabelled = UNLABELLED_NONE if plain_count == len(headings) - count else UNLABELLED_DEFAULT
    form = DocumentForm(tuple(item for item in (plain, rule, chosen.get("item")) if item is not None), unlabelled)
    errors = _form_errors(documents, placeholder, form)
    if errors:
        path, error = errors[0]
        return None, HeldRule(rule, count, f"{path}:{error.line} {error.message}")
    return form, None


def _coverage(form: DocumentForm, nodes: list[list[tuple[str, str]]]) -> tuple[RuleCoverage, ...]:
    compiled = [compile_rule(rule) for rule in form.labels]
    out = []
    for rule in compiled:
        texts = [text for document in nodes for kind, text in document if kind == rule.rule.on]
        matched = sum(1 for text in texts if match_rule(rule, text) is not None)
        unlabelled = None
        if form.unlabelled == UNLABELLED_DEFAULT:
            unlabelled = sum(1 for text in texts if not any(match_rule(other, text) is not None for other in compiled
                                                             if other.rule.on == rule.rule.on))
        out.append(RuleCoverage(rule.rule, matched, len(texts) - matched, unlabelled))
    return tuple(out)


# -- editing one value of a TOML file, every other byte kept ------------------------------------------
#
# The editor reads the file statement by statement, each value to its end across lines, so no line inside
# a multi-line array or string is taken for a table header or a key. It is given text tomllib has read, and every
# edit is read back: a scan that went wrong shows as a read-back that differs, `E-ENGINE-INTERNAL`.

def toml_string(value: str) -> str:
    """`value` as a TOML basic string: JSON's escapes, each one TOML's, and DEL, which JSON leaves bare, escaped."""
    return json.dumps(value, ensure_ascii=False).replace("\x7f", "\\u007f")


def _format_keys(keys: tuple[str, ...]) -> str:
    return ".".join(key if _BARE_KEY.fullmatch(key) else toml_string(key) for key in keys)


def _parse_keys(text: str, index: int = 0) -> tuple[tuple[str, ...], int] | None:
    """Parse a dotted TOML key at `index` of `text`; returns the keys and where they end."""
    keys: list[str] = []
    while True:
        index = _skip_blank(text, index, False)
        if index < len(text) and text[index] == '"':
            end = _string_end(text, index)
            keys.append(json.loads(text[index:end]))
            index = end
        elif index < len(text) and text[index] == "'":
            end = _string_end(text, index)
            keys.append(text[index + 1:end - 1])
            index = end
        else:
            match = _BARE_KEY.match(text, index)
            if match is None:
                return None
            keys.append(match.group())
            index = match.end()
        index = _skip_blank(text, index, False)
        if index < len(text) and text[index] == ".":
            index += 1
            continue
        return tuple(keys), index


def _skip_blank(text: str, index: int, lines: bool) -> int:
    """`index` moved past spaces and tabs and, with `lines`, past line breaks and comments too."""
    while index < len(text):
        char = text[index]
        if char in " \t" or (lines and char in "\r\n"):
            index += 1
        elif lines and char == "#":
            index = _line_end(text, index)
        else:
            break
    return index


def _line_end(text: str, index: int) -> int:
    """The index of the line feed ending the line that holds `index`, or the text's end."""
    found = text.find("\n", index)
    return len(text) if found < 0 else found


def _string_end(text: str, index: int) -> int:
    """The end of the TOML string opening at `index`: basic, literal, or either multi-line."""
    quote = text[index]
    if text.startswith(quote * 3, index):
        at = index + 3
        while True:
            found = text.find(quote * 3, at)
            if found < 0:
                return len(text)
            if quote == '"' and _escaped(text, found):
                at = found + 1
                continue
            end = found + 3
            while end < len(text) and end < found + 5 and text[end] == quote:
                end += 1
            return end
    at = index + 1
    while at < len(text) and text[at] not in (quote, "\n"):
        at += 2 if quote == '"' and text[at] == "\\" else 1
    return min(at + 1, len(text))


def _escaped(text: str, index: int) -> bool:
    """Whether the character at `index` follows an odd run of backslashes."""
    run = 0
    while index - run - 1 >= 0 and text[index - run - 1] == "\\":
        run += 1
    return run % 2 == 1


def _array_items(text: str, open_bracket: int) -> tuple[list[tuple[int, int]], int]:
    """The (start, end) of each element of the array opening at `open_bracket`, and the index of its closing
    bracket; comments and line breaks between elements are skipped."""
    items = []
    index = _skip_blank(text, open_bracket + 1, True)
    while index < len(text) and text[index] != "]":
        end = _value_end(text, index)
        if end <= index:
            return items, len(text)
        items.append((index, end))
        index = _skip_blank(text, end, True)
        if text.startswith(",", index):
            index = _skip_blank(text, index + 1, True)
    return items, index


def _inline_items(text: str, open_brace: int) -> tuple[list[tuple[int, int, tuple[str, ...], int]], int]:
    """The items of the inline table opening at `open_brace`: (start, end, keys, value start) per item, and the
    index of the closing brace."""
    items = []
    index = open_brace + 1
    while True:
        index = _skip_blank(text, index, False)
        if index >= len(text) or text[index] == "}":
            return items, index
        parsed = _parse_keys(text, index)
        if parsed is None:
            return items, len(text)
        keys, key_end = parsed
        value_start = _skip_blank(text, _skip_blank(text, key_end, False) + 1, False)
        end = _value_end(text, value_start)
        items.append((index, end, keys, value_start))
        index = _skip_blank(text, end, False)
        if text.startswith(",", index):
            index += 1


def _value_end(text: str, index: int) -> int:
    """The end of the TOML value starting at `index`, read across lines: a string, an array or an inline table
    whole, any other value up to the first character that ends it."""
    char = text[index:index + 1]
    if char in ('"', "'"):
        return _string_end(text, index)
    if char == "[":
        return min(_array_items(text, index)[1] + 1, len(text))
    if char == "{":
        return min(_inline_items(text, index)[1] + 1, len(text))
    end = index
    while end < len(text) and text[end] not in ",]}#\r\n":
        end += 1
    while end > index and text[end - 1] in " \t":
        end -= 1
    return end


@dataclass(frozen=True)
class _Statement:
    """One statement of a TOML text: a table header (`keys` its name) or a key/value pair (`table` the table it is
    in, `keys` its own dotted key, `value_start` to `value_end` its value). `start` to `end` are its lines, the
    last one's line feed included."""

    table: tuple[str, ...]
    keys: tuple[str, ...]
    header: bool
    start: int
    end: int
    value_start: int = 0
    value_end: int = 0

    @property
    def path(self) -> tuple[str, ...]:
        return self.keys if self.header else self.table + self.keys


def _statements(text: str) -> list[_Statement]:
    """Every header and key/value pair of `text`, in order, each value read to its end across lines."""
    out = []
    table: tuple[str, ...] = ()
    index = 0
    while index < len(text):
        start = index
        at = _skip_blank(text, index, False)
        if at >= len(text) or text[at] in "#\r\n":
            index = _line_end(text, at) + 1
            continue
        header = text[at] == "["
        parsed = _parse_keys(text, at + (2 if text.startswith("[[", at) else 1) if header else at)
        if parsed is None:
            index = _line_end(text, at) + 1
            continue
        keys, key_end = parsed
        if header:
            table = keys
            index = _line_end(text, key_end) + 1
            out.append(_Statement((), keys, True, start, min(index, len(text))))
            continue
        value_start = _skip_blank(text, _skip_blank(text, key_end, False) + 1, False)
        value_end = _value_end(text, value_start)
        index = _line_end(text, value_end) + 1
        out.append(_Statement(table, keys, False, start, min(index, len(text)), value_start, value_end))
    return out


def _toml_value(value: str | list[str]) -> str:
    if isinstance(value, list):
        return "[" + ", ".join(toml_string(item) for item in value) + "]"
    return toml_string(value)


def _edit_inline(text: str, value_at: int, name: str, value: str | list[str] | None) -> tuple[int, int, str]:
    """The edit (start, end, replacement) setting `name` to `value` (None: removing it) in the inline table opening
    at `value_at`; a name the table does not set is added as its last item."""
    items, close = _inline_items(text, value_at)
    for position, (start, end, keys, value_start) in enumerate(items):
        if keys != (name,):
            continue
        if value is not None:
            return value_start, end, _toml_value(value)
        if position > 0:
            return items[position - 1][1], end, ""
        return start, items[position + 1][0] if len(items) > 1 else end, ""
    if value is None:
        return close, close, ""
    entry = f"{name} = {_toml_value(value)}"
    if items:
        return items[-1][1], items[-1][1], ", " + entry
    return close, close, entry + " "


REGISTRY_LAYOUTS = "a [registries.<key>] table or dotted keys"
"""The registry layouts every declaration editor writes into (AC-248)."""


def _layout(label: str, location: str, expected: str) -> TesseraError:
    return fail("E-CONFIG-LAYOUT", f"{label}#{location}", "the declaration is in a layout the editor does not write",
                expected, f"{location} declared otherwise", "edit it by hand, or write it in one of those layouts, "
                "then plan again")


def _refuse_inline_registry(text: str, statements: list[_Statement], key: str) -> None:
    """Refuse `E-CONFIG-LAYOUT` at `registries.<key>` a registry declared as an inline table, alone or inside an inline
    `registries`, whichever of its keys an editor changes (AC-248): no editor writes into it."""
    own = ("registries", key)
    for statement in statements:
        if not statement.header and statement.path in (("registries",), own) \
                and text.startswith("{", statement.value_start):
            raise _layout(REGISTRIES_FILE, f"registries.{key}", REGISTRY_LAYOUTS)


def _read_back(label: str, location: str, result: str, expected: dict[str, Any], planned: str, next_action: str) -> str:
    """`result`, once it reads as `expected`; a result that differs or no longer parses is a defect."""
    try:
        matches = tomllib.loads(result) == expected
    except tomllib.TOMLDecodeError:
        matches = False
    if not matches:
        raise fail("E-ENGINE-INTERNAL", f"{label}#{location}", "the declaration edit did not produce the planned value",
                   planned, "a different document after the edit", next_action)
    return result


def set_storage_key(text: str, key: str, name: str, value: str | list[str] | None) -> str:
    """`text` (a registries.toml) with `registries.<key>.storage.<name>` set to `value`, or removed when None.

    Edits the registry's storage table in its layout, every other byte kept: an inline table (the value rewritten in
    place, an absent name added as its last item), a `[registries.<key>.storage]` table or dotted keys (the key's line
    rewritten in place, an absent name added as a line after the table's last key line, after the end of its value). A
    value is written as a TOML basic string, or a list of them on one line. A storage table in no such layout is
    refused `E-CONFIG-LAYOUT` at `registries.<key>.storage` before anything is written, a registry declared as an
    inline table at `registries.<key>` (`_refuse_inline_registry`, AC-248); the result is read back, and a
    mismatch is an engine defect."""
    target = ("registries", key, STORAGE_TABLE)
    statements = _statements(text)
    _refuse_inline_registry(text, statements, key)
    edit: tuple[int, int, str] | None = None
    insert: tuple[int, tuple[str, ...]] | None = None
    for statement in statements:
        if statement.header:
            if statement.path == target:
                insert = statement.end, ()
            continue
        if statement.path == target and text.startswith("{", statement.value_start):
            edit = _edit_inline(text, statement.value_start, name, value)
            break
        if statement.path[:3] == target and len(statement.path) >= 4:
            if statement.path[3:] == (name,):
                edit = ((statement.value_start, statement.value_end, _toml_value(value)) if value is not None
                        else (statement.start, statement.end, ""))
                break
            insert = statement.end, statement.keys[:-1]
    if edit is None and insert is None:
        raise _layout(REGISTRIES_FILE, f"registries.{key}.storage",
                      "an inline table, a [registries.<key>.storage] table or dotted keys")
    if edit is None and value is not None:
        at, prefix = insert
        line = f"{_format_keys(prefix + (name,))} = {_toml_value(value)}\n"
        edit = at, at, ("" if at == 0 or text[at - 1] == "\n" else "\n") + line
    result = text if edit is None else text[:edit[0]] + edit[2] + text[edit[1]:]
    expected = tomllib.loads(text)
    if value is None:
        expected["registries"][key][STORAGE_TABLE].pop(name, None)
    else:
        expected["registries"][key][STORAGE_TABLE][name] = value
    return _read_back(REGISTRIES_FILE, f"registries.{key}.storage.{name}", result, expected,
                      f"{name} = {'None' if value is None else _toml_value(value)}",
                      "edit the key by hand; report this defect")


def rewrite_patterns(text: str, name: str, old: str, new: str) -> str:
    """`text` (a registries.toml) with each `citations.<name>` pattern (`exclude`, `history` or `debt`) whose prefix is `old`
    re-rooted at `new`: that pattern's string, and only it, replaced by its new value as a basic string,
    whatever its spelling; every other byte kept, the other patterns, commas, line breaks and comments included. The
    list is found in the `[citations]` table, a dotted `citations.<name>` line or the inline `citations = { ... }`."""
    expected = tomllib.loads(text)
    patterns = expected.get("citations", {}).get(name, [])
    if all(rewrite_prefix(pattern, old, new) == pattern for pattern in patterns):
        return text
    expected["citations"][name] = [rewrite_prefix(pattern, old, new) for pattern in patterns]
    edits = []
    for open_bracket in _citation_lists(text, name):
        for start, end in _array_items(text, open_bracket)[0]:
            if text[start] not in "\"'":
                continue
            was = tomllib.loads(f"v = {text[start:end]}")["v"]
            now = rewrite_prefix(was, old, new)
            if now != was:
                edits.append((start, end, toml_string(now)))
    result = text
    for start, end, replacement in reversed(edits):
        result = result[:start] + replacement + result[end:]
    return _read_back(REGISTRIES_FILE, f"citations.{name}", result, expected, "each pattern under the new path",
                      f"edit citations.{name} by hand; report this defect")


def drop_citation_entries(text: str, name: str, dropped: set[str]) -> str:
    """`text` (a registries.toml) with each string of `citations.<name>` whose value is in `dropped` removed (ADR-8.2):
    in a list on one line, the list written again with the entries kept, each as written, `, `-joined; in a list on
    several lines, each entry's line, which holds it alone; every other byte kept, comments included. Read back as
    the list less those values."""
    expected = tomllib.loads(text)
    listed = expected.get("citations", {}).get(name, [])
    if not any(value in dropped for value in listed):
        return text
    expected["citations"][name] = [value for value in listed if value not in dropped]
    cuts = []
    for open_bracket in _citation_lists(text, name):
        items, close = _array_items(text, open_bracket)

        def value(start: int, end: int) -> str | None:
            return tomllib.loads(f"v = {text[start:end]}")["v"] if text[start] in "\"'" else None

        if "\n" not in text[open_bracket:close]:
            kept = [text[start:end] for start, end in items if value(start, end) not in dropped]
            cuts.append((open_bracket + 1, close, ", ".join(kept)))
            continue
        for start, end in items:
            if value(start, end) not in dropped:
                continue
            stop = end + 1 if text.startswith(",", end) else end
            line_start, line_end = text.rfind("\n", 0, start) + 1, text.find("\n", stop)
            if text[line_start:start].strip() or text[stop:line_end].strip():
                raise fail("E-ENGINE-INTERNAL", f"{REGISTRIES_FILE}#citations.{name}", "an entry to drop shares its "
                           "line with another", "each entry of a multi-line list on a line of its own",
                           text[line_start:line_end], f"edit citations.{name} by hand; report this defect")
            cuts.append((line_start, line_end + 1, ""))
    result = text
    for start, stop, kept in sorted(cuts, reverse=True):
        result = result[:start] + kept + result[stop:]
    return _read_back(REGISTRIES_FILE, f"citations.{name}", result, expected, "the list less the dropped entries",
                      f"edit citations.{name} by hand; report this defect")


def citation_strings(text: str, name: str) -> list[tuple[str, int, int]]:
    """Each string of the `citations.<name>` list of `text` (a registries.toml), as read, with the 1-based line and
    column, in characters, where it is written: the location a finding about one entry names (ADR-8.2)."""
    out = []
    for open_bracket in _citation_lists(text, name):
        for start, end in _array_items(text, open_bracket)[0]:
            if text[start] in "\"'":
                line = text.count("\n", 0, start) + 1
                out.append((tomllib.loads(f"v = {text[start:end]}")["v"], line, start - text.rfind("\n", 0, start)))
    return out


def _citation_lists(text: str, name: str) -> list[int]:
    """Where `citations.<name>`'s array opens: in the `[citations]` table, on a dotted line, or in the inline
    `citations = { ... }`."""
    found = []
    for statement in _statements(text):
        if statement.header:
            continue
        if statement.path == ("citations", name) and text.startswith("[", statement.value_start):
            found.append(statement.value_start)
        elif statement.path == ("citations",) and text.startswith("{", statement.value_start):
            found += [value_start for _, _, keys, value_start in _inline_items(text, statement.value_start)[0]
                      if keys == (name,) and text.startswith("[", value_start)]
    return found


def set_registry_key(text: str, key: str, name: str, value: bool | str) -> str:
    """`text` (a registries.toml) with `registries.<key>.<name> = <value>`, a boolean (`check_links`) or a string
    (`cite_policy`), a key the registry does not set, written in
    the registry's layout (AC-248): a line after the last key of its own `[registries.<key>]` table, or, for a registry
    declared by dotted keys, a dotted key after its last one, in that one's table. A registry declared as an inline
    table (`_refuse_inline_registry`), or in no such layout, is refused `E-CONFIG-LAYOUT` before anything is written;
    the result is read back."""
    own = ("registries", key)
    statements = _statements(text)
    _refuse_inline_registry(text, statements, key)
    insert: tuple[int, tuple[str, ...]] | None = None
    tabled = False
    for statement in statements:
        if statement.header:
            if tabled and statement.path[:2] != own:
                break
            if statement.path == own:
                insert, tabled = (statement.end, ()), True
        elif tabled and statement.table == own:
            insert = statement.end, ()
        elif not tabled and statement.path[:2] == own and len(statement.table) < len(own):
            insert = statement.end, statement.keys[:len(own) - len(statement.table)]
    if insert is None:
        raise _layout(REGISTRIES_FILE, f"registries.{key}", REGISTRY_LAYOUTS)
    at, prefix = insert
    written = toml_string(value) if isinstance(value, str) else "true" if value else "false"
    line = f"{_format_keys(prefix + (name,))} = {written}\n"
    result = text[:at] + ("" if at == 0 or text[at - 1] == "\n" else "\n") + line + text[at:]
    expected = tomllib.loads(text)
    expected["registries"][key][name] = value
    return _read_back(REGISTRIES_FILE, f"registries.{key}.{name}", result, expected, f"{name} = {written}",
                      f"write {name} by hand; report this defect")


def append_links_alone(text: str) -> str:
    """`text` (a draft's head, its line ends LF) with the table that checks links with no Registry (ADR-draft-77aa66-1.2.6)."""
    return text + "\n[links]\nalone = true\n"


def drop_links_alone(text: str) -> str:
    """`text` (a registries.toml, its line ends LF) without `links.alone`, which a first declaration ends
    (ADR-draft-77aa66-1.2.6): its line, then the header of a `[links]` table it leaves empty, with the empty line before it;
    itself when it holds no such key. A `links` in an inline table loses that item. The result is read back."""
    expected = tomllib.loads(text)
    if "alone" not in expected.get("links", {}):
        return text
    del expected["links"]["alone"]
    statements = _statements(text)
    cuts: list[tuple[int, int, str]] = []
    for statement in statements:
        if statement.path == ("links", "alone") and not statement.header:
            cuts.append((statement.start, statement.end, ""))
        elif statement.path == ("links",) and not statement.header:
            cuts.append(_edit_inline(text, statement.value_start, "alone", None))
        elif statement.path == ("links",) and not expected["links"]:
            cuts.append((statement.start - 1 if text[:statement.start].endswith("\n\n") else statement.start,
                         statement.end, ""))
            del expected["links"]
    if expected.get("links") == {} and not any(item.path == ("links",) for item in statements):
        del expected["links"]
    result = text
    for start, end, kept in sorted(cuts, reverse=True):
        result = result[:start] + kept + result[end:]
    return _read_back(REGISTRIES_FILE, "links.alone", result, expected, "the configuration without links.alone",
                      "remove links.alone by hand; report this defect")


def append_registry(text: str, key: str, prefix: str, title: str, path: str, candidates: str | None = None) -> str:
    """`text` (a registries.toml, its line ends LF) with the directory registry `key` declared at `path` after its last
    line, one empty line before it (ADR-26.2.19): its `[registries.<key>]` table and `counter_start = 1`, then its
    storage table, its `candidates` when given (ADR-5.2). The one writer of a new Registry's table, for `init`'s draft and `tessr setup declare` alike; its
    `check_links` is written by the one rule that writes it (ADR-26.2.21), after. A `registries` declared as an inline
    table, which no table may extend, is refused `E-CONFIG-LAYOUT` before anything is written; the result is read
    back."""
    _refuse_inline_registry(text, _statements(text), key)
    table = _format_keys(("registries", key))
    block = (f"\n[{table}]\nprefix = {toml_string(prefix)}\ntitle = {toml_string(title)}\ncounter_start = 1\n\n"
             f'[{table}.{STORAGE_TABLE}]\nkind = "directory"\n{PATH_KEY} = {toml_string(path)}\n'
             + (f"{CANDIDATES_KEY} = {toml_string(candidates)}\n" if candidates is not None else ""))
    result = text + ("" if text == "" or text.endswith("\n") else "\n") + block
    expected = tomllib.loads(text)
    expected.setdefault("registries", {})[key] = {"prefix": prefix, "title": title, "counter_start": 1,
                                                  STORAGE_TABLE: {"kind": "directory", PATH_KEY: path,
                                                                  **({CANDIDATES_KEY: candidates}
                                                                     if candidates is not None else {})}}
    return _read_back(REGISTRIES_FILE, f"registries.{key}", result, expected, f"registries.{key} at {path}",
                      "declare the registry by hand; report this defect")


def append_global(text: str, key: str, prefix: str, title: str, path: str, column: str, aliases: str | None) -> str:
    """`text` (a registries.toml, its line ends LF) with the global registry declared over the one declaring file
    `path` after its last line, one empty line before it (ADR-32.2.12): its `[global]` table, then its `[global.rows]`
    table, whose rows are a table's, named by the cell `column`, their aliases in the cell `aliases` when the table
    holds one. The result is read back."""
    block = (f"\n[global]\nkey = {toml_string(key)}\nprefix = {toml_string(prefix)}\ntitle = {toml_string(title)}\n"
             f"files = [{toml_string(path)}]\n\n[global.rows]\non = \"table\"\ncolumn = {toml_string(column)}\n"
             + (f"aliases = {toml_string(aliases)}\n" if aliases is not None else ""))
    result = text + ("" if text == "" or text.endswith("\n") else "\n") + block
    expected = tomllib.loads(text)
    expected["global"] = {"key": key, "prefix": prefix, "title": title, "files": [path],
                          "rows": {"on": "table", "column": column, **({"aliases": aliases} if aliases is not None else {})}}
    return _read_back(REGISTRIES_FILE, "global", result, expected, f"global at {path}",
                      "declare the global registry by hand; report this defect")


def set_registry_string(text: str, key: str, name: str, value: str) -> str:
    """`text` (a registries.toml) with the string `registries.<key>.<name>` (`prefix`, `title`), a key the registry
    sets, rewritten in place as a basic string, every other byte kept: `init`'s answer for a preset's registry it moves
    (ADR-26.2.23). A registry declared as an inline table, or one that sets no such key, is refused `E-CONFIG-LAYOUT`
    before anything is written; the result is read back."""
    statements = _statements(text)
    _refuse_inline_registry(text, statements, key)
    held = next((statement for statement in statements
                 if not statement.header and statement.path == ("registries", key, name)), None)
    if held is None:
        raise _layout(REGISTRIES_FILE, f"registries.{key}.{name}", REGISTRY_LAYOUTS)
    result = text[:held.value_start] + toml_string(value) + text[held.value_end:]
    expected = tomllib.loads(text)
    expected["registries"][key][name] = value
    return _read_back(REGISTRIES_FILE, f"registries.{key}.{name}", result, expected, f"{name} = {toml_string(value)}",
                      f"write {name} by hand; report this defect")


def append_citation_excludes(text: str, patterns: list[str]) -> str:
    """`text` (a registries.toml, its line ends LF, declaring no `citations`) with `patterns`, in their order, as
    `citations.exclude` in a `[citations]` table after its last line, one empty line before it: the folders `init`'s
    answers exclude (ADR-26.2.23). No pattern writes nothing; the result is read back."""
    if not patterns:
        return text
    result = (text + ("" if text == "" or text.endswith("\n") else "\n")
              + f"\n[citations]\nexclude = {_toml_value(patterns)}\n")
    expected = tomllib.loads(text)
    expected["citations"] = {"exclude": list(patterns)}
    return _read_back(REGISTRIES_FILE, "citations.exclude", result, expected, "the excluded folders' patterns",
                      "write citations.exclude by hand; report this defect")


CITATION_LISTS = ("exclude", "history", "debt")
"""The outcome lists under `[citations]` (ADR-7.2), in the order a table Tessera writes holds them."""


def debt_value(paths: list[str], comments: dict[str, str] | None = None) -> str:
    """`citations.debt` as Tessera writes it (ADR-26.2.25.1): one path per line, in byte order, inside the brackets,
    each followed by a comma; `comments`, by path, a comment line written above that path (`init --plan`)."""
    ordered = sorted(paths, key=lambda path: path.encode("utf-8", "surrogateescape"))
    lines = []
    for path in ordered:
        if comments and path in comments:
            lines.append(f"  {comments[path]}")
        lines.append(f"  {toml_string(path)},")
    return "[\n" + "".join(line + "\n" for line in lines) + "]"


def add_citation_entries(text: str, added: dict[str, list[str]], comments: dict[str, str] | None = None) -> str:
    """`text` (a registries.toml, its line ends LF) with the entries of `added`, by list name (`CITATION_LISTS`),
    added to `citations.<name>` (ADR-26.2.25.1, .3 and .4): a pattern appended after the list's own, in the order
    given, one already listed not written twice; a debt path merged into the list, which is then written one path per
    line in byte order (`debt_value`, `comments` above the paths they name). A list written in the `[citations]` table
    or on a dotted `citations.<name>` line has its value rewritten in place, every other byte kept; a list the text
    lacks is a line after the last key of its `[citations]` table, or a new `[citations]` table at the end, one empty
    line before it. An inline `citations = { ... }` is refused `E-CONFIG-LAYOUT` before anything is written; the
    result is read back."""
    names = [name for name in CITATION_LISTS if added.get(name)]
    if not names:
        return text
    expected = tomllib.loads(text)
    lists = expected.setdefault("citations", {})
    values: dict[str, list[str]] = {}
    for name in names:
        held = list(lists.get(name, []))
        if name == "debt":
            values[name] = sorted({*held, *added[name]}, key=lambda path: path.encode("utf-8", "surrogateescape"))
        else:
            values[name] = held + [pattern for at, pattern in enumerate(added[name])
                                   if pattern not in held and pattern not in added[name][:at]]
        lists[name] = values[name]
    rendered = {name: debt_value(values[name], comments) if name == "debt" else _toml_value(values[name])
                for name in names}
    statements = _statements(text)
    for statement in statements:
        if not statement.header and statement.path == ("citations",):
            raise _layout(REGISTRIES_FILE, "citations", "a [citations] table or dotted citations.<name> keys")
    edits: list[tuple[int, int, str]] = []
    table_end: int | None = None
    for statement in statements:
        if statement.header:
            if statement.path == ("citations",):
                table_end = statement.end
            continue
        if statement.table == ("citations",):
            table_end = statement.end
        if statement.path[:1] == ("citations",) and len(statement.path) == 2 and statement.path[1] in rendered:
            edits.append((statement.value_start, statement.value_end, rendered.pop(statement.path[1])))
    if rendered:
        lines = "".join(f"{name} = {value}\n" for name, value in rendered.items())
        if table_end is not None:
            edits.append((table_end, table_end, lines))
        else:
            edits.append((len(text), len(text),
                          ("" if text == "" or text.endswith("\n") else "\n") + f"\n[citations]\n{lines}"))
    result = text
    for start, end, replacement in sorted(edits, reverse=True):
        result = result[:start] + replacement + result[end:]
    return _read_back(REGISTRIES_FILE, "citations", result, expected, "the entries the answers add",
                      "write the citations lists by hand; report this defect")


def _document_block(key: str, form: DocumentForm) -> str:
    lines = [f"[registries.{_format_keys((key,))}.document]", 'kind = "markdown"']
    if form.unlabelled != UNLABELLED_NONE:
        lines.append(f"unlabelled = {toml_string(form.unlabelled)}")
    for rule in form.labels:
        lines += ["", f"[[registries.{_format_keys((key,))}.document.labels]]", f"on = {toml_string(rule.on)}",
                  f"shape = {toml_string(rule.shape)}", f"syntax = {toml_string(rule.syntax)}"]
        if rule.at != "start":
            lines.append(f"at = {toml_string(rule.at)}")
        if rule.scope != "entry":
            lines.append(f"scope = {toml_string(rule.scope)}")
        if rule.required:
            lines.append("required = true")
    return "\n".join(lines) + "\n"


def _set_registry_table(text: str, key: str, name: str, block: str | None, value: dict[str, Any] | None,
                        planned: str) -> str:
    """`text` (a registries.toml) with registry `key`'s `name` sub-table (`document` or `shape`) replaced by `block`
    (None: removed), through the statement reader (UGD-2).

    Every `[registries.<key>.<name>]` table and `[[registries.<key>.<name>.*]]` table is removed, each from its header
    to its last statement and the blank lines after it; `block` is written after the last statement of the registry's
    own tables (its `[registries.<key>]` table and the sub-tables that follow it before any other table), or at the
    end of the file for a registry declared by dotted keys. A registry declared as an inline table, or a `name` it
    declares by dotted keys or inline, is refused `E-CONFIG-LAYOUT` before anything is written; the result is read
    back as `value`, and a mismatch is an engine defect."""
    own = ("registries", key)
    target = own + (name,)
    statements = _statements(text)
    _refuse_inline_registry(text, statements, key)
    for statement in statements:
        if statement.header:
            continue
        if statement.path[:3] == target and statement.table[:3] != target:
            raise _layout(REGISTRIES_FILE, f"registries.{key}.{name}", f"[registries.<key>.{name}] tables")
    spans = []
    for index, statement in enumerate(statements):
        if statement.header and statement.path[:3] == target:
            end = statement.end
            for inner in statements[index + 1:]:
                if inner.header:
                    break
                end = inner.end
            while end < len(text) and text.startswith("\n", _skip_blank(text, end, False)):
                end = _line_end(text, end) + 1
            spans.append((statement.start, end))
    kept = text
    for start, end in reversed(spans):
        kept = kept[:start] + kept[end:]
    result = kept
    if block is not None:
        at = len(kept)
        inside = False
        for statement in _statements(kept):
            if statement.header:
                if inside and statement.path[:2] != own:
                    break
                inside = inside or statement.path == own
            if inside:
                at = statement.end
        lead = "" if at == 0 or kept[at - 1] == "\n" else "\n"
        result = kept[:at] + lead + "\n" + block + kept[at:]
    expected = tomllib.loads(text)
    expected["registries"][key].pop(name, None)
    if value is not None:
        expected["registries"][key][name] = value
    return _read_back(REGISTRIES_FILE, f"registries.{key}.{name}", result, expected, planned,
                      f"write the {name} table by hand; report this defect")


def set_document_form(text: str, key: str, form: DocumentForm | None) -> str:
    """`text` (a registries.toml) with registry `key`'s document form replaced by `form` (None: removed): its
    `document` tables removed and the new ones written after the registry's own tables (`_set_registry_table`)."""
    value = None if form is None else {"kind": "markdown", "labels": [_rule_toml(rule) for rule in form.labels],
                                       **({"unlabelled": form.unlabelled} if form.unlabelled != UNLABELLED_NONE else {})}
    return _set_registry_table(text, key, "document", None if form is None else _document_block(key, form), value,
                               "the proposed document table")


def _rule_toml(rule: LabelRule) -> dict[str, Any]:
    out: dict[str, Any] = {"on": rule.on, "shape": rule.shape, "syntax": rule.syntax}
    if rule.at != "start":
        out["at"] = rule.at
    if rule.scope != "entry":
        out["scope"] = rule.scope
    if rule.required:
        out["required"] = True
    return out


# -- the entry shape ----------------------------------------------------------------------------------

@dataclass(frozen=True)
class ShapeEntry:
    """One entry `detect` reads for a shape: its id (a path for a file no template numbers), its outline, the
    citations of its bytes as (line, start, end, address), and the lines before it in its file (a heading row's)."""

    entry_id: str
    outline: Outline
    citations: tuple[tuple[int, int, int, str], ...]
    shift: int = 0


@dataclass(frozen=True)
class ShapeProposal:
    """What `detect` proposes or reports for a registry's shape: the proposal (None when the registry declares one,
    or when no field and no section is observed), the entry count, the longest entry and each proposed section's
    longest run in lines, the sections with no agreed place and the entries disagreeing, each entry the proposal
    would refuse with its first finding, and, for a declared shape, each rule with the entries it refuses."""

    shape: Shape | None
    entries: int
    longest: int
    sections: tuple[tuple[str, int], ...] = ()
    unordered: tuple[tuple[str, tuple[str, ...]], ...] = ()
    refused: tuple[tuple[str, Finding], ...] = ()
    rules: tuple[tuple[str, tuple[str, ...]], ...] | None = None
    withheld: str | None = None
    """Why no shape is proposed although the entries hold sections or fields: the part `setup validate --worktree`
    would refuse (ADR-26.2.21)."""
    most: tuple[int, int, int] = (0, 0, 0)
    """The observed maxima the byte and section caps would bound, never proposed (ADR-21.2): the most bytes of an
    entry, the largest own text of a heading in bytes, and the most direct child sections."""

    def to_json(self) -> dict[str, Any]:
        return {"proposed": shape_toml(self.shape) if self.shape is not None else None, "not_proposed": self.withheld,
                "entries": self.entries,
                "longest": self.longest, "most": dict(zip(("bytes", "own_text_bytes", "sections"), self.most)), "sections": [{"section": name, "longest": lines} for name, lines in self.sections],
                "unordered": [{"section": name, "entries": list(ids)} for name, ids in self.unordered],
                "refused": [{"entry": entry, "code": finding.code, "line": finding.line, "column": finding.column,
                             "message": finding.message} for entry, finding in self.refused],
                "rules": None if self.rules is None else [{"rule": rule, "refused": list(ids)}
                                                          for rule, ids in self.rules]}


def _lines(outline: Outline) -> int:
    return outline.last_line - (outline.root_line or 1) + 1 if outline.last_line else 0


def _observed(counts: dict[Any, int], entries: int) -> list[Any]:
    """What a proposal declares: present in every entry, or in at least two."""
    return [item for item, count in counts.items() if count == entries or count >= 2]


def _kind(values: list[tuple[str, bool, list[str]]]) -> str:
    """The narrowest kind every observed value fits: `date`, then `addresses`, then `text`."""
    if all(not block and is_date(value) for value, block, _ in values):
        return DATE
    if all(not block and cited and value == ADDRESS_SEPARATOR.join(cited) for value, block, cited in values):
        return ADDRESSES
    return TEXT


def _merged(orders: list[list[Any]], items: list[Any]) -> list[Any]:
    """`items` in an order every one of `orders` agrees with, the earliest first appearance first among the ones free
    to go; items the orders disagree on keep their first-appearance order."""
    after: dict[Any, set[Any]] = {item: set() for item in items}
    for order in orders:
        held = [item for item in order if item in after]
        for position, first in enumerate(held):
            after[first].update(held[position + 1:])
    out: list[Any] = []
    remaining = list(items)
    while remaining:
        ready = next((item for item in remaining
                      if not any(item in after[other] and other not in after[item] for other in remaining
                                 if other != item)), remaining[0])
        out.append(ready)
        remaining.remove(ready)
    return out


def _fields(entries: list[ShapeEntry], registry_of, names_key: str | None) -> tuple[FieldRule, ...]:
    """The fields a proposal declares. A field's `cites` is the one registry every Citation in its values
    belongs to, never the global registry (`names_key`): `cites` judges addresses, a name is cited by writing it, and
    `setup validate` refuses that key there (S10), so a proposal holding it would be refused as written."""
    seen: dict[str, int] = {}
    orders = [field_names(entry.outline) for entry in entries]
    for order in orders:
        for name in order:
            seen[name] = seen.get(name, 0) + 1
    names = _merged(orders, _observed(seen, len(entries)))
    values: dict[str, list[tuple[str, bool, list[str]]]] = {name: [] for name in names}
    for entry in entries:
        for field in fields_of(entry.outline, names):
            cited = [address for line, start, end, address in entry.citations if field.holds(line, start, end)]
            values[field.name].append((field.value, field.block, cited))
    out = []
    for name in names:
        kind = _kind(values[name])
        owners = {cited_registry(address, registry_of) for _, _, cited in values[name] for address in cited}
        cites = tuple(owners) if kind != DATE and len(owners) == 1 and owners.isdisjoint({None, names_key}) else ()
        out.append(FieldRule(name, kind, (), cites, seen[name] == len(entries)))
    return tuple(out)


def _section_keys(outline: Outline) -> list[tuple[str | None, str]]:
    """The direct child headings of an entry as a proposal names them, (label, title), first occurrences in order."""
    out: list[tuple[str | None, str]] = []
    for heading in outline.headings:
        if heading.direct and (heading.label, heading.title) not in out:
            out.append((heading.label, heading.title))
    return out


def _sections(entries: list[ShapeEntry]) -> tuple[tuple[SectionRule, ...], tuple[tuple[str, tuple[str, ...]], ...]]:
    """The sections every entry holding them orders alike, in that order, and the ones with no agreed place."""
    orders = [(entry.entry_id, _section_keys(entry.outline)) for entry in entries]
    counts: dict[tuple[str | None, str], int] = {}
    for _, keys in orders:
        for key in keys:
            counts[key] = counts.get(key, 0) + 1
    candidates = _observed(counts, len(entries))
    before: dict[tuple, set[tuple]] = {key: set() for key in candidates}
    disagreeing: dict[tuple, list[str]] = {}
    for entry_id, keys in orders:
        held = [key for key in keys if key in before]
        for position, first in enumerate(held):
            for second in held[position + 1:]:
                before[first].add(second)
    for first in candidates:
        for second in before[first]:
            if first in before[second]:
                for entry_id, keys in orders:
                    if first in keys and second in keys:
                        for key in (first, second):
                            if entry_id not in disagreeing.setdefault(key, []):
                                disagreeing[key].append(entry_id)
    placed = [key for key in candidates if key not in disagreeing]
    ordered: list[tuple] = []
    remaining = list(placed)
    while remaining:
        ready = next((key for key in remaining
                      if not any(key in before[other] for other in remaining if other is not key)), None)
        if ready is None:
            for key in remaining:
                disagreeing[key] = [entry_id for entry_id, keys in orders if key in keys]
            break
        ordered.append(ready)
        remaining.remove(ready)
    rules = tuple(SectionRule(title, label, counts[(label, title)] == len(entries)) for label, title in ordered)
    unordered = tuple((section_name(SectionRule(title, label)), tuple(ids))
                      for (label, title), ids in sorted(disagreeing.items(), key=lambda item: candidates.index(item[0])))
    return rules, unordered


def _shared(entries: list[ShapeEntry], sections: tuple[SectionRule, ...]) -> str | None:
    """Why the proposal of `sections` would declare two sections of one title or one label, a shape `setup validate
    --worktree` refuses (S13, ADR-26.2.21), the first found: two of its rules sharing it, or one entry holding two
    sections with the title of a rule, as `_section_keys` reads each once; None when neither holds."""
    def nfc(text: str) -> str:
        return unicodedata.normalize("NFC", text)

    for name in ("title", "label"):
        seen: set[str] = set()
        for rule in sections:
            value = getattr(rule, name)
            if value is not None and nfc(value) in seen:
                return f'two sections share the {name} "{value}"'
            if value is not None:
                seen.add(nfc(value))
    titles = {nfc(rule.title) for rule in sections if rule.title is not None}
    for entry in entries:
        held: set[str] = set()
        for heading in entry.outline.headings:
            if not heading.direct or nfc(heading.title) not in titles:
                continue
            if nfc(heading.title) in held:
                return f'two sections share the title "{heading.title}"'
            held.add(nfc(heading.title))
    return None


def _facts(registry: Registry, entry: ShapeEntry, owners: dict[str, str], granted: dict[str, str]) -> EntryFacts:
    return EntryFacts(entry.entry_id, registry.key, granted.get(entry.entry_id), entry.citations, owners)


def propose_shape(registry: Registry, entries: list[ShapeEntry], owners: dict[str, str],
                  granted: dict[str, str], names_key: str | None) -> ShapeProposal | None:
    """For a registry declaring no shape, the fields and sections its entries hold (never a cap, an `enum`,
    a `granted` field or `cited_from`), `headings = "closed"` when nothing else stands, `enforce = "new"` when the
    proposal would refuse an entry; for a registry declaring one, each rule with the entries it refuses. A registry
    of table rows, or one with no entry, gets None. `owners` is each declared prefix's registry key, `granted` each
    entry's grant day as its ledger records it, `names_key` the global registry's key, None when none is declared."""
    if not entries:
        return None
    longest = max(_lines(entry.outline) for entry in entries)
    most = _most(entries)
    if registry.shape is not None:
        return replace(_declared_report(registry, entries, owners, granted, longest), most=most)
    fields = _fields(entries, owners.get, names_key)
    sections, unordered = _sections(entries)
    if not fields and not sections:
        return ShapeProposal(None, len(entries), longest, unordered=unordered, most=most)
    shared = _shared(entries, sections)
    if shared is not None:
        return ShapeProposal(None, len(entries), longest, unordered=unordered, withheld=shared, most=most)
    closed = all(matches_section(sections, heading) is not None
                 for entry in entries for heading in entry.outline.headings if heading.direct)
    shape = Shape(headings=HEADINGS_CLOSED if closed else HEADINGS_OPEN, sections=sections, fields=fields)
    refused = []
    for entry in entries:
        found = judge_entry(shape, entry.outline, _facts(registry, entry, owners, granted), entry.shift)
        if found:
            refused.append((entry.entry_id, found[0]))
    if refused:
        shape = replace(shape, enforce=ENFORCE_NEW)
    spans = []
    for rule in sections:
        runs = [heading.last_line - heading.line + 1 for entry in entries for heading in entry.outline.headings
                if heading.direct and matches_section((rule,), heading) is not None]
        spans.append((section_name(rule), max(runs, default=0)))
    return ShapeProposal(shape, len(entries), longest, tuple(spans), unordered, tuple(refused), most=most)


def _most(entries: list[ShapeEntry]) -> tuple[int, int, int]:
    """The most bytes of an entry, the largest own text of a heading in bytes and the most direct child sections, each
    counted as the caps count them (`shapes.measure`, `shapes.own_texts`)."""
    sizes = [measure(entry.outline) for entry in entries]
    return (max(size.bytes for size in sizes), max((text.size for entry in entries for text in own_texts(entry.outline)),
                                                   default=0), max(size.sections for size in sizes))


def _declared_report(registry: Registry, entries: list[ShapeEntry], owners: dict[str, str], granted: dict[str, str],
                     longest: int) -> ShapeProposal:
    shape = registry.shape
    rules = [f"fields.{rule.name}" for rule in shape.fields]
    for rule in shape.sections:
        rules.append(f"sections.{section_name(rule)}")
        if rule.max_lines is not None:
            rules.append(f"sections.{section_name(rule)}.max_lines")
        if rule.max_bytes is not None:
            rules.append(f"sections.{section_name(rule)}.max_bytes")
    if shape.headings == HEADINGS_CLOSED:
        rules.append("headings")
    if shape.max_lines is not None:
        rules.append("max_lines")
    for key in ("max_bytes", "section_max_bytes", "max_sections"):
        if getattr(shape, key) is not None:
            rules.append(key)
    refused: dict[str, list[str]] = {rule: [] for rule in rules}
    for entry in entries:
        for finding in judge_entry(shape, entry.outline, _facts(registry, entry, owners, granted), entry.shift):
            if entry.entry_id not in refused.setdefault(finding.rule, []):
                refused[finding.rule].append(entry.entry_id)
    if shape.max_entries is not None:
        refused["max_entries"] = [entry.entry_id for entry in entries[shape.max_entries:]]
    return ShapeProposal(None, len(entries), longest, rules=tuple((rule, tuple(ids)) for rule, ids in refused.items()))


def shape_toml(shape: Shape) -> dict[str, Any]:
    """A proposed shape as its `[registries.<key>.shape]` table reads it, in the order `set_shape` writes."""
    out: dict[str, Any] = {}
    if shape.enforce == ENFORCE_NEW:
        out["enforce"] = ENFORCE_NEW
    if shape.headings == HEADINGS_CLOSED:
        out["headings"] = HEADINGS_CLOSED
    if shape.sections:
        out["sections"] = [{**({"label": rule.label} if rule.label is not None else {}), "title": rule.title,
                            **({} if rule.required else {"required": False})} for rule in shape.sections]
    if shape.fields:
        out["fields"] = [{"name": rule.name, **({} if rule.required else {"required": False}),
                          **({} if rule.value == TEXT else {"value": rule.value}),
                          **({"cites": list(rule.cites)} if rule.cites else {})} for rule in shape.fields]
    return out


def _shape_block(key: str, shape: Shape) -> str:
    table = shape_toml(shape)
    base = f"registries.{_format_keys((key,))}.shape"
    lines = [f"[{base}]"]
    lines += [f"{name} = {toml_string(table[name])}" for name in ("enforce", "headings") if name in table]
    for kind in ("sections", "fields"):
        for item in table.get(kind, ()):
            lines += ["", f"[[{base}.{kind}]]"]
            for name, value in item.items():
                rendered = ("false" if value is False else _toml_value(value) if isinstance(value, list)
                            else toml_string(value))
                lines.append(f"{name} = {rendered}")
    return "\n".join(lines) + "\n"


def set_shape(text: str, key: str, shape: Shape) -> str:
    """`text` (a registries.toml) with registry `key`'s proposed shape written after the registry's own tables (it
    declares none), through the statement reader, as `set_document_form` is (`_set_registry_table`)."""
    return _set_registry_table(text, key, "shape", _shape_block(key, shape), shape_toml(shape),
                               "the proposed shape table")


def line_ending(text: str) -> str:
    """A configuration file's own line ending: CR LF when every line of `text` ends with it, LF otherwise (a file
    mixing the two, or with none, takes LF for the lines `detect` inserts)."""
    lines = text.splitlines(keepends=True)
    if lines and all(line.endswith("\r\n") or (index == len(lines) - 1 and not line.endswith("\n"))
                     for index, line in enumerate(lines)):
        return "\r\n"
    return "\n"


def as_lf(text: str, ending: str) -> str:
    """`text` as the edits read it: a CR LF file's lines ended with LF; any other file as it is."""
    return text.replace("\r\n", "\n") if ending == "\r\n" else text


def with_ending(text: str, ending: str) -> str:
    """`text`, read through `as_lf` and edited, with every line ended as its file's (`line_ending`), so a CR LF file
    keeps every byte it had and its inserted lines end with CR LF (a CR LF file given LF lines read back mixed,
    on Windows 11, CPython 3.12.10, surveyed 2026-10-28)."""
    return text.replace("\n", "\r\n") if ending == "\r\n" else text


def unified_diff(path: str, before: str, after: str) -> str:
    return "".join(difflib.unified_diff(before.splitlines(keepends=True), after.splitlines(keepends=True),
                                        f"a/{path}", f"b/{path}"))
