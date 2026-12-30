"""Configuration: TOML parsing, validation against the published JSON Schema, semantic rules S1-S22,
and the desired state read from the default branch. The configuration is one file, `.tessera/registries.toml` (ADR-1)."""

from __future__ import annotations

import contextvars
import json
import re
import unicodedata
from dataclasses import dataclass, field, replace
from importlib import resources
from typing import Any, Callable, Iterable, Iterator

from .. import quantity
from ..documents.forms import (PARAGRAPH, PARAGRAPH_SHAPE, PARAGRAPH_SYNTAX, SHAPES, UNLABELLED_NONE, DocumentForm, LabelRule,
                              parse_syntax)
from ..documents.rows import DEFAULT_ROW_SYNTAX, HEADING, ID_KEY, TABLE, TEXT_KEY, RowForm, syntax_fields
from ..documents.shapes import Shape, shape_of, skeleton
from ..foundation.environment import Remembered
from ..foundation.errors import NOWHERE, Diagnostic, TesseraError, branch_in_next, fail, in_next, key_in_next, operand
from ..foundation.landing import (NAMED_DOCUMENTS, Changes, Files, after_operation, changes, folder_documents, free,
                                  land, literal, uncommitted)
from ..foundation.landing import commit as commit_line
from ..foundation.gitio import Git, Memo, Repository, failed, kept_property, remembered, remote_fault, scope_url_fault
from ..foundation.numbers import number_of
from ..foundation.opened import repair
from ..foundation import clonefiles, ownfiles, toml
from ..foundation.slug import DEFAULT_POLICY
from ..foundation.wire import REGISTRIES_FILE
from . import wildmatch
from .template import (DEFAULT_TEMPLATE, NOT_NUMBERED, NUMBERED, BoundTemplate, Folded, Outcome, check as check_name_template,
                       fold_key, number_in, parse_template, unportable)

STORAGE_KEYS = ("kind", "path", "file_name", "exclude", "candidates", "include")
SCHEMA_VERSION = 15
SCHEMA_FILE = f"schema/tessera-config-{SCHEMA_VERSION}.json"
RELEASED_SCHEMAS: dict[int, Callable[[dict[str, Any]], dict[str, Any]]] = {
    14: lambda document: {**document, "schema": SCHEMA_VERSION},
}
"""The reader of each released schema before this build's (ADR-6.2): a configuration of it, as `SCHEMA_VERSION` spells
the same one. A released schema is one that a `tessr` on the package index has carried; no reader is ever dropped, and
the build that raises `SCHEMA_VERSION` past a released one adds its entry here. A commit of the history, a foreign
tip and the base of `check --changed` alone are read through it (`current_spelling`), never the tree a build judges, nor the Desired state (ADR-1.2).
Schema 15 accepts every key of 14, whose reader changes the number alone."""
CHANGED_RULES: dict[int, tuple[str, ...]] = {15: ("E-SHAPE-",)}
"""The codes, by prefix, of the rules each schema brings or changes from the one before it (ADR-8.2): in a bump to it,
`check --changed` takes no finding of them for an old one (`rules_changed_since`). The build that raises
`SCHEMA_VERSION` adds its entry. Schema 15 changes the caps of C6."""

_SUPPORTED_KEYWORDS = {
    "$schema", "$id", "$defs", "$ref", "title", "description", "type", "const", "pattern",
    "minLength", "maxLength", "minimum", "maximum", "format", "properties", "required",
    "additionalProperties", "propertyNames", "minProperties", "items", "minItems", "maxItems", "uniqueItems",
}
_SUPPORTED_FORMATS = {
    "tessera-git-branch", "tessera-git-remote", "tessera-git-url", "tessera-storage-path", "tessera-name-template",
    "tessera-label-syntax", "tessera-exclude-pattern", "tessera-row-syntax", "tessera-citation-pattern",
    "tessera-debt-path", "tessera-include-path",
}
DIRECTORY = "directory"
FILE = "file"
ROOT = "."
"""The storage path of a directory Registry at the repository root (ADR-5.2), which declares `candidates = "named"`."""
LIST_MAX = 128_000
"""The most characters that a list of patterns holds in all, its strings alone, since each is matched against many
paths; and that the two lists of a storage (`PAIRED_LISTS`) hold together, since the paths of the one are matched against
the patterns of the other."""
MATCHED_FORMATS = {"tessera-exclude-pattern", "tessera-citation-pattern", "tessera-include-path"}
"""The formats of the strings of such a list. A list of paths that no pattern is matched against, as `citations.debt`, is
looked up and has no such limit."""
PAIRED_LISTS = ("include", "exclude")
LIST_RULE = "maxCharacters"
RESERVED_FOLDERS = (".git", ".tessera")
"""The folders whose content is no document a registry may hold: git's, and Tessera's configuration."""
CANDIDATES_ALL = "all"
CANDIDATES_NAMED = "named"
CANDIDATES_NUMBERED = "numbered"
"""A directory storage's `candidates` (ADR-5.2): every markdown file under its path (`"all"`, the default), exactly the
files its file-name template names (`"named"`), the only rule a storage at the root takes, or every markdown file whose
name holds a number in any form (`"numbered"`)."""
DURABLE = "durable"
TEMPORARY = "temporary"
ROW_KEYS = {HEADING: ("level", "syntax"), TABLE: ("column", "key", "title_column")}
_BARE_KEY = re.compile(r"^[A-Za-z0-9_-]+$")
_TOML_POSITION = re.compile(r"\(at line (\d+), column (\d+)\)")


# -- the schema document ----------------------------------------------------

def load_schema() -> dict[str, Any]:
    text = resources.files("tessr.config").joinpath(SCHEMA_FILE).read_text("utf-8")
    schema = json.loads(text)
    _check_schema_node(schema)
    return schema


def _check_schema_node(node: Any) -> None:
    if not isinstance(node, dict):
        return
    unknown = set(node) - _SUPPORTED_KEYWORDS
    if unknown:
        raise ValueError(f"schema uses unsupported keywords: {sorted(unknown)}")
    if node.get("format") is not None and node["format"] not in _SUPPORTED_FORMATS:
        raise ValueError(f"schema uses unsupported format: {node['format']}")
    for key in ("properties", "$defs"):
        for child in node.get(key, {}).values():
            _check_schema_node(child)
    for key in ("additionalProperties", "propertyNames", "items"):
        _check_schema_node(node.get(key))


def _anchored(pattern: str) -> re.Pattern[str]:
    # note: ECMA-262 `$` never matches before a final newline; Python's does, so `$` becomes `\Z`.
    if pattern.endswith("$") and not pattern.endswith("\\$"):
        pattern = pattern[:-1] + r"\Z"
    return re.compile(pattern)


# -- rendering helpers ----------------------------------------------------------

def dotted(path: tuple[str | int, ...]) -> str:
    """A key path as TOML writes it; an array index is written `[i]` after its key."""
    out = ""
    for part in path:
        if isinstance(part, int):
            out += f"[{part}]"
        else:
            out += ("." if out else "") + (part if _BARE_KEY.match(part) else json.dumps(part))
    return out


def _characters(listed: list[Any]) -> int:
    """The characters that the strings of `listed` hold."""
    return sum(len(element) for element in listed if isinstance(element, str))


def describe(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return f"the float {value}"
    if isinstance(value, dict):
        return "a table"
    if isinstance(value, list):
        return "an array"
    return f"a {type(value).__name__} value"


_TYPE_NAMES = {"string": "a string", "integer": "an integer", "object": "a table", "array": "an array",
               "boolean": "a boolean"}


def _has_type(value: Any, type_name: str) -> bool:
    if type_name == "string":
        return isinstance(value, str)
    if type_name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if type_name == "object":
        return isinstance(value, dict)
    if type_name == "array":
        return isinstance(value, list)
    if type_name == "boolean":
        return isinstance(value, bool)
    raise ValueError(f"unsupported schema type {type_name}")


# -- format checks ----------------------------------------------------------------

@dataclass(frozen=True)
class FormatContext:
    """What the format checks read from the clone: its git, its remotes, and each branch name git judged, so that
    the configurations one context validates (a history of them) ask git once per name."""
    git: Git
    remotes: tuple[str, ...]
    branch_names: dict[str, bool] = field(default_factory=dict, compare=False, hash=False)
    released: bool = False
    """Whether what is validated is a commit of the history, a foreign tip or the base of `check --changed` (ADR-8.2),
    where a configuration of a released schema is read too (`RELEASED_SCHEMAS`, ADR-6.2): never for the tree a build
    judges, nor the Desired state."""

    def valid_branch_name(self, name: str) -> bool:
        if name not in self.branch_names:
            self.branch_names[name] = self.git.valid_branch_name(name)
        return self.branch_names[name]


def check_storage_path(value: str) -> str | None:
    """Return why `value` is not an acceptable storage path, or None: `.` alone names the repository root (ADR-5.2)."""
    if value == ROOT:
        return None
    if value == "":
        return "an empty path"
    if value.startswith("/"):
        return "an absolute path"
    if "\\" in value:
        return "a backslash, which is not a POSIX separator"
    parts = value.split("/")
    if any(part == "" for part in parts):
        return "an empty path component"
    if any(part in (".", "..") for part in parts):
        return 'a "." or ".." component'
    if parts[0] in (".git", ".tessera"):
        return f"a path under {parts[0]}"
    return unportable(value)


def check_debt_path(value: str) -> str | None:
    """Why `value` is not one file's repository path as `citations.debt` lists it (ADR-7.2), or None: a path is
    matched byte for byte, so whatever names no file exactly, or names a folder, is refused."""
    if value == "":
        return "an empty path"
    if value.startswith("/"):
        return "an absolute path"
    if value.endswith("/"):
        return "a folder, which debt never lists: it lists each file"
    parts = value.split("/")
    if any(part == "" for part in parts):
        return "an empty path component"
    if any(part in (".", "..") for part in parts):
        return 'a "." or ".." component'
    return None


REMOTE_NAME_REFUSED = ("the configuration names a remote whose name Tessera does not give git: it begins with - or is "
                       "no valid ref component")
"""The refusal of an `[allocator] remote` that fails the name check (ADR-29.2.4), at `allocator.remote`."""
REMOTE_NAME_EXPECTED = "the name of one of this clone's remotes, which does not begin with - and is a valid ref component"
REMOTE_NAME_NEXT = 'set allocator.remote to the name of one of this clone\'s remotes, or to "" for Local mode, and land it'
"""The fixed `next:` of that refusal: it names no part of the value refused."""
SCOPE_URL_EXPECTED = "an https or ssh URL, or an absolute local path"
"""What a scope's `url` must be (ADR-33.2.3, `tessera-git-url`)."""


def _check_format(name: str, value: str, ctx: FormatContext) -> tuple[str, str, str] | None:
    """Return (message, expected, next) when `value` breaks format `name`."""
    if name == "tessera-git-branch":
        if ctx.valid_branch_name(value):
            return None
        return ("not a valid git branch name", "a valid git branch name", "use the name of the default branch, e.g. main")
    if name == "tessera-git-remote":
        if value != "" and remote_fault(value):
            return REMOTE_NAME_REFUSED, REMOTE_NAME_EXPECTED, REMOTE_NAME_NEXT
        if value == "" or value in ctx.remotes:
            return None
        configured = ", ".join(ctx.remotes) if ctx.remotes else "none"
        return (
            "the remote is not configured in this clone",
            f'"" (local mode) or a configured remote (configured: {configured})',
            missing_remote_next(value, tuple(ctx.remotes)),
        )
    if name == "tessera-git-url":
        if not scope_url_fault(value):
            return None
        return ("not a URL a scope is fetched from (ADR-33.2.3)", SCOPE_URL_EXPECTED,
                f"write the scope's url as {SCOPE_URL_EXPECTED}")
    if name == "tessera-storage-path":
        why = check_storage_path(value)
        if why is None:
            return None
        return (
            f"not an acceptable storage path ({why})",
            'a relative POSIX path, without "..", not under .git or .tessera, every component a portable name, or "." '
            "for the repository root",
            "write the directory relative to the repository root, e.g. docs/adr",
        )
    if name == "tessera-name-template":
        broken = check_name_template(value)
        if broken is None:
            return None
        return (
            f"not an acceptable file-name template ({broken.rule}: {broken.why})",
            "a template with one number field ({n} or {n:0W}), at most one {title} and one {PREFIX}, "
            "a relative POSIX path ending in .md (rules T1-T7)",
            'write the template like "{n:04}-{title}.md", or remove file_name for "{PREFIX}-{n}.md"',
        )
    if name == "tessera-label-syntax":
        if parse_syntax(value) is not None:
            return None
        return (
            "not an acceptable label syntax",
            "literals around exactly one {label} field, at most one number field ({n} or {n:0W}) and at most one "
            "prefix field ({PREFIX}), {id} counting as one of each, and a literal between every two fields; "
            "{{ and }} are literal braces, no other brace",
            'write the syntax like "{label}. ", " {{#{label}}}" or "{id}.{label} — "',
        )
    if name == "tessera-exclude-pattern":
        why = wildmatch.check(value)
        if why is None:
            return None
        return (
            f"not an acceptable exclude pattern ({why})",
            "a git wildmatch pattern relative to the storage path",
            'write the pattern like "README.md" or "drafts/**"',
        )
    if name == "tessera-citation-pattern":
        why = wildmatch.check(value)
        if why is None:
            return None
        return (
            f"not an acceptable citation pattern ({why})",
            "a git wildmatch pattern relative to the repository root",
            'write the pattern like "CHANGELOG.md" or "docs/history/**"',
        )
    if name == "tessera-debt-path":
        why = check_debt_path(value)
        if why is None:
            return None
        return (
            f"not one file's repository path ({why})",
            "the path of one file relative to the repository root, as git lists it, never a pattern or a folder",
            'write the path like "docs/notes.md", one entry per file',
        )
    if name == "tessera-include-path":
        why = check_debt_path(value)
        if why is None:
            return None
        return (
            f"not one file's path below the storage path ({why})",
            "the path of one file relative to the storage path, matched byte for byte, never a pattern or a folder",
            'write the path like "roadmap.md", one entry per file',
        )
    if name == "tessera-row-syntax":
        if syntax_fields(value) is not None:
            return None
        return (
            "not an acceptable row syntax",
            "literals around exactly one {id} and at most one {title} after it; {{ and }} are literal braces, "
            "no other brace",
            'write the syntax like "{id} — {title}" or "{id}: {title}"',
        )
    raise ValueError(f"unsupported format {name}")


def _named(char: str, article: str) -> str:
    """A character as a refusal names it: a tab and a space by name after `article`, any other by its code point and
    Unicode name."""
    if char in _CHARACTER_WORDS:
        return f"{article} {_CHARACTER_WORDS[char]}"
    name = unicodedata.name(char, "")
    return f"U+{ord(char):04X}" + (f" {name}" if name else "")


_CHARACTER_WORDS = {"\t": "tab", " ": "space"}


def _display_string_defect(pattern: re.Pattern[str], value: str, key: str) -> tuple[str, str]:
    """The first defect of a non-empty `value` its display-string `pattern` refuses, as `found` and `next`:
    a character the pattern refuses anywhere, by its position, else one it refuses at the start or at the end. Each is
    asked of the pattern itself, a character between two letters and at either end of a letter, so the rule is the
    schema's alone."""
    for position, char in enumerate(value, start=1):
        if pattern.search(f"a{char}a") is None:
            where = f"at character {position}"
            return f"{_named(char, 'a')} {where}", f"remove {_named(char, 'the')} {where} from {key}"
    char, where = (value[0], "at the start") if pattern.search(f"{value[0]}a") is None else (value[-1], "at the end")
    return f"{_named(char, 'a')} {where}", f"remove {_named(char, 'the')} {where} of {key}"


_PATTERN_DEFECTS = {"displayString": _display_string_defect}
"""For a `$defs` string whose `description` states its pattern's rule in words, the function naming what a refused
value breaks: the refusal then reads that description as `expected`, never the pattern."""


# -- the validator ---------------------------------------------------------------

class SchemaValidator:
    """Interprets the subset of JSON Schema the published schema uses, reporting every defect."""

    def __init__(self, root: dict[str, Any], file_label: str, ctx: FormatContext):
        self._root = root
        self._file = file_label
        self._ctx = ctx

    def _resolve(self, node: dict[str, Any]) -> dict[str, Any]:
        name = self._defined(node)
        return node if name is None else self._root["$defs"][name]

    @staticmethod
    def _defined(node: dict[str, Any]) -> str | None:
        """The `$defs` name `node`'s `$ref` names, or None for a node without one."""
        ref = node.get("$ref")
        if ref is None:
            return None
        prefix = "#/$defs/"
        if not ref.startswith(prefix):
            raise ValueError(f"unsupported $ref {ref}")
        return ref[len(prefix):]

    def _diag(self, path: tuple[str, ...], rule: str, message: str, expected: str, found: str, next_action: str) -> Diagnostic:
        return Diagnostic("E-CONFIG-SCHEMA", f"{self._file}#{dotted(path)}", message, expected, found, next_action, rule,
                          path=self._file)

    def validate(self, node: dict[str, Any], value: Any, path: tuple[str, ...]) -> Iterator[Diagnostic]:
        name = self._defined(node)
        node = self._resolve(node)
        type_name = node.get("type")
        if type_name is not None and not _has_type(value, type_name):
            yield self._diag(path, "type", "wrong type", _TYPE_NAMES[type_name], describe(value),
                             f"write {dotted(path)} as {_TYPE_NAMES[type_name]}")
            return
        if "const" in node and value != node["const"]:
            yield self._diag(path, "const", "unsupported value", describe(node["const"]), describe(value),
                             self._const_next(path, node["const"], value))
        if isinstance(value, str):
            yield from self._validate_string(node, value, path, name)
        if isinstance(value, int) and not isinstance(value, bool) and "minimum" in node and value < node["minimum"]:
            yield self._diag(path, "minimum", "value too small", f"an integer >= {node['minimum']}", describe(value),
                             f"set {dotted(path)} to at least {node['minimum']}")
        if isinstance(value, int) and not isinstance(value, bool) and "maximum" in node and value > node["maximum"]:
            yield self._diag(path, "maximum", "value too large", f"an integer <= {node['maximum']}", describe(value),
                             f"set {dotted(path)} to at most {node['maximum']}")
        if isinstance(value, dict):
            yield from self._validate_table(node, value, path)
        if isinstance(value, list):
            yield from self._validate_array(node, value, path)

    def _validate_array(self, node: dict[str, Any], value: list[Any], path: tuple[str | int, ...]) -> Iterator[Diagnostic]:
        if node.get("items", {}).get("format") in MATCHED_FORMATS and _characters(value) > LIST_MAX:
            yield self._too_long([path], _characters(value))
            return
        if "minItems" in node and len(value) < node["minItems"]:
            yield self._diag(path, "minItems", "array has too few elements",
                             f"at least {quantity(node['minItems'], 'element', 'elements')}",
                             quantity(len(value), "element", "elements"),
                             f"add at least {quantity(node['minItems'], 'element', 'elements')} to {dotted(path)}")
        if "maxItems" in node and len(value) > node["maxItems"]:
            yield self._diag(path, "maxItems", "array has too many elements",
                             f"at most {quantity(node['maxItems'], 'element', 'elements')}",
                             quantity(len(value), "element", "elements"), f"remove elements from {dotted(path)}")
        if node.get("uniqueItems"):
            firsts: dict[str, int] = {}  # By what each writes: a list or a table has no hash, and JSON no date.
            for index, element in enumerate(value):
                first = firsts.setdefault(json.dumps(element, default=lambda day: {type(day).__name__: str(day)}), index)
                if first != index:
                    yield self._diag(path + (index,), "uniqueItems", "duplicate element",
                                     f"an element unlike every other of {dotted(path)}",
                                     f"{describe(element)}, already at {dotted(path + (first,))}",
                                     f"remove {dotted(path + (index,))}")
        if "items" in node:
            for index, element in enumerate(value):
                yield from self.validate(node["items"], element, path + (index,))

    def _too_long(self, lists: list[tuple[str | int, ...]], held: int) -> Diagnostic:
        """The finding of `lists`, whose strings hold `held` characters, more than `LIST_MAX`, at the first of them.
        Nothing in them is read: neither each pattern, nor what the rules compare it with."""
        named = " and ".join(map(dotted, lists))
        shorter = {key[-1]: f"shorten {dotted(key)}: one pattern can stand for many files, or remove what matches none"
                   for key in lists}
        if "include" in shorter:
            shorter["include"] = (f"shorten {dotted(next(key for key in lists if key[-1] == 'include'))}: it names each "
                                  "file by its path, so remove those that are gone and those that are records without it")
        return self._diag(lists[0], LIST_RULE,
                          f"the list {named} is too long" if len(lists) == 1 else f"the lists {named} are too long together",
                          f"at most {quantity(LIST_MAX, 'character', 'characters')} in all "
                          f"{'its' if len(lists) == 1 else 'their'} strings", quantity(held, "character", "characters"),
                          shorter[lists[0][-1]])

    def _validate_string(self, node: dict[str, Any], value: str, path: tuple[str, ...],
                         name: str | None) -> Iterator[Diagnostic]:
        if "minLength" in node and len(value) < node["minLength"]:
            yield self._diag(path, "minLength", "value too short",
                             f"at least {quantity(node['minLength'], 'character', 'characters')}",
                             quantity(len(value), "character", "characters"), f"write a longer {dotted(path)}")
        if "maxLength" in node and len(value) > node["maxLength"]:
            yield self._diag(path, "maxLength", "value too long",
                             f"at most {quantity(node['maxLength'], 'character', 'characters')}",
                             quantity(len(value), "character", "characters"), f"shorten {dotted(path)}")
        if "pattern" in node and not _anchored(node["pattern"]).search(value):
            if name in _PATTERN_DEFECTS:
                found, next_action = _PATTERN_DEFECTS[name](_anchored(node["pattern"]), value, dotted(path))
                yield self._diag(path, "pattern", "value does not match the required pattern", node["description"],
                                 found, next_action)
            elif "description" in node:
                yield self._diag(path, "pattern", "value does not match the required pattern", node["description"],
                                 describe(value), f"rewrite {dotted(path)} as {node['description']}")
            else:
                yield self._diag(path, "pattern", "value does not match the required pattern",
                                 f"a string matching {node['pattern']}", describe(value),
                                 f"rewrite {dotted(path)} to match {node['pattern']}")
        if "format" in node:
            broken = _check_format(node["format"], value, self._ctx)
            if broken is not None:
                message, expected, next_action = broken
                yield self._diag(path, "format", message, expected, describe(value), next_action)

    def _validate_table(self, node: dict[str, Any], value: dict[str, Any], path: tuple[str, ...]) -> Iterator[Diagnostic]:
        properties = node.get("properties", {})
        for key in node.get("required", []):
            if key not in value:
                yield self._diag(path + (key,), "required", f"missing required key {key}", f"key {key}",
                                 "nothing", f"add {key} to {self._section(path)}")
        if "minProperties" in node and len(value) < node["minProperties"]:
            yield self._diag(path, "minProperties", "table has too few entries",
                             f"at least {quantity(node['minProperties'], 'entry', 'entries')}",
                             quantity(len(value), "entry", "entries"),
                             f"declare at least {quantity(node['minProperties'], 'entry', 'entries')} under "
                             f"[{dotted(path)}]")
        names = node.get("propertyNames")
        additional = node.get("additionalProperties", True)
        paired = [key for key in PAIRED_LISTS if key in properties and isinstance(value.get(key), list)]
        paired.sort(key=lambda key: -_characters(value[key]))
        held = sum(_characters(value[key]) for key in paired)
        unread = paired if len(paired) == 2 and held > LIST_MAX else []
        if unread:
            yield self._too_long([path + (key,) for key in unread], held)
        for key, child in value.items():
            if key in unread:
                continue
            child_path = path + (key,)
            if names is not None:
                names_node = self._resolve(names)
                if not _anchored(names_node["pattern"]).search(key):
                    yield self._diag(child_path, "propertyNames", "invalid key name",
                                     f"a key matching {names_node['pattern']}", describe(key),
                                     "rename the key to lowercase letters, digits and dashes")
                    continue
            if key in properties:
                yield from self.validate(properties[key], child, child_path)
            elif additional is False:
                yield self._diag(child_path, "additionalProperties", f"unknown key {key}",
                                 "one of " + ", ".join(properties), f"key {key}",
                                 self._unknown_key_next(key, path))
            elif isinstance(additional, dict):
                yield from self.validate(additional, child, child_path)

    def _section(self, path: tuple[str, ...]) -> str:
        return f"[{dotted(path)}]" if path else self._file

    @staticmethod
    def _const_next(path: tuple[str, ...], const: Any, value: Any) -> str:
        """The next action for a value other than the schema's constant: the constant, but for a `schema` newer than
        this tool's, which is never lowered (`newer_next`)."""
        if path == ("schema",) and type(value) is int and value > SCHEMA_VERSION:
            return newer_next(value)
        return f"set {dotted(path)} = {describe(const)}"

    def _unknown_key_next(self, key: str, path: tuple[str, ...]) -> str:
        if len(path) == 2 and path[0] == "registries" and key in STORAGE_KEYS:
            return f"move {key} into [{dotted(path + ('storage',))}]: a registry's storage is its storage table"
        if path == () and key == "storage":
            return "move each storage.<key> entry to [registries.<key>.storage]"
        return f"remove {in_next(key, 'the key named above')} from {self._section(path)}"


# -- parsing --------------------------------------------------------------------------

def parse_toml(file_label: str, data: bytes) -> tuple[dict[str, Any] | None, list[Diagnostic]]:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        return None, [Diagnostic("E-CONFIG-SYNTAX", f"{file_label}:1:1", "the file is not UTF-8",
                                 "UTF-8 text", f"an undecodable byte at offset {exc.start}",
                                 "save the file as UTF-8", "syntax", path=file_label)]
    try:
        return toml.loads(text), []
    except toml.TOMLDecodeError as exc:
        reason = str(exc)
        position = _TOML_POSITION.search(reason)
        if position:
            line, col = position.group(1), position.group(2)
        else:
            line = str(text.count("\n") + 1)
            col = str(len(text) - text.rfind("\n"))
        detail = _TOML_POSITION.sub("", reason).replace("(at end of document)", "").strip()
        return None, [Diagnostic("E-CONFIG-SYNTAX", f"{file_label}:{line}:{col}", "the TOML does not parse",
                                 "valid TOML", detail, "fix the TOML syntax at that position", "syntax",
                                 path=file_label)]


# -- semantic rules ------------------------------------------------------------------

def _storages(reg: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    """Each declared registry's `storage` table that is a table, by key."""
    registries = reg.get("registries") if isinstance(reg, dict) else None
    if not isinstance(registries, dict):
        return {}
    return {key: decl["storage"] for key, decl in registries.items()
            if isinstance(decl, dict) and isinstance(decl.get("storage"), dict)}


def _semantic(reg: dict[str, Any] | None, schema_errors: list[Diagnostic]) -> list[Diagnostic]:
    flagged = {diag.location for diag in schema_errors}
    out: list[Diagnostic] = []

    def sem(file_label: str, path: tuple[str, ...], rule: str, message: str, expected: str, found: str, next_action: str) -> None:
        out.append(Diagnostic("E-CONFIG-SEMANTIC", f"{file_label}#{dotted(path)}", message, expected, found, next_action, rule,
                              path=file_label))

    registries = reg.get("registries") if isinstance(reg, dict) else None
    registries = registries if isinstance(registries, dict) else None
    storage = _storages(reg)

    if registries is not None:
        first_owner: dict[str, str] = {}
        for key in sorted(registries):
            entry = registries[key]
            prefix = entry.get("prefix") if isinstance(entry, dict) else None
            if not isinstance(prefix, str):
                continue
            if prefix in first_owner:
                sem(REGISTRIES_FILE, ("registries", key, "prefix"), "S1", "prefix already used by another registry",
                    "a prefix unique across registries",
                    f"{describe(prefix)}, also the prefix of registries.{first_owner[prefix]}",
                    "choose a different prefix for one of the two registries")
            else:
                first_owner[prefix] = key

    glob = reg.get("global") if isinstance(reg, dict) else None
    if isinstance(glob, dict) and registries is not None:
        prefix = glob.get("prefix", GLOBAL_PREFIX)
        key = glob.get("key", GLOBAL_KEY)
        owners = {decl.get("prefix"): name for name, decl in sorted(registries.items())
                  if isinstance(decl, dict) and isinstance(decl.get("prefix"), str)}
        if isinstance(prefix, str) and prefix in owners and f"{REGISTRIES_FILE}#global.prefix" not in flagged:
            sem(REGISTRIES_FILE, ("global", "prefix"), "S1", "prefix already used by a registry",
                "a prefix unique across the registries and the global registry",
                f"{describe(prefix)}, also the prefix of registries.{owners[prefix]}",
                "choose a different prefix for the global registry or for that registry")
        if isinstance(key, str) and key in registries and f"{REGISTRIES_FILE}#global.key" not in flagged:
            sem(REGISTRIES_FILE, ("global", "key"), "S14", "the global registry's key is a registry's key",
                "a key no registry declares: the two would share one ledger", f"{describe(key)}, also registries.{key}",
                "choose another key for the global registry, or keep its ledger's key by renaming the registry")

    citations = reg.get("citations") if isinstance(reg, dict) else None
    debt = citations.get("debt") if isinstance(citations, dict) else None
    if isinstance(debt, list):
        first: dict[str, int] = {}
        for index, path in enumerate(debt):
            if not isinstance(path, str):
                continue
            if path not in first:
                first[path] = index
            elif f"{REGISTRIES_FILE}#{dotted(('citations', 'debt', index))}" not in flagged:
                sem(REGISTRIES_FILE, ("citations", "debt", index), "S15", "a file listed twice in citations.debt",
                    "each file listed once", f"{describe(path)}, already at `citations.debt[{first[path]}]`",
                    f"remove `citations.debt[{index}]`")

    if storage:
        paths: list[tuple[str, str, str]] = []
        naming: dict[str, BoundTemplate | None] = {}
        for key in sorted(storage):
            entry = storage[key]
            path = entry.get("path")
            kind = entry.get("kind")
            location = f"{REGISTRIES_FILE}#{dotted(_storage_path(key, 'path'))}"
            if isinstance(path, str) and location not in flagged:
                paths.append((key, path, kind if kind in (DIRECTORY, FILE) else DIRECTORY))
                naming[key] = _named_template(registries.get(key) if isinstance(registries, dict) else None, entry,
                                              flagged, key)
                if kind == FILE and not path.endswith(CANDIDATE_SUFFIX):
                    sem(REGISTRIES_FILE, _storage_path(key, "path"), "S8", "a file registry's path is not a markdown file",
                        "a relative path to one .md file", describe(path), "name the registry's .md file")
                if path == ROOT and kind != FILE and entry.get("candidates", CANDIDATES_ALL) != CANDIDATES_NAMED \
                        and f"{REGISTRIES_FILE}#{dotted(_storage_path(key, 'candidates'))}" not in flagged:
                    sem(REGISTRIES_FILE, _storage_path(key, "path"), "S3",
                        "a storage at the repository root holds every markdown file of the repository",
                        'candidates = "named" beside path = ".", so that only the files the template names are '
                        "candidates", f'path = "." with candidates = "{entry.get("candidates", CANDIDATES_ALL)}"',
                        f'set candidates = "named" in [registries.{key_in_next(key)}.storage]')
        keys = [fold_key(path) for _, path, _ in paths]
        # A path that several registries hold is compared with the others once, by the first of them, which each of the
        # rest is refused against alone: the file is refused for each as it is, and its findings grow as it does.
        first: dict[str, int] = {}
        for index, folded in enumerate(keys):
            first.setdefault(folded, index)
        alone = list(first.values())
        folders = _Folders(first)
        within: list[set[int]] = [{first[folded]} - {index} for index, folded in enumerate(keys)]
        for index in alone:
            for at in folders.holding(keys[index]):
                if alone[at] != index:
                    within[max(index, alone[at])].add(min(index, alone[at]))
        for index, (key, path, kind) in enumerate(paths):
            folded = keys[index]
            for at in sorted(within[index]):
                (other_key, other_path, other_kind), other_folded = paths[at], keys[at]
                if _overlap(folded, other_folded, naming.get(key), naming.get(other_key)):
                    relation = ("equals" if path == other_path else "equals under case folding and NFC"
                                if folded == other_folded else
                                "is inside" if _below(folded, other_folded) else "contains")
                    inner = kind if _below(folded, other_folded) else other_kind
                    if FILE in (kind, other_kind) and inner == FILE and folded != other_folded:
                        sem(REGISTRIES_FILE, _storage_path(key, "path"), "S8",
                            "a file registry's file lies inside another registry's storage path",
                            "a file registry's path outside every directory registry",
                            f"{describe(path)}, which {relation} {dotted(_storage_path(other_key, 'path'))} "
                            f"{describe(other_path)}",
                            "move the file registry's file out of the directory registry")
                        continue
                    outer = other_key if _below(folded, other_folded) else key
                    every = folded != other_folded and storage[outer].get("candidates", CANDIDATES_ALL) != CANDIDATES_NAMED
                    sem(REGISTRIES_FILE, _storage_path(key, "path"), "S3", "storage paths overlap",
                        "a path disjoint from every other storage path",
                        f"{describe(path)}, which {relation} {dotted(_storage_path(other_key, 'path'))} "
                        f"{describe(other_path)}",
                        f"give each registry its own directory, or have registries.{key_in_next(outer)} hold only the "
                        'files its template names: candidates = "named" in its storage table' if every
                        else "give each registry its own directory, neither inside the other")

    if isinstance(glob, dict) and isinstance(glob.get("files"), list):
        stored = [(key, entry.get("path"), entry.get("kind")) for key, entry in sorted(storage.items())
                  if isinstance(entry.get("path"), str)]
        folders = _Folders(fold_key(path) for _, path, _ in stored)
        seen: dict[str, int] = {}
        for index, path in enumerate(glob["files"]):
            location = ("global", "files", index)
            if not isinstance(path, str) or f"{REGISTRIES_FILE}#{dotted(location)}" in flagged:
                continue
            folded = fold_key(path)
            if not path.endswith(CANDIDATE_SUFFIX):
                sem(REGISTRIES_FILE, location, "S14", "a declaring file is not a markdown file",
                    "a relative path to one .md file", describe(path), "name a .md file holding the names table")
            elif folded in seen:
                sem(REGISTRIES_FILE, location, "S14", "two declaring files are one file under case folding and NFC",
                    "declaring files distinct under full case folding and NFC (UGD-16.1)",
                    f"{describe(path)}, also global.files[{seen[folded]}]", "name each declaring file once")
            else:
                seen[folded] = index
                for key, other, kind in (stored[at] for at in folders.holding(folded)):
                    other_folded = fold_key(other)
                    if folded == other_folded or _below(folded, other_folded) and _among(
                            folded, other_folded, _named_template(registries.get(key) if isinstance(registries, dict)
                                                                  else None, storage[key], flagged, key)):
                        relation = "is" if folded == other_folded else "is inside"
                        sem(REGISTRIES_FILE, location, "S14", "a declaring file lies in a registry's storage",
                            "a declaring file outside every registry's storage path",
                            f"{describe(path)}, which {relation} {dotted(_storage_path(key, 'path'))} {describe(other)} "
                            f"({kind})",
                            "move the declaring file out of the registry's storage")
                        break
    if isinstance(glob, dict):
        rows = glob.get("rows")
        if (isinstance(rows, dict) and isinstance(rows.get("aliases"), str) and rows.get("aliases") == rows.get("column")
                and f"{REGISTRIES_FILE}#global.rows.aliases" not in flagged):
            sem(REGISTRIES_FILE, ("global", "rows", "aliases"), "S14", "the aliases column is the name column",
                "an aliases column other than the name column", describe(rows["aliases"]),
                "name the column that holds the aliases, or remove `aliases`")
    out.extend(_include_rules(registries, storage, glob, flagged))
    return out


def _include_rules(registries: Any, storage: dict[str, dict[str, Any]], glob: Any, flagged: set[str]
                   ) -> list[Diagnostic]:
    """S3, S8 and S14 on the paths a directory storage's `include` lists, each a candidate whatever the template names
    (ADR-26.2.26.3): none is a candidate of another directory registry (`_holds`), a File registry's file nor a
    declaring file, compared as S3 compares two storage paths. Each break is located at its entry of `include`, whose
    `next:` removes it from there, and names the first that holds the file (ADR-40.2.2): of those that list
    it, each after the first is refused; of those on one path, which S3 refuses, the first alone is asked."""
    held: dict[str, dict[str, tuple[str, str, str]]] = {}
    for key, entry in sorted(storage.items()):
        location = _storage_path(key, "path")
        if entry.get("kind") == FILE and isinstance(entry.get("path"), str) \
                and f"{REGISTRIES_FILE}#{dotted(location)}" not in flagged:
            held.setdefault(fold_key(entry["path"]), {}).setdefault(
                "S8", ("S8", "the file of a file registry", f"{dotted(location)} {describe(entry['path'])}"))
    files = glob.get("files") if isinstance(glob, dict) else None
    for index, path in enumerate(files if isinstance(files, list) else ()):
        location = ("global", "files", index)
        if isinstance(path, str) and f"{REGISTRIES_FILE}#{dotted(location)}" not in flagged:
            held.setdefault(fold_key(path), {}).setdefault(
                "S14", ("S14", "a declaring file of the global registry", f"{dotted(location)} {describe(path)}"))
    folders = {key: entry for key, entry in sorted(storage.items()) if entry.get("kind") != FILE
               and isinstance(entry.get("path"), str)
               and f"{REGISTRIES_FILE}#{dotted(_storage_path(key, 'path'))}" not in flagged}
    holders = {key: _candidate_reader(registries.get(key) if isinstance(registries, dict) else None, entry, flagged, key)
               for key, entry in folders.items()}
    order = list(folders)
    first: dict[str, int] = {}
    for at, entry in enumerate(folders.values()):
        first.setdefault(fold_key(entry["path"]), at)
    alone, above = list(first.values()), _Folders(first)
    listing: dict[str, int] = {}
    for at, entry in enumerate(folders.values()):
        include = entry.get("include")
        for listed in include if isinstance(include, list) else ():
            if isinstance(listed, str):
                listing.setdefault(_listed_path(entry["path"], listed), at)
    out: list[Diagnostic] = []
    for own, (key, entry) in enumerate(folders.items()):
        under, include = entry["path"], entry.get("include")
        if not isinstance(include, list):
            continue
        for index, listed in enumerate(include):
            location = f"{REGISTRIES_FILE}#{dotted((*_storage_path(key, 'include'), index))}"
            if not isinstance(listed, str) or location in flagged:
                continue
            path, written = _listed_path(under, listed), listed if under == ROOT else f"{under}/{listed}"
            lister = listing[path]
            holder = next((order[at] for at in sorted({lister, *(alone[found] for found in above.holding(path))})
                           if at != own and (at == lister < own
                                             or _holds(path, written, folders[order[at]], holders[order[at]]))), None)
            holding = [("S3", "a file another directory registry holds",
                        f"{dotted(_storage_path(holder, 'path'))} {describe(folders[holder]['path'])}")] if holder else []
            out += [Diagnostic("E-CONFIG-SEMANTIC", location, f"a path include lists is {what}",
                               "each include path the file of no other registry", f"{describe(listed)}, the file of "
                               f"{where}", f"remove it from include in [registries.{key_in_next(key)}.storage]", rule,
                               path=REGISTRIES_FILE)
                    for rule, what, where in [*holding, *held.get(path, {}).values()]]
    return out


def _listed_path(under: str, listed: str) -> str:
    """The folded repository path of `listed`, an entry of the `include` of the storage at `under`."""
    return fold_key(listed if under == ROOT else f"{under}/{listed}")


def _candidate_reader(decl: Any, storage: dict[str, Any], flagged: set[str], key: str) -> Registry | None:
    """The Registry of a directory storage as `Registry.is_candidate` reads it; None where its prefix or its file-name
    template is refused already."""
    template = _bound_template(decl, storage, flagged, key)
    if template is None:
        return None
    exclude = storage.get("exclude")
    patterns = tuple(pattern for pattern in (exclude if isinstance(exclude, list) else ())
                     if isinstance(pattern, str) and wildmatch.check(pattern) is None)
    return make_registry(key, decl["prefix"], "", 1, storage["path"], template.source, exclude=patterns,
                         candidates=storage["candidates"] if storage.get("candidates") in (CANDIDATES_NAMED, CANDIDATES_NUMBERED)
                         else CANDIDATES_ALL)


def _holds(folded: str, path: str, storage: dict[str, Any], holder: Registry | None) -> bool:
    """Whether the file at `path`, folded `folded`, which its `include` does not list, is a candidate of the directory
    storage `storage` (ADR-5.2): one below its path, the folders compared as S3 compares them, that `holder` reads as
    one."""
    under = storage["path"]
    if holder is None or not _below(folded, fold_key(under)):
        return False
    below = path if under == ROOT else "/".join(path.split("/")[under.count("/") + 1:])
    return holder.is_candidate(holder.repo_path(below))


class _Folders:
    """The folded paths `paths`, by place, asked which of them hold another, with no comparison of each to each
    (ADR-40.2.2): a tree of their components, the root's at its head."""

    def __init__(self, paths: Iterable[str]):
        self._head: tuple[dict[str, Any], list[int]] = ({}, [])
        for at, path in enumerate(paths):
            node = self._head
            for part in path.split("/") if path != ROOT else ():
                node = node[0].setdefault(part, ({}, []))
            node[1].append(at)

    def holding(self, folded: str) -> list[int]:
        """The places of the paths that `folded` equals or lies under (`_below`), in order."""
        node, found = self._head, [*self._head[1]]
        for part in folded.split("/") if folded != ROOT else ():
            node = node[0].get(part)
            if node is None:
                break
            found += node[1]
        return sorted(found)


def _below(folded: str, outer: str) -> bool:
    """Whether the folded path `folded` lies under the folded storage path `outer`, the root holding every path."""
    return outer == ROOT and folded != ROOT or folded.startswith(outer + "/")


def _among(folded: str, outer: str, named: BoundTemplate | None) -> bool:
    """Whether a path under the storage `outer` lies among the files it may hold (ADR-5.2, UGD-15): any, unless the
    storage is `"named"` (`named`, its template), whose template's first component must match the path's first
    component below `outer`."""
    if named is None:
        return True
    below = folded if outer == ROOT else folded[len(outer) + 1:]
    return named.names_component(below.split("/", 1)[0])


def _overlap(folded: str, other: str, named: BoundTemplate | None, other_named: BoundTemplate | None) -> bool:
    """Rule S3 between two folded storage paths (UGD-15): equal, or one under the other where the outer one may hold
    it (`_among`), each storage's template given when it is `"named"`."""
    if folded == other:
        return True
    if _below(folded, other):
        return _among(folded, other, other_named)
    return _below(other, folded) and _among(other, folded, named)


def _named_template(decl: Any, storage: dict[str, Any], flagged: set[str], key: str) -> BoundTemplate | None:
    """The bound file-name template of a valid directory storage declaring `candidates = "named"` (ADR-5.2), None for
    any other: S3 and S14 read such a storage by the files its template names."""
    return _bound_template(decl, storage, flagged, key) if storage.get("candidates") == CANDIDATES_NAMED else None


def _bound_template(decl: Any, storage: dict[str, Any], flagged: set[str], key: str) -> BoundTemplate | None:
    """The bound file-name template of a valid directory storage, None for any other."""
    if storage.get("kind") == FILE or not isinstance(decl, dict) or not isinstance(decl.get("prefix"), str):
        return None
    source = storage.get("file_name", DEFAULT_TEMPLATE)
    if not isinstance(source, str) or f"{REGISTRIES_FILE}#{dotted(_storage_path(key, 'file_name'))}" in flagged \
            or check_name_template(source) is not None:
        return None
    return parse_template(source).bind(decl["prefix"])


def _storage_path(key: str, *names: str) -> tuple[str, ...]:
    return ("registries", key, "storage", *names)


def _label_rules(reg: dict[str, Any] | None, flagged: set[str]) -> list[Diagnostic]:
    """S22 (UGD-15.8, ADR-4.2): what a label rule carries under its `on`, each break `E-CONFIG-SEMANTIC`, so a commit
    holding one stays readable (`unreadable`): `required = true` only with `on = "heading"`; the heading
    rules marked `required` read as one set, so a heading rule not marked beside one that is is refused at that rule,
    one error per rule, `required = false` written out counting as not marked; and a paragraph rule's own keys
    (`_paragraph_rule`). A rule whose `on` or `required` the schema already refused is not judged again."""
    out: list[Diagnostic] = []
    registries = reg.get("registries") if isinstance(reg, dict) else None
    if not isinstance(registries, dict):
        return out
    for key in sorted(registries):
        entry = registries[key]
        document = entry.get("document") if isinstance(entry, dict) else None
        labels = document.get("labels") if isinstance(document, dict) else None
        if not isinstance(labels, list):
            continue
        for index, rule in enumerate(labels):
            if isinstance(rule, dict) and rule.get("on") == PARAGRAPH:
                out.extend(_paragraph_rule(key, index, rule, flagged))
                continue
            if not isinstance(rule, dict) or rule.get("required") is not True or rule.get("on") == "heading":
                continue
            path = ("registries", key, "document", "labels", index, "required")
            if f"{REGISTRIES_FILE}#{dotted(path)}" in flagged or not isinstance(rule.get("on"), str):
                continue
            out.append(Diagnostic("E-CONFIG-SEMANTIC", f"{REGISTRIES_FILE}#{dotted(path)}",
                                  "required = true is allowed only on a heading rule", 'on = "heading"',
                                  f"on = {describe(rule.get('on'))}", "remove required from this item rule",
                                  "S22", path=REGISTRIES_FILE))
        headings = [(index, rule) for index, rule in enumerate(labels)
                    if isinstance(rule, dict) and rule.get("on") == "heading"]
        if not any(rule.get("required") is True for _, rule in headings):
            continue
        form = dotted(("registries", key, "document"))
        for index, rule in headings:
            path = ("registries", key, "document", "labels", index)
            if rule.get("required") is True or any(f"{REGISTRIES_FILE}#{dotted(path + (name,))}" in flagged
                                                   for name in ("on", "required")):
                continue
            found = f"required = {describe(rule['required'])}" if "required" in rule else "no required"
            out.append(Diagnostic("E-CONFIG-SEMANTIC", f"{REGISTRIES_FILE}#{dotted(path)}",
                                  "a heading rule not marked required beside a heading rule marked required",
                                  "required = true", found,
                                  f"add required = true to this rule, or remove required from every heading rule of "
                                  f"{form}", "S22", path=REGISTRIES_FILE))
    return out


def _paragraph_rule(key: str, index: int, rule: dict[str, Any], flagged: set[str]) -> list[Diagnostic]:
    """S22 (ADR-4.2, ADR-26.2.26.5): a paragraph rule is of shape `code`, its syntax `"{label}. "` read at the start,
    and never `required`, since most paragraphs are prose: one `E-CONFIG-SEMANTIC` per key that breaks it, a key the
    schema already refused not judged again."""
    wanted = (("shape", PARAGRAPH_SHAPE, f'shape = "{PARAGRAPH_SHAPE}"'),
              ("syntax", PARAGRAPH_SYNTAX, f'syntax = "{PARAGRAPH_SYNTAX}"'), ("at", "start", 'at = "start", or no at'),
              ("required", False, "no required"))
    out = []
    for name, value, expected in wanted:
        path = ("registries", key, "document", "labels", index, name)
        if name not in rule or rule[name] == value or f"{REGISTRIES_FILE}#{dotted(path)}" in flagged:
            continue
        out.append(Diagnostic("E-CONFIG-SEMANTIC", f"{REGISTRIES_FILE}#{dotted(path)}",
                              f"a paragraph rule takes {expected}", expected, f"{name} = {describe(rule[name])}",
                              f'write {expected} in this rule: a paragraph opens with its label and ". "',
                              "S22", path=REGISTRIES_FILE))
    return out


def _default_branch_rule(reg: dict[str, Any] | None, flagged: set[str]) -> list[Diagnostic]:
    """`project.default_branch` required in Local mode and refused in remote mode (ADR-1.2): a schema rule the
    subset cannot express, read once `allocator.remote` is a string the schema admits. In remote mode the default
    branch is the branch the clone records as the remote's HEAD, and nothing else."""
    project = reg.get("project") if isinstance(reg, dict) else None
    allocator = reg.get("allocator") if isinstance(reg, dict) else None
    remote = allocator.get("remote") if isinstance(allocator, dict) else None
    if (not isinstance(project, dict) or not isinstance(remote, str)
            or f"{REGISTRIES_FILE}#allocator.remote" in flagged or f"{REGISTRIES_FILE}#project" in flagged):
        return []
    if remote == "" and "default_branch" not in project:
        return [Diagnostic("E-CONFIG-SCHEMA", f"{REGISTRIES_FILE}#project",
                           "missing required key default_branch: in Local mode the configuration names its default "
                           "branch", "key default_branch", "nothing",
                           "add default_branch to [project], the branch the configuration is read from", "required",
                           path=REGISTRIES_FILE)]
    if remote != "" and "default_branch" in project:
        return [Diagnostic("E-CONFIG-SCHEMA", f"{REGISTRIES_FILE}#project.default_branch",
                           "in remote mode the configuration names no default branch",
                           "no key default_branch beside a non-empty allocator.remote",
                           f"default_branch = {describe(project['default_branch'])}",
                           f"remove project.default_branch from [project]: in remote mode the default branch is the "
                           f"branch {head_in_next(remote)} names", "additionalProperties", path=REGISTRIES_FILE)]
    return []


def _file_rules(reg: dict[str, Any] | None, flagged: set[str]) -> list[Diagnostic]:
    """S5, S6 and S9 (UGD-15): a row form if and only if the storage is a file; the keys a row form's `on` allows; no
    `file_name` or `exclude` on a file storage."""
    out: list[Diagnostic] = []

    def sem(file_label: str, path: tuple, rule: str, message: str, expected: str, found: str, next_action: str) -> None:
        if f"{file_label}#{dotted(path)}" not in flagged:
            out.append(Diagnostic("E-CONFIG-SEMANTIC", f"{file_label}#{dotted(path)}", message, expected, found,
                                  next_action, rule, path=file_label))

    registries = reg.get("registries") if isinstance(reg, dict) else None
    if not isinstance(registries, dict):
        return out
    storage = _storages(reg)
    for key in sorted(registries):
        decl = registries[key] if isinstance(registries[key], dict) else {}
        where = storage.get(key)
        kind = where.get("kind") if where is not None else None
        kind_flagged = f"{REGISTRIES_FILE}#{dotted(_storage_path(key, 'kind'))}" in flagged
        rows = decl.get("rows")
        if where is not None and kind in (DIRECTORY, FILE) and not kind_flagged:
            if kind == FILE and rows is None:
                sem(REGISTRIES_FILE, ("registries", key, "rows"), "S6", "a file registry declares no row form",
                    "a [registries." + key + ".rows] table with on = \"heading\" or on = \"table\"", "nothing",
                    "declare how rows are found: on = \"heading\" with level, or on = \"table\" with column and key")
            elif kind == DIRECTORY and rows is not None:
                sem(REGISTRIES_FILE, ("registries", key, "rows"), "S6", "a directory registry declares a row form",
                    "no rows table on a directory registry", "a rows table",
                    f'remove [registries.{key_in_next(key)}.rows], or set registries.{key_in_next(key)}.storage.kind = "file"')
            if kind == FILE:
                for name in ("file_name", "exclude", "candidates", "include"):
                    if name in where:
                        sem(REGISTRIES_FILE, _storage_path(key, name), "S5", f"`{name}` is set on a file storage",
                            "file_name, exclude, candidates and include on directory storages only", f"key `{name}`",
                            f"remove `{name}` from [registries.{key_in_next(key)}.storage]")
                if "reused" in decl:
                    sem(REGISTRIES_FILE, ("registries", key, "reused"), "S5",
                        "a reused table is set on a file registry, whose rows have no history read",
                        "reused on directory registries only", "a reused table",
                        f"remove [registries.{key_in_next(key)}.reused]")
            elif isinstance(where.get("include"), list) and isinstance(where.get("exclude"), list):
                patterns = tuple(pattern for pattern in where["exclude"]
                                 if isinstance(pattern, str) and wildmatch.check(pattern) is None)
                for index, listed in enumerate(where["include"]):
                    covering = wildmatch.first(patterns, listed) if isinstance(listed, str) else None
                    if covering is not None:
                        sem(REGISTRIES_FILE, (*_storage_path(key, "include"), index), "S21",
                            "a path include lists is one exclude leaves out",
                            "each include path outside every exclude pattern",
                            f"{describe(listed)}, which exclude's {describe(covering)} covers",
                            f"remove it from include, or the pattern from exclude, in [registries.{key_in_next(key)}.storage]")
        if isinstance(rows, dict) and isinstance(rows.get("on"), str) and rows["on"] in ROW_KEYS:
            on = rows["on"]
            for name in sorted(rows):
                if name != "on" and name not in ROW_KEYS[on]:
                    sem(REGISTRIES_FILE, ("registries", key, "rows", name), "S9",
                        f"`{name}` is not a key of a row form on {on}s",
                        "one of " + ", ".join(f"`{allowed}`" for allowed in ROW_KEYS[on]), f"key `{name}`",
                        f"remove `{key_in_next(name)}` from [registries.{key_in_next(key)}.rows]")
            required = ("level",) if on == HEADING else ("column", "key")
            for name in required:
                if name not in rows:
                    sem(REGISTRIES_FILE, ("registries", key, "rows", name), "S9",
                        f"a row form on {on}s lacks `{name}`", f"key `{name}`", "nothing",
                        f"add `{name}` to [registries.{key_in_next(key)}.rows]")
            if on == TABLE and rows.get("key") == ID_KEY and "title_column" not in rows:
                sem(REGISTRIES_FILE, ("registries", key, "rows", "title_column"), "S9",
                    'a table row form keyed by id names no title column', "key `title_column`", "nothing",
                    "name the column a minted row's title is written into, e.g. title_column = \"Title\"")
            if on == TABLE and rows.get("key") == TEXT_KEY and "title_column" in rows:
                sem(REGISTRIES_FILE, ("registries", key, "rows", "title_column"), "S9",
                    'a table row form keyed by text names a title column', 'no title_column with key = "text"',
                    "key `title_column`", "remove `title_column`: the key column holds the title")
            if on == TABLE and "document" in decl:
                sem(REGISTRIES_FILE, ("registries", key, "document"), "S9",
                    "a registry of table rows declares a document form", "no document table",
                    "a document table", f"remove [registries.{key_in_next(key)}.document]: nothing inside a table row is addressable")
    return out


UNREGISTERED = "unregistered"
TABLE_ROW_SHAPE_KEYS = ("cited_from", "enforce", "max_bytes", "max_entries")
SECTION_CAP_KEYS = ("max_sections", "section_max_bytes")
"""The caps on an Entry's sections, which the schema admits on every shape and a shape of table rows refuses
`E-CONFIG-SCHEMA` (AC-591): a table row holds no section."""
CITING_VALUES = ("text", "addresses")
ENUM_VALUE = "enum"


def _shape_rules(reg: dict[str, Any] | None, flagged: set[str]) -> list[Diagnostic]:
    """The entry shape's rules after the schema: a section names a `title`, a `label` or both
    (`E-CONFIG-SCHEMA`, rule `required`, a rule the subset cannot express), a shape of table rows declares no cap on
    sections (`E-CONFIG-SCHEMA`, rule `additionalProperties`, `SECTION_CAP_KEYS`), and S10-S13 (`E-CONFIG-SEMANTIC`),
    with `max_age`, which S11 also governs. A field's `cites` names declared registries and never the global registry's
    key (`E-CONFIG-SCHEMA`, S10): a name is cited by writing it, and `cites` judges addresses alone."""
    out: list[Diagnostic] = []
    registries = reg.get("registries") if isinstance(reg, dict) else None
    if not isinstance(registries, dict):
        return out

    def report(code: str, path: tuple, rule: str, message: str, expected: str, found: str, next_action: str) -> None:
        location = f"{REGISTRIES_FILE}#{dotted(path)}"
        if location not in flagged:
            out.append(Diagnostic(code, location, message, expected, found, next_action, rule, path=REGISTRIES_FILE))

    def sem(path: tuple, rule: str, message: str, expected: str, found: str, next_action: str) -> None:
        report("E-CONFIG-SEMANTIC", path, rule, message, expected, found, next_action)

    declared = set(registries)
    glob = reg.get("global")
    global_key = glob.get("key", GLOBAL_KEY) if isinstance(glob, dict) else None
    for key in sorted(registries):
        decl = registries[key] if isinstance(registries[key], dict) else {}
        base = ("registries", key)
        temporary = decl.get("lifetime") == TEMPORARY
        lifetime_known = f"{REGISTRIES_FILE}#{dotted(base + ('lifetime',))}" not in flagged
        rows = decl.get("rows")
        table_rows = isinstance(rows, dict) and rows.get("on") == TABLE
        if "max_age" in decl and not temporary and lifetime_known:
            sem(base + ("max_age",), "S11", "`max_age` is set on a durable registry", 'lifetime = "temporary"',
                f"lifetime {describe(decl.get('lifetime', DURABLE))}",
                f'remove `max_age`, or set registries.{key_in_next(key)}.lifetime = "temporary": a durable entry is never closed')
        shape = decl.get("shape")
        if not isinstance(shape, dict):
            continue
        base = base + ("shape",)
        if "max_entries" in shape and not temporary and lifetime_known:
            sem(base + ("max_entries",), "S11", "`shape.max_entries` is set on a durable registry",
                'lifetime = "temporary"', f"lifetime {describe(decl.get('lifetime', DURABLE))}",
                "remove `max_entries`: a durable registry never removes an entry, so it declares no count cap")
        if table_rows:
            for name in sorted(set(shape) - set(TABLE_ROW_SHAPE_KEYS)):
                report("E-CONFIG-SCHEMA" if name in SECTION_CAP_KEYS else "E-CONFIG-SEMANTIC", base + (name,),
                       "additionalProperties" if name in SECTION_CAP_KEYS else "S12",
                       f"`{name}` is set on the shape of a registry of table rows",
                       "one of " + ", ".join(f"`{allowed}`" for allowed in TABLE_ROW_SHAPE_KEYS), f"key `{name}`",
                       f"remove `{key_in_next(name)}`: a table row is one node with no inside")
        cited_from = shape.get("cited_from")
        if isinstance(cited_from, list):
            for index, name in enumerate(cited_from):
                if isinstance(name, str) and name != UNREGISTERED and name not in declared:
                    sem(base + ("cited_from", index), "S10", "`cited_from` names no declared registry",
                        f'a declared registry key or "{UNREGISTERED}"', describe(name),
                        f'name a declared registry, or "{UNREGISTERED}" for a place outside every entry')
        sections = shape.get("sections")
        if isinstance(sections, list):
            seen: dict[str, dict[str, int]] = {"title": {}, "label": {}}
            labels = _heading_label_shapes(decl.get("document"))
            form_prefix = f"{REGISTRIES_FILE}#{dotted(('registries', key, 'document'))}"
            form_known = not any(location == form_prefix or location.startswith(form_prefix + ".")
                                 for location in flagged)
            for index, section in enumerate(sections):
                if not isinstance(section, dict):
                    continue
                path = base + ("sections", index)
                if "title" not in section and "label" not in section:
                    report("E-CONFIG-SCHEMA", path, "required", "a section names neither a title nor a label",
                           "key title, key label, or both", "neither",
                           f"add title or label to registries.{key_in_next(key)}.shape.sections[{index}]")
                for name in ("title", "label"):
                    value = section.get(name)
                    if not isinstance(value, str):
                        continue
                    folded = unicodedata.normalize("NFC", value)
                    if folded in seen[name]:
                        sem(path + (name,), "S13", f"two sections of one shape share a {name}",
                            f"a {name} unlike every other section's", f"{describe(value)}, already at "
                            f"{dotted(base + ('sections', seen[name][folded], name))}",
                            f"give each section its own {name}, or remove this one")
                    else:
                        seen[name][folded] = index
                label = section.get("label")
                if isinstance(label, str) and form_known and not any(re.fullmatch(SHAPES[shape_name], label) for shape_name in labels):
                    sem(path + ("label",), "S13", "no heading label rule of the document form admits this label",
                        "a label a heading label rule of the registry's document form reads"
                        + (f" (shapes: {', '.join(sorted(labels))})" if labels else " (the form declares none)"),
                        describe(label), f"declare a heading label rule under [registries.{key_in_next(key)}.document] whose shape "
                        "admits it, or match the section by `title` alone")
        fields = shape.get("fields")
        if isinstance(fields, list):
            names: dict[str, int] = {}
            for index, entry in enumerate(fields):
                if not isinstance(entry, dict):
                    continue
                path = base + ("fields", index)
                name = entry.get("name")
                if isinstance(name, str):
                    if name in names:
                        sem(path + ("name",), "S13", "two fields of one shape share a name",
                            "a name unlike every other field's",
                            f"{describe(name)}, already at {dotted(base + ('fields', names[name], 'name'))}",
                            "give each field its own name, or remove this one")
                    else:
                        names[name] = index
                value = entry.get("value", "text")
                if not isinstance(value, str) or f"{REGISTRIES_FILE}#{dotted(path + ('value',))}" in flagged:
                    continue
                if value == ENUM_VALUE and "values" not in entry:
                    sem(path + ("values",), "S13", 'an `enum` field declares no `values`', "key `values`", "nothing",
                        "list the values the field may hold, e.g. values = [\"S\", \"M\", \"L\"]")
                if value != ENUM_VALUE and "values" in entry:
                    sem(path + ("values",), "S13", "`values` is set on a field that is not an enum",
                        'value = "enum"', f"value {describe(value)}", 'remove `values`, or set value = "enum"')
                if "cites" in entry and value not in CITING_VALUES:
                    sem(path + ("cites",), "S13", f"`cites` is set on a {value} field",
                        'value "text" or "addresses"', f"value {describe(value)}",
                        "remove `cites`: only a text or an addresses value holds citations")
                cites = entry.get("cites")
                if isinstance(cites, list):
                    if global_key is not None and global_key in cites:
                        report("E-CONFIG-SCHEMA", path + ("cites",), "S10", "cites lists the Global registry's key, "
                               "and a name is cited by writing it: cites judges addresses alone",
                               "the keys of declared registries", describe(global_key),
                               f"remove {in_next(global_key, 'the key named above', quotes=True)} from cites")
                    for position, cited in enumerate(cites):
                        if isinstance(cited, str) and cited not in declared and cited != global_key:
                            sem(path + ("cites", position), "S10", "`cites` names no declared registry",
                                "a declared registry key", describe(cited), "name a declared registry")
    return out


def _heading_label_shapes(document: Any) -> set[str]:
    """The label shapes the heading label rules of a document form declaration read."""
    labels = document.get("labels") if isinstance(document, dict) else None
    if not isinstance(labels, list):
        return set()
    return {rule["shape"] for rule in labels if isinstance(rule, dict) and rule.get("on") == "heading"
            and isinstance(rule.get("shape"), str) and rule["shape"] in SHAPES}


def _sort_key(diag: Diagnostic) -> tuple:
    file_label, _, rest = diag.location.partition("#")
    if diag.code == "E-CONFIG-SYNTAX":
        file_label = diag.location.split(":", 1)[0]
        rest = ""
    path = tuple(rest.split(".")) if rest else ()
    return (file_label != REGISTRIES_FILE, path, diag.rule)


def reads_schema(schema: int) -> bool:
    """Whether this build reads a configuration of `schema` in history and at a foreign tip (ADR-6.2, ADR-33.2.3): its
    own, or a released one (`RELEASED_SCHEMAS`)."""
    return schema == SCHEMA_VERSION or schema in RELEASED_SCHEMAS


def rules_changed_since(schema: int) -> tuple[str, ...]:
    """The codes, by prefix, of every rule changed after `schema` (`CHANGED_RULES`); none from this build's own."""
    return tuple(code for raised, codes in CHANGED_RULES.items() if raised > schema for code in codes)


def current_spelling(document: dict[str, Any]) -> dict[str, Any]:
    """`document`, a configuration of the history or of a foreign tip, as this build's schema spells it: one of a
    released schema through its reader (`RELEASED_SCHEMAS`), any other as it stands."""
    schema = document.get("schema")
    return RELEASED_SCHEMAS[schema](document) if type(schema) is int and schema in RELEASED_SCHEMAS else document


def validate_documents(contents: dict[str, bytes | None], ctx: FormatContext
                       ) -> tuple[dict[str, dict[str, Any]], list[Diagnostic]]:
    """Validate the configuration file, `contents[REGISTRIES_FILE]`; returns the parsed document and every defect, sorted
    (file, key path, rule). A file whose `schema` is another value than this tool's gets that one defect, at its
    `schema` key (ADR-1): no other key is read against a shape the file does not declare. In a context of the history
    or of a foreign tip (`FormatContext.released`), a file of a released schema is read as this build spells it
    (`current_spelling`), then validated as any other (ADR-6.2). Where a list is longer than `LIST_MAX`, the rules that
    compare the keys with one another are not read."""
    schema = load_schema()
    documents: dict[str, dict[str, Any]] = {}
    diagnostics: list[Diagnostic] = []
    schema_errors: list[Diagnostic] = []
    document, syntax = parse_toml(REGISTRIES_FILE, contents[REGISTRIES_FILE])
    diagnostics.extend(syntax)
    if document is not None:
        document = current_spelling(document) if ctx.released else document
        documents[REGISTRIES_FILE] = document
        validator = SchemaValidator(schema, REGISTRIES_FILE, ctx)
        if "schema" in document and not (type(document["schema"]) is int and document["schema"] == SCHEMA_VERSION):
            return documents, list(validator.validate(schema["$defs"]["registries"]["properties"]["schema"],
                                                      document["schema"], ("schema",)))
        schema_errors.extend(validator.validate(schema["$defs"]["registries"], document, ()))
    diagnostics.extend(schema_errors)
    if any(diag.rule == LIST_RULE for diag in schema_errors):
        return documents, sorted(diagnostics, key=_sort_key)
    flagged = {diag.location for diag in schema_errors}
    diagnostics.extend(_label_rules(documents.get(REGISTRIES_FILE), flagged))
    diagnostics.extend(_default_branch_rule(documents.get(REGISTRIES_FILE), flagged))
    diagnostics.extend(_semantic(documents.get(REGISTRIES_FILE), schema_errors))
    diagnostics.extend(_file_rules(documents.get(REGISTRIES_FILE), flagged))
    diagnostics.extend(_shape_rules(documents.get(REGISTRIES_FILE), flagged))
    diagnostics.sort(key=_sort_key)
    return documents, diagnostics


def storage_defects(ctx: FormatContext, key: str, path: str, template: str | None) -> list[Diagnostic]:
    """What `validate_documents` refuses in the storage path and the file-name template (None for none given) a command
    gives the registry `key`, asked before they are written: the file cannot hold a byte that is no UTF-8."""
    validator, storage = SchemaValidator(load_schema(), REGISTRIES_FILE, ctx), ("registries", key, "storage")
    return [*validator.validate({"format": "tessera-storage-path"}, path, (*storage, "path")),
            *(validator.validate({"format": "tessera-name-template"}, template, (*storage, "file_name"))
              if template is not None else ())]


PLACEMENT_KEYS = ("prefix", "storage", "rows")
"""The keys of a registry's declaration that say where its entries stand and how each is found there."""


def placement_of(git: Git, document: dict[str, Any], key: str) -> dict[str, Any] | None:
    """The `PLACEMENT_KEYS` of `[registries.<key>]` in `document`, a configuration read as plain TOML; None when it
    declares no such registry, or when one of those keys is missing or breaks a rule this tool holds it to. No other key
    is read, the `schema` number included, so a defect elsewhere in the file hides no placement. The formats of these
    keys ask git and its remotes nothing."""
    registries = document.get("registries")
    declaration = registries.get(key) if isinstance(registries, dict) else None
    if not isinstance(declaration, dict) or "prefix" not in declaration or "storage" not in declaration:
        return None
    placement = {name: declaration[name] for name in PLACEMENT_KEYS if name in declaration}
    schema = load_schema()
    rules = schema["$defs"]["registries"]["properties"]["registries"]["additionalProperties"]["properties"]
    validator = SchemaValidator(schema, REGISTRIES_FILE, FormatContext(git, ()))
    if [defect for name, value in placement.items()
            for defect in validator.validate(rules[name], value, ("registries", key, name))]:
        return None
    placed = {"registries": {key: placement}}
    return None if _semantic(placed, []) or _file_rules(placed, set()) else placement


# -- the desired state ------------------------------------------------------------------

CANDIDATE_SUFFIX = ".md"
RELAXED, STRICT = "relaxed", "strict"
"""The cite policies (ADR-7.2): `relaxed`, the default, and `strict`."""
DRAFT_NAME = re.compile(r"(?P<id>(?P<prefix>[A-Z][A-Z0-9]{0,7})-draft-(?P<clone>[0-9a-f]{6})-(?P<k>[1-9][0-9]*))\.md")
"""A draft file's name: `<Provisional id>.md`, its Provisional id `<PREFIX>-draft-<clone6>-<k>`."""
_UNREPRESENTABLE = ("\t", "\n", "\r")


def entry_text(entry_id: str, title: str) -> bytes:
    return f"# {entry_id} — {title}\n".encode("utf-8")


NEVER_ENTRIES = ("README.md", "index.md", "template.md", "_template.md")
"""The names no directory registry's candidate holds unless its template numbers it (ADR-5.2): the folder's own
description, index and template, which the drafts also write into `exclude` (`detect.propose_exclude`) and every
judgement leaves out whatever `exclude` says."""


@dataclass(frozen=True)
class Registry:
    key: str
    prefix: str
    title: str
    counter_start: int
    path: str
    template: BoundTemplate
    slugs: str = DEFAULT_POLICY
    form: DocumentForm | None = None
    exclude: tuple[str, ...] = ()
    kind: str = DIRECTORY
    rows: RowForm | None = None
    peers: tuple[str, ...] = ()
    lifetime: str = DURABLE
    max_age: int | None = None
    shape: Shape | None = None
    check_links: bool = True
    names: tuple[str, ...] = ()
    description: str | None = None
    candidates: str = CANDIDATES_ALL
    """Which files under a directory storage are candidates (ADR-5.2): every markdown file (`"all"`), exactly the files its
    file-name template names (`"named"`), or those whose name holds a number in any form (`"numbered"`)."""
    include: tuple[str, ...] = ()
    """`storage.include` (ADR-26.2.26.3): exact paths relative to the storage path, each a candidate whatever
    `candidates` and the names of `NEVER_ENTRIES` say, so long as it is a markdown file the tree holds."""
    cite_policy: str = RELAXED
    """`cite_policy` (ADR-7.2): `relaxed`, a Citation of its prefix reads the number after it whatever its leading
    zeros; `strict`, a padded id cites nothing and is a finding (`E-CITE-PADDED`, `E-CITE-WIDTH`)."""
    former: tuple[str, ...] = ()
    """The registry's former prefixes (ADR-1.2): every prefix its ledger records, in its `prefixes` record, that the
    configuration judging the tree no longer declares for it. Where the tool numbers (a file name under a `{PREFIX}`
    template, a row's id, a recorded `#<id>` locator) and where a label's prefix field reads (ADR-4.2) one reads as
    the prefix; where a person wrote an address it is
    refused with its rewrite."""
    inert: tuple[str, ...] = ()
    """The prefixes its ledger records and does not own while another ledger records them too (ADR-1.2), as the
    desired state read them: never its former prefixes, so a judgement reading the registry's ledger head leaves them
    out."""
    reused: tuple[tuple[int, str], ...] = ()
    """The numbers declared reused (`registries.<key>.reused`, ADR-5.2, RUL-199), ascending, each with the commit that
    deleted its earlier document: the history read reads no commit at or behind that commit for that number alone."""
    horizon: str | None = field(default=None, compare=False)
    """The repository's horizon (`DesiredState.horizon`, ADR-6.2), the same for every Registry of one state, carried
    here so that every read of its Entries' history starts there; no part of the declaration, so no comparison of two
    declarations reads it."""

    def reading(self, former: tuple[str, ...]) -> "Registry":
        """This registry with `former` as its former prefixes; itself when they are already."""
        if former == self.former:
            return self
        return replace(self, former=former, template=self.template.template.bind(self.prefix, former),
                       form=self.form.reading(former) if self.form is not None else None)

    @property
    def reused_numbers(self) -> frozenset[int]:
        """The numbers `reused` names: a document had each already, so a grant passes over them (ADR-2.2)."""
        return frozenset(number for number, _ in self.reused)

    @property
    def prefixes(self) -> tuple[str, ...]:
        """The prefix, then the former prefixes: every prefix an id the tool numbers by may be written in."""
        return (self.prefix, *self.former)

    @kept_property
    def _read_prefixes(self) -> frozenset[str]:
        """`prefixes`, to look one up: a Ledger that a stranger writes can record thousands."""
        return frozenset(self.prefixes)

    def id_number(self, text: str) -> int | None:
        """The number `text` states when it is an id of this registry, `<P>-<n>` with P its prefix or a former one
        and n a number without leading zero; else None."""
        prefix, dash, digits = text.rpartition("-")
        if not dash or prefix not in self._read_prefixes or digits.startswith("0"):
            return None
        return number_of(digits)

    @property
    def is_file(self) -> bool:
        """A file registry: its storage is one markdown file, its entries are rows."""
        return self.kind == FILE

    @property
    def is_temporary(self) -> bool:
        """A temporary registry: a finished entry is removed from its storage, never retired."""
        return self.lifetime == TEMPORARY

    def entry_id(self, number: int) -> str:
        return f"{self.prefix}-{number}"

    @property
    def at_root(self) -> bool:
        """Whether a directory registry's storage is the repository root (ADR-5.2)."""
        return self.path == ROOT

    @property
    def object_path(self) -> str:
        """The storage path as git's `<commit>:<path>` names its object: empty for the repository root's tree."""
        return "" if self.at_root else self.path

    @property
    def named(self) -> bool:
        """Whether a directory registry's candidates are only files whose names the declaration reads (ADR-5.2)."""
        return self.candidates != CANDIDATES_ALL

    @property
    def by_template(self) -> bool:
        """Whether a directory registry's candidates are exactly the files its template names (ADR-5.2)."""
        return self.candidates == CANDIDATES_NAMED

    def read(self, locator: str) -> Outcome:
        """What the declaration reads in the name of the file at `locator` (ADR-4.2, *The number a document bears*): the
        file-name template first, then, under `candidates = "numbered"`, the number that the name holds in any form. The
        one reader of a declared name."""
        read = self.template.parse(locator)
        if self.candidates != CANDIDATES_NUMBERED or read.kind == NUMBERED:
            return read
        digits = number_in(self.prefixes, locator)
        return Outcome(NOT_NUMBERED, None, read.digits, read.dated) if digits is None else \
            Outcome(NUMBERED, number_of(digits), digits)

    def bears(self, locator: str) -> int | None:
        """The number that the document at `locator` bears, None for none."""
        return self.read(locator).number

    def locator(self, path: str) -> str:
        """The path of a file below the storage directory, `/`-separated, a path itself at the root; for a file
        registry, the `#<key>` of a row member `<file>#<key>`."""
        if self.is_file:
            return path[len(self.path):]
        return path if self.at_root else path[len(self.path) + 1:]

    def repo_path(self, locator: str) -> str:
        """Where a locator points: a file under the storage directory, or a row member `<file>#<key>`."""
        if self.is_file:
            return f"{self.path}{locator}"
        return locator if self.at_root else f"{self.path}/{locator}"

    def contains(self, path: str) -> bool:
        """Whether a repository path lies under the storage directory: at the root, any path outside `.git` and
        `.tessera`, which hold no document (ADR-5.2)."""
        if self.at_root:
            return path != "" and path.split("/", 1)[0] not in RESERVED_FOLDERS
        return path.startswith(self.path + "/")

    def template_names(self, path: str) -> bool:
        """Whether the declaration names the file at `path` under the storage directory, its digits written the template's
        way or not, a date lead aside (UGD-16.1, step 2): a candidate of a `"named"` or a `"numbered"` storage (ADR-5.2)."""
        return self.read(self.locator(path)).kind != NOT_NUMBERED

    def included(self, path: str) -> bool:
        """Whether `storage.include` lists the repository path `path` (ADR-26.2.26.3), byte for byte below the
        storage path."""
        return bool(self.include) and not self.is_file and self.contains(path) and self.locator(path) in self.include

    def holds(self, path: str) -> bool:
        """Whether a repository path is one of this registry's files (UGD-7.1): any file under a directory
        registry's storage path, of a `"named"` storage only those its template names, a draft, or a path `include`
        lists (ADR-5.2, ADR-26.2.26.3), a file registry's one file."""
        if self.is_file:
            return path == self.path
        return self.contains(path) and (not self.named or self.template_names(path) or self.draft_of(path) is not None
                                        or self.included(path))

    def excluded(self, locator: str) -> bool:
        return wildmatch.first(self.exclude, locator) is not None

    def is_candidate(self, path: str) -> bool:
        """A candidate document that is no draft and no file `never_entry` leaves out: an entry document,
        registered or not."""
        return self._document(path) and self.draft_of(path) is None and not self.never_entry(path)

    def never_entry(self, path: str) -> bool:
        """Whether `path`, in a directory registry's storage, is a file named one of `NEVER_ENTRIES` at any depth that
        the template does not number (ADR-5.2): no candidate, whatever the `exclude` list says. A file the template
        numbers, `{PREFIX}-{n:03}-{title}/README.md` among them, is a candidate as any other."""
        return (not self.is_file and path.rsplit("/", 1)[-1] in NEVER_ENTRIES
                and self.read(self.locator(path)).kind != NUMBERED and not self.included(path))

    def follows(self, path: str) -> bool:
        """Whether an exact move of an Entry's file to `path` is followed: to a candidate, and, under
        `"named"`, to any markdown file under the storage path, its name the template's or not, since a file a Ledger
        row resolves to is that row's Entry whatever its name (ADR-5.2), refused `E-ENTRY-NAME` off the template."""
        if self.named:
            return self._markdown(path) and self.draft_of(path) is None
        return self.is_candidate(path)

    def _markdown(self, path: str) -> bool:
        """A markdown file under the storage path, not excluded, whose path the ledger's `entries` line can represent:
        no tab and no line break."""
        return self._judged(path) and not any(char in path for char in _UNREPRESENTABLE)

    def _judged(self, path: str) -> bool:
        return self.contains(path) and path.endswith(CANDIDATE_SUFFIX) and not self.excluded(self.locator(path))

    def unrecordable(self, path: str) -> bool:
        """Whether `path` would be a candidate but for its name, which no line of the ledger holds: `check` says so, since a
        document that no reader takes would pass unseen."""
        return (self._judged(path) and not self._markdown(path) and not self.never_entry(path)
                and (not self.named or self.template_names(path) or self.included(path)))

    def _document(self, path: str) -> bool:
        """A candidate, a draft included: a markdown file under the storage path, not excluded,
        and under `"named"` a name the template names or a draft's (ADR-5.2)."""
        return self._markdown(path) and (not self.named or self.template_names(path) or self.draft_of(path) is not None
                                         or self.included(path))

    def scopes(self, path: str) -> bool:
        """Whether an untracked file at `path` joins the working tree's citation scope (ADR-26.2.17): a file
        registry's one file, or a directory registry's candidate, a draft included."""
        return path == self.path if self.is_file else self._document(path)

    def draft_of(self, path: str) -> str | None:
        """The Provisional id a draft file of this registry at `path` is named after, whichever clone minted
        it: a file directly under the storage path named `<Provisional id>.md` with the registry's prefix, or one of
        its former prefixes read as the declared one (ADR-1.2, ADR-2.2); else None. A draft is never a candidate: only
        `sync` makes it an entry."""
        head, _, name = path.rpartition("/")
        match = DRAFT_NAME.fullmatch(name) if head == ("" if self.at_root else self.path) else None
        if match is None or match.group("prefix") not in self._read_prefixes:
            return None
        return self.declared_form(match.group("id"))

    def declared_form(self, text: str) -> str:
        """`text`, an id or an address, with a former prefix of this registry read as its declared one (ADR-1.2): the
        map and the moves file are read so, and every name the tool numbers; any other text as it is."""
        prefix = text.partition("-")[0]
        return self.prefix + text[len(prefix):] if prefix != text and prefix in self._read_prefixes else text

    def entry_path(self, number: int, title: str) -> str:
        """The repository path of entry `number`: the file-name template rendered under the storage path."""
        return self.repo_path(self.template.render(number, title, self.slugs))

    def entry_bytes(self, number: int, title: str, granted: str | None = None) -> bytes:
        """What a mint writes into the entry file of `number`: its heading, then its shape's skeleton, a
        `granted` field filled with `granted`."""
        return entry_text(self.entry_id(number), title) + skeleton(self.shape, granted, self.entry_id(number), self.form).encode("utf-8")


_FOREIGN_ID = re.compile(r"(?P<letters>[A-Za-z][A-Za-z0-9]{0,7})[-_ ](?P<digits>[0-9]+)(?:\.md|[-_ ].+\.md)",
                         re.DOTALL)
"""A name that states an id (ADR-5.2): 1 to 8 ASCII letters and digits, the first a letter, then `-`, `_` or a space,
then digits, then `.md`, or `-`, `_` or a space, a title and `.md`."""


def states_foreign(registry: Registry, path: str) -> str | None:
    """The id of another numbering the name of the candidate at `path` states (ADR-5.2): under `candidates = "all"`,
    a name the template does not number that reads as `_FOREIGN_ID`, its letters written all in uppercase or all in
    lowercase, its digits reading a number of 1 or more, its letters, uppercased, neither `registry`'s prefix nor a
    Former prefix of it (such a name keeps the rules of `states_prefix`); the id as `<LETTERS>-<n>` (`eip-1.md` states
    `EIP-1`, `RFC_7231-notes.md` `RFC-7231`). The rule reads the name alone, so `part-2.md` and `utf-8.md` state an
    id too: such a file is withheld from the adoption of its folder, never refused, and its own path adopts it. None
    for any other name, under `"named"`, and for a File registry."""
    if registry.is_file or registry.named or registry.read(registry.locator(path)).kind != NOT_NUMBERED:
        return None
    match = _FOREIGN_ID.fullmatch(path.rsplit("/", 1)[-1])
    if match is None:
        return None
    letters, number = match.group("letters"), number_of(match.group("digits"))
    if number is None or letters not in (letters.upper(), letters.lower()) or number < 1 \
            or letters.upper() in {prefix.upper() for prefix in registry.prefixes}:
        return None
    return f"{letters.upper()}-{number}"


def make_registry(key: str, prefix: str, title: str, counter_start: int, path: str,
                  file_name: str | None, slugs: str = DEFAULT_POLICY, form: DocumentForm | None = None,
                  exclude: tuple[str, ...] = (), kind: str = DIRECTORY, rows: RowForm | None = None,
                  peers: tuple[str, ...] = (), lifetime: str = DURABLE, max_age: int | None = None,
                  shape: Shape | None = None, check_links: bool = True, names: tuple[str, ...] = (),
                  description: str | None = None, candidates: str = CANDIDATES_ALL,
                  cite_policy: str = RELAXED, include: tuple[str, ...] = ()) -> Registry:
    template = parse_template(DEFAULT_TEMPLATE if file_name is None else file_name).bind(prefix)
    return Registry(key, prefix, title, counter_start, path, template, slugs, form, exclude, kind, rows, peers,
                    lifetime, max_age, shape, check_links, names, description, candidates, include, cite_policy)


def row_form(declaration: dict[str, Any] | None) -> RowForm | None:
    """The row form of a (valid) registry declaration's `rows` table."""
    if declaration is None:
        return None
    return RowForm(declaration["on"], declaration.get("level", 0), declaration.get("syntax", DEFAULT_ROW_SYNTAX),
                   declaration.get("column", ""), declaration.get("key", ""), declaration.get("title_column"))


def document_form(declaration: dict[str, Any] | None) -> DocumentForm | None:
    """The declared document form of a registry's (valid) declaration table, None for the default form."""
    if declaration is None:
        return None
    return DocumentForm(tuple(LabelRule(rule["on"], rule["shape"], rule["syntax"], rule.get("at", "start"),
                                        rule.get("scope", "entry"), rule.get("required", False))
                              for rule in declaration["labels"]), declaration.get("unlabelled", UNLABELLED_NONE))


GLOBAL_KEY = "global"
DRAFT_ENDINGS = "endings"
DRAFT_ALL = "all"
GLOBAL_PREFIX = "GLOBAL"
GLOBAL_TITLE = "Names"


@dataclass(frozen=True)
class GlobalRegistry:
    """The project's one global registry (ADR-23), declared by `[global]`: its ledger key, its prefix, its
    title (a display string, never a name), its declaring files in the order declared, the column of a declaring row's
    primary name and, when declared, the column of its aliases. Its entries are named, not stored: a row of a declaring
    file declares an entry by the names its two cells hold."""

    key: str
    prefix: str
    title: str
    files: tuple[str, ...]
    column: str
    aliases: str | None = None
    slugs: str = DEFAULT_POLICY
    cite_policy: str = RELAXED
    """`global.cite_policy` (ADR-7.2), read for a token of its prefix alone: a name holds no number."""
    former: tuple[str, ...] = ()
    """The global registry's former prefixes (ADR-1.2), as a registry's."""

    @property
    def reused_numbers(self) -> frozenset[int]:
        """None: a declaring row states no number, so none was a document's before."""
        return frozenset()

    @property
    def prefixes(self) -> tuple[str, ...]:
        """The prefix, then the former prefixes: every prefix a name's number may be written in."""
        return (self.prefix, *self.former)

    @property
    def counter_start(self) -> int:
        """The first number its ledger grants: a mint grants the counter's next, from an initialisation at 0."""
        return 1

    def entry_id(self, number: int) -> str:
        return f"{self.prefix}-{number}"

    def declares_in(self, path: str) -> bool:
        return path in self.files


def global_registry(declaration: dict[str, Any] | None, slugs: str) -> GlobalRegistry | None:
    """The (valid) `[global]` table, what the global registry is and its declaring files; None when it is absent: a
    project has no global registry until it declares one."""
    if declaration is None:
        return None
    rows = declaration["rows"]
    return GlobalRegistry(declaration.get("key", GLOBAL_KEY), declaration.get("prefix", GLOBAL_PREFIX),
                          declaration.get("title", GLOBAL_TITLE), tuple(declaration["files"]), rows["column"],
                          rows.get("aliases"), slugs, declaration.get("cite_policy", RELAXED))


MCP_MAX_RESULTS = 100
MCP_MAX_BYTES = 48000
MCP_MAX_CALLS_PER_MINUTE = 130


@dataclass(frozen=True)
class McpPolicy:
    """The desired state's `[mcp]` table: the client names the MCP door admits, the bounds of every
    answer it gives and the tool calls one door process serves in any 60 s window (UGD-6 S2; the default is
    gate G9's); absent keys take their defaults."""

    clients: tuple[str, ...]
    max_results: int = MCP_MAX_RESULTS
    max_bytes: int = MCP_MAX_BYTES
    max_calls_per_minute: int = MCP_MAX_CALLS_PER_MINUTE


@dataclass(frozen=True)
class DesiredState:
    coordinate: str | None
    project: str
    default_branch: str
    """The default branch the state is read from: in remote mode the branch the clone records as the remote's
    HEAD, in Local mode `project.default_branch`; empty on a remote-mode state read with no clone, for its declarations
    alone (`state_from`)."""
    remote: str
    registries: dict[str, Registry]
    slugs: str = DEFAULT_POLICY
    citation_exclude: tuple[str, ...] = ()
    adopt_on_commit: bool = False
    mcp: McpPolicy | None = None
    citation_history: tuple[str, ...] = ()
    names: GlobalRegistry | None = None
    source: bytes | None = None
    undeclared_owners: dict[str, tuple[str, ...]] = field(default_factory=dict)
    """For a former prefix that an undeclared ledger owns too (ADR-1.2, two owners), the keys of those ledgers."""
    tightened: tuple[str, ...] = ()
    """The dotted keys `check`'s selection read from the judged tree as tightenings (ADR-8.2), which its configuration
    line names; empty on every other state."""
    tightened_by: str = ""
    """The kind of the judged tree those keys were read from (`staged`, `worktree` or `commit`), as the line names
    it."""
    held_shapes: tuple[tuple[str, Shape], ...] = ()
    """The registries whose shape the judged tree edits without tightening it (ADR-8.2), each with the shape the tree
    declares: read from the default branch until it lands, and named by `check`'s shape notice; empty on every other
    state."""
    draft_all: bool = False
    """`policy.draft = "all"` (ADR-34.2.9): every act of every tree is drafted; `"endings"`, the default, drafts
    the acts that end or rebind what a citation means alone."""
    links_untracked: tuple[str, ...] | None = None
    """`links.untracked` (ADR-8.2): the patterns of the repository paths a build writes and git does not
    track, in the order written; None when the configuration declares no such key."""
    baseline: str | None = None
    """`identity.baseline` (ADR-6.2): the commit the identity baseline is declared at, behind which a
    Citation's judgement reads no history; None when the configuration declares none."""
    vouched: str | None = None
    """`identity.vouched` (ADR-6.2): the Address of the ruling a first identity baseline is declared on."""
    citation_debt: tuple[str, ...] = ()
    """`citations.debt` (ADR-7.2): the repository paths of the files that hold debt, each one file exactly."""
    debt_paths: frozenset[str] = field(init=False, repr=False, compare=False)
    """Those paths, asked for each finding (`in_debt`)."""
    carried: "DesiredState | None" = None
    """A declaration's own outcomes (ADR-8.2): the judged tree's configuration, whose three outcome lists judge the
    findings of the registries the declaration adds, while this state's, the Desired state's, judge every other
    finding; None on every other state."""
    outcome_lists: str | None = None
    """The tree whose own outcome lists judge it, `worktree`, `staged` or `commit`, on an outcome-only change (ADR-8.2,
    AC-141); None on every other state, whose lists are its configuration's."""
    outcome_held: tuple[tuple[str, ...], str] | None = None
    """The outcome lists the judged tree changes beside other files, and the landing that lands them alone (the outcome
    notice, `check.Outcome.outcome_held`); None on every other state."""
    repair: Repair | None = None
    """The default branch's refused configuration this state, the judged tree's own, repairs (ADR-8.2); None for every
    other state."""
    first: str | None = None
    """The landing the commit of the first configuration leaves to do, where the user stands (ADR-26.2.3's table, its
    row `.tessera` committed), `notice[config]`'s `next:`, on the judged tree's own state while the default branch
    holds no configuration (ADR-8.2); None for every other state, and where the commit lands it, in Local mode on the
    default branch."""
    cleared: str | None = None
    """On the same state as `first`, the first-parent commit of the default branch that deleted its configuration
    (`cleared_on`): the default branch cleared Tessera, and the tree declaring a configuration has not taken the clear;
    None when the default branch never held one."""
    horizon: str | None = None
    """`horizon.start` (ADR-6.2): the first-parent commit of the default branch behind which no read of Tessera
    looks; None when the configuration declares none, and every read then starts at the root."""
    horizon_move: tuple[str | None, str] | None = None
    """The move of the horizon `check` verified in the judged tree (ADR-6.2), from the current start (None for the
    root) to the tree's, whose notices it prints; None on every other state."""
    scope: str | None = None
    """`project.scope` (ADR-33.2.1): this repository's scope, the name another repository cites it under; None when
    the configuration declares none, so it cites no foreign scope."""
    scopes: dict[str, str] = field(default_factory=dict)
    """`[scopes.<scope>] url` (ADR-33.2.3, ADR-33.2.7): each foreign scope this repository may cite, with the git URL
    it is reached at; a token of any other scope is refused `E-CITE-SCOPE`."""

    @property
    def local_mode(self) -> bool:
        return self.remote == ""

    @property
    def default_ref(self) -> str:
        """The default branch as this clone holds it, the name `git merge` takes: `<remote>/<branch>`, the branch
        itself in local mode."""
        return self.default_branch if self.local_mode else f"{self.remote}/{self.default_branch}"

    def ledger_keys(self) -> list[str]:
        """Every declared ledger's key: the registries', then the global registry's when declared."""
        return [*self.registries, *([self.names.key] if self.names is not None else [])]

    def declares_ledger(self, key: str) -> bool:
        """Whether `key` names a declared ledger: a registry's, or the global registry's."""
        return key in self.registries or (self.names is not None and key == self.names.key)

    def reading(self, former: dict[str, tuple[str, ...]], inert: dict[str, tuple[str, ...]] | None = None,
                undeclared_owners: dict[str, tuple[str, ...]] | None = None) -> "DesiredState":
        """This state with each declared ledger's former prefixes, by key, as `former` gives them (ADR-1.2): each
        registry reads its own as it numbers, and refuses another's in a row id as another registry's
        (`Registry.peers`); `inert`, by key, the prefixes its ledger records and another ledger owns or records too
        without either owning them (`Registry.inert`); `undeclared_owners`, by former prefix, the undeclared ledgers
        that own it too. Itself when nothing changes."""
        inert = inert or {}
        undeclared_owners = undeclared_owners or {}
        names = self.names
        if names is not None and former.get(names.key, ()) != names.former:
            names = replace(names, former=former.get(names.key, ()))
        everyone = {key: (registry.prefix, *former.get(key, ())) for key, registry in self.registries.items()}
        registries = {}
        for key, registry in self.registries.items():
            peers = tuple(sorted(prefix for other, prefixes in everyone.items() if other != key for prefix in prefixes))
            read = registry.reading(former.get(key, ()))
            if peers != read.peers or inert.get(key, ()) != read.inert:
                read = replace(read, peers=peers, inert=inert.get(key, ()))
            registries[key] = read
        if names is self.names and all(registries[key] is self.registries[key] for key in registries) \
                and undeclared_owners == self.undeclared_owners:
            return self
        return replace(self, registries=registries, names=names, undeclared_owners=undeclared_owners)

    def former_prefixes(self) -> dict[str, tuple[tuple[str, str], ...]]:
        """Each former prefix (ADR-1.2), with the declared ledgers it is a former prefix of, in key order, each by its
        key and its declared prefix: one rewrite per ledger. Two only where two ledgers own the prefix, a state a
        build before the guard could leave (ADR-1.2, two owners)."""
        out: dict[str, list[tuple[str, str]]] = {}
        declared = [(key, registry.prefix, registry.former) for key, registry in self.registries.items()]
        if self.names is not None:
            declared.append((self.names.key, self.names.prefix, self.names.former))
        for key, prefix, former in sorted(declared):
            for old in former:
                out.setdefault(old, []).append((key, prefix))
        return {prefix: tuple(owners) for prefix, owners in out.items()}

    def as_declared(self, text: str) -> str:
        """`text`, an id or an address, with a former prefix of exactly one declared ledger read as that ledger's
        declared prefix (ADR-1.2, ADR-6.2): how the moves file's addresses are read. A prefix two ledgers own offers no
        one reading, and stays as written."""
        prefix = text.partition("-")[0]
        owners = self._former_owners.get(prefix, ())
        return owners[0][1] + text[len(prefix):] if len(owners) == 1 and prefix != text else text

    @kept_property
    def _former_owners(self) -> dict[str, tuple[tuple[str, str], ...]]:
        return self.former_prefixes()

    def prefixes(self) -> list[str]:
        """Every declared prefix, the registries' and the global registry's when declared: each is lexed."""
        return sorted([*(registry.prefix for registry in self.registries.values()),
                       *([self.names.prefix] if self.names is not None else [])])

    def relaxed(self) -> list[str]:
        """Every prefix a token is read in under the cite policy `relaxed` (ADR-7.2): a declared prefix whose Registry,
        or the Global registry, holds it, and a former prefix whose one declared owner does; a former prefix two
        ledgers own reads under `strict` when either owner does."""
        policies = {registry.prefix: registry.cite_policy for registry in self.registries.values()}
        if self.names is not None:
            policies[self.names.prefix] = self.names.cite_policy
        owners = {key: registry.cite_policy for key, registry in self.registries.items()}
        if self.names is not None:
            owners[self.names.key] = self.names.cite_policy
        for former, held in self.former_prefixes().items():
            policies[former] = RELAXED if all(owners[key] == RELAXED for key, _ in held) else STRICT
        return sorted(prefix for prefix, policy in policies.items() if policy == RELAXED)

    def citation_excluded(self, path: str) -> bool:
        """Whether `citations.exclude` puts a repository path outside the citation scope."""
        return wildmatch.first(self.citation_exclude, path) is not None

    @property
    def declares_history(self) -> bool:
        return bool(self.citation_history)

    def untracked_pattern(self, path: str) -> str | None:
        """The first pattern of `links.untracked`, in the order written, that matches a repository path; None when
        none does (UGD-7.1)."""
        return wildmatch.first(self.links_untracked or (), path)

    def in_history(self, path: str) -> bool:
        """Whether `citations.history` makes a repository path history (ADR-7.2): its citations are resolved
        and listed, never a finding, never rewritten. A path `citations.exclude` also matches is excluded."""
        return not self.citation_excluded(path) and wildmatch.first(self.citation_history, path) is not None

    def __post_init__(self) -> None:
        object.__setattr__(self, "debt_paths", frozenset(self.citation_debt))

    @property
    def declares_debt(self) -> bool:
        return bool(self.citation_debt)

    def in_debt(self, path: str) -> bool:
        """Whether `citations.debt` lists a repository path, byte for byte (ADR-7.2). Precedence needs no test here: an
        excluded path is never read and a history path is never judged, so neither has a finding to count."""
        return path in self.debt_paths


def _checked_operand(remote: str) -> str:
    """A validated configuration's `allocator.remote` as git's repository operand: its format checked the name and the
    clone's remotes (`tessera-git-remote`, ADR-29.2.4); `""`, Local mode, as it is."""
    return Repository(remote) if remote else remote


def state_from(documents: dict[str, dict[str, Any]], coordinate: str | None, source: bytes | None,
               branch: str | None = None) -> DesiredState:
    """The state the validated configuration declares, stamped with `coordinate`; `source` is the configuration file it
    was read from, which locates each registry's names (`registry_names`). Its default branch is `branch`, the one
    `locate_coordinate` located, when given; else the `project.default_branch` the file names, which in remote mode it
    names none of (ADR-1.2): such a state is read for its declarations alone."""
    reg = documents[REGISTRIES_FILE]
    slugs = reg["project"].get("slugs", DEFAULT_POLICY)
    registries = {}
    prefixes = {key: decl["prefix"] for key, decl in reg["registries"].items()}
    for key in sorted(reg["registries"]):
        decl = reg["registries"][key]
        where = decl["storage"]
        peers = tuple(sorted(prefix for other, prefix in prefixes.items() if other != key))
        registries[key] = make_registry(key, decl["prefix"], decl["title"], decl["counter_start"],
                                        where["path"], where.get("file_name"), slugs,
                                        document_form(decl.get("document")), tuple(where.get("exclude", ())),
                                        where["kind"], row_form(decl.get("rows")), peers,
                                        decl.get("lifetime", DURABLE), decl.get("max_age"), shape_of(decl.get("shape")),
                                        decl.get("check_links", True), tuple(decl.get("names", ())),
                                        decl.get("description"), where.get("candidates", CANDIDATES_ALL),
                                        decl.get("cite_policy", RELAXED), tuple(where.get("include", ())))
        if "reused" in decl:
            registries[key] = replace(registries[key], reused=tuple(sorted(
                (int(number), commit.lower()) for number, commit in decl["reused"].items())))
    horizon = reg.get("horizon", {}).get("start")
    if horizon is not None:
        registries = {key: replace(registry, horizon=horizon) for key, registry in registries.items()}
    return DesiredState(coordinate, reg["project"]["name"],
                        branch if branch is not None else reg["project"].get("default_branch", ""),
                        _checked_operand(reg["allocator"]["remote"]), registries, slugs, tuple(reg.get("citations", {}).get("exclude", ())),
                        bool(reg.get("policy", {}).get("adopt_on_commit", False)), _mcp_policy(reg.get("mcp")),
                        tuple(reg.get("citations", {}).get("history", ())), global_registry(reg.get("global"), slugs),
                        source, links_untracked=untracked_links(reg),
                        draft_all=reg.get("policy", {}).get("draft", DRAFT_ENDINGS) == DRAFT_ALL,
                        citation_debt=tuple(reg.get("citations", {}).get("debt", ())),
                        baseline=reg.get("identity", {}).get("baseline"), vouched=reg.get("identity", {}).get("vouched"),
                        horizon=horizon,
                        scope=reg["project"].get("scope"),
                        scopes={key: table["url"] for key, table in reg.get("scopes", {}).items()})


def untracked_links(document: dict[str, Any]) -> tuple[str, ...] | None:
    """A valid configuration's `links.untracked`, in the order written; None when it declares no such key."""
    links = document.get("links", {})
    return tuple(links["untracked"]) if "untracked" in links else None


def _mcp_policy(table: dict[str, Any] | None) -> McpPolicy | None:
    """The (valid) `[mcp]` table, None when it is absent: then the MCP door admits no client."""
    if table is None:
        return None
    return McpPolicy(tuple(table["clients"]), table.get("max_results", MCP_MAX_RESULTS),
                     table.get("max_bytes", MCP_MAX_BYTES), table.get("max_calls_per_minute", MCP_MAX_CALLS_PER_MINUTE))


def source_ref(default_branch: str, remote: str) -> str:
    return f"refs/heads/{default_branch}" if remote == "" else f"refs/remotes/{remote}/{default_branch}"


RESTORE_NEXT = f"restore the file: git checkout HEAD -- {REGISTRIES_FILE}"
"""`E-CONFIG-SOURCE`'s `next:` for a configuration file deleted from a working tree whose `HEAD` commit holds it
(ADR-37.2.1), where nothing stands at its path (`free`)."""
RESTAGE_NEXT = f"restore the file: put {REGISTRIES_FILE} back as you staged it"
"""That `next:` where the index holds a change of the file that no commit holds (ADR-26.2.24.2)."""
ASIDE_NEXT = f"restore the file: move the folder at its path aside, then put {REGISTRIES_FILE} back as "
"""That `next:` where a folder stands at the file's path, before what the file is put back as: words alone, since `git
checkout` would delete a folder not moved yet (ADR-26.2.24.2)."""
UNDECLARED_NEXT = ("if the project has a clone elsewhere: run the command inside it; "
                   "if this repository is the project: tessr init")
"""`E-CONFIG-SOURCE`'s `next:` for a working tree whose `HEAD` commit holds no configuration file: a repository that
never declared registries, or declared none yet (ADR-37.2.1)."""


def read_worktree_files(git: Git) -> dict[str, bytes]:
    """The working tree's configuration file, by path."""
    return worktree_files(git, ownfiles.held(git.worktree, REGISTRIES_FILE))


def worktree_files(git: Git, data: bytes | None) -> dict[str, bytes]:
    """The working tree's configuration file, by path, from the bytes read at its path, None when no file is there:
    refused `E-CONFIG-SOURCE` then, its `next:` read from what `git`'s `HEAD` commit holds (ADR-37.2.1)."""
    if data is None:
        head = git.resolve("HEAD")
        spec = f"{head}:{REGISTRIES_FILE}"
        if head is None or git.object_ids([spec])[spec] is None:
            following = UNDECLARED_NEXT
        elif clonefiles.is_folder(git.worktree / REGISTRIES_FILE):
            following = ASIDE_NEXT + ("you staged it" if uncommitted(git, REGISTRIES_FILE) else "HEAD holds it")
        else:
            following = RESTORE_NEXT if free(git, REGISTRIES_FILE) else RESTAGE_NEXT
        raise fail("E-CONFIG-SOURCE", REGISTRIES_FILE, "the configuration file is absent from the working tree",
                   "a file", "nothing", following if following == UNDECLARED_NEXT else repair(following), path=REGISTRIES_FILE)
    return {REGISTRIES_FILE: data}


def worktree_pointers(git: Git) -> tuple[str | None, str]:
    """The default branch and allocator remote the working tree names; they locate the desired state. In remote mode the
    configuration names no default branch (ADR-1.2): the branch is None, and `locate_coordinate` reads the clone's
    record of the remote's HEAD.

    When the working tree cannot name them, its own defects are the refusal: they carry the same codes
    and locations, marked as the working tree's, because nothing else can locate the default branch."""
    contents = read_worktree_files(git)
    named = _named_pointers(contents)
    if named is not None:
        return named
    _, diagnostics = validate_documents(contents, format_context(git))
    suffix = " (in the working tree, which locates the default branch)"
    if diagnostics:
        raise TesseraError([Diagnostic(d.code, d.location, d.message + suffix, d.expected, d.found, d.next, d.rule,
                                       path=d.path)
                            for d in half_move(git, diagnostics, contents)])
    raise fail("E-CONFIG-SOURCE", REGISTRIES_FILE, "the working tree does not locate the default branch",
               "allocator.remote as a string, and in Local mode project.default_branch", "neither",
               "fix the working-tree files it names: tessr setup validate --worktree", path=REGISTRIES_FILE)


def half_move(git: Git, errors: list[Diagnostic], contents: dict[str, bytes | None]) -> list[Diagnostic]:
    """`errors` with each refusal of a move from Local mode made by half (ADR-8.2) naming the other half, in the same
    commit: `project.default_branch` kept beside a remote, its removal; removed with `allocator.remote` left empty,
    located at that key, the remote to set, or the key to restore. Only while `HEAD`'s committed configuration is in
    Local mode: the refusals of a tree whose `HEAD` reads a remote keep their words."""
    pointers = head_pointers(git)
    if pointers is None or pointers[1] != "":
        return errors
    try:
        plain = toml.loads((contents.get(REGISTRIES_FILE) or b"").decode("utf-8"))
    except (UnicodeDecodeError, toml.TOMLDecodeError):
        return errors
    allocator = plain.get("allocator")
    remote = allocator.get("remote") if isinstance(allocator, dict) else None
    if not isinstance(remote, str):
        return errors
    remotes = git.remotes()
    name = "origin" if "origin" in remotes else (remotes[0] if remotes else "<remote>")
    out = []
    for error in errors:
        if error.location == f"{REGISTRIES_FILE}#project.default_branch" and remote:
            error = replace(error, next=f"remove project.default_branch from [project] in the same commit: in remote "
                                        f"mode the default branch is the branch {head_in_next(remote)} names")
        elif error.location == f"{REGISTRIES_FILE}#project" and "default_branch" in error.message and not remote:
            error = replace(error, location=f"{REGISTRIES_FILE}#project.default_branch",
                            next=f"to move to remote {_remote_in_next(name)}, set allocator.remote = "
                                 f"{_remote_in_next(name, quotes=True)} in the same commit; to stay in Local mode, restore "
                                 f"default_branch = {branch_in_next(str(pointers[0]), quotes=True)} under [project]")
        out.append(error)
    return out


def _named_pointers(contents: dict[str, bytes]) -> tuple[str | None, str] | None:
    """`project.default_branch` and `allocator.remote` as the configuration file names them: in remote mode the branch
    is None, the configuration naming none (ADR-1.2). None when the remote is absent or not a string, in Local mode
    when the branch is, or when the file does not parse."""
    reg, _ = parse_toml(REGISTRIES_FILE, contents[REGISTRIES_FILE])
    project = reg.get("project") if isinstance(reg, dict) else None
    allocator = reg.get("allocator") if isinstance(reg, dict) else None
    branch = project.get("default_branch") if isinstance(project, dict) else None
    remote = allocator.get("remote") if isinstance(allocator, dict) else None
    if not isinstance(remote, str):
        return None
    if remote != "":
        return None, remote
    return (branch, remote) if isinstance(branch, str) else None


def head_pointers(git: Git) -> tuple[str | None, str] | None:
    """The default branch and allocator remote `HEAD`'s committed `.tessera/` names, None when it cannot name
    them; the LSP door's reads alone locate the desired state with them, while the working tree cannot
    (UGD-7.1)."""
    head = git.resolve("HEAD")
    if head is None:
        return None
    data = git.read_paths([f"{head}:{REGISTRIES_FILE}"])[f"{head}:{REGISTRIES_FILE}"]
    return None if data is None else _named_pointers({REGISTRIES_FILE: data})


def format_context(git: Git) -> FormatContext:
    return FormatContext(git, tuple(git.remotes()))


def validate_worktree(git: Git) -> DesiredState:
    contents = read_worktree_files(git)
    documents, diagnostics = validate_documents(contents, format_context(git))
    if diagnostics:
        raise TesseraError(diagnostics)
    return state_from(documents, None, contents[REGISTRIES_FILE])


def head_ref(remote: str) -> str:
    """The ref where a clone records `remote`'s HEAD, which names the remote's default branch."""
    return f"refs/remotes/{remote}/HEAD"


def head_in_next(remote: str) -> str:
    return in_next(head_ref(remote), "the remote's HEAD")


def set_head_next(remote: str) -> str:
    """The command that records `remote`'s HEAD afresh, a command line pasted whole (AC-39)."""
    return f"git remote set-head {operand(remote)} --auto"


NO_DEFAULT_BRANCH = "; set-head records it once the remote's HEAD names a branch the remote holds"
"""What a refusal at the record of the remote's HEAD says of a remote set-head cannot read, in its message,
so that its `next:` stays one command line."""


class DefaultUnlocated(TesseraError):
    """`E-CONFIG-SOURCE` at `refs/remotes/<remote>/HEAD` where the default branch's commit cannot be located in remote
    mode (ADR-1.2, as amended on 2026-12-17): the clone's record names a branch it does not hold (`stale_record`), it
    holds no ref of the remote (`unfetched_refusal`), or it records no HEAD and the remote does not answer or names a
    branch the clone does not hold (`asked_head`). `check`, the commit hook and every side effect refuse with it as
    with any refusal; a read is served from the checked-out tree instead (`check.configuration`), its stamp giving
    `remote`'s fetch and record (`fetch_and_record_next`)."""

    def __init__(self, diagnostic: Diagnostic, remote: str):
        super().__init__(diagnostic)
        self.remote = remote


def stale_record(remote: str, branch: str) -> DefaultUnlocated:
    """E-CONFIG-SOURCE at `refs/remotes/<remote>/HEAD` when the clone's record of the remote's HEAD names `branch`,
    a branch the clone does not hold: a fetch, then `set-head --auto`, repoints it at the remote's HEAD."""
    target = source_ref(branch, remote)
    return DefaultUnlocated(Diagnostic(
        "E-CONFIG-SOURCE", head_ref(remote), f"the clone's record of the remote's HEAD names {branch}, which this clone "
        f"does not hold{NO_DEFAULT_BRANCH}", f"a branch under refs/remotes/{remote}/ this clone holds",
        f"{describe(target)}, absent", f"git fetch {operand(remote)} && {set_head_next(remote)}"), remote)


def no_record(git: Git, remote: str) -> tuple[str, str]:
    """What a clone that records no HEAD for `remote` is told: the clause its message ends with, and its
    `next`. When the clone holds no branch of `remote`, which has none yet or was never fetched, the `next` names both
    cases: a remote that holds no branch yet takes the push of the branch checked out (`<branch>` on a detached
    `HEAD`), then `set-head --auto`; any other is fetched, then `set-head --auto`. Else, one command line, `set-head
    --auto`, the message naming how to make a branch the remote's default branch when set-head cannot determine the
    remote HEAD, as on a remote `git init --bare` left naming a branch it does not hold: the one branch the clone holds
    of `remote`, and `<branch>`, the user's choice, when it holds several."""
    prefix = f"refs/remotes/{remote}/"
    held = [ref.removeprefix(prefix) for ref in git.check("for-each-ref", "--format=%(refname)", prefix).lines
            if ref and ref != head_ref(remote)]
    if not held:
        checked_out = git.run("symbolic-ref", "--quiet", "--short", "HEAD")
        own = operand(checked_out.name) if checked_out.returncode == 0 else "<branch>"
        return (", and this clone holds no branch of it",
                f"if the remote holds no branch yet: git push -u {operand(remote)} {own} && {set_head_next(remote)}; "
                f"else: git fetch {operand(remote)} && {set_head_next(remote)}")
    named = operand(held[0]) if len(held) == 1 else "<branch>"
    return (f"{NO_DEFAULT_BRANCH}: if set-head cannot determine it, as on a new bare repository, make {named} its "
            f"default branch in the hosting service's settings, or in the bare repository with git symbolic-ref HEAD "
            f"refs/heads/{named}", set_head_next(remote))


ASK_SECONDS = 5.0
"""How long a command waits for a remote it holds no ref of to answer `git ls-remote` (ADR-26.2.3): the bound of the
remote's first answer to check's fetch (ADR-33.2.3), the whole answer being a few lines."""


def unfetched(git: Git, remote: str) -> bool:
    """Whether the clone holds no ref under `refs/remotes/<remote>/` (ADR-26.2.3): a remote added and never fetched,
    or cloned empty."""
    return remote != "" and not git.check("for-each-ref", "--format=%(refname)", f"refs/remotes/{remote}/").stdout


NOT_LISTED = "this clone lists no remote of that name"
"""What `ask_remote` answers for a name the clone does not list, or lists and skips (ADR-29.2.4): no git is asked."""


@dataclass(frozen=True)
class Answer:
    """What a remote answers `git ls-remote --symref <remote> HEAD 'refs/heads/*'` (ADR-26.2.3): `branches`, the names
    of the branches it holds, in order, none for an empty remote; `head`, the branch its `HEAD` names when it holds
    that branch, else None, as a new bare repository's `HEAD` naming a branch never pushed (ADR-1.2)."""
    branches: tuple[str, ...]
    head: str | None


def ask_remote(git: Git, remote: str) -> Answer | str:
    """`remote`'s answer to `git ls-remote --symref <remote> HEAD 'refs/heads/*'` (ADR-26.2.3), asked once per request
    (`gitio.remembered`) and within `ASK_SECONDS`: its branches and the one its `HEAD` names (`Answer`); or git's
    words, a string, when it does not answer. The operand is the clone's own remote of that name (`Git.remotes`,
    ADR-29.2.4): a name it does not list starts no git and is answered `NOT_LISTED`, as a remote that does not
    answer."""
    listed = [name for name in git.remotes() if name == remote]
    if not listed:
        return NOT_LISTED

    def asked() -> Answer | str:
        done = git.run_within(ASK_SECONDS, "ls-remote", "--symref", listed[0], "HEAD", "refs/heads/*")
        if done is None:
            return f"the remote did not answer within {ASK_SECONDS:g} s"
        if done.returncode != 0:
            said = [line for line in done.stderr.decode("utf-8", "replace").splitlines() if line.strip()]
            return said[0].strip() if said else f"git ls-remote exited {done.returncode}"
        lines = done.stdout.decode("utf-8", "replace").split("\n")
        branches = tuple(sorted(line.split("\t", 1)[1][len("refs/heads/"):] for line in lines
                                if "\trefs/heads/" in line and not line.startswith("ref:")))
        named = [line[len("ref: refs/heads/"):-len("\tHEAD")] for line in lines
                 if line.startswith("ref: refs/heads/") and line.endswith("\tHEAD")]
        return Answer(branches, named[0] if named and named[0] in branches else None)
    return remembered((str(git.worktree), "ask", remote), asked)


class hook_reading:
    """A context within which the commit hook reads the Desired state (ADR-26.2.3): a remote that does not answer, which
    the clone holds no ref of and which the branch checked out records as its upstream, as `git clone` writes it, is
    read as it was cloned, empty (`read_as_cloned`); `offline`, the remotes so read, each named by the hook's notice."""

    def __init__(self) -> None:
        self.offline: set[str] = set()
        self._token: contextvars.Token | None = None

    def __enter__(self) -> "hook_reading":
        self._token = _HOOK.set(self)
        return self

    def __exit__(self, *_: object) -> None:
        _HOOK.reset(self._token)


_HOOK: contextvars.ContextVar[hook_reading | None] = contextvars.ContextVar("tessr_hook_reading", default=None)


def in_hook() -> bool:
    """Whether the commit hook is reading (`hook_reading`): the tree it judges is the commit it is making."""
    return _HOOK.get() is not None


def read_as_cloned(git: Git, remote: str) -> bool:
    """Whether the commit hook reads `remote`, which does not answer and which the clone holds no ref of, as it was
    cloned, empty (ADR-26.2.3): only within `hook_reading`, and only when the branch checked out records `remote` as its
    upstream, `branch.<name>.remote`, which `git clone` writes and `git remote add` does not; the read is noted for
    the hook's notice."""
    reading = _HOOK.get()
    if reading is None:
        return False
    branch = checked_out(git)
    if branch is None or git.run("config", "--get", f"branch.{branch}.remote").text.strip() != remote:
        return False
    reading.offline.add(remote)
    return True


def remote_empty(git: Git, remote: str) -> bool:
    """Whether `remote` is empty (ADR-26.2.3): the clone holds no ref of it (`unfetched`), and asked, it answers that
    it holds no branch (`ask_remote`), as a repository just created on a host does; or, to the commit hook alone, it
    does not answer and the clone was made from it (`read_as_cloned`). A `HEAD` record naming a branch the clone does
    not hold is read before this test, as a stale view (`recorded_head`)."""
    if not unfetched(git, remote):
        return False
    asked = ask_remote(git, remote)
    return (isinstance(asked, Answer) and asked.branches == ()) or (isinstance(asked, str) and
                                                                     read_as_cloned(git, remote))


def _remote_in_next(remote: str, quotes: bool = False) -> str:
    return in_next(remote, "the remote named above", quotes)


def missing_remote_next(remote: str, configured: tuple[str, ...]) -> str:
    """The `next:` of a clone that has no remote named `remote`, the one the configuration names: the configuration is
    the repository's, so the clone's remote takes that name, by a rename when the clone has one remote under another
    name, else by adding it; never an edit of `allocator.remote`, which every other clone reads."""
    if len(configured) == 1:
        return (f"this clone names its remote {_remote_in_next(configured[0])}, and the configuration names it "
                f"{_remote_in_next(remote)}: git remote "
                f"rename {operand(configured[0])} {operand(remote)}")
    return f"add the remote the configuration names: git remote add {operand(remote)} <url>"


def checked_remote(git: Git, remote: str) -> Repository:
    """`remote`, a non-empty `[allocator] remote`, as the repository operand every git that takes it is given, once
    checked (ADR-29.2.4), before any git process takes it: refused `E-CONFIG-SOURCE` at `allocator.remote` when its
    name fails the check (`remote_fault`), with a `next:` that names no part of it; then at the record of its HEAD when
    the clone does not configure it, its rename or its addition (`missing_remote_next`), since no fetch of it can
    succeed. `git remote`, which lists the clone's remotes, takes no operand."""
    if remote_fault(remote):
        raise fail("E-CONFIG-SOURCE", f"{REGISTRIES_FILE}#allocator.remote", REMOTE_NAME_REFUSED, REMOTE_NAME_EXPECTED,
                   describe(remote), REMOTE_NAME_NEXT, path=REGISTRIES_FILE)
    configured = tuple(git.remotes())
    if remote not in configured:
        raise fail("E-CONFIG-SOURCE", head_ref(remote), f"the configuration names the remote {remote}, which this "
                   "clone does not configure, so Tessera cannot read its default branch",
                   f"a remote {remote} in this clone", f"remotes: {', '.join(configured) if configured else 'none'}",
                   missing_remote_next(remote, configured))
    return configured[configured.index(remote)]


def unfetched_refusal(git: Git, remote: Repository) -> DefaultUnlocated:
    """`E-CONFIG-SOURCE` at the record of `remote`'s HEAD for a remote the clone holds no ref of that holds branches,
    or that does not answer (ADR-26.2.3): fetch it, then record its HEAD, then `tessr init`; or, unanswered, the fetch
    alone, which states git's own reason and records the remote once it answers."""
    asked = ask_remote(git, remote)
    if isinstance(asked, str):
        return DefaultUnlocated(Diagnostic(
            "E-CONFIG-SOURCE", head_ref(remote), f"the clone holds no ref of remote {remote}, which does not answer, "
            "so Tessera cannot read its default branch", f"an answer of remote {remote}", asked,
            f"git fetch {operand(remote)}"), remote)
    return DefaultUnlocated(Diagnostic(
        "E-CONFIG-SOURCE", head_ref(remote), f"the clone holds no ref of remote {remote}, which holds branches: fetch "
        "it before Tessera reads its default branch", f"a ref of remote {remote} in this clone",
        "none, and " + quantity(len(asked.branches), "branch", "branches") + " on the remote",
        f"git fetch {operand(remote)} && {set_head_next(remote)} && tessr init"), remote)


def fetch_and_record_next(git: Git, remote: str) -> str:
    """The `next:` that fetches `remote`'s default branch and records its HEAD (ADR-1.2, ADR-8.2): the fetch, then
    `set-head --auto`, with the refspec that brings every branch first when the remote's fetch refspecs do not cover
    `refs/heads/*`, as a single-branch, a shallow or a tag-only clone leaves them."""
    specs = git.run("config", "--get-all", f"remote.{remote}.fetch").text.split()
    covered = any(spec.lstrip("+").split(":", 1)[0] == "refs/heads/*" for spec in specs)
    then = f"git fetch {operand(remote)} && {set_head_next(remote)}"
    return then if covered else f"git remote set-branches --add {operand(remote)} '*' && {then}"


_KEPT: Remembered[tuple[tuple[bytes, bytes], str]] = Remembered("remote heads", Memo)
"""The kept answers (ADR-1.2): for a clone's worktree and a remote it records no HEAD for, the branch the remote's
`HEAD` named when asked, a branch the clone held, with what it was asked over (`_asked_over`). It outlives the request,
so a request whose reader failed keeps nothing in it (ADR-29.2.2); each slot is replaced, never piled up."""


def _asked_over(git: Git, remote: str) -> tuple[bytes, bytes]:
    """What a kept answer holds for (ADR-1.2): the clone's refs under `refs/remotes/<remote>/`, each with its object,
    which a fetch that moves, adds or prunes one changes, and the URLs the clone configures for `remote`, so that a
    remote pointed elsewhere is asked afresh."""
    return (git.check("for-each-ref", "--format=%(refname) %(objectname)", f"refs/remotes/{remote}/").stdout,
            git.run("config", "--get-all", f"remote.{remote}.url").stdout)


def asked_head(git: Git, remote: str) -> str | None:
    """The branch `remote`'s `HEAD` names, for a clone that holds refs of `remote` and records no HEAD for it (ADR-1.2):
    asked with `ask_remote` and never written, a branch the clone holds (`refs/remotes/<remote>/<branch>`), kept in
    `_KEPT` while the clone's refs of `remote` and its URLs stay what they were when it was asked; None when the
    remote's `HEAD` names no branch the remote holds, which `recorded_head` refuses as before. E-CONFIG-SOURCE at
    `refs/remotes/<remote>/HEAD` when the remote does not answer, its found git's words, or names a branch the clone
    does not hold, its `next:` the fetch and the record (`fetch_and_record_next`). A refusal is never kept."""
    over = _asked_over(git, remote)
    slot = (str(git.worktree), remote)
    kept = _KEPT.get(slot)
    if kept is not None and kept[0] == over:
        return kept[1]
    asked = ask_remote(git, remote)
    if isinstance(asked, str):
        why, _ = no_record(git, remote)
        raise DefaultUnlocated(Diagnostic(
            "E-CONFIG-SOURCE", head_ref(remote), f"the clone records no HEAD for the remote {remote}, which names its "
            f"default branch{why}", f"a symbolic ref to a branch under refs/remotes/{remote}/", asked,
            f"once {_remote_in_next(remote)} answers: {set_head_next(remote)}; offline: git remote set-head {operand(remote)} <branch>, "
            f"<branch> the branch {_remote_in_next(remote)}'s HEAD names"), remote)
    if asked.head is None:
        return None
    target = source_ref(asked.head, remote)
    if git.resolve(target) is None:
        raise DefaultUnlocated(Diagnostic(
            "E-CONFIG-SOURCE", head_ref(remote), f"the clone records no HEAD for the remote {remote}, whose HEAD names "
            f"{asked.head}, a branch this clone does not hold", f"a branch under refs/remotes/{remote}/ this clone holds",
            f"{describe(target)}, absent", fetch_and_record_next(git, remote)), remote)
    return _KEPT.keep(slot, (over, asked.head))[1]


def recorded_head(git: Git, remote: str) -> str:
    """The branch the clone records as `remote`'s HEAD, read offline from `refs/remotes/<remote>/HEAD` as last
    fetched, a record always read first; for a remote the clone holds no ref of that, asked, holds no branch
    (`remote_empty`), the branch `HEAD` names, its default branch with no commit yet (ADR-26.2.3), and for one that
    holds branches or does not answer, `unfetched_refusal`; with no record and a ref of `remote`, the branch the
    remote's `HEAD` names, asked and never written (`asked_head`, ADR-1.2). E-CONFIG-SOURCE located at that ref when the
    clone records none and the remote's `HEAD` names no branch the remote holds, records a ref that is no branch of
    `remote`, or records a branch it does not hold, as after the remote's default branch was renamed and a fetch pruned
    it; an empty remote on a detached `HEAD` is refused so too."""
    ref = head_ref(remote)
    result = git.run("symbolic-ref", "--quiet", ref)
    target = result.name if result.returncode == 0 else ""
    prefix = f"refs/remotes/{remote}/"
    if target.startswith(prefix) and target != ref:
        branch = target[len(prefix):]
        if git.resolve(target) is None:
            raise stale_record(remote, branch)
        return branch
    if unfetched(git, remote):
        if not remote_empty(git, remote):
            raise unfetched_refusal(git, remote)
        current = checked_out(git)
        if current is not None:
            return current
    elif not target and git.resolve(ref) is None:
        named = asked_head(git, remote)
        if named is not None:
            return named
    why, next_action = no_record(git, remote)
    raise fail("E-CONFIG-SOURCE", ref, f"the clone records no HEAD for the remote {remote}, which names its default "
               f"branch{why}", f"a symbolic ref to a branch under {prefix}", describe(target) if target else "nothing",
               next_action)


INIT = "tessr init"
SET_UP = "and set up this clone"
"""The words of a landing line off the default branch before the `tessr init` it names (ADR-26.2.3): what `tessr init`
does there, whichever command printed the line, none of which is the command it names."""


def landing_next(remote: str, branch: str, checked_out: str | None, commit: str, empty: bool = False, merge: str = "",
                 documents: str = "") -> str:
    """The `next` of a configuration in the working tree that the default branch does not hold yet (ADR-26.2.3): its
    `commit`, empty when nothing is left to commit, then its landing on `branch`, then `tessr init` again. Run on
    `branch`, the commit lands it in Local mode and its push does with a remote; run elsewhere, a commit lands only on
    the branch checked out, so the `next` names its merge onto `branch`, then `SET_UP`.
    `empty`, an empty remote (`remote_empty`): its push records no remote `HEAD`, so `git remote set-head
    <remote> --auto` follows it (ADR-26.2.3). `merge`, on the default branch, the merge that integrates it first
    (`merge_first`), so the push that follows is a fast-forward. `documents`, on the default branch, the
    commands that land documents with no number before the configuration, each ended with ` && ` (ADR-26.2.19)."""
    if checked_out == branch:
        push = f"git push {operand(remote)} {operand(branch)}" if remote else ""
        recorded = f"git remote set-head {operand(remote)} --auto" if remote and empty else ""
        return merge + documents + " && ".join(command for command in (commit, push, recorded, INIT) if command)
    landing = land("that commit" if commit else "the commit of .tessera", remote, branch, INIT, SET_UP)
    return f"{commit}; then {landing}" if commit else landing


def merge_first(git: Git, remote: str, branch: str) -> str:
    """What the draft's line begins with on the default branch (ADR-26.2.3): `git merge --no-edit <remote>/<branch> && `
    when that branch exists and is no ancestor of `HEAD`, `--allow-unrelated-histories` after `--no-edit` when `HEAD`
    has commits and no merge base with it; nothing in Local mode, or with no `<remote>/<branch>`."""
    if not remote:
        return ""
    tip = git.resolve(source_ref(branch, remote))
    if tip is None:
        return ""
    head = git.resolve("HEAD")
    if head is not None and git.is_ancestor(tip, head):
        return ""
    unrelated = head is not None and git.merge_base(tip, head) is None
    return (f"git merge --no-edit {'--allow-unrelated-histories ' if unrelated else ''}"
            f"{operand(f'{remote}/{branch}')} && ")


def checked_out(git: Git) -> str | None:
    """The branch checked out, None on a detached `HEAD`."""
    current = git.run("symbolic-ref", "--quiet", "--short", "HEAD")
    return current.name if current.returncode == 0 else None


Documents = list[tuple[Registry, list[str]]]
"""Documents by the Registry they are candidates of, each by its path."""


@dataclass(frozen=True)
class Bringing:
    """The documents a declaration brings (ADR-26.2.19), against what git shows (`index`): `first`, those that land
    before it, each Registry's that brings one its template does not number, None for none; `beside`, those its own
    commit holds; `unportable`, those whose name no Registry accepts (`E-FORM-PORTABLE`), which the commit hook refuses
    with the declaration."""

    index: Changes
    first: Files | None
    beside: Files
    unportable: tuple[str, ...] = ()

    def opening(self, remote: str, branch: str, here: str | None, again: str) -> tuple[str, bool]:
        """What the declaration's line starts with, and whether it ends there, for `again`, the command that made it, to
        be run again: a document to rename, before any commit is named, since the documents would be pushed and the
        declaration refused; then the commit of `first` and its push, each ended with ` && `, on the default branch
        `branch`; from another branch, that commit and its landing."""
        if self.unportable:
            names = " ".join(map(operand, self.unportable))
            each = "to a portable name" if len(self.unportable) == 1 else "each to a portable name"
            return (f"rename {names} {each}, which the commit hook asks of every document (E-FORM-PORTABLE), and run it "
                    f"again: {again}"), True
        if self.first is None:
            return "", False
        commit = commit_line("Add the documents", [], self.index, self.first) if self.first.paths else ""
        if here != branch:
            landing = land("that commit" if commit else "the commit of the documents", remote, branch, again)
            return f"{commit}; then {landing}" if commit else landing, True
        push = f"git push {operand(remote)} {operand(branch)}" if remote else ""
        return "".join(f"{command} && " for command in (commit, push) if command), False

    def after_the_operation(self, text: str) -> str:
        """`text`, a whole line that commits, after the git operation under way (`after_operation`); as it is where
        it asks for another name."""
        return text if self.unportable else after_operation(self.index, text)

    def configuration(self) -> str:
        """The commit of the configuration with `beside`, empty with nothing to commit."""
        if not self.beside.paths and REGISTRIES_FILE not in self.index.changed:
            return ""
        return commit_line("Declare Tessera registries", [REGISTRIES_FILE], self.index, self.beside)


def bringing(git: Git, registries: Iterable[Registry], remote: str, branch: str,
             renames: Iterable[dict[str, Any]] = (), files: Iterable[str] = ()) -> Bringing:
    """What the declaration of `registries` brings (ADR-26.2.19): their candidates in the working tree, each by the
    name its rename in `renames` gives it, that the default branch `branch`, as last fetched, does not hold, and those
    of `files`, each the one file a registry is kept in. Before a first commit, which holds everything (ADR-8.2), none
    lands first."""
    index = changes(git)
    renames = list(renames)
    renamed = {rename["from"]: rename["to"] for rename in renames}
    head = git.resolve("HEAD")
    specs = {f"{head}:{rename['from']}": rename for rename in renames if head is not None and rename["tracked"]}
    gone = {**index.renamed, **{specs[spec]["to"]: specs[spec]["from"]
                                for spec, found in git.object_ids(list(specs)).items() if found is not None}}
    first: Documents = []
    beside: Documents = []
    refused: list[str] = []
    directories = sorted((registry for registry in registries if not registry.is_file),
                         key=lambda registry: registry.path.encode("utf-8", "surrogateescape"))
    single = [path for path in files if path in index.changed]
    tip = git.resolve(source_ref(branch, remote)) if directories or single else None
    held = set(_listed(git, "ls-tree", "-r", "-z", "--name-only", "--full-tree", tip)) if tip else set()
    standing = {renamed.get(path, path): path for path in _listed(
        git, "ls-files", "-z", "--cached", "--others", "--exclude-standard")} if directories else {}
    names = sorted(standing.keys() - held, key=lambda path: path.encode("utf-8", "surrogateescape"))
    for registry in directories:
        own = [name for name in names if registry.is_candidate(name) and clonefiles.leads_to_file(git.worktree / standing[name])]
        if not own:
            continue
        waits = any(registry.read(registry.locator(name)).kind != NUMBERED for name in own)
        (first if waits and head is not None else beside).append((registry, own))
        files = Folded(path for path in standing if registry.at_root or path.startswith(f"{registry.path}/"))
        refused += [name for name in own if unportable(registry.locator(name)) is not None
                    or any(other in held or other < name for other in files.collisions(name))]
    documents = _to_commit(beside, index, renamed, gone)
    single = [path for path in single if path not in held]
    return Bringing(index, _to_commit(first, index, renamed, gone) if first else None,
                    replace(documents, named=(*documents.named, *map(literal, single)),
                            paths=documents.paths | set(single)), tuple(refused))


def _listed(git: Git, *command: str) -> list[str]:
    return [record.decode("utf-8", "surrogateescape") for record in git.check(*command).stdout.split(b"\0") if record]


def _to_commit(brought: Documents, index: Changes, renamed: dict[str, str], gone: dict[str, str]) -> Files:
    """What a declaration's `git add` names of the documents `brought` (ADR-26.2.19): each one that git shows untracked
    or changed in `index`, or that a rename still to run names; for a Registry that brings more than
    `NAMED_DOCUMENTS`, the pattern of its folder's markdown files, less every other one git shows so, where that
    takes fewer operands. `gone`, the name in `HEAD` of each document whose rename the index holds or will hold."""
    targets = set(renamed.values())
    pending = [(registry, names, [name for name in names if name in index.changed or name in targets])
               for registry, names in brought]
    paths = frozenset(name for _, _, changed in pending for name in changed)
    left = paths | gone.keys() | set(gone.values()) | renamed.keys()
    others = sorted((path for path in index.changed - left if path.endswith(CANDIDATE_SUFFIX)),
                    key=lambda path: path.encode("utf-8", "surrogateescape"))
    named: list[str] = []
    for registry, names, changed in pending:
        pattern = None
        if len(names) > NAMED_DOCUMENTS:
            folder = "" if registry.at_root else registry.path
            pattern = folder_documents(folder, [path for path in others
                                                if registry.at_root or path.startswith(f"{folder}/")])
        named += pattern if pattern is not None and len(pattern) < len(changed) else map(literal, changed)
    return Files(tuple(named), paths, tuple(gone[name] for name in sorted(paths & gone.keys())))


def declared_line(git: Git, remote: str, branch: str, found: Bringing, again: str, lead: str = "") -> str:
    """The line of a configuration in the working tree that the default branch `branch` does not hold yet, whichever
    command prints it (ADR-26.2.3, ADR-26.2.19): the documents that land first (`Bringing.opening`, which names
    `again`), then the configuration's commit, its landing and `tessr init` (`landing_next`); `lead` before them."""
    here = checked_out(git)
    opening, whole = found.opening(remote, branch, here, again)
    if whole:
        return found.after_the_operation(lead + opening)
    commit, merge = found.configuration(), merge_first(git, remote, branch)
    line = lead + landing_next(remote, branch, here, commit, remote_empty(git, remote), merge, opening)
    return found.after_the_operation(line) if commit or opening or merge else line


def drafted_line(git: Git, remote: str, branch: str) -> str:
    """`declared_line` for every Registry the working tree's configuration declares, `tessr init` run again; a
    configuration that does not validate names no document."""
    try:
        state = validate_worktree(git)
    except TesseraError:
        return declared_line(git, remote, branch, bringing(git, [], remote, branch), INIT)
    files = [*(registry.path for registry in state.registries.values() if registry.is_file),
             *(state.names.files if state.names is not None else ())]
    return declared_line(git, remote, branch, bringing(git, state.registries.values(), remote, branch, files=files), INIT)


def cleared_on(git: Git, remote: str, branch: str) -> str | None:
    """The newest first-parent commit of the default branch `branch` that deleted the configuration file, read while
    its tip holds none: the clear that commit landed (ADR-26.2.22), which a tree still declaring a configuration has
    not taken. None when the default branch has no commit or never held the file."""
    tip = git.resolve(source_ref(branch, remote))
    if tip is None:
        return None
    found = git.run("log", "--first-parent", "-1", "--format=%H", "--diff-filter=D", tip, "--", REGISTRIES_FILE)
    return found.text.strip() or None


def clear_taken(remote: str, branch: str, cleared: str, landing: str | None) -> str:
    """The `next:` of a tree declaring a configuration while the default branch `branch` cleared Tessera at the
    commit `cleared` (`cleared_on`): the merge that takes the clear, which deletes what the tree still holds of
    Tessera; then, for a repository that installs Tessera again on purpose, the landing of the tree's configuration."""
    merged = branch if remote == "" else f"{remote}/{branch}"
    again = f"; to install Tessera again instead: {landing}" if landing else ""
    return f"the default branch cleared Tessera at {cleared[:12]}: take the clear: git merge {operand(merged)}{again}"


def first_committed(git: Git, remote: str, branch: str) -> str | None:
    """The landing the commit of the first configuration leaves to do (ADR-8.2): ADR-26.2.3's row of `.tessera`
    committed for the branch checked out; None in Local mode on the default branch, where that commit lands it. After
    a clear the default branch landed (`cleared_on`), the merge that takes it comes first (`clear_taken`)."""
    current = checked_out(git)
    if remote == "" and current == branch:
        return None
    landing = landing_next(remote, branch, current, "", remote_empty(git, remote),
                           merge_first(git, remote, branch))
    cleared = cleared_on(git, remote, branch)
    return clear_taken(remote, branch, cleared, landing) if cleared is not None else landing


def first_landing(git: Git, remote: str, branch: str) -> str | None:
    """The `next` of every refusal while the default branch `branch` holds no configuration and the working tree holds
    one (ADR-26.2.3's table): the line `init`'s step 2 prints for the branch checked out and `.tessera` as they stand,
    after the merge that takes a clear the default branch landed (`clear_taken`); None when the working tree holds
    none."""
    text = ownfiles.text(git.worktree, REGISTRIES_FILE)
    if text is None:
        return None
    landing = drafted_line(git, remote, branch)
    cleared = cleared_on(git, remote, branch)
    return clear_taken(remote, branch, cleared, landing) if cleared is not None else landing


def locate_coordinate(git: Git, pointers: tuple[str | None, str] | None = None) -> tuple[str, str, str, str]:
    """Return (ref, commit, branch, remote) of the desired state, located by `pointers` (the default branch and
    allocator remote) or else by the working tree's, or raise E-CONFIG-SOURCE. In remote mode the default branch is
    the one the clone records as the remote's HEAD, and nothing else (ADR-1.2)."""
    branch, remote = pointers if pointers is not None else worktree_pointers(git)
    if remote != "":
        remote = checked_remote(git, remote)
        branch = recorded_head(git, remote)
    ref = source_ref(branch, remote)
    commit = git.resolve(ref)
    if commit is None:
        # In remote mode `recorded_head` held this ref a moment ago, unless the remote is empty: a fetch that pruned
        # it since leaves the record stale.
        if remote != "" and remote_empty(git, remote):
            empty = fail("E-CONFIG-SOURCE", ref, "the remote holds no commit yet", "a commit", "nothing",
                         first_landing(git, remote, branch) or f"commit the configuration on {branch_in_next(branch)}, then push it")
            raise DesiredAbsent(empty.diagnostics[0], branch, None)
        if remote != "":
            raise stale_record(remote, branch)
        absent = fail("E-CONFIG-SOURCE", ref, "the default branch is absent", "a commit", "nothing",
                      first_landing(git, remote, branch) or f"commit the configuration on {branch_in_next(branch)}")
        unborn = git.run("symbolic-ref", "--quiet", "HEAD").name == ref and git.resolve("HEAD") is None
        raise DesiredAbsent(absent.diagnostics[0], branch, None) if unborn else absent
    return ref, commit, branch, remote


def coordinate_state(git: Git, pointers: tuple[str | None, str] | None = None) -> DesiredState:
    """The Coordinate alone (RUL-208, point 1): the allocator remote and the Default branch `pointers`, or else the
    working tree's, locate, read as plain TOML (`locate_coordinate`), as a state that declares no Registry and validated no
    configuration. A fetch reads it before it fetches, so that what it fetches depends on no schema; every other read
    of a configuration takes the Desired state."""
    _, commit, branch, remote = locate_coordinate(git, pointers)
    return DesiredState(commit, "", branch, remote, {})


def fetch_coordinate(git: Git) -> DesiredState:
    """The Coordinate the ledger fetch of a read reads (`coordinate_state`): the session's fetch, the lazy fetch and
    `tessr system fetch`. Where the default branch cannot be located (`DefaultUnlocated`), the remote alone, no commit
    and no branch: that fetch needs the remote alone, and fetches its ledgers and no branch (ADR-1.2, as amended on
    2026-12-17). While the working tree changes the mode (ADR-8.2), the default branch it locates naming another
    remote, the Coordinate of the mode it leaves, `HEAD`'s, by which `check` judges it. `tessr sync`, a side effect,
    reads `coordinate_state`, and refuses there."""
    try:
        located = coordinate_state(git)
    except DefaultUnlocated as unlocated:
        return DesiredState(None, "", "", unlocated.remote, {})
    left = head_pointers(git)
    if left is None or left[1] == located.remote:
        return located
    spec = f"{located.coordinate}:{REGISTRIES_FILE}"
    data = git.read_paths([spec])[spec]
    landed = None if data is None else _named_pointers({REGISTRIES_FILE: data})
    if landed is None or landed[1] == located.remote:
        return located
    try:
        return coordinate_state(git, left)
    except TesseraError:
        return located


REPAIR_NEXT = (f"repair {REGISTRIES_FILE} and land it: the commit hook judges a repair by its own configuration")
"""The `next:` of the default branch's refused configuration (ADR-8.2): every side effect refuses until the repair
lands, and the commit hook lets the repair through."""


def newer_next(schema: int) -> str:
    """The `next:` of a configuration of a newer schema than this tool's, the Judged tree's or the default branch's
    (ADR-8.2): the tool is the one out of date, and the number only rises."""
    return f"upgrade tessr to a build that reads schema {schema}, and leave schema = {schema} as it is"


def bump_next(default_schema: int) -> str:
    """The `next:` of a Desired state of an older integer schema than this tool's (RUL-208, point 5): a bump in
    flight is no defect to repair. It names both schemas and the one route, the bump landed alone, judged by its own
    configuration."""
    return (f"the default branch is at schema {default_schema} and this tool reads schema {SCHEMA_VERSION}: land the "
            "schema bump alone, judged by its own configuration: tessr check --tree staged")


@dataclass(frozen=True)
class Repair:
    """The default branch's configuration a judged tree repairs (ADR-8.2): the first refusal's code and key, and the
    newest first-parent commit of that branch whose configuration validated, None when none did, whose keys that
    loosen judging, and ignore list, the repair is judged with."""

    code: str
    key: str
    lenient_from: str | None
    next: str = ""
    """The landing of the repair, where the user stands (ADR-26.2.19's table), `notice[config]`'s `next:`."""


class DesiredRefused(TesseraError):
    """The Desired state's configuration, which parses as TOML, refused by validation (ADR-8.2): bytes that are no
    TOML stay `E-CONFIG-SYNTAX`, which every verb and the commit hook's adoption refuse as before (AC-119). Each defect located
    `<default ref>:<file>#<key>` with `REPAIR_NEXT`, so that no `next:` names a key the working tree holds right, or,
    for a file of an older integer schema, a bump in flight, with `bump_next` (RUL-208); it carries the commit refused
    and the default branch located, which a repair is judged against."""

    def __init__(self, diagnostics: list[Diagnostic], commit: str, branch: str, remote: str, next_action: str):
        shown = branch if remote == "" else f"{remote}/{branch}"
        super().__init__([replace(diagnostic, location=f"{shown}:{diagnostic.location}", next=next_action,
                                  path=NOWHERE) for diagnostic in diagnostics])
        self.refused = diagnostics
        self.commit = commit
        self.branch = branch
        self.remote = remote

    def repair(self, git: Git) -> Repair:
        """What a tree whose own configuration validates repairs: the first defect's code and key, and the newest
        first-parent commit, from the refused tip down, whose configuration validated (`_lenient_from`)."""
        first = self.refused[0]
        return Repair(first.code, first.location.partition("#")[2] or first.location, _lenient_from(git, self.commit))


class DesiredNewer(DesiredRefused):
    """The Desired state's configuration at `schema`, newer than this tool's (ADR-8.2): neither a bump in flight nor a
    defect to repair, so every command that reads it refuses, whatever schema the judged tree states, with
    `newer_next`."""

    def __init__(self, diagnostics: list[Diagnostic], commit: str, branch: str, remote: str, schema: int):
        super().__init__(diagnostics, commit, branch, remote, newer_next(schema))
        self.schema = schema


def _lenient_from(git: Git, tip: str) -> str | None:
    """The newest commit of `tip`'s first-parent history whose configuration file validates (ADR-8.2), a released
    schema's included (`RELEASED_SCHEMAS`); None when none does. Each distinct file is validated once."""
    ctx = replace(format_context(git), released=True)
    judged: dict[bytes, bool] = {}
    for commit in git.check("rev-list", "--first-parent", tip).text.split():
        spec = f"{commit}:{REGISTRIES_FILE}"
        data = git.read_paths([spec])[spec]
        if data is None:
            continue
        if data not in judged:
            judged[data] = not validate_documents({REGISTRIES_FILE: data}, ctx)[1]
        if judged[data]:
            return commit
    return None


class DesiredAbsent(TesseraError):
    """`E-CONFIG-SOURCE`: the default branch holds no configuration (ADR-1.2): in Local mode the repository has no
    commit yet, `HEAD` naming the default branch, unborn, or the default branch's commit holds no
    `.tessera/registries.toml`. The commit that lands the first configuration is judged by its own (ADR-8.2), so that a
    clone whose hooks the draft installed can make it. It carries the branch, and its commit, None while unborn."""

    def __init__(self, diagnostic: Diagnostic, branch: str, commit: str | None):
        super().__init__(diagnostic)
        self.branch = branch
        self.commit = commit


class DesiredElsewhere(TesseraError):
    """`E-CONFIG-SOURCE`: the working tree and the default branch locate the Desired state differently, as a
    move between Local mode and a remote in flight does until it lands (ADR-8.2)."""


def mode_change_next(remote: str, branch: str, ref: str, moving: bool) -> str:
    """The `next:` of `DesiredElsewhere` (ADR-8.2): when the working tree names another mode than the default branch,
    the move made whole in one commit first, the undo after it; else the undo alone. The undo is words, since a command
    would write over the file's other changes (ADR-26.2.24.2)."""
    undo = f"put allocator.remote and project.default_branch back as {in_next(ref, 'the default branch')} has them"
    if not moving:
        return f"align the working tree: {undo}"
    if remote != "":
        return (f"if you are moving to remote {_remote_in_next(remote)}, change allocator.remote and remove project.default_branch in "
                f"one commit; to undo the change, {undo}")
    return (f"if you are moving to Local mode, set allocator.remote to \"\" and project.default_branch to "
            f"{branch_in_next(branch, quotes=True)} in one commit; to undo the change, {undo}")


def load_desired(git: Git, cache: dict[tuple, DesiredState] | None = None,
                 pointers: tuple[str | None, str] | None = None) -> DesiredState:
    """The desired state: the configuration as committed at the default branch of the allocator remote, located by
    `pointers` (`head_pointers`, the LSP door's fallback) or else by the working tree. In remote mode its
    `default_branch` is the branch located, the remote's HEAD as the clone records it."""
    ref, commit, branch, remote = locate_coordinate(git, pointers)
    ctx = format_context(git)
    cache_key = (ref, commit, ctx.remotes)
    if cache is not None and cache_key in cache:
        return cache[cache_key]
    spec = f"{commit}:{REGISTRIES_FILE}"
    contents = {REGISTRIES_FILE: git.read_paths([spec])[spec]}
    if contents[REGISTRIES_FILE] is None:
        absent = fail("E-CONFIG-SOURCE", REGISTRIES_FILE, f"the configuration file is absent at {ref}",
                      f"the file in commit {commit}", "nothing",
                      first_landing(git, remote, branch) or f"land {REGISTRIES_FILE} on the default branch",
                      path=REGISTRIES_FILE)
        raise DesiredAbsent(absent.diagnostics[0], branch, commit)
    documents, diagnostics = validate_documents(contents, ctx)
    if diagnostics and any(diagnostic.code == "E-CONFIG-SYNTAX" for diagnostic in diagnostics):
        raise TesseraError(diagnostics)
    if diagnostics:
        schema = documents[REGISTRIES_FILE].get("schema")
        if type(schema) is int and schema > SCHEMA_VERSION:
            raise DesiredNewer(diagnostics, commit, branch, remote, schema)
        raise DesiredRefused(diagnostics, commit, branch, remote,
                             bump_next(schema) if type(schema) is int and schema != SCHEMA_VERSION else REPAIR_NEXT)
    state = state_from(documents, commit, contents[REGISTRIES_FILE], branch if remote != "" else None)
    named_by = "the working tree" if pointers is None else "HEAD's committed .tessera/"
    if state.remote != remote or remote == "" and state.default_branch != branch:
        declared, found = ((f"remote {describe(remote)}", f"remote {describe(state.remote)}") if remote != "" else
                           (f"default_branch {describe(branch)} and remote {describe(remote)}",
                            f"default_branch {describe(state.default_branch)} and remote {describe(state.remote)}"))
        raise DesiredElsewhere(fail("E-CONFIG-SOURCE", f"{REGISTRIES_FILE}#allocator.remote",
                                    f"{named_by} and the default branch locate the desired state differently",
                                    f"{declared}, as {named_by} declares", f"{found} at {ref}",
                                    mode_change_next(remote, branch, ref, state.remote != remote),
                                    path=REGISTRIES_FILE).diagnostics[0])
    if cache is not None:
        cache[cache_key] = state
    return state


def bump_in_flight(git: Git) -> tuple[str, str, int, dict[str, Any]] | None:
    """A schema bump in flight (UGD-7.1): the desired state's commit, the default branch located, the schema its
    registries file declares and that file read as plain TOML, when that schema is an integer below the one this tool
    reads; else None (the desired state is absent, unparseable, of this tool's schema, or of a newer one,
    `DesiredNewer`)."""
    try:
        _, commit, branch, _ = locate_coordinate(git)
    except TesseraError:
        return None
    spec = f"{commit}:{REGISTRIES_FILE}"
    data = git.read_paths([spec])[spec]
    if data is None:
        return None
    try:
        document = toml.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, toml.TOMLDecodeError):
        return None
    schema = document.get("schema")
    if type(schema) is not int or schema >= SCHEMA_VERSION:
        return None
    return commit, branch, schema, document


DECLARED_CACHE_ENTRIES = 64
_declared_at: Remembered[dict[str, Registry] | None] = Remembered("declared registries", dict)


def declared_registries(git: Git, contents: dict[str, bytes | None],
                        ctx: FormatContext | None = None) -> dict[str, Registry] | None:
    """The registries a configuration declares (`contents` by path, `REGISTRIES_FILE` among them), read as this tool
    reads them (validated in `ctx`, else in a fresh `format_context`); None when the configuration file is absent or the
    configuration holds a defect (one of another schema included, but a released one where `ctx` reads it,
    `FormatContext.released`)."""
    if contents.get(REGISTRIES_FILE) is None:
        return None
    documents, diagnostics = validate_documents(contents, ctx if ctx is not None else format_context(git))
    return None if diagnostics else state_from(documents, None, contents[REGISTRIES_FILE]).registries


def history_context(git: Git) -> FormatContext:
    """The context in which configurations of the history are validated: those of one judgement in one, so that git judges
    each branch name once for all of them."""
    return replace(format_context(git), released=True)


def registries_at(git: Git, commit: str, ctx: FormatContext | None = None) -> dict[str, Registry] | None:
    """The registries the configuration committed at `commit` declares (`declared_registries`), a released schema's
    included (`RELEASED_SCHEMAS`), memoised per commit: a commit's configuration never changes."""
    return registries_at_many(git, [commit], ctx)[commit]


def registries_at_many(git: Git, commits: list[str], ctx: FormatContext | None = None) -> dict[str, dict[str, Registry] | None]:
    """`registries_at` of each of `commits`, the configurations of the commits not memoised yet read by one
    `git cat-file --batch` and validated in one `history_context`, `ctx` or a fresh one, each configuration's bytes validated once however
    many of those commits hold them: a history's commits share a few configurations, and validating each commit's
    copy again made a judgement's read of its introducing commits cost one validation per commit."""
    out = {commit: _declared_at[key] for commit in commits if (key := (str(git.worktree), commit)) in _declared_at}
    unread = [commit for commit in dict.fromkeys(commits) if commit not in out]
    if unread:
        found = git.read_paths([f"{commit}:{REGISTRIES_FILE}" for commit in unread])
        ctx = ctx if ctx is not None else history_context(git)
        validated: dict[bytes | None, dict[str, Registry] | None] = {}
        for commit in unread:
            data = found[f"{commit}:{REGISTRIES_FILE}"]
            if data not in validated:
                validated[data] = declared_registries(git, {REGISTRIES_FILE: data}, ctx)
            out[commit] = validated[data]
            if failed():
                continue
            if len(_declared_at) >= DECLARED_CACHE_ENTRIES:
                _declared_at.pop(next(iter(_declared_at)))
            _declared_at[(str(git.worktree), commit)] = out[commit]
    return {commit: out[commit] for commit in commits}


ARMLESS_TABLES = frozenset({"mcp"})
"""The tables of the configuration no arm of `check` after C1 reads: `[mcp]`, which the MCP door alone reads.
A schema defect in one leaves the configuration readable (UGD-7.1, ADR-6.2)."""


def unreadable(diagnostics: Iterable[Diagnostic]) -> bool:
    """Whether a configuration's defects leave it unreadable, the one definition `check`'s run and the readable boundary
    share (UGD-7.1, ADR-6.2): it does not parse as TOML (`E-CONFIG-SYNTAX`), is absent (`E-CONFIG-SOURCE`), or holds a
    schema defect (`E-CONFIG-SCHEMA`, another schema's included) in a key the arms after C1 read. A schema defect in a
    table of `ARMLESS_TABLES`, and a rule of S1-S22 broken (`E-CONFIG-SEMANTIC`), leave it readable."""
    for diagnostic in diagnostics:
        if diagnostic.code in ("E-CONFIG-SYNTAX", "E-CONFIG-SOURCE"):
            return True
        if diagnostic.code == "E-CONFIG-SCHEMA" and _defect_table(diagnostic) not in ARMLESS_TABLES:
            return True
    return False


def _defect_table(diagnostic: Diagnostic) -> str | None:
    """The top-level key of the configuration file a defect is located in; None for a defect of another file or of
    the file as a whole."""
    file_label, mark, path = diagnostic.location.partition("#")
    if file_label != REGISTRIES_FILE or not mark or not path:
        return None
    return path.split(".", 1)[0].split("[", 1)[0]


def readable_at(git: Git, commits: list[str], ctx: FormatContext | None = None) -> dict[str, bool | None]:
    """What each of `commits` declares, for the readable boundary (ADR-6.2): None when its tree holds no registries
    file, which declares no configuration of its own; True when that file is readable as `check` reads its own
    (`unreadable`), one of a released schema through its reader (`RELEASED_SCHEMAS`); False when it is not, a
    configuration this build does not read. One `git cat-file --batch` for every commit's configuration file."""
    found = git.read_paths([f"{commit}:{REGISTRIES_FILE}" for commit in commits])
    ctx = ctx if ctx is not None else history_context(git)
    out: dict[str, bool | None] = {}
    for commit in commits:
        contents = {REGISTRIES_FILE: found[f"{commit}:{REGISTRIES_FILE}"]}
        if contents[REGISTRIES_FILE] is None:
            out[commit] = None
            continue
        _, diagnostics = validate_documents(contents, ctx)
        out[commit] = not unreadable(diagnostics)
    return out


def relocated(before: Registry, after: Registry) -> bool:
    """Whether two declarations of one registry place its files differently: another path, another kind, or, for a
    directory registry, another file-name template (UGD-7.1)."""
    if (before.path, before.kind) != (after.path, after.kind):
        return True
    return not before.is_file and before.template.source != after.template.source


PATTERN_LISTS = ("exclude", "history")
"""The `citations` lists whose patterns name files by path: a relocation rewrites them and judges what each matches
(UGD-7.1)."""
REWRITTEN_LISTS = (*PATTERN_LISTS, "debt")
"""The `citations` lists whose entries a relocation rewrites by its storage path's prefix (UGD-7.1, ADR-8.2):
the patterns, and `debt`, whose paths name one file each and so never match another."""


def rewrite_prefix(pattern: str, old: str, new: str) -> str:
    """A path pattern re-rooted from storage `old` to storage `new`, when `old` is its prefix; else unchanged. The
    repository root, `.`, is no pattern's prefix: a pattern re-rooted there loses its old prefix."""
    if pattern == old:
        return new
    if old != ROOT and pattern.startswith(old + "/"):
        return pattern[len(old) + 1:] if new == ROOT else new + pattern[len(old):]
    return pattern
