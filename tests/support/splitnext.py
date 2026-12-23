"""The `next:` of a refused configuration change (AC-343, AC-draft-9c0c28-1), read into the parts it names and walked
as printed: each part made alone from what `main` holds, committed through the commit hook and pushed, in the order the
line gives. The walk ends on the whole change landed, so a part the line forgets, or one the hook refuses, fails it, and
no line is asked for a second time: a `next:` that sent its reader round could not end."""

from __future__ import annotations

import re
import tomllib
from collections.abc import Callable, Iterable
from typing import Any

from support.keyclasses import (ABSENT, BASELINE_KEY, START_KEY, Change, Document, KeyPath, changed, dumped, held)
from support.upgrade import CONFIG, Repository, clean
from support.world import write_lf

FIX_FIRST = "write the start back: tessr fix; "
"""How a `next:` opens for a start removed or moved back beside other parts (ADR-8.2)."""
TAKEN_OUT = re.compile(r"take (?P<parts>.+?) out of the tree(?:, its files moved back to (?P<folder>\S+))?; ")
"""How the `next:` of a bump opens where the refused commit it repairs also added a Registry or moved a folder."""
FIRST = re.compile(r"commit (?P<part>.+?) alone and push it to origin main, then (?P<rest>.+)")
COMMITTED = re.compile(r"land (?P<part>.+?), already committed: git push origin main; (?P<rest>.+)")
LATER = re.compile(r"commit (?P<part>.+?)(?: alone)? and push it")

BUMP, REPAIR = "the schema bump", "the repair"
"""How the part of each begins: the words after it, a commit's id for instance, are the build's."""
Predicate = Callable[[KeyPath], bool]


def split(line: str) -> tuple[list[str], list[str]]:
    """The openings of `line`, what is done to the tree before anything lands, and its parts, in order."""
    openings = []
    if line.startswith(FIX_FIRST):
        openings.append(FIX_FIRST)
        line = line[len(FIX_FIRST):]
    if taken := TAKEN_OUT.match(line):
        openings.append(taken[0])
        line = line[taken.end():]
    first = FIRST.fullmatch(line) or COMMITTED.fullmatch(line)
    if first is None:
        alone = re.fullmatch(r"commit (.+?)(?: alone)? and push it(?: to origin main)?", line)
        assert alone is not None, f"no split of a configuration change: {line!r}"
        return openings, [alone[1]]
    later = [LATER.fullmatch(step) for step in first["rest"].split(", then ")]
    assert all(later), f"a step that names no commit and push: {line!r}"
    return openings, [first["part"], *(step["part"] for step in later)]


def names(part: str) -> list[str]:
    """What `part` names: the keys or the tables of a change, else the part whole."""
    listed = part.removeprefix("the change to ")
    return [name for name in re.split(r", (?:and )?| and ", listed) if name] if listed != part else [part]


def holds(name: str) -> Predicate:
    """Whether a key, by its path, is one of those a `name` of a part stands for: a dotted key or table, or the words a
    refusal names one in."""
    def under(*prefixes: str) -> Predicate:
        paths = [tuple(prefix.split(".")) for prefix in prefixes]
        return lambda path: any(path[:len(prefix)] == prefix for prefix in paths)

    if name.startswith(BUMP):
        return under("schema")
    if name == "the registry set":
        return lambda path: path[0] == "registries" and path[2] == "prefix"
    if name == "the global registry":
        return under("global")
    if name == "the move of the horizon":
        return under("horizon")
    if table := re.fullmatch(r"the (\S+) table", name):
        return under(table[1])
    if keyed := re.fullmatch(r"the (document form|\S+) of registry (\S+)", name):
        return under(f"registries.{keyed[2]}.{'document' if keyed[1] == 'document form' else keyed[1]}")
    if declared := re.fullmatch(r"the (?:re)?(?:declaration|removal) of (\S+)", name):
        return under(f"registries.{declared[1]}")
    if moved := re.fullmatch(r"the relocation of (\S+)", name):
        return under(*(f"registries.{moved[1]}.storage.{key}" for key in ("path", "kind", "file_name", "candidates")))
    assert re.fullmatch(r"[a-z_-]+(\.[a-z0-9_-]+)*", name), f"no key is named so: {name!r}"
    return under(name)


def flat(node: Any, path: KeyPath = ()) -> dict[KeyPath, Any]:
    if not isinstance(node, dict):
        return {path: node}
    return {held: value for key, item in node.items() for held, value in flat(item, (*path, key)).items()}


def with_part(landed: Document, wanted: Document, keys: Iterable[Predicate]) -> Document:
    """`landed` with every key one of `keys` holds read from `wanted`."""
    was, now, out = flat(landed), flat(wanted), landed
    for path in sorted({*was, *now}, key=lambda path: (path not in now, path)):
        if was.get(path, ABSENT) != now.get(path, ABSENT) and any(key(path) for key in keys):
            out = changed(out, Change(".".join(path), now.get(path, ABSENT)))
    return out


def follow(repo: Repository, line: str, *, valid: Document, moves: dict[str, tuple[str, str]] | None = None
           ) -> list[Document]:
    """`line` walked as printed from the staged tree it was given for; the configuration each commit landed.

    `valid` is the configuration the parts are made from: the one the refused tip repairs, or the Default branch's own;
    `moves`, by Registry, the folder it moves from and to. The line leaves the commit a baseline or a start names to its
    reader, who takes the tip of `main` where that part is made, and for a start the declared baseline, which no start
    may pass."""
    openings, parts = split(line)
    if FIX_FIRST in openings:
        fixed = repo.tessr("fix")
        assert fixed.code == 0, fixed.out + fixed.err
    wanted = held(repo)
    repo.git("reset", "-q", "--hard", "HEAD")
    landed, trail = valid, []
    away = moves or {}
    for old, new in away.values():
        if (repo.path / new).exists() and not (repo.path / old).exists():
            repo.git("mv", new, old)
    for part in parts:
        tip = repo.git("rev-parse", "HEAD")
        for key, verified in ((BASELINE_KEY, tip), (START_KEY, flat(landed).get(BASELINE_KEY, tip))):
            named_here = not part.startswith(REPAIR) and any(holds(name)(key) for name in names(part))
            if named_here and flat(wanted).get(key) not in (None, verified):
                wanted = changed(wanted, Change(".".join(key), verified))
        if not part.startswith(REPAIR):
            made = with_part(landed, wanted, [holds(name) for name in names(part)])
            assert made != landed, f"{part!r} names nothing the change holds: {line!r}"
            landed = made
        for key, (old, new) in away.items():
            if part == f"the relocation of {key}":
                repo.git("mv", old, new)
        write_lf(repo.path / CONFIG, dumped(landed))
        repo.git("add", "-A")
        repo.passes_hook(f"{part}, as {line!r} says")
        repo.push()
        trail.append(tomllib.loads(repo.read(CONFIG)))
    was, now = flat(trail[-1]), flat(wanted)
    missed = sorted(".".join(path) for path in {*was, *now} if was.get(path) != now.get(path))
    assert not missed, f"{line!r} leaves out {missed}"
    clean(repo.check("--tree", "default"), "the whole change landed")
    return trail
