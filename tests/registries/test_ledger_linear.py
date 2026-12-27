"""The time a Ledger commit takes to read: in proportion to its files, each filled with lines or with one long line. A
person who can push a ref of a Ledger chooses its bytes (`support.linear`)."""

from __future__ import annotations

import time
from collections.abc import Callable

import pytest

from support.linear import HERE_SECONDS, ID, JUDGED_SHORT, ON_LINUX, Text, assert_linear, fresh, judged_in, numbered, repeated
from tessr.foundation.gitio import Git
from tessr.registries import ledger

BLOB = "0" * 40


def _lines(line: str) -> Text:
    return numbered(line + "\n")


ENTRY_BYTES = 70
"""About what an Entry takes in `entries` and `granted` together: both files hold a line of each."""


def _entries(row: str) -> Text:
    return lambda size: "".join(row.replace("@", str(number)) + "\n" for number in range(1, size // ENTRY_BYTES + 2))


FILES: dict[str, dict[str, Text]] = {
    "entries": {"entries": _entries(f"@\tactive\tREC-@.md\t{BLOB}"), "granted": _entries("@\t2026-01-01")},
    "entries-of-one-number": {"entries": _entries(f"1\tactive\tREC-@.md\t{BLOB}"),
                              "granted": _entries("1\t2026-01-01")},
    "superseded": {"superseded": _lines(f"@\t{ID}")},
    "names": {"names": _lines("Word @\t@\tactive\t")},
    "one-name-again": {"names": _lines("Word\t@\tactive\t")},
    "map": {"map": _lines("draft\tREC-draft-0a1b2c-@\tREC-@")},
    "acts": {"acts": _lines("retire\t@\t")},
    "acts-of-one-entry": {"acts": _lines("retire\t1\t")},
    "prefixes": {"prefixes": _lines("P@")},
    **{f"one-long-line-of-{name}": {name: repeated("a", "\n")}
       for name in ("counter", "registry", "entries", "minter", "epoch", "prefixes", "granted", "superseded", "names",
                    "map", "start", "acts")},
    **{f"one-line-of-tabs-of-{name}": {name: repeated("\t", "\n")} for name in ("entries", "names", "map", "acts")},
    "a-counter-of-spaces": {"counter": repeated(" ", "1\n")},
}
"""What fills a counter commit: the files that hold as many lines, or as long a line, as asked for."""


def _commit(git: Git, files: dict[str, bytes], parent: str = "") -> str:
    """A commit of `files`, those a counter commit always holds among them, after `parent`, written in the clone."""
    held = {"counter": b"1\n", "registry": b"records\n", **files}
    entries = []
    for name in sorted(held):
        blob = git.object_oid("blob", held[name])
        git.write_object("blob", held[name])
        entries.append(b"100644 " + name.encode("ascii") + b"\0" + bytes.fromhex(blob))
    tree = b"".join(entries)
    git.write_object("tree", tree)
    who = b"Test <test@example.invalid> 1750000000 +0000"
    commit = (b"tree " + git.object_oid("tree", tree).encode("ascii")
              + (f"\nparent {parent}".encode("ascii") if parent else b"") + b"\nauthor " + who
              + b"\ncommitter " + who + b"\n\n" + fresh(b""))
    git.write_object("commit", commit)
    return git.object_oid("commit", commit)


def _filled(name: str, size: int) -> dict[str, bytes]:
    return {file: text(size).encode("utf-8") for file, text in FILES[name].items()}


@pytest.mark.parametrize("filled", FILES)
def test_a_ledger_commit_of_four_times_the_bytes_takes_about_four_times_as_long(world, filled):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    git = Git(world.repo("ledger"))

    def measured(size: bytes) -> Callable[[], float]:
        commit = _commit(git, _filled(filled, int(size)) if size else {})

        def once() -> float:
            began = time.process_time()
            ledger.read_head(git, commit)
            return time.process_time() - began
        return once

    assert_linear(measured, lambda size: str(size).encode("ascii"), JUDGED_SHORT, HERE_SECONDS)


@pytest.fixture(scope="module")
def judged(tmp_path_factory: pytest.TempPathFactory):
    with judged_in(tmp_path_factory.mktemp("ledger-linear")) as made:
        yield made


REFUSED = ("one-long-line-of-entries",)
"""What makes a commit no Ledger commit."""


@ON_LINUX
@pytest.mark.parametrize("filled", ["entries", "names", "acts", "map", "prefixes", "superseded",
                                    "one-long-line-of-entries"])
def test_check_beside_a_ledger_commit_of_four_times_the_bytes_takes_about_four_times_as_long(judged, filled):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2
    """Each commit follows the one before it, as a push that a clone accepts does; the first Ledger's files come back in
    one more."""
    git, ref = Git(judged.repo), "refs/tessera/alloc/records"

    def head() -> str:
        return judged.world.git(judged.repo, "rev-parse", ref)

    before = head()

    def measured(size: bytes) -> Callable[[], float]:
        def once() -> float:
            files = {**_filled(filled, int(size) if size else 0), "counter": b"9999999\n"}
            judged.world.git(judged.repo, "update-ref", ref, _commit(git, files, head()))
            used, code, said = judged.run("check", "--json")
            assert code in (0, 1) and (b"E-ALLOC-REGRESSION" in said) is (filled in REFUSED), said[-2000:]
            return used
        return once

    try:
        assert_linear(measured, lambda size: str(size).encode("ascii"), judged=JUDGED_SHORT)
    finally:
        after = judged.world.git(judged.repo, "commit-tree", f"{before}^{{tree}}", "-p", head(), "-m", "the first files")
        judged.world.git(judged.repo, "update-ref", ref, after)
