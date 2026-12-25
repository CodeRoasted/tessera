"""What `tessr check` offers for a gone section: the `Trail` of src/tessr/citations/scopes.py itself, over a fake view.

`offered` is the condition `section_move` puts on it; `python3 sim/selftest.py` compares it with `section_move`."""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from tessr.citations import scopes
from tessr.registries import moves as moving

REGISTRY = SimpleNamespace(prefix="DEC", key="dec")


class View:
    """The four things `Trail` asks of a `Foreign`, from a model's tip."""

    scope, tip = "pub", "0" * 40

    def __init__(self, state: dict) -> None:
        self.state = state

    def entry(self, address: str):
        entry_id = address.split(".")[0]
        return REGISTRY, SimpleNamespace(entry_id=entry_id, path=entry_id, key=None, state="active")

    def nodes(self, registry, entry_id: str, path: str, key) -> dict[str, str]:
        return {entry_id: entry_id, **{a: s.title for a, s in self.state.items() if a.split(".")[0] == entry_id}}

    def body(self, address: str) -> str | None:
        return self.state[address].body if address in self.state else None


def moves(lines) -> moving.Moves:
    out = []
    for n, l in enumerate(lines, 1):
        if l.target == l.source:
            out.append(moving.Line(n, moving.CONFIRM, (l.source, l.title, l.to, l.body)))
        else:
            fields = (l.source, l.title, l.target or moving.DROPPED, l.to)
            out.append(moving.Line(n, moving.SECTION, fields if l.body is None else (*fields, l.body)))
    return moving.Moves(tuple(out))


def trail(commit) -> scopes.Trail:
    return scopes.Trail(View(commit.state), moves(commit.lines), lambda title: title)


def offered(found: scopes.Trail, address: str) -> str | None:
    """The one address every line that can speak of the gone `address` leads to, and that rests; else None."""
    reached = {end.address for end in found.ends(address, None)}
    target = next(iter(reached)) if len(reached) == 1 else None
    return target if target is not None and found.rests(target) else None
