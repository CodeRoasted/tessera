"""The bridge from `models/borne-numbers` to the code: each step of the model that the code takes, run in the code, ends
where the model does (ADR-2.2, the drafted criterion's *Every history*). An act is one call of `decide`, a push one commit
built and read back, a read-back one call of `stands`. What the clone reads and the remote's lease are the model's: git,
the disk and the network are out."""

from __future__ import annotations

from collections import Counter

import pytest

from support import bornemodel as model
from support.deciding import BACK, ENDED, GIVEN, HELD, READ, REFUSED, Case, Objects, decided, stands
from tessr.registries import ledger

DAY, BLOB, CLONE = "2026-12-30", "a" * 40, ("c" * 6, "0" * 16)
WAYS = {"t": READ, "h": HELD}


def place(document: int) -> str:
    return f"d{document}"


def case(m, l: model.Ledger, x, act: tuple[str, ...]) -> Case:
    """What the clone reads of the model's documents `m`, its Ledger `l` and the numbers `x` that the history shows removed."""
    files = {place(d): (WAYS[way], n) if way in WAYS else None for d, (way, n) in enumerate(m, 1) if way != "g"}
    rows = {n: place(l.row[n - 1]) if l.row[n - 1] else ENDED for n in model.NUMBERS if l.row[n - 1] or l.end[n - 1]}
    hist = tuple(n for n in model.NUMBERS if x[n - 1] and n not in rows)
    owners = {n: l.end[n - 1] or x[n - 1] for n in model.NUMBERS if n in hist or rows.get(n) == ENDED}
    return Case(files, rows, l.cnt, act, hist, (), {n: ("elsewhere", {place(d): "text"}) for n, d in owners.items()})


def asked(view: model.View, word: str, documents: frozenset[int]) -> Case:
    """The act of the model that `word` names, on what the clone read."""
    [first, *_] = documents
    act = {"Folder": ("folder",), "Path": ("path", place(first)), "Mint": ("mint", place(first))}[word]
    return case(view.m, view.l, view.x, act)


def giving(view: model.View, op: frozenset[tuple[int, int]]) -> Case:
    """An act of the model that gives `op` on `view`."""
    return next(asked(view, word, documents) for word, documents, named in model.acts(view)
                if model.given(view, documents, named) == op)


def misnamed(view: model.View, documents: frozenset[int]) -> bool:
    """Whether one of `documents` claims the number that the file of an Entry of another number states too. The model
    refuses that claim, and the enumeration of the same contract gives it (`numbercases.expected`): not judged here."""
    return any(view.m[d - 1][0] == "t" and view.m[d - 1] == view.m[e - 1] for d in documents for e in view.l.row if e not in (0, d))


@pytest.mark.reads_repository
def test_the_steps_are_those_of_the_model():
    """The model's text changed: port the change to `support/bornemodel.py`, compare its graph with TLC's, then write the
    new digest."""
    assert model.rules() == model.RULES
    seen, count = set(), 0
    for state, _, after in model.graph():
        seen |= {state, after}
        count += 1
    assert (len(seen), count) == (31_236, 64_199)


def test_each_act_of_the_model_gives_what_the_code_gives():
    """The refused acts too, which the graph does not show."""
    views = {state.at.view for state, _, _ in model.graph() if state.at.got and not state.at.op}
    found = Counter()
    for view in views:
        for word, documents, named in model.acts(view):
            op = model.given(view, documents, named)
            if op is None or misnamed(view, documents):
                found["past the model's numbers" if op is None else "misnamed"] += 1
                continue
            answer = decided(asked(view, word, documents))
            got = {(at, n) for at, (what, n) in answer.verdicts.items() if what in (GIVEN, BACK)}
            shown = REFUSED if any(what == REFUSED for what, _ in answer.verdicts.values()) else got
            assert shown == (REFUSED if op == "refused" else {(place(d), n) for d, n in op}), (view, word)
            found["refused" if op == "refused" else "given" if op else "left aside"] += 1
    assert min(found[each] for each in ("given", "refused", "left aside")) > 0 and found["misnamed"] < 20, found


def test_each_push_of_the_model_writes_the_ledger_the_code_writes():
    git, heads, pushes = Objects(), {}, set()

    def rows(held: model.Ledger) -> list[ledger.Row]:
        return [ledger.Row(n, *((ledger.ACTIVE, place(held.row[n - 1])) if held.row[n - 1] else (ledger.REMOVED, "elsewhere")), BLOB)
                for n in model.NUMBERS if held.row[n - 1] or held.end[n - 1]]

    def head(held: model.Ledger) -> ledger.LedgerHead:
        if held not in heads:
            files = {"counter": f"{held.cnt}\n", "registry": "adr\n", "prefixes": "ADR\n",
                     "granted": "".join(f"{row.number}\t{DAY}\n" for row in rows(held)),
                     **({"entries": "".join(row.line() for row in rows(held))} if rows(held) else {})}
            built = ledger._build(git, {name: text.encode() for name, text in files.items()}, (), "a Ledger\n")
            built.write(git)
            heads[held] = ledger.read_heads(git, [built.commit])[built.commit]
        return heads[held]

    for state, word, after in model.graph():
        if word == "Push" and after.at.sent:
            pushes.add((state.at.view, state.at.op, after.led))
    for view, op, led in pushes:
        grants = decided(giving(view, op)).grants
        dates = {row.number: DAY for row in rows(led) if row.number not in head(view.l).by_number()}
        built = ledger.build_child(git, head(view.l), led.cnt, rows(led), "", *CLONE, "m\n", dates=dates, grants=grants)
        built.write(git)
        read = ledger.read_heads(git, [built.commit])[built.commit]
        assert (read.counter, read.rows) == (led.cnt, tuple(rows(led))), (view, op)
    assert len(pushes) > 100


def test_each_read_back_of_the_model_reports_what_the_code_lets_stand():
    """The run keeps the Horizon it began with: `hist` is every removal but those already behind it."""
    found = Counter()
    for state in {state for state, word, _ in model.graph() if word == "ReadBack"}:
        view, removed = state.at.view, tuple(0 if hidden else d for d, hidden in zip(state.first, state.at.view.h))
        before = giving(view, state.at.op)
        stood = stands(decided(before).grants, before, case(state.main, model.Ledger(state.led.cnt), removed, before.act))
        assert stood == model.reported(state), state
        found[stood] += 1
    assert found[True] and found[False], found
