"""ADR-26.2.24.5: a notice's first line, `tessr: notice[<kind>]: <text>`, ends with no full stop, whatever its kind:
it often ends with a path, a number or a command a reader copies, and a full stop after one reads as part of it.
`notice[unfinished]` is the one exception and no second rule: its line is an error's own line, `; expected <x>, found
<y>.`, with `notice[unfinished]: <CODE>: ` in place of `error[<CODE>]: ` (tests/citations/test_check_worktree_staged.py
holds it to the line the commit prints).

The rule is read twice. In the package's source, statically, as tests/doors/test_cli_next_paste.py reads the `next:`
texts: every text built around a `notice(<kind>)` paint, an f-string read with `{}` for each value it formats. And as
printed: every notice line an example of the User guide or of the command manual shows, each written from a run by
the replays."""

from __future__ import annotations

import ast
import re

import pytest

from support.guide_replay import GUIDE
from support.world import SRC
from tessr.doors.cli import HOOK_NOTICES, STATUS_NOTICES

SOURCE = SRC / "tessr"
MANUAL = SOURCE / "manual" / "examples"
UNFINISHED = "unfinished"
PRINTED = re.compile(r"^ *(?:tessr: )?notice\[([a-z]+)\]: .*$", re.MULTILINE)
"""A notice's first line as a page shows it: after `tessr: ` from every command but `tessr status`, whose notices
stand under its listing."""


def _text(node: ast.AST) -> str | None:
    """`node`, a string, an f-string or a `+` of them, as its text with `{}` for each value it formats; None for
    anything else."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(part.value if isinstance(part, ast.Constant) else "{}" for part in node.values)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left, right = _text(node.left), _text(node.right)
        return (left if left is not None else "{}") + (right if right is not None else "{}")
    return None


def _kind(node: ast.AST) -> str | None:
    """The kind of the notice an f-string paints, the one argument of its `.notice(<kind>)` call; None when it paints
    none."""
    for part in ast.walk(node):
        if isinstance(part, ast.Call) and isinstance(part.func, ast.Attribute) and part.func.attr == "notice" \
                and len(part.args) == 1 and isinstance(part.args[0], ast.Constant):
            return part.args[0].value
    return None


def notice_texts() -> list[tuple[str, str, str]]:
    """Every notice text of the package's source: where it is written, its kind, and its first line, the widest text
    built around the paint, a string, an f-string or a `+` of them."""
    found = []
    for path in sorted(SOURCE.rglob("*.py")):
        tree = ast.parse(path.read_text("utf-8"))
        inside = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
        for node in ast.walk(tree):
            if not isinstance(node, ast.JoinedStr) or _kind(node) is None:
                continue
            whole = node
            while isinstance(inside.get(whole), ast.BinOp) and isinstance(inside[whole].op, ast.Add):
                whole = inside[whole]
            found.append((f"{path.relative_to(SOURCE).as_posix()}:{node.lineno}", _kind(node),
                          _text(whole).split("\n", 1)[0]))
    return found


def test_the_scan_reads_every_kind_of_notice_the_command_line_prints():
    """The collector is an instrument: a change that hid the notice texts from it would pass the rule vacuously. It
    reads a text of every kind the hook passes through and `tessr status` prints, the unfinished notice aside, whose
    line is an error's, rewritten."""
    kinds = {kind for _, kind, _ in notice_texts()}
    known = {head.split("[")[1].rstrip("]") for head in HOOK_NOTICES} | set(STATUS_NOTICES)
    assert known - kinds == set() and len(notice_texts()) >= 25, (sorted(known - kinds), len(notice_texts()))
    assert all(line.startswith(("tessr: {}: ", "{}: ")) or kind == UNFINISHED for _, kind, line in notice_texts()), \
        [item for item in notice_texts() if not item[2].startswith(("tessr: {}: ", "{}: "))]


def test_no_notice_of_the_source_ends_its_line_with_a_full_stop():
    found = [f"{where}: notice[{kind}]: {line!r}" for where, kind, line in notice_texts()
             if kind != UNFINISHED and line.endswith(".")]
    assert found == [], "\n".join(found)


@pytest.mark.reads_repository
def test_no_notice_a_page_shows_ends_with_a_full_stop_but_a_drafting_notice_which_ends_with_one():
    """As printed: each notice line of an example, which the replays write from a run. The pages show notices of
    both sorts, so the reading that finds no full stop does read them."""
    shown = [(path.name, hit.group(0).strip(), hit.group(1)) for folder in (GUIDE, MANUAL)
             for path in sorted(folder.glob("*.md")) for hit in PRINTED.finditer(path.read_text("utf-8"))]
    unfinished = [item for item in shown if item[2] == UNFINISHED]
    others = [item for item in shown if item[2] != UNFINISHED]
    assert len(others) >= 20 and len({kind for _, _, kind in others}) >= 6 and unfinished, (len(others), len(unfinished))
    assert [f"{file}: {line}" for file, line, _ in others if line.endswith(".")] == []
    assert [f"{file}: {line}" for file, line, _ in unfinished if not line.endswith(".")] == []
