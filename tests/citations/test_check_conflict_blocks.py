"""AC-draft-afeeb4-3: a git conflict is text only where one fenced block or one raw HTML block holds it whole
(ADR-26.2.18), read by `tessr check` in the working tree, the staged tree and `HEAD`. Each test writes its cases as files
of one clone and judges them by one check of each tree."""

from __future__ import annotations

from pathlib import Path

from support.check import shim
from support.union import git_run, union_remote
from support.world import World, write_lf

SHOWN = "<<<<<<< a\nx\n=======\ny\n>>>>>>> b\n"
"""A whole conflict of five lines."""
RESOLVE = "keep what each side means between the markers, delete the marker lines"
RESOLVE_ROWS = "keep both sides' rows, each heading with its own lines, delete the marker lines"
AS_TEXT = "if the markers are text, show all three in one code block, or indent each by one space; else "


def plain(world: World) -> Path:
    """A clone of the union remote, whose File registry of heading rows is `docs/tasks.md`."""
    return world.from_template("plain", "union-plain", lambda built, name: built.clone(union_remote(built)[0], name))


def errors_of(result) -> list[dict]:
    """The errors of a `--json` check that judged; one refused before it judged fails here with its answer."""
    answer = result.json()
    assert "errors" in answer, f"check judged nothing, exit {result.code}:\n{result.out}{result.err}"
    return answer["errors"]


def judged(world: World, repo: Path, cases: dict[str, str]) -> dict[str, list[dict]]:
    """The errors of each case of `cases`, a markdown file of its own, by the case's name: the same in the working tree,
    the staged tree and the commit that holds the files."""
    paths = {f"docs/cases/{case.replace(' ', '-')}.md": case for case in cases}
    for path, case in paths.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / path, cases[case])
    world.git(repo, "add", "-A")
    answers = {"worktree": errors_of(world.tessr(repo, "check", "--json"))}
    answers["staged"] = errors_of(world.tessr(repo, "check", "--tree", "staged", "--json"))
    world.git(repo, "commit", "-q", "--no-verify", "-m", "cases")
    answers["HEAD"] = errors_of(world.tessr(repo, "check", "--tree", "HEAD", "--json"))
    read = {tree: [(error["code"], error["location"], error["found"],
                    error["next"] if error["code"] == "E-CHECK-CONFLICT" else None) for error in errors]
            for tree, errors in answers.items()}
    assert read["worktree"] == read["staged"] == read["HEAD"], read
    found: dict[str, list[dict]] = {case: [] for case in cases}
    for error in answers["HEAD"]:
        found[paths[error["location"].partition(":")[0]]].append(error)
    return found


def places(errors: list[dict]) -> list[tuple[str, int]]:
    """Each error's code and line."""
    return [(error["code"], int(error["location"].split(":")[1])) for error in errors]


def refused(*lines: int) -> list[tuple[str, int]]:
    return [("E-CHECK-CONFLICT", line) for line in lines]


GUIDE = ("# Merging\n\nA conflict looks like this:\n\n```text\n<<<<<<< HEAD\nport = 80\n=======\n{port}\n"
         ">>>>>>> feature\n```\n{advice}\n")
"""A guide that shows a conflict in a fenced block, a sentence after it."""


def test_a_conflict_that_opens_inside_a_shown_one_and_closes_after_its_block_is_refused(world):
    # refs: AC-draft-afeeb4-3, ADR-26.2.18
    """Git's own `<<<<<<<` stands between the shown `=======` and the shown `>>>>>>>`: the shown conflict takes its three
    marker lines out of the search, never git's between them."""
    straddled = ("# M\n\n```text\n<<<<<<< HEAD\nport = 80\n=======\n<<<<<<< HEAD\nport = 8081\n>>>>>>> feature\n```\n"
                 "Keep one.\n=======\nport = 9090\n>>>>>>> feature\n```\nKeep both.\n>>>>>>> side\n")
    found = judged(world, plain(world), {"straddled": straddled, "after it": straddled + "\n```\n\n" + SHOWN})
    assert {case: places(errors) for case, errors in found.items()} == {"straddled": refused(7),
                                                                        "after it": refused(7, 21)}


def test_the_hook_refuses_the_merge_that_leaves_a_conflict_across_a_shown_one(world, tmp_path):
    # refs: AC-draft-afeeb4-3, ADR-26.2.18
    repo = plain(world)
    env = {**world.env, **shim(tmp_path)}
    assert world.tessr(repo, "setup", "hooks").code == 0
    guide = "docs/merging.md"
    for branch, port, advice in (("main", "port = 81", "Keep one side."),
                                 ("side", "port = 9090", "Keep what each side means."),
                                 ("main", "port = 8081", "Keep one side, delete the markers.")):
        world.git(repo, "switch", "-q", *(["-c"] if branch == "side" else []), branch)
        write_lf(repo / guide, GUIDE.format(port=port, advice=advice))
        world.git(repo, "add", guide)
        written = git_run(repo, env, "commit", "-q", "-m", port)
        assert written.returncode == 0, f"the guide shows one conflict in one block:\n{written.stdout}{written.stderr}"
    assert git_run(repo, env, "merge", "side").returncode == 1
    lines = (repo / guide).read_text("utf-8").split("\n")
    assert [number for number, line in enumerate(lines, 1) if line == "<<<<<<< HEAD"] == [6, 9], lines
    world.git(repo, "add", guide)
    before = world.git(repo, "rev-parse", "HEAD")
    committed = git_run(repo, env, "commit", "--no-edit")
    said = committed.stdout + committed.stderr
    assert world.git(repo, "rev-parse", "HEAD") == before, f"the hook let git's markers land:\n{said}"
    assert committed.returncode == 1 and f"error[E-CHECK-CONFLICT]: {guide}:9:1" in said, said


def test_a_conflict_nested_in_another_is_text_where_one_block_holds_both(world):
    # refs: AC-draft-afeeb4-3, ADR-26.2.18
    outer_second = "<<<<<<< HEAD\nours\n=======\n" + SHOWN + ">>>>>>> side\n"
    outer_first = "<<<<<<< HEAD\n" + SHOWN + "=======\ntheirs\n>>>>>>> side\n"
    cases = {
        "second side in a fence": "```\n" + outer_second + "```\n",
        "second side holding a fence in a longer one": ("````\n<<<<<<< HEAD\nours\n=======\n```\n" + SHOWN
                                                        + "```\n>>>>>>> side\n````\n"),
        "second side in a comment": "<!--\n" + outer_second + "-->\n",
        "first side in a fence": "```\n" + outer_first + "```\n",
        "first side in a comment": "<!--\n" + outer_first + "-->\n",
    }
    found = {case: places(errors) for case, errors in judged(world, plain(world), cases).items()}
    assert found == {case: [] for case in cases}


def test_a_conflict_whose_markers_no_one_block_holds_is_refused_once_and_the_rest_read(world):
    # refs: AC-draft-afeeb4-3, ADR-26.2.18
    """One finding at each conflict's first marker, naming its three lines, and `JOB-99`, granted by no Ledger, judged
    in the prose after it."""
    cases = {
        "a block for each marker": ("```\n<<<<<<< a\n```\n\n```\n=======\n```\n\n```\n>>>>>>> b\n```\n", (2, 6, 10)),
        "the first two in one block": ("```\n<<<<<<< a\nx\n=======\n```\n\n```\ny\n>>>>>>> b\n```\n", (2, 4, 9)),
        "the last two in another": ("```\n<<<<<<< a\n```\n\n```\n=======\n>>>>>>> b\n```\n", (2, 6, 7)),
        "a comment then a fence": ("<!--\n<<<<<<< a\nx\n=======\n-->\n\n```\ny\n>>>>>>> b\n```\n", (2, 4, 9)),
        "one side closes the block and opens another": (
            "```\nx\n<<<<<<< a\n```\n\nText.\n\n```\ny\n=======\nz\n>>>>>>> b\n```\n", (3, 10, 12)),
        "each side opens a fence": ("<<<<<<< a\n```js\n=======\n```ts\n>>>>>>> b\nx = 1\n```\n", (1, 3, 5)),
        "one side shows one whole": ("<<<<<<< a\nours\n=======\n\n```\n" + SHOWN + "```\n\n>>>>>>> b\n", (1, 3, 13)),
        "each side is indented code": ("<<<<<<< a\n\n    x\n\n=======\n\n    y\n\n>>>>>>> b\n", (1, 5, 9)),
        "each side opens a comment": ("<<<<<<< a\n<!-- x\n=======\n<!-- y\n>>>>>>> b\n-->\n", (1, 3, 5)),
        "in the front matter": ("---\ntitle: x\n" + SHOWN + "---\n", (3, 5, 7)),
    }
    found = judged(world, plain(world), {case: text + "\nSee JOB-99.\n" for case, (text, _) in cases.items()})
    assert {case: places(errors) for case, errors in found.items()} == {
        case: [*refused(markers[0]), ("E-CITE-UNKNOWN", text.count("\n") + 2)]
        for case, (text, markers) in cases.items()}
    assert {case: errors[0]["found"] for case, errors in found.items()} == {
        case: "<<<<<<< at line {}, ======= at line {}, >>>>>>> at line {}".format(*markers)
        for case, (_, markers) in cases.items()}


def test_a_conflict_whose_sides_leave_a_fence_open_is_refused(world):
    # refs: AC-draft-afeeb4-3, ADR-26.2.18
    """The fence runs to the file's end once the marker lines are blank, so nothing after it is prose. Where each side
    holds a whole shown conflict and the line that closes the block, git's own is refused at one of its lines."""
    found = judged(world, plain(world), {
        "one side opens it": "<<<<<<< a\n```js\nx = 1\n=======\nText.\n>>>>>>> b\n\nSee JOB-99.\n",
        "each side closes the block": "```\nx\n<<<<<<< a\n```\n=======\n```\n\nMore.\n>>>>>>> b\n\nSee JOB-99.\n",
        "each side shows one whole": ("```\n<<<<<<< HEAD\n" + SHOWN + "```\nA.\n=======\n" + SHOWN
                                      + "```\nB.\n>>>>>>> side\n")})
    assert places(found["one side opens it"]) == refused(1)
    assert places(found["each side closes the block"]) == refused(3)
    wrapped = places(found["each side shows one whole"])
    assert wrapped and {code for code, _ in wrapped} == {"E-CHECK-CONFLICT"}, wrapped


def test_a_conflict_one_block_holds_whole_is_text_and_one_after_it_is_not(world):
    # refs: AC-draft-afeeb4-3, ADR-26.2.18
    cases = {
        "a fence": ("Text.\n\n~~~\n" + SHOWN + "~~~\n", []),
        "a fence the file ends in": ("Text.\n\n```\n" + SHOWN, []),
        "a comment": ("<!--\n" + SHOWN + "-->\n", []),
        "a pre block": ("<pre>\n" + SHOWN + "</pre>\n", []),
        "each marker indented by a space": ("```\n <<<<<<< a\n```\n\n```\n =======\n```\n\n >>>>>>> b\n", []),
        "two in one fence then one in prose": ("```\n" + SHOWN + SHOWN + "```\n\n" + SHOWN, [14]),
        "one in a comment then one in prose": ("<!--\n" + SHOWN + "-->\n\n" + SHOWN, [9]),
    }
    found = judged(world, plain(world), {case: text for case, (text, _) in cases.items()})
    assert {case: places(errors) for case, errors in found.items()} == {
        case: refused(*lines) for case, (_, lines) in cases.items()}


def test_an_unfinished_example_takes_no_marker_of_a_later_conflict(world):
    # refs: AC-draft-afeeb4-3, ADR-26.2.18
    cases = {
        "an opening alone": ("```\n<<<<<<< a\n```\n\n" + SHOWN, [5]),
        "an opening and a middle": ("```\n<<<<<<< a\nx\n=======\n```\n\n" + SHOWN, [7]),
        "both unfinished then a whole one in one block": ("```\n<<<<<<< a\nx\n=======\n\n" + SHOWN + "```\n", []),
        "an opening with no middle of its own": ("<<<<<<< a\nx\n=======\n<<<<<<< c\ny\n>>>>>>> b\n", [1]),
    }
    found = judged(world, plain(world), {case: text for case, (text, _) in cases.items()})
    assert {case: places(errors) for case, errors in found.items()} == {
        case: refused(*lines) for case, (_, lines) in cases.items()}


def test_the_next_says_how_to_show_markers_only_where_one_stands_in_a_code_block(world):
    # refs: AC-draft-afeeb4-3, ADR-26.2.18
    """A fenced block counts, an HTML block does not, and the words that follow are the file's own."""
    cases = {
        "the first in a fence": ("```\n<<<<<<< a\n```\n\n=======\n\n>>>>>>> b\n", AS_TEXT),
        "the middle in a fence": ("<<<<<<< a\n\n```\n=======\n```\n\n>>>>>>> b\n", AS_TEXT),
        "the last in a fence": ("<<<<<<< a\n\n=======\n\n```\n>>>>>>> b\n```\n", AS_TEXT),
        "prose": (SHOWN, ""),
        "a fence between the markers": ("<<<<<<< a\n\n```\nx\n```\n\n=======\ny\n>>>>>>> b\n", ""),
        "two in a comment": ("<!--\n<<<<<<< a\nx\n=======\n-->\n\n>>>>>>> b\n", ""),
    }
    repo = plain(world)
    tasks = "docs/tasks.md"
    with (repo / tasks).open("a", encoding="utf-8", newline="\n") as handle:
        handle.write("\n<<<<<<< a\n```js\n=======\n```ts\n>>>>>>> b\nx\n```\n")
    rows = errors_of(world.tessr(repo, "check", "--json"))
    assert [error["next"] for error in rows] == [f"{AS_TEXT}{RESOLVE_ROWS}, then stage the file: git add {tasks}"], rows
    world.git(repo, "checkout", "-q", "--", tasks)
    found = judged(world, repo, {case: text for case, (text, _) in cases.items()})
    assert {case: [error["next"] for error in errors] for case, errors in found.items()} == {
        case: [f"{words}{RESOLVE}, then stage the file: git add docs/cases/{case.replace(' ', '-')}.md"]
        for case, (_, words) in cases.items()}
