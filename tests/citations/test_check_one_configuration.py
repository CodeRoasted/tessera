"""A tree is judged by the configuration that it holds, and what a change stops judging is told (ADR-8.2, ADR-11.2): what git,
the hook and the engine do around the pure rule, which `tests/config/test_config_judging.py` proves on every small case."""

from __future__ import annotations

from itertools import product

import pytest

from support.pull_request import CONFIG, Branch
from tessr.citations.directives import IGNORE as WORD
from tessr.config.config import SCHEMA_VERSION

IGNORE = ".tessera/ignore.toml"
REGISTRIES = f"""schema = {SCHEMA_VERSION}

[project]
name = "judged"

[citations]
exclude = ["old/**"]

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""
ADR = "docs/adr/DEC-1.md"
FILES = {ADR: "# DEC-1 — One\n\nText.\n", "drafts/a.md": "# A\n", "drafts/b.md": "# B\n", "drafts/c.md": "# C\n",
         "old/x.md": "DEC-99 was dropped.\n", "guide.md": "# Guide\n\nDEC-1 holds.\n"}
EXCLUDED = REGISTRIES.replace('"old/**"', '"old/**", "drafts/**"')


def parts(verdict) -> list[tuple[str, str, bool]]:
    """Each part of the notice: its key, its files and whether the branch left judged it."""
    return [(part["key"], tuple(part["files"] or ()), part["judged_before"])
            for part in verdict.answer["configuration"].get("loosens", ())]


def item(path: str, address: str, count: int = 1, reason: str = "A quotation.") -> str:
    return f'\n[[ignore]]\ncode = "E-CITE-UNKNOWN"\npath = "{path}"\naddress = "{address}"\ncount = {count}\n' \
           f'reason = "{reason}"\n'


def test_one_commit_excludes_files_and_breaks_one_and_the_notice_says_it(world):
    # refs: AC-draft-2b4b1f-1, AC-393, ADR-8.2
    work = Branch(world, REGISTRIES, FILES)
    loose = EXCLUDED.replace("counter_start = 1\n", "counter_start = 1\ncheck_links = false\n")
    work.configure(loose).put({"drafts/b.md": "# B\n\nDEC-98 is meant.\n"})
    notice = ["tessr: notice[config]: this change stops judging: citations.exclude += drafts/** (3 files); "
              "registries.adr.check_links = false (1 file)"]
    for tree in ("staged", "worktree"):
        found = work.check(tree)
        assert (found.code, found.errors, found.notice("config")) == (0, [], notice), found.said
        printed = found.said.splitlines()
        assert "0 findings" in printed[0] and notice[0] in printed[1:-1], "the verdict, then the notice, then the stamp"
    line = work.config().split("\n").index('exclude = ["old/**", "drafts/**"]') + 1
    first = found.answer["configuration"]["loosens"][0]
    assert {"key": "citations.exclude", "change": "+= drafts/**", "files": ["drafts/a.md", "drafts/b.md", "drafts/c.md"],
            "at": f"{CONFIG}:{line}", "judged_before": True} == first
    code, said = work.commit()
    assert (code, [each for each in said.splitlines() if "notice[config]" in each]) == (0, notice), said
    assert work.check("HEAD").notice("config") == notice
    assert work.check("default").notice("config") == []
    work.land()
    assert (work.check("default").code, work.check("default").notice("config")) == (0, [])


LENIENT = REGISTRIES.replace('exclude = ["old/**"]\n', 'exclude = ["old/**", "quoted/out.md"]\nhistory = ["quoted/then.md"]\n'
                             'debt = ["quoted/owed.md"]\n\n[links]\nuntracked = ["built/**"]\n')
SHORT = '\n[registries.adr.shape]\nheadings = "open"\nmax_lines = 2\n'
"""A limit that the Entry breaks."""


@pytest.mark.parametrize("judges", ("less", "more"))
def test_each_list_and_shape_that_the_tree_holds_judges_it_beside_another_file(world, judges):
    # refs: AC-draft-2b4b1f-1, AC-393, AC-160, ADR-8.2
    """Every list of the configuration, the shape of an Entry and the ignore list, all changed at once and beside another
    file: what the tree holds judges it at once, whether the change judges less or more."""
    quoted = {f"quoted/{name}.md": "# Quoted\n\nDEC-98 is meant.\n" for name in ("out", "then", "owed", "item")}
    quoted["link.md"] = "# Link\n\nSee [the output](built/out.md).\n"
    lenient, strict = (LENIENT, "schema = 1\n" + item("quoted/item.md", "DEC-98")), (REGISTRIES + SHORT, "schema = 1\n")
    before, after = (strict, lenient) if judges == "less" else (lenient, strict)
    work = Branch(world, before[0], {**FILES, **quoted, IGNORE: before[1]})
    found = work.configure(after[0]).put({IGNORE: after[1], "other.md": "# Another file\n"}).check()
    refused = [] if judges == "less" else sorted(
        [("E-SHAPE-LINES", ADR), ("E-LINK-TARGET", "link.md"), *(("E-CITE-UNKNOWN", path) for path in quoted if path != "link.md")])
    assert sorted((code, at.partition(":")[0]) for code, at in found.errors) == refused, found.said
    assert found.code == bool(refused)
    work.past_the_hook() if refused else work.commit()
    for tree in ("HEAD", "default"):
        if tree == "default":
            work.land()
        assert work.check(tree).errors == found.errors, work.check(tree).said


def test_a_branch_that_is_behind_changes_nothing_that_landed_since(world):
    # refs: AC-draft-2b4b1f-1, ADR-8.2
    """`main` judges more since the branch left it: read against its tip, the branch would stop judging three files."""
    work = Branch(world, EXCLUDED, FILES)
    work.git("branch", "behind")
    assert work.configure(REGISTRIES).commit()[0] == 0
    work.land()
    work.git("checkout", "-q", "behind")
    work.put({"guide.md": "# Guide\n\nDEC-1 holds, still.\n"})
    assert (work.check().code, work.check().notice("config")) == (0, [])


def test_a_part_says_whether_the_branch_left_judged_its_files(world):
    # refs: AC-draft-2b4b1f-1
    """`old.md` stood, `kept.md` is `gone.md` moved byte for byte, and the change adds `note.md`."""
    old = {"docs/adr/old.md": "# Old\n", "docs/adr/gone.md": "# Gone, and kept\n\nA text that moves.\n"}
    registries = REGISTRIES.replace('path = "docs/adr"\n', 'path = "docs/adr"\nexclude = ["raw/**"]\n')
    work = Branch(world, registries, {**FILES, **old})
    work.put({"docs/adr/note.md": "# Note\n", "docs/adr/gone.md": None, "docs/adr/kept.md": old["docs/adr/gone.md"],
              "docs/adr/late.md": "# Late\n"})
    items = {"storage": ("note.md", "old.md", "kept.md", "[ln]ate.md", "none.md"),
             "citations": ("docs/adr/note.md", "docs/adr/old.md", "docs/adr/kept.md", "docs/adr/no[tn]e.md", "none/**")}
    text = registries.replace('"raw/**"', ", ".join(f'"{each}"' for each in ("raw/**", *items["storage"]))) \
        .replace('"old/**"', ", ".join(f'"{each}"' for each in ("old/**", *items["citations"])))
    found = work.configure(text).check()
    said = {(part["key"].removeprefix("registries.adr."), part["change"].removeprefix("+= ")): part["judged_before"]
            for part in found.answer["configuration"]["loosens"]}
    before = {"note.md": False, "old.md": True, "kept.md": True, "[ln]ate.md": False, "none.md": False,
              "docs/adr/note.md": False, "docs/adr/old.md": True, "docs/adr/kept.md": True, "docs/adr/no[tn]e.md": False,
              "none/**": False}
    assert said == {(key, each): before[each] for key, some in (("storage.exclude", items["storage"]),
                                                               ("citations.exclude", items["citations"])) for each in some}


def test_an_item_of_the_ignore_list_and_a_directive_are_told_where_their_count_rises(world):
    # refs: AC-draft-2b4b1f-1, AC-122, ADR-11.2
    """Every count of an item from 0 to 2, before and after, and every count of a line taken out, in one commit."""
    counts = list(product(range(3), repeat=2))
    quoted = "Once DEC-{n} was meant.\n"
    taken = f"Never DEC-{{n}}. <!-- {WORD} a fixture -->\n"

    def files(side: int) -> dict[str, str]:
        out = {IGNORE: "schema = 1\n"}
        for at, both in enumerate(counts):
            many = both[side]
            out[f"notes/i{at}.md"] = f"# Items {at}\n\n" + quoted.format(n=50 + at) * many
            out[f"notes/d{at}.md"] = f"# Directives {at}\n\n" + taken.format(n=70 + at) * many
            if many:
                out[IGNORE] += item(f"notes/i{at}.md", f"DEC-{50 + at}", many, f"Reason {side} of {at}.")
        return out

    work = Branch(world, REGISTRIES, {**FILES, **files(0)})
    found = work.put(files(1)).check()
    assert (found.code, found.errors) == (0, []), found.said
    told = [f"{part['key']} {part['change']}" for part in found.answer["configuration"]["loosens"]]
    raised = [(at, was, now) for at, (was, now) in enumerate(counts) if now > was]
    assert sorted(told) == sorted(
        [f"ignore += E-CITE-UNKNOWN of DEC-{50 + at} in notes/i{at}.md, reason: Reason 1 of {at}."
         + (f" (count {was} to {now})" if was else "") for at, was, now in raised]
        + [f"tessr:ignore += notes/d{at}.md:{line}, reason: a fixture" for at, was, now in raised
           for line in range(3 + was, 3 + now)])
    assert {part["judged_before"] for part in found.answer["configuration"]["loosens"]} == {True}
    assert work.commit()[0] == 0
    # A file that moves with its own directives or its item, a line that moves in its file or to another, and a directive
    # taken out tell nothing.
    work.land()
    work.branch()
    work.git("mv", "notes/d8.md", "notes/moved8.md")
    work.git("mv", "notes/i8.md", "notes/also8.md")
    listed = (work.repo / IGNORE).read_text("utf-8").replace("notes/i8.md", "notes/also8.md")
    found = work.put({IGNORE: listed, "guide.md": FILES["guide.md"] + taken.format(n=72), "notes/d2.md": "# Directives 2\n\n", "notes/d5.md": "# Directives 5\n\nA line more.\n\n" + taken.format(n=75) * 2}).check()
    assert (found.code, parts(found)) == (0, []), found.said


def test_an_accepted_finding_lands_with_the_commit_that_brings_it(world):
    # refs: AC-draft-2b4b1f-1, AC-122, ADR-11.2
    work = Branch(world, REGISTRIES, FILES)
    work.put({"docs/old.md": "# Old\n\nIt was DEC-41.\n", IGNORE: "schema = 1\n" + item("docs/old.md", "DEC-41")})
    code, said = work.commit()
    assert code == 0 and ("tessr: notice[config]: this change stops judging: ignore += E-CITE-UNKNOWN of DEC-41 in "
                          "docs/old.md, reason: A quotation.") in said, said
    found = work.check("HEAD")
    assert (found.code, parts(found)) == (0, [("ignore", ("docs/old.md",), False)])
    assert found.answer["configuration"]["loosens"][0]["at"] == f"{IGNORE}:3"


def test_a_pattern_that_a_move_only_rewrote_is_silent(world):
    # refs: AC-draft-2b4b1f-1
    kept = REGISTRIES.replace('exclude = ["old/**"]', 'history = ["docs/adr/old/**"]')
    work = Branch(world, kept, {ADR: FILES[ADR], "docs/adr/old/two.md": "# Two\n\nDEC-90.\n"},
                  ("docs/adr/old/two.md",))
    work.run("registry", "move", "adr", "--path", "docs/decisions")
    found = work.put({}).check()
    assert '"docs/decisions/old/**"' in work.config()
    assert (found.code, parts(found)) == (0, []), found.said


@pytest.mark.parametrize("beside", (False, True), ids=("alone", "beside a pattern"))
def test_a_repair_is_read_against_the_last_configuration_that_validated(world, beside):
    # refs: AC-draft-2b4b1f-1, AC-381
    work = Branch(world, REGISTRIES, FILES)
    work.configure(REGISTRIES.replace('title = "Decisions"', "title = 7")).past_the_hook()
    work.land()
    work.branch()
    found = work.configure(EXCLUDED if beside else REGISTRIES).check()
    assert found.code == 0, found.said
    assert parts(found) == ([("citations.exclude", ("drafts/a.md", "drafts/b.md", "drafts/c.md"), True)] if beside else [])
    notices = found.notice("config")
    assert len(notices) == 1 + beside and "configuration is refused (E-CONFIG-SCHEMA at registries.adr.title), and this " \
        "tree repairs it: land it\n  next: " in found.said, found.said
    assert work.commit()[0] == 0
    work.land()
    assert work.check("default").code == 0


@pytest.mark.parametrize("earlier", (SCHEMA_VERSION - 1, SCHEMA_VERSION - 2), ids=("released", "never released"))
def test_a_repair_of_a_bump_is_read_against_the_configuration_of_the_earlier_schema(world, earlier):
    # refs: AC-draft-2b4b1f-1, AC-381, AC-614
    """The commit that lands the bump brings a defect: the last configuration that validated, which
    excludes the drafts, is of the schema before it."""
    older = EXCLUDED.replace(f"schema = {SCHEMA_VERSION}", f"schema = {earlier}")
    work = Branch(world, REGISTRIES, FILES)
    for text in (older, EXCLUDED.replace('title = "Decisions"', "title = 7")):
        work.configure(text).past_the_hook()
        work.land()
        work.branch()
    found = work.configure(EXCLUDED.replace('"drafts/**"', '"drafts/**", "guide.md"')).check()
    assert parts(found) == [("citations.exclude", ("guide.md",), True)], found.said
    found = work.configure(EXCLUDED).check()
    assert (found.code, found.errors, parts(found)) == (0, [], []), found.said
    assert work.commit()[0] == 0
    work.land()
    assert work.check("default").code == 0


def test_where_no_earlier_configuration_validated_each_loose_key_is_told(world):
    # refs: AC-draft-2b4b1f-1, AC-381
    work = Branch(world, REGISTRIES, FILES)
    work.git("checkout", "-q", "--orphan", "start")
    work.configure("[registries\n").past_the_hook()
    work.git("push", "-q", "--force", "origin", "start:main")
    work.git("fetch", "-q", "origin")
    work.git("checkout", "-q", "-B", "work", "origin/main")
    loose = EXCLUDED.replace("counter_start = 1\n", "counter_start = 1\ncheck_links = false\n") \
        + '\n[registries.adr.shape]\nenforce = "new"\nmax_lines = 90\n'
    found = work.configure(loose).check()
    assert {key for key, _, _ in parts(found)} == {"citations.exclude", "registries.adr.check_links", "registries.adr.shape"}


def test_a_bump_tells_the_pattern_beside_it(world):
    # refs: AC-draft-2b4b1f-1, ADR-8.2
    work = Branch(world, REGISTRIES, FILES)
    work.configure(REGISTRIES.replace(f"schema = {SCHEMA_VERSION}", f"schema = {SCHEMA_VERSION - 1}"))
    work.past_the_hook()
    work.land()
    work.branch()
    found = work.configure(EXCLUDED).check()
    assert found.code == 0, found.said
    assert parts(found) == [("citations.exclude", ("drafts/a.md", "drafts/b.md", "drafts/c.md"), True)]
    assert work.commit()[0] == 0


def test_a_prefix_changes_in_the_commit_that_moves_the_storage(world):
    # refs: AC-343, ADR-8.2
    work = Branch(world, REGISTRIES, {"docs/adr/one.md": "# One\n\nText.\n", "guide.md": "# Guide\n"}, ("docs/adr/one.md",))
    assert work.put({"guide.md": "# Guide\n\nDEC-1 holds.\n"}).commit()[0] == 0
    work.land()
    work.branch()
    work.git("mv", "docs/adr", "docs/dec")
    work.put({"guide.md": "# Guide\n\nREC-1 holds.\n"})
    found = work.configure(REGISTRIES.replace('"DEC"', '"REC"').replace("docs/adr", "docs/dec")).check()
    assert (found.code, found.errors) == (0, []), found.said
    assert [key for key, _, _ in parts(found)] == ["registries.adr.prefix"]
    assert work.commit()[0] == 0
    work.land()
    work.run("setup", "converge")
    assert (work.check("default").code, "docs/dec/one.md" in work.run("resolve", "REC-1", "--tree", "default")) == (0, True)


def test_one_commit_declares_moves_renames_labels_and_excludes_at_once(world):
    # refs: AC-343, ADR-8.2
    work = Branch(world, REGISTRIES, {**FILES, "scripts/fixture.py": "CITED = 'MEMO-9999'\n"})
    work.git("checkout", "-q", "main")
    work.git("mv", "docs/adr", "docs/decisions")
    work.git("mv", "docs/decisions/DEC-1.md", "docs/decisions/001-one.md")
    text = REGISTRIES.replace('"old/**"', '"old/**", "scripts/**"') \
        .replace("[registries.adr]", '[links]\nuntracked = ["https://example.org/**"]\n\n[registries.adr]') \
        .replace('path = "docs/adr"\n', 'path = "docs/decisions"\nfile_name = "{n:03}-{title}.md"\nexclude = ["raw/**"]\n') + """
[registries.adr.document]
kind = "markdown"

[[registries.adr.document.labels]]
on = "heading"
shape = "token"
syntax = "{label}. "

[registries.notes]
prefix = "MEMO"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
"""
    found = work.configure(text).put({"docs/notes/MEMO-1.md": "# MEMO-1 — Note\n"}).check()
    assert (found.code, found.errors) == (0, []), found.said
    assert work.commit()[0] == 0
    work.git("push", "-q", "origin", "main")
    work.run("setup", "converge")
    assert work.check("default").code == 0
    assert "docs/decisions/001-one.md" in work.run("resolve", "DEC-1") and "docs/notes/MEMO-1.md" in work.run("resolve", "MEMO-1")
