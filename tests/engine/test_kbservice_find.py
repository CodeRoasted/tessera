"""`tessr find` over an imported Knowledge base (ADR-36.2.10, ADR-30.2.6): the engine's own `find` over the roots and
fields the file shows, under the one work budget.

The find fixture of AC-496 is committed twice: at `C`, as AC-496 builds it, and at `G`, grown as AC-504 grows it and
with a second note long enough to pass the work budget (AC-503). Each commit is exported with a view that shows
everything, signed with a key generated here, and imported into a folder that holds no git and no clone.

- **AC-333, AC-506**: every query of AC-497 to AC-504 that the find tests hold answers through `tessr system mcp` in
  the clone with `tree` the commit, and with `--kb`, the same bytes outside `coordinate`, `fetched` and
  `knowledge_base`, refusals included; and so does `tessr find --json` in the clone and outside it with
  `TESSR_KB_DIR`. `coordinate` takes the clone's shape (ADR-30.2.6).
- **AC-506, over a view that withholds** `ADR-2` and the section `ADR-3.1`, cut with `dangling = "redact"`: no hit
  names what is withheld; every row of `stages` counts what the file shows, as counted here from the file's own
  text; `--n 2` counts 0 as a number never allocated does; the order is the same from a tree where the withheld text
  is twice as long; a field whose line the view rewrote is not written.
- **AC-580**: a query over its work budget is refused `E-FIND-BUDGET` with the same bytes in the clone and over the
  import, before any match.
- **AC-507, AC-337**: `tools/list` is the same bytes in the clone and over the folder.

`--follow` (AC-511) is not built: `FOLLOWING` holds its queries, and their test is red until it is."""

from __future__ import annotations

import json
import subprocess
import time
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import pytest

from support import kbimport
from support.finding import (ADR, ADR_PATHS, COUNTER, GLO, NOTE, NOTE_PATHS, RULE, RULINGS, documents, finding_repo,
                             fixture_parts, grown_documents, row_counts)
from support.kb import unzipped
from support.mcp import declare_mcp
from support.world import World, write_lf
from tessr.documents.markdown import split_lines
from tessr.engine.kbfind import Numbered
from tessr.engine.kbservice import KnowledgeService
from tessr.foundation.errors import TesseraError
from tessr.foundation.pattern import Pattern

CALLS = 6000
"""The door's calls a minute, the most a declaration allows, in the clone and over each folder alike: one session
asks every query."""
THIRD_RULING = "**Date:** 2026-02-01.\n\nA day is the UTC day of the push.\n"
BLOCK_RULING = f"**Date:** 2026-02-01.\n**Informs:**\nthe block of {ADR}-1\n\nA day is the UTC day of the push.\n"
FOURTH_RULING = "**Date:** someday\n"
TWICE_RULING = f"**Date:** someday\n**Date:** 2026-05-05\n**Follows:**\n{ADR}-1\n"
SECOND_RULING = "**Date:**\n2026-03-05\n"
FOLLOWING_RULING = f"**Date:**\n2026-03-05\n**Follows:** {ADR}-3\n"
FOLLOWS = """
[[registries.rulings.shape.fields]]
name = "Follows"
value = "addresses"
cites = ["adr"]
required = false
"""
"""At `G`, the rulings declare a field of kind `addresses`, which the second ruling writes on its line and the fourth
as a block below its name, which is not read for that kind."""
FIRST_RULING = "A cache entry may be 30 seconds old.\n"
CITING_RULING = f"A cache entry may be 30 seconds old, as {ADR}-3 says.\n"
"""At `G`, the third ruling writes its `text` field as a block below its name, whose value is read; the first cites in
its text, outside its field, an Address its field does not cite; the retired fourth writes its date twice, and the
first is the value. The retired fourth decision's file is deleted, so
the file serves its text from the history and the tree holds none."""
HEAVY = r"(\w{255}){16}"
"""The largest pattern of the dialect (AC-503): over the grown fixture's second note, it passes the work budget."""
LONG_NOTE = ("filler words on a line of the long note\n" * 12 + "\n") * 40
"""The second note at `G`: 480 lines of filler, over which `HEAVY` would read more than the budget allows (AC-503)."""
NOTE_ITEMS = "- a first item of the long note\n- a second item of the long note\n***\n\n"
"""The list the second note opens with at `G`, where that note is retired: its items are parts of kind `item`, which
`resolve` answers with no kind for a retired Entry, and the break that closes it, on the line after the last item,
is the note's own line."""
WITHHELD_SECTION = f"{ADR}-3.1"
WITHHOLDS = ('schema = 1\n[views.part]\ninclude = ["*"]\n'
             f'exclude = ["{ADR}-2", "{WITHHELD_SECTION}"]\ndangling = "remove"\nhistory = true\n')
"""A view that withholds `ADR-2` and the section `ADR-3.1`; a link to a withheld node becomes its link text."""
NO_GLOSSARY = 'schema = 1\n[views.part]\ninclude = ["*"]\nexclude = ["glossary"]\ndangling = "remove"\nhistory = true\n'
"""A view that withholds the whole of `glossary`."""
LINKED_FIELD = f"**Informs:** [the key by path](adr/{ADR}-2.md)"
"""`RULE-1`'s field `Informs` at `F`: a link to the document of `ADR-2`, which the view rewrites to its text."""


OFF_SHAPE = (f"{ADR}-4", f"{RULE}-2", f"{RULE}-4")
"""The entries whose field `check` refuses (AC-500): retired at both commits, so that `check` passes and the commit
is exported, while the file still holds their text and their fields off shape, a retired Entry being searched and its
fields carried as written, and never judged by the shape (C6 judges the resolving entries alone)."""


QUERIES: list[dict[str, Any]] = [
    # AC-496, AC-497: what no declaration holds is refused; what one holds is read
    {"registry": "adr"}, {"registry": ADR}, {"registry": "adr,rulings"},
    {"registry": "docs/adr"}, {"registry": "docs"}, {"plan": True}, {"plan": True, "n": "1"}, {},
    {"registry": "adr", "where": ["Phase = done"]}, {"registry": "adr", "where": ["status = accepted"]},
    {"registry": "notes", "where": ["Status = accepted"]}, {"registry": "adr", "where": ["Status = done"]},
    {"registry": "adr", "where": ["Status > accepted"]}, {"registry": "rulings", "where": ["Date > yesterday"]},
    {"registry": "rulings", "where": [f"Informs cites {GLO}-1"]}, {"registry": "adr", "where": ["state = done"]},
    {"registry": "adr", "where": [f"superseded-by = {RULE}-1"]}, {"registry": "adr", "where": ["Status is accepted"]},
    {"registry": "adr", "where": ["Status ="]}, {"registry": "adr", "section": ["7"]},
    {"registry": "glossary", "depth": "0"}, {"registry": "glossary", "kind": ["entry"]},
    {"registry": "adr", "kind": ["paragraph"]}, {"registry": "adr", "n": "2..x"}, {"registry": "adr", "depth": "3..1"},
    {"registry": "adr", "order": "score", "words": ["cache"]}, {"registry": "adr", "order": "rank"},
    {"registry": "adr", "regex": "cache", "words": ["ledger"]}, {"registry": "adr", "any": True},
    {"registry": "adr", "title": "(a"}, {"registry": "rulings", "where": ["Informs ~ (a"]},
    {"registry": "adr", "heading": "a{5000}"},
    *({"registry": "adr", "where": [predicate], "list": True}
      for predicate in ("Status", "!Status", "state = active", "superseded-by", "!superseded-by",
                        "state in retired,removed", f"superseded-by = {ADR}-3", "Status!=accepted",
                        "Status in proposed, accepted")),
    {"registry": "adr", "section": ["Decision"]}, {"registry": "adr", "section": ["2"]},
    # AC-498: 0 for what the tree leaves empty
    {"registry": "adr", "n": "400.."}, {"registry": "notes", "section": ["missing"]},
    {"registry": "notes", "title": "cache"}, {"registry": "adr", "title": "^key the", "depth": "0", "list": True},
    {"registry": "adr", "words": ["cache", "zebra"]},
    {"registry": "adr", "words": ["cache", "zebra"], "any": True, "order": "address", "max_results": 100},
    {"registry": "adr", "words": ["zebra"]},
    # AC-499: the rows of the stages, and the plan
    {"registry": "adr", "n": "2..9", "section": ["Decision"], "where": ["Status != superseded"], "words": ["cache"]},
    {"registry": "adr", "section": ["Decision"], "words": ["cache"]},
    {"registry": "adr", "section": ["Decision"], "words": ["cache"], "plan": True},
    *({"registry": key, "plan": True} for key in ("adr", "glossary", "notes", "rulings")),
    # AC-500: a field's value is the one check judges
    *({"registry": "adr", "where": [predicate], "depth": "0", "list": True}
      for predicate in ("Status = accepted", "Status != superseded", "!Status", "Status",
                        "Status in accepted,superseded", "Status = proposed", "Status in proposed,accepted,superseded",
                        "Status != accepted", "state = retired", "state = active", "state != bound", "superseded-by",
                        f"superseded-by = {ADR}-3", f"superseded-by != {ADR}-3")),
    {"registry": "adr", "where": ["Status != superseded"], "depth": "0", "list": True},
    *({"registry": "rulings", "where": [predicate], "depth": "0", "list": True}
      for predicate in ("Informs ~ .", f"Informs cites {ADR}-2", "Informs", "Informs !~ .", "!Informs",
                        f"Informs cites {ADR}-2.1", f"Informs cites {RULE}-1", f"Informs cites {ADR}-1",
                        "Informs !~ adr", "Informs ~ key", "Date < 2026-02-01", "Date = 2026-02-01",
                        "Informs ~ block", f"Informs cites {ADR}-3", "Date = 2026-05-05", "Date ~ some",
                        f"Follows cites {ADR}-1", f"Follows cites {ADR}-3", "Follows", "!Follows")),
    {"registry": "adr", "n": "4", "depth": "0"}, {"registry": "adr", "n": "1", "depth": "0"},
    {"registry": "adr", "n": "3", "depth": "0"}, {"registry": "rulings"},
    {"registry": "rulings", "where": ["Date >= 2026-01-01"], "list": True},
    # AC-501: parts, hits and passages
    *({"registry": key, "regex": ".", "list": True} for key in ("adr", "glossary", "notes", "rulings")),
    *({"registry": key, "n": str(number), "order": "address", "max_results": 2, "offset": offset}
      for key, number in (("adr", 1), ("adr", 2), ("rulings", 2), ("notes", 1), ("glossary", 2))
      for offset in (0, 2)),
    {"registry": "adr", "words": ["expires"]}, {"registry": "adr", "n": "1", "regex": "Status"},
    {"registry": "adr", "words": ["cache"], "max_results": 100}, {"registry": "adr", "n": "2..3", "depth": "0"},
    {"registry": "adr", "n": "2", "depth": "0", "list": True}, {"registry": "notes", "kind": ["item"]},
    {"registry": "adr", "depth": "0", "list": True}, {"registry": "adr", "depth": "2..", "list": True},
    {"registry": "adr", "heading": "^Decision", "list": True}, {"registry": "adr", "heading": "^expiry$", "list": True},
    {"registry": "adr", "kind": ["entry", "heading"], "depth": "0..1", "n": "1", "list": True},
    {"registry": "adr", "section": ["2.1", "Context"], "n": "1", "list": True},
    {"registry": "notes", "section": ["2"], "list": True}, {"registry": "adr", "n": "1"},
    {"registry": "adr", "n": "1", "list": True}, {"registry": "adr", "words": ["cache key"]},
    {"registry": "adr", "words": ["CACHE KEY"]}, {"registry": "adr", "words": ["Cache"]},
    {"registry": "adr", "words": ["slow.\nA cache"], "order": "address"}, {"registry": "adr", "words": ["-cache"]},
    {"registry": "adr", "words": "cache ledger"}, {"registry": "adr", "words": '"cache key" digest'},
    {"registry": "adr", "words": '"cache key'},
    # AC-502: the order
    *({"registry": "adr", "words": list(words), **({} if every else {"any": True}), "max_results": 100, "list": True}
      for words, every in ((("cache", "ledger"), False), (("cache", "ledger"), True), (("cache",), True),
                           (("key", "digest", "path"), False), (("ledger",), True))),
    {"registry": "rulings", "words": ["cache"], "list": True}, {"registry": "adr", "max_results": 100},
    {"registry": "notes"}, {"registry": "adr", "regex": "cache", "list": True},
    *({"registry": "adr", "words": ["cache", "ledger"], "max_results": 100, "list": True, **narrowing}
      for narrowing in ({"n": "2..9"}, {"section": ["Decision"]}, {"where": ["Status != superseded"]},
                        {"where": ["Status = accepted"]}, {"depth": "1"})),
    {"registry": "adr", "words": ["ledger"], "list": True},
    {"registry": "adr", "words": ["ledger"], "list": True, "order": "address"},
    {"registry": "adr", "words": ["ledger"], "list": True, "order": "rank"},
    {"registry": "adr", "words": ["path"]}, {"registry": "adr", "words": ["path"], "where": ["state = active"]},
    {"registry": "adr", "words": ["path"], "where": ["state = retired"]},
    {"registry": "adr", "words": ["cache", "ledger"], "any": True}, {"registry": "adr", "n": "1..3"},
    {"registry": "rulings", "where": ["Date >= 2026-01-01"]}, {"registry": "notes", "words": ["needle"]},
    {"registry": "adr", "regex": r"\bkey\b"}, {"registry": "glossary", "words": ["ledger"]},
    {"registry": "adr", "heading": "^decision", "regex": r"\bkey\b", "offset": 1},
    {"registry": "rulings", "where": ["Date >= 2026-01-01", "!Informs"]},
    # AC-503: patterns and the work budget
    {"registry": "adr", "regex": HEAVY}, {"registry": "adr", "regex": "^# .*cache", "list": True},
    {"registry": "adr", "regex": "Cache", "list": True}, {"registry": "adr", "regex": r"\Wcache\W", "n": "4", "list": True},
    {"registry": "adr", "regex": "slow.$", "list": True}, {"registry": "adr", "regex": "slow..a cache", "list": True},
    {"registry": "adr", "title": "DIGEST", "depth": "0", "list": True},
    {"registry": "adr", "title": "digest$", "depth": "0", "list": True},
    {"registry": "notes", "regex": HEAVY}, {"registry": "notes", "n": "1", "kind": ["item"], "regex": HEAVY},
    {"registry": "notes", "regex": "filler"},
    # AC-504: the bounds
    {"registry": "adr", "words": ["cache"]}, {"registry": "adr", "words": ["cache"], "list": True, "order": "address"},
    {"registry": "adr", "words": ["cache"], "max_results": 100, "order": "address"},
    {"registry": "adr", "words": ["cache"], "max_results": 1}, {"registry": "adr", "words": ["cache"], "offset": 144},
    {"registry": "adr", "words": ["cache"], "order": "address", "offset": 150},
    {"registry": "adr", "words": ["cache"], "order": "address", "max_results": 7, "offset": 7},
    {"registry": "adr", "words": ["cache"], "max_results": 100}, {"registry": "adr", "words": ["cache"], "max_results": 5,
                                                                  "offset": 5},
    {"registry": "adr", "words": ["cache"], "n": "5", "order": "address", "offset": 12},
    {"registry": "adr", "words": ["cache"], "max_results": 100, "list": True},
    {"registry": "notes", "words": ["needle"], "list": True}, {"registry": "adr", "regex": ".", "max_results": 100},
    {"registry": "adr", "regex": ".", "max_results": 1, "offset": 9},
]
"""Every query of AC-497 to AC-504 that the find tests hold (tests/citations/test_find.py, test_find_order.py,
tests/doors/test_mcp_find.py), as the MCP door's `find` takes it: each is asked at both commits."""

CLI_ONLY = [("adr", "--regex", ".", "--max-results", "100", "--max-bytes", "2000"),
            ("adr", "--regex", ".", "--max-results", "100", "--max-bytes", "1500"),
            ("notes", "--regex", ".", "--max-bytes", "150000"), ("adr", "cache", "--max-bytes", "1499"),
            ("adr", "cache", "--max-results", "101"), ("adr", "cache", "--offset", "-1"),
            ("--", "adr", "-cache")]
"""What only the command line asks: `--max-bytes`, which the door's schema does not take, and its operands."""


def argv(query: dict[str, Any]) -> tuple[str, ...]:
    """A door's query as `tessr find` takes it on the command line."""
    out: list[str] = []
    if "registry" in query:
        out.append(query["registry"])
    for name in ("n", "title", "heading", "depth", "regex", "order"):
        if name in query:
            out += [f"--{name}", query[name]]
    for name in ("section", "kind", "where"):
        for value in query.get(name, ()):
            out += [f"--{name}", value]
    for name, option in (("offset", "--offset"), ("max_results", "--max-results")):
        if name in query:
            out += [option, str(query[name])]
    for name, option in (("any", "--any"), ("plan", "--plan"), ("list", "--list")):
        if query.get(name):
            out.append(option)
    words = query.get("words", [])
    if isinstance(words, str):
        words = words.split()
    return (*out, *(["--"] if any(word.startswith("-") for word in words) else []), *words)


CLI_QUERIES = [argv(query) for query in QUERIES[::9]] + CLI_ONLY
"""The command line's share: every ninth query of the door's, and what only the command line asks."""


def canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def compared(answer: Any) -> Any:
    """An answer less the fields ADR-30.2.6 states differ: `coordinate`, `fetched` and `knowledge_base`."""
    if not isinstance(answer, dict):
        return answer
    return {key: value for key, value in answer.items() if key not in kbimport.OUTSIDE}


def differences(one: Any, two: Any, path: str = "") -> list[str]:
    """Every field in which two answers differ, by its path: one held by a single answer, or held by both with two
    values."""
    if isinstance(one, dict) and isinstance(two, dict):
        out = []
        for key in sorted(set(one) | set(two)):
            where = f"{path}.{key}" if path else key
            if key not in two:
                out.append(f"{where}: in the clone's answer alone")
            elif key not in one:
                out.append(f"{where}: in the import's answer alone")
            else:
                out += differences(one[key], two[key], where)
        return out
    if isinstance(one, list) and isinstance(two, list) and len(one) == len(two):
        return [found for at, (left, right) in enumerate(zip(one, two)) for found in
                differences(left, right, f"{path}[{at}]")]
    return [] if canonical(one) == canonical(two) else [f"{path or '(the answer)'}: {canonical(one)[:300]} != "
                                                         f"{canonical(two)[:300]}"]


@dataclass
class Served:
    world: World
    repo: Path
    commits: dict[str, str]
    folders: dict[str, Path]
    files: dict[str, Path]
    publisher: kbimport.Key

    def folder(self, name: str, file: Path) -> Path:
        self.publisher.sign(kbimport.manifest_of(file))
        made = kbimport.folder(self.world.root / "elsewhere" / name / "kb", [file],
                               kbimport.trust({"upstream": self.publisher.line},
                                              extra=f"[mcp]\nmax_calls_per_minute = {CALLS}"))
        self.folders[name] = made
        return made

    def export(self, name: str, commit: str, policy: str, view: str) -> Path:
        out = self.world.root / "out" / name
        out.mkdir(parents=True)
        policy_file = out / "views.toml"
        write_lf(policy_file, policy)
        file = out / f"{view}.kb.zip"
        done = self.world.tessr(self.repo, "kb", "export", view, "--policy", str(policy_file), "--tree", commit,
                                "--out", str(file))
        assert done.code == 0, f"tessr kb export {view} --tree {commit}: exit {done.code}\n{done.out}{done.err}"
        self.files[name] = file
        return file

    def door(self, folder: str | None, calls: list[tuple[str, dict[str, Any]]]) -> list[kbimport.Answer]:
        if folder is None:
            return kbimport.session(self.world, self.repo, calls)[1]
        kb = self.folders[folder]
        return kbimport.session(self.world, kb.parent, calls, "--kb", str(kb))[1]

    def cli(self, folder: str | None, *asked: str, tree: str | None = None):
        if folder is None:
            return kbimport.cli(self.world, self.repo, "find", "--json", *(("--tree", tree) if tree else ()), *asked)
        kb = self.folders[folder]
        return kbimport.cli(self.world, kb.parent, "find", "--json", *asked, env={"TESSR_KB_DIR": str(kb)})


@pytest.fixture(scope="module")
def served(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("find-import")
    world = World(root)
    made = None
    try:
        repo = finding_repo(world)
        declare_mcp(world, repo, max_calls_per_minute=CALLS)
        identity = world.tessr(repo, "system", "identity")
        assert identity.code == 0, f"tessr system identity: exit {identity.code}\n{identity.out}{identity.err}"
        assert world.git(repo, "status", "--porcelain") == "", "the identity changed the working tree"
        for address in OFF_SHAPE:
            retired = world.tessr(repo, "retire", address, "--force", "--now", "--json")
            assert retired.code == 0, f"tessr retire {address}: exit {retired.code}\n{retired.out}{retired.err}"
        made = Served(world, repo, {"C": world.git(repo, "rev-parse", "HEAD")}, {}, {},
                      kbimport.key(root / "keys"))
        for path, text in grown_documents().items():
            write_lf(repo / path, text)
        write_lf(repo / NOTE_PATHS[2], NOTE_ITEMS + LONG_NOTE)
        rulings = (repo / RULINGS).read_text(encoding="utf-8")
        assert all(rulings.count(text) == 1 for text in (THIRD_RULING, FIRST_RULING, FOURTH_RULING, SECOND_RULING)), \
            rulings
        write_lf(repo / RULINGS, rulings.replace(THIRD_RULING, BLOCK_RULING).replace(FIRST_RULING, CITING_RULING)
                 .replace(FOURTH_RULING, TWICE_RULING).replace(SECOND_RULING, FOLLOWING_RULING))
        declared = repo / ".tessera/registries.toml"
        write_lf(declared, declared.read_text(encoding="utf-8") + FOLLOWS)
        (repo / ADR_PATHS[4]).unlink()
        world.commit_all(repo, "the grown fixture, a long second note, a field as a block, and the retired fourth "
                               "decision's file deleted")
        retired = world.tessr(repo, "retire", f"{NOTE}-2", "--force", "--now", "--json")
        assert retired.code == 0, f"tessr retire {NOTE}-2: exit {retired.code}\n{retired.out}{retired.err}"
        made.commits["G"] = world.git(repo, "rev-parse", "HEAD")
        texts = documents()
        doubled = {ADR_PATHS[2]: texts[ADR_PATHS[2]] + "".join(
            f"\nThe cache key is the path of the file read, and the ledger keeps it, said again ({number}).\n"
            for number in range(1, 9))}
        doubled[ADR_PATHS[3]] = texts[ADR_PATHS[3]].replace("keyed the cache by path, and a rename lost every entry.",
                                                            "keyed the cache by path, and a rename lost every entry.\n"
                                                            "A rename lost every entry, twice over, every time.")
        world.git(repo, "checkout", "-q", "-b", "doubled", made.commits["C"])
        for path, text in doubled.items():
            write_lf(repo / path, text)
        made.commits["D"] = world.commit_all(repo, "the withheld text twice as long")
        write_lf(repo / RULINGS, texts[RULINGS].replace(f"**Informs:** {ADR}-2.1", LINKED_FIELD))
        made.commits["F"] = world.commit_all(repo, "a field that links to the withheld decision")
        for name in ("C", "G"):
            commit = made.commits[name]
            made.folder(name, made.export(name, commit, kbimport.EVERYTHING, "all"))
        made.folder("part", made.export("part", made.commits["C"], WITHHOLDS, "part"))
        made.folder("part-doubled", made.export("part-doubled", made.commits["D"], WITHHOLDS, "part"))
        made.folder("part-linked", made.export("part-linked", made.commits["F"], WITHHOLDS, "part"))
        made.folder("no-glossary", made.export("no-glossary", made.commits["C"], NO_GLOSSARY, "part"))
        yield made
    finally:
        if made is not None:
            for folder in made.folders.values():
                kbimport.stop(world, folder)
        world.stop_all()


@pytest.fixture(scope="module")
def asked(served: Served):
    """Every query of `QUERIES` at `C` and at `G`, over the clone with `tree` the commit and over the commit's folder:
    each the pair of answers."""
    out = {}
    for name in ("C", "G"):
        over_clone = served.door(None, [("find", {**query, "tree": served.commits[name]}) for query in QUERIES])
        over_import = served.door(name, [("find", query) for query in QUERIES])
        out[name] = list(zip(QUERIES, over_clone, over_import))
    return out


def test_every_find_query_answers_over_the_import_what_it_answers_in_the_clone(served, asked):
    # refs: AC-333, AC-506
    different, refused, answered = [], 0, 0
    for name, pairs in asked.items():
        for query, clone, imported in pairs:
            if clone.refused != imported.refused:
                different.append(f"at {name}, find {canonical(query)}: the clone "
                                 f"{'refuses' if clone.refused else 'answers'}, the import "
                                 f"{'refuses' if imported.refused else 'answers'}:\n  clone : "
                                 f"{canonical(clone.value)[:400]}\n  import: {canonical(imported.value)[:400]}")
                continue
            found = differences(compared(clone.value), compared(imported.value))
            if found:
                different.append(f"at {name}, find {canonical(query)}:\n  " + "\n  ".join(found))
            refused += clone.refused
            answered += not clone.refused
    assert not different, (f"{len(different)} of {2 * len(QUERIES)} queries answer differently over the import, "
                           "outside coordinate, fetched and knowledge_base:\n" + "\n".join(different))
    assert refused >= 2 * 30 and answered >= 2 * 100, (refused, answered)


def test_ac506_an_answer_over_the_import_is_stamped_with_the_clones_coordinate_shape_and_its_part(served, asked):
    stamped = 0
    for name, pairs in asked.items():
        for query, clone, imported in pairs:
            if clone.refused:
                continue
            stamped += 1
            assert not imported.refused, (name, query, imported.value)
            assert imported.value["coordinate"] == clone.value["coordinate"] == \
                {"tree": "commit", "commit": served.commits[name]}, (query, imported.value["coordinate"])
            assert imported.value["fetched"] is None and "fetched" not in clone.value, query
            parts = imported.value["knowledge_base"]["parts"]
            assert [(part["commit"], part["withholds"]) for part in parts] == [(served.commits[name], False)], parts
    assert stamped >= 200, f"{stamped} answers stamped: every answer the clone gives is one the import gives"


def test_tessr_find_json_answers_with_tessr_kb_dir_as_in_the_clone(served):
    # refs: AC-333, AC-506
    different = []
    for name in ("C", "G"):
        for asked in CLI_QUERIES:
            clone = served.cli(None, *asked, tree=served.commits[name])
            imported = served.cli(name, *asked)
            if clone.returncode != imported.returncode:
                different.append(f"at {name}, tessr find {' '.join(asked)}: clone exit {clone.returncode}, import "
                                 f"exit {imported.returncode}\n{clone.stdout}{clone.stderr}\n{imported.stdout}"
                                 f"{imported.stderr}")
                continue
            one, two = json.loads(clone.stdout), json.loads(imported.stdout)
            found = differences(compared(one), compared(two))
            if found:
                different.append(f"at {name}, tessr find {' '.join(asked)}:\n  " + "\n  ".join(found))
            if "error" not in two:
                assert two["knowledge_base"]["parts"][0]["commit"] == served.commits[name], two["knowledge_base"]
    assert not different, "\n".join(different)



FOLLOWING: list[dict[str, Any]] = [
    {"registry": "rulings", "n": "3", "follow": "cites"}, {"registry": "rulings", "n": "3", "follow": "citers"},
    {"registry": "rulings", "n": "3", "follow": "both"}, {"registry": "adr", "follow": "cites"},
    {"registry": "adr", "follow": "citers"}, {"registry": "adr", "follow": "both"},
    {"registry": "rulings", "follow": "both"}, {"registry": "adr", "words": ["cache"], "follow": "both"},
    {"registry": "adr", "follow": "both", "max_results": 1}, {"registry": "adr", "follow": "both", "max_bytes": 256},
    {"registry": "rulings", "plan": True, "follow": "both"}, {"registry": "rulings", "n": "3", "follow": "sideways"},
]
"""The queries of AC-511, asked with the tool's own field: each direction, the cap on the parts, the cap on the bytes,
the plan, and a value outside the three."""


def test_every_query_that_follows_a_citation_answers_over_the_import_as_in_the_clone(served):
    # refs: AC-333
    different, followed = [], 0
    for name in ("C", "G"):
        over_clone = served.door(None, [("find", {**query, "tree": served.commits[name]}) for query in FOLLOWING])
        over_import = served.door(name, [("find", query) for query in FOLLOWING])
        for query, clone, imported in zip(FOLLOWING, over_clone, over_import, strict=True):
            sideways, plan = query["follow"] == "sideways", "plan" in query
            assert clone.refused == sideways, f"find {canonical(query)} in the clone: {canonical(clone.value)[:400]}"
            if sideways:
                assert "E-FIND-FOLLOW" in canonical(clone.value), clone.value
            else:
                assert ("followed" in clone.value) != plan, (query, sorted(clone.value))
                followed += len(clone.value.get("followed", ()))
            found = differences(compared(clone.value), compared(imported.value))
            if found or clone.refused != imported.refused:
                different.append(f"at {name}, find {canonical(query)}:\n  " + "\n  ".join(found))
    assert not different, "\n".join(different)
    assert followed >= 10, f"{followed} parts were reached by a Citation"


# -- AC-506: over a view that withholds ---------------------------------------------------------------------------

def members(file: Path) -> tuple[list[dict[str, Any]], bytes]:
    """The node lines and the text a knowledge base file holds, read here from its zip."""
    held = unzipped(file.read_bytes())
    return [json.loads(line) for line in held["nodes.jsonl"].splitlines() if line], held["text.md"]


def served_texts(file: Path) -> dict[str, str]:
    """The text the file serves for each root, by its path: the fixture's documents as the view shows them."""
    nodes, text = members(file)
    return {node["path"]: text[node["text_at"]:node["text_at"] + node["text_bytes"]].decode("utf-8")
            for node in nodes if node["parent"] is None and node.get("text_at") is not None
            and node["registry"] == "adr"}


def named(hit: dict[str, Any]) -> list[str]:
    """What a hit names of the tree: its node, its Entry, its successor and its fields' values."""
    return [hit["address"], hit["entry"], hit["superseded_by"] or "",
            *(str(field["value"]) for field in hit["fields"].values())]


def test_ac506_no_hit_names_an_entry_or_a_section_the_view_withholds(served):
    queries = [{"registry": key, "regex": ".", "list": True, "max_results": 100}
               for key in ("adr", "glossary", "notes", "rulings")]
    queries += [{"registry": "adr", "words": words, "any": True, "max_results": 100}
                for words in (["cache", "ledger", "path", "key", "rename"], ["Context"])]
    queries += [{"registry": "adr", "where": ["superseded-by"], "list": True},
                {"registry": "adr", "section": ["Context"], "list": True}]
    clone = served.door(None, [("find", {**query, "tree": served.commits["C"]}) for query in queries])
    imported = served.door("part", [("find", query) for query in queries])
    withheld = (f"{ADR}-2", WITHHELD_SECTION)
    for query, there, here in zip(queries, clone, imported):
        assert not here.refused, (query, here.value)
        assert here.value["knowledge_base"]["parts"][0]["withholds"] is True, here.value["knowledge_base"]
        leaked = [hit["address"] for hit in here.value["hits"]
                  if any(name == held or name.startswith(held + ".") for name in named(hit) for held in withheld)]
        assert not leaked, f"find {canonical(query)} over the view names what it withholds: {leaked}"
    reached = {hit["address"] for there in clone for hit in there.value["hits"]}
    assert {f"{ADR}-2", f"{ADR}-2.1", WITHHELD_SECTION} <= reached, \
        f"the same queries in the clone reach what the view withholds, so the import's answers prove something: {reached}"


def test_ac506_every_row_of_stages_counts_what_the_file_shows_as_counted_from_its_own_text(served):
    nodes, _ = members(served.files["part"])
    roots = [node for node in nodes if node["parent"] is None and node["registry"] == "adr"]
    texts = served_texts(served.files["part"])
    assert f"{ADR}-2" not in {node["address"] for node in roots} and "[withheld]" in texts[ADR_PATHS[3]], texts
    parts = fixture_parts({**{path: text for path, text in documents().items() if not path.startswith("docs/adr/")},
                           **texts})["adr"]
    in_range = [part for part in parts if 2 <= part["entry"] <= 9]
    decided = [part for part in in_range if part["address"].split(".")[1:2] == ["2"]]
    holding = [(part, passage) for part in decided for passage in part["passages"] if "cache" in passage[2].lower()]
    by_state: dict[str, int] = {}
    for node in roots:
        by_state[node["state"]] = by_state.get(node["state"], 0) + 1
    staged = {"registry": "adr", "n": "2..9", "section": ["Decision"], "where": ["Status != superseded"],
              "words": ["cache"]}
    every, = served.door("part", [("find", {"registry": "adr", "regex": ".", "list": True, "max_results": 100})])
    found, = served.door("part", [("find", staged)])
    by_hand = [{**counts_of(parts), "entries": len(roots)}, counts_of(in_range), counts_of(decided),
               counts_of(decided),
               {"entries": len({part["entry"] for part, _ in holding}),
                "parts": len({part["address"] for part, _ in holding}), "passages": len(holding)}]
    assert [row_counts(row) for row in found.value["stages"]] == by_hand, \
        f"each row counts what the file shows, counted here from its text.md: {found.value['stages']}"
    assert found.value["stages"][0]["by_state"] == by_state and len(roots) == COUNTER - 1, found.value["stages"][0]
    assert row_counts(every.value["stages"][0]) == {**counts_of(parts), "entries": len(roots)}
    assert [(hit["address"], hit["text"]) for hit in every.value["hits"]] == \
        [(part["address"], None) for part in parts for _ in part["passages"]], "every passage the file serves, once"


def counts_of(parts: list[dict[str, Any]]) -> dict[str, int]:
    return {"entries": len({part["entry"] for part in parts}), "parts": len(parts),
            "passages": sum(len(part["passages"]) for part in parts)}


def test_ac506_a_withheld_number_counts_as_a_number_never_allocated(served):
    never = str(COUNTER + 1)
    asked = [{"registry": "adr", "n": number, "words": ["cache"]} for number in ("2", never)]
    withheld, unallocated = served.door("part", [("find", query) for query in asked])
    in_clone, = served.door(None, [("find", {**asked[0], "tree": served.commits["C"]})])
    assert row_counts(withheld.value["stages"][1]) == {"entries": 0, "parts": 0, "passages": 0}, withheld.value
    assert row_counts(in_clone.value["stages"][1])["entries"] == 1, "the clone holds the retired Entry 2"
    assert canonical(withheld.value).replace('"--n 2"', f'"--n {never}"') == canonical(unallocated.value), \
        "the two answers differ by the argument alone"


def test_ac506_the_order_is_taken_over_the_passages_the_file_serves(served):
    """The view exported again from `D`, where the withheld Entry and the withheld section hold twice the text: the
    file serves the same text, so every answer ranks its hits in the same order."""
    assert members(served.files["part"])[1] == members(served.files["part-doubled"])[1], \
        "the two files serve the same text"
    queries = [{"registry": "adr", "words": words, "any": True, "max_results": 100, "list": True}
               for words in (["cache", "ledger"], ["key", "digest", "path"], ["rename", "entry"])]
    queries.append({"registry": "rulings", "words": ["cache"], "list": True})
    one = served.door("part", [("find", query) for query in queries])
    two = served.door("part-doubled", [("find", query) for query in queries])
    for query, first, second in zip(queries, one, two):
        assert first.value["hits"], query
        assert [(hit["address"], hit["lines"]) for hit in first.value["hits"]] == \
            [(hit["address"], hit["lines"]) for hit in second.value["hits"]], query
    doubled = served.door(None, [("find", {**query, "tree": served.commits["D"]}) for query in queries])
    assert any(len(there.value["hits"]) != len(first.value["hits"]) for there, first in zip(doubled, one)), \
        "in the clone at D the withheld text is read"


def test_ac506_a_field_whose_line_the_view_rewrites_is_not_written(served):
    asked = [{"registry": "rulings", "where": [predicate], "depth": "0", "list": True}
             for predicate in ("!Informs", "Informs")]
    over_view = served.door("part-linked", [("find", query) for query in asked])
    in_clone = served.door(None, [("find", {**query, "tree": served.commits["F"]}) for query in asked])
    first = f"{RULE}-1"
    assert first in [hit["address"] for hit in over_view[0].value["hits"]], over_view[0].value["hits"]
    assert first not in [hit["address"] for hit in over_view[1].value["hits"]], over_view[1].value["hits"]
    assert first in [hit["address"] for hit in in_clone[1].value["hits"]], "in the clone, RULE-1 writes Informs"
    assert over_view[0].value["stages"][-1]["not_written"] == in_clone[0].value["stages"][-1]["not_written"] + 1


def test_ac506_a_hit_in_a_root_the_view_cut_names_no_lines(served):
    """ADR-30.2.5: a root that holds a cut has no source coordinates in the file, so its hits name their file and no
    line; a root the view left whole names its lines as the clone does."""
    query = {"registry": "adr", "n": "1,3", "regex": ".", "list": True}
    over_view, = served.door("part", [("find", query)])
    in_clone, = served.door(None, [("find", {**query, "tree": served.commits["C"]})])
    lines = [(hit["address"], hit["lines"]) for hit in over_view.value["hits"]]
    assert {address for address, held in lines if held is None} == {f"{ADR}-3", f"{ADR}-3.2"}, lines
    assert all(held is not None for address, held in lines if not address.startswith(f"{ADR}-3")), lines
    whole = [(hit["address"], hit["lines"]) for hit in in_clone.value["hits"] if hit["entry"] == f"{ADR}-1"]
    assert whole == [(address, held) for address, held in lines if address.startswith(f"{ADR}-1")], lines
    printed = kbimport.cli(served.world, served.folders["part"].parent, "find", "adr", "--n", "3", "--depth", "0",
                           env={"TESSR_KB_DIR": str(served.folders["part"])})
    assert printed.returncode == 0 and f"· {ADR_PATHS[3]}\n" in printed.stdout, printed.stdout + printed.stderr


# -- AC-580: the work budget ---------------------------------------------------------------------------------------

def test_ac580_a_query_over_its_budget_is_refused_with_the_same_bytes_in_the_clone_and_over_the_import(
        served, tmp_path, monkeypatch):
    query = {"registry": "notes", "regex": HEAVY}
    in_clone, = served.door(None, [("find", {**query, "tree": served.commits["G"]})])
    imported, = served.door("G", [("find", query)])
    assert in_clone.refused and "error[E-FIND-BUDGET]" in in_clone.value, in_clone.value
    assert imported.value == in_clone.value, (imported.value, in_clone.value)
    assert "--n <ranges>" in imported.value
    over = KnowledgeService(served.folders["G"], {"XDG_CACHE_HOME": str(tmp_path), "HOME": str(tmp_path)})
    over.load()
    assert over.find({"registry": "notes", "regex": "filler"})["total"]["passages"] > 0
    matched: list[str] = []
    monkeypatch.setattr(Pattern, "matches_a_line", lambda self, text: matched.append(self.source) or False)
    started = time.perf_counter()
    with pytest.raises(TesseraError) as refused:
        over.find(query)
    elapsed = time.perf_counter() - started
    assert refused.value.diagnostics[0].code == "E-FIND-BUDGET" and matched == [], matched
    assert elapsed < 0.05, f"the refusal over the import took {elapsed * 1000:.1f} ms, over 50 ms"


# -- AC-507, AC-337: the door's tools ----------------------------------------------------------------------------

def test_ac507_ac337_each_tool_both_lists_hold_is_the_same_bytes_in_the_clone_and_over_a_knowledge_folder(served):
    """AC-337, amended on 2026-12-19: the clone leaves out `import` and the folder `check`; `find` and every other tool
    both list are the same bytes in both."""
    in_clone = kbimport.tools(served.world, served.repo)
    folder = served.folders["C"]
    over_import = kbimport.tools(served.world, folder.parent, "--kb", str(folder))
    shared = [tool for tool in in_clone if tool["name"] != "check"]
    assert canonical(shared) == canonical([tool for tool in over_import if tool["name"] != "import"]), \
        "a tool both lists hold differs between the clone and the folder"
    names = [tool["name"] for tool in over_import]
    assert names[names.index("kinds") + 1] == "find", names


def test_a_folder_that_serves_no_part_refuses_find_as_every_read(tmp_path):
    folder = kbimport.folder(tmp_path / "kb", [], kbimport.trust())
    over = KnowledgeService(folder, {"XDG_CACHE_HOME": str(tmp_path), "HOME": str(tmp_path)})
    over.load()
    with pytest.raises(TesseraError) as refused:
        over.find({"registry": "adr", "words": ["cache"]})
    assert refused.value.diagnostics[0].code == "E-KB-EMPTY", refused.value.diagnostics[0]



def test_a_roots_lines_are_read_by_the_number_their_file_gives_them_and_no_line_before_its_first():
    lines = Numbered([replace(line, number=line.number + 2) for line in split_lines(b"one\ntwo\nthree\n")], 3)
    assert len(lines) == 5 and lines[2].text == "one" and lines[-1].text == "three", lines.lines
    assert [line.number for line in lines[3:5]] == [4, 5] and list(lines[5:9]) == [], lines.lines
    for reached in (lambda: lines[1], lambda: lines[1:3], lambda: lines[-4], lambda: lines[0:3:2]):
        with pytest.raises(IndexError):
            reached()
    with pytest.raises(TypeError):
        iter(lines)


def test_ac506_find_over_the_import_reads_the_part_s_commit_alone(served):
    commit = served.commits["C"]
    named, other = served.door("C", [("find", {"registry": "adr", "words": ["cache"], "tree": tree})
                                     for tree in (commit, "HEAD")])
    assert not named.refused and named.value["coordinate"] == {"tree": "commit", "commit": commit}, named.value
    assert other.refused and "error[E-KB-TREE]" in other.value and commit in other.value, other.value





# -- AC-506: a Registry the file shows nothing of ----------------------------------------------------------------

SHOWN = "adr (ADR), glossary (GLO), notes (NOTE), rulings (RULE)"


def over(served: Served, folder: str, *argv: str) -> subprocess.CompletedProcess:
    """`tessr <argv>`, its text printed, outside a clone with `TESSR_KB_DIR` naming the folder `folder`."""
    kb = served.folders[folder]
    return kbimport.cli(served.world, kb.parent, *argv, env={"TESSR_KB_DIR": str(kb)})


def test_ac506_a_word_that_is_no_registry_and_no_path_the_file_shows_is_refused_e_kb_absent(served):
    """`tessr status <key>` is the command that lists one Registry's entries, the MCP door's `list`."""
    for argv in (("find", "src", "cache"), ("find", "decisions"), ("find", "docs/nothing"), ("find", ".hidden"),
                 ("status", "decisions")):
        imported = over(served, "C", *argv)
        word = argv[1]
        said = (f"error[E-KB-ABSENT]: {word}: {word} is no registry of this knowledge base: its repository never "
                "declared it, or this file's view shows nothing of it;")
        assert imported.returncode == 1 and said in imported.stderr, f"tessr {' '.join(argv)}: {imported.stderr}"
        assert f'expected a registry this knowledge base shows, found "{word}".\n' in imported.stderr, \
            f"tessr {' '.join(argv)}: found is the argument between double quotes: {imported.stderr}"
        assert f"next: name one registry this knowledge base shows: {SHOWN}\n" in imported.stderr, imported.stderr
        assert "grep" not in imported.stderr and "E-FIND-REGISTRY" not in imported.stderr, imported.stderr
    listed, = served.door("C", [("list", {"registry": "decisions"})])
    assert listed.refused and "error[E-KB-ABSENT]: decisions: decisions is no registry of this knowledge base" in \
        listed.value and SHOWN in listed.value and 'found "decisions".' in listed.value, listed.value
    in_clone = kbimport.cli(served.world, served.repo, "find", "src", "cache")
    assert in_clone.returncode == 1 and "error[E-FIND-REGISTRY]" in in_clone.stderr and "grep" in in_clone.stderr, \
        f"in the clone, src is a path of the tree: {in_clone.stderr}"


def test_ac506_a_path_the_file_shows_is_refused_as_in_the_clone(served):
    in_clone = served.cli(None, "docs/adr", tree=served.commits["C"])
    imported = served.cli("C", "docs/adr")
    assert in_clone.returncode == imported.returncode == 1, (imported.stdout, in_clone.stdout)
    assert json.loads(imported.stdout)["error"]["code"] == "E-FIND-REGISTRY", imported.stdout
    assert canonical(compared(json.loads(imported.stdout))) == canonical(compared(json.loads(in_clone.stdout))), \
        f"outside {', '.join(kbimport.OUTSIDE)}: {imported.stdout} != {in_clone.stdout}"


def test_ac506_a_registry_the_view_withholds_whole_is_refused_as_a_key_never_declared(served):
    withheld, never = (over(served, "no-glossary", "find", key, "cache") for key in ("glossary", "nothing"))
    assert withheld.returncode == never.returncode == 1, (withheld.stderr, never.stderr)
    assert "error[E-KB-ABSENT]: glossary:" in withheld.stderr, withheld.stderr
    assert withheld.stderr.replace("glossary", "nothing") == never.stderr, (withheld.stderr, never.stderr)
    assert "next: name one registry this knowledge base shows: adr (ADR), notes (NOTE), rulings (RULE)\n" in \
        never.stderr, never.stderr
    in_full = over(served, "C", "find", "glossary", "cache")
    assert in_full.returncode == 0, "the full view shows glossary"


def test_ac506_a_registry_argument_that_is_no_one_word_keeps_the_clone_s_refusal(served, tmp_path):
    """Several Registries, or one that is no string, and no Registry with a filter of stages 1 to 3: the clone's
    `E-FIND-REGISTRY`, read in this process as the endpoint reads a body no door shaped. No Registry with words alone
    searches every one (AC-496, amended on 2026-12-19)."""
    over_import = KnowledgeService(served.folders["C"], {"XDG_CACHE_HOME": str(tmp_path), "HOME": str(tmp_path)})
    over_import.load()
    for registry in ("", None):
        assert over_import.find({"registry": registry, "words": ["cache"]})["registry"] is None, registry
    for body in ({"registry": ["adr"]}, {"registry": "adr,rulings"}, {"registry": None, "where": ["state = active"]}):
        with pytest.raises(TesseraError) as refused:
            over_import.find({**body, "words": ["cache"]})
        assert refused.value.diagnostics[0].code == "E-FIND-REGISTRY", (body, refused.value.diagnostics[0])
