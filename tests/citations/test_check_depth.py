"""A markdown file that nests block quotes and list items more than 32 deep: `check` refuses it once, at the first line
that passes the limit, in every tree, and no other command stops at it. The parentheses of a link destination have the
same limit, past which there is no link."""

from __future__ import annotations

import random

import pytest

from support.oddfiles import FILES, IGNORE, NOTES, TWO, citers, in_each_tree, judged, odd_repo, put
from support.union import git_run

DEPTH = "E-CHECK-DEPTH"
UNKNOWN = "E-CITE-UNKNOWN"
SHAPES = {"quotes": ">" * 1_000 + " ", "items": "* " * 600, "quotes and items": "> * " * 300}
"""What opens each deep line."""
EXPECTED = "at most 32 block quotes and list items inside one another"
NEXT = ("nest it less, or, if nothing in the file should cite, list it in citations.exclude and land that change on "
        "main first")
shapes = pytest.mark.parametrize("opens", SHAPES.values(), ids=SHAPES)


@shapes
def test_a_deep_line_is_one_finding_with_its_way_out(world, opens):
    # refs: AC-draft-32c1f8-2, ADR-draft-32c1f8-13.2.1
    repo = odd_repo(world)
    put(world, repo, {NOTES: f"# Notes\n\n{opens}see DEC-1\n"})
    result = world.tessr(repo, "check", "--json")
    errors = result.json().get("errors", result.out)
    assert result.code == 1 and [(error["code"], error["location"], error["expected"], error["next"])
                                 for error in errors] == [(DEPTH, f"{NOTES}:3:1", EXPECTED, NEXT)], str(errors)[-600:]


@shapes
def test_no_other_command_stops_at_a_deep_file(world, opens):
    # refs: AC-draft-32c1f8-2, ADR-draft-32c1f8-13.2.1
    repo = odd_repo(world)
    put(world, repo, {NOTES: f"# Notes\n\n{opens}see DEC-1\n"})
    refused = [(argv, result.code, result.err[-300:]) for argv in (
        ("brief", "DEC-1"), ("brief", "DEC-2"), ("resolve", "DEC-1"), ("find", "adr", "harbour"), ("status", "adr"),
        ("system", "graph"), ("mint", "adr", "Three")) if (result := world.tessr(repo, *argv)).code != 0]
    assert refused == []
    assert citers(world, repo, "DEC-1") == [f"{NOTES}:3"]


def test_a_document_nested_deep_is_refused_and_still_answers_for_itself(world):
    # refs: AC-draft-32c1f8-2, ADR-draft-32c1f8-13.2.1
    repo = odd_repo(world)
    put(world, repo, {TWO: FILES[TWO] + "\n" + ">" * 1_000 + " see DEC-1\n"})
    assert judged(world, repo) == (1, [(DEPTH, f"{TWO}:5:1")])
    for argv in (("brief", "DEC-2"), ("resolve", "DEC-2"), ("find", "adr", "quay")):
        answered = world.tessr(repo, *argv)
        assert answered.code == 0, (argv, answered.err[-300:])
    assert citers(world, repo, "DEC-1") == [f"{TWO}:5"]


def test_an_untracked_candidate_nested_deep_is_refused(world):
    # refs: ADR-draft-32c1f8-13.2.1, ADR-7.2
    repo = odd_repo(world)
    put(world, repo, {"docs/adr/free.md": "# Free\n\n" + ">" * 33 + " text\n"})
    world.git(repo, "reset", "-q")
    assert (DEPTH, "docs/adr/free.md:3:1") in judged(world, repo)[1]


def stairs(marks: list[str]) -> str:
    """One line for each mark, inside the containers that the lines before it opened."""
    kept, lines = "", []
    for mark in marks:
        lines.append(f"{kept}{mark}text")
        kept += "> " if mark == "> " else " " * len(mark)
    return "\n".join(lines) + "\n"


EDGES = {
    "32 quotes": (">" * 32 + " text\n", None),
    "33 quotes": (">" * 33 + " text\n", 1),
    "33 quotes with a space each": ("> " * 33 + "text\n", 1),
    "33 quotes around nothing": (">" * 33 + "\n", 1),
    "32 bullets": ("* " * 32 + "text\n", None),
    "33 bullets": ("* " * 33 + "text\n", 1),
    "32 numbered items": ("1. " * 32 + "text\n", None),
    "33 numbered items": ("1. " * 33 + "text\n", 1),
    "32 of both": ("> * " * 16 + "text\n", None),
    "33 of both, a quote last": ("> * " * 16 + "> text\n", 1),
    "33 of both, an item last": ("* > " * 16 + "* text\n", 1),
    "32 quotes opened a line at a time": (stairs(["> "] * 32), None),
    "40 quotes opened a line at a time": (stairs(["> "] * 40), 33),
    "32 items opened a line at a time": (stairs(["* "] * 32), None),
    "40 items opened a line at a time": (stairs(["* "] * 40), 33),
    "40 of both opened a line at a time": (stairs(["> ", "- ", "1. ", "+ "] * 10), 33),
    "32 opened by two lines": ("> " * 16 + "text\n" + "> " * 16 + "* " * 16 + "text\n", None),
    "33 opened by two lines": ("> " * 16 + "text\n" + "> " * 16 + "* " * 17 + "text\n", 2),
    "ten deep lines": ("Text.\n\n" + (">" * 40 + " text\n\n") * 10, 3),
    "33 after a deep line, in another block": (">" * 33 + " text\n\n" + "* " * 33 + "text\n", 1),
    "100 items side by side": ("* text\n" * 100, None),
    "100 quotes side by side": ("> text\n\n" * 100, None),
    "a rule of stars": ("* " * 100 + "\n", None),
}
"""Each text, and the line of its finding, None for no finding."""
IN_CODE = {
    "a fenced block": "```\n" + ">" * 1_000 + "\n```\n",
    "a fenced block, items": "~~~\n" + "* " * 600 + "text\n~~~\n",
    "an indented block": "Text.\n\n    " + ">" * 1_000 + " text\n",
    "a fenced block 32 deep": ">" * 32 + " ```\n" + ">" * 32 + " " + ">" * 40 + " text\n" + ">" * 32 + " ```\n",
    "a comment": "<!--\n" + ">" * 1_000 + "\n-->\n",
}


def found_in(world, repo, texts: dict[str, str]) -> dict[str, list[tuple[str, int]]]:
    """The code and the line of each finding of `check` in a file of each text, by the text's name."""
    names = {f"case-{number}.md": name for number, name in enumerate(texts)}
    put(world, repo, {path: texts[name] for path, name in names.items()})
    _, findings = judged(world, repo)
    assert all(place.split(":")[0] in names for _, place in findings), str(findings)[-600:]
    return {name: [(code, int(place.split(":")[1])) for code, place in findings if place.split(":")[0] == path]
            for path, name in names.items()}


def test_the_limit_is_32_whatever_nests_and_the_finding_stands_at_the_first_line_past_it(world):
    # refs: AC-draft-32c1f8-2, ADR-draft-32c1f8-13.2.1
    found = found_in(world, odd_repo(world), {name: text for name, (text, _) in EDGES.items()})
    assert found == {name: [] if line is None else [(DEPTH, line)] for name, (_, line) in EDGES.items()}


def test_any_mix_of_quotes_and_items_counts_each_of_them(world):
    # refs: AC-draft-32c1f8-2, ADR-draft-32c1f8-13.2.1
    drawn = random.Random(32)
    texts = {f"{depth} deep, {copy}": "".join(drawn.choice((">", "> ", "* ", "- ", "+ ", "7. ")) for _ in range(depth))
             + "text\n" for depth in (31, 32, 33, 34) for copy in range(6)}
    found = found_in(world, odd_repo(world), texts)
    assert found == {name: [(DEPTH, 1)] if name.startswith(("33", "34")) else [] for name in texts}


def test_what_nests_in_code_is_no_finding(world):
    # refs: AC-draft-32c1f8-2
    assert found_in(world, odd_repo(world), IN_CODE) == {name: [] for name in IN_CODE}


@shapes
def test_an_unknown_id_past_the_limit_is_still_a_finding(world, opens):
    # refs: AC-draft-32c1f8-2, ADR-draft-32c1f8-13.2.1
    repo = odd_repo(world)
    put(world, repo, {NOTES: f"{opens}see DEC-999\n"})
    assert judged(world, repo) == (1, [(DEPTH, f"{NOTES}:1:1"), (UNKNOWN, f"{NOTES}:1:{len(opens) + 5}")])


BETWEEN = {
    "a line of its own": "{deep}one `\nsee DEC-999\n{deep}two `\n",
    "a deep line": "{deep}one `\n{deep}see DEC-999\n{deep}two `\n",
    "the second line": "{deep}one `\n{deep}see DEC-999 `\n",
}


@shapes
@pytest.mark.parametrize("text", BETWEEN.values(), ids=BETWEEN)
def test_two_backticks_of_two_deep_lines_never_make_the_file_pass(world, opens, text):
    # refs: AC-draft-32c1f8-2, ADR-draft-32c1f8-13.2.1
    repo = odd_repo(world)
    put(world, repo, {NOTES: text.format(deep=opens)})
    code, findings = judged(world, repo)
    assert code == 1 and [found for found in findings if found[0] != UNKNOWN] == [(DEPTH, f"{NOTES}:1:1")], \
        str(findings)[-600:]


def test_every_tree_and_the_hook_refuse_a_deep_file(world):
    # refs: AC-draft-32c1f8-2, ADR-draft-32c1f8-13.2.1, ADR-8.2
    repo = odd_repo(world)
    assert world.tessr(repo, "setup", "hooks").code == 0
    put(world, repo, {NOTES: ">" * 1_000 + " see DEC-1\n"})
    refused = git_run(repo, world.env, "commit", "-m", "a deep file")
    assert refused.returncode == 1 and f"error[{DEPTH}]: {NOTES}:1:1" in refused.stdout + refused.stderr, \
        (refused.stdout + refused.stderr)[-600:]
    assert in_each_tree(world, repo) == dict.fromkeys(("worktree", "staged", "commit"),
                                                      (1, [(DEPTH, f"{NOTES}:1:1")]))


def test_a_deep_file_already_committed_refuses_no_commit_of_another_file(world):
    # refs: ADR-draft-32c1f8-13.2.1, ADR-8.2
    repo = odd_repo(world)
    put(world, repo, {NOTES: ">" * 1_000 + " see DEC-1\n"})
    world.git(repo, "commit", "-q", "--no-verify", "-m", "a deep file")
    put(world, repo, {"other.md": "See DEC-1.\n"})
    assert judged(world, repo, "--tree", "staged", "--changed") == (0, [])
    hooked = world.tessr(repo, "system", "pre-commit")
    assert hooked.code == 0, hooked.out[-600:]


def test_no_item_of_the_ignore_list_accepts_a_deep_file(world):
    # refs: AC-draft-32c1f8-2, ADR-draft-32c1f8-13.2.1
    repo = odd_repo(world)
    put(world, repo, {NOTES: ">" * 1_000 + " text\n", IGNORE: (
        f'schema = 1\n\n[[ignore]]\ncode = "{DEPTH}"\npath = "{NOTES}"\nreason = "Kept."\n')})
    assert judged(world, repo) == (1, [(DEPTH, f"{NOTES}:1:1"), ("E-IGNORE-CODE", f"{IGNORE}#ignore[0].code")])


@pytest.mark.parametrize(("key", "found"), [("debt", [DEPTH]), ("exclude", []), ("history", [])])
def test_a_deep_file_that_the_configuration_sets_apart(world, key, found):
    # refs: AC-draft-32c1f8-2, ADR-draft-32c1f8-13.2.1, ADR-draft-32c1f8-13.2.8
    """In a debt file a broken Citation is a debt and the depth an error; in an excluded file nothing is read."""
    repo = odd_repo(world, f'{key} = ["{NOTES}"]')
    put(world, repo, {NOTES: ">" * 1_000 + (" see DEC-999\n" if key == "debt" else " see DEC-1\n")})
    expected = (len(found), [(code, f"{NOTES}:1:1") for code in found])
    assert in_each_tree(world, repo) == dict.fromkeys(("worktree", "staged", "commit"), expected)


def nested(count: int) -> str:
    return "(" * count + "b" + ")" * count


LINK = "E-LINK-TARGET"
DESTINATIONS = {
    "32": (f"[a](a{nested(32)})\n", [LINK]),
    "33": (f"[a](a{nested(33)})\n", []),
    "32, an id in the text": (f"[a DEC-999](a{nested(32)})\n", [UNKNOWN, LINK]),
    "33, an id in the text": (f"[a DEC-999](a{nested(33)})\n", [UNKNOWN]),
    "33, an id where the destination would be": (f"[a](DEC-999{nested(33)})\n", [UNKNOWN]),
    "1,000": (f"[a](a{nested(1_000)})\n", []),
    "32 in an image": (f"![a](a{nested(32)})\n", [LINK]),
    "33 in an image": (f"![a](a{nested(33)})\n", []),
    "32 in a definition": (f"[a][r]\n\n[r]: a{nested(32)}\n", [LINK]),
    "33 in a definition": (f"[a][r]\n\n[r]: a{nested(33)}\n", []),
    "40 between angle brackets": (f"[a](<a{nested(40)}>)\n", [LINK]),
    "40 side by side": (f"[a](a{'()' * 40})\n", [LINK]),
}


def test_a_destination_past_32_parentheses_is_no_link(world):
    # refs: AC-draft-32c1f8-2, ADR-draft-32c1f8-13.2.1
    found = found_in(world, odd_repo(world), {name: text for name, (text, _) in DESTINATIONS.items()})
    assert {name: [code for code, _ in each] for name, each in found.items()} == {
        name: codes for name, (_, codes) in DESTINATIONS.items()}
