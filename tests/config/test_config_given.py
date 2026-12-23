"""`numbers_from`, the key that says a Registry's numbers come from elsewhere (AC-draft-a47165-2): what it admits, what
beside it is refused and where, and how `tessr setup declare` writes it. Nothing here reads a clock or the network."""

from __future__ import annotations

import tomllib

import pytest

from support.given import (CONFIG, COUNTS, DOCUMENTS, EXCLUDING, FROM, KEY, config, findings, given, ran, told)
from support.world import write_lf

AT = "registries.rfcs"


def test_ac_draft_a47165_2_the_key_validates_and_status_says_that_the_numbers_are_given(world):
    fixture = given(world)
    ran(fixture.tessr(fixture.a, "setup", "validate"), "setup validate")
    status = ran(fixture.tessr(fixture.a, "status"), "status").out.splitlines()
    head = next(line.split() for line in status if "COUNTER" in line.split())
    row = next(line.split() for line in status if line.split()[:1] == ["rfcs"])
    assert row[head.index("COUNTER")] == "given", status


@pytest.mark.parametrize("length", [1, 120])
def test_ac_draft_a47165_2_the_text_holds_one_to_120_characters(world, length):
    fixture = given(world, converge=False)
    write_lf(fixture.a / CONFIG, config(f'numbers_from = "{"é" * length}"'))
    ran(fixture.tessr(fixture.a, "setup", "validate", "--worktree"), f"numbers_from of {length} characters")


@pytest.mark.parametrize("text, code, at", [
    pytest.param(config(f"{KEY}\n{COUNTS}"), "E-CONFIG-SEMANTIC", f"{AT}.counter_start", id="counts-too"),
    pytest.param(config(KEY, candidates='candidates = "all"'), "E-CONFIG-SEMANTIC", f"{AT}.storage.candidates",
                 id="every-file-a-candidate"),
    pytest.param(config(KEY, candidates=""), "E-CONFIG-SEMANTIC", f"{AT}.storage.candidates", id="candidates-left-out"),
    pytest.param(config('numbers_from = ""'), "E-CONFIG-SCHEMA", f"{AT}.numbers_from", id="empty"),
    pytest.param(config(f'numbers_from = "{"x" * 121}"'), "E-CONFIG-SCHEMA", f"{AT}.numbers_from", id="121-characters"),
    pytest.param(config(r'numbers_from = "a pull\nrequest"'), "E-CONFIG-SCHEMA", f"{AT}.numbers_from", id="two-lines"),
])
def test_ac_draft_a47165_2_what_contradicts_the_key_is_refused_where_it_stands(world, text, code, at):
    """The key alone validates first, so what is refused is what stands beside it, or its own text, never the key."""
    fixture = given(world, converge=False)
    ran(fixture.tessr(fixture.a, "setup", "validate", "--worktree"), "the key alone")
    write_lf(fixture.a / CONFIG, text)
    answer = fixture.tessr(fixture.a, "setup", "validate", "--worktree")
    found = findings(answer)
    assert answer.code == 1 and [item.code for item in found] == [code] and at in found[0].message, told(answer)
    assert found[0].next, told(answer)


def test_ac_draft_a47165_2_a_file_registry_cannot_take_its_numbers_from_elsewhere(world):
    fixture = given(world, converge=False)
    ran(fixture.tessr(fixture.a, "setup", "validate", "--worktree"), "the key alone")
    more = (f'\n[registries.coins]\nprefix = "COIN"\ntitle = "Coins"\n{KEY}\n\n[registries.coins.storage]\n'
            'kind = "file"\npath = "coins.md"\n\n[registries.coins.rows]\non = "heading"\nlevel = 2\n')
    write_lf(fixture.a / "coins.md", "# Coins\n")
    write_lf(fixture.a / CONFIG, config(more=more))
    answer = fixture.tessr(fixture.a, "setup", "validate", "--worktree")
    found = findings(answer)
    assert answer.code == 1 and [item.code for item in found] == ["E-CONFIG-SEMANTIC"], told(answer)
    assert "registries.coins.numbers_from" in found[0].message, told(answer)


def test_ac_draft_a47165_2_an_exclude_beside_the_key_is_no_contradiction(world):
    fixture = given(world, converge=False)
    write_lf(fixture.a / CONFIG, config(KEY, storage=EXCLUDING))
    ran(fixture.tessr(fixture.a, "setup", "validate", "--worktree"), "an exclude beside the key")


def test_ac_draft_a47165_2_setup_declare_writes_the_key_and_what_goes_with_it(world):
    remote = world.bare()
    clone = world.repo("undeclared")
    for path, text in DOCUMENTS.items():
        (clone / path).parent.mkdir(exist_ok=True)
        write_lf(clone / path, text)
    world.commit_all(clone, "documents")
    world.git(clone, "remote", "add", "origin", str(remote))
    world.git(clone, "push", "-q", "-u", "origin", "main")
    world.record_default(clone, remote)
    ran(world.tessr(clone, "setup", "declare", "text", "--prefix", "RFC", "--numbers-from", FROM), "setup declare")
    declared = tomllib.loads((clone / CONFIG).read_text("utf-8"))["registries"]
    expected = tomllib.loads(config(KEY))["registries"]["rfcs"]
    assert list(declared) == ["text"], declared
    assert {**declared["text"], "title": ""} == {**expected, "title": ""}, declared
    ran(world.tessr(clone, "setup", "validate", "--worktree"), "the file it wrote")
