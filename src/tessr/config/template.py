"""The file-name template of a registry form: one reversible declaration that parses an
existing file's locator into a number and renders the locator of a newly minted entry.

    template := part+
    part     := literal | field
    literal  := characters other than "{" and "}"; "{{" is a literal "{", "}}" a literal "}"
    field    := "{n}" | "{n:0" W "}" | "{title}" | "{PREFIX}"          W := one digit 1-9

`check` returns the first broken validation rule (T7, then T1 to T6); `parse_template` builds the
template of a valid declaration; `Template.bind` substitutes the prefix and compiles the parser.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from .. import quantity
from ..foundation.errors import is_utf8, literal
from ..foundation.numbers import number_of
from ..foundation.slug import DEFAULT_POLICY, DIGIT_PREFIX, all_digits, casefold, nfc, slug

DEFAULT_TEMPLATE = "{PREFIX}-{n}.md"
MARKDOWN_SUFFIX = ".md"
COMPONENT_MAX_BYTES = 255

NUMBERED = "numbered"
NOT_NUMBERED = "not-numbered"
REFUSED = "refused"

_FIELD = re.compile(r"\A(?:n|n:0([1-9])|title|PREFIX)\Z")
_PLACEHOLDER = "\0"
PORTABLE_TITLE = "x"
PORTABLE_PREFIX = "PREFIX"
DEVICE_NAMES = frozenset({"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$",
                          *(f"{port}{digit}" for port in ("COM", "LPT") for digit in "0123456789¹²³")})
_RESERVED_CHARACTERS = frozenset('<>:"|?*\\') | frozenset(map(chr, range(0x20)))
_ASCII_UPPER = str.maketrans("abcdefghijklmnopqrstuvwxyz", "ABCDEFGHIJKLMNOPQRSTUVWXYZ")


@dataclass(frozen=True)
class Field:
    """`kind` is `n`, `title` or `PREFIX`; `width` is W of `{n:0W}`, 0 for `{n}`."""

    kind: str
    width: int = 0


Part = str | Field


@dataclass(frozen=True)
class Broken:
    rule: str
    why: str


class TemplateError(ValueError):
    def __init__(self, broken: Broken):
        self.broken = broken
        super().__init__(f"{broken.rule}: {broken.why}")


def _tokenize(source: str) -> tuple[list[Part], Broken | None]:
    parts: list[Part] = []
    literal: list[str] = []
    index = 0
    while index < len(source):
        char = source[index]
        if source.startswith("{{", index) or source.startswith("}}", index):
            literal.append(char)
            index += 2
            continue
        if char == "}":
            return parts, Broken("T7", f'an unmatched "}}" at character {index + 1}')
        if char == "{":
            end = source.find("}", index)
            opened = source.find("{", index + 1)
            if end < 0 or 0 <= opened < end:
                return parts, Broken("T7", f'an unbalanced "{{" at character {index + 1}')
            body = source[index + 1:end]
            match = _FIELD.match(body)
            if match is None:
                return parts, Broken("T7", f"an unknown field {{{body}}}")
            if literal:
                parts.append("".join(literal))
                literal = []
            kind = "n" if body.startswith("n") else body
            parts.append(Field(kind, int(match.group(1)) if match.group(1) else 0))
            index = end + 1
            continue
        literal.append(char)
        index += 1
    if literal:
        parts.append("".join(literal))
    return parts, None


def _broken_rule(parts: list[Part]) -> Broken | None:
    fields = [part for part in parts if isinstance(part, Field)]
    numbers = [field for field in fields if field.kind == "n"]
    if len(numbers) != 1:
        return Broken("T1", f"{quantity(len(numbers), 'number field', 'number fields')}, where exactly one of {{n}} or "
                      "{n:0W} is required")
    for kind in ("title", "PREFIX"):
        count = sum(1 for field in fields if field.kind == kind)
        if count > 1:
            return Broken("T2", f"{quantity(count, f'{{{kind}}} field', f'{{{kind}}} fields')}, where at most one is "
                          "allowed")
    position = parts.index(numbers[0])
    neighbours = parts[position - 1:position] + parts[position + 1:position + 2]
    if any(isinstance(part, Field) and part.kind == "title" for part in neighbours):
        return Broken("T3", "the number field and {title} are adjacent, so nothing says where the digits end")
    title_at = next((index for index, part in enumerate(parts)
                     if isinstance(part, Field) and part.kind == "title"), None)
    if title_at is not None and title_at < position:
        between = parts[title_at + 1:position]
        if all(isinstance(part, str) and part.isascii() and part.isdigit() for part in between):
            return Broken("T3", "only digits separate {title} from the number field after it, so the title "
                                "can absorb the number's leading digits")
    after = parts[position + 1] if position + 1 < len(parts) else None
    if isinstance(after, str) and after[0].isascii() and after[0].isdigit():
        return Broken("T4", f'the literal after the number field begins with the digit "{after[0]}"')
    shape = "".join(part if isinstance(part, str) else _PLACEHOLDER for part in parts)
    if "\\" in shape:
        return Broken("T5", "a backslash, which is not a POSIX separator")
    if shape.startswith("/"):
        return Broken("T5", "a leading /, which makes the path absolute")
    components = shape.split("/")
    if any(component == "" for component in components):
        return Broken("T5", "an empty path component")
    if any(component in (".", "..") for component in components):
        return Broken("T5", "a `.` or `..` path component")
    for number in range(1, 10):
        rendered = "".join(part if isinstance(part, str) else _portable_field(part, number) for part in parts)
        why = unportable(rendered)
        if why is not None:
            return Broken("T5", f"the rendering {rendered} of number {number} with the title {PORTABLE_TITLE} is not "
                                f"a portable path: {why}")
    if not (isinstance(parts[-1], str) and parts[-1].endswith(MARKDOWN_SUFFIX)):
        return Broken("T6", f'the template does not end with the literal "{MARKDOWN_SUFFIX}"')
    return None


def _portable_field(field: Field, number: int) -> str:
    """A field as T5's portability rendering holds it: the number, the title `x`, and the prefix as `PREFIX`,
    since the format check reads the template without its registry (a prefix is checked where it renders)."""
    if field.kind == "n":
        return str(number).zfill(field.width)
    return PORTABLE_TITLE if field.kind == "title" else PORTABLE_PREFIX


def check(source: str) -> Broken | None:
    """The first rule `source` breaks (T7, T1, T2, T3, T4, T5, T6 in that order), or None."""
    if source == "":
        return Broken("T1", "an empty template, where exactly one number field is required")
    parts, broken = _tokenize(source)
    return broken if broken is not None else _broken_rule(parts)


def parse_template(source: str) -> "Template":
    broken = check(source)
    if broken is not None:
        raise TemplateError(broken)
    parts, _ = _tokenize(source)
    return Template(source, tuple(parts))


@dataclass(frozen=True)
class Outcome:
    """A locator's outcome under a bound template: `numbered` with its number, `not-numbered`, or
    `refused` with the digit string the template cannot own. `dated` marks a `not-numbered` locator whose number
    field would read a date lead (ADR-4.2), its `digits` the year the field would read."""

    kind: str
    number: int | None = None
    digits: str | None = None
    dated: bool = False

    @property
    def states_zero(self) -> bool:
        """Whether the name is refused for stating 0, its digits all `0` (ADR-4.2): an id's number is at least 1, so
        the file holds no number, whatever the template's padding."""
        return self.kind == REFUSED and self.digits is not None and self.digits.strip("0") == ""


YEAR_DIGITS = 4
YEAR_FIRST = 1900
YEAR_LAST = 2099
_DATE_MONTH = re.compile(r"-(?:0[1-9]|1[0-2])(?![0-9])")
"""What follows a date lead's year (ADR-4.2): `-` and a month 01 to 12 with no digit after it; the optional day of
`YYYY-MM-DD` is read by neither, since `YYYY-MM` is already a date lead."""


_DATE_IN_NAME = re.compile(r"(?<![0-9])(?:19|20)[0-9]{2}-(?:0[1-9]|1[0-2])(?:-(?:0[1-9]|[12][0-9]|3[01]))?(?![0-9])")
_FOLDER_DOCUMENTS = ("readme", "index")
"""The names, without their ending, of a file that stands for the folder that holds it."""


def number_in(prefixes: Iterable[str], locator: str) -> str | None:
    """The digits of the number that the name of the file at `locator` holds in any form (ADR-4.2, *The number a document
    bears*), None where it holds none: those after one of `prefixes`, in their order and in any case, where the prefix
    starts a word and at most one of `-`, `_`, `.` and a space follows it; else the first ones, unless a date written
    `2024-01-12` or `2024-01` opens the name. The ending of the name, a date so written, a number of 0 and a provisional
    id hold none; for a `README` or an `index` file, the name is its folder's."""
    folder, _, name = locator.rpartition("/")
    dot = name.rfind(".")
    stem = name[:dot] if dot > 0 else name
    if folder and stem.lower() in _FOLDER_DOCUMENTS:
        stem = folder.rpartition("/")[2]
    prefixes = tuple(prefixes)
    if re.match(rf"(?:{prefix_alternatives(prefixes)})-draft-[0-9a-f]{{6}}-[1-9][0-9]*(?![0-9])", stem, re.IGNORECASE):
        return None
    dated = _DATE_IN_NAME.match(stem) is not None
    stem = _DATE_IN_NAME.sub(" ", stem)
    found = next((match for prefix in prefixes if (match := re.search(
        rf"(?<![^\W_]){re.escape(prefix)}[-_. ]?([0-9]+)", stem, re.IGNORECASE)) is not None), None)
    if found is None and not dated:
        found = re.search("([0-9]+)", stem)
    return found[1] if found is not None and number_of(found[1]) else None


_DAY = re.compile(r"(?:19|20)[0-9]{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12][0-9]|3[01])")


def is_day(digits: str) -> bool:
    """Whether a digit run is a day written with no separator, `20240901` (ADR-26.2.21): a number, that a declaration takes
    only once its owner said so."""
    return _DAY.fullmatch(digits) is not None


def is_year(digits: str) -> bool:
    """Whether a digit run is a year: exactly four digits, reading 1900 to 2099 (UGD-2)."""
    return len(digits) == YEAR_DIGITS and YEAR_FIRST <= int(digits) <= YEAR_LAST


@dataclass(frozen=True)
class Template:
    source: str
    parts: tuple[Part, ...]

    @property
    def number_field(self) -> Field:
        return next(part for part in self.parts if isinstance(part, Field) and part.kind == "n")

    def render_number(self, number: int) -> str:
        return str(number).zfill(self.number_field.width)

    def bind(self, prefix: str, former: tuple[str, ...] = ()) -> "BoundTemplate":
        return BoundTemplate(self, prefix, former)


def prefix_alternatives(prefixes: Iterable[str]) -> str:
    """A regular expression matching any of `prefixes`, the longest first, so that no prefix shadows a longer one."""
    return "|".join(re.escape(prefix) for prefix in sorted(set(prefixes), key=lambda p: (-len(p), p)))


TITLE_FIELD_CAP = 60
"""The most characters, Unicode code points, a file name's `{title}` field holds where Tessera renders it from a title
(ADR-4.2): a new name stays far under the 260 characters a Windows path holds by default, and a cut title still reads
as a title."""


def title_field(text: str, policy: str = DEFAULT_POLICY) -> str:
    """`text`, a title's slug, as a file name's `{title}` field holds it (ADR-4.2): whole when it holds at most
    `TITLE_FIELD_CAP` characters; else its leading words that fit, a word being what stands between two `-`, or, where
    the first word alone is longer, that word's first `TITLE_FIELD_CAP` characters. A cut that leaves digits alone is
    written as an all-digit slug is, `DIGIT_PREFIX` first, within the cap. Only a name rendered from a title is cut: a
    heading's slug, a declared name's key and a `{title}` text carried over from an existing name stay whole."""
    if len(text) <= TITLE_FIELD_CAP:
        return text
    lead = text[:TITLE_FIELD_CAP]
    if text[TITLE_FIELD_CAP] != "-" and "-" in lead:
        lead = lead[:lead.rindex("-")]
    return DIGIT_PREFIX + lead[:TITLE_FIELD_CAP - 1] if all_digits(lead, policy) else lead


class BoundTemplate:
    """A template with `{PREFIX}` replaced by a registry's prefix: parse and render. A locator stating one of the
    registry's `former` prefixes parses as one stating its prefix (ADR-1.2), so a file a former prefix named stays
    bound; a locator renders under the prefix alone."""

    def __init__(self, template: Template, prefix: str, former: tuple[str, ...] = ()):
        self.template = template
        self.prefix = prefix
        self.former = former
        pieces = []
        for part in template.parts:
            if isinstance(part, str):
                pieces.append(re.escape(part))
            elif part.kind == "PREFIX":
                pieces.append(f"(?:{prefix_alternatives((prefix, *former))})")
            elif part.kind == "n":
                pieces.append("(?P<n>[0-9]+)")
            else:
                pieces.append("(?P<title>[^/]+)")
        self._regex = re.compile("".join(pieces))

    @property
    def source(self) -> str:
        return self.template.source

    @property
    def depth(self) -> int:
        """How many path components a locator the template names holds: one, then one more for each `/` it writes."""
        return 1 + sum(part.count("/") for part in self.template.parts if isinstance(part, str))

    def names_component(self, component: str) -> bool:
        """Whether the template's first path component, read as `parse` reads a name, under full case folding and NFC,
        matches `component`, one path component (ADR-5.2): how a storage with `candidates = "named"` tells whether
        another storage below it lies among the files it names (UGD-15, S3)."""
        pieces = []
        for part in self.template.parts:
            if isinstance(part, str):
                head, slash, _ = part.partition("/")
                pieces.append(re.escape(fold_key(head)))
                if slash:
                    break
            elif part.kind == "PREFIX":
                pieces.append(f"(?:{prefix_alternatives(fold_key(prefix) for prefix in (self.prefix, *self.former))})")
            elif part.kind == "n":
                pieces.append("[0-9]+")
            else:
                pieces.append("[^/]+")
        return re.fullmatch("".join(pieces), fold_key(component)) is not None

    def parse(self, locator: str) -> Outcome:
        """The locator's outcome. Where the number field would read a date lead, four digits reading 1900 to
        2099 then `-` and a month 01 to 12, the template does not number the name: `not-numbered`, `dated` (ADR-4.2),
        one reading for every template, declared or a candidate, so every reader agrees."""
        match = self._regex.fullmatch(locator)
        if match is None:
            return Outcome(NOT_NUMBERED)
        digits = match.group("n")
        if is_year(digits) and _DATE_MONTH.match(locator, match.end("n")) is not None:
            return Outcome(NOT_NUMBERED, None, digits, dated=True)
        number = number_of(digits)
        if number is None:
            return Outcome(NOT_NUMBERED)
        if number >= 1 and self.template.render_number(number) == digits:
            return Outcome(NUMBERED, number, digits)
        return Outcome(REFUSED, None, digits)

    def title_text(self, locator: str) -> str | None:
        """The text the `{title}` field holds in a locator the template parses; None without one."""
        match = self._regex.fullmatch(locator)
        if match is None or "title" not in match.groupdict():
            return None
        return match.group("title")

    def render_text(self, number: int, text: str) -> str:
        """The locator of `number` with `text` in the `{title}` field verbatim, never re-slugged."""
        return self._renderer(text)(number)

    def renderer(self, title: str, policy: str = DEFAULT_POLICY) -> Callable[[int], str]:
        """The locator of each number for `title`: everything but the number field is rendered once, the `{title}`
        field the title's slug cut to `TITLE_FIELD_CAP` characters (`title_field`)."""
        titled = any(isinstance(part, Field) and part.kind == "title" for part in self.template.parts)
        return self._renderer(title_field(slug(title, policy), policy) if titled else "")

    def _renderer(self, title_part: str) -> Callable[[int], str]:
        before: list[str] = []
        after: list[str] = []
        target = before
        for part in self.template.parts:
            if isinstance(part, str):
                target.append(part)
            elif part.kind == "PREFIX":
                target.append(self.prefix)
            elif part.kind == "title":
                target.append(title_part)
            else:
                target = after
        head, tail = "".join(before), "".join(after)
        render_number = self.template.render_number
        return lambda number: head + render_number(number) + tail

    def render(self, number: int, title: str, policy: str = DEFAULT_POLICY) -> str:
        return self.renderer(title, policy)(number)


LEAD_SPACES = " \t"
LEAD_SEPARATORS = "—–-:."
_ASCII_DIGITS = "0123456789"


def name_title(title: str, prefixes: tuple[str, ...], number: int) -> str:
    """The name title of a document for the number `number`: `title`, its root title heading's text on one
    line, less its id lead. The lead is one of `prefixes`, `-` and ASCII digits reading `number`, or those digits
    alone; then the end of the text; or spaces (U+0020, U+0009), possibly none, one separator among U+2014, U+2013,
    `-`, `:` and `.`, then the end or at least one space; or, after an id written with its prefix, at least one space
    alone. A prefix is followed by `-` in a lead, and none holds `-`, so at most one of `prefixes` opens it. Without
    such a lead the title is kept whole; an empty result is no title."""
    prefix = next((prefix for prefix in prefixes if title.startswith(prefix + "-")), None)
    prefixed = prefix is not None
    start = len(prefix) + 1 if prefix is not None else 0
    end = start
    while end < len(title) and title[end] in _ASCII_DIGITS:
        end += 1
    if end == start or number_of(title[start:end]) != number:
        return title
    after = after_lead(title[end:], prefixed)
    return title if after is None else after


def after_lead(rest: str, prefixed: bool) -> str | None:
    """The title after an id lead whose id ends where `rest` starts: empty at the end of the text; after
    spaces, possibly none, and one separator then the end or at least one space; or, after an id written with its
    prefix (`prefixed`), after at least one space alone. None when `rest` continues the id in another way."""
    if rest == "":
        return ""
    gap = len(rest) - len(rest.lstrip(LEAD_SPACES))
    if gap < len(rest) and rest[gap] in LEAD_SEPARATORS:
        after = rest[gap + 1:]
        if after == "" or after[0] in LEAD_SPACES:
            return after.lstrip(LEAD_SPACES)
    if prefixed and gap > 0:
        return rest[gap:]
    return None


def oversized_component(locator: str) -> str | None:
    """The first `/`-separated component of `locator` longer than 255 bytes in UTF-8, or None."""
    return next((part for part in locator.split("/") if len(part.encode("utf-8", "surrogateescape")) > COMPONENT_MAX_BYTES), None)


def unportable(path: str) -> str | None:
    """Why `path` is not a portable name (UGD-16.1), naming its first offending `/`-separated component, or None: a
    component holding `< > : " | ? *`, a backslash, a control character or a byte that is no UTF-8, ending with `.` or a
    space, or whose stem (its text before the first `.`, trailing spaces removed) is a Windows device name, ASCII case
    ignored."""
    for component in path.split("/"):
        if not is_utf8(component):
            return f"the component {literal(component)} holds a byte that is no UTF-8"
        reserved = next((char for char in component if char in _RESERVED_CHARACTERS), None)
        if reserved is not None:
            shown = f"U+{ord(reserved):04X}" if ord(reserved) < 0x20 else reserved
            return f"the component {literal(component)} holds {shown}, which Windows refuses in a name"
        if component.endswith((".", " ")):
            return (f"the component {literal(component)} ends with {literal(component[-1])}, which Windows drops "
                    "from a name")
        stem = component.split(".", 1)[0].rstrip(" ").translate(_ASCII_UPPER)
        if stem in DEVICE_NAMES:
            return f"the component {literal(component)} names the Windows device {stem}"
    return None


def fold_key(path: str) -> str:
    """What two paths share when a case-insensitive filesystem holds them as one: full case folding after NFC."""
    return casefold(nfc(path))


class Folded:
    """Paths grouped by `fold_key` (UGD-16.1), each folded once however many paths it is compared with: a check that
    compared every path's key with every other's folded each path once per comparison."""

    def __init__(self, paths: Iterable[str]):
        self._keys: dict[str, str] = {}
        self._by_key: dict[str, list[str]] = {}
        for path in paths:
            if path not in self._keys:
                self._keys[path] = fold_key(path)
            self._by_key.setdefault(self._keys[path], []).append(path)

    def matching(self, path: str) -> list[str]:
        """The paths, `path` included when held, equal to `path` under full case folding and NFC, in their order."""
        key = self._keys.get(path)
        return list(self._by_key.get(fold_key(path) if key is None else key, ()))

    def collisions(self, path: str) -> list[str]:
        """The paths, other than `path`, equal to it under full case folding and NFC (UGD-16.1)."""
        return [other for other in self.matching(path) if other != path]
