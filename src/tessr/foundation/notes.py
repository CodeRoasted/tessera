"""The prompt hint's two texts (ADR-22), kept apart from the engine so that the engine, which fits the items
to the note's bounds, and the hint door, which prints the note, render one text: the note the agent reads and the
one-line notice the user sees, which tells the matches from the near misses.

The note is the fixed header, then one line per item, `- <address> "<title>" (<why>)` (no quotes without a title, no
parenthesis without a why; a global entry's `- "<name>" (<why>)`, never its number, ADR-23.2.10), then `(+<k> not
shown)` when items were left out, then the line naming each unresolved span, `- not resolved here: <span> (<why>), …`
(ADR-22.2), joined by newlines, with no final newline. It holds at most `MAX_ITEMS` items and `MAX_BYTES` bytes of
UTF-8, header and last line included; the unresolved line is outside the item bound, cut at its last span that fits,
` (+<k> more)`.

The notice is one line, `tessr: <N> relevant: <item>; <item>… (+<k> more)` for the matches, then `did you mean
<address>, … (for "<span>")` for the near misses (RUL-152, ADR-22). `<N>` counts every match of the note and `<k>` those
the notice leaves out; then `not resolved: <span>, …` for the unresolved spans of a declared prefix, never cut. A
match's item is its address, a space and a label of at most `LABEL_BYTES` bytes in double
quotes, shown only where `NOTICE_BYTES` leaves room for it; a notice showing no match reads `tessr: <N> relevant`."""

from __future__ import annotations

from typing import Any

from .errors import NAMED_CLONE, in_next, shown_answer, visible
from .wire import NAMED_CLONES, SEARCHED

HEADER = ("tessr system hint: declared addresses this prompt names. Pointers, not answers: tessr brief <address or "
          "name> shows where each is written; read those lines before you answer.")
NAMES = "tessr system hint: declared addresses this prompt names"
"""The header's first words, after which a note read from the folder above its clone names the clone (ADR-37.2.3)."""
MAX_ITEMS = 5
MAX_BYTES = 1024
TITLE_BYTES = 96
LABEL_BYTES = 32
NOTICE_BYTES = 96
ELLIPSIS = "…"
EVENT = "UserPromptSubmit"
NEAR = "near"
UNRESOLVED = "unresolved"
UNDECLARED = "no registry here has the prefix "
"""What an unresolved span of a prefix no Registry declares is: named in the note alone, never in the notice."""
UNRESOLVED_LEAD = "- not resolved here: "
NAME = "name"
AMBIGUOUS = "ambiguous"
"""The class of a hint item over a merged knowledge base for a span several parts declare (ADR-38.2.4): its
`candidates` stand in place of an address."""
TITLE = "title"
ADDRESS = "address"
LABELLED = (NAME, TITLE, ADDRESS)
CLASSES = (ADDRESS, NAME, TITLE, NEAR, UNRESOLVED)
"""The answer's classes in their order, the order `"missing"` lists those a partial answer lacks (ADR-22.2.4)."""
UNFETCHED = "unfetched"
"""The partial reason of a clone that shows no fetch of the ledgers: a remote, and no declared Registry's Ledger in the
clone (ADR-22.2.4); the answer holds no item."""
READING = "reading"
"""The partial reason of an answer read while a table computed from every document of the tree is not yet in the
Derived index or in memory: the title table, or the Global registry's creation (ADR-22.2.4)."""
PARTIAL_LEAD = "- partial: "
PARTIAL_LINES = {
    UNFETCHED: PARTIAL_LEAD + "this clone lacks ledgers, so no address of their registries is read here: "
                            "tessr system fetch",
    READING: PARTIAL_LEAD + "tessr is still reading this tree's documents, so matches by name or title may be missing",
}
"""Each partial reason's note line, the note's last (ADR-22.2.4)."""
PARTIAL_PARTS = {UNFETCHED: "partial, ledgers never fetched", READING: "partial, still reading"}
"""Each partial reason's part of the notice, its last (ADR-22.2.4)."""
STARTING = "starting"
"""An absent answer's case: no engine served the hook door before its deadline (ADR-22.2.4)."""
LATE = "late"
"""An absent answer's case: the engine did not answer the hook door by its deadline (ADR-22.2.4)."""
REFUSED = "refused"
"""An absent answer's case: the engine refused the prompt with a code (ADR-22.2.4)."""
UNREACHABLE = "unreachable"
"""An absent answer's case: no request could reach an engine, its start refused by the OS, no socket created, or the
engine that answered not proving its key (ADR-22.2.4)."""
SLOW = "slow"
"""An absent answer's case: the hook door itself reached its first line past its deadline, counted from its process's
creation (ADR-22.2.4)."""
ABSENT_LEAD = "tessr system hint: no hint for this prompt: "
ABSENT_END = " Ask the MCP door's hint tool for it, which has no deadline."
"""The end of every absent answer's note line (ADR-22.2.4): the agent's next step, the door's `hint`, which gives this
prompt's answer once the engine runs."""
GLOBAL = "global"
"""The key marking a global entry's item (ADR-23.2.10): the note and the notice name it by its primary name, in double
quotes, never by its number; the note names a retired one so too, `"<name>" (retired)`, and the notice never shows it
(AC-202); a global entry no row of the tree declares, by its why alone."""


def shown_as(item: dict[str, Any]) -> str:
    """How the note and the notice name an item: a global entry by its name in double quotes, an ambiguous span by its
    candidates, any other by its address."""
    if item.get(GLOBAL):
        return titled(item["title"]) if item.get("title") is not None else ""
    if item.get("class") == AMBIGUOUS:
        return f'{item["span"]}, one of {", ".join(item["candidates"])}'
    return item["address"]


def cut_title(title: str, limit: int = TITLE_BYTES) -> tuple[str, bool]:
    """A title over `limit` bytes of UTF-8: its longest prefix of at most that many bytes ending at a code-point
    boundary, then `…`; and whether it was cut."""
    data = title.encode("utf-8")
    if len(data) <= limit:
        return title, False
    end = limit
    while end > 0 and data[end] & 0xC0 == 0x80:
        end -= 1
    return data[:end].decode("utf-8") + ELLIPSIS, True


def titled(title: str) -> str:
    """`title` between the double quotes that bound it, each of its own written as a single one."""
    return '"' + title.replace('"', "'") + '"'


def item_line(item: dict[str, Any]) -> str:
    """`- <address> "<title>" (<why>)`; a global entry's `- "<name>" (<why>)`, by its why alone when no row of the tree
    declares it."""
    parts = [shown_as(item)]
    if item.get("title") is not None and not item.get(GLOBAL):
        parts.append(titled(item["title"]))
    if item.get("why"):
        parts.append(f"({item['why']})")
    return "- " + visible(" ".join(part for part in parts if part))


def _not_shown(count: int) -> str:
    return f"(+{count} not shown)"


def header(clone: str | None = None) -> str:
    """The note's header; read from the folder above its clone, it names the clone, `clone`'s path from the folder
    (ADR-37.2.3)."""
    return HEADER if clone is None else HEADER.replace(NAMES, f"{NAMES}, in the Tessera clone "
                                                       f"{in_next(clone, NAMED_CLONE)} below this folder", 1)


def unresolved_line(unresolved: list[dict[str, Any]], not_shown: int = 0, clone: str | None = None) -> str | None:
    """The note's line naming each unresolved span (ADR-22.2): `- not resolved here: <span> (<why>), …`, cut at the
    last span that fits beside the fixed header and the `(+<not_shown> not shown)` line within `MAX_BYTES`, then
    ` (+<k> more)`; None with none. A partial answer has none (ADR-22.2.4), so no partial line stands beside it."""
    if not unresolved:
        return None
    beside = [header(clone), *([_not_shown(not_shown)] if not_shown else [])]
    room = MAX_BYTES - sum(len(line.encode("utf-8")) + 1 for line in beside)
    parts: list[str] = []
    size = len(UNRESOLVED_LEAD.encode("utf-8"))
    for item in unresolved:
        part = f"{item['span']} ({item['why']})"
        size += len(part.encode("utf-8")) + (2 if parts else 0)
        if size > room:
            break
        parts.append(part)
    for kept in range(len(parts), -1, -1):
        more = len(unresolved) - kept
        line = UNRESOLVED_LEAD.rstrip() + (" " + ", ".join(parts[:kept]) if kept else "") + (
            f" (+{more} more)" if more else "")
        if len(line.encode("utf-8")) <= room:
            return line
    return UNRESOLVED_LEAD.rstrip()


def note(items: list[dict[str, Any]], not_shown: int, clone: str | None = None, partial: str | None = None) -> str:
    """The note of an answer's `items`, the unresolved ones (class `unresolved`) named on its last line; its header
    names `clone` when the answer was read from the folder above it; a partial answer's, `partial` its reason, ends with
    that reason's line (`PARTIAL_LINES`, ADR-22.2.4)."""
    lines = [header(clone), *(item_line(item) for item in items if item.get("class") != UNRESOLVED)]
    if not_shown:
        lines.append(_not_shown(not_shown))
    named = unresolved_line([item for item in items if item.get("class") == UNRESOLVED], not_shown, clone)
    if named is not None:
        lines.append(named)
    if partial is not None:
        lines.append(PARTIAL_LINES[partial])
    return "\n".join(lines)


def fitted(items: list[dict[str, Any]], unresolved: list[dict[str, Any]] = (), clone: str | None = None,
           partial: str | None = None, beyond: int = 0) -> tuple[list[dict[str, Any]], int]:
    """The items the note shows, a prefix of `items` (added in order while the note fits, at most `MAX_ITEMS`), and
    how many it leaves out; the line naming the `unresolved` spans takes its room first, and a partial answer's line,
    `partial` its reason, too, the items giving way to them (ADR-22.2, ADR-22.2.4); the header is `clone`'s when the
    note is read from the folder above it. `beyond` counts the items after `items`, the first `MAX_ITEMS`, which no note
    shows and which are therefore not given."""
    shown = 0
    while shown < min(MAX_ITEMS, len(items)):
        candidate = shown + 1
        if len(note([*items[:candidate], *unresolved], len(items) - candidate + beyond, clone, partial).encode("utf-8")) \
                > MAX_BYTES:
            break
        shown = candidate
    return items[:shown], len(items) - shown + beyond


def _label(item: dict[str, Any]) -> str | None:
    """A match's label: a name item's span, the words of the prompt that matched it; an address or title item's
    title, None when it has none; cut at `LABEL_BYTES`. A retired global entry's, the one global entry's address item
    that carries a why, has none: the notice counts it and never shows it (AC-202)."""
    if item.get(GLOBAL) and item.get("class") == ADDRESS and item.get("why"):
        return None
    text = item["span"] if item.get("class") == NAME else item.get("title")
    return None if text is None else cut_title(text, LABEL_BYTES)[0]


def _line(matches: list[dict[str, Any]], shown: dict[int, str], groups: dict[str, list[str]],
          unresolved: list[str] = (), partial: str | None = None) -> str:
    count = f"{len(matches)} relevant"
    if shown:
        items = "; ".join(titled(label) if matches[index].get(GLOBAL) else f'{matches[index]["address"]} {titled(label)}'
                          for index, label in sorted(shown.items()))
        more = len(matches) - len(shown)
        count += f": {items}" + (f" (+{more} more)" if more else "")
    parts = [count] if matches else []
    if groups:
        parts.append("did you mean " + ", ".join(f'{", ".join(addresses)} (for {titled(span)})'
                                                  for span, addresses in groups.items()))
    if unresolved:
        parts.append("not resolved: " + ", ".join(unresolved))
    if partial is not None:
        parts.append(PARTIAL_PARTS[partial])
    return "tessr: " + visible("; ".join(parts))


def declared_unresolved(items: list[dict[str, Any]]) -> list[str]:
    """The unresolved spans of a declared prefix, in the note's order (ADR-22.2): what the notice names."""
    return [item["span"] for item in items
            if item.get("class") == UNRESOLVED and not item["why"].startswith(UNDECLARED)]


def notice(items: list[dict[str, Any]], partial: str | None = None) -> str:
    """The user's line (RUL-152, ADR-22): the matches as `<N> relevant: <item>; … (+<k> more)`, `<N>` counting every
    match of the note, shown or not, and `<k>` those left out, ` (+<k> more)` standing only when `<k>` is at least 1,
    or as `<N> relevant` alone when none is shown; then the near misses ("did you mean", the class the engine orders
    last) as `did you mean <address>, … (for "<span>")`, one group per span in the note's order, never cut or left
    out; the two parts joined by `; `.

    A match is shown as its address and its label in double quotes, or not at all: a match with no label (a retired
    global entry) is never shown. Matches are tried by class, name then title then address, each in the note's order,
    and one is shown only when the whole line, groups and count included, stays within `NOTICE_BYTES` bytes of UTF-8
    with it; a match left out does not stop a later one, and the shown ones read in the note's order.

    A partial answer's, `partial` its reason, ends with that reason's part (`PARTIAL_PARTS`), and with no item reads
    `tessr: <part>` (ADR-22.2.4); the part counts within `NOTICE_BYTES`.

    The line is never longer than the note. A line showing a match is within `NOTICE_BYTES`, fewer bytes than the
    note's fixed header alone. A line showing none holds its count and the near misses' addresses and spans, each of
    which the note holds on its own item line, and the note's fixed header is longer than the line's own words; a
    partial answer's part is shorter than its note's line."""
    matches = [item for item in items if item.get("class") not in (NEAR, UNRESOLVED)]
    unresolved = declared_unresolved(items)
    groups: dict[str, list[str]] = {}
    for item in items:
        if item.get("class") == NEAR:
            groups.setdefault(item["span"], []).append(shown_as(item) or item["why"])
    shown: dict[int, str] = {}
    for kind in LABELLED:
        for index, item in enumerate(matches):
            label = _label(item) if item.get("class") == kind else None
            if label is None:
                continue
            shown[index] = label
            if len(_line(matches, shown, groups, unresolved, partial).encode("utf-8")) > NOTICE_BYTES:
                del shown[index]
    return _line(matches, shown, groups, unresolved, partial)


def hook_output(items: list[dict[str, Any]], not_shown: int, clone: str | None = None,
                partial: str | None = None) -> dict[str, Any]:
    """Claude Code's `UserPromptSubmit` answer: the notice as `systemMessage`, the note as `additionalContext`; with no
    match, no near miss and no unresolved span of a declared prefix, the note alone, so the agent learns of the spans
    of an undeclared prefix and the user sees nothing (ADR-22.2). A partial answer, `partial` its reason, always has
    both, with no item too (ADR-22.2.4)."""
    items, clone = shown_answer(items), None if clone is None else visible(clone)
    context = {"hookSpecificOutput": {"hookEventName": EVENT,
                                      "additionalContext": note(items, not_shown, clone, partial)}}
    if partial is None and all(item.get("class") == UNRESOLVED for item in items) and not declared_unresolved(items):
        return context
    return {"systemMessage": notice(items, partial), **context}


CLONE_ENGINE, FOLDER_ENGINE = "tessr's engine for this clone", "tessr's engine for this knowledge folder"
"""How a no-hint line names the engine that gave no answer: a clone's, or a knowledge folder's (ADR-30.2.6)."""


def absent_output(case: str, deadline_ms: int, code: str | None = None, engine: str = CLONE_ENGINE) -> dict[str, Any]:
    """Claude Code's `UserPromptSubmit` answer when no answer reached the hook door (ADR-22.2.4): one note line and one
    notice saying why, `case` one of `STARTING`, `LATE` and `SLOW` (`deadline_ms` the door's deadline, its thousands
    set apart by a space), `UNREACHABLE` and `REFUSED` (`code` the refusal's code); `engine`, how the engine is named, a
    clone's (`CLONE_ENGINE`) or a knowledge folder's (`FOLDER_ENGINE`, ADR-30.2.6). The note line ends with
    `ABSENT_END`."""
    if case == STARTING:
        why, part = f"{engine} is starting.", "engine starting"
    elif case == LATE:
        why, part = f"tessr's engine did not answer within {deadline_ms:,} ms.".replace(",", " "), "engine too slow"
    elif case == SLOW:
        why = f"tessr took more than {deadline_ms:,} ms to start on this machine.".replace(",", " ")
        part = "slow start"
    elif case == UNREACHABLE:
        why, part = f"{engine} cannot be reached.", "engine unreachable"
    else:
        why, part = f"tessr refused it with {code}.", code
    return {"systemMessage": f"tessr: no hint, {part}",
            "hookSpecificOutput": {"hookEventName": EVENT, "additionalContext": ABSENT_LEAD + why + ABSENT_END}}


SESSION_EVENT = "SessionStart"
NAME_BYTES = 64
"""The most bytes of UTF-8 a clone's name takes in the session's note; a longer one is cut (`cut_title`)."""
REMOTE_BYTES = 32
"""The most bytes of UTF-8 a remote's name takes in the session's fetch's note and notice (ADR-22.2.5)."""


def _named(name: str, limit: int, otherwise: str = ELLIPSIS) -> str:
    """The folder of a clone or a remote's name as the words of a `next:` write it (`in_next`), cut at `limit`."""
    return in_next(name, otherwise).replace(name, cut_title(name, limit)[0])


def session_output(clones: list[str] | None, remote: str | None = None) -> dict[str, Any]:
    """Claude Code's `SessionStart` answer at a folder that is no Tessera clone (ADR-37.2.5): what lies below it, one
    clone, several, or none read past the search's bound (`clones` None), as a note for the agent, `additionalContext`,
    and a notice for the user, `systemMessage`. Each name is cut at `NAME_BYTES`, at most `NAMED_CLONES` of them are
    named, so the note stays within `MAX_BYTES`; the notice holds at most `NOTICE_BYTES`, the one clone's name cut
    further until it fits. `remote`, given for the one clone, names the remote its session's fetch fetches from
    (ADR-22.2.5): the fetch's note follows the folder's after one space, and the notice joins both (`_reading`)."""
    clones = None if clones is None else [visible(clone) for clone in clones]
    remote = None if remote is None else visible(remote)
    if clones is None:
        context = ("tessr: this folder is no Tessera clone, and the search for one below it stopped at "
                   f"{SEARCHED} entries. tessr and its MCP door read none here: run tessr inside the project's clone.")
        message = "tessr: no Tessera clone read here, the folder is too wide"
    elif len(clones) == 1:
        name = _named(clones[0], NAME_BYTES, NAMED_CLONE)
        context = (f"tessr: this folder is no Tessera clone; tessr and its MCP door read the one below it, {name}, "
                   "and every path they print is relative to this folder.")
        if remote is not None:
            context += " " + _fetching_note(remote)
        message = _reading(clones[0], remote)
    else:
        names = ", ".join(_named(clone, NAME_BYTES, "<its folder>") for clone in clones[:NAMED_CLONES])
        more = len(clones) - NAMED_CLONES
        context = (f"tessr: this folder is no Tessera clone, and {len(clones)} lie below it: {names}"
                   f"{f' (+{more} more)' if more > 0 else ''}. tessr and its MCP door read none of them here: run "
                   "tessr inside the one the task is about.")
        message = f"tessr: {len(clones)} Tessera clones below this folder, none read here"
    return {"systemMessage": message,
            "hookSpecificOutput": {"hookEventName": SESSION_EVENT, "additionalContext": context}}


def _reading(clone: str, remote: str | None = None) -> str:
    """The notice naming the one clone read, at most `NOTICE_BYTES`: its name cut until it fits; with `remote`, the
    session's fetch joined after `; ` (ADR-22.2.5), the remote's name, first cut at `REMOTE_BYTES`, cut first, down to
    `…` alone, then the clone's. The notice with the clone's name cut to `…` alone holds 55 bytes, and with both cut to
    `…` 86, so the cut ends."""
    clone_limit, remote_limit = NAME_BYTES, REMOTE_BYTES
    while True:
        line = f"tessr: reading the Tessera clone {_named(clone, clone_limit)}, below this folder"
        cut = None if remote is None else _named(remote, remote_limit)
        if cut is not None:
            line += f"; fetching its ledgers from {cut}"
        if len(line.encode("utf-8")) <= NOTICE_BYTES:
            return line
        if cut is not None and remote_limit:
            remote_limit -= 1
        else:
            clone_limit -= 1


def _fetching_note(remote: str) -> str:
    """The session's fetch said to the agent (ADR-22.2.5), the remote by its name cut at `REMOTE_BYTES`, never its
    URL."""
    return ("tessr: this clone lacks ledgers; tessr is fetching them from its remote "
            f"{_named(remote, REMOTE_BYTES)} in the background. Until that ends, the prompt hint names no "
            "address of their registries and says so.")


def fetching_output(remote: str) -> dict[str, Any]:
    """Claude Code's `SessionStart` answer in a clone whose session's fetch the engine queued (ADR-22.2.5): one note
    for the agent and one notice for the user, the remote by its name cut at `REMOTE_BYTES`, never its URL."""
    return {"systemMessage": f"tessr: fetching this clone's ledgers from {_named(remote, REMOTE_BYTES)}",
            "hookSpecificOutput": {"hookEventName": SESSION_EVENT, "additionalContext": _fetching_note(remote)}}
