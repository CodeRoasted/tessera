"""AC-394 and AC-395, their part that reads no disk (ADR-26.2.25.2 to .4): from the findings of the check that a declaration
would give to the record of its debt (`config.debt.record`), and from the record to the lines a run prints
(`wire.debt_kept_lines`). Every tree of six files with six contents is tried, 46,656 in all: each finding is counted once in
each line, and each file is kept, or named as not read, never both and never neither."""

from __future__ import annotations

import posixpath
import re
from collections import Counter
from itertools import product

from tessr.config import debt as owed
from tessr.foundation import wire

UNKNOWN, LINK, REMOVED, IDENTITY = "E-CITE-UNKNOWN", "E-LINK-TARGET", "E-CITE-REMOVED", "E-CITE-IDENTITY"
WRONG = (IDENTITY, "E-CITE-RELEASED", REMOVED, "E-CITE-DROPPED")
"""The wrong citations, in the order that ADR-26.2.25.3 gives them, before every other code."""
UNREAD = ("E-CHECK-BINARY", "E-CHECK-DEPTH", "E-CHECK-CONFLICT")
PATHS = ("a.md", "c/x.md", "d/x.md", "e/x.md", "e/f/x.md", "e/f/y.md")
CONTENTS = ((), (UNKNOWN, LINK, LINK), (UNKNOWN, REMOVED), (IDENTITY,), ("E-CHECK-BINARY",),
            (UNKNOWN, "E-CHECK-CONFLICT", LINK))
"""What the check finds in one file: nothing, debt, or that it cannot read the file whole, beside what it read of it."""

TO_PAY = "  to pay it: tessr check --debt lists each finding with what to do"
TO_LEAVE = ("  to leave a folder out, or to keep it as history (read, never judged): add a pattern to citations.exclude or "
            "citations.history in .tessera/registries.toml")
TO_MEND = ("  before you commit the configuration: mend each as tessr check says, commit it, then run tessr fix; the "
           "findings it then holds are debt")


def counted(text: str) -> list[tuple[str, int]]:
    """`docs/a 3, docs/b 2, and 4 more folders 6` as its pairs of a name and a count."""
    return [(name, int(count)) for name, count in (part.rsplit(" ", 1) for part in text.split(", "))]


def judge_record(tree: dict[str, tuple[str, ...]], record: dict) -> None:
    unread = [path for path in sorted(tree) if set(tree[path]) & set(UNREAD)]
    kept = [path for path in sorted(tree) if tree[path] and path not in unread]
    assert (sorted(record), record["computed"], record["reason"]) == (["computed", "reason", "units", "unread"], True, None)
    assert [item["path"] for item in record["unread"]] == unread
    assert all(set(item) == {"path", "code"} and item["code"] in tree[item["path"]] and item["code"] in UNREAD
               for item in record["unread"])
    assert sorted(path for unit in record["units"] for path in unit["paths"]) == kept
    assert [unit["unit"] for unit in record["units"]] == sorted({posixpath.dirname(path) or "." for path in kept})
    for unit in record["units"]:
        codes = Counter(code for path in unit["paths"] for code in tree[path])
        assert {posixpath.dirname(path) or "." for path in unit["paths"]} == {unit["unit"]}
        assert unit == {"unit": unit["unit"], "findings": codes.total(), "files": len(unit["paths"]), "codes": dict(codes),
                        "paths": sorted(unit["paths"])}


def judge_lines(tree: dict[str, tuple[str, ...]], lines: list[str], plan: bool) -> None:
    unread = [path for path in sorted(tree) if set(tree[path]) & set(UNREAD)]
    kept = {path: codes for path, codes in tree.items() if codes and path not in unread}
    codes = Counter(code for found in kept.values() for code in found)
    folders = Counter()
    for path, found in kept.items():
        folders[posixpath.dirname(path) or "."] += len(found)
    rest = list(lines)
    if kept:
        total = re.fullmatch(r"debt: (\d+) findings? in (\d+) files?, (would be )?kept as debt: counted, never blocking",
                             rest.pop(0))
        assert (int(total[1]), int(total[2]), bool(total[3])) == (codes.total(), len(kept), plan)
        wrong = [code for code in WRONG if codes[code]]
        others = sorted(set(codes) - set(wrong), key=lambda code: (-codes[code], code))
        assert counted(rest.pop(0).removeprefix("  by code: ")) == [(code, codes[code]) for code in (*wrong, *others)]
        most = sorted(folders, key=lambda folder: (-folders[folder], folder))
        shown = [("root files" if folder == "." else folder, folders[folder]) for folder in most[:3]]
        left = most[3:]
        if left:
            shown.append((f"and {len(left)} more folder{'s' if len(left) > 1 else ''}", sum(folders[at] for at in left)))
        assert counted(rest.pop(0).removeprefix("  by folder: ")) == shown
        if not plan:
            assert [rest.pop(0), rest.pop(0)] == [TO_PAY, TO_LEAVE]
    if unread:
        files = "1 file" if len(unread) == 1 else f"{len(unread)} files"
        told = rest.pop(0).removeprefix(f"to mend: {files} that tessr check cannot read whole, and refuses: ")
        names = [f"{path} ({next(code for code in tree[path] if code in UNREAD)})" for path in unread]
        assert told == ", ".join(names[:5] + ([f"and {len(names) - 5} more"] if len(names) > 5 else []))
        if not plan:
            assert rest.pop(0) == TO_MEND
    assert rest == []


def test_every_finding_is_kept_as_debt_or_its_file_is_named_as_not_read():
    # refs: AC-394, AC-395
    for contents in product(CONTENTS, repeat=len(PATHS)):
        tree = dict(zip(PATHS, contents))
        record = owed.record((path, code) for path, codes in reversed(tree.items()) for code in codes)
        judge_record(tree, record)
        for plan in (False, True):
            judge_lines(tree, wire.debt_kept_lines(record, plan), plan)


def test_the_lines_word_for_word():
    # refs: AC-394
    journal = [("technical_docs/journal.md", UNKNOWN)] * 2
    rest = [("technical_docs/log/2026.md", UNKNOWN), ("docs/adr/001-a.md", UNKNOWN), ("README.md", UNKNOWN),
            ("README.md", LINK), ("docs/bin.md", "E-CHECK-BINARY")]
    record = owed.record(journal + rest)
    told = ["  by code: E-CITE-UNKNOWN 5, E-LINK-TARGET 1",
            "  by folder: root files 2, technical_docs 2, docs/adr 1, and 1 more folder 1"]
    unread = "to mend: 1 file that tessr check cannot read whole, and refuses: docs/bin.md (E-CHECK-BINARY)"
    assert wire.debt_kept_lines(record, False) == [
        "debt: 6 findings in 4 files, kept as debt: counted, never blocking", *told, TO_PAY, TO_LEAVE, unread, TO_MEND]
    assert wire.debt_kept_lines(record, True) == [
        "debt: 6 findings in 4 files, would be kept as debt: counted, never blocking", *told, unread]
    assert wire.debt_kept_lines(owed.record([("a.md", LINK)]), True)[0] == \
        "debt: 1 finding in 1 file, would be kept as debt: counted, never blocking"
    assert wire.debt_kept_lines(owed.record([]), False) == []
