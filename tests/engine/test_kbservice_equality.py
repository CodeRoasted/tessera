"""AC-333: over an imported Knowledge base the engine answers what the exporting repository's engine answers at that
commit (ADR-30.2.6). The view fixture is exported with `tessr kb export`, its file is signed with a key generated
here, and the file is imported into a folder that holds no git and no clone; each tool of the MCP door is then called
once over the clone, with `tree` the commit, and once over the folder, and the two answers are compared byte for byte
outside the fields the contract states differ: `coordinate`, `fetched`, `knowledge_base`, and the two values the file
does not carry, `coverage.case_variants` and `coverage.excluded.mentioning`, which are `null` over the import."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from support import kbimport
from support.kbrepos import ADR_2, ADR_2_TEXT, Sandbox, view_fixture
from tessr.engine.imported import NOT_HERE
from tessr.engine.kbservice import KnowledgeService

ADDRESSES = ("ADR-1", "ADR-1.1", "ADR-1.2", "ADR-2", "ADR-2.1", "ADR-3", "ADR-4", "JOB-1", "JOB-2", "WORD-1", "WORD-2")
NAMES = ("Ledger", "Ledgers book", "Vault", "ledger", "ledgers  BOOK")
REGISTRIES = ("adr", "tasks", "lexicon", "design-notes")
NO_SECTION = "ADR-1" + ".9"
"""A section the fixture's `ADR-1` does not hold, written in two pieces: whole, it would cite this repository's own."""
TEXTS = (
    ("Is the Ledger in ADR-1.2 or in adr-1?", ()),
    ("the Ledgers book", ()),
    ("the ledgers we keep", ()),  # a name in its plural
    ("see /Ledger and Ledger.md", ()),
    ("What did the public decision say?", ()),
    ("Read ADR-1, ADR-2, ADR-3, ADR-4, JOB-1, JOB-2 and WORD-2", ()),
    ("Is ADR-9 decided?", ("ADR-9",)),  # an Address above a counter
    ("The `Ledgr` keeps it", ()),  # a misspelt name in backticks
    ("the view of the Ledger", ()),  # the project's own name
    ("Where is the secret plan?", ()),
    ("The first task, then the second task", ()),
    ("ADR-3 was retired", ()),
    ("JOB-01 and ADR-002", ()),
    ("the Vault and the Ledger", ()),
    ("XYZ-1 is no prefix", ()),
    ("job-2 and Adr-1.1", ()),
    (f"Is {NO_SECTION} a section?", (NO_SECTION,)),
    ("WORD-1 and WORD-7", ("WORD-7",)),
    ('the Ledger, in `Vault` and "Secret plan"', ()),
    ("the Ledgre keeps the Vault", ()),
)
"""The 20 texts the hint is asked over the clone and over the import (AC-333), each with the address-shaped spans it
writes whose Address the graph's nodes do not name: the one stated difference (ADR-30.2.6), answered over the import
as AC-332 answers it, where the clone names a counter or suggests."""
CLI_BRIEFS = ("ADR-1", "Ledger", "JOB-2")


FINDS = ({"regex": ".", "list": True}, {"words": ["ledger", "vault", "plan", "decision"], "any": True, "list": True},
         {"words": ["ledger"]})
"""The `find` queries asked of each Registry, the Global one included: the score of a word query counts the passages
of every Registry, the names among them."""


def calls(commit: str | None) -> list[tuple[str, dict[str, Any]]]:
    """Every call compared, `tree` the commit over the clone and left out over the import, which holds one tree."""
    tree = {} if commit is None else {"tree": commit}
    out: list[tuple[str, dict[str, Any]]] = [("kinds", {})]
    out += [("list", {"registry": key, **tree}) for key in REGISTRIES]
    for address in ADDRESSES:
        out += [("resolve", {"address": address, **tree}), ("cites", {"address": address}),
                ("citers", {"address": address}), ("brief", {"address": address, **tree}),
                ("brief", {"address": address, "short": True, **tree})]
    out += [("brief", {"address": name, **tree}) for name in NAMES]
    out += [("find", {"registry": key, **query, **tree}) for key in REGISTRIES for query in FINDS]
    return out


def canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def compared(answer: Any) -> Any:
    """An answer less the fields ADR-30.2.6 states differ."""
    if not isinstance(answer, dict):
        return answer
    kept = {key: value for key, value in answer.items() if key not in kbimport.OUTSIDE}
    if isinstance(kept.get("coverage"), dict):
        coverage = dict(kept["coverage"])
        coverage.pop("case_variants", None)
        if isinstance(coverage.get("excluded"), dict):
            coverage["excluded"] = {key: value for key, value in coverage["excluded"].items() if key != "mentioning"}
        kept["coverage"] = coverage
    return kept


NOTES = "# Notes\n\nSee ADR-1 first.\n\nThen ADR-1 again, the Ledger, and ADR-1.2 at last. ADR-1 once more.\n"
"""A file outside every Entry's document: its Citations are the file's `outside_citers`, two of them on one line."""
LINKS = ("\nRead [ADR-1 as decided](ADR-001-the-public-decision.md): a link that is no link edge, its text citing its "
         "target.\nThis [plan](ADR-002-secret-plan.md) links to itself; [the decision](ADR-001-the-public-decision.md) "
         "is an edge.\n\n## 1. Context\n\nADR-1, ADR-1 and ADR-1 again, then the Vault.\n"
         "\U0001F600 and ADR-1.1 after a character of two UTF-16 units, then the Ledger.\n")
"""Appended to the second decision: a link whose text cites its target, a link to its own document, a link edge, a
section, one Address cited three times on a line, and a line where a column differs by its unit."""


def widened(box: Sandbox, clone: Path) -> str:
    """The view fixture with what it lacks for this comparison, committed and pushed; the commit."""
    box.write(clone / "NOTES.md", NOTES)
    box.write(clone / ADR_2, ADR_2_TEXT + LINKS)
    box.tessr(clone, "retire", "--now", "--name", "Ledgers book")
    box.tessr(clone, "mint", "adr", "Secret plan")  # a fourth decision, its title another's
    box.tessr(clone, "mint", "lexicon", "View")  # the project's own Entry, named as the project
    commit = box.commit_all(clone, "citers outside, links and an equal title")
    box.push(clone)
    box.tessr(clone, "system", "fetch")
    return commit


@pytest.fixture(scope="module")
def both(tmp_path_factory: pytest.TempPathFactory):
    """The clone's answers and the import's, each call's pair, with the commit exported."""
    root = tmp_path_factory.mktemp("equality")
    box = Sandbox(root / "box")
    folder = None
    try:
        clone = view_fixture(box)
        commit = widened(box, clone)
        file = kbimport.exported(box, clone, root / "out")
        publisher = kbimport.key(root / "keys")
        publisher.sign(kbimport.manifest_of(file))
        folder = kbimport.folder(root / "elsewhere" / "kb", [file], kbimport.trust({"upstream": publisher.line}))
        assert not (folder.parent / ".git").exists() and not list(folder.parent.glob("**/.git"))
        _, over_clone = kbimport.session(box, clone, calls(commit))
        _, over_import = kbimport.session(box, folder.parent, calls(None), "--kb", str(folder))
        hinted = [("hint", {"text": text}) for text, _ in TEXTS]
        _, hint_clone = kbimport.session(box, clone, hinted)
        _, hint_import = kbimport.session(box, folder.parent, hinted, "--kb", str(folder))
        away = {"TESSR_KB_DIR": str(folder)}
        cli = [(argv, kbimport.cli(box, clone, *argv), kbimport.cli(box, folder.parent, *argv, env=away))
               for argv in [("system", "hint", "--json", text) for text, _ in TEXTS[:5]]
               + [("brief", "--json", term) for term in CLI_BRIEFS]]
        yield commit, calls(None), over_clone, over_import, folder, (hint_clone, hint_import), cli
    finally:
        if folder is not None:
            kbimport.stop(box, folder)
        box.stop()


def test_ac333_every_tool_answers_over_the_import_what_it_answers_over_the_clone_at_the_commit(both):
    commit, asked, over_clone, over_import = both[:4]
    different = []
    for (tool, arguments), clone, imported in zip(asked, over_clone, over_import):
        one, two = canonical(compared(clone.value)), canonical(compared(imported.value))
        if clone.refused != imported.refused or one != two:
            different.append(f"{tool} {canonical(arguments)}\n  clone  ({'refused' if clone.refused else 'answered'}): "
                             f"{one}\n  import ({'refused' if imported.refused else 'answered'}): {two}")
    assert not different, (f"{len(different)} of {len(asked)} calls answer differently over the import, outside the "
                           "stated fields:\n" + "\n".join(different))
    assert len(asked) == 1 + len(REGISTRIES) + 5 * len(ADDRESSES) + len(NAMES) + len(REGISTRIES) * len(FINDS)


def test_an_answer_over_the_import_is_stamped_with_its_part_and_the_parts_commit(both):
    commit, asked, _, over_import = both[:4]
    unstamped = []
    for (tool, arguments), imported in zip(asked, over_import):
        if imported.refused:
            continue
        base = imported.value.get("knowledge_base")
        parts = base["parts"] if isinstance(base, dict) else None
        coordinate = imported.value.get("coordinate")
        commit_read = coordinate.get("commit") if isinstance(coordinate, dict) else coordinate
        if not parts or len(parts) != 1 or parts[0]["commit"] != commit or parts[0]["publisher"] != "upstream" \
                or parts[0]["withholds"] is not False or base["refused"] != [] or commit_read != commit:
            unstamped.append(f"{tool} {canonical(arguments)}: knowledge_base {canonical(base)}, coordinate "
                             f"{canonical(coordinate)}")
    assert not unstamped, f"answers not stamped with the one part at {commit}:\n" + "\n".join(unstamped)


def test_the_values_the_file_does_not_carry_are_null_over_the_import(both):
    _, asked, over_clone, over_import = both[:4]
    seen = 0
    for (tool, arguments), clone, imported in zip(asked, over_clone, over_import):
        if tool != "brief" or arguments.get("short") or imported.refused:
            continue
        coverage = imported.value["coverage"]
        assert coverage["case_variants"] is None and coverage["excluded"]["mentioning"] is None, (
            f"brief {canonical(arguments)} over the import answers coverage {canonical(coverage)}; the file carries "
            "neither a Global entry's case variants nor the count read with them")
        assert coverage["excluded"]["files"] == clone.value["coverage"]["excluded"]["files"]
        assert imported.value["fetched"] is None
        seen += 1
    assert seen > 0, "no long brief was answered over the import, so nothing was compared"


def test_citers_in_another_unit_counts_a_shown_roots_columns_again_and_answers_none_outside(both, tmp_path):
    """ADR-30.2.6: a `citers` request in UTF-16 units is answered, never refused. Where no character before the token
    takes two units the range is the stored one, which proves the count made from the root's text; after one that
    does, each column is one more; a citer outside every Entry's document has no range."""
    over = KnowledgeService(both[4], {"XDG_CACHE_HOME": str(tmp_path), "HOME": str(tmp_path)})
    over.load()
    seen = {"same": 0, "shifted": 0, "outside": 0}
    for address in ADDRESSES + ("WORD-1",):
        points = over.citers({"address": address, "units": "utf-32"}, True)["citers"]
        units = over.citers({"address": address, "units": "utf-16"}, True)["citers"]
        assert len(points) == len(units), address
        for stored, counted in zip(points, units):
            where = f"{address} cited at {stored['path']} {stored['range']}"
            assert {**counted, "range": None} == {**stored, "range": None}, where
            if stored["path"] == "NOTES.md":
                assert stored["range"] is not None and counted["range"] is None, where
                seen["outside"] += 1
            elif stored["path"] == ADR_2 and "\U0001F600" in (ADR_2_TEXT + LINKS).splitlines()[stored["range"]["line"] - 1]:
                assert counted["range"] == {**stored["range"], "start": stored["range"]["start"] + 1,
                                            "end": stored["range"]["end"] + 1}, where
                seen["shifted"] += 1
            else:
                assert counted["range"] == stored["range"], where
                seen["same"] += 1
    assert seen["outside"] >= 4 and seen["shifted"] >= 2 and seen["same"] >= 10, seen


def hint_compared(answer: dict[str, Any], absent: tuple[str, ...], imported: bool) -> dict[str, Any]:
    """A hint's answer less the fields ADR-30.2.6 states differ, and less what each source answers for an address-shaped
    span of `absent`: over the import its one `unresolved` item, whose `why` must be the sentence of `E-KB-ABSENT`;
    over the clone the items it gives that span, near suggestions or the counter it names."""
    kept = compared(answer)
    items = []
    for item in kept["items"]:
        if item["span"] not in absent:
            items.append(item)
        elif imported:
            assert (item["class"], item["title"], item["why"], item["address"]) == (
                "unresolved", None, NOT_HERE, item["span"]), f"the import answers {item} for a span it holds no node for"
    return {**kept, "items": items}


def test_ac333_the_hint_answers_over_the_import_what_it_answers_over_the_clone_for_20_texts(both):
    hint_clone, hint_import = both[5]
    assert len(TEXTS) == 20 and len(hint_clone) == len(hint_import) == 20
    different, classes = [], set()
    for (text, absent), clone, imported in zip(TEXTS, hint_clone, hint_import):
        assert not clone.refused and not imported.refused, (text, clone.value, imported.value)
        assert imported.value["partial"] is False and imported.value["fetched"] is None, imported.value
        assert imported.value["coordinate"] == {"tree": "commit", "commit": both[0]}, imported.value["coordinate"]
        for span in absent:
            assert any(item["span"] == span for item in imported.value["items"]), (text, imported.value)
        classes |= {item["class"] for item in imported.value["items"]}
        one = canonical(hint_compared(clone.value, absent, False))
        two = canonical(hint_compared(imported.value, absent, True))
        if one != two:
            different.append(f"hint {json.dumps(text)}\n  clone : {one}\n  import: {two}")
    assert not different, f"{len(different)} of 20 texts answer differently over the import:\n" + "\n".join(different)
    assert classes == {"address", "name", "title", "near", "unresolved"}, f"classes answered over the import: {classes}"


def test_ac333_system_hint_and_brief_on_the_command_line_answer_with_tessr_kb_dir_as_in_the_clone(both):
    for argv, clone, imported in both[6]:
        assert clone.returncode == 0 and imported.returncode == 0, (
            f"tessr {' '.join(argv)}: clone exit {clone.returncode}, import exit {imported.returncode}\n"
            f"{clone.stdout}{clone.stderr}\n{imported.stdout}{imported.stderr}")
        one, two = json.loads(clone.stdout), json.loads(imported.stdout)
        assert two["knowledge_base"]["parts"][0]["commit"] == both[0], two["knowledge_base"]
        assert canonical(compared(one)) == canonical(compared(two)), (
            f"tessr {' '.join(argv)}\n  clone : {canonical(compared(one))}\n  import: {canonical(compared(two))}")
