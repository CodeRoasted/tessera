"""Rule S3 as an exact question (UGD-15.8): the paths a storage can hold, read from the configuration alone, and a
shortest path that two storages can both hold.

A storage is a set of patterns, each a sequence of steps over the characters of a repository path, compared under full
case folding and NFC (UGD-16.1): its storage path, then, under `candidates = "all"`, any `.md` path below it; under
`"named"`, the paths its template names, the mark `**/` any folders, `{title}` any text without `/`, and the number field
any digits, since a name whose digits are not written the template's way is a candidate too, refused `E-FORM-NAME`; and
each path `include` lists. The search walks both patterns at once, so it answers for every path, whatever its length:
it stops once no new pair of places in the two patterns is left. A name the date rule of ADR-4.2 sets aside is read as a
name, so two storages that share dated names alone are refused."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from ..foundation.slug import casefold, nfc
from .template import MARKDOWN_SUFFIX, parse_template

ROOT = "."


@dataclass(frozen=True)
class Literal:
    """One folded character, and how the configuration writes it: empty for a character that folding added."""

    char: str
    written: str


@dataclass(frozen=True)
class Digits:
    """The number field: any digits, or, `rendered`, a number of at least 1 as `{n}` or `{n:0W}` writes it."""

    width: int = 0
    rendered: bool = False


@dataclass(frozen=True)
class Title:
    """One character or more, none of them `/`."""


@dataclass(frozen=True)
class Folders:
    """Any number of folders, each ending with `/`, none included."""


Step = Literal | Digits | Title | Folders
Pattern = tuple[Step, ...]
Place = tuple[int, int, bool, bool]
"""Where a pattern is read to: the step, the characters the step holds so far, whether the first of them is `0`, and
whether one of them is not."""


def literals(text: str) -> Pattern:
    """`text` as folded characters, each source character's first one carrying how it is written."""
    out: list[Step] = []
    for char in nfc(text):
        out.extend(Literal(folded, char if at == 0 else "") for at, folded in enumerate(casefold(char)))
    return tuple(out)


@dataclass(frozen=True)
class Held:
    """The paths one storage can hold: its storage path, its template's source and its prefix when it is `"named"` (a
    source of None: every `.md` path), and its `include` paths; a file registry's one file, or a declaring file, is
    `file`."""

    path: str
    template: str | None = None
    prefix: str = ""
    include: tuple[str, ...] = ()
    file: bool = False

    def patterns(self, rendered: bool) -> list[Pattern]:
        if self.file:
            return [literals(self.path)]
        below = () if self.path == ROOT else literals(f"{self.path}/")
        if self.template is None:
            named: Pattern = (Folders(), Title(), *literals(MARKDOWN_SUFFIX))
        else:
            template = parse_template(self.template)
            named = (Folders(),) if template.any_folder else ()
            for part in template.parts:
                named += (literals(part) if isinstance(part, str) else
                          literals(self.prefix) if part.kind == "PREFIX" else
                          (Digits(part.width, rendered),) if part.kind == "n" else (Title(),))
        return [below + named, *(below + literals(path) for path in self.include)]


def _left(step: Step, count: int, zero: bool, other: bool) -> bool:
    """Whether a step that holds `count` characters may be left for the next one."""
    if isinstance(step, Folders):
        return count == 0
    if isinstance(step, Digits) and step.rendered:
        return other and (count >= max(step.width, 1) if not zero else count == step.width)
    return not isinstance(step, Literal) and count > 0


def _opened(pattern: Pattern, places: set[Place]) -> frozenset[Place]:
    """`places` with the places no character separates from them."""
    out, left = set(places), list(places)
    while left:
        at, count, zero, other = left.pop()
        if at < len(pattern) and _left(pattern[at], count, zero, other):
            after = (at + 1, 0, False, False)
            if after not in out:
                out.add(after)
                left.append(after)
    return frozenset(out)


def _read(pattern: Pattern, places: frozenset[Place], char: str) -> frozenset[Place]:
    """Where one more character leads."""
    out: set[Place] = set()
    for at, count, zero, other in places:
        step = pattern[at] if at < len(pattern) else None
        if isinstance(step, Literal):
            if step.char == char:
                out.add((at + 1, 0, False, False))
        elif isinstance(step, Folders):
            if char != "/":
                out.add((at, 1, False, False))
            elif count:
                out.add((at, 0, False, False))
        elif isinstance(step, Title):
            if char != "/":
                out.add((at, 1, False, False))
        elif isinstance(step, Digits) and char.isascii() and char.isdigit():
            if step.rendered:
                out.add((at, min(count + 1, step.width + 1), char == "0" if count == 0 else zero, other or char != "0"))
            else:
                out.add((at, 1, False, False))
    return _opened(pattern, out) if out else frozenset()


def _shortest(first: Pattern, second: Pattern) -> str | None:
    """A shortest path both patterns read, as they write it, None when there is none."""
    alphabet = dict.fromkeys(["1", "x", "0", "/", *(step.char for step in (*first, *second) if isinstance(step, Literal))])
    start = (_opened(first, {(0, 0, False, False)}), _opened(second, {(0, 0, False, False)}))
    came: dict[tuple[frozenset[Place], frozenset[Place]], tuple[tuple, str] | None] = {start: None}
    layer = [start]
    while layer:
        following = []
        for state in layer:
            if (len(first), 0, False, False) in state[0] and (len(second), 0, False, False) in state[1]:
                return _spelled(first, second, state, came)
            for char in alphabet:
                ahead = _read(first, state[0], char)
                after = (ahead, _read(second, state[1], char) if ahead else ahead)
                if all(after) and after not in came:
                    came[after] = (state, char)
                    following.append(after)
        layer = following
    return None


def _spelled(first: Pattern, second: Pattern, state: tuple, came: dict) -> str:
    """The characters that led to `state`, each in the case the first pattern that writes it uses."""
    out: list[str] = []
    while (step := came[state]) is not None:
        state, char = step
        written = next((held.written for pattern, places in zip((first, second), state)
                        for at in sorted({place[0] for place in places}) if at < len(pattern)
                        and isinstance(held := pattern[at], Literal) and held.char == char), char)
        out.append(written)
    return "".join(reversed(out))


@lru_cache(maxsize=1024)
def shared(first: Held, second: Held) -> str | None:
    """A path that both storages can hold, one that both templates render when there is one, else None."""
    for rendered in (True, False):
        for left in first.patterns(rendered):
            for right in second.patterns(rendered):
                found = _shortest(left, right)
                if found is not None:
                    return found
    return None
