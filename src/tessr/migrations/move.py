"""`tessr registry move <registry> [--path <path>] [--template <template>]`: move a registry's files keeping every id.
`--path` moves every tracked file below the old storage path to the same relative path below the new one (a file
registry: its one file), rewrites `registries.<key>.storage.path` in `.tessera/registries.toml`, and rewrites each
`citations.exclude` pattern whose prefix is the old path. `--template` moves each entry file to the new template's
rendering of its number and title, its whole directory with it when both renderings have a directory part, and
rewrites `registries.<key>.storage.file_name`. No citation is rewritten, since an address names an id, never a path; a markdown
link destination names a path exactly, so each one the moves change is rewritten to the moved path (`link_rewrites`,
RUL-125). The declarations are rewritten by the configuration's one editor (`config.detect.set_storage_key` and
`rewrite_patterns`); this module edits no TOML, and judges what each citation pattern matches after the move
(`judge_patterns`). The resulting commit is exactly the shape `check` judges by its own
configuration (UGD-7.1, a relocation)."""

from __future__ import annotations

import posixpath
from dataclasses import dataclass
from typing import Any

from ..documents.destinations import resolve
from ..config import wildmatch
from ..config.config import PATTERN_LISTS, REGISTRIES_FILE, ROOT, Registry
from ..config.template import BoundTemplate, Field
from ..citations.citations import markdown_links, rewrite
from ..documents.markdown import masked_form, split_lines
from ..documents.urls import README, PathUrl, UrlTemplates, written_path
from ..foundation.errors import Diagnostic, TesseraError, fail


@dataclass(frozen=True)
class Move:
    source: str
    target: str

    def to_json(self) -> dict[str, str]:
        return {"from": self.source, "to": self.target}


@dataclass(frozen=True)
class PatternLoss:
    """A pattern that no longer matches a moved file at its new path: one not under the old path, or one that
    named the file by its old name before `--template` renamed it, left as written or rewritten by its prefix.
    `pattern` is its value after the move; listed, never rewritten further."""

    list: str
    pattern: str
    source: str
    target: str

    def to_json(self) -> dict[str, str]:
        return {"list": self.list, "pattern": self.pattern, "from": self.source, "to": self.target}


def judge_patterns(before: dict[str, list[str]], after: dict[str, list[str]], planned: list[Move],
                   tracked: list[str]) -> list[PatternLoss]:
    """Each pattern of `citations.exclude` and `citations.history`, its value before the move (`before`) and after it
    (`after`, by position, rewritten or not), over the tracked files (`tracked`) and the tree the moves prepare: one
    that would match a file its value before did not match at
    that file's old path is refused `E-MOVE-PATTERN`; one, rewritten or not, that no longer matches a moved file at its
    new path is returned with its value after the move, to be listed."""
    landed = {move.source: move.target for move in planned}
    prepared = sorted({landed.get(path, path) for path in tracked}, key=lambda path: path.encode("utf-8", "surrogateescape"))
    widened: list[Diagnostic] = []
    losses: list[PatternLoss] = []
    for name in PATTERN_LISTS:
        for was, now in zip(before.get(name, []), after.get(name, [])):
            matched = {landed.get(path, path): path for path in tracked if wildmatch.matches(was, path)}
            matches = {path for path in prepared if wildmatch.matches(now, path)}
            more = [path for path in prepared if path in matches and path not in matched]
            if more:
                widened.append(Diagnostic(
                    "E-MOVE-PATTERN", f"{REGISTRIES_FILE}#citations.{name}",
                    f"after the move, the citations.{name} pattern {now} would match files it did not match before",
                    "every pattern matching the files it matched, moved", ", ".join(more),
                    "narrow the pattern in a commit of its own, then plan again"))
            losses += [PatternLoss(name, now, matched[path], path) for path in sorted(
                matched, key=lambda path: path.encode("utf-8", "surrogateescape")) if path not in matches]
    if widened:
        raise TesseraError(widened)
    return losses


@dataclass(frozen=True)
class Entry:
    """An entry file the move renders under the new template: its number, its locator and its name title,
    empty when its document has none or when its old name holds `{title}` text."""

    number: int
    locator: str
    title: str


def rendered(old: BoundTemplate, new: BoundTemplate, entry: Entry, slugs: str) -> str:
    """The entry's locator under the new template: the `{title}` text of its old name, else its title's slug."""
    text = old.title_text(entry.locator)
    return new.render_text(entry.number, text) if text is not None else new.render(entry.number, entry.title, slugs)


def untitled(registry: Registry, template: BoundTemplate, entries: list[Entry]) -> TesseraError | None:
    """`E-MOVE-TITLE` listing every entry the new `template` renders a `{title}` for while its old name holds none
    and its document has no name title, None when there is none: the move is refused whole."""
    if not any(isinstance(part, Field) and part.kind == "title" for part in template.template.parts):
        return None
    missing = [registry.repo_path(entry.locator) for entry in entries
               if not entry.title and registry.template.title_text(entry.locator) is None]
    if not missing:
        return None
    return TesseraError([Diagnostic("E-MOVE-TITLE", path, f"the template {template.source} renders a title the entry "
                                    "does not have", "a root title heading with a name title once its id lead is removed",
                                    "no root title heading, or an empty name title",
                                    f"give {path} a title, then plan the move again") for path in missing])


def moves(registry: Registry, tracked: list[str], target_path: str, template: BoundTemplate | None,
          entries: list[Entry]) -> list[Move]:
    """Every move, in source order. A file registry's file goes to `target_path`. A directory registry's entry files
    go to their rendering under `template` (when given), each with its whole directory when both renderings have a
    directory part and no other entry lives in the old one; every other tracked file keeps its path below the
    storage, re-rooted at `target_path`."""
    if registry.is_file:
        return [Move(path, target_path) for path in tracked if path == registry.path]
    locators = [registry.locator(path) for path in tracked if registry.holds(path)]
    planned: dict[str, str] = {}
    if template is not None:
        directories = [posixpath.dirname(entry.locator) for entry in entries]
        for entry, directory in zip(entries, directories):
            locator = rendered(registry.template, template, entry, registry.slugs)
            new_directory = posixpath.dirname(locator)
            planned[entry.locator] = locator
            if directory and new_directory and directories.count(directory) == 1:
                for other in locators:
                    if other != entry.locator and other.startswith(directory + "/"):
                        planned[other] = new_directory + other[len(directory):]
    out = []
    for locator in locators:
        source = registry.repo_path(locator)
        target = planned.get(locator, locator) if target_path == ROOT else f"{target_path}/{planned.get(locator, locator)}"
        if target != source:
            out.append(Move(source, target))
    return out


def duplicates(planned: list[Move]) -> list[str]:
    seen: dict[str, int] = {}
    for move in planned:
        seen[move.target] = seen.get(move.target, 0) + 1
    return sorted(target for target, count in seen.items() if count > 1)


@dataclass(frozen=True)
class LinkRewrite:
    """One markdown link destination a move changes: the linking file (its path before the move), the
    link's line and column, where its destination is written (line and character range), the destination as written
    before and after, whether it is rewritten (a history file and an excluded file are listed, never rewritten: C5
    judges neither, UGD-7.1), and the path it lands on, the moved target's."""

    path: str
    line: int
    column: int
    destination_line: int
    start: int
    end: int
    before: str
    after: str
    rewritten: bool
    target: str

    def to_json(self) -> dict[str, Any]:
        return {"path": self.path, "line": self.line, "column": self.column, "from": self.before, "to": self.after,
                "rewritten": self.rewritten}


class Relocated:
    """Where each tracked path lands after the moves: a moved file at its target; a directory every tracked file
    of which moves, each keeping its path relative to it below one new directory, at that directory."""

    def __init__(self, planned: list[Move], tracked: list[str]):
        self.files = {move.source: move.target for move in planned}
        self.tracked = set(tracked)
        self.directories = {parent for path in tracked for parent in _parents(path)}
        self._landed: dict[str, str | None] = {}

    def file(self, path: str) -> str:
        return self.files.get(path, path)

    def lands(self, path: str) -> bool:
        return path in self.tracked or path in self.directories

    def target(self, path: str) -> str | None:
        """Where the tracked path or directory `path` lands, None when neither it nor all of it moves."""
        if path in self.files:
            return self.files[path]
        if path == "" or path not in self.directories:
            return None
        if path not in self._landed:
            below = [name for name in self.tracked if name.startswith(path + "/")]
            landed = {self.files[name][:len(self.files[name]) - len(name) + len(path)] for name in below
                      if name in self.files and self.files[name].endswith(name[len(path):])}
            moved_all = all(name in self.files for name in below) and len(landed) == 1
            self._landed[path] = landed.pop() if moved_all else None
        return self._landed[path]


def _parents(path: str) -> list[str]:
    out = []
    parent = posixpath.dirname(path)
    while parent:
        out.append(parent)
        parent = posixpath.dirname(parent)
    return out


_UNSAFE = frozenset(" \t()<>\\%#?|`&")
_UNSAFE_BRACED = frozenset("\n<>\\%#?|`&")


def _written(path: str, braced: bool) -> str:
    """A path as a destination writes it: a character that would end the destination, split a table cell, or open a
    code span or an entity reference percent-encoded, so the rewrite cannot change how the rest of its file reads."""
    unsafe = _UNSAFE_BRACED if braced else _UNSAFE
    return "".join("".join(f"%{byte:02X}" for byte in char.encode("utf-8"))
                   if char in unsafe or ord(char) < 0x20 else char for char in path)


def _by_url(raw: str, destination: str, read: PathUrl, relocated: Relocated) -> tuple[str, str] | None:
    """The destination `raw`, a declared URL into the tree that reads as `destination`, with the path its target moves
    to in place of its own, every other byte kept, and that path; None where its target does not move. The URL of a
    folder whose `README.md` moves follows it to its new folder, while it is a `README.md` there."""
    path = read.resolved.path
    readme = relocated.files.get(posixpath.join(path, README)) if path not in relocated.files else None
    if readme is not None:
        landed = posixpath.dirname(readme) if posixpath.basename(readme) == README else None
    else:
        landed = relocated.target(path)
    if landed is None or landed == path:
        return None
    lead, written = destination[:read.start], destination[read.start:read.end]
    rest = raw[read.start:] if raw.startswith(lead) else destination[read.start:]
    cut = min((at for at in (rest.find("?"), rest.find("#")) if at >= 0), default=len(rest))
    return lead + written_path(landed) + ("/" if written.endswith("/") else "") + rest[cut:], landed


def link_rewrites(source: str, data: bytes, relocated: Relocated, rewritable: bool,
                  urls: UrlTemplates) -> list[LinkRewrite]:
    """Every link of the markdown file `source` (its bytes `data`, as git would commit them) whose destination the
    moves change: one whose resolved target moves, or, the file itself moving, one whose written path no longer
    reaches its unmoved target. The new destination keeps the link's form (relative to the linking file's new
    directory, or root-relative when written with `/`), its trailing `/`, and its `?query` and `#fragment` as written.
    A URL that a template of `urls` reads as a path of the tree has that path rewritten alone (`_by_url`).
    Any other destination that is external, resolves above the root or to nothing tracked, or names the file itself is left
    alone, and so is a link whose first character stands on a line a directive names, or in a directive's reason
    (ADR-7.2), which is no link."""
    lines = {line.number: line.text for line in split_lines(data)}
    moved_to = relocated.file(source)
    out = []
    for link in markdown_links(data):
        raw = lines[link.destination_line][link.destination_start:link.destination_end]
        braced = len(raw) >= 2 and raw.startswith("<") and raw.endswith(">")
        inner = raw[1:-1] if braced else raw
        resolved = resolve(source, link.destination)
        read = urls.read(link.destination) if resolved is None and urls.paths else None
        found = _by_url(inner, link.destination, read, relocated) if isinstance(read, PathUrl) else None
        if found is not None:
            after, landed = found
            out.append(LinkRewrite(source, link.line, link.column + 1, link.destination_line, link.destination_start,
                                   link.destination_end, raw, f"<{after}>" if braced else after, rewritable, landed))
        written_path = link.destination.split("#", 1)[0].split("?", 1)[0]
        if resolved is None or resolved.above_root or written_path == "" or not relocated.lands(resolved.path):
            continue
        landed = relocated.target(resolved.path) or resolved.path
        if resolve(moved_to, written_path).path == landed:
            continue
        new_path = ("/" + landed if written_path.startswith("/")
                    else posixpath.relpath(landed, posixpath.dirname(moved_to) or "."))
        if written_path.endswith("/") and not new_path.endswith("/"):
            new_path += "/"
        cut = min((index for index in (inner.find("?"), inner.find("#")) if index >= 0), default=len(inner))
        after = _written(new_path, braced) + inner[cut:]
        out.append(LinkRewrite(source, link.line, link.column + 1, link.destination_line, link.destination_start,
                               link.destination_end, raw, f"<{after}>" if braced else after, rewritable, landed))
    return out


def edits(links: list[LinkRewrite], path: str) -> list[tuple[int, int, int, str]]:
    """The rewrites of `path`'s rewritten links, in the shape `citations.rewrite` applies."""
    return [(link.destination_line, link.start, link.end, link.after) for link in links if link.path == path and link.rewritten]


def prove_same_entry(path: str, data: bytes, links: list[LinkRewrite]) -> None:
    """Refuse `E-MOVE-IDENTITY` unless the file of a moving entry, `data` its bytes as git would commit them, is the
    same entry after its link rewrites as before under the masked form, the proof the walk then follows the move
    by."""
    before = masked_form(data)
    if before is not None and masked_form(rewrite(data, edits(links, path))) == before:
        return
    if before is None:
        raise fail("E-MOVE-IDENTITY", path, "the entry's file has no masked form, so a move that rewrites its links "
                   "cannot keep it the same entry", "a file of valid UTF-8 holding no NUL byte",
                   "a byte that is not UTF-8, or a NUL byte",
                   f"make {path} valid UTF-8 without a NUL byte and commit it, then plan the move again")
    raise fail("E-MOVE-IDENTITY", path, "the link rewrites would change the moving entry outside its link "
               "destinations, so the move's step would not keep it the same entry",
               "the same bytes outside every link destination", "a change outside its link destinations",
               "report this file to the Tessera maintainers")
