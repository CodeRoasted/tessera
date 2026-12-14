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
from tessr.engine.kbservice import KnowledgeService

ADDRESSES = ("ADR-1", "ADR-1.1", "ADR-1.2", "ADR-2", "ADR-2.1", "ADR-3", "ADR-4", "JOB-1", "JOB-2", "WORD-1", "WORD-2")
NAMES = ("Ledger", "Ledgers book", "Vault", "ledger", "ledgers  BOOK")
REGISTRIES = ("adr", "tasks", "lexicon", "design-notes")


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
        yield commit, calls(None), over_clone, over_import, folder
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
    assert len(asked) == 1 + len(REGISTRIES) + 5 * len(ADDRESSES) + len(NAMES)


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
