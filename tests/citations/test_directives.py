"""AC-523 and AC-524 (ADR-7.2, ADR-8.2, ADR-11.2, RUL-202): an inline directive takes its own line, or the next one,
out of the Citation scope, and states its reason; one that takes nothing out is `E-IGNORE-UNUSED`, one with no reason
`E-IGNORE-REASON`, and `check` counts every directive.

This file is in this repository's Citation scope, which reads it whole: every directive it writes is built from the
words `IGNORE` and `NEXT_LINE`, never written bare, so no line of it is taken out of Tessera's own scope."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from support.hint import hook_printed
from support.lsp import Session, uri_path
from support.mcp import engine_post
from support.world import World, write_lf
from tessr.citations.directives import IGNORE, NEXT_LINE, NUMBERING_CLAUSE, REASON_NEXT, UNUSED_NEXT

REGISTRIES = """\
schema = 15

[project]
name = "directives"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
file_name = "{PREFIX}-{n}-{title}.md"

[global]
files = ["docs/names.md"]
prefix = "GLOBAL"
title = "Names"

[global.rows]
on = "table"
column = "Name"
"""
"""The fixture's Registry `notes` (prefix `NOTE`, cite policy `relaxed` by default) and its Lexicon, which declares
`Ledger`."""
NOTES = {"docs/notes/NOTE-3-a.md": "# NOTE-3 — A\n\nThe third note.\n",
         "docs/notes/NOTE-7-b.md": "# NOTE-7 — B\n\nThe seventh note.\n",
         "docs/names.md": "# Names\n\n| Name | Meaning |\n|---|---|\n"}

FOREIGN = "lib" + "::NOTE-5"
"""A foreign token of a scope the fixture does not declare, refused `E-CITE-SCOPE` where it is read; spelled in two
pieces, since this repository's own scope declares no scope `lib` either."""
GUIDE = (f"NOTE-3 here. <!-- {IGNORE} another tool's id -->\n"
         f"<!-- {NEXT_LINE} a quoted sentence -->\n"
         f"A Ledger, NOTE-7, [the note](docs/notes/NOTE-7-b.md), [gone](missing.md) and {FOREIGN}.\n"
         "NOTE-3 and NOTE-7 are cited.\n"
         f"`{IGNORE}` holds NOTE-7.\n")
"""AC-523's `guide.md`: its first line taken out by a directive in an inline HTML comment, its third by a directive in
an HTML comment alone on its line, its fifth holding the word in a code span alone."""
PROBE = (f'a = "NOTE-99"  # {IGNORE} a fixture\n'
         f"# {NEXT_LINE} NOTE-96 is a fixture too\n"
         'b = "NOTE-098"\n'
         'c = "NOTE-3"\n'
         f'd = "NOTE-98"  #{IGNORE} glued\n'
         f'e = "{IGNORE}", "NOTE-97"\n')
"""AC-523's `probe.py`: the lines `a` and `b` taken out; `d`'s word glued to its comment's mark and `e`'s in quotes,
neither a directive."""


def shown(result) -> str:
    return f"exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"


def fixture(world: World, files: dict[str, str], name: str = "repo") -> Path:
    """A local-mode repository of `REGISTRIES`, its notes 3 and 7 adopted and the name `Ledger` minted, then `files`
    committed on main."""
    repo = world.repo(name)
    world.write_config(repo, REGISTRIES, remote="")
    for rel, text in NOTES.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, text)
    world.commit_all(repo, "notes")
    for argv in (("setup", "converge"), ("adopt", "docs/notes"), ("mint", "global", "Ledger")):
        result = world.tessr(repo, *argv, "--json")
        assert result.code == 0, f"{argv}: {shown(result)}"
    world.commit_all(repo, "adopted, and the name Ledger")
    if files:
        written(repo, files)
        world.commit_all(repo, "the files of the test")
    return repo


def written(repo: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, text)


def checked(world: World, repo: Path, *argv: str) -> tuple[Any, dict[str, Any]]:
    return world.tessr(repo, "check", *argv), world.tessr(repo, "check", *argv, "--json").json()


def findings(payload: dict[str, Any]) -> list[tuple[str, str, str]]:
    return [(error["code"], error["location"], error["found"]) for error in payload["errors"]]


def citer_lines(world: World, repo: Path, address: str) -> list[tuple[str, int, str]]:
    answer = world.tessr(repo, "brief", address, "--json")
    assert answer.code == 0, shown(answer)
    return [(item["path"], item["line"], item["kind"]) for group in answer.json()["cited_by"]
            for item in group["citers"]]


TAKEN_OUT = {("guide.md", 1), ("guide.md", 3), ("probe.py", 1), ("probe.py", 3)}
"""The lines of AC-523's fixture a directive names, `(path, line)` each."""


def decoded(data: list[int]) -> list[tuple[int, int, int]]:
    """A semantic tokens answer's tokens, `(line, start, length)` each, 1-based lines."""
    out, line, start = [], 0, 0
    for index in range(0, len(data), 5):
        delta_line, delta_start, length = data[index:index + 3]
        line, start = line + delta_line, (start + delta_start if delta_line == 0 else delta_start)
        out.append((line + 1, start, length))
    return out


def unread(directive: dict[str, Any]) -> list[tuple[str, str]]:
    return [(item["kind"], item["written"]) for item in directive["unread"]]


def test_ac523_a_directive_takes_its_line_out_of_check(world):
    repo = fixture(world, {"guide.md": GUIDE, "probe.py": PROBE})
    text, payload = checked(world, repo)
    assert text.code == 1, shown(text)
    assert findings(payload) == [("E-CITE-UNKNOWN", "probe.py:5:6", "NOTE-98"),
                                 ("E-CITE-UNKNOWN", "probe.py:6:22", "NOTE-97")], json.dumps(payload["errors"], indent=1)
    for token in ("NOTE-99", "NOTE-96", "NOTE-098", FOREIGN, "missing.md"):
        assert token not in text.err, f"a finding names {token}, which a directive takes out:\n{shown(text)}"


def test_ac523_brief_lists_no_citer_on_a_line_a_directive_names(world):
    repo = fixture(world, {"guide.md": GUIDE, "probe.py": PROBE})
    assert citer_lines(world, repo, "NOTE-3") == [("guide.md", 4, "address"), ("probe.py", 4, "address")]
    assert citer_lines(world, repo, "NOTE-7") == [("guide.md", 4, "address"), ("guide.md", 5, "address")], \
        "the link of the third line is no edge, and the fifth line's code span is no directive"
    assert [line for line in citer_lines(world, repo, "Ledger") if line[0] == "guide.md"] == []
    for address in ("NOTE-3", "NOTE-7"):
        status, data = engine_post(world, repo, "POST", "/v1/citers", {"address": address, "units": "utf-32"},
                                   door=False)
        assert status == 200, data
        assert [(item["path"], item["range"]["line"]) for item in json.loads(data)["citers"]
                if (item["path"], item["range"]["line"]) in TAKEN_OUT] == [], data
    session = Session(world, repo)
    try:
        for path in ("guide.md", "probe.py"):
            tokens = session.request("textDocument/semanticTokens/full", {"textDocument": {"uri": (repo / path).as_uri()}})
            assert {line for line, *_ in decoded(tokens["data"])} & {line for name, line in TAKEN_OUT if name == path} \
                == set(), (path, tokens)
        references = session.request("textDocument/references", {**session.at("docs/notes/NOTE-3-a.md", 0, 3),
                                                                  "context": {"includeDeclaration": False}})
        assert [(uri_path(ref["uri"]).relative_to(repo).as_posix(), ref["range"]["start"]["line"] + 1)
                for ref in references] == [("guide.md", 4), ("probe.py", 4)], references
    finally:
        session.close()


def test_ac523_no_rewriter_changes_a_line_a_directive_names(world):
    sections = "# NOTE-3 — A\n\n## Aim\n\nAn aim.\n\n## Scope\n\nA scope.\n"
    guide, probe = (text.replace("NOTE-3", "NOTE-3.aim").replace("A Ledger, NOTE-7", "A Ledger, NOTE-3.aim").replace("NOTE-98 ", "NOTE-3.aim ")
                    for text in (GUIDE, PROBE.replace('"NOTE-99"', '"NOTE-3.aim"')))
    repo = fixture(world, {"docs/notes/NOTE-3-a.md": sections, "guide.md": guide, "probe.py": probe})
    write_lf(repo / "docs/notes/NOTE-3-a.md", sections.replace("## Aim\n\nAn aim.\n\n", ""))
    fixed = world.tessr(repo, "fix", "renumber", "NOTE-3.aim=NOTE-3.scope", "--json")
    assert fixed.code == 0, shown(fixed)
    for path, before, kept, line, cited in (("guide.md", guide, (0, 2), 3, "NOTE-3.scope and NOTE-7 are cited."),
                                            ("probe.py", probe, (0, 2), 3, 'c = "NOTE-3.scope"')):
        after = (repo / path).read_text("utf-8").split("\n")
        assert "NOTE-3.aim" in before.split("\n")[0], "the premise"
        for number in kept:
            assert after[number] == before.split("\n")[number], f"{path} line {number + 1} was rewritten:\n{after[number]}"
        assert after[line] == cited, after


def test_ac523_registry_move_leaves_a_link_on_a_line_a_directive_names(world):
    repo = fixture(world, {"guide.md": GUIDE, "probe.py": PROBE})
    moved = world.tessr(repo, "registry", "move", "notes", "--path", "docs/kept", "--json")
    assert moved.code == 0, shown(moved)
    assert (repo / "guide.md").read_text("utf-8").split("\n")[2] == GUIDE.split("\n")[2], \
        "registry move rewrote a link on a line a directive names"


def test_ac523_a_title_line_s_own_id_still_declares_under_a_directive(world):
    title = f"# NOTE-3 — About NOTE-7 <!-- {IGNORE} not cited -->\n\nThe third note.\n"
    repo = fixture(world, {"docs/notes/NOTE-3-a.md": title})
    brief = world.tessr(repo, "brief", "NOTE-3", "--json")
    assert brief.code == 0 and brief.json()["node"]["path"] == "docs/notes/NOTE-3-a.md", shown(brief)
    assert ("docs/notes/NOTE-3-a.md", 1, "address") not in citer_lines(world, repo, "NOTE-7")
    _, payload = checked(world, repo)
    assert findings(payload) == [], payload["errors"]


def test_ac523_a_word_that_is_no_directive_takes_nothing_out(world):
    for number, written in enumerate((IGNORE + "d", NEXT_LINE.replace("-next-line", "-nextline"), IGNORE.upper(),
                                      IGNORE + ":", f"<!--{IGNORE}-->")):
        repo = fixture(world, {"probe.py": f'a = "NOTE-99"  # {written} a fixture\nb = "NOTE-3"  # {IGNORE} a real one\n'},
                       name=f"repo{number}")
        _, payload = checked(world, repo)
        assert findings(payload) == [("E-CITE-UNKNOWN", "probe.py:1:6", "NOTE-99")], (written, payload["errors"])
        assert [item["line"] for item in payload["directives"]] == [2], (written, payload["directives"])


def test_ac523_a_directive_at_the_start_of_its_line_takes_out_the_next_one(world):
    # refs: AC-523
    """In plain text no comment mark comes before the word: written from the line's first column, it is a directive."""
    repo = fixture(world, {"notes.txt": f"{NEXT_LINE} a fixture\nNOTE-99\n"})
    result, payload = checked(world, repo)
    assert result.code == 0 and findings(payload) == [], shown(result)
    assert [(item["line"], item["column"], item["target"]) for item in payload["directives"]] == [(1, 1, 2)], payload


def test_ac523_a_next_line_directive_names_the_next_line_even_a_blank_one(world):
    repo = fixture(world, {"probe.py": f'# {NEXT_LINE} a blank follows\n\nb = "NOTE-098"\n'})
    _, payload = checked(world, repo)
    assert findings(payload) == [("E-IGNORE-UNUSED", "probe.py:1:3", "a directive that takes nothing out"),
                                 ("E-CITE-UNKNOWN", "probe.py:3:6", "NOTE-98")], payload["errors"]


COUNTED = {"a.py": f'x = "NOTE-3"  # {IGNORE} a fixture\n# {NEXT_LINE} two fixtures\ny = "NOTE-3 NOTE-7"\n',
           "b.md": f"A Ledger, NOTE-7 and [the note](docs/notes/NOTE-7-b.md). <!-- {IGNORE} a quoted sentence -->\n"}
"""AC-524's `a.py` and `b.md`: three directives, three lines, six things taken out."""


def test_ac524_check_counts_every_directive_and_lists_each_with_its_reason(world):
    repo = fixture(world, COUNTED)
    text, payload = checked(world, repo)
    assert text.code == 0, shown(text)
    assert ("directives: 3 lines unread in 2 files, 6 tokens on them (tessr check --json lists them)"
            in text.out.splitlines()), shown(text)
    listed = payload["directives"]
    assert [(item["path"], item["line"], item["column"], item["form"], item["target"], item["reason"])
            for item in listed] == [("a.py", 1, 17, "line", 1, "a fixture"),
                                    ("a.py", 2, 3, "next-line", 3, "two fixtures"),
                                    ("b.md", 1, 63, "line", 1, "a quoted sentence")], json.dumps(listed, indent=1)
    assert [unread(item) for item in listed] == [
        [("citation", "NOTE-3")], [("citation", "NOTE-3"), ("citation", "NOTE-7")],
        [("name", "Ledger"), ("citation", "NOTE-7"), ("link", "[the note](docs/notes/NOTE-7-b.md)")]], \
        json.dumps(listed, indent=1)


def test_ac524_a_tree_without_a_directive_prints_no_count(world):
    repo = fixture(world, {"a.py": 'x = "NOTE-3"\n'})
    text, payload = checked(world, repo)
    assert text.code == 0 and not any(line.startswith("directives:") for line in text.out.splitlines()), shown(text)
    assert payload["directives"] == []


UNUSED = {
    "nothing.py": f"# {IGNORE} nothing here\n",
    "blank_next.py": f"# {NEXT_LINE} nothing below\nx = 1\n",
    "last.py": f"x = 1\n# {NEXT_LINE} the last line\n",
    "gap.py": f'# {NEXT_LINE} a blank line follows\n\nx = "NOTE-3"\n',
    "spanned.md": f"Only `NOTE-3` here. <!-- {IGNORE} in a code span -->\n",
    "undeclared.py": f'x = "XYZ-3"  # {IGNORE} of no declared prefix\n',
    "reasoned.py": f"# {NEXT_LINE} NOTE-3 below\nx = 1\n",
}
"""AC-524's unused directives, each on a line that holds nothing a directive takes out, or naming no line."""


def test_ac524_a_directive_that_takes_nothing_out_is_refused_unused(world):
    repo = fixture(world, UNUSED)
    text, payload = checked(world, repo)
    assert text.code == 1, shown(text)
    unused = sorted((error["location"], error["next"]) for error in payload["errors"]
                    if error["code"] == "E-IGNORE-UNUSED")
    assert unused == sorted([("blank_next.py:1:3", UNUSED_NEXT), ("gap.py:1:3", UNUSED_NEXT),
                             ("last.py:2:3", UNUSED_NEXT), ("nothing.py:1:3", UNUSED_NEXT),
                             ("reasoned.py:1:3", UNUSED_NEXT), ("spanned.md:1:26", UNUSED_NEXT),
                             ("undeclared.py:1:16", UNUSED_NEXT)]), json.dumps(payload["errors"], indent=1)
    assert all(item["unread"] == [] for item in payload["directives"]), payload["directives"]
    last = next(error for error in payload["errors"] if error["location"] == "last.py:2:3")
    assert last["message"].endswith("it stands on the last line of its file, so it names no line"), last
    assert [item["target"] for item in payload["directives"] if item["path"] == "last.py"] == [None]
    assert [code for code, _, _ in findings(payload) if code != "E-IGNORE-UNUSED"] == [], payload["errors"]


def test_ac524_a_directive_on_a_title_holding_only_its_own_id_is_unused(world):
    repo = fixture(world, {"docs/notes/NOTE-3-a.md": f"# NOTE-3 — A <!-- {IGNORE} its own id -->\n\nBody.\n"})
    _, payload = checked(world, repo)
    assert findings(payload) == [("E-IGNORE-UNUSED", "docs/notes/NOTE-3-a.md:1:19",
                                  "a directive that takes nothing out")], payload["errors"]


REASONLESS = {
    "bare.py": f'x = "NOTE-3"  # {IGNORE}\n',
    "comment.md": f"NOTE-3 <!-- {IGNORE} -->\n",
    "prose.md": f"NOTE-3 <!-- {IGNORE} --> and prose after it\n",
    "block.c": f"int x = NOTE-3; /* {IGNORE} */\n",
    "above.py": f'# {NEXT_LINE}\nx = "NOTE-3"\n',
}
"""AC-524's directives that state no reason, each on or above a line that holds `NOTE-3`."""


def test_ac524_a_directive_with_no_reason_is_refused_and_still_takes_its_line_out(world):
    repo = fixture(world, REASONLESS)
    text, payload = checked(world, repo)
    assert text.code == 1, shown(text)
    assert sorted((error["code"], error["location"], error["next"]) for error in payload["errors"]) == sorted(
        ("E-IGNORE-REASON", f"{rel}:1:{text.index(IGNORE) + 1}", REASON_NEXT) for rel, text in REASONLESS.items()), \
        json.dumps(payload["errors"], indent=1)
    assert all(item["reason"] == "" and item["unread"] for item in payload["directives"]), payload["directives"]
    assert citer_lines(world, repo, "NOTE-3") == [], "a directive with no reason still takes its line out"


def test_ac524_any_reason_holding_a_letter_or_a_digit_passes(world):
    repo = fixture(world, {"x.py": f'x = "NOTE-3"  # {IGNORE} x\n', "fp.py": f'x = "NOTE-3"  # {IGNORE} false positive\n',
                           "one.md": f"NOTE-3 <!-- {IGNORE} 1 -->\n",
                           "empty.py": f"# {IGNORE}\n",
                           "named.py": f'# {NEXT_LINE} NOTE-99 is a fixture\nx = "NOTE-3"\n',
                           "both.py": f'# {NEXT_LINE} one\nx = "NOTE-3"  # {IGNORE} two\n'})
    _, payload = checked(world, repo)
    assert findings(payload) == [("E-IGNORE-UNUSED", "empty.py:1:3", "a directive that takes nothing out")], \
        "a directive with no reason that takes nothing out is unused and nothing else"
    reasons = {(item["path"], item["line"]): item["reason"] for item in payload["directives"]}
    assert reasons[("named.py", 1)] == "NOTE-99 is a fixture" and reasons[("both.py", 1)] == "one" \
        and reasons[("both.py", 2)] == "two", reasons


def test_ac524_a_directive_in_markdown_code_is_no_directive(world):
    repo = fixture(world, {"code.md": f"Text `a {IGNORE} in a span` NOTE-3.\n\n```\n{IGNORE} in a fence\n```\n"})
    text, payload = checked(world, repo)
    assert (text.code, payload["directives"]) == (0, []), shown(text)
    assert ("code.md", 1, "address") in citer_lines(world, repo, "NOTE-3")


def test_ac524_changed_judges_a_directive_of_a_changed_file_and_fix_plans_nothing(world):
    repo = fixture(world, {})
    files = {"unused.py": f"# {IGNORE} nothing here\n", "bare.py": f'x = "NOTE-3"  # {IGNORE}\n'}
    written(repo, files)
    world.git(repo, "add", "-A")
    changed = world.tessr(repo, "check", "--changed", "--json").json()
    assert sorted(code for code, _, _ in findings(changed)) == ["E-IGNORE-REASON", "E-IGNORE-UNUSED"], changed["errors"]
    plan = world.tessr(repo, "fix", "--plan", "--json").json()["fix_plan"]
    assert (plan["diff"], plan["planned"]) == ("", 0), plan
    assert world.tessr(repo, "fix").code in (0, 1)
    assert {rel: (repo / rel).read_text("utf-8") for rel in files} == files


HISTORY = REGISTRIES + '\n[citations]\nhistory = ["old/**"]\n'
EXCLUDE = REGISTRIES + '\n[citations]\nexclude = ["old/**"]\n'


def test_ac524_in_history_a_directive_is_counted_and_no_finding(world):
    repo = fixture(world, {"old/notes.py": f"# {IGNORE} nothing here\nx = 1  # {IGNORE}\n"
                                           f'y = "NOTE-3"  # {IGNORE} a quoted line\n'})
    world.write_config(repo, HISTORY, remote="")
    world.commit_all(repo, "old is history")
    text, payload = checked(world, repo)
    assert text.code == 0, shown(text)
    assert "directives: 3 lines unread in 1 file, 1 token on them (tessr check --json lists them)" \
        in text.out.splitlines(), shown(text)
    assert ("old/notes.py", 3, "address") not in citer_lines(world, repo, "NOTE-3")


def test_ac524_in_an_excluded_file_a_directive_is_neither_read_nor_counted(world):
    repo = fixture(world, {"old/notes.py": f"# {IGNORE} nothing here\n"})
    world.write_config(repo, EXCLUDE, remote="")
    world.commit_all(repo, "old is excluded")
    text, payload = checked(world, repo)
    assert (text.code, payload["directives"]) == (0, []), shown(text)


DEBT = REGISTRIES + '\n[citations]\ndebt = ["debt.py"]\n'


def test_ac524_in_a_debt_file_a_directive_leaves_less_debt_and_its_own_findings_are_errors(world):
    repo = fixture(world, {"debt.py": 'a = "NOTE-98"\nb = "NOTE-99"\n'})
    world.write_config(repo, DEBT, remote="")
    world.commit_all(repo, "debt.py is debt")
    write_lf(repo / "debt.py", f'a = "NOTE-98"\nb = "NOTE-99"  # {IGNORE} a fixture\n')
    world.commit_all(repo, "one directive")
    one = world.tessr(repo, "check", "--json").json()
    assert [(item["code"], item["found"]) for item in one["debt"]] == [("E-CITE-UNKNOWN", "NOTE-98")], one["debt"]
    write_lf(repo / "debt.py", f'a = "NOTE-98"  # {IGNORE} one\nb = "NOTE-99"  # {IGNORE} two\n# {IGNORE} none\n'
                               f'c = "NOTE-3"  # {IGNORE}\n')
    world.commit_all(repo, "a directive on each line")
    every = world.tessr(repo, "check", "--json").json()
    assert sorted(code for code, _, _ in findings(every)) == ["E-DEBT-STALE", "E-IGNORE-REASON", "E-IGNORE-UNUSED"], \
        json.dumps(every["errors"], indent=1)
    assert every["debt"] == [], every["debt"]


def test_ac524_an_ignore_item_of_a_line_taken_out_is_stale_and_none_names_a_directive_code(world):
    repo = fixture(world, {"probe.py": 'x = "NOTE-99"\n'})
    write_lf(repo / ".tessera/ignore.toml", 'schema = 1\n\n[[ignore]]\ncode = "E-CITE-UNKNOWN"\npath = "probe.py"\n'
                                            'address = "NOTE-99"\nreason = "a fixture"\n')
    world.commit_all(repo, "ignore NOTE-99")
    write_lf(repo / "probe.py", f'x = "NOTE-99"  # {IGNORE} a fixture\n')
    world.commit_all(repo, "a directive")
    stale = world.tessr(repo, "check", "--json").json()
    assert [code for code, _, _ in findings(stale)] == ["E-IGNORE-STALE"], stale["errors"]
    for code in ("E-IGNORE-UNUSED", "E-IGNORE-REASON"):
        write_lf(repo / ".tessera/ignore.toml", f'schema = 1\n\n[[ignore]]\ncode = "{code}"\npath = "probe.py"\n'
                                                'reason = "a directive"\n')
        refused = world.tessr(repo, "check", "--json").json()
        assert "E-IGNORE-CODE" in [error["code"] for error in refused["errors"]], (code, refused["errors"])


def test_ac524_a_branch_adding_a_directive_passes_its_own_commit(world):
    repo = fixture(world, {})
    world.git(repo, "switch", "-q", "-c", "side")
    write_lf(repo / "probe.py", f'x = "NOTE-99"  # {IGNORE} a fixture\n')
    commit = world.commit_all(repo, "a fixture with its directive")
    result = world.tessr(repo, "check", "--tree", commit)
    assert result.code == 0 and any(line.startswith("directives: 1 line unread") for line in result.out.splitlines()), \
        shown(result)


def test_ac524_the_next_lines_of_text_read_whole_name_the_directive_first(world):
    strict = REGISTRIES.replace("counter_start = 1\n", 'counter_start = 1\ncite_policy = "strict"\n', 1).replace(
        '{PREFIX}-{n}-{title}.md', '{PREFIX}-{n:03}-{title}.md', 1)
    repo = world.repo("strict")
    world.write_config(repo, strict, remote="")
    written(repo, {"docs/notes/NOTE-003-a.md": "# NOTE-3 — A\n\nBody.\n", "docs/names.md": NOTES["docs/names.md"],
                   "probe.py": 'x = "NOTE-0003"\ny = "NOTE-003"\n', "body.md": "See NOTE-0003.\n"})
    world.commit_all(repo, "a strict registry")
    for argv in (("setup", "converge"), ("adopt", "docs/notes")):
        assert world.tessr(repo, *argv, "--json").code == 0, argv
    world.commit_all(repo, "adopted")
    errors = {error["location"]: error for error in world.tessr(repo, "check", "--json").json()["errors"]}
    assert errors["probe.py:1:6"]["code"] == "E-CITE-WIDTH", errors
    assert errors["probe.py:1:6"]["next"] == f"if it means NOTE-3, write NOTE-3; {NUMBERING_CLAUSE}", errors
    assert errors["probe.py:2:6"]["next"].endswith(
        f"; if it is a fixture, write {IGNORE} <reason> on its line, or list its file in citations.exclude"), errors
    assert IGNORE not in errors["body.md:1:5"]["next"], errors


def test_ac524_explain_prints_each_directive_code(world):
    for code in ("E-IGNORE-UNUSED", "E-IGNORE-REASON"):
        result = world.tessr(world.root, "explain", code)
        assert result.code == 0 and code in result.out, shown(result)


def test_ac524_explain_of_an_unknown_id_names_the_directive_beside_the_code_span_and_the_exclusion(world):
    """AC-524 as amended (ADR-7.2): the `next:` of `E-CITE-UNKNOWN` names no exemption, so its meaning names each of
    the three, the directive with its reason among them."""
    result = world.tessr(world.root, "explain", "E-CITE-UNKNOWN")
    meaning = " ".join(result.out.split())
    named = [word for word in ("code span", f"{IGNORE} <reason>", "citations.exclude") if word in meaning]
    assert result.code == 0 and len(named) == 3, f"named {named} of three:\n" + shown(result)


def test_ac523_a_prompt_has_no_directive_and_the_prompt_hint_names_its_id(world):
    repo = fixture(world, {})
    printed = hook_printed(world, repo, f"NOTE-3 # {IGNORE} a prompt")
    assert "NOTE-3" in printed, f"the Prompt hint named nothing for a prompt holding a directive:\n{printed}"


def test_ac523_a_link_in_a_reason_is_read_by_nothing(world):
    """ADR-7.2: a reason is read by nothing, a link written in it included: no C5 verdict, no edge, no rewrite."""
    repo = fixture(world, {"a.md": f"Quoted. {NEXT_LINE} why [gone](missing.md) and [the note](docs/notes/NOTE-3-a.md)\n"
                                   "NOTE-7\n",
                           "b.py": f"# {IGNORE} see [gone](missing.md)\nx = 1\n"})
    _, payload = checked(world, repo)
    assert [code for code, _, _ in findings(payload)] == ["E-IGNORE-UNUSED"], json.dumps(payload["errors"], indent=1)
    assert [(item["path"], unread(item)) for item in payload["directives"]] == [
        ("a.md", [("citation", "NOTE-7")]), ("b.py", [])], payload["directives"]
    assert ("a.md", 1, "link") not in citer_lines(world, repo, "NOTE-3")
    moved = world.tessr(repo, "registry", "move", "notes", "--path", "docs/kept", "--json")
    assert moved.code == 0, shown(moved)
    assert (repo / "a.md").read_text("utf-8").split("\n")[0].endswith("[the note](docs/notes/NOTE-3-a.md)"), \
        "registry move rewrote a link written in a reason"


def test_ac523_a_byte_order_mark_is_the_edge_of_the_first_line(world):
    repo = fixture(world, {"a.py": "﻿" + f'{NEXT_LINE} a fixture follows\nx = "NOTE-99"\n',
                           "b.md": "﻿" + f"{IGNORE} NOTE-98 is quoted <!-- --> NOTE-98\n"})
    _, payload = checked(world, repo)
    assert findings(payload) == [], json.dumps(payload["errors"], indent=1)
    assert [(item["path"], item["line"], item["column"]) for item in payload["directives"]] == [
        ("a.py", 1, 2), ("b.md", 1, 2)], payload["directives"]


def test_ac524_a_token_in_a_reason_is_never_taken_out(world):
    """AC-524 as amended (e1cc905): the reason is read by nothing, so a directive whose only token is in its own reason
    takes nothing out; once the directive and its reason are removed, as its `next:` says, nothing is left to refuse."""
    repo = fixture(world, {"fixture.py": f"# {IGNORE} NOTE-99 is a fixture id\n",
                           "constant.py": f"x = 4  # {IGNORE} NOTE-3 is a constant\n",
                           "used.py": f'x = "NOTE-3"  # {IGNORE} NOTE-3 is a constant\n'})
    _, payload = checked(world, repo)
    assert sorted((error["code"], error["location"], error["next"]) for error in payload["errors"]) == [
        ("E-IGNORE-UNUSED", "constant.py:1:10", UNUSED_NEXT), ("E-IGNORE-UNUSED", "fixture.py:1:3", UNUSED_NEXT)], \
        json.dumps(payload["errors"], indent=1)
    assert UNUSED_NEXT == "remove the directive and its reason"
    used = next(item for item in payload["directives"] if item["path"] == "used.py")
    assert [(item["kind"], item["column"], item["written"]) for item in used["unread"]] == [("citation", 6, "NOTE-3")], \
        used
    write_lf(repo / "fixture.py", "#\n")
    world.commit_all(repo, "the directive and its reason removed")
    _, after = checked(world, repo)
    assert [location for _, location, _ in findings(after) if location.startswith("fixture.py")] == [], after["errors"]
