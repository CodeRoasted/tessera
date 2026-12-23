"""How a Registry's ids are written and read (ADR-4.2, ADR-7.2; RUL-199.7, RUL-203, RUL-210).

Inside Tessera an Address holds its number: `<PREFIX>-<n>`, no padding, whatever a Registry declares. `IdForm` is what
the Registry declares, `id_width`, `id_separator` and `cite_separator`, and `Forms` writes every id of an answer in it
where the answer leaves the engine (`Forms.answer`), the one place that does. A text quoted from a document is left as
its writer wrote it: a field that holds one, by its name (`QUOTED`), and a token a message quotes, which its producer
marks (`Forms.kept`).

A repository that declares none of the three has no form here: its patterns, its records and its answers are those of a
build without them."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Collection, Mapping

from ..foundation.gitio import remembered
from ..foundation.scope import SCOPE

DASH, JOINED, SPACE = "-", "", " "
"""The separators a token may hold between its prefix and its number: the first two are also those Tessera writes."""
WRITTEN, EITHER, SPACED = "written", "either", "space"
"""The values of `cite_separator`."""
DRAFT = r"draft-[0-9a-f]{6}-[1-9][0-9]*"


@dataclass(frozen=True)
class IdForm:
    """The three keys of one Registry: the digits its ids are padded to (0 for none), the separator Tessera writes, and
    which tokens it reads beside that form."""

    width: int = 0
    separator: str = DASH
    cited: str = WRITTEN

    def write(self, prefix: str, number: int | str) -> str:
        """The id of `number`, as Tessera writes it: a number longer than the width whole."""
        return f"{prefix}{self.separator}{str(number).zfill(self.width)}"

    def address(self, text: str) -> str:
        """`text`, an Address, as Tessera writes it: a Provisional id as it is, and any segment."""
        read = split(text)
        return text if read is None else self.write(read[0], read[3]) + read[4]

    def reads(self, separator: str) -> bool:
        """Whether a token written with `separator` is one of the Registry's."""
        return separator == self.separator or self.cited == (SPACED if separator == SPACE else EITHER)

    def takes(self, separator: str, digits: str) -> bool:
        """Whether the Registry reads a token of `separator` and `digits`: without a separator at exactly the digits
        Tessera writes, else whatever its leading zeros (the cite policy `strict` is refused beside these keys)."""
        return self.reads(separator) and (separator != JOINED or digits == digits.lstrip("0").zfill(self.width))

    def exact(self) -> str:
        """The pattern of the digits Tessera writes: the declared width, or more with no leading zero."""
        if not self.width:
            return "[1-9][0-9]*"
        return rf"(?:(?=[0-9]*[1-9])[0-9]{{{self.width}}}(?![0-9])|[1-9][0-9]{{{self.width},}})"

    def token(self, alternatives: str) -> str:
        """The pattern of a token's head in one of the prefixes `alternatives`: a Provisional id keeps its dashes."""
        read = [f"-{DRAFT}"]
        if self.reads(DASH):
            read.append("-0*[1-9][0-9]*")
        if self.reads(SPACE):
            read.append(" 0*[1-9][0-9]*")
        if self.reads(JOINED):
            read.append(self.exact())
        return f"(?:{alternatives})(?:{'|'.join(read)})"

    def rows(self, alternatives: str) -> str:
        """The pattern of the id a row states: the token's, but for the space, which no id is written with."""
        read = (["-0*[1-9][0-9]*"] if self.reads(DASH) else []) + ([self.exact()] if self.reads(JOINED) else [])
        return f"(?:{alternatives})(?:{'|'.join(read)})"


PLAIN = IdForm()
"""The form of a Registry that declares none of the keys."""

HEAD = re.compile(r"\A(?:([A-Z][A-Z0-9]{0,7})([- ])|([A-Z](?:[A-Z0-9]{0,6}[A-Z])?))(0*)([1-9][0-9]*)(?=[.]|\Z)")
"""A token's head: its prefix, its separator, the leading zeros of its number, and the number. A prefix read without a
separator ends in a letter (rule S17), so its number is every digit after it."""


def split(token: str) -> tuple[str, str, str, str, str] | None:
    """The prefix, the separator, the leading zeros, the number and the segments, their dot kept, of a token as written;
    None for a Provisional id and for any text that opens with no id."""
    match = HEAD.match(token)
    if match is None:
        return None
    dashed, separator, joined, zeros, number = match.groups()
    return dashed or joined, separator or JOINED, zeros, number, token[match.end():]


QUOTED = frozenset(("text", "title", "span", "written", "old", "new", "token", "diff", "path", "file_name", "heading",
                    "syntax", "table_header", "description", "value", "fields", "target", "resolved_path", "destination",
                    "followed_from", "recorded_as", "worktree_differs", "untracked_judged", "files",
                    "name", "names", "aliases", "registry_title", "reason", "excerpt", "columns", "column", "template",
                    "line_text", "snippet", "digest", "engine_version"))
"""The fields whose value is a text of a document, a path or a name, never an id Tessera writes."""
KEEP = "\ufdd0"
"""Before an id a message quotes as its writer wrote it: a noncharacter, taken out where the answer leaves."""


@dataclass(frozen=True)
class Forms:
    """The forms that differ from `PLAIN`: this repository's, by prefix, a former one included, and each foreign Scope's
    the request read."""

    own: dict[str, IdForm] = field(default_factory=dict)
    scopes: dict[str, Mapping[str, IdForm]] = field(default_factory=dict)

    def __bool__(self) -> bool:
        return bool(self.own) or any(self.scopes.values())

    def kept(self, token: str) -> str:
        """`token`, an id with a dash, marked so that no answer writes it in another form."""
        return KEEP + token if self else token

    def _pattern(self) -> re.Pattern[str]:
        """An id with a dash, its scope before it: none inside a path or a file's name."""
        prefixes = {*self.own, *(prefix for forms in self.scopes.values() for prefix in forms)}
        listed = "|".join(sorted(map(re.escape, prefixes), key=lambda prefix: (-len(prefix), prefix)))
        return re.compile(rf"(?<![A-Za-z0-9_/-])({KEEP})?(?:({SCOPE})::)?({listed})-([1-9][0-9]*)(?![A-Za-z0-9_-])"
                          r"(\.md(?![A-Za-z0-9_-]))?")

    def answer(self, value: dict[str, Any]) -> dict[str, Any]:
        """`value`, an answer built with Addresses, each id of it in its Registry's form."""
        pattern = self._pattern()

        def written(match: re.Match[str]) -> str:
            kept, scope, prefix, number, name = match.groups()
            form = (self.own if scope is None else self.scopes.get(scope, {})).get(prefix)
            if kept or form is None or name and form.separator == DASH:
                return match.group(0).removeprefix(KEEP)
            return (f"{scope}::" if scope else "") + form.write(prefix, number) + (name or "")

        def rendered(item: Any) -> Any:
            if isinstance(item, str):
                return pattern.sub(written, item).replace(KEEP, "") if "-" in item or KEEP in item else item
            if isinstance(item, list):
                return [rendered(each) for each in item]
            if isinstance(item, dict):
                return {key: each if key in QUOTED and not isinstance(each, dict) else rendered(each)
                        for key, each in item.items()}
            return item

        return rendered(value)

    def text(self, value: str) -> str:
        """The ids of one text Tessera composes itself, a file it writes, in their form."""
        return self.answer({"": value})[""] if self else value


SPOKEN = ("id forms",)
"""What a request remembers its answer's forms by (`gitio.remembered`)."""


def spoken() -> Forms:
    """The forms the answer of the request running is written in: each configuration it reads adds its own."""
    return remembered(SPOKEN, Forms)


def forms_of(forms: Mapping[str, IdForm]) -> dict[str, IdForm]:
    """`forms` less those that declare nothing."""
    return {prefix: form for prefix, form in forms.items() if form != PLAIN}


def token_heads(prefixes: Collection[str], forms: Mapping[str, IdForm]) -> list[str]:
    """The patterns of the tokens of the `prefixes` that declare a form, those of one form together."""
    groups: dict[IdForm, list[str]] = {}
    for prefix in prefixes:
        if prefix in forms:
            groups.setdefault(forms[prefix], []).append(prefix)
    return [form.token("|".join(sorted(map(re.escape, held), key=lambda prefix: (-len(prefix), prefix))))
            for form, held in groups.items()]
