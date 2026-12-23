"""`tessr setup declare <path>` (ADR-26.2.19): which folder may be declared, the key, prefix and title a folder takes,
and the command that declares it, as its refusals and the refusals that met an undeclared folder name it."""

from __future__ import annotations

import json
import posixpath
import re
from collections.abc import Collection, Iterable
from dataclasses import dataclass
from importlib import resources

from .. import quantity
from ..foundation.errors import operand
from ..foundation.scope import SCOPE_NAME
from . import wildmatch
from .config import RESERVED_FOLDERS, SCHEMA_FILE
from .detect import stated_number

RECOGNISED_FOLDERS: tuple[tuple[str, tuple[str, str, str]], ...] = (
    ("acceptance", ("acceptance", "AC", "Acceptance criteria")),
    ("adr", ("adr", "ADR", "Architecture decision records")),
    ("decisions", ("decisions", "DEC", "Decisions")),
    ("design", ("design-notes", "DN", "Design notes")),
    ("design-notes", ("design-notes", "DN", "Design notes")),
    ("roadmap", ("roadmap", "RM", "Roadmap items")),
    ("rulings", ("rulings", "RUL", "Rulings")),
    ("wip", ("wip", "WIP", "Work in progress")),
)
"""The folders `init`'s draft recognises (ADR-26.2.14, ADR-26.2.21), by the last component of their path as `named`
reads it, each with the key, prefix and title it declares there; `setup declare` gives such a folder the same three
(ADR-26.2.19)."""
FALLBACK_FOLDER = ("docs/adr", dict(RECOGNISED_FOLDERS)["adr"])
"""The registry the draft declares without `--preset` in a repository holding no folder of documents (ADR-26.2.21):
`adr` at `docs/adr`."""
KEY = re.compile(r"[a-z][a-z0-9-]{0,31}\Z")
"""A registry key, as the configuration's schema takes it."""
KEY_LENGTH = 32
PREFIX_LENGTH = 8
NUMBERED_LEAST = 2
"""The numbered markdown files a folder holds directly, at least, for `init` to report it when it does not recognise
it (ADR-26.2.21)."""
MARKDOWN = ".md"
_OUTSIDE_KEY = re.compile(r"[^a-z0-9]+")
_OUTSIDE_PREFIX = re.compile(r"[^a-z0-9]")
_STATED_PREFIX = re.compile(r"\A([A-Z][A-Z0-9]{0,%d}|[a-z][a-z0-9]{0,%d})-[0-9]" % ((PREFIX_LENGTH - 1,) * 2))
"""The prefix a file name states: a prefix the configuration takes, or one in lowercase, then `-` and a digit
(`CR-1-change.md` and `cr-001-change.md` state `CR`)."""
_TITLE_LEAD = re.compile(r"([A-Z][A-Z0-9]{0,%d})[- ][0-9]+(?:\Z|:| —| –| -|\.| )" % (PREFIX_LENGTH - 1))
"""A number at the start of a root title, in the form a numbering states it (ADR-26.2.21, RUL-162.3): a prefix the
configuration takes, in its case, `-` or one space, digits padded or not, then the end of the title or one of `:`,
` —`, ` –`, ` -`, `.` or a space."""
_UNSTATED = "X"
"""The prefix a name that states none is judged under: a name a `{PREFIX}` candidate would number under it states it."""
PROJECT_NAME = re.compile(r"[a-z][a-z0-9-]{0,63}\Z")
"""A project name, as the configuration's schema takes it."""
PREFIX = re.compile(r"[A-Z][A-Z0-9]{0,%d}\Z" % (PREFIX_LENGTH - 1))
"""A registry prefix, as the configuration's schema takes it."""
NOTHING_NEXT = "to run it again: tessr init; to declare a folder: tessr setup declare <folder> --prefix <PREFIX>"
"""The `next:` of an `init` whose every answer declined (ADR-26.2.23): a folder `init` does not recognise takes its
prefix from `--prefix`, so the command names it."""


def fallback_question(folders: int) -> str:
    """The draft's question on the default registry (ADR-26.2.21, ADR-26.2.23), asked when no folder of documents is
    recognised or numbered: with none, `[Y/n]`, there is nothing a guessed folder could hide; beside `folders` folders
    of documents, none numbered or recognised, `[y/N]`, so no default invents a Registry beside documents (RUL-156)."""
    if not folders:
        return "No folder of documents. Create docs/adr as a registry of decision records? [Y/n]"
    held = f"{folders} folder of documents" if folders == 1 else f"{folders} folders of documents"
    return f"{held}, none numbered or recognised. Create docs/adr as a registry of decision records? [y/N]"
DECLARE, EXCLUDE, JUDGE = "declare", "exclude", "judge"
CHOICES = (DECLARE, EXCLUDE, JUDGE)
"""The words the question on a numbered folder `init` does not recognise takes (ADR-26.2.23, RUL-165.2)."""


NEITHER = "neither"
"""The answer, and the default, of the question `init` and `setup declare` ask of a number two files state
(ADR-26.2.21): no file is the record, and each goes to the proposed `exclude`."""

def named(folder: str) -> str:
    """The last component of `folder` as recognition and key derivation read it: lowercased, each run of characters
    outside `a-z` and `0-9` made one `-`, a `-` at either end removed (`technical_docs/Design_Notes`, `design-notes`)."""
    return _OUTSIDE_KEY.sub("-", posixpath.basename(folder).lower()).strip("-")


def recognised(folder: str) -> tuple[str, str, str] | None:
    """The key, prefix and title `init`'s draft gives `folder`, a path relative to the repository root, by its last
    component (ADR-26.2.21: `technical_docs/adr` is `adr`); None for a folder it does not recognise."""
    return dict(RECOGNISED_FOLDERS).get(named(folder))


@dataclass(frozen=True)
class Folder:
    """A folder of documents (ADR-26.2.21): `path`, relative to the repository root; `markdown`, the markdown files it
    holds directly; `numbered`, those of them a candidate template of `tessr setup detect` numbers (UGD-2); `prefix`,
    the one prefix every numbered name states, None when one states none or two differ; `recognised`, the key, prefix
    and title the draft gives it, None when it does not recognise it; `files`, the names of its markdown files, in byte
    order."""

    path: str
    markdown: int
    numbered: int
    prefix: str | None
    recognised: tuple[str, str, str] | None
    files: tuple[str, ...]

    @property
    def reported(self) -> bool:
        """Whether `init` names it on a `not declared:` line when it declares no registry there: numbered and not
        recognised."""
        return self.recognised is None and self.numbered >= NUMBERED_LEAST


def discover(paths: Iterable[str]) -> list[Folder]:
    """Every folder of documents among `paths`, in the byte order of its path (ADR-26.2.21): a folder other than the
    repository root, no component of which starts with `.`, holding a markdown file directly.

    `paths` are file paths relative to the repository root, `/`-separated, as `git ls-tree -r --name-only` or `git
    ls-files` list them: `init` gives the default branch's tracked files, or the index before a first commit. A path
    with a component starting with `.`, its file name included, is skipped. Pure: no file is read, only the names."""
    held: dict[str, list[str]] = {}
    for path in paths:
        if not path.endswith(MARKDOWN) or any(part.startswith(".") for part in path.split("/")):
            continue
        folder, _, name = path.rpartition("/")
        if folder:
            held.setdefault(folder, []).append(name)
    out = []
    for folder in sorted(held, key=lambda path: path.encode("utf-8", "surrogateescape")):
        stated = [_stated(name) for name in held[folder]]
        numbered = [prefix for is_numbered, prefix in stated if is_numbered]
        prefixes = set(numbered)
        prefix = prefixes.pop() if len(prefixes) == 1 else None
        names = tuple(sorted(held[folder], key=lambda name: name.encode("utf-8", "surrogateescape")))
        out.append(Folder(folder, len(names), len(numbered), prefix, recognised(folder), names))
    return out


def root_records(paths: Iterable[str]) -> list[Folder]:
    """The numbered records at the repository root among `paths` (ADR-26.2.21), as `discover` lists `paths`, when two
    or more markdown files directly at the root are numbered: one `Folder` at `""` per prefix their names state, its
    `numbered` the names stating it, in byte order of the prefix, then one for the names stating none (`prefix` None);
    none otherwise. A root whose numbered names state one prefix holds one Registry there (`root_registry`); a root of
    several is no one Registry's, and each prefix's records are moved into a folder (`move_command`). Pure."""
    names = sorted((path for path in paths if path.endswith(MARKDOWN) and "/" not in path and not path.startswith(".")),
                   key=lambda name: name.encode("utf-8", "surrogateescape"))
    stated = [prefix for is_numbered, prefix in (_stated(name) for name in names) if is_numbered]
    if len(stated) < NUMBERED_LEAST:
        return []
    prefixes = sorted({prefix for prefix in stated if prefix is not None}) + ([None] if None in stated else [])
    return [Folder("", len(names), stated.count(prefix), prefix, None, tuple(names)) for prefix in prefixes]


def root_prefix(paths: Iterable[str]) -> str | None:
    """The one prefix the numbered markdown files directly at the repository root state among `paths`, as `discover`
    lists `paths`; None when none states one, or two differ. Pure."""
    stated = {prefix for name in paths if name.endswith(MARKDOWN) and "/" not in name and not name.startswith(".")
              for is_numbered, prefix in (_stated(name),) if is_numbered}
    return stated.pop() if len(stated) == 1 and None not in stated else None


def root_registry(prefix: str) -> tuple[str, str]:
    """The key and the title of the Registry the records at the repository root stating `prefix` are declared as
    there (ADR-26.2.21): the key and the title of the first folder of `RECOGNISED_FOLDERS` whose key and folder name
    are one and whose prefix is `prefix` (`ADR`, `adr`), else `prefix` in lowercase and the title it gives."""
    known = next(((key, title) for name, (key, held, title) in RECOGNISED_FOLDERS if held == prefix and name == key),
                 None)
    return known if known is not None else (prefix.lower(), derived_title(prefix.lower()))


def numbered_names(found: Folder) -> list[str]:
    """The names of `found`'s markdown files a candidate template numbers, each stating its one prefix, in byte
    order: the records a move takes, a `README.md` beside them left where it is."""
    return [name for name in found.files if _stated(name) == (True, found.prefix)]


def home(prefix: str | None) -> tuple[str, str | None] | None:
    """The folder records of `prefix` moved from the repository root go to, and the key `tessr setup declare` must be
    given there, None when its name gives it (ADR-26.2.21): `docs/<key>`, `<key>` the first folder of
    `RECOGNISED_FOLDERS` whose key and folder name are one and whose prefix is `prefix` (`ADR`, `docs/adr`), else
    `prefix` in lowercase; None for no prefix, or one whose lowercase is no key."""
    if prefix is None:
        return None
    known = next((key for name, (key, held, _) in RECOGNISED_FOLDERS if held == prefix and name == key), None)
    if known is not None:
        return f"docs/{known}", None
    key = prefix.lower()
    return (f"docs/{key}", key) if KEY.match(key) else None


def move_command(found: Folder, tracked: bool) -> str:
    """The route of the numbered records at the repository root, `found` (ADR-26.2.21): the folder made, its records
    moved into it, `git mv` when the index holds them (`tracked`) else `mv`, each named, then that folder declared,
    whose detection gives the template their names state (`adr-{n:03}-{title}.md`). The folder is `home`'s; when the
    names state no prefix, the command is led by the choice it leaves, `<folder>` and `<PREFIX>` for the reader to
    fill."""
    homed = home(found.prefix)
    moving = f"{'git mv' if tracked else 'mv'} {' '.join(operand(name) for name in numbered_names(found))}"
    if homed is None:
        return ("choose the folder and the prefix of these records: mkdir -p <folder> && "
                f"{moving} <folder>/ && tessr setup declare <folder> --prefix <PREFIX>")
    folder, key = homed
    declared = f"tessr setup declare {operand(folder)}" if key is None else command(folder, key, found.prefix)
    return f"mkdir -p {operand(folder)} && {moving} {operand(folder)}/ && {declared}"


def title_prefix(title: str) -> str | None:
    """The prefix P a root title states as a numbering (ADR-26.2.21, RUL-162.3): its text, trimmed, begins with P
    exactly, `-` or one space, digits, then the end or one of `:`, ` —`, ` –`, ` -`, `.` or a space (`DN 0001: A`,
    `DN-0042 — B` and `DN 7` state `DN`); None for a title that states none (`Dn 41: A`, `DNs 1`, `The DN 41 review`,
    `DN-41x`)."""
    match = _TITLE_LEAD.match(title.strip(" \t"))
    return None if match is None else match.group(1)


def second_numbering(titles: Iterable[tuple[str, str | None]], drafted: Iterable[str]) -> str | None:
    """The prefix a folder `init` does not recognise numbers a second time (ADR-26.2.21, RUL-156.3): `titles`, each of
    its markdown files by name with its root title, None when unread. It is a prefix of `drafted`, the prefixes the draft
    declares for other folders, that the id lead of a numbered file's title states, when no title states another;
    None otherwise."""
    stated = [(_stated(name)[0], title_prefix(title) if title is not None else None) for name, title in titles]
    prefixes = {prefix for _, prefix in stated if prefix is not None}
    if len(prefixes) != 1:
        return None
    prefix = prefixes.pop()
    numbered = any(is_numbered and held == prefix for is_numbered, held in stated)
    return prefix if numbered and prefix in set(drafted) else None


def _stated(name: str) -> tuple[bool, str | None]:
    """Whether a candidate template of `tessr setup detect` numbers the file name `name`, and the prefix it states,
    None for none."""
    match = _STATED_PREFIX.match(name)
    prefix = match.group(1).upper() if match is not None else None
    return stated_number("", prefix or _UNSTATED, name) is not None, prefix


def undeclarable(folder: str) -> str | None:
    """Why `folder`, a path relative to the repository root ("" for the root), cannot hold a registry, whatever the
    working tree holds there: a path outside the working tree, a path under `.git` or `.tessera`, or a tab or a line
    break in it; None otherwise. The root may hold one (ADR-5.2)."""
    if folder == ".." or folder.startswith("../"):
        return "outside the working tree"
    if folder.split("/", 1)[0] in RESERVED_FOLDERS:
        return f"under {folder.split('/', 1)[0]}"
    if any(character in folder for character in "\t\n\r"):
        return "a path holding a tab or a line break"
    return None


def derived_key(folder: str) -> str | None:
    """The key a folder the draft does not recognise takes from its last component: lowercased, each run of characters
    outside `a-z` and `0-9` made one `-`, a `-` at either end removed, cut to 32 characters; None when the result is no
    key the configuration takes."""
    key = named(folder)[:KEY_LENGTH]
    return key if KEY.match(key) else None


def derived_title(key: str) -> str:
    """The title a key gives its registry: each `-` a space, its first letter in capital (`design-notes`, `Design
    notes`)."""
    title = key.replace("-", " ")
    return title[:1].upper() + title[1:]


def suggested_prefix(key: str) -> str:
    """The prefix a refusal suggests for `key`: its letters and digits in capitals, cut to 8 characters."""
    return _OUTSIDE_PREFIX.sub("", key).upper()[:PREFIX_LENGTH]


def command(folder: str, key: str | None, prefix: str | None, title: str | None = None) -> str:
    """`tessr setup declare` for `folder` with its key and its prefix, each `<key>` or `<PREFIX>` for the reader to
    choose when None, and the title when one was given."""
    return (f"tessr setup declare {operand(folder)} --key {operand(key) if key is not None else '<key>'} "
            f"--prefix {operand(prefix) if prefix is not None else '<PREFIX>'}"
            + (f" --title {operand(title)}" if title is not None else ""))


def rerun(folder: str, key: str | None, prefix: str | None, title: str | None, key_taken: bool = False,
          prefix_taken: bool = False) -> str:
    """`tessr setup declare` for `folder` as it was run: each option given, none other, a key or a prefix given that
    is taken (`key_taken`, `prefix_taken`) left for the reader to choose (`<key>`, `<PREFIX>`)."""
    given = (("--key", key, key_taken, "<key>"), ("--prefix", prefix, prefix_taken, "<PREFIX>"),
             ("--title", title, False, ""))
    return " ".join([f"tessr setup declare {operand(folder)}",
                     *(f"{option} {placeholder if held else operand(value)}"
                       for option, value, held, placeholder in given if value is not None)])


def typed(rerun: str, outcomes: dict[str, list[str]], recorded: list[str]) -> str:
    """`rerun`, `tessr setup declare` as it was run, with the options that answer what the declaration brings as they
    were given (ADR-26.2.19): `--debt`, `--history`, `--exclude` and `--fix` (`outcomes`), then `--record`
    (`recorded`), each operand in the order typed, so that a `next:` naming the command declares what it declared."""
    return rerun + "".join(f" --{answer} {operand(given)}" for answer, given in
                           [*((answer, given) for answer, items in outcomes.items() for given in items),
                            *(("record", given) for given in recorded)])


def global_command(path: str, key: str | None, prefix: str | None, title: str | None, column: str | None,
                   choose: tuple[str, ...] = ()) -> str:
    """`tessr setup declare <path> --global` as it was run (ADR-32.2.12): each option given, none other, a part named
    in `choose` (`key`, `prefix`) written for the reader to choose (`<key>`, `<PREFIX>`)."""
    given = (("key", key, "<key>"), ("prefix", prefix, "<PREFIX>"), ("title", title, ""), ("column", column, ""))
    return f"tessr setup declare {operand(path)} --global" + "".join(
        f" --{part} {placeholder}" if part in choose else f" --{part} {operand(value)}"
        for part, value, placeholder in given if part in choose or value is not None)


def declaring_next(folder: str) -> str:
    """The `next:` of a refusal that met `folder`, a folder no registry's storage holds (ADR-26.2.19): its
    declaration, whole for a folder the draft recognises, else with the key it derives and the prefix suggested."""
    if recognised(folder) is not None:
        return f"tessr setup declare {operand(folder)}"
    key = derived_key(folder)
    return ("declare the registry first, its key permanent and its prefix taken for good once its ledger exists: "
            + command(folder, key, suggested_prefix(key) if key is not None else None))


def _display_string() -> tuple[re.Pattern[str], int, str]:
    """The schema's display string, the rule of a registry's title: its pattern, its longest length, and its
    rule in words."""
    schema = json.loads(resources.files("tessr.config").joinpath(SCHEMA_FILE).read_text("utf-8"))
    rule = schema["$defs"]["displayString"]
    return re.compile(rule["pattern"]), rule["maxLength"], rule["description"]


_TITLE = _display_string()


def choice(value: str) -> str | None:
    """Why `value` answers no question on an unrecognised folder (ADR-26.2.23): none of its words, in any case."""
    return None if value.lower() in CHOICES else f"{value} is none of {', '.join(CHOICES)}"


_SCOPE_RUN = re.compile(r"[^a-z0-9]+")


def scope_of_url(url: str) -> str | None:
    """The scope `init` derives from a remote's URL (ADR-33.2.1): its last path segment, an scp-like URL's and a Windows
    path's included (`C:\\remotes\\acme.git`, whose segments a backslash separates), `.git` dropped, lowercased, each run
    of other characters than `a-z` and `0-9` made one `-`, `-` trimmed; None when that is no scope. Never the folder: a
    clone's folder is its own name for it, the remote's is the repository's."""
    segment = re.split(r"[/:\\]", url.strip().rstrip("/\\"))[-1]
    if segment.endswith(".git"):
        segment = segment[:-len(".git")]
    scope = _SCOPE_RUN.sub("-", segment.lower()).strip("-")
    return scope if SCOPE_NAME.match(scope) else None


def scope_problem(value: str) -> str | None:
    """Why `value` is no scope the configuration takes, None when it is one."""
    if SCOPE_NAME.match(value):
        return None
    return f"{_given(value)} is no scope: lowercase letters and digits, with inner -, 1 to 64 characters"


def project_name_problem(value: str) -> str | None:
    """Why `value` is no project name the configuration takes, None when it is one."""
    if PROJECT_NAME.match(value):
        return None
    return f"{_given(value)} is no project name: a lowercase letter, then up to 63 lowercase letters, digits or -"


def key_problem(value: str) -> str | None:
    """Why `value` is no registry key the configuration takes, None when it is one."""
    if KEY.match(value):
        return None
    return f"{_given(value)} is no key: a lowercase letter, then up to 31 lowercase letters, digits or -"


def prefix_problem(value: str) -> str | None:
    """Why `value` is no prefix the configuration takes, None when it is one."""
    if PREFIX.match(value):
        return None
    return f"{_given(value)} is no prefix: a capital letter, then up to 7 capital letters or digits"


def title_problem(value: str) -> str | None:
    """Why `value`, an answer trimmed, is no registry title the configuration takes, None when it is one."""
    pattern, longest, rule = _TITLE
    if value == "":
        return "the title is empty"
    if len(value) > longest or pattern.match(value) is None:
        return f"the title is not {rule}"
    return None


def pattern_problem(value: str, tracked: Iterable[str]) -> str | None:
    """Why `value` is no `citations.exclude` pattern to write (ADR-26.2.23): no git wildmatch pattern the
    configuration takes, or one that matches none of `tracked`, the paths `init` reads; None otherwise."""
    why = wildmatch.check(value)
    if why is not None:
        return f"{_given(value)} is no pattern: {why}"
    if not any(wildmatch.matches(value, path) for path in tracked):
        return f"{value} matches no tracked file"
    return None


def _given(value: str) -> str:
    """An answer as a refusal names it: an empty one as such."""
    return value if value else "an empty answer"


def folder_facts(found: Folder, numbered_twice: str | None, holder: str | None) -> str:
    """What the question on `found`, a numbered folder `init` does not recognise, says of it (ADR-26.2.23): the facts
    of its `not declared:` line, its numbered documents and the prefix their titles number a second time, that of the
    registry `holder`, when `numbered_twice` names one; else the prefix their names state, when one does."""
    counted = f"{found.numbered} numbered documents"
    if numbered_twice is not None:
        return f"{counted} titled under {numbered_twice}, the prefix of {holder}"
    return f"{counted} ({found.prefix})" if found.prefix is not None else counted


# -- the evidence a draft reads in the tree (ADR-26.2.26) ------------------------------------------------------------

DISTINCT_LEAST = 3
"""The distinct numbers dashed tokens of a prefix name, at least, every one a number of one folder, to bind the prefix
to that folder without a link (ADR-26.2.26.2); two are held, one is no evidence (`UTF-8`)."""
PREFIX_KEY = "prefix"
LINK_TOKEN = re.compile(r"(?<![A-Za-z0-9_])(?:([A-Z][A-Z0-9]{0,7})[- ]|([A-Z]{1,8}))(0*[1-9][0-9]*)(?![A-Za-z0-9_])")
"""A token of a link's text that names a file's number (ADR-26.2.26.2): a prefix the configuration takes, then `-`,
one space or nothing, then digits holding one other than `0`, whatever their padding; written with nothing between
them, the prefix is letters alone, so `ADR29` reads `ADR` and 29."""


@dataclass(frozen=True)
class Written:
    """A token of the Citation scope as written (ADR-26.2.26): its file and line, the prefix and the number it reads,
    and its text."""

    path: str
    line: int
    prefix: str
    number: int
    text: str


@dataclass(frozen=True)
class Linked:
    """A link of the Citation scope (ADR-26.2.26.2): its file and line, its text between the brackets, the
    repository path its destination resolves to, its query left out, and its fragment, percent-decoded, None for
    none."""

    path: str
    line: int
    text: str
    target: str
    fragment: str | None = None


@dataclass(frozen=True)
class Evidence:
    """A value the tree's evidence sets, or holds (ADR-26.2.26.1): the key, the value, the line `init` prints and
    the counts that line prints."""

    key: str
    value: str
    line: str
    counts: tuple[tuple[str, int], ...]

    def to_json(self) -> dict[str, object]:
        return {"key": self.key, "value": self.value, "line": self.line, "counts": dict(self.counts)}


@dataclass(frozen=True)
class PrefixReading:
    """What the evidence says of one numbered folder's prefix (ADR-26.2.26.2): the prefix it proposes, None for
    today's default, with its evidence; and every value held, each with its line."""

    prefix: str | None
    evidence: Evidence | None
    held: tuple[Evidence, ...]


@dataclass
class _Bound:
    """What binds one prefix to one folder: the file names stating it, the anchored links, the links that write it
    with a number other than their file's, and its dashed tokens."""

    names: int = 0
    links: list[Linked] | None = None
    contradicting: list[Linked] | None = None


def folder_numbers(found: Folder) -> dict[str, int]:
    """Each markdown file of `found` by name, with the number a candidate template reads in it (`N`, ADR-26.2.26.2):
    the names the template the draft proposes numbers, a name stating no number left out."""
    out = {}
    for name in found.files:
        stated = stated_number("", found.prefix or _UNSTATED, name)
        if stated is not None:
            out[name] = stated.number
    return out


def link_tokens(text: str) -> dict[str, list[int]]:
    """The numbers each prefix's tokens in a link's text read (`LINK_TOKEN`), in order, by prefix."""
    out: dict[str, list[int]] = {}
    for match in LINK_TOKEN.finditer(text):
        out.setdefault(match.group(1) or match.group(2), []).append(int(match.group(3)))
    return out


def _tokens_phrase(prefix: str, tokens: list[Written], held: set[int]) -> str:
    distinct = {token.number for token in tokens if token.number in held}
    return (f"{quantity(len(tokens), 'token', 'tokens')} {prefix}-<n> name "
            f"{quantity(len(distinct), 'number', 'numbers')} the folder holds")


def _links_phrase(prefix: str, folder: str, links: list[Linked]) -> str:
    return f"{quantity(len(links), 'link names', 'links name')} a file of {folder} as {prefix} <n>, each its own number"


def _names_phrase(prefix: str, count: int) -> str:
    return f"{quantity(count, 'file name states', 'file names state')} {prefix}"


def _counts(names: int, links: int, tokens: list[Written], numbers: set[int]) -> tuple[tuple[str, int], ...]:
    return (("names", names), ("links", links), ("tokens", len(tokens)),
            ("numbers", len({token.number for token in tokens if token.number in numbers})))


def _held(prefix: str, folder: str, why: str, counts: tuple[tuple[str, int], ...]) -> Evidence:
    return Evidence(PREFIX_KEY, prefix, f"held: prefix {prefix} for {folder}: {why}; prefix = \"{prefix}\" declares it",
                    counts)


def read_prefixes(folders: list[Folder], dashed: list[Written], links: list[Linked],
                  defaults: dict[str, str | None]) -> dict[str, PrefixReading]:
    """The prefix the tree's own citations give each folder of `defaults` (ADR-26.2.26.2), by its path, `defaults`
    holding today's default prefix of each, None for none: the prefix the file names state (`Folder.prefix`); else
    the one prefix an anchored link binds, a link of the Citation scope whose destination is a file of the folder and
    whose text holds exactly one token of it reading that file's number; else the one prefix whose dashed tokens
    (`dashed`) name at least `DISTINCT_LEAST` distinct numbers, every one a number of the folder and of no other
    numbered folder of `folders`; else the default. A value of a later rank never overrides an earlier one, and gets a
    `held:` line where it differs. An anchored binding is held, at every rank, when a link writes the prefix with a
    number other than its file's, when a link binds it to another folder, or when a link binds another prefix to the
    folder; two values of one rank are both held, and the default stands. Tokens naming two distinct numbers of the
    folder are held; one names no number. The default itself is never held: it stands without evidence; and the
    dashed tokens of a prefix another folder of `folders` states in its names, or is recognised by, are that folder's
    evidence, never this one's. Pure: the same inputs give the same reading, byte for byte."""
    numbered = {found.path: folder_numbers(found) for found in folders}
    numbered = {path: numbers for path, numbers in numbered.items() if numbers}
    anchored: dict[str, dict[str, _Bound]] = {}
    for link in links:
        folder, _, name = link.target.rpartition("/")
        if name not in numbered.get(folder, {}):
            continue
        for prefix, read in link_tokens(link.text).items():
            if len(read) != 1:
                continue
            bound = anchored.setdefault(folder, {}).setdefault(prefix, _Bound(links=[], contradicting=[]))
            (bound.links if read[0] == numbered[folder][name] else bound.contradicting).append(link)
    by_prefix: dict[str, list[Written]] = {}
    for token in dashed:
        by_prefix.setdefault(token.prefix, []).append(token)
    out = {}
    for found in folders:
        if found.path not in defaults:
            continue
        owned = {other.prefix for other in folders if other.path != found.path and other.prefix is not None} | {
            other.recognised[1] for other in folders if other.path != found.path and other.recognised is not None}
        out[found.path] = _read_folder(found, numbered, anchored,
                                       {prefix: tokens for prefix, tokens in by_prefix.items() if prefix not in owned},
                                       defaults[found.path])
    return out


def _read_folder(found: Folder, numbered: dict[str, dict[str, int]], anchored: dict[str, dict[str, _Bound]],
                 by_prefix: dict[str, list[Written]], default: str | None) -> PrefixReading:
    folder = found.path
    numbers = set(numbered.get(folder, {}).values())
    if not numbers:
        return PrefixReading(None, None, ())
    held: list[Evidence] = []
    mine = anchored.get(folder, {})
    bound_links = {prefix: bound for prefix, bound in mine.items() if bound.links}
    barred: set[str] = set()
    for prefix, bound in sorted(mine.items()):
        tokens = by_prefix.get(prefix, [])
        counts = _counts(0, len(bound.links or []), tokens, numbers)
        if bound.contradicting:
            first = bound.contradicting[0]
            more = f" and {len(bound.contradicting) - 1} more" if len(bound.contradicting) > 1 else ""
            held.append(_held(prefix, folder, f"{first.path}:{first.line} links {first.target} as {first.text}, a "
                                              f"file of another number{more}", counts))
            barred.add(prefix)
            continue
        elsewhere = sorted(other for other, bound_there in anchored.items()
                           if other != folder and (bound_there.get(prefix) or _Bound()).links)
        if elsewhere and bound.links:
            held.append(_held(prefix, folder, f"links bind it to {folder} and to {', '.join(elsewhere)}", counts))
            barred.add(prefix)
    if len(bound_links) > 1:
        for prefix in sorted(set(bound_links) - barred):
            others = ", ".join(sorted(set(bound_links) - {prefix}))
            held.append(_held(prefix, folder, f"{_links_phrase(prefix, folder, bound_links[prefix].links or [])}; "
                                              f"links bind {folder} to {others} too, so neither is proposed",
                              _counts(0, len(bound_links[prefix].links or []), by_prefix.get(prefix, []), numbers)))
        barred |= set(bound_links)
    unanchored: dict[str, list[Written]] = {}
    for prefix, tokens in sorted(by_prefix.items()):
        if prefix in barred:
            continue
        distinct = {token.number for token in tokens}
        inside = distinct & numbers
        counts = _counts(0, 0, tokens, numbers)
        if len(distinct) == 2 and distinct <= numbers:
            held.append(_held(prefix, folder, f"{_tokens_phrase(prefix, tokens, numbers)}, and "
                                              f"{DISTINCT_LEAST} distinct numbers propose it", counts))
        elif len(distinct) >= DISTINCT_LEAST and distinct <= numbers:
            shared = sorted(other for other, held_there in numbered.items()
                            if other != folder and distinct <= set(held_there.values()))
            if shared:
                held.append(_held(prefix, folder, f"{_tokens_phrase(prefix, tokens, numbers)}, numbers "
                                                  f"{', '.join(shared)} holds too", counts))
            else:
                unanchored[prefix] = tokens
        elif len(inside) >= DISTINCT_LEAST:
            outside = [token for token in tokens if token.number not in numbers]
            more = " …" if len(outside) > 1 else ""
            held.append(_held(prefix, folder, f"{_tokens_phrase(prefix, tokens, numbers)}, and "
                                              f"{quantity(len(outside), 'token names', 'tokens name')} no file of "
                                              f"it ({outside[0].text}{more})", counts))
    named = found.prefix if found.prefix is not None and found.prefix not in barred else None
    anchored_free = {prefix: bound for prefix, bound in bound_links.items() if prefix not in barred}
    ranks = [{named: "names"} if named is not None else {}, {prefix: "links" for prefix in anchored_free},
             {prefix: "tokens" for prefix in unanchored}]
    proposed: str | None = None
    for rank in ranks:
        if len(rank) > 1:
            for prefix in sorted(rank):
                others = ", ".join(sorted(set(rank) - {prefix}))
                held.append(_held(prefix, folder, f"{_tokens_phrase(prefix, unanchored[prefix], numbers)}; "
                                                  f"{others} has evidence too, so neither is proposed",
                                  _counts(0, 0, unanchored[prefix], numbers)))
            break
        if rank:
            proposed = next(iter(rank))
            break
    for rank in ranks:
        for prefix, kind in sorted(rank.items()):
            if prefix == proposed or proposed is None:
                continue
            phrase = (_links_phrase(prefix, folder, anchored_free[prefix].links or []) if kind == "links"
                      else _tokens_phrase(prefix, unanchored[prefix], numbers))
            held.append(_held(prefix, folder, f"{phrase}; {_source(proposed, ranks, folder)}, which comes first",
                              _counts(0, len(anchored_free.get(prefix, _Bound(links=[])).links or []),
                                      unanchored.get(prefix, []), numbers)))
    held = [item for item in held if item.value != default]
    if proposed is None:
        return PrefixReading(None, None, tuple(held))
    names = sum(1 for name in numbered[folder] if _stated(name)[1] == proposed)
    links = anchored_free.get(proposed, _Bound(links=[])).links or []
    tokens = by_prefix.get(proposed, [])
    parts = ([_names_phrase(proposed, names)] if names else []) + ([_links_phrase(proposed, folder, links)] if links
                                                                     else [])
    parts += [_tokens_phrase(proposed, tokens, numbers)] if tokens else []
    given = f" (the folder's name gives {default})" if default is not None and default != proposed else ""
    line = f"prefix [{proposed}]: {'; '.join(parts)}{given}"
    return PrefixReading(proposed, Evidence(PREFIX_KEY, proposed, line, _counts(names, len(links), tokens, numbers)),
                         tuple(held))


def _source(proposed: str, ranks: list[dict[str, str]], folder: str) -> str:
    """What sets `proposed`, as a `held:` line on a later rank names it."""
    kind = next(rank[proposed] for rank in ranks if proposed in rank)
    return {"names": f"the file names state {proposed}", "links": f"links name the files of {folder} as {proposed}",
            "tokens": f"dashed tokens name {proposed}"}[kind]


def refused_prefix(reading: PrefixReading, folder: str, why: str) -> PrefixReading:
    """`reading` with its prefix held for `why`, a rule of the configuration it breaks (ADR-26.2.26.2): no prefix
    proposed, today's default kept."""
    evidence = reading.evidence
    if evidence is None:
        return reading
    found = evidence.line.split(": ", 1)[1]
    return PrefixReading(None, None, (*reading.held, _held(evidence.value, folder, f"{found}; {why}", evidence.counts)))


@dataclass(frozen=True)
class Spelling:
    """How a draft declares a Registry's ids are written (ADR-4.2): the keys it writes, in the order of the
    configuration, with the line and the counts of each; and what it holds, with why."""

    keys: tuple[tuple[str, int | str], ...]
    evidence: tuple[Evidence, ...]
    held: tuple[Evidence, ...]


def read_spelling(prefix: str, width: int, dashed: list[Written], apart: list[Written], entries: Collection[int],
                  joinable: bool, strict: bool) -> Spelling:
    """What the tokens of `prefix` in the Citation scope say of the way its ids are written: `dashed`, those with a dash,
    and `apart`, those with nothing or a space (`citations.apart`). `width`, the digits its template pads to; `entries`,
    the numbers of the draft; `joinable`, no other prefix makes an id without a separator read two ways (S17, S18).

    The separator is that of most tokens, the dash on a tie; the width, that of most tokens of that form whose number
    has fewer digits (RUL-199.7, RUL-203.8); the space, only where its tokens name `SPACED_LEAST` numbers or more, each
    an Entry of the draft, and its count is printed either way (RUL-210.9). A Registry drafted `strict` takes none."""
    joined = [token for token in apart if " " not in token.text]
    spaced = [token for token in apart if " " in token.text]
    keys: list[tuple[str, int | str]] = []
    evidence: list[Evidence] = []
    bare = joinable and not strict and len(joined) > len(dashed)
    if not strict:
        written = joined if bare else dashed
        short = [token for token in written if 2 <= width <= 9 and token.number < 10 ** (width - 1)]
        padded = [token for token in short if _digits(token) == width]
        if len(padded) > sum(1 for token in short if _digits(token) == len(str(token.number))):
            keys.append(("id_width", width))
            evidence.append(Evidence("id_width", str(width), f"ids: written at {width} digits, as {padded[0].text}: "
                                     f"{len(padded)} of {quantity(len(short), 'token', 'tokens')} of {prefix} in the tree "
                                     "write them so", (("tokens", len(short)), ("padded", len(padded)))))
    if bare:
        both = len(joined) + len(dashed)
        keys.append(("id_separator", ""))
        evidence.append(Evidence("id_separator", "", f"ids: written without a separator, as {joined[0].text}: "
                                 f"{len(joined)} of {quantity(both, 'token', 'tokens')} of {prefix} in the tree write "
                                 "them so", (("tokens", both), ("joined", len(joined)))))
    if not spaced:
        return Spelling(tuple(keys), tuple(evidence), ())
    numbers = {token.number for token in spaced}
    without = len(numbers - set(entries))
    counts = (("tokens", len(spaced)), ("numbers", len(numbers)), ("without", without))
    named = f"{quantity(len(spaced), 'token', 'tokens')} of {prefix} {'names' if len(spaced) == 1 else 'name'} " \
            f"{quantity(len(numbers), 'number', 'numbers')}"
    if not strict and not without and len(numbers) >= SPACED_LEAST:
        keys.append(("cite_separator", "space"))
        evidence.append(Evidence("cite_separator", "space", f"ids: also cited with a space, as {spaced[0].text}: {named}, "
                                 "each an Entry", counts))
        return Spelling(tuple(keys), tuple(evidence), ())
    why = 'cite_policy = "strict" reads none' if strict else \
        f"{quantity(without, 'number', 'numbers')} with no Entry in the draft" if without else \
        f"fewer than {SPACED_LEAST}"
    held = Evidence("cite_separator", "space", f"held: ids cited with a space, as {spaced[0].text}: {named}, {why}; they "
                    "cite nothing" + ("" if strict else f'; cite_separator = "space" under the registry of {prefix} '
                                                        "reads them"), counts)
    return Spelling(tuple(keys), tuple(evidence), (held,))


SPACED_LEAST = 3
"""The distinct numbers a prefix's tokens with a space name, at least, for a draft to read them (RUL-210.9): the bar of
a prefix no link anchors."""


def _digits(token: Written) -> int:
    """The digits a token's number is written with."""
    return len(token.text) - len(token.text.rstrip("0123456789"))


INCLUDE_KEY = "include"


def labelled_nodes(kinds: Iterable[str]) -> str:
    """The labelled nodes of a document counted by kind, as a line of evidence names them (`10 labelled headings, 3
    labelled paragraphs`), headings first; `0 labelled nodes` for none."""
    counted: dict[str, int] = {}
    for kind in kinds:
        counted[kind] = counted.get(kind, 0) + 1
    words = {"heading": ("labelled heading", "labelled headings"), "item": ("labelled item", "labelled items"),
             "paragraph": ("labelled paragraph", "labelled paragraphs")}
    parts = [quantity(counted[kind], *words[kind]) for kind in words if kind in counted]
    return ", ".join(parts) if parts else "0 labelled nodes"


def reserved_evidence(key: str, locator: str, path: str, nodes: list, citing: list[Linked]) -> Evidence:
    """The line on a file of the four names a draft reads (ADR-26.2.26.4): with both pieces of evidence, the
    `include` that brings it in and what shows it; with one, its `held:` line, naming the file, what it holds and the
    `include` line that brings it in."""
    held = f"{labelled_nodes(node.kind for node in nodes)}, {quantity(len(citing), 'link', 'links')} from another file"
    counts = (("nodes", len(nodes)), ("links", len(citing)))
    if nodes and citing:
        return Evidence(INCLUDE_KEY, locator, f"include [{locator}]: {path}: {held}", counts)
    return Evidence(INCLUDE_KEY, locator, f"held: {path}: {held}; include = [\"{locator}\"] in "
                                          f"[registries.{key}.storage] brings it in", counts)


@dataclass(frozen=True)
class SingleReading:
    """What a draft reads of one markdown file as a document of its own (ADR-26.2.26.3): the key, prefix and title
    its recognised stem gives, None for a stem the draft does not recognise; its line, the evidence that declares it
    or the `held:` line that names the declaration; and whether it is held."""

    recognised: tuple[str, str, str] | None
    evidence: Evidence
    held: bool


def single_reading(path: str, recognised_as: tuple[str, str, str] | None, headings: int,
                   into: list[Linked]) -> SingleReading:
    """A markdown file whose own heading rule labels `headings` headings and which the links `into` target by an
    anchor of one of them (ADR-26.2.26.3): declared when its stem is recognised and a link targets it, else held, its
    line naming the `tessr setup declare` that declares it, `--prefix <PREFIX>` for a stem not recognised."""
    seen = f"{quantity(headings, 'labelled heading', 'labelled headings')} and " \
           f"{quantity(len(into), 'link into them', 'links into them')}"
    counts = (("headings", headings), ("links", len(into)))
    if recognised_as is not None and into:
        return SingleReading(recognised_as, Evidence(INCLUDE_KEY, path, f"{path}: a document cited by section: {seen}",
                                                     counts), False)
    declare = f"tessr setup declare {operand(path)}" + (" --prefix <PREFIX>" if recognised_as is None else "")
    return SingleReading(recognised_as, Evidence(INCLUDE_KEY, path, f"held: {path}: {seen}; to declare it as a "
                                                                    f"registry: {declare}", counts), True)
