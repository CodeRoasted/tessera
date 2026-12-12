"""The prompt hint's two texts (ADR-22, UG-6.3), kept apart from the engine so that the engine, which fits the items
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
TITLE = "title"
ADDRESS = "address"
LABELLED = (NAME, TITLE, ADDRESS)
GLOBAL = "global"
"""The key marking a global entry's item (ADR-23.2.10): the note and the notice name it by its primary name, in double
quotes, never by its number; the note names a retired one so too, `"<name>" (retired)`, and the notice never shows it
(AC-202); a global entry no row of the tree declares, by its why alone."""


def shown_as(item: dict[str, Any]) -> str:
    """How the note and the notice name an item: a global entry by its name in double quotes, any other by its
    address."""
    if item.get(GLOBAL):
        return f'"{item["title"]}"' if item.get("title") is not None else ""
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


def item_line(item: dict[str, Any]) -> str:
    """`- <address> "<title>" (<why>)`; a global entry's `- "<name>" (<why>)`, by its why alone when no row of the tree
    declares it."""
    parts = [shown_as(item)]
    if item.get("title") is not None and not item.get(GLOBAL):
        parts.append(f'"{item["title"]}"')
    if item.get("why"):
        parts.append(f"({item['why']})")
    return "- " + " ".join(part for part in parts if part)


def _not_shown(count: int) -> str:
    """The note's line counting the items it leaves out."""
    return f"(+{count} not shown)"


def header(clone: str | None = None) -> str:
    """The note's header; read from the folder above its clone, it names the clone, `clone`'s path from the folder
    (ADR-37.2.3)."""
    return HEADER if clone is None else HEADER.replace(NAMES, f"{NAMES}, in the Tessera clone {clone} below this folder",
                                                       1)


def unresolved_line(unresolved: list[dict[str, Any]], not_shown: int = 0, clone: str | None = None) -> str | None:
    """The note's line naming each unresolved span (ADR-22.2): `- not resolved here: <span> (<why>), …`, cut at the
    last span that fits beside the fixed header and the `(+<not_shown> not shown)` line within `MAX_BYTES`, then
    ` (+<k> more)`; None with none."""
    if not unresolved:
        return None
    parts = [f"{item['span']} ({item['why']})" for item in unresolved]
    beside = [header(clone), *([_not_shown(not_shown)] if not_shown else [])]
    room = MAX_BYTES - sum(len(line.encode("utf-8")) + 1 for line in beside)
    for kept in range(len(parts), -1, -1):
        more = len(parts) - kept
        line = UNRESOLVED_LEAD.rstrip() + (" " + ", ".join(parts[:kept]) if kept else "") + (
            f" (+{more} more)" if more else "")
        if len(line.encode("utf-8")) <= room:
            return line
    return UNRESOLVED_LEAD.rstrip()


def note(items: list[dict[str, Any]], not_shown: int, clone: str | None = None) -> str:
    """The note of an answer's `items`, the unresolved ones (class `unresolved`) named on its last line; its header
    names `clone` when the answer was read from the folder above it."""
    lines = [header(clone), *(item_line(item) for item in items if item.get("class") != UNRESOLVED)]
    if not_shown:
        lines.append(_not_shown(not_shown))
    named = unresolved_line([item for item in items if item.get("class") == UNRESOLVED], not_shown, clone)
    if named is not None:
        lines.append(named)
    return "\n".join(lines)


def fitted(items: list[dict[str, Any]], unresolved: list[dict[str, Any]] = (), clone: str | None = None
           ) -> tuple[list[dict[str, Any]], int]:
    """The items the note shows, a prefix of `items` (added in order while the note fits, at most `MAX_ITEMS`), and
    how many it leaves out; the line naming the `unresolved` spans takes its room first, the items giving way to it
    (ADR-22.2); the header is `clone`'s when the note is read from the folder above it."""
    shown = 0
    while shown < min(MAX_ITEMS, len(items)):
        candidate = shown + 1
        if len(note([*items[:candidate], *unresolved], len(items) - candidate, clone).encode("utf-8")) > MAX_BYTES:
            break
        shown = candidate
    return items[:shown], len(items) - shown


def _label(item: dict[str, Any]) -> str | None:
    """A match's label: a name item's span, the words of the prompt that matched it; an address or title item's
    title, None when it has none; cut at `LABEL_BYTES`. A retired global entry's, the one global entry's address item
    that carries a why, has none: the notice counts it and never shows it (AC-202)."""
    if item.get(GLOBAL) and item.get("class") == ADDRESS and item.get("why"):
        return None
    text = item["span"] if item.get("class") == NAME else item.get("title")
    return None if text is None else cut_title(text, LABEL_BYTES)[0]


def _line(matches: list[dict[str, Any]], shown: dict[int, str], groups: dict[str, list[str]],
          unresolved: list[str] = ()) -> str:
    count = f"{len(matches)} relevant"
    if shown:
        items = "; ".join(f'"{label}"' if matches[index].get(GLOBAL) else f'{matches[index]["address"]} "{label}"'
                          for index, label in sorted(shown.items()))
        more = len(matches) - len(shown)
        count += f": {items}" + (f" (+{more} more)" if more else "")
    parts = [count] if matches else []
    if groups:
        parts.append("did you mean " + ", ".join(f'{", ".join(addresses)} (for "{span}")'
                                                  for span, addresses in groups.items()))
    if unresolved:
        parts.append("not resolved: " + ", ".join(unresolved))
    return "tessr: " + "; ".join(parts)


def declared_unresolved(items: list[dict[str, Any]]) -> list[str]:
    """The unresolved spans of a declared prefix, in the note's order (ADR-22.2): what the notice names."""
    return [item["span"] for item in items
            if item.get("class") == UNRESOLVED and not item["why"].startswith(UNDECLARED)]


def notice(items: list[dict[str, Any]]) -> str:
    """The user's line (RUL-152, ADR-22): the matches as `<N> relevant: <item>; … (+<k> more)`, `<N>` counting every
    match of the note, shown or not, and `<k>` those left out, ` (+<k> more)` standing only when `<k>` is at least 1,
    or as `<N> relevant` alone when none is shown; then the near misses ("did you mean", the class the engine orders
    last) as `did you mean <address>, … (for "<span>")`, one group per span in the note's order, never cut or left
    out; the two parts joined by `; `.

    A match is shown as its address and its label in double quotes, or not at all: a match with no label (a retired
    global entry) is never shown. Matches are tried by class, name then title then address, each in the note's order,
    and one is shown only when the whole line, groups and count included, stays within `NOTICE_BYTES` bytes of UTF-8
    with it; a match left out does not stop a later one, and the shown ones read in the note's order.

    The line is never longer than the note. A line showing a match is within `NOTICE_BYTES`, fewer bytes than the
    note's fixed header alone. A line showing none holds its count and the near misses' addresses and spans, each of
    which the note holds on its own item line, and the note's fixed header is longer than the line's own words."""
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
            if len(_line(matches, shown, groups, unresolved).encode("utf-8")) > NOTICE_BYTES:
                del shown[index]
    return _line(matches, shown, groups, unresolved)


def hook_output(items: list[dict[str, Any]], not_shown: int, clone: str | None = None) -> dict[str, Any]:
    """Claude Code's `UserPromptSubmit` answer: the notice as `systemMessage`, the note as `additionalContext`; with no
    match, no near miss and no unresolved span of a declared prefix, the note alone, so the agent learns of the spans
    of an undeclared prefix and the user sees nothing (ADR-22.2)."""
    context = {"hookSpecificOutput": {"hookEventName": EVENT, "additionalContext": note(items, not_shown, clone)}}
    if all(item.get("class") == UNRESOLVED for item in items) and not declared_unresolved(items):
        return context
    return {"systemMessage": notice(items), **context}


SESSION_EVENT = "SessionStart"
NAME_BYTES = 64
"""The most bytes of UTF-8 a clone's name takes in the session's note; a longer one is cut (`cut_title`)."""


def session_output(clones: list[str] | None) -> dict[str, Any]:
    """Claude Code's `SessionStart` answer at a folder that is no Tessera clone (ADR-37.2.5): what lies below it, one
    clone, several, or none read past the search's bound (`clones` None), as a note for the agent, `additionalContext`,
    and a notice for the user, `systemMessage`. Each name is cut at `NAME_BYTES`, at most `NAMED_CLONES` of them are
    named, so the note stays within `MAX_BYTES`; the notice holds at most `NOTICE_BYTES`, the one clone's name cut
    further until it fits."""
    if clones is None:
        context = ("tessr: this folder is no Tessera clone, and the search for one below it stopped at "
                   f"{SEARCHED} entries. tessr and its MCP door read none here: run tessr inside the project's clone.")
        message = "tessr: no Tessera clone read here, the folder is too wide"
    elif len(clones) == 1:
        name = cut_title(clones[0], NAME_BYTES)[0]
        context = (f"tessr: this folder is no Tessera clone; tessr and its MCP door read the one below it, {name}, "
                   "and every path they print is relative to this folder.")
        message = _reading(clones[0])
    else:
        names = ", ".join(cut_title(clone, NAME_BYTES)[0] for clone in clones[:NAMED_CLONES])
        more = len(clones) - NAMED_CLONES
        context = (f"tessr: this folder is no Tessera clone, and {len(clones)} lie below it: {names}"
                   f"{f' (+{more} more)' if more > 0 else ''}. tessr and its MCP door read none of them here: run "
                   "tessr inside the one the task is about.")
        message = f"tessr: {len(clones)} Tessera clones below this folder, none read here"
    return {"systemMessage": message,
            "hookSpecificOutput": {"hookEventName": SESSION_EVENT, "additionalContext": context}}


def _reading(clone: str) -> str:
    """The notice naming the one clone read, its name cut until the notice holds at most `NOTICE_BYTES`: the notice
    with the name cut to `…` alone holds 55, so the cut ends."""
    limit = NAME_BYTES
    while True:
        line = f"tessr: reading the Tessera clone {cut_title(clone, limit)[0]}, below this folder"
        if len(line.encode("utf-8")) <= NOTICE_BYTES:
            return line
        limit -= 1
