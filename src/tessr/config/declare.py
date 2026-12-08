"""`tessr setup declare <path>` (ADR-26.2.19): which folder may be declared, the key, prefix and title a folder takes,
and the command that declares it, as its refusals and the refusals that met an undeclared folder name it."""

from __future__ import annotations

import json
import posixpath
import re
from collections.abc import Iterable
from dataclasses import dataclass
from importlib import resources

from ..foundation.errors import operand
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
    """The schema's display string (UG-15.3), the rule of a registry's title: its pattern, its longest length, and its
    rule in words."""
    schema = json.loads(resources.files("tessr.config").joinpath(SCHEMA_FILE).read_text("utf-8"))
    rule = schema["$defs"]["displayString"]
    return re.compile(rule["pattern"]), rule["maxLength"], rule["description"]


_TITLE = _display_string()


def choice(value: str) -> str | None:
    """Why `value` answers no question on an unrecognised folder (ADR-26.2.23): none of its words, in any case."""
    return None if value.lower() in CHOICES else f"{value} is none of {', '.join(CHOICES)}"


SCOPE_NAME = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?\Z")
"""A scope (ADR-33.2.1): lowercase letters and digits, with inner `-`, 1 to 64 characters."""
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
