"""One answer at every door of `tessr init` (ADR-draft-77aa66-1.2.5): the terminal, `--defaults`, `--plan`, no terminal,
`--json` and `--links`, over the three answers, and the order of the questions of each."""

from __future__ import annotations

import tomllib

import pytest

from support.firstminute import (CONFIG, DOORS_NEXT, NOTHING, README, clone_of, last_next, named, prose, session, shown,
                                 verdict)
from support.terminal import POSIX_ONLY
from support.world import write_lf

ANOTHER = "Declare another folder? Its path, or Enter for none [none]"
FIXTURES = {
    "fits": {**named(f"docs/decisions/{n:04}-{x}.md" for n, x in enumerate("abcd", 1)),
             **named(f"book/{part}/{n:02}-{x}.md" for part in "abc" for n, x in enumerate("tuvwxy", 1))},
    "choose": named(f"docs/specs/{n:04}-x.md" for n in range(1, 7)),
    "prose": prose(40),
}
"""The criterion's three trees."""
UNDECIDED = ("choose", "prose")


@POSIX_ONLY
def test_a_yes_asks_in_one_order_the_answer_first(world):
    # refs: AC-draft-77aa66-6
    asked = session(world, clone_of(world, FIXTURES["fits"]))
    assert asked.code == 0 and asked.first.startswith("tessr fits docs/decisions: 4 numbered documents;"), asked.shown()
    said = [question.strip() for question in asked.questions]
    wanted = ["Project name [", "Scope [", "docs/decisions", "key [", "prefix [", "title [", ANOTHER]
    assert len(said) == len(wanted) and all(words in line for words, line in zip(wanted, said)), asked.shown()
    assert said[2].endswith("[Y/n]"), asked.shown()


@POSIX_ONLY
def test_another_folder_is_asked_again_after_each_path_and_only_where_one_exists(world):
    # refs: AC-draft-77aa66-6
    repo = clone_of(world, FIXTURES["fits"])
    asked = session(world, repo, [("Declare another folder?", "book/a"), ("prefix", ""), ("prefix", "BOOK")])
    assert asked.code == 0 and sum(ANOTHER in question for question in asked.questions) == 2, asked.shown()
    tables = tomllib.loads((repo / CONFIG).read_text("utf-8"))["registries"]
    assert sorted((table["prefix"], table["storage"]["path"]) for table in tables.values())[0] == ("BOOK", "book/a"), tables
    alone = session(world, clone_of(world, {**README, **named(["docs/decisions/0001-a.md"])}, "alone"))
    assert alone.code == 0 and not any("another folder" in question for question in alone.questions), alone.shown()


@POSIX_ONLY
@pytest.mark.parametrize("name", UNDECIDED)
def test_a_no_and_a_choose_ask_one_question_and_no_name(world, name):
    # refs: AC-draft-77aa66-6
    asked = session(world, clone_of(world, FIXTURES[name]))
    assert asked.questions == [NOTHING] and asked.code == 0, asked.shown()


def test_the_doors_of_a_yes(world):
    # refs: AC-draft-77aa66-6
    repo = clone_of(world, FIXTURES["fits"])
    said = verdict(world, repo)
    assert (said["answer"], said["fact"], said["folder"]) == ("yes", None, "docs/decisions"), said
    planned = world.tessr(repo, "init", "--plan")
    assert planned.code == 0 and planned.out.split("\n", 1)[0] == said["lines"][0], shown(planned)
    for argv in ((), ("--json",)):
        refused = world.tessr(repo, "init", *argv)
        assert refused.code == 1 and "E-INIT-ASK" in refused.out + refused.err, shown(refused)
        assert not (repo / CONFIG).exists()
    done = world.tessr(repo, "init", "--defaults")
    assert done.code == 0, shown(done)
    tables = tomllib.loads((repo / CONFIG).read_text("utf-8"))["registries"]
    assert [table["storage"]["path"] for table in tables.values()] == ["docs/decisions"], tables
    left = [line for line in done.out.splitlines() if line.startswith("not declared: book/a holds 6 numbered documents")]
    assert len(left) == 1 and "tessr setup declare book/a" in left[0], shown(done)


@pytest.mark.parametrize("name", UNDECIDED)
def test_the_doors_of_a_no_and_of_a_choose_say_one_first_line_and_one_next(world, name):
    # refs: AC-draft-77aa66-6
    repo = clone_of(world, FIXTURES[name])
    said = verdict(world, repo)
    first, following = said["lines"][0], DOORS_NEXT.removeprefix("next: ")
    assert (said["answer"], said["fact"]) == (("choose", "own") if name == "choose" else ("no", "few")), said
    planned = world.tessr(repo, "init", "--plan")
    lines = planned.out.splitlines()
    assert planned.code == 0 and lines[0] == first and last_next(planned.out) == following, shown(planned)
    asks = lines.index("init would ask, and this plan takes the default in brackets:")
    assert lines[asks + 1].strip() == NOTHING and any("would write nothing" in line for line in lines[asks + 2:]), \
        shown(planned)
    for argv, code in ((("--defaults",), "E-INIT-EMPTY"), ((), "E-INIT-ASK"), (("--json",), "E-INIT-ASK")):
        refused = world.tessr(repo, "init", *argv)
        assert refused.code == 1, shown(refused)
        if argv == ("--json",):
            error = refused.error()
            assert error["code"] == code and first in error["message"] and error["next"] == following, shown(refused)
        else:
            assert f"error[{code}]" in refused.err and first in refused.err, shown(refused)
            assert last_next(refused.err) == following, shown(refused)
    assert not (repo / ".tessera").exists()


@POSIX_ONLY
@pytest.mark.parametrize("name", UNDECIDED)
def test_the_lines_of_the_verdict_are_the_terminals_before_its_question(world, name):
    # refs: AC-draft-77aa66-6
    repo = clone_of(world, FIXTURES[name])
    asked = session(world, repo)
    assert verdict(world, repo)["lines"] == asked.answer, asked.shown()


@pytest.mark.parametrize("name", FIXTURES)
def test_links_asks_nothing_on_any_tree(world, name):
    # refs: AC-draft-77aa66-6
    repo = clone_of(world, FIXTURES[name])
    done = world.tessr(repo, "init", "--links")
    assert done.code == 0, shown(done)
    written = tomllib.loads((repo / CONFIG).read_text("utf-8"))
    assert written["links"] == {"alone": True} and "registries" not in written, written


def test_links_beside_another_option_or_a_configuration_is_refused_and_writes_nothing(world):
    # refs: AC-draft-77aa66-6
    repo = clone_of(world, FIXTURES["prose"])
    for argv in (("--defaults",), ("--preset", "full")):
        refused = world.tessr(repo, "init", "--links", *argv)
        assert refused.code == 1 and "error[E-CLI-USAGE]" in refused.err, shown(refused)
        assert "--links" in refused.err and "unrecognized" not in refused.err, shown(refused)
        assert not (repo / CONFIG).exists()
    held = ('schema = 15\n\n[project]\nname = "corpus"\n\n[allocator]\nremote = "origin"\n\n[registries.adr]\n'
            'prefix = "ADR"\ntitle = "Decisions"\ncounter_start = 1\n\n[registries.adr.storage]\nkind = "directory"\n'
            'path = "docs/adr"\n')
    (repo / ".tessera").mkdir()
    write_lf(repo / CONFIG, held)
    refused = world.tessr(repo, "init", "--links")
    assert refused.code == 1 and "error[E-INIT-EXISTS]" in refused.err, shown(refused)
    assert (repo / CONFIG).read_text("utf-8") == held
