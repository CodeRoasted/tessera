"""The manual the package ships (ADR-32.2.1): the words `tessr` prints, read from the shipped declaring file
`manual/words.md`, the examples of each command, read from the entries of the examples Registry in
`manual/examples/`, the User cases, read from the entries of the cases Registry in `manual/cases/` (ADR-32.2.5), and
the page a `see:` line names (ADR-32.2.6). `tessr explain` and every command's help read it, with no repository, no
engine and no connection (ADR-32.2.13); it imports `foundation` alone, as every door does."""

from __future__ import annotations

import posixpath
import re
import textwrap
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable, Iterable

from .. import product_version
from ..foundation.errors import CATALOG, COMMAND_SUGGESTION, TesseraError, fail
from ..foundation.words import MANUAL, WORDS_FILE, Word, holds, plain, tokens

PUBLISHED_REPOSITORY = "https://github.com/CodeRoasted/tessera"
"""The published repository's address (ADR-32.2.6): a release build's `see:` line names its page there, at the build's
version tag; any other build's names its path."""
EXAMPLES_DIRECTORY = "examples"
CASES_DIRECTORY = "cases"
CASES = "cases"
"""The cases Registry's key, the word `tessr explain` lists every question with (ADR-32.2.7)."""
CASE_PREFIX = "UC"
PACKAGE_PATH = "src/tessr/"
"""Where the package directory sits in Tessera's repository: a shipped file's path there is this, then its path in the
package."""
SOURCE_REPOSITORY = "in Tessera's source repository"
WIDTH = 79
"""Every line `tessr explain` prints, but a `see:` line, is at most this wide (ADR-26.2.2)."""
SHOWN_EXAMPLES = 3
"""A help prints the first three examples of its command's entry (ADR-32.2.2)."""
SUGGESTED = 5
"""A `did you mean:` of `tessr explain` names at most five commands (ADR-32.2.7)."""
NEAR_EDITS = 2
UNKNOWN_NEXT = "list every word and code tessr explains: tessr explain"
_CODE_SPAN = re.compile(r"(`+)(.+?)\1")
_HEADING = re.compile(r"^# ([A-Z][A-Z0-9]*-(?:draft-[0-9a-f]{6}-[1-9][0-9]*|[0-9]+)) — (.+)$")
"""An entry's heading, its id final or the Provisional id a drafted mint printed (ADR-34.2.9)."""
SECTION = re.compile(r"^## ([0-9]+)\. (.*)$")
EXITS = re.compile(r"^(.*?) {2}# exits ([0-9]+)$")
SETUP = "Setup"
CASE_ADDRESS = re.compile(r"^UC-([1-9][0-9]*)(?:\.([1-9][0-9]*))?$", re.IGNORECASE)
"""An Address of the cases Registry as `tessr explain` takes it, its prefix compared without case (ADR-32.2.7)."""
QUESTION_CHARACTERS = 100
ANSWER_WORDS = 80
SEE_LINKS = 4
"""A case's question, its answer and its `See:` paragraph at most this long (ADR-32.2.5, AC-457)."""
_SEE = re.compile(r"^See: (\[[^\]]+\]\([^)\s]+\)(?:, \[[^\]]+\]\([^)\s]+\))*)\.$")
_ANCHOR_NUMBER = re.compile(r"^([1-9][0-9]*)-")
_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")


# -- pages ---------------------------------------------------------------------------------------------------------

def released(version: str) -> bool:
    """Whether `version` is a release: one with no local segment (`+…`), a development release `0.1.0.dev1` included,
    whose tag `v<version>` the release train writes at the one commit that states it (ADR-32.2.6)."""
    return "+" not in version


def page(path: str, repository: str = PUBLISHED_REPOSITORY, version: str | None = None) -> str:
    """What a `see:` line names for `path`, a file of Tessera's repository with its anchor (ADR-32.2.6): the page at the
    build's version tag for a release build of a published repository, else the path, true at the commit the build
    was made from."""
    version = product_version() if version is None else version
    if repository and released(version):
        return f"{repository}/blob/v{version}/{path}"
    return f"{path} {SOURCE_REPOSITORY}"


def repository_path(shipped: str, link: str) -> str:
    """The path in Tessera's repository a relative markdown link of the shipped file `shipped` (its path in the
    package's manual) leads to, its anchor kept: `../../../docs/x.md` from `words.md` gives `docs/x.md`."""
    target, hash_, anchor = link.partition("#")
    joined = posixpath.normpath(posixpath.join(posixpath.dirname(PACKAGE_PATH + "manual/" + shipped), target))
    return joined + hash_ + anchor


# -- the words ------------------------------------------------------------------------------------------------------

def written_names(text: str, names: Iterable[str]) -> list[str]:
    """The declared `names` that `text` writes in their case as whole words, outside code spans, in the order they
    appear, each once; at each place the longest name written there."""
    from ..foundation.slug import word_character  # here: a help reads no word, so it loads no Unicode table

    longest = sorted(set(names), key=lambda name: (-len(name), name))
    bare = _CODE_SPAN.sub(lambda found: " " * len(found.group(0)), text)
    found: list[str] = []
    at = 0
    while at < len(bare):
        hit = next((name for name in longest if bare.startswith(name, at)
                    and (at == 0 or not word_character(bare[at - 1]))
                    and (at + len(name) == len(bare) or not word_character(bare[at + len(name)]))), None)
        if hit is None:
            at += 1
            continue
        if hit not in found:
            found.append(hit)
        at += len(hit)
    return found


# -- the examples ---------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Example:
    """One example of an entry: its title, the paragraph saying when to use it, its own steps (`sh`), its command as
    typed, the exit it states, and its expected standard output and standard error, line by line."""

    title: str
    paragraph: str
    steps: tuple[str, ...]
    command: str
    exits: int
    stdout: tuple[str, ...]
    stderr: tuple[str, ...]


@dataclass(frozen=True)
class Entry:
    """One entry of the examples Registry: its file in the package's manual, its id, its title (the command as typed),
    its Setup and its examples in order; `defects`, every way it departs from the shape the help and the replay read
    (ADR-32.2.3), empty when it has none."""

    file: str
    id: str
    title: str
    setup: tuple[str, ...]
    examples: tuple[Example, ...]
    defects: tuple[str, ...]


def _blocks(lines: list[str]) -> tuple[list[tuple[str, list[str]]], list[str]]:
    """The body of a section as its parts in order, each `("paragraph", lines)` or `(<info string>, lines)` for a
    fenced block, and what it holds that is neither (a fence left open)."""
    parts: list[tuple[str, list[str]]] = []
    defects: list[str] = []
    at = 0
    while at < len(lines):
        line = lines[at]
        if line.startswith("```"):
            info = line[3:].strip()
            end = next((index for index in range(at + 1, len(lines)) if lines[index] == "```"), None)
            if end is None:
                defects.append(f"a fence opened as {line!r} is never closed")
                break
            parts.append((info, lines[at + 1:end]))
            at = end + 1
        elif line.strip():
            end = at
            while end < len(lines) and lines[end].strip() and not lines[end].startswith("```"):
                end += 1
            parts.append(("paragraph", lines[at:end]))
            at = end
        else:
            at += 1
    return parts, defects


def _example(title: str, body: list[str], entry_title: str) -> tuple[Example | None, list[str]]:
    parts, defects = _blocks(body)
    kinds = [kind for kind, _ in parts]
    order = ["paragraph", "sh", "console", "stderr"]
    if kinds.count("console") != 1 or any(kinds.count(kind) > 1 for kind in order) \
            or any(kind not in order for kind in kinds) or kinds != sorted(kinds, key=order.index):
        defects.append(f"{title!r}: holds {kinds}, expected at most one paragraph, at most one sh block, exactly one "
                       "console block and at most one stderr block, in that order")
        return None, defects
    held = dict(parts)
    console = held["console"]
    if not console or not console[0].startswith("$ "):
        defects.append(f"{title!r}: its console block does not start with `$ ` and the command")
        return None, defects
    first = console[0][2:]
    stated = EXITS.match(first)
    command, exits = (stated.group(1), int(stated.group(2))) if stated else (first, 0)
    if not (command == entry_title or command.startswith(entry_title + " ")):
        defects.append(f"{title!r}: its command {command!r} does not start with {entry_title!r}")
    if len(command) > WIDTH - 2:
        defects.append(f"{title!r}: its command is {len(command)} characters, expected at most {WIDTH - 2}")
    if len(title) > WIDTH - 4:
        defects.append(f"{title!r}: its title is {len(title)} characters, expected at most {WIDTH - 4}")
    return Example(title, " ".join(held.get("paragraph", [])), tuple(held.get("sh", [])), command, exits,
                   tuple(console[1:]), tuple(held.get("stderr", []))), defects


def read_entry(file: str, text: str) -> Entry:
    """The entry `file` of the examples Registry, from its text: the `# <id> — <title>` heading, `## 1. Setup` with
    one `sh` block, then one example per later numbered section."""
    lines = text.split("\n")
    heading = next((_HEADING.match(line) for line in lines if line.startswith("# ")), None)
    defects: list[str] = [] if heading else ["no `# <id> — <title>` heading"]
    entry_id, title = (heading.group(1), heading.group(2).strip()) if heading else ("", "")
    starts = [(at, SECTION.match(line)) for at, line in enumerate(lines) if SECTION.match(line)]
    sections = [(found.group(1), found.group(2).strip(),
                 lines[at + 1:(starts[index + 1][0] if index + 1 < len(starts) else len(lines))])
                for index, (at, found) in enumerate(starts)]
    setup: tuple[str, ...] = ()
    if not sections or sections[0][:2] != ("1", SETUP):
        defects.append("section 1 is not titled Setup")
    else:
        parts, broken = _blocks(sections[0][2])
        defects += broken
        if [kind for kind, _ in parts] != ["sh"]:
            defects.append(f"its Setup holds {[kind for kind, _ in parts]}, expected exactly one sh block")
        else:
            setup = tuple(parts[0][1])
    examples = []
    for number, section_title, body in sections[1:]:
        example, broken = _example(section_title, body, title)
        defects += broken
        if example is not None:
            examples.append(example)
    if len(sections) < 2:
        defects.append("it holds no example")
    return Entry(file, entry_id, title, setup, tuple(examples), tuple(defects))


def entries(directory: Path | None = None) -> list[Entry]:
    """Every entry of the examples Registry the package ships, in file-name order."""
    directory = MANUAL / EXAMPLES_DIRECTORY if directory is None else directory
    if not directory.is_dir():
        return []
    return [read_entry(path.name, path.read_text("utf-8")) for path in sorted(directory.glob("*.md"))]


def entry_of(command: str) -> Entry | None:
    """The entry whose title is `command`, as typed (`tessr setup declare`): read from the package, the first such."""
    return next((entry for entry in entries() if entry.title == command), None)


def help_tail(command: str, bold: Callable[[str], str] = lambda text: text) -> str:
    """What every help page of a command ends with (ADR-32.2.2): `examples:`, the first three examples of its entry,
    each two lines indented two spaces, its title as a shell comment then its command, the blocks one blank line
    apart, then a blank line and `see: <page>`. A command with no entry, which the build's own criteria refuse, prints
    neither."""
    entry = entry_of(command)
    if entry is None:
        return ""
    blocks = [f"  # {example.title}\n  {example.command}" for example in entry.examples[:SHOWN_EXAMPLES]]
    path = f"{PACKAGE_PATH}manual/{EXAMPLES_DIRECTORY}/{entry.file}"
    return f"{bold('examples:')}\n" + "\n\n".join(blocks) + f"\n\n{bold('see:')} {page(path)}\n"


# -- the cases ------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Question:
    """One question of a case (ADR-32.2.5): its number, its title as the reader asks it, its answer's paragraph and
    list items as written, its one command line when it has one, and the targets of its `See:` links in order."""

    number: int
    title: str
    answer: str
    items: tuple[str, ...]
    command: str | None
    links: tuple[str, ...]


@dataclass(frozen=True)
class Case:
    """One Entry of the cases Registry: its file in the package's manual, its id, its title, its opening paragraph
    (empty when it has none) and its questions in order; `defects`, every way it departs from the shape `tessr explain`
    reads (AC-457), each naming its Address and the clause it breaks, empty when it has none."""

    file: str
    id: str
    title: str
    opening: str
    questions: tuple[Question, ...]
    defects: tuple[str, ...]


def _kind(part: tuple[str, list[str]]) -> str:
    """A part of a case's section as the shape names it: `answer`, `list`, `see`, or a fenced block's info string."""
    kind, lines = part
    if kind != "paragraph":
        return kind
    if lines[0].startswith("- "):
        return "list"
    return "see" if lines[0].startswith("See: ") else "answer"


def _question(address: str, number: int, title: str, body: list[str]) -> tuple[Question, list[str]]:
    """The question `number` of a case, and how it departs from the shape: an answer of at most 80 words in one
    paragraph, or one paragraph and one list; at most one `sh` block of one line; a last paragraph `See: ` and one to
    four relative links; no other block and no link before it."""
    parts, defects = _blocks(body)
    defects = [f"{address}: {defect}" for defect in defects]
    kinds = [_kind(part) for part in parts]
    if len(title) > QUESTION_CHARACTERS:
        defects.append(f"{address}: its question is {len(title)} characters, expected at most {QUESTION_CHARACTERS}")
    shapes = (["answer", "see"], ["answer", "list", "see"], ["answer", "sh", "see"], ["answer", "list", "sh", "see"])
    if kinds not in shapes:
        defects.append(f"{address}: holds {kinds}, expected an answer, at most one list, at most one sh block and a "
                       "last See: paragraph, in that order, and no other block")
    held = {kind: lines for kind, (_, lines) in zip(kinds, parts)}
    answer = " ".join(held.get("answer", []))
    items: list[str] = []
    for line in held.get("list", []):
        if line.startswith("- "):
            items.append(line[2:])
        else:
            items[-1] += " " + line.strip()
    words = len(" ".join([plain(answer)[0], *(plain(item)[0] for item in items)]).split())
    if words > ANSWER_WORDS:
        defects.append(f"{address}: its answer is {words} words, expected at most {ANSWER_WORDS}")
    command = held.get("sh")
    if command is not None and len(command) != 1:
        defects.append(f"{address}: its sh block holds {len(command)} lines, expected one command line")
    if any(plain(text)[1] for text in [answer, *items, *(command or [])]):
        defects.append(f"{address}: a link outside its See: paragraph")
    see = _SEE.match(" ".join(held.get("see", [])))
    links = tuple(plain(see.group(1))[1]) if see else ()
    if "see" in held and see is None:
        defects.append(f"{address}: its See: paragraph is not `See: `, links joined by `, `, and a full stop")
    if len(links) > SEE_LINKS:
        defects.append(f"{address}: its See: paragraph holds {len(links)} links, expected one to {SEE_LINKS}")
    if any("://" in link or link.startswith(("/", "mailto:")) for link in links):
        defects.append(f"{address}: a link of its See: paragraph is not relative")
    return Question(number, title, answer, tuple(items), command[0] if command else None, links), defects


def read_case(file: str, text: str) -> Case:
    """The Entry `file` of the cases Registry, from its text (ADR-32.2.5): the `# <id> — <title>` heading, at most one
    paragraph, then the questions, `## <k>. ` sections numbered from 1 with no gap; no other heading, no table and no
    image, each named with the Address of the part that holds it and left out of the part's shape."""
    lines = text.split("\n")
    heading = _HEADING.match(lines[0]) if lines else None
    case_id, title = (heading.group(1), heading.group(2).strip()) if heading else ("", "")
    defects: list[str] = [] if heading else [f"{file}: its first line is not `# <id> — <title>`"]
    where = case_id or file
    starts = [at for at, line in enumerate(lines) if SECTION.match(line)]
    ends = [*starts, len(lines)]
    fenced = _fenced(lines)
    above, foreign = _foreign(where, lines, fenced, 1, ends[0])
    defects += foreign
    parts, broken = _blocks(above)
    defects += [f"{where}: {defect}" for defect in broken]
    if [kind for kind, _ in parts] not in ([], ["paragraph"]):
        defects.append(f"{where}: holds {[kind for kind, _ in parts]} above its first question, expected at most one "
                       "paragraph")
    opening = " ".join(parts[0][1]) if parts and parts[0][0] == "paragraph" else ""
    if plain(opening)[1]:
        defects.append(f"{where}: a link outside a See: paragraph")
    questions = []
    for index, at in enumerate(starts):
        found = SECTION.match(lines[at])
        number = int(found.group(1))
        address = f"{where}.{number}"
        if number != index + 1:
            defects.append(f"{address}: numbered {number}, expected {index + 1}: questions are numbered from 1 with "
                           "no gap")
        body, foreign = _foreign(address, lines, fenced, at + 1, ends[index + 1])
        question, broken = _question(address, number, found.group(2).strip(), body)
        questions.append(question)
        defects += foreign + broken
    if not starts:
        defects.append(f"{where}: it holds no question")
    return Case(file, case_id, title, opening, tuple(questions), tuple(defects))


def _foreign(where: str, lines: list[str], fenced: set[int], start: int, end: int) -> tuple[list[str], list[str]]:
    """The lines `start` to `end` of a case with each heading and each table line outside a fence (`fenced`, the
    lines of a fenced block, its fences included) blanked, and the defects of that part, named with `where`: a
    heading other than a question's, a table, an image."""
    kept, defects, table = [], [], False
    for at in range(start, end):
        line = lines[at]
        if at in fenced:
            kept.append(line)
            continue
        if line.startswith("#"):
            defects.append(f"{where}: a heading other than `## <k>. ` and its question: {line!r}")
            line = ""
        elif line.startswith("|"):
            table, line = True, ""
        if _IMAGE.search(line):
            defects.append(f"{where}: an image")
        kept.append(_IMAGE.sub("", line))
    return kept, defects + ([f"{where}: a table"] if table else [])


def _fenced(lines: list[str]) -> set[int]:
    """The lines of `lines` that a fenced block holds, its two fences included; an unclosed fence runs to the end."""
    held: set[int] = set()
    inside = False
    for at, line in enumerate(lines):
        if line.startswith("```"):
            held.add(at)
            inside = not inside
        elif inside:
            held.add(at)
    return held


def cases(directory: Path | None = None) -> list[Case]:
    """Every Entry of the cases Registry the package ships, in id order: its file names state the number padded."""
    directory = MANUAL / CASES_DIRECTORY if directory is None else directory
    if not directory.is_dir():
        return []
    return [read_case(path.name, path.read_text("utf-8")) for path in sorted(directory.glob(f"{CASE_PREFIX}-*.md"))]


def case_see(case: Case, link: str) -> str:
    """What a `see:` line names for a link of a case's `See:` paragraph (ADR-32.2.7), each read with the package
    alone where the package holds the answer: an `examples` entry is its command's help, `tessr <command> -h`; a
    question of a case, or a case, is `tessr explain` of its Address; any other link its page (ADR-32.2.6)."""
    target, _, anchor = link.partition("#")
    shipped = posixpath.normpath(posixpath.join(CASES_DIRECTORY, target or case.file))
    folder, _, name = shipped.partition("/")
    if folder == EXAMPLES_DIRECTORY:
        entry = next((each for each in entries() if each.file == name), None)
        if entry is not None:
            return f"{entry.title} -h"
    if folder == CASES_DIRECTORY:
        held = next((each for each in cases() if each.file == name), None)
        if held is not None:
            number = _ANCHOR_NUMBER.match(anchor)
            return f"tessr explain {held.id}" + (f".{number.group(1)}" if number else "")
    return page(repository_path(f"{CASES_DIRECTORY}/{case.file}", link))


def _continued(text: str, indent: str = "") -> list[str]:
    """`text` wrapped at `WIDTH` after `indent`, a continued line indented two spaces further."""
    return textwrap.wrap(text, WIDTH, initial_indent=indent, subsequent_indent=indent + "  ", break_long_words=False,
                         break_on_hyphens=False)


def question_text(case: Case, question: Question) -> list[str]:
    """`tessr explain UC-<n>.<k>` (ADR-32.2.7): its Address and its title, its answer with each link written as its
    text, each item of its list, its command line indented two spaces, then one `see:` line per link, in order, a
    line two links name alike printed once (two examples of one command's entry are its one help)."""
    lines = [*_continued(f"{case.id}.{question.number} {question.title}"), *_wrapped(plain(question.answer)[0])]
    for item in question.items:
        lines += _continued(f"- {plain(item)[0]}")
    if question.command is not None:
        lines.append(f"  {question.command}")
    return lines + [f"see: {named}" for named in dict.fromkeys(case_see(case, link) for link in question.links)]


def case_text(case: Case) -> list[str]:
    """`tessr explain UC-<n>`: its id and its title, its opening paragraph, then each question as `tessr explain
    UC-<n>.<k>` prints it, a blank line between two."""
    lines = [*_continued(f"{case.id} {case.title}"), *(_wrapped(plain(case.opening)[0]) if case.opening else [])]
    for question in case.questions:
        lines += ["", *question_text(case, question)]
    return lines


def cases_text(every: list[Case]) -> list[str]:
    """`tessr explain cases`: each Entry's id and title in id order, and under it, indented two spaces, each of its
    questions, its Address then its title."""
    lines: list[str] = []
    for case in every:
        lines += _continued(f"{case.id} {case.title}")
        for question in case.questions:
            lines += _continued(f"{case.id}.{question.number} {question.title}", "  ")
    return lines


def explained_case(asked: str) -> str | TesseraError | None:
    """What `tessr explain` prints for `asked` when it names the cases (ADR-32.2.7): the word `cases`, or an Address of
    the cases Registry, the prefix compared without case; a refusal when that Address names no Entry or no question;
    None for any other word."""
    from ..foundation.slug import casefold  # here: a help reads no word, so it loads no Unicode table

    every = cases()
    if casefold(asked) == CASES:
        return "\n".join(cases_text(every)) + "\n"
    address = CASE_ADDRESS.match(asked)
    if address is None:
        return None
    case_id = f"{CASE_PREFIX}-{address.group(1)}"
    case = next((each for each in every if each.id == case_id), None)
    if case is not None and address.group(2) is None:
        return "\n".join(case_text(case)) + "\n"
    question = None if case is None else next(
        (each for each in case.questions if each.number == int(address.group(2))), None)
    if question is not None:
        return "\n".join(question_text(case, question)) + "\n"
    what = "case" if case is None else "question"
    refused = fail("E-EXPLAIN-UNKNOWN", "tessr explain", f'tessr explain holds no {what} "{asked}"',
                   "a case or a question tessr explain cases lists", f'"{asked}"', UNKNOWN_NEXT)
    suggested = f"tessr explain {case_id}" if case is not None else f"tessr explain {CASES}"
    return TesseraError(replace(refused.diagnostics[0], suggestions=(
        {"argument": asked, "address": suggested, "title": None, "why": COMMAND_SUGGESTION},)))


# -- tessr explain --------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Page:
    """A command's help page as `used by:` reads it: its title, `tessr` and the command's words, and the texts that
    may write a name, its help before `examples:` and its examples' expected outputs."""

    title: str
    texts: tuple[str, ...]


def _wrapped(text: str) -> list[str]:
    return textwrap.wrap(text, WIDTH, break_long_words=False, break_on_hyphens=False) or [""]


def _listed(label: str, items: list[str]) -> list[str]:
    """`<label> <items, comma-separated>`, wrapped at `WIDTH`, a continued line indented two spaces; nothing when there
    is no item."""
    if not items:
        return []
    return textwrap.wrap(f"{label} " + ", ".join(items), WIDTH, subsequent_indent="  ", break_long_words=False,
                         break_on_hyphens=False)


def word_text(word: Word, pages: Iterable[Page], every: tuple[Word, ...]) -> str:
    """What `tessr explain` prints for a declared word (ADR-32.2.7): its names, its meaning, the commands that use
    it, the names its meaning writes, and one `see:` line per link of its meaning."""
    shown, links = plain(word.meaning)
    lines = [word.name + (f" (also: {', '.join(word.aliases)})" if word.aliases else ""), *_wrapped(shown)]
    named = [tokens(name) for name in word.names]
    used = [each.title for each in pages
            if any(holds(tokens(text), name) for text in each.texts for name in named)]
    lines += _listed("used by:", used)
    own = set(word.names)
    lines += _listed("see also:", [name for name in written_names(shown, [name for other in every
                                                                          for name in other.names])
                                   if name not in own])
    lines += [f"see: {page(repository_path(WORDS_FILE, link))}" for link in links]
    return "\n".join(lines) + "\n"


def code_text(code: str) -> str:
    """What `tessr explain` prints for an error code: `<code>, exit <n>`, its meaning, and the guide's text that
    details it."""
    known = CATALOG[code]
    return "\n".join([f"{code}, exit {known.exit}", *_wrapped(known.meaning), f"see: {page(known.see)}"]) + "\n"


def index_text(every: tuple[Word, ...]) -> str:
    """`tessr explain` alone: every primary name in slug order, every code in code order, then each case Entry's id
    and title in id order."""
    from ..foundation.slug import slug  # here: a help reads no word, so it loads no Unicode table

    return "\n".join([*sorted((word.name for word in every), key=lambda name: (slug(name), name)),
                      *sorted(CATALOG), *(line for case in cases() for line in _continued(f"{case.id} {case.title}"))
                      ]) + "\n"


def unknown(asked: str, every: tuple[Word, ...], command: bool) -> TesseraError:
    """`E-EXPLAIN-UNKNOWN` for a word nothing defines, with at most five commands to run, in this order: the help of a
    command of that name; each name that holds the word; each name whose meaning writes it; each name within two edits
    of it; each group in slug order."""
    from ..foundation.slug import slug  # here: a help reads no word, so it loads no Unicode table
    from ..foundation.spelling import distance  # here: only a refusal counts edits

    def ordered(words: Iterable[Word]) -> list[str]:
        return sorted((word.name for word in words), key=lambda name: (slug(name), name))

    wanted = tokens(asked)
    suggested = [f"tessr help {asked}"] if command else []
    named = ordered(word for word in every if any(holds(tokens(name), wanted) for name in word.names))
    meant = ordered(word for word in every if holds(tokens(plain(word.meaning)[0]), wanted))
    near = ordered(word for word in every if any(distance(slug(asked), slug(name)) <= NEAR_EDITS for name in word.names))
    for name in [*named, *meant, *near]:
        quoted = f'tessr explain "{name}"' if " " in name else f"tessr explain {name}"
        if quoted not in suggested:
            suggested.append(quoted)
    refused = fail("E-EXPLAIN-UNKNOWN", "tessr explain", f'tessr explains no word or code "{asked}"',
                   "a word of tessr's output or an error code", f'"{asked}"', UNKNOWN_NEXT)
    return TesseraError(replace(refused.diagnostics[0], suggestions=tuple(
        {"argument": asked, "address": each, "title": None, "why": COMMAND_SUGGESTION}
        for each in suggested[:SUGGESTED])))
