"""The first answer of `tessr init` (ADR-draft-77aa66-1): what the file names of a tree show (`survey`), and the one answer they
and the documents' titles and links give (`judge`): yes, no, or a choice left to the owner, with the fact and the counts
that decided it. Three bars, each written once here, and no other. Pure: the names, titles and links are given."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from typing import Any

from .. import quantity
from ..foundation.errors import TesseraError, fail
from . import detect, template
from .config import ROOT
from .declare import (NUMBERED_LEAST, Folder, Linked, Read, link_tokens, name_states, recognised)

PROOFS_LEAST = 3
"""The documents titled with their number, or linked by it, that show a folder's numbers to be its documents' own."""
RANGE_SHARE = 2
"""One number in two of a folder's range is used, at least; and one numbered document in two that cannot be read is a no."""
TREE_SHARE = 10
"""One document in ten is numbered, at least; and one repeat in ten documents read is a no."""

DOCUMENT = re.compile(r"(.+)(\.(?:md|markdown|rst|adoc|asciidoc|org|txt))\Z")
"""A document's file name: its stem and its ending (section 2.1)."""
UNHELD = detect.UNHELD
"""The formats whose numbered files a declaration refuses while no Registry may hold them (section 2.7)."""
FOLDER_NAMED = frozenset({"readme", "index", "spec"})
"""The stems that leave a document its folder's name."""
PAGES = (("index.md",), ("_index.md",))
"""The whole of a folder that is one page, whatever the folder's name."""
DATE = re.compile(r"(?<![0-9])(?:19|20)[0-9]{2}-(?:0[1-9]|1[0-2])(?![0-9])")
"""A date anywhere in a name: a year and a month, with a day or none."""

YES, NO, CHOOSE = "yes", "no", "choose"
FEW, FORMAT, NAME, REPEAT = "few", "format", "name", "repeat"
RANGE, OWN, PREFIX, FOLDERS = "range", "own", "prefix", "folders"

DOORS = {
    "adr": ("  adr     begin decision records in docs/adr: each gets a number that no other branch can take",),
    "links": ("  links   refuse a commit that adds a dead relative link or a merge conflict to a .md file, and number "
              "nothing.",
              "          A link that starts with / is judged as a path of the repository. A file that holds a dead link "
              "today is kept",
              "          as debt: its dead links are counted and never refuse a commit.")}
"""What each word that the question of a no takes offers (section 2.3), by the word."""
NOTHING, ADR, LINKS = "nothing", "adr", "links"
ADR_PREFIX = "ADR"
RECORDS = frozenset({ADR, "decisions"})
"""The keys of the recognised folders that hold decision records."""
STATES_ADR = re.compile(r"ADR[-_ ]?[0-9]", re.IGNORECASE)
"""The start of a name that states the prefix of decision records."""


def doors(offered: tuple[str, ...]) -> tuple[str, ...]:
    """The lines before the question, for the words `offered`."""
    if not offered:
        return ()
    head = "Two parts of tessr work" if len(offered) > 1 else "One part of tessr works"
    return (f"{head} here all the same:", *(line for word in offered for line in DOORS[word]))


def question(offered: tuple[str, ...]) -> str:
    words = "".join(f"{word}, " for word in offered)
    return f"Type {words}{'or ' if offered else ''}a folder to declare; Enter writes nothing [nothing]"


def doors_next(offered: tuple[str, ...]) -> str:
    """The `next:` of a no and of a choice: the written form of each answer. That of `links` is an option, which no folder
    can take the place of."""
    begin = "to begin decision records: mkdir -p docs/adr && tessr setup declare docs/adr; " if ADR in offered else ""
    return (f"{begin}to check links alone: tessr init --links; to declare a folder, with a prefix such as ADR: tessr setup "
            "declare <folder> --prefix <PREFIX>")


def document_name(path: str) -> tuple[str, str] | None:
    """The name and the ending of the document at `path`, None for a path that is no document or that a dot hides: the
    file's stem, or its folder's name when the stem is one of `FOLDER_NAMED`."""
    folder, _, file = path.rpartition("/")
    match = DOCUMENT.match(file)
    if match is None or path.startswith(".") or "/." in path:
        return None
    stem, ending = match.groups()
    return (folder.rpartition("/")[2] if stem.lower() in FOLDER_NAMED and folder else stem), ending


def is_numbered(name: str) -> bool:
    """Whether a document's name holds a digit and no date."""
    return re.search(r"[0-9]", name) is not None and DATE.search(name) is None


@dataclass(frozen=True)
class Survey:
    """What the names of a tree show (section 2.1): its files, `paths`; its documents counted; the numbered ones, each path; those among them
    in a format not held, and those in a format held whose name no template reads; each folder of Markdown documents, its
    documents read with it (`Folder.read`); and each folder of a recognised name that holds one page."""

    paths: tuple[str, ...]
    documents: int
    numbered: tuple[str, ...]
    format: tuple[str, ...]
    name: tuple[str, ...]
    folders: tuple[Folder, ...]
    pages: tuple[str, ...]
    named: tuple[str, ...]
    """The documents named like a recognised folder, such as `docs/roadmap.md` (ADR-26.2.26.3)."""
    beside: dict[str, int]
    """For each folder of a recognised name, how many documents of any format it holds directly but its `README.md`."""

    def unnumbered(self) -> list[tuple[str, int]]:
        """Each recognised folder whose documents beside its `README.md` show no number, with their count: no yes."""
        read = {found.path for found in self.folders if found.read}
        return [(path, count) for path, count in self.beside.items() if count and path not in read]

    @property
    def records(self) -> bool:
        """Whether the names show decision records already, numbered or not (section 2.3)."""
        keys = {path: recognised(path)[0] for path in self.beside}
        held = {found.path for found in self.folders if found.read} | {path for path, count in self.beside.items() if count}
        return any(key in RECORDS and path in held for path, key in keys.items()) or any(
            STATES_ADR.match(document_name(path)[0]) for path in self.numbered)

    @property
    def roots(self) -> set[str]:
        """The folders of the root, each a word that names it and no part of tessr."""
        return {path.partition("/")[0] for path in self.paths if "/" in path}

    @property
    def read(self) -> int:
        return sum(len(found.read) for found in self.folders)

    @property
    def numbers(self) -> int:
        """The distinct numbers of the documents read, each with the text before it."""
        return len({(item.lead, item.number) for found in self.folders for item in found.read})

    @property
    def held(self) -> list[Folder]:
        """The numbered folders: two documents read or more, with two numbers or more."""
        return [found for found in self.folders if numbered_folder(found)]

    @property
    def opens(self) -> bool:
        """Whether a yes is possible, so that the documents are read."""
        return bool(self.held or self.named or any(found.recognised is not None for found in self.folders))


def numbered_folder(found: Folder) -> bool:
    return len(found.read) >= NUMBERED_LEAST and len({item.number for item in found.read}) >= 2


def _bytes(path: str) -> bytes:
    return path.encode("utf-8", "surrogateescape")


def survey(paths: Iterable[str]) -> Survey:
    """What the names of the tracked files `paths` show. No file is read."""
    paths = tuple(sorted(paths, key=_bytes))
    documents = 0
    numbered: list[str] = []
    formats: list[str] = []
    held: dict[str, list[str]] = {}
    wanted: dict[str, list[tuple[str, str]]] = {}
    named: list[str] = []
    directly: dict[str, list[str]] = {}
    for path in paths:
        found = document_name(path)
        if found is None:
            continue
        documents += 1
        name, ending = found
        folder, _, file = path.rpartition("/")
        directly.setdefault(folder, []).append(file)
        holds = ending in template.ENDINGS
        if holds:
            held.setdefault(folder, []).append(file)
            if recognised(file[:-len(ending)]) is not None:
                named.append(path)
        if not is_numbered(name):
            continue
        numbered.append(path)
        if not holds:
            formats.append(path)
            continue
        storage, locator = (folder.rpartition("/")[0], f"{folder.rpartition('/')[2]}/{file}") if file == "README.md" \
            else (folder, file)
        wanted.setdefault(storage, []).append((path, locator))
    read: dict[str, list[Read]] = {}
    unread: list[str] = []
    for storage, items in wanted.items():
        text = detect.shared_text([locator for _, locator in items])
        sources = detect.text_candidates(text, [locator for _, locator in items]) if text is not None else []
        shared = [template.parse_template(source).bind("") for source in sources]
        for path, locator in items:
            found_number = name_states(locator) or next(
                (Read(locator, outcome.number, text, None) for bound in shared for outcome in (bound.parse(locator),)
                 if outcome.kind == template.NUMBERED), None)
            if found_number is None:
                unread.append(path)
            else:
                read.setdefault(storage, []).append(found_number)
    folders, pages = [], []
    for path in sorted({*held, *read}, key=_bytes):
        files, items = tuple(held.get(path, ())), tuple(read.get(path, ()))
        known = recognised(path) if path else None
        if known is not None and not items and files in PAGES:
            pages.append(f"{path} has a name tessr knows and holds one page, {files[0]}")
            known = None
        prefixes = {item.prefix for item in items}
        prefix = prefixes.pop() if len(prefixes) == 1 else None
        folders.append(Folder(path, len(files), len(items), prefix, known, files, items))
    beside = {path: sum(1 for file in files if file != "README.md") for path, files in sorted(
        directly.items(), key=lambda item: _bytes(item[0])) if path and recognised(path) is not None
        and tuple(files) not in PAGES}
    return Survey(paths, documents, tuple(numbered), tuple(formats), tuple(sorted(unread, key=_bytes)), tuple(folders), tuple(pages),
                  tuple(named), beside)


@dataclass(frozen=True)
class Points:
    """What a folder shows of the three points of a yes (section 2.2): its prefix, None when nothing gives one; the
    documents `titled` with their number and those `linked` by it, None each when no document was read; the distinct numbers
    `used`, the `lowest` and the `highest`, None for none; and whether its name is known."""

    found: Folder
    prefix: str | None
    titled: int | None
    linked: int | None
    disagree: str | None = None
    """Why links that give a prefix give none here (`declare.PrefixReading.disagree`)."""

    @property
    def numbers(self) -> set[int]:
        return {item.number for item in self.found.read}

    @property
    def span(self) -> tuple[int, int] | None:
        return (min(self.numbers), max(self.numbers)) if self.numbers else None

    @property
    def ranged(self) -> bool:
        return self.span is None or RANGE_SHARE * len(self.numbers) >= self.span[1] - self.span[0] + 1

    @property
    def own(self) -> bool:
        return self.found.recognised is not None or max(self.titled or 0, self.linked or 0) >= PROOFS_LEAST

    @property
    def lacks(self) -> list[str]:
        """The points that fail, in the order their lines print."""
        return [fact for fact, holds in ((RANGE, self.ranged), (OWN, self.own), (PREFIX, self.prefix is not None))
                if not holds]

    def used(self, verb: str) -> str:
        lowest, highest = self.span
        return f"{len(self.numbers)} of the {highest - lowest + 1} numbers from {lowest} to {highest} {verb}"

    def proofs(self) -> str:
        """The counts of the second point where it fails. A folder whose documents were not read holds fewer than three, and
        says that count alone."""
        if self.titled is None:
            return f"{quantity(len(self.found.read), 'numbered document', 'numbered documents')} ({PROOFS_LEAST} are " \
                   "needed, titled with their number or linked by it)"
        return f"{self.titled} titled with their number, {self.linked} linked by it ({PROOFS_LEAST} are needed)"

    def lack(self, fact: str) -> str:
        """The clause on the point `fact`, as `nearest:` holds it."""
        if fact == RANGE:
            return self.used("are used (half is needed)")
        if fact == OWN:
            return self.proofs()
        if self.disagree is not None:
            return f"links disagree on their prefix: {self.disagree}"
        return "no folder name, file name or link gives their prefix" if self.titled is not None else \
            "no folder name or file name gives their prefix"

    def lines(self) -> list[str]:
        """One line for each point that fails (section 2.4)."""
        out = []
        for fact in self.lacks:
            line = f"  {self.lack(fact)}"
            if fact == RANGE:
                line += (". Numbers so far apart are most often given elsewhere, by an issue or a pull request. tessr mint "
                         f"would give {self.span[1] + 1}, and that source may give it to another document")
            elif fact == OWN:
                line += ": nothing shows that these numbers are the documents' own"
            out.append(line + ".")
        return out

    def fits(self) -> str:
        """The first line of a yes for this folder."""
        known = "a folder name tessr knows" if self.found.recognised is not None else None
        where = shown(self.found.path)
        if not self.found.read:
            return f"tessr fits {where}: {known}, and no numbered document yet."
        linked = f"{self.linked} linked by it" + (f" as {self.prefix}" if self.prefix is not None else "")
        proofs = [*([known] if known else []), *([f"{self.titled} titled with their number"] if self.titled else []),
                  *([linked] if self.linked else [])]
        enough = f" ({PROOFS_LEAST} are enough)" if max(self.titled or 0, self.linked or 0) >= PROOFS_LEAST else ""
        return (f"tessr fits {where}: {quantity(len(self.found.read), 'numbered document', 'numbered documents')}; "
                f"{', '.join(proofs)}{enough}; {self.used('used (half is enough)')}.")


def shown(path: str) -> str:
    return path if path not in ("", ROOT) else "the repository root"


def _titled(title: str | None, item: Read, prefix: str | None) -> bool:
    """Whether a root title opens with the number `item` states: bare, or after the folder's prefix or the text before
    it in the name, in any case; after any prefix where the folder has none."""
    if title is None:
        return False
    before = [re.escape(lead.strip("-_ ")) for lead in (prefix or "", item.lead) if lead.strip("-_ ")]
    leads = "|".join([*(f"(?i:{lead})" for lead in before), *(["[A-Z][A-Z0-9]{0,7}"] if prefix is None else [])])
    lead = rf"(?:(?:{leads})[-_ ]?)?" if leads else ""
    return re.match(rf"\s*{lead}#?0*{item.number}(?=\Z|[\s:),\]–—-]|\.(?![0-9]))", title) is not None


def points(found: Folder, prefix: str | None, titles: Callable[[Folder], list[tuple[str, str | None]]] | None,
           links: dict[str, list[Linked]], disagree: str | None = None) -> Points:
    """What `found` shows, `prefix` the one its file names state or its links bind, None for neither; `titles`, the reader
    of its documents' root titles, None when no document is read; `links`, each link of the documents by its target. A document is linked by its number when a link to it from another file holds
    the number under the prefix, or under any when the folder has none."""
    known = prefix or (found.recognised[1] if found.recognised is not None else None)
    if titles is None:
        return Points(found, known, None, None)
    by_path = {found.file(item.locator): item for item in found.read}
    linked = sum(1 for path, item in by_path.items() if any(
        item.number in numbers and known in (None, token)
        for link in links.get(path, ()) if link.path != path for token, numbers in link_tokens(link.text).items()))
    read = dict(titles(replace(found, files=tuple(item.locator for item in found.read)))) if found.read else {}
    titled = sum(1 for item in found.read if _titled(read.get(item.locator), item, known))
    return Points(found, known, titled, linked, disagree)


@dataclass(frozen=True)
class Verdict:
    """The one answer (section 2.1): `lines`, what the terminal prints before its question; `passing`, the points of
    each folder a yes declares; and `offered`, the words that the one question of any other answer takes beside a folder."""

    answer: str
    fact: str | None
    folder: str | None
    counts: dict[str, int | None]
    lines: tuple[str, ...]
    passing: tuple[Points, ...] = ()
    offered: tuple[str, ...] = ()

    def to_json(self) -> dict[str, Any]:
        return {"answer": self.answer, "fact": self.fact, "folder": self.folder, "counts": self.counts,
                "lines": list(self.lines)}


def largest(seen: Survey) -> Folder | None:
    """The folder that `nearest:` names, and a choice: the numbered folder with the most documents read, the first in byte
    order on a tie; else, for a choice alone, the folder with the most; None when no document is read."""
    held = seen.held or [found for found in seen.folders if found.read]
    return max(held, key=lambda found: len(found.read), default=None)


def _formats(paths: Iterable[str]) -> str:
    endings = sorted({path[path.rindex("."):] for path in paths})
    return " or ".join(endings)


def _no(seen: Survey) -> tuple[str, str] | None:
    """The first of the four facts of a no that holds (section 2.3), and its words; None when none does."""
    numbered, documents = len(seen.numbered), seen.documents
    if not numbered or TREE_SHARE * numbered < documents:
        return FEW, f"{numbered} of {documents} have a number in their names (one in ten is needed)."
    if RANGE_SHARE * len(seen.format) >= numbered:
        several = "formats" if " or " in _formats(seen.format) else "a format"
        return FORMAT, (f"{quantity(len(seen.format), 'numbered file', 'numbered files')} ending in "
                        f"{_formats(seen.format)}, {several} tessr does not read as documents ({seen.format[0]} …), of "
                        f"{numbered} numbered (half is too many).")
    if RANGE_SHARE * len(seen.name) >= numbered:
        return NAME, (f"{len(seen.name)} of {numbered} numbered names have a form tessr cannot read ({seen.name[0]} …; half is "
                      "too many).")
    repeats = seen.read - seen.numbers
    if repeats and TREE_SHARE * repeats >= seen.read:
        return REPEAT, (f"{seen.read} numbered documents share {seen.numbers} numbers, so a number does not name one "
                        "document (one repeat in ten is too many).")
    return None


def passing(seen: Survey, every: list[Points]) -> list[Points]:
    """The folders of `every` that pass the three points, that hold no document without one read, and that a declaration
    would not refuse for their format."""
    unnumbered = {path for path, _ in seen.unnumbered()}
    return [item for item in every if not item.lacks and (numbered_folder(item.found) or item.found.recognised is not None)
            and item.found.path not in unnumbered and (item.found.read or format_refusal(item.found.path, seen.paths) is None)]


def judge(seen: Survey, every: list[Points], singles: list[tuple[str, str]], linked_adr: bool = False) -> Verdict:
    """The one answer for the tree `seen`: `every`, the points of each folder that is numbered or recognised, and of the
    `largest`; `singles`, each document of its own that passes (ADR-26.2.26.3), with its line; `linked_adr`, whether links give a
    folder the prefix of decision records."""
    fitting = passing(seen, every)
    most = largest(seen)
    about = next((item for item in every if item.found is most), None)
    unnumbered = tuple(f"  {path} has a name tessr knows and holds {quantity(count, 'document', 'documents')}, none numbered "
                       "in a way tessr reads" for path, count in seen.unnumbered())
    pages = (*(f"  {page}" for page in seen.pages), *unnumbered)
    offered = tuple(word for word, taken in ((ADR, seen.records or linked_adr), (LINKS, False))
                    if not taken and word not in seen.roots)
    if fitting or singles:
        lines = sorted([*((item.found.path or ROOT, item.fits()) for item in fitting), *singles],
                       key=lambda pair: _bytes(pair[0]))
        first = lines[0][0]
        named = next((item for item in fitting if (item.found.path or ROOT) == first), None)
        return Verdict(YES, None, first, _counts(seen, named), (*(line for _, line in lines), *unnumbered),
                       tuple(fitting))
    no = _no(seen)
    if no is None:
        lines = [f"tessr can hold {shown(about.found.path)}, and Enter does not declare it:", *about.lines()]
        if len(about.found.read) < seen.read:
            lines.append(f"  it holds {len(about.found.read)} of the {seen.read} numbered documents read. A registry holds one "
                         "folder: tessr would call every other number unknown.")
        return Verdict(CHOOSE, next(iter(about.lacks), FOLDERS), about.found.path or ROOT, _counts(seen, about),
                       (*lines, *pages, *doors(offered)), offered=offered)
    fact, words = no
    nearest = about if about is not None and numbered_folder(about.found) else None
    near = "none" if nearest is None else (f"{shown(nearest.found.path)}, {len(nearest.found.read)} numbered documents: "
                                           + "; ".join(nearest.lack(item) for item in nearest.lacks))
    return Verdict(NO, fact, None if nearest is None else nearest.found.path or ROOT, _counts(seen, nearest),
                   (f"tessr is not for these documents as they stand: {words}", f"  nearest: {near}", *pages,
                    "  not read: the inside of a data file or of a table, so not a number that stands there",
                    *doors(offered)), offered=offered)


def _counts(seen: Survey, about: Points | None) -> dict[str, int | None]:
    lowest, highest = about.span if about is not None and about.span is not None else (None, None)
    return {"documents": seen.documents, "numbered": len(seen.numbered), "format": len(seen.format),
            "name": len(seen.name), "read": seen.read, "numbers": seen.numbers,
            "held": len(about.found.read) if about is not None else None,
            "used": len(about.numbers) if about is not None else None, "lowest": lowest, "highest": highest,
            "titled": about.titled if about is not None else None, "linked": about.linked if about is not None else None}


def format_refusal(folder: str, paths: Iterable[str]) -> TesseraError | None:
    """`E-DECLARE-FORMAT` for `folder` (section 2.7), read among the files `paths` of the tree: two numbered files or more in
    a format no Registry may hold, itself or in folders named by a number, and no document of a format held but its
    `README.md`; None otherwise."""
    root = folder in ("", ROOT)
    counted: dict[str, int] = {}
    first = None
    for path in sorted(paths, key=_bytes):
        rest = path if root else path[len(folder) + 1:] if path.startswith(folder + "/") else None
        if rest is None or rest.startswith(".") or "/." in rest:
            continue
        above, _, file = rest.rpartition("/")
        stem, dot, tail = file.rpartition(".")
        if dot + tail in template.ENDINGS:
            if rest != "README.md":
                return None
            continue
        name = above if above and stem.lower() in FOLDER_NAMED else stem
        if dot + tail in UNHELD and is_numbered(name) and (not above or "/" not in above and is_numbered(above)):
            counted[dot + tail] = counted.get(dot + tail, 0) + 1
            first = first or rest
    if sum(counted.values()) < NUMBERED_LEAST:
        return None
    held = " or ".join(template.ENDINGS)
    found = " and ".join(f"{count} ending in {ending}" for ending, count in counted.items())
    return fail("E-DECLARE-FORMAT", folder or ROOT, "the folder's numbered files are in a format tessr does not read as "
                "documents", f"numbered files ending in {held}", f"{found} ({first} …)",
                f"if they are the documents to number, give them a name ending in {held}; if not, name the folder that holds "
                "them: tessr setup declare <folder> --prefix <PREFIX>")
