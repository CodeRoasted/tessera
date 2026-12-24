"""The world of the tests on who is old under `enforce = "new"` (ADR-21.2): documents built to an exact size, the acts
that move them and give them numbers, and the reading of a verdict.

Every document has a text of its own under `## Kept`, of 150 bytes, over the shape's `section_max_bytes` of 100. So an
Entry judged against the wrong document of the baseline is refused at `## Kept` even when both documents have one size.
What a verdict should be is worked out here from the contract (`expected`), never by the build."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from support.capped import count, names, names_no_baseline
from support.owntext import refused, words
from support.world import local_repo_with, write_lf
from tessr.config.config import SCHEMA_VERSION
from tessr.engine.service import Service
from tessr.foundation.errors import TesseraError

CAP, SECTION_CAP = 400, 100
REGISTRIES = f"""\
schema = {SCHEMA_VERSION}

[project]
name = "old-notes"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
SHAPE = f"""
[registries.notes.shape]
enforce = "new"
max_bytes = {CAP}
section_max_bytes = {SECTION_CAP}

[[registries.notes.shape.fields]]
name = "Owner"
"""
FOLDER = "docs/notes"
LEDGER = "refs/tessera/alloc/notes"
KEPT = 150


def doc(name: str, size: int, take: int = 0, kept: bool = True, owner: bool = False, title: str | None = None) -> str:
    """The document `name` in exactly `size` bytes. Another `take` changes each of its texts but the one under
    `## Kept`, which holds 150 bytes; without `kept`, no text of it is over 100 bytes."""
    head = title or f"# Subject {name}"
    parts = [f"{head}\n\n**Owner:** Ana" if owner else head]
    if kept:
        parts.append("## Kept\n" + words(f"{name}kept", KEPT - len("## Kept\n")))
    rest = size - count("\n".join(parts))
    pieces = -(-rest // 96)
    for n in range(pieces):
        width = rest // pieces + (1 if n < rest % pieces else 0) - 1
        heading = f"## Part {'abcdefghijk'[n]}\n"
        parts.append(heading + words(f"{name}{'uvwxyz'[take]}{n}s", width - len(heading)))
    text = "\n".join(parts) + "\n"
    assert count(text) == size, (count(text), size)
    assert len(refused(text, SECTION_CAP)) == int(kept), text
    return text


def one_letter_changed(text: str) -> str:
    """`text` with one letter made a capital under its last heading, its size kept."""
    lines = text.split("\n")
    assert lines[-1] == "" and lines[-2][0].islower()
    lines[-2] = lines[-2][0].upper() + lines[-2][1:]
    return "\n".join(lines)


def expected(path: str, text: str, was: str | None) -> list[tuple[str, str]]:
    """The findings of a changed `text` at `path`: of an old Entry whose document at the baseline was `was`, or of a new
    one (None), whose field `Owner` is asked too."""
    room = max(CAP, count(was)) if was is not None else CAP
    title = f"{path}:1:3"
    found = [("E-SHAPE-BYTES", title)] if count(text) > room else []
    found += [("E-SHAPE-BYTES", f"{path}:{line}:{column}") for line, column, _ in refused(text, SECTION_CAP, was)]
    if was is None and "**Owner:**" not in text:
        found.append(("E-SHAPE-FIELD", title))
    return sorted(found)


class Notes:
    """One clone, in Local mode, with the Registry `notes`; each act is a commit of the branch it stands on. Each
    command is asked of a `Service` built for it, so nothing one keeps in memory reaches the next."""

    def __init__(self, world, files: dict[str, str], adopt: tuple[str, ...] = (), name: str = "repo",
                 registries: str = REGISTRIES, folder: str = FOLDER):
        self.world, self.registries, self.folder = world, registries, folder
        self.repo: Path = local_repo_with(world, {self.at(at): text for at, text in files.items()},
                                          registries=registries, name=name)
        for at in adopt:
            self.adopt(at)

    # -- acts --------------------------------------------------------------------------------------------------------

    def at(self, name: str) -> str:
        return name if "/" in name else f"{self.folder}/{name}.md"

    @property
    def service(self) -> Service:
        service = Service(self.repo)
        service.begin_operation()
        return service

    def git(self, *args: str) -> str:
        return self.world.git(self.repo, *args)

    def commit(self, message: str = "an act") -> str:
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", message)
        return self.git("rev-parse", "HEAD").strip()

    def write(self, name: str, text: str) -> None:
        write_lf(self.repo / self.at(name), text)

    def text(self, name: str) -> str:
        return (self.repo / self.at(name)).read_bytes().decode("utf-8")

    def land(self, name: str, text: str) -> None:
        self.write(name, text)
        self.commit(f"{name} written")

    def move(self, name: str, to: str) -> None:
        self.git("mv", self.at(name), self.at(to))
        self.commit(f"{name} moved to {to}")

    def delete(self, name: str) -> None:
        (self.repo / self.at(name)).unlink()
        self.commit(f"{name} deleted")

    def adopt(self, name: str) -> int:
        """`name` given a number, which the answer's commit lands: the number."""
        self.service.adopt([self.at(name)], False)
        self.commit(f"{name} adopted")
        return self.number(name)

    def sync(self) -> None:
        self.service.sync()
        self.commit("what sync wrote")

    def relink(self, number: int, name: str) -> None:
        self.service.relink(f"NOTE-{number}", self.at(name))
        self.commit(f"NOTE-{number} relinked to {name}")

    def number(self, name: str) -> int:
        """The number the Ledger's head records at `name`."""
        locator = Path(self.at(name)).name
        rows = [line.split("\t") for line in self.git("show", f"{LEDGER}:entries").splitlines()]
        found = [int(row[0]) for row in rows if row[2] == locator and row[1] == "active"]
        assert len(found) == 1, f"{locator}: {rows}"
        return found[0]

    def recorded(self, number: int, name: str) -> bool:
        """Whether some commit of the Ledger records `number` at `name`."""
        locator = Path(self.at(name)).name
        return any(line.split("\t")[0] == str(number) and line.split("\t")[2] == locator
                   for commit in self.git("rev-list", LEDGER).split()
                   for line in self.world.git(self.repo, "show", f"{commit}:entries", check=False).splitlines())

    def declare(self, shape: str = SHAPE, message: str = "B: the shape of the notes, on new entries") -> str:
        self.world.write_config(self.repo, self.registries + shape, remote="")
        return self.commit(message)

    def without_ledger(self) -> None:
        """This clone replaced by a new one that holds no ref of Tessera, and that never saw one: a clone that saw the
        Ledger refuses its loss."""
        clone = self.world.root / f"{self.repo.name}-bare-of-ledgers"
        self.git("clone", "-q", str(self.repo), str(clone))
        self.repo = clone
        self.world.clones.append(clone)
        assert self.git("for-each-ref", "refs/tessera/") == ""

    def refuses(self, code: str, act: Callable[[], object]) -> None:
        with pytest.raises(TesseraError) as refused:
            act()
        assert f"error[{code}]" in str(refused.value), refused.value

    def shape_notice(self) -> dict:
        """The notice of `notes` in `tessr status`."""
        found = [notice for notice in self.service.status()["notices"] if notice["kind"] == "shape"]
        assert [notice["registry"] for notice in found] == ["notes"], found
        return found[0]

    # -- verdicts ----------------------------------------------------------------------------------------------------

    def errors(self, tree: str) -> list[dict]:
        if tree == "staged":
            self.git("add", "-A")
        return self.service.check(tree, False, None)["errors"]

    def shaped(self, name: str, tree: str = "staged") -> list[dict]:
        """The findings of the shape on `name` in `tree`, its document a bound Entry's or a draft's there: a document
        no number is bound to has no finding of the shape either, and would pass unread."""
        path = self.at(name)
        found = [error for error in self.errors(tree) if error["location"].split(":")[0] == path]
        assert all(error["code"].startswith("E-SHAPE-") for error in found), f"{path} is judged by its shape: {found}"
        return found

    def passes(self, name: str, tree: str = "staged") -> None:
        found = self.shaped(name, tree)
        assert found == [], f"{name} in the {tree} tree: {told(found)}"

    def judged(self, name: str, was: str | None, tree: str = "staged") -> None:
        """`name`, as `tree` holds it, is judged as an old Entry whose document at the baseline was `was`, or as new."""
        text, path = self.text(name), self.at(name)
        found = self.shaped(name, tree)
        where = sorted((error["code"], error["location"]) for error in found)
        what = "a new Entry" if was is None else f"an old Entry of {count(was)} bytes at the baseline"
        assert where == expected(path, text, was), \
            f"{name}, {count(text)} bytes, in the {tree} tree, is not judged as {what}: {told(found)}"
        for error in found:
            if (error["code"], error["location"]) != ("E-SHAPE-BYTES", f"{path}:1:3"):
                continue
            if was is None or count(was) <= CAP:
                assert names(error, "max_bytes", CAP, count(text)) and names_no_baseline(error), error
            else:
                assert names(error, "max_bytes", CAP, count(was), count(text)), error

    def is_old(self, name: str, was: str, doc_name: str, landed: bool = True) -> None:
        """`name` passes edited to the size of `was`, the text under `## Kept` as `was` holds it, and is refused at one
        byte more, naming that size: staged, and once each edit has landed. It is left as it was found."""
        before, room = self.text(name), count(was)
        trees = ["staged", "default"] if landed else ["staged"]
        for size in (room, room + 1):
            text = doc(doc_name, size, take=3)
            assert text != before and (len(expected(self.at(name), text, was)) == size - room), (size, room)
            self.write(name, text)
            for tree in trees:
                if tree == "default":
                    self.commit(f"{name} edited to {size} bytes")
                self.judged(name, was, tree)
        self.write(name, before)
        if landed:
            self.commit(f"{name} put back")

    def is_new(self, name: str, landed: bool = True, back: str | None = None) -> None:
        """`name` is refused as new at 401 bytes, staged and landed, and passes with its text put back: the one it
        holds, or `back`."""
        before = back if back is not None else self.text(name)
        text = doc("other", CAP + 1, take=4, kept=False)
        self.write(name, text)
        self.judged(name, None)
        if landed:
            self.commit(f"{name} edited to 401 bytes")
            self.judged(name, None, "default")
        self.write(name, before)
        self.passes(name)
        if landed:
            self.commit(f"{name} put back")


def told(found: list[dict]) -> str:
    return "; ".join(f"{error['code']} {error['location']}: {error['message']}, expected {error['expected']}, found "
                     f"{error['found']}" for error in found) or "no finding"
