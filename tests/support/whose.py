"""The names by which the tests call the one function that says whose document each file is, and the values that it reads
(ADR-5.2, *A file name that an Entry has had is never given to another Entry*). The contract gives the rule, and that the
function reads no git, no disk and no clock. The module, `tessr.registries.whose`, and the names below are chosen here, in
this one file: no test calls it another way.

- `Document(text, body, title)`: `text` its blob's id; `body` tells its text with its title left out; `title` `""` for none.
- `Unread(text)`: a document that a reader fails on. Its text is known by its id, and nothing else of it is.
- `Entry(names, place, recorded, followed, newest, texts, titles, retired)`: each name that it has had; the name where the
  Default branch has it, None where that branch holds it no more; the name that the Ledger records; the files that git's exact
  moves give it, commit by commit on the branch; its newest version on the Default branch; the texts and the titles that the
  record has for it.
- `Tree(files, lines, changed, blank, behind)`: the document at each name; the name that a `relink` line gives each Entry;
  the names whose file is not the Default branch's; the texts that say nothing; the files that wait for a merge.
- `whose(entries, tree)`: a `Told`, of three mappings: `places`, the file of each Entry, None where it has none; `files`, the
  finding of each file that has one; `lines`, that of each Entry whose line has one.

The findings of a file: `Merge()`, *a branch that is behind*; `Name(had, holds)`, the first row of the table, the entries whose
name it is and those whose document it is; `NotRead(entry, anothers)`, whether the record gives the file to another one,
so that no line offers it; `May(entries, moved, title, name)`, the second row, the entries
that it may be of, those of them whose line needs another name first, and whether a new document lacks a title and a name;
`Had(entries)`, the third row; `Copy(entry)`, one that the title alone of the Entry's place keeps from a question; and
`Fails()`, a file that a reader fails on.
Those of a line: `Gone()`, `Twice()` and `Elsewhere(name)`, whether the file it names has another Entry's name."""

from __future__ import annotations

from functools import cache
from importlib import import_module
from typing import Any

from support import placerule as rule


@cache
def core() -> Any:
    return import_module("tessr.registries.whose")


def _document(held: rule.Doc) -> Any:
    return core().Unread(held.text) if held.title is None else core().Document(held.text, held.body, held.title)


_document = cache(_document)


def told(tree: rule.Tree) -> rule.Told:
    """What the product's function says of `tree`, in the words of `support.placerule`."""
    names = core()
    entries = {number: names.Entry(entry.names, entry.place, entry.recorded, entry.followed, _document(entry.newest),
                                   entry.texts, entry.titles, entry.retired) for number, entry in tree.entries.items()}
    answer = names.whose(entries, names.Tree({name: _document(held) for name, held in tree.files.items()}, dict(tree.lines),
                                             tree.changed, tree.blank, tree.behind))
    return rule.Told(dict(answer.places), {name: _said(found) for name, found in answer.files.items()},
                     {number: _said(found) for number, found in answer.lines.items()})


def _said(found: Any) -> tuple:
    names = core()
    match found:
        case names.Merge():
            return (rule.MERGE,)
        case names.Name():
            return rule.NAME, frozenset(found.had), frozenset(found.holds)
        case names.NotRead():
            return rule.NOT_READ, found.entry, found.anothers
        case names.May():
            return rule.MAY, frozenset(found.entries), frozenset(found.moved), found.title, found.name
        case names.Had():
            return rule.HAD, frozenset(found.entries)
        case names.Copy():
            return rule.COPY, found.entry
        case names.Fails():
            return (rule.FAILS,)
        case names.Gone():
            return (rule.GONE,)
        case names.Twice():
            return (rule.TWICE,)
        case names.Elsewhere():
            return rule.ELSEWHERE, found.name
    raise AssertionError(f"`whose` answers {found!r}")
