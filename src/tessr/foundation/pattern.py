"""The pattern dialect of `tessr find` (ADR-36.2.4): one closed dialect of regular expressions, searched over the
bytes of a line and matched in time linear in the line, for `--title`, `--heading`, `--regex` and the operators `~`
and `!~`.

- **The dialect** (`compiled`): literals; classes with ranges and negation, over ASCII; `.`; `^` and `$` at the ends
  of a line; `|`; groups `( )` and `(?: )`; `?`, `*`, `+`, `{m}`, `{m,}` and `{m,n}` with numbers up to `REPEAT_MAX`;
  `\\d`, `\\w`, `\\s`, `\\b` and their negations, over ASCII; `\\n` and `\\t`; a backslash before an ASCII punctuation
  sign. Each of `\\ . ^ $ | ( ) [ ] { } ? * +` is a literal only behind a backslash. Anything else is refused
  (`PatternError`): a back-reference, a look-around, a named group, an inline flag, a lazy or possessive quantifier, a
  quantifier with nothing to repeat, a class holding a character outside ASCII, an empty class, an empty pattern, and
  groups nested deeper than `DEPTH_MAX`.
- **Bytes.** A pattern is read as characters and matched over bytes: a character outside ASCII is the sequence of its
  UTF-8 bytes, one atom under a quantifier. A line is the bytes between two line feeds, and holds none.
- **Smart case** (`ignores_case`): a pattern that holds no upper-case ASCII letter, the letter of an escape aside,
  ignores ASCII case; one that holds one is exact. The rule reads the pattern alone.
- **Membership alone** (`Pattern.matches`): whether a line holds a match, searched and never anchored; no part of
  the line is ever answered, so no leftmost or longest rule can change an answer.
- **The expanded size** (`Pattern.size`), counted on the pattern as written: a literal byte, a class, `.`, an escape or
  an assertion counts 1; a sequence and an alternation the sum of their members, a group its body; `x?`, `x*` and `x+`
  as `x`; `x{m}` m times `x`, `x{m,n}` n times and `x{m,}` m + 1 times. A size over `SIZE_MAX` is refused.
- **Linear time.** The pattern is compiled to an automaton with no more byte-reading states than its expanded size,
  and a line is read once, left to right, with no backtracking. `Pattern.steps` counts the work: one step for a byte
  whose transition is already known, and for a byte whose transition is computed, one step for each byte-reading
  state alive before it. It never passes the line's bytes times the expanded size, for any pattern of size 1 or more.

Pure: a pattern and bytes in, a truth value out. No clock, no table of Unicode, no regular-expression library."""

from __future__ import annotations

from dataclasses import dataclass

from .numbers import number_of

SIZE_MAX = 4096
"""The largest expanded size a pattern may have (ADR-36.2.4)."""
REPEAT_MAX = 255
"""The largest number a counted repeat may write."""
DEPTH_MAX = 64
"""The deepest nesting of groups a pattern may write: the parser descends once a group."""
STATES_MAX = 512
"""The automaton states kept for one pattern before the table is emptied and filled again: 256 transitions each."""

DIALECT = ("literals, classes over ASCII, ., ^ and $, |, groups ( ) and (?: ), ? * + and {m} {m,} {m,n} up to "
           f"{REPEAT_MAX}, \\d \\w \\s \\b and their negations, \\n \\t, and a backslash before a punctuation sign")
"""The dialect in one line, as a refusal names it."""

_META = "\\.^$|()[]{}?*+"
_WORD = frozenset(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_")
_DIGIT = frozenset(b"0123456789")
_SPACE = frozenset(b" \t\n\r\f\v")
_CLASSES = {"d": _DIGIT, "w": _WORD, "s": _SPACE}
_ALL = frozenset(range(256))
_PUNCTUATION = frozenset("!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~")
_UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

BOL, EOL, BOUNDARY, NOT_BOUNDARY = "^", "$", "b", "B"


class PatternError(ValueError):
    """A pattern outside the dialect, or over the size cap: `reason`, what is wrong, in words a refusal prints; `at`,
    the 0-based character of the pattern it was found at."""

    def __init__(self, reason: str, at: int):
        super().__init__(f"{reason}, at character {at + 1}")
        self.reason, self.at = reason, at


def ignores_case(pattern: str) -> bool:
    """Smart case (ADR-36.2.4): whether `pattern`, a pattern or a word, holds no upper-case ASCII letter, the letter
    just after a backslash aside."""
    escaped = False
    for character in pattern:
        if escaped:
            escaped = False
        elif character == "\\":
            escaped = True
        elif character in _UPPER:
            return False
    return True


def folded(text: bytes) -> bytes:
    """`text` with its ASCII upper-case letters lowered, every other byte kept."""
    return text.lower()


# -- the syntax ------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class _Set:
    """An atom that reads one byte: the bytes it takes."""

    taken: frozenset[int]
    size: int = 1


@dataclass(frozen=True)
class _Assert:
    """An assertion, which reads no byte: `BOL`, `EOL`, `BOUNDARY` or `NOT_BOUNDARY`."""

    kind: str
    size: int = 1


@dataclass(frozen=True)
class _Sequence:
    members: tuple
    size: int


@dataclass(frozen=True)
class _Choice:
    members: tuple
    size: int


@dataclass(frozen=True)
class _Repeat:
    """`body` repeated `least` to `most` times, `most` None for no upper bound; `size`, its expanded size."""

    body: object
    least: int
    most: int | None
    size: int


def _sequence(members: list) -> object:
    return members[0] if len(members) == 1 else _Sequence(tuple(members), sum(member.size for member in members))


def _repeat(body: object, least: int, most: int | None, sign: bool) -> _Repeat:
    """`body` under a quantifier, with its expanded size (ADR-36.2.4): `sign`, whether it is written `?`, `*` or `+`,
    which count as the body; a counted repeat counts `{m}` m times, `{m,n}` n times and `{m,}` m + 1 times."""
    times = 1 if sign else least + 1 if most is None else most
    return _Repeat(body, least, most, body.size * times)


class _Parser:
    """A recursive descent over the pattern's characters; `fold`, whether a letter takes both its cases."""

    def __init__(self, pattern: str, fold: bool):
        self.text, self.at, self.fold, self.depth = pattern, 0, fold, 0

    def fail(self, reason: str, at: int | None = None) -> PatternError:
        return PatternError(reason, self.at if at is None else at)

    def peek(self) -> str | None:
        return self.text[self.at] if self.at < len(self.text) else None

    def parse(self) -> object:
        if not self.text:
            raise self.fail("an empty pattern, which every line would match")
        node = self.choice()
        if self.at < len(self.text):
            raise self.fail("a ) that closes no group")
        return node

    def choice(self) -> object:
        members = [self.sequence()]
        while self.peek() == "|":
            self.at += 1
            members.append(self.sequence())
        return members[0] if len(members) == 1 else _Choice(tuple(members), sum(member.size for member in members))

    def sequence(self) -> object:
        members: list[object] = []
        while (character := self.peek()) is not None and character not in "|)":
            members.append(self.repeated())
        return _sequence(members)

    def repeated(self) -> object:
        start = self.at
        atom = self.atom()
        quantifier = self.quantifier()
        if quantifier is None:
            return atom
        if isinstance(atom, _Assert):
            raise self.fail("a quantifier after an assertion, which holds nothing to repeat", start)
        following = self.peek()
        if following is not None and following in "?+":
            raise self.fail("a lazy or possessive quantifier: find asks only whether a line matches")
        if following is not None and following in "*{":
            raise self.fail("a quantifier after a quantifier")
        return _repeat(atom, *quantifier)

    def quantifier(self) -> tuple[int, int | None, bool] | None:
        """The quantifier at the cursor: its least and most counts, and whether it is one of the three signs."""
        character = self.peek()
        if character == "?":
            self.at += 1
            return 0, 1, True
        if character == "*":
            self.at += 1
            return 0, None, True
        if character == "+":
            self.at += 1
            return 1, None, True
        if character != "{":
            return None
        start = self.at
        self.at += 1
        least = self.number()
        most: int | None = least
        if self.peek() == ",":
            self.at += 1
            most = self.number() if self.peek() != "}" else None
        if least is None or self.peek() != "}":
            raise self.fail("a { that opens no {m}, {m,} or {m,n}; write \\{ for the sign itself", start)
        self.at += 1
        if most is not None and most < least:
            raise self.fail(f"a repeat {{{least},{most}}} whose second number is the smaller", start)
        return least, most, False

    def number(self) -> int | None:
        start = self.at
        while (character := self.peek()) is not None and character in "0123456789":
            self.at += 1
        if self.at == start:
            return None
        value = number_of(self.text[start:self.at])
        if value is None or value > REPEAT_MAX:
            raise self.fail(f"a repeat of {self.text[start:self.at]}, over {REPEAT_MAX}", start)
        return value

    def atom(self) -> object:
        character = self.peek()
        start = self.at
        self.at += 1
        if character == "(":
            return self.group(start)
        if character == "[":
            return self.bracket(start)
        if character == ".":
            return _Set(_ALL)
        if character == "^":
            return _Assert(BOL)
        if character == "$":
            return _Assert(EOL)
        if character == "\\":
            return self.escape(start)
        if character in "?*+{":
            raise self.fail(f"a quantifier {character} with nothing to repeat; write \\{character} for the sign "
                            "itself", start)
        if character in "]}":
            raise self.fail(f"a {character} that closes nothing; write \\{character} for the sign itself", start)
        return self.literal(character, start)

    def literal(self, character: str, start: int) -> object:
        try:
            encoded = character.encode("utf-8")
        except UnicodeEncodeError:
            raise self.fail("a character that is no UTF-8 text", start) from None
        if len(encoded) == 1:
            return _Set(self.cased(frozenset(encoded)))
        return _sequence([_Set(frozenset((byte,))) for byte in encoded])

    def cased(self, taken: frozenset[int]) -> frozenset[int]:
        """`taken` with the other case of each ASCII letter it holds, under smart case."""
        if not self.fold:
            return taken
        return taken | {byte ^ 0x20 for byte in taken if 65 <= (byte & ~0x20) <= 90 and byte < 128}

    def group(self, start: int) -> object:
        if self.peek() == "?":
            if self.text[self.at:self.at + 2] != "?:":
                raise self.fail("a group that opens with (? and is no (?: ): a look-around, a named group or an "
                                "inline flag", start)
            self.at += 2
        self.depth += 1
        if self.depth > DEPTH_MAX:
            raise self.fail(f"groups nested deeper than {DEPTH_MAX}", start)
        node = self.choice()
        self.depth -= 1
        if self.peek() != ")":
            raise self.fail("a ( that no ) closes", start)
        self.at += 1
        return node

    def escape(self, start: int) -> object:
        character = self.peek()
        if character is None:
            raise self.fail("a backslash that ends the pattern", start)
        self.at += 1
        if character in _CLASSES:
            return _Set(_CLASSES[character])
        if character.lower() in _CLASSES and character.isascii():
            return _Set(_ALL - _CLASSES[character.lower()])
        if character == "b":
            return _Assert(BOUNDARY)
        if character == "B":
            return _Assert(NOT_BOUNDARY)
        if character == "n":
            return _Set(frozenset(b"\n"))
        if character == "t":
            return _Set(frozenset(b"\t"))
        if character in _PUNCTUATION:
            return _Set(frozenset(character.encode("ascii")))
        if character in "123456789":
            raise self.fail(f"a back-reference \\{character}", start)
        raise self.fail(f"an escape \\{character} outside the dialect", start)

    def bracket(self, start: int) -> object:
        negated = self.peek() == "^"
        if negated:
            self.at += 1
        taken: set[int] = set()
        while True:
            character = self.peek()
            if character is None:
                raise self.fail("a [ that no ] closes", start)
            if character == "]":
                self.at += 1
                break
            low = self.member(start)
            if isinstance(low, frozenset):
                taken |= low
                continue
            if self.peek() == "-" and self.text[self.at + 1:self.at + 2] not in ("", "]"):
                self.at += 1
                high = self.member(start)
                if isinstance(high, frozenset) or high < low:
                    raise self.fail("a range of a class that runs from no byte to a later one", start)
                taken |= set(range(low, high + 1))
            else:
                taken.add(low)
        if not taken:
            raise self.fail("an empty class", start)
        folded_set = self.cased(frozenset(taken))
        return _Set(_ALL - folded_set if negated else folded_set)

    def member(self, start: int) -> int | frozenset[int]:
        """One member of a class: a byte, or the bytes of `\\d`, `\\w`, `\\s` or a negation of one."""
        character = self.peek()
        at = self.at
        self.at += 1
        if character == "\\":
            escaped = self.peek()
            if escaped is None:
                raise self.fail("a [ that no ] closes", start)
            self.at += 1
            if escaped in _CLASSES:
                return _CLASSES[escaped]
            if escaped.isascii() and escaped.lower() in _CLASSES:
                return _ALL - _CLASSES[escaped.lower()]
            if escaped == "n":
                return 10
            if escaped == "t":
                return 9
            if escaped in _PUNCTUATION:
                return ord(escaped)
            raise self.fail(f"an escape \\{escaped} outside the dialect, in a class", at)
        if ord(character) > 127:
            raise self.fail("a class holding a character outside ASCII: a class is over ASCII", at)
        if character == "[":
            raise self.fail("a [ inside a class; write \\[ for the sign itself", at)
        return ord(character)


# -- the automaton ---------------------------------------------------------------------------------------------

_BYTE, _SPLIT, _ASSERT, _MATCH = 0, 1, 2, 3
_AT_START, _AFTER_WORD, _AFTER_OTHER = 0, 1, 2
_ACCEPT = -1


class _Program:
    """The pattern as states: for state `s`, `kind[s]`; a `_BYTE` state takes the bytes `taken[s]` to `out[s]`; a
    `_SPLIT` goes to `out[s]` and `other[s]` reading nothing; an `_ASSERT` goes to `out[s]` where `test[s]` holds."""

    def __init__(self) -> None:
        self.kind: list[int] = []
        self.out: list[int] = []
        self.other: list[int] = []
        self.taken: list[frozenset[int]] = []
        self.test: list[str] = []

    def add(self, kind: int, taken: frozenset[int] = frozenset(), test: str = "") -> int:
        self.kind.append(kind)
        self.out.append(-1)
        self.other.append(-1)
        self.taken.append(taken)
        self.test.append(test)
        return len(self.kind) - 1

    def patch(self, dangling: list[tuple[int, bool]], target: int) -> None:
        for state, second in dangling:
            if second:
                self.other[state] = target
            else:
                self.out[state] = target

    def build(self, node: object) -> tuple[int | None, list[tuple[int, bool]]]:
        """`node` as a fragment: its first state, None for a fragment that reads nothing and asserts nothing, and the
        arrows that leave it, each a state and whether the arrow is its second. A node of size 0 holds no atom, so it
        is that empty fragment whatever its repeats: none of them is built."""
        if node.size == 0:
            return None, []
        if isinstance(node, _Set):
            state = self.add(_BYTE, node.taken)
            return state, [(state, False)]
        if isinstance(node, _Assert):
            state = self.add(_ASSERT, test=node.kind)
            return state, [(state, False)]
        if isinstance(node, _Sequence):
            first: int | None = None
            dangling: list[tuple[int, bool]] = []
            for member in node.members:
                start, leaving = self.build(member)
                if start is None:
                    continue
                if first is None:
                    first = start
                else:
                    self.patch(dangling, start)
                dangling = leaving
            return first, dangling
        if isinstance(node, _Choice):
            entry = -1
            previous = -1
            dangling = []
            for index, member in enumerate(node.members):
                start, leaving = self.build(member)
                if index == len(node.members) - 1:
                    slot = (previous, True)
                else:
                    split = self.add(_SPLIT)
                    if previous < 0:
                        entry = split
                    else:
                        self.other[previous] = split
                    previous = split
                    slot = (split, False)
                if start is None:
                    dangling.append(slot)
                else:
                    self.patch([slot], start)
                    dangling += leaving
            return entry, dangling
        return self.repeat(node)

    def repeat(self, node: _Repeat) -> tuple[int | None, list[tuple[int, bool]]]:
        first: int | None = None
        dangling: list[tuple[int, bool]] = []

        def chain(start: int | None, leaving: list[tuple[int, bool]]) -> None:
            nonlocal first, dangling
            if start is None:
                return
            if first is None:
                first = start
            else:
                self.patch(dangling, start)
            dangling = leaving

        for _ in range(node.least - (1 if node.most is None and node.least > 0 else 0)):
            chain(*self.build(node.body))
        if node.most is None:
            start, leaving = self.build(node.body)
            if start is not None:
                split = self.add(_SPLIT)
                self.out[split] = start
                self.patch(leaving, split)
                chain(start if node.least > 0 else split, [(split, True)])
            return first, dangling
        skipped: list[tuple[int, bool]] = []
        for _ in range(node.most - node.least):
            start, leaving = self.build(node.body)
            if start is None:
                break
            split = self.add(_SPLIT)
            self.out[split] = start
            skipped.append((split, True))
            chain(split, leaving)
        return first, dangling + skipped


_NEXT_WORD, _NEXT_OTHER, _NEXT_END = 0, 1, 2
_BITS = tuple(tuple(bit for bit in range(8) if value >> bit & 1) for value in range(256))
_NEXT_OF = tuple(_NEXT_WORD if byte in _WORD else _NEXT_OTHER for byte in range(256))
_AFTER_OF = tuple(_AFTER_WORD if byte in _WORD else _AFTER_OTHER for byte in range(256))


class Pattern:
    r"""A compiled pattern: `source` as written, `size` its expanded size, and `steps`, the work every `matches` call
    of it has done so far.

    The byte-reading states of the program are numbered, and a set of them is one integer, a bit each; one more bit
    stands for the match. `_reach` gives, for a place (the kind of the byte before it and of the byte after it, which
    decide what `^`, `$`, `\b` and `\B` let through), the set reached reading nothing from the pattern's start and from
    behind each byte-reading state. A line is then read by a table of states filled as it is met (`_rows`): a state is
    the set of states that took the last byte, with that byte's kind."""

    def __init__(self, source: str, size: int, program: _Program, start: int | None):
        self.source, self.size = source, size
        self.steps = 0
        self._program = program
        self._start = start
        self._readers = [state for state, kind in enumerate(program.kind) if kind == _BYTE]
        self._match = 1 << len(self._readers)
        self._width = len(self._readers) // 8 + 1
        self._takes: list[int | None] = [None] * 256
        self._reach: dict[tuple[int, int], tuple[int, list[int]]] = {}
        self._ids: dict[tuple[int, int], int] = {}
        self._kernels: list[tuple[int, int]] = []
        self._rows: list[list[int | None]] = []
        self._ends: list[bool | None] = []
        self._emptied = 0

    def _taking(self, byte: int) -> int:
        """The byte-reading states that take `byte`, as a set."""
        found = self._takes[byte]
        if found is None:
            taken = self._program.taken
            found = 0
            for bit, state in enumerate(self._readers):
                if byte in taken[state]:
                    found |= 1 << bit
            self._takes[byte] = found
        return found

    def _reached(self, before: int, following: int) -> tuple[int, list[int]]:
        """At a place after a byte of the kind `before` and before one of the kind `following`: the set reached
        reading nothing from the pattern's start, and from behind each byte-reading state, in their order. Computed
        once a place, over the program's states in the order of their strongly connected parts, so each state is
        visited once whatever loops the pattern holds."""
        place = (before, following)
        found = self._reach.get(place)
        if found is not None:
            return found
        program = self._program
        kind, out, other, test = program.kind, program.out, program.other, program.test
        was_word, is_word = before == _AFTER_WORD, following == _NEXT_WORD
        bit_of = {state: 1 << bit for bit, state in enumerate(self._readers)}

        def arrows(state: int) -> tuple[int, ...]:
            what = kind[state]
            if what == _SPLIT:
                return out[state], other[state]
            if what != _ASSERT:
                return ()
            asked = test[state]
            held = (before == _AT_START if asked == BOL else following == _NEXT_END if asked == EOL
                    else was_word != is_word if asked == BOUNDARY else was_word == is_word)
            return (out[state],) if held else ()

        reach: dict[int, int] = {}
        order: dict[int, int] = {}
        low: dict[int, int] = {}
        open_states: list[int] = []
        on_stack: set[int] = set()
        roots = [self._start, *(out[state] for state in self._readers)]
        for root in roots:
            if root in order:
                continue
            walk: list[tuple[int, int]] = [(root, 0)]
            order[root] = low[root] = len(order)
            open_states.append(root)
            on_stack.add(root)
            while walk:
                state, at = walk[-1]
                leaving = arrows(state)
                if at < len(leaving):
                    walk[-1] = (state, at + 1)
                    target = leaving[at]
                    if target not in order:
                        order[target] = low[target] = len(order)
                        open_states.append(target)
                        on_stack.add(target)
                        walk.append((target, 0))
                    elif target in on_stack:
                        low[state] = min(low[state], order[target])
                    continue
                walk.pop()
                if walk:
                    parent = walk[-1][0]
                    low[parent] = min(low[parent], low[state])
                if low[state] != order[state]:
                    continue
                part = []
                while True:
                    member = open_states.pop()
                    on_stack.discard(member)
                    part.append(member)
                    if member == state:
                        break
                held_set = 0
                for member in part:
                    what = kind[member]
                    if what == _BYTE:
                        held_set |= bit_of[member]
                    elif what == _MATCH:
                        held_set |= self._match
                    else:
                        for target in arrows(member):
                            held_set |= reach.get(target, 0)
                for member in part:
                    reach[member] = held_set
        found = (reach[self._start], [reach[out[state]] for state in self._readers])
        self._reach[place] = found
        return found

    def _alive(self, kernel: int, before: int, following: int) -> int:
        """The set alive at a place: what the pattern's start reaches there, and what is reached from behind each
        state of `kernel`, the states that took the byte before it."""
        alive, behind = self._reached(before, following)
        if kernel:
            for at, value in enumerate(kernel.to_bytes(self._width, "little")):
                if value:
                    base = at * 8
                    for bit in _BITS[value]:
                        alive |= behind[base + bit]
        return alive

    def _state(self, kernel: int, before: int) -> int:
        """The id of the table's state for `kernel`, the states that took the last byte, a byte of the kind `before`;
        the table is emptied when it is full, and a state met again is computed again."""
        slot = (kernel, before)
        found = self._ids.get(slot)
        if found is not None:
            return found
        if len(self._kernels) >= STATES_MAX:
            self._ids.clear()
            self._kernels.clear()
            self._rows.clear()
            self._ends.clear()
            self._emptied += 1
        self._ids[slot] = len(self._kernels)
        self._kernels.append(slot)
        self._rows.append([None] * 256)
        self._ends.append(None)
        return len(self._kernels) - 1

    def _step(self, state: int, byte: int) -> int:
        """The table's state after `byte` in `state`, `_ACCEPT` once the match is reached; computed, and counted one
        step for each byte-reading state alive before the byte."""
        kernel, before = self._kernels[state]
        alive = self._alive(kernel, before, _NEXT_OF[byte])
        if alive & self._match:
            self.steps += (alive ^ self._match).bit_count()
            self._rows[state][byte] = _ACCEPT
            return _ACCEPT
        self.steps += alive.bit_count()
        emptied = self._emptied
        target = self._state(alive & self._taking(byte), _AFTER_OF[byte])
        if self._emptied == emptied:
            self._rows[state][byte] = target
        return target

    def matches(self, line: bytes) -> bool:
        """Whether `line`, the bytes between two line feeds, holds a match of the pattern, anywhere in it."""
        if self._start is None:
            return True
        state = self._state(0, _AT_START)
        rows = self._rows
        row = rows[state]
        known = 0
        for byte in line:
            target = row[byte]
            if target is None:
                target = self._step(state, byte)
            else:
                known += 1
            if target == _ACCEPT:
                self.steps += known
                return True
            state = target
            row = rows[state]
        self.steps += known
        ended = self._ends[state]
        if ended is None:
            kernel, before = self._kernels[state]
            ended = self._alive(kernel, before, _NEXT_END) & self._match != 0
            self._ends[state] = ended
        return ended

    def matches_a_line(self, text: bytes) -> bool:
        """Whether one line of `text` matches (ADR-36.2.3): the lines are the bytes between its line feeds."""
        return any(self.matches(line) for line in text.split(b"\n"))


def compiled(pattern: str) -> Pattern:
    """`pattern` compiled, under smart case; a pattern outside the dialect, or whose expanded size passes `SIZE_MAX`,
    raises `PatternError`."""
    node = _Parser(pattern, ignores_case(pattern)).parse()
    size = node.size
    if size > SIZE_MAX:
        raise PatternError(f"a pattern whose expanded size is {size}, over {SIZE_MAX}", 0)
    program = _Program()
    start, dangling = program.build(node)
    if start is None:
        return Pattern(pattern, size, program, None)
    program.patch(dangling, program.add(_MATCH))
    return Pattern(pattern, size, program, start)
