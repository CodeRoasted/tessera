"""The words `tessr` prints, read from the shipped declaring file of Tessera's Global registry,
`src/tessr/manual/words.md` (ADR-32.2.9), and what a word asked of `tessr explain` names (ADR-32.2.7): read by the
command line, which imports `foundation` alone, and by `brief`, which hands such a word over to `explain`; and the page
of Tessera's documents that a printed line names (ADR-32.2.6), for a `see:` line and a `next:` alike."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import cache

from .. import PACKAGE_DIRECTORY, product_version
from .errors import CATALOG

MANUAL = PACKAGE_DIRECTORY / "manual"
"""The package's one directory of shipped text (ADR-19.2)."""
WORDS_FILE = "words.md"
PUBLISHED_REPOSITORY = "https://github.com/CodeRoasted/tessera"
"""The published repository's address (ADR-32.2.6): a release build's `see:` line names its page there, at the build's
version tag; any other build's names its path."""
SOURCE_REPOSITORY = "in Tessera's source repository"
_LINK = re.compile(r"\[([^\]]*)\]\(([^)\s]*)\)")
_CODE_WORD = re.compile(r"^E-[A-Z0-9-]+$", re.IGNORECASE)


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


@dataclass(frozen=True)
class Word:
    """One row of the shipped words file: its primary name, its aliases and its meaning as the file writes it."""

    name: str
    aliases: tuple[str, ...]
    meaning: str

    @property
    def names(self) -> tuple[str, ...]:
        return (self.name, *self.aliases)


def _cells(line: str) -> list[str]:
    """The cells of a table row: split at each `|` no backslash escapes, the outer pipes dropped, each cell trimmed and
    `\\|` written `|`."""
    inner = line.strip()
    inner = inner[1:] if inner.startswith("|") else inner
    inner = inner[:-1] if inner.endswith("|") and not inner.endswith("\\|") else inner
    return [cell.strip().replace("\\|", "|") for cell in re.split(r"(?<!\\)\|", inner)]


def read_words(text: str) -> list[Word]:
    """The rows of the declaring table of `text`, the first table whose header holds `Name`, `Aliases` and `Meaning`,
    in file order; aliases are `,`-separated, as the Global registry reads them."""
    lines = text.split("\n")
    for at, line in enumerate(lines):
        if not line.startswith("|"):
            continue
        header = _cells(line)
        if not {"Name", "Aliases", "Meaning"} <= set(header):
            continue
        name, aliases, meaning = header.index("Name"), header.index("Aliases"), header.index("Meaning")
        found = []
        for row in lines[at + 2:]:
            if not row.startswith("|"):
                break
            cells = _cells(row)
            found.append(Word(cells[name], tuple(alias.strip() for alias in cells[aliases].split(",") if alias.strip()),
                              cells[meaning]))
        return found
    return []


@cache
def shipped_words() -> tuple[Word, ...]:
    path = MANUAL / WORDS_FILE
    return tuple(read_words(path.read_text("utf-8"))) if path.is_file() else ()


def plain(meaning: str) -> tuple[str, list[str]]:
    """A meaning as `tessr explain` prints it, each markdown link written as its text, and the links' targets in
    order."""
    links = [target for _, target in _LINK.findall(meaning)]
    return _LINK.sub(lambda found: found.group(1), meaning), links


def tokens(text: str) -> list[str]:
    """The slug's tokens of `text`, in order: the words a comparison by slug reads."""
    from .slug import words as slug_words  # here: a help reads no word, so it loads no Unicode table
    return [token for token, _, _ in slug_words(text)]


def holds(text: list[str], word: list[str]) -> bool:
    """Whether the tokens `word` stand together, in order, among the tokens `text`: a whole-word match by slug."""
    size = len(word)
    return size > 0 and any(text[at:at + size] == word for at in range(len(text) - size + 1))


def found(asked: str, every: tuple[Word, ...]) -> Word | str | None:
    """What `asked` names (ADR-32.2.7), in this order: an error code, compared without case; a name or an alias,
    compared by slug; the one name that holds it as a whole word, by slug. None when nothing, or several names, do."""
    if _CODE_WORD.match(asked) and asked.upper() in CATALOG:
        return asked.upper()
    from .slug import slug  # here: a help reads no word, so it loads no Unicode table
    wanted = slug(asked)
    exact = next((word for word in every if any(slug(name) == wanted for name in word.names)), None)
    if exact is not None:
        return exact
    held = [word for word in every if any(holds(tokens(name), tokens(asked)) for name in word.names)]
    return held[0] if len(held) == 1 else None
