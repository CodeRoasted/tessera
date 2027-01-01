"""The line of a file with no number (ADR-26.2.24.7, AC-draft-9b013e-1): whether it is a record, and the words of the
exclusion, where the configuration writes the storage of `key` under `[registries.<key>.storage]`."""

from __future__ import annotations

import json


def exclusion(key: str, *items: str, listed: bool = False, refused: bool = True) -> str:
    """The words that take the documents at `items`, below the storage path, out of `key`; `listed` where it holds the list."""
    names = ", ".join(json.dumps(item) for item in items)
    act = f"add {names} to exclude" if listed else f"add exclude = [{names}]"
    return f"{act} under [registries.{key}.storage] in .tessera/registries.toml{', in the same commit' if refused else ''}"


def question(key: str, path: str, item: str, *, listed: bool = False, refused: bool = True, landed: bool = True) -> str:
    """The line of the one file `path`, refused or told; `landed` where the Default branch's configuration takes it."""
    once = "" if landed else ", once this has landed"
    return (f"if it is a record of {key}{once}: tessr adopt {path} --plan; if it is not: "
            f"{exclusion(key, item, listed=listed, refused=refused)}")


def no_record(key: str, item: str, *, listed: bool = False, refused: bool = True) -> str:
    """The last route of a file beside an unbound Entry of `key`, after those of its choice."""
    return f"; if it is no record of {key}: {exclusion(key, item, listed=listed, refused=refused)}"


def told(answer: dict) -> list[tuple[str, str]]:
    """Each file that `check --json` tells has no number: its location and its line."""
    return [(item["path"], item["next"]) for item in answer.get("unregistered", [])]


def loosened(answer: dict) -> list[tuple[str, str]]:
    """Each part that `check --json` says the change stops judging: its key and its change."""
    return [(part["key"], part["change"]) for part in answer["configuration"].get("loosens", [])]
