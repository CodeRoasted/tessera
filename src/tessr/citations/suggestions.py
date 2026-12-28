"""Did you mean (ADR-10.2): the nearest addresses a resolution refusal names, by address and title only,
never their text, never resolving one.

- `E-RESOLVE-UNKNOWN`: the registry's allocated numbers that resolve or are retired (a retired one labelled
  `retired`), at Damerau–Levenshtein distance 1 from the argument's number as a digit string; nearest number first,
  then the smaller number. `check`'s `E-CITE-UNKNOWN` names the same numbers (`near_entries`), in every row of its
  table (ADR-26.2.24.7), the fetch its `next:` still where one is due.
- `E-RESOLVE-SECTION`: the entry's descendants whose title reads as labelled by the argument's last segment (its
  slug, the Entry's id lead removed, begins with the segment case-folded, then `-` or its end; ADR-26.2.21), the
  shorter slug first; then those whose title's slug equals that segment's; then those whose last segment is at
  distance 1 from it, a segment holding a letter never matched so to a segment of digits alone (a list position or a
  duplicate suffix); when none is, the entry's top-level sections in document order.
- `E-RESOLVE-ADDRESS`: the argument's id under each declared prefix equal to its prefix under case folding, or at
  distance 1 from it once folded, when that address, or a node equal to it under case folding, resolves; for an
  argument that is an Address of a declared prefix but for the zeros of its number, that Address alone, when its
  Entry was granted, titled, or marked `retired`, `removed` or `released` (ADR-26.2.24.2).
- `E-BRIEF-TERM`: the global entries, bound or retired, one of whose names in the judged tree's name set (ADR-23.2.4)
  has a slug at distance at most 1 from the argument's slug (a slug of up to 5 code points) or 2 (a longer one), or
  hyphen-separated tokens that contain, or are contained in, the argument's, each by its nearest name and titled by
  its row's primary name (ADR-10.2); the entries whose title's slug equals the argument's; and, for an argument shaped
  like an address, `E-RESOLVE-ADDRESS`'s candidates, since a prefix not declared as typed reaches `brief` as a term
  miss.

A retired suggestion whose ledger names its successor carries the chain of successors (`superseded_by`).

An `E-BRIEF-TERM` with suggestions takes its `next` from them (ADR-26.2.24.7): `tessr brief ADR-1` for one, a global
entry named by its name (ADR-23.2.10), and `run the did you mean line that names what you meant` for several. It
never names a mint: a reader who does the `next:` first would declare a typo as a name, for good.

At most 5, nearest first (a case-folded equal address, then an equal title, then distance ascending, then contained
tokens), one item per address, its nearest, ties broken by address in UTF-8 byte order. Distances count code points
of strings made by the pinned slug and case-folding functions (`foundation.slug`), so no interpreter Unicode table is
read and every Python release suggests the same addresses."""

from __future__ import annotations

import re
from dataclasses import replace
from typing import TYPE_CHECKING, Any, Collection, Mapping, NamedTuple

from ..documents import address as grammar
from ..foundation.errors import RETIRED_SUGGESTION, STATE_SUGGESTIONS, TesseraError, operand
from ..foundation.numbers import MAX_DIGITS, number_of
from ..foundation.slug import casefold, slug
from ..foundation.spelling import distance, one_apart
from ..config.config import Registry
from ..registries.entries import BOUND, RETIRED, EntryState
from .naming import name_set
from .resolution import global_row, unpadded

if TYPE_CHECKING:
    from .brief import Graph

LIMIT = 5
SHORT_SLUG = 5
NEAR_SHORT = 1
NEAR_LONG = 2
CASE = (0, 0)
LABEL = (0,)
TITLE = (1, 0)
DISTANCE = 2
DIGITS = "0123456789"
LONG_NUMBER = 20
"""The digits from which a number is first held against the longest one a Registry holds (`held_near`)."""
TOKENS = (3, 0)
REFUSALS = frozenset({"E-RESOLVE-UNKNOWN", "E-RESOLVE-SECTION", "E-RESOLVE-ADDRESS", "E-BRIEF-TERM"})
CONDITIONED = frozenset({"E-BRIEF-TERM"})
_LOOSE_ID = re.compile(r"([^.\-]+)-0*([1-9][0-9]*)((?:[.].+)?)\Z")


def suggested(graph: Graph, argument: str, refusal: TesseraError) -> TesseraError:
    """The refusal with its suggestions added to its one diagnostic, or the refusal itself when it is not a
    resolution refusal or has no candidate; its code, its exit and every other field are unchanged, but the `next` of
    a `CONDITIONED` code, which is then the brief the reader meant (`_meant`)."""
    if refusal.is_list or refusal.diagnostics[0].code not in REFUSALS:
        return refusal
    diagnostic = refusal.diagnostics[0]
    items = candidates(graph, argument, diagnostic.code)
    if not items:
        return refusal
    next_action = _meant(items) if diagnostic.code in CONDITIONED else diagnostic.next
    return TesseraError(replace(diagnostic, suggestions=items, next=next_action))


SEVERAL_NEXT = "run the did you mean line that names what you meant"
"""The `next:` of a refused brief that has several suggestions (ADR-26.2.24.7): each is a command on its own line."""


def _meant(items: tuple[dict[str, Any], ...]) -> str:
    """The `next` of a refused brief that has suggestions (ADR-26.2.24.7): a refused `brief` is answered by the brief
    the reader meant, the one suggestion's command, or the line that says to run the one they meant; never a mint,
    which would declare a typo as a name, for good."""
    if len(items) == 1:
        return f"tessr brief {operand(items[0].get('name') or items[0]['address'])}"
    return SEVERAL_NEXT


def candidates(graph: Graph, argument: str, code: str,
               excluded: frozenset[str] = frozenset()) -> tuple[dict[str, Any], ...]:
    """The suggestions of the resolution refusal `code` for `argument`, nearest first, at most `LIMIT`: the one
    candidate function of "did you mean", read by refusals and by the prompt hint's near class (ADR-22), which passes
    as `excluded` the Addresses that are no candidate (the project's own Entry, ADR-22.2). A name's number that is only
    counted says so, `uncertain`, and has no name beside it where the argument is a number (ADR-23.2.6)."""
    ranked = {"E-RESOLVE-UNKNOWN": _unknown, "E-RESOLVE-SECTION": _section, "E-RESOLVE-ADDRESS": _address,
              "E-BRIEF-TERM": _term}[code](graph, argument)
    items = _kept(graph, argument, ranked, excluded)
    if graph.names is None or not graph.names.counted:
        return items
    return tuple({**item, "uncertain": [item["address"]]} if graph.is_global(item["address"]) else item for item in items)


def addressed(source: Any, argument: str, excluded: frozenset[str] = frozenset()) -> tuple[dict[str, Any], ...]:
    """`E-RESOLVE-ADDRESS`'s candidates for `argument`, an address-shaped span in a prefix no registry declares,
    nearest first, at most `LIMIT`: the declared prefixes near its own (`_address_candidates`), asked of any source of
    a Judged tree, a clone's `brief.Graph` or an imported Knowledge base (ADR-30.2.6); the prompt hint's near class
    reads them."""
    return _kept(source, argument, _ordered(_address_candidates(source, argument)), excluded)


def read_as(source: Any, argument: str, address: str, state: str, title: str | None,
            excluded: frozenset[str] = frozenset()) -> tuple[dict[str, Any], ...]:
    """`E-RESOLVE-ADDRESS`'s one candidate for a padded `argument` (`_padded`) given by a source that holds the Entry's
    state and title itself, an imported Knowledge base (ADR-30.2.6): `address`, the Address it reads as, titled
    `title`, `padded` marked by `state`."""
    return _kept(source, argument, [(CASE, address, title, "padded" + STATE_SUGGESTIONS.get(state, ""))], excluded)


def _kept(graph: Any, argument: str, ranked: list[tuple[Any, str, str | None, str]],
          excluded: frozenset[str]) -> tuple[dict[str, Any], ...]:
    """The first `LIMIT` of `ranked` that `excluded` does not name, each as a suggestion (`_item`)."""
    kept = [item for item in ranked if item[1] not in excluded]
    return tuple(_item(graph, argument, address, title, why) for _, address, title, why in kept[:LIMIT])


def _item(graph: Graph, argument: str, address: str, title: str | None, why: str) -> dict[str, Any]:
    """One suggestion; a retired one whose ledger names its successor carries the chain; a global entry with
    a name in the tree carries it, `name`, by which a refusal suggests it, never by its number (ADR-23.2.10)."""
    item: dict[str, Any] = {"argument": argument, "address": address, "title": title, "why": why}
    if title is not None and graph.is_global(address):
        item["name"] = title
    chain = graph.superseded_by(address) if why.endswith(RETIRED_SUGGESTION) else []
    return {**item, "superseded_by": chain} if chain else item


class Suggestable(NamedTuple):
    """An Entry "did you mean" may name (`_address_candidates`): one that resolves or is retired, whether it is
    retired, its title (None where it has none to give), and its root then every node, in document order."""

    retired: bool
    title: str | None
    nodes: list[Any]


def _ordered(found: list[tuple[Any, str, str | None, str]]) -> list[tuple[Any, str, str | None, str]]:
    """Nearest first, then by address in UTF-8 byte order; one item per address, its nearest."""
    out: dict[str, tuple[Any, str, str | None, str]] = {}
    for item in sorted(found, key=lambda item: (item[0], item[1].encode("utf-8"))):
        out.setdefault(item[1], item)
    return list(out.values())


def _title(graph: Graph, registry: Registry, entry: EntryState) -> str | None:
    spans = graph.spans(registry, entry)
    return spans[0].title if spans else None


def one_edit(number: int) -> set[int]:
    """The numbers whose digit string is at Damerau–Levenshtein distance 1 from `number`'s (`distance`): one digit
    inserted, deleted or replaced, or two adjacent digits swapped. An empty string, or a longer one that opens on a
    zero, writes no number, since `str` never writes one so; nor does one of more than `MAX_DIGITS` digits.
    Spelled out rather than measured against every number held, so a lookup of each costs the same whatever the
    Registry's size."""
    digits = str(number)
    spelled = {digits[:at] + digits[at + 1:] for at in range(len(digits))}
    spelled |= {digits[:at] + digit + digits[at:] for at in range(len(digits) + 1) for digit in DIGITS}
    spelled |= {digits[:at] + digit + digits[at + 1:] for at in range(len(digits)) for digit in DIGITS}
    spelled |= {digits[:at] + digits[at + 1] + digits[at] + digits[at + 2:] for at in range(len(digits) - 1)}
    return {int(text) for text in spelled if text != digits and 0 < len(text) <= MAX_DIGITS
            and (text[0] != "0" or text == "0")}


def held_near(held: Collection[int], number: int) -> list[int]:
    """The numbers of `held` one edit from `number` (`one_edit`), none spelled for a number of `LONG_NUMBER` digits or
    more that no number of `held` is long enough to be near."""
    digits = len(str(number))
    if digits >= LONG_NUMBER and digits > len(str(max(held, default=0))) + 1:
        return []
    return [near for near in one_edit(number) if near in held]


def near_entries(entries: Mapping[int, EntryState], number: int) -> list[tuple[int, EntryState]]:
    """The entries of one Registry, by number, that resolve or are retired, at Damerau–Levenshtein distance 1 from
    `number` as a digit string (`held_near`), nearest number first, then the smaller, at most `LIMIT`: the candidates
    of `E-RESOLVE-UNKNOWN` and of `E-CITE-UNKNOWN`, whose `did you mean:` names the id a typo most likely meant."""
    found = sorted((abs(held - number), held) for held in held_near(entries, number)
                   if entries[held].resolves or entries[held].state == RETIRED)
    return [(held, entries[held]) for _, held in found[:LIMIT]]


def near_why(entry: EntryState) -> str:
    """The `why` of a suggestion `near_entries` found: its distance, and its state when it is retired."""
    return "distance 1" + (RETIRED_SUGGESTION if entry.state == RETIRED else "")


def _unknown(graph: Graph, argument: str) -> list[tuple[Any, str, str | None, str]]:
    parsed = grammar.parse(argument)
    if graph.is_global(argument):
        return _unknown_global(graph, parsed)
    registry = graph.prefixes[parsed.prefix]
    return _ordered([((abs(number - parsed.number), number), entry.entry_id, _title(graph, registry, entry),
                      near_why(entry))
                     for number, entry in near_entries(graph.judgements[registry.key].entries, parsed.number)])


def _unknown_global(graph: Graph, parsed: grammar.Address) -> list[tuple[Any, str, str | None, str]]:
    """The global registry's numbers at distance 1 from an unknown one, bound or retired, each titled by its row's
    primary name."""
    found = []
    for number in held_near(graph.names.entries, parsed.number):
        state = graph.names.entries[number]
        if state not in (BOUND, RETIRED):
            continue
        row = global_row(graph.tree, graph.names, number) if state == BOUND and not graph.names.counted else None
        why = "distance 1" + (RETIRED_SUGGESTION if state == RETIRED else "")
        found.append(((abs(number - parsed.number), number), graph.state.names.entry_id(number),
                      row["name"] if row is not None else None, why))
    return _ordered(found)


def labelled(title_slug: str, entry_id: str, segment: str) -> bool:
    """Whether a node whose title's slug is `title_slug` reads as labelled `segment` (ADR-26.2.21): that slug, the
    Entry's id lead removed, begins with the segment case-folded, followed by `-` or its end (a heading `<id>.D1 — Keep
    the index` reads as `D1`, never as `D10`)."""
    rest = unled(title_slug, entry_id)
    wanted = casefold(segment)
    return rest.startswith(wanted) and rest[len(wanted):len(wanted) + 1] in ("", "-")


def unled(title_slug: str, entry_id: str) -> str:
    """`title_slug` less its Entry's id lead (ADR-4.2): the slug of the prefix, `-`, the number possibly padded, then
    `-`; the slug whole when it does not start so, and for a Provisional id, whose drafts write no lead."""
    parsed = grammar.parse(entry_id)
    if parsed is None:
        return title_slug
    lead = re.match(rf"{re.escape(casefold(parsed.prefix))}-0*{parsed.number}-", title_slug)
    return title_slug[lead.end():] if lead is not None else title_slug


def _section(graph: Graph, argument: str) -> list[tuple[Any, str, str | None, str]]:
    """`E-RESOLVE-SECTION`'s candidates: the argument's Entry, a final id's or a draft's under its Provisional id
    (ADR-34.2.11.2), read by its nodes."""
    if graph.is_global(argument):
        return []
    entry_id, _, segments = argument.partition(".")
    registry, entry = graph.entry_of(entry_id)
    nodes = graph.spans(registry, entry)[1:]
    wanted = segments.rsplit(".", 1)[-1]
    wanted_slug = slug(wanted, graph.state.slugs)
    lettered = not wanted.isdigit()
    found = []
    for node in nodes:
        last = node.address.rsplit(".", 1)[-1]
        title_slug = slug(node.title, graph.state.slugs) if node.title else ""
        if title_slug and labelled(title_slug, entry_id, wanted):
            found.append((LABEL + (len(unled(title_slug, entry_id)),), node.address, node.title, "label"))
        elif title_slug and title_slug == wanted_slug:
            found.append((TITLE, node.address, node.title, "title"))
        elif not (lettered and last.isdigit()) and one_apart(last, wanted):
            found.append(((DISTANCE, 1), node.address, node.title, "distance 1"))
    if found:
        return _ordered(found)
    return [(position, node.address, node.title, "top-level section") for position, node in enumerate(nodes)
            if node.address.count(".") == 1]


def _address(graph: Graph, argument: str) -> list[tuple[Any, str, str | None, str]]:
    padded = unpadded(graph.state, argument)
    if padded is not None:
        return _padded(graph, padded)
    return _ordered(_address_candidates(graph, argument))


def _padded(graph: Graph, address: str) -> list[tuple[Any, str, str | None, str]]:
    """The one Address a padded argument reads as (ADR-26.2.24.2), when its Entry was granted: titled when it
    resolves, `retired`, `removed` or `released` marked by its state, with no title when it has none to give; a
    section only when it resolves. None for a number never granted."""
    parsed = grammar.parse(address)
    if graph.is_global(address):
        state = graph.names.entries.get(parsed.number) if graph.names is not None else None
        if state not in (BOUND, RETIRED) or parsed.segments:
            return []
        row = global_row(graph.tree, graph.names, parsed.number) if state == BOUND and not graph.names.counted else None
        return [(CASE, address, row["name"] if row is not None else None,
                 "padded" + (RETIRED_SUGGESTION if state == RETIRED else ""))]
    registry = graph.prefixes[parsed.prefix]
    entry = graph.judgements[registry.key].entries.get(parsed.number)
    if entry is None or parsed.segments and not entry.resolves:
        return []
    marked = STATE_SUGGESTIONS.get(entry.state, "")
    if not parsed.segments:
        title = _title(graph, registry, entry) if entry.resolves or entry.state == RETIRED else None
        return [(CASE, address, title, "padded" + marked)]
    node = next((span for span in graph.spans(registry, entry) if span.address == address), None)
    return [(CASE, address, node.title, "padded" + marked)] if node is not None else []


def _address_candidates(graph: Any, argument: str) -> list[tuple[Any, str, str | None, str]]:
    """The declared prefixes equal to the argument's under case folding, or at distance 1 once folded, with its
    number read unpadded (ADR-22.2: a span in any case, padded or not, reads as its unpadded Address) and its sections
    kept, when that address, or a node equal to it under case folding, resolves; unordered. Each
    prefix and Entry is asked of the source (`registry_prefixes`, `suggestable`)."""
    match = _LOOSE_ID.match(argument)
    if match is None:
        return []
    prefix, number, rest = match.group(1), number_of(match.group(2)), match.group(3)
    if number is None:
        return []
    folded = casefold(prefix)
    found = []
    for declared in graph.registry_prefixes():
        near = casefold(declared)
        if near != folded and not one_apart(near, folded):
            continue
        apart = int(near != folded)
        held = graph.suggestable(f"{declared}-{number}")
        if held is None:
            continue
        why = ("case" if apart == 0 else "distance 1") + (RETIRED_SUGGESTION if held.retired else "")
        rank = CASE if apart == 0 else (DISTANCE, apart)
        target = f"{declared}-{number}{rest}"
        if not rest:
            found.append((rank, target, held.title, why))
            continue
        spans = held.nodes
        node = next((span for span in spans if span.address == target), None) or next(
            (span for span in spans if casefold(span.address) == casefold(target)), None)
        if node is not None:
            found.append((rank, node.address, node.title, why))
    return found


def _term(graph: Graph, argument: str) -> list[tuple[Any, str, str | None, str]]:
    state = graph.state
    wanted = slug(argument, state.slugs)
    found = _address_candidates(graph, argument)
    if not wanted:
        return _ordered(found)
    if graph.names is not None:
        found += _near_names(graph, wanted)
    for key in sorted(state.registries):
        registry = state.registries[key]
        for number in sorted(graph.judgements[key].entries):
            entry = graph.judgements[key].entries[number]
            title = _title(graph, registry, entry) if entry.resolves else None
            if title and slug(title, state.slugs) == wanted:
                found.append((TITLE, entry.entry_id, title, "title"))
    return _ordered(found)


def _near_names(graph: Graph, wanted: str) -> list[tuple[Any, str, str | None, str]]:
    """The global entries, bound or retired, one of whose names in the judged tree's name set is near `wanted`, the
    argument's slug (ADR-10.2): slug distance at most `NEAR_SHORT` for a slug of up to `SHORT_SLUG` code points and
    `NEAR_LONG` above, or one slug's hyphen-separated tokens contained in the other's; each titled by its row's primary
    name, or by the name matched where the tree declares none of its names, so that a retired entry is suggested by a
    name, never by its number (ADR-23.2.10), labelled retired as a number is; unordered, one item per name."""
    state = graph.state
    near = NEAR_SHORT if len(wanted) <= SHORT_SLUG else NEAR_LONG
    tokens = set(wanted.split("-"))
    found = []
    for name, address in name_set(state, graph.names).addresses.items():
        number = grammar.parse(address).number
        entry_state = graph.names.entries.get(number)
        held = slug(name, state.slugs)
        if entry_state not in (BOUND, RETIRED) or not held:
            continue
        apart = distance(held, wanted) if abs(len(held) - len(wanted)) <= near else near + 1
        keys = set(held.split("-"))
        retired = RETIRED_SUGGESTION if entry_state == RETIRED else ""
        row = global_row(graph.tree, graph.names, number)
        title = row["name"] if row is not None else name
        if apart <= near:
            found.append(((DISTANCE, apart), address, title, f"distance {apart}{retired}"))
        elif keys <= tokens or tokens <= keys:
            found.append((TOKENS, address, title, f"tokens{retired}"))
    return found
