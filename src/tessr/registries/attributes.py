"""The `merge=union` block of the root `.gitattributes` (ADR-26.2.18): one line per file of a File registry of table
rows and per file of the Global registry, whose rows git then merges by union, inside one block that `tessr setup
converge` writes and never removes a line from. A File registry of heading rows gets none: union there can move an
Entry's text under its neighbour's heading with no finding."""

from __future__ import annotations

from ..config.config import DesiredState
from ..documents.rows import TABLE

ATTRIBUTES_FILE = ".gitattributes"
BEGIN = "# tessera:begin (registry files whose rows git merges by union)"
OPENS = "# tessera:begin"
"""What recognises the block (ADR-26.2.11): a line beginning so; the rest of `BEGIN` is a note, never matched, and
names no command."""
END = "# tessera:end"
CLOSES = "# tessera:end"
"""What closes the block: a later line beginning so."""
UNION = "merge=union"
MESSAGE = "Merge registry rows by union"
"""The commit message the `next:` names (ADR-26.2.18)."""
_GLOB = "\\*?[]"
"""The characters a `.gitattributes` pattern reads as other than themselves, each written after a `\\`: a bracket's
close too, as git escapes it, so that the line reads as the path it names."""
_ESCAPES = {"\\": "\\\\", '"': '\\"', "\a": "\\a", "\b": "\\b", "\t": "\\t", "\n": "\\n", "\v": "\\v", "\f": "\\f",
            "\r": "\\r"}
"""git's C-quoting of a path (`quote_c_style`): these characters by name, any other control character in octal."""


def union_files(state: DesiredState) -> list[tuple[str, str]]:
    """Each `(key, path)` that merges by union, in the order converge takes them: every File registry of table rows in
    key order, then each file of the Global registry in the order declared."""
    found = [(key, registry.path) for key, registry in state.registries.items()
             if registry.is_file and registry.rows is not None and registry.rows.on == TABLE]
    if state.names is not None:
        found += [(state.names.key, path) for path in state.names.files]
    return found


def pattern(path: str) -> str:
    """The pattern matching `path` from the repository root and nothing else: `/`, then the path with each `\\`, `*`,
    `?`, `[` and `]` after a `\\`; C-quoted, git's quoted form, when it holds a space, a `"` or a control character."""
    escaped = "/" + "".join(f"\\{char}" if char in _GLOB else char for char in path)
    if not any(char in ' "' or ord(char) < 0x20 or ord(char) == 0x7F for char in escaped):
        return escaped
    return '"' + "".join(_ESCAPES.get(char) or (f"\\{ord(char):03o}" if ord(char) < 0x20 or ord(char) == 0x7F
                                                  else char) for char in escaped) + '"'


def line(path: str) -> str:
    return f"{pattern(path)} {UNION}"


def block_lines(text: str | None) -> tuple[str, ...] | None:
    """The lines inside `text`'s block, between its first line beginning `OPENS` and the next beginning `CLOSES`, a
    line's CR dropped; None when it holds no block."""
    if text is None:
        return None
    lines = [part.removesuffix("\r") for part in text.split("\n")]
    start = next((at for at, found in enumerate(lines) if found.startswith(OPENS)), None)
    if start is None:
        return None
    end = next((at for at in range(start + 1, len(lines)) if lines[at].startswith(CLOSES)), None)
    return None if end is None else tuple(lines[start + 1:end])


def written(text: str | None, files: list[tuple[str, str]]) -> tuple[str | None, list[tuple[str, str]]]:
    """`text`, the file's content (None when absent), with a line for each of `files` its block lacks, and the files
    added, in `files`' order. Each added line goes into the block, whose lines are then sorted by the path they name as
    UTF-8 bytes (a line naming none of `files` by its own text); no line is removed. With no block, one is written at
    the end of the file, after one empty line when the file does not end with one; the file is created when absent.
    `text` itself, and no file added, when every line is there."""
    held = block_lines(text)
    added = [(key, path) for key, path in files if line(path) not in (held or ())]
    if not added:
        return text, []
    named = {line(path): path for _, path in files}
    first = text.find("\n") if text else -1
    eol = "\r\n" if first > 0 and text[first - 1] == "\r" else "\n"
    body = sorted({*(held or ()), *(line(path) for _, path in added)},
                  key=lambda found: named.get(found, found).encode("utf-8", "surrogateescape"))
    if held is None:
        block = eol.join([BEGIN, *body, END]) + eol
        if not text:
            return block, added
        separator = "" if text.endswith(eol + eol) else eol if text.endswith(eol) else eol + eol
        return text + separator + block, added
    lines = text.split("\n")
    start = next(at for at, found in enumerate(lines) if found.removesuffix("\r").startswith(OPENS))
    end = next(at for at in range(start + 1, len(lines)) if lines[at].removesuffix("\r").startswith(CLOSES))
    inner = [f"{found}\r" if eol == "\r\n" else found for found in body]
    return "\n".join([*lines[:start + 1], *inner, *lines[end:]]), added
